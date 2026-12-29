#!/usr/bin/env python3
"""ShadowX — style قردوش / قردوشة (26 déc. 2026, ordre Nabil).

Singes anthropomorphes ORIGINAUX, tenues contrastées, lieu marocain
lisible en une image, demande concrète dès la seconde 0, condition
absurde en 2 temps, chute propre qui boucle sur la demande.
Dialogue darija, sous-titres arabes EXACTS (= voix, mot pour mot).

Anti-copie : seuls les principes généraux du format court sont repris
(duo contrasté, répliques courtes, retournement). Personnages,
tenues, lieux, dialogues et chutes ci-dessous sont originaux ; le
QC bloque vulgarité, moquerie religieuse et les gags/dialogues des
vidéos TikTok de référence (réveil prière + retournement polygamie).
Rien publié, aucun achat.
"""
import re

STYLE_ID = "qardouch"
ROLES = ["demande", "refus", "condition-1", "condition-2",
         "chute-boucle"]

CHARACTERS = [
    {"id": "kardouch", "name": "قردوش", "genre": "neutre",
     "tenue": "singe, hoodie marron, sourire espiègle",
     "voice": "ar-MA-JamalNeural", "role": "espiègle, négocie tout",
     "cache_style": "sketch-qardouch-singe",
     "requires_cache_face": False},
    {"id": "qardoucha", "name": "قردوشة", "genre": "femme",
     "tenue": "singe, hijab et abaya noirs brodés doré, posture "
              "d'autorité bienveillante",
     "voice": "ar-MA-MounaNeural", "role": "sérieuse, pose la demande",
     "cache_style": "sketch-qardouch-singe",
     # Pas encore de visage GO propre dans le cache : jamais nommée
     # en caption sur l'image d'un autre (règle caption mensongère).
     "requires_cache_face": True},
]

# Lieux marocains lisibles en une fraction de seconde.
LOCATIONS = {
    "chambre-aube": {
        "label": "chambre marocaine à l'aube",
        "tags": ["chambre", "zellige", "lit", "lampe"],
        "decor": "Moroccan bedroom at dawn, geometric zellige "
                 "headboard, white bedding, warm bedside lamp, "
                 "soft blue dawn light at the window"},
    "cafe": {
        "label": "café marocain le matin",
        "tags": ["cafe", "zellige", "table", "the"],
        "decor": "small Moroccan café in the morning, zellige "
                 "counter, round metal table, mint tea glasses, "
                 "warm window light"},
}

# Épisodes originaux : (locuteur, réplique darija = sous-titre exact).
# Structure imposée : demande concrète -> refus -> condition absurde
# temps 1 -> condition temps 2 -> chute propre en boucle (la chute
# renvoie au mot de la demande, même cadrage qu'à l'ouverture).
EPISODES = {
    "chambre-aube": {
        "location": "chambre-aube",
        "demande_concrete": "se lever chercher le pain",
        "lines": [
            ("قردوشة", "قردوش، نوض دابا، خاصنا نجيبو الخبز قبل ما يسالي"),
            ("قردوش", "نزيد غير خمسة دقايق، المخدة شاداني"),
            ("قردوشة", "واخا، بشرط تقول للمخدة بسلامة قدامي"),
            ("قردوش", "وإلا قالت ليا بقى، غادي نبقى"),
            ("قردوشة", "المخدة ما كتهضرش يا قردوش، نوض جيب الخبز"),
        ]},
    "cafe": {
        "location": "cafe",
        "demande_concrete": "payer son café",
        "lines": [
            ("قردوشة", "قردوش، خلص القهوة ديالك دابا"),
            ("قردوش", "خلصي نتي، أنا ضيف عند الكرسي"),
            ("قردوشة", "بشرط تطلب من الكرسي يعطيك خمسة دراهم"),
            ("قردوش", "وإلا سكت، هو اللي غادي يخلص"),
            ("قردوشة", "الكرسي ساكت، إذن خلص قهوتك"),
        ]},
}

# --- QC bloquant : vulgarité / copie TikTok / moquerie religieuse ---
VULGAR_RE = re.compile(
    r"(حمار|كلب|غبي|مكلخ|حمق|ولد الحرام|بنت الحرام|قحبة|زامل|"
    r"سير تقود|الله يلعنك|تبا لك|خرا|زبي|قحب|"
    r"\b(merde|putain|connard|encul\w*|salope|batard|bâtard)\b)", re.I)
