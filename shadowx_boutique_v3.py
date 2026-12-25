#!/usr/bin/env python3
"""ShadowX Boutique v3 — intégrateur vague 2 (25 déc. 2026).

Fusion des briques vague 1, 100 % local, 0 €, rien publié :
- shadowx_templates_pro : storyboard 8 scènes hook prix 2,8 s -> fin QR
  5,4 s, QC plan + commerce + auto-learn pro (18 règles) ;
- shadowx_art : thème ivoire-prune, serif éditoriale, arche/split/duo,
  transitions 0,30 s, Ken Burns <= 3 %, entrée texte bornée <= 24 px
  puis statique (assouplissement QC v3, voir shadowx_qc) ;
- shadowx_photo : QC lot, étalonnage harmonisé, détourage fond studio
  (ombre + reflet), cartes premium porté, macro détail ;
- shadowx_audio_pro : musique originale boutique-luxe duckée
  (sidechain), SFX synchronisés (sting/whoosh/pop badge+ prix/chime
  CTA), fit_bpm sur les coupes, loudnorm 2 passes -14 LUFS ;
- voix Edge FR par scène (presets audio_pro) ; mot-à-mot en fichier
  annexe .srt/.ass UNIQUEMENT : une seule couche texte brûlée
  (captions scènes), le mot-à-mot brûlé par-dessus serait bloqué QC.

Porte de livraison : shadowx_qc_visuel.assert_qc_visuel (score >= 70,
aucun bloqueur) + mesures audio (LUFS/TP/écart A/V/silences).
Manifeste : photos droits non vérifiés + voix Edge + URL .example =
commercial bloqué, démo interne déclarée.
"""
import hashlib, json, math, re, subprocess, sys, time
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).parent
sys.path.insert(0, str(ROOT))
import shadowx_art as art
import shadowx_audio_pro as audio_pro
import shadowx_photo as photo
from shadowx_qc_visuel import assert_qc_visuel, analyze as qc_visuel_analyze
from shadowx_templates_pro import build_storyboard_pro, DURATIONS

W, H = art.W, art.H
PHOTOS_DIR = ROOT / "examples" / "photos"  # photos démo locales, non incluses au repo (droits)
DEFAULT_PHOTOS = [str(PHOTOS_DIR / f"sac_{i}.jpg") for i in range(1, 5)]
# sac_1 face noir studio, sac_2 porté main, sac_3 face crème studio,
# sac_4 porté épaule (ordre manifeste v2)
VOICE_ROLE = {"hook": "hook", "prix": "prix", "fin": "cta"}


# ------------------------------------------------------------- sprites v3
def arch_backdrop(theme, w, h, alpha=255):
    """Grande arche douce derrière le produit (profondeur éditoriale)."""
    im = Image.new("RGBA", (w + 8, h + 8), (0, 0, 0, 0))
    mask = art.shape_mask(w, h, "arch")
    fill = Image.new("RGBA", (w, h), (*theme["soft"], alpha))
    im.paste(fill, (4, 4), mask)
    edge = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(edge)
    r = w // 2
    d.arc([2, 2, w - 3, 2 * r - 3], 180, 360,
          fill=(*theme["accent"], 190), width=3)
    d.line([(2, r), (2, h - 2)], fill=(*theme["accent"], 190), width=3)
    d.line([(w - 3, r), (w - 3, h - 2)], fill=(*theme["accent"], 190), width=3)
    d.line([(2, h - 3), (w - 3, h - 3)], fill=(*theme["accent"], 190), width=3)
    # arche décalée fantôme (double trait éditorial)
    im.alpha_composite(edge, (4, 4))
    return im


def ring_sprite(theme, r, width=2, alpha=150):
    im = Image.new("RGBA", (2 * r + 8, 2 * r + 8), (0, 0, 0, 0))
    ImageDraw.Draw(im).ellipse(
        [4, 4, 2 * r + 4, 2 * r + 4],
        outline=(*theme["accent"], alpha), width=width)
    return im


def pill_sprite(theme, text, size=36, pad_x=44, pad_y=22, dark=False):
    """Pilule info : fond doux ou prune, texte espacé, aucun bloc noir."""
    sp = art.text_sprite(text.upper(), "sans_med", size,
                         (*(theme["on_accent"] if dark else theme["ink"]), 255),
                         tracking=5)
    w, h = sp.width + 2 * pad_x, sp.height + 2 * pad_y
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    fill = (*theme["ink"], 255) if dark else (*theme["soft"], 242)
    d.rounded_rectangle([1, 1, w - 2, h - 2], h // 2, fill=fill,
                        outline=(*theme["accent"], 200), width=2)
    im.alpha_composite(sp, (pad_x, pad_y))
    return im


