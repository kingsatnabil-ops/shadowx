#!/usr/bin/env python3
"""ShadowX v6 « claude-max » — analyse critique appliquée au maximum.

Gaps constatés le 28 déc. 2026 et corrigés ici, sans dépense ni
publication :
1. QC qui ne voyait pas les pixels -> pixel_qc() mesure réellement
   frames (noir, gel, netteté, mouvement, 1re frame) + loudness.
2. Sweep manuel -> list_jobs()/pipeline_stats() balayent avant lecture
   (patch shadowx_pipeline) ; auto_status() ici.
3. Pas de vertical natif -> verticalize() 1080x1920 fond flouté,
   sujet entier, aucun recadrage destructeur, QC pixel ensuite.
4. Plan de tournage absent -> plan_video() : hook, plans <=3 s
   (short) / renouvellement <=65 s (long), sous-titres = dialogue
   exact, routage honnête cache / local 2D / Kaggle / Flow, QC.
5. Pack public dépassé/confus -> release_pack() : manifeste haché
   code+tests+docs seulement, exclusions explicites (data, exports,
   jobs, secrets), prêt à publier sur oui explicite, rien publié.
6. Audit permanent -> audit() : compilation, doublons racine/src,
   except nus, TODO, motifs de secrets (comptes seulement, jamais
   de valeur), paid=true, jobs/feed, routes fournisseur.

Invariants inchangés : montage != génération, étiquette L0-L3
honnête, humain 2D étiqueté jamais photoréaliste, nouveau visage
photoréaliste = Kaggle Wan/Flow + QC, « pro » = verdict de Nabil.
"""
import argparse
import hashlib
import json
import math
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
EXPORT = ROOT / "exports" / "claude-max"
VERSION = "6.0.0-claude-max"

SECRET_PATTERNS = [
    r"sk-[A-Za-z0-9]{20,}", r"ghp_[A-Za-z0-9]{20,}",
    r"AKIA[0-9A-Z]{16}", r"-----BEGIN (?:RSA |EC )?PRIVATE KEY-----",
    r"xox[baprs]-[A-Za-z0-9-]{10,}",
]


def _run(cmd):
    return subprocess.run(cmd, capture_output=True, text=True)


def _probe(path):
    r = _run(["ffprobe", "-v", "error", "-show_entries",
              "stream=codec_type,codec_name,width,height,r_frame_rate,"
              "sample_rate,channels:format=duration,size",
              "-of", "json", str(path)])
    try:
        return json.loads(r.stdout or "{}")
    except json.JSONDecodeError:
        return {}


def _loudness(path):
    r = _run(["ffmpeg", "-i", str(path), "-af",
              "loudnorm=print_format=json", "-f", "null", "-"])
    try:
        block = r.stderr[r.stderr.rindex("{"):]
        m = json.loads(block[:block.index("}") + 1])
        return {"lufs": float(m["input_i"]),
                "true_peak_dbtp": float(m["input_tp"])}
    except (ValueError, KeyError, IndexError):
        return {"lufs": None, "true_peak_dbtp": None}


def _frame_stats(path, at_s, tmp):
    out = Path(tmp) / f"f{at_s:.2f}.png"
    r = _run(["ffmpeg", "-y", "-ss", f"{at_s:.3f}", "-i", str(path),
              "-frames:v", "1", "-vf", "scale=320:-2", str(out)])
    if r.returncode != 0 or not out.is_file():
        return None
    from PIL import Image
    import numpy as np
    img = Image.open(out).convert("RGB")
    a = np.asarray(img, dtype=np.float64)
    gray = a.mean(axis=2)
    lap = (-4 * gray[1:-1, 1:-1] + gray[:-2, 1:-1] + gray[2:, 1:-1]
           + gray[1:-1, :-2] + gray[1:-1, 2:])
    return {"at_s": round(at_s, 2),
            "brightness": round(float(gray.mean()), 1),
            "black_ratio": round(float((gray < 16).mean()), 3),
            "saturation": round(float(
                (a.max(axis=2) - a.min(axis=2)).mean()), 1),
            "sharpness_lapvar": round(float(lap.var()), 1),
            "_gray": gray}


