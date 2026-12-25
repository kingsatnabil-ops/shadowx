#!/usr/bin/env python3
"""ShadowX Métier (2026-12-25) — templates vidéo métier FR/AR + pipeline
bout en bout local : demande -> recherche (cache templates) -> storyboard
-> QC bloquant (shadowx_qc + règles auto-learn) -> manifeste droits
(shadowx_timeline) -> rendu ffmpeg -> hit cache mesuré.

5 métiers : café/restaurant, boutique/e-commerce, immobilier,
salon/beauté, artisan. Chaque template FR et AR respecte par construction
les règles bloquantes, et le QC les revérifie avant tout rendu :
1 seule couche de texte, zones sûres 9:16 (marge basse 320, droite 140),
prix uniquement sur la scène produit, fin >= 3,5 s marque + CTA seule,
grade unique, audio aligné, loudnorm -14 LUFS / TP -1,5.

Aucun asset propriétaire : visuels géométriques générés par PIL (propres),
lit musical synthétisé par ffmpeg (propre), SFX ding ContentSkills (MIT,
voir THIRD_PARTY.md), voix Edge TTS optionnelle (shadowx_voice) déclarée
au manifeste comme commercial INCONNU -> un rendu déclaré « commercial »
est bloqué tant que la voix n'est pas remplacée/licenciée ; les démos
internes passent avec usage="demo-interne". Aucun paiement, aucune
publication, aucun push : 100 % local.
"""
import hashlib, json, re, subprocess, time
from pathlib import Path

from PIL import Image, ImageDraw

from shadowx_pro import cache_key, cache_get, cache_put, file_hash
from shadowx_qc import qc_plan, assert_qc, PRICE_RE
from shadowx_timeline import manifest_entry, check_manifest
from shadowx_voice import _fmt_ass

ROOT = Path(__file__).parent
INDEX = ROOT / "data" / "index.json"
TEMPLATES_DIR = ROOT / "templates-metier"
SFX_DING = ROOT / "assets" / "sfx-contentskills" / "ding.wav"
GRADE = {"id": "warm-unified", "saturation": 1.05, "brightness": 0.0}
MIN_DUR = [2.8, 3.0, 3.2, 3.0, 3.6]          # fin >= 3,5 s (règle QC >= 3)
FONTS = {"fr": "DejaVu Sans", "ar": "Noto Sans Arabic"}

