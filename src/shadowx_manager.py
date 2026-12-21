#!/usr/bin/env python3
"""ShadowX — IA gestionnaire locale (à la place des templates manuels).

Le client écrit en langage naturel (FR ou AR) ; le gestionnaire :
  1. comprend la demande (marque, produit, prix, prix barré, format, plan) ;
  2. choisit un template du cache CacheX (hit = coût GPU 0) ou déclare un
     miss et prépare un brief de génération (Gemini/Flow solde existant,
     Wan gratuit, montage local) — jamais de génération payante automatique ;
  3. personnalise photo / prix / logo / texte / couleur sans régénérer ;
  4. produit aperçu JPG + export MP4 vérifié ffprobe ;
  5. met le job en file, répond au client en FR ou AR ;
  6. applique les règles prix Build : aperçu 0 € (1 vidéo), Campagne
     29 € HT / 8, Catalogue 79 € HT/mois / 40, Multi-marques 149 € HT/mois / 120.

Garde-fous durs : aucun paiement automatique, aucune publication automatique,
aucun achat de crédits. L'export final n'est « livré » qu'après approbation
humaine explicite (commande `approve`). Les demandes à risque (contrefaçon,
allégation médicale, « or massif / diamant » non prouvé) partent en revue
humaine sans rendu.

Honnêteté technique : ce gestionnaire est local et déterministe (règles +
scoring lexical sur le catalogue), pas un LLM branché. Il peut être piloté
par un LLM (Muse) qui lui passe des demandes structurées ; seul, il ne
comprend que ce que ses règles couvrent et demande le reste au client.

Commandes :
  ask "Je veux une vidéo pour mon collier tennis à 29,99 €, marque MaBoutique" \
      --photo ../assets/exemple-produit/collier-tennis.webp --plan campagne
  ask --json demande.json
  queue                 liste les jobs et leur statut
  approve <job_id>      approbation humaine -> livraison (jamais de publication)
  demo                  démo complète : demande FR hit -> MP4, demande AR, miss
"""
import argparse, json, re, subprocess, sys, unicodedata, uuid
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent if HERE.name == "src" else HERE
CACHE = ROOT if HERE.name == "src" else HERE.parent
INDEX = ROOT / "data/index.json"
MANIFEST = CACHE / "clips/manifest.json"
JOBS_DIR = ROOT / "jobs"
QUEUE = JOBS_DIR / "queue.jsonl"
LEDGER = JOBS_DIR / "ledger.json"

PLANS = {
    "apercu":    {"label_fr": "Aperçu",       "label_ar": "معاينة",        "price_eur_ht": 0,   "videos": 1,   "period": "une fois"},
    "campagne":  {"label_fr": "Campagne",     "label_ar": "حملة",          "price_eur_ht": 29,  "videos": 8,   "period": "one-shot"},
    "catalogue": {"label_fr": "Catalogue",    "label_ar": "كتالوج",        "price_eur_ht": 79,  "videos": 40,  "period": "par mois"},
    "multi":     {"label_fr": "Multi-marques","label_ar": "علامات متعددة","price_eur_ht": 149, "videos": 120, "period": "par mois"},
}
# Ordre de montée en gamme quand le quota est dépassé.
PLAN_ORDER = ["apercu", "campagne", "catalogue", "multi"]

RISK_PATTERNS = [
    (r"\b(van cleef|cartier|tiffany|rolex|gucci|louis vuitton|chanel|hermes|dior|nike|adidas|shark|dyson|medicube|biodance|laneige)\b",
     "marque tierce citée : risque contrefaçon, revue humaine"),
    (r"\b(guérit|guerit|soigne|anti[- ]?douleur|perte de poids|maigrir|médical|medical|thérapeutique)\b",
     "allégation santé/médicale interdite sans preuve"),
    (r"\b(or massif|or 18 ?k( massif)?|18 ?carats?|diamant(s)? (vrai|naturel|certifie)|100 ?% or)\b",
     "« or massif / diamant » non prouvé : écrire plaqué doré / zircons"),
]

