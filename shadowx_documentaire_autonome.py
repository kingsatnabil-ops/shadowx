#!/usr/bin/env python3
"""ShadowX documentaire AUTONOME — nouvelles images, zéro Gemini.

Exigence Nabil (28 déc. 2026 soir) : « Moi je veux que shadowx soit
capable de le faire tous seul », « Pas les anciens répété »,
« nouvelle images », « raisonnable ».

Ce module fabrique un documentaire multi-chapitres ENTIÈREMENT en
local (CPU, PIL + ffmpeg, 0 €, aucun GPU, aucune clé, aucun
navigateur, aucun pixel du cache, aucun clip externe) :
- chaque chapitre est une scène NOUVELLE composée par le moteur
  (lieu, personnages, palette, caméra, action propres au chapitre) ;
- QC nouveauté BLOQUANT : empreinte perceptuelle (dHash) de la frame
  médiane de chaque chapitre, distance de Hamming minimale entre
  chapitres — si deux chapitres se ressemblent trop, refus, jamais
  de répétition déguisée en recadrage/ralenti ;
- registre anti-doublon (même sujet + même seed = refus) ;
- narration écrite en sous-titres exacts incrustés + SRT, musique
  d'ambiance synthétisée stéréo, loudnorm -14 LUFS mesuré ;
- étiquetage honnête : animation picturale CPU ShadowX, PAS
  photoréaliste. Le photoréaliste autonome exige un GPU (Kaggle/Wan,
  jeton à déposer par Nabil) — ce module ne le prétend pas.

v2 (28 déc. 2026, volet A) : 5 sujets (egypte, ocean, espace,
montagne, maroc), chacun 6 chapitres / personnages / palettes /
musique propres ; format paysage 1280x720 ou vertical 9:16
720x1280 (scène entière non recadrée, titre + sous-titres dans les
bandes) ; anti-doublon renforcé (empreintes de chapitres et de
personnages comparées au registre, quasi-identique = refus).
Voix : aucun moteur TTS local gratuit présent sur la machine
(vérifié : piper/espeak/festival/flite absents, edge-tts = service
en ligne, pas autonome) -> narration en sous-titres exacts +
musique synthétisée, dit honnêtement dans doctor() et le résultat.

Usage :
  python3 shadowx_documentaire_autonome.py egypte --seed 1
  python3 shadowx_documentaire_autonome.py ocean --seed 7 --format vertical
  python3 shadowx_documentaire_autonome.py doctor
"""
import argparse
import hashlib
import importlib.util
import json
import math
import random
import shutil
import subprocess
import sys
import time
import wave
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parent
REGISTRY = ROOT / "data" / "documentaire-registry.json"
W, H, FPS = 1280, 720, 24
FORMATS = {"paysage": (1280, 720), "16:9": (1280, 720),
           "vertical": (720, 1280), "9:16": (720, 1280)}
MIN_DHASH_DISTANCE = 12  # sur 64 bits, entre chapitres

FONT_CANDIDATES = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSerif-Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
]
FONT_SANS = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
]


def _font(cands, size):
    for c in cands:
        if Path(c).exists():
            return ImageFont.truetype(c, size)
    return ImageFont.load_default()


# ------------------------------------------------------------------ specs
# Chaque chapitre : composition, palette, moment et action PROPRES.
# C'est la différence structurelle avec l'ancien montage 1 clip :
# ici aucun chapitre ne partage ses pixels avec un autre.
CHAPTERS_EGYPTE = [
    dict(key="aube-nil", title="1. Aube sur le Nil", scene="nil",
         sky=((255, 190, 120), (255, 226, 170)), sun=(0.78, 0.30),
         narration="À l'aube, le Nil réveille le chantier. "
                   "Les barques apportent les hommes et les vivres."),
    dict(key="carriere", title="2. La carrière", scene="carriere",
         sky=((168, 205, 235), (240, 230, 200)), sun=(0.85, 0.18),
         narration="Dans la carrière, les tailleurs détachent la pierre, "
                   "bloc après bloc, sous la poussière du matin."),
    dict(key="traineau", title="3. Le traîneau", scene="traineau",
         sky=((150, 195, 230), (245, 235, 205)), sun=(0.15, 0.16),
         narration="Le bloc immense avance sur son traîneau. "
                   "Des dizaines de bras tirent au même rythme."),
    dict(key="rampe", title="4. La rampe", scene="rampe",
         sky=((245, 180, 110), (255, 220, 175)), sun=(0.88, 0.35),
         narration="Sur la rampe, la pierre monte lentement, "
                   "poussée et tirée par des équipes entières."),
    dict(key="scribe", title="5. Le scribe", scene="scribe",
         sky=((235, 205, 160), (250, 238, 215)), sun=(0.5, 0.2),
         narration="Le scribe compte, note et organise. "
                   "Chaque équipe, chaque bloc a sa place."),
    dict(key="village", title="6. Le village, le soir", scene="village",
         sky=((120, 90, 140), (245, 160, 110)), sun=(0.12, 0.42),
         narration="Le soir, les familles se retrouvent au village. "
                   "Demain, la pyramide grandira encore."),
]
SKIN = [(141, 85, 54), (170, 108, 72), (110, 66, 42), (198, 134, 92)]
LINEN = [(242, 235, 218), (232, 220, 196), (248, 242, 230)]


def _ch(key, title, scene, sky, sun, narration):
    return dict(key=key, title=title, scene=scene, sky=sky, sun=sun,
                narration=narration)


# 4 sujets au-delà de l'Égypte : chapitres, palettes, personnages,
# musique (base + gamme) PROPRES à chaque sujet.
SUBJECTS = {
    "egypte": dict(
        label="Égypte — bâtir une pyramide", chapters=CHAPTERS_EGYPTE,
        skin=SKIN, clothes=LINEN, music_base=98.0,
        music_scale=[220.0, 261.63, 293.66, 349.23, 392.0, 440.0]),
    "ocean": dict(
        label="Océan — de la surface aux abysses",
        skin=[(198, 134, 92), (141, 85, 54), (232, 184, 150),
              (110, 66, 42)],
        clothes=[(18, 52, 86), (200, 60, 50), (20, 120, 130),
                 (240, 180, 40)],
        music_base=73.42,
        music_scale=[196.0, 220.0, 261.63, 329.63, 392.0, 440.0],
        chapters=[
            _ch("surface", "1. La surface, à l'aube", "surface",
                ((255, 196, 140), (170, 220, 235)), (0.2, 0.24),
                "À l'aube, le bateau quitte la côte. "
                "Sous la coque commence un autre monde."),
            _ch("recif", "2. Le récif de corail", "recif",
                ((30, 130, 170), (90, 200, 205)), (0.8, 0.15),
                "Le récif abrite des centaines d'espèces. "
                "Chaque corail est une ville miniature."),
            _ch("tortue", "3. La tortue voyageuse", "tortue",
                ((16, 96, 140), (70, 170, 185)), (0.5, 0.12),
                "La tortue traverse l'océan depuis des décennies. "
                "Elle retrouve toujours sa plage natale."),
            _ch("epave", "4. L'épave silencieuse", "epave",
                ((22, 70, 96), (60, 120, 130)), (0.7, 0.1),
                "L'épave repose sur le sable depuis un siècle. "
                "Les poissons en ont fait leur refuge."),
            _ch("abysses", "5. Les abysses", "abysses",
                ((4, 10, 34), (10, 26, 58)), (0.5, 0.1),
                "Dans les abysses, aucune lumière du soleil. "
                "Les animaux fabriquent leur propre lumière."),
            _ch("remontee", "6. La remontée, le soir", "remontee",
                ((250, 150, 110), (140, 180, 220)), (0.82, 0.34),
                "Le soir, les plongeurs remontent lentement. "
                "La surface les accueille en silence."),
        ]),
    "espace": dict(
        label="Espace — cap sur la Lune",
        skin=[(232, 184, 150), (141, 85, 54), (198, 134, 92),
              (110, 66, 42)],
        clothes=[(245, 245, 248), (230, 230, 236), (210, 214, 224)],
        music_base=65.41,
        music_scale=[261.63, 293.66, 329.63, 392.0, 440.0, 523.25],
        chapters=[
            _ch("lancement", "1. Le lancement", "lancement",
                ((120, 180, 230), (235, 240, 245)), (0.85, 0.2),
                "La fusée s'arrache du sol dans un grondement. "
                "En quelques minutes, elle quitte l'atmosphère."),
            _ch("orbite", "2. En orbite", "orbite",
                ((6, 10, 34), (16, 30, 70)), (0.15, 0.18),
                "De l'orbite, la Terre est une bille bleue. "
                "Aucune frontière n'est visible d'ici."),
            _ch("station", "3. La station", "station",
                ((10, 14, 40), (30, 44, 84)), (0.8, 0.16),
                "La station tourne autour de la Terre. "
                "À bord, on flotte au lieu de marcher."),
            _ch("lune", "4. Premiers pas sur la Lune", "lune",
                ((8, 8, 18), (34, 34, 48)), (0.2, 0.2),
                "Le sol lunaire est couvert de poussière grise. "
                "Chaque pas y restera des millions d'années."),
            _ch("rover", "5. Le rover explorateur", "rover",
                ((58, 66, 96), (128, 132, 148)), (0.78, 0.22),
                "Le rover avance lentement entre les rochers. "
                "Il envoie ses images vers la Terre."),
            _ch("retour", "6. Le retour", "retour",
                ((245, 150, 90), (250, 210, 160)), (0.5, 0.3),
                "La capsule traverse le ciel en brûlant. "
                "Puis les parachutes s'ouvrent, tout ralentit."),
        ]),
    "montagne": dict(
        label="Montagne — la cordée",
        skin=[(232, 184, 150), (198, 134, 92), (141, 85, 54)],
        clothes=[(210, 50, 45), (240, 160, 30), (40, 110, 190),
                 (30, 160, 120)],
        music_base=82.41,
        music_scale=[220.0, 246.94, 293.66, 329.63, 392.0, 493.88],
        chapters=[
            _ch("vallee", "1. La vallée, au matin", "vallee",
                ((170, 210, 240), (240, 245, 225)), (0.18, 0.22),
                "Au matin, la vallée est encore dans l'ombre. "
                "Le sommet, lui, brille déjà au soleil."),
            _ch("camp", "2. Le camp de base", "camp",
                ((150, 195, 235), (235, 240, 240)), (0.8, 0.18),
                "Au camp de base, on prépare les cordes. "
                "Chacun vérifie le matériel de son compagnon."),
            _ch("glacier", "3. Le glacier", "glacier",
                ((185, 220, 245), (245, 250, 252)), (0.5, 0.14),
                "Le glacier avance de quelques centimètres par jour. "
                "Ses crevasses exigent une vigilance constante."),
            _ch("arete", "4. L'arête", "arete",
                ((140, 185, 230), (225, 238, 248)), (0.85, 0.2),
                "Sur l'arête, le vide est des deux côtés. "
                "La cordée avance pas à pas, sans se presser."),
            _ch("sommet", "5. Le sommet", "sommet",
                ((110, 170, 235), (215, 235, 250)), (0.5, 0.16),
                "Au sommet, le vent souffle sans obstacle. "
                "On y reste quelques minutes, pas davantage."),
            _ch("descente", "6. La descente, le soir", "descente",
                ((240, 160, 110), (250, 215, 175)), (0.12, 0.36),
                "La descente demande autant d'attention que la montée. "
                "Le village, en bas, allume ses lumières."),
        ]),
    "maroc": dict(
        label="Maroc — artisans de la médina",
        skin=[(170, 108, 72), (141, 85, 54), (198, 134, 92),
              (110, 66, 42)],
        clothes=[(52, 92, 140), (150, 60, 52), (64, 122, 84),
                 (214, 178, 110), (120, 72, 130)],
        music_base=87.31,
        music_scale=[220.0, 233.08, 293.66, 349.23, 392.0, 466.16],
        chapters=[
            _ch("medina", "1. La médina, le matin", "medina",
                ((250, 205, 150), (252, 236, 205)), (0.82, 0.2),
                "Le matin, la médina s'éveille ruelle après ruelle. "
                "Les échoppes ouvrent une à une."),
            _ch("souk", "2. Le souk aux épices", "souk",
                ((238, 190, 135), (250, 228, 190)), (0.5, 0.16),
                "Au souk, les épices forment des cônes colorés. "
                "Chaque parfum raconte une route ancienne."),
            _ch("potier", "3. Le potier", "potier",
                ((214, 170, 128), (240, 216, 182)), (0.2, 0.18),
                "Le potier centre l'argile sur son tour. "
                "Ses mains connaissent la forme par cœur."),
            _ch("tisserand", "4. Le tisserand", "tisserand",
                ((226, 196, 158), (246, 232, 205)), (0.78, 0.18),
                "Le métier à tisser claque en rythme. "
                "Fil après fil, le motif apparaît."),
            _ch("kasbah", "5. La kasbah, au désert", "kasbah",
                ((248, 186, 120), (252, 230, 190)), (0.16, 0.3),
                "La kasbah de terre veille sur l'oasis. "
                "Ses murs gardent la fraîcheur du matin."),
            _ch("toit", "6. Le thé, sur le toit, le soir", "toit",
                ((116, 86, 140), (248, 164, 112)), (0.84, 0.4),
                "Le soir, on sert le thé sur le toit. "
                "La ville devient un tapis de lumières."),
        ]),
}


