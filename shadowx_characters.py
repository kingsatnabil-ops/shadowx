#!/usr/bin/env python3
"""ShadowX — personnages cache modifiables sans faute (plan Claude).

Défauts corrigés (25 déc. 2026) :
1. Recomposition = mêmes visages/voix, captions seules changeaient.
2. Caption pouvait nommer un personnage absent de l'image (Hajja sur
   le couple tkchab) : identité déclarée != identité cache = NO-GO.
3. Aucun registre : voix/caractère/physique non modifiables ni prouvés.

Principe honnête : le cache GO est la seule matière. Un personnage =
profil paramétrique durable (voix, caractère, physique) appliqué par
calcul local sur un clip GO : pitch/tempo voix, dialogue/captions
selon caractère, cadrage/couleur/tenue (hue) selon physique. Aucun
nouveau visage n'est inventé ; un visage nouveau doit entrer une fois
en GO dans le cache, ensuite variantes à coût génération 0.
QC bloquant : 0 critique / 0 majeur, distinctness mesurée entre
variantes, bornes sûres, aucun nom protégé, provenance hash.
"""
import hashlib
import json
import math
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
REGISTRY = ROOT / "data" / "characters.json"
OUT = ROOT / "exports" / "personnages-claude"

# Bornes sûres : au-delà = déformation/morphing, rejeté (Claude QC).
BOUNDS = {
    "voice_pitch_semitones": (-4.0, 4.0),
    "voice_rate": (0.85, 1.18),
    "physique_zoom": (1.0, 1.22),
    "physique_hue_deg": (-35.0, 35.0),
    "physique_saturation": (0.75, 1.30),
    "physique_contrast": (0.90, 1.15),
}
PROTECTED = ("naruto", "sasuke", "goku", "luffy", "mickey", "batman",
             "superman", "spiderman", "pokemon", "pikachu", "disney",
             "marvel", "one piece", "dragon ball")
TRAITS = {"drole", "calme", "nerveux", "sage", "fier", "timide",
          "bavard", "sec", "chaleureux", "malin"}
# Voix Edge ar-MA par genre (jamais ar-EG pour darija).
VOICES = {"femme": "ar-MA-MounaNeural", "homme": "ar-MA-JamalNeural",
          "neutre": "ar-MA-JamalNeural"}

