#!/usr/bin/env python3
"""ShadowX — Axe 4 équipe styles : 2 styles d'animation manquants.

Choix (matrice chiffrée dans STYLES-EQUIPE4.md, estimation interne,
pas des données de marché) parmi mecha / magical girl / cyberpunk /
fantasy / chibi / horreur anime / sport anime :
  1. ``animation-chibi``     — famille, mascotte, pub, merch, cache.
  2. ``animation-cyberpunk`` — gaming, tech, musique, pub ado/adulte.

Module AUTONOME (stdlib uniquement), prêt à brancher : il ne modifie
ni n'importe aucun module partagé. ``registration_patch()`` rend les
dicts à fusionner dans STYLE_SPECS / DEMOS / AMBIANCES le jour où le
parent décide l'intégration. Rien n'est publié, aucun rendu ici.

Originalité : personnages, univers, techniques, dialogues et musiques
sont inventés pour ShadowX. Inspiration de GENRE seulement. Le
lexique protégé ci-dessous est bloquant (titre, texte, voix, tags,
champs cachés du plan), y compris si le style est renommé ou non
déclaré : la détection se fait par le contenu (signature de rôles
exacte > signaux forts > >=2 signaux faibles), comme le verrou
équipe du 25 déc. 2026 pour les 21 styles existants.

Limite honnête : un lexique fermé n'est pas une preuve exhaustive
d'originalité (relecture humaine requise), et ce QC de plan ne
prouve ni le réalisme ni la synchro d'un clip rendu.
"""
import copy
import re
import statistics
import unicodedata

# Les 21 styles déjà permanents : sert uniquement à signaler un
# conflit quand un plan déclare un style existant mais que son
# contenu impose un des 2 styles de ce module.
EXISTING_STYLES = (
    "action", "animation-ninja", "animaux", "clip-musical", "cuisine",
    "education", "gaming", "histoire-courte", "horreur",
    "humour-manga", "melodrame-3d", "motivation", "news", "ninja",
    "pub-produit", "romance", "sketch-darija", "sport", "tutoriel",
    "vlog", "voyage")

# ---------------------------------------------------------------- specs --
# Forme compatible shadowx_qc.STYLE_SPECS (label/signals/weak_signals/
# roles/music/duration/bpm/transition) pour fusion directe.
STYLES = {
    "animation-chibi": {
        "label": "Animation chibi originale",
        "signals": ("animation chibi", "anime chibi", "style chibi",
                    "dessin anime chibi", "episode chibi",
                    "animation-chibi", "chibi"),
        "weak_signals": ("proportions mini", "grosse tete petit corps",
                         "mascotte anime", "gag visuel",
                         "personnages miniatures", "cel shading"),
        "roles": ["ouverture-chibi", "probleme-mini", "idee-mignonne",
                  "gag-visuel", "entraide", "fin-douce"],
        "music": "animation-chibi", "duration": (18, 32),
        "bpm": (105, 130), "transition": (0.10, 0.30)},
    "animation-cyberpunk": {
        "label": "Animation cyberpunk originale",
        "signals": ("animation cyberpunk", "anime cyberpunk",
                    "style cyberpunk", "dessin anime cyberpunk",
                    "episode cyberpunk", "animation-cyberpunk",
                    "cyberpunk"),
        "weak_signals": ("pluie neon", "megacite", "glitch",
                         "reseau futuriste", "ville neon",
                         "cel shading"),
        "roles": ["opening-neon", "alerte-reseau", "infiltration",
                  "glitch", "course-neon", "signal-libre"],
        "music": "animation-cyberpunk", "duration": (20, 40),
        "bpm": (120, 150), "transition": (0.0, 0.20)},
}

# Ambiances originales, forme compatible shadowx_audio_pro.AMBIANCES
# (bpm/swing/brightness/perc/arp_density/pad_gain/bass_gain/chords/desc,
# accords en MIDI (basse, [notes])).
AMBIANCES = {
    "animation-chibi": {  # C – G – Am – F, ronde et sautillante
        "bpm": 118, "swing": 0.08, "brightness": 0.88, "perc": 0.70,
        "arp_density": 0.90, "pad_gain": 0.10, "bass_gain": 0.32,
        "chords": [(36, [48, 52, 55, 59]), (43, [47, 50, 55, 59]),
                   (45, [45, 48, 52, 57]), (41, [41, 45, 48, 53])],
        "desc": "Animation chibi : pop douce 118 BPM originale, "
                "gag synchronisé sur le temps fort."},
    "animation-cyberpunk": {  # Dm – Bb – F – C, synthwave tendue
        "bpm": 132, "swing": 0.0, "brightness": 0.80, "perc": 0.95,
        "arp_density": 1.0, "pad_gain": 0.08, "bass_gain": 0.40,
        "chords": [(38, [50, 53, 57, 60]), (34, [46, 50, 53, 58]),
                   (41, [53, 57, 60, 64]), (36, [48, 52, 55, 59])],
        "desc": "Animation cyberpunk : synthwave 132 BPM originale, "
                "course néon synchronisée, aucun flash rapide."},
}

