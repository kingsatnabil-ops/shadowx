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
recherche sémantique locale TF-IDF + concepts FR/AR/EN, shadowx_semantic.py), pas un LLM branché. Il peut être piloté
par un LLM (Muse) qui lui passe des demandes structurées ; seul, il ne
comprend que ce que ses règles couvrent et demande le reste au client.

Commandes :
  ask "Je veux une vidéo pour mon collier tennis à 24,99 €, marque Hivernia" \
      --photo ../assets/bijoux-etrennes-hivernia/collier-tennis.webp --plan campagne
  ask --json demande.json
  queue                 liste les jobs et leur statut
  approve <job_id>      approbation humaine -> livraison (jamais de publication)
  demo                  démo complète : demande FR hit -> MP4, demande AR, miss
"""
import argparse, json, re, subprocess, sys, unicodedata, uuid
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import shadowx_semantic as sem_mod
import shadowx_tags as tags_mod

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent if HERE.name == "src" else HERE
CACHE = ROOT if HERE.name == "src" else HERE.parent
INDEX = ROOT / "data/index.json"
MANIFEST = CACHE / "clips/manifest.json"
JOBS_DIR = ROOT / "jobs"
QUEUE = JOBS_DIR / "queue.jsonl"
MISSES = ROOT / "data/misses.jsonl"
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


# ---------- routage par intention (correctif 2026-12-23) ----------
# Cause du bug : handle() exigeait marque+prix (missing_info) AVANT tout
# scoring, pour TOUTE demande : une demande musique/nature partait donc en
# needs_info e-commerce alors que les clips existaient en cache. De plus les
# templates nature ingérés n'ont ni keywords ni titre descriptif (prompt_fr
# générique identique) : le scoring ne les voyait pas.
INTENT_LEXICON = {
    "musique_nature": "musique chanson slow jam rnb playlist clip plage crepuscule aube "
                      "nature mer vagues phare medina vieille ville place historique "
                      "fontaine marina port falaises rochers palmiers terrasse jetee "
                      "lanternes bougies coucher soleil paysage ville touristique "
                      "sunset foret instrumental ambiance b-roll nuit romantique "
                      "أغنية موسيقى شاطئ غروب طبيعة مدينة تاريخية",
    "enfants": "enfant enfants leo lila dessin anime histoire comptine ballon parc "
               "أطفال قصة رسوم",
    "methode": "methode skill prompt scene previz diagnostic creature higgsfield "
               "plan de scene references tutoriel etapes diy storyboard",
    "ecommerce": "produit boutique marque prix vente vendre collier bracelet bijou pyjama "
                 "chaussettes bouillotte shop ecommerce promo soldes unboxing",
}
# Descriptions nature : dans l'index (description_fr) via shadowx_tags.
NATURE_LABELS = tags_mod.NATURE_LABELS
def detect_intent(text):
    """Intention dominante par recouvrement lexical ; e-commerce seulement si
    signaux produit/prix/marque, sinon musique_nature/enfants/methode.
    Défaut : ecommerce (flux historique inchangé)."""
    qt = set(tokens(text))
    scores = {k: len(qt & set(tokens(v))) for k, v in INTENT_LEXICON.items()}
    # Signaux e-commerce durs : prix en € ou marque nommée.
    if re.search(r"\d+(?:[.,]\d{1,2})?\s*(?:€|eur)", text or "", re.I): scores["ecommerce"] += 3
    if re.search(r"\b(marque|boutique|brand)\b", norm(text)): scores["ecommerce"] += 2
    best = max(scores, key=lambda k: scores[k])
    return best if scores[best] > 0 else "autre"  # inconnu != e-commerce : pas de marque/prix exigés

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
    req["intent"] = fields.get("intent") or detect_intent(text)
    return req

def risk_flags(req):
    blob = norm(" ".join(str(req.get(k, "")) for k in ("text", "title", "subtitle", "brand")))
    return [msg for pat, msg in RISK_PATTERNS if re.search(pat, blob)]

def missing_info(req):
    miss = []
    if req.get("intent", "ecommerce") == "ecommerce":
        if not req.get("brand"): miss.append("brand")
        if not req.get("price"): miss.append("price")
    if not req.get("title") and len(tokens(req["text"])) < 2: miss.append("title")
    return miss

# ---------- choix template : hit cache ou miss ----------
def template_label(t):
    parent = t.get("parent_template") or ""
    m = re.search(r"nature-(\d{2}[ab])$", parent)
    desc = t.get("description_fr") or (NATURE_LABELS.get(m.group(1), "") if m else "")
    if m and desc:
        return f"Nature {m.group(1)} — {desc} (sans personnage)"
    return t.get("title_fr", t["id"])

HIT_THRESHOLD = sem_mod.HIT_THRESHOLD  # score sémantique 0-100 minimal (hit)

def score_templates_detailed(req, idx):
    """Choix template par recherche sémantique locale (shadowx_semantic :
    TF-IDF + concepts FR/AR/EN + char n-grams, aucun coût/API), complétée
    par les filtres durs existants (tags personnes/moment, filet lexical
    « sans personnage ») et un ajustement d'intention/rôle audio borné.

    Invariant honnêteté : score >= HIT_THRESHOLD <=> clip accepté comme
    pertinent. Un template rejeté sémantiquement (couverture insuffisante,
    générique seul…) est plafonné sous le seuil, l'ajustement d'intention
    ne peut pas le faire passer : pas de clip générique trompeur.
    Retourne [{template, score, cosine, coverage, matched, missing,
    accepted, reason}] trié par score décroissant."""
    cons = tags_mod.constraints_from_query(req["text"])
    intent = req.get("intent", "ecommerce")
    # Marque et prix ne sont pas du contenu visuel : les retirer de la
    # requête sémantique (un nom de marque inconnu du catalogue ne doit
    # pas faire rejeter un clip pertinent, ex. « unboxing, marque TestShop »).
    query_text = req["text"]
    if req.get("brand"):
        query_text = re.sub(re.escape(req["brand"]), " ", query_text, flags=re.I)
    query_text = re.sub(r"\d+(?:[.,]\d+)?\s*(?:€|eur)?", " ", query_text)
    detailed = []
    for r in sem_mod.search(idx, query_text, req.get("title", "")):
        t = r["template"]
        score, accepted, reason = r["score"], r["accepted"], r["reason"]
        # Filtres durs Build : tag connu incompatible = exclu.
        blob = norm(t.get("title_fr", "") + " " + t.get("prompt_fr", ""))
        if not tags_mod.compatible(t.get("tags"), cons) or (
                cons.get("personnes") == 0
                and (t.get("tags") or {}).get("personnes") is None
                and re.search(r"femme|robe rouge|regard direct|chanteuse|silhouette", blob)
                and "sans personnage" not in blob):
            detailed.append({**r, "score": -1, "accepted": False,
                             "reason": "exclu par filtre dur (personnes/moment)"})
            continue
        # Ajustement intention/catégorie/rôle, borné (±15) : départage les
        # pertinents, ne crée jamais une pertinence.
        parent = t.get("parent_template") or ""
        if intent == "musique_nature" and ("nature" in parent or t.get("category") == "musique"):
            score += 3
        if intent == "enfants" and (t.get("category") == "enfant" or "leo" in t["id"]):
            score += 3
        if intent == "methode" and t.get("category") == "methode-prompt":
            score += 3
        if intent == "ecommerce" and t.get("category") == "e-commerce":
            score += 3
        # Un template méthode (prompt) n'est pas un clip servable hors
        # intention méthode : forte pénalité, pas un hit trompeur.
        if intent in ("musique_nature", "enfants", "ecommerce") \
                and t.get("category") == "methode-prompt":
            score -= 15
        role = (t.get("tags") or {}).get("role_audio")
        expected_role = {"musique_nature": "fond-musique", "enfants": "dialogue-enfants",
                         "methode": "aucun", "ecommerce": "voix-off-produit"}.get(intent)
        if expected_role and role and role != expected_role:
            score -= 5
        if req.get("title") and norm(req["title"]) in norm(t.get("title_fr", "")):
            score += 5
        score = round(max(0.0, min(100.0, score)), 1)
        if not accepted:
            score = min(score, HIT_THRESHOLD - 1)
        elif score < HIT_THRESHOLD:
            accepted = False
            reason = f"score ajusté {score:.0f} < seuil {HIT_THRESHOLD:.0f} (intention/rôle)"
        detailed.append({**r, "score": score, "accepted": accepted,
                         "reason": reason})
    detailed.sort(key=lambda d: (-d["score"], -d["cosine"], d["template"]["id"]))
    return detailed

def score_templates(req, idx):
    """Compatibilité ascendante : [(score 0-100, template)] trié.
    Hit <=> score >= HIT_THRESHOLD (ancien seuil lexical >= 4 abandonné)."""
    return [(d["score"], d["template"]) for d in score_templates_detailed(req, idx)]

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
    if kind == "cache_hits":
        lines = "\n".join(f"- {h['label']} (score {h['score']})" for h in kw["hits"])
        if fr: return (f"Trouvé dans le cache ShadowX, coût GPU 0, aucune génération :\n{lines}\n"
                       "Je peux assembler/personnaliser à partir de ces clips. Rien n'est publié sans ton feu vert.")
        return f"وجدت في ذاكرة ShadowX دون توليد:\n{lines}"
    if kind == "no_hit":
        if fr: return ("Aucun clip du cache ne correspond à ta demande : je ne vais pas inventer. "
                       "Options : générer un nouveau clip (brief préparé, rien de payé sans ton feu vert), "
                       f"ou adapter le plus proche : « {kw['closest']} ».")
        return "لا يوجد مقطع مطابق في الذاكرة. يمكن توليد جديد بعد موافقتك."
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

# ---------- journal des miss : un miss alimente le cache (Build) ----------
def log_miss(req, job, idx=None):
    """Enregistre requête/intention/contraintes/tags manquants dans
    data/misses.jsonl. Les trous fréquents deviennent les prochains templates."""
    idx = idx or load_index()
    known = set()
    for t in idx["templates"]:
        known |= set(tokens(" ".join(t.get("keywords", []))))
    missing = sorted(set(tokens(req["text"])) - known)
    entry = {"at": now(), "query": req["text"], "intent": job.get("intent"),
             "status": job.get("status"), "constraints": tags_mod.constraints_from_query(req["text"]),
             "missing_tokens": missing, "best_score": job.get("score"),
             "closest": job.get("template")}
    MISSES.parent.mkdir(parents=True, exist_ok=True)
    with MISSES.open("a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")
    return entry

def gaps_report(top=10):
    """Rapport des trous : intentions, contraintes et tokens manquants fréquents."""
    if not MISSES.exists():
        return {"misses": 0, "par_intention": {}, "tokens_manquants": [],
                "contraintes": {}, "note": "aucun miss journalisé pour l'instant"}
    rows = [json.loads(l) for l in MISSES.read_text(encoding="utf-8").splitlines() if l.strip()]
    tok = Counter(t for r in rows for t in r.get("missing_tokens", []))
    cons = Counter(f"{k}={v}" for r in rows for k, v in (r.get("constraints") or {}).items())
    return {"misses": len(rows),
            "par_intention": dict(Counter(r.get("intent") for r in rows)),
            "tokens_manquants": tok.most_common(top),
            "contraintes": dict(cons),
            "dernieres": [r["query"] for r in rows[-top:]],
            "action": "les trous les plus fréquents = prochains templates à générer "
                      "(1 génération puis réutilisation 0 GPU), ne pas régénérer si un "
                      "clip proche dépasse le seuil"}

# ---------- orchestration ----------
def handle(req, do_render=True, record=True):
    job = {"id": uuid.uuid4().hex[:8], "created_at": now(), "request": req,
           "status": "received", "template": None, "score": None,
           "reply": "", "export": None, "preview": None, "notes": []}
    flags = risk_flags(req)
    if flags:
        job.update(status="human_review", notes=flags,
                   reply=reply(req, "risk", flags=flags))
        (append_queue(job) if record else None); return job
    job["intent"] = req.get("intent", "ecommerce")
    if job["intent"] != "ecommerce":
        idx = load_index()
        detailed = score_templates_detailed(req, idx)
        hits = [{"id": d["template"]["id"], "label": template_label(d["template"]),
                 "score": d["score"], "cosine": d["cosine"],
                 "coverage": d["coverage"], "matched": d["matched"],
                 "preview": d["template"].get("preview"),
                 "duration_s": d["template"].get("duration_s")}
                for d in detailed if d["accepted"]][:5]
        job["candidates"] = [{"id": h["id"], "score": h["score"],
                              "coverage": h["coverage"]} for h in hits]
        if detailed:
            job["semantic"] = {k: detailed[0][k] for k in
                               ("score", "cosine", "coverage", "matched",
                                "missing", "accepted", "reason")}
        job["hits"] = hits
        job["reuse_cost_gpu"] = 0
        if hits:
            job.update(status="cache_hits", template=hits[0]["id"], score=hits[0]["score"],
                       notes=[f"intention {job['intent']}, {len(hits)} hit(s) cache, coût GPU 0, "
                              "aucune marque/prix demandés"],
                       reply=reply(req, "cache_hits", hits=hits))
        else:
            closest = template_label(detailed[0]["template"]) if detailed else "aucun"
            job.update(status="no_hit", score=detailed[0]["score"] if detailed else 0,
                       notes=[f"intention {job['intent']}, aucun hit >= {HIT_THRESHOLD:.0f} "
                              f"({detailed[0]['reason'] if detailed else 'catalogue vide'}), "
                              f"plus proche: {closest}"],
                       reply=reply(req, "no_hit", closest=closest))
            if record: log_miss(req, job, idx)
        (append_queue(job) if record else None); return job
    miss = missing_info(req)
    if miss:
        job.update(status="needs_info", notes=[f"manque: {', '.join(miss)}"],
                   reply=reply(req, "needs_info", missing=miss))
        (append_queue(job) if record else None); return job
    ok, used, quota, suggested = quota_check(req)
    if not ok:
        job.update(status="waiting_plan_decision",
                   notes=[f"quota {req['plan']} {used}/{quota}, suggéré {suggested}"],
                   reply=reply(req, "quota", used=used, quota=quota, suggested=suggested))
        (append_queue(job) if record else None); return job
    idx = load_index()
    detailed = score_templates_detailed(req, idx)
    best_score, best = detailed[0]["score"], detailed[0]["template"]
    job["score"] = best_score
    job["semantic"] = {k: detailed[0][k] for k in
                       ("score", "cosine", "coverage", "matched",
                        "missing", "accepted", "reason")}
    job["candidates"] = [{"id": d["template"]["id"], "score": d["score"],
                          "coverage": d["coverage"], "accepted": d["accepted"]}
                         for d in detailed[:3]]
    if best_score < HIT_THRESHOLD:  # miss cache (rejet honnête)
        brief = write_miss_brief(req, job["id"], best.get("title_fr", best["id"]))
        job.update(status="miss_generation_needed", template=best["id"],
                   notes=[f"score {best_score} < {HIT_THRESHOLD:.0f} ({detailed[0]['reason']}), brief: {brief}"],
                   reply=reply(req, "miss", closest=best.get("title_fr", best["id"])))
        if record: log_miss(req, job, idx)
        (append_queue(job) if record else None); return job
    job["template"] = best["id"]
    clip, clip_kind = resolve_clip(best)
    job["notes"].append(f"hit cache score {best_score}, base {clip_kind}: {clip}")
    if not do_render or clip is None:
        job.update(status="queued", reply=reply(req, "preview_ready",
                   template_title=best.get("title_fr", best["id"])))
        (append_queue(job) if record else None); return job
    out, preview, info = render(req, best, clip, job["id"])
    quota_consume(req)
    job.update(status="preview_ready", export=str(out),
               preview=str(preview) if preview else None, probe=info,
               reply=reply(req, "preview_ready",
                           template_title=best.get("title_fr", best["id"])))
    (append_queue(job) if record else None); return job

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
          ("id", "intent", "status", "template", "score", "hits", "reuse_cost_gpu", "export", "preview", "reply", "notes")},
          ensure_ascii=False, indent=2))

def demo():
    print("=== 1) Demande FR, hit cache, rendu réel ===")
    req = parse_request(
        "Bonjour, je veux une vidéo cadeau pour mon collier tennis zircons, "
        "marque Hivernia, prix 24,99 €, pour les étrennes",
        {"title": "Collier tennis", "plan": "campagne",
         "photo": str(CACHE / "assets/bijoux-etrennes-hivernia/collier-tennis.webp"),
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
    sub.add_parser("gaps")
    apv = sub.add_parser("approve"); apv.add_argument("job_id")
    sub.add_parser("demo")
    args = ap.parse_args()
    if args.cmd == "demo": demo()
    elif args.cmd == "gaps":
        print(json.dumps(gaps_report(), ensure_ascii=False, indent=2))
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
