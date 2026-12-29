#!/usr/bin/env python3
"""ShadowX Boutique v3 AR — version arabe pro (25 déc. 2026, vague 3).

Même boutique démo Maison Lina / متجر لينا que la v3 FR (sac 349 DH,
mêmes 4 photos sac_1..4, mêmes infos .example = commercial bloqué,
démo interne), rendue en arabe RTL niveau pro :

- Texte arabe LOGIQUE brut via PIL + RAQM (layout_engine implicite de
  libraqm, direction="rtl", language="ar") : lettres liées, ordre
  visuel correct, chiffres/prix gérés par l'algorithme bidi.
  JAMAIS arabic_reshaper + python-bidi avant PIL (double traitement =
  texte inversé/illisible, leçon Reel mariage 3joul 2026-11-15).
- Polices locales : Noto Kufi Arabic (titres/labels, géométrique pro),
  Noto Naskh Arabic Bold (mot accentué doré, équivalent de l'italique
  dorée FR), Noto Sans Arabic (corps). Aucun tracking sur l'arabe
  (l'espacement lettre à lettre casse les ligatures) : les eyebrows
  sont encadrés de filets dorés à la place.
- Layouts miroir RTL des 8 scènes FR (lecture droite -> gauche :
  monogramme en haut à droite, badge prix à gauche, textes alignés à
  droite, numéro de carte à droite, progression qui se remplit depuis
  la droite, lettre fantôme arabe). Réutilise art/photo/audio/template
  AR sans modifier le code FR (tests FR inchangés).
- Voix Edge AR (ar-EG-SalmaNeural, presets audio_pro) si le service
  répond, budget d'essais plafonné ; sinon fallback honnête
  musique + SFX + captions brûlées (les voix AR en cache du salon
  الياسمين ne sont PAS réutilisables : autre marque, autre prix).

Porte de livraison : shadowx_qc_visuel.assert_qc_visuel (score >= 70,
aucun bloqueur) + mesures audio (LUFS/TP/écart A/V/silences) + QR.
"""
import hashlib, json, os, subprocess, sys, time
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont, features

ROOT = Path(__file__).parent
sys.path.insert(0, str(ROOT))
import shadowx_art as art
import shadowx_audio_pro as audio_pro
import shadowx_boutique_v3 as v3
import shadowx_photo as photo
from shadowx_qc_visuel import assert_qc_visuel
from shadowx_templates_pro import build_storyboard_pro, DURATIONS

W, H = art.W, art.H
RAQM = bool(features.check("raqm"))
_NOTO = "/usr/share/fonts/truetype/noto/"
FONT_FILES_AR = {
    "kufi":        [_NOTO + "NotoKufiArabic-Regular.ttf"],
    "kufi_med":    [_NOTO + "NotoKufiArabic-Medium.ttf"],
    "kufi_semi":   [_NOTO + "NotoKufiArabic-SemiBold.ttf"],
    "kufi_bold":   [_NOTO + "NotoKufiArabic-Bold.ttf"],
    "naskh":       [_NOTO + "NotoNaskhArabic-Regular.ttf"],
    "naskh_med":   [_NOTO + "NotoNaskhArabic-Medium.ttf"],
    "naskh_bold":  [_NOTO + "NotoNaskhArabic-Bold.ttf"],
    "sans_ar":     [_NOTO + "NotoSansArabic-Regular.ttf"],
    "sans_ar_med": [_NOTO + "NotoSansArabic-Medium.ttf"],
    "sans_ar_semi": [_NOTO + "NotoSansArabic-SemiBold.ttf"],
}
_font_cache = {}


def font_ar(role, size):
    key = (role, int(size))
    if key not in _font_cache:
        for p in FONT_FILES_AR[role]:
            if Path(p).exists():
                _font_cache[key] = ImageFont.truetype(p, int(size))
                break
        else:
            raise FileNotFoundError(f"police arabe absente: {role}")
    return _font_cache[key]


def font_ar_path(role):
    for p in FONT_FILES_AR[role]:
        if Path(p).exists():
            return p
    return None


# ------------------------------------------------------- texte arabe RAQM
def _measure(draw, text, fnt):
    """Largeur d'avance RAQM (direction rtl) du texte logique brut."""
    return draw.textlength(text, font=fnt, direction="rtl", language="ar")


def _draw_ar(draw, xy, text, fnt, fill):
    draw.text(xy, text, font=fnt, fill=fill,
              direction="rtl", language="ar")


def _crop_ink(im, pad=6):
    bbox = im.getchannel("A").getbbox()
    if bbox is None:
        return im
    x0 = max(0, bbox[0] - pad); y0 = max(0, bbox[1] - pad)
    x1 = min(im.width, bbox[2] + pad); y1 = min(im.height, bbox[3] + pad)
    return im.crop((x0, y0, x1, y1))


