"""ShadowX Photo — pipeline photo produit pro, 100 % local (PIL/numpy/scipy).

Objectif : sortir du rendu « photo collée sur fond plat » de la boutique v2.
Étapes, dans l'ordre :
  1. QC bloquant      : taille (<400 px rejetée), netteté (variance du
                        laplacien), fond studio vs lifestyle, cohérence du lot.
  2. Étalonnage       : balance des blancs sur le fond neutre + exposition
                        alignée sur le percentile 95 (les hautes lumières,
                        PAS la luminance moyenne : un sac noir et un sac crème
                        ne doivent pas être ramenés au même gris).
  3. Amélioration     : débruitage léger (médian fondu) + netteté (unsharp).
  4. Détourage        : uniquement si le fond est uni (photo studio) —
                        composantes connexes du fond depuis les bords,
                        érosion anti-halo, contour adouci. Sinon : refus
                        propre, on bascule en carte premium arrondie.
  5. Compositing      : fond studio dégradé chaud + halo radial + vignettage,
                        ombre portée douce (silhouette écrasée + ellipse de
                        contact), reflet sol subtil en fondu.
  6. Cartes produit   : cadre fin doré, badge prix, recadrage intelligent
                        (centroïde d'énergie de gradient, règle des tiers).
  7. Séquence         : vues face / détail macro / porté, raccords en fondu
                        enchaîné, push-in lent, zoom matière animé.

Aucun service externe, aucun modèle téléchargé. Droits des photos : à la
charge de l'appelant (démo interne si non vérifiés — voir PHOTO.md).
"""
from __future__ import annotations

import math
import subprocess
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

try:  # scipy présent sur la machine de référence ; repli propre sinon
    from scipy import ndimage as _ndi
except Exception:  # pragma: no cover
    _ndi = None

# ---------------------------------------------------------------- constantes
MIN_SIDE = 400            # px, rejet QC (déjà la règle boutique v2)
MIN_SHARPNESS = 25.0      # variance du laplacien, mesurée à 800 px de côté
STUDIO_BORDER_STD = 12.0  # écart-type moyen des bords : fond « uni »
TARGET_P95 = 236.0        # hautes lumières visées après étalonnage
PALETTE = {               # studio chaud « Maison Lina »
    "bg_top": (250, 246, 239), "bg_bottom": (232, 219, 199),
    "glow": (255, 252, 245), "ink": (43, 33, 24),
    "gold": (176, 138, 62), "muted": (122, 106, 88),
}
_FONTS = {  # premier existant gagne ; repli PIL par défaut
    "serif": ["/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf",
              "/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf"],
    "sans": ["/usr/share/fonts/truetype/noto/NotoSans-Regular.ttf",
             "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"],
    "sans_bold": ["/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf",
                  "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"],
}


def _font(kind, size):
    for p in _FONTS.get(kind, []):
        if Path(p).exists():
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()


# --------------------------------------------------------------------- QC
def _sharpness(rgb: np.ndarray) -> float:
    g = rgb.mean(axis=2)
    lap = (-4 * g[1:-1, 1:-1] + g[:-2, 1:-1] + g[2:, 1:-1]
           + g[1:-1, :-2] + g[1:-1, 2:])
    return float(lap.var())


def _border(rgb: np.ndarray, band=12) -> np.ndarray:
    return np.concatenate([rgb[:band].reshape(-1, 3), rgb[-band:].reshape(-1, 3),
                           rgb[:, :band].reshape(-1, 3),
                           rgb[:, -band:].reshape(-1, 3)])


def analyze_photo(path) -> dict:
    """QC d'une photo : taille, netteté, type de fond, exposition."""
    p = Path(path)
    if not p.exists():
        return {"path": str(p), "ok": False, "errors": ["photo introuvable"]}
    im = Image.open(p).convert("RGB")
    w, h = im.size
    probe = im.copy()
    probe.thumbnail((800, 800))          # netteté comparable entre sources
    a = np.asarray(probe).astype(float)
    border = _border(a)
    border_std = float(border.std(axis=0).mean())
    sharp = _sharpness(a)
    errors, warnings = [], []
    if min(w, h) < MIN_SIDE:
        errors.append(f"trop petite: {w}x{h} (< {MIN_SIDE}px)")
    if sharp < MIN_SHARPNESS:
        errors.append(f"floue: netteté {sharp:.1f} (< {MIN_SHARPNESS})")
    return {
        "path": str(p), "size": (w, h), "sharpness": round(sharp, 1),
        "border_std": round(border_std, 2),
        "border_mean": [round(float(x), 1) for x in border.mean(axis=0)],
        "p95": round(float(np.percentile(a.mean(axis=2), 95)), 1),
        "studio": border_std <= STUDIO_BORDER_STD,
        "ok": not errors, "errors": errors, "warnings": warnings,
    }


