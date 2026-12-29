#!/usr/bin/env python3
"""ShadowX — scène = code éditable versionné (nano-code2video /
Qwen-SVG, gratuit local, 26 déc. 2026).

Principe : une scène n'est pas un fichier vidéo figé, c'est du
CODE éditable et versionné (spec JSON + SVG) — personnages,
décors, caméra, dialogue, timing modifiables par paramètre,
rendu DÉTERMINISTE (même spec + même seed = même hash), sans
modèle payant ni cluster, 100 % local CPU.

- `scene_from_scenario` : scénario cache -> spec versionnée
  (schema, version, parent_hash, seed, personnages, décor,
  caméra, dialogue exact, timing).
- `edit_scene` : modification d'un paramètre -> nouvelle version,
  parent_hash chaîné, jamais d'écrasement silencieux.
- `render_svg` : SVG déterministe (décor, personnages vectoriels
  stylisés, objet, sous-titre exact) — prévisualisation/planche,
  pas photoréaliste, jamais présenté comme génération.
- `qwen_svg_prompt` : prompt pour un modèle Qwen local gratuit
  (GGUF CPU) qui génère/améliore le SVG ; `validate_svg` bloque
  script, références externes, événements, entités.
- `render_png` : rasterisation locale PIL depuis la spec
  (déterministe), pour planche de contrôle sans dépendance.

Limite honnête : vectoriel/stylisé, pas de visage photoréaliste ;
le photoréalisme reste L3 Gemini/Wan GPU gratuit + QC preuve.
Rien publié, 0 €.
"""
import copy
import hashlib
import html
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SCHEMA = "shadowx-scene-code-1"

PALETTES = {
    "salon-marocain": ("#3b2a4a", "#c98a3d", "#f2e3c9"),
    "cafe": ("#274156", "#d9a441", "#f7ead2"),
    "chambre-aube": ("#2c3550", "#e0a458", "#efe6d8"),
    "souk-jus": ("#7a3b1e", "#f08c1e", "#fff1d6"),
    "salon-caire": ("#4a2c2c", "#c96f3d", "#f2e0c9"),
    "patisserie": ("#5a2c44", "#e8b04b", "#fdf0dc"),
    "atelier-horlogerie": ("#24382e", "#b08d3e", "#ece2cc"),
}
FORBIDDEN_SVG = re.compile(
    r"<\s*script|<\s*foreignObject|on\w+\s*=|javascript:|"
    r"(?:href|xlink:href)\s*=\s*[\"'](?!#)|<!ENTITY|<!DOCTYPE|"
    r"url\(\s*(?!#)", re.I)


def _hash(obj):
    return hashlib.sha256(json.dumps(
        obj, ensure_ascii=False, sort_keys=True).encode()).hexdigest()


def scene_from_scenario(scenario, seed=20261226):
    """Scénario -> spec de scène éditable versionnée."""
    spec = {
        "schema": SCHEMA, "version": 1, "parent_hash": None,
        "seed": seed, "scenario_id": scenario["id"],
        "mechanic": scenario["mechanic"],
        "format": {"width": 1080, "height": 1920, "fps": 24},
        "decor": {"location": scenario["location"],
                  "label": scenario["location_label"],
                  "objet": scenario["objet"],
                  "palette": list(PALETTES.get(
                      scenario["location"],
                      ("#333333", "#c98a3d", "#f2e3c9")))},
        "camera": {"shot": "fixed-medium", "zoom_start": 1.0,
                   "zoom_end": 1.05, "pan": "none"},
        "characters": [
            {"id": cid, "x": 0.32 if i == 0 else 0.68, "y": 0.58,
             "scale": 1.0, "pose": "assis" if i else "debout"}
            for i, cid in enumerate(scenario["characters"])],
        "dialogue": [
            {"role": l["role"], "speaker_id": l["speaker_id"],
             "speaker": l["speaker"], "voice": l["voice"],
             "text": l["text"], "caption": l["caption"],
             "start_s": round(i * 2.2, 2),
             "end_s": round(i * 2.2 + 2.0, 2)}
            for i, l in enumerate(scenario["lines"])],
        "nature": "scene-code editable versionne, rendu vectoriel "
                  "deterministe local, pas photorealiste, pas une "
                  "generation",
    }
    spec["hash"] = _hash({k: v for k, v in spec.items()
                          if k != "hash"})
    return spec


