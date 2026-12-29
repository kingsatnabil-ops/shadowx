#!/usr/bin/env python3
"""ShadowX — analyse inverse d'une vidéo déjà générée ailleurs (26 déc. 2026).

Demande Nabil : « intégrer un outil qui décrypte le calcul utilisé dans une
vidéo déjà générée ailleurs, la reproduire ou modifier selon l'envie de
l'utilisateur ShadowX ».

Honnêteté d'abord — ce qui est IMPOSSIBLE et ne sera jamais promis :
- Le latent, le seed, les poids, le prompt original exact et le « calcul »
  interne d'un modèle (Gemini/Veo/Wan…) ne sont PAS récupérables depuis les
  pixels. Aucun décryptage n'existe. Qui promet l'inverse ment.
- Sans modèle vision/pose local, l'identité sémantique (qui, tenue, décor
  nommé, poses articulaires) n'est pas devinée : statut `unknown`, ou
  `verified` seulement si l'utilisateur/cache fournit la fiche.

Ce que ShadowX fait réellement, en local CPU, 0 €, rien publié :
1. Mesure : frames, scènes/coupes, mouvement, caméra (translation par
   corrélation de phase), palette, lumière (luma, chaud/froid), netteté,
   rythme (coupes/min, tempo audio estimé), audio (loudness, silences,
   segments de parole), sous-titres embarqués, dialogue connu fourni.
2. Reconstruit : fiche de reproduction + prompt reconstruit (marqué
   reconstruction, jamais « prompt original »), beats datés par segment.
3. Modifie : variantes personnage / décor / dialogue / style → nouveau
   prompt verrouillé + job Kaggle Wan (S2V/TI2V) et brief Gemini, dialogue
   verrouillé avant génération, sous-titres = dialogue exact.
4. Contrôle : QC anti-copie pHash (Hamming min > 10 vs source), identité,
   logique scène, dialogue = 100 % ; mesure absente = NO-GO.
Droits : vidéo tierce = références seulement, jamais republication de
pixels copiés ; inconnu = quarantaine (shadowx_rights).
"""
import argparse, hashlib, json, math, re, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from shadowx_kaggle_pipeline import phash64, hamming  # pHash DCT réel
from shadowx_analyze import probe, scene_cuts, loudness, embedded_texts, sha256_file

SCHEMA = "shadowx-reverse-v1"
OUT = ROOT / "exports" / "analyse-inverse"
STATUSES = ("verified", "approved", "inferred", "unknown", "rejected")
IMPOSSIBLE = [
    "latent/seed/poids du modèle d'origine : non récupérables depuis les pixels",
    "prompt original exact : seulement une reconstruction plausible",
    "identité/tenue/décor nommés sans fiche fournie : unknown, jamais devinés",
    "poses articulaires sans modèle pose local : mouvement mesuré seulement",
]
QC_THRESHOLDS = {"phash_hamming_min_exclusive": 10, "identity_min": 0.55,
                 "identity_std_max": 0.05, "scene_logic_min": 90,
                 "dialogue_exact_pct": 100, "lse_c_min": 6.0,
                 "lse_d_max": 8.0}
VARIANT_AXES = ("personnage", "decor", "dialogue", "style", "mouvement")


def _run(cmd):
    return subprocess.run(cmd, capture_output=True, text=True)


def _frames(video, out_dir, fps=1):
    out_dir.mkdir(parents=True, exist_ok=True)
    _run(["ffmpeg", "-v", "error", "-i", str(video), "-vf", f"fps={fps}",
          "-q:v", "3", "-y", str(out_dir / "f%03d.jpg")])
    return sorted(out_dir.glob("f*.jpg"))


