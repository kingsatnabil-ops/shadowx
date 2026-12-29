#!/usr/bin/env python3
"""ShadowX — moteur de scénarios depuis le cache (26 déc. 2026).

Le cache génère de NOUVEAUX scénarios : génération combinatoire
originale darija depuis la base (personnages / décors / dialogues /
recettes), dédup contre le registre des blagues, cohérence logique
bloquante, plans L0-L3 honnêtes (shadowx_claude_levels), prompts
Gemini pro / jobs Kaggle GPU gratuit, QC bloquant copie /
vulgarité / bouche visible sans lip-sync mesuré.

Nouveaux visages synthétiques originaux + personnages complets :
fiches canoniques (nom, rôle, caractère, voix, tenue, physique,
relations, scénarios), références requises, prompts de génération,
identité anti-ressemblance. Entrée cache GO seulement après QC
preuve mesuré — candidat sinon, jamais servi/nommé avant.

Limite honnête : ShadowX local sans GPU ne crée pas de nouveau
visage photoréaliste ; L3 = Gemini pro/Flow/Wan GPU gratuit une
fois, puis cache GO réutilisable à coût génération 0. Rien publié.
"""
import hashlib
import itertools
import json
import random
import re
from pathlib import Path

import shadowx_claude_levels as levels
from shadowx_qardouch import COPY_RE, RELIGIOUS_MOCKERY_RE, VULGAR_RE

ROOT = Path(__file__).resolve().parent
FACES_FILE = ROOT / "data" / "synthetic-faces.json"
CHARACTERS_FILE = ROOT / "data" / "characters.json"
SCENARIOS_DIR = ROOT / "data" / "scenarios"

# ------------------------------------------------------------- base --
# Décors lisibles + objets compatibles (cohérence lieu/objet).
LOCATIONS = {
    "salon-marocain": {"label": "salon marocain", "style": "sketch-darija",
                       "decor": "Moroccan living room, zellige wall, "
                                "low table, warm lamp light",
                       "objects": ["أتاي", "البراد", "المدمة", "الكنبة"]},
    "cafe": {"label": "café marocain", "style": "qardouch",
             "decor": "small Moroccan café, zellige counter, round "
                      "metal table, mint tea glasses",
             "objects": ["القهوة", "الكرسي", "الطاولة"]},
    "chambre-aube": {"label": "chambre marocaine à l'aube",
                     "style": "qardouch",
                     "decor": "Moroccan bedroom at dawn, zellige "
                              "headboard, white bedding, warm lamp",
                     "objects": ["المخدة", "الخبز", "المنبه"]},
    "souk-jus": {"label": "stand de jus au souk", "style": "sketch-darija",
                 "decor": "orange juice stand in a Moroccan souk, "
                          "crates of oranges, morning light",
                 "objects": ["العصير", "البرتقال", "الكاس"]},
    "salon-caire": {"label": "salon familial au Caire",
                    "style": "sketch-famille-egyptienne",
                    "decor": "Cairo family living room, sofa, tea tray, "
                             "warm evening light",
                    "objects": ["الكنافة", "الشاي", "الصينية"]},
    "patisserie": {"label": "pâtisserie de quartier", "style": "qardouch",
                   "decor": "small neighbourhood pastry shop, glass "
                            "counter, trays of msemen and chebakia",
                   "objects": ["المسمن", "الشباكية", "العسل"]},
    "atelier-horlogerie": {"label": "atelier d'horlogerie",
                           "style": "qardouch",
                           "decor": "tiny watch repair workshop, wooden "
                                    "bench, magnifying lamp, wall clocks",
                           "objects": ["الساعة", "المنبه", "المفتاح"]},
}

