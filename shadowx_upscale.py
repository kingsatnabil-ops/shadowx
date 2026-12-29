#!/usr/bin/env python3
"""ShadowX — upscale image/vidéo + cache (29 déc. 2026).

Demande Nabil : résolution image 4K, avec le cache, skills upscale.
Principe cachex : calculé UNE fois, réutilisé ensuite — jamais recalculé.
Clé cache = SHA-256(source) + preset + méthode ; même clé = hit instantané.

Honnêteté (règle permanente) :
- L'upscale CPU ici = interpolation Lanczos + netteté légère (ffmpeg).
  Il agrandit les pixels, il ne crée PAS de détail natif 4K.
  Étiquette obligatoire : « upscale interpolé, pas détail natif ».
- Le vrai détail (Real-ESRGAN et équivalents) exige un GPU :
  catalogué pour Kaggle gratuit, jamais promis en CPU local
  (wrappers AGPL + Vulkan, voir GITHUB-AIDE-SHADOWX.md).
- Générer directement en 4K avec le modèle image local CPU :
  refusé comme déraisonnable (640x384 = ~9 min mesurées ;
  4K natif = des heures). Voie raisonnable : générer petit,
  upscale une fois, mettre en cache, réutiliser partout.

CLI :
  python3 shadowx_upscale.py doctor
  python3 shadowx_upscale.py plan <fichier> [--preset 4k]
  python3 shadowx_upscale.py image <fichier> [--preset 4k|2k|1080p|x2|x3|x4|x6]
  python3 shadowx_upscale.py video <fichier> [--preset 1080p|4k]
"""
import hashlib, json, shutil, subprocess, sys, time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CACHE_DIR = ROOT / "exports" / "upscale-cache"
REGISTRY = CACHE_DIR / "registry.json"
METHOD = "lanczos+unsharp"
LABEL = "upscale interpolé (Lanczos), pas détail natif"

# preset -> (largeur max, hauteur max) ; facteur -> multiplicateur
PRESETS = {"1080p": (1920, 1080), "2k": (2560, 1440),
           "4k": (3840, 2160)}
FACTORS = {"x2": 2, "x3": 3, "x4": 4, "x6": 6}


def _run(cmd):
    return subprocess.run(cmd, capture_output=True, text=True)


def probe(path):
    r = _run(["ffprobe", "-v", "error", "-select_streams", "v:0",
              "-show_entries", "stream=width,height,codec_name",
              "-show_entries", "format=duration",
              "-of", "json", str(path)])
    if r.returncode != 0:
        raise ValueError(f"ffprobe échec sur {path} : {r.stderr[:200]}")
    d = json.loads(r.stdout)
    s = d["streams"][0]
    return {"width": s["width"], "height": s["height"],
            "codec": s.get("codec_name"),
            "duration_s": float(d.get("format", {}).get("duration") or 0)}


def target_size(w, h, preset):
    """Taille cible : jamais de déformation, dimensions paires."""
    if preset in FACTORS:
        f = FACTORS[preset]
        return w * f - (w * f) % 2, h * f - (h * f) % 2
    if preset not in PRESETS:
        raise ValueError(f"preset inconnu : {preset} "
                         f"(choix : {', '.join(PRESETS)} / "
                         f"{', '.join(FACTORS)})")
    mw, mh = PRESETS[preset]
    scale = min(mw / w, mh / h)
    if scale <= 1.0:
        return w - w % 2, h - h % 2  # déjà >= preset : pas d'upscale
    tw, th = int(w * scale), int(h * scale)
    return tw - tw % 2, th - th % 2


def sharpness(path):
    """Variance laplacienne approchée via ffmpeg signalstats (YAVG
    non) : on mesure l'énergie des hautes fréquences par edgedetect
    + signalstats YAVG. Comparaison relative avant/après seulement."""
    r = _run(["ffmpeg", "-v", "info", "-i", str(path),
              "-vf", "edgedetect=low=0.1:high=0.4,signalstats,"
                     "metadata=print:key=lavfi.signalstats.YAVG",
              "-frames:v", "1", "-f", "null", "-"])
    for line in (r.stderr or "").splitlines():
        if "YAVG=" in line:
            try:
                return round(float(line.rsplit("=", 1)[1]), 3)
            except ValueError:
                pass
    return None


def _registry():
    if REGISTRY.exists():
        try:
            return json.loads(REGISTRY.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {"entries": {}}


def _save_registry(reg):
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    tmp = REGISTRY.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(reg, ensure_ascii=False, indent=2),
                   encoding="utf-8")
    tmp.replace(REGISTRY)


def plan(path, preset="4k"):
    src = Path(path)
    info = probe(src)
    tw, th = target_size(info["width"], info["height"], preset)
    factor = round(tw / info["width"], 2) if info["width"] else 0
    return {"source": str(src), "source_size":
            f"{info['width']}x{info['height']}",
            "preset": preset, "target_size": f"{tw}x{th}",
            "factor": factor, "method": METHOD, "label": LABEL,
            "native_4k": False,
            "note": ("déjà à la taille cible ou au-dessus : aucun "
                     "upscale nécessaire." if factor <= 1.0 else
                     "calculé une fois puis servi depuis le cache ; "
                     "le détail natif exigerait un GPU "
                     "(Real-ESRGAN sur Kaggle gratuit).")}