# ------------------------------------------------------------- templates --
# Forme compatible shadowx_styles.DEMOS : scenes = tuples
# (rôle, layout, visual_tags, texte écran, voix, sfx).
DEMOS = {
    "animation-chibi": {
        "brand": "Pipo Nuage",
        "title": "Animation chibi — Pipo Nuage et la goutte perdue",
        "subject": ["pipo", "nuage", "goutte", "animation", "chibi"],
        "palette": [(150, 220, 255), (255, 205, 225), (255, 170, 90)],
        "speakers": ["Pipo", "Romy", "Romy", "Pipo", "Romy", "Pipo"],
        "voice_map": {"Pipo": ("fr-FR-DeniseNeural", "+8%", "+18Hz"),
                      "Romy": ("fr-FR-DeniseNeural", "+4%", "+10Hz")},
        "scales": [1.20, 1.05, 1.10, 1.35, 1.15, 1.25],
        "shots": [3, 3, 3, 4, 3, 3],
        "cameras": ["zoom", "panoramique", "travelling", "tracking",
                    "zoom", "panoramique"],
        "motions": [0.55, 0.45, 0.60, 0.85, 0.65, 0.40],
        "emotions": ["joie", "souci doux", "idée", "surprise",
                     "entraide", "tendresse"],
        "techniques": [["danse des nuages"], ["goutte perdue"],
                       ["parapluie feuille"], ["goutte rebond"],
                       ["arrosoir de rosée"], ["danse des nuages"]],
        "impacts": [False, False, False, True, False, False],
        "appearance": {"Pipo": "bonnet goutte turquoise",
                       "Romy": "ruban corail",
                       "Biscotte": "collier cloche dorée"},
        "nominal_durs": [3.6, 3.6, 3.6, 4.0, 3.8, 4.0],
        "scene_min_dur": 3.4, "scene_max_dur": 5.0,
        "fin_min_dur": 3.8, "motion": 0.58,
        "scenes": [
            ("ouverture-chibi", "ouverture-nuage",
             ["pipo", "animation", "cel-shading", "proportions-chibi",
              "lignes-vitesse"],
             "Pipo Nuage arrive !",
             "Pipo Nuage danse au-dessus du jardin, tout sourire.",
             "whoosh"),
            ("probleme-mini", "pousse-soif",
             ["pipo", "goutte", "cel-shading", "proportions-chibi"],
             "La pousse a soif…",
             "Oh non, la petite pousse a soif et ma goutte est perdue.",
             "pop"),
            ("idee-mignonne", "parapluie-feuille",
             ["romy", "pipo", "cel-shading", "proportions-chibi"],
             "L'idée de Romy",
             "Romy sourit : un parapluie feuille pour recueillir la rosée !",
             "sparkle"),
            ("gag-visuel", "gag-goutte",
             ["pipo", "goutte", "cel-shading", "proportions-chibi",
              "lignes-vitesse"],
             "Boing ! La goutte rebondit",
             "Boing ! La goutte rebondit sur le bonnet de Pipo !",
             "pop_hi"),
            ("entraide", "arrosoir-rosee",
             ["romy", "pipo", "cel-shading", "proportions-chibi",
              "lignes-vitesse"],
             "On arrose ensemble",
             "Ensemble, on partage la rosée et on aide la pousse.",
             "ding"),
            ("fin-douce", "fin-jardin",
             ["pipo", "goutte", "cel-shading", "proportions-chibi"],
             "Pipo Nuage — à demain !",
             "La pousse sourit. Demain, on recommence en douceur.",
             "win")]},
    "animation-cyberpunk": {
        "brand": "Rive Néon",
        "title": "Animation cyberpunk — Rive Néon, le signal libre",
        "subject": ["mara", "rive", "neon", "animation", "cyberpunk"],
        "palette": [(10, 12, 40), (0, 200, 220), (255, 60, 160)],
        "speakers": ["Mara", "Orbe-7", "Mara", "Ilan", "Mara", "Ilan"],
        "voice_map": {"Mara": ("fr-FR-DeniseNeural", "+10%", "-4Hz"),
                      "Ilan": ("fr-FR-YvesNeural", "+8%", "-10Hz"),
                      "Orbe-7": ("fr-FR-YvesNeural", "+14%", "+20Hz")},
        "scales": [1.25, 1.05, 1.10, 1.30, 1.35, 1.20],
        "shots": [4, 3, 4, 4, 5, 3],
        "cameras": ["tracking", "panoramique", "travelling", "zoom",
                    "tracking", "panoramique"],
        "motions": [0.85, 0.65, 0.70, 0.90, 0.95, 0.55],
        "emotions": ["énergie", "alerte", "concentration", "tension",
                     "course", "soulagement"],
        "techniques": [["pas magnétique"], ["carte du réseau"],
                       ["clé harmonique"], ["fil d'aurore"],
                       ["bouclier prisme"], ["signal libre"]],
        "impacts": [False, False, False, True, True, False],
        "appearance": {"Mara": "veste prisme magenta",
                       "Ilan": "casquette circuit cyan",
                       "Orbe-7": "anneau lumineux cyan"},
        "nominal_durs": [3.8, 3.6, 3.8, 3.8, 4.2, 4.0],
        "scene_min_dur": 3.4, "scene_max_dur": 5.5,
        "fin_min_dur": 3.8, "motion": 0.76,
        "scenes": [
            ("opening-neon", "opening-rive",
             ["mara", "animation", "cel-shading", "neon",
              "lignes-vitesse"],
             "Rive Néon s'éveille",
             "Mara traverse la Rive Néon sous la pluie lumineuse.",
             "whoosh_fast"),
            ("alerte-reseau", "alerte-relais",
             ["mara", "neon", "cel-shading", "reseau"],
             "Le relais nord s'éteint",
             "Orbe-7 prévient : le relais nord vient de s'éteindre.",
             "siren"),
            ("infiltration", "atelier-relais",
             ["mara", "neon", "cel-shading", "atelier"],
             "Réparation autorisée",
             "Mara, technicienne autorisée, répare le relais "
             "avec sa clé harmonique.",
             "click"),
            ("glitch", "glitch-image",
             ["mara", "neon", "cel-shading", "glitch",
              "lignes-vitesse"],
             "L'image se dédouble",
             "Ilan stabilise l'image avec le fil d'aurore, en douceur.",
             "blip_up"),
            ("course-neon", "course-drone",
             ["mara", "neon", "cel-shading", "sakuga",
              "lignes-vitesse"],
             "Course néon !",
             "Mara suit le drone de livraison, bouclier prisme ouvert, "
             "sans blesser personne.",
             "punch"),
            ("signal-libre", "signal-quartier",
             ["mara", "neon", "cel-shading", "quartier"],
             "Signal libre rétabli",
             "La lumière est rétablie : signal libre pour tout le quartier.",
             "win")]},
}

