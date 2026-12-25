#!/usr/bin/env python3
"""ShadowX Métiers PRO — généralisation du niveau boutique v3 (25 déc. 2026).

Prouve que la recette pro (QC 88,5 boutique) se généralise hors boutique :
même structure 8 scènes (hook prix <=3 s -> fin CTA QR >=4 s), layouts
distincts, motion borné 1,2-3 %, typo hiérarchisée serif/sans, transitions
0,30 s, musique originale duckée + SFX synchronisés, loudnorm -14 LUFS,
porte QC visuel pixels >=70 (assert_qc_visuel) + QC plan + gate pro
équivalent aux règles auto-learn (hook prix, motion, diversité, typo,
fin, animation) appliqué aux métiers — qc_commerce/photo réelle n'est
PAS déclenché : aucune photo client n'est inventée ni présentée comme
réelle. Les visuels sont des illustrations éditoriales PIL originales
(cartes art), déclarées comme telles au manifeste ; prix/infos sont des
données de démo .example, usage commercial bloqué au manifeste.

Verticales livrées : cafe (terracotta-sable, ambiance bossa "cafe"),
salon (noir-or, ambiance spa "salon"). Ajouter immobilier/artisan =
ajouter une entrée VERTICALS (thème, ambiance, textes, kinds visuels)
— voir METIER-PRO.md. Ne casse pas l'existant : réutilise shadowx_art,
shadowx_audio_pro, shadowx_qc_visuel, shadowx_templates_pro (durées/
motions), sprites de shadowx_boutique_v3 (pill/info/spec/arch/CardLayer).

Voix : Edge FR presets audio_pro, max 3 tentatives au total sur la 1re
scène ; si le service ne répond pas, fallback honnête musique duckée +
captions brûlées (voice_mode="sans-voix", limite déclarée au rapport),
jamais de fausse voix. 100 % local, 0 €, rien publié.
"""
import hashlib, json, math, random, subprocess, sys, time
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).parent
sys.path.insert(0, str(ROOT))
import shadowx_art as art
import shadowx_audio_pro as audio_pro
from shadowx_boutique_v3 import (CardLayer, SpriteLayer, arch_backdrop,
                                 info_card, pill_sprite, spec_row,
                                 _parse_words_srt, _probe_dur, _verify_qr)
from shadowx_qc import PRICE_RE, qc_plan
from shadowx_qc_visuel import assert_qc_visuel
from shadowx_templates_pro import DURATIONS, LAYOUTS, MOTIONS

W, H = art.W, art.H
ROLES = ["hook", "detail", "vues", "benefice", "fiche", "prix", "infos", "fin"]
VOICE_ROLE = {"hook": "hook", "prix": "prix", "fin": "cta"}

# ------------------------------------------------------------ verticales --
# Données de DÉMO (.example) : à remplacer par les vraies infos client.
VERTICALS = {
    "cafe": {
        "vertical": "cafe_restaurant", "theme": "terracotta-sable",
        "ambiance": "cafe", "brand": "Café Sable", "initials": "CS",
        "offer": "Formule matin", "price": "45 DH",
        "url": "https://cafesable.example/menu",
        "subject_tags": ["cafe", "menu", "tasse", "terrasse", "plat"],
        "style_color": "&H00331A2E",
        "palette": {"deep": (74, 36, 24), "mid": (176, 84, 44),
                    "warm": (214, 138, 74), "cream": (255, 248, 240),
                    "olive": (122, 130, 84), "coffee": (62, 34, 20),
                    "milk": (238, 205, 168)},
        "specs": ["Café torréfié maison",
                  "Viennoiseries faites maison",
                  "Terrasse ensoleillée, wifi offert",
                  "Formule matin jusqu'à 11 h"],
        "infos": [("01", "Tous les jours, 7 h – 22 h", "Service continu"),
                  ("02", "12, rue des Orangers", "Adresse de démo"),
                  ("03", "Carte et espèces acceptées", "Sans minimum")],
        "scenes": [
            dict(kind="cup-hero", tags=["cafe", "menu", "tasse"],
                 eyebrow="Formule matin", head=[("Le matin ", False), ("sable", True)],
                 body="Café crème et viennoiserie", pill="Jusqu'à 11 h, tous les jours",
                 text="Formule matin — 45 DH",
                 voice="Café Sable, la formule matin, 45 dirhams."),
            dict(kind="latte-macro", tags=["cafe", "tasse"],
                 eyebrow="Le détail", head=[("Latte art ", False), ("maison", True)],
                 body="Lait velouté, espresso corsé,\ndessiné à la main.",
                 pill="Torréfaction maison",
                 text="Latte art maison",
                 voice="Un latte art dessiné à la main."),
            dict(kind="menu", tags=["menu", "cafe", "plat"],
                 eyebrow="La carte", head=[("Simple", False)], head2=[("et bon", True)],
                 body="Des prix doux,\ndes produits frais.",
                 pill="Carte dès 25 DH",
                 text="La carte — dès 25 DH",
                 voice="La carte du jour, dès 25 dirhams."),
            dict(kind="terrace", tags=["cafe", "terrasse"],
                 eyebrow="La terrasse", head=[("Au soleil, ", False), ("tranquille", True)],
                 body="Un coin calme pour travailler ou souffler.",
                 pill="Wifi offert · prises partout",
                 text="Terrasse ensoleillée",
                 voice="Une terrasse ensoleillée, wifi offert."),
            dict(kind="tiles", tags=["cafe", "menu"],
                 eyebrow="Pourquoi nous", head=[("Nos ", False), ("promesses", True)],
                 body="", pill="Fait maison, chaque matin",
                 text="Nos promesses maison",
                 voice="Café de spécialité, viennoiseries maison."),
            dict(kind="cup-small", tags=["menu", "cafe"],
                 eyebrow="L'offre du matin", head=[], body="Café crème + viennoiserie\nJusqu'à 11 h, tous les jours",
                 pill="", text="Formule matin — 45 DH",
                 voice="45 dirhams, sans surprise."),
            dict(kind="infos", tags=["cafe", "terrasse"],
                 eyebrow="Nous trouver", head=[("Horaires ", False), ("& adresse", True)],
                 body="", pill="cafesable.example/menu",
                 text="Horaires et adresse",
                 voice="Ouvert tous les jours, de 7 heures à 22 heures."),
            dict(kind="fin", tags=["cafe", "menu"],
                 eyebrow="", head=[], body="", pill="Scannez le QR pour le menu",
                 text="Café Sable\nFormule matin — 45 DH\ncafesable.example/menu\nScannez le QR pour le menu",
                 voice="Scannez le QR code pour voir le menu."),
        ],
    },
    "salon": {
        "vertical": "salon_beaute", "theme": "noir-or",
        "ambiance": "salon", "brand": "Salon Doré", "initials": "SD",
        "offer": "Soin éclat", "price": "199 DH",
        "url": "https://salondore.example/rendez-vous",
        "subject_tags": ["salon", "beaute", "soin", "produit", "menu"],
        "style_color": "&H00FFFFFF",
        "palette": {"deep": (24, 18, 10), "mid": (201, 162, 39),
                    "warm": (232, 197, 110), "cream": (243, 233, 210),
                    "olive": (150, 138, 96), "coffee": (58, 42, 22),
                    "milk": (226, 205, 168)},
        "specs": ["Diagnostic offert inclus",
                  "Produits sans ammoniaque",
                  "Cabines privées, thé offert",
                  "Rendez-vous sans attente"],
        "infos": [("01", "Mar. – sam., 9 h – 19 h", "Fermé le dimanche"),
                  ("02", "8, avenue des Roses", "Adresse de démo"),
                  ("03", "Rendez-vous en ligne", "Confirmation immédiate")],
        "scenes": [
            dict(kind="flacon-hero", tags=["salon", "soin", "produit"],
                 eyebrow="Soin éclat signature", head=[("L'éclat ", False), ("doré", True)],
                 body="Soin visage signature, 45 minutes", pill="Diagnostic offert",
                 text="Soin éclat — 199 DH",
                 voice="Salon Doré, le soin éclat, 199 dirhams."),
            dict(kind="stones", tags=["salon", "beaute", "soin"],
                 eyebrow="Le rituel", head=[("Calme ", False), ("absolu", True)],
                 body="Pierres chaudes, huiles précieuses,\nlumière douce.",
                 pill="Cabines privées",
                 text="Le rituel calme",
                 voice="Un rituel calme, en cabine privée."),
            dict(kind="mirror", tags=["salon", "beaute"],
                 eyebrow="Le salon", head=[("Miroir", False)], head2=[("doré", True)],
                 body="Un écrin noir et or,\npensé pour vous.",
                 pill="Thé offert",
                 text="Un écrin noir et or",
                 voice="Un écrin noir et or, pensé pour vous."),
            dict(kind="towels", tags=["salon", "soin"],
                 eyebrow="Le bénéfice", head=[("Peau ", False), ("lumineuse", True)],
                 body="Hydratation profonde, teint reposé\ndès la première séance.",
                 pill="Résultat visible tout de suite",
                 text="Peau lumineuse",
                 voice="Une peau lumineuse dès la première séance."),
            dict(kind="tiles", tags=["salon", "soin"],
                 eyebrow="Pourquoi nous", head=[("Nos ", False), ("engagements", True)],
                 body="", pill="Sans ammoniaque, sans attente",
                 text="Nos engagements",
                 voice="Diagnostic offert, produits professionnels."),
            dict(kind="flacon-small", tags=["soin", "produit", "menu"],
                 eyebrow="L'offre signature", head=[], body="Soin éclat 45 minutes\nDiagnostic offert inclus",
                 pill="", text="Soin éclat — 199 DH",
                 voice="199 dirhams, diagnostic offert."),
            dict(kind="infos", tags=["salon", "beaute"],
                 eyebrow="Nous trouver", head=[("Horaires ", False), ("& adresse", True)],
                 body="", pill="salondore.example/rendez-vous",
                 text="Horaires et adresse",
                 voice="Du mardi au samedi, de 9 heures à 19 heures."),
            dict(kind="fin", tags=["salon", "soin", "produit"],
                 eyebrow="", head=[], body="", pill="Scannez le QR pour réserver",
                 text="Salon Doré\nSoin éclat — 199 DH\nsalondore.example/rendez-vous\nScannez le QR pour réserver",
                 voice="Scannez le QR code pour réserver."),
        ],
    },
}

