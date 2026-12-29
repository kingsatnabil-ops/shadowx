#!/usr/bin/env python3
"""ShadowX — raisonnement logique maximum (28 déc. 2026).

Demande de Nabil : « Et raisonnement logique maximum ». Avant, la
logique de scène était une liste de contrôles (pilote, gens, logo).
Ici ShadowX RAISONNE sur une scène structurée, avant tout rendu :

1. FAITS -> IMPLICATIONS (chaînage avant) : chaque fait déclaré
   déclenche des exigences. Véhicule en mouvement => pilote =>
   mains sur les commandes + ceinture si intérieur. Bateau à voile
   => eau + voile + équipage. Feu => fumée + lumière chaude.
   Pluie => nuages + sol mouillé. Nuit intérieure éclairée =>
   source de lumière visible. Porter un bloc => mains occupées
   => ne peut pas tenir autre chose. Etc. Les exigences dérivées
   deviennent des ajouts de prompt automatiques.
2. CONTRADICTIONS bloquantes : jour plein + étoiles brillantes,
   nuit + soleil haut, intérieur + pluie dedans, sous l'eau + feu,
   espace + feu ouvert / respiration sans casque, Égypte ancienne
   + voiture/téléphone/plastique/néon/grue acier, « une seule
   personne » + foule, mains occupées + objet tenu en plus,
   enfant au volant, lieu peuplé vide, véhicule sans pilote.
3. CHAÎNE CAUSALE entre chapitres : état du monde suivi chapitre
   par chapitre (heure, progression d'un chantier, objets possédés,
   lieu). Effet sans cause = refus (bloc posé avant d'être taillé/
   transporté, récolte avant la crue, retour avant le départ).
   Progression qui recule (pyramide qui rétrécit) = refus. Heure
   qui recule sans marqueur « lendemain/flashback » = refus.
   Chapitre sans aucun changement d'état = remplissage, refusé
   en documentaire (chaque chapitre fait avancer l'histoire).
4. RÉCIT : but -> obstacle -> action -> conséquence par chapitre ;
   accroche au chapitre 1, conclusion au dernier ; narration qui
   affirme ce que l'image ne montre pas = signalé.
5. SCORE de cohérence 0-100 + PLAN DE RÉPARATION minimal ordonné
   (corrections bloquantes d'abord, ajouts de prompt ensuite).

Ne génère aucun pixel, ne publie rien, 0 €. Le raisonnement juge
la scène DÉCLARÉE ; les frames relues restent la preuve finale.
"""
import json
import re
import sys

# ------------------------------------------------------------------
# Vocabulaire : faits reconnus dans une scène déclarée (dict) ou
# extraits d'un texte (prompt/narration FR+EN).
# ------------------------------------------------------------------
ERA_MODERN_PROPS = {
    "voiture", "car", "téléphone", "telephone", "smartphone",
    "plastique", "plastic", "néon", "neon", "grue", "crane",
    "béton", "beton", "concrete", "lunettes de soleil",
    "sunglasses", "fermeture éclair", "zipper", "montre",
    "watch", "ordinateur", "computer", "avion", "plane",
    "moteur", "engine", "électrique", "electric", "ampoule",
    "light bulb", "asphalte", "asphalt"}
ANCIENT_ERAS = {"egypte_ancienne", "antiquite", "moyen_age",
                "prehistoire", "rome_antique"}