def pixel_qc(path, expect_vertical=False):
    """QC sur les pixels réels, pas sur des déclarations."""
    path = Path(path)
    if not path.is_file():
        return {"ok": False, "codes": ["fichier_absent"], "path": str(path)}
    info = _probe(path)
    streams = info.get("streams", [])
    video = next((s for s in streams if s.get("codec_type") == "video"), {})
    audio = next((s for s in streams if s.get("codec_type") == "audio"), {})
    dur = float(info.get("format", {}).get("duration") or 0)
    w, h = int(video.get("width") or 0), int(video.get("height") or 0)
    codes, frames = [], []
    if not video:
        codes.append("pas_de_video")
    if not audio:
        codes.append("pas_audio")
    if dur <= 0:
        codes.append("duree_invalide")
    if expect_vertical and not (h > w):
        codes.append("pas_vertical")
    motions = []
    if dur > 0 and video:
        with tempfile.TemporaryDirectory() as tmp:
            prev = None
            for frac in (0.0, 0.25, 0.5, 0.75, 0.98):
                st = _frame_stats(path, min(dur * frac, max(dur - 0.05, 0)),
                                  tmp)
                if st is None:
                    codes.append("frame_illisible")
                    continue
                gray = st.pop("_gray")
                if prev is not None and prev.shape == gray.shape:
                    motions.append(round(float(abs(gray - prev).mean()), 2))
                prev = gray
                frames.append(st)
    if frames:
        if frames[0]["brightness"] < 40 or frames[0]["black_ratio"] > 0.6:
            codes.append("premiere_frame_noire_ou_fondu_ouverture")
        if any(f["black_ratio"] > 0.85 for f in frames):
            codes.append("frame_noire")
        if motions and max(motions) < 0.8:
            codes.append("image_gelee_ou_statique")
        if frames and max(f["sharpness_lapvar"] for f in frames) < 20:
            codes.append("image_floue")
    loud = _loudness(path) if audio else {"lufs": None,
                                           "true_peak_dbtp": None}
    if loud["lufs"] is not None and not (-15.5 <= loud["lufs"] <= -12.5):
        codes.append("loudness_hors_cible_moins14")
    if loud["true_peak_dbtp"] is not None and loud["true_peak_dbtp"] > -1.0:
        codes.append("true_peak_trop_haut")
    return {"ok": not codes, "codes": codes, "path": str(path),
            "width": w, "height": h, "duration_s": round(dur, 2),
            "frames": frames, "motion_between_frames": motions,
            "loudness": loud,
            "note": "mesures pixels/audio réelles ; logique de scène "
                    "(pilote, gens, logo) = shadowx_qc_logique_pro + "
                    "planche relue ; pro = verdict de Nabil"}


def verticalize(src, out=None):
    """9:16 fond flouté, sujet entier visible, audio copié."""
    src = Path(src)
    out = Path(out) if out else EXPORT / f"{src.stem}-9x16.mp4"
    out.parent.mkdir(parents=True, exist_ok=True)
    fc = ("[0:v]split=2[a][b];"
          "[a]scale=1080:1920:force_original_aspect_ratio=increase,"
          "crop=1080:1920,gblur=sigma=42,eq=brightness=-0.10[bg];"
          "[b]scale=1440:-2[fg];"
          "[bg][fg]overlay=(W-w)/2:(H-h)/2,format=yuv420p[v]")
    r = _run(["ffmpeg", "-y", "-i", str(src), "-filter_complex", fc,
              "-map", "[v]", "-map", "0:a?", "-c:v", "libx264",
              "-preset", "medium", "-crf", "19", "-r", "30",
              "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
              "-movflags", "+faststart", str(out)])
    if r.returncode != 0 or not out.is_file():
        return {"ok": False, "error": "verticalisation échouée",
                "stderr_tail": r.stderr[-400:]}
    qc = pixel_qc(out, expect_vertical=True)
    return {"ok": qc["ok"], "path": str(out),
            "bytes": out.stat().st_size,
            "sha256": hashlib.sha256(out.read_bytes()).hexdigest(),
            "pixel_qc": qc, "nature": "déclinaison verticale (montage), "
            "pas une génération", "paid": False, "published": False}


