#!/usr/bin/env python3
"""QC vidéo mesuré ShadowX — plan Claude traduit en seuils vidéo.

Origine (25 déc. 2026) : Nabil a demandé à Claude de « régler et
gérer le projet » ShadowX, l'assistant supervisant. Claude a d'abord
compris un jeu d'action ; son plan (définitions mesurables, grille
d'audit priorisée, seuils QC chiffrés, checklist go/no-go « 0 défaut
critique et 0 majeur connus ») est ici traduit fidèlement dans le
domaine vidéo ShadowX, sans les seuils jeu (FPS/latence d'entrée).

Règle permanente : « sans faute / 100 % professionnel » =
GO seulement si 0 défaut critique ET 0 défaut majeur, sur mesures
réelles du fichier (ffprobe/ffmpeg), jamais sur déclarations.
Une mesure absente = défaut majeur (« non prouvé »), pas un passe.
"""
import json
import re
import subprocess
import sys
from pathlib import Path

# Seuils uniques — toute modification ici s'applique partout
# (qc_plan, auto-learn, CLI). Ne pas dupliquer ces chiffres ailleurs.
THRESHOLDS = {
    # Synchronisation (1 frame à 24 fps ≈ 0,042 s)
    "av_gap_max_s": 0.04,            # écart durée audio/vidéo
    "impact_offset_max_s": 0.04,     # pic visuel vs impact audio
    "caption_offset_max_s": 0.04,    # caption vs grille beat
    "cut_grid_offset_max_s": 0.04,   # coupe vs grille BPM
    # Temps morts
    "static_tail_max_s": 1.2,        # queue statique en fin
    "dead_max_s": 1.2,               # plus long gel d'image
    "silence_max_s": 1.2,            # plus long silence
    "black_opening_max_s": 0.0,      # 1re frame pleine (vignette)
    "black_max_s": 0.5,              # tout plan noir
    # Audio mesuré
    "loudness_target_lufs": -14.0,
    "loudness_tol_lufs": 0.5,
    "true_peak_max_dbtp": -1.5,
    "audio_sample_rate": 48000,
    # Image pro 9:16
    "min_width": 1080,
    "min_height": 1920,
    # Réalisme humain : zéro tolérance
    "face_morph_defects_max": 0,
    "hand_defects_max": 0,
    "extra_limb_defects_max": 0,
    "face_closeup_static_max_s": 1.2,
}

# Champs de mesure obligatoires pour un verdict GO.
REQUIRED_MEASURED = (
    "width", "height", "fps", "duration_s", "av_gap_s",
    "loudness_lufs", "true_peak_dbtp", "silence_max_s",
    "dead_max_s", "static_tail_s", "black_opening_s",
)

REALISM_PROOF_FIELDS = (
    "human_photoreal", "frames_checked", "face_checked",
    "hands_checked", "static_tail_excluded", "burned_text_handled",
    "native_fps",
)


def _num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def _defect(severity, code, message):
    return {"severity": severity, "code": code, "message": message}