# Règles d'implication : fait -> exigences dérivées.
# (fait, [(exigence, libellé prompt, bloquant si absent déclaré)])
IMPLICATIONS = [
    ("vehicule_en_mouvement",
     [("pilote_visible", "driver clearly visible", True),
      ("mains_commandes", "hands on the controls", True)]),
    ("pilote_visible",
     [("mains_commandes", "hands on the controls", True)]),
    ("interieur_vehicule",
     [("ceinture", "seatbelt fastened", True)]),
    ("bateau_voile",
     [("eau", "on water", True), ("voile", "sail raised", False),
      ("equipage", "crew on board", True)]),
    ("feu",
     [("fumee", "smoke rising", False),
      ("lumiere_chaude", "warm firelight on faces", False)]),
    ("cuisson",
     [("source_chaleur", "visible heat source", True),
      ("recipient", "pot or pan", False)]),
    ("pluie",
     [("nuages", "grey rain clouds", False),
      ("sol_mouille", "wet ground with reflections", False)]),
    ("neige",
     [("vetements_chauds", "warm winter clothing", True),
      ("sol_blanc", "snow-covered ground", False)]),
    ("desert_midi",
     [("ombres_courtes", "short midday shadows", False),
      ("chaleur_visible", "heat haze", False)]),
    ("nuit_interieur_eclaire",
     [("source_lumiere", "visible lamp or fire light source", True)]),
    ("lecture",
     [("livre", "open book in hands", True),
      ("regard_livre", "eyes on the page", False),
      ("lumiere_lecture", "enough light to read", True)]),
    ("repas",
     [("nourriture", "food visible", True),
      ("mains_ou_table", "hands or table with dishes", False)]),
    ("port_charge_lourde",
     [("mains_occupees", "both hands busy carrying", True),
      ("posture_effort", "body leaning with the effort", False)]),
    ("travail_equipe",
     [("plusieurs_personnes", "several people working together",
       True),
      ("coordination", "coordinated effort, same rhythm", False)]),
    ("sous_eau",
     [("bulles", "air bubbles rising", False),
      ("respiration", "breathing gear or held breath", True)]),
    ("espace",
     [("combinaison", "spacesuit with helmet", True)]),
    ("chantier",
     [("outils", "tools of the era in hands", False),
      ("materiaux", "building materials visible", False),
      ("ouvriers", "workers on site", True)]),
    ("marche",
     [("pieds_sol", "feet touching the ground", True)]),
    ("course",
     [("pieds_sol", "feet touching the ground", True),
      ("inclinaison", "body leaning forward", False)]),
    ("vol",
     [("ailes_ou_machine", "wings or flying machine", True)]),
    ("enfant_present",
     [("adulte_proche", "an adult nearby", False)]),
]

# Contradictions : paires de faits incompatibles (bloquant).
CONTRADICTIONS = [
    ({"jour_plein"}, {"etoiles_brillantes"},
     "plein jour et étoiles brillantes en même temps"),
    ({"nuit"}, {"soleil_haut"}, "nuit et soleil haut"),
    ({"interieur"}, {"pluie_dedans"}, "pluie à l'intérieur"),
    ({"sous_eau"}, {"feu"}, "feu sous l'eau"),
    ({"espace"}, {"feu_ouvert"}, "feu ouvert dans le vide spatial"),
    ({"espace"}, {"respiration_sans_casque"},
     "respiration sans casque dans l'espace"),
    ({"une_seule_personne"}, {"foule"},
     "« une seule personne » et foule"),
    ({"mains_occupees"}, {"objet_tenu_en_plus"},
     "mains déjà occupées et autre objet tenu"),
    ({"lieu_vide"}, {"gens_visibles"}, "lieu déclaré vide avec gens"),
    ({"vehicule_en_mouvement"}, {"aucun_pilote"},
     "véhicule en mouvement sans pilote (défaut Vol.14)"),
    ({"enfant_au_volant"}, set(), "enfant au volant"),
    ({"mort"}, {"parle"}, "personnage mort qui parle"),
    ({"invisible"}, {"reflet_miroir"},
     "invisible mais reflet dans le miroir"),
]

TEXT_FACTS = [
    (r"voiture|car\b|conduit|driving|au volant",
     "vehicule_en_mouvement"),
    (r"bateau|felouque|voile|sail|boat", "bateau_voile"),
    (r"feu|flamme|fire|flame", "feu"),
    (r"cuisine|cuisson|cooking|mijote", "cuisson"),
    (r"pluie|rain", "pluie"),
    (r"neige|snow", "neige"),
    (r"lit un livre|lecture|reading|scribe|écrit|ecrit",
     "lecture"),
    (r"repas|mange|meal|eating|thé|the\b", "repas"),
    (r"porte|portent|traîneau|traineau|rampe|bloc|carrying|hauling",
     "port_charge_lourde"),
    (r"équipe|equipe|ouvriers|workers|chantier|construction",
     "travail_equipe"),
    (r"chantier|construction|pyramide|carrière|carriere",
     "chantier"),
    (r"sous l'eau|plongeur|diver|underwater|récif|recif|abysses",
     "sous_eau"),
    (r"espace|orbite|lune|astronaute|station|fusée|fusee|rover",
     "espace"),
    (r"marche|walking|avance", "marche"),
    (r"court|running|course", "course"),
    (r"enfant|child|kid", "enfant_present"),
    (r"nuit|night|soir|étoiles|etoiles", "nuit"),
    (r"aube|matin|midi|jour|dawn|morning", "jour_plein"),
    (r"foule|crowd|souk|marché|marche\b", "foule"),
]