# Mécaniques originales (structure, jamais les gags de référence).
# Slots : {a} demandeur, {b} négociateur, {obj} objet du lieu.
MECHANICS = {
    "condition-absurde": {
        "roles": ["demande", "refus", "condition-1", "condition-2",
                  "chute-boucle"],
        "templates": [
            "{b}، خاصك تجيب {obj} دابا قبل ما يسالي",
            "نزيد غير شوية، {obj} ما غاديش يهرب",
            "واخا، بشرط تقول ل{obj} بسلامة قدامي",
            "وإلا قال ليا بقى، غادي نبقى معاه",
            "{obj} ما كيهضرش يا {b}، نوض جيبو",
        ]},
    "negociation-prix": {
        "roles": ["demande", "refus", "condition-1", "condition-2",
                  "chute-boucle"],
        "templates": [
            "{b}، خلص {obj} ديالك، الحساب كيستنى",
            "خلص نتا، أنا غير ضيف عند {obj}",
            "بشرط تطلب من {obj} يعطيك الدراهم",
            "وإلا سكت، هو اللي غادي يخلص",
            "{obj} ساكت يا {b}، إذن خلص حسابك",
        ]},
    "objet-temoin": {
        "roles": ["demande", "refus", "condition-1", "condition-2",
                  "chute-boucle"],
        "templates": [
            "{b}، شكون حرك {obj} من بلاصتو؟",
            "ماشي أنا، {obj} تحرك بوحدو",
            "بشرط {obj} يشهد بلي نتا بريء",
            "وإلا سكت، السكوت علامة الرضا",
            "{obj} ساكت يا {b}، إذن نتا اللي حركتيه",
        ]},
    "rendez-vous": {
        "roles": ["demande", "refus", "condition-1", "condition-2",
                  "chute-boucle"],
        "templates": [
            "{b}، {obj} كيستناك من الصباح",
            "خليه يستنى، أنا مشغول كنستنى",
            "بشرط تقول ل{obj} علاش تأخرتي",
            "وإلا ما جاوبش، هو اللي تأخر",
            "{obj} ما كيجاوبش يا {b}، نوض ليه نتا",
        ]},
    "promesse": {
        "roles": ["demande", "refus", "condition-1", "condition-2",
                  "chute-boucle"],
        "templates": [
            "{b}، وعدتيني ب{obj} البارح",
            "الوعد باقي، غير {obj} هو اللي تأخر",
            "بشرط تعتذر ل{obj} قدامي",
            "وإلا قبل الاعتذار، صافي تسامحنا",
            "{obj} قبل يا {b}، دابا جيب الوعد",
        ]},
}


# Variantes de phrasé par mécanique (anti-répétition, dédup mesurée).
TEMPLATE_VARIANTS = {
    "condition-absurde": [
        "{b}، {obj} خاصو يجي دابا، السوق غادي يسد",
        "صبري عليا، {obj} عندو موعد مع النوم",
        "واخا، بشرط تفيق {obj} بصوتك قدامي",
        "وإلا ما فاقش، النوم هو اللي ربح",
        "{obj} فاق يا {b}، غير نتا اللي باقي ناعس",
    ],
    "objet-temoin": [
        "{b}، {obj} تبدل من بلاصتو، شكون لمسو؟",
        "أنا غير دزت، {obj} هو اللي تزحزح",
        "بشرط تحلف قدام {obj} بلي ما لمستيهش",
        "وإلا حلف هو عليا، صافي بريء",
        "{obj} ما حلفش يا {b}، إذن اللمسة ديالك",
    ],
    "promesse": [
        "{b}، فين هو {obj} اللي وعدتيني بيه؟",
        "الوعد في الطريق، {obj} غير تعطل شوية",
        "بشرط تكتب الاعتذار ل{obj} بيدك",
        "وإلا قراه وقبل، تسامحنا",
        "{obj} قبل الاعتذار يا {b}، فين هو الوعد دابا؟",
    ],
}

TRANSLITERATION_RE = re.compile(
    r"\b(tkchab|t9chab|lmdamma|mdamma|kardouch|qardouch|atay|"
    r"khobz|qahwa)\b", re.I)
# Termes arabes imposés (règle التكشيطة/المدمة du 25 déc. 2026).
REQUIRED_TERMS = {"takchita": "التكشيطة", "mdamma": "المدمة"}


def load_characters():
    try:
        return json.loads(CHARACTERS_FILE.read_text(
            encoding="utf-8")).get("characters", [])
    except (ValueError, OSError):
        return []