def qc_measured_video(measured):
    """measured: dict de mesures réelles -> liste de défauts.

    Sévérités (plan Claude) : critical = casse synchro/réalisme/
    lisibilité ; major = hors seuil pro ou mesure absente ;
    minor = écart toléré mais consigné. GO = 0 critical, 0 major.
    """
    m = measured if isinstance(measured, dict) else {}
    t = THRESHOLDS
    defects = []
    for field in REQUIRED_MEASURED:
        if _num(m.get(field)) is None:
            defects.append(_defect(
                "major", f"mesure_absente_{field}",
                f"{field} non mesuré (déclaration insuffisante, "
                f"mesure réelle requise)"))
    def over(field, limit, severity, code, label):
        v = _num(m.get(field))
        if v is not None and v > limit:
            defects.append(_defect(severity, code,
                                   f"{label} {v:.3f} > {limit}"))
    over("av_gap_s", t["av_gap_max_s"], "critical", "av_desync",
         "écart audio/vidéo (s)")
    over("impact_offset_max_s", t["impact_offset_max_s"], "critical",
         "impact_desync", "offset impact visuel/audio max (s)")
    over("caption_offset_max_s", t["caption_offset_max_s"], "major",
         "caption_off_grid", "offset caption/grille max (s)")
    over("cut_grid_offset_max_s", t["cut_grid_offset_max_s"], "major",
         "cut_off_grid", "offset coupe/grille BPM max (s)")
    over("static_tail_s", t["static_tail_max_s"], "critical",
         "static_tail", "queue statique (s)")
    over("dead_max_s", t["dead_max_s"], "major", "dead_time",
         "temps mort max (s)")
    over("silence_max_s", t["silence_max_s"], "major", "silence",
         "silence max (s)")
    over("black_opening_s", t["black_opening_max_s"], "critical",
         "black_opening", "noir d'ouverture (s)")
    over("black_max_s", t["black_max_s"], "major", "black_frame",
         "plan noir max (s)")
    lufs = _num(m.get("loudness_lufs"))
    if lufs is not None and abs(lufs - t["loudness_target_lufs"]) \
            > t["loudness_tol_lufs"]:
        defects.append(_defect(
            "major", "loudness",
            f"loudness {lufs:.2f} LUFS hors "
            f"{t['loudness_target_lufs']}±{t['loudness_tol_lufs']}"))
    over("true_peak_dbtp", t["true_peak_max_dbtp"], "major",
         "true_peak", "true peak (dBTP)")
    sr = _num(m.get("audio_sample_rate"))
    if sr is not None and sr != t["audio_sample_rate"]:
        defects.append(_defect(
            "major", "sample_rate",
            f"audio {sr:.0f} Hz != {t['audio_sample_rate']} Hz"))
    w, h = _num(m.get("width")), _num(m.get("height"))
    if w is not None and w < t["min_width"]:
        defects.append(_defect("major", "resolution",
                               f"largeur {w:.0f} < {t['min_width']}"))
    if h is not None and h < t["min_height"]:
        defects.append(_defect("major", "resolution",
                               f"hauteur {h:.0f} < {t['min_height']}"))
    return defects


def qc_realism_block(real):
    """Bloc réalisme humain (général, pas seulement style action)."""
    real = real if isinstance(real, dict) else {}
    t = THRESHOLDS
    defects = []
    for field in REALISM_PROOF_FIELDS:
        if real.get(field) is not True:
            defects.append(_defect(
                "critical", f"realism_{field}",
                f"réalisme pro: {field} non prouvé "
                f"(contrôle frame par frame requis)"))
    for field, key in (("face_morph_defects", "face_morph_defects_max"),
                       ("hand_defects", "hand_defects_max"),
                       ("extra_limb_defects", "extra_limb_defects_max")):
        v = _num(real.get(field))
        if v is None or v > t[key]:
            defects.append(_defect(
                "critical", f"realism_{field}",
                f"réalisme pro: {field}={real.get(field)!r} "
                f"(0 défaut toléré)"))
    fcs = _num(real.get("face_closeup_static_s"))
    if fcs is None or fcs > t["face_closeup_static_max_s"]:
        defects.append(_defect(
            "critical", "realism_face_closeup_static",
            f"réalisme pro: gros plan visage statique "
            f"{real.get('face_closeup_static_s')!r} > "
            f"{t['face_closeup_static_max_s']}s"))
    return defects


def verdict(defects):
    """Checklist go/no-go Claude : GO = 0 critique et 0 majeur."""
    counts = {s: sum(d["severity"] == s for d in defects)
              for s in ("critical", "major", "minor")}
    return {"verdict": "GO" if counts["critical"] == 0
            and counts["major"] == 0 else "NO-GO",
            "counts": counts, "defects": defects}


def _run(cmd):
    return subprocess.run(cmd, capture_output=True, text=True)


