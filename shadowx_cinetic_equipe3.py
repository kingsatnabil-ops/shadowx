#!/usr/bin/env python3
"""ShadowX Cinetic équipe 3 — template pub produit paramétrable, local, 0 €.

Amélioration prouvée au-dessus de ``shadowx_cinetic.py`` (démo motion-ad
fixe) : une pub produit Hivernia/ShadowX entièrement paramétrable
(marque, produit, accroche, bénéfices, prix, prix barré, devise, CTA,
couleurs hex, format, BPM, durée) rendue localement de façon
déterministe (Pillow + numpy + ffmpeg, aucun asset tiers, aucune photo
produit fabriquée : carte abstraite assumée), score synthétisé
original sur grille BPM, puis QC mesuré ShadowX
(``shadowx_qc_video``) + QC complémentaire Cinetic tempo/review
(``shadowx_cinetic_qc``, extraction MIT Leonxlnx).

Gardes dures, testées dans ``test_cinetic_equipe3.py`` :
- musique ORIGINALE seulement : toute source externe est bloquée,
  avec ou sans licence déclarée (une licence déclarée dans un JSON
  n'est pas vérifiable localement ; le catalogue Cinetic est un index
  de liens tiers, jamais une source automatique) ;
- aucun token Claude/Codex, aucun achat, rien publié ;
- pas de personnage photoréaliste, pas de fausse photo produit ;
- première frame pleine et lumineuse (couverture Shorts/Reels) :
  aucun fondu depuis le noir ;
- contraste texte/fond >= 4,5 (WCAG) bloquant ;
- scènes calées sur la grille BPM (écart <= 0,04 s) ;
- déterminisme : même spec -> mêmes frames (hash) et, à réglages
  ffmpeg fixés (threads=1, métadonnées neutralisées), même MP4.
"""
import argparse
import hashlib
import json
import math
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

FORMATS = {
    "9x16": (1080, 1920), "16x9": (1920, 1080), "1x1": (1080, 1080),
    # Aperçus rapides (tests/itération) : mêmes proportions, non destinés
    # à publication tels quels.
    "9x16-preview": (540, 960), "16x9-preview": (960, 540),
    "1x1-preview": (540, 540),
}
CURRENCIES = {"EUR": "€", "USD": "$", "MAD": "DH", "CHF": "CHF"}
HEX_RE = re.compile(r"^#[0-9a-fA-F]{6}$")
URL_RE = re.compile(r"(https?://|www\.)", re.I)

PRESETS = {
    "hivernia": {
        "brand": "Hivernia",
        "product": "Chaussettes Pilou Pilou",
        "hook": "Pieds gelés ?",
        "benefits": ["Douces comme un plaid", "Livraison suivie offerte dès 49 €"],
        "price": 24.99, "compare_at_price": 39.99, "currency": "EUR",
        "cta": "Voir sur hivernia.com",
        "colors": {"bg_top": "#1b1035", "bg_bottom": "#5b1a4d",
                   "accent": "#ffb84d", "accent2": "#ff6b9d",
                   "text": "#ffffff"},
    },
    "shadowx": {
        "brand": "ShadowX",
        "product": "ShadowX",
        "hook": "Calculé une fois.",
        "benefits": ["Personnalisé pour toi", "Cache · QC · Export"],
        "price": None, "compare_at_price": None, "currency": "EUR",
        "cta": "Hit cache : 0 génération",
        "colors": {"bg_top": "#121840", "bg_bottom": "#581c6e",
                   "accent": "#40e0d0", "accent2": "#ffc440",
                   "text": "#ffffff"},
    },
}