# Prompts image locale (stable-diffusion.cpp CPU, voir
# shadowx_image_voix_locale.py) : une image NOUVELLE par chapitre,
# humains/lieux propres, aucun texte/logo demandé.
IMAGE_PROMPTS = {
    ("egypte", "aube-nil"): "ancient Egypt workers in linen clothes on wooden boats on the Nile at dawn, pyramid far away, palm trees, photorealistic documentary still",
    ("egypte", "carriere"): "ancient Egyptian stonecutters carving limestone blocks in a quarry, dust in morning light, linen clothes, photorealistic documentary still",
    ("egypte", "traineau"): "ancient Egyptian workers pulling a huge stone block on a wooden sled with ropes, pyramid construction site, photorealistic documentary still",
    ("egypte", "rampe"): "ancient Egyptian teams hauling a stone block up a long earthen ramp on a pyramid, golden light, photorealistic documentary still",
    ("egypte", "scribe"): "ancient Egyptian scribe writing hieroglyphs on papyrus near artisans and copper tools, temple shade, photorealistic documentary still",
    ("egypte", "village"): "ancient Egyptian village at sunset, families sharing a meal outside mudbrick houses, nearly finished pyramid behind, photorealistic documentary still",
    ("ocean", "surface"): "ocean surface at dawn from a small boat, calm waves and golden light, photorealistic documentary still",
    ("ocean", "recif"): "coral reef with colorful fish and a diver in clear blue water, photorealistic documentary still",
    ("ocean", "tortue"): "sea turtle swimming over seagrass in sunlit ocean, photorealistic documentary still",
    ("ocean", "epave"): "old shipwreck covered in coral on the sea floor, diver light beam, photorealistic documentary still",
    ("ocean", "abysses"): "deep ocean abyss with glowing jellyfish in dark blue water, photorealistic documentary still",
    ("ocean", "remontee"): "diver ascending toward evening light at the ocean surface, bubbles, photorealistic documentary still",
    ("espace", "lancement"): "rocket launching at dawn with smoke and fire, launch tower, photorealistic documentary still",
    ("espace", "orbite"): "spacecraft in Earth orbit above blue oceans and clouds, photorealistic documentary still",
    ("espace", "station"): "astronauts inside a space station module looking at Earth through a window, photorealistic documentary still",
    ("espace", "lune"): "astronaut walking on the Moon surface, Earth in black sky, photorealistic documentary still",
    ("espace", "rover"): "lunar rover exploring grey craters and rocks, photorealistic documentary still",
    ("espace", "retour"): "space capsule descending under parachutes toward the ocean at sunset, photorealistic documentary still",
    ("montagne", "vallee"): "green alpine valley village in morning mist, high peaks behind, photorealistic documentary still",
    ("montagne", "camp"): "mountaineers base camp with colorful tents below a glacier, photorealistic documentary still",
    ("montagne", "glacier"): "climbers roped together crossing a blue glacier with crevasses, photorealistic documentary still",
    ("montagne", "arete"): "climber on a narrow snowy mountain ridge, dramatic clouds, photorealistic documentary still",
    ("montagne", "sommet"): "mountaineers reaching a snowy summit at sunrise, sea of clouds below, photorealistic documentary still",
    ("montagne", "descente"): "climbers descending a mountain slope at sunset with headlamps, photorealistic documentary still",
    ("maroc", "medina"): "Moroccan medina alley in morning light, people walking, ochre walls, photorealistic documentary still",
    ("maroc", "souk"): "Moroccan spice souk with colorful spice cones and a smiling merchant, photorealistic documentary still",
    ("maroc", "potier"): "Moroccan potter shaping clay on a pottery wheel, hands close up, workshop light, photorealistic documentary still",
    ("maroc", "tisserand"): "Moroccan weaver at a wooden loom weaving a colorful carpet, photorealistic documentary still",
    ("maroc", "kasbah"): "earthen kasbah fortress beside a palm oasis at the desert edge, photorealistic documentary still",
    ("maroc", "toit"): "Moroccan family serving mint tea on a rooftop terrace at dusk, medina lights below, photorealistic documentary still",
}


def chapter_spec(ch, seed, idx, subject="egypte"):
    subj = SUBJECTS[subject]
    rng = random.Random(hashlib.sha256(
        f"{subject}|{ch['key']}|{seed}".encode()).hexdigest())
    workers = []
    for _ in range(rng.randint(7, 11)):
        workers.append(dict(
            skin=rng.choice(subj["skin"]),
            linen=rng.choice(subj["clothes"]),
            scale=round(rng.uniform(0.85, 1.08), 3),
            phase=round(rng.uniform(0, 6.28), 3),
            female=rng.random() < 0.25))
    spec = dict(ch, subject=subject, seed=seed, index=idx,
                workers=workers,
                camera=rng.choice(["pan-droite", "pan-gauche", "zoom"]),
                palette_shift=rng.randint(-10, 10),
                pyramid_x=round(rng.uniform(0.55, 0.8), 3))
    spec["spec_hash"] = hashlib.sha256(json.dumps(
        {k: spec[k] for k in ("subject", "key", "seed", "camera",
                              "palette_shift", "pyramid_x")},
        sort_keys=True).encode()).hexdigest()
    # empreinte des PERSONNES (jamais répétées d'un seed à l'autre)
    spec["people_hash"] = hashlib.sha256(json.dumps(
        workers, sort_keys=True, default=str).encode()).hexdigest()
    return spec