def servable_characters():
    return [c for c in load_characters()
            if not c.get("requires_cache_face")]


def blocked_characters():
    return [c for c in load_characters()
            if c.get("requires_cache_face")]


# ------------------------------------------- personnages complets --
# Nouveaux personnages 100 % synthétiques originaux. Statut candidat :
# requires_cache_face=True tant qu'aucun clip GO n'est ingéré.
NEW_CHARACTERS = [
    {
        "id": "nour-patissiere", "name": "نور", "name_fr": "Nour",
        "synthetic": True, "requires_cache_face": True,
        "role": "pâtissière de quartier, tient la boutique du coin",
        "caractere": ["chaleureux", "malin", "bavard"],
        "voice": "ar-MA-MounaNeural", "voice_pitch_semitones": 1.5,
        "voice_rate": 1.02,
        "tenue": "tablier blanc brodé rouge, foulard jaune moutarde, "
                 "manches relevées",
        "physique": "femme adulte originale, visage rond, yeux noisette, "
                    "sourire large, grain de beauté joue gauche, "
                    "silhouette moyenne",
        "relations": {"kardouch": "cliente fidèle, il négocie chaque "
                                   "msemen",
                      "salma-tkchab": "amies, échange recettes contre "
                                      "broderie"},
        "lieux": ["patisserie", "cafe"],
        "scenarios": ["condition-absurde", "promesse"],
        "dialogue_signature": "المسمن سخون، والقلب سخون كتر!",
    },
    {
        "id": "omar-facteur", "name": "عمر", "name_fr": "Omar",
        "synthetic": True, "requires_cache_face": True,
        "role": "facteur de la médina, connaît toutes les ruelles",
        "caractere": ["calme", "drole", "sage"],
        "voice": "ar-MA-JamalNeural", "voice_pitch_semitones": -1.0,
        "voice_rate": 0.98,
        "tenue": "casquette bleue, sacoche cuir marron, chemise "
                 "rayée bleu clair",
        "physique": "homme adulte original, visage allongé, moustache "
                    "fine, lunettes rondes, silhouette élancée",
        "relations": {"youssef-djellaba": "voisins, thé du vendredi",
                      "kardouch-vendeur-jus": "livre les oranges du stand"},
        "lieux": ["cafe", "souk-jus", "salon-marocain"],
        "scenarios": ["rendez-vous", "objet-temoin"],
        "dialogue_signature": "الرسالة وصلات، غير صاحبها تأخر!",
    },
    {
        "id": "lina-horlogere", "name": "لينا", "name_fr": "Lina",
        "synthetic": True, "requires_cache_face": True,
        "role": "horlogère, répare les montres de tout le quartier",
        "caractere": ["sec", "malin", "fier"],
        "voice": "ar-MA-MounaNeural", "voice_pitch_semitones": 2.5,
        "voice_rate": 1.06,
        "tenue": "gilet gris à poches, loupe d'horloger au front, "
                 "cheveux attachés",
        "physique": "femme adulte originale, visage fin, yeux verts, "
                    "sourcils marqués, silhouette menue",
        "relations": {"kardouch": "il lui doit une réparation depuis "
                                  "un mois",
                      "nour-patissiere": "échange montre réparée contre "
                                         "chebakia"},
        "lieux": ["atelier-horlogerie", "cafe"],
        "scenarios": ["negociation-prix", "rendez-vous"],
        "dialogue_signature": "الوقت ما كيستناش، غير قردوش كيستنى!",
    },
]

# Références requises avant toute génération L3 d'un nouveau visage.
REFERENCE_VIEWS = ["frontale neutre", "trois-quarts gauche",
                   "trois-quarts droite", "profil", "sourire"]