def check_photo_set(paths) -> dict:
    """QC du lot : rejette les photos invalides, signale les incohérences
    (fonds mélangés studio/lifestyle, exposition dispersée avant étalonnage)."""
    metas = [analyze_photo(p) for p in paths]
    errors = [f"{Path(m['path']).name}: {e}" for m in metas for e in m["errors"]]
    warnings = []
    kinds = {m["studio"] for m in metas if m["ok"]}
    if len(kinds) > 1:
        warnings.append("fonds incohérents: mélange studio uni / lifestyle "
                        "-> détourer les studio, cartes premium pour les autres")
    p95s = [m["p95"] for m in metas if m["ok"]]
    spread = round(max(p95s) - min(p95s), 1) if len(p95s) > 1 else 0.0
    if spread > 25:
        warnings.append(f"exposition dispersée: p95 écart {spread} "
                        "-> étalonnage harmonisé requis")
    return {"photos": metas, "ok": not errors, "errors": errors,
            "warnings": warnings, "p95_spread_before": spread}


# ------------------------------------------------------------- étalonnage
def harmonize_image(im: Image.Image, meta: dict) -> Image.Image:
    """Balance des blancs (sur fond neutre si studio) + exposition p95.

    Gains bornés : on harmonise, on ne réinvente pas la photo."""
    a = np.asarray(im.convert("RGB")).astype(float)
    if meta.get("studio"):
        mean = np.array(meta["border_mean"], dtype=float)
        if mean.min() > 40:                      # fond clair neutre fiable
            gains = np.clip(mean.mean() / np.maximum(mean, 1), 0.92, 1.08)
            a *= gains
    gain = float(np.clip(TARGET_P95 / max(meta.get("p95", TARGET_P95), 1),
                         0.90, 1.14))
    a *= gain
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))


def enhance(im: Image.Image) -> Image.Image:
    """Débruitage léger + netteté + micro-contraste, sans halos agressifs."""
    soft = im.filter(ImageFilter.MedianFilter(3))
    im = Image.blend(im, soft, 0.35)                       # bruit JPEG calmé
    im = im.filter(ImageFilter.UnsharpMask(radius=2.2, percent=68, threshold=2))
    im = ImageEnhance.Contrast(im).enhance(1.04)
    im = ImageEnhance.Color(im).enhance(1.05)
    return im


def prepare(path, meta=None) -> Image.Image:
    """Photo prête à composer : étalonnage harmonisé + amélioration."""
    meta = meta or analyze_photo(path)
    return enhance(harmonize_image(Image.open(path).convert("RGB"), meta))