def edit_scene(spec, changes):
    """Nouvelle version chaînée ; l'originale n'est jamais écrasée."""
    if not isinstance(changes, dict) or not changes:
        raise ValueError("modification vide refusée")
    out = copy.deepcopy(spec)
    for key, value in changes.items():
        if key in ("schema", "version", "parent_hash", "hash"):
            raise ValueError(f"champ protégé non éditable: {key}")
        if isinstance(value, dict) and isinstance(out.get(key), dict):
            out[key].update(value)
        else:
            out[key] = value
    out["version"] = int(spec.get("version", 1)) + 1
    out["parent_hash"] = spec.get("hash")
    out["hash"] = _hash({k: v for k, v in out.items() if k != "hash"})
    return out


def _esc(text):
    return html.escape(str(text), quote=True)


def render_svg(spec, line_index=0):
    """SVG déterministe : même spec -> même chaîne -> même hash."""
    bg, accent, fg = spec["decor"]["palette"]
    w, h = spec["format"]["width"], spec["format"]["height"]
    line = spec["dialogue"][line_index % len(spec["dialogue"])]
    chars = []
    for i, c in enumerate(spec["characters"]):
        cx, cy = int(c["x"] * w), int(c["y"] * h)
        r = int(120 * c.get("scale", 1.0))
        body = accent if i == 0 else fg
        chars.append(
            f'<g id="char-{_esc(c["id"])}">'
            f'<circle cx="{cx}" cy="{cy - r}" r="{r // 2}" '
            f'fill="{body}"/>'
            f'<rect x="{cx - r // 2}" y="{cy - r // 2}" '
            f'width="{r}" height="{int(r * 1.6)}" rx="40" '
            f'fill="{body}" opacity="0.85"/>'
            f'<text x="{cx}" y="{cy + int(r * 1.9)}" '
            f'font-size="44" fill="{fg}" text-anchor="middle">'
            f'{_esc(c["id"])}</text></g>')
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" '
        f'height="{h}" viewBox="0 0 {w} {h}" '
        f'data-schema="{SCHEMA}" data-version="{spec["version"]}" '
        f'data-hash="{spec["hash"]}">'
        f'<rect width="{w}" height="{h}" fill="{bg}"/>'
        f'<rect y="{int(h * 0.72)}" width="{w}" '
        f'height="{int(h * 0.28)}" fill="{accent}" opacity="0.35"/>'
        f'<text x="{w // 2}" y="140" font-size="56" fill="{fg}" '
        f'text-anchor="middle">{_esc(spec["decor"]["label"])}</text>'
        f'<text x="{w // 2}" y="{int(h * 0.78)}" font-size="72" '
        f'fill="{fg}" text-anchor="middle">'
        f'{_esc(spec["decor"]["objet"])}</text>'
        + "".join(chars)
        + f'<rect x="60" y="{h - 300}" width="{w - 120}" height="170" '
          f'rx="36" fill="#000000" opacity="0.72"/>'
          f'<text x="{w // 2}" y="{h - 190}" font-size="54" '
          f'fill="#ffffff" text-anchor="middle" direction="rtl">'
          f'{_esc(line["caption"])}</text></svg>')
    return svg


def validate_svg(svg):
    """QC SVG bloquant : aucun script/référence externe/événement."""
    defects = []
    if not isinstance(svg, str) or "<svg" not in svg:
        defects.append("SVG absent/invalide")
    elif FORBIDDEN_SVG.search(svg):
        defects.append("SVG interdit: script, événement, entité ou "
                       "référence externe bloqué")
    return {"verdict": "GO" if not defects else "NO-GO",
            "defects": defects,
            "sha256": hashlib.sha256(
                str(svg).encode()).hexdigest() if svg else None}