# Scènes : (rôle, visual_tags, texte écran, voix). Slots {brand} {product}
# {price} {benefit} {cta}. Le prix n'existe QUE dans la scène "prix",
# taguée produit ; la fin ne porte que marque + CTA.
VERTICALS = {
 "cafe_restaurant": {
  "label_fr": "Café / restaurant", "label_ar": "مقهى / مطعم",
  "categories": ["restaurant"], "palette": [(38, 22, 12), (92, 52, 24)],
  "keywords": ["cafe", "restaurant", "terrasse", "menu", "plat", "قهوة", "مطعم", "مقهى"],
  "subject_tags": ["cafe", "terrasse", "menu", "tasse", "plat", "restaurant"],
  "defaults": {
   "fr": {"brand": "Café Lumière", "product": "Café crème", "price": "25 DH",
          "benefit": "Des plats frais, servis chauds", "cta": "Venez goûter"},
   "ar": {"brand": "مقهى النور", "product": "قهوة كريمية", "price": "25 درهم",
          "benefit": "أطباق طازجة تقدم ساخنة", "cta": "تعالوا للتذوق"}},
  "scenes": {
   "fr": [("hook", ["cafe", "terrasse"], "{brand}", "Bienvenue chez {brand}."),
          ("benefice", ["plat", "restaurant"], "{benefit}", "{benefit}."),
          ("prix", ["menu", "plat", "produit"], "{product} — {price}",
           "{product}, {price}."),
          ("preuve", ["cafe", "tasse"], "Un moment pour vous",
           "Un moment calme, rien que pour vous."),
          ("fin", ["cafe", "terrasse"], "{brand}\n{cta}", "{brand}. {cta}.")],
   "ar": [("hook", ["cafe", "terrasse"], "{brand}", "مرحبًا بكم في {brand}."),
          ("benefice", ["plat", "restaurant"], "{benefit}", "{benefit}."),
          ("prix", ["menu", "plat", "produit"], "{product} — {price}",
           "{product}، {price}."),
          ("preuve", ["cafe", "tasse"], "لحظة هادئة لكم", "لحظة هادئة لكم وحدكم."),
          ("fin", ["cafe", "terrasse"], "{brand}\n{cta}", "{brand}. {cta}.")]}},
 "boutique_ecommerce": {
  "label_fr": "Boutique / e-commerce", "label_ar": "متجر / تجارة إلكترونية",
  "categories": ["e-commerce"], "palette": [(24, 20, 44), (74, 52, 110)],
  "keywords": ["boutique", "ecommerce", "produit", "vente", "collection", "متجر", "منتج"],
  "subject_tags": ["boutique", "produit", "collection", "vente"],
  "defaults": {
   "fr": {"brand": "Maison Lina", "product": "Sac en cuir", "price": "349 DH",
          "benefit": "Une sélection soignée, prête à offrir",
          "cta": "Commandez en ligne"},
   "ar": {"brand": "متجر لينا", "product": "حقيبة جلدية", "price": "349 درهم",
          "benefit": "تشكيلة مختارة بعناية", "cta": "اطلبوا الآن"}},
  "scenes": {
   "fr": [("hook", ["boutique", "collection"], "{brand}", "Bienvenue chez {brand}."),
          ("benefice", ["collection", "produit"], "{benefit}", "{benefit}."),
          ("prix", ["produit"], "{product} — {price}", "{product}, {price}."),
          ("preuve", ["produit", "collection"], "Qualité vérifiée, envoi soigné",
           "Qualité vérifiée, envoi soigné."),
          ("fin", ["boutique", "produit"], "{brand}\n{cta}", "{brand}. {cta}.")],
   "ar": [("hook", ["boutique", "collection"], "{brand}", "مرحبًا بكم في {brand}."),
          ("benefice", ["collection", "produit"], "{benefit}", "{benefit}."),
          ("prix", ["produit"], "{product} — {price}", "{product}، {price}."),
          ("preuve", ["produit", "collection"], "جودة مضمونة وتوصيل سريع",
           "جودة مضمونة وتوصيل سريع."),
          ("fin", ["boutique", "produit"], "{brand}\n{cta}", "{brand}. {cta}.")]}},
 "immobilier": {
  "label_fr": "Immobilier", "label_ar": "عقارات",
  "categories": ["immobilier"], "palette": [(16, 34, 40), (40, 86, 92)],
  "keywords": ["immobilier", "appartement", "maison", "vente", "location", "عقار", "شقة"],
  "subject_tags": ["immobilier", "appartement", "salon", "cuisine", "visite"],
  "defaults": {
   "fr": {"brand": "Atlas Immobilier", "product": "Appartement 3 pièces",
          "price": "850000 DH", "benefit": "Un salon lumineux, prêt à vivre",
          "cta": "Réservez votre visite"},
   "ar": {"brand": "عقارات الأطلس", "product": "شقة بثلاث غرف",
          "price": "850000 درهم", "benefit": "صالون مضيء جاهز للسكن",
          "cta": "احجزوا زيارتكم"}},
  "scenes": {
   "fr": [("hook", ["immobilier", "appartement"], "{brand}",
           "Bienvenue chez {brand}."),
          ("benefice", ["salon", "appartement"], "{benefit}", "{benefit}."),
          ("prix", ["produit", "appartement"], "{product} — {price}",
           "{product}, {price}."),
          ("preuve", ["cuisine", "appartement"],
           "Cuisine équipée, finitions soignées",
           "Cuisine équipée, finitions soignées."),
          ("fin", ["immobilier", "visite"], "{brand}\n{cta}", "{brand}. {cta}.")],
   "ar": [("hook", ["immobilier", "appartement"], "{brand}",
           "مرحبًا بكم في {brand}."),
          ("benefice", ["salon", "appartement"], "{benefit}", "{benefit}."),
          ("prix", ["produit", "appartement"], "{product} — {price}",
           "{product}، {price}."),
          ("preuve", ["cuisine", "appartement"], "مطبخ مجهز وتشطيبات متقنة",
           "مطبخ مجهز وتشطيبات متقنة."),
          ("fin", ["immobilier", "visite"], "{brand}\n{cta}", "{brand}. {cta}.")]}},
 "salon_beaute": {
  "label_fr": "Salon / beauté", "label_ar": "صالون / تجميل",
  "categories": ["services"], "palette": [(44, 20, 34), (110, 52, 78)],
  "keywords": ["salon", "beaute", "coiffure", "soin", "صالون", "تجميل", "عناية"],
  "subject_tags": ["salon", "beaute", "soin", "coiffure"],
  "defaults": {
   "fr": {"brand": "Salon Jasmin", "product": "Soin du visage", "price": "199 DH",
          "benefit": "Des soins doux, un résultat net",
          "cta": "Prenez rendez-vous"},
   "ar": {"brand": "صالون الياسمين", "product": "عناية بالبشرة", "price": "199 درهم",
          "benefit": "عناية لطيفة ونتيجة واضحة", "cta": "احجزوا موعدكم"}},
  "scenes": {
   "fr": [("hook", ["salon", "beaute"], "{brand}", "Bienvenue chez {brand}."),
          ("benefice", ["soin", "salon"], "{benefit}", "{benefit}."),
          ("prix", ["produit", "soin"], "{product} — {price}",
           "{product}, {price}."),
          ("preuve", ["coiffure", "salon"], "Équipe attentive, hygiène stricte",
           "Équipe attentive, hygiène stricte."),
          ("fin", ["salon", "beaute"], "{brand}\n{cta}", "{brand}. {cta}.")],
   "ar": [("hook", ["salon", "beaute"], "{brand}", "مرحبًا بكم في {brand}."),
          ("benefice", ["soin", "salon"], "{benefit}", "{benefit}."),
          ("prix", ["produit", "soin"], "{product} — {price}",
           "{product}، {price}."),
          ("preuve", ["coiffure", "salon"], "فريق منتبه ونظافة صارمة",
           "فريق منتبه ونظافة صارمة."),
          ("fin", ["salon", "beaute"], "{brand}\n{cta}", "{brand}. {cta}.")]}},
 "artisan": {
  "label_fr": "Artisan", "label_ar": "حرفي",
  "categories": ["e-commerce", "services"], "palette": [(34, 28, 16), (96, 74, 34)],
  "keywords": ["artisan", "atelier", "fait main", "creation", "حرفي", "ورشة", "يدوي"],
  "subject_tags": ["artisan", "atelier", "creation", "produit"],
  "defaults": {
   "fr": {"brand": "Atelier Nour", "product": "Lampe en cuivre",
          "price": "449 DH", "benefit": "Fait main, pièce par pièce",
          "cta": "Commandez la vôtre"},
   "ar": {"brand": "ورشة النور", "product": "مصباح نحاسي", "price": "449 درهم",
          "benefit": "صناعة يدوية قطعة قطعة", "cta": "اطلبوا قطعتكم"}},
  "scenes": {
   "fr": [("hook", ["atelier", "artisan"], "{brand}", "Bienvenue chez {brand}."),
          ("benefice", ["creation", "atelier"], "{benefit}", "{benefit}."),
          ("prix", ["produit", "creation"], "{product} — {price}",
           "{product}, {price}."),
          ("preuve", ["artisan", "creation"],
           "Savoir-faire local, finition soignée",
           "Savoir-faire local, finition soignée."),
          ("fin", ["atelier", "artisan"], "{brand}\n{cta}", "{brand}. {cta}.")],
   "ar": [("hook", ["atelier", "artisan"], "{brand}", "مرحبًا بكم في {brand}."),
          ("benefice", ["creation", "atelier"], "{benefit}", "{benefit}."),
          ("prix", ["produit", "creation"], "{product} — {price}",
           "{product}، {price}."),
          ("preuve", ["artisan", "creation"], "خبرة محلية وتشطيب متقن",
           "خبرة محلية وتشطيب متقن."),
          ("fin", ["atelier", "artisan"], "{brand}\n{cta}", "{brand}. {cta}.")]}},
}