# Gags des vidéos de référence : jamais repris, même reformulés.
COPY_RE = re.compile(
    r"(أربع نساء|اربعة نساء|أربعة ديال العيالات|يتزوج أربعة|"
    r"تزوج أربعة|الزواج بأربع|صلاة الفجر|نوض تصلي|قوم صلي|"
    r"poppopplanet|pop pop planet)", re.I)
RELIGIOUS_MOCKERY_RE = re.compile(
    r"(الصلاة غير لعب|الدين غير ضحك|moquerie religieuse|"
    r"ridiculise (la )?priere)", re.I)
BANNED_CAPTION_RE = re.compile(r"\b(tkchab|t9chab|lmdamma|mdamma|"
                               r"kardouch|qardouch)\b", re.I)


def _arabic_ratio(text):
    letters = [c for c in text if c.isalpha()]
    if not letters:
        return 0.0
    return sum("\u0600" <= c <= "\u06ff" for c in letters) / len(letters)


def qc_dialogue(lines):
    """lines = [(locuteur, réplique)] ou scènes dict. Erreurs bloquantes."""
    errs = []
    pairs = []
    for item in lines or []:
        if isinstance(item, dict):
            pairs.append((str(item.get("speaker") or ""),
                          str(item.get("voice") or "")))
        else:
            pairs.append((str(item[0]), str(item[1])))
    if len(pairs) != len(ROLES):
        errs.append(f"qardouch structure: {len(pairs)} répliques "
                    f"!= {len(ROLES)} (demande/refus/condition x2/chute)")
        return errs
    speakers = [s for s, _ in pairs]
    if speakers != ["قردوشة", "قردوش", "قردوشة", "قردوش", "قردوشة"]:
        errs.append(f"qardouch locuteurs: alternance قردوشة/قردوش "
                    f"imposée, reçu {speakers}")
    for i, (_, line) in enumerate(pairs):
        if not line.strip():
            errs.append(f"qardouch réplique {i} vide")
            continue
        if _arabic_ratio(line) < 0.8:
            errs.append(f"qardouch darija: réplique {i} < 80 % arabe "
                        f"(sous-titre arabe exact requis)")
        if not (3 <= len(line.split()) <= 12):
            errs.append(f"qardouch rythme: réplique {i} "
                        f"{len(line.split())} mots hors 3-12")
        if VULGAR_RE.search(line):
            errs.append(f"qardouch vulgarité bloquée réplique {i}")
        if COPY_RE.search(line):
            errs.append(f"qardouch copie TikTok bloquée réplique {i} "
                        f"(gag de référence interdit)")
        if RELIGIOUS_MOCKERY_RE.search(line):
            errs.append(f"qardouch moquerie religieuse bloquée {i}")
    # Condition absurde en 2 temps : marqueurs explicites.
    if "بشرط" not in pairs[2][1]:
        errs.append("qardouch condition-1: « بشرط » requis (temps 1)")
    if "وإلا" not in pairs[3][1]:
        errs.append("qardouch condition-2: « وإلا » requis (temps 2)")
    # Chute propre en boucle : renvoie à un mot de la demande.
    def _root(w):
        w = w.strip("،.!؟")
        return w[2:] if w.startswith("ال") else w
    _names = {"قردوش", "قردوشة"}
    demande_words = {_root(w) for w in pairs[0][1].split()
                     if len(_root(w)) >= 3 and _root(w) not in _names}
    chute_words = {_root(w) for w in pairs[4][1].split()
                   if _root(w) not in _names}
    # Racine partagée (الخبز, القهوة -> قهوتك) acceptée.
    loop = any(d.startswith(c[:3]) or c.startswith(d[:3])
               for d in demande_words for c in chute_words if len(c) >= 3)
    if not loop:
        errs.append("qardouch chute-boucle: la chute doit renvoyer "
                    "à la demande (mot commun)")
    return errs