def ar_sprite(text, role, size, fill, align="center", leading=1.5):
    """Sprite RGBA de texte arabe (multi-ligne), fond transparent.

    align = alignement des lignes entre elles ("right" = bords droits
    alignés, lecture RTL ; "center" ; "left"). Le sprite est rogné sur
    l'encre : centrer le sprite centre l'encre réelle.
    """
    if not RAQM:
        raise RuntimeError("RAQM absent de Pillow : arabe non rendable "
                           "correctement (ligatures/RTL)")
    fnt = font_ar(role, size)
    probe = ImageDraw.Draw(Image.new("RGBA", (8, 8)))
    lines = text.split("\n")
    widths = [_measure(probe, ln, fnt) for ln in lines]
    lh = int(size * leading)
    pad = int(size * 0.45) + 8          # marge ascendantes/descendantes
    w = int(max(widths)) + 2 * pad
    h = lh * len(lines) + 2 * pad
    im = Image.new("RGBA", (max(w, 1), max(h, 1)), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    for i, ln in enumerate(lines):
        if align == "right":
            x = pad + (max(widths) - widths[i])
        elif align == "center":
            x = pad + (max(widths) - widths[i]) / 2
        else:
            x = pad
        _draw_ar(d, (x, pad + i * lh), ln, fnt, fill)
    return _crop_ink(im)


def headline_ar(parts, size, ink, accent):
    """Titre arabe mixte : [(texte logique, accentué_bool), ...].

    Ordre logique = ordre de lecture RTL : la 1re partie est à DROITE.
    Coupure uniquement aux frontières de mots (sinon ligature cassée
    entre parties). Mot accentué en Naskh Bold doré (signature
    éditoriale, équivalent de l'italique dorée FR).
    """
    if not RAQM:
        raise RuntimeError("RAQM absent de Pillow")
    probe = ImageDraw.Draw(Image.new("RGBA", (8, 8)))
    fonts, widths = [], []
    for text, acc in parts:
        f = font_ar("naskh_bold" if acc else "kufi_semi",
                    int(size * 1.08) if acc else size)
        fonts.append(f)
        widths.append(_measure(probe, text, f))
    pad = int(size * 0.45) + 8
    im = Image.new("RGBA", (int(sum(widths)) + 2 * pad,
                            int(size * 1.7) + 2 * pad), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    cursor_right = pad + sum(widths)    # on pose de droite à gauche
    for (text, acc), f, wd in zip(parts, fonts, widths):
        x = cursor_right - wd
        _draw_ar(d, (x, pad), text, f,
                 (*accent, 255) if acc else (*ink, 255))
        cursor_right = x
    return _crop_ink(im)


def eyebrow_ar(theme, text, size=34):
    """Eyebrow arabe : Kufi Medium doré encadré de filets (pas de
    tracking : il casserait les ligatures)."""
    sp = ar_sprite(text, "kufi_med", size, (*theme["accent"], 255))
    line_w, gap = 46, 20
    w = sp.width + 2 * (line_w + gap)
    im = Image.new("RGBA", (w, sp.height), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    y = sp.height // 2
    d.line([(0, y), (line_w, y)], fill=(*theme["accent"], 200), width=2)
    d.line([(w - line_w, y), (w, y)], fill=(*theme["accent"], 200), width=2)
    im.alpha_composite(sp, (line_w + gap, 0))
    return im


def pill_ar(theme, text, size=32, pad_x=44, pad_y=20, dark=False):
    sp = ar_sprite(text, "kufi_med", size,
                   (*(theme["on_accent"] if dark else theme["ink"]), 255))
    w, h = sp.width + 2 * pad_x, sp.height + 2 * pad_y
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    fill = (*theme["ink"], 255) if dark else (*theme["soft"], 242)
    d.rounded_rectangle([1, 1, w - 2, h - 2], h // 2, fill=fill,
                        outline=(*theme["accent"], 200), width=2)
    im.alpha_composite(sp, (pad_x, pad_y))
    return im


def info_card_ar(theme, num, title, sub, w=872, h=196):
    """Carte info RTL : numéro dans un anneau à DROITE, textes alignés
    à droite (miroir de la carte FR)."""
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([2, 2, w - 3, h - 3], 36,
                        fill=(*theme["soft"], 246),
                        outline=(*theme["accent"], 170), width=2)
    cx = w - 96
    d.ellipse([cx - 52, h // 2 - 52, cx + 52, h // 2 + 52],
              outline=(*theme["accent"], 255), width=3)
    fn = art.font("display_med", 56)
    tw = d.textlength(num, font=fn)
    d.text((cx - tw / 2, h // 2 - 38), num, font=fn,
           fill=(*theme["accent"], 255))
    right = w - 196
    size = 48
    sp = ar_sprite(title, "kufi_semi", size, (*theme["ink"], 255))
    while sp.width > right - 40 and size > 34:   # auto-fit, jamais hors carte
        size -= 2
        sp = ar_sprite(title, "kufi_semi", size, (*theme["ink"], 255))
    im.alpha_composite(sp, (right - sp.width, 30))
    sp2 = ar_sprite(sub, "sans_ar", 40, (*theme["ink_soft"], 255))
    im.alpha_composite(sp2, (right - sp2.width, 112))
    return im


def spec_row_ar(theme, num, text, w=872, h=104):
    """Ligne spec RTL : numéro doré à droite, texte aligné à droite."""
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    fn = art.font("display_med", 48)
    tw = d.textlength(num, font=fn)
    d.text((w - tw, 18), num, font=fn, fill=(*theme["accent"], 255))
    d.line([(0, h - 6), (w - 110, h - 6)], fill=(*theme["ink"], 60), width=1)
    sp = ar_sprite(text, "kufi_med", 46, (*theme["ink"], 255))
    im.alpha_composite(sp, (w - 110 - sp.width, 14))
    return im


def badge_ar(theme, price, label="السعر", r=126):
    """Sceau prix arabe : disque doré, prix Kufi Bold auto-fit + label."""
    im = Image.new("RGBA", (2 * r + 8, 2 * r + 8), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.ellipse([4, 4, 2 * r + 4, 2 * r + 4], fill=(*theme["accent"], 255))
    d.ellipse([16, 16, 2 * r - 8, 2 * r - 8],
              outline=(*theme["on_accent"], 170), width=2)
    size = 74
    sp = ar_sprite(price, "kufi_bold", size, (*theme["on_accent"], 255))
    while sp.width > r * 1.52 and size > 34:
        size -= 4
        sp = ar_sprite(price, "kufi_bold", size, (*theme["on_accent"], 255))
    im.alpha_composite(sp, (r + 4 - sp.width // 2, r - 54))
    lab = ar_sprite(label, "kufi_med", 30, (*theme["on_accent"], 235))
    im.alpha_composite(lab, (r + 4 - lab.width // 2, r + 32))
    return im


def monogram_ar(theme, wordmark, r=46, initials="ML"):
    """Monogramme ML + wordmark arabe à sa GAUCHE (lecture RTL :
    le sceau d'abord, à droite, le nom ensuite vers la gauche)."""
    wm = ar_sprite(wordmark, "kufi_med", 42, (*theme["ink"], 255))
    gap = 26
    w = 2 * r + 4 + gap + wm.width
    im = Image.new("RGBA", (w, 2 * r + 4), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    cx = w - r - 2
    d.ellipse([cx - r, 2, cx + r, 2 * r + 2],
              outline=(*theme["accent"], 255), width=3)
    d.ellipse([cx - r + 9, 11, cx + r - 9, 2 * r - 7],
              outline=(*theme["accent"], 130), width=1)
    f = art.font("display_med", int(r * 0.82))
    tw = d.textlength(initials, font=f)
    d.text((cx - tw / 2, r - f.size / 2 - 2), initials, font=f,
           fill=(*theme["ink"], 255))
    im.alpha_composite(wm, (0, r + 2 - wm.height // 2))
    return im


def ghost_ar(theme, letter, size=980):
    """Lettre arabe fantôme en filigrane (alpha ~6 %)."""
    sp = ar_sprite(letter, "naskh", size,
                   (*theme["ghost"], 15 if not theme["dark"] else 22),
                   leading=1.15)
    return sp


class GhostLayer:
    """Fantôme arabe dans la pile photos (sous le produit), dérive
    lente en contre-parallaxe comme le ghost FR."""

    def __init__(self, sprite, x, y, delay=0.0):
        self.sprite, self.x, self.y, self.delay = sprite, x, y, delay

    def render(self, canvas, t, dur):
        reveal = art.anim_p(t, self.delay, 0.55)
        if reveal <= 0:
            return
        p = art.ease_in_out(art.clamp01(t / max(dur, 0.01)))
        sp = self.sprite
        if reveal < 1:
            sp = sp.copy()
            sp.putalpha(sp.getchannel("A").point(
                lambda v: int(v * reveal)))
        canvas.alpha_composite(sp, (int(self.x + 26 * p), self.y))


def progress_ar(theme, p, index, total, width=880):
    """Progression RTL : filet qui se remplit depuis la DROITE,
    compteur à gauche (miroir de art.progress_sprite)."""
    im = Image.new("RGBA", (width, 44), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.line([(0, 4), (width, 4)], fill=(*theme["ink"], 55), width=2)
    fill_w = int(width * art.clamp01(p))
    d.line([(width - fill_w, 4), (width, 4)],
           fill=(*theme["accent"], 255), width=3)
    txt = f"{index + 1:02d} / {total:02d}"
    f = art.font("sans_med", 28)
    art.draw_tracked(d, (0, 14), txt, f, (*theme["ink_soft"], 255), 4)
    return im


class SceneAr(art.Scene):
    """Scène art avec progression RTL et sans ghost latin (le fantôme
    arabe est un GhostLayer dans la pile photos)."""

    def __init__(self, dur, theme, transition="wipe"):
        super().__init__(dur, theme, ghost=None, transition=transition)

    def render(self, t, text_motion="fade_slide_scale"):
        th = self.theme
        p = art.clamp01(t / self.dur)
        off = int(8 + 16 * art.ease_in_out(p))
        canvas = self.bg.crop((off, 14, off + W, 14 + H)).convert("RGBA")
        canvas.alpha_composite(
            art.Scene._frame_cache[th["id"]], (28, 28))
        for ph in self.photos:
            ph.render(canvas, t, self.dur)
        for ly in self.layers:
            ly.render(canvas, t, text_motion)
        canvas.alpha_composite(
            progress_ar(th, (self.index + p) / self.total,
                        self.index, self.total), (100, H - 120))
        return canvas.convert("RGB")


def add_right(scene, sprite, right_x, y, **kw):
    """Pose un sprite par son bord DROIT (alignement RTL)."""
    scene.add(sprite, right_x - sprite.width, y, **kw)


# ------------------------------------------------------------------ scènes
def build_scenes_ar(req, durations, prep):
    """8 scènes miroir RTL des scènes v3 FR (mêmes rôles/photos)."""
    th = art.get_theme("ivoire-prune")
    brand, price, url = req["brand"], req["price"], req["url"]
    specs = req["specs"]
    cut_noir, cut_creme = prep["cutouts"][0], prep["cutouts"][2]
    prep_im = prep["prepared"]
    scenes = []
    ghosts = ["ل", "س", "ك", "أ", "م", "د", "ت", "ل"]

    def scene(i, transition):
        s = SceneAr(durations[i], th, transition=transition)
        s.index, s.total = i, 8
        g = ghost_ar(th, ghosts[i])
        s.photos.append(GhostLayer(g, W - int(g.width * 0.78), 220))
        return s

    def body(text, size=44, align="center", soft=True, leading=1.5):
        return ar_sprite(text, "sans_ar", size,
                         (*(th["ink_soft"] if soft else th["ink"]), 255),
                         align=align, leading=leading)

    # 1 — HOOK : produit plein cadre, prix dès 0,60 s (badge à gauche)
    s = scene(0, "wipe")
    s.photos.append(v3.SpriteLayer(v3.arch_backdrop(th, 760, 880),
                                   W // 2, 300))
    mono = monogram_ar(th, brand, 46)
    s.add(mono, 980 - mono.width, 100, delay=0.0, dur=0.3)
    s.add(eyebrow_ar(th, "تشكيلة جديدة"), W // 2, 238,
          anchor="topcenter", delay=0.05, dur=0.35)
    s.photos.append(v3.ProductLayer(cut_noir, W // 2, 330, 700, delay=0.0,
                                    reveal_dur=0.30, reflection=False))
    s.add(badge_ar(th, price, r=126), 274, 1018,
          anchor="center", delay=0.60, dur=0.55, scale_from=0.6,
          easing="out_back", dy=0)
    s.add(headline_ar([("الحقيبة ", False), ("المميزة", True)],
                      104, th["ink"], th["accent"]),
          W // 2, 1172, anchor="topcenter", delay=0.25)
    s.add(art.hairline_sprite(180, th["accent"], 3), W // 2 - 90, 1362,
          delay=0.75, dur=0.5, dy=0)
    s.add(body("جلد ناعم، سلسلة ذهبية"), W // 2, 1396,
          anchor="topcenter", delay=0.85)
    s.add(pill_ar(th, "الدفع عند الاستلام، 24 إلى 48 ساعة", 32),
          W // 2, 1484, anchor="topcenter", delay=1.05)
    scenes.append(s)

    # 2 — DETAIL : macro chaîne/cerises + spec n°1, textes à droite
    s = scene(1, "curtain")
    _w, _h = prep_im[0].size
    macro_src = prep_im[0].crop((int(_w*0.38), int(_h*0.18), _w, int(_h*0.96)))
    macro = photo.cover_crop(macro_src, 880, 940, focus=(0.62, 0.55))
    s.photos.append(v3.CardLayer(photo.rounded_card(macro, 880, 940),
                                 100, 196, delay=0.08, zoom_pct=2.6,
                                 pan=(-12, 0)))
    add_right(s, eyebrow_ar(th, "التفاصيل"), 976, 120, delay=0.1)
    add_right(s, headline_ar([("سلسلة ", False), ("ذهبية", True)],
                             100, th["ink"], th["accent"]),
              980, 1196, delay=0.4)
    add_right(s, body("زينة كرز قابلة للإزالة،\nجلد محبب يدوم.",
                      align="right"), 976, 1362, delay=0.6)
    add_right(s, pill_ar(th, specs[0], 32), 976, 1504, delay=0.85)
    scenes.append(s)

    # 3 — VUES : produit crème à gauche, texte à droite (miroir FR)
    s = scene(2, "arch_morph")
    s.photos.append(v3.SpriteLayer(v3.arch_backdrop(th, 620, 820),
                                   380, 210))
    s.photos.append(v3.ProductLayer(cut_creme, 380, 330, 620, delay=0.1,
                                    zoom_pct=2.2))
    add_right(s, eyebrow_ar(th, "الألوان", 32), 976, 300, delay=0.2)
    add_right(s, headline_ar([("كريمي", False)], 108,
                             th["ink"], th["accent"]), 984, 362, delay=0.3)
    add_right(s, headline_ar([("عاجي", True)], 108,
                             th["ink"], th["accent"]), 984, 486, delay=0.42)
    s.add(art.hairline_sprite(120, th["accent"], 3), 976 - 120, 660,
          delay=0.6, dur=0.45, dy=0)
    add_right(s, body("عاجي مضيء،\nيليق بكل\nالإطلالات.", 42,
                      align="right"), 976, 704, delay=0.7)
    circ = photo.cover_crop(prep_im[0], 300, 300, focus=(0.5, 0.55))
    circ_rgba = circ.convert("RGBA")
    circ_rgba.putalpha(art.shape_mask(300, 300, "circle"))
    s.photos.append(v3.CardLayer(circ_rgba, 676, 1010, delay=0.9,
                                 zoom_pct=2.0))
    add_right(s, eyebrow_ar(th, "متوفرة أيضًا بالأسود", 30),
              640, 1076, delay=1.05)
    add_right(s, body("نفس السلسلة الذهبية،\nنفس زينة الكرز.", 40,
                      align="right"), 640, 1132, delay=1.15)
    s.add(pill_ar(th, f"أسود أو كريمي، {price}", 34, dark=True),
          W // 2, 1420, anchor="topcenter", delay=1.3)
    scenes.append(s)

    # 4 — BENEFICE : duo porté main / épaule (cartes miroir)
    s = scene(3, "wipe")
    s.add(eyebrow_ar(th, "طريقتان لحملها", 32), W // 2, 132,
          anchor="topcenter", delay=0.1)
    main = photo.cover_crop(prep_im[1], 540, 660, focus=(0.5, 0.45))
    epaule = photo.cover_crop(prep_im[3], 540, 660, focus=(0.55, 0.5))
    s.photos.append(v3.CardLayer(photo.rounded_card(main, 540, 660),
                                 448, 232, delay=0.15, zoom_pct=2.0,
                                 pan=(8, 6)))
    s.photos.append(v3.CardLayer(photo.rounded_card(epaule, 540, 660),
                                 88, 560, delay=0.35, zoom_pct=2.0,
                                 pan=(-8, -6)))
    add_right(s, pill_ar(th, "باليد", 30), 960, 916, delay=0.7)
    add_right(s, pill_ar(th, "على الكتف", 30), 600, 1244, delay=0.9)
    s.add(headline_ar([("أناقة ", False), ("يومية", True)],
                      100, th["ink"], th["accent"]),
          W // 2, 1330, anchor="topcenter", delay=0.8)
    s.add(body("باليد نهارًا، وعلى الكتف مساءً.", 42),
          W // 2, 1492, anchor="topcenter", delay=0.95)
    scenes.append(s)

    # 5 — FICHE : specs numérotées RTL en cascade
    s = scene(4, "curtain")
    band = photo.cover_crop(prep_im[0], 880, 430, focus=(0.62, 0.55))
    s.photos.append(v3.CardLayer(photo.rounded_card(band, 880, 430),
                                 100, 208, delay=0.08, zoom_pct=1.6,
                                 pan=(0, 10)))
    add_right(s, eyebrow_ar(th, "بطاقة المنتج"), 976, 120, delay=0.1)
    add_right(s, headline_ar([("المواصفات ", False), ("الكاملة", True)],
                             82, th["ink"], th["accent"]),
              980, 742, delay=0.35)
    for i, spec in enumerate(specs[:4]):
        s.add(spec_row_ar(th, f"0{i+1}", spec), 104, 872 + i * 128,
              delay=0.55 + i * 0.16, dy=14)
    s.add(pill_ar(th, "فحص قبل الإرسال", 30),
          W // 2, 1436, anchor="topcenter", delay=1.3)
    scenes.append(s)

    # 6 — PRIX : monumental + infos de confiance
    s = scene(5, "fade")
    s.photos.append(v3.SpriteLayer(v3.arch_backdrop(th, 560, 620),
                                   W // 2, 150))
    s.photos.append(v3.ProductLayer(cut_creme, W // 2, 230, 480, delay=0.08,
                                    zoom_pct=2.6, reflection=False))
    s.add(eyebrow_ar(th, "السعر، دون مفاجآت", 32), W // 2, 812,
          anchor="topcenter", delay=0.3)
    size = 196
    price_sp = ar_sprite(price, "kufi_bold", size, (*th["ink"], 255),
                         leading=1.25)
    while price_sp.width > 880 and size > 90:
        size -= 8
        price_sp = ar_sprite(price, "kufi_bold", size, (*th["ink"], 255),
                             leading=1.25)
    s.add(price_sp, W // 2, 856, anchor="topcenter", delay=0.45, dur=0.55,
          scale_from=0.92, dy=0)
    s.add(art.hairline_sprite(220, th["accent"], 3), W // 2 - 110, 1164,
          delay=0.8, dur=0.45, dy=0)
    s.add(body(f"{req['delivery']}\n{req['payment']}\n{req['returns']}",
               46, leading=1.55),
          W // 2, 1208, anchor="topcenter", delay=0.9)
    s.add(art.monogram_sprite(th, "ML", 42), W // 2, 1452,
          anchor="topcenter", delay=1.15, dy=0)
    scenes.append(s)

    # 7 — INFOS : cartes livraison / paiement / retours RTL
    s = scene(6, "wipe")
    s.add(eyebrow_ar(th, "طلب بسيط", 32), W // 2, 150,
          anchor="topcenter", delay=0.1)
    s.add(headline_ar([("التوصيل ", False), ("والإرجاع", True)],
                      96, th["ink"], th["accent"]),
          W // 2, 212, anchor="topcenter", delay=0.25)
    cards = [("01", req["delivery"], "يُرسل مع التتبع"),
             ("02", req["payment"], "الدفع نقدًا عند الوصول"),
             ("03", req["returns"], "استبدال دون رسوم")]
    for i, (num, title, sub) in enumerate(cards):
        s.add(info_card_ar(th, num, title, sub), 104, 420 + i * 252,
              delay=0.45 + i * 0.22, dy=20)
    s.add(v3.pill_sprite(th, url.replace("https://", ""), 34, dark=True),
          W // 2, 1224, anchor="topcenter", delay=1.25)
    circ2 = photo.cover_crop(prep_im[2], 220, 220, focus=(0.5, 0.55))
    c2 = circ2.convert("RGBA")
    c2.putalpha(art.shape_mask(220, 220, "circle"))
    s.photos.append(v3.CardLayer(c2, W // 2 - 110, 1336, delay=1.35,
                                 zoom_pct=1.4))
    scenes.append(s)

    # 8 — FIN : marque + produit/prix + QR + URL complète + CTA (>= 4 s)
    s = scene(7, "fade")
    s.photos.append(v3.SpriteLayer(v3.arch_backdrop(th, 700, 1180),
                                   W // 2, 196))
    s.add(art.monogram_sprite(th, "ML", 88), W // 2, 268,
          anchor="topcenter", delay=0.1, scale_from=0.9, dy=0)
    s.add(headline_ar([("متجر ", False), ("لينا", True)],
                      112, th["ink"], th["accent"]),
          W // 2, 506, anchor="topcenter", delay=0.25)
    s.add(body(f"{req['product']}، {price}", 48),
          W // 2, 668, anchor="topcenter", delay=0.4)
    s.add(art._qr_sprite(url, 400), W // 2, 764, anchor="topcenter",
          delay=0.55, scale_from=0.94, dy=0)
    s.add(art._eyebrow(th, url.replace("https://", "").replace("http://", ""),
                       34),
          W // 2, 1244, anchor="topcenter", delay=0.8)
    s.add(pill_ar(th, "امسحوا الرمز للطلب", 34, dark=True),
          W // 2, 1332, anchor="topcenter", delay=0.95)
    scenes.append(s)
    return scenes


# -------------------------------------------------------------------- voix
def _edge_python():
    """Python capable d'importer edge_tts (venv local si besoin)."""
    cands = [os.environ.get("SHADOWX_EDGE_PYTHON"),
             sys.executable,
             str(Path.home() / "workspace/money-printer-turbo/venv/bin/python")]
    for c in cands:
        if c and Path(c).exists():
            r = subprocess.run([c, "-c", "import edge_tts"],
                               capture_output=True, timeout=20)
            if r.returncode == 0:
                return c
    return None


def synth_voices_ar(scenes_sb, out_dir, max_attempts=3, timeout_s=40):
    """Voix Edge AR Salma (presets audio_pro), budget d'échecs plafonné.

    Retourne (voices, words_all, attempts, error). En cas d'échec du
    service : voices=None, l'appelant bascule en musique+SFX+captions.
    Cache par contenu dans out_dir (re-run = hit, 0 tentative).
    """
    py = _edge_python()
    if py is None:
        return None, None, 0, "edge_tts introuvable (aucun python)"
    voices, words_all, attempts = [], [], 0
    for i, s in enumerate(scenes_sb):
        role = v3.VOICE_ROLE.get(s["role"], "base")
        rate = audio_pro.EDGE_PRESETS["ar"][role]["rate"]
        text = audio_pro.prepare_voice_text(s["voice"], "ar")
        h = hashlib.sha256(f"ar|{rate}|{text}".encode()).hexdigest()[:10]
        mp3 = out_dir / f"voix-v3-ar-{i+1}-{h}.mp3"
        hit = mp3.exists() and mp3.stat().st_size > 1000
        if not hit:
            ok, err = False, ""
            while attempts < max_attempts and not ok:
                attempts += 1
                code = ("import sys; sys.path.insert(0, %r);"
                        "from shadowx_voice import synthesize;"
                        "synthesize(%r, 'ar', %r, rate=%r)"
                        % (str(ROOT), text, str(mp3), rate))
                try:
                    r = subprocess.run([py, "-c", code], capture_output=True,
                                       text=True, timeout=timeout_s)
                    ok = (r.returncode == 0 and mp3.exists()
                          and mp3.stat().st_size > 1000)
                    err = (r.stderr or "")[-300:]
                except subprocess.TimeoutExpired:
                    err = f"timeout {timeout_s}s (service Edge injoignable)"
                if not ok:
                    mp3.unlink(missing_ok=True)
            if not ok:
                return None, None, attempts, err
        words = v3._parse_words_srt(mp3.with_suffix(".words.srt"))
        voices.append({"path": str(mp3), "role": s["role"], "rate": rate,
                       "text": text, "dur_s": round(v3._probe_dur(mp3), 2),
                       "cache_hit": hit, "words": len(words),
                       "voice": "ar-EG-SalmaNeural"})
        words_all.append(words)
    return voices, words_all, attempts, ""


def build_manifest_ar(req, music_meta, voice_present):
    from shadowx_timeline import manifest_entry, check_manifest
    assets = [
        manifest_entry(f"photo-produit-{i+1}-{p['view']}", "image",
                       "photo fournie (démo locale)",
                       "droits non vérifiés", None, path=p["path"])
        for i, p in enumerate(req["product_photos"])]
    assets += [
        manifest_entry("logo-charte", "image", "généré PIL ShadowX",
                       "propre ShadowX (code MIT)", True),
        manifest_entry("qr-code", "image", "segno vendoré (BSD)",
                       "BSD, voir vendor/segno/LICENSE", True),
        manifest_entry("polices-arabes", "texte",
                       "Noto Kufi/Naskh/Sans Arabic (locale)",
                       "SIL OFL 1.1", True),
        manifest_entry("musique", "audio",
                       music_meta.get("source",
                                      "synthèse originale ShadowX (numpy)"),
                       music_meta.get("license",
                                      "propre ShadowX, libre de droits"),
                       True),
        manifest_entry("sfx", "audio", "synthèse originale ShadowX (numpy)",
                       "propre ShadowX, libre de droits", True),
        manifest_entry("texte-marque", "texte", "fourni par la demande",
                       "déclaré par l'utilisateur", True),
    ]
    if voice_present:
        assets.append(manifest_entry(
            "voix-off", "audio", "edge-tts ar-EG-SalmaNeural",
            "service TTS gratuit, CGU à vérifier", None))
    else:
        assets.append(manifest_entry(
            "voix-off", "audio",
            "aucune (Edge injoignable) : musique + SFX + captions",
            "sans objet", True))
    return {"assets": assets,
            "verdict": check_manifest({"assets": assets},
                                      usage=req["usage"]),
            "verdict_commercial": check_manifest({"assets": assets},
                                                 usage="commercial")}


def render_v3_ar(out_dir, photos=None, req_extra=None, iteration=1,
                 voice_mode="auto", edge_attempts=3):
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    if not RAQM:
        raise RuntimeError("RAQM absent : rendu arabe refusé")
    req = {"lang": "ar", "product_photos": photos or v3.DEFAULT_PHOTOS,
           "usage": "demo-interne", **(req_extra or {})}
    sb0 = build_storyboard_pro(req)          # QC plan + commerce + learn
    req = sb0["request"]
    # voix d'abord si possible : durées = max(template, voix + marge)
    voices, words_all, attempts, voice_err = None, None, 0, ""
    if voice_mode in ("auto", "edge"):
        voices, words_all, attempts, voice_err = synth_voices_ar(
            sb0["scenes"], out_dir, max_attempts=edge_attempts)
        if voices is None and voice_mode == "edge":
            raise RuntimeError(f"voix Edge AR impossible: {voice_err}")
    voice_present = voices is not None
    if voice_present:
        durations = [round(max(DURATIONS[i], voices[i]["dur_s"] + 0.65), 2)
                     for i in range(8)]
    else:
        durations = list(DURATIONS)
    durations[-1] = max(durations[-1], 5.4)
    total = round(sum(durations), 2)
    voice_end = (round(total - durations[-1] + 0.3 + voices[-1]["dur_s"], 2)
                 if voice_present else round(total - 0.6, 2))
    sb = build_storyboard_pro(req, durations=durations,
                              voice_end=voice_end)
    sb["voice_mode"] = "edge-ar-salma" if voice_present else \
        "aucune-musique-sfx-captions"
    prep = v3._prep_photos([p["path"] for p in req["product_photos"]])
    # vidéo muette, cache par clé de contenu (code AR + FR + art)
    from shadowx_pro import cache_key, cache_get, cache_put, file_hash
    key = cache_key("boutique-v3-ar-video",
                    hashlib.sha256(json.dumps(
                        {"req": {k: val for k, val in req.items()
                                 if k != "product_photos"},
                         "durations": durations, "iteration": iteration,
                         "code": [file_hash(__file__),
                                  file_hash(v3.__file__),
                                  file_hash(art.__file__)]},
                        sort_keys=True, ensure_ascii=False).encode()
                    ).hexdigest(),
                    {"photos": [p["sha256"] for p in req["product_photos"]]})
    silent = out_dir / "video-v3-ar-muette.mp4"
    t = time.time()
    hit = cache_get(key, ".mp4")
    if hit:
        silent.write_bytes(hit.read_bytes())
        cache_video = {"status": "hit", "key": key[:12],
                       "time_s": round(time.time() - t, 3)}
    else:
        scenes = build_scenes_ar(req, durations, prep)
        art.render_video(scenes, silent, fps=30, audio=None,
                         text_motion="fade_slide_scale",
                         transition_dur=0.30, crf=18)
        cache_put(key, ".mp4", silent)
        cache_video = {"status": "miss->stored", "key": key[:12],
                       "time_s": round(time.time() - t, 2)}
    # bande-son pro : musique duckée (si voix) + SFX, loudnorm 2 passes
    starts = [s["start"] for s in sb["scenes"]]
    fit = audio_pro.fit_bpm(starts[1:])
    sfx = audio_pro.plan_sfx(sb["scenes"], total)
    sfx.append({"t": starts[0] + 0.60, "sfx": "pop", "gain_db": -11,
                "role": "badge-prix"})
    sfx.append({"t": starts[5] + 0.45, "sfx": "sparkle", "gain_db": -14,
                "role": "prix-monumental"})
    sfx.sort(key=lambda e: e["t"])
    wav = out_dir / "bande-son-v3-ar.wav"
    segments = ([(voices[i]["path"], starts[i] + 0.3) for i in range(8)]
                if voice_present else [])
    audio_rep = audio_pro.build_soundtrack(
        segments, sb["scenes"], total, wav, ambiance="boutique-luxe",
        sfx_events=sfx, bpm_override=fit["bpm"])
    out = out_dir / "metier-boutique_ecommerce-ar-9x16-v3.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(silent),
                    "-i", str(wav), "-map", "0:v", "-map", "1:a",
                    "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
                    "-ar", "48000", "-t", f"{total:.2f}",
                    "-movflags", "+faststart", str(out)], check=True)
    # sous-titres annexes : mot-à-mot si voix, sinon captions scènes
    if voice_present:
        srt, ass = audio_pro.global_word_subtitles(
            [(words_all[i], starts[i] + 0.3) for i in range(8)])
        (out_dir / "sous-titres-mot-a-mot-v3-ar.srt").write_text(
            srt, encoding="utf-8")
        (out_dir / "sous-titres-mot-a-mot-v3-ar.ass").write_text(
            ass, encoding="utf-8")
    else:
        from shadowx_voice import words_to_srt
        caps = [{"text": s["text"].replace("\n", " "),
                 "start": s["start"] + 0.3,
                 "end": s["start"] + s["dur"] - 0.2}
                for s in sb["scenes"]]
        (out_dir / "sous-titres-captions-v3-ar.srt").write_text(
            words_to_srt(caps), encoding="utf-8")
    times = [round(s["start"] + s["dur"] * 0.62, 2) for s in sb["scenes"]]
    art.contact_sheet(out, out_dir / "planche-v3-ar.jpg", times, cols=4)
    probe = audio_pro.probe_durations(out)
    loud = audio_pro.measure_loudness(out)
    silence = audio_pro.max_silence_gap(out)
    qc = assert_qc_visuel(out, sb)   # porte de livraison, lève si < pro
    qr_check = v3._verify_qr(out, req["url"], total - 1.0)
    manifest = build_manifest_ar(req, audio_rep.get("music") or {},
                                 voice_present)
    report = {
        "iteration": iteration, "lang": "ar", "raqm": RAQM,
        "fonts": {r: font_ar_path(r) for r in
                  ("kufi_semi", "naskh_bold", "sans_ar")},
        "voice_mode": sb["voice_mode"], "edge_attempts": attempts,
        "voice_error": voice_err or None,
        "out": str(out), "total_s": total, "durations": durations,
        "voices": voices, "voice_end": voice_end,
        "photo_qc": {"ok": prep["qc"]["ok"],
                     "warnings": prep["qc"]["warnings"],
                     "p95_spread_before": prep["qc"]["p95_spread_before"],
                     "p95_spread_after": prep["p95_spread_after"],
                     "detourage": {str(k): val for k, val in
                                   prep["detourage"].items()}},
        "cache_video": cache_video,
        "audio": {"loudness": loud, "probe": probe,
                  "max_silence_s": silence, "tempo_fit": fit,
                  "sfx_events": sfx, "ducking": audio_rep["ducking"],
                  "music": audio_rep.get("music")},
        "qc_visuel": qc, "qr_modules": qr_check,
        "qc_fr_reference": 88.5,
        "manifest_verdict": manifest["verdict"],
        "manifest_commercial": manifest["verdict_commercial"],
        "wall_s": round(time.time() - t0, 2),
    }
    (out_dir / "storyboard-v3-ar.json").write_text(
        json.dumps(sb, ensure_ascii=False, indent=1), encoding="utf-8")
    (out_dir / "manifeste-v3-ar.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")
    (out_dir / "rapport-qc-v3-ar.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=1, default=str),
        encoding="utf-8")
    return report


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(description="ShadowX boutique v3 AR")
    ap.add_argument("--out",
                    default=str(ROOT / "exports/metier-boutique-v3-ar"))
    ap.add_argument("--iteration", type=int, default=1)
    ap.add_argument("--voice", choices=("auto", "edge", "none"),
                    default="auto")
    ap.add_argument("--edge-attempts", type=int, default=3)
    a = ap.parse_args()
    rep = render_v3_ar(a.out, iteration=a.iteration, voice_mode=a.voice,
                       edge_attempts=a.edge_attempts)
    print(json.dumps({"out": rep["out"], "total_s": rep["total_s"],
                      "voice_mode": rep["voice_mode"],
                      "edge_attempts": rep["edge_attempts"],
                      "qc_score": rep["qc_visuel"]["score"],
                      "qc_verdict": rep["qc_visuel"]["verdict"],
                      "blocking": rep["qc_visuel"]["blocking"],
                      "loudness": rep["audio"]["loudness"],
                      "probe": rep["audio"]["probe"],
                      "max_silence_s": rep["audio"]["max_silence_s"],
                      "qr": rep["qr_modules"],
                      "cache": rep["cache_video"],
                      "wall_s": rep["wall_s"]},
                     ensure_ascii=False, indent=1))