STOP = set("je veux une un des de du la le les pour mon ma mes avec et en a au aux "
           "vidéo video svp merci bonjour prix marque produit faire crée cree "
           "أريد فيديو من فضلك سعر علامة منتج".split())

def now(): return datetime.now(timezone.utc).isoformat(timespec="seconds")
def norm(s):
    s = unicodedata.normalize("NFKD", (s or "").lower())
    return "".join(c for c in s if not unicodedata.combining(c))
def tokens(s):
    return [t for t in re.findall(r"[a-z0-9]+|[\u0600-\u06FF]+", norm(s)) if len(t) > 2 and t not in STOP]
def detect_lang(text, forced=""):
    if forced in ("fr", "ar"): return forced
    return "ar" if re.search(r"[\u0600-\u06FF]", text or "") else "fr"

def load_index(): return json.loads(INDEX.read_text(encoding="utf-8"))

# ---------- compréhension de la demande ----------
def parse_request(text, fields):
    """Extrait ce qui est extractible ; le reste est demandé au client."""
    req = dict(fields)
    req["text"] = text or ""
    req["lang"] = detect_lang(text, fields.get("lang", ""))
    if not req.get("price"):
        m = re.search(r"(\d{1,3}(?:[ \u202f]\d{3})+(?:[.,]\d{1,2})?|\d+(?:[.,]\d{1,2})?)\s*(?:€|eur|euros?)", text or "", re.I)
        if m: req["price"] = m.group(1).replace(" ", "").replace("\u202f", "").replace(".", ",") + " €"
    if not req.get("old_price"):
        m = re.search(r"(?:barré|barre|au lieu de|ancien prix)\D{0,12}(\d+(?:[.,]\d{1,2})?)\s*(?:€|eur)", text or "", re.I)
        if m: req["old_price"] = m.group(1).replace(".", ",") + " €"
    if not req.get("brand"):
        m = re.search(r"(?:marque|boutique|brand)\s*[:\-]?\s*([A-Za-zÀ-ÿ][\wÀ-ÿ&' -]{1,30})", text or "")
        if m:
            brand = re.split(r"\s+(?:prix|price|format|plan|pour|avec)\b", m.group(1), flags=re.I)[0]
            req["brand"] = brand.strip(" .,-")
    if not req.get("format"):
        req["format"] = "1:1" if re.search(r"\b(carré|carre|1:1|post instagram)\b", norm(text)) else \
                        "16:9" if re.search(r"\b(16:9|youtube|horizontal)\b", norm(text)) else "9:16"
    req.setdefault("plan", "apercu")
    if req["plan"] not in PLANS: req["plan"] = "apercu"
    req.setdefault("color", "#7C2D4E")
    req.setdefault("subtitle", "")
    req.setdefault("title", "")
    req.setdefault("photo", ""); req.setdefault("logo", "")
    return req

def risk_flags(req):
    blob = norm(" ".join(str(req.get(k, "")) for k in ("text", "title", "subtitle", "brand")))
    return [msg for pat, msg in RISK_PATTERNS if re.search(pat, blob)]

def missing_info(req):
    miss = []
    if not req.get("brand"): miss.append("brand")
    if not req.get("price"): miss.append("price")
    if not req.get("title") and len(tokens(req["text"])) < 2: miss.append("title")
    return miss

# ---------- choix template : hit cache ou miss ----------
def score_templates(req, idx):
    qt = set(tokens(req["text"] + " " + req.get("title", "")))
    scored = []
    for t in idx["templates"]:
        kw = set(tokens(" ".join(t.get("keywords", []))))
        title_t = set(tokens(t.get("title_fr", "") + " " + t.get("title_ar", "")))
        id_t = set(tokens(t["id"].replace("-", " ")))
        score = 3 * len(qt & kw) + 2 * len(qt & title_t) + 2 * len(qt & id_t)
        # Produit nommé exactement dans le titre du template = signal fort
        # (évite qu'un spot générique 20 s batte l'extrait produit 5 s).
        if req.get("title") and norm(req["title"]) in norm(t.get("title_fr", "")):
            score += 6
        if t.get("category") and norm(t["category"]) in norm(req["text"]): score += 1
        scored.append((score, t))
    scored.sort(key=lambda x: -x[0])
    return scored