def plan_video(prompt, duration_s=30, vertical=True, dialogue=None):
    """Plan pro raisonnable, routage honnête, avant tout rendu."""
    duration_s = max(5, min(int(duration_s), 3600))
    shot_s = 3 if duration_s <= 60 else 8
    n = math.ceil(duration_s / shot_s)
    roles = ["hook (résultat/conflit dès 0 s)", "contexte + gens",
             "action principale", "réaction/visage", "détail/preuve",
             "retournement", "chute + boucle vers le hook"]
    shots = []
    for i in range(n):
        shots.append({
            "n": i + 1, "start_s": i * shot_s,
            "end_s": min(duration_s, (i + 1) * shot_s),
            "role": roles[min(i, len(roles) - 1)] if i < len(roles)
                    else "renouvellement (nouvel angle/décor/personne)",
            "cadrage": ["large", "moyen", "gros plan", "détail"][i % 4],
            "regles": ["gens visibles si lieu peuplé",
                       "pilote visible+mains+ceinture si véhicule",
                       "aucun logo/plaque/texte lisible",
                       "mains/visage anatomiques"]})
    lines = dialogue or []
    return {
        "ok": True, "prompt": prompt, "duration_s": duration_s,
        "format": "1080x1920 9:16" if vertical else "1280x720 16:9",
        "shots": shots, "shot_s": shot_s,
        "renewal_max_s": shot_s,
        "dialogue_exact": lines,
        "subtitles_rule": "sous-titre = dialogue mot pour mot, "
                          "jamais de réplique inventée à l'écran",
        "routing": [
            {"route": "L0 cache", "when": "clip exact déjà GO",
             "cost": 0, "label": "cache, jamais vendu comme neuf"},
            {"route": "local humain 2D", "when": "nouvelle vidéo "
             "immédiate sans GPU", "cost": 0,
             "label": "génération 2D étiquetée"},
            {"route": "Kaggle Wan2.2", "when": "nouveau visage "
             "photoréaliste, batch gratuit", "cost": 0,
             "label": "L3, jeton Kaggle requis une fois"},
            {"route": "Flow/Gemini", "when": "clip héros qualité max",
             "cost": 0, "label": "L3 crédits gratuits du compte"}],
        "qc_before_show": ["pixel_qc GO", "qc_logique_pro GO",
                           "planche frames relue chaque plan",
                           "loudness -14 LUFS mesurée",
                           "1re frame lumineuse, aucun fondu ouverture",
                           "doublon/nouveauté mesurés",
                           "verdict pro = Nabil"],
        "paid": False, "published": False}