def build_spec(preset="hivernia", **overrides):
    """Spec complète éditable depuis un preset + surcharges paramétrables."""
    if preset not in PRESETS:
        raise ValueError(f"preset inconnu: {preset} "
                         f"(choix: {sorted(PRESETS)})")
    spec = json.loads(json.dumps(PRESETS[preset]))  # copie profonde
    spec.update({
        "template": "shadowx-cinetic-equipe3-pub-produit-v1",
        "preset": preset,
        "duration_s": 12.0, "format": "9x16", "fps": 30, "bpm": 120,
        "seed": 42,
        "music": {"source": "original_synth",
                  "licence": "original ShadowX synth, "
                             "no third-party recording"},
        "photorealistic_characters": False,
        "product_photo": False,
        "agent_tokens_included": False,
        "published": False, "cost_eur": 0,
    })
    colors = overrides.pop("colors", None)
    if colors:
        spec["colors"].update(colors)
    spec.update(overrides)
    w, h = FORMATS.get(spec.get("format"), (0, 0))
    spec["width"], spec["height"] = w, h
    spec["scenes"] = scene_timeline(spec)
    return spec


def scene_timeline(spec):
    """Scènes hook -> produit -> bénéfices -> prix -> CTA, sur grille BPM."""
    dur = float(spec.get("duration_s") or 12.0)
    bpm = float(spec.get("bpm") or 120)
    beat = 60.0 / bpm if bpm else 0.5

    def snap(x):
        return round(round(x / beat) * beat, 3)

    benefits = [str(b) for b in (spec.get("benefits") or [])]
    raw = [("hook", 0.0, str(spec.get("hook") or "")),
           ("product", dur * 0.18, str(spec.get("product") or ""))]
    start, span = dur * 0.36, dur * 0.30
    for i, benefit in enumerate(benefits):
        raw.append(("benefit", start + span * i / max(1, len(benefits)),
                    benefit))
    if spec.get("price") is not None:
        raw.append(("price", dur * 0.70, format_price(spec)))
    raw.append(("cta", dur * 0.86, str(spec.get("cta") or "")))
    scenes, last = [], -1.0
    for kind, at, text in raw:
        at = snap(min(at, dur - beat))
        if at <= last:  # grille stricte, jamais deux scènes au même temps
            at = snap(last + beat)
        scenes.append({"kind": kind, "at_s": at, "text": text})
        last = at
    return scenes


def format_price(spec):
    price = spec.get("price")
    if price is None:
        return ""
    symbol = CURRENCIES.get(spec.get("currency", "EUR"), "€")
    amount = f"{float(price):,.2f}".replace(",", " ").replace(".", ",")
    return f"{amount} {symbol}"


def discount_pct(spec):
    price, compare = spec.get("price"), spec.get("compare_at_price")
    if price is None or not compare:
        return None
    return round((1 - float(price) / float(compare)) * 100)


def _rgb(hex_color):
    return tuple(int(hex_color[i:i + 2], 16) for i in (1, 3, 5))