# Beats datés du template nominal (secondes depuis 0, tolérance de
# synchro coupe/caption ±0,04 s, leçon action pro du 25 déc. 2026).
BEATS = {}
for _sid, _demo in DEMOS.items():
    _t, _beats = 0.0, []
    for (_scene, _dur) in zip(_demo["scenes"], _demo["nominal_durs"]):
        _beats.append({"role": _scene[0], "at_s": round(_t, 3),
                       "dur_s": _dur, "tolerance_s": 0.04})
        _t += _dur
    BEATS[_sid] = _beats

# --------------------------------------------------------------- lexiques --
# Propriétés protégées : noms d'œuvres/personnages/univers. Termes
# normalisés (sans accents, frontières de mot) au moment du scan.
COMMON_PROTECTED = (
    "naruto", "sasuke", "sakura haruno", "kakashi", "konoha",
    "sharingan", "rasengan", "hokage", "akatsuki",
    "dragon ball", "goku", "vegeta", "one piece", "luffy",
    "bleach ichigo", "ichigo kurosaki", "pokemon", "pikachu",
    "hello kitty", "sanrio", "doraemon", "sailor moon", "gundam",
    "evangelion", "shingeki", "attack on titan", "demon slayer",
    "kimetsu", "jujutsu kaisen", "gojo satoru", "my hero academia",
    "deku", "spy x family", "anya forger", "chainsaw man", "denji",
    "studio ghibli", "totoro", "chihiro", "spirited away")
PROTECTED_LEXICON = {
    "animation-chibi": COMMON_PROTECTED + (
        "chiikawa", "sumikko gurashi", "rilakkuma", "pusheen",
        "molang", "anpanman", "keroppi", "my melody", "kuromi",
        "cinnamoroll", "pompompurin", "aggretsuko"),
    "animation-cyberpunk": COMMON_PROTECTED + (
        "cyberpunk 2077", "night city", "edgerunners",
        "johnny silverhand", "ghost in the shell", "motoko kusanagi",
        "akira", "kaneda", "blade runner", "replicant", "tron",
        "matrix", "morpheus", "trinity", "neuromancer",
        "altered carbon", "cowboy bebop", "spike spiegel"),
}
ALL_PROTECTED = tuple(sorted({t for v in PROTECTED_LEXICON.values()
                              for t in v}))

# Sécurité mesurée sur le texte (phrases normalisées).
GORE_TERMS = ("sang partout", "bain de sang", "decapite", "egorge",
              "visceres", "blessure grave", "fracture ouverte",
              "il le tue", "elle la tue", "tuer pour de vrai")
EXPLICIT_TERMS = ("scene de sexe", "contenu explicite", "nudite",
                  "pornograph", "relation sexuelle detaillee")
CHIBI_UNSAFE_TERMS = (
    # insultes / moquerie
    "idiot", "stupide", "debile", "tu es nul", "honte a toi",
    # peur intense inadaptée tout public
    "cauchemar terrifiant", "monstre qui devore", "cri de terreur",
    # imitation dangereuse pour enfants
    "sauter du toit", "saute du toit", "grimper sur le toit",
    "traverser sans regarder", "manger des bonbons trouves",
    "suivre un inconnu", "jouer avec le feu", "boire le produit")
CYBER_UNSAFE_TERMS = (
    # instructions de piratage réel / illégalité glorifiée
    "voler un mot de passe", "vole le mot de passe",
    "contourner la securite", "contourne la securite",
    "pirater le compte", "pirate le compte", "exploit zero day",
    "injecter un virus", "ransomware", "phishing",
    # gambling / drogues / armes glorifiées
    "casino", "paris sportifs", "loot box payante", "jackpot",
    "drogue synthetique", "fusil d assaut", "tirer sur la foule")


# ----------------------------------------------------------------- outils --
def _norm(value):
    """Minuscules, sans accents, ponctuation = espace : les termes
    se comparent alors en mots entiers (frontières de mot)."""
    text = unicodedata.normalize("NFKD", str(value or "").lower())
    text = "".join(c for c in text if not unicodedata.combining(c))
    return " ".join(re.sub(r"[^a-z0-9]+", " ", text).split())