# ---------------------------------------------------------------- demande --
_PRICE_TXT = re.compile(r"(\d[\d\s]{0,9}\s*(?:DH|dirhams?|€|درهم))", re.I)

def _norm(text):
    import unicodedata
    return "".join(c for c in unicodedata.normalize("NFKD", (text or "").lower())
                   if not unicodedata.combining(c))

def detect_vertical(text):
    t = _norm(text)
    best, score = None, 0
    for vid, v in VERTICALS.items():
        s = sum(1 for k in v["keywords"] if k in t)
        if s > score:
            best, score = vid, s
    return best

def parse_request(text, lang=None, vertical=None):
    """Demande libre FR/AR -> requête structurée (défauts du métier pour les
    slots absents ; le prix lu dans le texte prime). Jamais de prix inventé
    hors défaut de démo explicite : `price_source` le dit."""
    lang = lang or ("ar" if re.search(r"[\u0600-\u06FF]", text or "") else "fr")
    vertical = vertical or detect_vertical(text)
    if vertical not in VERTICALS:
        raise ValueError(f"métier non reconnu dans la demande: {text!r} "
                         f"(connus: {sorted(VERTICALS)})")
    req = {"vertical": vertical, "lang": lang,
           **VERTICALS[vertical]["defaults"][lang], "price_source": "defaut-demo"}
    m = _PRICE_TXT.search(text or "")
    if m:
        req["price"] = re.sub(r"\s+", " ", m.group(1)).strip()
        req["price_source"] = "demande"
    req["demande"] = text
    return req