# Chaîne causale : effet -> causes requises AVANT (chapitres
# précédents ou même chapitre déclaré dans `causes`).
CAUSAL = {
    "bloc_pose": ["bloc_taille", "bloc_transporte"],
    "bloc_transporte": ["bloc_taille"],
    "bloc_monte_rampe": ["bloc_taille", "rampe_construite"],
    "pyramide_avancee": ["bloc_pose"],
    "recolte": ["crue", "semailles"],
    "semailles": ["crue"],
    "retour": ["depart"],
    "atterrissage": ["decollage"],
    "decollage": ["preparation"],
    "repas_servi": ["cuisson"],
    "pot_fini": ["argile_centree"],
    "tapis_fini": ["tissage"],
    "sommet": ["ascension"],
    "descente": ["sommet_ou_ascension"],
}


def _facts_from_text(text):
    facts = set()
    low = (text or "").lower()
    for pattern, fact in TEXT_FACTS:
        if re.search(pattern, low):
            facts.add(fact)
    return facts


def scene_facts(scene):
    """Faits déclarés + faits extraits du texte de la scène."""
    facts = set(scene.get("facts") or [])
    text = " ".join(str(scene.get(k) or "") for k in
                    ("scene", "description", "prompt", "title",
                     "narration", "key"))
    facts |= _facts_from_text(text)
    if scene.get("people_visible") == 1 or \
            scene.get("people") == 1:
        facts.add("une_seule_personne")
    if isinstance(scene.get("people_visible"), (int, float)) \
            and scene["people_visible"] >= 6:
        facts.add("foule")
    if scene.get("driver_visible") is False:
        facts.add("aucun_pilote")
    return facts


def infer(facts):
    """Chaînage avant : exigences dérivées jusqu'à point fixe."""
    derived = {}          # exigence -> (libellé, bloquant, source)
    known = set(facts)
    changed = True
    while changed:
        changed = False
        for fait, exigences in IMPLICATIONS:
            if fait in known:
                for exigence, label, bloquant in exigences:
                    if exigence not in derived:
                        derived[exigence] = (label, bloquant, fait)
                        if exigence not in known:
                            known.add(exigence)
                            changed = True
    return derived


def evaluate_scene(scene, era=None):
    """Raisonnement sur UNE scène : contradictions, exigences
    manquantes déclarées absentes, ajouts de prompt, score."""
    facts = scene_facts(scene)
    era = era or scene.get("era")
    absent = set(scene.get("absent") or [])
    defects, warnings = [], []

    for left, right, message in CONTRADICTIONS:
        if left <= facts and (not right or right & facts):
            defects.append({"code": "contradiction",
                            "message": message,
                            "fix": "retirer un des deux faits"})
    if era in ANCIENT_ERAS:
        text = " ".join(str(scene.get(k) or "") for k in
                        ("scene", "description", "prompt")).lower()
        props = set(scene.get("props") or [])
        for prop in sorted(ERA_MODERN_PROPS):
            if prop in props or re.search(
                    r"\b" + re.escape(prop) + r"\b", text):
                defects.append({
                    "code": "anachronisme",
                    "message": f"« {prop} » impossible à l'époque "
                               f"({era})",
                    "fix": f"retirer {prop}, outil d'époque à la "
                           "place"})
    derived = infer(facts)
    prompt_additions = []
    for exigence, (label, bloquant, source) in sorted(
            derived.items()):
        if exigence in absent:
            entry = {"code": "exigence_absente",
                     "message": f"{source} exige {exigence}, "
                                "déclaré absent",
                     "fix": f"ajouter : {label}"}
            (defects if bloquant else warnings).append(entry)
        elif exigence not in facts:
            prompt_additions.append(label)
    score = max(0, 100 - 25 * len(defects) - 5 * len(warnings))
    return {"verdict": "GO" if not defects else "NO-GO",
            "facts": sorted(facts),
            "derived": sorted(derived),
            "prompt_additions": prompt_additions,
            "defects": defects, "warnings": warnings,
            "score": score}