def measure_video(path):
    """Mesures réelles du fichier via ffprobe/ffmpeg (lecture seule)."""
    path = str(path)
    probe = _run(["ffprobe", "-v", "error", "-show_streams",
                  "-show_format", "-of", "json", path])
    if probe.returncode != 0:
        raise RuntimeError(f"ffprobe échec sur {path}: "
                           f"{probe.stderr.strip()[:300]}")
    info = json.loads(probe.stdout)
    streams = info.get("streams", [])
    video = next((s for s in streams if s.get("codec_type") == "video"),
                 {})
    audio = next((s for s in streams if s.get("codec_type") == "audio"),
                 {})
    def _dur(s):
        return _num(s.get("duration")) or _num(
            (info.get("format") or {}).get("duration"))
    v_dur, a_dur = _dur(video), _dur(audio)
    fps = None
    rate = video.get("avg_frame_rate") or video.get("r_frame_rate")
    if rate and "/" in str(rate):
        num, den = str(rate).split("/", 1)
        if _num(den):
            fps = _num(num) / _num(den)
    m = {
        "width": video.get("width"), "height": video.get("height"),
        "fps": round(fps, 3) if fps else None,
        "video_codec": video.get("codec_name"),
        "audio_codec": audio.get("codec_name"),
        "audio_sample_rate": _num(audio.get("sample_rate")),
        "duration_s": v_dur,
        "av_gap_s": (abs(v_dur - a_dur)
                     if v_dur is not None and a_dur is not None else None),
    }
    # Silence + loudness (une passe audio).
    loud = _run(["ffmpeg", "-hide_banner", "-i", path, "-vn",
                 "-af", "silencedetect=noise=-45dB:d=0.3,"
                        "loudnorm=print_format=json",
                 "-f", "null", "-"])
    silences = [float(x) for x in re.findall(
        r"silence_duration: ([\d.]+)", loud.stderr)]
    m["silence_max_s"] = max(silences) if silences else 0.0
    m["loudness_lufs"] = m["true_peak_dbtp"] = None
    match = re.search(r"\{\s*\"input_i\".*?\}", loud.stderr, re.S)
    if match:
        try:
            data = json.loads(match.group(0))
            m["loudness_lufs"] = _num(data.get("input_i"))
            m["true_peak_dbtp"] = _num(data.get("input_tp"))
        except json.JSONDecodeError:
            pass
    # Gel d'image + noir (une passe vidéo, downscale pour vitesse).
    vis = _run(["ffmpeg", "-hide_banner", "-i", path, "-an",
                # -45 dB : détecte la pose quasi statique Veo
                # (6,67-7,75 s sur le clip source du 25 déc.) sans
                # faux positif sur les pubs montées ; -60 dB la ratait.
                "-vf", "scale=270:480,freezedetect=n=-45dB:d=0.5,"
                       "blackdetect=d=0.1:pix_th=0.10",
                "-f", "null", "-"])
    freezes = [(float(a), float(b)) for a, b in re.findall(
        r"freeze_start: ([\d.]+).*?freeze_end: ([\d.]+)",
        vis.stderr, re.S)]
    m["dead_max_s"] = max((b - a for a, b in freezes), default=0.0)
    m["static_tail_s"] = 0.0
    if freezes and v_dur:
        last_start, last_end = freezes[-1]
        if last_end >= v_dur - 0.35:
            m["static_tail_s"] = round(v_dur - last_start, 3)
    blacks = [(float(a), float(b)) for a, b in re.findall(
        r"black_start:([\d.]+) black_end:([\d.]+)", vis.stderr)]
    m["black_max_s"] = max((b - a for a, b in blacks), default=0.0)
    m["black_opening_s"] = (blacks[0][1] - blacks[0][0]
                            if blacks and blacks[0][0] < 0.05 else 0.0)
    m["freeze_intervals"] = [[round(a, 3), round(b, 3)]
                             for a, b in freezes]
    return m


def audit_file(path, rapport=None):
    """Audit complet : mesures fichier + offsets du rapport de montage
    si fourni (coupes/captions/impacts déclarés par le build, revérifiés
    contre la grille BPM — le rapport seul ne suffit pas, le fichier
    est toujours mesuré)."""
    measured = measure_video(path)
    if rapport:
        data = json.loads(Path(rapport).read_text(encoding="utf-8"))
        bpm = _num(data.get("bpm")) or 140.0
        beat = 60.0 / bpm
        def off_grid(times):
            vals = [_num(x) for x in times or []]
            vals = [v for v in vals if v is not None]
            return (max(abs(v / beat - round(v / beat)) * beat
                        for v in vals) if vals else None)
        measured["cut_grid_offset_max_s"] = off_grid(data.get("cuts_s"))
        caps = [c.get("at_s") for c in data.get("captions") or []
                if isinstance(c, dict)]
        measured["caption_offset_max_s"] = off_grid(caps)
        measured["impact_offset_max_s"] = _num(
            data.get("impact_offset_s"))
    defects = qc_measured_video(measured)
    return {"file": str(path), "measured": measured,
            **verdict(defects), "published": False}


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    rapport = None
    if "--rapport" in sys.argv:
        rapport = sys.argv[sys.argv.index("--rapport") + 1]
        args = [a for a in args if a != rapport]
    if not args:
        print("usage: shadowx_qc_video.py <video.mp4> "
              "[--rapport rapport.json]", file=sys.stderr)
        raise SystemExit(2)
    result = audit_file(args[0], rapport)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    raise SystemExit(0 if result["verdict"] == "GO" else 1)