def canonical_face_sheet(char):
    """Fiche canonique d'un visage synthétique original."""
    return {
        "id": char["id"], "name": char["name"], "name_fr": char["name_fr"],
        "synthetic": True, "real_person": False,
        "status": "candidat", "requires_cache_face": True,
        "role": char["role"], "caractere": char["caractere"],
        "voice": char["voice"], "tenue": char["tenue"],
        "physique": char["physique"], "relations": char["relations"],
        "lieux": char["lieux"], "scenarios": char["scenarios"],
        "references_required": REFERENCE_VIEWS,
        "references_present": [],
        "anti_ressemblance": {
            "regle": "aucune photo de personne réelle, aucun nom réel, "
                     "aucune demande de ressemblance dans les prompts",
            "arcface_cosine_min_intra": levels.IDENTITY_COSINE_MIN,
            "arcface_std_max": levels.IDENTITY_STD_MAX,
            "samples_min": levels.IDENTITY_SAMPLES_MIN,
            "similarite_max_autre_personne": 0.40,
            "mesure": None,
        },
        "cache_entry": "GO seulement après QC preuve mesuré "
                       "(identité + planche + sous-titres exacts), "
                       "candidat jamais servi/nommé avant",
        "prompt_generation": generation_prompt(char),
    }


def generation_prompt(char, location_id=None, lines=None):
    loc = LOCATIONS.get(location_id or char["lieux"][0], {})
    prompt = (
        f"Photorealistic vertical 9:16 video, 10 seconds, one fixed "
        f"shot. Original fictional character {char['name_fr']} "
        f"({char['name']}): {char['physique']}, wearing {char['tenue']}. "
        f"Setting: {loc.get('decor', 'Moroccan interior, warm light')}. "
        f"Identity locked across the whole clip, natural skin, five "
        f"fingers, no morphing, no text, no logo, no watermark, no "
        f"resemblance to any real person.")
    if lines:
        dialogue = " ".join(f"«{t}»" for _, t in lines)
        prompt += (f" Spoken Moroccan darija dialogue, exact lines in "
                   f"order: {dialogue}")
    return prompt


def kaggle_job(scenario):
    """Job GPU gratuit Kaggle (Wan) — prêt, jamais lancé sans ordre."""
    return {
        "job": f"scenario-{scenario['id']}",
        "provider": "kaggle-gpu-gratuit", "paid": False,
        "model": "Wan2.2 TI2V-5B int8 (recette Colab T4 prouvée) "
                 "ou S2V-14B dialogue fp8+block-swap",
        "accelerator": "GPU T4 x2", "quota_h_semaine": 30,
        "prompt": scenario["prompt_gemini"],
        "negative": "morphing, extra fingers, text, logo, watermark, "
                    "real person likeness, vulgar gesture",
        "references": scenario.get("references", []),
        "qc_proof_required": {
            "arcface_cosine_min": levels.IDENTITY_COSINE_MIN,
            "arcface_std_max": levels.IDENTITY_STD_MAX,
            "samples_min": levels.IDENTITY_SAMPLES_MIN,
            "syncnet_lse_c_min": levels.LSE_C_MIN,
            "syncnet_lse_d_max": levels.LSE_D_MAX,
            "phash_hamming_min_vs_cache": 10,
        },
        "launch": "refusé sans ordre explicite + vérification "
                  "téléphone Kaggle (déjà faite 26 déc. 2026)",
    }


def admit_face_to_cache(sheet, proof):
    """Entrée cache GO seulement après QC preuve mesuré. Sinon refus."""
    defects = []
    proof = proof or {}
    ident = {"arcface_cosine": proof.get("arcface_cosine"),
             "std": proof.get("std"), "samples": proof.get("samples")}
    if not levels.identity_ok({"identity": ident}):
        defects.append("identité non mesurée au seuil ArcFace "
                       f"(cosine>={levels.IDENTITY_COSINE_MIN}, "
                       f"std<{levels.IDENTITY_STD_MAX}, "
                       f">={levels.IDENTITY_SAMPLES_MIN} images)")
    if proof.get("similarite_autre_personne") is None:
        defects.append("anti-ressemblance non mesurée (similarité "
                       "max autre personne absente = refus)")
    elif float(proof["similarite_autre_personne"]) > 0.40:
        defects.append("ressemblance autre personne > 0,40, rejet")
    if proof.get("qc_verdict") != "GO":
        defects.append("QC fichier non GO, entrée cache refusée")
    if not proof.get("synthetic_declared"):
        defects.append("déclaration synthétique absente, refus")
    if len(proof.get("references") or []) < len(REFERENCE_VIEWS):
        defects.append(f"références incomplètes "
                       f"({len(proof.get('references') or [])}/"
                       f"{len(REFERENCE_VIEWS)} vues)")
    if defects:
        return {"verdict": "NO-GO", "status": "candidat",
                "requires_cache_face": True, "defects": defects}
    return {"verdict": "GO", "status": "cache_go",
            "requires_cache_face": False, "defects": [],
            "sheet_id": sheet["id"]}