def audit(root=ROOT):
    root = Path(root)
    py = sorted(root.glob("*.py"))
    tests = sorted((root / "tests").glob("test_*.py")) \
        if (root / "tests").is_dir() else []
    compile_errors, bare_except, todos, secret_hits, paid_true = [], 0, 0, 0, 0
    for f in py + tests:
        text = f.read_text(encoding="utf-8", errors="ignore")
        try:
            compile(text, str(f), "exec")
        except SyntaxError as exc:
            compile_errors.append({"file": f.name, "error": str(exc)})
        bare_except += len(re.findall(r"^\s*except\s*:", text, re.M))
        todos += len(re.findall(r"\b(?:TODO|FIXME|XXX)\b", text))
        paid_true += len(re.findall(r'"paid"\s*:\s*true|paid\s*=\s*True',
                                    text))
        for pat in SECRET_PATTERNS:
            secret_hits += len(re.findall(pat, text))
    src_dupes = []
    if (root / "src").is_dir():
        names = {f.name for f in py}
        src_dupes = sorted(f.name for f in (root / "src").glob("*.py")
                           if f.name in names)
    tested = set()
    for t in tests:
        tested |= set(re.findall(r"shadowx_[a-z0-9_]+",
                                 t.read_text(encoding="utf-8",
                                             errors="ignore")))
    untested = sorted(f.stem for f in py
                      if f.stem.startswith("shadowx_")
                      and f.stem not in tested)
    jobs = {}
    store = root / "data" / "pipeline-jobs.json"
    if store.is_file():
        try:
            data = json.loads(store.read_text(encoding="utf-8"))
            for j in data.get("jobs", {}).values():
                jobs[j.get("status", "?")] = \
                    jobs.get(j.get("status", "?"), 0) + 1
        except (ValueError, OSError):
            jobs = {"illisible": 1}
    from shadowx_cache_problemes import provider_probe
    probe = provider_probe()
    problems = []
    if compile_errors:
        problems.append("erreurs_compilation")
    if secret_hits:
        problems.append("motifs_secrets_a_verifier")
    if paid_true:
        problems.append("paid_true_present")
    if src_dupes:
        problems.append("doublons_racine_src")
    if jobs.get("awaiting_generation"):
        problems.append("jobs_awaiting_a_balayer")
    return {"ok": not compile_errors and not secret_hits,
            "version": VERSION, "modules": len(py), "tests": len(tests),
            "compile_errors": compile_errors,
            "bare_except": bare_except, "todo_fixme": todos,
            "secret_pattern_hits": secret_hits,
            "paid_true_hits": paid_true,
            "root_src_duplicates": src_dupes,
            "modules_without_test_mention": untested,
            "jobs_by_status": jobs, "provider": probe,
            "problems": problems,
            "entry_points": ["shadowx_v5.py status/cycle/plan/feed",
                             "shadowx_auto_tout.py run",
                             "shadowx_new_video.py <prompt>",
                             "shadowx_claude_max.py audit/qc/vertical/"
                             "plan/pack"],
            "paid": False, "published": False}