# Personnages originaux ancrés sur les clips GO du cache.
BASE = [
    {"id": "salma-tkchab", "name": "Salma", "cache_style": "sketch-darija",
     "genre": "femme", "voice_pitch_semitones": 0.0, "voice_rate": 1.0,
     "traits": ["drole", "fier"], "physique_zoom": 1.0,
     "physique_hue_deg": 0.0, "physique_saturation": 1.0,
     "physique_contrast": 1.0, "tenue": "takchita bordeaux broderies dorees"},
    {"id": "youssef-djellaba", "name": "Youssef", "cache_style": "sketch-darija",
     "genre": "homme", "voice_pitch_semitones": -1.5, "voice_rate": 0.96,
     "traits": ["calme", "sec"], "physique_zoom": 1.06,
     "physique_hue_deg": 8.0, "physique_saturation": 0.95,
     "physique_contrast": 1.03, "tenue": "djellaba beige"},
    {"id": "hajja-fatima", "name": "Hajja Fatima", "cache_style": "sketch-darija",
     "genre": "femme", "voice_pitch_semitones": -2.5, "voice_rate": 0.88,
     "traits": ["sage", "chaleureux"], "physique_zoom": 1.12,
     "physique_hue_deg": -18.0, "physique_saturation": 1.12,
     "physique_contrast": 1.05, "tenue": "foulard colore, caftan vert",
     "requires_cache_face": True},
    {"id": "yassine-souk", "name": "Yassine", "cache_style": "sketch-darija",
     "genre": "homme", "voice_pitch_semitones": 3.0, "voice_rate": 1.12,
     "traits": ["bavard", "malin"], "physique_zoom": 1.18,
     "physique_hue_deg": 24.0, "physique_saturation": 1.22,
     "physique_contrast": 1.08, "tenue": "casquette rouge, sweat jaune",
     "requires_cache_face": True},
    # Correction Nabil (26 déc. 2026) : « C'est ca kardouch » =
    # قردوش, SINGE en hoodie marron, assis avec la famille égyptienne
    # (clip GO sketch-qardouch-singe). L'ancien vendeur de jus est un
    # personnage DISTINCT renommé ci-dessous, jamais confondu.
    {"id": "kardouch", "name": "قردوش", "cache_style": "sketch-qardouch-singe",
     "genre": "neutre", "voice_pitch_semitones": 0.0, "voice_rate": 1.0,
     "traits": ["drole", "malin"], "physique_zoom": 1.0,
     "physique_hue_deg": 0.0, "physique_saturation": 1.0,
     "physique_contrast": 1.0,
     "tenue": "singe, hoodie marron"},
    # قردوشة (26 déc. 2026) : partenaire de قردوش, style qardouch.
    # Visage pas encore GO propre : requires_cache_face, jamais
    # nommée en caption sur l'image d'un autre personnage.
    {"id": "qardoucha", "name": "قردوشة", "cache_style": "sketch-qardouch-singe",
     "genre": "femme", "voice_pitch_semitones": 3.0, "voice_rate": 1.05,
     "traits": ["sage", "sec"], "physique_zoom": 1.12,
     "physique_hue_deg": -25.0, "physique_saturation": 1.15,
     "physique_contrast": 1.05, "requires_cache_face": True,
     "tenue": "singe, hijab et abaya noirs brodes dore"},
    {"id": "kardouch-vendeur-jus", "name": "كاردوش بائع العصير",
     "cache_style": "sketch-darija",
     "genre": "homme", "voice_pitch_semitones": -3.0, "voice_rate": 0.92,
     "traits": ["drole", "malin"], "physique_zoom": 1.15,
     "physique_hue_deg": -30.0, "physique_saturation": 1.25,
     "physique_contrast": 1.10,
     "tenue": "chemise rayee rouge/blanc, tablier vert, casquette beige"},
    {"id": "ren-dojo", "name": "Ren", "cache_style": "ninja",
     "genre": "homme", "voice_pitch_semitones": -1.0, "voice_rate": 0.98,
     "traits": ["calme", "fier"], "physique_zoom": 1.05,
     "physique_hue_deg": -10.0, "physique_saturation": 0.9,
     "physique_contrast": 1.1, "tenue": "tenue shinobi noire originale"},
    {"id": "kai-cimes", "name": "Kai", "cache_style": "animation-ninja",
     "genre": "homme", "voice_pitch_semitones": 1.5, "voice_rate": 1.05,
     "traits": ["fier", "bavard"], "physique_zoom": 1.08,
     "physique_hue_deg": 15.0, "physique_saturation": 1.15,
     "physique_contrast": 1.05, "tenue": "bleu nuit, echarpe violette"},
]

DIALOGUES = {
    "drole": "Wallah hadi ma kanetch f lhisab !",
    "calme": "Bchwiya, koulchi ghadi ykoun mzyan.",
    "nerveux": "Yallah yallah, ma bqa waqt !",
    "sage": "Sber, lwaqt kayjib koulchi.",
    "fier": "Ana ma kankhafch, ana wajed.",
    "timide": "Euh... ila bghiti, bchwiya.",
    "bavard": "Sma3 sma3, ghadi n3awed lik koulchi !",
    "sec": "Safi. Salina.",
    "chaleureux": "Aji a weldi, atay wajed.",
    "malin": "3andi plan, ghir tba3ni.",
}


def _defect(sev, code, msg):
    return {"severity": sev, "code": code, "message": msg}


def validate(profile, go_styles=None):
    """QC profil : bornes, traits, voix, identité, nom protégé."""
    d = []
    name = str(profile.get("name", "")).strip()
    if not name:
        d.append(_defect("critical", "character_name_missing", "nom absent"))
    low = name.lower()
    if any(p in low for p in PROTECTED):
        d.append(_defect("critical", "protected_character",
                         f"nom protégé refusé: {name}"))
    if profile.get("genre") not in VOICES:
        d.append(_defect("major", "character_genre", "genre inconnu"))
    traits = profile.get("traits") or []
    if not traits or any(t not in TRAITS for t in traits):
        d.append(_defect("major", "character_traits",
                         f"traits invalides: {traits}"))
    for key, (lo, hi) in BOUNDS.items():
        v = profile.get(key)
        if not isinstance(v, (int, float)) or not (lo <= v <= hi):
            d.append(_defect("critical", "character_bound",
                             f"{key}={v} hors [{lo},{hi}] (déformation)"))
    if go_styles is not None and profile.get("cache_style") not in go_styles:
        d.append(_defect("critical", "character_cache_absent",
                         "style absent du cache GO (quarantaine interdite)"))
    return d


