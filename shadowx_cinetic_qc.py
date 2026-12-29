#!/usr/bin/env python3
"""QC complémentaire Cinetic (tempo + review) pour ShadowX, en local.

Extraction approuvée par Nabil le 25 déc. 2026 : la skill MIT
Cinetic v3 (Leonxlnx/cinetic, Copyright 2026 Leonxlnx) est copiée
dans methods/cinetic-rea/ avec licence et attribution. Ce wrapper
original ShadowX n'exécute que deux outils audités, confinés :

- tempo.py  : passages calmes / accents visuels (via study.py)
- review.py : cadence, flashs, gel, loudness/true-peak mesurés

Gardes dures :
- entrée = fichier local existant uniquement (URL refusée) ;
- sortie = dossier NEUF sous exports/cinetic-qc/ (review.py écrase
  ses planches dans le dossier donné : jamais un dossier existant) ;
- subprocess en liste d'arguments, aucun shell, timeout ;
- aucune musique tierce : le catalogue Cinetic est un index de
  liens, jamais une source automatique ;
- verdict COMPLÉMENTAIRE : il ne remplace pas le QC mesuré ShadowX
  (shadowx_qc_video, GO = 0 critique / 0 majeur).
"""
import argparse
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SCRIPTS = ROOT / "methods" / "cinetic-rea" / "cinetic-studio" / "scripts"
LICENSE_FILE = ROOT / "methods" / "cinetic-rea" / "LICENSE-Cinetic-MIT.txt"
OUT_BASE = ROOT / "exports" / "cinetic-qc"
TIMEOUT_S = 600


def extraction_status():
    """État de l'extraction Cinetic, sans exécuter de code tiers."""
    scripts = sorted(p.name for p in SCRIPTS.glob("*.py")) \
        if SCRIPTS.is_dir() else []
    return {
        "extracted": bool(scripts) and LICENSE_FILE.is_file(),
        "scripts": scripts,
        "script_count": len(scripts),
        "license_mit": LICENSE_FILE.is_file(),
        "attribution": "Leonxlnx/cinetic, MIT, Copyright (c) 2026 Leonxlnx",
        "third_party_music": "blocked_without_per_track_licence",
        "agent_tokens_included": False,
    }


def _local_file(path):
    raw = str(path)
    if "://" in raw:
        raise ValueError("URL refusée : fichier local uniquement")
    p = Path(path).expanduser().resolve(strict=True)
    if not p.is_file():
        raise ValueError(f"pas un fichier : {p}")
    return p


def _fresh_out_dir(name):
    out = (OUT_BASE / name).resolve()
    if OUT_BASE.resolve() not in out.parents:
        raise ValueError("sortie hors exports/cinetic-qc refusée")
    if out.exists():
        raise ValueError(f"dossier de sortie déjà existant refusé : {out}")
    out.mkdir(parents=True)
    return out


def _run(cmd):
    proc = subprocess.run(cmd, capture_output=True, text=True,
                          timeout=TIMEOUT_S)
    return proc


def cinetic_qc(video, out_name=None, tail=1.2):
    """Lance tempo + review audités sur un fichier local. Dict rapport."""
    src = _local_file(video)
    status = extraction_status()
    if not status["extracted"]:
        raise ValueError("extraction Cinetic absente ou licence manquante")
    out = _fresh_out_dir(out_name or f"{src.stem}-cinetic-qc")
    tempo_json = out / "tempo.json"
    tempo = _run([sys.executable, str(SCRIPTS / "tempo.py"), str(src),
                  "--out", str(tempo_json), "--tail", str(tail)])
    if tempo.returncode != 0 or not tempo_json.is_file():
        raise RuntimeError(f"tempo.py échec rc={tempo.returncode}: "
                           f"{(tempo.stderr or tempo.stdout)[-500:]}")
    tempo_data = json.loads(tempo_json.read_text(encoding="utf-8"))[0]
    review_dir = out / "review"
    review = _run([sys.executable, str(SCRIPTS / "review.py"), str(src),
                   "--out", str(review_dir), "--max-peak", "-1.5"])
    report_path = review_dir / "report.json"
    if not report_path.is_file():
        raise RuntimeError(f"review.py échec rc={review.returncode}: "
                           f"{(review.stderr or review.stdout)[-500:]}")
    review_data = json.loads(report_path.read_text(encoding="utf-8"))

    defects = []
    for err in review_data.get("errors", []):
        defects.append({"severity": "major", "code": "cinetic_review",
                        "message": str(err)})
    for run_ in tempo_data.get("quiet_runs", []):
        span = float(run_.get("end", 0)) - float(run_.get("start", 0))
        if span >= 1.2:
            defects.append({
                "severity": "major", "code": "cinetic_quiet_run",
                "message": f"passage calme {span:.1f}s "
                           f"({run_.get('start')}–{run_.get('end')}s)"})
    audio = review_data.get("audio") or {}
    report = {
        "file": src.name,
        "tool": "cinetic tempo+review (MIT, Leonxlnx) via ShadowX",
        "complementary_only": True,
        "replaces_shadowx_qc": False,
        "verdict": "GO" if not defects else "NO-GO",
        "defects": defects,
        "tempo": {k: tempo_data.get(k) for k in (
            "seconds", "median_area", "localized_fraction",
            "broad_fraction", "quiet_runs")},
        "review": {
            "fps": review_data.get("fps"),
            "frames": review_data.get("frames"),
            "dimensions": review_data.get("dimensions"),
            "integrated_lufs": audio.get("integrated_lufs"),
            "true_peak_dbtp": audio.get("true_peak_dbtp"),
            "errors": review_data.get("errors", []),
            "inspect": review_data.get("inspect", {}),
        },
        "out_dir": str(out),
        "published": False,
        "cost_eur": 0,
    }
    (out / "cinetic-qc.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False),
        encoding="utf-8")
    return report


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("video", nargs="?", help="fichier vidéo local")
    p.add_argument("--out-name", help="nom du dossier neuf sous exports/cinetic-qc/")
    p.add_argument("--tail", type=float, default=1.2)
    p.add_argument("--status", action="store_true",
                   help="état extraction seulement, aucun code tiers exécuté")
    a = p.parse_args(argv)
    if a.status:
        print(json.dumps(extraction_status(), indent=2, ensure_ascii=False))
        return 0
    if not a.video:
        p.error("fichier vidéo local requis (ou --status)")
    report = cinetic_qc(a.video, out_name=a.out_name, tail=a.tail)
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0 if report["verdict"] == "GO" else 1


if __name__ == "__main__":
    sys.exit(main())