# -------------------------------------------------------------- détourage
def detourage(im: Image.Image, meta: dict, tol=26.0):
    """Détoure un produit sur fond uni. Retourne (RGBA, info) ou (None, info)
    si le fond n'est pas uni : mieux vaut une carte premium qu'un halo sale.

    Méthode : pixels proches de la couleur de fond ET connectés aux bords
    (composantes connexes) = fond. L'intérieur blanc d'un produit crème,
    fermé par ses bordures, n'est donc pas troué."""
    if not meta.get("studio"):
        return None, {"reason": f"fond non uni (std {meta.get('border_std')})"}
    a = np.asarray(im.convert("RGB")).astype(float)
    bg = np.array(meta["border_mean"], dtype=float)
    dist = np.sqrt(((a - bg) ** 2).sum(axis=2))
    like_bg = dist < tol
    if _ndi is not None:
        labels, n_lab = _ndi.label(like_bg)
        edge = set(np.unique(np.concatenate(
            [labels[0], labels[-1], labels[:, 0], labels[:, -1]])).tolist())
        bg_ids = [i for i in edge if i > 0]
        # Fond enfermé (intérieur d'une anse fermée par des chaînes) : une
        # composante non reliée aux bords mais PLATE comme le fond (std < 4,5,
        # distance moyenne faible) est du fond, pas du produit. Un produit
        # clair texturé (cuir crème grainé) a un std bien supérieur : épargné.
        for i in range(1, n_lab + 1):
            if i in edge:
                continue
            mask = labels == i
            if mask.sum() < 0.005 * mask.size:
                continue
            if (a[mask].std(axis=0).mean() < 4.5
                    and dist[mask].mean() < tol * 0.45):
                bg_ids.append(i)
        bg_mask = np.isin(labels, bg_ids)
    else:  # repli sans scipy : seuil seul (risque de trous, signalé)
        bg_mask = like_bg
    alpha = np.where(bg_mask, 0, 255).astype(np.uint8)
    # anti-halo : éroder 1 px, puis adoucir le contour
    if _ndi is not None:
        alpha = (_ndi.binary_erosion(alpha > 0, iterations=1) * 255).astype(np.uint8)
    alpha_im = Image.fromarray(alpha).filter(ImageFilter.GaussianBlur(1.1))
    out = im.convert("RGBA")
    out.putalpha(alpha_im)
    bbox = alpha_im.point(lambda v: 255 if v > 24 else 0).getbbox()
    if bbox is None:
        return None, {"reason": "masque vide"}
    pad = 6
    bbox = (max(0, bbox[0] - pad), max(0, bbox[1] - pad),
            min(out.width, bbox[2] + pad), min(out.height, bbox[3] + pad))
    return out.crop(bbox), {"bbox": bbox, "bg_removed_pct":
                            round(100 * float(bg_mask.mean()), 1)}


# ------------------------------------------------------------ fond studio
def studio_background(w, h, palette=PALETTE) -> Image.Image:
    """Dégradé vertical chaud + halo radial central + vignettage doux."""
    top = np.array(palette["bg_top"], dtype=float)
    bot = np.array(palette["bg_bottom"], dtype=float)
    t = np.linspace(0, 1, h)[:, None, None]
    img = top[None, None, :] * (1 - t) + bot[None, None, :] * t
    img = np.repeat(img, w, axis=1)
    yy, xx = np.mgrid[0:h, 0:w]
    d = np.sqrt(((xx - w / 2) / (0.72 * w)) ** 2 + ((yy - 0.42 * h) / (0.55 * h)) ** 2)
    glow = np.clip(1 - d, 0, 1) ** 2 * 14
    img += glow[:, :, None]
    vig = np.clip((d - 0.85), 0, 1) ** 2 * 26          # coins assombris
    img -= vig[:, :, None]
    return Image.fromarray(np.clip(img, 0, 255).astype(np.uint8))


def _soft_shadow(product: Image.Image, w, h) -> Image.Image:
    """Ombre portée : silhouette écrasée au sol + ellipse de contact."""
    alpha = product.split()[3]
    sil = Image.new("RGBA", product.size, (58, 44, 30, 0))
    sil.putalpha(alpha.point(lambda v: int(v * 0.34)))
    sil = sil.resize((product.width, max(8, int(product.height * 0.16))),
                     Image.LANCZOS).filter(ImageFilter.GaussianBlur(18))
    contact = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(contact)
    d.ellipse([w * 0.14, h * 0.30, w * 0.86, h * 0.78], fill=(58, 44, 30, 88))
    contact = contact.filter(ImageFilter.GaussianBlur(34))
    contact.alpha_composite(sil, (0, int(h * 0.30)))
    return contact


def _reflection(product: Image.Image, height_ratio=0.26) -> Image.Image:
    """Reflet sol : bas du produit retourné, fondu vertical, très subtil."""
    flip = product.transpose(Image.FLIP_TOP_BOTTOM)
    rh = max(8, int(product.height * height_ratio))
    flip = flip.crop((0, 0, product.width, rh)).filter(ImageFilter.GaussianBlur(3))
    a = np.asarray(flip.split()[3]).astype(float)
    fade = np.linspace(0.16, 0.0, rh)[:, None]
    flip.putalpha(Image.fromarray((a * fade).astype(np.uint8)))
    return flip