def normalize_request(req):
    if isinstance(req, str):
        req = parse_request(req)
    req = dict(req)
    v, lang = req.get("vertical"), req.get("lang", "fr")
    if v not in VERTICALS:
        raise ValueError(f"vertical inconnu: {v!r}")
    if lang not in ("fr", "ar"):
        raise ValueError(f"langue non supportée: {lang!r} (fr/ar)")
    for k, val in VERTICALS[v]["defaults"][lang].items():
        req.setdefault(k, val)
    req.setdefault("usage", "demo-interne")
    return req

# --------------------------------------------------------------- recherche --
def search_templates(vertical, query="", limit=5):
    """Recherche dans le cache local (data/index.json, 120 templates) :
    catégorie du métier + recouvrement de mots-clés. Ce sont des templates
    prompts du cache, pas des clips clients : le statut est rapporté tel quel."""
    v = VERTICALS[vertical]
    words = {w.lower() for w in re.findall(r"[\w\u0600-\u06FF]+", query or "")}
    words |= {k.lower() for k in v["keywords"]}
    idx = json.loads(INDEX.read_text(encoding="utf-8"))
    scored = []
    for t in idx.get("templates", []):
        kw = {k.lower() for k in t.get("keywords", [])}
        score = 3 * (t.get("category") in v["categories"]) + len(words & kw)
        if score:
            scored.append({"id": t["id"], "category": t.get("category"),
                           "score": score, "status": t.get("status"),
                           "title_fr": t.get("title_fr")})
    return sorted(scored, key=lambda x: -x["score"])[:limit]

# -------------------------------------------------------------- storyboard --
def build_scenes(req, durations=None):
    v = VERTICALS[req["vertical"]]
    durs = durations or MIN_DUR
    scenes, t = [], 0.0
    for (role, tags, text, voice), dur in zip(v["scenes"][req["lang"]], durs):
        scenes.append({"role": role, "start": round(t, 2), "dur": round(dur, 2),
                       "visual_tags": list(tags), "layer": "caption",
                       "text": text.format(**req), "voice": voice.format(**req)})
        t = round(t + dur, 2)
    return scenes

def build_plan(req, scenes, voice_end=None):
    total = round(sum(s["dur"] for s in scenes), 2)
    font = FONTS[req["lang"]]
    return {"vertical": req["vertical"],
            "subject_tags": VERTICALS[req["vertical"]]["subject_tags"],
            "brand": req["brand"], "scenes": scenes,
            "styles": [{"font": font, "size": 64, "color": c, "outline": 2,
                        "margin_l": 60, "margin_r": 140, "margin_v": 320,
                        "alignment": 2}
                       for c in ("&H00FFFFFF", "&H0040C8FF")],
            "grade": dict(GRADE), "audio_dur": total, "video_dur": total,
            "voice_end": round(voice_end if voice_end is not None
                               else total - 0.6, 2),
            "loudnorm": {"I": -14, "TP": -1.5}}

def build_storyboard(req, durations=None, voice_end=None):
    if req["vertical"] == "boutique_ecommerce":
        # v2 (retour ChatGPT 4/10) : vraie photo obligatoire, slot vide
        # bloqué par le QC commerce — plus de carte géométrique produit.
        import shadowx_boutique
        return shadowx_boutique.build_storyboard(req, durations, voice_end)
    scenes = build_scenes(req, durations)
    plan = build_plan(req, scenes, voice_end)
    errs = qc_plan(plan)          # QC bloquant + règles auto-learn apprises
    if errs:
        raise ValueError("QC ShadowX bloquant:\n- " + "\n- ".join(errs))
    return {"title": f"{req['brand']} — {VERTICALS[req['vertical']]['label_fr']}",
            "vertical": req["vertical"], "lang": req["lang"],
            "duration_s": plan["video_dur"], "approved": True,
            "scenes": scenes, "plan": plan, "qc_errors": []}