EXACT_CLIPS = {
    "ecom-bijoux-etrennes-20s": "ecom-25-bijoux-etrennes-20s.mp4",
    "ecom-26-bijou-initiale-hook": "ecom-26-bijou-initiale-hook-apercu-5s.mp4",
    "ecom-27-collier-tennis-eclat": "ecom-27-collier-tennis-eclat-apercu-5s.mp4",
    "ecom-28-bracelet-tennis-assorti": "ecom-28-bracelet-tennis-assorti-apercu-5s.mp4",
    "ecom-29-bijoux-etrennes-cta": "ecom-29-bijoux-etrennes-cta-apercu-5s.mp4",
}
def resolve_clip(template):
    """Clip local servant de base au template choisi (aperçu graphique étiqueté
    pour les 24 initiaux, vrai spot pour les bijoux)."""
    if template["id"] in EXACT_CLIPS:
        p = CACHE / "clips" / EXACT_CLIPS[template["id"]]
        if p.exists(): return p, "clip_exact"
    # Sinon : meilleur recouvrement lexical avec les clips du manifest.
    try: manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))["clips"]
    except Exception: manifest = []
    tt = set(tokens(template["id"].replace("-", " ") + " " + template.get("title_fr", "")))
    best, best_score = None, 0
    for c in manifest:
        ct = set(tokens(c["id"].replace("-", " ") + " " + c.get("titre", "")))
        s = len(tt & ct)
        if s > best_score: best, best_score = c, s
    if best and best_score >= 1:
        p = CACHE / "clips" / best["fichier"]
        if p.exists(): return p, "clip_approchant"
    p = CACHE / "clips/ecom-11-produit-vedette-apercu-5s.mp4"
    return (p, "clip_generique") if p.exists() else (None, "aucun_clip")

# ---------- file de jobs + quotas ----------
def append_queue(job):
    JOBS_DIR.mkdir(parents=True, exist_ok=True)
    with QUEUE.open("a", encoding="utf-8") as f:
        f.write(json.dumps(job, ensure_ascii=False) + "\n")
    (JOBS_DIR / f"{job['id']}.json").write_text(
        json.dumps(job, ensure_ascii=False, indent=2), encoding="utf-8")

def load_ledger():
    if LEDGER.exists(): return json.loads(LEDGER.read_text(encoding="utf-8"))
    return {}
def quota_check(req):
    """Retourne (ok, utilisés, quota, plan_suggéré). Aucun paiement auto :
    dépassement = proposition de montée en gamme, décision humaine."""
    ledger = load_ledger()
    key = f"{norm(req.get('brand','?'))}|{req['plan']}"
    used = ledger.get(key, 0)
    quota = PLANS[req["plan"]]["videos"]
    if used < quota: return True, used, quota, None
    nxt = PLAN_ORDER[min(PLAN_ORDER.index(req["plan"]) + 1, len(PLAN_ORDER) - 1)]
    return False, used, quota, nxt
def quota_consume(req):
    ledger = load_ledger()
    key = f"{norm(req.get('brand','?'))}|{req['plan']}"
    ledger[key] = ledger.get(key, 0) + 1
    JOBS_DIR.mkdir(parents=True, exist_ok=True)
    LEDGER.write_text(json.dumps(ledger, ensure_ascii=False, indent=2), encoding="utf-8")

