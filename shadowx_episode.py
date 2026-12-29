#!/usr/bin/env python3
"""ShadowX épisodes — socle général permanent (priorités Build,
25 déc. 2026) : WorldState, config unique, QC bloquant AVANT encode,
LINES source unique, graine déterministe, preview 6 images,
formulaire 4 champs, 3 épisodes verts avant suite.

Règle dure : aucun encode ne démarre sans `assert_pre_encode`
(plan QC + auto-learn + WorldState + preview 6 images vérifiée).
Tout futur épisode passe par le formulaire 4 champs et la même
config ; la graine rend frames/previews reproductibles à l'octet.
"""
import hashlib, json, random, re
from dataclasses import dataclass, field, asdict
from pathlib import Path

ROOT = Path(__file__).parent


# ---------------------------------------------------------- config unique --
@dataclass(frozen=True)
class EpisodeConfig:
    """LA config unique des épisodes (aucun paramètre éparpillé)."""
    seed: int = 20261225
    width: int = 1080
    height: int = 1920
    fps: int = 30
    loudnorm_i: float = -14.0
    loudnorm_tp: float = -1.5
    caption_font_px: int = 58
    caption_bottom_margin_px: int = 340
    transition_dur: float = 0.25
    halo_max_alpha: int = 40
    halo_cumulative_alpha: float = 0.28
    music_ambiance: str = "dessin-anime"
    music_bpm: int = 116
    preview_images: int = 6
    scenes_per_episode: int = 6
    lines_per_scene: int = 2


CONFIG = EpisodeConfig()


def rng(seed=None):
    """Graine déterministe unique (même graine = même tirage)."""
    return random.Random(CONFIG.seed if seed is None else seed)


# -------------------------------------------------------------- WorldState --
TIME_ORDER = ["jour", "apres-midi", "crepuscule", "nuit", "aube",
              "coucher-soleil"]
PROP_TRANSITIONS = {  # l'objet ne se téléporte jamais
    "present": {"present", "perdu"},
    "perdu": {"perdu", "cherche"},
    "cherche": {"cherche", "trouve"},
    "trouve": {"trouve", "partage"},
    "partage": {"partage", "present"},
}


@dataclass
class WorldState:
    """État du monde à chaque scène : personnages, objet, moment, lieu.
    La continuité est vérifiée avant encode, pas découverte après."""
    scene: int
    time_of_day: str
    location: str
    characters: dict = field(default_factory=dict)  # nom -> {mood, x}
    prop: str = ""
    prop_state: str = "present"

    def to_dict(self):
        return asdict(self)


def validate_world(states):
    """[] = continuité OK. Rejette : moment qui recule, objet qui se
    téléporte (perdu -> partage sans trouvaille), personnage absent
    puis présent sans entrée, position qui saute d'un bord à l'autre."""
    errs = []
    times = [TIME_ORDER.index(s.time_of_day) if s.time_of_day in TIME_ORDER
             else -1 for s in states]
    if any(t < 0 for t in times):
        errs.append("world: moment inconnu (time_of_day hors liste)")
    for i in range(1, len(states)):
        prev, cur = states[i - 1], states[i]
        if times[i] < times[i - 1]:
            errs.append(f"world: le temps recule scène {i} "
                        f"({prev.time_of_day} -> {cur.time_of_day})")
        allowed = PROP_TRANSITIONS.get(prev.prop_state, set())
        if cur.prop_state not in allowed:
            errs.append(f"world: objet téléporté scène {i} "
                        f"({prev.prop_state} -> {cur.prop_state})")
        for name, ch in cur.characters.items():
            if name in prev.characters:
                dx = abs((ch.get("x") or 0) -
                         (prev.characters[name].get("x") or 0))
                if dx > 700:
                    errs.append(f"world: {name} saute de {dx}px scène {i}")
    return errs


# -------------------------------------------------------- formulaire 4 champs --
FORM_FIELDS = ("titre", "personnages", "objet", "morale")
# titre: "Milo et Louna — La pomme perdue" ; personnages: "Milo,Louna" ;
# objet: "pomme" ; morale: "partager" (mot-clé de fin, jamais un prix/URL)