def upscale(path, preset="4k", kind="image"):
    src = Path(path)
    if not src.exists():
        raise ValueError(f"fichier introuvable : {src}")
    info = probe(src)
    tw, th = target_size(info["width"], info["height"], preset)
    if tw <= info["width"] and th <= info["height"]:
        return {"ok": True, "cache": "not_needed", "preset": preset,
                "source_size": f"{info['width']}x{info['height']}",
                "target_size": f"{tw}x{th}", "label": LABEL,
                "note": "source déjà >= preset, aucun calcul."}
    digest = hashlib.sha256(src.read_bytes()).hexdigest()
    key = f"{digest[:16]}-{preset}-{METHOD.replace('+', '-')}"
    ext = ".jpg" if kind == "image" else ".mp4"
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    out = CACHE_DIR / f"{src.stem}-{preset}-{key[:8]}{ext}"
    reg = _registry()
    if key in reg["entries"] and out.exists():
        e = reg["entries"][key]
        e["hits"] = e.get("hits", 0) + 1
        e["last_hit"] = datetime.now(timezone.utc).isoformat(
            timespec="seconds")
        _save_registry(reg)
        _learn("hit", preset, kind)
        return {"ok": True, "cache": "hit", "file": str(out),
                "preset": preset, "label": LABEL,
                "source_size": e["source_size"],
                "target_size": e["target_size"],
                "hits": e["hits"],
                "note": "servi depuis le cache, zéro recalcul."}
    vf = (f"scale={tw}:{th}:flags=lanczos,"
          f"unsharp=5:5:0.6:5:5:0.0")
    t0 = time.time()
    if kind == "image":
        cmd = ["ffmpeg", "-y", "-v", "error", "-i", str(src),
               "-vf", vf, "-frames:v", "1", "-q:v", "2", str(out)]
    else:
        cmd = ["ffmpeg", "-y", "-v", "error", "-i", str(src),
               "-vf", vf, "-c:v", "libx264", "-preset", "medium",
               "-crf", "18", "-c:a", "copy", str(out)]
    r = _run(cmd)
    if r.returncode != 0 or not out.exists():
        raise RuntimeError(f"ffmpeg upscale échec : {r.stderr[:300]}")
    elapsed = round(time.time() - t0, 2)
    check = probe(out)
    entry = {"source": str(src), "source_sha256": digest,
             "source_size": f"{info['width']}x{info['height']}",
             "target_size": f"{check['width']}x{check['height']}",
             "preset": preset, "method": METHOD, "label": LABEL,
             "file": str(out), "bytes": out.stat().st_size,
             "compute_s": elapsed, "hits": 0,
             "sharpness_source": sharpness(src),
             "sharpness_upscaled": sharpness(out),
             "created": datetime.now(timezone.utc).isoformat(
                 timespec="seconds")}
    reg["entries"][key] = entry
    _save_registry(reg)
    _learn("miss", preset, kind, elapsed)
    return {"ok": True, "cache": "miss_computed_once",
            "file": str(out), "preset": preset, "label": LABEL,
            "source_size": entry["source_size"],
            "target_size": entry["target_size"],
            "bytes": entry["bytes"], "compute_s": elapsed,
            "sharpness_source": entry["sharpness_source"],
            "sharpness_upscaled": entry["sharpness_upscaled"],
            "note": "calculé une fois, en cache pour tous les "
                    "prochains usages."}


def _learn(cache_state, preset, kind, elapsed=0.0):
    """Auto-apprentissage à chaque utilisation, jamais bloquant."""
    try:
        import shadowx_auto_apprentissage as learn
        learn.observe("use", "upscale", True,
                      features={"tool": "upscale", "format": preset,
                                "cache": cache_state,
                                "provider": "lanczos-cpu",
                                "category": kind},
                      metrics={"elapsed_s": elapsed})
    except Exception:
        pass


def doctor():
    reg = _registry()
    return {"ok": True, "ffmpeg": bool(shutil.which("ffmpeg")),
            "method": METHOD, "label": LABEL,
            "presets": list(PRESETS) + list(FACTORS),
            "cache_entries": len(reg["entries"]),
            "cache_hits_total": sum(e.get("hits", 0)
                                    for e in reg["entries"].values()),
            "real_esrgan_local": bool(shutil.which("realesrgan-ncnn-vulkan")),
            "detail_natif": "GPU requis (Kaggle gratuit), pas CPU local",
            "paid": False, "published": False}


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv or argv[0] == "doctor":
        print(json.dumps(doctor(), ensure_ascii=False, indent=2))
        return 0
    cmd, rest = argv[0], argv[1:]
    preset = "4k"
    if "--preset" in rest:
        i = rest.index("--preset")
        preset = rest[i + 1]
        rest = rest[:i] + rest[i + 2:]
    if cmd in ("plan", "image", "video") and rest:
        fn = plan if cmd == "plan" else (
            lambda p, pr: upscale(p, pr, kind=cmd))
        print(json.dumps(fn(rest[0], preset),
                         ensure_ascii=False, indent=2))
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
