#!/usr/bin/env python3
"""ShadowX — fabrication de NOUVELLES vidéos en local (28 déc. 2026).

Exigence Nabil: « il faut qu'il soit capable de faire ça » — fabriquer
de nouvelles vidéos, pas seulement servir le cache.

Réponse honnête en deux voies, toutes deux gratuites:
1. **Moteur local ShadowX (ce module)** — génération procédurale réelle
   sur CPU, immédiate, sans GPU, sans clé, sans navigateur: le prompt
   est analysé (lieu, action, moment, personnages), une scène NOUVELLE
   est composée (décor en parallaxe, personnages articulés avec visage,
   chorégraphie combat/marche/danse/conduite, caméra, particules,
   musique synthétisée), rendue image par image (PIL + ffmpeg), QC
   mesuré (ffprobe, mouvement, loudness, 1re frame), nouveauté prouvée
   par hash de spec + registre anti-doublon, puis nourrit le cache en
   quarantaine QC (feed v5). Même prompt + seed différent = vidéo
   différente; même prompt + même seed = refus doublon.
   Style par défaut (28 déc. soir, retour Nabil « style humain »):
   humain-max — personnage grand dans le cadre, proportions et
   marche naturelles (balancement hanches/épaules opposé, flexion
   genoux/coudes, appuis pieds), visage/anatomie/mains détaillés,
   peau et tissu ombrés, lumière clé/remplissage/rasante, décor
   en profondeur. Prompt « 3D » = 3D volumétrique; « 2D » = plat.
   v5 (retour Nabil « pas jolie ni sensée »): récit lisible
   (marcher vers un but, agir, conséquence), palette feutrée,
   profil élégant, audio adapté à la scène, aucun bandeau titre.
   v6 (retour Nabil « encore améliorer à maximum »): cinéma
   pictural — récit en 5 temps, constellation finale, lumière
   du livre sur le visage, robe à plis et voile, cheveux
   ondulés, voie lactée, bloom/vignette/grain, audio stéréo.
   v7 (28 déc. soir): +3 lieux (souk, café, cuisine/maison)
   et +2 actions (course, lecture assise), foule visible dans
   les lieux peuplés (souk/café/ville), récits but -> action ->
   conséquence (courir à travers le souk jusqu'à l'étal et
   saluer le marchand; lire au café et tourner la page),
   audio stéréo pour les nouveaux lieux/actions.
   + lieu « sous-marin » / action « nage » (29 déc.): récif
   corallien pictural CPU (eau turquoise, rayons de soleil,
   coraux, bancs de poissons, tortue qui nage, bulles),
   aucun personnage humain, aucun texte/logo.
   Étiqueté honnêtement: humain stylisé CPU, pas du maillage
   GPU/Pixar, jamais vendu comme photoréaliste.
2. **Photoréaliste L3** — Wan2.2 sur Kaggle GPU gratuit headless
   (`shadowx_generation_worker.py`), dès que le jeton Kaggle de Nabil
   est déposé; Flow/Gemini pour les clips héros.

Règles dures respectées: pilote visible si véhicule, gens visibles si
lieu peuplé, aucun logo/plaque/texte de marque, aucun fondu
d'ouverture, -14 LUFS, montage != génération (ici c'est de la
génération: aucun pixel ne vient du cache), paid=false, rien publié.
"""
import argparse
import hashlib
import json
import math
import os
import random
import re
import subprocess
import sys
import time
import unicodedata
import wave
from pathlib import Path

import numpy as np
from PIL import (Image, ImageChops, ImageDraw, ImageEnhance,
                 ImageFilter, ImageFont)

ROOT = Path(__file__).resolve().parent
REGISTRY = ROOT / "data" / "new-video-registry.json"
W, H, FPS = 1280, 720, 24
# Formats de sortie respectés (29 déc. 2026, test ChatGPT : vertical
# 9:16 demandé, 16:9 livré en silence). La scène est composée en
# 1280x720 puis cadrée dans le format exact demandé (fond flouté
# étiqueté, aucun sujet coupé) ; le QC vérifie les dimensions.
FORMATS = {"16:9": (1280, 720), "9:16": (720, 1280),
           "1:1": (960, 960), "4:5": (720, 900)}


def normalize_format(value=None, prompt=""):
    """Format explicite prioritaire, sinon lu dans le prompt.

    Retourne (format, source) ; format inconnu explicite = ValueError
    (jamais de substitution silencieuse)."""
    if value:
        v = str(value).strip().lower().replace(" ", "").replace("/", ":")
        aliases = {"vertical": "9:16", "portrait": "9:16",
                   "reel": "9:16", "reels": "9:16", "short": "9:16",
                   "shorts": "9:16", "tiktok": "9:16",
                   "horizontal": "16:9", "paysage": "16:9",
                   "landscape": "16:9", "carre": "1:1",
                   "carré": "1:1", "square": "1:1"}
        v = aliases.get(v, v)
        if v not in FORMATS:
            raise ValueError(
                f"format inconnu: {value!r} "
                f"(acceptés: {', '.join(FORMATS)}, vertical, "
                "horizontal, carré)")
        return v, "explicite"
    p = _norm(prompt)
    # ratios écrits tels quels d'abord (9:16, 9/16, 16:9…)
    m = re.search(r"(?<![0-9])(9\s*[:/]\s*16|16\s*[:/]\s*9|"
                  r"1\s*[:/]\s*1|4\s*[:/]\s*5)(?![0-9])", p)
    if m:
        return m.group(1).replace(" ", "").replace("/", ":"), "prompt"
    if _hits(p, ["vertical", "verticale", "portrait", "reel",
                 "reels", "short", "shorts", "tiktok"]):
        return "9:16", "prompt"
    if _hits(p, ["carre", "square"]):
        return "1:1", "prompt"
    if _hits(p, ["horizontal", "horizontale", "paysage",
                 "landscape"]):
        return "16:9", "prompt"
    return "16:9", "defaut"


