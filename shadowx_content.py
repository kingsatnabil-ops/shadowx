#!/usr/bin/env python3
"""ShadowX Content layer (2026-12-24): 3 briques inspirées/adaptées de
blotato/contentskills (MIT, Copyright (c) 2026 Blotato — voir
assets/sfx-contentskills/LICENSE-ContentSkills-MIT.txt et THIRD_PARTY.md).
Implémentation propre ShadowX (aucun code JS repris) ; seuls les 29 SFX
synthétisés + catalog.json sont copiés tels quels sous licence MIT.
Aucun Blotato, aucun kie.ai, aucun paiement : 100 % local ffmpeg.
Briques : (1) storyboard + QC + approbation humaine avant rendu,
(2) captions FR/AR (SRT/ASS, RTL) + SFX aux coupes, (3) thèmes FR/AR.
"""
import json, subprocess
from pathlib import Path
from shadowx_pro import cache_key, cache_get, cache_put, file_hash

ROOT = Path(__file__).parent
SFX_DIR = ROOT / "assets" / "sfx-contentskills"
THEMES_DIR = ROOT / "themes"

# --- Brique 3 : thèmes FR/AR (adaptés modern/minimal/editorial) ---
THEMES = {
    "modern-fr": {"lang": "fr", "rtl": False, "font": "DejaVu Sans",
                  "primary": "&H00FFFFFF", "back": "&H80000000", "accent": "&H0040C8FF",
                  "caption_style": "boxed", "transition": "whoosh"},
    "minimal-ar": {"lang": "ar", "rtl": True, "font": "Noto Sans Arabic",
                   "primary": "&H00FFFFFF", "back": "&H90000000", "accent": "&H0040C8FF",
                   "caption_style": "boxed", "transition": "swish"},
    "editorial-bilingue": {"lang": "fr+ar", "rtl": False, "font": "DejaVu Sans",
                           "primary": "&H00F5F5F5", "back": "&HA0101010", "accent": "&H0040C8FF",
                           "caption_style": "lower-third", "transition": "whoosh_low"},
}

def write_themes():
    THEMES_DIR.mkdir(exist_ok=True)
    for name, t in THEMES.items():
        (THEMES_DIR / f"{name}.json").write_text(
            json.dumps({"id": name, **t, "source": "adapté de ContentSkills (MIT)"},
                       ensure_ascii=False, indent=1), encoding="utf-8")
    return sorted(THEMES)

# --- Brique 1 : storyboard + QC ---
def make_storyboard(title, theme, scenes, plan=None):
    """scenes: [{dur, visual, caption_fr, caption_ar, sfx?}] -> storyboard dict.
    Approbation humaine obligatoire avant rendu (modèle ContentSkills)."""
    assert theme in THEMES, theme
    out, t = [], 0.0
    for s in scenes:
        out.append({"start": round(t, 3), "dur": s["dur"], "visual": s["visual"],
                    "caption_fr": s.get("caption_fr", ""), "caption_ar": s.get("caption_ar", ""),
                    "sfx": s.get("sfx"), "sfx_gain_db": s.get("sfx_gain_db", -14),
                    "visual_tags": s.get("visual_tags", []),
                    "text": s.get("text", ""), "voice": s.get("voice", ""),
                    "layer": s.get("layer", "caption"),
                    **{k: s[k] for k in ("layout", "motion", "safe_box",
                                         "time_of_day", "role",
                                         "characters", "personnages",
                                         "dialogue", "lines")
                       if k in s}})
        t += s["dur"]
    sb = {"title": title, "theme": theme, "duration_s": round(t, 3),
          "approved": False, "scenes": out}
    if plan is not None: sb["plan"] = plan
    return sb