def qwen_svg_prompt(spec):
    """Prompt Qwen local gratuit (GGUF CPU) pour améliorer le SVG."""
    return (
        "You are a local SVG scene coder. Output ONLY one valid "
        "self-contained SVG, no script, no external references, "
        "no event handlers. Scene spec (editable, versioned): "
        + json.dumps({k: spec[k] for k in
                      ("decor", "camera", "characters", "dialogue",
                       "format")}, ensure_ascii=False)
        + ". Keep the exact Arabic caption text, RTL. Stylised "
          "vector characters, Moroccan decor, vertical 1080x1920. "
          "Deterministic: same spec must give the same SVG.")


def render_png(spec, out_path, line_index=0):
    """Rasterisation PIL déterministe depuis la spec (planche)."""
    from PIL import Image, ImageDraw, ImageFont
    bg, accent, fg = spec["decor"]["palette"]
    w, h = 540, 960
    img = Image.new("RGB", (w, h), bg)
    draw = ImageDraw.Draw(img)
    draw.rectangle([0, int(h * 0.72), w, h], fill=accent)
    try:
        font = ImageFont.truetype(
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 28)
        font_ar = ImageFont.truetype(
            "/usr/share/fonts/truetype/noto/NotoSansArabic-Bold.ttf",
            30, layout_engine=ImageFont.Layout.RAQM)
    except OSError:
        font = font_ar = ImageFont.load_default()
    draw.text((w // 2, 60), spec["decor"]["label"], font=font,
              fill=fg, anchor="mm")
    for i, c in enumerate(spec["characters"]):
        cx, cy = int(c["x"] * w), int(c["y"] * h)
        r = 60
        draw.ellipse([cx - r // 2, cy - r, cx + r // 2, cy],
                     fill=accent if i == 0 else fg)
        draw.rounded_rectangle(
            [cx - r // 2, cy - r // 2, cx + r // 2, cy + int(r * 1.6)],
            radius=20, fill=accent if i == 0 else fg)
        draw.text((cx, cy + int(r * 1.9)), c["id"], font=font,
                  fill=fg, anchor="mm")
    line = spec["dialogue"][line_index % len(spec["dialogue"])]
    draw.rounded_rectangle([30, h - 150, w - 30, h - 65], radius=18,
                           fill=(0, 0, 0))
    draw.text((w // 2, h - 107), line["caption"], font=font_ar,
              fill=(255, 255, 255), anchor="mm", direction="rtl",
              language="ar")
    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    img.save(out)
    return {"file": str(out),
            "sha256": hashlib.sha256(out.read_bytes()).hexdigest()}


def status():
    import shadowx_scenario as S
    scenario = S.generate_scenarios(1)[0]
    spec = scene_from_scenario(scenario)
    svg1, svg2 = render_svg(spec), render_svg(spec)
    edited = edit_scene(spec, {"camera": {"zoom_end": 1.12},
                               "decor": {"objet": "القهوة"}})
    bad = validate_svg('<svg><script>alert(1)</script></svg>')
    return {
        "ok": svg1 == svg2 and validate_svg(svg1)["verdict"] == "GO"
        and edited["version"] == 2
        and edited["parent_hash"] == spec["hash"]
        and edited["hash"] != spec["hash"]
        and bad["verdict"] == "NO-GO",
        "deterministe": svg1 == svg2,
        "svg_sha256": validate_svg(svg1)["sha256"],
        "version_editee": edited["version"],
        "svg_malveillant": bad["verdict"],
        "principe": "scene = code editable versionne, rendu "
                    "deterministe local gratuit, sans modele "
                    "payant ni cluster",
    }


if __name__ == "__main__":
    print(json.dumps(status(), ensure_ascii=False, indent=1))