def _frame_to_format(frame, fmt, fill=False):
    """Cadre la scène composée dans le format exact, sans couper le
    sujet : fond = même image agrandie/floutée/assombrie, scène nette
    entière centrée. 16:9 = image inchangée."""
    tw, th = FORMATS[fmt]
    if (tw, th) == (W, H):
        return frame
    if fill:
        # Pub explicative verticale : plein cadre natif par
        # recadrage central, jamais bande 16:9 dans fond flou
        # (rejeté par Nabil). Sujet central entier, texte ensuite.
        scale = max(tw / W, th / H)
        img = frame.resize((int(W * scale) + 2,
                            int(H * scale) + 2), Image.LANCZOS)
        x = (img.width - tw) // 2; y = (img.height - th) // 2
        return img.crop((x, y, x + tw, y + th))
    scale = max(tw / W, th / H)
    bg = frame.resize((int(W * scale) + 2, int(H * scale) + 2),
                      Image.LANCZOS)
    x = (bg.width - tw) // 2; y = (bg.height - th) // 2
    bg = bg.crop((x, y, x + tw, y + th)).filter(
        ImageFilter.GaussianBlur(28))
    bg = ImageEnhance.Brightness(bg).enhance(0.72)
    # recadrage latéral doux (10 %/côté, sujet central entier) :
    # la scène nette remplit mieux le vertical, bandes réduites
    crop = frame.crop((int(W * 0.10), 0, int(W * 0.90), H))
    fg_w = tw
    fg_h = int(crop.height * tw / crop.width)
    if fg_h > th:
        fg_h = th; fg_w = int(crop.width * th / crop.height)
    fg = crop.resize((fg_w, fg_h), Image.LANCZOS)
    bg.paste(fg, ((tw - fg_w) // 2, (th - fg_h) // 2))
    return bg

# ---------------------------------------------------------------- prompt
LOCATIONS = {
    # Prioritaire sur « plage » (voir parse_prompt): un récif ou une
    # tortue marine ne doit jamais retomber en marche sur le sable.
    "sous-marin": ["sous-marin", "sous marin", "sous-marine",
                   "sous marine", "underwater", "recif", "corail",
                   "coraux", "corallien", "coral", "reef",
                   "tortue marine", "tortue de mer", "sea turtle",
                   "poissons tropicaux", "poisson tropical",
                   "tropical fish", "plongee", "diving", "snorkeling",
                   "snorkel"],
    "plage": ["plage", "plages", "beach", "beaches", "mer", "sea", "ocean", "oceans", "sable", "شاطئ", "بحر"],
    "ville": ["ville", "city", "rue", "street", "urbain", "مدينة",
              "parapluie", "umbrella", "pluie", "rain", "مظلة", "مطر"],
    "foret": ["foret", "forest", "bois", "jungle", "غابة"],
    "desert": ["desert", "dunes", "sahara", "صحراء"],
    "montagne": ["montagne", "mountain", "sommet", "neige", "snow", "جبل"],
    "route": ["route", "routes", "voiture", "voitures", "car", "cars", "supercar", "supercars", "sportscar", "cabriolet", "conduite", "conduire", "conduit", "drive", "driving",
              "autoroute", "cotiere", "سيارة"],
    "bibliotheque": ["bibliotheque", "library", "livres", "books",
                     "etoiles", "stars", "مكتبة"],
    # v7: « marché » normalisé = « marche » (l'action) — jamais le mot
    # seul comme lieu, seulement en locution, sinon « marche en ville »
    # partirait au souk.
    "souk": ["souk", "bazaar", "bazar", "medina", "etal", "etals",
             "epices", "spices", "market", "marketplace", "au marche",
             "du marche", "marche aux", "سوق"],
    "cafe": ["cafe", "coffee", "bistrot", "terrasse", "مقهى"],
    "cuisine": ["cuisine", "kitchen", "maison", "house", "home", "frigo",
                "refrigerator", "riad", "مطبخ", "منزل", "ثلاجة"],
}
ACTIONS = {
    "combat": ["combat", "fight", "bagarre", "arts martiaux", "karate",
               "boxe", "boxing", "mma", "قتال"],
    "danse": ["danse", "dance", "dancing", "رقص"],
    "marche": ["marche", "walk", "walking", "promenade", "مشي",
               "parapluie", "umbrella", "pluie", "rain", "مظلة"],
    "conduite": ["conduite", "conduire", "conduit", "drive", "driving", "volant", "قيادة"],
    "salut": ["salut", "hello", "bonjour", "salue", "wave"],
    "course": ["course", "courir", "court", "courent", "sprint",
               "running", "run", "runs", "jogging", "جري", "يركض"],
    "lecture": ["lecture", "lire", "lit", "lisant", "reading", "read",
                "reads", "assis", "assise", "sitting", "seated",
                "livre", "book", "roman", "novel", "يقرأ"],
    "nage": ["nage", "nager", "nageant", "swim", "swimming",
             "plongee", "diving", "snorkeling", "snorkel"],
}
# Lieux où des gens doivent être visibles (règle logique de scène).
POPULATED = ("souk", "cafe", "ville", "plage")
TIMES = {
    "coucher": ["coucher", "sunset", "crepuscule", "golden", "غروب"],
    "nuit": ["nuit", "night", "minuit", "etoile", "ليل"],
    "jour": ["jour", "day", "matin", "morning", "نهار"],
}
SKIN = [(141, 85, 54), (198, 134, 92), (232, 183, 148), (110, 66, 42),
        (170, 108, 72)]
HAIR = [(28, 20, 16), (58, 38, 22), (16, 14, 14), (96, 64, 34),
        (40, 28, 44)]
OUTFITS = [((38, 92, 96), (34, 38, 56)), ((122, 59, 62), (40, 36, 52)),
           ((166, 124, 70), (52, 44, 40)), ((62, 84, 110), (30, 34, 48)),
           ((92, 70, 110), (34, 32, 48)), ((196, 178, 150), (92, 58, 58))]


def _norm(s):
    s = unicodedata.normalize("NFKD", (s or "").lower())
    return "".join(c for c in s if not unicodedata.combining(c))


_NEG = (" no ", " not ", " sans ", " pas de ", " aucun", " never ",
        "non ", "ni ", " jamais ", "n'est pas ", "isn't ", "don't ")


def _hits(p, words):
    """Occurrences en MOTS ENTIERS (28 déc. 2026).

    Bug corrigé : le matching par sous-chaîne faisait matcher « mer »
    dans « camera » et « premium » — tout brief long de Claude/ChatGPT
    (parapluie, promo) retombait en combat sur la plage. Les mentions
    niées (« no fighting », « sans combat ») ne comptent pas.
    """
    out = []
    for w in words:
        for m in re.finditer(r"(?<![a-z0-9])" + re.escape(w) +
                             r"(?![a-z0-9])", p):
            # négation seulement dans la même clause et à proximité:
            # « pas de course, marche au souk » nie la course, pas
            # la marche ni le souk de la clause suivante.
            clause = re.split(r"[,;:.!?\n]",
                              p[max(0, m.start() - 32):m.start()])[-1]
            padded = " " + clause
            negated = False
            for n in _NEG:
                i = padded.rfind(n)
                if i >= 0 and len(padded) - (i + len(n)) <= 14:
                    negated = True
                    break
            if negated:
                continue
            # négation française en deux temps : « elle ne court pas »
            after = p[m.end():m.end() + 12]
            if (re.match(r"\s+pas(?![a-z0-9])", after)
                    and (" ne " in padded or " n'" in padded)):
                continue
            out.append(m.start())
    return out


def parse_prompt(prompt, seed=1, video_format=None):
    p = _norm(prompt)
    rng = random.Random(hashlib.sha256(
        f"{p}|{seed}".encode()).hexdigest())

    def pick(table, default):
        # Score = occurrences, bonus si le mot arrive tôt dans le
        # prompt (le sujet est annoncé en premier, les clauses
        # génériques de caméra/style viennent après).
        best, best_score = default, 0.0
        for k, words in table.items():
            hits = _hits(p, words)
            if not hits:
                continue
            score = len(hits) + max(
                0.0, 1.0 - min(hits) / max(1, len(p)))
            if score > best_score:
                best, best_score = k, score
        return best

    props = []
    if _hits(p, ["parapluie", "umbrella", "مظلة"]):
        props.append("parapluie")
    if _hits(p, ["pluie", "rain", "مطر", "averse", "storm"]):
        props.append("pluie")
    promo = bool(_hits(p, ["promo", "publicite", "publicitaire",
                           "publicitaires", "advert", "advertising",
                           "produit", "product", "presentation",
                           "shadowx", "slogan", "brand",
                           "application", "app"]))
    explicatif = bool(_hits(p, ["explicative", "explicatif",
                                "expliquer", "explication",
                                "comment ca marche",
                                "comment fonctionne", "tutoriel",
                                "explainer"]))
    singe = bool(_hits(p, ["singe", "monkey", "قردوش", "qardouch",
                           "kardouch"]))
    if singe:
        props.append("singe")
    location = pick(LOCATIONS, "ville")
    action = pick(ACTIONS, "marche")
    if "parapluie" in props or "pluie" in props:
        location, action = "ville", "marche"
    # 29 déc. 2026 (incident ChatGPT voiture/plage) : le mot
    # « ShadowX »/promo ne doit JAMAIS écraser une scène explicite.
    # Avant : « supercar ShadowX sur plage » -> ville/salut/nuit.
    explicit_scene = bool(
        _hits(p, [w for words in LOCATIONS.values() for w in words])
        or _hits(p, [w for words in ACTIONS.values() for w in words])
        or _hits(p, ["voiture", "voitures", "supercar", "cabriolet"]))
    # 29 déc. 2026, retour Nabil 😢 sur la pub explicative : le
    # repli ville/salut donnait un bonhomme géant qui salue en
    # ville, sans rapport avec l'application, même image 10 s,
    # titre doublé coupé. Une pub d'application sans scène
    # explicite est une scène APPLICATION (interface animée,
    # aucun humain), jamais un personnage de remplissage.
    app_promo = bool(promo and not explicit_scene
                     and "parapluie" not in props)
    if app_promo:
        location, action = "application", "presentation"
    if promo:
        props.append("promo")
    if explicatif:
        # 29 déc. 2026 : ChatGPT a livré une affiche inventée,
        # Claude a demandé une clarification. Le mode explicatif
        # porte le script canonique dans la vidéo elle-même.
        props.append("explicatif")
    # logique de scène v7: un véhicule implique la route (pilote
    # visible), mais courir/marcher sur une route reste possible;
    # pas de course ni de conduite dans une bibliothèque (récit
    # marche, danse ou lecture assise seulement).
    # Voiture + plage explicite (29 déc. 2026, test ChatGPT) : le
    # lieu demandé reste « plage » — l'ancien forçage location=route
    # faisait échouer le QC sémantique de l'agent. La scène est une
    # route côtière DEVANT la plage (mer/sable/gens visibles,
    # voiture sur asphalte, jamais sur le sable), pilote visible.
    car_beach = bool(
        _hits(p, ["voiture", "voitures", "supercar", "cabriolet",
                  "car", "cars"])
        and _hits(p, LOCATIONS["plage"]))
    if car_beach:
        location, action = "plage", "conduite"
        for pr in ("plage", "route_cotiere"):
            if pr not in props:
                props.append(pr)
    elif action == "conduite":
        location = "route"
    elif location == "route" and _hits(
            p, ["voiture", "voitures", "car", "cars", "supercar",
                "cabriolet", "volant", "autoroute", "سيارة"]):
        action = "conduite"
    if location == "bibliotheque" and action not in ("danse", "lecture"):
        action = "marche"
    # Sous-marin prioritaire sur plage/promo/parapluie: dès qu'un mot
    # du lieu est présent (non nié), c'est un récif et ça nage — pas
    # un humain debout sur le sable, pas de pluie ni de titre.
    underwater = bool(_hits(p, LOCATIONS["sous-marin"]))
    if underwater:
        location, action = "sous-marin", "nage"
        props = [pr for pr in props
                 if pr not in ("parapluie", "pluie", "promo")]
    moment = pick(TIMES, "coucher" if location == "plage" else
                  "nuit" if location == "bibliotheque" else
                  rng.choice(["coucher", "jour", "coucher"]))
    if underwater and not _hits(p, [w for words in TIMES.values()
                                   for w in words]):
        moment = "jour"  # rayons de soleil par défaut, 1re frame claire
    if app_promo:
        moment = "jour"
    n = 0 if (underwater or app_promo) else \
        2 if action in ("combat", "danse") else 1
    if not underwater and not app_promo and any(
            w in p for w in ("deux", "two", "duo", "couple")):
        n = 2
    chars = []
    used = rng.sample(range(len(OUTFITS)), n)
    for i in range(n):
        chars.append({
            "skin": list(rng.choice(SKIN)), "hair": list(rng.choice(HAIR)),
            "top": list(OUTFITS[used[i]][0]),
            "bottom": list(OUTFITS[used[i]][1]),
            "hair_style": rng.choice(["court", "long", "chignon", "boucle"]),
            "scale": round(rng.uniform(0.94, 1.05), 3),
            "female": bool(rng.getrandbits(1)),
            "species": "singe" if (singe and i == 0) else "humain",
        })
        if _hits(p, ["femme", "woman", "fille", "girl", "madame"]):
            chars[-1]["female"] = True
            if chars[-1]["hair_style"] == "court":
                chars[-1]["hair_style"] = "long"
        if _hits(p, ["homme", "man", "garcon", "monsieur"]):
            chars[-1]["female"] = False
        if chars[-1]["species"] == "singe":
            chars[-1].update(skin=[176, 124, 84], hair=[96, 62, 38],
                             hair_style="court", female=False)
    title = None
    if "promo" in props and not underwater and not app_promo:
        # scène application : le wordmark est dans la composition,
        # une seule fois — l'ancien titre doré doublait le panneau
        # et était coupé par lui.
        title = "SHADOWX"
    elif "parapluie" in props and not underwater:
        title = "SOUS LA PLUIE"
    flat_2d = bool(_hits(p, ["2d", "dessin anime", "flat"]))
    explicit_3d = bool(_hits(p, ["3d", "trois dimensions"]))
    # Étiquette honnête: le récif est une animation picturale CPU,
    # jamais « humain-max » ni photoréaliste, même si le prompt dit 3D.
    style = ("motion-design-application" if app_promo else
             "animation-picturale-cpu" if underwater else
             "humain-2d-detaille" if flat_2d else
             "3d-volumetrique" if explicit_3d else "humain-max")
    recits = {
        ("souk", "course"): "but: un étal d'oranges au bout de l'allée; "
                            "action: courir à travers le souk peuplé; "
                            "conséquence: arrivée, salut au marchand "
                            "qui répond, orange en main",
        ("cafe", "lecture"): "but: un moment au café; action: lire "
                             "assis, tourner une page; conséquence: "
                             "vapeur de la tasse et scintillement "
                             "de l'histoire",
        ("cuisine", "lecture"): "but: un moment à la maison; action: "
                                "lire assis à table, tourner une "
                                "page; conséquence: vapeur de la "
                                "casserole et lumière de fenêtre",
        ("bibliotheque", "marche"): "but: le livre qui brille; action: "
                                    "traverser, le prendre, l'ouvrir; "
                                    "conséquence: les étoiles montent "
                                    "en constellation",
        ("plage", "conduite"): "but: avancer le long de la plage; "
                               "action: conduire sur la route "
                               "côtière, pilote visible mains au "
                               "volant, mer et gens en arrière-plan; "
                               "conséquence: la côte défile",
        ("route", "conduite"): "but: avancer; action: conduire, "
                               "pilote visible mains au volant; "
                               "conséquence: la route défile",
        ("sous-marin", "nage"): "but: traverser le récif; action: "
                                "une tortue marine nage entre les "
                                "coraux et les bancs de poissons "
                                "tropicaux; conséquence: bulles et "
                                "rayons de soleil dans l'eau "
                                "turquoise, aucun humain",
    }
    recit = recits.get((location, action),
                       f"but visible, {action} en {location}, "
                       "conséquence lisible dans le cadre")
    script_lines = (["SHADOWX", "1. Décris ta vidéo",
                     "2. CacheX réutilise ou génère",
                     "3. QC, droits, téléchargement"]
                    if (explicatif or app_promo) else [])
    if explicatif or app_promo:
        recit = ("but: expliquer ShadowX; action: décrire, "
                 "CacheX réutilise ou génère; conséquence: QC, "
                 "droits, téléchargement")
    fmt, fmt_source = normalize_format(video_format, prompt)
    spec = {"prompt": prompt, "seed": seed, "location": location,
            "format": fmt, "format_source": fmt_source,
            "width": FORMATS[fmt][0], "height": FORMATS[fmt][1],
            "action": action, "moment": moment, "characters": chars,
            "props": props, "title": title, "recit": recit,
            "script_lines": script_lines,
            "populated": location in POPULATED,
            "camera": rng.choice(["pan-droite", "zoom-lent", "pan-gauche"]),
            "palette_shift": rng.randint(-14, 14),
            "engine": "shadowx-new-video-7", "style": style,
            "render": {"dimension": ("pictural-cpu" if underwater else
                                     "2d" if flat_2d else
                                     "3d" if explicit_3d else "humain-max"),
                       "character": ("tortue marine, bancs de poissons, "
                                     "coraux; aucun personnage humain"
                                     if underwater else
                                     "proportions naturelles, marche "
                                     "biomecanique, visage detaille"),
                       "lighting": ("rayons de soleil sous-marins, eau "
                                    "turquoise degradee" if underwater
                                    else "key+fill+rim+ombre portee"),
                       "camera": ("travelling lent dans le recif"
                                  if underwater else
                                  "personnage grand, dolly-in, profondeur"),
                       "mesh_gpu": False},
            "photoreal": False, "paid": False}
    spec["spec_hash"] = hashlib.sha256(json.dumps(
        {k: v for k, v in spec.items() if k != "spec_hash"},
        sort_keys=True, ensure_ascii=False).encode()).hexdigest()
    return spec


# ---------------------------------------------------------------- registry
def _load_registry():
    try:
        return json.loads(REGISTRY.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"schema": "shadowx-new-video-1", "entries": {}}


def check_novelty(spec):
    reg = _load_registry()
    dup = spec["spec_hash"] in reg["entries"]
    return {"novel": not dup, "duplicate": dup,
            "registry_size": len(reg["entries"]),
            "spec_hash": spec["spec_hash"][:16]}


def _register(spec, out_path, sha):
    reg = _load_registry()
    reg["entries"][spec["spec_hash"]] = {
        "prompt": spec["prompt"], "seed": spec["seed"],
        "location": spec["location"], "action": spec["action"],
        "engine": spec.get("engine"), "recit": spec.get("recit"),
        "path": str(out_path), "sha256": sha}
    REGISTRY.parent.mkdir(parents=True, exist_ok=True)
    REGISTRY.write_text(json.dumps(reg, ensure_ascii=False, indent=1),
                        encoding="utf-8")


# ---------------------------------------------------------------- drawing
def _lerp(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def _shift(c, d):
    return tuple(max(0, min(255, v + d)) for v in c)


SKIES = {"jour": ((86, 168, 232), (196, 232, 248), (255, 244, 196)),
         "coucher": ((58, 44, 110), (238, 118, 84), (255, 196, 110)),
         "nuit": ((10, 14, 44), (34, 44, 92), (120, 140, 200))}


_SKY_CACHE = {}
_VIG_CACHE = None


def _sky(spec):
    key = (spec["moment"], spec["palette_shift"])
    if key in _SKY_CACHE:
        return _SKY_CACHE[key].copy()
    top, mid, low = SKIES[spec["moment"]]
    d = spec["palette_shift"]
    arr = np.zeros((H, W, 3), dtype=np.uint8)
    for y in range(H):
        t = y / H
        c = _lerp(top, mid, t * 2) if t < 0.5 else _lerp(mid, low, t * 2 - 1)
        arr[y, :, :] = _shift(c, d)
    img = Image.fromarray(arr)
    _SKY_CACHE[key] = img
    return img.copy()


def _font(size):
    for p in ("/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf",
              "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"):
        if os.path.exists(p):
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()


def _explicatif_overlay(frame, spec, t, duration):
    """Texte explicatif canonique, une étape par quart de vidéo.

    Appliqué APRÈS cadrage au format exact : en vertical, le texte
    reste entier dans les 720 px, jamais coupé par le recadrage.
    Aucune promesse inventée : seules les étapes réelles ShadowX.
    """
    lines = spec.get("script_lines") or []
    if not lines:
        return frame
    frac = min(0.999, max(0.0, t / max(0.1, duration)))
    label = lines[int(frac * len(lines))]
    img = frame.convert("RGBA")
    dr = ImageDraw.Draw(img, "RGBA")
    max_w = img.width - 56
    size = 46 if img.width >= 900 else 40
    while size > 20:
        f = _font(size)
        if dr.textlength(label, font=f) <= max_w:
            break
        size -= 2
    tw = dr.textlength(label, font=f)
    panel_h = size + 44
    y1 = img.height - 34
    y0 = y1 - panel_h
    dr.rounded_rectangle([24, y0, img.width - 24, y1], radius=22,
                         fill=(12, 10, 28, 205),
                         outline=(150, 120, 255, 220), width=3)
    dr.text(((img.width - tw) / 2, y0 + 20), label, font=f,
            fill=(250, 246, 235, 255))
    return img.convert("RGB")

def _app_promo_frame(spec, t, duration):
    """Pub explicative ShadowX : interface d'application animée.

    Remplace le repli ville/salut (bonhomme géant sans rapport,
    même image 10 s, titre doublé coupé — retour Nabil 29 déc.).
    Composition native au format exact, suréchantillonnée x2 :
    wordmark une seule fois, téléphone au centre dont l'écran
    change à chaque étape (idée -> prompt -> CacheX -> QC/
    téléchargement), panneau d'étape lisible en zone sûre,
    aucun humain, aucune promesse inventée.
    """
    tw, th = spec["width"], spec["height"]
    ss = 2
    w, h = tw * ss, th * ss
    frac = min(0.999, max(0.0, t / max(0.1, duration)))
    lines = spec.get("script_lines") or [
        "SHADOWX", "1. Décris ta vidéo",
        "2. CacheX réutilise ou génère",
        "3. QC, droits, téléchargement"]
    step = int(frac * len(lines))
    lp = frac * len(lines) - step  # progression dans l'étape
    ease = 1 - (1 - min(1.0, lp * 2.2)) ** 3

    # fond dégradé + halos, mis en cache (sinon ~16 s/frame de
    # vidéo, timeout côté agent) ; seuls points/téléphone bougent
    global _APP_BG_CACHE
    try:
        cache = _APP_BG_CACHE
    except NameError:
        cache = _APP_BG_CACHE = {}
    if (w, h) not in cache:
        arr = np.zeros((h, w, 3), dtype=np.uint8)
        top, mid, low = (26, 18, 64), (52, 36, 116), (16, 42, 92)
        for y in range(h):
            u = y / h
            arr[y, :, :] = _lerp(top, mid, u * 2) if u < 0.5 \
                else _lerp(mid, low, u * 2 - 1)
        base = Image.fromarray(arr).convert("RGBA")
        glow = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        gd = ImageDraw.Draw(glow)
        for cx, cy, r, col in (
                (0.12, 0.10, 0.34, (124, 82, 255, 120)),
                (0.92, 0.30, 0.30, (42, 160, 255, 105)),
                (0.50, 0.98, 0.42, (255, 92, 168, 70))):
            rr = r * w
            gd.ellipse([cx * w - rr, cy * h - rr, cx * w + rr,
                        cy * h + rr], fill=col)
        cache[(w, h)] = Image.alpha_composite(
            base, glow.filter(ImageFilter.GaussianBlur(60 * ss)))
    img = cache[(w, h)].copy()
    # grille de points en calque caché, défile par recadrage
    gap = 46 * ss
    dkey = ("dots", w, h)
    if dkey not in cache:
        dots = Image.new("RGBA", (w + gap, h), (0, 0, 0, 0))
        dd = ImageDraw.Draw(dots)
        for gx in range(0, w + gap, gap):
            for gy in range(0, h, gap):
                dd.ellipse([gx, gy, gx + 3 * ss, gy + 3 * ss],
                           fill=(255, 255, 255, 26))
        cache[dkey] = dots
    off = int((t * 9 * ss) % gap)
    img.alpha_composite(cache[dkey].crop((gap - off, 0,
                                          gap - off + w, h)))
    dr = ImageDraw.Draw(img, "RGBA")

    def font(size):
        return _font(int(size * ss))

    def center_text(cx, y, text, size, fill=(248, 246, 255, 255)):
        f = font(size)
        dr.text((cx - dr.textlength(text, font=f) / 2, y),
                text, font=f, fill=fill)
        return f

    portrait = th >= tw
    # en-tête : wordmark UNE fois, jamais doublé/coupé
    head_y = h * (0.045 if portrait else 0.05)
    center_text(w / 2, head_y, "S H A D O W X",
                54 if portrait else 44)
    center_text(w / 2, head_y + (74 if portrait else 60) * ss,
                "Le cache vidéo partagé gratuit",
                27 if portrait else 23, (196, 188, 240, 255))

    # téléphone centré, flottement léger
    ph = h * (0.565 if portrait else 0.60)
    pw = ph * 0.52
    px = (w - pw) / 2
    py = h * (0.175 if portrait else 0.20) \
        + math.sin(t * 1.6) * 6 * ss
    # ombre portée en calque caché (flou = coût principal/frame)
    shkey = ("shadow", int(pw), int(ph))
    if shkey not in cache:
        pad = 60 * ss
        shadow = Image.new("RGBA", (int(pw) + 2 * pad,
                                    int(ph) + 2 * pad),
                           (0, 0, 0, 0))
        ImageDraw.Draw(shadow).rounded_rectangle(
            [pad, pad, pad + pw, pad + ph], radius=44 * ss,
            fill=(0, 0, 0, 150))
        cache[shkey] = shadow.filter(
            ImageFilter.GaussianBlur(18 * ss))
    pad = 60 * ss
    img.alpha_composite(cache[shkey],
                        (int(px + 10 * ss - pad),
                         int(py + 22 * ss - pad)))
    dr = ImageDraw.Draw(img, "RGBA")
    dr.rounded_rectangle([px, py, px + pw, py + ph],
                         radius=44 * ss, fill=(14, 14, 26, 255),
                         outline=(150, 140, 220, 255), width=3 * ss)
    inset = 13 * ss
    sx, sy = px + inset, py + inset
    sw, sh = pw - 2 * inset, ph - 2 * inset
    # écran dégradé
    skey = ("scr", int(sw), int(sh))
    if skey not in cache:
        scr = np.zeros((int(sh), int(sw), 3), dtype=np.uint8)
        for y in range(int(sh)):
            scr[y, :, :] = _lerp((38, 30, 92), (18, 58, 118),
                                 y / sh)
        cache[skey] = Image.fromarray(scr).convert("RGBA")
    screen = cache[skey]
    mask = Image.new("L", screen.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle(
        [0, 0, sw, sh], radius=34 * ss, fill=255)
    img.paste(screen, (int(sx), int(sy)), mask)
    dr = ImageDraw.Draw(img, "RGBA")
    # encoche + barre d'état
    dr.rounded_rectangle([w / 2 - 52 * ss, sy + 10 * ss,
                          w / 2 + 52 * ss, sy + 30 * ss],
                         radius=10 * ss, fill=(10, 10, 20, 255))
    cx = w / 2
    slide = (1 - ease) * 46 * ss
    alpha = int(255 * min(1.0, lp * 3 + 0.15))

    def card(x, y, cw, ch, fill=(255, 255, 255, 26),
             outline=(170, 160, 255, 150)):
        dr.rounded_rectangle([x, y, x + cw, y + ch],
                             radius=20 * ss, fill=fill,
                             outline=outline, width=2 * ss)

    iy = sy + sh * 0.16 + slide
    if step == 0:
        # idée -> vidéo : bouton lecture qui pulse
        r = sw * 0.20 * (1 + 0.05 * math.sin(t * 3.2))
        cy = iy + r
        dr.ellipse([cx - r, cy - r, cx + r, cy + r],
                   fill=(124, 82, 255, alpha))
        dr.ellipse([cx - r * 1.22, cy - r * 1.22,
                    cx + r * 1.22, cy + r * 1.22],
                   outline=(190, 170, 255, 160), width=3 * ss)
        dr.polygon([(cx - r * 0.34, cy - r * 0.48),
                    (cx - r * 0.34, cy + r * 0.48),
                    (cx + r * 0.52, cy)],
                   fill=(255, 255, 255, alpha))
        center_text(cx, cy + r * 1.55, "Une idée", 40,
                    (248, 246, 255, alpha))
        center_text(cx, cy + r * 1.55 + 52 * ss, "devient vidéo",
                    40, (170, 220, 255, alpha))
        for i, lab in enumerate(("Décris", "Réutilise", "Télécharge")):
            cw = sw * 0.27
            x = sx + sw * 0.06 + i * (cw + sw * 0.035)
            y = sy + sh * 0.80
            card(x, y, cw, 52 * ss, fill=(38, 42, 96, 255))
            f = font(19)
            dr.text((x + (cw - dr.textlength(lab, font=f)) / 2,
                     y + 13 * ss), lab, font=f,
                    fill=(235, 232, 255, alpha))
    elif step == 1:
        center_text(cx, iy, "Décris ta vidéo", 34,
                    (248, 246, 255, alpha))
        bx, bw = sx + sw * 0.08, sw * 0.84
        by = iy + 84 * ss
        card(bx, by, bw, 118 * ss, fill=(10, 12, 34, 210))
        prompt_txt = "voiture sur la plage,\ncoucher du soleil"
        shown = prompt_txt[:int(len(prompt_txt)
                                 * min(1.0, lp * 1.5))]
        f = font(25)
        for i, ln in enumerate(shown.split("\n")):
            dr.text((bx + 22 * ss, by + 18 * ss + i * 38 * ss),
                    ln, font=f, fill=(240, 244, 255, alpha))
        if int(t * 2) % 2 == 0:  # curseur
            last = shown.split("\n")[-1]
            curx = bx + 24 * ss + dr.textlength(last, font=f)
            cury = by + 20 * ss + (shown.count("\n")) * 38 * ss
            dr.rectangle([curx, cury, curx + 3 * ss,
                          cury + 30 * ss],
                         fill=(150, 220, 255, alpha))
        gy = by + 152 * ss
        pulse = 1 + 0.03 * math.sin(t * 4)
        gw = bw * 0.72 * pulse
        dr.rounded_rectangle([cx - gw / 2, gy, cx + gw / 2,
                              gy + 64 * ss], radius=32 * ss,
                             fill=(124, 82, 255, alpha))
        center_text(cx, gy + 14 * ss, "Générer", 30,
                    (255, 255, 255, alpha))
        center_text(cx, gy + 92 * ss, "vertical 9:16 · 10 s", 21,
                    (180, 190, 235, alpha))
    elif step == 2:
        center_text(cx, iy, "CacheX décide", 34,
                    (248, 246, 255, alpha))
        center_text(cx, iy + 50 * ss, "avant de calculer", 23,
                    (180, 220, 255, alpha))
        for i, (lab, sub, col) in enumerate((
                ("Réutilise", "clip vérifié", (64, 210, 160)),
                ("Génère", "nouvelle scène", (150, 120, 255)))):
            cw = sw * 0.40
            x = sx + sw * 0.06 + i * (cw + sw * 0.08)
            y = iy + 118 * ss + (1 - ease) * (30 + i * 26) * ss
            card(x, y, cw, 190 * ss, fill=(12, 14, 40, 215))
            r = 30 * ss
            ccx, ccy = x + cw / 2, y + 58 * ss
            dr.ellipse([ccx - r, ccy - r, ccx + r, ccy + r],
                       fill=col + (alpha,))
            if i == 0:  # coche
                dr.line([(ccx - 15 * ss, ccy), (ccx - 4 * ss,
                         ccy + 12 * ss), (ccx + 17 * ss,
                         ccy - 14 * ss)],
                        fill=(255, 255, 255, alpha), width=6 * ss)
            else:  # étincelle
                for a in range(4):
                    ang = a * math.pi / 2 + t * 1.5
                    dr.line([(ccx, ccy),
                             (ccx + math.cos(ang) * 18 * ss,
                              ccy + math.sin(ang) * 18 * ss)],
                            fill=(255, 255, 255, alpha),
                            width=5 * ss)
            f = font(24)
            dr.text((x + (cw - dr.textlength(lab, font=f)) / 2,
                     y + 104 * ss), lab, font=f,
                    fill=(248, 246, 255, alpha))
            f2 = font(18)
            dr.text((x + (cw - dr.textlength(sub, font=f2)) / 2,
                     y + 140 * ss), sub, font=f2,
                     fill=(190, 196, 235, alpha))
        center_text(cx, iy + 348 * ss, "calculé une fois,",
                    24, (235, 232, 255, alpha))
        center_text(cx, iy + 384 * ss, "réutilisé par tous",
                    24, (170, 220, 255, alpha))
    else:
        center_text(cx, iy, "Vérifié, puis livré", 32,
                    (248, 246, 255, alpha))
        for i, lab in enumerate(("QC visuel", "Droits + consentement",
                                 "Aucun doublon")):
            y = iy + 76 * ss + i * 62 * ss
            bx, bw = sx + sw * 0.10, sw * 0.80
            card(bx, y, bw, 50 * ss, fill=(12, 14, 40, 200))
            done = lp * 3 > i + 0.4
            r = 15 * ss
            ccx, ccy = bx + 34 * ss, y + 25 * ss
            dr.ellipse([ccx - r, ccy - r, ccx + r, ccy + r],
                       fill=((64, 210, 160, alpha) if done
                             else (90, 96, 140, alpha)))
            if done:
                dr.line([(ccx - 8 * ss, ccy), (ccx - 2 * ss,
                         ccy + 7 * ss), (ccx + 9 * ss,
                         ccy - 8 * ss)],
                        fill=(255, 255, 255, alpha), width=4 * ss)
            f = font(20)
            dr.text((bx + 60 * ss, y + 12 * ss), lab, font=f,
                    fill=(240, 244, 255, alpha))
        # flèche téléchargement + badge MP4
        dy = iy + 292 * ss + math.sin(t * 3) * 5 * ss
        dr.line([(cx, dy), (cx, dy + 52 * ss)],
                fill=(150, 220, 255, alpha), width=8 * ss)
        dr.polygon([(cx - 20 * ss, dy + 40 * ss),
                    (cx + 20 * ss, dy + 40 * ss),
                    (cx, dy + 72 * ss)],
                   fill=(150, 220, 255, alpha))
        dr.arc([cx - 44 * ss, dy + 52 * ss, cx + 44 * ss,
                dy + 116 * ss], start=15, end=165,
               fill=(150, 220, 255, alpha), width=6 * ss)
        bw2 = 128 * ss
        dr.rounded_rectangle([cx - bw2 / 2, dy + 128 * ss,
                              cx + bw2 / 2, dy + 176 * ss],
                             radius=14 * ss,
                             fill=(124, 82, 255, alpha))
        center_text(cx, dy + 137 * ss, "MP4", 27,
                    (255, 255, 255, alpha))

    # panneau d'étape en zone sûre + progression segmentée
    label = lines[step]
    panel_h = (118 if portrait else 92) * ss
    y1 = h - (44 if portrait else 30) * ss
    y0 = y1 - panel_h
    dr.rounded_rectangle([36 * ss, y0, w - 36 * ss, y1],
                         radius=26 * ss, fill=(10, 10, 30, 225),
                         outline=(150, 120, 255, 230), width=3 * ss)
    size = 40 if portrait else 34
    while size > 20:
        f = font(size)
        if dr.textlength(label, font=f) <= w - 120 * ss:
            break
        size -= 2
    dr.text(((w - dr.textlength(label, font=f)) / 2,
             y0 + (20 if portrait else 14) * ss), label, font=f,
            fill=(250, 246, 235, 255))
    seg_w = (w - 72 * ss - 3 * 14 * ss) / 4
    sy2 = y1 - 34 * ss
    for i in range(4):
        x = 36 * ss + i * (seg_w + 14 * ss)
        dr.rounded_rectangle([x, sy2, x + seg_w, sy2 + 9 * ss],
                             radius=5 * ss,
                             fill=(70, 66, 120, 255))
        fill_frac = 1.0 if i < step else lp if i == step else 0.0
        if fill_frac > 0:
            dr.rounded_rectangle(
                [x, sy2, x + seg_w * fill_frac, sy2 + 9 * ss],
                radius=5 * ss, fill=(150, 120, 255, 255))
    out = img.convert("RGB").resize((tw, th), Image.LANCZOS)
    out = ImageEnhance.Color(out).enhance(1.04)
    out = ImageEnhance.Contrast(out).enhance(1.04)
    return out


def _fruit_pile(dr, cx, cy, r, cols, rng):
    """Pyramide de fruits feutrés (aucun texte, aucune marque)."""
    for row in range(3):
        n = 4 - row
        for i in range(n):
            x = cx + (i - (n - 1) / 2) * r * 1.55
            y = cy - row * r * 1.25
            col = cols[rng.randrange(len(cols))]
            dr.ellipse([x - r, y - r, x + r, y + r], fill=col)
            dr.ellipse([x - r * 0.45, y - r * 0.55, x - r * 0.05,
                        y - r * 0.15], fill=_shift(col, 42))


def _stall(dr, x, base, w, cols, t, rng, glow=True, tall=1.0):
    """Étal de souk: auvent rayé feutré, comptoir bois, fruits,
    caisses, lanterne. x = bord gauche, base = sol de l'étal."""
    hgt = w * 0.98 * tall
    ch = w * 0.98  # comptoir/fruits: hauteur standard même si
    # l'auvent est surélevé (étal-but, marchand visible dessous)
    top = base - hgt
    # montants + comptoir
    for px in (x + w * 0.04, x + w * 0.94):
        dr.line([px, base, px, top + hgt * 0.16], fill=(92, 64, 42),
                width=max(3, int(w * 0.022)))
    dr.rectangle([x, base - ch * 0.40, x + w, base], fill=(110, 78, 50))
    for i in range(5):
        px = x + w * (0.08 + i * 0.21)
        dr.line([px, base - ch * 0.38, px, base - 4],
                fill=(88, 60, 38), width=max(2, int(w * 0.012)))
    dr.rectangle([x - w * 0.03, base - ch * 0.45, x + w * 1.03,
                  base - ch * 0.39], fill=(140, 102, 66))
    # fruits sur le comptoir + caisses au sol
    fruit_cols = [(198, 130, 66), (170, 92, 72), (188, 158, 92),
                  (124, 142, 90), (152, 102, 104)]
    for i, fx in enumerate((0.20, 0.50, 0.80)):
        _fruit_pile(dr, x + w * fx, base - ch * 0.47, w * 0.045,
                    fruit_cols, rng)
    for cx0 in (x - w * 0.16, x + w * 1.02):
        dr.rectangle([cx0, base - ch * 0.20, cx0 + w * 0.20, base],
                     fill=(126, 92, 58))
        dr.line([cx0, base - ch * 0.13, cx0 + w * 0.20,
                 base - ch * 0.13], fill=(96, 68, 42),
                width=max(2, int(w * 0.012)))
        _fruit_pile(dr, cx0 + w * 0.10, base - ch * 0.22, w * 0.038,
                    fruit_cols, rng)
    # auvent rayé en trapèze (profondeur) + bord festonné
    aw_y0, aw_y1 = top, top + ch * 0.20
    n = 7
    for i in range(n):
        f0, f1 = i / n, (i + 1) / n
        col = cols[i % len(cols)]
        dr.polygon([(x - w * 0.06 + w * 1.12 * f0, aw_y1),
                    (x + w * 0.08 + w * 0.84 * f0, aw_y0),
                    (x + w * 0.08 + w * 0.84 * f1, aw_y0),
                    (x - w * 0.06 + w * 1.12 * f1, aw_y1)], fill=col)
        sx = x - w * 0.06 + w * 1.12 * (f0 + f1) / 2
        dr.ellipse([sx - w * 0.075, aw_y1 - w * 0.02, sx + w * 0.075,
                    aw_y1 + w * 0.055], fill=_shift(col, -16))
    dr.line([x - w * 0.06, aw_y1 + w * 0.03, x + w * 1.06,
             aw_y1 + w * 0.03], fill=(70, 48, 32),
            width=max(2, int(w * 0.014)))
    # lanterne suspendue, halo chaud qui balance
    lx = x + w * 0.90 + math.sin(t * 1.6 + x * 0.01) * w * 0.012
    ly = aw_y1 + ch * 0.13
    dr.line([x + w * 0.90, aw_y1, lx, ly - ch * 0.05],
            fill=(52, 40, 30), width=2)
    if glow:
        for gr in (w * 0.16, w * 0.10):
            dr.ellipse([lx - gr, ly - gr, lx + gr, ly + gr],
                       fill=(255, 190, 96, 34))
    dr.polygon([(lx - w * 0.035, ly - ch * 0.045),
                (lx + w * 0.035, ly - ch * 0.045),
                (lx + w * 0.05, ly + ch * 0.03),
                (lx - w * 0.05, ly + ch * 0.03)], fill=(196, 132, 58))
    dr.ellipse([lx - w * 0.022, ly - ch * 0.02, lx + w * 0.022,
                ly + ch * 0.022], fill=(255, 226, 156))


def _steam(dr, x, y, s, t, alpha=120):
    """Volutes de vapeur animées (tasse, casserole)."""
    for k in range(3):
        ph = (t * 0.55 + k / 3) % 1.0
        yy = y - ph * s * 2.6
        xx = x + math.sin(t * 2.2 + k * 2.1 + ph * 5) * s * 0.35
        r = s * (0.32 + ph * 0.55)
        a = int(alpha * (1 - ph) * min(1.0, ph * 5))
        dr.ellipse([xx - r, yy - r * 0.8, xx + r, yy + r * 0.8],
                   fill=(246, 248, 250, a))


def _pendant(dr, x, y_top, y_lamp, s, warm=(255, 206, 130)):
    dr.line([x, y_top, x, y_lamp], fill=(44, 36, 30), width=3)
    for gr in (s * 2.6, s * 1.7):
        dr.ellipse([x - gr, y_lamp - gr * 0.55, x + gr,
                    y_lamp + gr * 0.95], fill=warm + (30,))
    dr.polygon([(x - s, y_lamp + s * 0.55), (x + s, y_lamp + s * 0.55),
                (x + s * 0.42, y_lamp - s * 0.30),
                (x - s * 0.42, y_lamp - s * 0.30)], fill=(58, 52, 66))
    dr.ellipse([x - s * 0.36, y_lamp + s * 0.30, x + s * 0.36,
                y_lamp + s * 0.72], fill=(255, 232, 172))


def _background(spec, t, cam_x):
    img = _sky(spec)
    dr = ImageDraw.Draw(img, "RGBA")
    loc, moment = spec["location"], spec["moment"]
    rng = random.Random(spec["spec_hash"][:8])
    # sun / moon (jamais de soleil sous la pluie : logique de scène)
    raining = "pluie" in (spec.get("props") or [])
    sx = W * (0.78 if moment != "nuit" else 0.82) - cam_x * 0.2
    sy = H * (0.30 if moment == "coucher" else 0.18)
    r = 54 if moment != "nuit" else 34
    glow = (255, 190, 90, 70) if moment != "nuit" else (200, 215, 255, 50)
    if not raining:
        for gr in (r * 2.6, r * 1.8, r * 1.3):
            dr.ellipse([sx - gr, sy - gr, sx + gr, sy + gr], fill=glow)
        dr.ellipse([sx - r, sy - r, sx + r, sy + r],
                   fill=(255, 214, 120) if moment != "nuit"
                   else (232, 238, 252))
    if moment == "nuit":
        for _ in range(90):
            x, y = rng.uniform(0, W), rng.uniform(0, H * 0.55)
            dr.ellipse([x, y, x + 2.4, y + 2.4], fill=(255, 255, 255, 200))
    # clouds (parallax)
    for i in range(6):
        cx = (rng.uniform(0, W * 1.4) - cam_x * (0.3 + i * 0.08)
              - t * (6 + i * 2)) % (W + 320) - 160
        cy = 46 + i * 34 + rng.uniform(-8, 8)
        col = ((120, 130, 150, 190) if raining else
               (255, 255, 255, 150) if moment == "jour"
               else (255, 210, 190, 110))
        for dx, dy, rr in ((0, 0, 46), (44, 8, 36), (-46, 10, 34), (10, -16, 34)):
            dr.ellipse([cx + dx - rr, cy + dy - rr * 0.55,
                        cx + dx + rr, cy + dy + rr * 0.55], fill=col)
    # birds
    for i in range(5):
        bx = (i * 260 + t * 34) % (W + 120) - 60
        by = 96 + i * 22 + math.sin(t * 2 + i) * 7
        flap = math.sin(t * 9 + i * 1.7) * 7
        dr.line([bx - 15, by + flap, bx, by, bx + 15, by + flap],
                fill=(30, 34, 54, 210), width=3)
    horizon = int(H * 0.62)
    if loc == "plage":
        sea_top = _shift((24, 116, 168) if moment == "jour"
                         else (36, 74, 140), spec["palette_shift"])
        sea_bot = _shift((64, 186, 196) if moment == "jour"
                         else (88, 120, 180), spec["palette_shift"])
        for y in range(horizon, int(H * 0.80)):
            dr.line([0, y, W, y], fill=_lerp(
                sea_top, sea_bot, (y - horizon) / (H * 0.18)))
        # sun glitter + waves
        for i in range(46):
            y = horizon + 6 + i * 3.4
            spread = 26 + i * 2.6
            x = sx + math.sin(t * 2.4 + i * 1.3) * spread * 0.5 \
                + rng.uniform(-spread, spread)
            dr.line([x - 13, y, x + 13, y],
                    fill=(255, 224, 160, 130), width=2)
        for k in range(4):
            y = H * 0.795 + k * 13 + math.sin(t * 1.8 + k) * 4
            pts = [(x, y + math.sin(x / 90 + t * 2.2 + k) * 4)
                   for x in range(0, W + 40, 40)]
            dr.line(pts, fill=(255, 255, 255, 190 - k * 34), width=4)
        dr.rectangle([0, int(H * 0.815), W, H],
                     fill=_shift((238, 206, 150) if moment != "nuit"
                                 else (150, 132, 108),
                                 spec["palette_shift"]))
        for i in range(130):  # sand grain
            x, y = rng.uniform(0, W), rng.uniform(H * 0.83, H)
            dr.ellipse([x, y, x + 3, y + 2], fill=(210, 176, 120, 130))
        _palm(dr, W * 0.07 - cam_x * 0.7, H * 0.94, 1.15, t, -1)
        _palm(dr, W * 0.95 - cam_x * 0.7, H * 0.96, 0.9, t, 1)
        # beach umbrella + towel (populated place, no brand)
        ux = W * 0.80 - cam_x * 0.8
        dr.line([ux, H * 0.86, ux + 14, H * 0.99], fill=(120, 84, 52), width=5)
        for i, col in enumerate([(216, 64, 72), (246, 240, 228)] * 3):
            a0 = math.pi + i * math.pi / 6
            a1 = math.pi + (i + 1) * math.pi / 6
            dr.polygon([(ux, H * 0.855),
                        (ux + math.cos(a0) * 96, H * 0.855 + math.sin(a0) * 42),
                        (ux + math.cos(a1) * 96, H * 0.855 + math.sin(a1) * 42)],
                       fill=col)
    elif loc == "ville":
        for layer, (base, col) in enumerate(
                [(horizon + 26, (86, 92, 128)), (horizon + 66, (52, 58, 88))]):
            x = -((cam_x * (0.35 + layer * 0.3)) % 180) - 60
            r2 = random.Random(spec["spec_hash"][:6] + str(layer))
            while x < W + 80:
                bw, bh = r2.uniform(90, 170), r2.uniform(150, 330)
                fc = _shift(col, r2.randint(-12, 12))
                dep = 30 - layer * 8  # extrusion 3D: cote + toit
                dr.polygon([(x + bw, base - bh), (x + bw + dep, base - bh - dep * 0.62),
                            (x + bw + dep, base - dep * 0.62), (x + bw, base)],
                           fill=_shift(fc, -34))
                dr.polygon([(x, base - bh), (x + dep, base - bh - dep * 0.62),
                            (x + bw + dep, base - bh - dep * 0.62), (x + bw, base - bh)],
                           fill=_shift(fc, 26))
                dr.rectangle([x, base - bh, x + bw, base], fill=fc)
                for wy in range(int(base - bh) + 16, int(base) - 14, 30):
                    for wx in range(int(x) + 12, int(x + bw) - 14, 28):
                        lit = r2.random() < (0.75 if moment == "nuit" else 0.3)
                        dr.rectangle([wx, wy, wx + 13, wy + 17],
                                     fill=(255, 214, 120) if lit else (140, 160, 190))
                x += bw + r2.uniform(8, 30)
        dr.rectangle([0, horizon + 66, W, H], fill=(64, 66, 78))
        for x in range(-int(cam_x % 130), W, 130):
            dr.rectangle([x, H * 0.885, x + 64, H * 0.9], fill=(246, 220, 120))
    elif loc in ("foret", "montagne"):
        for layer, col in enumerate([(92, 130, 120), (58, 104, 82)]):
            base = horizon + 30 + layer * 52
            pts = [(-40, base)]
            r2 = random.Random(spec["spec_hash"][:6] + str(layer))
            for x in range(0, W + 160, 160):
                pts.append((x - cam_x * (0.2 + layer * 0.2) % 160,
                            base - r2.uniform(90, 210)))
                pts.append((x + 80 - cam_x * (0.2 + layer * 0.2) % 160, base))
            dr.polygon(pts + [(W + 40, base)], fill=col)
            if loc == "montagne":
                for px, py in pts[1:-1:2]:
                    dr.polygon([(px - 26, py + 40), (px, py), (px + 26, py + 40)],
                               fill=(246, 248, 252))
        dr.rectangle([0, horizon + 82, W, H],
                     fill=(74, 128, 72) if loc == "foret" else (120, 132, 128))
        if loc == "foret":
            for i in range(9):
                x = (i * 173 - cam_x * 0.85) % (W + 160) - 80
                _pine(dr, x, H * 0.99, 0.8 + (i % 3) * 0.22)
    elif loc == "desert":
        for layer, col in enumerate([(232, 186, 116), (220, 164, 92)]):
            base = horizon + 40 + layer * 66
            pts = [(x, base - 60 * math.sin(x / 340 + layer * 2.1 + cam_x / 900))
                   for x in range(-40, W + 60, 40)]
            dr.polygon(pts + [(W + 40, H), (-40, H)], fill=col)
        _palm(dr, W * 0.88 - cam_x * 0.7, H * 0.97, 1.0, t, 1)
    elif loc == "bibliotheque":
        # interieur: mur, fenetre arche etoilee, etageres en perspective
        dr.rectangle([0, 0, W, H], fill=(38, 30, 54))
        wx0, wy0, wx1, wy1 = W * 0.36, H * 0.06, W * 0.64, H * 0.62
        dr.rounded_rectangle([wx0 - 14, wy0 - 14, wx1 + 14, wy1 + 14],
                             radius=90, fill=(96, 68, 44))
        dr.rounded_rectangle([wx0, wy0, wx1, wy1], radius=80,
                             fill=(12, 18, 52))
        for _ in range(110):
            x, y = rng.uniform(wx0 + 12, wx1 - 12), rng.uniform(wy0 + 12, wy1 - 40)
            tw = 1.6 + 1.6 * abs(math.sin(t * 2.4 + x))
            dr.ellipse([x, y, x + tw, y + tw], fill=(255, 246, 210, 235))
        mx, my = W * 0.565, H * 0.17
        for gr in (64, 44):
            dr.ellipse([mx - gr, my - gr, mx + gr, my + gr],
                       fill=(210, 224, 255, 42))
        dr.ellipse([mx - 27, my - 27, mx + 27, my + 27], fill=(238, 242, 252))
        dr.ellipse([mx - 8, my - 20, mx + 34, my + 22], fill=(12, 18, 52))
        dr.line([W / 2, wy0, W / 2, wy1], fill=(96, 68, 44), width=9)
        dr.line([wx0, H * 0.36, wx1, H * 0.36], fill=(96, 68, 44), width=8)
        book_cols = [(122, 59, 62), (62, 84, 110), (74, 102, 84),
                     (166, 124, 70), (92, 70, 110), (196, 178, 150),
                     (54, 96, 102), (140, 84, 62)]
        for side in (-1, 1):  # etageres laterales fuyantes (perspective)
            r2 = random.Random(spec["spec_hash"][:6] + str(side))
            for row in range(4):
                y_top = H * (0.10 + row * 0.145)
                y_bot = y_top + H * 0.125
                x_in = W / 2 + side * W * 0.155
                x_out = W / 2 + side * W * 0.50
                shrink = 0.82  # bord interieur plus petit = profondeur
                yt_in = y_top + (y_bot - y_top) * (1 - shrink) / 2
                yb_in = y_bot - (y_bot - y_top) * (1 - shrink) / 2
                dr.polygon([(x_out, y_top), (x_in, yt_in), (x_in, yb_in),
                            (x_out, y_bot)], fill=(74, 50, 34))
                n = 15
                for i in range(n):
                    f0, f1 = i / n, (i + 0.82) / n
                    bx0 = x_out + (x_in - x_out) * f0
                    bx1 = x_out + (x_in - x_out) * f1
                    bh = r2.uniform(0.62, 0.94)
                    top0 = y_bot - (y_bot - y_top) * bh
                    top1 = yb_in - (yb_in - yt_in) * bh
                    col = book_cols[r2.randrange(len(book_cols))]
                    dr.polygon([(bx0, top0), (bx1, top1), (bx1, yb_in if side > 0 else y_bot),
                                (bx0, y_bot)], fill=col)
                    dr.line([(bx0, top0 + 8), (bx1, top1 + 8)],
                            fill=_shift(col, 52), width=3)
                dr.polygon([(x_out, y_bot), (x_in, yb_in),
                            (x_in, yb_in + 12), (x_out, y_bot + 16)],
                           fill=(104, 72, 46))  # planche, face superieure
        # sol parquet en perspective + tapis
        dr.polygon([(0, H * 0.68), (W, H * 0.68), (W, H), (0, H)],
                   fill=(92, 62, 40))
        for i in range(-6, 7):
            dr.line([(W / 2 + i * 46, H * 0.68), (W / 2 + i * 210, H)],
                    fill=(70, 46, 30), width=4)
        for f in (0.72, 0.78, 0.86, 0.95):
            dr.line([0, H * f, W, H * f], fill=(70, 46, 30, 150), width=3)
        dr.ellipse([W * 0.30, H * 0.80, W * 0.70, H * 0.985],
                   fill=(122, 44, 58))
        dr.ellipse([W * 0.335, H * 0.825, W * 0.665, H * 0.96],
                   outline=(222, 186, 120), width=5)
        for lx in (W * 0.20, W * 0.80):  # lampes suspendues, halo
            dr.line([lx, 0, lx, H * 0.13], fill=(30, 24, 20), width=4)
            for gr in (86, 56):
                dr.ellipse([lx - gr, H * 0.13 - gr * 0.6, lx + gr,
                            H * 0.13 + gr * 0.9], fill=(255, 196, 110, 34))
            dr.polygon([(lx - 42, H * 0.20), (lx + 42, H * 0.20),
                        (lx + 18, H * 0.125), (lx - 18, H * 0.125)],
                       fill=(52, 46, 64))
            dr.ellipse([lx - 15, H * 0.185, lx + 15, H * 0.235],
                       fill=(255, 226, 160))
    elif loc == "souk":
        # ruelle de souk v7: façades chaudes en perspective, arche
        # lumineuse au fond (le but), étals qui défilent en
        # parallaxe, lanternes, pavés qui défilent au sol.
        d = spec["palette_shift"]
        for side in (-1, 1):  # façades latérales fuyantes
            x_out = W / 2 + side * W * 0.52
            x_in = W / 2 + side * W * 0.17
            dr.polygon([(x_out, -10), (x_in, H * 0.16), (x_in, H * 0.72),
                        (x_out, H * 0.84)],
                       fill=_shift((172, 130, 96) if side < 0
                                   else (158, 116, 86), d))
            r2 = random.Random(spec["spec_hash"][:6] + f"souk{side}")
            for row in range(3):  # fenêtres à volets feutrés
                for col_i in range(3):
                    f = 0.18 + col_i * 0.30
                    wx = x_out + (x_in - x_out) * f
                    wy = H * (0.10 + row * 0.20) + (H * 0.05) * f
                    ww, wh = 52 - f * 22, 74 - f * 30
                    lit = r2.random() < 0.35
                    dr.rectangle([wx - ww / 2, wy, wx + ww / 2, wy + wh],
                                 fill=(255, 216, 140) if lit
                                 else (86, 96, 104))
                    dr.rectangle([wx - ww / 2 - 9, wy, wx - ww / 2 + 3,
                                  wy + wh], fill=(74, 104, 102))
                    dr.rectangle([wx + ww / 2 - 3, wy, wx + ww / 2 + 9,
                                  wy + wh], fill=(74, 104, 102))
        # arche du fond, lumière du matin au bout de l'allée
        ax0, ax1, ay0, ay1 = W * 0.40, W * 0.60, H * 0.14, H * 0.74
        dr.rounded_rectangle([ax0 - 16, ay0 - 16, ax1 + 16, ay1],
                             radius=110, fill=_shift((140, 102, 70), d))
        dr.rounded_rectangle([ax0, ay0, ax1, ay1], radius=96,
                             fill=(252, 222, 168) if moment != "nuit"
                             else (70, 74, 118))
        for gr in (150, 100):
            dr.ellipse([W / 2 - gr, H * 0.40 - gr, W / 2 + gr,
                        H * 0.40 + gr], fill=(255, 214, 140, 36))
        dr.polygon([(ax0 + 30, ay1), (W * 0.46, H * 0.34),
                    (W * 0.54, H * 0.34), (ax1 - 30, ay1)],
                   fill=(255, 240, 200, 90))  # rayon dans l'allée
        # sol pavé: bandes + pavés qui défilent à la vitesse caméra
        dr.rectangle([0, H * 0.78, W, H], fill=_shift((152, 120, 90), d))
        for i in range(-6, 7):
            dr.line([(W / 2 + i * 40, H * 0.78), (W / 2 + i * 220, H)],
                    fill=(122, 94, 68, 160), width=3)
        for row, (fy, sp, rw) in enumerate(
                [(0.815, 110, 34), (0.865, 150, 48), (0.93, 205, 66)]):
            off = -(cam_x * (0.55 + row * 0.22)) % sp
            for x in range(int(off) - sp, W + sp, sp):
                dr.ellipse([x, H * fy, x + rw, H * fy + rw * 0.30],
                           outline=(120, 92, 66, 150), width=3)
        # rangée d'étals en parallaxe (plan moyen)
        awnings = [[(178, 92, 72), (238, 226, 202)],
                   [(74, 118, 112), (238, 226, 202)],
                   [(196, 148, 72), (150, 84, 76)],
                   [(120, 92, 128), (238, 226, 202)]]
        spacing = 372
        base_off = -(cam_x * 0.55) % spacing
        for i in range(-1, 5):
            sx = base_off + i * spacing - 60
            r2 = random.Random(spec["spec_hash"][:6] + f"etal{i % 4}")
            _stall(dr, sx, H * 0.805, 300, awnings[i % 4], t, r2)
        # guirlandes de lanternes en travers de la ruelle
        for gy, sag in ((H * 0.055, 42), (H * 0.16, 34)):
            pts = [(x, gy + sag * math.sin(math.pi * x / W))
                   for x in range(0, W + 40, 40)]
            dr.line(pts, fill=(52, 40, 30, 200), width=3)
            for i in range(9):
                lx = W * (0.06 + i * 0.11)
                ly = gy + sag * math.sin(math.pi * lx / W) + 16 \
                    + math.sin(t * 1.8 + i * 1.3) * 3
                for gr in (30, 19):
                    dr.ellipse([lx - gr, ly - gr, lx + gr, ly + gr],
                               fill=(255, 192, 100, 30))
                dr.polygon([(lx - 9, ly - 12), (lx + 9, ly - 12),
                            (lx + 12, ly + 10), (lx - 12, ly + 10)],
                           fill=(198, 134, 60))
                dr.ellipse([lx - 5, ly - 6, lx + 5, ly + 7],
                           fill=(255, 230, 164))
    elif loc == "cafe":
        # café v7: intérieur chaud, fenêtre jour à gauche, comptoir
        # et étagères à droite, lampes suspendues, parquet, tapis.
        d = spec["palette_shift"]
        dr.rectangle([0, 0, W, H], fill=_shift((108, 80, 62), d))
        dr.rectangle([0, H * 0.60, W, H * 0.79],
                     fill=_shift((76, 54, 42), d))  # soubassement
        dr.line([0, H * 0.60, W, H * 0.60], fill=(150, 112, 76), width=5)
        # fenêtre + store extérieur + silhouettes de rue (sans texte)
        wx0, wy0, wx1, wy1 = W * 0.055, H * 0.09, W * 0.305, H * 0.57
        dr.rounded_rectangle([wx0 - 12, wy0 - 12, wx1 + 12, wy1 + 12],
                             radius=26, fill=(84, 58, 40))
        pane = {"jour": (196, 226, 240), "coucher": (248, 196, 140),
                "nuit": (44, 56, 104)}[moment]
        dr.rounded_rectangle([wx0, wy0, wx1, wy1], radius=18, fill=pane)
        r2 = random.Random(spec["spec_hash"][:6] + "cafe-rue")
        bx = wx0 + 8
        while bx < wx1 - 30:  # immeubles flous dehors
            bw, bh = r2.uniform(34, 62), r2.uniform(90, 190)
            dr.rectangle([bx, wy1 - bh, bx + bw, wy1],
                         fill=_shift(pane, -52))
            bx += bw + 8
        for i in range(6):  # store rayé feutré
            f0, f1 = i / 6, (i + 1) / 6
            dr.polygon([(wx0 + (wx1 - wx0) * f0, wy0 + 52),
                        (wx0 + (wx1 - wx0) * f0, wy0),
                        (wx0 + (wx1 - wx0) * f1, wy0),
                        (wx0 + (wx1 - wx0) * f1, wy0 + 52)],
                       fill=(166, 84, 76) if i % 2 else (238, 228, 208))
        dr.line([W * 0.18, wy0, W * 0.18, wy1], fill=(84, 58, 40), width=8)
        dr.line([wx0, H * 0.34, wx1, H * 0.34], fill=(84, 58, 40), width=7)
        for px in (wx0 + 34, wx1 - 40):  # plantes sur l'appui
            dr.polygon([(px - 16, wy1), (px + 16, wy1), (px + 11, wy1 - 26),
                        (px - 11, wy1 - 26)], fill=(150, 84, 62))
            for a in range(6):
                ang = -math.pi / 2 + (a - 2.5) * 0.42
                dr.line([(px, wy1 - 24),
                         (px + math.cos(ang) * 34, wy1 - 24
                          + math.sin(ang) * 34)],
                        fill=(84, 128, 84), width=5)
        # cadres abstraits au mur (paysages, aucun texte/logo)
        for fx, fy, fw, fh, c1, c2 in (
                (W * 0.40, H * 0.13, 150, 104, (150, 176, 190), (222, 196, 150)),
                (W * 0.565, H * 0.16, 104, 140, (196, 160, 120), (120, 140, 110))):
            dr.rectangle([fx - 7, fy - 7, fx + fw + 7, fy + fh + 7],
                         fill=(70, 50, 36))
            dr.rectangle([fx, fy, fx + fw, fy + fh], fill=c1)
            dr.polygon([(fx, fy + fh), (fx + fw * 0.42, fy + fh * 0.38),
                        (fx + fw * 0.72, fy + fh)], fill=c2)
            dr.ellipse([fx + fw * 0.68, fy + fh * 0.14, fx + fw * 0.86,
                        fy + fh * 0.14 + fw * 0.18], fill=(248, 226, 170))
        # comptoir + étagères de tasses/bocaux à droite
        cx0 = W * 0.715
        for sy in (H * 0.17, H * 0.315):
            dr.rectangle([cx0, sy + 44, W * 0.985, sy + 54],
                         fill=(92, 64, 42))
            r3 = random.Random(spec["spec_hash"][:6] + f"cafe{int(sy)}")
            for i in range(7):
                jx = cx0 + 18 + i * (W * 0.27 / 7)
                jc = [(222, 214, 198), (150, 170, 176), (196, 150, 110),
                      (170, 120, 110)][r3.randrange(4)]
                dr.rounded_rectangle([jx, sy + 44 - r3.uniform(26, 40),
                                      jx + 26, sy + 44], radius=7, fill=jc)
        dr.rectangle([cx0 - 14, H * 0.50, W, H * 0.79], fill=(96, 66, 44))
        dr.rectangle([cx0 - 22, H * 0.475, W, H * 0.515], fill=(150, 108, 70))
        for i in range(4):
            px = cx0 + 26 + i * W * 0.068
            dr.rectangle([px, H * 0.545, px + W * 0.05, H * 0.755],
                         outline=(72, 48, 32), width=4)
        # machine à café stylisée + vapeur (formes, pas de marque)
        mx = W * 0.80
        dr.rounded_rectangle([mx, H * 0.355, mx + 118, H * 0.478],
                             radius=14, fill=(120, 124, 134))
        dr.rectangle([mx + 16, H * 0.385, mx + 102, H * 0.42],
                     fill=(70, 74, 86))
        dr.ellipse([mx + 44, H * 0.428, mx + 74, H * 0.452],
                   fill=(238, 232, 220))
        _steam(dr, mx + 59, H * 0.42, 11, t, 90)
        # parquet en perspective + tapis central
        dr.rectangle([0, H * 0.79, W, H], fill=_shift((118, 84, 56), d))
        for i in range(-6, 7):
            dr.line([(W / 2 + i * 44, H * 0.79), (W / 2 + i * 215, H)],
                    fill=(88, 60, 38, 170), width=4)
        for f in (0.845, 0.91, 0.975):
            dr.line([0, H * f, W, H * f], fill=(88, 60, 38, 140), width=3)
        dr.ellipse([W * 0.28, H * 0.845, W * 0.72, H * 0.995],
                   fill=(128, 70, 64))
        dr.ellipse([W * 0.315, H * 0.868, W * 0.685, H * 0.972],
                   outline=(222, 190, 140), width=4)
        for lx in (W * 0.20, W * 0.50, W * 0.82):
            _pendant(dr, lx, 0, H * 0.085, 40)
    elif loc == "cuisine":
        # cuisine/maison v7: mur sauge-crème, fenêtre du matin,
        # placards, plan de travail, casserole qui fume, carrelage.
        d = spec["palette_shift"]
        dr.rectangle([0, 0, W, H], fill=_shift((198, 188, 160), d))
        dr.rectangle([0, H * 0.46, W, H * 0.60],
                     fill=_shift((168, 178, 152), d))  # crédence
        for x in range(0, W, 64):
            dr.line([x, H * 0.46, x, H * 0.60], fill=(148, 160, 134, 160),
                    width=3)
        # fenêtre centrale, rideaux, plante, toits dehors
        wx0, wy0, wx1, wy1 = W * 0.365, H * 0.07, W * 0.60, H * 0.50
        dr.rounded_rectangle([wx0 - 12, wy0 - 12, wx1 + 12, wy1 + 12],
                             radius=22, fill=(236, 230, 214))
        pane = {"jour": (202, 230, 242), "coucher": (250, 202, 146),
                "nuit": (46, 58, 108)}[moment]
        dr.rounded_rectangle([wx0, wy0, wx1, wy1], radius=14, fill=pane)
        dr.polygon([(wx0, wy1), (wx0 + 90, wy1 - 84), (wx0 + 190, wy1)],
                   fill=_shift(pane, -58))
        dr.polygon([(wx0 + 130, wy1), (wx0 + 230, wy1 - 110),
                    (wx1, wy1)], fill=_shift(pane, -44))
        dr.ellipse([wx1 - 76, wy0 + 26, wx1 - 30, wy0 + 72],
                   fill=(252, 230, 168) if moment != "nuit"
                   else (236, 240, 250))
        dr.line([W * 0.482, wy0, W * 0.482, wy1], fill=(236, 230, 214),
                width=8)
        for side in (-1, 1):  # rideaux feutrés
            cxr = (wx0 + 16) if side < 0 else (wx1 - 16)
            for i in range(4):
                dr.line([(cxr + side * i * 9, wy0),
                         (cxr + side * (i * 9 + 6), wy1 - 30)],
                        fill=(196, 150, 128), width=9)
        px = W * 0.482
        dr.polygon([(px - 18, wy1), (px + 18, wy1), (px + 12, wy1 - 28),
                    (px - 12, wy1 - 28)], fill=(156, 92, 66))
        for a in range(7):
            ang = -math.pi / 2 + (a - 3) * 0.4
            dr.line([(px, wy1 - 26),
                     (px + math.cos(ang) * 40, wy1 - 26
                      + math.sin(ang) * 40)], fill=(88, 134, 86), width=5)
        # placards hauts à gauche, étagères bocaux à droite
        for i in range(3):
            dx = W * 0.045 + i * W * 0.098
            dr.rounded_rectangle([dx, H * 0.09, dx + W * 0.088, H * 0.40],
                                 radius=10, fill=_shift((138, 158, 134), d))
            dr.rounded_rectangle([dx + 10, H * 0.115, dx + W * 0.088 - 10,
                                  H * 0.375], radius=8,
                                 outline=_shift((112, 132, 110), d), width=4)
            dr.ellipse([dx + W * 0.068, H * 0.235, dx + W * 0.068 + 11,
                        H * 0.235 + 11], fill=(92, 72, 48))
        for sy in (H * 0.16, H * 0.30):
            dr.rectangle([W * 0.68, sy + 46, W * 0.97, sy + 56],
                         fill=(150, 112, 76))
            r3 = random.Random(spec["spec_hash"][:6] + f"cui{int(sy)}")
            for i in range(6):
                jx = W * 0.695 + i * W * 0.045
                jc = [(226, 216, 196), (196, 164, 112), (168, 186, 168),
                      (206, 150, 120)][r3.randrange(4)]
                jh = r3.uniform(30, 44)
                dr.rounded_rectangle([jx, sy + 46 - jh, jx + 30, sy + 46],
                                     radius=8, fill=jc)
                dr.rectangle([jx + 3, sy + 46 - jh - 7, jx + 27,
                              sy + 46 - jh], fill=(120, 92, 62))
        # ustensiles suspendus (silhouettes, aucun texte)
        for i, ux in enumerate((W * 0.10, W * 0.16, W * 0.22, W * 0.28)):
            dr.line([ux, H * 0.425, ux, H * 0.50], fill=(90, 92, 98),
                    width=5)
            if i % 2:
                dr.ellipse([ux - 13, H * 0.50, ux + 13, H * 0.545],
                           outline=(90, 92, 98), width=5)
            else:
                dr.rectangle([ux - 12, H * 0.50, ux + 12, H * 0.545],
                             fill=(110, 112, 118))
        # plan de travail + placards bas + évier + cuisinière
        dr.rectangle([0, H * 0.60, W, H * 0.635], fill=(176, 140, 100))
        dr.rectangle([0, H * 0.635, W, H * 0.80],
                     fill=_shift((146, 166, 142), d))
        for i in range(6):
            dx = W * 0.03 + i * W * 0.163
            dr.rectangle([dx, H * 0.66, dx + W * 0.135, H * 0.775],
                         outline=_shift((118, 138, 116), d), width=4)
            dr.line([dx + W * 0.045, H * 0.685, dx + W * 0.09, H * 0.685],
                    fill=(92, 72, 48), width=5)
        dr.rounded_rectangle([W * 0.13, H * 0.585, W * 0.30, H * 0.632],
                             radius=12, fill=(168, 176, 182))  # évier
        dr.arc([W * 0.20, H * 0.515, W * 0.245, H * 0.60], 180, 360,
               fill=(120, 126, 134), width=7)  # robinet
        # casserole qui fume sur le feu (cause -> vapeur)
        potx, poty = W * 0.74, H * 0.60
        dr.ellipse([potx - 62, poty - 8, potx + 62, poty + 10],
                   fill=(52, 52, 58))
        dr.rounded_rectangle([potx - 54, poty - 58, potx + 54, poty],
                             radius=12, fill=(150, 76, 62))
        dr.rectangle([potx - 54, poty - 58, potx + 54, poty - 44],
                     fill=_shift((150, 76, 62), 26))
        for sgn in (-1, 1):
            dr.arc([potx + sgn * 54 - 12, poty - 52, potx + sgn * 54 + 12,
                    poty - 28], 270 if sgn > 0 else 90,
                   90 if sgn > 0 else 270, fill=(90, 52, 42), width=6)
        _steam(dr, potx, poty - 62, 17, t, 130)
        # bouilloire + corbeille de fruits sur le plan
        kx = W * 0.88
        dr.polygon([(kx - 34, H * 0.60), (kx + 34, H * 0.60),
                    (kx + 24, H * 0.515), (kx - 24, H * 0.515)],
                   fill=(172, 178, 186))
        dr.arc([kx - 26, H * 0.465, kx + 26, H * 0.53], 180, 360,
               fill=(90, 94, 102), width=6)
        r4 = random.Random(spec["spec_hash"][:6] + "cui-fruits")
        dr.polygon([(W * 0.40 - 52, H * 0.585), (W * 0.40 + 52, H * 0.585),
                    (W * 0.40 + 34, H * 0.625), (W * 0.40 - 34, H * 0.625)],
                   fill=(140, 104, 68))
        _fruit_pile(dr, W * 0.40, H * 0.578, 17,
                    [(206, 128, 54), (178, 74, 60), (196, 196, 110)], r4)
        # sol carrelé en perspective + tapis de cuisine
        dr.rectangle([0, H * 0.80, W, H], fill=(226, 214, 192))
        for row in range(4):
            y0 = H * (0.80 + row * 0.05)
            for col_i in range(10):
                if (row + col_i) % 2 == 0:
                    x0 = col_i * W / 10 - row * 26
                    dr.polygon([(x0, y0), (x0 + W / 10, y0),
                                (x0 + W / 10 + 26, y0 + H * 0.05),
                                (x0 + 26, y0 + H * 0.05)],
                               fill=(188, 138, 104))
        dr.ellipse([W * 0.30, H * 0.855, W * 0.70, H * 0.99],
                   fill=(150, 120, 96))
        dr.ellipse([W * 0.335, H * 0.878, W * 0.665, H * 0.968],
                   outline=(232, 216, 186), width=4)
        _pendant(dr, W * 0.50, 0, H * 0.055, 36)
    elif loc == "route":
        dr.polygon([(-40, horizon + 30), (W * 0.3, horizon - 120),
                    (W * 0.62, horizon + 30)], fill=(96, 128, 116))
        dr.polygon([(W * 0.45, horizon + 30), (W * 0.8, horizon - 150),
                    (W + 40, horizon + 30)], fill=(74, 108, 98))
        dr.rectangle([0, horizon + 30, W, H], fill=(58, 60, 70))
        for x in range(-int((cam_x * 3 + t * 420) % 170), W, 170):
            dr.rectangle([x, H * 0.865, x + 88, H * 0.885],
                         fill=(250, 226, 130))
        for i in range(7):  # roadside posts, motion cue
            x = (i * 240 - (t * 420) % 240)
            dr.rectangle([x, H * 0.70, x + 8, H * 0.76], fill=(230, 230, 235))
            dr.rectangle([x, H * 0.70, x + 8, H * 0.725], fill=(216, 64, 72))
    return img


def _palm(dr, x, y, s, t, flip):
    sway = math.sin(t * 1.3 + x) * 6
    top = (x + flip * 46 * s + sway, y - 250 * s)
    pts = [(x + flip * 46 * s * (i / 12) ** 2 + sway * (i / 12),
            y - 250 * s * i / 12) for i in range(13)]
    dr.line(pts, fill=(122, 86, 54), width=int(15 * s))
    for a in range(8):
        ang = math.pi * (0.08 + a * 0.12)
        ex = top[0] + flip * math.cos(ang) * 118 * s
        ey = top[1] - math.sin(ang) * 52 * s + 44 * s
        mid = ((top[0] + ex) / 2, min(top[1], ey) - 30 * s)
        dr.line([top, mid, (ex, ey)], fill=(42, 140, 76),
                width=int(8 * s), joint="curve")
    for dx in (-12, 10):
        dr.ellipse([top[0] + dx * s - 11 * s, top[1] + 4,
                    top[0] + dx * s + 11 * s, top[1] + 26 * s],
                   fill=(104, 72, 40))


def _pine(dr, x, y, s):
    dr.rectangle([x - 7 * s, y - 60 * s, x + 7 * s, y], fill=(96, 64, 40))
    for i in range(3):
        wdt = (86 - i * 22) * s
        top = y - (120 + i * 74) * s
        dr.polygon([(x - wdt, top + 110 * s), (x, top), (x + wdt, top + 110 * s)],
                   fill=(34, 102, 62))


# ---------------------------------------------------------------- character
def _seg(dr, a, b, width, col):
    dr.line([a, b], fill=col, width=int(width))
    for p in (a, b):
        r = width / 2
        dr.ellipse([p[0] - r, p[1] - r, p[0] + r, p[1] + r], fill=col)


def _joint(origin, length, angle_deg):
    a = math.radians(angle_deg)
    return (origin[0] + length * math.sin(a),
            origin[1] + length * math.cos(a))


def _pose(action, t, phase, speed=1.0):
    """Angles articulaires + biomécanique secondaire.

    Degrés depuis la verticale descendante, + = vers l'avant.
    Marche humaine: hanches et épaules en contre-rotation, bras
    opposés aux jambes, genou fléchi pendant la phase oscillante,
    coude naturellement fléchi, bob vertical 2x par cycle.
    """
    s = math.sin
    base = {"hip_sway": 0.0, "shoulder_sway": 0.0, "head_bob": 0.0,
            "foot_f": 0.0, "foot_b": 0.0, "twist": 0.0}
    if action == "combat":
        cycle = (t * 0.55 + phase) % 1.0
        jab = max(0.0, s(cycle * math.pi * 2)) ** 3
        kick = max(0.0, s(cycle * math.pi * 2 + math.pi)) ** 3
        guard = 52 + s(t * 6 + phase * 9) * 7
        return {**base, "bounce": abs(s(t * 6 + phase * 9)) * 9,
                "lean": 7 + jab * 13 - kick * 9,
                "arm_f": (guard + jab * 46, guard + jab * 46 - 62 + jab * 58),
                "arm_b": (guard - 18, guard - 96 + kick * 30),
                "leg_f": (26 - kick * 8, 18), "leg_b": (-24 + kick * 104, -14 + kick * 8),
                "strike": max(jab, kick),
                "hip_sway": s(t * 6 + phase * 9) * 4,
                "shoulder_sway": -s(t * 6 + phase * 9) * 5}
    if action == "danse":
        b = s(t * 4.4 + phase * 7)
        return {**base, "bounce": abs(b) * 16, "lean": b * 9,
                "arm_f": (120 + b * 55, 150 + b * 40),
                "arm_b": (-120 - b * 55, -150 - b * 40),
                "leg_f": (22 + b * 26, 30), "leg_b": (-22 - b * 26, -30),
                "strike": 0.0, "hip_sway": b * 10,
                "shoulder_sway": -b * 8, "twist": b}
    if action == "marche":
        th = t * 5.0 + phase * 7
        sn, cs = s(th), math.cos(th)
        thigh_f, thigh_b = 20 * sn, -20 * sn
        knee_f = 40 * max(0.0, cs) ** 1.4
        knee_b = 40 * max(0.0, -cs) ** 1.4
        arm_f = -18 * sn
        arm_b = 18 * sn
        return {"bounce": 5 + 3.2 * s(2 * th + 0.7),
                "lean": 4.5 + 1.6 * s(2 * th),
                "arm_f": (arm_f, arm_f + 25 + 9 * max(0.0, sn)),
                "arm_b": (arm_b, arm_b + 25 + 9 * max(0.0, -sn)),
                "leg_f": (thigh_f, thigh_f - knee_f),
                "leg_b": (thigh_b, thigh_b - knee_b),
                "strike": 0.0,
                "hip_sway": 7 * sn, "shoulder_sway": -9 * sn,
                "head_bob": 2.4 * s(2 * th + 0.7),
                "foot_f": -13 * cs, "foot_b": 13 * cs,
                "twist": sn}
    if action == "course":
        # course v7: foulée ample, genou haut en oscillation, bras
        # fléchis qui pompent en opposition, buste penché, phase
        # aérienne (bounce). `speed` 0..1 module amplitude et
        # inclinaison pour l'arrivée en décélération; t est déjà
        # déformé par la vitesse (fréquence de foulée cohérente
        # avec le défilement du sol, pas de glissement).
        th = t * 9.2 + phase * 7
        sn, cs = s(th), math.cos(th)
        amp = 0.30 + 0.70 * speed
        thigh_f, thigh_b = 33 * amp * sn, -33 * amp * sn
        knee_f = 68 * amp * max(0.0, cs) ** 1.3
        knee_b = 68 * amp * max(0.0, -cs) ** 1.3
        arm_f = -28 * amp * sn
        arm_b = 28 * amp * sn
        return {"bounce": (7 + 11 * speed) + 6.5 * amp * abs(cs),
                "lean": 8 + 15 * speed + 2.0 * s(2 * th),
                "arm_f": (arm_f, arm_f + 64 + 12 * max(0.0, sn)),
                "arm_b": (arm_b, arm_b + 64 + 12 * max(0.0, -sn)),
                "leg_f": (thigh_f, thigh_f - knee_f),
                "leg_b": (thigh_b, thigh_b - knee_b),
                "strike": 0.0,
                "hip_sway": 8 * amp * sn, "shoulder_sway": -11 * amp * sn,
                "head_bob": 3.0 * s(2 * th + 0.7),
                "foot_f": -22 * cs, "foot_b": 22 * cs,
                "twist": sn}
    if action == "lecture":
        # lecture assise v7: hanches abaissées sur la chaise
        # (hip_drop), cuisses horizontales, tibias verticaux pieds
        # au sol, avant-bras vers le livre, tête qui suit les
        # lignes puis se relève à chaque page tournée (~2,6 s).
        page = (t % 2.6) / 2.6
        lift = max(0.0, s(min(1.0, page * 1.15) * math.pi)) ** 2
        sway = s(t * 1.15 + phase * 5)
        return {**base, "bounce": 0.0, "lean": 7 + 2.5 * lift,
                "arm_f": (34 + 3 * sway, 76 + 5 * lift),
                "arm_b": (26 - 3 * sway, 68 + 4 * lift),
                "leg_f": (84, 4), "leg_b": (78, -3),
                "strike": 0.0, "hip_drop": 0.245,
                "hip_sway": sway * 2.5, "shoulder_sway": -sway * 2,
                "head_bob": 2.2 * lift + 1.2 * s(t * 0.9 + phase * 5),
                "foot_f": 0.0, "foot_b": 0.0}
    if action == "arrivee":
        # transition course -> salut (v7): `speed` = fondu 0..1,
        # les jambes se posent, le bras se lève en salut, pas de
        # saut d'animation à l'arrivée devant l'étal.
        b = max(0.0, min(1.0, speed))
        wave = s(t * 7 + phase * 5) * 16 * b
        return {**base, "bounce": abs(s(t * 3.2)) * 5 * b,
                "lean": 9 - 7 * b,
                "arm_f": (34 + (146 + wave - 34) * b,
                          82 + (156 + wave - 82) * b),
                "arm_b": (20 - 31 * b, 66 - 56 * b),
                "leg_f": (24 - 14 * b, 8 - 3 * b),
                "leg_b": (-20 + 8 * b, -10 + 3 * b),
                "strike": 0.0, "hip_sway": s(t * 2.2) * 4 * b,
                "shoulder_sway": -s(t * 2.2) * 3 * b,
                "head_bob": s(t * 2.1 + phase * 5) * 1.6 * b}
    if action == "flane":
        # foule v7: debout, regarde un étal / attend, poids qui
        # passe d'une jambe à l'autre, un bras fléchi (panier).
        sway = s(t * 1.05 + phase * 9)
        return {**base, "bounce": abs(s(t * 2.1 + phase * 9)) * 2.5,
                "lean": 3 + sway * 1.5,
                "arm_f": (16 + sway * 4, 44), "arm_b": (-9, 12),
                "leg_f": (9, 4), "leg_b": (-11, -6), "strike": 0.0,
                "hip_sway": sway * 4.5, "shoulder_sway": -sway * 3,
                "head_bob": s(t * 1.6 + phase * 9) * 1.8}
    # salut / idle: respiration, poids sur une jambe, bras libre naturel
    wave = s(t * 7 + phase * 5) * 26
    sway = s(t * 1.35 + phase * 5)
    return {**base, "bounce": abs(s(t * 2.6)) * 4, "lean": 2,
            "arm_f": (158 + wave, 168 + wave), "arm_b": (-11, 10),
            "leg_f": (10, 5), "leg_b": (-12, -7), "strike": 0.0,
            "hip_sway": sway * 4, "shoulder_sway": -sway * 3,
            "head_bob": s(t * 2.1 + phase * 5) * 1.6}


def _taper(dr, a, b, w1, w2, col, hi=None, caps=True):
    """Segment anatomique fuselé avec ventre musculaire + volume.

    Trois stations (origine, ventre décalé vers l'origine, extrémité)
    au lieu d'un bâton: cuisse/mollet/biceps lisibles, bord d'ombre
    cylindrique, reflet, ligne de séparation musculaire.
    """
    dx, dy = b[0] - a[0], b[1] - a[1]
    ln = max(1.0, math.hypot(dx, dy))
    px, py = -dy / ln, dx / ln
    mid = (a[0] + dx * 0.38, a[1] + dy * 0.38)
    wm = (w1 * 0.62 + w2 * 0.38) * 1.14
    pts = [(a[0] + px * w1 / 2, a[1] + py * w1 / 2),
           (mid[0] + px * wm / 2, mid[1] + py * wm / 2),
           (b[0] + px * w2 / 2, b[1] + py * w2 / 2),
           (b[0] - px * w2 / 2, b[1] - py * w2 / 2),
           (mid[0] - px * wm / 2, mid[1] - py * wm / 2),
           (a[0] - px * w1 / 2, a[1] - py * w1 / 2)]
    dr.polygon(pts, fill=col)
    if caps:
        for pt, w in ((a, w1), (b, w2)):
            dr.ellipse([pt[0] - w / 2, pt[1] - w / 2,
                        pt[0] + w / 2, pt[1] + w / 2], fill=col)
    dr.line([(a[0] - px * w1 * 0.34, a[1] - py * w1 * 0.34),
             (mid[0] - px * wm * 0.36, mid[1] - py * wm * 0.36),
             (b[0] - px * w2 * 0.34, b[1] - py * w2 * 0.34)],
            fill=_shift(col, -38), width=max(2, int(w1 * 0.20)),
            joint="curve")
    if hi:
        dr.line([(a[0] + px * w1 * 0.20, a[1] + py * w1 * 0.20),
                 (mid[0] + px * wm * 0.22, mid[1] + py * wm * 0.22),
                 (b[0] + px * w2 * 0.16, b[1] + py * w2 * 0.16)],
                fill=hi, width=max(2, int(w1 * 0.15)), joint="curve")


def _hand(dr, hand, h, facing, skin, fist):
    r = h * 0.028
    if fist:  # poing de combat: phalanges lisibles
        dr.rounded_rectangle([hand[0] - r, hand[1] - r * 0.85,
                              hand[0] + r * 1.15, hand[1] + r * 0.85],
                             radius=int(r * 0.55), fill=skin)
        for i in range(4):
            x = hand[0] - r * 0.55 + i * r * 0.42
            dr.arc([x - r * 0.24, hand[1] - r * 0.95,
                    x + r * 0.24, hand[1] - r * 0.25],
                   180, 360, fill=_shift(skin, -46), width=max(2, int(r * 0.14)))
        dr.ellipse([hand[0] - r * 0.2, hand[1] + r * 0.25,
                    hand[0] + r * 0.75, hand[1] + r * 0.95],
                   fill=_shift(skin, -18))  # pouce
        return
    dr.ellipse([hand[0] - r * 0.8, hand[1] - r * 0.95,
                hand[0] + r * 0.8, hand[1] + r * 0.75], fill=skin)  # paume
    for i, (dx, ln) in enumerate(((-0.55, 0.72), (-0.2, 0.90),
                                  (0.16, 0.82), (0.5, 0.62))):
        base = (hand[0] + dx * r, hand[1] + r * 0.55)
        tip = (hand[0] + dx * r * 1.35, hand[1] + r * (0.55 + ln))
        _taper(dr, base, tip, r * 0.34, r * 0.24, skin)
    _taper(dr, (hand[0] + facing * r * 0.7, hand[1] - r * 0.1),
           (hand[0] + facing * r * 1.45, hand[1] + r * 0.55),
           r * 0.36, r * 0.26, skin)  # pouce


def _face(dr, head, hr, facing, ch, t, phase, action):
    """Visage humain détaillé: mâchoire, oreille, yeux/iris, nez, lèvres."""
    skin, hair = tuple(ch["skin"]), tuple(ch["hair"])
    hx, hy = head
    hw, hh = hr * 0.76, hr  # tête plus haute que large
    # crâne + mâchoire fuselée + menton
    dr.ellipse([hx - hw, hy - hh, hx + hw, hy + hh * 0.62], fill=skin)
    jaw = hr * (0.30 if ch["female"] else 0.42)
    dr.polygon([(hx - hw * 0.92, hy + hh * 0.18), (hx + hw * 0.92, hy + hh * 0.18),
                (hx + jaw, hy + hh * 0.98), (hx - jaw, hy + hh * 0.98)], fill=skin)
    dr.ellipse([hx - jaw, hy + hh * 0.72, hx + jaw, hy + hh * 1.12], fill=skin)
    # ombre côté opposé lumière + pommette
    dr.ellipse([hx - hw * 1.02, hy - hh * 0.5, hx - hw * 0.18, hy + hh * 0.95],
               fill=_shift(skin, -15))
    dr.ellipse(sorted([hx + facing * hw * 0.18, hx + facing * hw * 0.78])[:1] +
               [hy + hh * 0.22] +
               sorted([hx + facing * hw * 0.18, hx + facing * hw * 0.78])[1:] +
               [hy + hh * 0.52],
               fill=_lerp(skin, (232, 128, 104), 0.22))  # joue
    # volume spherique: reflet speculaire haut-droite (lumiere cle)
    dr.ellipse([hx + hw * 0.08, hy - hh * 0.82, hx + hw * 0.72,
                hy - hh * 0.28], fill=_shift(skin, 14))
    # peau vivante: remplissage froid, ombre sous pommette/mâchoire
    dr.ellipse([hx - hw * 0.72, hy + hh * 0.34, hx - hw * 0.05,
                hy + hh * 0.92], fill=_shift(skin, -10))
    dr.arc([hx - jaw * 1.05, hy + hh * 0.42, hx + jaw * 1.05,
            hy + hh * 1.14], 18, 162, fill=_shift(skin, -34),
           width=max(2, int(hr * 0.045)))  # ligne de mâchoire
    dr.ellipse([hx + facing * hw * 0.30 - hr * 0.16, hy + hh * 0.86,
                hx + facing * hw * 0.30 + hr * 0.16, hy + hh * 1.02],
               fill=_shift(skin, 14))  # menton éclairé
    # oreille (côté visible) avec pavillon
    ex = hx - facing * hw * 0.86
    dr.ellipse([ex - hr * 0.13, hy - hr * 0.02, ex + hr * 0.13, hy + hr * 0.32],
               fill=_shift(skin, -12))
    dr.arc([ex - hr * 0.10, hy + hr * 0.02, ex + hr * 0.10, hy + hr * 0.30],
           90, 300, fill=_shift(skin, -52), width=max(2, int(hr * 0.05)))
    # yeux: blanc en amande, iris, pupille, reflet, cils, clignement
    blink = 1.0 if (t * 0.45 + phase) % 1.0 > 0.965 else 0.0
    eye_y = hy - hh * 0.02
    for exf in (0.30, 0.72):  # orbites ombrées
        x = hx + facing * hw * (exf - 0.30)
        dr.ellipse([x - hr * 0.23, eye_y - hr * 0.17, x + hr * 0.23,
                    eye_y + hr * 0.15], fill=_shift(skin, -13))
    for k, exf in enumerate((0.30, 0.72)):
        x = hx + facing * hw * (exf - 0.30)
        ew, eh = hr * (0.122 if k == 0 else 0.100), hr * 0.068 * (1 - blink * 0.92)
        dr.ellipse([x - ew, eye_y - eh, x + ew, eye_y + eh], fill=(250, 248, 244))
        if not blink:
            ir = eh * 0.92
            gx = x + facing * ew * 0.30  # regard vers l'adversaire/devant
            dr.ellipse([gx - ir, eye_y - ir, gx + ir, eye_y + ir], fill=(92, 56, 32))
            dr.ellipse([gx - ir * 0.45, eye_y - ir * 0.45,
                        gx + ir * 0.45, eye_y + ir * 0.45], fill=(18, 14, 12))
            dr.ellipse([gx + ir * 0.1, eye_y - ir * 0.62,
                        gx + ir * 0.52, eye_y - ir * 0.2], fill=(255, 255, 255))
        dr.arc([x - ew, eye_y - eh * 1.5, x + ew, eye_y + eh * 1.1],
               195, 345, fill=(34, 26, 24), width=max(2, int(hr * 0.055)))  # cil sup.
        dr.arc([x - ew * 0.92, eye_y - eh * 2.25, x + ew * 0.92,
                eye_y - eh * 0.25], 200, 340, fill=_shift(skin, -42),
               width=max(2, int(hr * 0.035)))  # pli de paupière
        dr.arc([x - ew * 0.8, eye_y + eh * 0.35, x + ew * 0.8,
                eye_y + eh * 1.9], 25, 155, fill=_shift(skin, -30),
               width=max(2, int(hr * 0.03)))  # paupière inférieure
    # sourcils fuselés (froncés en combat)
    brow_y = eye_y - hr * 0.30
    tilt = hr * (0.10 if action == "combat" else 0.02)
    for exf, ln in ((0.30, 0.34), (0.72, 0.26)):
        x = hx + facing * hw * (exf - 0.30)
        dr.polygon([(x - hr * ln, brow_y + tilt * 0.4),
                    (x + hr * ln, brow_y - tilt),
                    (x + hr * ln, brow_y - tilt + hr * 0.085),
                    (x - hr * ln, brow_y + tilt * 0.4 + hr * 0.05)], fill=hair)
    # nez: arête, pointe, narine, ombre
    nx = hx + facing * hw * 0.62
    dr.line([(nx - facing * hr * 0.10, hy + hh * 0.10),
             (nx + facing * hr * 0.16, hy + hh * 0.42)],
            fill=_shift(skin, -38), width=max(2, int(hr * 0.06)))
    dr.ellipse([min(nx - hr * 0.05, nx + facing * hr * 0.24), hy + hh * 0.36,
                max(nx - hr * 0.05, nx + facing * hr * 0.24),
                hy + hh * 0.54], fill=_shift(skin, -8))
    dr.ellipse([min(nx + facing * hr * 0.02, nx + facing * hr * 0.13),
                hy + hh * 0.46,
                max(nx + facing * hr * 0.02, nx + facing * hr * 0.13),
                hy + hh * 0.53], fill=_shift(skin, -74))
    # lèvres: supérieure/inférieure, bouche entrouverte en effort
    mx, my = hx + facing * hw * 0.34, hy + hh * 0.72
    effort = 0.5 + 0.5 * math.sin(t * 6 + phase * 9) if action == "combat" else 0.10
    lip = (158, 82, 76) if ch["female"] else (140, 80, 70)
    dr.ellipse([mx - hr * 0.19, my - hr * 0.055, mx + hr * 0.19, my + hr * 0.04],
               fill=_shift(lip, -18))
    dr.ellipse([mx - hr * 0.17, my + hr * (0.02 + effort * 0.05),
                mx + hr * 0.17, my + hr * (0.12 + effort * 0.07)], fill=lip)
    dr.line([(mx - hr * 0.19, my + hr * 0.03), (mx + hr * 0.19, my + hr * 0.03)],
            fill=_shift(lip, -58), width=max(2, int(hr * 0.045)))
    dr.line([(mx, my - hr * 0.20), (mx, my - hr * 0.08)],
            fill=_shift(skin, -36), width=max(2, int(hr * 0.035)))  # philtrum
    for side in (-1, 1):  # coins de bouche
        dr.ellipse([mx + side * hr * 0.18 - hr * 0.035, my - hr * 0.015,
                    mx + side * hr * 0.18 + hr * 0.035, my + hr * 0.055],
                   fill=_shift(lip, -44))
    # cheveux: volume + mèches (secondaire: balancement)
    sway = math.sin(t * 2.3 + phase * 7) * hr * 0.07
    style = ch["hair_style"]
    dr.pieslice([hx - hw * 1.06, hy - hh * 1.14, hx + hw * 1.06, hy + hh * 0.34],
                180, 360, fill=hair)
    dr.polygon([(hx - hw * 1.04, hy - hh * 0.42), (hx + hw * 1.04, hy - hh * 0.42),
                (hx + hw * 0.72, hy - hh * 0.86), (hx - hw * 0.72, hy - hh * 0.86)],
               fill=hair)
    for i in range(9):  # mèches + reflets
        a = math.pi * (1.04 + i * 0.115)
        x0, y0 = hx + math.cos(a) * hw * 0.96, hy - hh * 0.18 + math.sin(a) * hh * 0.86
        x1 = hx + math.cos(a) * hw * 0.34 + sway
        y1 = hy - hh * 0.98 + abs(i - 4) * hr * 0.05
        dr.line([(x0, y0), ((x0 + x1) / 2 + sway, (y0 + y1) / 2 - hr * 0.12), (x1, y1)],
                fill=_shift(hair, 30 if i % 2 else -14),
                width=max(2, int(hr * 0.055)))
    for i in range(5):  # ligne de cheveux festonnée
        fx = hx - hw * 0.72 + i * hw * 0.36
        dr.ellipse([fx - hr * 0.17, hy - hh * 0.74, fx + hr * 0.17,
                    hy - hh * 0.46], fill=hair)
    if style == "chignon":
        bx, by = hx - facing * hw * 0.78, hy - hh * 0.92
        dr.ellipse([bx - hr * 0.42, by - hr * 0.42, bx + hr * 0.42, by + hr * 0.42],
                   fill=hair)
        dr.arc([bx - hr * 0.3, by - hr * 0.34, bx + hr * 0.3, by + hr * 0.2],
               180, 340, fill=_shift(hair, 42), width=max(2, int(hr * 0.06)))
    if style == "boucle":
        for dx, dy, rr in ((-0.78, -0.72, 0.44), (-0.3, -0.98, 0.48),
                           (0.28, -1.0, 0.48), (0.8, -0.7, 0.42),
                           (-0.98, -0.2, 0.36), (0.98, -0.2, 0.34)):
            cx2, cy2 = hx + dx * hw + sway * 0.5, hy + dy * hh
            dr.ellipse([cx2 - hr * rr, cy2 - hr * rr, cx2 + hr * rr, cy2 + hr * rr],
                       fill=hair)
            dr.arc([cx2 - hr * rr * 0.7, cy2 - hr * rr * 0.8,
                    cx2 + hr * rr * 0.5, cy2 + hr * rr * 0.3],
                   180, 330, fill=_shift(hair, 46), width=max(2, int(hr * 0.06)))
    if style == "court":  # pattes
        dr.rectangle([min(hx - facing * hw * 1.0, hx - facing * hw * 0.78),
                      hy - hh * 0.34,
                      max(hx - facing * hw * 1.0, hx - facing * hw * 0.78),
                      hy + hh * 0.22], fill=hair)
    # lumière rasante chaude côté soleil
    dr.arc([hx - hw * 0.98, hy - hh * 1.02, hx + hw * 1.02, hy + hh * 0.9],
           -62, 38, fill=_shift(skin, 42), width=max(2, int(hr * 0.035)))


def _character(img, ch, cx, ground, height, facing, action, t, phase,
               speed=1.0):
    """Humain-max: anatomie/marche naturelles, rendu x3 antialiasé."""
    SS = 3
    pose = _pose(action, t, phase, speed)
    h = height * ch["scale"] * SS
    crop_w, crop_h = int(h * 1.42), int(h * 1.26)
    paste_x = int(cx - crop_w / (2 * SS))
    paste_y = int(ground - (crop_h - h * 0.075) / SS)
    ov = Image.new("RGBA", (crop_w, crop_h), (0, 0, 0, 0))
    dr = ImageDraw.Draw(ov, "RGBA")
    cx, ground = crop_w / 2, crop_h - h * 0.075
    weight = math.sin(t * (6 if action == "combat" else 2.6) + phase * 9) * h * 0.012
    cx += weight
    hip = (cx + facing * pose.get("hip_sway", 0) * SS,
           ground - h * (0.515 - pose.get("hip_drop", 0.0))
           - pose["bounce"] * SS)
    lean = math.radians(pose["lean"] * facing)
    breathe = 1 + math.sin(t * 2.1 + phase * 5) * 0.012
    shoulder = (cx + facing * pose.get("shoulder_sway", 0) * SS
                + math.sin(lean) * h * 0.29,
                hip[1] - math.cos(lean) * h * 0.29)
    neck_base = (shoulder[0] + math.sin(lean) * h * 0.035,
                 shoulder[1] - math.cos(lean) * h * 0.035)
    hr = h / 12.6  # ~6,3 têtes: visage lisible, corps humain
    head_tilt = math.sin(t * 1.7 + phase * 6) * h * 0.006
    head = (neck_base[0] + facing * hr * 0.16 + head_tilt,
            neck_base[1] - hr * 0.82 - pose.get("head_bob", 0) * SS)
    skin, top, bottom = tuple(ch["skin"]), tuple(ch["top"]), tuple(ch["bottom"])
    hair = tuple(ch["hair"])
    # ombre de contact floue
    sh = Image.new("RGBA", (int(h * 0.95), int(h * 0.12)), (0, 0, 0, 0))
    ImageDraw.Draw(sh).ellipse([4, 4, sh.width - 4, sh.height - 4],
                               fill=(10, 8, 18, 96))
    ov.alpha_composite(sh.filter(ImageFilter.GaussianBlur(6 * SS)),
                       (int(cx - sh.width / 2 - h * 0.07),
                        int(ground - sh.height / 2)))
    dr = ImageDraw.Draw(ov, "RGBA")
    if ch.get("species") == "singe":  # queue courbée + oreilles rondes
        sway = math.sin(t * 3.1 + phase * 7) * h * 0.03
        tail = [(cx - facing * h * 0.09, hip[1] + h * 0.05),
                (cx - facing * h * 0.30, hip[1] + h * 0.10),
                (cx - facing * h * 0.38 + sway, hip[1] - h * 0.06),
                (cx - facing * h * 0.30 + sway, hip[1] - h * 0.20)]
        dr.line(tail, fill=tuple(ch["hair"]), width=max(4, int(h * 0.028)),
                joint="curve")
        for side in (-1, 1):
            ex, ey = head[0] + side * hr * 1.02, head[1] - hr * 0.12
            dr.ellipse([ex - hr * 0.42, ey - hr * 0.42,
                        ex + hr * 0.42, ey + hr * 0.42],
                       fill=tuple(ch["hair"]))
            dr.ellipse([ex - hr * 0.22, ey - hr * 0.22,
                        ex + hr * 0.22, ey + hr * 0.22],
                       fill=tuple(ch["skin"]))
    # cheveux longs derrière le corps, balancement secondaire
    if ch["hair_style"] == "long":
        sway = math.sin(t * 2.3 + phase * 7) * h * 0.02
        dr.polygon([(head[0] - hr * 0.92, head[1] - hr * 0.7),
                    (head[0] + hr * 0.92, head[1] - hr * 0.7),
                    (head[0] + hr * 1.05 + sway, hip[1] + h * 0.03),
                    (head[0] + sway * 1.6, hip[1] + h * 0.075),
                    (head[0] - hr * 1.05 + sway, hip[1] + h * 0.03)], fill=hair)
        for i in range(6):
            x = head[0] - hr * 0.75 + i * hr * 0.3
            dr.line([(x, head[1] - hr * 0.5),
                     (x + sway * (1 + i * 0.16), hip[1] + h * 0.04)],
                    fill=_shift(hair, 28 if i % 2 else -12), width=max(2, int(hr * 0.07)))
    sh_w = h * (0.116 if ch["female"] else 0.136) * breathe
    waist_w = h * (0.080 if ch["female"] else 0.096)
    hip_w = h * (0.110 if ch["female"] else 0.100)
    perp = (math.cos(lean), math.sin(lean))

    def pt(center, wdt, side):
        return (center[0] + perp[0] * wdt * side,
                center[1] + perp[1] * wdt * side)

    joints = {}
    for leg_key, arm_key, dark in (("leg_b", "arm_b", -34), ("leg_f", "arm_f", 0)):
        la, lb = pose[leg_key]
        hip_pt = (pt(hip, hip_w * 0.38, -1 if leg_key == "leg_b" else 1)[0] + facing * h * (0.014 if leg_key == "leg_f" else -0.014), hip[1] + h * 0.012)
        knee = _joint(hip_pt, h * 0.270, la * facing)
        ankle = _joint(knee, h * 0.258, lb * facing)
        joints[leg_key] = (hip_pt, knee, ankle, dark)
        aa, ab = pose[arm_key]
        sh_pt = (pt(shoulder, sh_w * 0.80, -1 if arm_key == "arm_b" else 1)[0] + facing * h * (0.016 if arm_key == "arm_f" else -0.016), shoulder[1] + h * 0.016)
        elbow = _joint(sh_pt, h * 0.180, aa * facing)
        wrist = _joint(elbow, h * 0.168, ab * facing)
        joints[arm_key] = (sh_pt, elbow, wrist, dark)

    def draw_leg(key):
        hip_pt, knee, ankle, dark = joints[key]
        col = _shift(bottom, dark)
        _taper(dr, hip_pt, knee, h * 0.108, h * 0.076, col,
               _shift(col, 10))  # cuisse musclée
        _taper(dr, knee, ankle, h * 0.074, h * 0.048, col,
               _shift(col, 9))  # mollet
        dr.ellipse([knee[0] - h * 0.024, knee[1] - h * 0.024,
                    knee[0] + h * 0.024, knee[1] + h * 0.024],
                   fill=_shift(col, 6))  # genou
        dr.line([hip_pt, knee], fill=_shift(col, -26),
                width=max(2, int(h * 0.007)))  # pli pantalon
        dr.line([knee, ankle], fill=_shift(col, -30),
                width=max(2, int(h * 0.007)))
        # chaussure suit la cheville (phase oscillante décollée),
        # inclinaison talon/pointe selon l'appui
        pitch = math.radians(pose.get("foot_f" if key == "leg_f"
                                      else "foot_b", 0) * facing)
        sole_y = ankle[1] + h * 0.040
        toe = (ankle[0] + facing * h * 0.086,
               sole_y - math.sin(pitch) * h * 0.10)
        heel = (ankle[0] - facing * h * 0.036,
                sole_y + math.sin(pitch) * h * 0.04)
        dr.polygon([(heel[0], heel[1] - h * 0.042),
                    (ankle[0] + facing * h * 0.018, sole_y - h * 0.056),
                    (toe[0], toe[1] - h * 0.018), toe, heel],
                   fill=(238, 238, 242))
        dr.line([heel, toe], fill=(52, 54, 66),
                width=max(3, int(h * 0.013)))  # semelle
        for i in range(3):  # lacets
            x = ankle[0] + facing * h * (0.010 + i * 0.024)
            y = sole_y - h * 0.050 + i * h * 0.008
            dr.line([(x, y), (x + facing * h * 0.018, y + h * 0.011)],
                    fill=(120, 126, 140), width=max(2, int(h * 0.006)))

    def draw_arm(key):
        sh_pt, elbow, wrist, dark = joints[key]
        sleeve = _shift(top, dark)
        _taper(dr, sh_pt, elbow, h * 0.066, h * 0.050,
               _shift(skin, dark), _shift(skin, 14))  # biceps
        mid = (sh_pt[0] + (elbow[0] - sh_pt[0]) * 0.34,
               sh_pt[1] + (elbow[1] - sh_pt[1]) * 0.34)
        sleeve_a = (sh_pt[0] + (shoulder[0] - sh_pt[0]) * 0.30,
                    sh_pt[1] - h * 0.020)
        _taper(dr, sleeve_a, mid, h * 0.068, h * 0.056, sleeve)  # manche
        _taper(dr, elbow, wrist, h * 0.050, h * 0.036,
               _shift(skin, dark), _shift(skin, 14))  # avant-bras
        _hand(dr, wrist, h, facing, _shift(skin, dark),
              fist=(action == "combat"))

    draw_leg("leg_b")
    draw_arm("arm_b")
    # bassin / short-pantalon haut
    dr.polygon([pt(hip, hip_w * 0.92, -1), pt(hip, hip_w * 0.92, 1),
                pt((hip[0], hip[1] + h * 0.058), hip_w * 0.60, 1),
                pt((hip[0], hip[1] + h * 0.058), hip_w * 0.60, -1)],
               fill=_shift(bottom, -8))
    # torse: épaules, poitrine, taille, ombres, plis, col
    chest = (shoulder[0] - math.sin(lean) * h * 0.07,
             shoulder[1] + math.cos(lean) * h * 0.07)
    waist = (hip[0] + math.sin(lean) * h * 0.045,
             hip[1] - math.cos(lean) * h * 0.045)
    torso = [pt(waist, waist_w * 0.94, -1), pt(chest, sh_w * 0.90, -1),
             pt(shoulder, sh_w * 0.78, -1), pt(shoulder, sh_w * 0.78, 1),
             pt(chest, sh_w * 0.90, 1), pt(waist, waist_w * 0.94, 1)]
    dr.polygon(torso, fill=top)
    dr.polygon([torso[0], torso[1], pt(chest, sh_w * 0.35, -1),
                pt(waist, waist_w * 0.3, -1)], fill=_shift(top, -17))
    dr.polygon([pt(chest, sh_w * 0.30, 1), torso[4], torso[5],
                pt(waist, waist_w * 0.35, 1)], fill=_shift(top, 15))
    # tissu vivant: coutures latérales, ourlet qui bouge, grain fin
    hem_sway = math.sin(t * 5.0 + phase * 7) * h * 0.006
    dr.line([torso[0], torso[1]], fill=_shift(top, -34),
            width=max(2, int(h * 0.008)))
    dr.line([torso[5], torso[4]], fill=_shift(top, 24),
            width=max(2, int(h * 0.008)))
    dr.line([(torso[0][0], torso[0][1] - h * 0.018 + hem_sway),
             (waist[0], waist[1] - h * 0.010 - hem_sway),
             (torso[5][0], torso[5][1] - h * 0.018 + hem_sway)],
            fill=_shift(top, -30), width=max(2, int(h * 0.010)),
            joint="curve")  # ourlet
    for i in range(12):  # grain tissu déterministe, jamais de logo
        gx = waist[0] + ((i * 37) % 100 - 50) / 50 * waist_w * 0.82
        gy = chest[1] + ((i * 53) % 100) / 100 * (waist[1] - chest[1])
        dr.line([(gx, gy), (gx + h * 0.012, gy)],
                fill=_shift(top, 10 if i % 2 else -10),
                width=max(1, int(h * 0.004)))
    # poches pantalon + braguette
    for side in (-1, 1):
        a = pt(hip, hip_w * 0.62, side)
        dr.arc([a[0] - h * 0.024, a[1] - h * 0.006, a[0] + h * 0.024,
                a[1] + h * 0.045], 15, 165, fill=_shift(bottom, -42),
               width=max(2, int(h * 0.008)))
    dr.line([(hip[0], hip[1] + h * 0.012), (hip[0], hip[1] + h * 0.068)],
            fill=_shift(bottom, -40), width=max(2, int(h * 0.008)))
    if ch["female"]:  # poitrine discrète, logique
        for side in (-0.42, 0.42):
            c = pt(chest, sh_w * side, 1)
            dr.arc([c[0] - h * 0.038, c[1] - h * 0.005,
                    c[0] + h * 0.038, c[1] + h * 0.062],
                   20, 160, fill=_shift(top, -20), width=max(2, int(h * 0.008)))
    for i, f in enumerate((0.25, 0.5, 0.75)):  # plis tissu
        a = (waist[0] + (chest[0] - waist[0]) * f, waist[1] + (chest[1] - waist[1]) * f)
        dr.line([pt(a, waist_w * 0.8, -1), pt(a, waist_w * 0.55, 1)],
                fill=_shift(top, -22), width=max(2, int(h * 0.009)))
    dr.line([pt(waist, waist_w, -1), pt(waist, waist_w, 1)],
            fill=_shift(bottom, -30), width=int(h * 0.030))  # ceinture
    dr.rectangle([waist[0] - h * 0.017, waist[1] - h * 0.013,
                  waist[0] + h * 0.017, waist[1] + h * 0.013],
                 outline=(214, 190, 120), width=max(2, int(h * 0.008)))  # boucle
    # cou + trapèzes + col en V
    dr.polygon([(neck_base[0] - hr * 0.52, neck_base[1] + h * 0.035),
                (neck_base[0] + hr * 0.52, neck_base[1] + h * 0.035),
                (head[0] + hr * 0.40, head[1] + hr * 0.55),
                (head[0] - hr * 0.40, head[1] + hr * 0.55)], fill=_shift(skin, -20))
    dr.polygon([(neck_base[0] - sh_w * 0.62, neck_base[1] + h * 0.035),
                (neck_base[0] + sh_w * 0.62, neck_base[1] + h * 0.035),
                (neck_base[0], neck_base[1] + h * 0.105)],
               fill=_shift(skin, -6))  # décolleté/col
    dr.line([(neck_base[0] - sh_w * 0.62, neck_base[1] + h * 0.035),
             (neck_base[0], neck_base[1] + h * 0.105),
             (neck_base[0] + sh_w * 0.62, neck_base[1] + h * 0.035)],
            fill=_shift(top, -42), width=max(2, int(h * 0.014)))
    for side in (-1, 1):  # clavicules
        dr.line([(neck_base[0] + side * h * 0.018,
                  neck_base[1] + h * 0.052),
                 (neck_base[0] + side * sh_w * 0.72,
                  neck_base[1] + h * 0.038)],
                fill=_shift(skin, -34), width=max(2, int(h * 0.007)))
    dr.ellipse([neck_base[0] - hr * 0.30, neck_base[1] - h * 0.008,
                neck_base[0] + hr * 0.30, neck_base[1] + h * 0.018],
               fill=_shift(skin, -30))  # ombre du cou sous mâchoire
    draw_leg("leg_f")
    draw_arm("arm_f")
    _face(dr, head, hr, facing, ch, t, phase, action)
    # rim light torse côté soleil
    dr.line([torso[4], torso[5]], fill=_shift(top, 38),
            width=max(2, int(h * 0.006)))
    small = ov.resize((crop_w // SS, crop_h // SS), Image.LANCZOS)
    img.paste(small, (paste_x, paste_y), small)
    return pose["strike"]


def _car_with_driver(img, spec, t):
    """Voiture AVEC pilote visible (règle bloquante Vol.14)."""
    dr = ImageDraw.Draw(img, "RGBA")
    bob = math.sin(t * 9) * 2.4
    x0, y0 = W * 0.20, H * 0.60 + bob
    body = _shift((196, 52, 60), spec["palette_shift"])
    dr.ellipse([x0 + 40, y0 + 168, x0 + 760, y0 + 202], fill=(0, 0, 0, 80))
    dr.rounded_rectangle([x0, y0 + 78, x0 + 800, y0 + 178], radius=42, fill=body)
    dr.polygon([(x0 + 150, y0 + 84), (x0 + 252, y0 - 44), (x0 + 540, y0 - 44),
                (x0 + 648, y0 + 84)], fill=_shift(body, -18))
    # windows
    dr.polygon([(x0 + 268, y0 - 28), (x0 + 392, y0 - 28), (x0 + 392, y0 + 72),
                (x0 + 196, y0 + 72)], fill=(168, 216, 238))
    dr.polygon([(x0 + 410, y0 - 28), (x0 + 528, y0 - 28), (x0 + 612, y0 + 72),
                (x0 + 410, y0 + 72)], fill=(188, 228, 246))
    # driver: head, torso, arms on wheel, seatbelt
    ch = spec["characters"][0]
    skin, hair, top = tuple(ch["skin"]), tuple(ch["hair"]), tuple(ch["top"])
    hx, hy, hr = x0 + 452, y0 + 6, 40
    dr.polygon([(hx - 46, y0 + 78), (hx + 46, y0 + 78), (hx + 34, hy + 30),
                (hx - 34, hy + 30)], fill=top)
    dr.ellipse([hx - hr, hy - hr, hx + hr, hy + hr], fill=skin)
    dr.pieslice([hx - hr, hy - hr - 4, hx + hr, hy + hr * 0.6],
                start=180, end=360, fill=hair)
    dr.ellipse([hx + 10, hy - 6, hx + 18, hy + 4], fill=(26, 22, 22))
    dr.arc([hx + 2, hy + 12, hx + 30, hy + 30], 15, 150,
           fill=(146, 62, 58), width=4)
    wheel = (hx + 96, y0 + 58)
    dr.ellipse([wheel[0] - 34, wheel[1] - 34, wheel[0] + 34, wheel[1] + 34],
               outline=(34, 36, 44), width=9)
    dr.line([(hx + 30, hy + 42), (wheel[0] - 8, wheel[1] - 20)],
            fill=skin, width=17)
    dr.line([(hx + 34, hy + 52), (wheel[0] - 4, wheel[1] + 22)],
            fill=_shift(skin, -24), width=15)
    dr.line([(hx - 38, hy + 34), (hx + 40, y0 + 78)], fill=(40, 42, 52), width=10)
    # details, no logo / no plate text
    dr.rounded_rectangle([x0 + 742, y0 + 104, x0 + 798, y0 + 132], radius=12,
                         fill=(255, 226, 140))
    dr.rounded_rectangle([x0 + 4, y0 + 104, x0 + 46, y0 + 130], radius=10,
                         fill=(150, 30, 40))
    dr.line([x0 + 398, y0 + 84, x0 + 398, y0 + 172], fill=_shift(body, -44), width=4)
    dr.line([x0 + 428, y0 + 108, x0 + 478, y0 + 108], fill=_shift(body, -54), width=7)
    for wx in (x0 + 150, x0 + 648):
        dr.ellipse([wx - 56, y0 + 118, wx + 56, y0 + 230], fill=(26, 28, 34))
        dr.ellipse([wx - 30, y0 + 144, wx + 30, y0 + 204], fill=(196, 202, 212))
        for a in range(5):
            ang = t * 11 + a * math.tau / 5
            dr.line([(wx, y0 + 174),
                     (wx + math.cos(ang) * 27, y0 + 174 + math.sin(ang) * 27)],
                    fill=(90, 96, 110), width=6)
    # speed lines
    for i in range(6):
        y = y0 + 30 + i * 26
        x = (i * 331 - t * 760) % (W + 300) - 150
        if x < x0 - 60 or x > x0 + 860:
            dr.line([x, y, x + 92, y], fill=(255, 255, 255, 120), width=4)


def _depth_pass(img, spec, t):
    """Profondeur 3D: sol en perspective, brume, halo lumineux."""
    dr = ImageDraw.Draw(img, "RGBA")
    interior = spec["location"] in ("bibliotheque", "cafe", "cuisine")
    horizon = H * (0.68 if interior else 0.62)
    if not interior:
        ground_top = {"plage": 0.815, "ville": 0.71, "foret": 0.735,
                      "montagne": 0.735, "desert": 0.70, "souk": 0.78,
                      "route": 0.66}.get(spec["location"], 0.72)
        vx = W * 0.52  # point de fuite, lignes au sol seulement
        for i in range(-7, 8):
            dr.line([(vx + i * 30, H * ground_top), (vx + i * 230, H)],
                    fill=(255, 255, 255, 24), width=3)
        for f in (ground_top + 0.05, ground_top + 0.11, 0.94):
            if f < 1.0:
                dr.line([0, H * f, W, H * f], fill=(0, 0, 0, 28), width=3)
    # brume de profondeur a l'horizon (extérieurs seulement)
    if not interior:
        for i in range(5):
            y = horizon - 26 + i * 13
            dr.rectangle([0, y, W, y + 13],
                         fill=(235, 240, 255, 16 - i * 2))
    # rayon de lumiere diagonal (key light)
    sx = W * 0.80
    dr.polygon([(sx - 60, 0), (sx + 130, 0), (W * 0.30, H), (W * 0.02, H)],
               fill=(255, 214, 150, 9))
    return img


def _foreground_dof(img, spec, t):
    """Premier plan flou (profondeur de champ) + bokeh: effet camera 3D."""
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    dr = ImageDraw.Draw(ov, "RGBA")
    rng = random.Random(spec["spec_hash"][:6] + "dof")
    for cx, cy, r in ((-40, H + 30, 230), (W + 50, H + 20, 260),
                      (-70, -40, 150), (W + 80, -50, 170)):
        dr.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(16, 18, 34, 92))
    for i in range(14):
        x = rng.uniform(0, W)
        y = rng.uniform(H * 0.55, H * 1.02)
        r = rng.uniform(14, 46)
        dr.ellipse([x - r, y - r, x + r, y + r],
                   outline=(255, 230, 190, 52), width=5)
    img.paste(Image.alpha_composite(
        img.convert("RGBA"), ov.filter(ImageFilter.GaussianBlur(17))
    ).convert("RGB"), (0, 0))
    return img


# ---------------------------------------------------------------- library
# Récit sensé (28 déc. soir, retour Nabil « pas jolie ni sensée ») :
# la marche sur place sur un tapis ovale est remplacée par une
# mini-histoire lisible — elle traverse la bibliothèque vers un livre
# qui brille, le prend, l'ouvre, et les étoiles montent des pages.
# Profil élégant (pas de visage frontal), palette feutrée, lumière
# chaude, aucun bandeau titre.
_LIB_BG_CACHE = {}


def _smooth(pts, closed=True, samples=10):
    """Catmull-Rom: polygone doux à partir de points de contrôle."""
    if len(pts) < 3:
        return pts
    ext = ([pts[-1]] + list(pts) + [pts[0], pts[1]]) if closed else \
        ([pts[0]] + list(pts) + [pts[-1], pts[-1]])
    out = []
    for i in range(len(ext) - 3):
        p0, p1, p2, p3 = ext[i:i + 4]
        for j in range(samples):
            u = j / samples
            out.append(tuple(
                0.5 * ((2 * p1[k]) + (-p0[k] + p2[k]) * u
                       + (2 * p0[k] - 5 * p1[k] + 4 * p2[k] - p3[k]) * u * u
                       + (-p0[k] + 3 * p1[k] - 3 * p2[k] + p3[k]) * u ** 3)
                for k in (0, 1)))
    return out


def _grad_poly(img, pts, top, bottom):
    """Polygone rempli d'un dégradé vertical (volume doux)."""
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    x0, x1 = max(0, int(min(xs))), min(img.width, int(max(xs)) + 1)
    y0, y1 = max(0, int(min(ys))), min(img.height, int(max(ys)) + 1)
    if x1 <= x0 or y1 <= y0:
        return
    h = y1 - y0
    arr = np.zeros((h, x1 - x0, 4), dtype=np.uint8)
    for i in range(h):
        arr[i, :, :3] = _lerp(top, bottom, i / max(1, h - 1))
        arr[i, :, 3] = 255
    layer = Image.fromarray(arr, "RGBA")
    mask = Image.new("L", (x1 - x0, h), 0)
    ImageDraw.Draw(mask).polygon([(x - x0, y - y0) for x, y in pts],
                                 fill=255)
    img.paste(layer, (x0, y0), mask)


def _library_bg(spec):
    """Bibliothèque cinéma v6: profondeur, lumière, matière.

    Fenêtre arche + voie lactée + lune décalée (jamais derrière la
    tête), étagères feutrées avec piles horizontales et vides qui
    respirent, échelle, parquet avec reflet de fenêtre, tapis à
    bordure, lampes chaudes. Palette désaturée: le personnage et le
    livre doré portent le regard, pas le décor.
    """
    key = spec["spec_hash"]
    if key in _LIB_BG_CACHE:
        return _LIB_BG_CACHE[key].copy()
    rng = random.Random(key[:8] + "lib6")
    arr = np.zeros((H, W, 3), dtype=np.uint8)
    for y in range(H):
        arr[y, :] = _lerp((22, 26, 54), (58, 42, 40), y / H)
    img = Image.fromarray(arr)
    dr = ImageDraw.Draw(img, "RGBA")
    # panneaux muraux discrets entre fenêtre et étagères
    for px in (428, 824):
        dr.rounded_rectangle([px, 60, px + 28, 500], radius=10,
                             fill=(40, 34, 52, 160))
        dr.rounded_rectangle([px + 5, 72, px + 23, 488], radius=8,
                             outline=(120, 96, 66, 120), width=2)
    # --- fenêtre arche: ciel profond, voie lactée, lune, collines
    wx0, wy0, wx1, wy1 = 500, 36, 780, 516
    dr.rounded_rectangle([wx0 - 18, wy0 - 18, wx1 + 18, wy1 + 14],
                         radius=150, fill=(92, 66, 42))
    dr.rounded_rectangle([wx0 - 8, wy0 - 8, wx1 + 8, wy1 + 6],
                         radius=144, fill=(64, 48, 36))
    sky = Image.new("RGB", (W, H), (12, 18, 52))
    sd = ImageDraw.Draw(sky, "RGBA")
    for y in range(wy0, wy1, 4):  # dégradé ciel dans la fenêtre
        sd.line([wx0, y, wx1, y],
                fill=_lerp((10, 16, 48), (34, 42, 92),
                           (y - wy0) / (wy1 - wy0)), width=4)
    # voie lactée: bande diagonale douce, couche compositée floue
    mw = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    md = ImageDraw.Draw(mw, "RGBA")
    for i in range(60):
        u = i / 59
        x = wx0 + 66 + u * 176 + rng.uniform(-24, 24)
        y = wy1 - 96 - u * 318 + rng.uniform(-18, 18)
        r = rng.uniform(14, 40)
        md.ellipse([x - r, y - r * 0.55, x + r, y + r * 0.55],
                   fill=(188, 200, 248, 15))
    sky = Image.alpha_composite(
        sky.convert("RGBA"),
        mw.filter(ImageFilter.GaussianBlur(13))).convert("RGB")
    sd = ImageDraw.Draw(sky, "RGBA")
    for _ in range(240):
        x, y = rng.uniform(wx0 + 14, wx1 - 14), rng.uniform(wy0 + 12, wy1 - 40)
        r = rng.uniform(0.7, 2.0)
        sd.ellipse([x, y, x + r, y + r],
                   fill=_lerp((30,34,70),(255,246,214),rng.uniform(0.35,1.0)))
    for _ in range(14):  # étoiles brillantes à croix
        x, y = rng.uniform(wx0 + 30, wx1 - 30), rng.uniform(wy0 + 30, wy1 - 120)
        r = rng.uniform(2.2, 3.4)
        sd.ellipse([x - r, y - r, x + r, y + r], fill=(255, 250, 226))
        sd.line([x - r * 3.2, y, x + r * 3.2, y], fill=(150, 150, 180), width=2)
        sd.line([x, y - r * 3.2, x, y + r * 3.2], fill=(150, 150, 180), width=2)
    # collines lointaines + quelques fenêtres de village
    hills = [(wx0, wy1), (wx0, 462), (wx0 + 90, 438), (wx0 + 180, 466),
             (wx0 + 250, 442), (wx1, 470), (wx1, wy1)]
    sd.polygon(hills, fill=(16, 24, 52))
    for _ in range(16):
        x, y = rng.uniform(wx0 + 24, wx1 - 24), rng.uniform(452, 500)
        sd.rectangle([x, y, x + 4, y + 5], fill=(255, 206, 130))
    # lune croissant, haut droite, loin de la tête du personnage
    mx, my = 716, 104
    moon = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    mdr = ImageDraw.Draw(moon, "RGBA")
    for gr, a in ((62, 22), (42, 34)):
        mdr.ellipse([mx - gr, my - gr, mx + gr, my + gr],
                    fill=(214, 226, 255, a))
    mdr.ellipse([mx - 25, my - 25, mx + 25, my + 25],
                fill=(242, 246, 252, 255))
    cut = Image.new("L", (W, H), 0)
    ImageDraw.Draw(cut).ellipse([mx - 2, my - 23, mx + 36, my + 23],
                                fill=255)
    moon.putalpha(ImageChops.subtract(moon.getchannel("A"), cut))
    sky = Image.alpha_composite(sky.convert("RGBA"), moon).convert("RGB")
    sd = ImageDraw.Draw(sky, "RGBA")
    # masque arche: rien ne déborde de la fenêtre
    mask = Image.new("L", (W, H), 0)
    ImageDraw.Draw(mask).rounded_rectangle([wx0, wy0, wx1, wy1],
                                           radius=140, fill=255)
    img.paste(sky, (0, 0), mask)
    dr = ImageDraw.Draw(img, "RGBA")
    dr.line([640, wy0 + 4, 640, wy1], fill=(70, 52, 38), width=7)
    dr.line([wx0 + 6, 306, wx1 - 6, 306], fill=(70, 52, 38), width=6)
    dr.rounded_rectangle([wx0, wy0, wx1, wy1], radius=140,
                         outline=(110, 84, 54), width=4)
    # --- étagères: bois sombre, livres feutrés, piles, vides, objets
    cols = [(110, 64, 66), (64, 78, 100), (76, 96, 82), (150, 116, 76),
            (88, 72, 102), (178, 162, 136), (60, 88, 94), (128, 84, 66),
            (92, 68, 78), (72, 88, 76), (104, 80, 58), (70, 70, 96)]
    cols = [_lerp(c, (92, 74, 62), 0.34) for c in cols]  # désaturer
    for sx0, sx1 in ((0, 420), (860, W)):
        dr.rectangle([sx0, 24, sx1, 522], fill=(52, 38, 30))
        dr.rectangle([sx0, 24, sx1, 40], fill=(74, 54, 38))
        for row in range(4):
            yb = 152 + row * 121
            shade = 1.0 - row * 0.07
            x = sx0 + 20
            while x < sx1 - 36:
                r = rng.random()
                if r < 0.07:  # vide: vase ou globe silhouette
                    vw = rng.uniform(30, 46)
                    if True:
                        cxv = x + vw / 2
                        dr.polygon([(cxv - 11, yb), (cxv + 11, yb),
                                    (cxv + 6, yb - 34), (cxv + 3, yb - 52),
                                    (cxv - 3, yb - 52), (cxv - 6, yb - 34)],
                                   fill=_lerp((70, 96, 104), (40, 40, 48), 0.3))
                    else:
                        cxv, cyv = x + vw / 2, yb - 34
                        dr.ellipse([cxv - 24, cyv - 24, cxv + 24, cyv + 24],
                                   fill=(66, 88, 82))
                        dr.arc([cxv - 24, cyv - 24, cxv + 24, cyv + 24],
                               200, 340, fill=(150, 132, 92), width=3)
                        dr.line([cxv - 16, yb, cxv + 16, yb],
                                fill=(96, 68, 44), width=5)
                    x += vw + 6
                    continue
                if r < 0.16:  # pile horizontale
                    pw = rng.uniform(52, 72)
                    py = yb
                    for _ in range(rng.randint(2, 4)):
                        ph = rng.uniform(13, 19)
                        col = _shift(cols[rng.randrange(len(cols))],
                                     rng.randint(-12, 12))
                        col = tuple(int(v * shade) for v in col)
                        dr.rounded_rectangle([x, py - ph, x + pw, py],
                                             radius=3, fill=col)
                        dr.line([x + 6, py - ph / 2, x + pw - 6, py - ph / 2],
                                fill=_shift(col, 34), width=2)
                        py -= ph + 2
                    x += pw + rng.uniform(4, 9)
                    continue
                bw = rng.uniform(16, 29)
                bh = rng.uniform(74, 104)
                col = _shift(cols[rng.randrange(len(cols))],
                             rng.randint(-13, 13))
                col = tuple(int(v * shade) for v in col)
                lean = rng.uniform(-4, 4) if rng.random() < 0.10 else 0
                dr.polygon([(x, yb), (x + bw, yb), (x + bw + lean, yb - bh),
                            (x + lean, yb - bh)], fill=col)
                dr.line([x + bw - 3, yb - 4, x + bw - 3 + lean, yb - bh + 4],
                        fill=_shift(col, -26), width=3)  # bord ombre
                if rng.random() < 0.75:
                    dr.line([x + 3, yb - bh + 13, x + bw - 4, yb - bh + 13],
                            fill=_shift(col, 40), width=3)
                if True:
                    dr.line([x + 3, yb - 15, x + bw - 4, yb - 15],
                            fill=_shift(col, -28), width=3)
                x += bw + rng.uniform(1.5, 4.5)
            dr.rectangle([sx0 + 8, yb, sx1 - 8, yb + 12], fill=(92, 64, 42))
            dr.rectangle([sx0 + 8, yb + 12, sx1 - 8, yb + 17],
                         fill=(44, 32, 24))
        # voile d'ombre bas d'étagère (profondeur)
        for i in range(60):
            dr.line([sx0, 522 - i, sx1, 522 - i],
                    fill=(20, 16, 24, int(70 * (1 - i / 60))))
    # échelle appuyée sur l'étagère gauche
    for dx in (0, 44):
        dr.line([(96 + dx, 522), (150 + dx, 120)], fill=(104, 74, 48), width=9)
    for i in range(7):
        u = i / 6
        dr.line([(96 + 54 * u, 522 - 402 * u), (140 + 54 * u, 522 - 402 * u)],
                fill=(122, 88, 56), width=7)
    # --- sol: parquet perspective + reflet fenêtre + tapis bordé
    for y in range(522, H):
        dr.line([0, y, W, y], fill=_lerp((100, 70, 46), (60, 40, 30),
                                         (y - 522) / 198))
    for i in range(-9, 10):
        dr.line([(640 + i * 50, 522), (640 + i * 196, H)],
                fill=(46, 30, 20, 105), width=3)
    for f in (552, 594, 648):
        dr.line([0, f, W, f], fill=(46, 30, 20, 84), width=3)
    sheen = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(sheen).polygon([(540, 522), (742, 522), (860, H),
                                   (424, H)], fill=(150, 170, 230, 46))
    img = Image.alpha_composite(
        img.convert("RGBA"),
        sheen.filter(ImageFilter.GaussianBlur(26))).convert("RGB")
    dr = ImageDraw.Draw(img, "RGBA")
    dr.polygon([(536, 526), (746, 526), (902, H), (380, H)],
               fill=(98, 46, 54))
    dr.polygon([(560, 534), (722, 534), (852, H), (430, H)],
               outline=(190, 150, 100), width=4)
    dr.polygon([(584, 544), (698, 544), (806, H), (476, H)],
               outline=(150, 104, 84), width=3)
    # --- lampes pendantes chaudes, hauteurs différentes
    for lx, ly in ((238, 104), (1064, 84)):
        dr.line([lx, 0, lx, ly], fill=(26, 22, 20), width=4)
        dr.polygon([(lx - 132, 452), (lx + 132, 452), (lx + 34, ly + 34),
                    (lx - 34, ly + 34)], fill=(255, 196, 110, 17))
        for gr, a in ((96, 24), (60, 36)):
            dr.ellipse([lx - gr, ly + 24 - gr * 0.5, lx + gr,
                        ly + 24 + gr * 0.85], fill=(255, 200, 116, a))
        dr.polygon([(lx - 48, ly + 42), (lx + 48, ly + 42),
                    (lx + 21, ly), (lx - 21, ly)], fill=(42, 40, 56))
        dr.polygon([(lx - 48, ly + 42), (lx + 48, ly + 42),
                    (lx + 40, ly + 50), (lx - 40, ly + 50)],
                   fill=(206, 168, 102))
        dr.ellipse([lx - 15, ly + 34, lx + 15, ly + 62],
                   fill=(255, 232, 174))
    _LIB_BG_CACHE[key] = img
    return img.copy()


def _ease(u):
    u = max(0.0, min(1.0, u))
    return u * u * (3 - 2 * u)


def _library_story(spec, t, duration):
    """Mini-histoire cinéma v6, sens lisible en 5 temps.

    1 elle traverse vers le livre qui brille, 2 elle s'arrête et le
    regarde, 3 elle tend le bras et le prend, 4 elle l'ouvre,
    5 les étoiles montent en spirale et dessinent une constellation
    dans la fenêtre pendant que la lumière du livre éclaire son
    visage. Profil élégant, robe à plis, cheveux ondulés, pas
    alternés visibles sous l'ourlet, aucun bandeau.
    """
    u = t / max(0.1, duration)
    img = _library_bg(spec).convert("RGBA")
    ch = spec["characters"][0]
    skin, hair = tuple(ch["skin"]), tuple(ch["hair"])
    dress = [(118, 48, 60), (46, 78, 88), (78, 54, 100),
             (128, 76, 52)][int(spec["spec_hash"][:2], 16) % 4]
    female = ch.get("female", True)
    gy = 686
    # temps du récit (fractions de durée)
    walk = _ease(u / 0.34)
    look = _ease((u - 0.34) / 0.08)
    reach = _ease((u - 0.42) / 0.12)
    taken = _ease((u - 0.54) / 0.12)
    opened = _ease((u - 0.66) / 0.13)
    walking = 1.0 - walk
    cx = 302 + (716 - 302) * walk
    step_ph = t * 5.6
    bob = abs(math.sin(step_ph)) * 4.2 * walking
    sway = math.sin(step_ph) * walking
    breathe = math.sin(t * 1.9) * 1.6 * (1 - walking)
    lean = 5 * walking  # légère inclinaison en marchant
    # le livre doré sur l'étagère droite: le but, géométrie atteignable
    slot = (876, 356)
    hold = (cx + 112, gy - 256)
    bx = slot[0] + (hold[0] - slot[0]) * taken
    by = slot[1] + (hold[1] - slot[1]) * taken
    pulse = 0.78 + 0.22 * math.sin(t * 3.1) + 0.35 * look * (1 - taken)
    # halo du livre + lumière qui se répand à l'ouverture
    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow, "RGBA")
    gr0 = 62 + 90 * opened
    for gr, a in ((gr0 * 1.7, 20), (gr0 * 1.15, 34), (gr0 * 0.62, 54)):
        gd.ellipse([bx - gr * pulse, by - gr * pulse, bx + gr * pulse,
                    by + gr * pulse], fill=(255, 214, 130, a))
    img.alpha_composite(glow.filter(ImageFilter.GaussianBlur(22)))
    # ombre au sol douce, allongée vers la gauche (lumière du livre)
    sh = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(sh).ellipse([cx - 132, gy - 15, cx + 138, gy + 24],
                               fill=(10, 8, 18, 118))
    img.alpha_composite(sh.filter(ImageFilter.GaussianBlur(15)))
    # ---- personnage, couche x2 antialiasée
    SS = 2
    lay = Image.new("RGBA", (W * SS, H * SS), (0, 0, 0, 0))
    L = ImageDraw.Draw(lay, "RGBA")

    def P(x, y):
        return (x * SS, y * SS)

    def poly(pts, fill, smooth=True):
        q = _smooth(pts, samples=9) if smooth else pts
        L.polygon([P(x, y) for x, y in q], fill=fill)

    def line(pts, fill, wdt):
        L.line([P(x, y) for x, y in pts], fill=fill,
               width=max(1, int(wdt * SS)), joint="curve")

    def limb(a, b, w1, w2, col, hi=None):
        _taper(L, P(*a), P(*b), w1 * SS, w2 * SS, col,
               _shift(col[:3], 22) + (col[3],) if hi else None)

    hip = (cx, gy - 272 - bob)
    shoulder = (cx + 4 + lean, gy - 426 - bob + breathe * 0.4)
    head_up = look * 5 + opened * 7
    hx, hy = cx + 22 + lean, gy - 496 - bob - head_up
    # pas alternés: chaussures visibles sous l'ourlet, puis jointes
    for sgn in (1, -1):
        ph = math.sin(step_ph) * 44 * walking * sgn
        lift = max(0.0, math.cos(step_ph) * sgn) * 16 * walking
        fx = cx + ph + (18 if sgn > 0 else -2) + (1 - walking) * (10 if sgn > 0 else -14)
        fy = gy - lift
        if not female:  # pantalon
            limb((hip[0] + sgn * 13, hip[1] + 6), (fx + 2, fy - 20),
                 34, 22, _shift(tuple(ch["bottom"]), -8 if sgn < 0 else 6) + (255,))
        shoe = (96, 60, 54, 255) if sgn > 0 else (72, 46, 44, 255)
        poly([(fx - 8, fy - 17), (fx + 16, fy - 19), (fx + 34, fy - 7),
              (fx + 36, fy - 1), (fx - 9, fy - 1)], shoe)
        line([(fx - 9, fy - 2), (fx + 36, fy - 2)], (46, 32, 30, 255), 4)
    # cheveux: masse ondulée derrière + mèches lumière, retard de marche
    wave = math.sin(t * 2.2) * 5 - sway * 12
    if female:
        poly([(hx + 26, hy - 40), (hx - 6, hy - 52), (hx - 40, hy - 34),
              (hx - 52, hy + 22), (hx - 66 + wave, gy - 348 - bob),
              (hx - 82 + wave, gy - 288 - bob), (hx - 52 + wave, gy - 306 - bob),
              (hx - 58 + wave * 0.7, gy - 368 - bob), (hx - 30, hy + 44),
              (hx + 2, hy + 8)], hair + (255,))
        for k in range(4):
            line([(hx - 28 + k * 13, hy - 40),
                  (hx - 46 + k * 12 + wave * 0.6, gy - 438 - bob),
                  (hx - 38 + k * 12 + wave * 0.8, gy - 386 - bob),
                  (hx - 54 + k * 12 + wave, gy - 326 - bob)],
                 _shift(hair, 30 if k % 2 else -16) + (255,), 5)
    # robe / manteau: silhouette continue, plis, voile, liseré lumière
    hem = sway * 15 + math.sin(t * 2.0) * 4
    if female:
        pts = [(shoulder[0] - 29, shoulder[1] + 2),
               (shoulder[0] + 31, shoulder[1] + 12),
               (cx + 38 + lean, gy - 356 - bob), (cx + 27, hip[1] - 6),
               (cx + 58, gy - 196), (cx + 84, gy - 108), (cx + 104 + hem, gy - 34),
               (cx + 42, gy - 30), (cx - 48, gy - 30),
               (cx - 108 + hem, gy - 38), (cx - 88, gy - 112), (cx - 62, gy - 198),
               (cx - 29, hip[1] - 6), (cx - 35, gy - 358 - bob)]
    else:
        pts = [(shoulder[0] - 34, shoulder[1]),
               (shoulder[0] + 37, shoulder[1] + 8),
               (cx + 40, gy - 336 - bob), (cx + 54, gy - 128),
               (cx + 28, gy - 116), (cx - 42, gy - 116),
               (cx - 60, gy - 140), (cx - 38, gy - 344 - bob)]
    _grad_poly(lay, [(x * SS, y * SS) for x, y in _smooth(pts, samples=9)],
               _shift(dress, 20) + (255,), _shift(dress, -56) + (255,))
    L = ImageDraw.Draw(lay, "RGBA")
    if female:
        # voile translucide sur la jupe + plis courbes ombre/lumière
        poly([(cx - 26, hip[1]), (cx + 28, hip[1]),
              (cx + 88 + hem, gy - 40), (cx + 30, gy - 26),
              (cx - 60, gy - 26), (cx - 92 + hem, gy - 44)],
             _lerp(dress, (226, 170, 150), 0.12) + (255,))
        for k, off in enumerate((-46, -18, 14, 44)):
            col = _lerp(dress, (36, 20, 28) if k % 2 else (238, 190, 160), 0.24) + (255,)
            line([(cx + off * 0.34, hip[1] + 10),
                  (cx + off * 0.72 + hem * 0.4 + (10 if off > 0 else -10), gy - 158),
                  (cx + off + hem, gy - 38)], col, 6)
        # ceinture dorée + nœud dos
        line([(cx - 28, hip[1] - 14), (cx + 2, hip[1] - 9),
              (cx + 28, hip[1] - 14)], (212, 172, 104, 255), 9)
        poly([(cx - 30, hip[1] - 12), (cx - 52, hip[1] + 26 + hem * 0.4),
              (cx - 34, hip[1] + 34), (cx - 20, hip[1] + 2)],
             _shift(dress, 18) + (255,))
        # décolleté + liseré doré
        poly([(shoulder[0] - 12, shoulder[1] + 2),
              (shoulder[0] + 26, shoulder[1] + 10),
              (shoulder[0] + 8, shoulder[1] + 44)], skin + (255,))
        line([(shoulder[0] - 12, shoulder[1] + 2),
              (shoulder[0] + 8, shoulder[1] + 44),
              (shoulder[0] + 26, shoulder[1] + 10)],
             (212, 172, 104, 255), 4)
    # liseré lumière chaude sur le dos (rim) et le devant
    line([(shoulder[0] - 28, shoulder[1] + 6), (cx - 34, gy - 350 - bob),
          (cx - 68, gy - 176), (cx - 98 + hem, gy - 40)],
         (255, 206, 140, 255), 4)
    line([(cx + 36 + lean, gy - 352 - bob), (cx + 62, gy - 168),
          (cx + 94 + hem, gy - 36)], _lerp(dress, (255, 220, 160), 0.55) + (255,), 4)
    # bras arrière: balance, puis soutient le livre par dessous
    back_swing = (cx - 40 - sway * 26, gy - 270 - bob)
    back_hold = (bx - 52, by + 38)
    bh = tuple(back_swing[i] + (back_hold[i] - back_swing[i]) * opened
               for i in (0, 1))
    b_elbow = (cx - 44 - sway * 12, gy - 344 - bob)
    if opened > 0:
        b_elbow = (b_elbow[0] + ((cx + 30) - b_elbow[0]) * opened,
                   b_elbow[1] + ((gy - 330) - b_elbow[1]) * opened)
    limb((shoulder[0] - 12, shoulder[1] + 14), b_elbow, 27, 20,
         _shift(dress, -16) + (255,))
    limb(b_elbow, bh, 19, 14, _shift(skin, -30) + (255,))
    L.ellipse([P(bh[0] - 12, bh[1] - 10), P(bh[0] + 13, bh[1] + 11)],
              fill=_shift(skin, -22) + (255,))
    # cou fin + visage de profil raffiné (nez petit, menton doux)
    poly([(hx - 20, hy + 62), (hx + 8, hy + 58), (hx + 4, hy + 26),
          (hx - 16, hy + 24)], _shift(skin, -16) + (255,))
    face = [(hx - 30, hy - 34), (hx - 4, hy - 47), (hx + 18, hy - 42),
            (hx + 29, hy - 27), (hx + 30, hy - 13), (hx + 26, hy - 3),
            (hx + 37, hy + 7), (hx + 28, hy + 14), (hx + 31, hy + 21),
            (hx + 28, hy + 27), (hx + 31, hy + 34), (hx + 22, hy + 46),
            (hx + 2, hy + 54), (hx - 20, hy + 44), (hx - 31, hy + 18),
            (hx - 33, hy - 8)]
    # lumière du livre sur le visage (grandit à l'ouverture)
    warm_k = 0.08 + 0.30 * opened + 0.12 * look * (1 - taken)
    poly(face, _lerp(skin, (255, 216, 154), warm_k) + (255,))
    L.ellipse([P(hx + 6, hy + 16), P(hx + 28, hy + 34)],
              fill=_lerp(skin, (226, 138, 118), 0.24) + (255,))  # blush
    # oreille discrète sous les cheveux
    L.ellipse([P(hx - 17, hy + 4), P(hx - 8, hy + 17)],
              fill=_shift(skin, -10) + (255,))
    # œil en amande qui regarde le livre puis les étoiles
    eye = (hx + 16, hy - 7 - head_up * 0.3)
    poly([(eye[0] - 10, eye[1]), (eye[0] - 1, eye[1] - 5),
          (eye[0] + 10, eye[1] - 2), (eye[0] + 2, eye[1] + 3)],
         (40, 28, 26, 255))
    line([(eye[0] + 9, eye[1] - 2), (eye[0] + 16, eye[1] - 7)],
         (36, 26, 24, 255), 3.5)  # cil
    line([(hx + 2, hy - 20), (hx + 16, hy - 23), (hx + 27, hy - 19)],
         _shift(hair, 16) + (255,), 4)  # sourcil doux
    # bouche petite, sourire qui naît à l'ouverture
    smile = opened * 3
    line([(hx + 25, hy + 28), (hx + 30, hy + 28 - smile * 0.4)],
         (158, 76, 78, 255), 4)
    # frange / dessus de tête, mèche qui encadre le visage
    if female:
        poly([(hx + 30, hy - 24), (hx + 18, hy - 48), (hx - 16, hy - 54),
              (hx - 42, hy - 32), (hx - 40, hy + 8), (hx - 24, hy - 20),
              (hx + 4, hy - 34), (hx + 24, hy - 16)], hair + (255,))
        # petit bijou étoile dans les cheveux
        jx, jy = hx - 24, hy - 34
        L.ellipse([P(jx - 4, jy - 4), P(jx + 4, jy + 4)],
                  fill=(240, 210, 140, 255))
        line([(jx - 9, jy), (jx + 9, jy)], (240, 210, 140, 220), 3)
        line([(jx, jy - 9), (jx, jy + 9)], (240, 210, 140, 220), 3)
    else:
        poly([(hx + 29, hy - 27), (hx + 14, hy - 50), (hx - 22, hy - 48),
              (hx - 40, hy - 24), (hx - 34, hy + 4), (hx - 14, hy - 26),
              (hx + 16, hy - 32)], hair + (255,))
    # bras avant: balance -> tend vers le livre -> le tient
    swing_h = (cx + 44 - sway * 34, gy - 272 - bob)
    shelf_h = (slot[0] - 22, slot[1] + 26)
    hold_h = (bx + 54, by + 44)
    if reach < 1:
        fh = tuple(swing_h[i] + (shelf_h[i] - swing_h[i]) * reach
                   for i in (0, 1))
    elif taken < 1:
        fh = tuple(shelf_h[i] + (hold_h[i] - shelf_h[i]) * taken
                   for i in (0, 1))
    else:
        fh = hold_h
    sh_pt = (shoulder[0] + 14, shoulder[1] + 16)
    elbow = ((sh_pt[0] + fh[0]) / 2 + 4,
             (sh_pt[1] + fh[1]) / 2 + 40 * (1 - reach * 0.75))
    mid_arm = (sh_pt[0] + (elbow[0] - sh_pt[0]) * 0.55,
               sh_pt[1] + (elbow[1] - sh_pt[1]) * 0.55)
    limb(sh_pt, elbow, 30, 21, _shift(dress, 6) + (255,), hi=True)  # manche
    limb(mid_arm, elbow, 24, 20, _lerp(dress, (238, 190, 160), 0.28) + (255,))  # voile manche
    limb(elbow, fh, 20, 14, skin + (255,), hi=True)  # avant-bras
    # main allongée, doigts suggérés
    L.ellipse([P(fh[0] - 12, fh[1] - 10), P(fh[0] + 15, fh[1] + 11)],
              fill=skin + (255,))
    for k in range(3):
        line([(fh[0] + 8, fh[1] - 4 + k * 6),
              (fh[0] + 20, fh[1] - 2 + k * 6)], _shift(skin, -30) + (255,), 3.5)
    img.alpha_composite(lay.resize((W, H), Image.LANCZOS))
    dr = ImageDraw.Draw(img, "RGBA")
    # ---- le livre: fermé doré, transporté, puis ouvert lumineux
    if opened < 0.04:
        bw2, bh2 = 18 + 3 * taken, 38 + 5 * taken
        dr.rounded_rectangle([bx - bw2, by - bh2, bx + bw2, by + bh2],
                             radius=5, fill=(198, 150, 76))
        dr.rectangle([bx - bw2, by - bh2, bx - bw2 + 9, by + bh2],
                     fill=(146, 104, 50))
        dr.line([bx - bw2 + 4, by - bh2 + 12, bx + bw2 - 4, by - bh2 + 12],
                fill=(248, 228, 172), width=4)
        dr.line([bx - bw2 + 4, by + bh2 - 12, bx + bw2 - 4, by + bh2 - 12],
                fill=(248, 228, 172), width=4)
        # étoile gravée sur la couverture
        dr.line([bx - 8, by, bx + 10, by], fill=(255, 242, 198), width=3)
        dr.line([bx + 1, by - 10, bx + 1, by + 10], fill=(255, 242, 198), width=3)
        dr.ellipse([bx - 3, by - 4, bx + 5, by + 4], fill=(255, 248, 220))
    else:
        spread = 26 + 56 * opened
        lift = math.sin(min(1.0, opened) * math.pi) * 7
        # couverture sous les pages
        dr.polygon(_smooth([(bx - spread - 12, by - 18 - lift),
                            (bx + spread + 12, by - 18 - lift),
                            (bx + spread + 6, by + 40), (bx, by + 54),
                            (bx - spread - 6, by + 40)], samples=8),
                   fill=(128, 62, 66))
        for sgn in (-1, 1):
            page = [(bx, by - 8 - lift), (bx + sgn * spread * 0.55, by - 30 - lift),
                    (bx + sgn * spread, by - 24 - lift),
                    (bx + sgn * (spread + 4), by + 32), (bx, by + 46)]
            dr.polygon(_smooth(page, samples=9), fill=(246, 234, 206))
            dr.polygon(_smooth([(bx, by - 8 - lift),
                                (bx + sgn * spread * 0.4, by - 24 - lift),
                                (bx + sgn * spread * 0.4, by + 38),
                                (bx, by + 46)], samples=8),
                       fill=(236, 220, 188))  # ombre près de la reliure
            for k in range(5):
                yy = by - 14 + k * 12 - lift * 0.5
                end_x = spread - 10 - (18 if k in (1, 4) else 0)
                dr.line([bx + sgn * 12, yy,
                         bx + sgn * end_x, yy - 6],
                        fill=(152, 130, 98, 175), width=3)
        dr.line([bx, by - 10 - lift, bx, by + 48], fill=(170, 142, 104), width=4)
    # ---- étoiles: spirale des pages vers la fenêtre + constellation
    if opened > 0.18:
        rng = random.Random(spec["spec_hash"][:6] + "stars6")
        ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        od = ImageDraw.Draw(ov, "RGBA")
        for i in range(46):
            ph = (t * 0.14 + rng.random()) % 1.0
            ang = ph * 9.5 + i * 2.39
            rad = 16 + ph * 150
            x = bx + math.cos(ang) * rad * 0.72 + (640 - bx) * ph * ph * 0.62
            y = by - 26 - ph * 356 + math.sin(ang) * rad * 0.30
            r = 1.0 + 2.4 * math.sin(ph * math.pi)
            a = int(235 * math.sin(ph * math.pi) * min(1.0, opened * 1.6))
            od.line([x - math.cos(ang) * r * 2.4, y + r * 2, x, y],
                    fill=(255, 226, 150, a // 3), width=2)  # traînée
            od.ellipse([x - r, y - r, x + r, y + r], fill=(255, 228, 154, a))
            if i % 7 == 0:
                od.line([x - r * 3.4, y, x + r * 3.4, y],
                        fill=(255, 228, 154, a // 2), width=2)
                od.line([x, y - r * 3.4, x, y + r * 3.4],
                        fill=(255, 228, 154, a // 2), width=2)
        # constellation finale dans la fenêtre (le sens: le livre
        # écrit les étoiles) — apparaît en fondu sur la fin
        const_a = int(200 * _ease((u - 0.80) / 0.16))
        if const_a > 0:
            pts_c = [(540, 262), (566, 214), (606, 232), (630, 182),
                     (668, 204), (652, 254), (606, 232)]
            od.line(pts_c, fill=(255, 236, 180, const_a // 2), width=2,
                    joint="curve")
            for (pxx, pyy) in pts_c[:-1]:
                od.ellipse([pxx - 4, pyy - 4, pxx + 4, pyy + 4],
                           fill=(255, 244, 204, const_a))
                od.line([pxx - 11, pyy, pxx + 11, pyy],
                        fill=(255, 236, 180, const_a // 2), width=2)
                od.line([pxx, pyy - 11, pxx, pyy + 11],
                        fill=(255, 236, 180, const_a // 2), width=2)
        img.alpha_composite(ov)
        dr = ImageDraw.Draw(img, "RGBA")
    # poussière dorée dans les faisceaux
    rng = random.Random(spec["spec_hash"][:6] + "dust6")
    for i in range(48):
        x = (rng.uniform(0, W) + t * rng.uniform(3, 11)) % W
        y = rng.uniform(60, 620) + math.sin(t * 0.8 + i * 1.7) * 11
        r = rng.uniform(1.1, 2.8)
        dr.ellipse([x, y, x + r, y + r], fill=(255, 224, 170, 84))
    # premier plan flou: bords d'étagères, flou demi-résolution
    fg = _LIB_BG_CACHE.get(spec["spec_hash"] + "fg")
    if fg is None:
        ov = Image.new("RGBA", (W // 2, H // 2), (0, 0, 0, 0))
        od = ImageDraw.Draw(ov, "RGBA")
        od.rectangle([-38, 140, 24, H // 2 + 20], fill=(24, 18, 28, 158))
        od.rectangle([W // 2 - 24, 140, W // 2 + 38, H // 2 + 20],
                     fill=(24, 18, 28, 158))
        for cxb, cyb, rb in ((48, 324, 26), (594, 60, 18)):
            od.ellipse([cxb - rb, cyb - rb, cxb + rb, cyb + rb],
                       outline=(255, 216, 150, 58), width=4)
        fg = ov.filter(ImageFilter.GaussianBlur(8)) \
            .resize((W, H), Image.BILINEAR)
        _LIB_BG_CACHE[spec["spec_hash"] + "fg"] = fg
    img.alpha_composite(fg)
    # caméra: poussée lente + suivi doux, ancrée bas
    z = 1.0 + 0.065 * _ease(u)
    cw, chh = int(W / z), int(H / z)
    x0 = int((W - cw) * (0.42 + 0.20 * walk))
    y0 = H - chh
    img = img.crop((x0, y0, x0 + cw, y0 + chh)).resize((W, H), Image.LANCZOS)
    # post cinéma: bloom doux, vignette, grain fin, étalonnage
    base = img.convert("RGB")
    glow = base.resize((W // 2, H // 2), Image.BILINEAR) \
        .filter(ImageFilter.GaussianBlur(8)) \
        .resize((W, H), Image.BILINEAR)
    img = Image.blend(base, ImageChops.screen(base, glow), 0.16)
    global _VIG_CACHE
    if _VIG_CACHE is None:
        vig = Image.new("L", (W, H), 0)
        ImageDraw.Draw(vig).ellipse([-W * 0.25, -H * 0.35,
                                     W * 1.25, H * 1.35], fill=255)
        _VIG_CACHE = vig.filter(ImageFilter.GaussianBlur(90))
    img = Image.composite(img, Image.new("RGB", (W, H), (16, 14, 28)),
                          _VIG_CACHE)
    grng = np.random.default_rng(280600 + int(t * FPS))
    noise = grng.normal(0, 2.6, (H // 2, W // 2)).astype(np.int16)
    arr = np.asarray(img).astype(np.int16)
    arr[::2, ::2] += noise[:, :, None]
    arr[1::2, 1::2] += noise[:, :, None]
    img = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))
    # titre élégant, petit, bas gauche, s'efface — pas de bandeau
    if t < 2.6:
        a = int(232 * min(1.0, max(0.0, (2.6 - t) / 0.8)))
        dr = ImageDraw.Draw(img, "RGBA")
        try:
            f = ImageFont.truetype(
                "/usr/share/fonts/truetype/noto/NotoSerif-Italic.ttf", 33)
        except OSError:
            f = _font(29)
        dr.line([56, H - 90, 116, H - 90], fill=(206, 168, 102, a), width=3)
        dr.text((56, H - 78), "La bibliothèque des étoiles", font=f,
                fill=(246, 236, 214, a))
    img = ImageEnhance.Color(img).enhance(1.04)
    img = ImageEnhance.Contrast(img).enhance(1.05)
    return img


def _crowd_char(rng, female):
    muted = [((104, 92, 84), (62, 58, 66)), ((128, 104, 88), (70, 62, 58)),
             ((92, 110, 104), (54, 58, 64)), ((146, 120, 96), (84, 66, 60)),
             ((110, 96, 118), (58, 54, 70)), ((158, 138, 116), (96, 78, 66))]
    top, bottom = muted[rng.randrange(len(muted))]
    return {"skin": list(rng.choice(SKIN)), "hair": list(rng.choice(HAIR)),
            "top": list(top), "bottom": list(bottom),
            "hair_style": rng.choice(["court", "long", "chignon"]),
            "scale": round(rng.uniform(0.95, 1.03), 3),
            "female": female, "species": "humain"}


def _chair(img, cx, ground, height, facing):
    dr = ImageDraw.Draw(img, "RGBA")
    h = height
    seat_y = ground - h * 0.262
    back_x = cx - facing * h * 0.06
    wood, dark = (116, 82, 54), (88, 60, 38)
    # dossier derrière le torse + barreaux
    dr.rounded_rectangle([back_x - h * 0.145, ground - h * 0.72,
                          back_x + h * 0.145, ground - h * 0.60],
                         radius=int(h * 0.035), fill=wood)
    for sx in (-0.115, 0.115):
        dr.line([back_x + h * sx, ground - h * 0.72,
                 back_x + h * sx, seat_y],
                fill=wood, width=max(3, int(h * 0.026)))
    for fy in (0.52, 0.42):
        dr.line([back_x - h * 0.10, ground - h * fy,
                 back_x + h * 0.10, ground - h * fy],
                fill=dark, width=max(3, int(h * 0.018)))
    seat_x0 = min(cx - h * 0.20, cx + facing * h * 0.26)
    seat_x1 = max(cx - h * 0.20, cx + facing * h * 0.26)
    dr.rounded_rectangle([seat_x0, seat_y - h * 0.018,
                          seat_x1, seat_y + h * 0.022],
                         radius=max(1, int(h * 0.008)),
                         fill=_shift(wood, 14))
    for lx, splay in ((cx - h * 0.16, -h * 0.03),
                      (cx + facing * h * 0.21, facing * h * 0.03)):
        dr.line([lx, seat_y, lx + splay, ground], fill=dark,
                width=max(3, int(h * 0.022)))


def _book_table(img, cx, ground, height, facing, t, table=True,
                cup=True):
    """Table + tasse qui fume + livre ouvert, page tournée ~2,6 s,
    scintillement après la page (conséquence de la lecture)."""
    dr = ImageDraw.Draw(img, "RGBA")
    h = height
    if table:
        tx, ty = cx + facing * h * 0.15, ground - h * 0.305
        dr.line([tx, ty, tx, ground - h * 0.015], fill=(72, 52, 38),
                width=max(4, int(h * 0.030)))
        dr.ellipse([tx - h * 0.13, ground - h * 0.035, tx + h * 0.13,
                    ground + h * 0.005], fill=(60, 44, 32))
        dr.ellipse([tx - h * 0.335, ty - h * 0.045, tx + h * 0.335,
                    ty + h * 0.045], fill=(146, 108, 72))
        dr.ellipse([tx - h * 0.335, ty - h * 0.045, tx + h * 0.335,
                    ty + h * 0.045], outline=(104, 74, 48),
                   width=max(2, int(h * 0.010)))
        if cup:
            ux, uy = cx - facing * h * 0.045, ty - h * 0.028
            dr.ellipse([ux - h * 0.055, uy - h * 0.012, ux + h * 0.055,
                        uy + h * 0.014], fill=(226, 220, 208))
            dr.polygon([(ux - h * 0.038, uy - h * 0.052),
                        (ux + h * 0.038, uy - h * 0.052),
                        (ux + h * 0.030, uy), (ux - h * 0.030, uy)],
                       fill=(240, 236, 228))
            dr.ellipse([ux - h * 0.038, uy - h * 0.062, ux + h * 0.038,
                        uy - h * 0.042], fill=(92, 58, 40))
            hx0 = min(ux + facing * h * 0.030, ux + facing * h * 0.068)
            hx1 = max(ux + facing * h * 0.030, ux + facing * h * 0.068)
            dr.arc([hx0, uy - h * 0.048, hx1, uy - h * 0.008],
                   270 if facing > 0 else 90, 90 if facing > 0 else 270,
                   fill=(240, 236, 228), width=max(2, int(h * 0.009)))
            _steam(dr, ux, uy - h * 0.07, h * 0.020, t, 110)
    # livre ouvert tenu au-dessus de la table / sur les genoux
    bx, by = cx + facing * h * 0.225, ground - h * 0.405
    bw, bh = h * 0.148, h * 0.108
    dr.polygon([(bx - bw, by - bh * 0.72), (bx, by - bh),
                (bx + bw, by - bh * 0.72), (bx + bw, by + bh * 0.80),
                (bx, by + bh * 0.55), (bx - bw, by + bh * 0.80)],
               fill=(122, 70, 62))  # couverture feutrée
    for sgn in (-1, 1):
        dr.polygon([(bx + sgn * bw * 0.92, by - bh * 0.66),
                    (bx, by - bh * 0.92),
                    (bx, by + bh * 0.48),
                    (bx + sgn * bw * 0.92, by + bh * 0.72)],
                   fill=(244, 238, 222))
        for i in range(4):  # lignes grises illisibles, pas du texte
            ly = by - bh * 0.48 + i * bh * 0.30
            dr.line([bx + sgn * bw * 0.16, ly + bh * 0.10,
                     bx + sgn * bw * 0.80, ly],
                    fill=(168, 162, 150), width=max(1, int(h * 0.005)))
    page = (t % 2.6) / 2.6
    if page > 0.80:  # page qui se tourne
        k = (page - 0.80) / 0.20
        fx = bx + facing * bw * 0.92 * math.cos(k * math.pi)
        lift = math.sin(k * math.pi) * bh * 0.45
        dr.polygon([(bx, by - bh * 0.92), (fx, by - bh * 0.66 - lift),
                    (fx, by + bh * 0.72 - lift), (bx, by + bh * 0.48)],
                   fill=(250, 246, 234))
    if page < 0.30:  # scintillement: l'histoire prend vie
        rng = random.Random(280701)
        for i in range(9):
            sx = bx + rng.uniform(-bw, bw) + facing * page * h * 0.10
            sy = by - bh - page * h * 0.16 - rng.uniform(0, h * 0.05)
            a = int(170 * (1 - page / 0.30))
            r = 3.5 + (i % 3)
            dr.line([sx - r, sy, sx + r, sy], fill=(255, 226, 150, a),
                    width=2)
            dr.line([sx, sy - r, sx, sy + r], fill=(255, 226, 150, a),
                    width=2)


def _crowd(img, spec, t, cam_x):
    """Gens visibles si lieu peuplé (règle logique de scène v7):
    clients assis au café, flâneurs au souk qui défilent en
    parallaxe, passants en ville, baigneur à la plage."""
    loc = spec["location"]
    if loc not in POPULATED and loc != "cuisine":
        return
    if spec.get("title") and loc != "plage":
        return  # jamais de foule sous le titre (plage: gens requis)
    rng = random.Random(spec["spec_hash"][:6] + "crowd")
    chars = [_crowd_char(rng, i % 2 == 0) for i in range(4)]
    if loc == "souk":
        span = W + 640
        for i, (base, act, hgt, facing) in enumerate((
                (0.08, "flane", 352, 1), (0.38, "salut", 330, -1),
                (0.72, "flane", 364, 1))):
            x = ((base * span - cam_x * 0.55) % span) - 320
            if x < -190 or x > W + 190:
                continue
            ground = H * 0.852
            _character(img, chars[i], x, ground, hgt, facing, act, t,
                       i * 0.37)
            if i == 0:  # panier de courses au bras
                dr = ImageDraw.Draw(img, "RGBA")
                px, py = x + facing * hgt * 0.25, ground - hgt * 0.42
                dr.polygon([(px - 34, py), (px + 34, py), (px + 25, py + 44),
                            (px - 25, py + 44)], fill=(150, 112, 70))
                _fruit_pile(dr, px, py - 4, 13,
                            [(206, 128, 54), (140, 164, 84)], rng)
    elif loc == "cafe":
        for i, (fx, ground, hgt, facing) in enumerate((
                (0.175, H * 0.938, 438, 1), (0.858, H * 0.928, 418, -1))):
            x = W * fx
            _chair(img, x, ground, hgt, facing)
            _character(img, chars[i], x, ground, hgt, facing, "lecture",
                       t, i * 0.61)
            _book_table(img, x, ground, hgt, facing, t + i * 1.3)
        x, ground, hgt = W * 0.688, H * 0.888, 388  # serveur + plateau
        _character(img, chars[2], x, ground, hgt, -1, "arrivee", t,
                   0.83, speed=0.45)
        dr = ImageDraw.Draw(img, "RGBA")
        px, py = x - hgt * 0.37, ground - hgt * 0.85
        dr.ellipse([px - 52, py - 8, px + 52, py + 8], fill=(150, 154, 162))
        dr.polygon([(px - 14, py - 30), (px + 14, py - 30), (px + 11, py - 6),
                    (px - 11, py - 6)], fill=(240, 236, 228))
        _steam(dr, px, py - 34, 8, t, 90)
    elif loc == "cuisine":
        _character(img, chars[0], W * 0.822, H * 0.902, 408, -1,
                   "flane", t, 0.41)
    elif loc == "ville":
        span = W + 520
        x = ((W * 0.18 + t * 168) % span) - 260
        _character(img, chars[0], x, H * 0.908, 366, 1, "marche", t, 0.29)
        x = W - (((W * 0.62 + t * 142) % span) - 260)
        _character(img, chars[1], x, H * 0.868, 332, -1, "marche", t, 0.71)
    elif loc == "plage":
        _character(img, chars[0], W * 0.19, H * 0.928, 332, 1,
                   "salut", t, 0.53)


def _course_state(u, duration):
    """Profil de course v7: départ, pleine vitesse, décélération
    vers le but. Retourne (vitesse 0..1, temps déformé, x_frac).
    Le temps déformé pilote la foulée ET le défilement du sol:
    même intégrale, donc pas de glissement des pieds."""
    def speed(uu):
        if uu < 0.10:
            return _ease(uu / 0.10)
        if uu < 0.70:
            return 1.0
        if uu < 0.92:
            return 1.0 - 0.88 * _ease((uu - 0.70) / 0.22)
        return 0.12
    steps = 60
    tw = sum(speed(u * (i + 0.5) / steps) for i in range(steps)) \
        / steps * u * duration
    x_frac = 0.40 + 0.18 * _ease(max(0.0, min(1.0, (u - 0.70) / 0.23)))
    return speed(u), tw, x_frac


# ---------------------------------------------------------------- sous-marin
_UW_GRAD_CACHE = {}


def _uw_gradient(spec):
    """Eau turquoise dégradée: surface claire -> profondeur."""
    key = (spec["moment"], spec["palette_shift"])
    if key not in _UW_GRAD_CACHE:
        tops = {"jour": ((132, 228, 218), (34, 166, 192), (10, 96, 148)),
                "coucher": ((156, 216, 192), (36, 152, 172), (12, 84, 134)),
                "nuit": ((44, 128, 154), (18, 88, 128), (6, 50, 90))}
        top, mid, bot = [_shift(c, spec["palette_shift"])
                         for c in tops.get(spec["moment"], tops["jour"])]
        ys = np.linspace(0, 1, H)
        grad = np.zeros((H, 1, 3), dtype=np.float64)
        for i in range(3):
            grad[:, 0, i] = np.where(
                ys < 0.55,
                top[i] + (mid[i] - top[i]) * (ys / 0.55),
                mid[i] + (bot[i] - mid[i]) * ((ys - 0.55) / 0.45))
        _UW_GRAD_CACHE[key] = Image.fromarray(
            np.repeat(np.clip(grad, 0, 255).astype(np.uint8), W, axis=1))
    return _UW_GRAD_CACHE[key].copy()


def _uw_fish(dr, x, y, s, facing, col, t, phase):
    """Poisson tropical: corps, queue qui bat, rayure, œil."""
    wag = math.sin(t * 9 + phase) * s * 0.14
    tail_x = x - facing * s * 0.52
    dr.polygon([(tail_x, y), (tail_x - facing * s * 0.34, y - s * 0.30 + wag),
                (tail_x - facing * s * 0.26, y + wag * 0.4),
                (tail_x - facing * s * 0.34, y + s * 0.30 + wag)],
               fill=_shift(col, -28))
    dr.ellipse([x - s / 2, y - s * 0.24, x + s / 2, y + s * 0.24], fill=col)
    dr.polygon([(x - s * 0.10, y - s * 0.22), (x + s * 0.10, y - s * 0.30),
                (x + s * 0.02, y - s * 0.10)], fill=_shift(col, -18))
    for fx in (-0.18, 0.12):  # rayures verticales légèrement courbes
        pts = [(x + facing * s * fx + math.sin(a) * s * 0.05,
                y + math.cos(a) * s * 0.21)
               for a in (2.6, 2.0, 1.57, 1.14, 0.54)]
        dr.line(pts, fill=(250, 248, 240, 200), width=max(2, int(s * 0.09)))
    ex, ey = x + facing * s * 0.34, y - s * 0.06
    r = max(2.0, s * 0.055)
    dr.ellipse([ex - r, ey - r, ex + r, ey + r], fill=(18, 26, 34))
    dr.ellipse([ex - r * 0.4, ey - r * 0.7, ex + r * 0.3, ey],
               fill=(255, 255, 255))


def _uw_branch(dr, x, y, length, angle, width, col, rng, depth):
    """Corail branchu récursif, pointes claires."""
    x2 = x + math.sin(angle) * length
    y2 = y - math.cos(angle) * length
    dr.line([x, y, x2, y2], fill=col, width=max(2, int(width)))
    if depth <= 0:
        r = max(3.0, width * 0.9)
        dr.ellipse([x2 - r, y2 - r, x2 + r, y2 + r],
                   fill=_shift(col, 52))
        return
    for sign in (-1, 1):
        _uw_branch(dr, x2, y2, length * rng.uniform(0.66, 0.80),
                   angle + sign * rng.uniform(0.30, 0.58),
                   width * 0.68, col, rng, depth - 1)


def _uw_flipper(dr, root, length, width, angle, col):
    """Nageoire en goutte orientée (angle depuis l'horizontale)."""
    dx, dy = math.cos(angle), math.sin(angle)
    px, py = -dy, dx
    pts = []
    for u, wdt in ((0.0, 0.45), (0.35, 1.0), (0.75, 0.72), (1.0, 0.05)):
        pts.append((root[0] + dx * length * u + px * width * wdt,
                    root[1] + dy * length * u + py * width * wdt))
    for u, wdt in ((0.75, -0.72), (0.35, -1.0), (0.0, -0.45)):
        pts.append((root[0] + dx * length * u + px * width * wdt,
                    root[1] + dy * length * u + py * width * wdt))
    dr.polygon(pts, fill=col)


def _uw_turtle(dr, cx, cy, s, t):
    """Tortue marine de profil, nageoires qui battent, facing droite."""
    flap = math.sin(t * 2.7)
    skin, skin_dark = (92, 148, 104), (64, 112, 82)
    shell, shell_dark = (74, 128, 88), (46, 92, 66)
    # nageoires lointaines (derrière la carapace)
    _uw_flipper(dr, (cx + s * 0.30, cy + s * 0.10), s * 0.42, s * 0.10,
                math.radians(58 - flap * 26), skin_dark)
    _uw_flipper(dr, (cx - s * 0.34, cy + s * 0.10), s * 0.30, s * 0.085,
                math.radians(128 + flap * 20), skin_dark)
    # cou + tête
    hx, hy, hr = cx + s * 0.60, cy - s * 0.06 + math.sin(t * 2.7 + 0.6) * s * 0.02, s * 0.115
    dr.polygon([(cx + s * 0.38, cy - s * 0.10), (hx - hr * 0.4, hy - hr * 0.75),
                (hx - hr * 0.2, hy + hr * 0.85), (cx + s * 0.40, cy + s * 0.14)],
               fill=skin)
    dr.ellipse([hx - hr, hy - hr * 0.88, hx + hr, hy + hr * 0.88], fill=skin)
    for sx, sy, sr in ((0.1, -0.45, 0.20), (-0.35, -0.2, 0.16), (0.35, 0.25, 0.14)):
        dr.ellipse([hx + hr * sx - hr * sr, hy + hr * sy - hr * sr,
                    hx + hr * sx + hr * sr, hy + hr * sy + hr * sr],
                   fill=skin_dark)
    ex, ey = hx + hr * 0.42, hy - hr * 0.22
    dr.ellipse([ex - hr * 0.16, ey - hr * 0.16, ex + hr * 0.16,
                ey + hr * 0.16], fill=(16, 24, 28))
    dr.ellipse([ex - hr * 0.05, ey - hr * 0.11, ex + hr * 0.07,
                ey + hr * 0.01], fill=(255, 255, 255))
    dr.arc([hx + hr * 0.25, hy + hr * 0.05, hx + hr * 0.95, hy + hr * 0.62],
           start=15, end=95, fill=skin_dark, width=3)
    # carapace bombée + écailles
    dr.ellipse([cx - s / 2, cy - s * 0.30, cx + s / 2, cy + s * 0.30],
               fill=shell)
    dr.ellipse([cx - s * 0.46, cy - s * 0.27, cx + s * 0.46, cy + s * 0.24],
               outline=_shift(shell, 42), width=5)
    dr.ellipse([cx - s * 0.34, cy - s * 0.26, cx + s * 0.10, cy - s * 0.10],
               fill=(190, 224, 178, 70))
    for fx in (-0.30, -0.10, 0.10, 0.30):
        wdt = s * 0.085
        hgt = s * 0.20 * (1 - abs(fx) * 0.9)
        dr.polygon([(cx + s * fx - wdt, cy - hgt * 0.55),
                    (cx + s * fx - wdt * 0.55, cy - hgt),
                    (cx + s * fx + wdt * 0.55, cy - hgt),
                    (cx + s * fx + wdt, cy - hgt * 0.55),
                    (cx + s * fx + wdt * 0.8, cy + hgt * 0.55),
                    (cx + s * fx - wdt * 0.8, cy + hgt * 0.55)],
                   fill=_shift(shell, 14), outline=shell_dark, width=3)
    dr.arc([cx - s * 0.44, cy - s * 0.10, cx + s * 0.44, cy + s * 0.34],
           start=8, end=172, fill=(214, 222, 168), width=int(s * 0.045))
    # nageoires proches (devant), battement ample
    _uw_flipper(dr, (cx + s * 0.26, cy + s * 0.16), s * 0.50, s * 0.115,
                math.radians(72 - flap * 34), skin)
    _uw_flipper(dr, (cx - s * 0.36, cy + s * 0.14), s * 0.34, s * 0.09,
                math.radians(142 + flap * 24), skin)
    dr.polygon([(cx - s * 0.48, cy), (cx - s * 0.60, cy + s * 0.05),
                (cx - s * 0.47, cy + s * 0.10)], fill=skin_dark)


def _underwater_frame(spec, t, duration):
    """Récif pictural CPU: aucun humain, aucun texte/logo, frame 1 claire."""
    img = _uw_gradient(spec)
    rng = random.Random(spec["spec_hash"][:8] + "recif")
    u = min(1.0, t / max(0.1, duration))
    # rayons de soleil obliques, intensité qui respire
    rays = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    rd = ImageDraw.Draw(rays, "RGBA")
    for i in range(7):
        x_top = W * (0.06 + i * 0.15) + math.sin(t * 0.35 + i * 1.4) * 26
        wdt = 46 + (i % 3) * 30
        alpha = int(30 + 20 * (0.5 + 0.5 * math.sin(t * 0.8 + i * 1.9)))
        rd.polygon([(x_top, -10), (x_top + wdt, -10),
                    (x_top + wdt + 300, H * 0.92), (x_top + 300, H * 0.92)],
                   fill=(255, 246, 196, alpha))
    img = Image.alpha_composite(img.convert("RGBA"),
                                rays.filter(ImageFilter.GaussianBlur(18))
                                ).convert("RGB")
    dr = ImageDraw.Draw(img, "RGBA")
    # surface ondulée lumineuse
    pts = [(x, 14 + math.sin(x / 85 + t * 2.0) * 7)
           for x in range(-20, W + 40, 32)]
    dr.line(pts, fill=(240, 255, 250, 190), width=7)
    dr.line([(x, y + 16) for x, y in pts], fill=(220, 250, 246, 90), width=4)
    # récifs lointains en parallaxe lente
    for layer, (base, col, spd) in enumerate((
            (0.80, (24, 112, 128), 9), (0.88, (18, 92, 112), 16))):
        r2 = random.Random(spec["spec_hash"][:6] + f"reef{layer}")
        phase = r2.uniform(0, 6.28)
        pts = [(x, H * (base - 0.055
                        - 0.038 * (0.5 + 0.5 * math.sin(
                            (x + t * spd) / 190 + phase))
                        - 0.020 * (0.5 + 0.5 * math.sin(
                            (x + t * spd) / 73 + phase * 2))))
               for x in range(-40, W + 60, 40)]
        dr.polygon(pts + [(W + 40, H), (-40, H)], fill=col)
    # fond sableux teinté turquoise + caustiques (pas une plage sèche)
    floor_y = H * 0.895
    pts = [(x, floor_y + math.sin(x / 210 + t * 0.5) * 8)
           for x in range(-20, W + 40, 40)]
    dr.polygon(pts + [(W + 20, H), (-20, H)], fill=(188, 204, 158))
    for i in range(26):
        x = (rng.uniform(0, W) + t * 22) % W
        y = rng.uniform(H * 0.91, H * 0.985)
        wdt = rng.uniform(34, 92)
        dr.arc([x - wdt, y - 9, x + wdt, y + 9], start=195, end=345,
               fill=(255, 252, 214, 120), width=3)
    # rochers du récif
    for i in range(9):
        x = (i * 173 + rng.uniform(-30, 30) - t * 13) % (W + 240) - 120
        wdt, hgt = rng.uniform(90, 190), rng.uniform(34, 72)
        dr.ellipse([x - wdt / 2, H * 0.93 - hgt, x + wdt / 2, H * 0.95],
                   fill=(52, 104, 104))
        dr.ellipse([x - wdt * 0.32, H * 0.93 - hgt * 0.92,
                    x + wdt * 0.18, H * 0.93 - hgt * 0.35],
                   fill=(76, 132, 124))
    # algues ondulantes
    for i in range(14):
        x = (i * 101 + rng.uniform(-18, 18) - t * 11) % (W + 120) - 60
        hgt = rng.uniform(90, 190)
        pts = [(x + math.sin(t * 1.6 + i + k * 0.9) * 13 * k / 5,
                H * 0.94 - hgt * k / 5) for k in range(6)]
        dr.line(pts, fill=(34, 140, 92, 215), width=8)
        dr.line(pts, fill=(72, 178, 112, 200), width=3)
    # coraux colorés: branchus, éventails, tubes, anémones
    coral_cols = [(240, 116, 84), (238, 92, 132), (248, 172, 66),
                  (168, 110, 214), (244, 130, 96), (232, 84, 104)]
    for i in range(10):
        x = (i * 139 + rng.uniform(-24, 24) - t * 14) % (W + 200) - 100
        base = H * rng.uniform(0.925, 0.965)
        col = coral_cols[i % len(coral_cols)]
        kind = i % 4
        if kind == 0:
            _uw_branch(dr, x, base, rng.uniform(44, 66),
                       math.sin(t * 1.3 + i) * 0.05, 13, col,
                       random.Random(spec["spec_hash"][:6] + f"coral{i}"), 4)
        elif kind == 1:  # éventail
            r = rng.uniform(52, 84)
            sway = math.sin(t * 1.4 + i) * 6
            dr.pieslice([x - r + sway, base - r * 1.5, x + r + sway,
                         base + r * 0.5], start=180, end=360,
                        fill=col + (150,))
            for a in range(200, 341, 20):
                dr.line([x + sway, base,
                         x + sway + math.cos(math.radians(a)) * r,
                         base + math.sin(math.radians(a)) * r],
                        fill=_shift(col, -36) + (190,), width=3)
        elif kind == 2:  # éponges tubes
            for dx, hgt in ((-26, 62), (0, 88), (26, 54)):
                dr.rounded_rectangle(
                    [x + dx - 13, base - hgt, x + dx + 13, base],
                    radius=12, fill=col)
                dr.ellipse([x + dx - 10, base - hgt - 6, x + dx + 10,
                            base - hgt + 8], fill=_shift(col, -44))
        else:  # anémone: tentacules à pointes claires
            for k in range(13):
                ang = math.pi + k * math.pi / 12
                tip = (x + math.cos(ang) * 46
                       + math.sin(t * 2.2 + k) * 5,
                       base + math.sin(ang) * 46)
                dr.line([x, base, tip[0], tip[1]], fill=col, width=7)
                dr.ellipse([tip[0] - 6, tip[1] - 6, tip[0] + 6, tip[1] + 6],
                           fill=_shift(col, 58))
    # bancs de poissons (lointain petit, puis deux bancs lisibles)
    schools = ((0.16, 0.30, 30, 1, 58, (248, 196, 64), 13),
               (0.72, 0.24, 44, -1, 74, (72, 156, 238), 11),
               (0.55, 0.73, 38, 1, 66, (244, 128, 66), 9))
    for si, (fx, fy, size, facing, spd, col, count) in enumerate(schools):
        span = W + 560
        if facing > 0:
            base_x = ((fx * span + t * spd) % span) - 280
        else:
            base_x = W - (((fx * span + t * spd) % span) - 280)
        r3 = random.Random(spec["spec_hash"][:6] + f"school{si}")
        for k in range(count):
            ox = (k % 5 - 2) * size * 1.35 + r3.uniform(-14, 14)
            oy = (k // 5 - 1) * size * 0.95 + r3.uniform(-10, 10)
            x = base_x + facing * ox
            y = H * fy + oy + math.sin(t * 2.4 + k * 0.9 + si) * 8
            if -90 < x < W + 90:
                _uw_fish(dr, x, y, size * r3.uniform(0.85, 1.12), facing,
                         col, t, k * 0.8 + si * 2.0)
    # tortue héros: traverse lentement, bien visible dès la frame 1
    tx = W * (0.36 + 0.26 * u * u * (3 - 2 * u))
    ty = H * 0.44 + math.sin(t * 1.35) * 16
    _uw_turtle(dr, tx, ty, 350, t)
    # bulles qui montent + particules en suspension
    r4 = random.Random(spec["spec_hash"][:6] + "bubbles")
    for i in range(34):
        x0, rise, r = r4.uniform(0, W), r4.uniform(46, 96), r4.uniform(3, 10)
        y = H * 0.94 - ((r4.uniform(0, H * 0.85) + t * rise) % (H * 0.85))
        x = x0 + math.sin(t * 2.0 + i * 1.7) * 9
        dr.ellipse([x - r, y - r, x + r, y + r],
                   outline=(238, 255, 252, 185), width=2)
        dr.ellipse([x - r * 0.45, y - r * 0.55, x - r * 0.05, y - r * 0.15],
                   fill=(255, 255, 255, 210))
    for i in range(46):
        x = (r4.uniform(0, W) + t * r4.uniform(6, 20)) % W
        y = r4.uniform(H * 0.08, H * 0.88) + math.sin(t * 1.8 + i) * 7
        dr.ellipse([x, y, x + 3.5, y + 3.5], fill=(240, 255, 250, 105))
    # coraux de premier plan flous aux coins (profondeur, sans masquer)
    fg = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    fd = ImageDraw.Draw(fg, "RGBA")
    for x, sign in ((6, -1), (W - 6, 1)):  # penche vers l'extérieur
        _uw_branch(fd, x, H + 6, 62, sign * 0.38, 17, (14, 74, 92, 205),
                   random.Random(spec["spec_hash"][:6] + f"fg{x}"), 3)
    img = Image.alpha_composite(
        img.convert("RGBA"), fg.filter(ImageFilter.GaussianBlur(4))
    ).convert("RGB")
    grng = np.random.default_rng(290700 + int(t * FPS))
    noise = grng.normal(0, 2.0, (H // 2, W // 2)).astype(np.int16)
    arr = np.asarray(img).astype(np.int16)
    arr[::2, ::2] += noise[:, :, None]
    arr[1::2, 1::2] += noise[:, :, None]
    img = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))
    img = ImageEnhance.Color(img).enhance(1.04)
    img = ImageEnhance.Contrast(img).enhance(1.04)
    img = ImageEnhance.Sharpness(img).enhance(1.15)
    return img



# ------------------------------------------------- portrait natif conduite
# Retour Nabil 29 déc. 2026 (😢 sur la vidéo verticale) : le 9:16
# n'était qu'une bande 16:9 centrée dans un fond flou, voiture plate,
# personnage géant derrière. Composition désormais NATIVE portrait
# plein cadre, suréchantillonnée 2x puis réduite (anti-crénelage) :
# ciel/soleil, mer scintillante, plage peuplée à bonne échelle,
# palmiers en parallaxe, route côtière, cabriolet détaillé avec
# pilote visible (deux mains au volant, ceinture, regard route).
PW, PH = 1440, 2560


def _vgrad(img, y0, y1, stops):
    """Dégradé vertical multi-stops [(pos0..1, rgb), ...]."""
    h = y1 - y0
    arr = np.zeros((h, img.width, 3), dtype=np.uint8)
    for i in range(h):
        u = i / max(1, h - 1)
        for (p0, c0), (p1, c1) in zip(stops, stops[1:]):
            if p0 <= u <= p1:
                arr[i, :] = _lerp(c0, c1, (u - p0) / max(1e-6, p1 - p0))
                break
        else:
            arr[i, :] = stops[-1][1]
    img.paste(Image.fromarray(arr), (0, y0))


def _soft(img, box, fill, blur=30):
    """Halo doux : seul le masque alpha est flouté (flouter un RGBA
    transparent fait baver le noir et éteint toute la scène), et
    seulement sur la zone concernée (vitesse)."""
    pad = blur * 3
    x0 = max(0, int(box[0] - pad)); y0 = max(0, int(box[1] - pad))
    x1 = min(img.width, int(box[2] + pad)); y1 = min(img.height, int(box[3] + pad))
    if x1 <= x0 or y1 <= y0:
        return
    mask = Image.new("L", (x1 - x0, y1 - y0), 0)
    ImageDraw.Draw(mask).ellipse(
        [box[0] - x0, box[1] - y0, box[2] - x0, box[3] - y0],
        fill=fill[3] if len(fill) > 3 else 255)
    mask = mask.filter(ImageFilter.GaussianBlur(blur))
    layer = Image.new("RGB", (x1 - x0, y1 - y0), fill[:3])
    if img.mode == "RGBA":
        base = img.crop((x0, y0, x1, y1))
        base.paste(layer, (0, 0), mask)
        img.paste(base, (x0, y0))
    else:
        img.paste(layer, (x0, y0), mask)


def _beach_person(dr, x, y, s, col, skin, phase, t):
    """Petite silhouette de plage, échelle logique (pas de géant)."""
    bob = math.sin(t * 2.2 + phase) * 3 * s
    dr.ellipse([x - 30 * s, y - 6 * s, x + 34 * s, y + 7 * s],
               fill=(160, 118, 78, 110))
    dr.ellipse([x - 13 * s, y - 118 * s + bob, x + 13 * s,
                y - 92 * s + bob], fill=skin)
    dr.polygon([(x - 17 * s, y - 44 * s), (x - 13 * s, y - 94 * s + bob),
                (x + 13 * s, y - 94 * s + bob), (x + 17 * s, y - 44 * s)],
               fill=col)
    sw = math.sin(t * 2.2 + phase) * 12 * s
    dr.line([(x, y - 48 * s), (x - 14 * s + sw, y)], fill=skin,
            width=max(3, int(9 * s)))
    dr.line([(x, y - 48 * s), (x + 14 * s - sw, y)], fill=skin,
            width=max(3, int(9 * s)))
    dr.line([(x, y - 84 * s + bob), (x - 26 * s, y - 52 * s)],
            fill=skin, width=max(3, int(8 * s)))
    dr.line([(x, y - 84 * s + bob), (x + 26 * s, y - 58 * s)],
            fill=skin, width=max(3, int(8 * s)))


def _palm_portrait(dr, x, base, s, t, flip=1):
    sway = math.sin(t * 0.9 + x * 0.01) * 14 * s
    top = (x + flip * 90 * s + sway, base - 560 * s)
    pts = [(x, base), (x + flip * 26 * s, base - 210 * s),
           (x + flip * 58 * s + sway * 0.5, base - 400 * s), top]
    dr.line(_smooth(pts, closed=False, samples=14),
            fill=(74, 54, 40), width=max(6, int(30 * s)))
    for k in range(9):
        ang = math.radians(-168 + k * 21 + math.sin(t + k) * 3)
        ln = (300 - abs(k - 4) * 26) * s
        ex = top[0] + math.cos(ang) * ln
        ey = top[1] + math.sin(ang) * ln * 0.55 + 96 * s
        mid = (top[0] + math.cos(ang) * ln * 0.55,
               top[1] + math.sin(ang) * ln * 0.42 - 54 * s)
        col = (30, 74, 58) if k % 2 else (42, 96, 66)
        dr.line(_smooth([top, mid, (ex, ey)], closed=False, samples=12),
                fill=col, width=max(4, int(13 * s)))
        for j in range(1, 6):  # folioles tombantes, un seul côté
            u = j / 6
            px = top[0] + (ex - top[0]) * u
            py = top[1] + (ey - top[1]) * u - math.sin(u * math.pi) * 44 * s
            dr.line([(px, py), (px - 12 * s, py + 46 * s)], fill=col,
                    width=max(2, int(5 * s)))
    for dx in (-26, 0, 26):
        dr.ellipse([top[0] + dx * s - 17 * s, top[1] + 6 * s,
                    top[0] + dx * s + 17 * s, top[1] + 40 * s],
                   fill=(96, 70, 44))


def _portrait_drive_frame(spec, t, duration):
    img = Image.new("RGB", (PW, PH), (40, 34, 84))
    rng = random.Random(spec["spec_hash"][:8] + "portrait")
    # --- ciel coucher de soleil
    _vgrad(img, 0, 1120, [(0.0, (34, 30, 82)), (0.38, (104, 52, 104)),
                          (0.68, (214, 92, 92)), (0.9, (248, 150, 88)),
                          (1.0, (255, 190, 110))])
    sun = (1015, 1005)
    for r, a in ((430, 46), (300, 66), (205, 92)):
        _soft(img, [sun[0] - r, sun[1] - r, sun[0] + r, sun[1] + r],
              (255, 176, 96, a), blur=70)
    dr = ImageDraw.Draw(img, "RGBA")
    dr.ellipse([sun[0] - 132, sun[1] - 132, sun[0] + 132, sun[1] + 132],
               fill=(255, 214, 138))
    dr.ellipse([sun[0] - 132, sun[1] - 132, sun[0] + 132, sun[1] + 132],
               outline=(255, 238, 190), width=5)
    # nuages longs et doux, dérive lente
    for i in range(9):
        cx = (rng.uniform(0, PW + 600) - t * (14 + i * 3)) % (PW + 700) - 350
        cy = 120 + i * 104 + rng.uniform(-26, 26)
        wdt = rng.uniform(330, 620)
        col = (255, 196, 168, 74) if cy > 560 else (196, 160, 208, 62)
        _soft(img, [cx - wdt / 2, cy - 34, cx + wdt / 2, cy + 34], col,
              blur=42)
    dr = ImageDraw.Draw(img, "RGBA")
    for i in range(7):  # oiseaux lointains
        bx = (180 + i * 173 + t * 34) % (PW + 160) - 80
        by = 300 + (i % 3) * 88 + math.sin(t * 2 + i) * 9
        flap = math.sin(t * 7 + i * 1.7) * 13
        dr.line([(bx - 34, by + flap), (bx, by), (bx + 34, by + flap)],
                fill=(44, 34, 58, 210), width=6)
    rng_st = random.Random(spec["spec_hash"][:6] + "stars")
    for i in range(70):
        x, y = rng_st.uniform(0, PW), rng_st.uniform(20, 430)
        a = int(120 * (1 - y / 460) * (0.6 + 0.4 * math.sin(t * 3 + i)))
        dr.ellipse([x, y, x + 5, y + 5], fill=(255, 244, 220, max(0, a)))
    for i, yy in enumerate((952, 992, 1032)):  # brume devant le soleil
        _soft(img, [sun[0] - 300, yy - 20, sun[0] + 300, yy + 20],
              (248, 150, 110, 86), blur=26)
    dr = ImageDraw.Draw(img, "RGBA")
    # cap lointain à gauche : collines douces en couches, brume
    dr.polygon(_smooth([(0, 1120), (0, 1036), (150, 982), (330, 1002),
                        (500, 1082), (590, 1120)], samples=14),
               fill=(96, 70, 104))
    dr.polygon(_smooth([(0, 1120), (0, 1072), (190, 1030), (380, 1062),
                        (520, 1120)], samples=14), fill=(70, 50, 86))
    # --- mer
    _vgrad(img, 1120, 1530, [(0.0, (248, 164, 104)), (0.16, (196, 110, 118)),
                             (0.45, (74, 110, 146)), (1.0, (38, 116, 140))])
    dr = ImageDraw.Draw(img, "RGBA")
    # chemin de lumière du soleil sur l'eau
    for i in range(90):
        u = rng.random()
        y = 1136 + u * 380
        spread = 60 + u * 300
        x = sun[0] + rng.uniform(-spread, spread) \
            + math.sin(t * 3 + i * 2.1) * 22
        ln = rng.uniform(26, 110) * (0.5 + u)
        a = int(150 * (1 - u * 0.55) * (0.65 + 0.35 *
                math.sin(t * 4 + i * 3.7)))
        dr.line([(x - ln / 2, y), (x + ln / 2, y)],
                fill=(255, 206, 132, max(24, a)), width=6)
    for i in range(130):  # scintillements généraux
        x = (rng.uniform(0, PW) - t * rng.uniform(20, 70)) % PW
        y = rng.uniform(1140, 1500)
        ln = rng.uniform(18, 74)
        dr.line([(x, y), (x + ln, y)], fill=(220, 240, 246, 92), width=4)
    # --- plage peuplée, bonne échelle
    _vgrad(img, 1506, 1740, [(0.0, (246, 214, 160)), (1.0, (222, 178, 124))])
    dr = ImageDraw.Draw(img, "RGBA")
    foam = [(x, 1518 + math.sin(x * 0.012 + t * 2.4) * 10)
            for x in range(0, PW + 40, 40)]
    dr.line(foam, fill=(255, 250, 238, 225), width=13)
    dr.line([(x, y + 30) for x, y in foam], fill=(255, 244, 224, 110),
            width=9)
    cols = [(214, 84, 84), (64, 140, 160), (240, 190, 92), (120, 96, 168),
            (84, 164, 110), (236, 128, 84)]
    for i in range(7):  # parasols + gens, parallaxe lente
        x = (i * 430 + 160 - t * 92) % (PW + 520) - 260
        y = 1646 + (i % 3) * 30
        col = cols[i % len(cols)]
        dr.line([(x, y - 148), (x + 10, y)], fill=(96, 72, 52), width=8)
        for k in range(6):
            a0 = math.pi + k * math.pi / 6
            a1 = math.pi + (k + 1) * math.pi / 6
            dr.polygon([(x, y - 148),
                        (x + math.cos(a0) * 132, y - 148 + math.sin(a0) * 62),
                        (x + math.cos(a1) * 132, y - 148 + math.sin(a1) * 62)],
                       fill=col if k % 2 else (248, 240, 224))
        _beach_person(dr, x + 118, y + 26, 0.92, cols[(i + 2) % 6],
                      SKIN[i % len(SKIN)], i * 1.3, t)
        _beach_person(dr, x - 96, y + 40, 0.8, cols[(i + 4) % 6],
                      SKIN[(i + 2) % len(SKIN)], i * 2.1, t)
    for i in range(4):  # palmiers du bord de plage
        x = (i * 620 + 300 - t * 190) % (PW + 760) - 380
        _palm_portrait(dr, x, 1765, 0.78, t, flip=1 if i % 2 else -1)
    # --- route côtière au premier plan (jamais sur le sable)
    _vgrad(img, 1736, PH, [(0.0, (86, 84, 92)), (0.25, (58, 58, 68)),
                           (1.0, (34, 34, 44))])
    dr = ImageDraw.Draw(img, "RGBA")
    dr.rectangle([0, 1736, PW, 1762], fill=(238, 230, 212))  # bordure
    for i in range(9):  # potelets défilants
        x = (i * 300 - t * 560) % (PW + 360) - 180
        dr.rounded_rectangle([x, 1688, x + 22, 1776], radius=8,
                             fill=(236, 232, 220))
        dr.rectangle([x, 1712, x + 22, 1736], fill=(206, 64, 62))
    for x in range(-int((t * 980) % 330), PW + 330, 330):  # marquage
        dr.rounded_rectangle([x, 2406, x + 190, 2436], radius=14,
                             fill=(248, 222, 132, 235))
    rng_r = random.Random(spec["spec_hash"][:6] + "asphalt")
    for i in range(240):  # grain asphalte défilant
        x = (rng_r.uniform(0, PW) - t * 980) % PW
        y = rng_r.uniform(1790, PH - 8)
        dr.ellipse([x, y, x + 7, y + 4], fill=(255, 255, 255, 26))
    _soft(img, [sun[0] - 520, 1760, sun[0] + 520, 2260],
          (255, 168, 92, 34), blur=120)  # reflet chaud sur la route

    # --- cabriolet détaillé + pilote
    bob = math.sin(t * 8.5) * 5
    car = Image.new("RGBA", (PW, PH), (0, 0, 0, 0))
    cd = ImageDraw.Draw(car, "RGBA")
    body_top, body_bot = (66, 68, 84), (16, 17, 26)
    accent = (220, 48, 58)
    # ombre portée
    cd.ellipse([70, 2290 + bob, 1380, 2420 + bob], fill=(0, 0, 0, 150))
    # silhouette basse et longue, nez à droite
    silhouette = [(72, 2126), (104, 2038), (280, 1978), (560, 1948),
                  (920, 1940), (1180, 1984), (1346, 2058), (1378, 2136),
                  (1340, 2226), (1120, 2266), (330, 2266), (116, 2230)]
    _grad_poly(car, _smooth(silhouette, samples=16), body_top, body_bot)
    cd = ImageDraw.Draw(car, "RGBA")
    # reflet du coucher de soleil le long de la carrosserie
    cd.line(_smooth([(150, 2038 + bob * 0), (520, 1968), (980, 1962),
                     (1300, 2060)], closed=False, samples=18),
            fill=(255, 178, 112, 190), width=13)
    cd.line(_smooth([(170, 2078), (620, 2016), (1120, 2036),
                     (1320, 2110)], closed=False, samples=18),
            fill=(255, 236, 214, 90), width=7)
    # ligne de caisse rouge + bas de caisse
    cd.line(_smooth([(150, 2186), (620, 2218), (1180, 2206),
                     (1336, 2150)], closed=False, samples=16),
            fill=accent, width=17)
    # habitacle ouvert
    cockpit = [(430, 1936), (560, 1838), (920, 1832), (1046, 1936),
               (980, 1986), (520, 1986)]
    _grad_poly(car, _smooth(cockpit, samples=14), (40, 36, 48),
               (18, 16, 26))
    cd = ImageDraw.Draw(car, "RGBA")
    # sièges
    for sx in (560, 800):
        cd.rounded_rectangle([sx, 1808, sx + 150, 1990], radius=52,
                             fill=(112, 44, 52))
        cd.rounded_rectangle([sx + 18, 1828, sx + 132, 1972], radius=42,
                             outline=(226, 150, 140, 150), width=6)
    # pare-brise incliné, reflet ciel
    ws = [(936, 1952), (1048, 1708), (1172, 1736), (1064, 1962)]
    _grad_poly(car, ws, (250, 206, 168), (132, 166, 204))
    cd = ImageDraw.Draw(car, "RGBA")
    cd.line([(936, 1952), (1048, 1708), (1172, 1736), (1064, 1962)],
            fill=(26, 28, 38), width=16)
    cd.line([(1006, 1912), (1096, 1784)], fill=(255, 255, 255, 175), width=11)
    cd.line([(1044, 1932), (1122, 1812)], fill=(255, 214, 170, 135), width=8)
    # rétroviseur attaché au montant
    cd.line([(1086, 1820), (1122, 1846)], fill=(24, 25, 34), width=13)
    cd.rounded_rectangle([1112, 1828, 1206, 1876], radius=22,
                         fill=(24, 25, 34))
    cd.rounded_rectangle([1124, 1836, 1194, 1868], radius=15,
                         fill=(178, 214, 234))
    # --- pilote élégante, profil, regard route, cheveux au vent
    ch = spec["characters"][0]
    skin, hair = tuple(ch["skin"]), tuple(ch["hair"])
    hx, hy, hr = 742, 1712 + bob, 86
    flutter = math.sin(t * 9) * 12
    mane = [(hx + 56, hy - 74), (hx - 30, hy - 110), (hx - 140, hy - 82),
            (hx - 268, hy - 18 + flutter), (hx - 372, hy + 62 - flutter),
            (hx - 252, hy + 92), (hx - 300, hy + 132), (hx - 168, hy + 116),
            (hx - 70, hy + 136), (hx + 34, hy + 98)]
    cd.polygon(_smooth(mane, samples=14), fill=hair)
    for k in range(6):  # reflets dans la chevelure au vent
        yy = hy - 58 + k * 27
        pts = [(hx - 40, yy), (hx - 180 - k * 12, yy + 20 + flutter),
               (hx - 308 - k * 13, yy + 64 - flutter)]
        cd.line(_smooth(pts, closed=False, samples=12),
                fill=_shift(hair, 34), width=7)
    # torse + ceinture diagonale bien visible
    torso = [(hx - 104, 1996), (hx - 92, hy + 150), (hx - 58, hy + 100),
             (hx + 44, hy + 96), (hx + 92, hy + 140), (hx + 112, 1996)]
    _grad_poly(car, _smooth(torso, samples=12), (238, 226, 210),
               (196, 168, 146))
    cd = ImageDraw.Draw(car, "RGBA")
    cd.line([(hx - 70, hy + 104), (hx + 88, 1980)], fill=(34, 36, 48),
            width=30)
    cd.line([(hx - 70, hy + 104), (hx + 88, 1980)],
            fill=(120, 126, 142), width=6)
    cd.polygon([(hx - 34, hy + 98), (hx + 40, hy + 98), (hx + 4, hy + 168)],
               fill=_shift(skin, -14))  # encolure
    cd.line([(hx - 70, hy + 104), (hx + 88, 1980)], fill=(34, 36, 48),
            width=26)  # ceinture par-dessus, nette
    # cou + visage de profil tourné vers la route (droite)
    cd.rectangle([hx - 24, hy + 58, hx + 30, hy + 118], fill=_shift(skin, -18))
    cd.ellipse([hx - hr, hy - hr, hx + hr, hy + hr], fill=skin)
    cd.polygon([(hx + hr - 20, hy + 2), (hx + hr + 17, hy + 26),
                (hx + hr - 22, hy + 38)], fill=skin)  # nez doux
    cd.pieslice([hx - hr - 10, hy - hr - 20, hx + hr + 8, hy + hr * 0.66],
                start=150, end=366, fill=hair)
    cd.ellipse([hx - hr - 16, hy - 58, hx + 6, hy + 66], fill=hair)
    cd.ellipse([hx + 34, hy - 16, hx + 54, hy + 2], fill=(26, 20, 20))
    cd.arc([hx + 26, hy - 34, hx + 66, hy - 8], 190, 330, fill=hair, width=8)
    cd.arc([hx + 40, hy + 30, hx + 88, hy + 66], 18, 118,
           fill=(168, 66, 66), width=9)  # sourire
    cd.ellipse([hx - 2, hy + 18, hx + 20, hy + 46], fill=_shift(skin, -22))
    cd.ellipse([hx + 2, hy + 56, hx + 18, hy + 76], fill=(240, 196, 96))
    _soft(car, [hx + 18, hy + 22, hx + 78, hy + 62], (244, 140, 120, 70),
          blur=16)
    cd = ImageDraw.Draw(car, "RGBA")
    # volant + DEUX mains dessus
    wheel = (984, 1898 + bob)
    cd.line([(wheel[0] - 8, wheel[1] + 16), (wheel[0] - 66, wheel[1] + 108)],
            fill=(30, 32, 42), width=22)
    cd.ellipse([wheel[0] - 104, wheel[1] - 104, wheel[0] + 104,
                wheel[1] + 104], outline=(26, 28, 38), width=27)
    cd.line([(wheel[0] - 76, wheel[1] + 18), (wheel[0] + 76, wheel[1] + 18)],
            fill=(40, 42, 54), width=16)
    cd.ellipse([wheel[0] - 26, wheel[1] - 8, wheel[0] + 26, wheel[1] + 44],
               fill=(52, 54, 68))
    for (ex, ey, tone, lift) in (
            (wheel[0] - 98, wheel[1] - 36, skin, 2),
            (wheel[0] - 80, wheel[1] + 67, _shift(skin, -26), 62)):
        sh = (hx + 70, hy + 132 + lift // 3)
        el = ((sh[0] + ex) / 2 + 8, (sh[1] + ey) / 2 + lift)
        cd.line(_smooth([sh, el], closed=False, samples=10),
                fill=(238, 226, 210), width=52)  # manche
        cd.line(_smooth([el, (ex, ey)], closed=False, samples=10),
                fill=tone, width=40)  # avant-bras
        cd.ellipse([el[0] - 25, el[1] - 25, el[0] + 25, el[1] + 25],
                   fill=tone)
        cd.ellipse([ex - 29, ey - 29, ex + 29, ey + 29], fill=tone)
    # portière, poignée, prise d'air
    cd.line(_smooth([(560, 1996), (560, 2210)], closed=False, samples=6),
            fill=(0, 0, 0, 120), width=7)
    cd.line(_smooth([(1006, 1988), (1018, 2204)], closed=False, samples=6),
            fill=(0, 0, 0, 110), width=7)
    cd.rounded_rectangle([900, 2042, 986, 2064], radius=11,
                         fill=(210, 214, 226))
    cd.polygon([(206, 2064), (392, 2042), (430, 2112), (240, 2136)],
               fill=(10, 11, 18))
    cd.line([(226, 2084), (404, 2064)], fill=accent, width=10)
    # phare avant + faisceau, feu arrière
    cd.polygon(_smooth([(1226, 2062), (1318, 2078), (1352, 2106),
                        (1290, 2128), (1222, 2104)], samples=12),
               fill=(255, 240, 196))
    cd.line([(1244, 2092), (1332, 2104)], fill=(255, 255, 255), width=9)
    cd.polygon([(104, 2058), (196, 2044), (200, 2096), (108, 2112)],
               fill=(255, 64, 72))
    # passages de roues + roues détaillées en rotation
    for wx, wr in ((318, 140), (1146, 148)):
        wy = 2226 + bob
        cd.ellipse([wx - wr - 26, wy - wr - 26, wx + wr + 26, wy + wr + 26],
                   fill=(8, 9, 14))
        cd.ellipse([wx - wr, wy - wr, wx + wr, wy + wr], fill=(22, 23, 30))
        cd.ellipse([wx - wr + 20, wy - wr + 20, wx + wr - 20, wy + wr - 20],
                   outline=(58, 60, 72), width=10)
        rr = int(wr * 0.62)
        cd.ellipse([wx - rr, wy - rr, wx + rr, wy + rr],
                   fill=(176, 182, 196))
        cd.ellipse([wx - rr + 16, wy - rr + 16, wx + rr - 16, wy + rr - 16],
                   fill=(96, 100, 114))
        for a in range(5):
            ang = t * 10.5 + a * math.tau / 5
            cd.line([(wx, wy), (wx + math.cos(ang) * (rr - 8),
                                wy + math.sin(ang) * (rr - 8))],
                    fill=(226, 230, 240), width=22)
        cd.ellipse([wx - 30, wy - 30, wx + 30, wy + 30], fill=(40, 42, 54))
        cd.ellipse([wx + rr - 34, wy - 22, wx + rr - 4, wy + 34],
                   fill=accent)  # étrier de frein
    # traînées de vitesse discrètes derrière la voiture
    for i in range(5):
        y = 1980 + i * 58
        x = (i * 271 - t * 1250) % 700 - 220
        if x < 90:
            cd.line([(x, y), (x + 150, y)], fill=(255, 240, 220, 84),
                    width=7)
    img.paste(Image.alpha_composite(img.convert("RGBA"), car).convert("RGB"),
              (0, 0))
    # frondes de premier plan, cadre cinéma
    fg = Image.new("RGBA", (PW, PH), (0, 0, 0, 0))
    fd = ImageDraw.Draw(fg, "RGBA")
    for flip, ox in ((1, -70), (-1, PW + 70)):
        for k in range(6):
            ang = math.radians(18 + k * 17) * flip
            ex = ox + flip * (430 - k * 34)
            ey = 60 + k * 92 + math.sin(t * 0.8 + k) * 12
            fd.line(_smooth([(ox, -30), (ox + flip * 260, ey - 90),
                             (ex, ey + 130)], closed=False, samples=14),
                    fill=(18, 44, 40, 228), width=34 - k * 3)
    _r, _g, _b, _a = fg.split()
    fg = Image.merge("RGBA", (_r, _g, _b,
                              _a.filter(ImageFilter.GaussianBlur(5))))
    img.paste(Image.alpha_composite(img.convert("RGBA"), fg).convert("RGB"),
              (0, 0))
    # caméra : poussée lente + léger flottement, jamais de fondu
    u = min(1.0, t / max(0.1, duration))
    z = 1.0 + 0.055 * u
    cw, chh = int(PW / z), int(PH / z)
    x0 = int((PW - cw) * (0.5 + 0.10 * math.sin(t * 0.45)))
    y0 = int((PH - chh) * 0.86)
    img = img.crop((x0, y0, x0 + cw, y0 + chh)).resize((PW, PH),
                                                       Image.LANCZOS)
    # finition à taille finale (rapide) : bloom, vignette cachée
    img = img.resize((720, 1280), Image.LANCZOS)
    glow = img.filter(ImageFilter.GaussianBlur(9))
    img = Image.blend(img, ImageChops.screen(img, glow), 0.16)
    global _PORTRAIT_VIG
    try:
        vig = _PORTRAIT_VIG
    except NameError:
        vig = Image.new("L", (720, 1280), 0)
        ImageDraw.Draw(vig).ellipse([-230, -282, 950, 1485], fill=255)
        _PORTRAIT_VIG = vig = vig.filter(ImageFilter.GaussianBlur(75))
    img = Image.composite(img, Image.new("RGB", (720, 1280), (16, 14, 30)),
                          vig)
    grng = np.random.default_rng(291200 + int(t * FPS))
    noise = grng.normal(0, 1.9, (640, 360)).astype(np.int16)
    arr = np.asarray(img).astype(np.int16)
    arr[::2, ::2] += noise[:, :, None]
    arr[1::2, 1::2] += noise[:, :, None]
    img = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))
    img = ImageEnhance.Color(img).enhance(1.06)
    img = ImageEnhance.Contrast(img).enhance(1.05)
    return ImageEnhance.Sharpness(img).enhance(1.28)


def render_frame(spec, t, duration):
    if spec["location"] == "application":
        return _app_promo_frame(spec, t, duration)
    if spec["location"] == "sous-marin":
        return _underwater_frame(spec, t, duration)
    if (spec["location"] == "bibliotheque"
            and spec["action"] == "marche"
            and spec.get("style") != "humain-2d-detaille"
            and len(spec["characters"]) == 1):
        return _library_story(spec, t, duration)
    cam = {"pan-droite": t * 16, "pan-gauche": -t * 16,
           "zoom-lent": t * 6}[spec["camera"]]
    # course v7 en extérieur: travelling — la caméra suit, le sol
    # défile à la vitesse de la foulée (même intégrale).
    u = min(1.0, t / max(0.1, duration))
    course = None
    interior = spec["location"] in ("bibliotheque", "cafe", "cuisine")
    if spec["action"] == "course" and len(spec["characters"]) == 1:
        spd, tw, x_frac = _course_state(u, duration)
        _, tw_total, _ = _course_state(1.0, duration)
        course = {"speed": spd, "tw": tw, "x_frac": x_frac,
                  "dist": tw * 430, "dist_total": tw_total * 430}
        if not interior:
            cam = course["dist"]
    img = _background(spec, t, cam)
    is3d = spec.get("style") in ("3d-volumetrique", "humain-max")
    if is3d:
        img = _depth_pass(img, spec, t)
    ground = H * (0.965 if spec["location"] == "bibliotheque"
                  else 0.955 if spec["location"] == "plage" else 0.94)
    if spec["action"] == "conduite":
        if spec["location"] == "plage":
            _crowd(img, spec, t, cam)  # gens sur la plage, requis
            # route côtière en asphalte devant la plage : la voiture
            # ne roule jamais sur le sable (défaut logique Vol.14)
            dr = ImageDraw.Draw(img, "RGBA")
            dr.rectangle([0, int(H * 0.845), W, H], fill=(58, 60, 68))
            dr.rectangle([0, int(H * 0.845), W, int(H * 0.858)],
                         fill=(240, 236, 224))
            for x in range(-int((t * 420) % 150), W, 150):
                dr.rectangle([x, int(H * 0.945), x + 72, int(H * 0.958)],
                             fill=(246, 220, 120))
        _car_with_driver(img, spec, t)
    else:
        chars = spec["characters"]
        _crowd(img, spec, t, cam)
        if len(chars) == 2:
            gap = 345 + math.sin(t * 1.1) * 24
            strike_a = _character(img, chars[0], W / 2 - gap / 2, ground,
                                  505, 1, spec["action"], t, 0.0)
            strike_b = _character(img, chars[1], W / 2 + gap / 2, ground,
                                  505, -1, spec["action"], t, 0.5)
            strike = max(strike_a, strike_b)
            if spec["action"] == "combat" and strike > 0.86:
                dr = ImageDraw.Draw(img, "RGBA")
                cx, cy = W / 2, ground - 330
                for a in range(10):
                    ang = a * math.tau / 10 + t
                    dr.line([(cx + math.cos(ang) * 18, cy + math.sin(ang) * 18),
                             (cx + math.cos(ang) * 58, cy + math.sin(ang) * 58)],
                            fill=(255, 224, 120, 220), width=5)
                dr.ellipse([cx - 22, cy - 22, cx + 22, cy + 22],
                           fill=(255, 240, 180, 200))
        elif course is not None:
            # récit course: but (étal au souk) -> courir dans la
            # foule -> arrivée, salut, marchand qui répond.
            hgt = 520
            if interior:  # traverse la pièce, foulée ralentie
                cx = W * (0.20 + 0.52 * _ease(min(1.0, u / 0.88)))
                tw = t * 0.45
            else:
                cx = W * course["x_frac"]
                tw = course["tw"]
            if spec["location"] == "souk":
                gx = W * 0.70 + (course["dist_total"] - course["dist"])
                if gx < W + 60:
                    rng_v = random.Random(spec["spec_hash"][:6] + "vendor")
                    vendor = _crowd_char(rng_v, False)
                    if u > 0.90:
                        _character(img, vendor, gx + 196, ground - 16,
                                   468, -1, "arrivee", t, 0.19,
                                   speed=0.7)
                    else:
                        _character(img, vendor, gx + 196, ground - 16,
                                   468, -1, "flane", t, 0.19)
                    dr = ImageDraw.Draw(img, "RGBA")
                    _stall(dr, gx, ground + 6, 384,
                           [(178, 92, 72), (238, 226, 202)], t,
                           random.Random(spec["spec_hash"][:6] + "goal"),
                           tall=1.55)
            if u < 0.90:
                _character(img, chars[0], cx, ground, hgt, 1, "course",
                           tw, 0.0, speed=course["speed"])
            elif u < 0.97:
                blend = (u - 0.90) / 0.07
                _character(img, chars[0], cx, ground, hgt, 1, "arrivee",
                           t, 0.0, speed=blend)
            else:
                _character(img, chars[0], cx, ground, hgt, 1, "arrivee",
                           t, 0.0, speed=1.0)
            dr = ImageDraw.Draw(img, "RGBA")
            if course["speed"] > 0.30 and u < 0.92:
                # poussière aux pieds + lignes de vitesse discrètes
                for k in range(5):
                    age = (tw * 2.93 + k / 5) % 1.0
                    px = cx - 30 - age * 150
                    py = ground - 4 - age * 26
                    r = 9 + age * 26
                    dr.ellipse([px - r, py - r * 0.45, px + r,
                                py + r * 0.45],
                               fill=(232, 214, 182,
                                     int(95 * (1 - age)
                                         * course["speed"])))
                if course["speed"] > 0.62:
                    rng_s = random.Random(spec["spec_hash"][:6] + "speed")
                    for k in range(4):
                        ly = ground - hgt * (0.42 + 0.16 * k)
                        lx = (rng_s.uniform(0, W) - tw * 620) % (W + 260) \
                            - 130
                        if lx < cx - 130:
                            dr.line([lx, ly, lx + 84, ly],
                                    fill=(255, 248, 232, 78), width=4)
            if spec["location"] == "souk" and u > 0.935:
                # conséquence: une orange à la main levée
                k = min(1.0, (u - 0.935) / 0.05)
                # orange exactement au poignet du bras levé (même
                # cinématique que _pose arrivee + _character)
                hh = hgt * chars[0]["scale"]
                wave = math.sin(t * 7) * 16
                a1 = math.radians(146 + wave)
                a2 = math.radians(156 + wave)
                ox = cx + hh * (0.117 + 0.18 * math.sin(a1)
                                + 0.168 * math.sin(a2))
                oy = ground - hh * 0.789 + hh * (
                    0.18 * math.cos(a1) + 0.168 * math.cos(a2))
                r = 17 * k
                dr.ellipse([ox - r, oy - r, ox + r, oy + r],
                           fill=(222, 138, 52))
                dr.ellipse([ox - r * 0.47, oy - r * 0.65,
                            ox + r * 0.06, oy - r * 0.18],
                           fill=(246, 186, 104))
                dr.line([ox, oy - r, ox + 5, oy - r - 8],
                        fill=(88, 122, 70), width=4)
        elif spec["action"] == "lecture":
            # récit lecture: assis, livre, page tournée, vapeur
            hgt = 545
            cx = W * (0.46 if spec["location"] == "cuisine" else 0.50)
            _chair(img, cx, ground, hgt, 1)
            _character(img, chars[0], cx, ground, hgt, 1, "lecture",
                       t, 0.0)
            _book_table(img, cx, ground, hgt, 1, t,
                        table=spec["location"] in ("cafe", "cuisine"),
                        cup=spec["location"] == "cafe")
        else:
            if spec["action"] == "marche":
                walk_x = W * (0.30 + 0.40 * u * u * (3 - 2 * u))
            else:
                walk_x = W / 2
            facing = 1
            _character(img, chars[0], walk_x, ground, 562, facing,
                       spec["action"], t, 0.0)
    # floating particles (pollen / sea spray / dust)
    dr = ImageDraw.Draw(img, "RGBA")
    rng = random.Random(spec["spec_hash"][:6])
    for i in range(36):
        x = (rng.uniform(0, W) + t * rng.uniform(8, 30)) % W
        y = rng.uniform(H * 0.2, H * 0.9) + math.sin(t * 2 + i) * 9
        dr.ellipse([x, y, x + 4, y + 4], fill=(255, 255, 255, 90))
    # props demandés au prompt : parapluie + pluie visibles (28 déc.)
    props = spec.get("props") or []
    if "parapluie" in props or "pluie" in props:
        dr = ImageDraw.Draw(img, "RGBA")
        if "pluie" in props:
            rng_r = random.Random(spec["spec_hash"][:6] + "rain")
            for i in range(170):
                x = (rng_r.uniform(0, W) + t * 260) % W
                y = (rng_r.uniform(0, H) + t * 780) % H
                dr.line([x, y, x - 7, y + 30],
                        fill=(190, 215, 245, 165), width=3)
        if "parapluie" in props:
            _u = min(1.0, t / max(0.1, duration))
            ux = W * (0.30 + 0.40 * _u * _u * (3 - 2 * _u)) \
                if spec["action"] == "marche" \
                and len(spec["characters"]) == 1 else W / 2
            uy = ground - 618
            bob = math.sin(t * 5.2) * 5
            dr.line([ux, uy + bob, ux + 10, uy + 252 + bob],
                    fill=(70, 52, 40), width=7)
            for i, col in enumerate([(216, 64, 72), (246, 240, 228)] * 4):
                a0 = math.pi + i * math.pi / 8
                a1 = math.pi + (i + 1) * math.pi / 8
                dr.polygon([(ux, uy + bob),
                            (ux + math.cos(a0) * 215,
                             uy + bob + math.sin(a0) * 96),
                            (ux + math.cos(a1) * 215,
                             uy + bob + math.sin(a1) * 96)], fill=col)
            dr.line([ux, uy + bob - 26, ux, uy + bob],
                    fill=(70, 52, 40), width=6)
    if is3d:  # bloom doux + premier plan flou
        glow = img.filter(ImageFilter.GaussianBlur(14))
        img = Image.blend(img, ImageChops.screen(img, glow), 0.20)
        img = _foreground_dof(img, spec, t)
    # vignette + title card first 1.6 s (no fade-in: frame 1 is full)
    global _VIG_CACHE
    if _VIG_CACHE is None:
        vig = Image.new("L", (W, H), 0)
        ImageDraw.Draw(vig).ellipse([-W * 0.25, -H * 0.35, W * 1.25, H * 1.35],
                                    fill=255)
        _VIG_CACHE = vig.filter(ImageFilter.GaussianBlur(90))
    vig = _VIG_CACHE
    img = Image.composite(img, Image.new("RGB", (W, H), (18, 16, 30)), vig)
    if is3d:  # dolly-in camera: zoom lent 1.00 -> 1.13
        z = 1.0 + 0.13 * min(1.0, t / max(0.1, duration))
        cw, chh = int(W / z), int(H / z)
        x0 = int((W - cw) * (0.5 + 0.06 * math.sin(t * 0.5)))
        y0 = int((H - chh) * 0.92)
        img = img.crop((x0, y0, x0 + cw, y0 + chh)).resize(
            (W, H), Image.LANCZOS)
    if t < 2.2 and spec.get("title"):
        dr = ImageDraw.Draw(img, "RGBA")
        a = int(240 * min(1.0, max(0.0, (2.2 - t) / 0.7)))
        try:
            f = ImageFont.truetype(
                "/usr/share/fonts/truetype/noto/NotoSerif-Regular.ttf", 44)
        except OSError:
            f = _font(40)
        label = " ".join(spec["title"])
        tw = dr.textlength(label, font=f)
        dr.line([(W - tw) / 2, H - 118, (W + tw) / 2, H - 118],
                fill=(206, 168, 102, a), width=3)
        dr.text(((W - tw) / 2, H - 104), label, font=f,
                fill=(246, 236, 214, a))
    grng = np.random.default_rng(280700 + int(t * FPS))
    noise = grng.normal(0, 2.2, (H // 2, W // 2)).astype(np.int16)
    arr = np.asarray(img).astype(np.int16)
    arr[::2, ::2] += noise[:, :, None]
    arr[1::2, 1::2] += noise[:, :, None]
    img = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))
    img = ImageEnhance.Color(img).enhance(1.03)
    img = ImageEnhance.Contrast(img).enhance(1.05)
    img = ImageEnhance.Sharpness(img).enhance(1.22)
    return img


# ---------------------------------------------------------------- audio
def synth_audio(spec, duration, path):
    sr = 48000
    n = int(sr * duration)
    t = np.arange(n) / sr
    audio = np.zeros(n)
    if spec["location"] == "sous-marin":
        # ambiant sous-marin stéréo: eau filtrée qui respire, nappe
        # douce, bulles (chirps montants panoramiques), aucun rythme sec
        rng = np.random.default_rng(int(spec["spec_hash"][:8], 16))
        left, right = np.zeros(n), np.zeros(n)
        for chan in (0, 1):
            bed = np.convolve(rng.normal(0, 1, n),
                              np.ones(2400) / 2400, mode="same")
            swell = 0.65 + 0.35 * np.sin(2 * np.pi * 0.09 * t + chan * 1.3)
            if chan == 0:
                left += bed * 2.6 * swell
            else:
                right += bed * 2.6 * swell
        for f0, amp in ((130.81, 0.10), (196.0, 0.07), (261.63, 0.05)):
            swell = 0.7 + 0.3 * np.sin(2 * np.pi * 0.07 * t)
            left += np.sin(2 * np.pi * f0 * t) * amp * swell
            right += np.sin(2 * np.pi * f0 * 1.002 * t) * amp * swell
        for _ in range(int(duration * 3)):
            start = int(rng.uniform(0, max(0.1, duration - 0.3)) * sr)
            seg = min(int(rng.uniform(0.10, 0.24) * sr), n - start)
            if seg <= 0:
                continue
            tt = np.arange(seg) / sr
            f0 = rng.uniform(520, 980)
            blip = np.sin(2 * np.pi * (f0 + 620 * tt) * tt) \
                * np.sin(np.linspace(0, math.pi, seg)) ** 2 * 0.055
            pan = rng.uniform(0.15, 0.85)
            left[start:start + seg] += blip * (1 - pan)
            right[start:start + seg] += blip * pan
        stereo = np.stack([left, right], axis=1)
        stereo = np.tanh(stereo * 1.2)
        stereo *= 0.72 / max(1e-9, np.max(np.abs(stereo)))
        fade = int(0.5 * sr)
        stereo[-fade:] *= np.linspace(1, 0, fade)[:, None]
        pcm = (stereo * 32767).astype(np.int16)
        with wave.open(str(path), "wb") as wf:
            wf.setnchannels(2); wf.setsampwidth(2); wf.setframerate(sr)
            wf.writeframes(pcm.tobytes())
        return path
    if spec["location"] == "bibliotheque":
        # audio cinéma v6: stéréo large, arpège panoramique, nappe
        # chaude désaccordée, scintillement à l'ouverture (~68%)
        rng = np.random.default_rng(int(spec["spec_hash"][:8], 16))
        left, right = np.zeros(n), np.zeros(n)
        notes = [220.0, 261.63, 329.63, 392.0, 523.25, 392.0,
                 329.63, 261.63, 220.0, 196.0, 261.63, 329.63]
        step = 0.46
        for i in range(int(duration / step) + 1):
            start = int(i * step * sr)
            if start >= n:
                break
            seg = min(int(1.5 * sr), n - start)
            tt = np.arange(seg) / sr
            f0 = notes[i % len(notes)]
            tone = (np.sin(2 * np.pi * f0 * tt)
                    + 0.32 * np.sin(2 * np.pi * f0 * 2 * tt)
                    + 0.10 * np.sin(2 * np.pi * f0 * 3 * tt)) \
                * np.exp(-tt * 2.3) * 0.30
            pan = 0.5 + 0.42 * math.sin(i * 1.7)  # arpège qui voyage
            left[start:start + seg] += tone * (1 - pan * 0.7)
            right[start:start + seg] += tone * (0.3 + pan * 0.7)
        for f0, amp in ((110.0, 0.15), (164.81, 0.10), (220.0, 0.07)):
            swell = 0.72 + 0.28 * np.sin(2 * np.pi * 0.10 * t)
            left += np.sin(2 * np.pi * f0 * t) * amp * swell
            right += np.sin(2 * np.pi * f0 * 1.003 * t) * amp * swell
        # scintillement stéréo quand le livre s'ouvre
        start = int(duration * 0.68 * sr)
        seg = min(int(2.0 * sr), n - start)
        if seg > 0:
            tt = np.arange(seg) / sr
            spark = np.sin(2 * np.pi * (880 + 740 * tt) * tt) \
                * np.exp(-tt * 1.9) * 0.09
            sweep = 0.5 + 0.5 * np.sin(2 * np.pi * 0.8 * tt)
            left[start:start + seg] += spark * (1 - sweep * 0.6)
            right[start:start + seg] += spark * (0.4 + sweep * 0.6)
        stereo = np.stack([left, right], axis=1)
        stereo = np.tanh(stereo * 1.25)
        stereo *= 0.72 / max(1e-9, np.max(np.abs(stereo)))
        fade = int(0.6 * sr)
        stereo[-fade:] *= np.linspace(1, 0, fade)[:, None]
        pcm = (stereo * 32767).astype(np.int16)
        with wave.open(str(path), "wb") as wf:
            wf.setnchannels(2); wf.setsampwidth(2); wf.setframerate(sr)
            wf.writeframes(pcm.tobytes())
        return path
    if spec["location"] in ("souk", "cafe", "cuisine") \
            or spec["action"] in ("course", "lecture"):
        # audio stéréo v7: palette par lieu — souk/course percussif
        # et pincé avec murmure de foule, café/lecture arpège doux
        # + tasse, cuisine chaud + mijotage. Arrivée/page = accent.
        rng = np.random.default_rng(int(spec["spec_hash"][:8], 16))
        left, right = np.zeros(n), np.zeros(n)
        if spec["location"] == "souk" or spec["action"] == "course":
            notes = [146.83, 155.56, 185.0, 196.0, 220.0, 233.08,
                     277.18, 293.66, 220.0, 196.0]
            step, decay, murmur, perc = 0.30, 5.5, 0.045, True
        elif spec["location"] == "cuisine":
            notes = [220.0, 261.63, 329.63, 392.0, 440.0, 392.0,
                     329.63, 261.63]
            step, decay, murmur, perc = 0.44, 3.0, 0.0, False
        else:  # café / lecture
            notes = [261.63, 329.63, 392.0, 493.88, 523.25, 392.0,
                     329.63, 293.66]
            step, decay, murmur, perc = 0.52, 2.6, 0.022, False
        for i in range(int(duration / step) + 1):
            start = int(i * step * sr)
            if start >= n:
                break
            seg = min(int(1.1 * sr), n - start)
            tt = np.arange(seg) / sr
            f0 = notes[i % len(notes)]
            tone = (np.sin(2 * np.pi * f0 * tt)
                    + 0.28 * np.sin(2 * np.pi * f0 * 2 * tt)
                    + 0.08 * np.sin(2 * np.pi * f0 * 3 * tt)) \
                * np.exp(-tt * decay) * 0.30
            pan = 0.5 + 0.40 * math.sin(i * 1.9)
            left[start:start + seg] += tone * (1 - pan * 0.65)
            right[start:start + seg] += tone * (0.35 + pan * 0.65)
            if perc:  # darbuka stylisée: dum grave + tak sec
                segp = min(int(0.16 * sr), n - start)
                tp = np.arange(segp) / sr
                if i % 2 == 0:
                    thump = np.sin(2 * np.pi * (105 * np.exp(-tp * 18)
                                                + 58) * tp) \
                        * np.exp(-tp * 16) * 0.55
                    left[start:start + segp] += thump
                    right[start:start + segp] += thump
                else:
                    snap = np.diff(rng.normal(0, 1, segp + 1)) \
                        * np.exp(-tp * 55) * 0.16
                    left[start:start + segp] += snap * 0.8
                    right[start:start + segp] += snap
        for f0, amp in ((98.0, 0.10), (146.83, 0.07)):
            swell = 0.74 + 0.26 * np.sin(2 * np.pi * 0.11 * t)
            left += np.sin(2 * np.pi * f0 * t) * amp * swell
            right += np.sin(2 * np.pi * f0 * 1.003 * t) * amp * swell
        if murmur > 0:  # foule lointaine, stéréo décorrélée
            for chan in (0, 1):
                bed = np.convolve(rng.normal(0, 1, n),
                                  np.ones(1400) / 1400, mode="same")
                mod = 0.7 + 0.3 * np.sin(2 * np.pi * 0.23 * t + chan)
                if chan == 0:
                    left += bed * murmur * 14 * mod
                else:
                    right += bed * murmur * 14 * mod
        if spec["action"] == "lecture":  # page tournée toutes ~2,6 s
            k = 2.6
            while k < duration:
                start = int(k * sr)
                seg = min(int(0.35 * sr), n - start)
                if seg > 0:
                    tt = np.arange(seg) / sr
                    whoosh = np.convolve(rng.normal(0, 1, seg),
                                         np.ones(60) / 60, mode="same") \
                        * np.sin(np.linspace(0, math.pi, seg)) ** 2 * 0.55
                    left[start:start + seg] += whoosh * 0.7
                    right[start:start + seg] += whoosh
                k += 2.6
        if spec["location"] == "cafe":  # tintement de tasse discret
            for frac in (0.30, 0.66):
                start = int(duration * frac * sr)
                seg = min(int(0.5 * sr), n - start)
                if seg > 0:
                    tt = np.arange(seg) / sr
                    clink = np.sin(2 * np.pi * 2350 * tt) \
                        * np.exp(-tt * 14) * 0.045
                    left[start:start + seg] += clink * 0.7
                    right[start:start + seg] += clink
        if spec["action"] == "course":  # accent d'arrivée ~93 %
            start = int(duration * 0.93 * sr)
            seg = min(int(1.2 * sr), n - start)
            if seg > 0:
                tt = np.arange(seg) / sr
                chime = (np.sin(2 * np.pi * 587.33 * tt)
                         + 0.5 * np.sin(2 * np.pi * 880 * tt)) \
                    * np.exp(-tt * 3.2) * 0.12
                left[start:start + seg] += chime
                right[start:start + seg] += chime
        stereo = np.stack([left, right], axis=1)
        stereo = np.tanh(stereo * 1.25)
        stereo *= 0.72 / max(1e-9, np.max(np.abs(stereo)))
        fade = int(0.5 * sr)
        stereo[-fade:] *= np.linspace(1, 0, fade)[:, None]
        pcm = (stereo * 32767).astype(np.int16)
        with wave.open(str(path), "wb") as wf:
            wf.setnchannels(2); wf.setsampwidth(2); wf.setframerate(sr)
            wf.writeframes(pcm.tobytes())
        return path
    bpm = 122 if spec["action"] in ("combat", "danse") else 96
    beat = 60 / bpm
    rng = np.random.default_rng(int(spec["spec_hash"][:8], 16))
    roots = [55.0, 55.0, 65.41, 49.0]  # A A C G
    for i in range(int(duration / beat) + 1):
        start = int(i * beat * sr)
        if start >= n:
            break
        seg = min(int(0.24 * sr), n - start)
        tt = np.arange(seg) / sr
        audio[start:start + seg] += np.sin(
            2 * np.pi * (120 * np.exp(-tt * 22) + 42) * tt) * np.exp(-tt * 13) * 0.85
        root = roots[(i // 4) % 4] * (2 if i % 2 else 1)
        seg2 = min(int(beat * 0.92 * sr), n - start)
        tt2 = np.arange(seg2) / sr
        audio[start:start + seg2] += (
            np.sin(2 * np.pi * root * tt2)
            + 0.4 * np.sin(2 * np.pi * root * 2 * tt2)) \
            * np.exp(-tt2 * 3.2) * 0.30
        hat_at = start + int(beat * 0.5 * sr)
        if hat_at < n:
            seg3 = min(int(0.05 * sr), n - hat_at)
            audio[hat_at:hat_at + seg3] += rng.normal(0, 0.16, seg3) \
                * np.exp(-np.arange(seg3) / sr * 90)
    if spec["action"] == "combat":  # whoosh on strike cycle
        cycle = 1 / 0.55
        for k in range(int(duration / cycle) + 1):
            for off in (0.25, 0.75):
                start = int((k + off) * cycle * sr)
                seg = min(int(0.22 * sr), n - start)
                if seg <= 0:
                    continue
                noise = rng.normal(0, 1, seg)
                env = np.sin(np.linspace(0, math.pi, seg)) ** 2
                audio[start:start + seg] += np.convolve(
                    noise, np.ones(24) / 24, mode="same") * env * 0.5
    # gentle sea / wind bed
    bed = np.convolve(rng.normal(0, 1, n), np.ones(900) / 900, mode="same")
    audio += bed * (0.10 + 0.05 * np.sin(2 * np.pi * 0.14 * t))
    audio = np.tanh(audio * 1.55)  # crête douce: loudness réelle
    audio *= 0.72 / max(1e-9, np.max(np.abs(audio)))
    fade = int(0.35 * sr)  # fade-out only, never fade-in
    audio[-fade:] *= np.linspace(1, 0, fade)
    pcm = (audio * 32767).astype(np.int16)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())
    return path


# ---------------------------------------------------------------- generate
def _generate_impl(prompt, seed=1, duration=8.0, out=None, force=False,
                   feed=True, video_format=None):
    spec = parse_prompt(prompt, seed, video_format=video_format)
    nov = check_novelty(spec)
    if nov["duplicate"] and not force:
        return {"ok": False, "error": "doublon refusé: même prompt + même "
                "seed déjà fabriqué; change le seed pour une vidéo "
                "différente", "novelty": nov, "spec": spec, "paid": False}
    out = Path(out) if out else (
        ROOT / "exports" / "nouvelles-videos" /
        f"{spec['action']}-{spec['location']}-seed{seed}.mp4")
    out.parent.mkdir(parents=True, exist_ok=True)
    wav = out.with_suffix(".wav")
    synth_audio(spec, duration, wav)
    gain_db = _loudness_gain_db(wav)  # mesuré, cible -14 LUFS / TP -1.5
    if spec["location"] in ("bibliotheque", "cafe", "cuisine",
                            "sous-marin") \
            or spec["action"] == "lecture":
        gain_db -= 1.3  # audio doux: le limiteur ne compense pas
    limiter = 0.70
    if spec["location"] == "souk" or spec["action"] == "course":
        # percussions: l'AAC dépasse de ~2,3 dB après limiteur
        # 0,70 (TP mesuré -0,78); plafond plus bas + gain compensé
        gain_db -= 0.2
        limiter = 0.55
    frames = int(duration * FPS)
    cmd = ["ffmpeg", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
           "-s", f"{spec['width']}x{spec['height']}", "-r",
           str(FPS), "-i", "-",
           "-i", str(wav), "-c:v", "libx264", "-preset", "medium",
           "-crf", "18", "-pix_fmt", "yuv420p", "-r", str(FPS),
           "-af", f"volume={gain_db:.2f}dB,"
                  f"alimiter=limit={limiter}:level=false",
           "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
           "-t", str(duration), "-movflags", "+faststart", str(out)]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE,
                            stdout=subprocess.DEVNULL,
                            stderr=subprocess.DEVNULL)
    first = mid = None
    try:
        for i in range(frames):
            if spec["location"] == "application":
                # pub explicative : interface animée native au
                # format exact, texte intégré une seule fois
                frame = _app_promo_frame(spec, i / FPS, duration)
            elif (spec["format"] != "16:9"
                    and spec["action"] == "conduite"
                    and spec["location"] in ("plage", "route")):
                # composition portrait native plein cadre, jamais
                # une bande 16:9 dans un fond flou
                frame = _portrait_drive_frame(spec, i / FPS, duration)
                tw, th = FORMATS[spec["format"]]
                if frame.size != (tw, th):
                    scale = max(tw / frame.width, th / frame.height)
                    frame = frame.resize(
                        (int(frame.width * scale) + 2,
                         int(frame.height * scale) + 2), Image.LANCZOS)
                    x = (frame.width - tw) // 2
                    y = (frame.height - th) // 2
                    frame = frame.crop((x, y, x + tw, y + th))
            else:
                frame = _frame_to_format(
                    render_frame(spec, i / FPS, duration),
                    spec["format"],
                    fill="explicatif" in (spec.get("props") or []))
            if spec["location"] != "application":
                frame = _explicatif_overlay(frame, spec, i / FPS,
                                            duration)
            if i == 0:
                first = frame.copy()
            if i == frames // 2:
                mid = frame.copy()
            proc.stdin.write(frame.tobytes())
    finally:
        proc.stdin.close()
    proc.wait()
    wav.unlink(missing_ok=True)
    if proc.returncode != 0 or not out.is_file():
        return {"ok": False, "error": "rendu ffmpeg échoué", "paid": False}
    sha = hashlib.sha256(out.read_bytes()).hexdigest()
    qc = _qc(out, first, mid, duration, spec)
    _register(spec, out, sha)
    feed_result = None
    if feed:
        try:
            import shadowx_v5
            feed_result = shadowx_v5.feed_cache(
                str(out), source="shadowx-new-video",
                title=f"{spec['action']} {spec['location']} seed{seed}")
        except Exception as exc:  # cache feed must never kill generation
            feed_result = {"error": str(exc)}
    manifest = {"ok": qc["ok"], "path": str(out), "sha256": sha,
                "bytes": out.stat().st_size, "spec": spec, "qc": qc,
                "novelty": nov, "cache_feed": feed_result,
                "nature": "nouvelle vidéo générée localement par ShadowX "
                          f"({spec['style']}, aucun pixel du cache); "
                          "pas du photoréaliste ni du maillage GPU: "
                          "photoréaliste = voie Kaggle/Wan ou Flow",
                "paid": False, "published": False}
    out.with_suffix(".json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")
    return manifest


def _loudness_gain_db(wav):
    """Gain linéaire mesuré par loudnorm (1 passe de mesure)."""
    r = subprocess.run(["ffmpeg", "-i", str(wav), "-af",
                        "loudnorm=print_format=json", "-f", "null", "-"],
                       capture_output=True, text=True)
    try:
        block = r.stderr[r.stderr.rindex("{"):]
        m = json.loads(block[:block.index("}") + 1])
        # gain loudness; le limiteur (level=false) tient le TP
        gain = -12.8 - float(m["input_i"])  # compense le limiteur
        return max(-12.0, min(12.0, gain))
    except (ValueError, KeyError):
        return 0.0


def _qc(out, first, mid, duration, spec=None):
    probe = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries",
         "stream=codec_type,width,height,r_frame_rate:format=duration",
         "-of", "json", str(out)], capture_output=True, text=True)
    info = json.loads(probe.stdout or "{}")
    streams = info.get("streams", [])
    video = next((s for s in streams if s["codec_type"] == "video"), {})
    audio = next((s for s in streams if s["codec_type"] == "audio"), {})
    dur = float(info.get("format", {}).get("duration", 0))
    a = np.asarray(first, dtype=np.int16)
    b = np.asarray(mid, dtype=np.int16)
    motion = float(np.mean(np.abs(a - b)))
    bright = float(np.mean(a))
    exp_w = (spec or {}).get("width", W)
    exp_h = (spec or {}).get("height", H)
    checks = {
        "format_respecte": video.get("width") == exp_w
                           and video.get("height") == exp_h,
        "video_1280x720": video.get("width") == W and video.get("height") == H
                          if (exp_w, exp_h) == (W, H) else True,
        "audio_present": bool(audio),
        "duration_ok": abs(dur - duration) < 0.35,
        "first_frame_bright_no_fadein": bright > 55,
        "motion_between_frames": motion > 4.0,
        # QC sémantique bloquant (29 déc. 2026) : une pub
        # d'application ne doit JAMAIS retomber en ville/salut
        # avec un humain de remplissage.
        "scene_semantique": not (
            spec and "promo" in (spec.get("props") or [])
            and spec.get("location") == "ville"
            and spec.get("action") == "salut")
        and not (spec and spec.get("location") == "application"
                 and spec.get("characters")),
    }
    return {"ok": all(checks.values()), "checks": checks,
            "format": (spec or {}).get("format", "16:9"),
            "resolution": f"{video.get('width')}x{video.get('height')}",
            "location": (spec or {}).get("location"),
            "action": (spec or {}).get("action"),
            "duration_s": round(dur, 2), "motion_score": round(motion, 2),
            "first_frame_brightness": round(bright, 1)}


def generate(prompt, seed=1, duration=8.0, out=None, force=False,
             feed=True, video_format=None):
    """Fabrique puis apprend du résultat, succès comme refus/échec."""
    started = time.monotonic()
    learn_dir = None if REGISTRY.parent == ROOT / "data" else \
        REGISTRY.parent / "auto-apprentissage"
    try:
        result = _generate_impl(prompt, seed, duration, out, force, feed,
                                video_format=video_format)
    except Exception as exc:
        try:
            import shadowx_auto_apprentissage as apprentissage
            apprentissage.observe_generation(
                "new-video", {"ok": False},
                {"seed": seed, "duration": duration,
                 "error": str(exc)},
                elapsed_s=time.monotonic() - started,
                state_dir=learn_dir)
        except Exception:
            pass
        raise
    try:
        import shadowx_auto_apprentissage as apprentissage
        learned = apprentissage.observe_generation(
            "new-video", result,
            {"seed": seed, "duration": duration},
            elapsed_s=time.monotonic() - started, state_dir=learn_dir)
        spec = result.get("spec") or {}
        learned["recommandation_suivante"] = apprentissage.recommend(
            {"location": spec.get("location"),
             "action": spec.get("action"), "style": spec.get("style")},
            candidates={"location": sorted(LOCATIONS),
                        "action": sorted(ACTIONS),
                        "style": ["humain-max", "3d-volumetrique",
                                  "humain-2d-detaille"]},
            seed=seed, state_dir=learn_dir)
        result["auto_apprentissage"] = learned
        if result.get("path"):
            sidecar = Path(result["path"]).with_suffix(".json")
            if sidecar.exists():
                sidecar.write_text(json.dumps(
                    result, ensure_ascii=False, indent=1),
                    encoding="utf-8")
    except Exception as exc:
        result["auto_apprentissage"] = {
            "ok": False, "learned": False,
            "error": f"{type(exc).__name__}: {exc}"}
    return result


def doctor():
    try:
        import shadowx_auto_apprentissage as apprentissage
        auto_learn = apprentissage.doctor()
    except Exception as exc:
        auto_learn = {"ok": False, "error": str(exc)}
    return {"ok": True, "engine": "shadowx-new-video-7",
            "auto_apprentissage": auto_learn,
            "can_fabricate_new_videos": True, "gpu_required": False,
            "api_key_required": False, "paid": False,
            "locations": sorted(LOCATIONS), "actions": sorted(ACTIONS),
            "formats": {k: f"{v[0]}x{v[1]}" for k, v in FORMATS.items()},
            "populated_locations": sorted(POPULATED),
            "style": "humain-max cinéma pictural local (défaut): "
                     "récits sensés but->action->conséquence "
                     "(bibliothèque, course au souk, lecture au "
                     "café), foule si lieu peuplé, lumière, "
                     "profondeur, proportions et marche "
                     "naturelles; récif sous-marin pictural CPU "
                     "(tortue, poissons, coraux, aucun humain); "
                     "3D si prompt 3D, plat si prompt 2D, étiqueté",
            "styles": ["humain-max", "3d-volumetrique",
                       "humain-2d-detaille", "animation-picturale-cpu"],
            "photoreal_route": "Kaggle Wan2.2 gratuit headless dès "
                               "jeton déposé, ou Flow/Gemini héros",
            "registry_size": len(_load_registry()["entries"])}


def main(argv=None):
    ap = argparse.ArgumentParser(description="ShadowX nouvelles vidéos")
    ap.add_argument("prompt", nargs="?", default="")
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--duration", type=float, default=8.0)
    ap.add_argument("--out", default=None)
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--format", default=None,
                    help="16:9 (défaut), 9:16 vertical, 1:1, 4:5")
    ap.add_argument("--doctor", action="store_true")
    a = ap.parse_args(argv)
    if a.doctor or not a.prompt:
        print(json.dumps(doctor(), ensure_ascii=False, indent=1))
        return 0
    result = generate(a.prompt, a.seed, a.duration, a.out, a.force,
                      video_format=a.format)
    print(json.dumps(result, ensure_ascii=False, indent=1))
    return 0 if result.get("ok") else 2


if __name__ == "__main__":
    sys.exit(main())