def save_faces(path=FACES_FILE):
    sheets = [canonical_face_sheet(c) for c in NEW_CHARACTERS]
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(
        {"schema": "shadowx-synthetic-faces-1", "faces": sheets},
        ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(p)
    return sheets


# --------------------------------------------------------- scénarios --
NAME_AR = {"salma-tkchab": "سلمى", "youssef-djellaba": "يوسف",
           "kardouch-vendeur-jus": "كاردوش", "ren-dojo": "رين",
           "kai-cimes": "كاي", "kardouch": "قردوش"}


def _name(char):
    return NAME_AR.get(char["id"], char["name"])


def build_scenario(mechanic, char_a, char_b, location_id, objet,
                   variant=0):
    """Scénario combinatoire original depuis la base."""
    mech = MECHANICS[mechanic]
    templates = mech["templates"]
    if variant and mechanic in TEMPLATE_VARIANTS:
        templates = TEMPLATE_VARIANTS[mechanic]
    loc = LOCATIONS[location_id]
    lines = []
    speakers = [char_a, char_b, char_a, char_b, char_a]
    for role, template, speaker in zip(mech["roles"],
                                       templates, speakers):
        text = template.format(a=_name(char_a), b=_name(char_b),
                               obj=objet).replace("لال", "لل")
        lines.append({"role": role, "speaker_id": speaker["id"],
                      "speaker": _name(speaker),
                      "voice": speaker.get("voice", "ar-MA-JamalNeural"),
                      "text": text, "caption": text})
    sid = hashlib.sha256(
        f"{mechanic}|{char_a['id']}|{char_b['id']}|{location_id}|"
        f"{objet}".encode()).hexdigest()[:10]
    scenario = {
        "id": f"sc-{sid}", "mechanic": mechanic, "variant": variant,
        "location": location_id, "location_label": loc["label"],
        "objet": objet,
        "characters": [char_a["id"], char_b["id"]],
        "lines": lines,
        "demande": lines[0]["text"], "chute": lines[-1]["text"],
        "duree_estimee_s": round(sum(len(l["text"].split())
                                     for l in lines) / 2.2, 1),
        "references": [],
    }
    scenario["prompt_gemini"] = (
        f"Photorealistic vertical 9:16 video, 10 seconds, one fixed "
        f"shot. Setting: {loc['decor']}. Two original fictional "
        f"characters in contrasted outfits, logical scale and "
        f"eyelines, natural skin, five fingers, no morphing, no "
        f"text, no logo, no watermark, no resemblance to any real "
        f"person. Spoken Moroccan darija dialogue, exact lines in "
        f"order: " + " ".join(f"«{l['text']}»" for l in lines))
    scenario["job_kaggle"] = kaggle_job(scenario)
    scenario["plans"] = scenario_plans(scenario, char_a, char_b)
    return scenario


def scenario_plans(scenario, char_a, char_b):
    """Plans L2 (cache voix off) et L3 (génération) honnêtes."""
    dialogue = [l["text"] for l in scenario["lines"]]
    blocked = bool(char_a.get("requires_cache_face")
                   or char_b.get("requires_cache_face"))
    l2 = {
        "level_claimed": "L2", "label": "nouvelle blague sur cache "
                                        "(voix off/réaction)",
        "dialogue_source": "voiceover_new", "new_joke": True,
        "voiceover": True, "voiceover_no_mouth": True,
        "mouth_visible": False,
        "shots": [{"kind": k, "mouth_visible": False, "dur": 2.0}
                  for k in ("reaction", "objet", "dos", "reaction",
                            "objet")],
        "dialogue": dialogue,
        "source_style": LOCATIONS[scenario["location"]]["style"],
    }
    if blocked:
        # Personnage sans visage GO : jamais servi/nommé en L2.
        l2["character_blocked"] = True
    l3 = {
        "level_claimed": "L3", "label": "génération",
        "generative_model": "gemini-pro-ou-wan-kaggle",
        "new_pixels": True, "new_face": blocked,
        "dialogue_source": "voiceover_new", "new_joke": True,
        "mouth_visible": True, "dialogue": dialogue,
        "prompt": scenario["prompt_gemini"],
        "note": "GO seulement après identité/lip-sync mesurés + QC "
                "preuve ; prompt prêt, rien lancé sans ordre",
    }
    return {"L2": l2, "L3": l3}


# Lieux compatibles par personnage servable (cohérence casting).
SERVABLE_LIEUX = {
    "kardouch": ["cafe", "chambre-aube", "salon-caire", "patisserie",
                 "atelier-horlogerie"],
    "salma-tkchab": ["salon-marocain", "cafe", "patisserie"],
    "youssef-djellaba": ["salon-marocain", "cafe", "souk-jus"],
    "kardouch-vendeur-jus": ["souk-jus", "cafe"],
    "ren-dojo": [], "kai-cimes": [],
}


def qc_scenario(scenario, jokes=None):
    """QC bloquant : copie, vulgarité, cohérence, dédup, bouche."""
    defects = []

    def defect(code, message):
        defects.append({"code": code, "severity": "critical",
                        "message": message})

    lines = scenario.get("lines") or []
    texts = [l["text"] for l in lines]
    joined = " ".join(texts)
    if len(lines) != 5:
        defect("structure", f"{len(lines)} répliques != 5")
    speakers = [l["speaker_id"] for l in lines]
    if len(speakers) == 5 and not (
            speakers[0] == speakers[2] == speakers[4]
            and speakers[1] == speakers[3]
            and speakers[0] != speakers[1]):
        defect("alternance", "locuteurs non alternés A/B/A/B/A")
    loc = LOCATIONS.get(scenario.get("location"))
    if not loc:
        defect("lieu", "lieu inconnu de la base, refusé")
    elif scenario.get("objet") not in loc["objects"]:
        defect("coherence_lieu_objet",
               f"objet {scenario.get('objet')} absent du lieu "
               f"{scenario.get('location')}, incohérent")
    if texts and scenario.get("objet") not in texts[0]:
        defect("demande_sans_objet", "demande sans l'objet concret")
    if texts and scenario.get("objet") not in texts[-1]:
        defect("chute_sans_boucle", "chute sans retour sur l'objet "
                                    "(pas de boucle)")
    if len(texts) == 5 and "بشرط" not in texts[2]:
        defect("condition_1", "condition temps 1 sans بشرط")
    if len(texts) == 5 and "وإلا" not in texts[3]:
        defect("condition_2", "condition temps 2 sans وإلا")
    for l in lines:
        if l["caption"] != l["text"]:
            defect("caption_voix", "sous-titre != voix, refusé")
        if TRANSLITERATION_RE.search(l["caption"]):
            defect("translitteration",
                   f"translittération interdite en sous-titre: "
                   f"{l['caption']}")
    if VULGAR_RE.search(joined):
        defect("vulgarite", "vulgarité bloquée")
    if COPY_RE.search(joined) or RELIGIOUS_MOCKERY_RE.search(joined):
        defect("copie_reference",
               "gag/dialogue de référence ou moquerie religieuse "
               "bloqué")
    for cid in scenario.get("characters") or []:
        lieux = SERVABLE_LIEUX.get(cid)
        if lieux is not None and scenario.get("location") not in lieux:
            defect("coherence_personnage_lieu",
                   f"{cid} hors de ses lieux cache {lieux}, "
                   f"casting incohérent refusé")
    joke = levels.check_joke(texts, jokes)
    if not joke["ok"]:
        defect("dedup", joke["message"])
    # Plans L0-L3 : bouche visible nouvelle blague sans lip-sync.
    plan_verdicts = {}
    for lvl, plan in (scenario.get("plans") or {}).items():
        verdict = levels.evaluate(plan, jokes)
        plan_verdicts[lvl] = verdict["verdict"]
        if lvl == "L2" and verdict["verdict"] != "GO" \
                and not plan.get("character_blocked"):
            defect("plan_l2", f"plan L2 voix off refusé: "
                              f"{[d['code'] for d in verdict['defects']]}")
    return {"verdict": "GO" if not defects else "NO-GO",
            "defects": defects, "joke": joke,
            "plan_verdicts": plan_verdicts,
            "counts": {"critical": len(defects), "major": 0,
                       "minor": 0}}


def generate_scenarios(count=5, seed=20261226, jokes=None):
    """Génération combinatoire déterministe, dédup + QC GO seulement.

    Sélection : 1 scénario par nouveau personnage synthétique
    (lieu/mécanique de sa fiche, partenaire de ses relations,
    plan L3 prompt) + scénarios personnages servables cache (L2
    voix off), puis combinatoire libre si count > 5.
    """
    rng = random.Random(seed)
    servable = servable_characters()
    by_id = {c["id"]: c for c in servable + NEW_CHARACTERS}
    jokes = levels.load_jokes() if jokes is None else list(jokes)
    wanted = []
    for i, new in enumerate(NEW_CHARACTERS):
        partner_id = next((r for r in new["relations"] if r in by_id),
                          servable[0]["id"])
        location_id = new["lieux"][0]
        wanted.append((new["scenarios"][0], new, by_id[partner_id],
                       location_id,
                       LOCATIONS[location_id]["objects"][i % len(
                           LOCATIONS[location_id]["objects"])], i % 2))
    servable_pairs = [("kardouch", "youssef-djellaba", "cafe",
                       "القهوة", "negociation-prix", 0),
                      ("salma-tkchab", "youssef-djellaba",
                       "salon-marocain", "البراد", "objet-temoin", 1),
                      ("kardouch-vendeur-jus", "salma-tkchab",
                       "souk-jus", "العصير", "rendez-vous", 0)]
    for a, b, loc, obj, mech, var in servable_pairs:
        if a in by_id and b in by_id:
            wanted.append((mech, by_id[a], by_id[b], loc, obj, var))
    combos = [(m, a, b, loc, obj, rng.randrange(2))
              for m in MECHANICS for loc in LOCATIONS
              for obj in LOCATIONS[loc]["objects"]
              for a, b in itertools.permutations(servable, 2)]
    rng.shuffle(combos)
    wanted += combos
    out, seen = [], []
    for mechanic, char_a, char_b, location_id, objet, variant in wanted:
        if len(out) >= count:
            break
        if char_a["id"] == char_b["id"]:
            continue
        scenario = build_scenario(mechanic, char_a, char_b,
                                  location_id, objet, variant)
        texts = [l["text"] for l in scenario["lines"]]
        if any(levels.joke_similarity(" ".join(texts), " ".join(s_))
               >= levels.JOKE_SIMILARITY_MAX for s_ in seen):
            continue
        verdict = qc_scenario(scenario, jokes)
        if verdict["verdict"] != "GO":
            continue
        scenario["qc"] = verdict
        scenario["nature"] = (
            "scénario nouveau généré depuis le cache (base "
            "personnages/décors/dialogues/recettes) ; L2 voix "
            "off si visages GO, sinon L3 prompt génération ; "
            "pas un montage présenté régénération")
        out.append(scenario)
        seen.append(texts)
        jokes = jokes + [{"id": scenario["id"], "lines": texts,
                          "fingerprint":
                          levels.joke_fingerprint(texts)}]
    return out


def inventory_gaps():
    """Inventaire des manques du cache pour scénarios/visages."""
    inv = levels.inventory()
    return {
        "inventaire": inv,
        "manques": [
            {"quoi": "visages GO قردوشة/Hajja/Yassine + 3 nouveaux "
                     "synthétiques (نور/عمر/لينا)",
             "pourquoi": "candidats requires_cache_face, jamais "
                         "servis/nommés avant clip GO",
             "route": "L3 Gemini pro (limite vidéo jusqu'à demain) "
                      "ou Wan Kaggle GPU gratuit, 1 clip/personnage, "
                      "QC preuve identité/lip-sync, puis cache GO"},
            {"quoi": "lip-sync mesuré (SyncNet/MuseTalk)",
             "pourquoi": "bouche visible + nouvelle blague refusée "
                         "sans mesure LSE-C>=6/LSE-D<=8",
             "route": "notebook Kaggle 04 MuseTalk prêt ; en "
                      "attendant voix off + réaction/dos/objet"},
            {"quoi": "encodeur Qwen Kaggle (OOM/BLAS)",
             "pourquoi": "keyframe Qwen-Image-Edit mort RAM/VRAM/"
                         "BLAS sur T4, aucun keyframe produit",
             "route": "modèle plus léger fp16, 1 famille à la fois, "
                      "kernel restart après OOM, ou Wan TI2V-5B"},
            {"quoi": "voix darija locale durable",
             "pourquoi": "Edge TTS = service Microsoft non officiel, "
                         "commercial bloqué au manifeste",
             "route": "Chatterbox Multilingual (MIT) Kaggle ou voix "
                      "réelle consentante"},
            {"quoi": "références multi-vues par personnage",
             "pourquoi": "identité L3 exige >=20 images mesurées",
             "route": "20-40 frames clips GO + 5 vues canoniques "
                      "par nouveau visage"},
            {"quoi": "GPU gratuit garanti",
             "pourquoi": "Kaggle 30 h/sem, Colab quotas non publiés, "
                         "Gemini limite quotidienne",
             "route": "jobs idempotents reprenables, cache d'abord, "
                      "1 plan à la fois"},
        ],
        "modules": ["shadowx_scenario (ce module)",
                    "shadowx_claude_levels L0-L3",
                    "shadowx_qardouch style/QC",
                    "shadowx_brain raisonnement base",
                    "shadowx_memory_core mémoire",
                    "shadowx_kaggle_pipeline notebooks 01-05",
                    "shadowx_variant_qc nouveauté/lip-sync"],
        "donnees": ["data/characters.json",
                    "data/synthetic-faces.json",
                    "data/jokes-registry.json",
                    "data/memory/*.json + shadowx.db",
                    "data/scenarios/scenarios.json"],
        "limites_honnetes": [
            "aucun nouveau visage photoréaliste en local sans GPU",
            "montage/compositing != génération, jamais étiqueté ainsi",
            "blague drôle non garantie : processus + dédup seulement",
            "GPU gratuit jamais garanti, quotas réels",
            "QC fichier GO != réalisme à l'œil, jugement final Nabil",
        ],
    }


def status():
    scenarios = generate_scenarios(5)
    sheets = [canonical_face_sheet(c) for c in NEW_CHARACTERS]
    refused = admit_face_to_cache(sheets[0], {})
    mouth = qc_scenario({**scenarios[0], "plans": {"L2": {
        "dialogue_source": "tts_new", "new_joke": True,
        "mouth_visible": True, "dialogue": ["x"]}}}) \
        if scenarios else {"verdict": "NO-GO"}
    return {
        "ok": len(scenarios) == 5
        and all(s["qc"]["verdict"] == "GO" for s in scenarios)
        and refused["verdict"] == "NO-GO"
        and mouth["verdict"] == "NO-GO",
        "scenarios": len(scenarios),
        "scenario_ids": [s["id"] for s in scenarios],
        "nouveaux_personnages": [c["id"] for c in NEW_CHARACTERS],
        "visages_candidats": len(sheets),
        "entree_cache_sans_preuve": refused["verdict"],
        "bouche_sans_lipsync": mouth["verdict"],
        "manques": len(inventory_gaps()["manques"]),
    }


if __name__ == "__main__":
    print(json.dumps(status(), ensure_ascii=False, indent=1))