def variant(base, **changes):
    """Variante modifiée voix/caractère/physique, validée ou refusée."""
    p = {**base, **changes}
    p["id"] = re.sub(r"[^a-z0-9-]", "-", str(p.get("id", "perso")).lower())
    defects = validate(p)
    if defects:
        raise ValueError(json.dumps(defects, ensure_ascii=False))
    p["voice"] = VOICES[p["genre"]]
    p["dialogue"] = DIALOGUES[p["traits"][0]]
    p["fingerprint"] = hashlib.sha256(json.dumps(
        {k: p[k] for k in sorted(p) if k != "fingerprint"},
        sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:16]
    return p


def distinctness(a, b):
    """Distance mesurée voix+physique+caractère. <1.0 = trop semblables."""
    dv = abs(a["voice_pitch_semitones"] - b["voice_pitch_semitones"]) / 2
    dr = abs(a["voice_rate"] - b["voice_rate"]) * 5
    dp = (abs(a["physique_hue_deg"] - b["physique_hue_deg"]) / 20
          + abs(a["physique_zoom"] - b["physique_zoom"]) * 4
          + abs(a["physique_saturation"] - b["physique_saturation"]) * 2)
    dt = 0.0 if set(a["traits"]) & set(b["traits"]) else 0.6
    return round(dv + dr + dp + dt, 3)


def qc_cast(profiles, go_styles=None):
    """Cast GO seulement si profils valides + variantes distinctes."""
    defects = []
    seen = {}
    for p in profiles:
        defects += validate(p, go_styles)
        if p["id"] in seen:
            defects.append(_defect("critical", "character_duplicate",
                                   f"id dupliqué {p['id']}"))
        seen[p["id"]] = p
    ps = list(seen.values())
    for i in range(len(ps)):
        for j in range(i + 1, len(ps)):
            if ps[i]["cache_style"] == ps[j]["cache_style"]:
                dist = distinctness(ps[i], ps[j])
                if dist < 1.0:
                    defects.append(_defect(
                        "major", "character_not_distinct",
                        f"{ps[i]['id']}~{ps[j]['id']} distance {dist} < 1.0"))
    crit = sum(1 for x in defects if x["severity"] == "critical")
    maj = sum(1 for x in defects if x["severity"] == "major")
    return {"verdict": "GO" if crit == 0 and maj == 0 else "NO-GO",
            "critical": crit, "major": maj, "defects": defects}


def registry(go_styles=None):
    cast = [variant(p) for p in BASE]
    qc = qc_cast(cast, go_styles)
    data = {"characters": cast, "qc": qc,
            "principe": "cache GO seul, variantes parametriques, "
                        "aucun nouveau visage invente"}
    REGISTRY.parent.mkdir(parents=True, exist_ok=True)
    REGISTRY.write_text(json.dumps(data, ensure_ascii=False, indent=2),
                        encoding="utf-8")
    return data


def ffmpeg_filters(p):
    """Filtres calcul local : physique (zoom/hue/eq) + voix (pitch/rate)."""
    z = p["physique_zoom"]
    w, h = int(1080 * z) // 2 * 2, int(1920 * z) // 2 * 2
    video = (f"scale={w}:{h},crop=1080:1920,"
             f"hue=h={p['physique_hue_deg']}:s={p['physique_saturation']},"
             f"eq=contrast={p['physique_contrast']}")
    factor = 2 ** (p["voice_pitch_semitones"] / 12)
    # pitch sans changer durée, puis rate caractère (atempo borné ffmpeg)
    audio = (f"asetrate=48000*{factor:.5f},aresample=48000,"
             f"atempo={1/factor:.5f},atempo={p['voice_rate']:.3f}")
    return video, audio


def build_variant_video(profile, clip, start=0.0, end=3.5):
    """Preuve rendue depuis cache GO, QC mesuré Claude, GO seulement."""
    sys.path.insert(0, str(ROOT))
    from shadowx_cache_recompose import caption_png, qc
    p = variant(profile)
    OUT.mkdir(parents=True, exist_ok=True)
    cap = OUT / f"{p['id']}-cap.png"
    caption_png(f"{p['name']} : {p['dialogue']}", cap)
    vf, af = ffmpeg_filters(p)
    raw = OUT / f"{p['id']}-raw.mp4"
    dur = end - start
    subprocess.run(
        ["ffmpeg", "-y", "-v", "error", "-i", str(clip), "-i", str(cap),
         "-filter_complex",
         f"[0:v]trim={start}:{end},setpts=PTS-STARTPTS,"
         f"scale=1080:1920:force_original_aspect_ratio=increase,"
         f"crop=1080:1920,{vf},fps=24,format=yuv420p[base];"
         f"[base][1:v]overlay=0:H-320:enable='between(t,0.15,{dur-0.15:.2f})'[v];"
         f"[0:a]atrim={start}:{end},asetpts=PTS-STARTPTS,"
         f"aresample=48000,{af},apad,atrim=0:{dur:.2f}[a]",
         "-map", "[v]", "-map", "[a]", "-c:v", "libx264",
         "-preset", "veryfast", "-crf", "18", "-c:a", "aac",
         "-b:a", "192k", "-ar", "48000", "-ac", "2", str(raw)],
        check=True)
    final = OUT / f"{p['id']}-9x16.mp4"
    probe = subprocess.run(
        ["ffmpeg", "-i", str(raw), "-af",
         "loudnorm=I=-14:TP=-2:LRA=11:print_format=json", "-f", "null", "-"],
        capture_output=True, text=True)
    stats, _ = json.JSONDecoder().raw_decode(
        probe.stderr[probe.stderr.rindex("{"):])
    loud = ("loudnorm=I=-14:TP=-2:LRA=11:linear=false"
            f":measured_I={stats['input_i']}:measured_TP={stats['input_tp']}"
            f":measured_LRA={stats['input_lra']}"
            f":measured_thresh={stats['input_thresh']}"
            f":offset={stats['target_offset']}")
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(raw),
                    "-c:v", "copy", "-af", loud, "-c:a", "aac",
                    "-b:a", "192k", "-ar", "48000", "-ac", "2", str(final)],
                   check=True)
    raw.unlink()
    measured, defects, verd = qc(final)
    return {"character": p, "file": str(final), "verdict": verd,
            "defects": defects, "measured": measured,
            "generation": "aucune - calculs cache uniquement",
            "cout_generation": 0}


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    sys.path.insert(0, str(ROOT))
    from shadowx_cache_recompose import go_clips
    clips = go_clips()
    data = registry(set(clips))
    if argv and argv[0] == "build":
        results = []
        for p in [c for c in data["characters"] if not c.get("requires_cache_face")][:4]:
            start = 3.0 if p["cache_style"] == "ninja" else 0.0
            r = build_variant_video(p, clips[p["cache_style"]], start, start + 3.5)
            results.append(r)
            print(p["id"], r["verdict"],
                  r["measured"].get("loudness_lufs"))
        (OUT / "rapport.json").write_text(json.dumps(
            results, ensure_ascii=False, indent=2, default=str),
            encoding="utf-8")
        ok = all((r["verdict"].get("verdict") if isinstance(r["verdict"], dict) else r["verdict"]) == "GO" for r in results)
        print(json.dumps({"ok": ok, "variants": len(results),
                          "cast_qc": data["qc"]}, ensure_ascii=False))
        return 0 if ok and data["qc"]["verdict"] == "GO" else 1
    print(json.dumps({"characters": [c["id"] for c in data["characters"]],
                      "qc": data["qc"]}, ensure_ascii=False, indent=2))
    return 0 if data["qc"]["verdict"] == "GO" else 1


if __name__ == "__main__":
    raise SystemExit(main())