# ------------------------------------------------------------------ dessin
def _lerp(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def _sky(draw, top, bottom):
    for y in range(0, H, 4):
        draw.rectangle([0, y, W, y + 4], fill=_lerp(top, bottom, y / H))


def _sun(draw, x, y, r=46):
    for rr in (r * 2.2, r * 1.55):
        draw.ellipse([x - rr, y - rr, x + rr, y + rr],
                     fill=(255, 214, 140, 46))
    draw.ellipse([x - r, y - r, x + r, y + r], fill=(255, 236, 180))


def _pyramid(draw, cx, base_y, half_w, height, tone=(214, 178, 128),
             courses=True):
    apex = (cx, base_y - height)
    draw.polygon([apex, (cx - half_w, base_y), (cx + half_w, base_y)],
                 fill=tone)
    draw.polygon([apex, (cx, base_y), (cx + half_w, base_y)],
                 fill=_lerp(tone, (120, 90, 60), 0.35))
    if courses:
        for i in range(1, 9):
            t = i / 9
            y = base_y - height * t
            draw.line([(cx - half_w * (1 - t), y),
                       (cx + half_w * (1 - t), y)],
                      fill=_lerp(tone, (90, 70, 45), 0.25), width=2)


def _palm(draw, x, base_y, hgt, sway):
    top = (x + sway, base_y - hgt)
    draw.line([(x, base_y), ((x + top[0]) / 2 + 8, base_y - hgt * 0.55),
               top], fill=(110, 82, 52), width=9)
    for a in range(-70, 81, 20):
        rad = math.radians(a - 90)
        ex = top[0] + math.cos(rad) * hgt * 0.42
        ey = top[1] + math.sin(rad) * hgt * 0.30 + hgt * 0.12
        draw.line([top, ((top[0] + ex) / 2, top[1] - hgt * 0.10),
                   (ex, ey)], fill=(62, 122, 66), width=5)


def _worker(draw, x, ground_y, s, wk, t, pose="pull", flip=1):
    """Ouvrier articulé : peau, pagne/robe de lin, posture par action."""
    s = s * 1.38
    ph = wk["phase"] + t * 4.2
    bob = math.sin(ph) * 3 * s
    lean = {"pull": 0.42, "push": -0.38, "hammer": 0.18,
            "walk": 0.08, "stand": 0.02}[pose] * flip
    hip = (x, ground_y - 62 * s + bob)
    shoulder = (hip[0] + lean * 52 * s, hip[1] - 54 * s)
    head = (shoulder[0] + lean * 18 * s, shoulder[1] - 24 * s)
    skin, linen = wk["skin"], wk["linen"]
    draw.ellipse([x - 30 * s, ground_y - 5, x + 30 * s, ground_y + 7],
                 fill=(60, 40, 20, 70))
    stride = math.sin(ph) * 26 * s
    # jambes
    for sign, st in ((1, stride), (-1, -stride)):
        foot = (x + st * flip, ground_y)
        knee = ((hip[0] + foot[0]) / 2 + 8 * s * flip,
                (hip[1] + foot[1]) / 2)
        draw.line([hip, knee, foot], fill=skin, width=max(3, int(9 * s)))
    # pagne de lin / robe
    if wk["female"]:
        draw.polygon([(shoulder[0] - 14 * s, shoulder[1]),
                      (shoulder[0] + 14 * s, shoulder[1]),
                      (hip[0] + 22 * s, ground_y - 8 * s),
                      (hip[0] - 22 * s, ground_y - 8 * s)], fill=linen)
    else:
        draw.polygon([(hip[0] - 16 * s, hip[1] - 6 * s),
                      (hip[0] + 16 * s, hip[1] - 6 * s),
                      (hip[0] + 20 * s, hip[1] + 34 * s),
                      (hip[0] - 12 * s, hip[1] + 34 * s)], fill=linen)
        draw.line([hip, shoulder], fill=skin, width=max(4, int(15 * s)))
    # bras selon pose
    if pose in ("pull", "push"):
        hand = (shoulder[0] + flip * 58 * s, shoulder[1] + 16 * s)
        draw.line([shoulder, hand], fill=skin, width=max(3, int(8 * s)))
        draw.line([(shoulder[0], shoulder[1] + 8 * s),
                   (hand[0] - flip * 6 * s, hand[1] + 12 * s)],
                  fill=_lerp(skin, (0, 0, 0), 0.15),
                  width=max(3, int(7 * s)))
    elif pose == "hammer":
        swing = math.sin(ph * 1.4) * 34 * s
        hand = (shoulder[0] + flip * (40 * s + swing),
                shoulder[1] - 26 * s + abs(swing) * 0.4)
        draw.line([shoulder, hand], fill=skin, width=max(3, int(8 * s)))
        draw.line([hand, (hand[0] + flip * 22 * s, hand[1] - 14 * s)],
                  fill=(90, 64, 40), width=max(3, int(6 * s)))
        hx = hand[0] + flip * 25 * s
        draw.ellipse([hx - 9 * s, hand[1] - 24 * s,
                      hx + 9 * s, hand[1] - 8 * s],
                     fill=(120, 118, 112))
    elif pose == "walk":
        swing = math.sin(ph) * 20 * s
        draw.line([shoulder, (shoulder[0] + swing, shoulder[1] + 44 * s)],
                  fill=skin, width=max(3, int(8 * s)))
        # panier sur la tête
        draw.polygon([(head[0] - 20 * s, head[1] - 16 * s),
                      (head[0] + 20 * s, head[1] - 16 * s),
                      (head[0] + 14 * s, head[1] - 34 * s),
                      (head[0] - 14 * s, head[1] - 34 * s)],
                     fill=(176, 138, 84))
    else:
        draw.line([shoulder, (shoulder[0] + flip * 26 * s,
                              shoulder[1] + 42 * s)],
                  fill=skin, width=max(3, int(8 * s)))
    # tête + cheveux noirs
    r = 15 * s
    draw.ellipse([head[0] - r, head[1] - r, head[0] + r, head[1] + r],
                 fill=skin)
    draw.pieslice([head[0] - r, head[1] - r - 2 * s,
                   head[0] + r, head[1] + r * 0.7],
                  start=180, end=360, fill=(24, 18, 14))
    if wk["female"]:
        draw.line([(head[0] - flip * r * 0.8, head[1]),
                   (head[0] - flip * r, shoulder[1] + 20 * s)],
                  fill=(24, 18, 14), width=max(3, int(9 * s)))


def _block(draw, x, y, w, h, tone=(222, 196, 150)):
    draw.rectangle([x, y, x + w, y + h], fill=tone,
                   outline=_lerp(tone, (80, 60, 40), 0.4), width=3)
    draw.line([(x, y + h * 0.5), (x + w, y + h * 0.5)],
              fill=_lerp(tone, (80, 60, 40), 0.2), width=2)


def _birds(draw, t, seed_off):
    for i in range(5):
        x = ((t * 26 + i * 190 + seed_off * 37) % (W + 160)) - 80
        y = 90 + i * 26 + math.sin(t * 2 + i) * 8
        flap = math.sin(t * 9 + i * 2) * 7
        draw.line([(x - 14, y + flap), (x, y), (x + 14, y + flap)],
                  fill=(60, 55, 60), width=3)


# ------------------------------------------------- scènes sujets v2
def _stars(d, seed_off, n=110):
    rng = random.Random(1000 + seed_off)
    for _ in range(n):
        x, y = rng.random() * W, rng.random() * H * 0.85
        r = rng.choice([1, 1, 2, 2, 3])
        d.ellipse([x, y, x + r, y + r], fill=(240, 244, 255))


def _fish(d, x, y, s, color, flip=1, wig=0.0):
    d.ellipse([x - 26 * s, y - 11 * s, x + 26 * s, y + 11 * s],
              fill=color)
    d.polygon([(x - flip * 24 * s, y),
               (x - flip * 44 * s, y - 14 * s + wig),
               (x - flip * 44 * s, y + 14 * s + wig)], fill=color)
    d.ellipse([x + flip * 12 * s, y - 4 * s, x + flip * 18 * s,
               y + 2 * s], fill=(20, 30, 40))


def _bubbles(d, x, y, t, n=6):
    for k in range(n):
        by = y - ((t * 46 + k * 34) % 190)
        bx = x + math.sin(t * 3 + k * 2) * 9
        r = 4 + k % 3 * 2
        d.ellipse([bx - r, by - r, bx + r, by + r],
                  outline=(220, 245, 255), width=2)


def _diver(d, x, y, s, wk, t, flip=1):
    """Plongeur horizontal : combinaison, bouteille, palmes, bulles."""
    suit, skin = wk["linen"], wk["skin"]
    kick = math.sin(t * 5 + wk["phase"]) * 16 * s
    d.line([(x - flip * 62 * s, y + kick), (x - flip * 30 * s, y),
            (x + flip * 34 * s, y)], fill=suit,
           width=max(4, int(17 * s)))
    d.polygon([(x - flip * 62 * s, y + kick),
               (x - flip * 92 * s, y + kick - 13 * s),
               (x - flip * 88 * s, y + kick + 9 * s)],
              fill=(240, 200, 50))
    d.line([(x - flip * 8 * s, y - 13 * s), (x + flip * 26 * s,
            y - 13 * s)], fill=(200, 206, 212),
           width=max(3, int(10 * s)))  # bouteille
    hx = x + flip * 48 * s
    d.ellipse([hx - 14 * s, y - 14 * s, hx + 14 * s, y + 14 * s],
              fill=skin)
    mx0, mx1 = sorted([hx - 4 * s, hx + flip * 15 * s])
    d.rectangle([mx0, y - 9 * s, mx1, y + 3 * s],
                fill=(30, 60, 80))  # masque
    _bubbles(d, hx + flip * 10 * s, y - 16 * s, t)


def _astronaut(d, x, ground_y, s, wk, t, pose="stand", flip=1):
    _worker(d, x, ground_y, s, dict(wk, female=False), t, pose=pose,
            flip=flip)
    # casque-bulle + sac dorsal (par-dessus la combinaison blanche)
    lean = {"walk": 0.08, "stand": 0.02}.get(pose, 0.05) * flip
    ss = s * 1.38
    hip_y = ground_y - 62 * ss + math.sin(wk["phase"] + t * 4.2) * 3 * ss
    sh = (x + lean * 52 * ss, hip_y - 54 * ss)
    head = (sh[0] + lean * 18 * ss, sh[1] - 24 * ss)
    r = 21 * ss
    d.ellipse([head[0] - r, head[1] - r, head[0] + r, head[1] + r],
              outline=(220, 228, 238), width=max(3, int(5 * ss)))
    bx0, bx1 = sorted([sh[0] - flip * 30 * ss, sh[0] - flip * 8 * ss])
    d.rectangle([bx0, sh[1] - 26 * ss, bx1, sh[1] + 30 * ss],
                fill=(196, 202, 212), outline=(140, 148, 160), width=2)


def _peak(d, cx, base_y, half_w, height, rock=(96, 108, 128),
          snow=True):
    apex = (cx, base_y - height)
    d.polygon([apex, (cx - half_w, base_y), (cx + half_w, base_y)],
              fill=rock)
    d.polygon([apex, (cx, base_y), (cx + half_w, base_y)],
              fill=_lerp(rock, (40, 48, 66), 0.35))
    if snow:
        t = 0.34
        y = base_y - height * (1 - t)
        d.polygon([apex, (cx - half_w * t, y), (cx - half_w * t * 0.4,
                   y - 16), (cx + half_w * t * 0.3, y + 12),
                   (cx + half_w * t, y)], fill=(250, 252, 255))


def _scene_ocean(d, spec, t, u, cam, gy):
    scene = spec["scene"]
    rng = random.Random(spec["spec_hash"][:8])
    if scene in ("surface", "remontee"):
        d.rectangle([0, gy - 120, W, H], fill=(34, 110, 150))
        for i in range(40):
            x = (rng.random() * W + t * (16 + i % 4 * 7)) % W
            y = gy - 100 + (i * 41) % 210
            d.line([(x, y), (x + 40, y)], fill=(190, 228, 240), width=3)
        bx = 330 + u * 480 + cam
        by = gy - 118
        d.polygon([(bx - 190, by), (bx + 190, by), (bx + 140, by + 56),
                   (bx - 140, by + 56)], fill=(150, 52, 44))
        d.rectangle([bx - 70, by - 84, bx + 58, by], fill=(246, 244, 238))
        d.rectangle([bx - 54, by - 70, bx + 42, by - 38],
                    fill=(60, 110, 140))
        d.line([(bx + 110, by), (bx + 110, by - 130)],
               fill=(90, 64, 40), width=6)
        d.polygon([(bx + 110, by - 130), (bx + 168, by - 30),
                   (bx + 110, by - 30)], fill=(250, 246, 236))
        for i, wk in enumerate(spec["workers"][:3]):
            _worker(d, bx - 150 + i * 62, by - 2, 0.82 * wk["scale"], wk,
                    t, pose="stand", flip=1)
        if scene == "remontee":
            for i, wk in enumerate(spec["workers"][3:6]):
                _diver(d, 240 + i * 300 + cam, gy + 30 - u * 70,
                       1.0, wk, t, flip=1)
        else:
            for i in range(6):
                _fish(d, (i * 230 + t * 40) % (W + 120) - 60,
                      gy + 30 + i * 16, 0.9,
                      [(240, 160, 60), (90, 190, 220)][i % 2])
        _birds(d, t, spec["index"])
    elif scene == "recif":
        d.rectangle([0, gy + 60, W, H], fill=(226, 206, 160))
        for i in range(9):  # coraux branchus colorés
            cx = 70 + i * 145 + cam * 0.5
            col = [(238, 110, 90), (245, 160, 70), (220, 90, 140),
                   (120, 200, 160)][i % 4]
            for b in range(5):
                a = math.radians(-90 + (b - 2) * 26)
                ex = cx + math.cos(a) * 74
                ey = gy + 66 + math.sin(a) * 74
                d.line([(cx, gy + 66), (ex, ey)], fill=col, width=11)
                d.ellipse([ex - 9, ey - 9, ex + 9, ey + 9], fill=col)
        for i in range(14):
            fx = (i * 173 + t * (34 + i % 3 * 14)) % (W + 140) - 70
            fy = 180 + (i * 67) % 300 + math.sin(t * 2 + i) * 10
            _fish(d, fx, fy, 0.75 + (i % 3) * 0.22,
                  [(250, 200, 60), (80, 170, 235), (245, 120, 80),
                   (160, 220, 120)][i % 4],
                  wig=math.sin(t * 8 + i) * 5)
        for i, wk in enumerate(spec["workers"][:2]):
            _diver(d, 330 + i * 560 + cam, 240 + i * 90, 1.05, wk, t,
                   flip=1 if i == 0 else -1)
        for i in range(7):  # rayons de lumière
            x = 120 + i * 180 + cam * 0.3
            d.polygon([(x, 0), (x + 46, 0), (x + 130, gy),
                       (x + 60, gy)], fill=(255, 255, 230, 36))
    elif scene == "tortue":
        d.rectangle([0, gy + 90, W, H], fill=(196, 196, 150))
        for i in range(10):  # algues
            x = 60 + i * 130 + cam * 0.5
            sway = math.sin(t * 1.6 + i) * 16
            d.line([(x, H), (x + sway, gy + 20), (x - sway, gy - 40)],
                   fill=(46, 140, 96), width=9)
        tx = 240 + u * 660 + cam
        ty = 330 + math.sin(t * 1.4) * 18
        for sgn in (-1, 1):  # nageoires
            flap = math.sin(t * 3.2) * 22
            d.polygon([(tx + sgn * 60, ty + 34),
                       (tx + sgn * 128, ty + 74 + flap),
                       (tx + sgn * 44, ty + 70)], fill=(84, 140, 96))
        d.ellipse([tx - 176, ty - 84, tx + 176, ty + 84],
                  fill=(96, 150, 92))
        d.ellipse([tx - 128, ty - 60, tx + 128, ty + 60],
                  fill=(128, 176, 108))
        for i in range(5):
            d.ellipse([tx - 70 + i * 34, ty - 22, tx - 44 + i * 34,
                       ty + 8], outline=(80, 128, 78), width=3)
        d.ellipse([tx + 164, ty - 30, tx + 224, ty + 30],
                  fill=(110, 164, 104))  # tête
        d.ellipse([tx + 196, ty - 14, tx + 208, ty - 2],
                  fill=(24, 36, 28))
        for i in range(8):
            _fish(d, (i * 211 + t * 30) % (W + 120) - 60,
                  150 + (i * 53) % 180, 0.7, (170, 220, 235))
        _diver(d, 300 + cam, 190, 0.95, spec["workers"][0], t, flip=1)
    elif scene == "epave":
        d.rectangle([0, gy + 40, W, H], fill=(172, 164, 128))
        hx, hy = 330 + cam * 0.4, gy + 44
        d.polygon([(hx, hy), (hx + 640, hy - 30), (hx + 580, hy + 66),
                   (hx + 60, hy + 66)], fill=(104, 88, 72))
        d.rectangle([hx + 90, hy - 118, hx + 330, hy - 24],
                    fill=(122, 104, 84))
        for i in range(5):  # hublots
            d.ellipse([hx + 120 + i * 44, hy - 92, hx + 146 + i * 44,
                       hy - 66], fill=(30, 52, 66),
                      outline=(190, 170, 120), width=3)
        d.line([(hx + 470, hy - 26), (hx + 520, hy - 220)],
               fill=(90, 74, 58), width=12)  # mât incliné
        d.line([(hx + 520, hy - 220), (hx + 640, hy - 40)],
               fill=(70, 60, 50), width=3)
        for i in range(12):
            fx = (i * 149 + t * 26) % (W + 120) - 60
            _fish(d, fx, 210 + (i * 47) % 240, 0.8,
                  [(200, 205, 210), (240, 190, 90)][i % 2])
        for i, wk in enumerate(spec["workers"][:2]):
            _diver(d, 260 + i * 700 + cam, 250 + i * 110, 1.0, wk, t,
                   flip=1 if i == 0 else -1)
            d.polygon([(260 + i * 700 + cam + (60 if i == 0 else -60),
                        244 + i * 110),
                       (260 + i * 700 + cam + (300 if i == 0 else -300),
                        200 + i * 110),
                       (260 + i * 700 + cam + (300 if i == 0 else -300),
                        320 + i * 110)], fill=(255, 246, 200, 44))
    else:  # abysses
        _stars(d, spec["index"], n=70)  # neige marine
        d.rectangle([0, gy + 80, W, H], fill=(16, 22, 40))
        for i in range(16):  # méduses bioluminescentes
            jx = (i * 173 + 60) % W + math.sin(t + i) * 14
            jy = 140 + (i * 89) % 360 + math.sin(t * 1.3 + i * 2) * 12
            col = [(120, 230, 255), (255, 140, 220), (150, 255, 190)][i % 3]
            d.pieslice([jx - 30, jy - 26, jx + 30, jy + 26], 180, 360,
                       fill=col + (190,))
            for k in range(4):
                d.line([(jx - 18 + k * 12, jy + 2),
                        (jx - 18 + k * 12 + math.sin(t * 3 + k) * 8,
                         jy + 52)], fill=col, width=3)
        # sous-marin d'exploration + projecteur
        sx, sy = 430 + u * 340 + cam, 400
        d.rounded_rectangle([sx - 130, sy - 42, sx + 130, sy + 42],
                            radius=42, fill=(238, 196, 64))
        for i in range(3):
            d.ellipse([sx - 66 + i * 56, sy - 18, sx - 30 + i * 56,
                       sy + 18], fill=(40, 80, 110),
                      outline=(120, 100, 50), width=3)
        d.polygon([(sx + 126, sy - 8), (sx + 430, sy - 90),
                   (sx + 430, sy + 110), (sx + 126, sy + 16)],
                  fill=(255, 246, 190, 52))
        _fish(d, sx + 380, sy + 60, 1.1, (90, 200, 230))


def _scene_espace(d, spec, t, u, cam, gy):
    scene = spec["scene"]
    if scene == "lancement":
        _peak(d, 130, gy + 40, 300, 190, rock=(110, 128, 110),
              snow=False)
        _peak(d, 1180, gy + 40, 330, 230, rock=(96, 116, 102),
              snow=False)
        d.rectangle([0, gy + 40, W, H], fill=(120, 140, 104))
        rx, ry = 640 + cam, gy + 40 - u * 430
        flame = 90 + math.sin(t * 31) * 26
        d.polygon([(rx - 34, ry), (rx, ry + flame + 70), (rx + 34, ry)],
                  fill=(255, 150, 60))
        d.polygon([(rx - 18, ry), (rx, ry + flame), (rx + 18, ry)],
                  fill=(255, 226, 150))
        for k in range(7):  # fumée au sol
            px = rx + (k - 3) * 66 + math.sin(t * 2 + k) * 10
            r = 34 + u * 60 + k % 3 * 12
            d.ellipse([px - r, gy + 16 - r * 0.5, px + r,
                       gy + 16 + r * 0.5], fill=(238, 240, 242, 200))
        d.polygon([(rx - 36, ry), (rx - 36, ry - 210), (rx, ry - 286),
                   (rx + 36, ry - 210), (rx + 36, ry)],
                  fill=(246, 246, 248))
        d.rectangle([rx - 36, ry - 150, rx + 36, ry - 118],
                    fill=(210, 60, 50))
        d.ellipse([rx - 15, ry - 196, rx + 15, ry - 166],
                  fill=(60, 120, 170))
        for sgn in (-1, 1):
            d.polygon([(rx + sgn * 36, ry - 70), (rx + sgn * 84, ry),
                       (rx + sgn * 36, ry)], fill=(210, 60, 50))
        d.rectangle([rx + 130, gy - 190, rx + 158, gy + 40],
                    fill=(120, 128, 140))  # tour de lancement
        for i, wk in enumerate(spec["workers"][:4]):
            _worker(d, 180 + i * 90 + cam, gy + 66, 0.85, wk, t,
                    pose="stand", flip=1)
    elif scene == "orbite":
        _stars(d, spec["index"])
        ex, ey, er = 640, 880, 560  # Terre en bas du cadre
        d.ellipse([ex - er, ey - er, ex + er, ey + er],
                  fill=(52, 120, 200))
        rng = random.Random(31)
        for _ in range(9):  # continents + nuages
            cx = ex + rng.uniform(-380, 380)
            cy = ey - er + rng.uniform(40, 300)
            d.ellipse([cx - 90, cy - 34, cx + 90, cy + 34],
                      fill=(86, 168, 96))
            d.ellipse([cx - 110, cy - 52, cx + 110, cy - 8],
                      fill=(255, 255, 255, 170))
        cx = 300 + u * 620 + cam  # capsule
        cy = 250 + math.sin(t * 0.9) * 14
        d.polygon([(cx - 66, cy + 34), (cx - 40, cy - 40),
                   (cx + 40, cy - 40), (cx + 66, cy + 34)],
                  fill=(232, 234, 238))
        d.rectangle([cx - 66, cy + 34, cx + 66, cy + 52],
                    fill=(190, 120, 60))
        d.ellipse([cx - 16, cy - 26, cx + 16, cy + 6],
                  fill=(60, 120, 170))
        for sgn in (-1, 1):  # panneaux solaires
            px0, px1 = sorted([cx + sgn * 70, cx + sgn * 196])
            d.rectangle([px0, cy - 16, px1, cy + 22],
                        fill=(38, 70, 150),
                        outline=(150, 180, 230), width=2)
    elif scene == "station":
        _stars(d, spec["index"])
        d.ellipse([-260, 560, 420, 1240], fill=(52, 120, 200))
        d.ellipse([-160, 640, 260, 800], fill=(86, 168, 96))
        sx, sy = 700 + cam, 330 + math.sin(t * 0.8) * 10
        d.line([(sx - 330, sy), (sx + 330, sy)], fill=(200, 206, 216),
               width=10)
        for sgn in (-1, 1):
            for k in range(3):
                x0 = sx + sgn * (120 + k * 74)
                d.rectangle([min(x0, x0 + sgn * 64), sy - 88,
                             max(x0, x0 + sgn * 64), sy + 88],
                            fill=(40, 76, 158),
                            outline=(150, 180, 230), width=2)
        d.rounded_rectangle([sx - 120, sy - 46, sx + 120, sy + 46],
                            radius=40, fill=(238, 240, 244))
        for i in range(4):
            d.ellipse([sx - 84 + i * 48, sy - 16, sx - 56 + i * 48,
                       sy + 12], fill=(70, 140, 190))
        d.rectangle([sx - 30, sy + 46, sx + 30, sy + 130],
                    fill=(220, 224, 230))
        # astronaute en sortie, câble de sécurité
        ax = sx + 210 + math.sin(t * 1.1) * 16
        ay = sy + 170 + math.cos(t * 0.9) * 12
        d.line([(sx + 40, sy + 60), (ax, ay - 60)],
               fill=(240, 240, 240), width=3)
        _astronaut(d, ax, ay + 90, 0.95, spec["workers"][0], t,
                   pose="stand", flip=-1)
    elif scene in ("lune", "rover"):
        _stars(d, spec["index"], n=80)
        d.ellipse([1020, 60, 1160, 200], fill=(80, 150, 220))  # Terre
        d.ellipse([1052, 92, 1128, 140], fill=(96, 180, 110))
        d.rectangle([0, gy - 40, W, H], fill=(168, 168, 174))
        rng = random.Random(9)
        for _ in range(12):  # cratères + rochers
            cx, cy = rng.random() * W, gy + rng.random() * 110
            r = rng.uniform(16, 52)
            d.ellipse([cx - r, cy - r * 0.32, cx + r, cy + r * 0.32],
                      fill=(140, 140, 148))
        _peak(d, 150, gy - 36, 300, 210, rock=(120, 120, 130),
              snow=False)
        _peak(d, 1150, gy - 36, 340, 260, rock=(108, 108, 120),
              snow=False)
        if scene == "lune":
            lx = 560 + cam
            d.polygon([(lx - 90, gy - 40), (lx - 60, gy - 190),
                       (lx + 60, gy - 190), (lx + 90, gy - 40)],
                      fill=(214, 196, 140))
            d.ellipse([lx - 22, gy - 168, lx + 22, gy - 124],
                      fill=(50, 90, 130))
            for sgn in (-1, 1):
                d.line([(lx + sgn * 70, gy - 90), (lx + sgn * 128, gy - 36)],
                       fill=(170, 170, 176), width=9)
            d.line([(lx + 210, gy - 40), (lx + 210, gy - 210)],
                   fill=(230, 230, 230), width=5)
            d.polygon([(lx + 210, gy - 210), (lx + 292, gy - 192),
                       (lx + 210, gy - 168)], fill=(210, 60, 50))
            for i, wk in enumerate(spec["workers"][:3]):
                bounce = abs(math.sin(t * 2.2 + i * 2)) * 16
                _astronaut(d, 300 + i * 300 + cam, gy + 52 - bounce,
                           1.0, wk, t, pose="walk", flip=1)
        else:
            rx = 240 + u * 640 + cam
            ry = gy + 26
            d.rectangle([rx - 110, ry - 96, rx + 110, ry - 40],
                        fill=(226, 228, 232), outline=(140, 146, 156),
                        width=3)
            d.line([(rx + 60, ry - 96), (rx + 60, ry - 190)],
                   fill=(180, 186, 196), width=8)
            d.rectangle([rx + 28, ry - 222, rx + 92, ry - 190],
                        fill=(60, 66, 78))
            d.ellipse([rx + 48, ry - 214, rx + 72, ry - 198],
                      fill=(120, 200, 240))
            for i in range(3):
                wx = rx - 84 + i * 84
                d.ellipse([wx - 30, ry - 44, wx + 30, ry + 16],
                          fill=(70, 72, 80), outline=(170, 174, 182),
                          width=4)
            d.line([(rx - 110, ry - 80), (rx - 196, ry - 150)],
                   fill=(200, 160, 80), width=7)  # bras robotique
            d.polygon([(rx + 108, ry - 84), (rx + 330, ry - 40),
                       (rx + 330, ry + 30), (rx + 108, ry - 52)],
                      fill=(255, 240, 180, 70))  # phare du rover
            _astronaut(d, rx + 250, gy + 60, 0.95, spec["workers"][0],
                       t, pose="stand", flip=-1)
    else:  # retour
        d.rectangle([0, gy + 60, W, H], fill=(44, 110, 150))
        for i in range(34):
            x = (i * 149 + t * 22) % W
            d.line([(x, gy + 84 + (i * 37) % 90),
                    (x + 42, gy + 84 + (i * 37) % 90)],
                   fill=(190, 228, 240), width=3)
        cx, cy = 640 + cam, 180 + u * 300
        for sgn, col in ((-1, (245, 245, 245)), (0, (238, 120, 60)),
                         (1, (245, 245, 245))):
            px = cx + sgn * 150
            d.pieslice([px - 96, cy - 170, px + 96, cy - 30], 180, 360,
                       fill=col)
            d.line([(px - 80, cy - 104), (cx, cy + 6)],
                   fill=(90, 90, 96), width=3)
            d.line([(px + 80, cy - 104), (cx, cy + 6)],
                   fill=(90, 90, 96), width=3)
        d.polygon([(cx - 70, cy + 58), (cx - 44, cy), (cx + 44, cy),
                   (cx + 70, cy + 58)], fill=(236, 236, 240))
        d.rectangle([cx - 70, cy + 58, cx + 70, cy + 76],
                    fill=(160, 96, 56))
        _birds(d, t, spec["index"])


def _scene_montagne(d, spec, t, u, cam, gy):
    scene = spec["scene"]
    if scene == "vallee":
        _peak(d, 880 + cam * 0.3, gy, 430, 470)
        _peak(d, 300 + cam * 0.3, gy, 340, 320, rock=(86, 116, 96))
        d.rectangle([0, gy, W, H], fill=(104, 164, 92))
        for i in range(14):  # sapins
            x = 40 + i * 92 + cam * 0.6
            h = 74 + (i % 3) * 22
            d.polygon([(x, gy + 26 - h), (x - 26, gy + 26),
                       (x + 26, gy + 26)], fill=(38, 104, 62))
            d.rectangle([x - 5, gy + 26, x + 5, gy + 42],
                        fill=(100, 72, 46))
        for i, wk in enumerate(spec["workers"][:5]):
            _worker(d, 160 + i * 210 + ((t * 30 + i * 50) % 70) + cam,
                    gy + 74, 0.95, wk, t, pose="walk", flip=1)
        _birds(d, t, spec["index"])
    elif scene == "camp":
        _peak(d, 640 + cam * 0.3, gy, 560, 520)
        d.rectangle([0, gy, W, H], fill=(238, 244, 248))
        for i in range(5):  # tentes colorées
            x = 110 + i * 240 + cam * 0.6
            col = [(230, 90, 50), (240, 180, 40), (50, 130, 200),
                   (60, 180, 120), (220, 70, 90)][i]
            d.polygon([(x, gy + 16), (x + 76, gy - 86), (x + 152, gy + 16)],
                      fill=col)
            d.polygon([(x + 52, gy + 16), (x + 76, gy - 48),
                       (x + 100, gy + 16)], fill=_lerp(col, (0, 0, 0), 0.4))
            d.line([(x + 76, gy - 86), (x + 76, gy - 120)],
                   fill=(90, 90, 96), width=3)
            d.polygon([(x + 76, gy - 120), (x + 104, gy - 112),
                       (x + 76, gy - 102)], fill=(250, 250, 250))
        for i, wk in enumerate(spec["workers"][:5]):
            _worker(d, 190 + i * 230 + cam, gy + 92, 0.95, wk, t,
                    pose="walk" if i % 2 else "stand", flip=1)
    elif scene == "glacier":
        _peak(d, 180, gy - 60, 330, 330)
        _peak(d, 1120, gy - 60, 360, 380)
        d.polygon([(0, gy - 40), (W, gy - 150), (W, H), (0, H)],
                  fill=(222, 240, 250))
        rng = random.Random(17)
        for i in range(7):  # crevasses bleues
            x = 90 + i * 175 + cam * 0.4
            y = gy + 6 + (i % 3) * 34
            d.polygon([(x, y), (x + 120, y - 14), (x + 150, y + 10),
                       (x + 30, y + 22)], fill=(70, 150, 205))
        pts = []
        for i, wk in enumerate(spec["workers"][:4]):
            x = 240 + i * 220 + u * 60 + cam
            y = gy + 62 - i * 16
            pts.append((x, y - 96))
            _worker(d, x, y, 0.98, wk, t, pose="walk", flip=1)
        d.line(pts, fill=(220, 60, 50), width=4)  # corde
    elif scene == "arete":
        _peak(d, 240, H, 520, 560, rock=(110, 122, 142))
        _peak(d, 1080, H, 560, 620, rock=(96, 110, 132))
        d.polygon([(0, 470), (430, 300), (860, 210), (W, 330),
                   (W, 430), (860, 320), (430, 410), (0, 580)],
                  fill=(244, 248, 252))  # arête neigeuse
        pts = []
        for i, wk in enumerate(spec["workers"][:4]):
            tt = 0.16 + i * 0.17 + u * 0.08
            x = tt * W + cam * 0.4
            y = 470 - tt * 190 + (30 if tt > 0.62 else 0)
            pts.append((x, y - 92))
            _worker(d, x, y, 0.92, wk, t, pose="walk", flip=1)
        d.line(pts, fill=(220, 60, 50), width=4)
        _birds(d, t, spec["index"])
    elif scene == "sommet":
        _peak(d, 640 + cam * 0.3, H, 760, 660)
        _peak(d, 90, gy + 80, 330, 300, rock=(120, 134, 154))
        _peak(d, 1200, gy + 80, 340, 330, rock=(112, 126, 148))
        fx, fy = 640 + cam * 0.3, H - 660
        d.line([(fx, fy + 8), (fx, fy - 96)], fill=(90, 90, 96), width=5)
        wave = math.sin(t * 6) * 8
        d.polygon([(fx, fy - 96), (fx + 86, fy - 80 + wave),
                   (fx, fy - 58)], fill=(220, 50, 45))
        for i, wk in enumerate(spec["workers"][:3]):
            _worker(d, fx - 120 + i * 120, fy + 96 + abs(i - 1) * 26,
                    0.95, wk, t, pose="stand", flip=1 if i < 2 else -1)
        for i in range(26):  # neige soufflée
            x = (i * 173 + t * 190) % (W + 60) - 30
            y = 90 + (i * 61) % 380
            d.ellipse([x, y, x + 5, y + 5], fill=(255, 255, 255))
    else:  # descente / village le soir
        _peak(d, 1020 + cam * 0.3, gy, 420, 430,
              rock=(120, 104, 118))
        d.rectangle([0, gy, W, H], fill=(96, 128, 84))
        for i in range(5):
            x = 50 + i * 190 + cam * 0.6
            d.rectangle([x, gy - 74, x + 138, gy + 8],
                        fill=(238, 228, 208), outline=(150, 128, 100),
                        width=3)
            d.polygon([(x - 10, gy - 74), (x + 69, gy - 128),
                       (x + 148, gy - 74)], fill=(150, 76, 58))
            flick = 0.75 + 0.25 * math.sin(t * 9 + i * 3)
            d.rectangle([x + 48, gy - 48, x + 90, gy - 12],
                        fill=_lerp((120, 80, 30), (255, 200, 100), flick))
        for i, wk in enumerate(spec["workers"][:5]):
            _worker(d, 170 + i * 215 + cam, gy + 76, 0.95, wk, t,
                    pose="walk", flip=-1)


def _arch(d, x, y, w, h, fill, outline=None):
    d.rectangle([x, y + w / 2, x + w, y + h], fill=fill,
                outline=outline, width=3 if outline else 1)
    d.pieslice([x, y, x + w, y + w], 180, 360, fill=fill,
               outline=outline, width=3 if outline else 1)


def _scene_maroc(d, spec, t, u, cam, gy):
    scene = spec["scene"]
    if scene == "medina":
        d.rectangle([0, gy - 160, W, H], fill=(196, 160, 116))
        rng = random.Random(23)
        for i in range(6):  # maisons ocre, toits plats, fenêtres
            x = i * 220 - 30 + cam * 0.5
            h = 210 + (i % 3) * 56
            tone = [(232, 204, 164), (222, 186, 140), (240, 218, 182)][i % 3]
            d.rectangle([x, gy - h, x + 196, gy + 30], fill=tone,
                        outline=(170, 138, 96), width=3)
            d.rectangle([x - 6, gy - h - 14, x + 202, gy - h],
                        fill=(186, 142, 98))
            for r in range(2):
                for c in range(2):
                    wx, wy = x + 34 + c * 92, gy - h + 40 + r * 84
                    _arch(d, wx, wy, 44, 66, (74, 104, 128),
                          outline=(150, 118, 80))
        _arch(d, 560 + cam * 0.5, gy - 150, 150, 180, (120, 84, 54),
              outline=(150, 118, 80))  # porte de la médina
        for i, wk in enumerate(spec["workers"][:6]):
            _worker(d, 120 + i * 195 + ((t * 28 + i * 46) % 64) + cam,
                    gy + 84, 0.95, wk, t, pose="walk",
                    flip=1 if i % 2 else -1)
        _palm(d, 90 + cam * 0.6, gy + 60, 250, math.sin(t * 1.2) * 6)
        _palm(d, 1200 + cam * 0.6, gy + 60, 230,
              math.sin(t * 1.1 + 2) * 6)
    elif scene == "souk":
        d.rectangle([0, 96, W, gy + 30], fill=(238, 214, 176))
        for i in range(4):  # auvents rayés
            x = 30 + i * 320 + cam * 0.4
            for k in range(6):
                col = [(190, 60, 52), (246, 240, 226)][k % 2]
                d.polygon([(x + k * 50, 150), (x + k * 50 + 50, 150),
                           (x + k * 50 + 66, 216), (x + k * 50 + 16, 216)],
                          fill=col)
        d.rectangle([0, gy + 30, W, H], fill=(198, 164, 118))
        spice = [(214, 64, 40), (240, 170, 40), (150, 90, 40),
                 (96, 150, 70), (190, 60, 110), (240, 220, 160)]
        for i in range(12):  # cônes d'épices
            x = 70 + i * 102 + cam * 0.5
            y = gy + 66 + (i % 2) * 44
            d.polygon([(x - 42, y), (x, y - 66), (x + 42, y)],
                      fill=spice[i % len(spice)])
            d.ellipse([x - 48, y - 8, x + 48, y + 14],
                      fill=(150, 112, 72))
        for i, wk in enumerate(spec["workers"][:5]):
            _worker(d, 170 + i * 240 + cam, gy + 6, 0.95, wk, t,
                    pose="stand" if i % 2 else "walk",
                    flip=1 if i % 2 else -1)
    elif scene == "potier":
        d.rectangle([0, 80, W, gy + 40], fill=(230, 204, 168))
        for i in range(4):  # étagères de poteries
            y = 170 + i * 104
            d.rectangle([60, y + 56, 1220, y + 68], fill=(150, 112, 72))
            for k in range(9):
                x = 110 + k * 128 + cam * 0.3
                col = [(196, 108, 66), (64, 120, 150), (120, 160, 90),
                       (214, 170, 90)][(i + k) % 4]
                d.polygon([(x - 26, y + 56), (x - 16, y + 8),
                           (x + 16, y + 8), (x + 26, y + 56)], fill=col)
                d.rectangle([x - 18, y - 4, x + 18, y + 10], fill=col)
        d.rectangle([0, gy + 40, W, H], fill=(190, 152, 108))
        tx = 640 + cam  # tour du potier, vase qui grandit
        d.ellipse([tx - 86, gy + 66, tx + 86, gy + 96],
                  fill=(120, 92, 62))
        grow = 0.72 + 0.28 * math.sin(u * math.pi)
        d.polygon([(tx - 44 * grow, gy + 72), (tx - 26 * grow, gy - 58),
                   (tx + 26 * grow, gy - 58), (tx + 44 * grow, gy + 72)],
                  fill=(198, 116, 72))
        d.ellipse([tx - 27 * grow, gy - 70, tx + 27 * grow, gy - 48],
                  fill=(170, 94, 58))
        _worker(d, tx - 150, gy + 96, 1.02, spec["workers"][0], t,
                pose="push", flip=1)
        for i, wk in enumerate(spec["workers"][1:4]):
            _worker(d, 180 + i * 360 + cam, gy + 96, 0.92, wk, t,
                    pose="walk", flip=1 if i % 2 else -1)
    elif scene == "tisserand":
        d.rectangle([0, 80, W, gy + 40], fill=(236, 220, 190))
        d.rectangle([0, gy + 40, W, H], fill=(196, 164, 120))
        lx = 300 + cam * 0.5  # métier à tisser + tapis à motifs
        d.rectangle([lx, 120, lx + 24, gy + 60], fill=(120, 88, 54))
        d.rectangle([lx + 560, 120, lx + 584, gy + 60],
                    fill=(120, 88, 54))
        d.rectangle([lx, 120, lx + 584, 146], fill=(120, 88, 54))
        bands = [(178, 52, 48), (240, 220, 190), (52, 92, 140),
                 (240, 170, 60), (96, 150, 90)]
        reveal = int(6 + u * 8)
        for i in range(reveal):
            y = 150 + i * 34
            d.rectangle([lx + 28, y, lx + 556, y + 30],
                        fill=bands[i % len(bands)])
            for k in range(7):
                cx = lx + 78 + k * 74
                d.polygon([(cx, y + 4), (cx + 16, y + 15), (cx, y + 26),
                           (cx - 16, y + 15)],
                          fill=bands[(i + 2) % len(bands)])
        for k in range(24):  # fils de chaîne
            x = lx + 36 + k * 23
            d.line([(x, 150 + reveal * 34), (x, gy + 44)],
                   fill=(240, 236, 224), width=2)
        _worker(d, lx + 292, gy + 104, 1.0, spec["workers"][0], t,
                pose="push", flip=1)
        for i, wk in enumerate(spec["workers"][1:4]):
            _worker(d, 140 + i * 120 + (900 if i == 2 else 0) + cam,
                    gy + 104, 0.92, wk, t, pose="stand",
                    flip=1 if i % 2 else -1)
    elif scene == "kasbah":
        _peak(d, 1140, gy, 420, 300, rock=(196, 150, 104), snow=False)
        d.rectangle([0, gy, W, H], fill=(232, 196, 140))
        kx, ky = 330 + cam * 0.4, gy + 10
        d.polygon([(kx - 260, ky), (kx - 210, ky - 300), (kx + 210, ky - 300),
                   (kx + 260, ky)], fill=(206, 164, 112))
        for tx in (kx - 250, kx + 196):  # tours crénelées
            d.rectangle([tx, ky - 380, tx + 64, ky], fill=(196, 152, 100))
            for k in range(3):
                d.polygon([(tx + k * 22, ky - 380), (tx + k * 22 + 11,
                           ky - 412), (tx + k * 22 + 22, ky - 380)],
                          fill=(196, 152, 100))
            _arch(d, tx + 16, ky - 320, 32, 52, (90, 64, 40))
        for r in range(3):
            for c in range(4):
                _arch(d, kx - 150 + c * 84, ky - 262 + r * 82, 36, 56,
                      (96, 68, 42))
        _arch(d, kx - 42, ky - 128, 84, 128, (110, 78, 48))
        for i in range(6):  # palmeraie
            _palm(d, 760 + i * 92 + cam * 0.6, gy + 44, 190 + (i % 3) * 34,
                  math.sin(t * 1.2 + i) * 6)
        for i, wk in enumerate(spec["workers"][:4]):
            _worker(d, 180 + i * 260 + ((t * 26 + i * 40) % 56) + cam,
                    gy + 88, 0.95, wk, t, pose="walk", flip=1)
    else:  # toit, le soir
        d.rectangle([0, gy - 90, W, H], fill=(150, 116, 96))
        rng = random.Random(41)
        for i in range(7):  # toits + fenêtres éclairées
            x = i * 190 - 40 + cam * 0.5
            h = 120 + (i % 3) * 46
            d.rectangle([x, gy - 90 - h + 90, x + 172, gy - 90],
                        fill=(196, 160, 128))
            for k in range(4):
                if rng.random() < 0.75:
                    flick = 0.7 + 0.3 * math.sin(t * 8 + i * 4 + k)
                    d.rectangle([x + 24 + k * 38, gy - 90 - h + 118,
                                 x + 46 + k * 38, gy - 90 - h + 150],
                                fill=_lerp((110, 70, 30), (255, 198, 96),
                                           flick))
        d.rectangle([0, gy + 30, W, H], fill=(176, 140, 104))
        tx, ty = 640 + cam, gy + 96  # table + théière + verres
        d.rectangle([tx - 170, ty - 56, tx + 170, ty - 42],
                    fill=(122, 86, 52))
        for lx in (tx - 150, tx + 134):
            d.rectangle([lx, ty - 42, lx + 16, ty + 30],
                        fill=(100, 70, 42))
        d.ellipse([tx - 34, ty - 104, tx + 34, ty - 56],
                  fill=(206, 210, 216))
        d.polygon([(tx + 30, ty - 92), (tx + 78, ty - 116),
                   (tx + 36, ty - 70)], fill=(206, 210, 216))
        for k in range(4):
            gx = tx - 130 + k * 78
            d.rectangle([gx, ty - 82, gx + 22, ty - 56],
                        fill=[(240, 170, 60), (200, 80, 70),
                              (80, 160, 190), (120, 190, 110)][k])
        for i, wk in enumerate(spec["workers"][:5]):
            _worker(d, 220 + i * 210 + cam, gy + 128, 0.95, wk, t,
                    pose="stand", flip=1 if i % 2 else -1)
        _palm(d, 80 + cam * 0.6, gy + 90, 240, math.sin(t * 1.2) * 6)


SCENE_RENDERERS = {"ocean": _scene_ocean, "espace": _scene_espace,
                   "montagne": _scene_montagne, "maroc": _scene_maroc}


def _overlay(d, spec, u, width=W, height=H, big=False,
             tag="ShadowX · pictural CPU"):
    """Titre chapitre + sous-titre exact + étiquette honnête."""
    title_f = _font(FONT_CANDIDATES, 44 if big else 40)
    sub_f = _font(FONT_SANS, 38 if big else 30)
    d.rounded_rectangle([30, 26, 30 + 26 + d.textlength(
        spec["title"], font=title_f), 26 + (66 if big else 64)],
        radius=12, fill=(20, 14, 8, 150))
    d.text((46, 36), spec["title"], font=title_f, fill=(255, 240, 210))
    tag_f = _font(FONT_SANS, 22)
    tw = d.textlength(tag, font=tag_f)
    d.rounded_rectangle([width - tw - 48, 26, width - 24, 62],
                        radius=10, fill=(0, 0, 0, 120))
    d.text((width - tw - 36, 34), tag, font=tag_f, fill=(255, 240, 210))
    sentences = [s.strip() + "." for s in
                 spec["narration"].split(".") if s.strip()]
    line = sentences[0] if u < 0.5 else sentences[-1]
    words, wrapped, cur = line.split(), [], ""
    for wd in words:
        trial = (cur + " " + wd).strip()
        if d.textlength(trial, font=sub_f) > width - 110 and cur:
            wrapped.append(cur)
            cur = wd
        else:
            cur = trial
    if cur:
        wrapped.append(cur)
    lh = 46 if big else 36
    tw = max(d.textlength(x, font=sub_f) for x in wrapped)
    box_h = 26 + lh * len(wrapped)
    d.rounded_rectangle([(width - tw) / 2 - 18, height - 16 - box_h,
                         (width + tw) / 2 + 18, height - 16], radius=10,
                        fill=(0, 0, 0, 165))
    for li, lx in enumerate(wrapped):
        d.text(((width - d.textlength(lx, font=sub_f)) / 2,
                height - 10 - box_h + li * lh), lx, font=sub_f,
               fill=(255, 255, 255))


def render_frame(spec, t, chapter_dur, overlay=True):
    """Une frame NOUVELLE du chapitre (aucun pixel externe)."""
    img = Image.new("RGB", (W, H))
    d = ImageDraw.Draw(img, "RGBA")
    u = t / max(chapter_dur, 0.01)
    cam = {"pan-droite": -30 + 60 * u, "pan-gauche": 30 - 60 * u,
           "zoom": 0}[spec["camera"]]
    _sky(d, spec["sky"][0], spec["sky"][1])
    subject = spec.get("subject", "egypte")
    if subject in SCENE_RENDERERS:
        if subject not in ("ocean", "espace") or \
                spec["scene"] in ("surface", "remontee", "lancement",
                                  "retour"):
            _sun(d, spec["sun"][0] * W + cam * 0.2, spec["sun"][1] * H)
        SCENE_RENDERERS[subject](d, spec, t, u, cam, int(H * 0.82))
        if overlay:
            _overlay(d, spec, u)
        return img
    _sun(d, spec["sun"][0] * W + cam * 0.2, spec["sun"][1] * H)
    _birds(d, t, spec["index"])
    ground_y = int(H * 0.82)
    scene = spec["scene"]
    rng = random.Random(spec["spec_hash"][:8])

    if scene == "nil":
        _pyramid(d, spec["pyramid_x"] * W + cam * 0.3, ground_y - 60,
                 260, 210, tone=(226, 192, 140))
        d.rectangle([0, ground_y - 60, W, ground_y + 10],
                    fill=(196, 164, 112))
        # Nil au premier plan, reflets animés
        d.rectangle([0, ground_y + 10, W, H], fill=(58, 128, 150))
        for i in range(46):
            x = (rng.random() * W + t * (18 + i % 5 * 6)) % W
            y = ground_y + 22 + (i * 37) % 95
            d.line([(x, y), (x + 34, y)], fill=(190, 225, 235), width=3)
        # felouque à voile blanche qui avance
        bx = 140 + u * 620 + cam
        by = ground_y + 34
        d.polygon([(bx - 95, by), (bx + 95, by), (bx + 60, by + 26),
                   (bx - 60, by + 26)], fill=(112, 78, 48))
        d.line([(bx, by), (bx, by - 150)], fill=(90, 64, 40), width=6)
        d.polygon([(bx, by - 150), (bx + 88, by - 18), (bx, by - 18)],
                  fill=(250, 246, 236))
        for i, wk in enumerate(spec["workers"][:6]):
            x = 90 + i * 185 + ((t * 34 + i * 60) % 90) + cam
            _worker(d, x, ground_y + 4, 0.95 * wk["scale"], wk, t,
                    pose="walk", flip=1)
        for px in (60, 1180):
            _palm(d, px + cam * 0.6, ground_y + 6, 240,
                  math.sin(t * 1.3 + px) * 7)
    elif scene == "carriere":
        # falaise de calcaire à gauche, grille de blocs
        d.polygon([(0, 90), (560 + cam * 0.3, 150), (620 + cam * 0.3, H),
                   (0, H)], fill=(206, 176, 130))
        for row in range(6):
            for col in range(5):
                x = 30 + col * 108 + cam * 0.3
                y = 170 + row * 82
                tone = _lerp((222, 196, 150), (150, 120, 84),
                             ((row + col) % 3) * 0.18)
                d.rectangle([x, y, x + 96, y + 70], fill=tone,
                            outline=(140, 112, 76), width=3)
        d.rectangle([0, ground_y, W, H], fill=(188, 156, 104))
        for i, wk in enumerate(spec["workers"][:7]):
            x = 640 + (i % 4) * 155 + cam
            gy = ground_y + (i // 4) * 62
            _worker(d, x, gy, 1.0 * wk["scale"], wk, t, pose="hammer",
                    flip=-1)
            if i % 3 == 0:  # poussière
                for k in range(4):
                    px = x - 60 - k * 22 + math.sin(t * 3 + k) * 8
                    py = gy - 30 - k * 16 - (t * 12 + k * 9) % 34
                    d.ellipse([px, py, px + 20, py + 13],
                              fill=(232, 214, 182, 120))
        _block(d, 980 + cam, ground_y - 66, 190, 66)
        _block(d, 1010 + cam, ground_y - 124, 150, 58)
    elif scene == "traineau":
        _pyramid(d, spec["pyramid_x"] * W + cam * 0.3, ground_y,
                 330, 280)
        d.rectangle([0, ground_y, W, H], fill=(198, 166, 110))
        # sol mouillé qui brille devant le traîneau
        d.polygon([(60, ground_y + 18), (760, ground_y + 18),
                   (820, H), (0, H)], fill=(120, 150, 158))
        advance = u * 90
        bx, by = 760 + advance + cam, ground_y - 128
        _block(d, bx, by, 300, 118, tone=(228, 202, 156))
        d.polygon([(bx - 26, by + 118), (bx + 330, by + 118),
                   (bx + 300, by + 140), (bx, by + 140)],
                  fill=(122, 86, 52))
        # cordes + équipes qui tirent
        for row in range(2):
            gy = ground_y + 6 + row * 58
            for i, wk in enumerate(spec["workers"][row * 4:row * 4 + 4]):
                x = 150 + i * 140 + advance + cam
                hand_y = gy - 96 * wk["scale"]
                d.line([(x + 58, hand_y), (bx - 10, by + 92 + row * 22)],
                       fill=(96, 72, 44), width=4)
                _worker(d, x, gy, 1.02 * wk["scale"], wk, t,
                        pose="pull", flip=1)
        # contremaître qui donne le rythme
        wk = spec["workers"][0]
        _worker(d, 700 + advance + cam, ground_y - 6, 1.1, wk, t,
                pose="stand", flip=-1)
    elif scene == "rampe":
        # pyramide en construction, rampe diagonale, bloc qui monte
        base_y = H - 40
        apex = (880 + cam * 0.3, 120)
        d.polygon([apex, (300 + cam * 0.3, base_y), (1240, base_y)],
                  fill=(216, 182, 130))
        for i in range(1, 10):
            tt = i / 10
            y = base_y - (base_y - 120) * tt
            xl = 300 + (880 - 300) * tt + cam * 0.3
            d.line([(xl, y), (1240 - (1240 - 880) * tt, y)],
                   fill=(160, 128, 88), width=3)
        d.rectangle([0, base_y, W, H], fill=(188, 156, 104))
        # rampe de terre
        ramp_top = (760 + cam * 0.3, 300)
        d.polygon([(60, base_y), ramp_top, (ramp_top[0] + 90, 330),
                   (240, base_y)], fill=(172, 138, 96))
        # bloc qui monte lentement le long de la rampe
        bu = 0.15 + u * 0.62
        bx = 130 + (ramp_top[0] - 130) * bu + cam * 0.3
        by = base_y - 96 - (base_y - 96 - 268) * bu
        _block(d, bx, by, 150, 84, tone=(230, 205, 160))
        for i, wk in enumerate(spec["workers"][:6]):
            tt = max(0.04, bu - 0.10 - i * 0.055)
            x = 130 + (ramp_top[0] - 130) * tt + cam * 0.3
            gy = base_y - (base_y - 300) * tt + 26
            _worker(d, x, gy, 0.92 * wk["scale"], wk, t, pose="push",
                    flip=1)
        for i, wk in enumerate(spec["workers"][6:9]):
            _worker(d, 120 + i * 120 + cam, base_y + 6, 0.95, wk, t,
                    pose="walk", flip=1)
    elif scene == "scribe":
        # mur de temple + colonnes + glyphes abstraits (aucun texte réel)
        d.rectangle([0, 70, W, ground_y], fill=(226, 202, 162))
        for cx in (120, 420, 860, 1160):
            d.rectangle([cx + cam * 0.3 - 34, 70, cx + cam * 0.3 + 34,
                          ground_y], fill=(206, 176, 128),
                        outline=(150, 120, 82), width=3)
            d.rectangle([cx + cam * 0.3 - 48, 70, cx + cam * 0.3 + 48,
                          112], fill=(186, 92, 62))
        grng = random.Random(7)
        for row in range(4):
            for col in range(12):
                x = 190 + col * 78 + cam * 0.3
                y = 150 + row * 96
                kind = grng.randint(0, 3)
                colr = [(176, 92, 62), (52, 110, 128), (190, 150, 60),
                        (90, 90, 90)][kind]
                if kind == 0:
                    d.ellipse([x, y, x + 34, y + 34], outline=colr,
                              width=4)
                elif kind == 1:
                    d.polygon([(x, y + 34), (x + 17, y), (x + 34, y + 34)],
                              outline=colr, width=4)
                elif kind == 2:
                    d.line([(x, y + 17), (x + 34, y + 17)], fill=colr,
                           width=4)
                    d.line([(x + 17, y), (x + 17, y + 34)], fill=colr,
                           width=4)
                else:
                    d.arc([x, y, x + 34, y + 34], 0, 270, fill=colr,
                          width=4)
        d.rectangle([0, ground_y, W, H], fill=(196, 164, 112))
        # table du scribe + papyrus
        tx = 520 + cam
        d.rectangle([tx, ground_y - 74, tx + 260, ground_y - 60],
                    fill=(122, 86, 52))
        d.rectangle([tx + 30, ground_y - 92, tx + 200, ground_y - 74],
                    fill=(246, 238, 214))
        for lx in (tx + 16, tx + 228):
            d.rectangle([lx, ground_y - 60, lx + 14, ground_y],
                        fill=(100, 70, 42))
        wk = dict(spec["workers"][0], female=False)
        _worker(d, tx - 60, ground_y, 1.05, wk, t, pose="stand", flip=1)
        for i, wk2 in enumerate(spec["workers"][1:6]):
            x = 130 + i * 210 + cam
            if abs(x - tx) < 190:
                x += 320
            _worker(d, x, ground_y + 44, 0.98 * wk2["scale"], wk2, t,
                    pose="hammer" if i % 2 else "walk",
                    flip=1 if i % 2 else -1)
    else:  # village le soir
        _pyramid(d, spec["pyramid_x"] * W + cam * 0.3, ground_y - 30,
                 300, 300, tone=(196, 158, 118))
        d.rectangle([0, ground_y - 30, W, H], fill=(150, 116, 86))
        for i in range(5):
            hx = 40 + i * 240 + cam * 0.6
            hy = ground_y - 30
            d.rectangle([hx, hy - 108, hx + 176, hy],
                        fill=(222, 196, 156), outline=(150, 120, 82),
                        width=3)
            d.rectangle([hx - 8, hy - 126, hx + 184, hy - 108],
                        fill=(170, 128, 88))
            # fenêtre éclairée par le feu
            flick = 0.75 + 0.25 * math.sin(t * 11 + i * 3)
            d.rectangle([hx + 62, hy - 78, hx + 112, hy - 30],
                        fill=_lerp((120, 70, 30), (255, 190, 90), flick))
        # feu de cuisson + fumée
        fx, fy = 640 + cam, ground_y + 66
        for k in range(6):
            sy = fy - 30 - ((t * 26 + k * 30) % 150)
            sx = fx + math.sin(t * 2 + k) * 16 + (fy - sy) * 0.18
            r = 13 + (fy - sy) * 0.10
            d.ellipse([sx - r, sy - r * 0.7, sx + r, sy + r * 0.7],
                      fill=(210, 205, 210, 90))
        flame = 26 + math.sin(t * 13) * 7
        d.polygon([(fx - 22, fy), (fx, fy - flame * 2), (fx + 22, fy)],
                  fill=(255, 150, 60))
        d.polygon([(fx - 11, fy), (fx, fy - flame * 1.3), (fx + 11, fy)],
                  fill=(255, 220, 130))
        for i, wk in enumerate(spec["workers"][:8]):
            x = 110 + i * 145 + cam
            pose = "stand" if i % 3 else "walk"
            _worker(d, x, ground_y + 74, 0.98 * wk["scale"], wk, t,
                    pose=pose, flip=1 if i % 2 else -1)
        _palm(d, 90 + cam * 0.6, ground_y + 40, 260,
              math.sin(t * 1.2) * 6)
        _palm(d, 1200 + cam * 0.6, ground_y + 40, 230,
              math.sin(t * 1.1 + 2) * 6)

    if overlay:
        _overlay(d, spec, u)
    return img


def render_frame_format(spec, t, chapter_dur, fmt="paysage"):
    """Paysage 1280x720, ou vertical 9:16 720x1280 : scène ENTIÈRE
    (aucune personne recadrée), fond = palette du chapitre assombrie,
    titre en haut, sous-titres grands en bas, points de progression."""
    if FORMATS[fmt] == (W, H):
        return render_frame(spec, t, chapter_dur)
    vw, vh = FORMATS[fmt]
    u = t / max(chapter_dur, 0.01)
    base = render_frame(spec, t, chapter_dur, overlay=False)
    # fond plein cadre = scène agrandie floutée assombrie (aucun vide)
    bg = base.resize((int(vh * W / H), vh)).crop(
        ((int(vh * W / H) - vw) // 2, 0,
         (int(vh * W / H) - vw) // 2 + vw, vh))
    # flou sur image réduite puis agrandie : même rendu, ~10x plus vite
    img = bg.resize((180, 320)).filter(
        ImageFilter.GaussianBlur(7)).resize((vw, vh)).point(
        lambda v: int(v * 0.52))
    d = ImageDraw.Draw(img, "RGBA")
    scene_h = int(vw * H / W)
    y0 = 250
    img.paste(base.resize((vw, scene_h)), (0, y0))
    d.rectangle([0, y0, vw, y0 + 4], fill=(255, 240, 210))
    d.rectangle([0, y0 + scene_h - 4, vw, y0 + scene_h],
                fill=(255, 240, 210))
    # titre sujet + chapitre dans la bande haute
    subj_f = _font(FONT_SANS, 27)
    label = SUBJECTS[spec.get("subject", "egypte")]["label"]
    d.text(((vw - d.textlength(label, font=subj_f)) / 2, 44), label,
           font=subj_f, fill=(255, 240, 210))
    title_f = _font(FONT_CANDIDATES, 42)
    d.text(((vw - d.textlength(spec["title"], font=title_f)) / 2, 96),
           spec["title"], font=title_f, fill=(255, 255, 255))
    # points de progression des chapitres
    n = len(SUBJECTS[spec.get("subject", "egypte")]["chapters"])
    for i in range(n):
        cx = vw / 2 + (i - (n - 1) / 2) * 34
        col = (255, 214, 120) if i == spec["index"] else (255, 255, 255, 110)
        d.ellipse([cx - 8, 162, cx + 8, 178], fill=col)
    # sous-titre grand dans la bande basse (même texte exact)
    sentences = [x.strip() + "." for x in
                 spec["narration"].split(".") if x.strip()]
    line = sentences[0] if u < 0.5 else sentences[-1]
    sub_f = _font(FONT_SANS, 40)
    words, wrapped, cur = line.split(), [], ""
    for wd in words:
        trial = (cur + " " + wd).strip()
        if d.textlength(trial, font=sub_f) > vw - 90 and cur:
            wrapped.append(cur); cur = wd
        else:
            cur = trial
    if cur:
        wrapped.append(cur)
    ty = y0 + scene_h + 110
    for lx in wrapped:
        d.text(((vw - d.textlength(lx, font=sub_f)) / 2, ty), lx,
               font=sub_f, fill=(255, 255, 255))
        ty += 52
    tag = "ShadowX · animation picturale CPU · non photoréaliste"
    tag_f = _font(FONT_SANS, 23)
    d.text(((vw - d.textlength(tag, font=tag_f)) / 2, vh - 64), tag,
           font=tag_f, fill=(255, 240, 210, 200))
    return img


def render_image_frame(spec, base_img, t, chapter_dur, fmt="paysage"):
    """Image locale NOUVELLE du chapitre animée par caméra lente
    (zoom + panoramique, aucun recadrage d'un ancien clip : la source
    est l'image générée pour CE chapitre), titre + sous-titres exacts."""
    u = t / max(chapter_dur, 0.01)
    # zoom lent 1,00 -> 1,12, panoramique selon caméra du chapitre
    zoom = 1.0 + 0.12 * u
    bw, bh = base_img.size
    cw, chh = int(bw / zoom), int(bh / zoom)
    pan = {"pan-droite": u, "pan-gauche": 1 - u, "zoom": 0.5}[spec["camera"]]
    x0 = int((bw - cw) * pan)
    y0 = int((bh - chh) * 0.5)
    frame = base_img.crop((x0, y0, x0 + cw, y0 + chh)).resize((W, H))
    if FORMATS[fmt] == (W, H):
        d = ImageDraw.Draw(frame, "RGBA")
        _overlay(d, spec, u, tag="ShadowX · image locale CPU")
        return frame
    vw, vh = FORMATS[fmt]
    bg = frame.resize((int(vh * W / H), vh)).crop(
        ((int(vh * W / H) - vw) // 2, 0,
         (int(vh * W / H) - vw) // 2 + vw, vh))
    img = bg.resize((180, 320)).filter(
        ImageFilter.GaussianBlur(7)).resize((vw, vh)).point(
        lambda v: int(v * 0.52))
    scene_h = int(vw * H / W)
    img.paste(frame.resize((vw, scene_h)), (0, 250))
    d = ImageDraw.Draw(img, "RGBA")
    title_f = _font(FONT_CANDIDATES, 42)
    d.text(((vw - d.textlength(spec["title"], font=title_f)) / 2, 96),
           spec["title"], font=title_f, fill=(255, 255, 255))
    sentences = [x.strip() + "." for x in
                 spec["narration"].split(".") if x.strip()]
    line = sentences[0] if u < 0.5 else sentences[-1]
    sub_f = _font(FONT_SANS, 40)
    words, wrapped, cur = line.split(), [], ""
    for wd in words:
        trial = (cur + " " + wd).strip()
        if d.textlength(trial, font=sub_f) > vw - 90 and cur:
            wrapped.append(cur); cur = wd
        else:
            cur = trial
    if cur:
        wrapped.append(cur)
    ty = 250 + scene_h + 110
    for lx in wrapped:
        d.text(((vw - d.textlength(lx, font=sub_f)) / 2, ty), lx,
               font=sub_f, fill=(255, 255, 255))
        ty += 52
    tag = "ShadowX · image locale CPU · animée"
    tag_f = _font(FONT_SANS, 23)
    d.text(((vw - d.textlength(tag, font=tag_f)) / 2, vh - 64), tag,
           font=tag_f, fill=(255, 240, 210, 200))
    return img


# ------------------------------------------------------------------ QC
def dhash(img):
    g = img.convert("L").resize((9, 8))
    px = list(g.getdata())
    bits = 0
    for r in range(8):
        for c in range(8):
            bits = (bits << 1) | (1 if px[r * 9 + c] > px[r * 9 + c + 1]
                                  else 0)
    return bits


def novelty_qc(specs, chapter_dur):
    """Refus si deux chapitres se ressemblent (répétition déguisée)."""
    hashes = [dhash(render_frame(s, chapter_dur / 2, chapter_dur))
              for s in specs]
    pairs = []
    for i in range(len(hashes)):
        for j in range(i + 1, len(hashes)):
            dist = bin(hashes[i] ^ hashes[j]).count("1")
            pairs.append(dict(a=specs[i]["key"], b=specs[j]["key"],
                              distance=dist))
    min_dist = min(p["distance"] for p in pairs) if pairs else 64
    return dict(ok=min_dist >= MIN_DHASH_DISTANCE,
                min_distance=min_dist, threshold=MIN_DHASH_DISTANCE,
                pairs=pairs,
                chapter_hashes=[f"{h:016x}" for h in hashes])


# ------------------------------------------------------------------ audio
def detect_local_tts():
    """Moteur TTS LOCAL gratuit déjà présent ? (pas d'installation,
    pas de service en ligne : edge-tts/Muse TTS ne sont pas autonomes)."""
    try:
        import shadowx_image_voix_locale as ivl
        binary, voice = ivl.find_voice_engine()
        if binary and voice:
            return f"piper local ({voice.name})"
    except Exception:
        pass
    # Piper seul ne suffit pas : sans modèle voix .onnx il ne parle pas
    # (constaté VPS 28 déc. 2026 : binaire présent, voix absente).
    for cmd in ("espeak-ng", "espeak", "festival", "flite", "mimic3"):
        if shutil.which(cmd):
            return cmd
    return None


def synth_audio(duration, path, subject="egypte", seed=1):
    """Ambiance synthétisée stéréo, base+gamme propres au sujet,
    graine propre au seed. Aucun échantillon externe."""
    subj = SUBJECTS[subject]
    base = subj["music_base"]
    sr = 48000
    n = int(duration * sr)
    t = np.arange(n) / sr
    left = 0.10 * np.sin(2 * np.pi * base * t) \
        + 0.05 * np.sin(2 * np.pi * base * 1.5 * t + 0.6)
    right = 0.10 * np.sin(2 * np.pi * base * t + 0.4) \
        + 0.05 * np.sin(2 * np.pi * base * 2 * t)
    rng = np.random.RandomState(
        int(hashlib.sha256(f"{subject}|{seed}".encode()).hexdigest()[:8],
            16) % 2**31)
    scale = subj["music_scale"]
    note_t = 1.2
    while note_t < duration - 2:
        f = scale[rng.randint(len(scale))]
        start = int(note_t * sr)
        ln = int(1.8 * sr)
        env = np.exp(-np.arange(ln) / (0.45 * sr))
        tone = np.sin(2 * np.pi * f * np.arange(ln) / sr) * env * 0.16
        tone += np.sin(2 * np.pi * f * 2 * np.arange(ln) / sr) * env * 0.05
        pan = rng.uniform(0.25, 0.75)
        end = min(n, start + ln)
        left[start:end] += tone[:end - start] * (1 - pan)
        right[start:end] += tone[:end - start] * pan
        note_t += rng.uniform(1.6, 3.2)
    wind = np.convolve(rng.randn(n), np.ones(4000) / 4000,
                       mode="same") * 0.55
    left += wind * 0.05
    right += np.roll(wind, 9000) * 0.05
    fade = int(1.5 * sr)
    ramp = np.linspace(0, 1, fade)
    for ch in (left, right):
        ch[:fade] *= ramp
        ch[-fade:] *= ramp[::-1]
    stereo = np.stack([left, right], axis=1)
    stereo = np.clip(stereo / max(0.001, np.abs(stereo).max()) * 0.72,
                     -1, 1)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes((stereo * 32767).astype(np.int16).tobytes())


# ------------------------------------------------------------------ build
def _registry():
    if REGISTRY.exists():
        return json.loads(REGISTRY.read_text())
    return {}


def _build_impl(subject="egypte", seed=1, duration=90, out=None,
                force=False, fmt="paysage", image="pictural",
                voix="aucune", image_steps=None):
    if subject not in SUBJECTS:
        raise ValueError(f"sujet non supporté: {subject} "
                         f"(sujets: {', '.join(SUBJECTS)})")
    if fmt not in FORMATS:
        raise ValueError(f"format non supporté: {fmt} "
                         f"(formats: {', '.join(FORMATS)})")
    if image not in ("pictural", "locale"):
        raise ValueError(f"image non supportée: {image} (pictural|locale)")
    if voix not in ("aucune", "locale"):
        raise ValueError(f"voix non supportée: {voix} (aucune|locale)")
    fmt_name = "vertical" if FORMATS[fmt] == (720, 1280) else "paysage"
    out_w, out_h = FORMATS[fmt]
    reg = _registry()
    key = f"{subject}|{seed}|{duration}|{fmt_name}"
    if image != "pictural" or voix != "aucune":
        key += f"|img-{image}|voix-{voix}"
    legacy = f"{subject}|{seed}|{duration}"
    if (key in reg or (fmt_name == "paysage" and image == "pictural"
                       and voix == "aucune" and legacy in reg)) \
            and not force:
        raise RuntimeError(
            f"doublon refusé: {key} déjà fabriqué — change de seed")
    chapters = SUBJECTS[subject]["chapters"]
    # Raisonnement logique maximum AVANT tout rendu : contradictions,
    # anachronismes, chaîne causale, heure/progression monotones.
    # NO-GO = aucun pixel fabriqué (shadowx_raisonnement.py).
    import shadowx_raisonnement as raisonnement
    logic = raisonnement.evaluate_subject(subject, chapters)
    if logic["verdict"] != "GO":
        raise RuntimeError(
            "raisonnement logique NO-GO (score "
            f"{logic['score']}/100) : "
            + " ; ".join(f"[{d.get('chapter', '?')}] "
                         f"{d['message']} -> {d['fix']}"
                         for d in logic["defects"]))
    specs = [chapter_spec(ch, seed, i, subject)
             for i, ch in enumerate(chapters)]
    chapter_dur = duration / len(specs)
    chapter_images = []
    image_infos = []
    if image == "locale":
        # une image NOUVELLE par chapitre, générée localement (CPU),
        # jamais un ancien clip recadré ; QC nouveauté sur ces images
        import shadowx_image_voix_locale as ivl
        img_dir = ROOT / "exports" / "documentaire-autonome" / \
            f"images-{subject}-seed{seed}"
        for i, s in enumerate(specs):
            prompt = IMAGE_PROMPTS.get(
                (subject, s["key"]),
                f"{SUBJECTS[subject]['label']}, {s['title']}, "
                "photorealistic documentary still, natural light")
            p = img_dir / f"{i + 1:02d}-{s['key']}.png"
            info = ivl.generate_image(
                prompt, p, seed=int(seed) * 100 + i,
                width=640, height=384, steps=image_steps)
            image_infos.append(info)
            chapter_images.append(Image.open(p).convert("RGB"))
        hashes = [dhash(im) for im in chapter_images]
        pairs = [dict(a=specs[i]["key"], b=specs[j]["key"],
                      distance=bin(hashes[i] ^ hashes[j]).count("1"))
                 for i in range(len(hashes))
                 for j in range(i + 1, len(hashes))]
        min_dist = min(p["distance"] for p in pairs) if pairs else 64
        qc = dict(ok=min_dist >= MIN_DHASH_DISTANCE,
                  min_distance=min_dist, threshold=MIN_DHASH_DISTANCE,
                  pairs=pairs,
                  chapter_hashes=[f"{h:016x}" for h in hashes],
                  source="images locales générées")
    else:
        qc = novelty_qc(specs, chapter_dur)
    if not qc["ok"]:
        raise RuntimeError(
            f"QC nouveauté NO-GO: distance min {qc['min_distance']} "
            f"< {MIN_DHASH_DISTANCE} — chapitres trop semblables, refus")
    # anti-doublon vs registre : personnes jamais répétées, frame
    # quasi identique à un chapitre déjà fabriqué = refus
    people = {s["people_hash"] for s in specs}
    cross_min = None
    for old_key, old in reg.items():
        if image == "pictural" and \
                people & set(old.get("people_hashes", [])):
            raise RuntimeError(
                f"doublon refusé: personnages déjà fabriqués ({old_key})")
        for h in old.get("chapter_hashes", []):
            for nh in qc["chapter_hashes"]:
                dist = bin(int(h, 16) ^ int(nh, 16)).count("1")
                cross_min = dist if cross_min is None else \
                    min(cross_min, dist)
    if cross_min is not None and cross_min <= 2:
        raise RuntimeError(
            f"doublon refusé: chapitre quasi identique à un ancien "
            f"(distance dHash {cross_min}) — change de seed/sujet")
    out_dir = ROOT / "exports" / "documentaire-autonome"
    out_dir.mkdir(parents=True, exist_ok=True)
    suffix = "-vertical" if fmt_name == "vertical" else ""
    out = Path(out) if out else out_dir / \
        f"documentaire-{subject}-autonome-seed{seed}{suffix}.mp4"
    wav = out.with_suffix(".wav")
    synth_audio(duration, wav, subject, seed)
    # SRT exact
    srt = out.with_suffix(".srt")
    lines = []
    for i, s in enumerate(specs):
        sentences = [x.strip() + "." for x in
                     s["narration"].split(".") if x.strip()]
        for k, sent in enumerate(sentences):
            a = i * chapter_dur + k * chapter_dur / len(sentences)
            b = i * chapter_dur + (k + 1) * chapter_dur / len(sentences)
            def ts(v):
                return (f"{int(v // 3600):02d}:{int(v // 60) % 60:02d}:"
                        f"{int(v) % 60:02d},{int(v % 1 * 1000):03d}")
            lines += [str(len(lines) // 4 + 1), f"{ts(a)} --> {ts(b)}",
                      sent, ""]
    srt.write_text("\n".join(lines), encoding="utf-8")
    # voix locale : un segment par chapitre, texte EXACT des
    # sous-titres, calé au début du chapitre, musique baissée dessous
    voice_files = []
    voice_infos = []
    if voix == "locale":
        import shadowx_image_voix_locale as ivl
        vdir = out.parent / f"voix-{subject}-seed{seed}"
        for i, s in enumerate(specs):
            vp = vdir / f"{i + 1:02d}-{s['key']}.wav"
            info = ivl.synth_voice(s["narration"], vp)
            # si la voix dépasse le chapitre, re-synthèse plus rapide
            for _ in range(2):
                pr = subprocess.run(
                    ["ffprobe", "-v", "error", "-show_entries",
                     "format=duration", "-of", "csv=p=0", str(vp)],
                    capture_output=True, text=True)
                vdur = float(pr.stdout.strip() or 0)
                if vdur <= chapter_dur - 0.8:
                    break
                info = ivl.synth_voice(
                    s["narration"], vp,
                    length_scale=max(0.55, (chapter_dur - 0.8) / vdur))
            info["chapter"] = s["key"]
            info["start_s"] = round(i * chapter_dur + 0.4, 2)
            voice_infos.append(info)
            voice_files.append(vp)
    # rendu image par image -> ffmpeg, loudnorm -14 LUFS
    total_frames = int(duration * FPS)
    cmd = ["ffmpeg", "-y", "-v", "error",
           "-f", "rawvideo", "-pix_fmt", "rgb24",
           "-s", f"{out_w}x{out_h}", "-r", str(FPS), "-i", "-",
           "-i", str(wav)]
    for vp in voice_files:
        cmd += ["-i", str(vp)]
    if voice_files:
        parts = ["[1:a]volume=0.30[music]"]
        labels = ["[music]"]
        for i in range(len(voice_files)):
            delay = int((i * chapter_dur + 0.4) * 1000)
            parts.append(f"[{i + 2}:a]aresample=48000,"
                         f"adelay={delay}|{delay}[v{i}]")
            labels.append(f"[v{i}]")
        parts.append("".join(labels) +
                     f"amix=inputs={len(labels)}:normalize=0,"
                     "loudnorm=I=-14:TP=-1.5:LRA=11[aout]")
        cmd += ["-filter_complex", ";".join(parts),
                "-map", "0:v", "-map", "[aout]"]
    else:
        cmd += ["-filter:a", "loudnorm=I=-14:TP=-1.5:LRA=11"]
    cmd += ["-c:v", "libx264", "-preset", "medium", "-crf", "19",
            "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k",
            "-ar", "48000", "-shortest", str(out)]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    try:
        for f in range(total_frames):
            t_global = f / FPS
            idx = min(len(specs) - 1, int(t_global // chapter_dur))
            t_local = t_global - idx * chapter_dur
            if chapter_images:
                frame = render_image_frame(specs[idx],
                                           chapter_images[idx],
                                           t_local, chapter_dur, fmt)
            else:
                frame = render_frame_format(specs[idx], t_local,
                                            chapter_dur, fmt)
            proc.stdin.write(frame.tobytes())
    finally:
        proc.stdin.close()
        proc.wait()
    if proc.returncode != 0 or not out.exists():
        raise RuntimeError("échec encodage ffmpeg")
    probe = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries",
         "format=duration,size", "-show_entries",
         "stream=codec_type,width,height", "-of", "json", str(out)],
        capture_output=True, text=True)
    info = json.loads(probe.stdout)
    sha = hashlib.sha256(out.read_bytes()).hexdigest()
    tts = detect_local_tts()
    reg[key] = dict(file=str(out), sha256=sha,
                    chapter_hashes=qc["chapter_hashes"],
                    people_hashes=sorted(people))
    REGISTRY.parent.mkdir(parents=True, exist_ok=True)
    REGISTRY.write_text(json.dumps(reg, indent=2))
    return dict(ok=True, file=str(out), srt=str(srt), sha256=sha,
                subject=subject, format=fmt_name,
                width=out_w, height=out_h,
                duration=float(info["format"]["duration"]),
                size=int(info["format"]["size"]),
                chapters=[s["key"] for s in specs],
                novelty_qc=qc, cross_registry_min_distance=cross_min,
                raisonnement=dict(verdict=logic["verdict"],
                                  score=logic["score"],
                                  warnings=logic["warnings"],
                                  etat_final=logic["etat_final"]),
                voice=dict(local_tts=tts, mode=voix,
                           segments=voice_infos,
                           narration=("voix locale Piper, texte exact "
                                      "des sous-titres" if voix == "locale"
                                      else "sous-titres exacts + musique "
                                      "synthétisée")),
                image=dict(mode=image, chapters=image_infos,
                           label=("images générées locales animées, "
                                  "pas clips natifs" if image == "locale"
                                  else "animation picturale CPU")),
                engine="shadowx-documentaire-autonome-3",
                style=("image locale CPU animée + voix locale"
                       if image == "locale" or voix == "locale"
                       else "animation picturale CPU, non photoréaliste"),
                external_pixels=0, paid=False, published=False)


def build(subject="egypte", seed=1, duration=90, out=None,
          force=False, fmt="paysage", image="pictural",
          voix="aucune", image_steps=None):
    """Fabrique puis apprend du résultat, succès comme échec.

    L'auto-apprentissage met à jour scores/leçons/prochain seed pour
    la génération suivante. Il ne doit jamais masquer ni remplacer le
    résultat du rendu : en cas d'erreur d'apprentissage, elle est
    rapportée dans le résultat, pas avalée en silence.
    """
    started = time.monotonic()
    context = {"subject": subject, "seed": seed, "duration": duration,
               "format": fmt, "image": image, "voix": voix,
               "provider": "local-cpu"}
    # Registre isolé (tests) = apprentissage isolé au même endroit.
    learn_dir = None if REGISTRY.parent == ROOT / "data" else \
        REGISTRY.parent / "auto-apprentissage"
    try:
        result = _build_impl(subject, seed, duration, out, force, fmt,
                             image=image, voix=voix,
                             image_steps=image_steps)
    except Exception as exc:
        try:
            import shadowx_auto_apprentissage as apprentissage
            apprentissage.observe_generation(
                "documentaire-autonome", {"ok": False},
                {**context, "error": str(exc)},
                elapsed_s=time.monotonic() - started,
                state_dir=learn_dir)
        except Exception:
            pass  # l'erreur de rendu d'origine reste la vérité
        raise
    try:
        import shadowx_auto_apprentissage as apprentissage
        learned = apprentissage.observe_generation(
            "documentaire-autonome", result, context,
            elapsed_s=time.monotonic() - started, state_dir=learn_dir)
        learned["recommandation_suivante"] = apprentissage.recommend(
            {"subject": subject, "format": result.get("format"),
             "image": image, "voix": voix},
            candidates={"subject": list(SUBJECTS),
                        "format": ["paysage", "vertical"],
                        "image": ["pictural", "locale"],
                        "voix": ["aucune", "locale"]},
            seed=seed, state_dir=learn_dir)
        result["auto_apprentissage"] = learned
    except Exception as exc:
        result["auto_apprentissage"] = {
            "ok": False, "learned": False,
            "error": f"{type(exc).__name__}: {exc}"}
    return result


def doctor():
    tts = detect_local_tts()
    try:
        import shadowx_image_voix_locale as ivl
        image_voix = ivl.doctor()
    except Exception as e:  # jamais masquer: rapporté tel quel
        image_voix = dict(ok=False, error=str(e))
    try:
        import shadowx_auto_apprentissage as apprentissage
        auto_learn = apprentissage.doctor()
    except Exception as e:
        auto_learn = dict(ok=False, error=str(e))
    return dict(ok=True, engine="shadowx-documentaire-autonome-3",
                image_voix_locale=image_voix,
                auto_apprentissage=auto_learn,
                can_fabricate_alone=True, needs_gpu=False,
                needs_api_key=False, needs_browser=False,
                subjects={k: dict(label=v["label"],
                                  chapters=[c["key"]
                                            for c in v["chapters"]])
                          for k, v in SUBJECTS.items()},
                formats={k: list(v) for k, v in FORMATS.items()
                         if k in ("paysage", "vertical")},
                min_dhash_distance=MIN_DHASH_DISTANCE,
                local_tts=tts,
                narration=("voix locale" if tts else
                           "sous-titres exacts + musique synthétisée"),
                photorealistic=False,
                note="nouvelles images locales; photoréaliste = GPU "
                     "Kaggle/Wan dès jeton déposé par Nabil")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("subject", nargs="?", default="egypte",
                    help="egypte|ocean|espace|montagne|maroc|doctor")
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--duration", type=float, default=90)
    ap.add_argument("--format", default="paysage",
                    choices=list(FORMATS))
    ap.add_argument("--out", default=None)
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--image", default="pictural",
                    choices=["pictural", "locale"])
    ap.add_argument("--voix", default="aucune",
                    choices=["aucune", "locale"])
    ap.add_argument("--image-steps", type=int, default=None, help="défaut : preset modèle (SD1.5 28, LCM 8)")
    ap.add_argument("--upscale", default="aucun",
                    choices=["aucun", "1080p", "2k", "4k", "x2", "x3"],
                    help="upscale final via cache (interpolé, pas natif)")
    args = ap.parse_args(argv)
    if args.subject == "doctor":
        print(json.dumps(doctor(), ensure_ascii=False, indent=2))
        return 0
    try:
        res = build(args.subject, args.seed, args.duration,
                    args.out, args.force, args.format,
                    image=args.image, voix=args.voix,
                    image_steps=args.image_steps)
    except (ValueError, RuntimeError) as e:
        print(json.dumps(dict(ok=False, error=str(e)),
                         ensure_ascii=False))
        return 1
    if args.upscale != "aucun" and res.get("file"):
        try:
            import shadowx_upscale
            res["upscale"] = shadowx_upscale.upscale(
                res["file"], args.upscale, kind="video")
        except Exception as e:  # upscale raté != documentaire raté
            res["upscale"] = {"ok": False, "error": str(e)}
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
