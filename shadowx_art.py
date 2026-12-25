#!/usr/bin/env python3
"""ShadowX Art (2026-12-25) — direction artistique + motion design pro.

Système réutilisable, 100 % local (PIL + ffmpeg), aucun asset tiers :
- 4 thèmes boutique haut de gamme (palettes + typo + formes) ;
- typographie hiérarchisée : serif display (titres, italique d'accent),
  sans capitales espacées (eyebrows/labels), jamais de bloc noir/opaque ;
- compositions 9:16 éditoriales (arche, split, duo, détail, prix, fin)
  avec zones sûres TikTok/Reels (bas + rail droit réservés) ;
- éléments vectoriels PIL : filets fins qui se dessinent, cadre double,
  coins repères, monogramme, badge prix sceau, progression, numéro scène ;
- motion borné et honnête vis-à-vis du QC commerce (shadowx_qc) :
  Ken Burns <= 3 % de zoom, transitions <= 0,30 s, texte en entrée
  fade + micro-slide (<= 24 px) + scale léger, puis PARFAITEMENT
  statique (aucun défilement). Mode strict QC : text_motion="fade"
  (aucun déplacement) -> qc_animation_block() déclare moving_text=False ;
  le mode "fade_slide_scale" déclare moving_text=True et sera bloqué par
  le QC actuel tant que la règle n'est pas assouplie (voir ART.md).

Rendu : sprites pré-rendus par scène, compositing PIL par frame,
pipe rawvideo -> ffmpeg libx264. Aucun drawtext (texte = PIL).
"""
import math, random, subprocess, sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

ROOT = Path(__file__).parent
W, H = 1080, 1920
# Zones sûres 9:16 (TikTok/Reels/Shorts) : rien d'essentiel hors de là.
SAFE = {"left": 72, "right": 72, "top": 150, "bottom": 340,
        "rail_right": 150}          # rail boutons bas-droite
MAX_ZOOM_PCT = 3.0                  # plafond QC commerce
MAX_TRANSITION_S = 0.30             # plafond QC commerce
MAX_SLIDE_PX = 24

_NOTO = "/usr/share/fonts/truetype/noto/"
_DEJA = "/usr/share/fonts/truetype/dejavu/"
FONT_FILES = {
    "display":        [_NOTO + "NotoSerifDisplay-Light.ttf",
                       _DEJA + "DejaVuSerif.ttf"],
    "display_med":    [_NOTO + "NotoSerifDisplay-Medium.ttf",
                       _DEJA + "DejaVuSerif-Bold.ttf"],
    "display_italic": [_NOTO + "NotoSerifDisplay-MediumItalic.ttf",
                       _NOTO + "NotoSerif-Italic.ttf",
                       _DEJA + "DejaVuSerif.ttf"],
    "sans":           [_NOTO + "NotoSans-Light.ttf", _DEJA + "DejaVuSans.ttf"],
    "sans_med":       [_NOTO + "NotoSans-Medium.ttf", _DEJA + "DejaVuSans.ttf"],
    "sans_semi":      [_NOTO + "NotoSans-SemiBold.ttf",
                       _DEJA + "DejaVuSans-Bold.ttf"],
    "arabic":         [_NOTO + "NotoKufiArabic-Regular.ttf",
                       _NOTO + "NotoSansArabic-Regular.ttf"],
    "arabic_med":     [_NOTO + "NotoKufiArabic-Medium.ttf",
                       _NOTO + "NotoSansArabic-Regular.ttf"],
}
_font_cache = {}


def font(role, size):
    """Police locale du rôle demandé (repli DejaVu si Noto absent)."""
    key = (role, int(size))
    if key not in _font_cache:
        for p in FONT_FILES[role]:
            if Path(p).exists():
                _font_cache[key] = ImageFont.truetype(p, int(size))
                break
        else:
            _font_cache[key] = ImageFont.load_default()
    return _font_cache[key]


def font_path(role):
    for p in FONT_FILES[role]:
        if Path(p).exists():
            return p
    return None


# ------------------------------------------------------------------ thèmes
# bg_top/bg_bottom : dégradé vertical ; ink : texte ; accent : filets/badge ;
# soft : surfaces douces (cartes, sceau) ; ghost : lettre filigrane.
THEMES = {
    "ivoire-prune": {   # évolution Maison Lina v2 (crème/prune/doré)
        "bg_top": (250, 244, 231), "bg_bottom": (238, 224, 199),
        "ink": (46, 26, 51), "ink_soft": (110, 88, 112),
        "accent": (166, 124, 38), "soft": (255, 252, 245),
        "ghost": (46, 26, 51), "on_accent": (255, 250, 238),
        "shape": "arch", "dark": False},
    "noir-or": {        # luxe sombre, bijoux / soirée
        "bg_top": (26, 20, 15), "bg_bottom": (12, 9, 7),
        "ink": (243, 233, 210), "ink_soft": (190, 172, 140),
        "accent": (201, 162, 39), "soft": (38, 29, 20),
        "ghost": (243, 233, 210), "on_accent": (24, 18, 10),
        "shape": "arch", "dark": True},
    "sauge-atelier": {  # artisanat, beauté naturelle, lin
        "bg_top": (241, 243, 233), "bg_bottom": (222, 228, 207),
        "ink": (38, 51, 42), "ink_soft": (102, 118, 102),
        "accent": (138, 109, 59), "soft": (252, 253, 247),
        "ghost": (38, 51, 42), "on_accent": (250, 248, 238),
        "shape": "rounded", "dark": False},
    "terracotta-sable": {  # mode, cuir, artisanat marocain
        "bg_top": (248, 234, 219), "bg_bottom": (234, 205, 180),
        "ink": (74, 36, 24), "ink_soft": (140, 96, 74),
        "accent": (176, 84, 44), "soft": (255, 248, 240),
        "ghost": (74, 36, 24), "on_accent": (255, 244, 232),
        "shape": "arch", "dark": False},
}