def _frame_metrics(path):
    """Palette, lumière, netteté mesurées sur une frame (Pillow+numpy)."""
    import numpy as np
    from PIL import Image
    im = Image.open(path).convert("RGB")
    small = im.resize((64, 64))
    a = np.asarray(small, dtype=float)
    gray = a.mean(axis=2)
    lap = np.abs(np.gradient(gray, axis=0)).mean() + \
        np.abs(np.gradient(gray, axis=1)).mean()
    r, g, b = (float(a[:, :, i].mean()) for i in range(3))
    mx, mn = a.max(axis=2), a.min(axis=2)
    sat = float(np.where(mx > 0, (mx - mn) / np.maximum(mx, 1), 0).mean())
    # palette: 4 couleurs dominantes par quantification
    q = (np.asarray(im.resize((32, 32))) // 64).reshape(-1, 3)
    keys, counts = np.unique(q, axis=0, return_counts=True)
    top = keys[np.argsort(-counts)[:4]]
    palette = ["#%02x%02x%02x" % tuple(int(c) * 64 + 32 for c in k)
               for k in top]
    return {"palette": palette, "luma": round(float(gray.mean()) / 255, 3),
            "saturation": round(sat, 3), "sharpness": round(float(lap), 2),
            "warmth_r_over_b": round(r / max(b, 1.0), 3),
            "light": ("chaude" if r / max(b, 1.0) > 1.15 else
                      "froide" if r / max(b, 1.0) < 0.87 else "neutre"),
            "phash": phash64(str(path))}


def _camera_motion(frames):
    """Translation caméra par corrélation de phase FFT entre frames 1 ips.
    Mesure réelle, interprétation prudente (inferred)."""
    import numpy as np
    from PIL import Image
    grays = []
    for f in frames:
        im = Image.open(f).convert("L").resize((128, 128))
        grays.append(np.asarray(im, dtype=float))
    moves = []
    for a, b in zip(grays, grays[1:]):
        fa, fb = np.fft.fft2(a - a.mean()), np.fft.fft2(b - b.mean())
        cross = fa * np.conj(fb)
        cross /= np.maximum(np.abs(cross), 1e-9)
        corr = np.fft.ifft2(cross).real
        y, x = np.unravel_index(np.argmax(corr), corr.shape)
        dx = x - 128 if x > 64 else x
        dy = y - 128 if y > 64 else y
        diff = float(np.abs(a - b).mean() / 255)
        moves.append({"dx_px": int(dx), "dy_px": int(dy),
                      "frame_diff": round(diff, 4),
                      "peak": round(float(corr.max()), 3)})
    if not moves:
        return {"status": "unknown", "moves": []}
    mean_diff = sum(m["frame_diff"] for m in moves) / len(moves)
    mean_dx = sum(m["dx_px"] for m in moves) / len(moves)
    mean_dy = sum(m["dy_px"] for m in moves) / len(moves)
    if mean_diff < 0.01:
        kind = "fixe (quasi statique)"
    elif abs(mean_dx) >= 2 and abs(mean_dx) > abs(mean_dy):
        kind = "panoramique horizontal"
    elif abs(mean_dy) >= 2:
        kind = "panoramique vertical / tilt"
    elif mean_diff > 0.08:
        kind = "mouvement fort (sujets ou caméra, non séparable sans modèle)"
    else:
        kind = "fixe probable, sujets en mouvement"
    return {"status": "inferred", "kind": kind, "moves": moves,
            "mean_frame_diff": round(mean_diff, 4),
            "mean_dx_px": round(mean_dx, 2), "mean_dy_px": round(mean_dy, 2)}


def _audio_segments(video):
    """Silences/parole mesurés (silencedetect), tempo estimé (autocorrélation
    de l'enveloppe d'énergie). Transcription : aucun modèle local installé
    -> unknown, jamais inventée."""
    r = _run(["ffmpeg", "-hide_banner", "-i", str(video), "-vn", "-af",
              "silencedetect=noise=-35dB:d=0.4", "-f", "null", "-"])
    silences, start = [], None
    for line in r.stderr.splitlines():
        m = re.search(r"silence_start: ([\d.]+)", line)
        if m:
            start = float(m.group(1))
        m = re.search(r"silence_end: ([\d.]+) \| silence_duration: ([\d.]+)",
                      line)
        if m and start is not None:
            silences.append({"start_s": round(start, 3),
                             "end_s": round(float(m.group(1)), 3),
                             "duration_s": round(float(m.group(2)), 3)})
            start = None
    tempo = None
    p = subprocess.run(["ffmpeg", "-v", "error", "-i", str(video), "-vn",
                        "-ac", "1", "-ar", "8000", "-f", "s16le", "-"],
                       capture_output=True)
    if len(p.stdout) > 16000:
        import numpy as np
        x = np.frombuffer(p.stdout, dtype=np.int16).astype(float) / 32768
        hop = 400  # 50 ms
        env = np.array([np.sqrt((x[i:i + hop] ** 2).mean())
                        for i in range(0, len(x) - hop, hop)])
        env = np.maximum(np.diff(env), 0)
        if env.std() > 0:
            env = (env - env.mean()) / env.std()
            ac = np.correlate(env, env, "full")[len(env) - 1:]
            lo, hi = int(60 / 180 / 0.05), int(60 / 60 / 0.05)  # 60-180 BPM
            if hi < len(ac):
                lag = lo + int(np.argmax(ac[lo:hi]))
                if ac[lag] > 0.15 * ac[0]:
                    tempo = round(60 / (lag * 0.05))
    return {"silences": silences, "tempo_bpm_estime": tempo,
            "transcription": {"status": "unknown",
                              "detail": "aucun modèle ASR local installé "
                                        "(faster-whisper absent) : dialogue "
                                        "à fournir ou transcription externe "
                                        "vérifiée, jamais inventée"}}


def analyze_reverse(video, out_dir=None, hints=None, dialogue=None,
                    rights_status="unknown"):
    """Analyse inverse complète. hints = fiche fournie (personnages, decor,
    style…) marquée verified-by-user ; dialogue = répliques connues
    [{de_s,a_s,texte}] vérifiées. Sans eux : unknown, pas d'invention."""
    video = Path(video)
    if not video.exists():
        raise FileNotFoundError(video)
    hints = hints or {}
    out = Path(out_dir) if out_dir else OUT / video.stem
    frames = _frames(video, out / "frames", fps=1)
    info = probe(video)
    dur = float(info["format"]["duration"])
    v = next(s for s in info["streams"] if s["codec_type"] == "video")
    has_audio = any(s["codec_type"] == "audio" for s in info["streams"])
    cuts = scene_cuts(video)
    bounds = [0.0] + cuts + [round(dur, 3)]
    metrics = [_frame_metrics(f) for f in frames]
    segments = []
    for i in range(len(bounds) - 1):
        a, b = bounds[i], bounds[i + 1]
        seg_frames = [m for j, m in enumerate(metrics)
                      if a <= j + 0.5 < b] or metrics[:1]
        segments.append({
            "index": i, "start_s": a, "end_s": b,
            "duration_s": round(b - a, 3),
            "palette": seg_frames[0]["palette"],
            "luma": round(sum(m["luma"] for m in seg_frames)
                          / len(seg_frames), 3),
            "light": seg_frames[0]["light"],
            "beat": ("hook" if i == 0 else
                     "chute" if i == len(bounds) - 2 else "développement")})
    emb, emb_note = embedded_texts(video, info)
    audio = _audio_segments(video) if has_audio else {}
    if dialogue:
        audio["transcription"] = {"status": "verified",
                                  "source": "dialogue fourni/vérifié",
                                  "lines": dialogue}
    words = sum(len(l["texte"].split()) for l in dialogue) if dialogue else 0
    speech_s = sum(l["a_s"] - l["de_s"] for l in dialogue) if dialogue else 0
    semantic = {}
    for field in ("personnages", "tenues", "decor", "style", "poses"):
        if hints.get(field):
            semantic[field] = {"status": "verified",
                               "source": "fiche fournie (utilisateur/cache)",
                               "value": hints[field]}
        else:
            semantic[field] = {"status": "unknown",
                               "detail": "non identifiable en local sans "
                                         "modèle vision/pose : fournir une "
                                         "fiche, jamais deviné"}
    analysis = {
        "schema": SCHEMA, "video": str(video), "sha256": sha256_file(video),
        "duration_s": round(dur, 3), "width": v["width"],
        "height": v["height"], "fps": v.get("r_frame_rate"),
        "format": ("9:16" if v["height"] > v["width"] else
                   "16:9" if v["width"] > v["height"] else "1:1"),
        "rights_status": rights_status,
        "rights_rule": "références seulement ; pixels copiés jamais "
                       "republiés ; inconnu = quarantaine",
        "impossible": IMPOSSIBLE,
        "frames": {"count": len(frames), "fps_extraction": 1,
                   "dir": str(out / "frames"),
                   "phashes": [m["phash"] for m in metrics]},
        "scenes": {"cuts_s": cuts, "segments": segments},
        "camera": _camera_motion(frames),
        "light_palette": {
            "luma_moyenne": round(sum(m["luma"] for m in metrics)
                                  / max(len(metrics), 1), 3),
            "saturation_moyenne": round(sum(m["saturation"] for m in metrics)
                                        / max(len(metrics), 1), 3),
            "lumiere_dominante": max(
                {m["light"] for m in metrics},
                key=lambda k: sum(1 for m in metrics if m["light"] == k))
            if metrics else "unknown",
            "palette": metrics[0]["palette"] if metrics else []},
        "audio": {**audio, "loudness": loudness(video) if has_audio else {}},
        "subtitles_embedded": emb, "subtitles_note": emb_note,
        "rhythm": {"segments": len(segments),
                   "cuts_per_min": round(len(cuts) / dur * 60, 1) if dur else 0,
                   "avg_segment_s": round(dur / max(len(segments), 1), 2),
                   "dialogue_words": words,
                   "speech_rate_words_min": round(words / speech_s * 60)
                   if speech_s else None},
        "semantic": semantic,
    }
    analysis["prompt_reconstruit"] = build_prompt(analysis)
    analysis["fiche_reproduction"] = reproduction_sheet(analysis)
    out.mkdir(parents=True, exist_ok=True)
    (out / "analyse-inverse.json").write_text(
        json.dumps(analysis, ensure_ascii=False, indent=1), encoding="utf-8")
    (out / "FICHE-REPRODUCTION.md").write_text(
        sheet_markdown(analysis), encoding="utf-8")
    analysis["out_dir"] = str(out)
    return analysis


def _sem(analysis, field, fallback):
    s = analysis["semantic"].get(field, {})
    return s["value"] if s.get("status") == "verified" else fallback


def build_prompt(analysis, changes=None):
    """Prompt RECONSTRUIT (pas l'original) + variantes modifiables."""
    changes = changes or {}
    pers = changes.get("personnage") or _sem(
        analysis, "personnages", "[personnages à décrire — unknown]")
    decor = changes.get("decor") or _sem(
        analysis, "decor", "[décor à décrire — unknown]")
    style = changes.get("style") or _sem(
        analysis, "style", "photoréaliste, peau réelle, lumière naturelle")
    dialogue = changes.get("dialogue")
    if dialogue is None:
        tr = analysis["audio"].get("transcription", {})
        dialogue = tr.get("lines") if tr.get("status") == "verified" else None
    lines = ""
    if dialogue:
        lines = " Dialogue exact, synchro labiale, rien d'autre : " + " / ".join(
            f"«{l['texte']}»" for l in dialogue) + "."
    cam = changes.get("mouvement") or analysis["camera"].get("kind", "fixe")
    prompt = (
        f"Vidéo {style}, format {analysis['format']}, "
        f"{round(analysis['duration_s'])} secondes, "
        f"{analysis['rhythm']['segments']} plan(s), caméra {cam}. "
        f"Personnages : {pers}. Décor : {decor}. "
        f"Lumière {analysis['light_palette']['lumiere_dominante']}, "
        f"palette {', '.join(analysis['light_palette']['palette'])}. "
        f"Rythme : coupes toutes les "
        f"{analysis['rhythm']['avg_segment_s']} s en moyenne."
        f"{lines} Mains 5 doigts, aucun morphing, continuité visages/tenues, "
        f"aucun texte incrusté, aucun logo, aucun personnage protégé.")
    return {"status": "inferred", "kind": "reconstruction",
            "warning": "prompt reconstruit depuis mesures+fiche, "
                       "PAS le prompt original (irrécupérable)",
            "prompt": prompt, "changes": changes}


def reproduction_sheet(analysis):
    return {
        "format": analysis["format"], "duration_s": analysis["duration_s"],
        "segments": analysis["scenes"]["segments"],
        "camera": analysis["camera"].get("kind"),
        "lumiere": analysis["light_palette"],
        "rhythm": analysis["rhythm"],
        "dialogue": analysis["audio"].get("transcription", {}),
        "axes_modifiables": list(VARIANT_AXES),
        "generation": "Kaggle Wan S2V-14B (dialogue) / TI2V-5B (sans) "
                      "ou Gemini pro — jamais copie de pixels source",
        "qc": QC_THRESHOLDS}


def sheet_markdown(a):
    p = a["prompt_reconstruit"]
    return (f"# Fiche reproduction — {Path(a['video']).name}\n\n"
            f"- Durée {a['duration_s']} s, {a['format']}, "
            f"{a['rhythm']['segments']} segment(s), caméra "
            f"{a['camera'].get('kind')}\n"
            f"- Lumière {a['light_palette']['lumiere_dominante']}, "
            f"palette {', '.join(a['light_palette']['palette'])}\n"
            f"- Droits : {a['rights_status']} — références seulement\n\n"
            f"## Impossible (jamais promis)\n"
            + "\n".join(f"- {x}" for x in IMPOSSIBLE)
            + f"\n\n## Prompt reconstruit (pas l'original)\n\n{p['prompt']}\n\n"
            f"## Axes modifiables\npersonnage / decor / dialogue / style "
            f"→ variante = nouveau prompt + job Kaggle/Gemini + QC "
            f"anti-copie pHash > 10.\n")


def make_variant(analysis, changes, out_dir=None):
    """Variante selon envie utilisateur : personnage/décor/dialogue/style.
    Produit prompt verrouillé + jobs génération, aucun pixel copié."""
    unknown_axes = set(changes) - set(VARIANT_AXES)
    if unknown_axes:
        raise ValueError(f"axes inconnus: {sorted(unknown_axes)} "
                         f"(autorisés: {VARIANT_AXES})")
    built = build_prompt(analysis, changes)
    dialogue = changes.get("dialogue")
    job = {
        "schema": "shadowx-reverse-variant-v1",
        "source_sha256": analysis["sha256"],
        "changes": changes, "prompt": built["prompt"],
        "dialogue_verrouille": dialogue,
        "sous_titres": ("dialogue exact, incrustation locale libass, "
                        "jamais dessinés par le modèle" if dialogue
                        else "à verrouiller avant génération"),
        "kaggle": {"model": "Wan2.2-S2V-14B" if dialogue else "Wan2.2-TI2V-5B",
                   "gpu": "Kaggle T4 gratuit (quota non garanti)",
                   "launch": "refusé sans vérification téléphone Nabil"},
        "gemini": {"model": "Gemini pro (solde existant)",
                   "brief": built["prompt"]},
        "qc_anti_copie": QC_THRESHOLDS, "paid": False, "published": False}
    if out_dir:
        out = Path(out_dir)
        out.mkdir(parents=True, exist_ok=True)
        (out / "variante.json").write_text(
            json.dumps(job, ensure_ascii=False, indent=1), encoding="utf-8")
    return job


def evaluate_candidate(analysis, candidate_video=None, measures=None):
    """QC candidat régénéré : anti-copie pHash vs source + identité/logique/
    dialogue. Mesure absente = NO-GO. candidate_video -> pHash mesuré ici."""
    measures = dict(measures or {})
    failures = []
    if candidate_video:
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            frames = _frames(Path(candidate_video), Path(d), fps=1)
            cand = [phash64(str(f)) for f in frames]
        src = analysis["frames"]["phashes"]
        if cand and src:
            measures["phash_hamming_min"] = min(
                hamming(c, s) for c in cand for s in src)
    t = QC_THRESHOLDS
    def need(key, ok, label):
        v = measures.get(key)
        if v is None:
            failures.append(f"{label}: mesure absente = NO-GO")
        elif not ok(v):
            failures.append(f"{label}: {v} hors seuil")
    need("phash_hamming_min",
         lambda v: v > t["phash_hamming_min_exclusive"],
         "pHash anti-copie vs source")
    need("identity_cosine", lambda v: v >= t["identity_min"], "identité")
    need("identity_std", lambda v: v < t["identity_std_max"],
         "identité écart-type")
    need("scene_logic", lambda v: v >= t["scene_logic_min"], "logique scène")
    need("dialogue_exact_pct",
         lambda v: v >= t["dialogue_exact_pct"], "dialogue exact %")
    return {"ok": not failures, "verdict": "GO" if not failures else "NO-GO",
            "failures": failures, "measures": measures, "thresholds": t}


def status():
    demos = sorted(p.name for p in OUT.glob("*/analyse-inverse.json")) \
        if OUT.exists() else []
    return {"ok": True, "schema": SCHEMA, "analyses": demos,
            "impossible_documente": len(IMPOSSIBLE),
            "axes_modifiables": list(VARIANT_AXES),
            "qc": QC_THRESHOLDS, "paid": False, "published": False}


def main(argv=None):
    ap = argparse.ArgumentParser(description="ShadowX analyse inverse")
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("analyze"); a.add_argument("video")
    a.add_argument("--hints"); a.add_argument("--dialogue")
    a.add_argument("--out")
    v = sub.add_parser("variant"); v.add_argument("analysis_json")
    v.add_argument("--changes", required=True); v.add_argument("--out")
    sub.add_parser("status")
    args = ap.parse_args(argv)
    if args.cmd == "status":
        print(json.dumps(status(), ensure_ascii=False, indent=1)); return 0
    if args.cmd == "analyze":
        hints = json.loads(Path(args.hints).read_text()) if args.hints else None
        dialogue = (json.loads(Path(args.dialogue).read_text())
                    if args.dialogue else None)
        r = analyze_reverse(args.video, args.out, hints, dialogue)
        print(json.dumps({k: r[k] for k in
                          ("duration_s", "format", "rhythm", "camera",
                           "out_dir")}, ensure_ascii=False, indent=1))
        print(r["prompt_reconstruit"]["prompt"]); return 0
    analysis = json.loads(Path(args.analysis_json).read_text())
    job = make_variant(analysis, json.loads(args.changes), args.out)
    print(json.dumps(job, ensure_ascii=False, indent=1)); return 0


if __name__ == "__main__":
    sys.exit(main())
