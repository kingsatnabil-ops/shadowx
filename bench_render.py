#!/usr/bin/env python3
"""Benchmark rendu ShadowX : avant/après sur la même démo 15 s 1080x1920.

Démo : exports/demo-shadowx-15s.mp4 + storyboard exports/demo-content-storyboard.json
(captions FR 4 scènes + SFX aux coupes + loudnorm -14 LUFS, sortie 1080x1920).

- Baseline "actuelle à spec égale" : filtre ass (libass) + amix SFX +
  loudnorm mono-passe dans le même graphe, libx264 veryfast crf 20
  (subme=2 par défaut), AAC 192k. C'est shadowx_content.render_demo
  auquel on ajoute le loudnorm -14 exigé (l'ancien code ne normalisait pas).
- Optimisé froid : shadowx_render.render_captioned, cache segments/audio
  désactivé (miss complet), workers=2 et workers=4 mesurés séparément.
- Optimisé chaud : cache segments+audio rempli (re-rendu identique),
  puis changement d'UNE caption (3 segments sur 4 en cache).

Runs entrelacés (ordre tourné à chaque manche) pour limiter l'effet de la
charge machine ; médiane rapportée. Temps mur ET temps CPU enfants
(getrusage) : le CPU est moins sensible à la contention d'autres agents.
Qualité : ffprobe, loudness mesurée, SSIM hors bande caption vs source,
SSIM pleine frame optimisé vs baseline, frames extraites en planche contact.

Secondaires (n=3 / n=2) : export 1:1 crop (baseline medium crf18 de
bench_proof.py vs veryfast crf18 subme=1) et fond flouté pleine résolution
vs proxy /4.

Usage : python3 bench_render.py --runs 5
Sorties : bench-render-out/<horodatage>/ + bench-render-results.json
Aucun réseau, aucune dépense, rien publié.
"""
import argparse, json, os, resource, statistics, subprocess, sys, time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).parent
sys.path.insert(0, str(ROOT))
from shadowx_content import THEMES, captions_ass, sfx_path
from shadowx_render import render_captioned, probe, blur_bg_filter

SRC = ROOT / "exports/demo-shadowx-15s.mp4"
SB = json.loads((ROOT / "exports/demo-content-storyboard.json").read_text())
SCENES = [{"start": s["start"], "dur": s["dur"], "text": s["caption_fr"]}
          for s in SB["scenes"]]
SFX = [(sfx_path(s["sfx"]), s["start"], s["sfx_gain_db"]) for s in SB["scenes"]]


def measure(fn):
    c0 = resource.getrusage(resource.RUSAGE_CHILDREN)
    t = time.perf_counter()
    r = fn()
    wall = time.perf_counter() - t
    c1 = resource.getrusage(resource.RUSAGE_CHILDREN)
    cpu = (c1.ru_utime - c0.ru_utime) + (c1.ru_stime - c0.ru_stime)
    return {"wall_s": round(wall, 3), "cpu_s": round(cpu, 3)}, r


def baseline(out, ass_path):
    inputs = ["-i", str(SRC)]; filt = []; labels = []
    for i, s in enumerate(SB["scenes"], 1):
        inputs += ["-i", str(sfx_path(s["sfx"]))]
        d = int(s["start"] * 1000)
        filt.append(f"[{i}:a]adelay={d}|{d},volume={s['sfx_gain_db']}dB[s{i}]")
        labels.append(f"[s{i}]")
    filt.append(f"[0:a]{''.join(labels)}amix=inputs={1 + len(labels)}"
                ":duration=first:normalize=0,"
                "loudnorm=I=-14:TP=-1.5:LRA=11,aresample=48000[a]")
    subprocess.run(["ffmpeg", "-v", "error", "-y", *inputs,
                    "-vf", f"ass={ass_path}", "-filter_complex", ";".join(filt),
                    "-map", "0:v", "-map", "[a]", "-c:v", "libx264", "-crf", "20",
                    "-preset", "veryfast", "-c:a", "aac", "-b:a", "192k",
                    "-ar", "48000", "-movflags", "+faststart", str(out)],
                   check=True, capture_output=True)


def loudness(path):
    r = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(path), "-vn",
                        "-af", "loudnorm=I=-14:TP=-1.5:LRA=11:print_format=json",
                        "-f", "null", "-"], capture_output=True, text=True)
    stats = json.loads(r.stderr[r.stderr.rindex("{"):r.stderr.rindex("}") + 1])
    return {"lufs": float(stats["input_i"]), "tp": float(stats["input_tp"])}