# ---------- réponses client FR / AR ----------
def reply(req, kind, **kw):
    fr, ar = req["lang"] == "fr", req["lang"] == "ar"
    plan = PLANS[req["plan"]]
    if kind == "needs_info":
        fields_fr = {"brand": "le nom de ta marque/boutique", "price": "le prix à afficher",
                     "title": "le produit à mettre en avant"}
        fields_ar = {"brand": "اسم علامتك/متجرك", "price": "السعر المراد عرضه",
                     "title": "المنتج المراد إبرازه"}
        if fr: return ("Pour préparer ta vidéo, il me manque : " +
                       ", ".join(fields_fr[m] for m in kw["missing"]) +
                       ". Envoie-moi aussi la photo du produit si tu l'as, je m'occupe du reste.")
        return ("لتحضير الفيديو ينقصني: " + "، ".join(fields_ar[m] for m in kw["missing"]) +
                ". أرسل لي أيضًا صورة المنتج إن توفرت، وأنا أتكفل بالباقي.")
    if kind == "risk":
        if fr: return ("Je ne peux pas lancer cette vidéo telle quelle : " + " ; ".join(kw["flags"]) +
                       ". Reformule sans cette mention, ou un humain va vérifier avant tout rendu.")
        return "لا أستطيع إطلاق هذا الفيديو كما هو: يلزم تحقق بشري أولًا. أعد الصياغة أو انتظر المراجعة."
    if kind == "quota":
        nxt = PLANS[kw["suggested"]]
        if fr: return (f"Quota {plan['label_fr']} atteint ({kw['used']}/{kw['quota']} vidéos). "
                       f"Je te propose {nxt['label_fr']} : {nxt['price_eur_ht']} € HT, {nxt['videos']} vidéos "
                       f"({nxt['period']}). Aucun paiement n'est prélevé automatiquement : confirme-moi et on t'envoie le lien.")
        return (f"بلغت حد باقة {plan['label_ar']} ({kw['used']}/{kw['quota']}). أقترح {nxt['label_ar']}: "
                f"{nxt['price_eur_ht']} € دون ضريبة، {nxt['videos']} فيديو. لا دفع تلقائي: أكّد لي ونرسل لك الرابط.")
    if kind == "miss":
        if fr: return ("Aucun modèle du cache ne correspond assez à ta demande : je prépare un brief de "
                       "génération sur mesure (photo de ton produit + prompt). Rien n'est généré ni payé "
                       "sans ton feu vert. En attendant, je peux aussi adapter le modèle le plus proche : "
                       f"« {kw['closest']} ».")
        return ("لا يوجد نموذج في الذاكرة يطابق طلبك بما يكفي: أجهّز ملف توليد مخصص. لا توليد ولا دفع "
                f"دون موافقتك. يمكنني أيضًا تكييف أقرب نموذج: «{kw['closest']}».")
    if kind == "preview_ready":
        if fr: return (f"Ton aperçu est prêt (modèle « {kw['template_title']} », {req['price']}, "
                       f"format {req['format']}). Vérifie la photo, le prix et le texte : si c'est bon, "
                       "je te livre l'export final. Rien n'est publié automatiquement.")
        return (f"معاينتك جاهزة (نموذج «{kw['template_title']}»، {req['price']}، صيغة {req['format']}). "
                "تحقق من الصورة والسعر والنص: إن كان جيدًا أسلّمك النسخة النهائية. لا نشر تلقائي.")
    if kind == "approved":
        if fr: return "Parfait, export final livré. Tu peux le poster quand tu veux, rien n'a été publié pour toi."
        return "ممتاز، تم تسليم النسخة النهائية. يمكنك نشرها متى شئت، لم يُنشر شيء نيابة عنك."
    return ""

# ---------- rendu (hit cache) ----------
def render(req, template, clip, job_id):
    out = HERE / "exports" / f"manager-{job_id}.mp4"
    out.parent.mkdir(parents=True, exist_ok=True)
    subtitle = req.get("subtitle") or ("Aperçu ShadowX" if req["plan"] == "apercu" else "")
    cmd = [sys.executable, str(HERE / "shadowx.py"), "personalize",
           "--input", str(clip), "--brand", req["brand"],
           "--title", req.get("title") or template.get("title_fr", "Produit"),
           "--price", req["price"], "--color", req["color"],
           "--format", req["format"], "--subtitle", subtitle,
           "--template-id", template["id"],
           "--prompt", template.get("prompt_fr", ""),
           "--out", str(out)]
    if req.get("old_price"): cmd += ["--old-price", req["old_price"]]
    if req.get("photo"): cmd += ["--photo", req["photo"]]
    if req.get("logo"): cmd += ["--logo", req["logo"]]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError(f"rendu échec: {(r.stderr or r.stdout)[-800:]}")
    probe = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,width,height",
         "-show_entries", "format=duration,size", "-of", "json", str(out)],
        capture_output=True, text=True)
    info = json.loads(probe.stdout)
    preview = HERE / "previews" / (out.stem + ".jpg")
    # Aperçu à 3 s : la frame à 1 s tombe souvent dans un fondu (texte fantôme).
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-ss", "3", "-i", str(out),
                    "-frames:v", "1", str(preview)], capture_output=True, text=True)
    return out, (preview if preview.exists() else None), info