def get_theme(name):
    if name not in THEMES:
        raise ValueError(f"thème inconnu {name!r} (choix: {sorted(THEMES)})")
    return {"id": name, **THEMES[name]}


# Échelle typographique 1080x1920 (px) : hiérarchie stricte, 5 niveaux.
TYPE = {
    "display_xl": {"role": "display", "size": 168, "leading": 1.02},
    "display":    {"role": "display", "size": 118, "leading": 1.05},
    "display_sm": {"role": "display_med", "size": 84, "leading": 1.08},
    "eyebrow":    {"role": "sans_med", "size": 34, "tracking": 10},
    "body":       {"role": "sans", "size": 46, "leading": 1.35},
    "body_med":   {"role": "sans_med", "size": 46, "leading": 1.35},
    "label":      {"role": "sans_med", "size": 30, "tracking": 6},
    "price":      {"role": "display_med", "size": 150, "leading": 1.0},
}


# ------------------------------------------------------------------ motion
def clamp01(x):
    return 0.0 if x < 0 else 1.0 if x > 1 else x


def ease_out_cubic(p):
    return 1 - (1 - p) ** 3


def ease_in_out(p):
    return p * p * (3 - 2 * p)


def ease_out_back(p, s=1.70158):
    p -= 1
    return 1 + (s + 1) * p ** 3 + s * p ** 2


EASINGS = {"out_cubic": ease_out_cubic, "in_out": ease_in_out,
           "out_back": ease_out_back, "linear": lambda p: p}


def anim_p(t, delay=0.0, dur=0.45, easing="out_cubic"):
    """Progression eased 0..1 d'une animation commençant à `delay`."""
    if dur <= 0:
        return 1.0 if t >= delay else 0.0
    return EASINGS[easing](clamp01((t - delay) / dur))


def ken_burns(p, zoom_pct=MAX_ZOOM_PCT, pan_px=10):
    """(échelle, dx, dy) bornés QC : zoom total <= 3 %, pan <= 12 px."""
    z = min(float(zoom_pct), MAX_ZOOM_PCT) / 100.0
    e = ease_in_out(clamp01(p))
    return 1.0 + z * e, pan_px * (e - 0.5), -pan_px * 0.6 * (e - 0.5)


def qc_animation_block(zoom_pct=MAX_ZOOM_PCT, transition_dur=MAX_TRANSITION_S,
                       text_motion="fade"):
    """Bloc `animation` honnête pour le plan QC commerce.

    text_motion="fade"            -> moving_text False
    text_motion="fade_slide_scale"-> moving_text True, entrée bornée
    déclarée (<=24 px, <=0,55 s, puis statique) : autorisée par le QC
    commerce depuis l'assouplissement v3 (25 déc. 2026) ; tout
    défilement ou slide supérieur reste bloqué côté QC.
    """
    if text_motion not in ("fade", "fade_slide_scale", "none"):
        raise ValueError(text_motion)
    return {"zoom_pct": min(float(zoom_pct), MAX_ZOOM_PCT),
            "transition_dur": min(float(transition_dur), MAX_TRANSITION_S),
            "moving_text": text_motion == "fade_slide_scale",
            "text_motion": text_motion, "max_slide_px": MAX_SLIDE_PX,
            "entrance_dur": 0.55, "then_static": True}


# ------------------------------------------------------------- texte (PIL)
def tracked_width(draw, text, fnt, tracking=0):
    if not text:
        return 0
    return sum(draw.textlength(c, font=fnt) for c in text) \
        + tracking * (len(text) - 1)


def draw_tracked(draw, xy, text, fnt, fill, tracking=0):
    x, y = xy
    for c in text:
        draw.text((x, y), c, font=fnt, fill=fill)
        x += draw.textlength(c, font=fnt) + tracking
    return x