def ssim(a, b, crop_top=False):
    if crop_top:
        fc = ("[0:v]crop=1080:1400:0:0[x];[1:v]crop=1080:1400:0:0[y];[x][y]ssim")
    else:
        fc = "[0:v][1:v]ssim"
    r = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(a), "-i", str(b),
                        "-lavfi", fc, "-f", "null", "-"],
                       capture_output=True, text=True)
    for tok in r.stderr.replace("(", " ").split():
        if tok.startswith("All:"):
            return float(tok[4:])
    raise RuntimeError("SSIM introuvable: " + r.stderr[-400:])


def stats(runs):
    return {"n": len(runs),
            "wall_median_s": round(statistics.median(r["wall_s"] for r in runs), 3),
            "wall_runs_s": [r["wall_s"] for r in runs],
            "cpu_median_s": round(statistics.median(r["cpu_s"] for r in runs), 3),
            "cpu_runs_s": [r["cpu_s"] for r in runs]}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", type=int, default=5)
    a = ap.parse_args()
    ts = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    outdir = ROOT / "bench-render-out" / ts
    outdir.mkdir(parents=True, exist_ok=True)
    ass_path = outdir / "caps.ass"
    ass_path.write_text(captions_ass(SB, "fr"), encoding="utf-8")
    load0 = os.getloadavg()
    print(f"démo {SRC.name} · runs={a.runs} · load début {load0} · {outdir}", flush=True)

    variants = {
        "baseline_ass_veryfast_crf20": lambda out: baseline(out, ass_path),
        "opt_froid_w2": lambda out: render_captioned(
            SRC, SCENES, out, theme=THEMES[SB["theme"]], sfx=SFX,
            workers=2, use_cache=False),
        "opt_froid_w4": lambda out: render_captioned(
            SRC, SCENES, out, theme=THEMES[SB["theme"]], sfx=SFX,
            workers=4, use_cache=False),
    }
    runs = {k: [] for k in variants}
    first_out = {}
    names = list(variants)
    for i in range(a.runs):
        order = names[i % len(names):] + names[:i % len(names)]
        for name in order:
            out = outdir / f"{name}-{i + 1}.mp4"
            m, _ = measure(lambda n=name, o=out: variants[n](o))
            runs[name].append(m)
            first_out.setdefault(name, out)
            print(f"  manche {i + 1} {name:32s} mur {m['wall_s']:6.2f}s "
                  f"cpu {m['cpu_s']:6.2f}s", flush=True)

    # chaud : remplir le cache puis re-rendre à l'identique
    warm_out = outdir / "opt-chaud.mp4"
    render_captioned(SRC, SCENES, warm_out, theme=THEMES[SB["theme"]], sfx=SFX,
                     workers=2, use_cache=True)
    warm_runs, warm_info = [], None
    for i in range(3):
        m, warm_info = measure(lambda: render_captioned(
            SRC, SCENES, warm_out, theme=THEMES[SB["theme"]], sfx=SFX,
            workers=2, use_cache=True))
        warm_runs.append(m)
        print(f"  chaud {i + 1} mur {m['wall_s']:.3f}s cpu {m['cpu_s']:.3f}s "
              f"{warm_info}", flush=True)
    # une caption changée : 3 segments sur 4 doivent être en cache
    changed = [dict(s) for s in SCENES]
    changed[1]["text"] = "Le cache répond instantanément"
    ch_m, ch_info = measure(lambda: render_captioned(
        SRC, changed, outdir / "opt-1caption-changee.mp4",
        theme=THEMES[SB["theme"]], sfx=SFX, workers=2, use_cache=True))
    print(f"  1 caption changée mur {ch_m['wall_s']:.2f}s cpu {ch_m['cpu_s']:.2f}s "
          f"{ch_info}", flush=True)

    # secondaire 1 : export 1:1 (miss bench_proof : medium crf18)
    def crop1x1(out, preset, params=None):
        cmd = ["ffmpeg", "-v", "error", "-y", "-i", str(SRC),
               "-vf", "crop=1080:1080:(iw-1080)/2:(ih-1080)/2,setsar=1,format=yuv420p",
               "-af", "loudnorm=I=-14:TP=-1.5:LRA=11,aresample=48000",
               "-c:v", "libx264", "-crf", "18", "-preset", preset]
        if params:
            cmd += ["-x264-params", params]
        cmd += ["-r", "30", "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
                "-movflags", "+faststart", str(out)]
        subprocess.run(cmd, check=True, capture_output=True)
    crop_runs = {"baseline_medium_crf18": [], "opt_veryfast_crf18_subme1": []}
    crop_out = {}
    for i in range(3):
        for name, fn in [("baseline_medium_crf18",
                          lambda o: crop1x1(o, "medium")),
                         ("opt_veryfast_crf18_subme1",
                          lambda o: crop1x1(o, "veryfast", "subme=1"))]:
            out = outdir / f"crop1x1-{name}-{i + 1}.mp4"
            m, _ = measure(lambda f=fn, o=out: f(o))
            crop_runs[name].append(m); crop_out.setdefault(name, out)
            print(f"  crop1x1 {name:30s} mur {m['wall_s']:6.2f}s cpu {m['cpu_s']:6.2f}s",
                  flush=True)

    # secondaire 2 : fond flouté pleine résolution vs proxy /4 (vidéo seule)
    blur_src = crop_out["opt_veryfast_crf18_subme1"]  # 1080x1080 : fond visible
    def blur(out, proxy):
        if proxy:
            fc = blur_bg_filter(1080, 1920) + ";[base]format=yuv420p[v]"
        else:
            fc = ("[0:v]split[a][b];[a]scale=1080:1920:"
                  "force_original_aspect_ratio=increase,crop=1080:1920,"
                  "boxblur=28:2,eq=brightness=-0.08[bg];"
                  "[b]scale=1080:1920:force_original_aspect_ratio=decrease[fg];"
                  "[bg][fg]overlay=(W-w)/2:(H-h)/2,format=yuv420p[v]")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(blur_src),
                        "-filter_complex", fc, "-map", "[v]", "-an",
                        "-c:v", "libx264", "-preset", "veryfast", "-crf", "21",
                        "-x264-params", "subme=1", str(out)],
                       check=True, capture_output=True)
    blur_runs = {"pleine_resolution": [], "proxy_div4": []}
    blur_out = {}
    for i in range(2):
        for name, proxy in [("pleine_resolution", False), ("proxy_div4", True)]:
            out = outdir / f"blur-{name}-{i + 1}.mp4"
            m, _ = measure(lambda p=proxy, o=out: blur(o, p))
            blur_runs[name].append(m); blur_out.setdefault(name, out)
            print(f"  blur {name:20s} mur {m['wall_s']:6.2f}s cpu {m['cpu_s']:6.2f}s",
                  flush=True)

    # qualité
    base_out = first_out["baseline_ass_veryfast_crf20"]
    opt_out = first_out["opt_froid_w2"]
    quality = {}
    for label, path in [("baseline", base_out), ("opt", opt_out)]:
        info = probe(path)
        v = next(s for s in info["streams"] if s["codec_type"] == "video")
        quality[label] = {
            "file": str(path.relative_to(ROOT)), "bytes": path.stat().st_size,
            "width": v["width"], "height": v["height"], "fps": v["r_frame_rate"],
            "duration_s": float(info["format"]["duration"]),
            "loudness": loudness(path),
            "ssim_top_vs_source": ssim(path, SRC, crop_top=True),
        }
    quality["ssim_full_opt_vs_baseline"] = ssim(opt_out, base_out)
    quality["crop1x1_ssim_opt_vs_baseline"] = ssim(
        crop_out["opt_veryfast_crf18_subme1"], crop_out["baseline_medium_crf18"])
    quality["crop1x1_bytes"] = {k: p.stat().st_size for k, p in crop_out.items()}
    quality["blur_ssim_proxy_vs_pleine"] = ssim(blur_out["proxy_div4"],
                                                blur_out["pleine_resolution"])
    quality["blur_bytes"] = {k: p.stat().st_size for k, p in blur_out.items()}

    # planche contact frames t=2,5,9,13 (baseline haut, opt bas)
    from PIL import Image
    sheet = Image.new("RGB", (270 * 4, 480 * 2), (20, 20, 20))
    for row, path in enumerate([base_out, opt_out]):
        for col, t in enumerate([2, 5, 9, 13]):
            jpg = outdir / f"frame-{'base' if row == 0 else 'opt'}-{t}s.jpg"
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", str(t),
                            "-i", str(path), "-frames:v", "1", str(jpg)],
                           check=True, capture_output=True)
            sheet.paste(Image.open(jpg).resize((270, 480)), (col * 270, row * 480))
    sheet_path = outdir / "planche-contact.jpg"
    sheet.save(sheet_path, quality=88)

    results = {
        "date_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "machine": {"cpu_count": os.cpu_count(), "load_start": load0,
                    "load_end": os.getloadavg(),
                    "ffmpeg": subprocess.check_output(
                        ["ffmpeg", "-version"], text=True).splitlines()[0]},
        "demo": {"src": str(SRC.relative_to(ROOT)), "storyboard_scenes": len(SCENES)},
        "primary": {k: stats(v) for k, v in runs.items()},
        "warm_cache": {**stats(warm_runs), "info": warm_info},
        "one_caption_changed": {**ch_m, "info": ch_info},
        "crop1x1": {k: stats(v) for k, v in crop_runs.items()},
        "blur": {k: stats(v) for k, v in blur_runs.items()},
        "quality": quality,
        "contact_sheet": str(sheet_path.relative_to(ROOT)),
        "outdir": str(outdir.relative_to(ROOT)),
    }
    (ROOT / "bench-render-results.json").write_text(
        json.dumps(results, indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(results, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