# ------------------------------------------------------- recadrage / carte
def smart_focus(im: Image.Image):
    """Point d'intérêt (fx, fy) : centroïde de l'énergie de gradient,
    ramené vers le tiers supérieur (les produits vivent rarement en bas)."""
    small = im.convert("L").resize((160, 160))
    g = np.asarray(small).astype(float)
    energy = np.abs(np.gradient(g, axis=1)) + np.abs(np.gradient(g, axis=0))
    energy = np.clip(energy - np.percentile(energy, 70), 0, None)
    if energy.sum() <= 0:
        return 0.5, 0.42
    yy, xx = np.mgrid[0:160, 0:160]
    fx = float((energy * xx).sum() / energy.sum() / 160)
    fy = float((energy * yy).sum() / energy.sum() / 160)
    return float(np.clip(fx, 0.30, 0.70)), float(np.clip(fy * 0.8 + 0.08, 0.25, 0.65))


def cover_crop(im: Image.Image, w, h, focus=None) -> Image.Image:
    """Recadre au format w:h autour du sujet (pas un centre aveugle)."""
    fx, fy = focus or smart_focus(im)
    scale = max(w / im.width, h / im.height)
    nw, nh = round(im.width * scale), round(im.height * scale)
    im = im.resize((nw, nh), Image.LANCZOS)
    x = int(np.clip(fx * nw - w / 2, 0, nw - w))
    y = int(np.clip(fy * nh - h / 2, 0, nh - h))
    return im.crop((x, y, x + w, y + h))


_CARD_CACHE = {}


def _card_parts(w, h, radius, border):
    """Masque + cadre + ombre d'une carte, mis en cache (le flou d'ombre
    est le poste coûteux en animation macro)."""
    key = (w, h, radius, border)
    if key not in _CARD_CACHE:
        mask = Image.new("L", (w, h), 0)
        ImageDraw.Draw(mask).rounded_rectangle(
            [0, 0, w - 1, h - 1], radius, fill=255)
        frame = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        ImageDraw.Draw(frame).rounded_rectangle(
            [1, 1, w - 2, h - 2], radius, outline=border + (210,), width=3)
        shadow = Image.new("RGBA", (w + 90, h + 90), (0, 0, 0, 0))
        sh = Image.new("L", (w, h), 0)
        ImageDraw.Draw(sh).rounded_rectangle(
            [0, 0, w - 1, h - 1], radius, fill=110)
        shadow.paste(Image.new("RGBA", (w, h), (58, 44, 30, 255)), (45, 58), sh)
        shadow = shadow.filter(ImageFilter.GaussianBlur(30))
        _CARD_CACHE[key] = (mask, frame, shadow)
    return _CARD_CACHE[key]


def rounded_card(photo: Image.Image, w, h, radius=52, border=PALETTE["gold"]):
    """Carte premium : photo recadrée sujet, coins arrondis, cadre fin,
    ombre portée — le repli propre quand le détourage est impossible."""
    mask, frame, shadow = _card_parts(w, h, radius, border)
    card = cover_crop(photo, w, h).convert("RGBA")
    card.putalpha(mask)
    card.alpha_composite(frame)
    out = shadow.copy()
    out.alpha_composite(card, (45, 45))
    return out  # marge de 45 px tout autour pour l'ombre