# ----------------------------------------------------------------- droits --
def build_manifest(req, voice_provider="edge-tts"):
    """Manifeste droits par asset (règle du mix shadowx_timeline).
    Voix Edge = commercial inconnu (None) : bloque l'usage commercial,
    passe en démo interne déclarée. `voice_provider='propre'` si la voix
    est enregistrée/licenciée par l'utilisateur."""
    voice_commercial = True if voice_provider == "propre" else None
    assets = [
        manifest_entry("visuels-metier", "image", "générés PIL ShadowX",
                       "propre ShadowX (code MIT)", True),
        manifest_entry("lit-musical", "audio", "synthèse ffmpeg ShadowX",
                       "propre ShadowX (code MIT)", True),
        manifest_entry("sfx-ding", "audio", "ContentSkills (Blotato)",
                       "MIT", True, path=SFX_DING if SFX_DING.exists() else None,
                       attribution="ContentSkills MIT, voir THIRD_PARTY.md"),
        manifest_entry("voix-off", "audio", voice_provider,
                       "propre/licenciée" if voice_commercial
                       else "service TTS gratuit, CGU à vérifier",
                       voice_commercial),
        manifest_entry("texte-marque", "texte", "fourni par la demande",
                       "déclaré par l'utilisateur", True),
    ]
    verdict = check_manifest({"assets": assets}, usage=req.get("usage", "demo-interne"))
    return {"assets": assets, "verdict": verdict}