def evaluate_story(chapters, era=None):
    """Raisonnement sur l'HISTOIRE entière : chaîne causale, état
    du monde, heure, progression, remplissage, récit."""
    defects, warnings = [], []
    state = {"faits_accomplis": set(), "heure": None,
             "progression": {}}
    scene_results = []
    for i, ch in enumerate(chapters):
        cid = ch.get("key") or ch.get("id") or f"chapitre-{i + 1}"
        result = evaluate_scene(ch, era=era)
        scene_results.append(result)
        for d in result["defects"]:
            defects.append({**d, "chapter": cid})
        # chaîne causale : effet sans cause préalable
        for effet in ch.get("effects") or []:
            for cause in CAUSAL.get(effet, []):
                causes_ok = state["faits_accomplis"] | \
                    set(ch.get("causes") or [])
                if cause not in causes_ok and \
                        cause not in (ch.get("effects") or []):
                    defects.append({
                        "code": "effet_sans_cause", "chapter": cid,
                        "message": f"{effet} sans cause préalable "
                                   f"« {cause} »",
                        "fix": f"montrer {cause} avant {effet}"})
        # heure qui recule sans marqueur
        heure = ch.get("heure")
        if isinstance(heure, (int, float)) \
                and state["heure"] is not None \
                and heure < state["heure"] \
                and not ch.get("marqueur_temps"):
            defects.append({
                "code": "heure_qui_recule", "chapter": cid,
                "message": f"heure {heure} après {state['heure']} "
                           "sans marqueur (lendemain/flashback)",
                "fix": "ajouter un marqueur de temps ou réordonner"})
        if isinstance(heure, (int, float)):
            state["heure"] = heure
        # progression monotone (chantier, voyage, niveau…)
        for nom, valeur in (ch.get("progression") or {}).items():
            old = state["progression"].get(nom)
            if old is not None and valeur < old:
                defects.append({
                    "code": "progression_qui_recule",
                    "chapter": cid,
                    "message": f"{nom} recule {old} -> {valeur}",
                    "fix": "progression monotone ou expliquer "
                           "(destruction montrée)"})
            state["progression"][nom] = max(old or valeur, valeur)
        # chapitre sans changement d'état = remplissage
        changement = bool(ch.get("effects") or ch.get("causes")
                          or ch.get("progression")
                          or ch.get("nouveau_lieu")
                          or ch.get("nouvelle_info"))
        if len(chapters) > 1 and not changement \
                and ch.get("declaratif") is not True:
            warnings.append({
                "code": "chapitre_sans_avancement",
                "chapter": cid,
                "message": "aucun changement d'état déclaré : "
                           "risque de remplissage/répétition",
                "fix": "déclarer l'effet, le lieu ou l'info "
                       "nouvelle du chapitre"})
        state["faits_accomplis"] |= set(ch.get("effects") or [])
        state["faits_accomplis"] |= set(ch.get("causes") or [])
    # récit : but/action/conséquence
    for i, ch in enumerate(chapters):
        if ch.get("recit") and not all(
                ch["recit"].get(k) for k in
                ("but", "action", "consequence")):
            warnings.append({
                "code": "recit_incomplet",
                "chapter": ch.get("key") or f"chapitre-{i + 1}",
                "message": "récit sans but/action/conséquence "
                           "complet",
                "fix": "but -> obstacle -> action -> conséquence"})
    score = max(0, 100 - 20 * len(defects) - 4 * len(warnings))
    repairs = [d["fix"] for d in defects] + \
        [w["fix"] for w in warnings]
    return {"verdict": "GO" if not defects else "NO-GO",
            "score": score, "defects": defects,
            "warnings": warnings, "repairs": repairs,
            "scenes": scene_results,
            "etat_final": {
                "faits_accomplis": sorted(
                    state["faits_accomplis"]),
                "progression": state["progression"]}}