def price_badge(text, palette=PALETTE, scale=1.0) -> Image.Image:
    """Badge prix : pastille sombre, texte doré clair, liseré fin."""
    font = _font("sans_bold", int(58 * scale))
    probe = ImageDraw.Draw(Image.new("RGB", (10, 10)))
    tw = probe.textlength(text, font=font)
    w, h = int(tw + 84 * scale), int(104 * scale)
    badge = Image.new("RGBA", (w + 40, h + 40), (0, 0, 0, 0))
    d = ImageDraw.Draw(badge)
    d.rounded_rectangle([24, 28, 16 + w, 12 + h], h // 2, fill=(43, 33, 24, 96))
    badge = badge.filter(ImageFilter.GaussianBlur(9))
    d = ImageDraw.Draw(badge)
    d.rounded_rectangle([20, 20, 20 + w, 20 + h], h // 2,
                        fill=palette["ink"] + (255,),
                        outline=palette["gold"] + (255,), width=3)
    d.text((20 + w / 2, 20 + h / 2 + 2), text, font=font, anchor="mm",
           fill=(246, 231, 199, 255))
    return badge


def _draw_texts(frame, scene, w, h, alpha=1.0, dy=0):
    """Titre serif + sous-titre espacé + filet doré, en fondu/montée."""
    if alpha <= 0:
        return frame
    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    ink, gold, muted = PALETTE["ink"], PALETTE["gold"], PALETTE["muted"]
    y = int(h * 0.070) + dy
    if scene.get("kicker"):
        d.text((w / 2, y), " ".join(scene["kicker"].upper()),
               font=_font("sans_bold", 34), anchor="mm", fill=gold + (255,))
        y += 86
    if scene.get("title"):
        d.text((w / 2, y), scene["title"], font=_font("serif", 92),
               anchor="mm", fill=ink + (255,))
        y += 78
    d.line([w / 2 - 70, y, w / 2 + 70, y], fill=gold + (255,), width=3)
    if scene.get("subtitle"):
        d.text((w / 2, y + 58), scene["subtitle"], font=_font("sans", 44),
               anchor="mm", fill=muted + (255,))
    if scene.get("caption"):     # légende basse (vue / détail)
        d.text((w / 2, h * 0.928), " ".join(scene["caption"].upper()),
               font=_font("sans_bold", 36), anchor="mm", fill=muted + (255,))
    if alpha < 1:
        layer.putalpha(layer.split()[3].point(lambda v: int(v * alpha)))
    frame.alpha_composite(layer)
    return frame


def _frame_border(frame, w, h):
    d = ImageDraw.Draw(frame)
    d.rectangle([34, 34, w - 35, h - 35], outline=PALETTE["gold"] + (120,), width=2)
    return frame


# ------------------------------------------------------------- scènes
class _Scene:
    """Plan pré-composé + animation paramétrée par t (0..1)."""

    def __init__(self, scene, w, h):
        self.s, self.w, self.h = scene, w, h
        self.bg = studio_background(w, h).convert("RGBA")
        meta = analyze_photo(scene["photo"])
        if not meta["ok"]:
            raise ValueError(f"QC photo rejetée {scene['photo']}: {meta['errors']}")
        photo = prepare(scene["photo"], meta)
        kind = scene.get("type", "hero")
        self.kind = kind
        self.badge = price_badge(scene["badge"]) if scene.get("badge") else None
        if kind == "hero":
            cut, info = detourage(photo, meta)
            if cut is None:      # repli honnête : carte, pas de faux détourage
                self.kind = "card"
                self._build_card(photo)
            else:
                self.info = info
                target_w = int(w * scene.get("product_w", 0.81))
                scale = target_w / cut.width
                self.product = cut.resize(
                    (target_w, int(cut.height * scale)), Image.LANCZOS)
                self.floor_y = int(h * 0.750)
                self.shadow = _soft_shadow(self.product, self.product.width,
                                           int(self.product.height * 0.42))
                self.refl = _reflection(self.product)
        elif kind == "card":
            self._build_card(photo)
        elif kind == "macro":
            focus = scene.get("focus") or smart_focus(photo)
            self.macro_src = photo
            self.focus = focus
            self.zoom = scene.get("zoom", (1.55, 2.05))
        else:
            raise ValueError(f"type de scène inconnu: {kind}")

    def _build_card(self, photo):
        cw, ch = int(self.w * 0.86), int(self.h * 0.60)
        self.card = rounded_card(photo, cw, ch)
        self.card_xy = ((self.w - self.card.width) // 2, int(self.h * 0.235))

    def _paste_centered(self, frame, img, cx, bottom_y, scale=1.0):
        if scale != 1.0:
            img = img.resize((max(2, int(img.width * scale)),
                              max(2, int(img.height * scale))), Image.LANCZOS)
        frame.alpha_composite(img, (int(cx - img.width / 2),
                                    int(bottom_y - img.height)))
        return img

    def frame(self, t):
        """t: progression 0..1 dans la scène."""
        w, h = self.w, self.h
        frame = self.bg.copy()
        ease = 1 - (1 - t) ** 2
        if self.kind == "hero":
            scale = 1.0 + 0.045 * ease                     # push-in lent
            pw = int(self.product.width * scale)
            prod = self.product.resize(
                (pw, int(self.product.height * scale)), Image.LANCZOS)
            floor = self.floor_y
            sh = self.shadow.resize((pw, int(self.shadow.height * scale)),
                                    Image.LANCZOS)
            frame.alpha_composite(sh, ((w - pw) // 2, floor - int(sh.height * 0.62)))
            refl = self.refl.resize((pw, int(self.refl.height * scale)),
                                    Image.LANCZOS)
            frame.alpha_composite(refl, ((w - pw) // 2, floor + 6))
            frame.alpha_composite(prod, ((w - pw) // 2, floor - prod.height))
        elif self.kind == "card":
            scale = 1.0 + 0.03 * ease
            card = self.card.resize((int(self.card.width * scale),
                                     int(self.card.height * scale)), Image.LANCZOS)
            x = (w - card.width) // 2
            y = self.card_xy[1] - int((card.height - self.card.height) / 2)
            frame.alpha_composite(card, (x, y))
        elif self.kind == "macro":
            z = self.zoom[0] + (self.zoom[1] - self.zoom[0]) * ease
            src = self.macro_src
            cw, ch = src.width / z, src.width / z * (h / w) * 0.62
            ch = min(ch, src.height / z * 1.6)
            fx = self.focus[0] + 0.03 * (ease - 0.5)       # dérive lente
            x0 = float(np.clip(fx * src.width - cw / 2, 0, src.width - cw))
            y0 = float(np.clip(self.focus[1] * src.height - ch / 2,
                               0, src.height - ch))
            crop = src.crop((int(x0), int(y0), int(x0 + cw), int(y0 + ch)))
            band_h = int(h * 0.62)
            band = cover_crop(crop, int(w * 0.86), band_h, focus=(0.5, 0.5))
            card = rounded_card(band, int(w * 0.86), band_h)
            frame.alpha_composite(card, ((w - card.width) // 2, int(h * 0.235)))
        text_a = min(1.0, t / 0.18) if t < 0.5 else 1.0
        _draw_texts(frame, self.s, w, h, alpha=text_a,
                    dy=int(26 * (1 - min(1.0, t / 0.18))))
        if self.badge:
            pop = min(1.0, max(0.0, (t - 0.22) / 0.20))
            pop = 1 - (1 - pop) ** 3
            if pop > 0:
                b = self.badge.resize(
                    (max(2, int(self.badge.width * (0.7 + 0.3 * pop))),
                     max(2, int(self.badge.height * (0.7 + 0.3 * pop)))),
                    Image.LANCZOS)
                if pop < 1:
                    b.putalpha(b.split()[3].point(lambda v: int(v * pop)))
                frame.alpha_composite(
                    b, ((w - b.width) // 2, int(h * 0.862) - b.height // 2))
        return _frame_border(frame, w, h).convert("RGB")


def render_sequence(scenes, out_path, size=(1080, 1920), fps=30,
                    xfade=0.45, crf=18):
    """Rend la séquence multi-vues en MP4 (fondu enchaîné entre scènes).

    scenes: [{type: hero|card|macro, photo, dur, kicker, title, subtitle,
              caption, badge, focus?, zoom?}, ...]
    Retourne {out, dur, frames, scenes:[{type effectif, dur}]}."""
    w, h = size
    built = [_Scene(s, w, h) for s in scenes]
    durs = [float(s.get("dur", 3.0)) for s in scenes]
    total = sum(durs)
    n = int(round(total * fps))
    starts = np.cumsum([0] + durs[:-1])
    cmd = ["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
           "-s", f"{w}x{h}", "-r", str(fps), "-i", "-",
           "-c:v", "libx264", "-preset", "medium", "-crf", str(crf),
           "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(out_path)]
    Path(out_path).parent.mkdir(parents=True, exist_ok=True)
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    try:
        for i in range(n):
            tsec = i / fps
            idx = int(np.searchsorted(starts, tsec, side="right") - 1)
            idx = min(idx, len(built) - 1)
            local = (tsec - starts[idx]) / durs[idx]
            frame = built[idx].frame(min(1.0, local))
            # fondu enchaîné : fin de scène -> début de la suivante
            remain = starts[idx] + durs[idx] - tsec
            if idx + 1 < len(built) and remain < xfade:
                nxt = built[idx + 1].frame(0.0)
                frame = Image.blend(frame, nxt, 1 - remain / xfade)
            proc.stdin.write(np.asarray(frame).tobytes())
    finally:
        proc.stdin.close()
        proc.wait()
    if proc.returncode != 0:
        raise RuntimeError(f"ffmpeg a échoué (code {proc.returncode})")
    return {"out": str(out_path), "dur": round(total, 2), "frames": n,
            "size": size, "fps": fps,
            "scenes": [{"type": b.kind, "dur": d} for b, d in zip(built, durs)]}