def qc_storyboard(sb):
    """Retourne liste d'erreurs ([] = OK). Règles : hook caption dès scène 1,
    aucune scène >6 s, captions FR+AR présentes et lisibles (<=90 car.),
    SFX connus du catalogue, pas de trou (starts contigus)."""
    errs, expect = [], 0.0
    # Plafond scène par style (équipe rythme RY-0) : le mélodrame
    # 7,6 s/scène ne doit plus être rejeté par le plafond universel 6 s.
    from shadowx_qc import detect_style as _detect_style
    _plan0 = dict(sb.get("plan") or {})
    _plan0.setdefault("scenes", sb["scenes"])
    _plan0.setdefault("title", sb.get("title", ""))
    _style0 = _detect_style(_plan0)
    scene_cap = {"sketch-darija": 6.0, "melodrame-3d": 11.0,
                 "action": 6.5}.get(_style0, 6.0)
    caption_langs = ("caption_ar",) if _style0 == "sketch-darija" else \
        ("caption_fr",) if _style0 in ("melodrame-3d", "action") else \
        ("caption_fr", "caption_ar")
    catalog = {i["id"] for i in json.loads((SFX_DIR / "catalog.json").read_text())["items"]}
    if not sb["scenes"]: errs.append("aucune scène")
    for i, s in enumerate(sb["scenes"]):
        if abs(s["start"] - expect) > 0.01: errs.append(f"scène {i}: trou/chevauchement")
        expect += s["dur"]
        if s["dur"] > scene_cap:
            errs.append(f"scène {i}: {s['dur']}s > {scene_cap}s")
        if i == 0 and not s["caption_fr"]: errs.append("hook: pas de caption scène 1")
        for lang in caption_langs:
            if not s[lang]: errs.append(f"scène {i}: {lang} vide")
            elif len(s[lang]) > 90: errs.append(f"scène {i}: {lang} trop longue")
        if s.get("sfx") and s["sfx"] not in catalog: errs.append(f"scène {i}: sfx inconnu {s['sfx']}")
    from shadowx_qc import qc_plan, is_cartoon_plan
    plan = dict(sb.get("plan") or {})
    plan.setdefault("scenes", sb["scenes"])
    plan.setdefault("title", sb.get("title", ""))
    plan.setdefault("theme", sb.get("theme", ""))
    if sb.get("plan") is not None:
        errs += qc_plan(plan)
    elif is_cartoon_plan(plan) or _style0:
        # Permanent : un dessin animé sans plan QC ne peut pas passer,
        # même en omettant vertical/niveau/cartoon.
        errs += qc_plan(plan) or [
            "cartoon/style non déclaré: plan QC obligatoire"]
    return errs

# --- Brique 2 : captions SRT/ASS + SFX ---
def _ts(t, sep=","):
    h, rem = divmod(t, 3600); m, s = divmod(rem, 60)
    return f"{int(h):02d}:{int(m):02d}:{s:06.3f}".replace(".", sep)

def captions_srt(sb, lang="fr"):
    lines = []
    for i, s in enumerate(sb["scenes"], 1):
        lines += [str(i), f"{_ts(s['start'])} --> {_ts(s['start']+s['dur'])}",
                  s[f"caption_{lang}"], ""]
    return "\n".join(lines)

def captions_ass(sb, lang="fr", w=1080, h=1920):
    th = THEMES[sb["theme"]]
    font = "Noto Sans Arabic" if lang == "ar" else th["font"]
    head = ("[Script Info]\nScriptType: v4.00+\n"
            f"PlayResX: {w}\nPlayResY: {h}\n\n[V4+ Styles]\n"
            "Format: Name,Fontname,Fontsize,PrimaryColour,BackColour,Bold,Alignment,MarginL,MarginR,MarginV,BorderStyle,Outline,Shadow\n"
            f"Style: SX,{font},56,{th['primary']},{th['back']},1,2,60,140,320,3,2,0\n\n[Events]\n"
            "Format: Layer,Start,End,Style,Text\n")
    ev = []
    for s in sb["scenes"]:
        txt = s[f"caption_{lang}"].replace("\n", "\\N")
        ev.append(f"Dialogue: 0,{_ts(s['start'],'.')[:-1]},{_ts(s['start']+s['dur'],'.')[:-1]},SX,{txt}")
    return head + "\n".join(ev) + "\n"

def sfx_path(name):
    p = SFX_DIR / f"{name}.wav"
    assert p.exists(), name
    return p

# --- Rendu démo sur clip du cache (hit = 0 régénération) ---
def render_demo(src_video, sb, out, lang="fr"):
    """Rendu rapide shadowx_render : segments par scène en parallèle +
    cache segments/audio, captions PNG pré-rendues, loudnorm -14 LUFS.
    Voir RENDU-RAPIDE.md pour les mesures avant/après."""
    from shadowx_render import render_captioned, VERSION
    errs = qc_storyboard(sb)
    assert not errs, errs
    assert sb["approved"], "approbation humaine requise avant rendu"
    key = cache_key("content-demo", file_hash(src_video),
                    {"sb": sb, "lang": lang, "render": VERSION})
    hit = cache_get(key, ".mp4")
    if hit:
        Path(out).write_bytes(hit.read_bytes())
        return {"cache": "hit", "key": key[:12], "out": str(out)}
    scenes = [{"start": s["start"], "dur": s["dur"],
               "text": s[f"caption_{lang}"]} for s in sb["scenes"]]
    sfx = [(sfx_path(s["sfx"]), s["start"], s["sfx_gain_db"])
           for s in sb["scenes"] if s.get("sfx")]
    stats = render_captioned(src_video, scenes, out, lang=lang,
                             theme=THEMES[sb["theme"]], sfx=sfx)
    cache_put(key, ".mp4", out)
    return {"cache": "miss->stored", "key": key[:12], "out": str(out), **stats}

if __name__ == "__main__":
    print("thèmes:", write_themes())
    print("sfx:", len(list(SFX_DIR.glob("*.wav"))))