# ------------------------------------------------- illustrations éditoriales
def _grad(w, h, top, bottom):
    im = Image.new("RGB", (1, h))
    for y in range(h):
        p = y / max(h - 1, 1)
        im.putpixel((0, y), tuple(int(top[i] + (bottom[i] - top[i]) * p)
                                   for i in range(3)))
    return im.resize((w, h)).convert("RGBA")


def _rays(d, cx, cy, r, color, n=24, alpha=46):
    for i in range(n):
        a = 2 * math.pi * i / n
        if i % 2 == 0:
            a2 = a + math.pi / n
            d.polygon([(cx, cy), (cx + r * math.cos(a), cy + r * math.sin(a)),
                       (cx + r * math.cos(a2), cy + r * math.sin(a2))],
                      fill=(*color, alpha))


def _dots(d, w, h, color, step=54, r=3, alpha=70):
    for y in range(step // 2, h, step):
        for x in range(step // 2 + (step // 2 if (y // step) % 2 else 0), w, step):
            d.ellipse([x - r, y - r, x + r, y + r], fill=(*color, alpha))


def _bean(d, cx, cy, s, color, angle=0.6):
    pts = []
    for t in [i * math.pi / 14 for i in range(29)]:
        x, y = s * math.cos(t), s * 0.68 * math.sin(t)
        pts.append((cx + x * math.cos(angle) - y * math.sin(angle),
                    cy + x * math.sin(angle) + y * math.cos(angle)))
    d.polygon(pts, fill=(*color, 255))
    line = []
    for u in [i / 12 for i in range(13)]:
        x = (u - 0.5) * 1.7 * s
        y = 0.22 * s * math.sin(u * math.pi)
        line.append((cx + x * math.cos(angle) - y * math.sin(angle),
                     cy + x * math.sin(angle) + y * math.cos(angle)))
    d.line(line, fill=(255, 240, 220, 220), width=max(2, int(s / 9)))


def _steam(d, cx, cy, s, color):
    for k, dx in enumerate((-0.55, 0.0, 0.55)):
        pts = [(cx + dx * s + 0.16 * s * math.sin(u * 5 + k),
                cy - u * 1.5 * s) for u in [i / 24 for i in range(25)]]
        d.line(pts, fill=(*color, 190), width=max(3, int(s / 14)))


def _cup(d, cx, cy, s, pal, latte=True):
    """Tasse éditoriale : soucoupe, anse, café, latte art cœur, vapeur."""
    d.ellipse([cx - 1.55 * s, cy + 0.78 * s, cx + 1.55 * s, cy + 1.18 * s],
              fill=(*pal["cream"], 255), outline=(*pal["mid"], 255), width=4)
    d.ellipse([cx - 1.15 * s, cy + 0.86 * s, cx + 1.15 * s, cy + 1.08 * s],
              outline=(*pal["mid"], 160), width=3)
    d.arc([cx + 0.72 * s, cy - 0.28 * s, cx + 1.62 * s, cy + 0.62 * s],
          -70, 80, fill=(*pal["cream"], 255), width=int(0.17 * s))
    d.arc([cx + 0.72 * s, cy - 0.28 * s, cx + 1.62 * s, cy + 0.62 * s],
          -70, 80, fill=(*pal["mid"], 255), width=4)
    body = [(cx - s, cy - 0.42 * s), (cx + s, cy - 0.42 * s),
            (cx + 0.78 * s, cy + 0.82 * s), (cx - 0.78 * s, cy + 0.82 * s)]
    d.polygon(body, fill=(*pal["cream"], 255))
    d.line(body + [body[0]], fill=(*pal["mid"], 255), width=4)
    d.polygon([(cx - 0.92 * s, cy + 0.30 * s), (cx + 0.92 * s, cy + 0.30 * s),
               (cx + 0.84 * s, cy + 0.62 * s), (cx - 0.84 * s, cy + 0.62 * s)],
              fill=(*pal["mid"], 235))
    d.ellipse([cx - s, cy - 0.72 * s, cx + s, cy - 0.12 * s],
              fill=(*pal["coffee"], 255), outline=(*pal["mid"], 255), width=4)
    if latte:
        for r, col in ((0.72, pal["milk"]), (0.52, pal["warm"]), (0.34, pal["milk"])):
            d.ellipse([cx - r * s, cy - 0.42 * s - r * 0.30 * s,
                       cx + r * s, cy - 0.42 * s + r * 0.30 * s],
                      outline=(*col, 255), width=max(3, int(0.055 * s)))
        hx, hy, hs = cx, cy - 0.40 * s, 0.30 * s
        d.ellipse([hx - hs, hy - 0.55 * hs, hx, hy + 0.25 * hs], fill=(*pal["cream"], 255))
        d.ellipse([hx, hy - 0.55 * hs, hx + hs, hy + 0.25 * hs], fill=(*pal["cream"], 255))
        d.polygon([(hx - 0.92 * hs, hy), (hx + 0.92 * hs, hy), (hx, hy + 1.05 * hs)],
                  fill=(*pal["cream"], 255))
    _steam(d, cx, cy - 0.85 * s, 0.55 * s, pal["mid"])


def _croissant(d, cx, cy, s, pal):
    cols = [pal["warm"], (196, 116, 52), pal["warm"], (222, 158, 88), pal["warm"]]
    for i, col in enumerate(cols):
        a = math.radians(200 - i * 35)
        x, y = cx + 1.15 * s * math.cos(a), cy + 0.62 * s * math.sin(a)
        r = s * (0.52 - 0.09 * abs(i - 2))
        d.ellipse([x - r, y - r * 0.78, x + r, y + r * 0.78],
                  fill=(*col, 255), outline=(*pal["deep"], 200), width=3)
        d.arc([x - r * 0.7, y - r * 0.55, x + r * 0.7, y + r * 0.55],
              200, 340, fill=(*pal["cream"], 220), width=4)


def _flacon(d, cx, cy, s, pal):
    """Flacon soin éditorial : verre doré dégradé, pompe, étiquette, éclats."""
    d.ellipse([cx - 1.25 * s, cy + 1.28 * s, cx + 1.25 * s, cy + 1.55 * s],
              fill=(0, 0, 0, 110))
    for dx, dy, r in ((-1.35, -1.15, 0.16), (1.30, -0.75, 0.12),
                      (1.05, -1.55, 0.09), (-1.05, -0.35, 0.08)):
        x, y = cx + dx * s, cy + dy * s
        d.polygon([(x, y - r * s), (x + r * 0.28 * s, y - r * 0.28 * s),
                   (x + r * s, y), (x + r * 0.28 * s, y + r * 0.28 * s),
                   (x, y + r * s), (x - r * 0.28 * s, y + r * 0.28 * s),
                   (x - r * s, y), (x - r * 0.28 * s, y - r * 0.28 * s)],
                  fill=(*pal["warm"], 255))
    bottle = _grad(int(1.5 * s), int(2.3 * s), pal["warm"], pal["mid"])
    mask = Image.new("L", bottle.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle(
        [0, 0, bottle.width - 1, bottle.height - 1], int(0.28 * s), fill=255)
    bottle.putalpha(mask)
    d._image.alpha_composite(bottle, (int(cx - 0.75 * s), int(cy - 0.85 * s)))
    d.rounded_rectangle([cx - 0.75 * s, cy - 0.85 * s, cx + 0.75 * s, cy + 1.45 * s],
                        int(0.28 * s), outline=(*pal["cream"], 255), width=4)
    d.rectangle([cx - 0.34 * s, cy - 1.28 * s, cx + 0.34 * s, cy - 0.85 * s],
                fill=(*pal["deep"], 255), outline=(*pal["warm"], 255), width=3)
    d.rectangle([cx - 0.10 * s, cy - 1.62 * s, cx + 0.10 * s, cy - 1.28 * s],
                fill=(*pal["warm"], 255))
    d.rectangle([cx - 0.10 * s, cy - 1.72 * s, cx + 0.72 * s, cy - 1.58 * s],
                fill=(*pal["warm"], 255))
    d.ellipse([cx - 0.46 * s, cy - 0.18 * s, cx + 0.46 * s, cy + 0.74 * s],
              fill=(*pal["cream"], 255), outline=(*pal["deep"], 255), width=3)
    d.ellipse([cx - 0.34 * s, cy - 0.06 * s, cx + 0.34 * s, cy + 0.62 * s],
              outline=(*pal["mid"], 255), width=3)
    f = art.font("display_med", int(0.42 * s))
    tw = d.textlength("SD", font=f)
    d.text((cx - tw / 2, cy + 0.02 * s), "SD", font=f, fill=(*pal["deep"], 255))
    d.line([(cx - 0.52 * s, cy - 0.65 * s), (cx - 0.52 * s, cy + 1.20 * s)],
           fill=(255, 255, 255, 150), width=int(0.10 * s))


def _leaf_branch(d, cx, cy, s, pal, flip=1):
    pts = [(cx + flip * 0.35 * s * math.sin(u * 2.2), cy - u * 2.0 * s)
           for u in [i / 20 for i in range(21)]]
    d.line(pts, fill=(*pal["olive"], 255), width=5)
    for i in range(6):
        u = 0.18 + i * 0.15
        x = cx + flip * 0.35 * s * math.sin(u * 2.2)
        y = cy - u * 2.0 * s
        side = flip * (1 if i % 2 == 0 else -1)
        d.polygon([(x, y), (x + side * 0.62 * s, y - 0.34 * s),
                   (x + side * 0.18 * s, y + 0.10 * s)],
                  fill=(*pal["olive"], 235))


def _panel(kind, pal, theme, w, h, seed=7):
    """Panneau illustration éditoriale (RGBA, coins arrondis)."""
    dark = theme["dark"]
    top = pal["coffee"] if dark else pal["warm"]
    bot = pal["deep"] if dark else pal["mid"]
    if kind in ("menu", "tiles"):
        top, bot = (pal["cream"], pal["milk"]) if not dark else (pal["coffee"], pal["deep"])
    im = _grad(w, h, top, bot)
    d = ImageDraw.Draw(im)
    d._image = im
    rng = random.Random(seed + hash(kind) % 997)
    if kind == "cup-hero":
        _rays(d, w // 2, int(h * 0.52), int(w * 0.78), pal["cream"], alpha=52)
        d.ellipse([w * 0.14, h * 0.10, w * 0.86, h * 0.10 + w * 0.72],
                  outline=(*pal["cream"], 200), width=4)
        _dots(d, w, h, pal["cream"], alpha=60)
        _cup(d, w // 2 - 30, int(h * 0.56), int(w * 0.30), pal)
        for i in range(7):
            _bean(d, rng.randint(60, w - 60), rng.randint(int(h * 0.78), h - 50),
                  rng.randint(20, 34), pal["coffee"], rng.uniform(0, 3))
        _croissant(d, int(w * 0.78), int(h * 0.82), int(w * 0.13), pal)
    elif kind == "latte-macro":
        _dots(d, w, h, pal["cream"], step=64, alpha=50)
        cx, cy, r = w // 2, int(h * 0.50), int(min(w, h) * 0.42)
        d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(*pal["cream"], 255),
                  outline=(*pal["deep"], 255), width=5)
        d.ellipse([cx - r * 0.84, cy - r * 0.84, cx + r * 0.84, cy + r * 0.84],
                  fill=(*pal["coffee"], 255))
        for rr, col in ((0.68, pal["milk"]), (0.52, pal["warm"]), (0.37, pal["milk"])):
            d.ellipse([cx - r * rr, cy - r * rr, cx + r * rr, cy + r * rr],
                      outline=(*col, 255), width=int(r * 0.07))
        # rosetta : feuilles empilées + tige
        for i in range(5):
            yy = cy - r * 0.42 + i * r * 0.17
            ww = r * (0.34 - i * 0.045)
            d.polygon([(cx - ww, yy), (cx + ww, yy), (cx, yy + r * 0.20)],
                      fill=(*pal["cream"], 245))
        d.line([(cx, cy - r * 0.55), (cx, cy + r * 0.55)],
               fill=(*pal["cream"], 255), width=int(r * 0.05))
        for i in range(9):
            _bean(d, rng.randint(50, w - 50), rng.choice(
                [rng.randint(40, 110), rng.randint(h - 110, h - 40)]),
                rng.randint(22, 36), pal["deep"], rng.uniform(0, 3))
        d.line([(w * 0.80, h * 0.86), (w * 0.96, h * 0.62)],
               fill=(*pal["cream"], 255), width=16)
        d.ellipse([w * 0.92, h * 0.52, w * 0.995, h * 0.66],
                  fill=(*pal["cream"], 255), outline=(*pal["deep"], 200), width=3)
    elif kind == "menu":
        _dots(d, w, h, pal["mid"], step=58, alpha=55)
        d.rounded_rectangle([46, 46, w - 46, h - 46], 34,
                            fill=(*pal["cream"], 255), outline=(*pal["mid"], 255), width=4)
        d.rounded_rectangle([70, 70, w - 70, h - 70], 26,
                            outline=(*pal["mid"], 150), width=2)
        items = [("Café crème", "25 DH"), ("Espresso", "18 DH"),
                 ("Formule matin", "45 DH"), ("Jus d'orange", "30 DH"),
                 ("Croissant", "12 DH"), ("Thé à la menthe", "20 DH")]
        fs = max(30, int(w * 0.052))
        ft, fp = art.font("sans_med", fs), art.font("display_med", fs)
        mx = int(w * 0.13)
        y = int(h * 0.16)
        for name, price in items:
            d.text((mx, y), name, font=ft, fill=(*pal["deep"], 255))
            tw = d.textlength(price, font=fp)
            d.text((w - mx - tw, y - 4), price, font=fp, fill=(*pal["mid"], 255))
            dots_x = mx + d.textlength(name, font=ft) + 14
            while dots_x < w - mx - tw - 16:
                d.ellipse([dots_x, y + 34, dots_x + 6, y + 40], fill=(*pal["mid"], 170))
                dots_x += 22
            y += int(h * 0.113)
        _croissant(d, w // 2, h - 110, int(w * 0.11), pal)
    elif kind == "terrace":
        _rays(d, int(w * 0.78), int(h * 0.20), int(w * 0.55), pal["cream"], alpha=60)
        d.ellipse([w * 0.62, h * 0.04, w * 0.94, h * 0.04 + w * 0.32],
                  fill=(*pal["warm"], 255), outline=(*pal["cream"], 255), width=4)
        # auvent rayé
        for i in range(8):
            x0 = 40 + i * (w - 80) / 8
            col = pal["cream"] if i % 2 == 0 else pal["mid"]
            d.polygon([(x0, h * 0.30), (x0 + (w - 80) / 8, h * 0.30),
                       (x0 + (w - 80) / 8 - 14, h * 0.42), (x0 - 14, h * 0.42)],
                      fill=(*col, 255))
            d.pieslice([x0 - 14, h * 0.38, x0 + (w - 80) / 8 - 14, h * 0.48],
                       0, 180, fill=(*col, 255))
        # arche fenêtre + table/chaises
        d.rounded_rectangle([w * 0.16, h * 0.46, w * 0.84, h * 0.94], 120,
                            fill=(*pal["cream"], 235), outline=(*pal["deep"], 255), width=4)
        d.line([(w * 0.5, h * 0.46), (w * 0.5, h * 0.94)], fill=(*pal["mid"], 200), width=4)
        d.ellipse([w * 0.30, h * 0.66, w * 0.70, h * 0.74], fill=(*pal["deep"], 255))
        d.rectangle([w * 0.47, h * 0.74, w * 0.53, h * 0.90], fill=(*pal["deep"], 255))
        _cup(d, int(w * 0.5), int(h * 0.60), int(w * 0.085), pal)
        for sx in (0.20, 0.80):
            d.rounded_rectangle([w * (sx - 0.07), h * 0.68, w * (sx + 0.07), h * 0.90],
                                26, outline=(*pal["deep"], 255), width=10)
        _leaf_branch(d, int(w * 0.10), int(h * 0.96), 120, pal)
        _leaf_branch(d, int(w * 0.90), int(h * 0.96), 120, pal, flip=-1)
    elif kind == "tiles":
        cols = [pal["mid"], pal["warm"], pal["olive"], pal["cream"], pal["coffee"]]
        step = 110
        for row in range(h // step + 1):
            for col_i in range(w // step + 1):
                cx, cy = col_i * step + step // 2, row * step + step // 2
                c = cols[(row + col_i) % len(cols)]
                d.polygon([(cx, cy - step // 2), (cx + step // 2, cy),
                           (cx, cy + step // 2), (cx - step // 2, cy)],
                          fill=(*c, 255), outline=(*pal["cream"], 220), width=3)
                d.ellipse([cx - 14, cy - 14, cx + 14, cy + 14],
                          fill=(*pal["cream"], 235))
    elif kind == "cup-small":
        _rays(d, w // 2, int(h * 0.55), int(w * 0.72), pal["cream"], alpha=50)
        _dots(d, w, h, pal["cream"], alpha=55)
        _cup(d, w // 2, int(h * 0.58), int(w * 0.26), pal)
    elif kind == "flacon-hero":
        _rays(d, w // 2, int(h * 0.50), int(w * 0.78), pal["warm"], alpha=38)
        d.ellipse([w * 0.13, h * 0.08, w * 0.87, h * 0.08 + w * 0.74],
                  outline=(*pal["warm"], 220), width=4)
        d.ellipse([w * 0.19, h * 0.13, w * 0.81, h * 0.13 + w * 0.62],
                  outline=(*pal["cream"], 120), width=2)
        _dots(d, w, h, pal["warm"], alpha=80)
        _leaf_branch(d, int(w * 0.16), int(h * 0.92), 150, pal)
        _leaf_branch(d, int(w * 0.84), int(h * 0.92), 150, pal, flip=-1)
        _flacon(d, w // 2, int(h * 0.52), int(w * 0.27), pal)
    elif kind == "stones":
        _dots(d, w, h, pal["warm"], step=62, alpha=70)
        d.ellipse([w * 0.10, h * 0.06, w * 0.90, h * 0.06 + w * 0.80],
                  outline=(*pal["warm"], 160), width=3)
        stones = [(0.50, 0.80, 0.34, pal["coffee"]), (0.50, 0.64, 0.27, pal["olive"]),
                  (0.50, 0.50, 0.20, pal["warm"]), (0.50, 0.385, 0.135, pal["cream"])]
        for fx, fy, fr, col in stones:
            d.ellipse([w * (fx - fr), h * fy - w * fr * 0.42,
                       w * (fx + fr), h * fy + w * fr * 0.42],
                      fill=(*col, 255), outline=(*pal["cream"], 220), width=3)
            d.arc([w * (fx - fr * 0.7), h * fy - w * fr * 0.34,
                   w * (fx + fr * 0.7), h * fy + w * fr * 0.30],
                  200, 320, fill=(255, 255, 255, 170), width=5)
        # orchidée
        pts = [(w * 0.68 + 26 * math.sin(u * 3), h * 0.86 - u * h * 0.52)
               for u in [i / 20 for i in range(21)]]
        d.line(pts, fill=(*pal["olive"], 255), width=6)
        for i in range(4):
            x, y = pts[12 + i * 2]
            for k in range(5):
                a = 2 * math.pi * k / 5 - 0.5
                d.ellipse([x + 34 * math.cos(a) - 26, y + 34 * math.sin(a) - 26,
                           x + 34 * math.cos(a) + 26, y + 34 * math.sin(a) + 26],
                          fill=(*pal["cream"], 245), outline=(*pal["warm"], 255), width=3)
            d.ellipse([x - 13, y - 13, x + 13, y + 13], fill=(*pal["mid"], 255))
        _leaf_branch(d, int(w * 0.14), int(h * 0.94), 130, pal)
    elif kind == "mirror":
        _dots(d, w, h, pal["warm"], alpha=65)
        # arche miroir + ampoules
        d.rounded_rectangle([w * 0.18, h * 0.06, w * 0.82, h * 0.86], 190,
                            fill=(*pal["milk"], 255), outline=(*pal["warm"], 255), width=8)
        inner = _grad(int(w * 0.56), int(h * 0.72), pal["cream"], pal["warm"])
        m = Image.new("L", inner.size, 0)
        ImageDraw.Draw(m).rounded_rectangle([0, 0, inner.width - 1, inner.height - 1],
                                            160, fill=255)
        inner.putalpha(m)
        im.alpha_composite(inner, (int(w * 0.22), int(h * 0.10)))
        d = ImageDraw.Draw(im); d._image = im
        for i in range(11):
            a = math.pi + i * math.pi / 10
            x = w * 0.5 + w * 0.335 * math.cos(a)
            y = h * 0.06 + w * 0.32 + w * 0.335 * math.sin(a) * 0.96
            d.ellipse([x - 17, y - 17, x + 17, y + 17], fill=(*pal["warm"], 255),
                      outline=(*pal["cream"], 255), width=3)
        for fx in (0.18, 0.82):
            for i in range(5):
                y = h * (0.40 + i * 0.11)
                d.ellipse([w * fx - 17, y - 17, w * fx + 17, y + 17],
                          fill=(*pal["warm"], 255), outline=(*pal["cream"], 255), width=3)
        # fauteuil silhouette + flacon sur coiffeuse
        d.rounded_rectangle([w * 0.34, h * 0.60, w * 0.66, h * 0.88], 60,
                            fill=(*pal["deep"], 255), outline=(*pal["warm"], 255), width=4)
        d.rounded_rectangle([w * 0.28, h * 0.72, w * 0.72, h * 0.82], 40,
                            fill=(*pal["coffee"], 255), outline=(*pal["warm"], 220), width=3)
        _flacon(d, int(w * 0.50), int(h * 0.42), int(w * 0.11), pal)
    elif kind == "towels":
        _dots(d, w, h, pal["warm"], step=60, alpha=70)
        _rays(d, int(w * 0.5), int(h * 0.42), int(w * 0.66), pal["warm"], alpha=34)
        rolls = [(0.32, 0.72, 0.20, pal["cream"]), (0.68, 0.72, 0.20, pal["milk"]),
                 (0.50, 0.44, 0.22, pal["cream"])]
        for fx, fy, fr, col in rolls:
            cx, cy, r = w * fx, h * fy, w * fr
            d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(*col, 255),
                      outline=(*pal["warm"], 255), width=5)
            for rr in (0.78, 0.55, 0.32):
                d.arc([cx - r * rr, cy - r * rr, cx + r * rr, cy + r * rr],
                      20, 330, fill=(*pal["warm"], 230), width=6)
            d.ellipse([cx - r * 0.13, cy - r * 0.13, cx + r * 0.13, cy + r * 0.13],
                      fill=(*pal["mid"], 255))
        _leaf_branch(d, int(w * 0.12), int(h * 0.95), 140, pal)
        _leaf_branch(d, int(w * 0.88), int(h * 0.95), 140, pal, flip=-1)
        _flacon(d, int(w * 0.50), int(h * 0.78), int(w * 0.13), pal)
    elif kind == "flacon-small":
        _rays(d, w // 2, int(h * 0.55), int(w * 0.72), pal["warm"], alpha=38)
        _dots(d, w, h, pal["warm"], alpha=75)
        _flacon(d, w // 2, int(h * 0.54), int(w * 0.23), pal)
    else:
        _dots(d, w, h, pal["cream"], alpha=60)
    # grain léger + coins arrondis
    noise = Image.effect_noise((w // 2, h // 2), 14).resize((w, h)).convert("RGBA")
    im = Image.blend(im, noise, 0.05)
    mask = Image.new("L", (w, h), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, w - 1, h - 1], 44, fill=255)
    im.putalpha(mask)
    return im


# ------------------------------------------------------------ storyboard --
def build_storyboard_metier(key, durations=None, voice_end=None, voice_mode="edge"):
    v = VERTICALS[key]
    durations = durations or DURATIONS
    scenes, t = [], 0.0
    for i, spec in enumerate(v["scenes"]):
        scenes.append({
            "role": ROLES[i], "start": round(t, 2), "dur": round(durations[i], 2),
            "visual_tags": list(spec["tags"]), "layer": "caption",
            "text": spec["text"],
            "voice": spec["voice"] if voice_mode != "sans-voix" else "",
            "layout": f"{key}-{LAYOUTS[i]}", "motion": dict(MOTIONS[i]),
            "text_size": 84 if ROLES[i] in ("hook", "prix", "fin") else 54})
        t = round(t + durations[i], 2)
    total = round(t, 2)
    plan = {
        "vertical": v["vertical"], "usage": "demo-interne", "niveau": "pro",
        "template_pro": True, "subject_tags": v["subject_tags"],
        "brand": v["brand"], "scenes": scenes,
        "styles": [{"font": "DejaVu Sans", "size": size, "color": v["style_color"],
                    "outline": 0, "border_style": 1, "margin_l": 80,
                    "margin_r": 140, "margin_v": 340, "alignment": 2}
                   for size in (54, 84)],
        "grade": {"id": f"{key}-warm-unified", "saturation": 1.05, "brightness": 0.0},
        "audio_dur": total, "video_dur": total,
        "voice_end": round(voice_end if voice_end is not None else total - 0.6, 2),
        "loudnorm": {"I": -14, "TP": -1.5},
        "metier_pro": {
            "theme": v["theme"], "ambiance": v["ambiance"],
            "offer": v["offer"], "price": v["price"], "url": v["url"],
            "specs": v["specs"], "infos": v["infos"],
            "visuels": "illustrations éditoriales PIL originales (aucune photo client)",
            "animation": art.qc_animation_block(2.8, 0.30, "fade_slide_scale"),
            "typography": {"black_blocks": False, "border_style": 1,
                           "hierarchy_ratio": round(84 / 54, 2)}},
    }
    errs = qc_plan(plan) + validate_pro(plan)
    if errs:
        raise ValueError("QC bloquant métier pro:\n- " + "\n- ".join(errs))
    return {"title": f"{v['brand']} — {key} PRO FR", "vertical": v["vertical"],
            "lang": "fr", "niveau": "pro", "duration_s": total,
            "approved": True, "scenes": scenes, "plan": plan, "qc_errors": []}


def validate_pro(plan):
    """Gate pro métiers : équivalent des règles auto-learn commerce
    (hook prix <=3 s, motion 1,2-3 % >=50 % hors fin, diversité layouts
    >=0,5, typo >=1,3, fin >=4 s marque+prix+URL, animation bornée),
    sans exiger de photo produit (illustration déclarée, pas de fausse
    photo réelle)."""
    errs, scenes = [], plan.get("scenes") or []
    early = [s for s in scenes if s["start"] < 3.0]
    if not any(PRICE_RE.search(s["text"] + " " + s["voice"]) for s in early):
        errs.append("pro: hook sans prix/offre dans les 3 premières secondes")
    eligible = [s for s in scenes if s["role"] != "fin"] or scenes
    moving = [s for s in eligible
              if 1.2 <= max(s["motion"].get("zoom_pct", 0),
                            s["motion"].get("pan_pct", 0)) <= 3.0]
    if len(moving) / max(len(eligible), 1) < 0.5:
        errs.append("pro: mouvement insuffisant (<50 % des scènes hors fin)")
    layouts = [s["layout"] for s in scenes]
    if len(set(layouts)) / max(len(layouts), 1) < 0.5:
        errs.append("pro: gabarits répétés (diversité < 0,5)")
    sizes = [st["size"] for st in plan.get("styles", [])]
    if len(sizes) >= 2 and max(sizes) / min(sizes) < 1.3:
        errs.append("pro: hiérarchie typo plate (<1,3)")
    last = scenes[-1] if scenes else {}
    end = last.get("text", "") + " " + last.get("voice", "")
    if last.get("dur", 0) < 4.0:
        errs.append("pro: fin CTA < 4 s")
    if plan.get("brand", "").lower() not in end.lower():
        errs.append("pro: marque absente de la fin")
    if not PRICE_RE.search(end):
        errs.append("pro: prix absent de la fin")
    url = (plan.get("metier_pro") or {}).get("url", "")
    if url.replace("https://", "") not in end:
        errs.append("pro: URL absente de la fin")
    anim = (plan.get("metier_pro") or {}).get("animation") or {}
    if anim.get("zoom_pct", 99) > 3 or anim.get("transition_dur", 99) > 0.3:
        errs.append("pro: animation/transition hors plafond")
    return errs


# ----------------------------------------------------------------- scènes --
def build_scenes_metier(key, durations):
    v = VERTICALS[key]
    th, pal = art.get_theme(v["theme"]), v["palette"]
    eyebrow, body = art._eyebrow, art._body
    scenes = []

    def scene(i, ghost, transition):
        s = art.Scene(durations[i], th, ghost=ghost, transition=transition)
        s.index, s.total = i, 8
        return s

    def panel(s, kind, x, y, w, h, delay=0.08, zoom=2.6, pan=(10, 0)):
        s.photos.append(CardLayer(_panel(kind, pal, th, w, h), x, y,
                                  delay=delay, zoom_pct=zoom, pan=pan))

    # 1 — HOOK : illustration pleine + badge prix dès 0,6 s
    sp = v["scenes"][0]
    s = scene(0, v["brand"][0], "wipe")
    s.add(art.monogram_sprite(th, v["initials"], 46, v["brand"]), 100, 100,
          delay=0.0, dur=0.3)
    s.add(eyebrow(th, sp["eyebrow"]), W // 2, 238, anchor="topcenter", delay=0.05)
    panel(s, sp["kind"], 100, 316, 880, 760, delay=0.0, zoom=2.8, pan=(10, 6))
    s.add(art.price_badge_sprite(th, v["price"], label="OFFRE", r=126), 806, 1046,
          anchor="center", delay=0.60, dur=0.55, scale_from=0.6,
          easing="out_back", dy=0)
    s.add(art.headline_sprite(sp["head"], 108, th["ink"], th["accent"]),
          W // 2, 1128, anchor="topcenter", delay=0.25)
    s.add(art.hairline_sprite(180, th["accent"], 3), W // 2 - 90, 1318,
          delay=0.75, dur=0.5, draw_on=True, dy=0)
    s.add(body(th, sp["body"], 44, soft=True), W // 2, 1352,
          anchor="topcenter", delay=0.85)
    s.add(pill_sprite(th, sp["pill"], 32), W // 2, 1446,
          anchor="topcenter", delay=1.05)
    scenes.append(s)

    # 2 — DETAIL : gros plan plein cadre
    sp = v["scenes"][1]
    s = scene(1, "D", "curtain")
    panel(s, sp["kind"], 100, 196, 880, 900, zoom=2.6, pan=(12, 0))
    s.add(eyebrow(th, sp["eyebrow"]), 104, 120, delay=0.1)
    s.add(art.headline_sprite(sp["head"], 100, th["ink"], th["accent"]),
          100, 1146, delay=0.4)
    s.add(body(th, sp["body"], 44, align="left", soft=True), 104, 1306, delay=0.6)
    s.add(pill_sprite(th, sp["pill"], 32), 104, 1470, delay=0.85)
    scenes.append(s)

    # 3 — VUES : split décalé (panneau droite, texte gauche)
    sp = v["scenes"][2]
    s = scene(2, "C", "arch_morph")
    panel(s, sp["kind"], 452, 196, 528, 920, delay=0.1, zoom=2.2, pan=(0, 10))
    s.add(eyebrow(th, sp["eyebrow"], 32), 104, 300, delay=0.2)
    s.add(art.headline_sprite(sp["head"], 104, th["ink"], th["accent"]),
          96, 362, delay=0.3)
    s.add(art.headline_sprite(sp["head2"], 104, th["ink"], th["accent"]),
          96, 486, delay=0.42)
    s.add(art.hairline_sprite(120, th["accent"], 3), 104, 656,
          delay=0.6, dur=0.45, draw_on=True, dy=0)
    s.add(body(th, sp["body"], 42, align="left", soft=True), 104, 700, delay=0.7)
    s.add(pill_sprite(th, sp["pill"], 30), 100, 920, delay=0.9)
    s.add(body(th, v["brand"], 40, align="left", soft=True), 104, 1050, delay=1.05)
    s.add(pill_sprite(th, f"{v['offer']} · {v['price']}", 34, dark=True),
          W // 2, 1280, anchor="topcenter", delay=1.2)
    scenes.append(s)

    # 4 — BENEFICE : panneau large + bénéfice client
    sp = v["scenes"][3]
    s = scene(3, "B", "wipe")
    s.add(eyebrow(th, sp["eyebrow"], 32), W // 2, 132, anchor="topcenter", delay=0.1)
    panel(s, sp["kind"], 100, 216, 880, 820, delay=0.12, zoom=2.4, pan=(-10, 6))
    s.add(art.headline_sprite(sp["head"], 100, th["ink"], th["accent"]),
          W // 2, 1086, anchor="topcenter", delay=0.55)
    s.add(body(th, sp["body"], 44, soft=True), W // 2, 1246,
          anchor="topcenter", delay=0.75)
    s.add(pill_sprite(th, sp["pill"], 32), W // 2, 1410,
          anchor="topcenter", delay=0.95)
    scenes.append(s)

    # 5 — FICHE : bandeau motif + specs numérotées en cascade
    sp = v["scenes"][4]
    s = scene(4, "F", "curtain")
    panel(s, sp["kind"], 100, 208, 880, 400, zoom=1.8, pan=(0, 10))
    s.add(eyebrow(th, sp["eyebrow"]), 104, 120, delay=0.1)
    s.add(art.headline_sprite(sp["head"], 92, th["ink"], th["accent"]),
          100, 668, delay=0.35)
    for i, spec in enumerate(v["specs"][:4]):
        s.add(spec_row(th, f"0{i+1}", spec), 104, 820 + i * 128,
              delay=0.55 + i * 0.16, dy=14)
    s.add(pill_sprite(th, sp["pill"], 30), W // 2, 1376,
          anchor="topcenter", delay=1.3)
    scenes.append(s)

    # 6 — PRIX : monumental + motif
    sp = v["scenes"][5]
    s = scene(5, "€", "fade")
    panel(s, sp["kind"], 240, 170, 600, 540, delay=0.08, zoom=2.6, pan=(8, 0))
    s.add(eyebrow(th, sp["eyebrow"], 32), W // 2, 756, anchor="topcenter", delay=0.3)
    s.add(art.text_sprite(v["price"], "display_med", 210, (*th["ink"], 255)),
          W // 2, 812, anchor="topcenter", delay=0.45, dur=0.55,
          scale_from=0.92, dy=0)
    s.add(art.hairline_sprite(220, th["accent"], 3), W // 2 - 110, 1120,
          delay=0.8, dur=0.45, draw_on=True, dy=0)
    s.add(body(th, sp["body"], 46, soft=True), W // 2, 1164,
          anchor="topcenter", delay=0.9)
    s.add(art.monogram_sprite(th, v["initials"], 42), W // 2, 1380,
          anchor="topcenter", delay=1.15, dy=0)
    scenes.append(s)

    # 7 — INFOS : cartes + bandeau motif en mouvement
    sp = v["scenes"][6]
    s = scene(6, "I", "wipe")
    s.add(eyebrow(th, sp["eyebrow"], 32), W // 2, 150, anchor="topcenter", delay=0.1)
    s.add(art.headline_sprite(sp["head"], 96, th["ink"], th["accent"]),
          W // 2, 212, anchor="topcenter", delay=0.25)
    for i, (num, title, sub) in enumerate(v["infos"]):
        s.add(info_card(th, num, title, sub), 104, 400 + i * 240,
              delay=0.45 + i * 0.22, dy=20)
    s.add(pill_sprite(th, sp["pill"], 32, dark=True), W // 2, 1140,
          anchor="topcenter", delay=1.2)
    panel(s, "tiles", 100, 1246, 880, 300, delay=1.3, zoom=1.6, pan=(12, 0))
    scenes.append(s)

    # 8 — FIN : marque + offre/prix + QR + URL + CTA (>= 4 s)
    sp = v["scenes"][7]
    s = scene(7, v["brand"][0], "fade")
    s.photos.append(SpriteLayer(arch_backdrop(th, 700, 1180), W // 2, 196))
    s.add(art.monogram_sprite(th, v["initials"], 88), W // 2, 268,
          anchor="topcenter", delay=0.1, scale_from=0.9, dy=0)
    s.add(art.headline_sprite([(v["brand"], False)], 112, th["ink"], th["accent"]),
          W // 2, 506, anchor="topcenter", delay=0.25)
    s.add(body(th, f"{v['offer']} — {v['price']}", 48, soft=True),
          W // 2, 668, anchor="topcenter", delay=0.4)
    s.add(art._qr_sprite(v["url"], 400), W // 2, 764, anchor="topcenter",
          delay=0.55, scale_from=0.94, dy=0)
    s.add(eyebrow(th, v["url"].replace("https://", ""), 34),
          W // 2, 1244, anchor="topcenter", delay=0.8)
    s.add(pill_sprite(th, sp["pill"], 34, dark=True), W // 2, 1332,
          anchor="topcenter", delay=0.95)
    scenes.append(s)
    return scenes


# -------------------------------------------------------------------- voix --
def synth_voices(key, out_dir, max_attempts=3):
    """Edge FR presets ; max_attempts tentatives AU TOTAL sur la 1re scène,
    puis fallback honnête (None) — jamais de boucle, jamais de fausse voix."""
    from shadowx_voice import synthesize
    v, voices, words_all, attempts = VERTICALS[key], [], [], 0
    for i, spec in enumerate(v["scenes"]):
        role = VOICE_ROLE.get(ROLES[i], "base")
        rate = audio_pro.EDGE_PRESETS["fr"][role]["rate"]
        text = audio_pro.prepare_voice_text(spec["voice"], "fr")
        h = hashlib.sha256(f"fr|{rate}|{text}".encode()).hexdigest()[:10]
        mp3 = out_dir / f"voix-{key}-{i+1}-{h}.mp3"
        hit = mp3.exists() and mp3.stat().st_size > 1000
        while not hit:
            attempts += 1
            try:
                synthesize(text, "fr", mp3, rate=rate)
                hit = mp3.exists() and mp3.stat().st_size > 1000
                if not hit:
                    raise RuntimeError("mp3 vide")
            except Exception as e:
                mp3.unlink(missing_ok=True)
                if i == 0 and attempts >= max_attempts:
                    return None, None, {"attempts": attempts,
                                        "error": f"{type(e).__name__}: {e}"[:200]}
                if i > 0:
                    return None, None, {"attempts": attempts,
                                        "error": f"scène {i+1}: {type(e).__name__}: {e}"[:200]}
                time.sleep(3)
        words = _parse_words_srt(mp3.with_suffix(".words.srt"))
        voices.append({"path": str(mp3), "role": ROLES[i], "rate": rate,
                       "text": text, "dur_s": round(_probe_dur(mp3), 2),
                       "cache_hit": attempts == 0, "words": len(words)})
        words_all.append(words)
    return voices, words_all, {"attempts": attempts, "error": None}


def build_manifest(key, music_meta, voice_mode):
    from shadowx_timeline import manifest_entry, check_manifest
    v = VERTICALS[key]
    assets = [
        manifest_entry("illustrations-editoriales", "image",
                       "générées PIL ShadowX (code propre)",
                       "propre ShadowX (code MIT)", True),
        manifest_entry("logo-charte", "image", "généré PIL ShadowX",
                       "propre ShadowX (code MIT)", True),
        manifest_entry("qr-code", "image", "segno vendoré (BSD)",
                       "BSD, voir vendor/segno/LICENSE", True),
        manifest_entry("musique", "audio",
                       music_meta.get("source", "synthèse originale ShadowX (numpy)"),
                       music_meta.get("license", "propre ShadowX, libre de droits"), True),
        manifest_entry("sfx", "audio", "synthèse originale ShadowX (numpy)",
                       "propre ShadowX, libre de droits", True),
        manifest_entry("texte-marque-prix-infos", "texte",
                       "données de démo .example (à remplacer par le client)",
                       "démo interne, non vérifié client", None),
    ]
    if voice_mode == "edge":
        assets.append(manifest_entry("voix-off", "audio", "edge-tts",
                                     "service TTS gratuit, CGU à vérifier", None))
    return {"assets": assets,
            "verdict": check_manifest({"assets": assets}, usage="demo-interne"),
            "verdict_commercial": check_manifest({"assets": assets}, usage="commercial"),
            "note": "commercial bloqué tant que prix/infos/URL .example de démo "
                    "et voix Edge (si présente) ne sont pas remplacés/vérifiés"}


# ------------------------------------------------------------------- rendu --
def render_metier(key, out_dir=None, iteration=1, voice_mode="edge"):
    v = VERTICALS[key]
    out_dir = Path(out_dir or ROOT / f"exports/metier-pro-{key}")
    out_dir.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    voices, words_all, voice_info = (None, None, {"attempts": 0, "error": "désactivée"})
    if voice_mode == "edge":
        voices, words_all, voice_info = synth_voices(key, out_dir)
    mode = "edge" if voices else "sans-voix"
    if voices:
        durations = [round(min(6.0, max(DURATIONS[i], voices[i]["dur_s"] + 0.65)), 2)
                     for i in range(8)]
        durations[-1] = max(durations[-1], 5.4)
    else:
        durations = list(DURATIONS)
    total = round(sum(durations), 2)
    voice_end = (round(total - durations[-1] + 0.3 + voices[-1]["dur_s"], 2)
                 if voices else total - 0.6)
    sb = build_storyboard_metier(key, durations, voice_end, mode)
    silent = out_dir / f"video-{key}-muette.mp4"
    art.render_video(build_scenes_metier(key, durations), silent, fps=30,
                     audio=None, text_motion="fade_slide_scale",
                     transition_dur=0.30, crf=18)
    starts = [s["start"] for s in sb["scenes"]]
    fit = audio_pro.fit_bpm(starts[1:])
    sfx = audio_pro.plan_sfx(sb["scenes"], total)
    sfx.append({"t": starts[0] + 0.60, "sfx": "pop", "gain_db": -11,
                "role": "badge-prix"})
    sfx.append({"t": starts[5] + 0.45, "sfx": "sparkle", "gain_db": -14,
                "role": "prix-monumental"})
    sfx.sort(key=lambda e: e["t"])
    wav = out_dir / f"bande-son-{key}.wav"
    segments = ([(voices[i]["path"], starts[i] + 0.3) for i in range(8)]
                if voices else [])
    audio_rep = audio_pro.build_soundtrack(
        segments, sb["scenes"], total, wav, ambiance=v["ambiance"],
        sfx_events=sfx, bpm_override=fit["bpm"])
    out = out_dir / f"metier-{key}-pro-fr-9x16.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(silent),
                    "-i", str(wav), "-map", "0:v", "-map", "1:a",
                    "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
                    "-ar", "48000", "-t", f"{total:.2f}",
                    "-movflags", "+faststart", str(out)], check=True)
    if voices:
        srt, ass = audio_pro.global_word_subtitles(
            [(words_all[i], starts[i] + 0.3) for i in range(8)])
        (out_dir / "sous-titres-mot-a-mot.srt").write_text(srt, encoding="utf-8")
        (out_dir / "sous-titres-mot-a-mot.ass").write_text(ass, encoding="utf-8")
    times = [round(s["start"] + s["dur"] * 0.62, 2) for s in sb["scenes"]]
    art.contact_sheet(out, out_dir / f"planche-{key}.jpg", times, cols=4)
    probe = audio_pro.probe_durations(out)
    loud = audio_pro.measure_loudness(out)
    silence = audio_pro.max_silence_gap(out)
    qc = assert_qc_visuel(out, sb)          # porte de livraison >= 70
    qr_check = _verify_qr(out, v["url"], total - 1.0)
    manifest = build_manifest(key, audio_rep.get("music") or {}, mode)
    report = {
        "iteration": iteration, "metier": key, "voice_mode": mode,
        "voice_attempts": voice_info,
        "voice_limit": (None if voices else
                        "Edge injoignable après tentatives bornées : musique "
                        "duckée + captions brûlées, aucune voix — limite honnête"),
        "out": str(out), "total_s": total, "durations": durations,
        "voices": voices or [], "voice_end": voice_end,
        "theme": v["theme"], "ambiance": v["ambiance"],
        "audio": {"loudness": loud, "probe": probe, "max_silence_s": silence,
                  "tempo_fit": fit, "sfx_events": sfx,
                  "ducking": audio_rep["ducking"], "music": audio_rep.get("music")},
        "qc_visuel": qc, "qr_modules": qr_check,
        "manifest_verdict": manifest["verdict"],
        "manifest_commercial": manifest["verdict_commercial"],
        "wall_s": round(time.time() - t0, 2),
    }
    (out_dir / f"storyboard-{key}.json").write_text(
        json.dumps(sb, ensure_ascii=False, indent=1), encoding="utf-8")
    (out_dir / f"manifeste-{key}.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")
    (out_dir / f"rapport-qc-{key}.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=1, default=str),
        encoding="utf-8")
    return report


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(description="ShadowX métiers pro FR")
    ap.add_argument("metier", choices=sorted(VERTICALS) + ["all"])
    ap.add_argument("--iteration", type=int, default=1)
    ap.add_argument("--voice", choices=("edge", "sans-voix"), default="edge")
    a = ap.parse_args()
    keys = sorted(VERTICALS) if a.metier == "all" else [a.metier]
    for k in keys:
        rep = render_metier(k, iteration=a.iteration, voice_mode=a.voice)
        print(json.dumps({"metier": k, "out": rep["out"],
                          "total_s": rep["total_s"], "voice_mode": rep["voice_mode"],
                          "voice_attempts": rep["voice_attempts"],
                          "qc_score": rep["qc_visuel"]["score"],
                          "qc_verdict": rep["qc_visuel"]["verdict"],
                          "blocking": rep["qc_visuel"]["blocking"],
                          "warnings": rep["qc_visuel"]["warnings"],
                          "subscores": rep["qc_visuel"]["subscores"],
                          "loudness": rep["audio"]["loudness"],
                          "probe": rep["audio"]["probe"],
                          "max_silence_s": rep["audio"]["max_silence_s"],
                          "qr": rep["qr_modules"], "wall_s": rep["wall_s"]},
                         ensure_ascii=False, indent=1))