# ----------------------------------------------------------------- visuels --
def _card(vertical, role, size, seed):
    """Carte visuelle propre : dégradé palette métier + motif géométrique
    par rôle, aucun texte dans l'image (l'ASS est la seule couche)."""
    w, h = size
    top, bottom = VERTICALS[vertical]["palette"]
    im = Image.new("RGB", size)
    d = ImageDraw.Draw(im)
    for y in range(h):
        u = y / max(h - 1, 1)
        d.line([(0, y), (w, y)],
               fill=tuple(int(top[i] + (bottom[i] - top[i]) * u) for i in range(3)))
    gold, cream = (255, 200, 64), (250, 243, 230)
    cx, cy = w // 2, int(h * 0.40)
    r = int(w * 0.30)
    if role == "prix":      # carte produit crème, bord doré (prix dessus en ASS)
        d.rounded_rectangle([int(w*.13), int(h*.24), int(w*.87), int(h*.58)],
                            int(w*.05), fill=cream, outline=gold, width=max(3, w//180))
        d.ellipse([cx-r//2, cy-r//2, cx+r//2, cy+r//2], outline=gold,
                  width=max(3, w//160))
        d.line([int(w*.32), int(h*.52), int(w*.68), int(h*.52)], fill=gold,
               width=max(3, w//180))
    elif role == "fin":
        d.line([int(w*.36), int(h*.34), int(w*.64), int(h*.34)], fill=gold,
               width=max(3, w//180))
        d.ellipse([cx-r//3, cy-r//3, cx+r//3, cy+r//3], outline=cream,
                  width=max(2, w//220))
    else:
        for i in range(3):  # arches concentriques décalées selon la scène
            rr = r - i * int(w * 0.07)
            d.arc([cx-rr, cy-rr, cx+rr, cy+rr], 180 + seed * 20, 360 + seed * 20,
                  fill=gold if i == 0 else cream, width=max(2, w//200))
        d.ellipse([cx-8, cy-8, cx+8, cy+8], fill=gold)
    return im

def _ass(req, scenes, size):
    w, h = size
    k = h / 1920
    head = ("[Script Info]\nScriptType: v4.00+\n"
            f"PlayResX: {w}\nPlayResY: {h}\n\n[V4+ Styles]\n"
            "Format: Name,Fontname,Fontsize,PrimaryColour,OutlineColour,"
            "BackColour,Bold,Alignment,MarginL,MarginR,MarginV,BorderStyle,"
            "Outline,Shadow\n"
            f"Style: SX,{FONTS[req['lang']]},{int(64*k)},&H00FFFFFF,&H00000000,"
            f"&H80000000,-1,2,{int(60*k)},{int(140*k)},{int(320*k)},3,2,0\n"
            f"Style: Prix,{FONTS[req['lang']]},{int(64*k)},&H0040C8FF,&H00000000,"
            f"&H80000000,-1,2,{int(60*k)},{int(140*k)},{int(320*k)},3,2,0\n"
            "\n[Events]\nFormat: Layer,Start,End,Style,Text\n")
    ev = []
    for s in scenes:        # 1 événement par scène = 1 seule couche visible
        txt = s["text"].replace("\n", "\\N")
        if s["role"] in ("prix", "fin"):
            txt = "{\\an5}" + txt
        ev.append(f"Dialogue: 0,{_fmt_ass(s['start']+0.15)},"
                  f"{_fmt_ass(s['start']+s['dur']-0.15)},"
                  f"{'Prix' if s['role']=='prix' else 'SX'},{txt}")
    return head + "\n".join(ev) + "\n"

def _probe_dur(p):
    return float(subprocess.check_output(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "csv=p=0", str(p)]))

def _default_voice(text, lang, path):
    from shadowx_voice import synthesize
    for attempt in range(3):        # Edge TTS timeoute parfois (vu 25 déc.)
        try:
            return synthesize(text, lang, path)["duration_s"]
        except Exception:
            Path(path).unlink(missing_ok=True)
            if attempt == 2:
                raise
            time.sleep(5)

# ------------------------------------------------------------------- rendu --
def render(req, out_dir, voice_fn=None, size=(1080, 1920), min_dur=None):
    """Rendu complet avec cache déterministe : 2e appel identique = hit.
    QC + manifeste vérifiés AVANT le cache comme avant le rendu."""
    req = normalize_request(req)
    if req["vertical"] == "boutique_ecommerce":
        import shadowx_boutique
        return shadowx_boutique.render(req, out_dir, voice_fn, size, min_dur)
    out_dir = Path(out_dir); out_dir.mkdir(parents=True, exist_ok=True)
    t0 = time.time(); steps = {}
    voice_fn = voice_fn or _default_voice
    voice_provider = "propre" if voice_fn is not _default_voice else "edge-tts"

    t = time.time()
    found = search_templates(req["vertical"], req.get("demande", ""))
    steps["recherche_s"] = round(time.time() - t, 3)

    t = time.time()
    sb = build_storyboard(req, durations=min_dur)   # QC bloquant inclus
    steps["storyboard_qc_s"] = round(time.time() - t, 3)

    manifest = build_manifest(req, voice_provider)
    if not manifest["verdict"]["allowed"]:
        raise ValueError("Manifeste droits bloquant: "
                         + "; ".join(manifest["verdict"]["problems"]))

    # Voix par scène, cachées par contenu dans out_dir.
    t = time.time(); voices, vdurs = [], []
    for i, s in enumerate(sb["scenes"]):
        h = hashlib.sha256(f"{req['lang']}|{s['voice']}".encode()).hexdigest()[:10]
        mp3 = out_dir / f"voix-{req['lang']}-{i+1}-{h}.mp3"
        if mp3.exists() and mp3.stat().st_size > 1000:
            vd = _probe_dur(mp3)
        else:
            voice_fn(s["voice"], req["lang"], mp3)
            if not mp3.exists():
                raise RuntimeError(f"voix non générée: {mp3}")
            # Durée TOUJOURS mesurée au ffprobe : la durée TTS déclarée
            # (fin du dernier mot) != durée fichier, sinon le 2e appel
            # recalcule un plan différent et rate le hit (vu 25 déc.).
            vd = _probe_dur(mp3)
        voices.append(mp3); vdurs.append(vd)
    steps["voix_s"] = round(time.time() - t, 3)

    base = min_dur or MIN_DUR
    durs = [round(max(base[i], vdurs[i] + 0.8), 2) for i in range(5)]
    scenes = build_scenes(req, durs)
    total = round(sum(durs), 2)
    voice_end = round(scenes[-1]["start"] + 0.3 + vdurs[-1], 2)
    plan = build_plan(req, scenes, voice_end)
    assert_qc(plan)                       # re-QC sur durées réelles
    sb = {**sb, "scenes": scenes, "plan": plan, "duration_s": total}

    out = out_dir / f"metier-{req['vertical']}-{req['lang']}-9x16.mp4"
    key = cache_key("metier-v1",
                    hashlib.sha256(json.dumps(req, sort_keys=True,
                        ensure_ascii=False).encode()).hexdigest(),
                    {"plan": plan, "size": size,
                     "voices": [file_hash(v) for v in voices]})
    t = time.time()
    hit = cache_get(key, ".mp4")
    if hit:
        out.write_bytes(hit.read_bytes())
        cache = {"status": "hit", "key": key[:12],
                 "time_s": round(time.time() - t, 3)}
    else:
        _render_ffmpeg(req, scenes, voices, total, out_dir, out, size)
        cache_put(key, ".mp4", out)
        cache = {"status": "miss->stored", "key": key[:12],
                 "time_s": round(time.time() - t, 2)}
    steps["rendu_ou_hit_s"] = cache["time_s"]

    report = {"request": req, "recherche": found, "storyboard": sb,
              "manifest": manifest, "cache": cache, "steps": steps,
              "total_s": total, "voice_end": voice_end, "out": str(out),
              "wall_s": round(time.time() - t0, 2)}
    report["verification"] = verify_video(out, out_dir, scenes, total)
    (out_dir / "storyboard.json").write_text(
        json.dumps(sb, ensure_ascii=False, indent=1), encoding="utf-8")
    (out_dir / "manifeste.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")
    (out_dir / "rapport.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    return report

def _render_ffmpeg(req, scenes, voices, total, out_dir, out, size):
    w, h = size
    cards = []
    for i, s in enumerate(scenes):
        p = out_dir / f"carte-{i+1}-{s['role']}.jpg"
        _card(req["vertical"], s["role"], size, i).save(p, quality=92)
        cards.append(p)
    bed = out_dir / "lit-musical.wav"
    if not bed.exists():    # lit propre synthétisé, aucun asset tiers
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i",
                        "aevalsrc=0.10*sin(2*PI*220*t)+0.07*sin(2*PI*277*t)"
                        "+0.05*sin(2*PI*330*t):s=48000:d=40",
                        "-af", "lowpass=f=900,volume=0.5", str(bed)], check=True)
    ass = out_dir / f"metier-{req['lang']}.ass"
    ass.write_text(_ass(req, scenes, size), encoding="utf-8")
    inputs, filt = [], []
    for p in cards:
        inputs += ["-i", str(p)]
    inputs += ["-i", str(bed)]                       # index 5
    ding_idx = None
    if SFX_DING.exists():
        inputs += ["-i", str(SFX_DING)]; ding_idx = 6
    n = 7 if ding_idx else 6
    for i, s in enumerate(scenes):                   # zoompan 1 image, sans -loop
        frames = int((s["dur"] + 0.4) * 30)
        filt.append(f"[{i}:v]scale={int(w*1.2)}:{int(h*1.2)},"
                    f"zoompan=z='1+0.08*on/{frames}':d={frames}:"
                    f"x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':"
                    f"s={w}x{h}:fps=30,"
                    f"eq=saturation=1.05:brightness=0.0:contrast=1.02,"
                    f"colorbalance=rs=0.04:bs=-0.04[v{i}]")
    label, acc = "v0", scenes[0]["dur"]
    for i in range(1, 5):
        filt.append(f"[{label}][v{i}]xfade=transition=fade:duration=0.4:"
                    f"offset={acc-0.4:.2f}[x{i}]")
        label, acc = f"x{i}", acc + scenes[i]["dur"]
    filt.append(f"[{label}]trim=0:{total},setpts=PTS-STARTPTS,ass={ass}[vout]")
    vlabels = []
    for s, v in zip(scenes, voices):
        inputs += ["-i", str(v)]
        d = int((s["start"] + 0.3) * 1000)
        filt.append(f"[{n}:a]aresample=48000,adelay={d}|{d}[vv{n}]")
        vlabels.append(f"[vv{n}]"); n += 1
    filt.append("".join(vlabels) + f"amix=inputs=5:duration=longest:normalize=0[voix]")
    filt.append(f"[5:a]atrim=0:{total},asetpts=PTS-STARTPTS,volume=0.16,"
                f"aresample=48000,pan=stereo|c0=c0|c1=c0[mus]")
    mix_in, mix_n = "[mus][voix]", 2
    if ding_idx:
        d = int(scenes[2]["start"] * 1000)           # ding sur la scène prix
        filt.append(f"[{ding_idx}:a]aresample=48000,adelay={d}|{d},"
                    f"volume=-18dB[ding]")
        mix_in, mix_n = "[mus][voix][ding]", 3
    filt.append(f"{mix_in}amix=inputs={mix_n}:duration=longest:normalize=0,"
                f"apad=whole_dur={total},atrim=0:{total},"
                f"loudnorm=I=-14:TP=-1.5:LRA=11,aresample=48000[aout]")
    subprocess.run(["ffmpeg", "-v", "error", "-y", *inputs,
                    "-filter_complex", ";".join(filt),
                    "-map", "[vout]", "-map", "[aout]", "-t", str(total),
                    "-r", "30", "-c:v", "libx264", "-crf", "19",
                    "-preset", "veryfast", "-x264-params", "subme=1", "-pix_fmt", "yuv420p",
                    "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
                    "-movflags", "+faststart", str(out)], check=True)

def verify_video(out, out_dir, scenes, total):
    """Vérification mesurée : flux, écart A/V, loudness, silences, frames."""
    probe = json.loads(subprocess.check_output(
        ["ffprobe", "-v", "error", "-show_entries",
         "stream=codec_type,width,height,r_frame_rate,duration,sample_rate",
         "-of", "json", str(out)]))["streams"]
    vid = [s for s in probe if s["codec_type"] == "video"][0]
    aud = [s for s in probe if s["codec_type"] == "audio"][0]
    vd, ad = float(vid["duration"]), float(aud["duration"])
    loud = subprocess.run(["ffmpeg", "-i", str(out), "-af",
        "loudnorm=I=-14:TP=-1.5:LRA=11:print_format=json", "-f", "null", "-"],
        capture_output=True, text=True).stderr
    lj = json.loads(loud[loud.rindex("{"):loud.rindex("}") + 1])
    sil = subprocess.run(["ffmpeg", "-i", str(out), "-af",
        "silencedetect=noise=-50dB:d=2", "-f", "null", "-"],
        capture_output=True, text=True).stderr
    frames = []
    for name, tt in (("ouverture", 1.2), ("prix", scenes[2]["start"] + 1.2),
                     ("fin", total - 1.5)):
        p = Path(out_dir) / f"frame-{name}.jpg"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", str(tt),
                        "-i", str(out), "-frames:v", "1", str(p)], check=True)
        im = Image.open(p).convert("L")
        frames.append({"name": name, "t": round(tt, 2), "path": str(p),
                       "mean_luma": round(sum(im.getdata()) / (im.width * im.height), 1)})
    ver = {"width": vid["width"], "height": vid["height"],
           "video_dur": vd, "audio_dur": ad, "ecart_av_s": round(abs(vd - ad), 3),
           "loudness_LUFS": float(lj["input_i"]), "TP": float(lj["input_tp"]),
           "silence_2s": "silence_start" in sil, "frames": frames,
           "size": Path(out).stat().st_size}
    assert ver["ecart_av_s"] <= 0.10, ver
    assert -16.5 <= ver["loudness_LUFS"] <= -12.0, ver
    assert not ver["silence_2s"], ver
    assert all(f["mean_luma"] > 8 for f in frames), frames
    return ver

# --------------------------------------------------------------------- e2e --
def run_e2e(req, out_dir, voice_fn=None, size=(1080, 1920), min_dur=None):
    """Demande -> recherche -> storyboard -> QC -> manifeste -> rendu -> hit.
    Le 2e rendu identique doit être un hit cache mesuré."""
    first = render(req, out_dir, voice_fn, size, min_dur)
    second = render(req, out_dir, voice_fn, size, min_dur)
    assert second["cache"]["status"] == "hit", second["cache"]
    report = {"first": first, "second_cache": second["cache"],
              "second_wall_s": second["wall_s"],
              "hit_speedup_x": round(first["cache"]["time_s"] /
                                     max(second["cache"]["time_s"], 0.001), 1)
              if first["cache"]["status"] != "hit" else None}
    (Path(out_dir) / "rapport-e2e.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    return report

def write_templates():
    TEMPLATES_DIR.mkdir(exist_ok=True)
    out = []
    for vid, v in VERTICALS.items():
        doc = {"id": f"metier-{vid}", "vertical": vid,
               "label_fr": v["label_fr"], "label_ar": v["label_ar"],
               "subject_tags": v["subject_tags"], "categories_cache": v["categories"],
               "slots": ["brand", "product", "price", "benefit", "cta"],
               "regles_qc": ["1 couche texte", "zones sures marginV320/marginR140",
                             "prix sur scene produit uniquement",
                             "fin >=3.5s marque+CTA seule",
                             "manifeste droits bloquant", "auto-learn applique"],
               "defaults": v["defaults"],
               "scenes": {lang: [{"role": r, "visual_tags": tags,
                                  "text": text, "voice": voice}
                                 for r, tags, text, voice in v["scenes"][lang]]
                          for lang in ("fr", "ar")}}
        p = TEMPLATES_DIR / f"{vid}.json"
        p.write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")
        out.append(str(p))
    return out

if __name__ == "__main__":
    import argparse
    p = argparse.ArgumentParser(description="ShadowX templates métier FR/AR")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("templates")
    sub.add_parser("list")
    d = sub.add_parser("demo")
    d.add_argument("--vertical", required=True, choices=sorted(VERTICALS))
    d.add_argument("--lang", default="fr", choices=["fr", "ar"])
    d.add_argument("--out", required=True)
    d.add_argument("--demande", default="")
    a = p.parse_args()
    if a.cmd == "templates":
        print("\n".join(write_templates()))
    elif a.cmd == "list":
        for vid, v in VERTICALS.items():
            print(vid, "|", v["label_fr"], "|", v["label_ar"],
                  "| recherche:", [r["id"] for r in search_templates(vid, "", 3)])
    else:
        req = {"vertical": a.vertical, "lang": a.lang, "demande": a.demande}
        rep = run_e2e(req, a.out)
        f = rep["first"]
        print(json.dumps({"out": f["out"], "total_s": f["total_s"],
                          "cache1": f["cache"], "cache2": rep["second_cache"],
                          "steps": f["steps"], "verification": f["verification"],
                          "recherche": f["recherche"]},
                         ensure_ascii=False, indent=1))