# Sujets documentaire autonome : déclaration logique de chaque
# chapitre (causes/effets/heure/progression) pour le gate pré-rendu.
STORY_DECLARATIONS = {
    "egypte": ("egypte_ancienne", [
        dict(effects=["depart"], heure=6, nouveau_lieu=True),
        dict(causes=["bloc_taille"], effects=["bloc_taille"],
             heure=8, progression={"pyramide": 0.3}),
        dict(effects=["bloc_transporte"], heure=10,
             progression={"pyramide": 0.45}),
        dict(causes=["rampe_construite"],
             effects=["bloc_monte_rampe", "bloc_pose"], heure=13,
             progression={"pyramide": 0.65}),
        dict(effects=["organisation"], heure=16,
             progression={"pyramide": 0.8}),
        dict(effects=["retour"], heure=19,
             progression={"pyramide": 0.85}),
    ]),
    "ocean": (None, [
        dict(effects=["depart"], heure=6, nouveau_lieu=True),
        dict(effects=["decouverte"], heure=9, nouveau_lieu=True),
        dict(effects=["voyage"], heure=12, nouveau_lieu=True),
        dict(effects=["refuge"], heure=15, nouveau_lieu=True),
        dict(effects=["abysses"], heure=18, nouveau_lieu=True),
        dict(causes=["depart"], effects=["retour"], heure=20,
             nouveau_lieu=True),
    ]),
    "espace": (None, [
        dict(causes=["preparation"],
             effects=["decollage", "depart"],
             heure=6, progression={"voyage": 0.1}),
        dict(effects=["orbite"], heure=9,
             progression={"voyage": 0.3}),
        dict(effects=["station"], heure=12,
             progression={"voyage": 0.5}),
        dict(effects=["atterrissage_lune"], heure=15,
             progression={"voyage": 0.7}),
        dict(effects=["exploration"], heure=17,
             progression={"voyage": 0.85}),
        dict(causes=["decollage"], effects=["retour"], heure=20,
             progression={"voyage": 1.0}),
    ]),
    "montagne": (None, [
        dict(effects=["depart"], heure=7, nouveau_lieu=True),
        dict(causes=["preparation"], effects=["preparation"],
             heure=9, progression={"altitude": 0.2}),
        dict(effects=["ascension"], heure=11,
             progression={"altitude": 0.5}),
        dict(effects=["ascension"], heure=13,
             progression={"altitude": 0.8}),
        dict(effects=["sommet"], heure=15,
             progression={"altitude": 1.0}),
        dict(causes=["sommet_ou_ascension"],
             effects=["descente"], heure=18,
             progression={"altitude": 1.0}),
    ]),
    "maroc": (None, [
        dict(effects=["ouverture"], heure=8, nouveau_lieu=True),
        dict(effects=["commerce"], heure=10, nouveau_lieu=True),
        dict(causes=["argile_centree"], effects=["pot_fini"],
             heure=12),
        dict(causes=["tissage"], effects=["tapis_fini"],
             heure=15),
        dict(effects=["voyage"], heure=17, nouveau_lieu=True),
        dict(effects=["repas"], heure=20, nouveau_lieu=True),
    ]),
}


def evaluate_subject(subject, chapters):
    """Gate pré-rendu documentaire : chapitres + déclarations."""
    era, declarations = STORY_DECLARATIONS.get(
        subject, (None, [{}] * len(chapters)))
    merged = []
    for ch, decl in zip(chapters, declarations):
        merged.append({**ch, **decl})
    return evaluate_story(merged, era=era)


def status():
    good = evaluate_subject("egypte", [
        {"key": k, "title": k, "narration": ""} for k in
        ("aube-nil", "carriere", "traineau", "rampe", "scribe",
         "village")])
    bad = evaluate_story([
        {"key": "a", "scene": "voiture en Égypte ancienne",
         "facts": ["vehicule_en_mouvement", "aucun_pilote"],
         "effects": ["bloc_pose"], "heure": 18,
         "progression": {"pyramide": 0.8}},
        {"key": "b", "scene": "nuit soleil haut",
         "facts": ["nuit", "soleil_haut"], "heure": 6,
         "progression": {"pyramide": 0.2}}],
        era="egypte_ancienne")
    return {"ok": good["verdict"] == "GO"
            and bad["verdict"] == "NO-GO"
            and len(bad["defects"]) >= 5,
            "good_score": good["score"],
            "bad_score": bad["score"],
            "bad_codes": sorted({d["code"]
                                 for d in bad["defects"]}),
            "regles_implication": len(IMPLICATIONS),
            "contradictions": len(CONTRADICTIONS),
            "chaines_causales": len(CAUSAL)}


if __name__ == "__main__":
    if len(sys.argv) > 1:
        with open(sys.argv[1], encoding="utf-8") as fh:
            data = json.load(fh)
        result = evaluate_story(data["chapters"],
                                era=data.get("era")) \
            if isinstance(data, dict) and "chapters" in data \
            else evaluate_scene(data)
        print(json.dumps(result, ensure_ascii=False, indent=1))
        raise SystemExit(0 if result["verdict"] == "GO" else 2)
    print(json.dumps(status(), ensure_ascii=False, indent=1))