def _luminance(rgb):
    def chan(c):
        c = c / 255.0
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = (chan(c) for c in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast_ratio(hex_a, hex_b):
    la, lb = _luminance(_rgb(hex_a)), _luminance(_rgb(hex_b))
    hi, lo = max(la, lb), min(la, lb)
    return (hi + 0.05) / (lo + 0.05)


def validate_spec(spec):
    """Validation bloquante. Liste d'erreurs (vide = GO)."""
    errors = []
    if not isinstance(spec, dict):
        return ["spec_not_object"]
    dur = float(spec.get("duration_s") or 0)
    if not (6 <= dur <= 30):
        errors.append("duration_out_of_range_6_30s")
    if spec.get("format") not in FORMATS:
        errors.append(f"format_not_supported:{spec.get('format')}")
    elif (spec.get("width"), spec.get("height")) != FORMATS[spec["format"]]:
        errors.append("format_dimensions_mismatch")
    if spec.get("fps") not in (24, 25, 30, 60):
        errors.append("fps_not_supported")
    bpm = float(spec.get("bpm") or 0)
    if not (80 <= bpm <= 160):
        errors.append("bpm_out_of_range_80_160")

    for field, max_len in (("brand", 24), ("product", 42), ("hook", 42),
                           ("cta", 42)):
        text = str(spec.get(field) or "").strip()
        if not text or len(text) > max_len:
            errors.append(f"{field}_invalid")
    benefits = spec.get("benefits") or []
    if not (1 <= len(benefits) <= 3):
        errors.append("benefits_must_be_1_to_3")
    for benefit in benefits:
        if not str(benefit).strip() or len(str(benefit)) > 48:
            errors.append(f"benefit_invalid:{str(benefit)[:20]}")

    price, compare = spec.get("price"), spec.get("compare_at_price")
    if price is not None:
        if not isinstance(price, (int, float)) or not (0 < price <= 100000):
            errors.append("price_invalid")
        if spec.get("currency") not in CURRENCIES:
            errors.append(f"currency_not_supported:{spec.get('currency')}")
    if compare is not None:
        if price is None or not isinstance(compare, (int, float)) \
                or compare <= price:
            errors.append("compare_at_price_must_exceed_price")

    colors = spec.get("colors") or {}
    for name in ("bg_top", "bg_bottom", "accent", "accent2", "text"):
        if not HEX_RE.match(str(colors.get(name, ""))):
            errors.append(f"color_invalid:{name}")
    if not errors:
        for bg in ("bg_top", "bg_bottom"):
            if contrast_ratio(colors["text"], colors[bg]) < 4.5:
                errors.append(f"text_contrast_below_4_5_on_{bg}")

    # Musique originale seulement : tout le reste est bloqué, licence
    # déclarée ou non (non vérifiable localement), chemin/URL compris.
    music = spec.get("music") or {}
    if music.get("source") != "original_synth":
        errors.append("external_music_blocked_original_synth_only")
    for key in ("path", "file", "url", "link"):
        if music.get(key):
            errors.append(f"external_music_{key}_blocked")

    if spec.get("photorealistic_characters"):
        errors.append("motion_template_cannot_claim_photorealistic_characters")
    if spec.get("product_photo"):
        errors.append("abstract_card_cannot_claim_product_photo")

    beat = 60.0 / bpm if bpm else 0.5
    last = -1.0
    for scene in spec.get("scenes") or scene_timeline(spec):
        at = float(scene["at_s"])
        if at <= last and last >= 0 or at >= dur:
            errors.append(f"scene_time_invalid:{at}")
        if abs(at / beat - round(at / beat)) * beat > 0.04:
            errors.append(f"scene_off_beat_grid:{at}")
        last = at
    return errors


def spec_hash(spec):
    canonical = json.dumps(spec, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _font(size, bold=True):
    from PIL import ImageFont
    candidates = [
        "/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf" if bold
        else "/usr/share/fonts/truetype/noto/NotoSans-Regular.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold
        else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    ]
    for path in candidates:
        if Path(path).exists():
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def _fit_font(draw, text, max_width, start_size):
    """Plus grande taille <= start_size qui tient dans max_width."""
    size = start_size
    while size > 18:
        font = _font(size)
        bbox = draw.textbbox((0, 0), text, font=font)
        if bbox[2] - bbox[0] <= max_width:
            return font, bbox
        size = int(size * 0.92)
    font = _font(size)
    return font, draw.textbbox((0, 0), text, font=font)


def _wrap(draw, text, max_width, start_size):
    """Retour à la ligne déterministe si le texte reste trop large."""
    font, bbox = _fit_font(draw, text, max_width, start_size)
    if bbox[2] - bbox[0] <= max_width or " " not in text:
        return [text], font
    words, lines, current = text.split(), [], ""
    for word in words:
        trial = f"{current} {word}".strip()
        bbox = draw.textbbox((0, 0), trial, font=font)
        if bbox[2] - bbox[0] <= max_width or not current:
            current = trial
        else:
            lines.append(current)
            current = word
    if current:
        lines.append(current)
    return lines[:3], font


def _background(spec):
    import numpy as np
    from PIL import Image
    w, h = spec["width"], spec["height"]
    top = np.array(_rgb(spec["colors"]["bg_top"]), dtype=float)
    bot = np.array(_rgb(spec["colors"]["bg_bottom"]), dtype=float)
    grad = np.linspace(0, 1, h)[:, None, None]
    img = top[None, None, :] * (1 - grad) + bot[None, None, :] * grad
    return Image.fromarray(np.repeat(img, w, axis=1).astype("uint8"), "RGB")


def _sparkles(spec, t):
    """Points déterministes (seed de la spec), aucun hasard d'exécution."""
    import random
    rng = random.Random(int(spec.get("seed", 42)))
    return [(rng.random(), rng.random(), rng.uniform(0.5, 1.0))
            for _ in range(26)]


def render_frame(spec, bg, t):
    from PIL import ImageDraw
    w, h = spec["width"], spec["height"]
    portrait = h >= w
    img = bg.copy()
    d = ImageDraw.Draw(img, "RGBA")
    accent = _rgb(spec["colors"]["accent"])
    accent2 = _rgb(spec["colors"]["accent2"])
    text_rgb = _rgb(spec["colors"]["text"])
    beat = 60.0 / spec["bpm"]
    pulse = 1 + 0.045 * math.exp(-((t % beat) / 0.09))

    for fx, fy, fs in _sparkles(spec, t):
        x = int(((fx + t * 0.012 * fs) % 1.0) * w)
        y = int(((fy - t * 0.02 * fs) % 1.0) * h)
        r = max(2, int(w * 0.004 * fs * pulse))
        d.ellipse([x - r, y - r, x + r, y + r], fill=accent + (110,))

    # Marque, toujours lisible dès la frame 0 (couverture).
    brand_font, bbox = _fit_font(d, spec["brand"], int(w * 0.7),
                                 int(w * 0.055))
    d.text(((w - (bbox[2] - bbox[0])) // 2 - bbox[0], int(h * 0.045)),
           spec["brand"], font=brand_font, fill=text_rgb + (255,))

    # Carte produit abstraite animée (pas une photo, assumé dans la spec).
    cx, cy = w // 2, int(h * (0.32 if portrait else 0.44))
    cw, ch = int(w * 0.62 * pulse), int(h * (0.24 if portrait else 0.34)
                                         * pulse)
    bob = int(h * 0.014 * math.sin(t * 2.6))
    # Pastilles en orbite : mouvement large continu (tempo Cinetic :
    # aucun passage calme >= 1,2 s, vérifié au QC).
    for i in range(5):
        ang = t * 0.9 + i * (2 * math.pi / 5)
        ox = cx + int(w * 0.40 * math.cos(ang))
        oy = cy + int(h * (0.17 if portrait else 0.24) * math.sin(ang))
        ow, oh = int(w * 0.16 * pulse), int(h * 0.035 * pulse)
        col = accent if i % 2 == 0 else accent2
        d.rounded_rectangle([ox - ow // 2, oy - oh // 2,
                             ox + ow // 2, oy + oh // 2],
                            radius=oh // 2, fill=col + (200,))
    d.rounded_rectangle([cx - cw // 2, cy - ch // 2 + bob,
                         cx + cw // 2, cy + ch // 2 + bob],
                        radius=int(w * 0.05), fill=(255, 255, 255, 235))
    # Monogramme produit (initiale) qui pulse sur le beat.
    initial = (spec["product"].strip()[:1] or "?").upper()
    r = int(min(cw, ch) * 0.30 * pulse)
    mx, my = cx - cw // 4, cy + bob
    d.ellipse([mx - r, my - r, mx + r, my + r], fill=accent + (255,))
    ifont, ibbox = _fit_font(d, initial, r, int(r * 1.1))
    d.text((mx - (ibbox[2] - ibbox[0]) // 2 - ibbox[0],
            my - (ibbox[3] - ibbox[1]) // 2 - ibbox[1]),
           initial, font=ifont, fill=(20, 10, 30, 255))
    for i in range(3):  # barres abstraites qui défilent dans la carte
        frac = ((t * 0.8 + i / 3) % 1.0)
        bw = int(cw * (0.12 + 0.28 * frac))
        y0 = cy - ch // 4 + i * int(ch * 0.22) + bob
        col = accent if i % 2 == 0 else accent2
        d.rounded_rectangle([cx + int(w * 0.02), y0,
                             cx + int(w * 0.02) + bw,
                             y0 + int(ch * 0.11)],
                            radius=int(w * 0.02), fill=col + (255,))

    scenes = spec.get("scenes") or scene_timeline(spec)
    current = scenes[0]
    for scene in scenes:
        if t >= scene["at_s"]:
            current = scene
    local = t - current["at_s"]
    enter = 1 - (1 - max(0.0, min(1.0, local / 0.4))) ** 3
    # Texte opaque dès l'entrée (frame 0 pleine), mouvement par décalage.
    lines, font = _wrap(d, current["text"], int(w * 0.88),
                        int(w * (0.105 if len(current["text"]) <= 14
                                 else 0.075)))
    line_h = int(font.size * 1.18)
    ty = int(h * (0.60 if portrait else 0.72)) \
        - line_h * len(lines) // 2 + int((1 - enter) * h * 0.02)
    if current["kind"] == "cta":  # pill accent derrière le texte CTA
        pad_x, pad_y = int(w * 0.07), int(h * 0.018)
        widest = max(d.textbbox((0, 0), line, font=font)[2]
                     - d.textbbox((0, 0), line, font=font)[0]
                     for line in lines)
        d.rounded_rectangle(
            [(w - widest) // 2 - pad_x, ty - pad_y,
             (w + widest) // 2 + pad_x,
             ty + line_h * len(lines) + pad_y],
            radius=int(h * 0.04), fill=accent + (255,))
    for line in lines:
        bbox = d.textbbox((0, 0), line, font=font)
        tx = (w - (bbox[2] - bbox[0])) // 2 - bbox[0]
        if current["kind"] != "cta":
            d.text((tx + 4, ty + 5), line, font=font, fill=(0, 0, 0, 115))
        fill = (20, 10, 30, 255) if current["kind"] == "cta" \
            else text_rgb + (255,)
        d.text((tx, ty), line, font=font, fill=fill)
        ty += line_h

    if current["kind"] == "price" and spec.get("compare_at_price"):
        pct = discount_pct(spec)
        badge = f"-{pct} %"
        bfont, bbox = _fit_font(d, badge, int(w * 0.4), int(w * 0.07))
        bw = (bbox[2] - bbox[0]) + int(w * 0.08)
        bh = int(font.size * 0.95)
        bx, by = (w - bw) // 2, ty + int(h * 0.015)
        d.rounded_rectangle([bx, by, bx + bw, by + bh],
                            radius=bh // 2, fill=accent2 + (255,))
        d.text((bx + (bw - (bbox[2] - bbox[0])) // 2 - bbox[0],
                by + (bh - (bbox[3] - bbox[1])) // 2 - bbox[1]),
               badge, font=bfont, fill=(20, 10, 30, 255))
        barred = format_price({**spec, "price": spec["compare_at_price"]})
        sfont, bbox = _fit_font(d, barred, int(w * 0.5), int(w * 0.05))
        sx = (w - (bbox[2] - bbox[0])) // 2 - bbox[0]
        sy = by + bh + int(h * 0.012)
        d.text((sx, sy), barred, font=sfont, fill=text_rgb + (220,))
        d.line([sx, sy + (bbox[3] - bbox[1]) // 2,
                sx + (bbox[2] - bbox[0]), sy + (bbox[3] - bbox[1]) // 2],
               fill=accent2 + (255,), width=max(3, int(w * 0.006)))

    for i in range(4):  # points BPM + progression, lisible sans son
        on = int(t / beat) % 4 == i
        x = cx + (i - 1.5) * int(w * 0.07)
        r = int(w * (0.016 if on else 0.010))
        y = int(h * 0.90)
        d.ellipse([x - r, y - r, x + r, y + r],
                  fill=(accent if on else text_rgb) + (230,))
    d.rectangle([0, h - 14, int(w * t / spec["duration_s"]), h],
                fill=accent + (255,))
    return img


def frame_hash(spec, t):
    bg = _background(spec)
    return hashlib.sha256(render_frame(spec, bg, t).tobytes()).hexdigest()


def render(spec, out_mp4):
    """Rendu local déterministe + loudnorm -14 LUFS (2 passes)."""
    errors = validate_spec(spec)
    if errors:
        raise ValueError("spec blocked: " + ", ".join(errors))
    import shadowx_cinetic as base  # score original synthétisé, réutilisé
    out_mp4 = Path(out_mp4)
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    wav = out_mp4.with_suffix(".score.wav")
    base.synth_score(spec, wav)
    bg = _background(spec)
    frames = int(round(spec["duration_s"] * spec["fps"]))
    raw = out_mp4.with_suffix(".raw.mp4")
    cmd = ["ffmpeg", "-y", "-v", "error", "-f", "rawvideo",
           "-pix_fmt", "rgb24", "-s", f"{spec['width']}x{spec['height']}",
           "-r", str(spec["fps"]), "-i", "-", "-i", str(wav),
           "-map_metadata", "-1", "-threads", "1",
           "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "18",
           "-preset", "medium", "-c:a", "aac", "-b:a", "192k",
           "-ar", "48000", "-shortest", str(raw)]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    try:
        for i in range(frames):
            proc.stdin.write(render_frame(spec, bg, i / spec["fps"])
                             .tobytes())
    finally:
        proc.stdin.close()
    if proc.wait() != 0:
        raise RuntimeError("ffmpeg render failed")
    probe = subprocess.run(
        ["ffmpeg", "-hide_banner", "-i", str(raw), "-vn", "-af",
         "loudnorm=I=-14:TP=-2:LRA=11:print_format=json",
         "-f", "null", "-"], capture_output=True, text=True)
    match = re.search(r"\{\s*\"input_i\".*?\}", probe.stderr, re.S)
    if not match:
        raise RuntimeError("loudnorm measure failed")
    m = json.loads(match.group(0))
    filt = (f"loudnorm=I=-14:TP=-2:LRA=11:measured_I={m['input_i']}:"
            f"measured_TP={m['input_tp']}:measured_LRA={m['input_lra']}:"
            f"measured_thresh={m['input_thresh']}:"
            f"offset={m['target_offset']}:linear=true")
    done = subprocess.run(
        ["ffmpeg", "-y", "-v", "error", "-i", str(raw),
         "-map_metadata", "-1", "-threads", "1", "-c:v", "copy",
         "-af", filt, "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
         "-movflags", "+faststart", str(out_mp4)],
        capture_output=True, text=True)
    if done.returncode != 0:
        raise RuntimeError("loudnorm apply failed: " + done.stderr[:300])
    raw.unlink(missing_ok=True)
    return out_mp4


def run_qc(spec, out_mp4, cinetic_out_name=None):
    """QC ShadowX mesuré + QC complémentaire Cinetic tempo/review."""
    from shadowx_qc_video import audit_file
    rapport = Path(out_mp4).with_name("rapport-equipe3.json")
    rapport.write_text(json.dumps({
        "spec": spec, "spec_hash": spec_hash(spec),
        "cuts_s": [s["at_s"] for s in spec["scenes"]],
        "captions": spec["scenes"], "bpm": spec["bpm"],
        "impact_offset_s": 0.0, "discount_pct": discount_pct(spec),
        "music": spec["music"], "published": False, "cost_eur": 0,
        "agent_tokens_included": False,
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    shadowx_qc = audit_file(out_mp4, rapport)
    from shadowx_cinetic_qc import cinetic_qc
    cinetic = cinetic_qc(out_mp4, out_name=cinetic_out_name)
    verdict = "GO" if shadowx_qc["verdict"] == "GO" \
        and cinetic["verdict"] == "GO" else "NO-GO"
    return {"verdict": verdict, "shadowx_qc": shadowx_qc,
            "cinetic_qc": cinetic, "rapport": str(rapport)}


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="Pub produit ShadowX Cinetic équipe 3 (local, 0 €)")
    ap.add_argument("--preset", default="hivernia",
                    choices=sorted(PRESETS))
    ap.add_argument("--spec", help="JSON spec complet (remplace le preset)")
    ap.add_argument("--brand")
    ap.add_argument("--product")
    ap.add_argument("--hook")
    ap.add_argument("--benefit", action="append", dest="benefits")
    ap.add_argument("--price", type=float)
    ap.add_argument("--compare-at-price", type=float)
    ap.add_argument("--currency", choices=sorted(CURRENCIES))
    ap.add_argument("--cta")
    ap.add_argument("--accent", help="couleur hex #RRGGBB")
    ap.add_argument("--bg-top")
    ap.add_argument("--bg-bottom")
    ap.add_argument("--format", dest="format", choices=sorted(FORMATS))
    ap.add_argument("--duration", type=float)
    ap.add_argument("--bpm", type=float)
    ap.add_argument("--out", default=str(
        ROOT / "exports" / "cinetic-equipe3" / "pub-produit-9x16.mp4"))
    ap.add_argument("--qc", action="store_true",
                    help="QC ShadowX + tempo/review Cinetic après rendu")
    ap.add_argument("--cinetic-out-name",
                    help="dossier neuf sous exports/cinetic-qc/")
    ap.add_argument("--validate-only", action="store_true")
    a = ap.parse_args(argv)

    if a.spec:
        spec = json.loads(Path(a.spec).read_text(encoding="utf-8"))
        if "scenes" not in spec:
            spec["scenes"] = scene_timeline(spec)
    else:
        overrides = {}
        for key in ("brand", "product", "hook", "benefits", "price",
                    "compare_at_price", "currency", "cta", "format"):
            if getattr(a, key) is not None:
                overrides[key] = getattr(a, key)
        if a.duration is not None:
            overrides["duration_s"] = a.duration
        if a.bpm is not None:
            overrides["bpm"] = a.bpm
        colors = {k: v for k, v in (("accent", a.accent),
                                    ("bg_top", a.bg_top),
                                    ("bg_bottom", a.bg_bottom)) if v}
        if colors:
            overrides["colors"] = colors
        spec = build_spec(a.preset, **overrides)

    errors = validate_spec(spec)
    if errors:
        print(json.dumps({"verdict": "NO-GO", "errors": errors},
                         ensure_ascii=False, indent=2))
        return 1
    if a.validate_only:
        print(json.dumps({"verdict": "GO", "spec_hash": spec_hash(spec),
                          "scenes": spec["scenes"],
                          "price": format_price(spec),
                          "discount_pct": discount_pct(spec)},
                         ensure_ascii=False, indent=2))
        return 0
    out = render(spec, a.out)
    result = {"file": str(out), "spec_hash": spec_hash(spec),
              "sha256": hashlib.sha256(Path(out).read_bytes()).hexdigest(),
              "price": format_price(spec),
              "discount_pct": discount_pct(spec),
              "music": spec["music"], "published": False, "cost_eur": 0,
              "agent_tokens_included": False}
    if a.qc:
        qc = run_qc(spec, out, cinetic_out_name=a.cinetic_out_name)
        result["qc_verdict"] = qc["verdict"]
        result["shadowx_counts"] = qc["shadowx_qc"]["counts"]
        result["shadowx_measured"] = qc["shadowx_qc"]["measured"]
        result["cinetic_defects"] = qc["cinetic_qc"]["defects"]
        result["cinetic_review"] = qc["cinetic_qc"]["review"]
        result["cinetic_tempo"] = qc["cinetic_qc"]["tempo"]
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0 if qc["verdict"] == "GO" else 1
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