def qc_qardouch(plan):
    """QC bloquant du plan style qardouch (appelé par shadowx_qc)."""
    p = "style qardouch"
    errs = []
    st = plan.get("style") if isinstance(plan.get("style"), dict) else {}
    scenes = [s if isinstance(s, dict) else {}
              for s in plan.get("scenes") or []]
    roles = [s.get("role") for s in scenes]
    if roles != ROLES:
        errs.append(f"{p} structure: rôles {roles} != {ROLES}")
    if st.get("language") not in ("darija", "ar-ma"):
        errs.append(f"{p} langue: darija (ar-ma) requise")
    chars = st.get("characters") or []
    if not (any("قردوشة" in str(c) for c in chars)
            and any(str(c).strip() == "قردوش" for c in chars)):
        errs.append(f"{p} personnages: قردوش + قردوشة requis au registre")
    if not st.get("contrasting_outfits"):
        errs.append(f"{p} tenues: tenues contrastées déclarées requises "
                    f"(hoodie marron / abaya noire brodée)")
    loc = st.get("location")
    if loc not in LOCATIONS:
        errs.append(f"{p} lieu: lieu marocain lisible requis "
                    f"{sorted(LOCATIONS)}, reçu {loc!r}")
    else:
        tags = {t for s in scenes for t in (s.get("visual_tags") or [])}
        if not (tags & set(LOCATIONS[loc]["tags"])):
            errs.append(f"{p} lieu mesuré: aucun tag {LOCATIONS[loc]['tags']}")
        loc_tags = {s.get("location_tag") for s in scenes}
        if loc_tags != {loc}:
            errs.append(f"{p} lieu unique: location_tag={sorted(map(str, loc_tags))}")
    if len(str(st.get("demande_concrete") or "")) < 8:
        errs.append(f"{p} demande: demande concrète déclarée requise")
    if not st.get("loop_back"):
        errs.append(f"{p} boucle: loop_back (même cadrage ouverture/"
                    f"chute) requis")
    # Sous-titres arabes exacts : texte écran == voix, mot pour mot.
    for i, s in enumerate(scenes):
        text, voice = str(s.get("text") or ""), str(s.get("voice") or "")
        if text != voice:
            errs.append(f"{p} sous-titre exact scène {i}: texte != voix")
        if BANNED_CAPTION_RE.search(text):
            errs.append(f"{p} sous-titre scène {i}: translittération "
                        f"interdite, arabe exact requis")
    errs += [f"{p} {e}" if not e.startswith(p) else e
             for e in qc_dialogue(scenes)]
    blob = " ".join(str(s.get("voice") or "") for s in scenes)
    if VULGAR_RE.search(blob) or COPY_RE.search(blob):
        errs.append(f"{p} vulgarité/copie: dialogue bloqué")
    return errs


def gemini_prompt(episode_id):
    """Prompt Gemini prêt à coller (compte/solde existants, aucun achat).
    Aucun texte incrusté : sous-titres arabes exacts ajoutés au montage."""
    ep = EPISODES[episode_id]
    loc = LOCATIONS[ep["location"]]
    lines = "\n".join(f'{i + 1}. {who}: «{line}»'
                       for i, (who, line) in enumerate(ep["lines"]))
    return (
        "Photorealistic vertical 9:16 video, 10 seconds, one single "
        f"fixed camera shot, {loc['decor']}. Two ORIGINAL anthropomorphic "
        "monkeys with stable identity in every frame: قردوشة, a female "
        "monkey standing, wearing a black hijab and black abaya with "
        "gold embroidery, kind but authoritative posture; قردوش, a male "
        "monkey in a plain brown hoodie, mischievous wide smile, seated "
        "or reclining facing her. Strong visual contrast: black/gold "
        "standing versus brown seated. Natural fur, correct anatomy, "
        "five fingers, no morphing, no extra limbs, expressive faces, "
        "clear lip movement, eyelines between them. They speak Moroccan "
        "darija, exactly these five short lines in order, no other "
        f"speech:\n{lines}\n"
        "Fast comic ping-pong rhythm, no dead time, last line lands as "
        "a clean punchline and the final framing matches the first "
        "frame so the clip loops. Absolutely no text, no subtitles, "
        "no logo, no watermark burned into the image; Arabic subtitles "
        "are added later in editing. Fully original characters and "
        "dialogue, do not copy any existing video, account or series.")


def prompts():
    return {eid: gemini_prompt(eid) for eid in EPISODES}


def status():
    plans_ok = all(not qc_dialogue(ep["lines"])
                   for ep in EPISODES.values())
    return {"ok": plans_ok and len(CHARACTERS) == 2,
            "style": STYLE_ID, "characters": [c["name"] for c in CHARACTERS],
            "episodes": sorted(EPISODES), "roles": ROLES,
            "prompts_ready": sorted(prompts())}


if __name__ == "__main__":
    import json
    print(json.dumps(status(), ensure_ascii=False, indent=2))