def info_card(theme, num, title, sub, w=872, h=196):
    """Carte info premium : numéro serif doré, titre, sous-titre."""
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([2, 2, w - 3, h - 3], 36,
                        fill=(*theme["soft"], 246),
                        outline=(*theme["accent"], 170), width=2)
    d.ellipse([44, h // 2 - 52, 148, h // 2 + 52],
              outline=(*theme["accent"], 255), width=3)
    fn = art.font("display_med", 56)
    tw = d.textlength(num, font=fn)
    d.text((96 - tw / 2, h // 2 - 38), num, font=fn,
           fill=(*theme["accent"], 255))
    im.alpha_composite(art.text_sprite(title, "sans_semi", 50,
                                       (*theme["ink"], 255)), (196, 38))
    im.alpha_composite(art.text_sprite(sub, "sans", 40,
                                       (*theme["ink_soft"], 255)), (196, 108))
    return im


def spec_row(theme, num, text, w=872, h=104):
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    fn = art.font("display_med", 48)
    d.text((0, 18), num, font=fn, fill=(*theme["accent"], 255))
    d.line([(110, h - 6), (w, h - 6)], fill=(*theme["ink"], 60), width=1)
    im.alpha_composite(art.text_sprite(text, "sans_med", 46,
                                       (*theme["ink"], 255)), (130, 22))
    return im


# ------------------------------------------------- couches photo animées
class ProductLayer:
    """Produit détouré (shadowx_photo) : ombre + reflet, Ken Burns
    <= 3 %, entrée fade+montée bornée puis dérive lente continue."""

    def __init__(self, rgba, cx, top, width, delay=0.1, zoom_pct=2.8,
                 pan_px=10, reflection=True, reveal_dur=0.55):
        self.cx, self.top, self.width = cx, top, width
        self.delay, self.zoom_pct, self.pan_px = delay, zoom_pct, pan_px
        self.reveal_dur = reveal_dur
        scale = width / rgba.width
        self.img = rgba.resize((width, int(rgba.height * scale)),
                               Image.LANCZOS)
        # ombre de contact douce sous le produit
        sh = Image.new("RGBA", (width, 90), (0, 0, 0, 0))
        ImageDraw.Draw(sh).ellipse([30, 18, width - 30, 78],
                                   fill=(35, 20, 30, 120))
        self.shadow = sh.filter(ImageFilter.GaussianBlur(22))
        self.refl = None
        if reflection:
            flipped = self.img.transpose(Image.FLIP_TOP_BOTTOM)
            rh = int(self.img.height * 0.30)
            flipped = flipped.crop((0, 0, width, rh))
            grad = Image.linear_gradient("L").resize((1, rh)) \
                        .point(lambda v: int((255 - v) * 0.16))
            alpha = flipped.getchannel("A")
            flipped.putalpha(Image.composite(
                alpha, Image.new("L", (width, rh), 0),
                grad.resize((width, rh))))
            self.refl = flipped

    def render(self, canvas, t, dur):
        p = art.clamp01((t - self.delay) / max(dur - self.delay, 0.01))
        reveal = art.anim_p(t, self.delay, self.reveal_dur)
        if reveal <= 0:
            return
        scale, dx, dy = art.ken_burns(p, self.zoom_pct, self.pan_px)
        w = int(self.width * scale)
        h = int(self.img.height * scale)
        img = self.img.resize((w, h), Image.BILINEAR)
        if reveal < 1:
            img = img.copy()
            img.putalpha(img.getchannel("A").point(
                lambda v: int(v * reveal)))
        x = int(self.cx - w / 2 + dx * 2)
        y = int(self.top + dy * 2 + (1 - reveal) * 20)
        sh = self.shadow.resize((w, 90), Image.BILINEAR)
        if reveal < 1:
            sh = sh.copy()
            sh.putalpha(sh.getchannel("A").point(
                lambda v: int(v * reveal)))
        canvas.alpha_composite(sh, (x, y + h - 52))
        if self.refl is not None:
            canvas.alpha_composite(
                self.refl.resize((w, self.refl.height), Image.BILINEAR),
                (x, y + h - 6))
        canvas.alpha_composite(img, (x, y))


class CardLayer:
    """Carte photo premium (shadowx_photo.rounded_card) en dérive lente
    continue (zoom <= 3 % sur la scène, pan borné) + ombre douce."""

    def __init__(self, sprite, x, y, delay=0.1, zoom_pct=2.4, pan=(8, 0)):
        self.sprite, self.x, self.y = sprite, x, y
        self.delay, self.zoom_pct, self.pan = delay, zoom_pct, pan
        w, h = sprite.size
        sh = Image.new("RGBA", (w + 80, h + 80), (0, 0, 0, 0))
        ImageDraw.Draw(sh).rounded_rectangle(
            [40, 52, w + 40, h + 52], 52, fill=(35, 20, 30, 95))
        self.shadow = sh.filter(ImageFilter.GaussianBlur(24))

    def render(self, canvas, t, dur):
        p = art.clamp01((t - self.delay) / max(dur - self.delay, 0.01))
        reveal = art.anim_p(t, self.delay, 0.55)
        if reveal <= 0:
            return
        e = art.ease_in_out(p)
        scale = 1.0 + min(self.zoom_pct, 3.0) / 100.0 * e
        w = int(self.sprite.width * scale)
        h = int(self.sprite.height * scale)
        img = self.sprite.resize((w, h), Image.BILINEAR)
        if reveal < 1:
            img = img.copy()
            img.putalpha(img.getchannel("A").point(
                lambda v: int(v * reveal)))
        rise = int((1 - reveal) * 20)
        x = int(self.x - (w - self.sprite.width) / 2 + self.pan[0] * (e - 0.5))
        y = int(self.y - (h - self.sprite.height) / 2
                + self.pan[1] * (e - 0.5) + rise)
        sh = self.shadow
        if reveal < 1:
            sh = sh.copy()
            sh.putalpha(sh.getchannel("A").point(
                lambda v: int(v * reveal)))
        canvas.alpha_composite(sh, (x - 40, y - 34))
        canvas.alpha_composite(img, (x, y))


class SpriteLayer:
    """Sprite décoratif dans la pile photos (sous le produit) : les
    layers texte art se rendent APRÈS les photos, un fond d'arche en
    layer couvrirait le produit détouré (bug itération 1, vu planche)."""

    def __init__(self, sprite, cx, top, delay=0.05):
        self.sprite, self.cx, self.top, self.delay = sprite, cx, top, delay

    def render(self, canvas, t, dur):
        reveal = art.anim_p(t, self.delay, 0.55)
        if reveal <= 0:
            return
        sp = self.sprite
        if reveal < 1:
            sp = sp.copy()
            sp.putalpha(sp.getchannel("A").point(
                lambda v: int(v * reveal)))
        canvas.alpha_composite(sp, (int(self.cx - sp.width / 2), self.top))


def _prep_photos(paths):
    """QC lot + étalonnage + détourage studio / cartes porté / macro."""
    qc = photo.check_photo_set(paths)
    if not qc["ok"]:
        raise ValueError(f"QC photo bloquant: {qc['errors']}")
    metas = qc["photos"]
    prepared = [photo.prepare(p, m) for p, m in zip(paths, metas)]
    cutouts, infos = {}, {}
    for i in (0, 2):                       # faces studio noir / crème
        cut, info = photo.detourage(prepared[i], metas[i])
        if cut is None:
            raise ValueError(f"détourage photo {i+1} impossible: {info}")
        cutouts[i], infos[i] = cut, info
    p95_after = []
    import numpy as np
    for im in prepared:
        a = np.asarray(im).astype(float).mean(axis=2)
        p95_after.append(round(float(np.percentile(a, 95)), 1))
    return {"qc": qc, "prepared": prepared, "cutouts": cutouts,
            "detourage": infos, "p95_after": p95_after,
            "p95_spread_after": round(max(p95_after) - min(p95_after), 1)}


def build_scenes_v3(req, durations, prep, theme_name="ivoire-prune"):
    """8 scènes art+photo calées sur le storyboard pro (mêmes rôles).
    theme_name : un des 4 thèmes shadowx_art.THEMES (défaut historique
    ivoire-prune, rétrocompatible)."""
    th = art.get_theme(theme_name)
    brand, price, url = req["brand"], req["price"], req["url"]
    specs = req["specs"]
    initials = "".join(w[0] for w in brand.split()[:2]).upper()
    cut_noir, cut_creme = prep["cutouts"][0], prep["cutouts"][2]
    prep_im = prep["prepared"]
    scenes = []
    eyebrow, body = art._eyebrow, art._body

    def scene(i, ghost, transition):
        s = art.Scene(durations[i], th, ghost=ghost, transition=transition)
        s.index, s.total = i, 8
        return s

    # 1 — HOOK : produit détouré plein cadre + prix dès 0,85 s
    s = scene(0, "M", "wipe")
    s.photos.append(SpriteLayer(arch_backdrop(th, 760, 880), W // 2, 300))
    s.add(art.monogram_sprite(th, initials, 46, brand),
          100, 100, delay=0.0, dur=0.3)
    s.add(eyebrow(th, "Nouvelle collection"), W // 2, 238,
          anchor="topcenter", delay=0.05, dur=0.35)
    s.photos.append(ProductLayer(cut_noir, W // 2, 330, 700, delay=0.0,
                                 reveal_dur=0.30))
    s.add(art.price_badge_sprite(th, price, r=126), 806, 1018,
          anchor="center", delay=0.60, dur=0.55, scale_from=0.6,
          easing="out_back", dy=0)
    s.add(art.headline_sprite([("Le sac ", False), ("signature", True)],
                              108, th["ink"], th["accent"]),
          W // 2, 1172, anchor="topcenter", delay=0.25)
    s.add(art.hairline_sprite(180, th["accent"], 3), W // 2 - 90, 1362,
          delay=0.75, dur=0.5, draw_on=True, dy=0)
    s.add(body(th, "Cuir souple, chaîne dorée", 44, soft=True),
          W // 2, 1396, anchor="topcenter", delay=0.85)
    s.add(pill_sprite(th, "Paiement à la livraison · 24-48 h", 32),
          W // 2, 1484, anchor="topcenter", delay=1.05)
    scenes.append(s)

    # 2 — DETAIL : macro chaîne/cerises plein cadre + spec n°1
    s = scene(1, "D", "curtain")
    _w, _h = prep_im[0].size
    macro_src = prep_im[0].crop((int(_w*0.38), int(_h*0.18), _w, int(_h*0.96)))
    macro = photo.cover_crop(macro_src, 880, 940, focus=(0.62, 0.55))
    s.photos.append(CardLayer(photo.rounded_card(macro, 880, 940),
                              100, 196, delay=0.08, zoom_pct=2.6,
                              pan=(12, 0)))
    s.add(eyebrow(th, "Le détail"), 104, 120, delay=0.1)
    s.add(art.headline_sprite([("Chaîne ", False), ("dorée", True)],
                              104, th["ink"], th["accent"]),
          100, 1196, delay=0.4)
    s.add(body(th, "Breloque cerises amovible,\ncuir grainé qui dure.",
               44, align="left", soft=True), 104, 1362, delay=0.6)
    s.add(pill_sprite(th, specs[0], 32), 104, 1504, delay=0.85)
    scenes.append(s)

    # 3 — VUES : split éditorial crème + vignette noir
    s = scene(2, "C", "arch_morph")
    s.photos.append(SpriteLayer(arch_backdrop(th, 620, 820), 700, 210))
    s.photos.append(ProductLayer(cut_creme, 700, 330, 620, delay=0.1,
                                 zoom_pct=2.2))
    s.add(eyebrow(th, "Coloris", 32), 104, 300, delay=0.2)
    s.add(art.headline_sprite([("Crème", False)], 112, th["ink"],
                              th["accent"]), 96, 362, delay=0.3)
    s.add(art.headline_sprite([("ivoire", True)], 112, th["ink"],
                              th["accent"]), 96, 486, delay=0.42)
    s.add(art.hairline_sprite(120, th["accent"], 3), 104, 660,
          delay=0.6, dur=0.45, draw_on=True, dy=0)
    s.add(body(th, "Un ivoire\nlumineux, qui\nva avec tout.", 42,
               align="left", soft=True), 104, 704, delay=0.7)
    circ = photo.cover_crop(prep_im[0], 300, 300, focus=(0.5, 0.55))
    mask = art.shape_mask(300, 300, "circle")
    circ_rgba = circ.convert("RGBA")
    circ_rgba.putalpha(mask)
    s.photos.append(CardLayer(circ_rgba, 104, 1010, delay=0.9,
                              zoom_pct=2.0))
    s.add(eyebrow(th, "Aussi en noir", 30), 452, 1076, delay=1.05)
    s.add(body(th, "Même chaîne dorée,\nmême breloque cerises.", 40,
               align="left", soft=True), 452, 1132, delay=1.15)
    s.add(pill_sprite(th, f"Noir ou crème · {price}", 34, dark=True),
          W // 2, 1420, anchor="topcenter", delay=1.3)
    scenes.append(s)

    # 4 — BENEFICE : duo porté main / épaule
    s = scene(3, "P", "wipe")
    s.add(eyebrow(th, "Deux façons de le porter", 32), W // 2, 132,
          anchor="topcenter", delay=0.1)
    main = photo.cover_crop(prep_im[1], 540, 660, focus=(0.5, 0.45))
    epaule = photo.cover_crop(prep_im[3], 540, 660, focus=(0.55, 0.5))
    s.photos.append(CardLayer(photo.rounded_card(main, 540, 660),
                              92, 232, delay=0.15, zoom_pct=2.0,
                              pan=(-8, 6)))
    s.photos.append(CardLayer(photo.rounded_card(epaule, 540, 660),
                              452, 560, delay=0.35, zoom_pct=2.0,
                              pan=(8, -6)))
    s.add(pill_sprite(th, "Main", 30), 120, 916, delay=0.7)
    s.add(pill_sprite(th, "Épaule", 30), 480, 1244, delay=0.9)
    s.add(art.headline_sprite([("Porté ", False), ("partout", True)],
                              100, th["ink"], th["accent"]),
          W // 2, 1330, anchor="topcenter", delay=0.8)
    s.add(body(th, "Main le jour, épaule le soir.", 42, soft=True),
          W // 2, 1492, anchor="topcenter", delay=0.95)
    scenes.append(s)

    # 5 — FICHE : specs numérotées en cascade + bandeau détail
    s = scene(4, "F", "curtain")
    band = photo.cover_crop(prep_im[0], 880, 430, focus=(0.62, 0.55))
    s.photos.append(CardLayer(photo.rounded_card(band, 880, 430),
                              100, 208, delay=0.08, zoom_pct=1.6,
                              pan=(0, 10)))
    s.add(eyebrow(th, "Fiche produit"), 104, 120, delay=0.1)
    s.add(art.headline_sprite([("Caracté", False), ("ristiques", True)],
                              82, th["ink"], th["accent"]),
          100, 742, delay=0.35)
    for i, spec in enumerate(specs[:4]):
        s.add(spec_row(th, f"0{i+1}", spec), 104, 872 + i * 128,
              delay=0.55 + i * 0.16, dy=14)
    s.add(pill_sprite(th, "Vérifié à la commande", 30),
          W // 2, 1436, anchor="topcenter", delay=1.3)
    scenes.append(s)

    # 6 — PRIX : monumental + infos de confiance
    s = scene(5, "€", "fade")
    s.photos.append(SpriteLayer(arch_backdrop(th, 560, 620), W // 2, 150))
    s.photos.append(ProductLayer(cut_creme, W // 2, 230, 480, delay=0.08,
                                 zoom_pct=2.6))
    s.add(eyebrow(th, "Le prix, sans surprise", 32), W // 2, 800,
          anchor="topcenter", delay=0.3)
    s.add(art.text_sprite(price, "display_med", 210, (*th["ink"], 255)),
          W // 2, 856, anchor="topcenter", delay=0.45, dur=0.55,
          scale_from=0.92, dy=0)
    s.add(art.hairline_sprite(220, th["accent"], 3), W // 2 - 110, 1164,
          delay=0.8, dur=0.45, draw_on=True, dy=0)
    s.add(body(th, f"{req['delivery']}\n{req['payment']}\n{req['returns']}",
               46, soft=True), W // 2, 1208, anchor="topcenter", delay=0.9)
    s.add(art.monogram_sprite(th, initials, 42), W // 2, 1452,
          anchor="topcenter", delay=1.15, dy=0)
    scenes.append(s)

    # 7 — INFOS : cartes livraison / paiement / retours
    s = scene(6, "I", "wipe")
    s.add(eyebrow(th, "Commande simple", 32), W // 2, 150,
          anchor="topcenter", delay=0.1)
    s.add(art.headline_sprite([("Livraison ", False), ("& retours", True)],
                              96, th["ink"], th["accent"]),
          W // 2, 212, anchor="topcenter", delay=0.25)
    cards = [("01", req["delivery"], "Expédié avec suivi"),
             ("02", req["payment"], "Payez à la réception"),
             ("03", req["returns"], "Échange sans frais")]
    for i, (num, title, sub) in enumerate(cards):
        s.add(info_card(th, num, title, sub), 104, 420 + i * 252,
              delay=0.45 + i * 0.22, dy=20)
    s.add(pill_sprite(th, url.replace("https://", ""), 34, dark=True),
          W // 2, 1224, anchor="topcenter", delay=1.25)
    circ2 = photo.cover_crop(prep_im[2], 220, 220, focus=(0.5, 0.55))
    m2 = art.shape_mask(220, 220, "circle")
    c2 = circ2.convert("RGBA"); c2.putalpha(m2)
    s.photos.append(CardLayer(c2, W // 2 - 110, 1336, delay=1.35,
                              zoom_pct=1.4))
    scenes.append(s)

    # 8 — FIN : marque + produit/prix + QR + URL + CTA (>= 4 s)
    s = scene(7, "M", "fade")
    s.photos.append(SpriteLayer(arch_backdrop(th, 700, 1180), W // 2, 196))
    s.add(art.monogram_sprite(th, initials, 88), W // 2, 268,
          anchor="topcenter", delay=0.1, scale_from=0.9, dy=0)
    s.add(art.headline_sprite([(brand, False)], 112, th["ink"],
                              th["accent"]),
          W // 2, 506, anchor="topcenter", delay=0.25)
    s.add(body(th, f"{req['product']} — {price}", 48, soft=True),
          W // 2, 668, anchor="topcenter", delay=0.4)
    s.add(art._qr_sprite(url, 400), W // 2, 764, anchor="topcenter",
          delay=0.55, scale_from=0.94, dy=0)
    s.add(eyebrow(th, url.replace("https://", "").replace("http://", ""), 34),
          W // 2, 1244, anchor="topcenter", delay=0.8)
    s.add(pill_sprite(th, "Scannez le QR pour commander", 34, dark=True),
          W // 2, 1332, anchor="topcenter", delay=0.95)
    scenes.append(s)
    return scenes


# ------------------------------------------------------------------- voix
def _parse_words_srt(path):
    words = []
    blocks = Path(path).read_text(encoding="utf-8").strip().split("\n\n")
    for b in blocks:
        lines = [ln for ln in b.splitlines() if ln.strip()]
        if len(lines) < 3 or "-->" not in lines[1]:
            continue
        def sec(ts):
            h, m, rest = ts.strip().split(":")
            s, ms = rest.split(",")
            return int(h) * 3600 + int(m) * 60 + int(s) + int(ms) / 1000
        a, bb = lines[1].split("-->")
        words.append({"text": " ".join(lines[2:]),
                      "start": sec(a), "end": sec(bb)})
    return words


def _probe_dur(p):
    return float(subprocess.check_output(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "csv=p=0", str(p)]))


# Fallback honnête si le service Edge est injoignable (constaté 25 déc.
# 2026 : websocket speech.platform.bing.com en timeout via le proxy,
# 6 tentatives + sondes) : réutiliser les voix Edge FR v2 en cache
# (même voix fr-FR-DeniseNeural, rate +15 %), montées par mots et
# ré-rythmées (atempo, pitch préservé) vers les presets audio_pro.
# Les textes voix du storyboard sont alors ceux réellement prononcés.
CACHE_VOICE_MAP = [
    # (rôle, [(fichier v2, début, fin)], texte réellement prononcé)
    ("hook", [("voix-v2-1-bc0f71cf11.mp3", 0.05, 1.92),
              ("voix-v2-6-559f249fcb.mp3", 0.05, 1.42)],
     "Maison Lina, le sac en cuir, 349 DH."),
    ("detail", [("voix-v2-5-8de10e949b.mp3", 0.0, 1.10)],
     "Anse chaîne dorée."),
    ("vues", [("voix-v2-2-f7a38dfe00.mp3", 0.05, 1.32)],
     "Aussi en coloris crème."),
    ("benefice", [("voix-v2-3-364f07dc5a.mp3", 0.05, 0.80),
                  ("voix-v2-4-c13f14b2b0.mp3", 0.05, 1.10)],
     "Porté main, ou porté épaule."),
    ("fiche", [("voix-v2-5-8de10e949b.mp3", 0.05, 2.72)],
     "Anse chaîne dorée, breloque cerises amovible."),
    ("prix", [("voix-v2-6-559f249fcb.mp3", 0.05, 1.42)], "349 DH."),
    ("infos", [("voix-v2-7-8e37f2df68.mp3", 0.05, 3.22)],
     "Livraison 24 à 48 h, paiement à la livraison."),
    ("fin", [("voix-v2-8-e11f810826.mp3", 0.05, 2.02)],
     "Scannez le QR code pour commander."),
]
V2_DIR = ROOT / "exports/metier-boutique-v2"


def synth_voices_cache(scenes_sb, out_dir):
    """Voix v3 depuis le cache Edge v2, ré-rythmées aux presets."""
    voices, words_all = [], []
    for i, (role, parts, text) in enumerate(CACHE_VOICE_MAP):
        preset = audio_pro.EDGE_PRESETS["fr"][VOICE_ROLE.get(role, "base")]
        rate_pct = int(preset["rate"].rstrip("%"))
        factor = (1 + rate_pct / 100.0) / 1.15   # v2 = +15 %
        out_mp3 = out_dir / f"voix-v3-{i+1}-cache.mp3"
        inputs, filt, words, offset = [], [], [], 0.0
        for j, (fname, a, b) in enumerate(parts):
            src = V2_DIR / fname
            if not src.exists():
                raise FileNotFoundError(f"voix cache absente: {src}")
            inputs += ["-i", str(src)]
            filt.append(f"[{j}:a]atrim={a}:{b},asetpts=PTS-STARTPTS,"
                        f"atempo={factor:.4f},aresample=48000[p{j}]")
            seg_words = [w for w in _parse_words_srt(
                src.with_suffix(".words.srt"))
                if a - 0.01 <= w["start"] < b - 0.05]
            for w in seg_words:
                words.append({
                    "text": w["text"],
                    "start": round(offset + (w["start"] - a) / factor, 3),
                    "end": round(offset + (min(w["end"], b) - a) / factor, 3)})
            offset += (b - a) / factor + (0.12 if j < len(parts) - 1 else 0)
            if j < len(parts) - 1:
                filt.append(f"anullsrc=r=48000:cl=mono,atrim=0:0.12[s{j}]")
        labels = []
        for j in range(len(parts)):
            labels.append(f"[p{j}]")
            if j < len(parts) - 1:
                labels.append(f"[s{j}]")
        filt.append("".join(labels) +
                    f"concat=n={len(labels)}:v=0:a=1[out]")
        subprocess.run(["ffmpeg", "-v", "error", "-y", *inputs,
                        "-filter_complex", ";".join(filt), "-map", "[out]",
                        "-codec:a", "libmp3lame", "-b:a", "128k",
                        str(out_mp3)], check=True)
        from shadowx_voice import words_to_srt, words_to_ass
        out_mp3.with_suffix(".words.srt").write_text(
            words_to_srt(words), encoding="utf-8")
        out_mp3.with_suffix(".words.ass").write_text(
            words_to_ass(words), encoding="utf-8")
        voices.append({"path": str(out_mp3), "role": role,
                       "rate": preset["rate"], "text": text,
                       "dur_s": round(_probe_dur(out_mp3), 2),
                       "cache_hit": True, "words": len(words),
                       "source": "cache Edge v2 ré-rythmé (atempo "
                                 f"{factor:.3f}) — service Edge "
                                 "injoignable au rendu"})
        words_all.append(words)
    return voices, words_all


def synth_voices(scenes_sb, out_dir):
    """Voix Edge FR presets audio_pro, cache par contenu dans out_dir."""
    from shadowx_voice import synthesize
    voices, words_all = [], []
    for i, s in enumerate(scenes_sb):
        role = VOICE_ROLE.get(s["role"], "base")
        rate = audio_pro.EDGE_PRESETS["fr"][role]["rate"]
        text = audio_pro.prepare_voice_text(s["voice"], "fr")
        h = hashlib.sha256(f"fr|{rate}|{text}".encode()).hexdigest()[:10]
        mp3 = out_dir / f"voix-v3-{i+1}-{h}.mp3"
        hit = mp3.exists() and mp3.stat().st_size > 1000
        if not hit:
            for attempt in range(3):
                try:
                    synthesize(text, "fr", mp3, rate=rate)
                    break
                except Exception:
                    mp3.unlink(missing_ok=True)
                    if attempt == 2:
                        raise
                    time.sleep(5)
        words = _parse_words_srt(mp3.with_suffix(".words.srt"))
        voices.append({"path": str(mp3), "role": s["role"], "rate": rate,
                       "text": text, "dur_s": round(_probe_dur(mp3), 2),
                       "cache_hit": hit, "words": len(words)})
        words_all.append(words)
    return voices, words_all


def build_manifest_v3(req, music_meta):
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
        manifest_entry("musique", "audio",
                       music_meta.get("source",
                                      "synthèse originale ShadowX (numpy)"),
                       music_meta.get("license",
                                      "propre ShadowX, libre de droits"),
                       True),
        manifest_entry("sfx", "audio", "synthèse originale ShadowX (numpy)",
                       "propre ShadowX, libre de droits", True),
        manifest_entry("voix-off", "audio", "edge-tts",
                       "service TTS gratuit, CGU à vérifier", None),
        manifest_entry("texte-marque", "texte", "fourni par la demande",
                       "déclaré par l'utilisateur", True),
    ]
    verdict = check_manifest({"assets": assets}, usage=req["usage"])
    commercial = check_manifest({"assets": assets}, usage="commercial")
    return {"assets": assets, "verdict": verdict,
            "verdict_commercial": commercial}


def _verify_qr(video, url, t):
    """Modules QR de la frame fin vs matrice segno (position v3)."""
    sys.path.insert(0, str(ROOT / "vendor"))
    import segno
    frame = Path(video).with_name(".frame-fin-qr.jpg")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", str(t),
                    "-i", str(video), "-frames:v", "1", str(frame)],
                   check=True)
    qr = segno.make(url, error="m", boost_error=False)
    m = [list(r) for r in qr.matrix]
    n, quiet = len(m), 4
    cell = 400 // (n + 2 * quiet)
    size = cell * (n + 2 * quiet)
    x0, y0 = 540 - (size + 36) // 2 + 18, 764 + 18
    im = Image.open(frame).convert("L")
    ok = sum((im.getpixel((x0 + (c + quiet) * cell + cell // 2,
                           y0 + (r + quiet) * cell + cell // 2)) < 128)
             == bool(v) for r, row in enumerate(m) for c, v in enumerate(row))
    frame.unlink(missing_ok=True)
    return {"modules": n * n, "match": ok, "ratio": round(ok / (n * n), 4),
            "payload": url}


def render_v3(out_dir, photos=None, req_extra=None, iteration=1,
              voice_mode="edge", theme_name="ivoire-prune"):
    """voice_mode : "edge" (synthèse fraîche, peut timeouter si le
    service est injoignable), "cache" (voix Edge v2 démo ré-rythmées,
    textes démo Maison Lina), "muet" (aucune voix : musique + SFX
    seulement, dit honnêtement dans le rapport). theme_name : choix
    parmi shadowx_art.THEMES, défaut ivoire-prune (rendu historique)."""
    if voice_mode not in ("edge", "cache", "muet"):
        raise ValueError(f"voice_mode inconnu {voice_mode!r} "
                         "(edge, cache, muet)")
    art.get_theme(theme_name)          # lève si thème inconnu, avant tout
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    req = {"lang": "fr", "product_photos": photos or DEFAULT_PHOTOS,
           "usage": "demo-interne", **(req_extra or {})}
    # 1. storyboard pro (QC plan bloquant) pour obtenir textes/voix
    sb0 = build_storyboard_pro(req)
    req = sb0["request"]
    # 2. voix d'abord : durées scènes = max(template, voix + marge)
    if voice_mode == "muet":
        voices = [{"path": None, "role": s["role"], "rate": None,
                   "text": "", "dur_s": 0.0, "cache_hit": False,
                   "words": 0,
                   "source": "aucune voix (mode muet : musique + SFX)"}
                  for s in sb0["scenes"]]
        words_all = [[] for _ in sb0["scenes"]]
    elif voice_mode == "cache":
        voices, words_all = synth_voices_cache(sb0["scenes"], out_dir)
    else:
        voices, words_all = synth_voices(sb0["scenes"], out_dir)
    durations = [round(max(DURATIONS[i], voices[i]["dur_s"] + 0.65), 2)
                 for i in range(8)]
    durations[-1] = max(durations[-1], 5.4)
    total = round(sum(durations), 2)
    voice_end = (0.0 if voice_mode == "muet" else
                 round(total - durations[-1] + 0.3 + voices[-1]["dur_s"], 2))
    sb = build_storyboard_pro(req, durations=durations,
                              voice_end=voice_end)
    if voice_mode in ("cache", "muet"):
        # textes voix = phrases réellement prononcées (cache v2 ;
        # muet = aucune, storyboard honnête)
        for s_, v_ in zip(sb["scenes"], voices):
            s_["voice"] = v_["text"]
        for s_, v_ in zip(sb["plan"]["scenes"], voices):
            s_["voice"] = v_["text"]
    # Synchroniser la charte déclarée sur le thème réellement rendu :
    # templates_pro déclare l'encre prune historique ; sans ceci, le
    # QC visuel compare cette métadonnée fausse au fond mesuré et
    # bloque à tort les thèmes sombres (noir-or : 1,4:1 mesuré alors
    # que le texte rendu est crème sur noir). Vague 5.
    th = art.get_theme(theme_name)
    ink_ass = "&H00%02X%02X%02X" % (th["ink"][2], th["ink"][1], th["ink"][0])
    for st in sb["plan"].get("styles") or []:
        st["color"] = ink_ass
    sb["plan"]["commerce"]["brand_colors"] = [
        f"fond #{th['bg_top'][0]:02X}{th['bg_top'][1]:02X}{th['bg_top'][2]:02X}",
        f"encre #{th['ink'][0]:02X}{th['ink'][1]:02X}{th['ink'][2]:02X}",
        f"accent #{th['accent'][0]:02X}{th['accent'][1]:02X}{th['accent'][2]:02X}"]
    sb["theme"] = theme_name
    from shadowx_qc import qc_plan
    errs = qc_plan(sb["plan"])
    if errs:
        raise ValueError("QC bloquant après synchronisation thème/voix:\n- "
                         + "\n- ".join(errs))
    # 3. photo pipeline
    prep = _prep_photos([p["path"] for p in req["product_photos"]])
    # 4. rendu vidéo muet (art+photo), cache segment par clé de contenu
    from shadowx_pro import cache_key, cache_get, cache_put, file_hash
    key = cache_key("boutique-v3-video",
                    hashlib.sha256(json.dumps(
                        {"req": {k: v for k, v in req.items()
                                 if k != "product_photos"},
                         "durations": durations, "iteration": iteration,
                         "theme": theme_name,
                         "code": file_hash(__file__)},
                        sort_keys=True, ensure_ascii=False).encode()
                    ).hexdigest(),
                    {"photos": [p["sha256"] for p in req["product_photos"]]})
    silent = out_dir / "video-v3-muette.mp4"
    t = time.time()
    hit = cache_get(key, ".mp4")
    if hit:
        silent.write_bytes(hit.read_bytes())
        cache_video = {"status": "hit", "key": key[:12],
                       "time_s": round(time.time() - t, 3)}
    else:
        scenes = build_scenes_v3(req, durations, prep, theme_name)
        art.render_video(scenes, silent, fps=30, audio=None,
                         text_motion="fade_slide_scale",
                         transition_dur=0.30, crf=18)
        cache_put(key, ".mp4", silent)
        cache_video = {"status": "miss->stored", "key": key[:12],
                       "time_s": round(time.time() - t, 2)}
    # 5. bande-son pro : musique duckée + SFX + voix, loudnorm 2 passes
    starts = [s["start"] for s in sb["scenes"]]
    fit = audio_pro.fit_bpm(starts[1:])
    sfx = audio_pro.plan_sfx(sb["scenes"], total)
    sfx.append({"t": starts[0] + 0.60, "sfx": "pop", "gain_db": -11,
                "role": "badge-prix"})
    sfx.append({"t": starts[5] + 0.45, "sfx": "sparkle", "gain_db": -14,
                "role": "prix-monumental"})
    sfx.sort(key=lambda e: e["t"])
    wav = out_dir / "bande-son-v3.wav"
    segments = [(voices[i]["path"], starts[i] + 0.3) for i in range(8)
                if voices[i]["path"]]
    audio_rep = audio_pro.build_soundtrack(
        segments, sb["scenes"], total, wav, ambiance="boutique-luxe",
        sfx_events=sfx, bpm_override=fit["bpm"])
    # 6. mux final
    out = out_dir / "metier-boutique_ecommerce-fr-9x16-v3.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(silent),
                    "-i", str(wav), "-map", "0:v", "-map", "1:a",
                    "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
                    "-ar", "48000", "-t", f"{total:.2f}",
                    "-movflags", "+faststart", str(out)], check=True)
    # 7. sous-titres mot-à-mot annexes (une seule couche brûlée = captions)
    srt, ass = audio_pro.global_word_subtitles(
        [(words_all[i], starts[i] + 0.3) for i in range(8)])
    (out_dir / "sous-titres-mot-a-mot-v3.srt").write_text(srt, encoding="utf-8")
    (out_dir / "sous-titres-mot-a-mot-v3.ass").write_text(ass, encoding="utf-8")
    # 8. planche frames (milieu de chaque scène)
    times = [round(s["start"] + s["dur"] * 0.62, 2) for s in sb["scenes"]]
    art.contact_sheet(out, out_dir / "planche-v3.jpg", times, cols=4)
    # 9. mesures + QC visuel (porte de livraison). Analyse d'abord,
    # fichiers écrits, PUIS blocage : un rendu refusé (< 70 ou
    # bloqueur) laisse score + manifeste consultables au lieu de
    # disparaître sans trace (robustesse vague 5, UI 1 clic).
    probe = audio_pro.probe_durations(out)
    loud = audio_pro.measure_loudness(out)
    silence = audio_pro.max_silence_gap(out)
    qc = qc_visuel_analyze(out, sb)
    qr_check = _verify_qr(out, req["url"], total - 1.0)
    manifest = build_manifest_v3(req, audio_rep.get("music") or {})
    report = {
        "iteration": iteration, "voice_mode": voice_mode,
        "theme": theme_name, "livrable": bool(qc["livrable"]),
        "out": str(out), "total_s": total,
        "durations": durations, "voices": voices, "voice_end": voice_end,
        "photo_qc": {"ok": prep["qc"]["ok"],
                     "warnings": prep["qc"]["warnings"],
                     "p95_spread_before": prep["qc"]["p95_spread_before"],
                     "p95_spread_after": prep["p95_spread_after"],
                     "detourage": {str(k): v for k, v in
                                   prep["detourage"].items()}},
        "cache_video": cache_video,
        "audio": {"loudness": loud, "probe": probe,
                  "max_silence_s": silence, "tempo_fit": fit,
                  "sfx_events": sfx, "ducking": audio_rep["ducking"],
                  "music": audio_rep.get("music")},
        "qc_visuel": qc, "qr_modules": qr_check, "manifest_verdict": manifest["verdict"],
        "manifest_commercial": manifest["verdict_commercial"],
        "wall_s": round(time.time() - t0, 2),
    }
    (out_dir / "storyboard-v3.json").write_text(
        json.dumps(sb, ensure_ascii=False, indent=1), encoding="utf-8")
    (out_dir / "manifeste-v3.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")
    (out_dir / "rapport-qc-v3.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=1, default=str),
        encoding="utf-8")
    if not qc["livrable"]:      # porte de livraison, même message qu'avant
        raise AssertionError(
            f"QC visuel ShadowX bloquant (score {qc['score']}/100, "
            f"verdict {qc['verdict']}):\n- " + "\n- ".join(qc["blocking"]))
    return report


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(description="ShadowX boutique v3 FR")
    ap.add_argument("--out", default=str(ROOT / "exports/metier-boutique-v3"))
    ap.add_argument("--iteration", type=int, default=1)
    ap.add_argument("--voice", choices=("edge", "cache", "muet"),
                    default="edge",
                    help="cache = voix Edge v2 ré-rythmées si le "
                         "service Edge est injoignable ; muet = "
                         "musique + SFX sans voix")
    ap.add_argument("--theme", default="ivoire-prune",
                    choices=sorted(art.THEMES))
    a = ap.parse_args()
    rep = render_v3(a.out, iteration=a.iteration, voice_mode=a.voice,
                    theme_name=a.theme)
    print(json.dumps({"out": rep["out"], "total_s": rep["total_s"],
                      "qc_score": rep["qc_visuel"]["score"],
                      "qc_verdict": rep["qc_visuel"]["verdict"],
                      "blocking": rep["qc_visuel"]["blocking"],
                      "loudness": rep["audio"]["loudness"],
                      "probe": rep["audio"]["probe"],
                      "max_silence_s": rep["audio"]["max_silence_s"],
                      "cache": rep["cache_video"],
                      "wall_s": rep["wall_s"]},
                     ensure_ascii=False, indent=1))