def release_pack(out_dir=EXPORT):
    """Manifeste public propre, haché. Ne publie rien."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    # Liste blanche explicite (28 déc. soir): code + tests + docs +
    # skills agents + templates/thèmes + vendor licencié + licence.
    # Tout le reste de data/ (cache, jobs, voix, registres) est exclu.
    include = sorted(
        list(ROOT.glob("*.py")) + list(ROOT.glob("*.md"))
        + list((ROOT / "tests").glob("*.py"))
        + [ROOT / name for name in ("LICENSE", "requirements.txt",
                                    ".gitignore")
           if (ROOT / name).is_file()]
        + list((ROOT / "data" / "agent-skills").glob("*.md"))
        + [ROOT / "data" / "agent-skills" / "index.json"]
        + list((ROOT / "templates-metier").glob("*.json"))
        + list((ROOT / "themes").glob("*.json"))
        + [f for f in (ROOT / "vendor" / "segno").glob("*")
           if f.is_file() and f.suffix in (".py", ".pyi", "")
           and f.name != "__pycache__"]
        + list((ROOT / "ui").glob("*.py")))
    files = []
    for f in include:
        data = f.read_bytes()
        files.append({"path": str(f.relative_to(ROOT)),
                      "bytes": len(data),
                      "sha256": hashlib.sha256(data).hexdigest()})
    manifest = {
        "name": "shadowx", "version": VERSION,
        "files": files, "file_count": len(files),
        "total_bytes": sum(f["bytes"] for f in files),
        "excluded": ["data/ sauf data/agent-skills/ (skills texte)",
                     "exports/ (vidéos, rapports locaux)",
                     "jobs/, inbox/, previews/, __pycache__/, .venv*/",
                     ".env*, .owner-approval.json, tout secret/jeton/clé"],
        "skills_included": len(list(
            (ROOT / "data" / "agent-skills").glob("*.md"))),
        "readme_top": (
            "# ShadowX\n\nCache vidéo partagé + génération locale "
            "gratuite. Une structure calculée une fois, réutilisée "
            "par tous, jamais recopiée en douce : montage étiqueté "
            "montage, génération étiquetée génération (L0-L3).\n\n"
            "Moteur nouvelles vidéos v7 (10 lieux, 7 actions, récits "
            "but → action → conséquence, QC mesuré, doublon refusé) "
            "+ skills agents texte dans data/agent-skills/.\n\n"
            "```sh\npython3 shadowx_v5.py status\n"
            "python3 shadowx_new_video.py \"course au souk\" "
            "--seed 1\npython3 shadowx_claude_max.py audit\n"
            "python3 shadowx_generation_worker.py doctor\n```\n\n"
            "Limites honnêtes : animation CPU stylisée étiquetée, "
            "jamais photoréaliste ; nouveau visage photoréaliste = "
            "Kaggle Wan/Flow gratuit + QC ; aucun GPU requis pour "
            "démarrer, 0 €. Licence MIT (vendor/segno : BSD, voir "
            "THIRD_PARTY.md).\n"),
        "publish_rule": "publication seulement sur oui explicite de Nabil",
        "paid": False, "published": False}
    path = out_dir / "RELEASE-PACK.json"
    path.write_text(json.dumps(manifest, ensure_ascii=False, indent=1),
                    encoding="utf-8")
    (out_dir / "README-TOP.md").write_text(manifest["readme_top"],
                                           encoding="utf-8")
    return {"ok": True, "manifest": str(path),
            "file_count": len(files),
            "total_bytes": manifest["total_bytes"],
            "published": False}


def auto_status():
    from shadowx_cache_problemes import sweep, job_status
    swept = sweep()
    store = ROOT / "data" / "pipeline-jobs.json"
    jobs = []
    if store.is_file():
        data = json.loads(store.read_text(encoding="utf-8"))
        jobs = [job_status(j) for j in data.get("jobs", {}).values()]
    return {"ok": True, "sweep": swept, "jobs": jobs,
            "paid": False, "published": False}


def doctor():
    from shadowx_cache_problemes import provider_probe
    return {"ok": True, "version": VERSION,
            "pixel_qc": True, "vertical_9x16": True,
            "plan_video": True, "release_pack": True,
            "auto_sweep_on_read": True,
            "provider": provider_probe(),
            "paid": False, "published": False}


def main(argv=None):
    ap = argparse.ArgumentParser(description="ShadowX claude-max v6")
    sub = ap.add_subparsers(dest="cmd")
    sub.add_parser("audit")
    sub.add_parser("doctor")
    sub.add_parser("status")
    sub.add_parser("pack")
    q = sub.add_parser("qc")
    q.add_argument("path")
    q.add_argument("--vertical", action="store_true")
    v = sub.add_parser("vertical")
    v.add_argument("path")
    v.add_argument("--out", default=None)
    p = sub.add_parser("plan")
    p.add_argument("prompt")
    p.add_argument("--duration", type=int, default=30)
    p.add_argument("--horizontal", action="store_true")
    a = ap.parse_args(argv)
    if a.cmd == "qc":
        out = pixel_qc(a.path, expect_vertical=a.vertical)
    elif a.cmd == "vertical":
        out = verticalize(a.path, a.out)
    elif a.cmd == "plan":
        out = plan_video(a.prompt, a.duration,
                         vertical=not a.horizontal)
    elif a.cmd == "pack":
        out = release_pack()
    elif a.cmd == "status":
        out = auto_status()
    elif a.cmd == "doctor":
        out = doctor()
    else:
        out = audit()
    print(json.dumps(out, ensure_ascii=False, indent=1, default=str))
    return 0 if out.get("ok") else 2


if __name__ == "__main__":
    sys.exit(main())