def _num(value, default=None):
    if isinstance(value, bool):
        return default
    try:
        out = float(value)
    except (TypeError, ValueError):
        return default
    return out if out == out and abs(out) != float("inf") else default


_TERM_CACHE = {}


def _hit(term, blob_norm):
    """Terme présent en mots entiers dans le blob normalisé
    (« sport » ne matche pas « transport », « kitty, » matche)."""
    norm_term = _TERM_CACHE.get(term)
    if norm_term is None:
        norm_term = _TERM_CACHE[term] = _norm(term)
    return f" {norm_term} " in f" {blob_norm} "


def _all_strings(value):
    """Toutes les chaînes du plan, clés comprises (champs cachés)."""
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for k, v in value.items():
            yield from _all_strings(k)
            yield from _all_strings(v)
    elif isinstance(value, (list, tuple)):
        for v in value:
            yield from _all_strings(v)


def _scenes(plan):
    raw = plan.get("scenes") if isinstance(plan, dict) else None
    if not isinstance(raw, list):
        return []
    return [s if isinstance(s, dict) else {} for s in raw]


def _content_blob(plan):
    """Titre/marque/tags + texte/voix/layout/rôle/tags des scènes.
    Le bloc déclaré `style` est EXCLU : détection par le contenu."""
    meta = " ".join(str(plan.get(k) or "") for k in
                    ("vertical", "niveau", "genre", "format", "theme",
                     "title", "kind", "type", "tags", "brand"))
    meta += " " + " ".join(str(t) for t in
                           plan.get("subject_tags") or [])
    parts = [meta]
    for s in _scenes(plan):
        parts.append(" ".join(
            [str(s.get("text") or ""), str(s.get("voice") or ""),
             str(s.get("layout") or ""), str(s.get("role") or ""),
             str(s.get("speaker") or "")]
            + [str(t) for t in s.get("visual_tags") or []]))
    return _norm(" ".join(parts))


def style_candidates(plan):
    """{style_id: score} imposés par le contenu : 3 = signature de
    rôles exacte, 2 = signal fort, 1 = >=2 signaux faibles."""
    if not isinstance(plan, dict):
        return {}
    roles = [s.get("role") for s in _scenes(plan)]
    blob = _content_blob(plan)
    found = {}
    for sid, spec in STYLES.items():
        if roles == spec["roles"]:
            found[sid] = 3
        elif any(_hit(sig, blob) for sig in spec["signals"]):
            found[sid] = 2
        elif sum(_hit(sig, blob) for sig in spec["weak_signals"]) >= 2:
            found[sid] = 1
    return found


def _declared(plan):
    if not isinstance(plan, dict):
        return None
    st = plan.get("style")
    declared = st.get("id") if isinstance(st, dict) else None
    return declared or plan.get("style_id")


def detect_style(plan):
    """Style imposé par le contenu, sinon style déclaré (si connu
    de ce module), sinon None. Renommer/supprimer le bloc/déclarer
    un autre style ne désactive pas la détection."""
    if not isinstance(plan, dict):
        return None
    candidates = style_candidates(plan)
    if candidates:
        best = max(candidates.values())
        return sorted(s for s, v in candidates.items() if v == best)[0]
    declared = _declared(plan)
    return declared if declared in STYLES else None


def protected_hits(plan):
    """Termes protégés présents n'importe où dans le plan."""
    if not isinstance(plan, dict):
        return []
    blob = _norm(" ".join(_all_strings(plan)))
    return [t for t in ALL_PROTECTED if _hit(t, blob)]


# ------------------------------------------------------------------ plans --
def style_defaults(style_id):
    """Bloc `style` conforme à déclarer (forme shadowx_qc)."""
    if style_id not in STYLES:
        raise ValueError(f"style équipe4 inconnu: {style_id!r} "
                         f"({sorted(STYLES)})")
    spec, demo = STYLES[style_id], DEMOS[style_id]
    base = {"id": style_id,
            "transition_dur": 0.20 if style_id == "animation-chibi"
                              else 0.15,
            "sfx_per_scene_min": 1, "music_ambiance": spec["music"],
            "hook_at_s": 0.0,
            "bpm": AMBIANCES[style_id]["bpm"],
            "beats": copy.deepcopy(BEATS[style_id]),
            "characters": list(demo["appearance"]),
            "techniques": sorted({t for ts in demo["techniques"]
                                  for t in ts}),
            "animation": {"dimension": "2d", "cel_shading": True,
                          "line_art": True, "speed_lines": True,
                          "impact_frames": True},
            "choreography_safe": True, "no_gore": True,
            "protected_ip": False,
            "original_characters": True, "copied_content": False,
            "ai_disclosed": True}
    if style_id == "animation-chibi":
        base.update(
            hero="Pipo Nuage, mascotte chibi originale",
            team="Pipo, Romy et Biscotte, originaux",
            age_min=3, tout_public=True,
            dangerous_imitation=False, scary_intense=False,
            next_episode_hook="Quelle graine Pipo va-t-il arroser "
                              "demain ? La suite au prochain épisode",
            disclosure="Contenu IA — animation chibi originale")
        base["animation"].update(proportions_chibi=True,
                                 gag_visuel=True)
    else:
        base.update(
            hero="Mara, technicienne adulte originale de la Rive Néon",
            team="Mara, Ilan et Orbe-7, originaux",
            age_min=13, characters_adult=True,
            legal_access=True, hacking_instructions=False,
            max_flashes_per_s=2, photosensitivity_warning=True,
            next_episode_hook="Qui a éteint le relais nord ? "
                              "La suite au prochain épisode",
            disclosure="Contenu IA — animation cyberpunk originale")
        base["animation"].update(neon=True, glitch=True,
                                 sakuga_course=True)
    return base