def text_sprite(text, role, size, fill, tracking=0, align="left",
                leading=1.15, pad=8):
    """Sprite RGBA de texte (multi-ligne), fond transparent, aucun bloc."""
    fnt = font(role, size)
    probe = ImageDraw.Draw(Image.new("RGBA", (8, 8)))
    lines = text.split("\n")
    widths = [tracked_width(probe, ln, fnt, tracking) for ln in lines]
    lh = int(size * leading)
    w = int(max(widths) + 2 * pad) if widths else 2 * pad
    h = lh * len(lines) + 2 * pad
    im = Image.new("RGBA", (max(w, 1), max(h, 1)), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    for i, ln in enumerate(lines):
        x = pad
        if align == "center":
            x = pad + (max(widths) - widths[i]) / 2
        elif align == "right":
            x = pad + max(widths) - widths[i]
        draw_tracked(d, (x, pad + i * lh), ln, fnt, fill, tracking)
    return im


def headline_sprite(parts, size, ink, accent, align="left"):
    """Titre serif mixte : [(texte, italique_bool), ...] sur une ligne.
    L'italique d'accent (doré) est la signature éditoriale pro."""
    fonts = [font("display_italic" if it else "display", size)
             for _, it in parts]
    probe = ImageDraw.Draw(Image.new("RGBA", (8, 8)))
    widths = [probe.textlength(t, font=f) for (t, _), f in zip(parts, fonts)]
    pad = 10
    im = Image.new("RGBA", (int(sum(widths) + 2 * pad), int(size * 1.35)),
                   (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    x = pad
    for (t, it), f, wd in zip(parts, fonts, widths):
        d.text((x, pad), t, font=f, fill=(*accent, 255) if it else (*ink, 255))
        x += wd
    return im


# --------------------------------------------------------- fond + vecteurs
def background(theme, size=(W, H), margin=28, grain=5, seed=7):
    """Dégradé vertical + halo radial doux + grain statique très léger.
    Rendu avec marge pour la parallaxe (crop glissant <= 2*margin)."""
    w, h = size[0] + 2 * margin, size[1] + 2 * margin
    top, bot = theme["bg_top"], theme["bg_bottom"]
    grad = Image.new("RGB", (1, h))
    for y in range(h):
        p = y / max(h - 1, 1)
        grad.putpixel((0, y), tuple(int(top[i] + (bot[i] - top[i]) * p)
                                     for i in range(3)))
    im = grad.resize((w, h))
    halo = Image.new("L", (w, h), 0)
    hd = ImageDraw.Draw(halo)
    r = int(w * 0.85)
    hd.ellipse([w // 2 - r, int(h * 0.16) - r, w // 2 + r, int(h * 0.16) + r],
               fill=46 if theme["dark"] else 34)
    halo = halo.filter(ImageFilter.GaussianBlur(180))
    glow = Image.new("RGB", (w, h), theme["soft"] if not theme["dark"]
                     else theme["accent"])
    im = Image.composite(glow, im, halo)
    if grain:
        rng = random.Random(seed)
        noise = Image.new("L", (w // 2, h // 2))
        noise.putdata([rng.randint(128 - grain * 4, 128 + grain * 4)
                       for _ in range(noise.width * noise.height)])
        noise = noise.resize((w, h)).filter(ImageFilter.GaussianBlur(0.6))
        im = Image.blend(im, Image.merge("RGB", (noise,) * 3), 0.05)
    return im


def ghost_letter(theme, letter, size=980):
    """Grande lettre serif en filigrane (alpha ~7 %), parallaxe lente."""
    im = Image.new("RGBA", (size, int(size * 1.2)), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    f = font("display", size)
    tw = d.textlength(letter, font=f)
    d.text(((size - tw) / 2, 0), letter, font=f,
           fill=(*theme["ghost"], 13 if not theme["dark"] else 20))
    return im


def hairline_sprite(length, color, width=2):
    im = Image.new("RGBA", (length, width + 2), (0, 0, 0, 0))
    ImageDraw.Draw(im).line([(0, width // 2), (length, width // 2)],
                            fill=(*color, 255), width=width)
    return im


def frame_sprite(w, h, theme, double=True):
    """Cadre fin double + coins repères (signature éditoriale)."""
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    a = (*theme["accent"], 200)
    d.rectangle([0, 0, w - 1, h - 1], outline=a, width=2)
    if double:
        d.rectangle([14, 14, w - 15, h - 15],
                    outline=(*theme["accent"], 90), width=1)
    tick = 34
    for cx, cy, sx, sy in ((0, 0, 1, 1), (w - 1, 0, -1, 1),
                           (0, h - 1, 1, -1), (w - 1, h - 1, -1, -1)):
        d.line([(cx, cy), (cx + sx * tick, cy)], fill=(*theme["accent"], 255),
               width=4)
        d.line([(cx, cy), (cx, cy + sy * tick)], fill=(*theme["accent"], 255),
               width=4)
    return im


def monogram_sprite(theme, initials, r=54, wordmark=None):
    """Monogramme double anneau + wordmark espacé optionnel."""
    probe = ImageDraw.Draw(Image.new("RGBA", (8, 8)))
    size = int(r * 0.82)
    while size > 18 and probe.textlength(
            initials, font=font("display_med", size)) > r * 1.28:
        size -= 2
    f = font("display_med", size)
    tw = probe.textlength(initials, font=f)
    wm_w = 0
    if wordmark:
        wm_w = int(tracked_width(probe, wordmark.upper(),
                                 font("sans_med", 36), 8)) + 30
    im = Image.new("RGBA", (2 * r + wm_w + 4, 2 * r + 4), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.ellipse([2, 2, 2 * r + 2, 2 * r + 2], outline=(*theme["accent"], 255),
              width=3)
    d.ellipse([11, 11, 2 * r - 7, 2 * r - 7],
              outline=(*theme["accent"], 130), width=1)
    d.text((r + 2 - tw / 2, r - f.size / 2 - 2), initials, font=f,
           fill=(*theme["ink"], 255))
    if wordmark:
        draw_tracked(d, (2 * r + 32, r - 20), wordmark.upper(),
                     font("sans_med", 36), (*theme["ink"], 255), 8)
    return im


def price_badge_sprite(theme, price, label="PRIX", r=118):
    """Sceau prix : disque accent, double anneau, prix serif centré."""
    im = Image.new("RGBA", (2 * r + 8, 2 * r + 8), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.ellipse([4, 4, 2 * r + 4, 2 * r + 4], fill=(*theme["accent"], 255))
    d.ellipse([16, 16, 2 * r - 8, 2 * r - 8],
              outline=(*theme["on_accent"], 170), width=2)
    fsize = 74
    while fsize > 30 and d.textlength(
            price, font=font("display_med", fsize)) > r * 1.52:
        fsize -= 4                      # auto-fit : jamais hors du sceau
    fp = font("display_med", fsize)
    tw = d.textlength(price, font=fp)
    d.text((r + 4 - tw / 2, r - 58), price, font=fp,
           fill=(*theme["on_accent"], 255))
    fl = font("sans_med", 28)
    lw = tracked_width(d, label, fl, 7)
    draw_tracked(d, (r + 4 - lw / 2, r + 34), label, fl,
                 (*theme["on_accent"], 235), 7)
    return im


def progress_sprite(theme, p, index, total, width=880):
    """Filet de progression + compteur 01/06 (bas, zone sûre)."""
    im = Image.new("RGBA", (width, 44), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.line([(0, 4), (width, 4)], fill=(*theme["ink"], 55), width=2)
    d.line([(0, 4), (int(width * clamp01(p)), 4)],
           fill=(*theme["accent"], 255), width=3)
    txt = f"{index + 1:02d} / {total:02d}"
    f = font("sans_med", 28)
    tw = tracked_width(d, txt, f, 4)
    draw_tracked(d, (width - tw, 14), txt, f, (*theme["ink_soft"], 255), 4)
    return im


# ------------------------------------------------------------------- photo
def shape_mask(w, h, shape="arch"):
    """Masque arche (haut arrondi plein, signature boutique) ou coins doux."""
    m = Image.new("L", (w, h), 0)
    d = ImageDraw.Draw(m)
    if shape == "arch":
        r = w // 2
        d.pieslice([0, 0, w, 2 * r], 180, 360, fill=255)
        d.rectangle([0, r, w, h], fill=255)
    elif shape == "rounded":
        d.rounded_rectangle([0, 0, w - 1, h - 1], 36, fill=255)
    elif shape == "circle":
        d.ellipse([0, 0, w - 1, h - 1], fill=255)
    else:                                   # rect
        d.rectangle([0, 0, w - 1, h - 1], fill=255)
    return m.filter(ImageFilter.GaussianBlur(1.2))


def grade_photo(im, warm=1.04, sat=1.05, contrast=1.03):
    """Étalonnage doux unifié (chaud, saturation contenue)."""
    r, g, b = im.split()
    r = r.point(lambda v: min(255, int(v * warm)))
    b = b.point(lambda v: int(v * (2 - warm)))
    im = Image.merge("RGB", (r, g, b))
    im = ImageEnhance.Color(im).enhance(sat)
    return ImageEnhance.Contrast(im).enhance(contrast)


class PhotoLayer:
    """Photo dans une boîte, Ken Burns <=3 % + ombre douce + cadre décalé.

    La source est pré-échelonnée à 1,08x la boîte ; chaque frame on
    recadre une fenêtre qui se resserre (zoom) et glisse (pan) — aucun
    zoompan ffmpeg, contrôle exact du plafond QC.
    """

    def __init__(self, path, box, theme, shape=None, crop=None,
                 zoom_pct=MAX_ZOOM_PCT, pan_px=10, offset_frame=True,
                 delay=0.0):
        self.box = box                      # (x, y, w, h)
        self.theme, self.delay = theme, delay
        self.zoom_pct, self.pan_px = zoom_pct, pan_px
        x, y, w, h = box
        src = Image.open(path).convert("RGB")
        if crop:                            # (x0,y0,x1,y1) relatif 0..1
            src = src.crop((int(crop[0] * src.width), int(crop[1] * src.height),
                            int(crop[2] * src.width), int(crop[3] * src.height)))
        src = grade_photo(src)
        scale = max(w * 1.10 / src.width, h * 1.10 / src.height)
        self.src = src.resize((int(src.width * scale) + 2,
                               int(src.height * scale) + 2),
                              Image.LANCZOS)
        self.mask = shape_mask(w, h, shape or theme["shape"])
        self.shadow = Image.new("RGBA", (w + 90, h + 90), (0, 0, 0, 0))
        sd = ImageDraw.Draw(self.shadow)
        sd.bitmap((45, 55), self.mask, fill=(30, 18, 24, 105))
        self.shadow = self.shadow.filter(ImageFilter.GaussianBlur(26))
        self.offset_frame = offset_frame

    def render(self, canvas, t, dur):
        x, y, w, h = self.box
        p = clamp01((t - self.delay) / max(dur - self.delay, 0.01))
        scale, dx, dy = ken_burns(p, self.zoom_pct, self.pan_px)
        reveal = anim_p(t, self.delay, 0.55)          # fondu + montée 18 px
        rise = int((1 - reveal) * 18)
        if self.offset_frame:                          # cadre doré décalé
            fr = Image.new("RGBA", (w, h), (0, 0, 0, 0))
            ImageDraw.Draw(fr).rectangle(
                [0, 0, w - 1, h - 1],
                outline=(*self.theme["accent"], int(150 * reveal)), width=2)
            canvas.alpha_composite(fr, (x + 20, y + 20 + rise))
        sh = self.shadow
        if reveal < 1:
            sh = sh.copy()
            sh.putalpha(sh.getchannel("A").point(
                lambda v: int(v * reveal)))
        canvas.alpha_composite(sh, (x - 45, y - 38 + rise))
        cw, ch = int(w * 1.10 / scale), int(h * 1.10 / scale)
        cx = (self.src.width - cw) // 2 + int(dx * 2)
        cy = (self.src.height - ch) // 2 + int(dy * 2)
        cx = max(0, min(cx, self.src.width - cw))
        cy = max(0, min(cy, self.src.height - ch))
        crop = self.src.crop((cx, cy, cx + cw, cy + ch)) \
                       .resize((w, h), Image.BILINEAR).convert("RGBA")
        crop.putalpha(self.mask.point(
            lambda v: int(v * reveal)) if reveal < 1 else self.mask)
        canvas.alpha_composite(crop, (x, y + rise))


# ------------------------------------------------------------------- scène
class Layer:
    """Sprite animé : fade + slide borné + scale léger, puis statique."""

    def __init__(self, sprite, x, y, delay=0.0, dur=0.45, dx=0, dy=18,
                 scale_from=1.0, easing="out_cubic", anchor="topleft",
                 draw_on=False):
        self.sprite, self.x, self.y = sprite, x, y
        self.delay, self.dur = delay, dur
        self.dx = max(-MAX_SLIDE_PX, min(MAX_SLIDE_PX, dx))
        self.dy = max(-MAX_SLIDE_PX, min(MAX_SLIDE_PX, dy))
        self.scale_from, self.easing = scale_from, easing
        self.anchor, self.draw_on = anchor, draw_on

    def render(self, canvas, t, text_motion="fade_slide_scale"):
        p = anim_p(t, self.delay, self.dur, self.easing)
        if p <= 0:
            return
        sp = self.sprite
        if self.draw_on:                    # filet qui se dessine
            keep = max(1, int(sp.width * clamp01(p)))
            sp = sp.crop((0, 0, keep, sp.height))
        move = text_motion == "fade_slide_scale"
        ox = int(self.dx * (1 - p)) if move else 0
        oy = int(self.dy * (1 - p)) if move else 0
        scale = 1.0
        if move and self.scale_from != 1.0:
            scale = self.scale_from + (1 - self.scale_from) * p
        if scale != 1.0:
            sp = sp.resize((max(1, int(sp.width * scale)),
                            max(1, int(sp.height * scale))), Image.BILINEAR)
        if p < 1:
            sp = sp.copy()
            sp.putalpha(sp.getchannel("A").point(
                lambda v: int(v * clamp01(p))))
        x, y = self.x + ox, self.y + oy
        if self.anchor == "center":
            x -= sp.width // 2
            y -= sp.height // 2
        elif self.anchor == "topcenter":
            x -= sp.width // 2
        canvas.alpha_composite(sp, (int(x), int(y)))


class Scene:
    _bg_cache, _ghost_cache, _frame_cache = {}, {}, {}

    def __init__(self, dur, theme, ghost="M", transition="wipe"):
        self.dur, self.theme = dur, theme
        self.transition = transition        # vers la scène suivante
        key = theme["id"]
        if key not in Scene._bg_cache:      # fond/grain partagés par thème
            Scene._bg_cache[key] = background(theme)
            Scene._frame_cache[key] = frame_sprite(W - 56, H - 56, theme)
        self.bg = Scene._bg_cache[key]
        gk = (key, ghost)
        if ghost and gk not in Scene._ghost_cache:
            Scene._ghost_cache[gk] = ghost_letter(theme, ghost)
        self.ghost = Scene._ghost_cache.get(gk) if ghost else None
        self.photos, self.layers = [], []
        self.index, self.total = 0, 1

    def add_photo(self, *a, **kw):
        self.photos.append(PhotoLayer(*a, theme=self.theme, **kw))
        return self

    def add(self, sprite, x, y, **kw):
        self.layers.append(Layer(sprite, x, y, **kw))
        return self

    def render(self, t, text_motion="fade_slide_scale"):
        th = self.theme
        p = clamp01(t / self.dur)
        # parallaxe fond : crop glissant lent (<= 16 px sur la scène)
        off = int(8 + 16 * ease_in_out(p))
        canvas = self.bg.crop((off, 14, off + W, 14 + H)).convert("RGBA")
        if self.ghost:                      # filigrane en contre-parallaxe
            gx = int(W - self.ghost.width * 0.72 - 26 * ease_in_out(p))
            canvas.alpha_composite(self.ghost, (gx, 240))
        # cadre éditorial plein écran (dans la zone sûre haute)
        canvas.alpha_composite(Scene._frame_cache[th["id"]], (28, 28))
        for ph in self.photos:
            ph.render(canvas, t, self.dur)
        for ly in self.layers:
            ly.render(canvas, t, text_motion)
        canvas.alpha_composite(
            progress_sprite(th, (self.index + p) / self.total,
                            self.index, self.total), (100, H - 120))
        return canvas.convert("RGB")


# -------------------------------------------------------------- transitions
def apply_transition(prev, nxt, p, kind, theme):
    """Transition <= 0,30 s : wipe diagonal, rideau, morph arche, fondu."""
    p = ease_in_out(clamp01(p))
    if kind == "fade" or p >= 1:
        return Image.blend(prev, nxt, p)
    out = prev.copy()
    mask = Image.new("L", (W, H), 0)
    d = ImageDraw.Draw(mask)
    if kind == "wipe":                      # diagonale douce
        x = int((W + 420) * p) - 210
        d.polygon([(0, 0), (x, 0), (x - 420, H), (0, H)], fill=255)
        mask = mask.filter(ImageFilter.GaussianBlur(28))
    elif kind == "curtain":                 # deux panneaux se rejoignent
        half = int(W / 2 * p)
        d.rectangle([0, 0, half, H], fill=255)
        d.rectangle([W - half, 0, W, H], fill=255)
        mask = mask.filter(ImageFilter.GaussianBlur(10))
        edge = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ed = ImageDraw.Draw(edge)
        for ex in (half, W - half):
            ed.line([(ex, 0), (ex, H)], fill=(*theme["accent"], 220), width=3)
        out = Image.composite(nxt, out, mask).convert("RGBA")
        out.alpha_composite(edge)
        return out.convert("RGB")
    elif kind == "arch_morph":              # arche qui s'ouvre depuis centre
        rw = int(W * 0.94 * p) + 2
        rh = int(H * 1.02 * p) + 2
        m = shape_mask(rw, rh, "arch")
        mask.paste(m, ((W - rw) // 2, (H - rh) // 2))
        mask = mask.filter(ImageFilter.GaussianBlur(6))
    else:
        raise ValueError(f"transition inconnue {kind!r}")
    return Image.composite(nxt, out, mask)


TRANSITIONS = ("wipe", "curtain", "arch_morph", "fade")


# ------------------------------------------------------------------- rendu
def render_video(scenes, out, fps=30, audio=None, text_motion="fade_slide_scale",
                 transition_dur=MAX_TRANSITION_S, crf=18):
    """Rend les scènes en MP4 1080x1920 (pipe PIL -> ffmpeg).

    La transition occupe les `transition_dur` dernières secondes de chaque
    scène (la suivante démarre pendant la révélation). Audio optionnel :
    lit existant, fondu entrée/sortie, loudnorm -14 LUFS.
    """
    for i, s in enumerate(scenes):
        s.index, s.total = i, len(scenes)
    total = sum(s.dur for s in scenes)
    starts, t = [], 0.0
    for s in scenes:
        starts.append(t)
        t += s.dur
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    cmd = ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo",
           "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(fps), "-i", "-"]
    if audio:
        cmd += ["-i", str(audio)]
    cmd += ["-c:v", "libx264", "-crf", str(crf), "-preset", "veryfast",
            "-pix_fmt", "yuv420p", "-r", str(fps)]
    if audio:
        cmd += ["-map", "0:v", "-map", "1:a", "-af",
                f"atrim=0:{total:.2f},asetpts=PTS-STARTPTS,volume=0.5,"
                f"afade=t=in:d=0.6,afade=t=out:st={total - 1.2:.2f}:d=1.2,"
                "loudnorm=I=-14:TP=-1.5:LRA=11,aresample=48000",
                "-c:a", "aac", "-b:a", "160k", "-ar", "48000"]
    cmd += ["-t", f"{total:.2f}", "-movflags", "+faststart", str(out)]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    n = int(round(total * fps))
    try:
        for f in range(n):
            tt = f / fps
            i = max(k for k, st in enumerate(starts) if tt >= st)
            local = tt - starts[i]
            frame = scenes[i].render(local, text_motion)
            remain = scenes[i].dur - local
            if i + 1 < len(scenes) and remain <= transition_dur:
                p = 1 - remain / transition_dur
                nxt = scenes[i + 1].render(p * transition_dur, text_motion)
                frame = apply_transition(frame, nxt, p,
                                         scenes[i].transition,
                                         scenes[i].theme)
            proc.stdin.write(frame.tobytes())
    finally:
        proc.stdin.close()
        proc.wait()
    if proc.returncode != 0:
        raise RuntimeError(f"ffmpeg a échoué ({proc.returncode}) sur {out}")
    return {"out": str(out), "duration_s": round(total, 2), "frames": n,
            "fps": fps, "size": out.stat().st_size}


# ------------------------------------------------------------- démo boutique
def _eyebrow(theme, text, size=34):
    return text_sprite(text.upper(), "sans_med", size,
                       (*theme["accent"], 255), tracking=10)


def _body(theme, text, size=46, align="center", soft=False, med=False):
    return text_sprite(text, "sans_med" if med else "sans", size,
                       (*(theme["ink_soft"] if soft else theme["ink"]), 255),
                       align=align, leading=1.35)


def _side_label(theme, text):
    sp = text_sprite(text.upper(), "sans_med", 28,
                     (*theme["ink_soft"], 200), tracking=8)
    return sp.rotate(90, expand=True)


def _qr_sprite(url, px=380):
    sys.path.insert(0, str(ROOT / "vendor"))
    import segno
    qr = segno.make(url, error="m", boost_error=False)
    matrix = [list(r) for r in qr.matrix]
    n, quiet = len(matrix), 4
    cell = px // (n + 2 * quiet)
    size = cell * (n + 2 * quiet)
    im = Image.new("RGBA", (size + 36, size + 36), (255, 255, 255, 255))
    d = ImageDraw.Draw(im)
    for r, row in enumerate(matrix):
        for c, v in enumerate(row):
            if v:
                x, y = 18 + (c + quiet) * cell, 18 + (r + quiet) * cell
                d.rectangle([x, y, x + cell - 1, y + cell - 1],
                            fill=(20, 14, 18, 255))
    return im


def build_boutique_demo(photos, theme_name="ivoire-prune",
                        brand="Maison Lina", product="Sac en cuir",
                        price="349 DH", url="https://maisonlina.example/sac",
                        specs=("Anse chaîne dorée", "Breloque cerises amovible",
                               "Coloris noir ou crème",
                               "Porté main ou épaule")):
    """Storyboard démo 6 scènes / ~20 s (photos = 4 vues réelles)."""
    if len(photos) < 4:
        raise ValueError("4 photos produit requises (vues multiples)")
    th = get_theme(theme_name)
    initials = "".join(w[0] for w in brand.split()[:2]).upper()
    scenes = []

    # 1 — Héro arche + badge prix
    s = Scene(3.6, th, ghost=initials[0], transition="wipe")
    s.add(monogram_sprite(th, initials, 46, brand), 100, 104, delay=0.05)
    s.add(_eyebrow(th, "Nouvelle collection"), W // 2, 272,
          anchor="topcenter", delay=0.15)
    s.add_photo(photos[0], (230, 352, 620, 742), delay=0.1)
    s.add(price_badge_sprite(th, price), 812, 1010, anchor="center",
          delay=0.85, dur=0.55, scale_from=0.6, easing="out_back", dy=0)
    s.add(headline_sprite([("Le sac ", False), ("signature", True)],
                          104, th["ink"], th["accent"]),
          W // 2, 1148, anchor="topcenter", delay=0.45)
    s.add(hairline_sprite(180, th["accent"], 3), W // 2 - 90, 1336,
          delay=0.75, dur=0.5, draw_on=True, dy=0)
    s.add(_body(th, "Cuir souple, chaîne dorée", 44, soft=True),
          W // 2, 1372, anchor="topcenter", delay=0.85)
    s.add(_side_label(th, f"{brand} — Atelier"), 58, 900, delay=0.6)
    s.add(_eyebrow(th, "Paiement à la livraison — 24 à 48 h", 24),
          W // 2, 1496, anchor="topcenter", delay=1.05)
    scenes.append(s)

    # 2 — Split éditorial coloris crème + vignette noir
    s = Scene(3.2, th, ghost="C", transition="curtain")
    s.add_photo(photos[2], (442, 216, 538, 717), delay=0.05)
    s.add(_eyebrow(th, "Coloris", 32), 104, 330, delay=0.2)
    s.add(headline_sprite([("Crème", False)], 110, th["ink"], th["accent"]),
          96, 392, delay=0.3)
    s.add(headline_sprite([("ivoire", True)], 110, th["ink"], th["accent"]),
          96, 514, delay=0.42)
    s.add(hairline_sprite(120, th["accent"], 3), 104, 688,
          delay=0.6, dur=0.45, draw_on=True, dy=0)
    s.add(_body(th, "Un ivoire\nlumineux, qui\nva avec tout.", 40,
                align="left", soft=True), 104, 730, delay=0.7)
    s.add_photo(photos[0], (104, 1052, 252, 252), shape="circle",
                offset_frame=False, delay=0.9)
    s.add(_eyebrow(th, "Aussi en noir", 28), 392, 1112, delay=1.05)
    s.add(_body(th, "Même chaîne dorée,\nmême breloque cerises.", 38,
                align="left", soft=True), 392, 1168, delay=1.15)
    s.add(hairline_sprite(872, th["ink"], 1), 104, 1408,
          delay=1.25, dur=0.45, draw_on=True, dy=0)
    s.add(_eyebrow(th, "Noir ou crème — 349 DH", 26), W // 2, 1448,
          anchor="topcenter", delay=1.35)
    scenes.append(s)

    # 3 — Duo porté main / épaule, cadres décalés
    s = Scene(3.4, th, ghost="P", transition="arch_morph")
    s.add(_eyebrow(th, "Deux façons de le porter", 30), W // 2, 168,
          anchor="topcenter", delay=0.1)
    s.add_photo(photos[1], (96, 272, 536, 684), shape="rounded", delay=0.15)
    s.add_photo(photos[3], (456, 628, 536, 684), shape="rounded", delay=0.35)
    s.add(_eyebrow(th, "Main", 30), 120, 982, delay=0.7)
    s.add(_eyebrow(th, "Épaule", 30), 480, 1338, delay=0.9)
    s.add(headline_sprite([("Porté ", False), ("partout", True)],
                          96, th["ink"], th["accent"]),
          W // 2, 1406, anchor="topcenter", delay=0.8)
    s.add(_body(th, "Main le jour, épaule le soir.", 40, soft=True),
          W // 2, 1548, anchor="topcenter", delay=0.95)
    scenes.append(s)

    # 4 — Détail chaîne/breloque + fiche specs en cascade
    s = Scene(3.6, th, ghost="D", transition="wipe")
    s.add(_eyebrow(th, "Le détail"), 104, 168, delay=0.1)
    s.add_photo(photos[0], (100, 248, 880, 726), shape="rounded",
                crop=(0.36, 0.26, 1.0, 0.98), delay=0.1)
    for i, spec in enumerate(specs[:4]):
        y = 1052 + i * 108
        s.add(hairline_sprite(872, th["ink"], 1), 104, y - 26,
              delay=0.5 + i * 0.14, dur=0.4, draw_on=True, dy=0)
        s.add(_body(th, f"—   {spec}", 44, align="left", med=True),
              104, y, delay=0.55 + i * 0.14, dy=14)
    scenes.append(s)

    # 5 — Prix monumental
    s = Scene(3.0, th, ghost="€", transition="fade")
    s.add_photo(photos[2], (342, 196, 396, 472), delay=0.05)
    s.add(_eyebrow(th, "Le prix, sans surprise", 30), W // 2, 726,
          anchor="topcenter", delay=0.3)
    s.add(text_sprite(price, "display_med", 196, (*th["ink"], 255)),
          W // 2, 788, anchor="topcenter", delay=0.45, dur=0.55,
          scale_from=0.92, dy=0)
    s.add(hairline_sprite(220, th["accent"], 3), W // 2 - 110, 1064,
          delay=0.8, dur=0.45, draw_on=True, dy=0)
    s.add(_body(th, "Livraison 24 à 48 h\nPaiement à la livraison\n"
                "Retours sous 14 jours", 44, soft=True),
          W // 2, 1112, anchor="topcenter", delay=0.9)
    s.add(monogram_sprite(th, initials, 40), W // 2, 1406,
          anchor="topcenter", delay=1.15, dy=0)
    scenes.append(s)

    # 6 — Fin complète : monogramme, marque, prix, QR, URL, CTA
    s = Scene(3.4, th, ghost=initials[0], transition="fade")
    s.add(monogram_sprite(th, initials, 92), W // 2, 292,
          anchor="topcenter", delay=0.05, scale_from=0.9, dy=0)
    s.add(headline_sprite([(brand, False)], 108, th["ink"], th["accent"]),
          W // 2, 552, anchor="topcenter", delay=0.25)
    s.add(_body(th, f"{product} — {price}", 46, soft=True),
          W // 2, 706, anchor="topcenter", delay=0.4)
    s.add(_qr_sprite(url, 372), W // 2, 818, anchor="topcenter",
          delay=0.55, scale_from=0.94, dy=0)
    s.add(_eyebrow(th, url.replace("https://", "").replace("http://", ""), 32),
          W // 2, 1272, anchor="topcenter", delay=0.8)
    s.add(_body(th, "Scannez le QR pour commander", 42, soft=True),
          W // 2, 1340, anchor="topcenter", delay=0.9)
    scenes.append(s)
    for i, sc in enumerate(scenes):
        sc.index, sc.total = i, len(scenes)
    return scenes


def contact_sheet(video, out, times, cols=4, thumb=(270, 480)):
    """Planche contact JPG aux temps donnés (contrôle visuel réel)."""
    frames = []
    for i, tt in enumerate(times):
        p = Path(out).with_name(f".sheet-{i}.jpg")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", str(tt),
                        "-i", str(video), "-frames:v", "1", str(p)],
                       check=True)
        frames.append(Image.open(p).convert("RGB").resize(thumb))
        p.unlink()
    rows = math.ceil(len(frames) / cols)
    sheet = Image.new("RGB", (cols * thumb[0], rows * thumb[1]), (255, 255, 255))
    for i, fr in enumerate(frames):
        sheet.paste(fr, ((i % cols) * thumb[0], (i // cols) * thumb[1]))
    sheet.save(out, quality=90)
    return str(out)


if __name__ == "__main__":
    import argparse, json
    ap = argparse.ArgumentParser(description="ShadowX Art — démo boutique")
    ap.add_argument("--theme", default="ivoire-prune", choices=sorted(THEMES))
    ap.add_argument("--photos", required=True,
                    help="4 photos produit séparées par des virgules")
    ap.add_argument("--out", default="exports/art-demo/art-boutique-demo-9x16.mp4")
    ap.add_argument("--audio", default=None)
    ap.add_argument("--text-motion", default="fade_slide_scale",
                    choices=("fade", "fade_slide_scale", "none"))
    a = ap.parse_args()
    scenes = build_boutique_demo(a.photos.split(","), a.theme)
    print(json.dumps(render_video(scenes, a.out, audio=a.audio,
                                  text_motion=a.text_motion),
                     ensure_ascii=False))
    print("QC animation:", qc_animation_block(text_motion=a.text_motion))