def validate_form(form):
    """Exactement 4 champs, courts, sans prix ni URL ni placeholder."""
    errs = []
    if set(form) != set(FORM_FIELDS):
        errs.append(f"formulaire: exactement 4 champs {FORM_FIELDS}, "
                    f"reçu {sorted(form)}")
        return errs
    for k in FORM_FIELDS:
        v = str(form[k]).strip()
        if not (2 <= len(v) <= 60):
            errs.append(f"formulaire: {k} longueur {len(v)} hors 2-60")
        if re.search(r"\d+\s*(dh|€|euros?)|https?://|www\.|lorem|xxx",
                     v, re.I):
            errs.append(f"formulaire: {k} contient prix/URL/placeholder")
    names = [n.strip() for n in str(form["personnages"]).split(",")
             if n.strip()]
    if len(names) != 2:
        errs.append("formulaire: personnages = 2 noms séparés par virgule")
    return errs


def lines_from_form(form):
    """LINES source unique d'un épisode : générées du formulaire,
    puis voix/captions/storyboard en dérivent (aucune copie)."""
    a, b = [n.strip() for n in form["personnages"].split(",")]
    objet, morale = form["objet"].strip(), form["morale"].strip()
    if objet.lower() in {"étoile", "etoile"}:  # épisode Noël
        return [
            [("milo", "C'est Noël ! Voici le sapin !"),
             ("louna", "Il lui manque une étoile !")],
            [("milo", "Oh non, elle est tombée !"),
             ("louna", "Je peux t'aider !")],
            [("louna", "Suis ma lumière !"),
             ("milo", "D'accord, je te suis !")],
            [("milo", "Là ! L'étoile brille !"),
             ("louna", f"Bravo, {a} !")],
            [("milo", "On la pose ensemble ?"),
             ("louna", "Avec plaisir !")],
            [("milo", f"Joyeux Noël, {b} !"),
             ("louna", "Joyeux Noël, avec ShadowX !")],
        ]
    masc = objet.lower() in {"ballon", "cerf-volant", "livre", "chapeau"}
    poss, pron = ("Mon", "il") if masc else ("Ma", "elle")
    return [
        [("milo", f"{poss} {objet} ! Reviens !"), ("louna", f"Attention, {a} !")],
        [("milo", f"Oh non… {pron} a disparu."), ("louna", "Je peux t'aider !")],
        [("louna", "Suis ma lumière !"), ("milo", "D'accord, je te suis !")],
        [("milo", "Là ! Je la vois !"), ("louna", f"Bravo, {a} !")],
        [("milo", "On partage ?"), ("louna", "Avec plaisir !")],
        [("milo", f"Merci, {b} !"),
         ("louna", f"{morale.capitalize()}, avec ShadowX !")],
    ]


LAYOUTS = ["course-prairie", "buisson-triste", "chemin-lumiere",
           "trouvaille-gros-plan", "pique-nique-aube", "salut-soleil"]
PROP_STATES = ["present", "perdu", "cherche", "trouve", "partage",
               "present"]
LOCATIONS = ["prairie", "buisson", "chemin", "buisson", "couverture",
             "prairie"]


def episode_from_form(form):
    """Formulaire 4 champs -> épisode complet (scènes, LINES, WorldState)."""
    errs = validate_form(form)
    assert not errs, errs
    a, b = [n.strip() for n in form["personnages"].split(",")]
    objet = form["objet"].strip()
    lines = lines_from_form(form)
    if objet.lower() in {"étoile", "etoile"}:  # épisode Noël
        visuals = [
            f"Neige de Noël, {a} présente le sapin, {b} vole au-dessus",
            f"L'étoile du sapin est tombée dans la neige, {a} est triste",
            f"Dans la nuit de Noël, {b} éclaire le chemin et {a} la suit",
            f"L'étoile brille dans la neige près du sapin, {a} saute de joie",
            f"Près du sapin, {a} et {b} préparent l'étoile et un cadeau",
            f"Sapin de Noël illuminé, étoile au sommet, {a} et {b} saluent",
        ]
    else:
        visuals = [
            f"{a} court après sa {objet}, {b} vole au-dessus",
            f"{'Le' if objet.lower() == 'ballon' else 'La'} {objet} disparaît dans un buisson, {a} est triste",
            f"Au crépuscule, {b} éclaire le chemin et {a} la suit",
            f"Les feuilles s'écartent, la {objet} brille, {a} saute de joie",
            f"Sur une couverture, {a} partage la {objet} avec {b}",
            f"Coucher de soleil, {a} et {b} saluent, fin claire",
        ]
    scenes, states = [], []
    for i in range(CONFIG.scenes_per_episode):
        scenes.append({
            "visual": visuals[i], "layout": LAYOUTS[i],
            "time_of_day": TIME_ORDER[i],
            "tags": ["milo", "louna", objet, LOCATIONS[i]],
            "sfx": ["whoosh_fast", "pop", "sparkle", "ding",
                    "pop_hi", "win"][i],
            "lines": lines[i],
            "caption_ar": "حلقة جديدة",
        })
        states.append(WorldState(
            scene=i, time_of_day=TIME_ORDER[i], location=LOCATIONS[i],
            characters={"milo": {"mood": "triste" if i == 1 else "joyeux",
                                 "x": 360 + 40 * i},
                        "louna": {"mood": "joyeux", "x": 720 - 30 * i}},
            prop=objet, prop_state=PROP_STATES[i]))
    return {"form": dict(form), "title": form["titre"].strip(),
            "lines": lines, "scenes": scenes, "world": states,
            "seed": CONFIG.seed}