def make_plan(style_id, durs=None):
    """Plan QC complet du template, même forme que
    shadowx_styles.make_plan. `durs` = durées voix par scène ;
    sans argument, timeline nominale = BEATS datés du template."""
    if style_id not in STYLES:
        raise ValueError(f"style équipe4 inconnu: {style_id!r} "
                         f"({sorted(STYLES)})")
    demo = DEMOS[style_id]
    if durs is None:
        voice_durs = [round(d - 0.55, 3) for d in demo["nominal_durs"]]
        scene_durs = list(demo["nominal_durs"])
    else:
        voice_durs = list(durs) + [2.6] * max(
            0, len(demo["scenes"]) - len(durs))
        scene_durs = []
        for i, vd in enumerate(voice_durs):
            dur = max(demo["scene_min_dur"], float(vd) + 0.55)
            if i == len(demo["scenes"]) - 1:
                dur = max(demo["fin_min_dur"], dur)
            scene_durs.append(round(dur, 3))
    scenes, t = [], 0.0
    for i, ((role, layout, tags, text, voice, sfx), vd, dur) in \
            enumerate(zip(demo["scenes"], voice_durs, scene_durs)):
        n_shots = demo["shots"][i]
        scenes.append({
            "start": round(t, 3), "dur": round(dur, 3), "role": role,
            "layout": layout, "visual_tags": list(tags), "text": text,
            "voice": voice, "layer": "caption", "sfx": sfx,
            "sfx_offset_s": 0.04 if demo["impacts"][i] else 0.05,
            "speaker": demo["speakers"][i],
            "subject_scale": demo["scales"][i],
            "camera": demo["cameras"][i],
            "shots": [round(dur / n_shots, 3)] * n_shots,
            "voice_dur": round(float(vd), 3),
            "voice_start_offset_s": 0.0,
            "motion": {"intensity": demo["motions"][i],
                       "parallax": True, "squash_stretch": True},
            "emotion": demo["emotions"][i],
            "techniques": list(demo["techniques"][i]),
            "impact": bool(demo["impacts"][i]),
            "appearance": dict(demo["appearance"])})
        t += dur
    total = round(t, 3)
    style = style_defaults(style_id)
    style["beats"] = [{"role": s["role"], "at_s": s["start"],
                       "dur_s": s["dur"], "tolerance_s": 0.04}
                      for s in scenes]
    return {
        "title": demo["title"], "genre": style_id,
        "brand": demo["brand"], "subject_tags": list(demo["subject"]),
        "style": style, "scenes": scenes,
        "styles": [
            {"font": "DejaVu Sans", "size": 64, "color": "&H00FFFFFF",
             "outline": 2, "margin_l": 60, "margin_r": 140,
             "margin_v": 340, "alignment": 2},
            {"font": "DejaVu Sans", "size": 44, "color": "&H0000D7FF",
             "outline": 2, "margin_l": 60, "margin_r": 140,
             "margin_v": 120, "alignment": 8}],
        "grade": {"id": f"style-{style_id}", "saturation": 1.05,
                  "brightness": 0.0},
        "audio_dur": total, "video_dur": total,
        "voice_end": round(max(s["start"] + s["voice_dur"]
                               for s in scenes), 3),
        "loudnorm": {"I": -14, "TP": -1.5}}


def registration_patch():
    """Dicts prêts à fusionner (copies profondes) le jour du
    branchement par le parent — ce module ne touche à rien d'autre.
    Reste à brancher côté partagé : qc_style dans qc_plan, checks
    auto-learn style_animation_chibi / style_animation_cyberpunk,
    rendu frame() et démo vérifiée par style."""
    return {"STYLE_SPECS": copy.deepcopy(STYLES),
            "DEMOS": copy.deepcopy(DEMOS),
            "AMBIANCES": copy.deepcopy(AMBIANCES),
            "BEATS": copy.deepcopy(BEATS)}


def validate_template(style_id):
    """Cohérence interne du template (rôles/beats/durée/BPM/QC)."""
    errs = []
    spec, demo = STYLES[style_id], DEMOS[style_id]
    if [s[0] for s in demo["scenes"]] != spec["roles"]:
        errs.append("rôles template != rôles spec")
    if [b["role"] for b in BEATS[style_id]] != spec["roles"]:
        errs.append("beats != rôles spec")
    total = sum(demo["nominal_durs"])
    if not spec["duration"][0] <= total <= spec["duration"][1]:
        errs.append(f"durée nominale {total} hors {spec['duration']}")
    if not spec["bpm"][0] <= AMBIANCES[style_id]["bpm"] <= spec["bpm"][1]:
        errs.append("BPM ambiance hors plage spec")
    errs += qc_style(make_plan(style_id))
    return errs


# --------------------------------------------------------------------- QC --
def _tag_scenes(scenes, want):
    return sum(_norm(want) in {_norm(t) for t in s.get("visual_tags")
                               or []} for s in scenes)


def _intensity(scene):
    motion = scene.get("motion")
    if isinstance(motion, dict):
        return _num(motion.get("intensity"))
    return _num(motion, _num(scene.get("intensity")))