def write_miss_brief(req, job_id, closest):
    brief = JOBS_DIR / f"{job_id}-brief-generation.md"
    JOBS_DIR.mkdir(parents=True, exist_ok=True)
    brief.write_text(f"""# Brief génération ShadowX — job {job_id} ({now()})
Demande client ({req['lang']}) : {req['text']}
Marque : {req.get('brand','?')} · Produit : {req.get('title','?')} · Prix : {req.get('price','?')}
Format : {req['format']} · Plan : {req['plan']} ({PLANS[req['plan']]['price_eur_ht']} € HT)
Photo fournie : {req.get('photo') or 'non — à demander au client'}
Modèle cache le plus proche (score insuffisant) : {closest}

## Prompt à générer (miss)
Vidéo verticale {req['format']}, 5-8 s, produit réel du client d'après sa photo,
sans le modifier, fond propre lumineux, mouvement lent, aucun texte incrusté
(logo/prix/texte ajoutés ensuite par CacheX), aucun logo tiers, première image
pleine et lumineuse.

## Routes autorisées (aucun achat automatique)
1. Gemini/Flow, solde existant, prompt + photo de référence.
2. Wan 2.2 Colab gratuit (480p, quota variable).
3. Montage local ffmpeg/PIL sur photos réelles.
Après génération : `shadowx.py ingest <clip> --id <id> --title ... --prompt ...`
puis le clip entre au cache et sert à tous les clients suivants.
""", encoding="utf-8")
    return brief

# ---------- orchestration ----------
def handle(req, do_render=True):
    job = {"id": uuid.uuid4().hex[:8], "created_at": now(), "request": req,
           "status": "received", "template": None, "score": None,
           "reply": "", "export": None, "preview": None, "notes": []}
    flags = risk_flags(req)
    if flags:
        job.update(status="human_review", notes=flags,
                   reply=reply(req, "risk", flags=flags))
        append_queue(job); return job
    miss = missing_info(req)
    if miss:
        job.update(status="needs_info", notes=[f"manque: {', '.join(miss)}"],
                   reply=reply(req, "needs_info", missing=miss))
        append_queue(job); return job
    ok, used, quota, suggested = quota_check(req)
    if not ok:
        job.update(status="waiting_plan_decision",
                   notes=[f"quota {req['plan']} {used}/{quota}, suggéré {suggested}"],
                   reply=reply(req, "quota", used=used, quota=quota, suggested=suggested))
        append_queue(job); return job
    idx = load_index()
    scored = score_templates(req, idx)
    best_score, best = scored[0]
    job["score"] = best_score
    job["candidates"] = [{"id": t["id"], "score": s} for s, t in scored[:3]]
    if best_score < 4:  # miss cache
        brief = write_miss_brief(req, job["id"], best.get("title_fr", best["id"]))
        job.update(status="miss_generation_needed", template=best["id"],
                   notes=[f"score {best_score} < 4, brief: {brief}"],
                   reply=reply(req, "miss", closest=best.get("title_fr", best["id"])))
        append_queue(job); return job
    job["template"] = best["id"]
    clip, clip_kind = resolve_clip(best)
    job["notes"].append(f"hit cache score {best_score}, base {clip_kind}: {clip}")
    if not do_render or clip is None:
        job.update(status="queued", reply=reply(req, "preview_ready",
                   template_title=best.get("title_fr", best["id"])))
        append_queue(job); return job
    out, preview, info = render(req, best, clip, job["id"])
    quota_consume(req)
    job.update(status="preview_ready", export=str(out),
               preview=str(preview) if preview else None, probe=info,
               reply=reply(req, "preview_ready",
                           template_title=best.get("title_fr", best["id"])))
    append_queue(job); return job