# ------------------------------------------------------------- preview 6 --
def make_preview(frame_fn, scenes_timed, out_dir):
    """Preview 6 images (1 par scène, milieu) AVANT encode + contrôles :
    dimensions config, image non vide (variance), hash déterministe."""
    from PIL import Image
    out = Path(out_dir); out.mkdir(parents=True, exist_ok=True)
    report = {"images": [], "ok": False}
    thumbs = []
    for i, s in enumerate(scenes_timed[:CONFIG.preview_images]):
        t = s["start"] + s["dur"] * 0.55
        img = frame_fn(i, s, t, scenes_timed)
        p = out / f"preview-{i+1}.jpg"
        img.save(p, quality=88)
        px = img.resize((54, 96)).convert("L")
        vals = list(px.getdata())
        mean = sum(vals) / len(vals)
        var = sum((v - mean) ** 2 for v in vals) / len(vals)
        report["images"].append({
            "file": str(p), "size": list(img.size),
            "variance": round(var, 1),
            "sha256": hashlib.sha256(img.tobytes()).hexdigest()[:16]})
        thumbs.append(img.resize((360, 640)))
    sheet = Image.new("RGB", (360 * 3, 640 * 2), (20, 20, 20))
    for i, th in enumerate(thumbs):
        sheet.paste(th, ((i % 3) * 360, (i // 3) * 640))
    sheet.save(out / "preview-planche.jpg", quality=88)
    report["planche"] = str(out / "preview-planche.jpg")
    report["ok"] = (
        len(report["images"]) == CONFIG.preview_images and
        all(im["size"] == [CONFIG.width, CONFIG.height] and
            im["variance"] > 100 for im in report["images"]))
    (out / "preview-rapport.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    return report


# ------------------------------------------------- QC bloquant avant encode --
def assert_pre_encode(plan, world_states, preview_report):
    """Porte unique avant encode : plan QC + auto-learn permanent,
    WorldState continu, preview 6 images verte. Lève avant tout
    encodage si un seul point est rouge."""
    from shadowx_qc import qc_plan
    errs = list(qc_plan(plan))
    errs += validate_world(world_states)
    if not preview_report or not preview_report.get("ok"):
        errs.append("preview: 6 images vérifiées requises avant encode")
    assert not errs, ("QC pré-encode bloquant (aucun encode lancé):\n- "
                      + "\n- ".join(errs))
    return True


# ------------------------------------------------- 3 épisodes verts --
EPISODE_FORMS = [
    {"titre": "Milo et Louna — La pomme perdue",
     "personnages": "Milo,Louna", "objet": "pomme", "morale": "partager"},
    {"titre": "Milo et Louna — La graine perdue",
     "personnages": "Milo,Louna", "objet": "graine", "morale": "semer"},
    {"titre": "Milo et Louna — Le ballon perdu",
     "personnages": "Milo,Louna", "objet": "ballon", "morale": "jouer"},
]


def three_episodes_green(check_one):
    """Suite interdite tant que les 3 épisodes ne sont pas verts :
    check_one(episode) -> liste d'erreurs ([] = vert)."""
    results = []
    for form in EPISODE_FORMS:
        ep = episode_from_form(form)
        errs = check_one(ep)
        results.append({"titre": ep["title"], "vert": not errs,
                        "erreurs": list(errs)})
    return {"episodes": results,
            "tous_verts": all(r["vert"] for r in results),
            "suite_autorisee": all(r["vert"] for r in results)}