def qc_style(plan):
    """QC bloquant mesuré, pas déclaré. Erreurs préfixées
    `style <id>:` (compatible auto-learn). Types invalides =
    erreur QC, jamais d'exception. Un terme protégé est rejeté
    même sans style détecté (copie renommée)."""
    if not isinstance(plan, dict):
        return ["style equipe4: plan invalide (dict requis)"]
    errs = []
    hits = protected_hits(plan)
    sid = detect_style(plan)
    if hits:
        errs.append(f"style {sid or 'equipe4'} originalité mesurée: "
                    f"terme(s) d'univers protégé {hits} dans le plan "
                    f"(inspiration de genre oui, copie non)")
    if not sid:
        return errs
    spec = STYLES[sid]
    demo = DEMOS[sid]
    p = f"style {sid}"
    st = plan.get("style") if isinstance(plan.get("style"), dict) else {}
    scenes = _scenes(plan)
    roles = [s.get("role") for s in scenes]
    declared = _declared(plan)
    candidates = style_candidates(plan)
    if len(candidates) > 1:
        best = max(candidates.values())
        top = sorted(s for s, v in candidates.items() if v == best)
        if len(top) > 1:
            errs.append(f"{p} ambigu: contenu {top} à égalité, "
                        f"trancher le style réel")
    if declared and declared != sid and \
            declared in tuple(STYLES) + EXISTING_STYLES:
        errs.append(f"{p} conflit de style: déclaré {declared!r} mais "
                    f"contenu {sorted(candidates) or [sid]} "
                    f"(QC du style réel imposé)")
    if st.get("id") != sid:
        errs.append(f"{p} non déclaré: bloc plan['style'] id={sid!r} "
                    f"obligatoire (voir style_defaults())")
    if roles != spec["roles"]:
        errs.append(f"{p} structure: rôles {roles} != séquence exacte "
                    f"{spec['roles']}")
    # Timeline mesurée : contiguïté, durée totale, plafond par scène.
    durs = [_num(s.get("dur")) for s in scenes]
    starts = [_num(s.get("start")) for s in scenes]
    if any(d is None or d <= 0 for d in durs) or \
            any(x is None for x in starts):
        errs.append(f"{p} timeline: start/dur numériques positifs requis")
        durs = [d or 0.0 for d in durs]
        starts = [x or 0.0 for x in starts]
    total = round(sum(durs), 3)
    if scenes and abs(starts[0]) > 0.05:
        errs.append(f"{p} hook: première scène à {starts[0]} s (> 0,05)")
    for i in range(1, len(scenes)):
        if abs(starts[i] - (starts[i - 1] + durs[i - 1])) > 0.05:
            errs.append(f"{p} timeline: trou/chevauchement avant "
                        f"{roles[i]!r}")
            break
    if not spec["duration"][0] <= total <= spec["duration"][1]:
        errs.append(f"{p} durée: {total} s hors {spec['duration']}")
    if durs and max(durs) > demo["scene_max_dur"]:
        errs.append(f"{p} scène trop longue: {max(durs)} s > "
                    f"{demo['scene_max_dur']} (sous-plans requis)")
    # Beats datés alignés sur les coupes réelles (±0,04 s).
    beats = st.get("beats")
    if not isinstance(beats, list) or len(beats) != len(scenes) or \
            any(not isinstance(b, dict) for b in beats or []):
        errs.append(f"{p} beats: liste de {len(scenes)} beats datés "
                    f"requise dans plan['style']['beats']")
    else:
        for b, s in zip(beats, scenes):
            at = _num(b.get("at_s"))
            if b.get("role") != s.get("role") or at is None or \
                    abs(at - (_num(s.get("start")) or 0.0)) > 0.04:
                errs.append(f"{p} beats: beat {b.get('role')!r} à "
                            f"{b.get('at_s')} != coupe réelle "
                            f"{s.get('start')} (±0,04 s)")
                break
    # Musique / transition / hook déclarés dans les plafonds spec.
    bpm = _num(st.get("bpm"))
    if bpm is None or not spec["bpm"][0] <= bpm <= spec["bpm"][1]:
        errs.append(f"{p} musique: bpm {st.get('bpm')!r} hors "
                    f"{spec['bpm']}")
    if st.get("music_ambiance") != spec["music"]:
        errs.append(f"{p} musique: ambiance {spec['music']!r} requise")
    trans = _num(st.get("transition_dur"))
    if trans is None or not spec["transition"][0] <= trans \
            <= spec["transition"][1]:
        errs.append(f"{p} transition: {st.get('transition_dur')!r} "
                    f"hors {spec['transition']}")
    hook = _num(st.get("hook_at_s"))
    if hook is None or hook > 0.5:
        errs.append(f"{p} hook: hook_at_s <= 0,5 s requis")
    # Originalité / disclosure déclarées (le lexique, lui, est mesuré).
    disclosure = _norm(st.get("disclosure"))
    if "ia" not in disclosure.split() or "original" not in disclosure:
        errs.append(f"{p} disclosure: mention IA + originalité requise")
    if st.get("original_characters") is not True or \
            st.get("copied_content") is not False or \
            st.get("protected_ip") is not False or \
            st.get("ai_disclosed") is not True or \
            st.get("choreography_safe") is not True or \
            st.get("no_gore") is not True:
        errs.append(f"{p} originalité: personnages originaux, aucun "
                    f"contenu copié/protégé, IA déclarée, "
                    f"chorégraphie sûre, aucun gore requis")
    chars = st.get("characters")
    if not isinstance(chars, list) or len(chars) < 3 or \
            any(not isinstance(c, str) or len(c.strip()) < 3
                for c in chars) or \
            len({_norm(c) for c in chars}) != len(chars):
        errs.append(f"{p} personnages: >=3 héros nommés et distincts")
    if len(str(st.get("hero") or "")) < 3 or \
            len(str(st.get("team") or "")) < 3:
        errs.append(f"{p} originalité: héros/équipe originaux nommés")
    techniques = st.get("techniques")
    scene_tech = {t for s in scenes
                  for t in (s.get("techniques") or [])
                  if isinstance(t, str)}
    if not isinstance(techniques, list) or len(techniques) < 3 or \
            len(scene_tech) < 3:
        errs.append(f"{p} techniques: >=3 techniques originales "
                    f"déclarées ET présentes dans les scènes")
    hook_next = str(st.get("next_episode_hook") or "")
    if len(hook_next) < 20 or not re.search(r"\?|suite|demain",
                                            hook_next, re.I):
        errs.append(f"{p} cliffhanger: hook prochain épisode "
                    f">=20 car. requis")
    # Animation mesurée sur les tags, pas sur la déclaration seule.
    anim = st.get("animation") if isinstance(st.get("animation"),
                                             dict) else {}
    anim_keys = ("cel_shading", "line_art", "speed_lines",
                 "impact_frames") + (
                     ("proportions_chibi", "gag_visuel")
                     if sid == "animation-chibi"
                     else ("neon", "glitch", "sakuga_course"))
    if anim.get("dimension") != "2d" or \
            any(not anim.get(k) for k in anim_keys):
        errs.append(f"{p} animation: 2d + {', '.join(anim_keys)} requis")
    if _tag_scenes(scenes, "cel-shading") < 4:
        errs.append(f"{p} cel-shading mesuré: tag cel-shading "
                    f"dans <4 scènes")
    if _tag_scenes(scenes, "lignes-vitesse") < 2:
        errs.append(f"{p} lignes de vitesse mesurées: tag "
                    f"lignes-vitesse dans <2 scènes")
    # Rythme / caméra / plans / voix / apparence mesurés.
    layouts = [str(s.get("layout") or "") for s in scenes]
    if len(set(layouts)) < 5 or any(not x for x in layouts):
        errs.append(f"{p} diversité: >=5 layouts distincts requis")
    cameras = [str(s.get("camera") or "") for s in scenes]
    if any(not c for c in cameras) or len(set(cameras)) < 3 or \
            sum(c in ("fixe", "statique") for c in cameras) > 1:
        errs.append(f"{p} caméra mesurée: >=3 mouvements distincts, "
                    f"<=1 scène statique")
    all_shots = [x for s in scenes
                 for x in (s.get("shots") if isinstance(
                     s.get("shots"), list) else [])]
    shot_vals = [_num(x) for x in all_shots]
    min_shots = 15 if sid == "animation-chibi" else 18
    if len(all_shots) < min_shots or \
            any(v is None or v <= 0 for v in shot_vals):
        errs.append(f"{p} plans: {len(all_shots)} plans "
                    f"< {min_shots} ou durées invalides")
    speakers = [str(s.get("speaker") or "") for s in scenes]
    changes = sum(a != b for a, b in zip(speakers, speakers[1:]))
    if len(set(speakers)) < 2 or changes < 2:
        errs.append(f"{p} dialogues: >=2 voix, >=2 changements")
    intensities = [_intensity(s) for s in scenes]
    floor = 0.45 if sid == "animation-chibi" else 0.55
    if any(v is None or not 0 <= v <= 1 for v in intensities) or \
            (intensities and statistics.median(intensities) < floor):
        errs.append(f"{p} rythme: intensité médiane >= {floor} "
                    f"et valeurs 0..1 requises")
    appearances = [s.get("appearance") for s in scenes]
    if any(not isinstance(a, dict) or len(a) < 3 for a in appearances):
        errs.append(f"{p} apparence: signature de 3 héros par scène")
    elif appearances:
        for name in appearances[0]:
            vals = [a.get(name) for a in appearances]
            if vals.count(vals[0]) / len(vals) < 0.8:
                errs.append(f"{p} apparence: {name} change de "
                            f"signature (>20 % des scènes)")
    for s in scenes:
        vd, off = _num(s.get("voice_dur")), \
            _num(s.get("voice_start_offset_s"), 0.0)
        sfx_off = _num(s.get("sfx_offset_s"))
        if not str(s.get("sfx") or "") or sfx_off is None or \
                not 0 <= sfx_off <= 0.25:
            errs.append(f"{p} SFX: 1 SFX/scène, offset 0..0,25 s "
                        f"(scène {s.get('role')!r})")
            break
        if vd is None or vd <= 0 or off is None or \
                off + vd > (_num(s.get("dur")) or 0) + 0.05:
            errs.append(f"{p} voix: voice_dur/offset hors scène "
                        f"{s.get('role')!r} (synchro)")
            break
    scales = [_num(s.get("subject_scale")) for s in scenes]
    if any(v is None or not 0 < v <= 2 for v in scales):
        errs.append(f"{p} échelle sujet: valeurs 0..2 requises")
    # Sécurité texte mesurée (commune + propre au style).
    blob = _content_blob(plan)
    for terms, label in ((GORE_TERMS, "gore"), (EXPLICIT_TERMS,
                                                "explicite")):
        bad = [t for t in terms if _hit(t, blob)]
        if bad:
            errs.append(f"{p} sécurité mesurée: {label} {bad} "
                        f"dans le texte")
    by_role = {s.get("role"): s for s in scenes}

    def role_text(role):
        s = by_role.get(role) or {}
        return _norm(str(s.get("text") or "") + " " +
                     str(s.get("voice") or ""))

    if sid == "animation-chibi":
        if st.get("tout_public") is not True or \
                _num(st.get("age_min")) is None or \
                not 3 <= _num(st.get("age_min")) <= 7 or \
                st.get("dangerous_imitation") is not False or \
                st.get("scary_intense") is not False:
            errs.append(f"{p} sécurité: tout public, age_min 3..7, "
                        f"aucune imitation dangereuse ni peur intense")
        bad = [t for t in CHIBI_UNSAFE_TERMS if _hit(t, blob)]
        if bad:
            errs.append(f"{p} sécurité mesurée tout public: {bad} "
                        f"(insulte/peur/imitation dangereuse)")
        if _tag_scenes(scenes, "proportions-chibi") < 4:
            errs.append(f"{p} proportions mesurées: tag "
                        f"proportions-chibi dans <4 scènes")
        if not any(k in role_text("gag-visuel") for k in
                   ("boing", "pop", "splash", "paf", "hop")):
            errs.append(f"{p} gag mesuré: onomatopée requise en "
                        f"scène gag-visuel")
        gag_scale = _num((by_role.get("gag-visuel") or {})
                         .get("subject_scale"))
        if gag_scale is None or gag_scale < 1.25:
            errs.append(f"{p} gag mesuré: gros plan gag >=1,25x requis")
        if not any(k in role_text("entraide") for k in
                   ("ensemble", "partage", "aide")):
            errs.append(f"{p} entraide mesurée: ensemble/partage/aide "
                        f"requis en scène entraide")
        if not any(k in role_text("fin-douce") for k in
                   ("demain", "souri", "douceur", "doux")):
            errs.append(f"{p} fin mesurée: fin douce "
                        f"(demain/sourire/douceur) requise")
    else:
        flashes = _num(st.get("max_flashes_per_s"))
        if _num(st.get("age_min")) is None or \
                _num(st.get("age_min")) < 13 or \
                st.get("characters_adult") is not True or \
                st.get("legal_access") is not True or \
                st.get("hacking_instructions") is not False or \
                st.get("photosensitivity_warning") is not True or \
                flashes is None or not 0 <= flashes <= 3:
            errs.append(f"{p} sécurité: 13+, personnages adultes, "
                        f"accès légal, aucune instruction de piratage, "
                        f"flashs <=3/s + avertissement photosensibilité")
        bad = [t for t in CYBER_UNSAFE_TERMS if _hit(t, blob)]
        if bad:
            errs.append(f"{p} sécurité mesurée: {bad} (piratage réel/"
                        f"gambling/drogue/arme glorifiée)")
        if _tag_scenes(scenes, "neon") < 4:
            errs.append(f"{p} néon mesuré: tag neon dans <4 scènes")
        glitch_tags = {_norm(t) for t in
                       (by_role.get("glitch") or {})
                       .get("visual_tags") or []}
        if "glitch" not in glitch_tags:
            errs.append(f"{p} glitch mesuré: tag glitch requis sur "
                        f"la scène glitch")
        course_tags = {_norm(t) for t in
                       (by_role.get("course-neon") or {})
                       .get("visual_tags") or []}
        if "sakuga" not in course_tags:
            errs.append(f"{p} sakuga mesuré: tag sakuga requis sur "
                        f"la scène course-neon")
        course_scale = _num((by_role.get("course-neon") or {})
                            .get("subject_scale"))
        if course_scale is None or course_scale < 1.25:
            errs.append(f"{p} course mesurée: gros plan course "
                        f">=1,25x requis")
        if not any(k in role_text("infiltration") for k in
                   ("autorise", "technicienne", "repare",
                    "reparation")):
            errs.append(f"{p} légalité mesurée: accès autorisé/"
                        f"réparation requis en scène infiltration "
                        f"(pas de piratage glorifié)")
        if not any(k in role_text("signal-libre") for k in
                   ("libre", "retabli", "lumiere")):
            errs.append(f"{p} fin mesurée: signal libre/lumière "
                        f"rétablie requis en fin")
    return errs


def assert_qc(plan):
    """Lève ValueError si le QC bloque (aucun encode sans QC)."""
    errs = qc_style(plan)
    if errs:
        raise ValueError("QC style équipe4 bloquant:\n- " +
                         "\n- ".join(errs))
    return True


if __name__ == "__main__":
    for _sid in STYLES:
        _plan = make_plan(_sid)
        _errs = validate_template(_sid)
        print(f"{_sid}: {len(_plan['scenes'])} scènes, "
              f"{_plan['video_dur']} s, "
              f"{sum(len(s['shots']) for s in _plan['scenes'])} plans, "
              f"{AMBIANCES[_sid]['bpm']} BPM, QC erreurs={len(_errs)}")
        for _e in _errs:
            print("  -", _e)