def approve(job_id):
    path = JOBS_DIR / f"{job_id}.json"
    if not path.exists(): raise SystemExit(f"job inconnu: {job_id}")
    job = json.loads(path.read_text(encoding="utf-8"))
    if job["status"] != "preview_ready":
        raise SystemExit(f"job {job_id} statut {job['status']} : approbation impossible")
    job["status"] = "delivered"
    job["approved_at"] = now()
    job["reply"] = reply(job["request"], "approved")
    job["notes"].append("approbation humaine ; aucune publication, aucun paiement auto")
    path.write_text(json.dumps(job, ensure_ascii=False, indent=2), encoding="utf-8")
    with QUEUE.open("a", encoding="utf-8") as f:
        f.write(json.dumps({"id": job_id, "event": "delivered", "at": now()},
                           ensure_ascii=False) + "\n")
    return job

def show(job):
    print(json.dumps({k: job.get(k) for k in
          ("id", "status", "template", "score", "export", "preview", "reply", "notes")},
          ensure_ascii=False, indent=2))

def demo():
    print("=== 1) Demande FR, hit cache, rendu réel ===")
    req = parse_request(
        "Bonjour, je veux une vidéo cadeau pour mon collier tennis zircons, "
        "marque MaBoutique, prix 29,99 €, pour les étrennes",
        {"title": "Collier tennis", "plan": "campagne",
         "photo": str(CACHE / "assets/exemple-produit/collier-tennis.webp"),
         "subtitle": "Pour tes étrennes"})
    job = handle(req); show(job)
    print("\n=== 2) Approbation humaine -> livraison ===")
    show(approve(job["id"]))
    print("\n=== 3) Demande AR, informations manquantes ===")
    show(handle(parse_request("أريد فيديو لمنتجي من فضلك", {"plan": "apercu"}), do_render=False))
    print("\n=== 4) Demande hors catalogue, miss cache -> brief ===")
    show(handle(parse_request(
        "Vidéo pour mon cours de surf pour chiens, marque WoufSurf, prix 59,99 €",
        {"title": "Surf pour chiens", "plan": "campagne"}), do_render=False))

def main():
    ap = argparse.ArgumentParser(description="IA gestionnaire ShadowX (local)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("ask"); a.add_argument("text", nargs="?", default="")
    a.add_argument("--json", default=""); a.add_argument("--brand", default="")
    a.add_argument("--title", default=""); a.add_argument("--price", default="")
    a.add_argument("--old-price", default=""); a.add_argument("--photo", default="")
    a.add_argument("--logo", default=""); a.add_argument("--color", default="#7C2D4E")
    a.add_argument("--format", default=""); a.add_argument("--plan", default="apercu")
    a.add_argument("--lang", default=""); a.add_argument("--subtitle", default="")
    a.add_argument("--no-render", action="store_true")
    sub.add_parser("queue")
    apv = sub.add_parser("approve"); apv.add_argument("job_id")
    sub.add_parser("demo")
    args = ap.parse_args()
    if args.cmd == "demo": demo()
    elif args.cmd == "queue":
        if not QUEUE.exists(): print("file vide"); return
        for line in QUEUE.read_text(encoding="utf-8").splitlines():
            j = json.loads(line)
            print(j.get("id"), "|", j.get("status", j.get("event")), "|",
                  j.get("template") or "", "|", (j.get("request") or {}).get("brand", ""))
    elif args.cmd == "approve": show(approve(args.job_id))
    elif args.cmd == "ask":
        fields = {}
        text = args.text
        if args.json:
            data = json.loads(Path(args.json).read_text(encoding="utf-8"))
            text = data.pop("text", text); fields.update(data)
        for k in ("brand", "title", "price", "old_price", "photo", "logo",
                  "color", "format", "plan", "lang", "subtitle"):
            v = getattr(args, k)
            if v: fields[k] = v
        show(handle(parse_request(text, fields), do_render=not args.no_render))

if __name__ == "__main__":
    main()
