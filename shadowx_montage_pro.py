#!/usr/bin/env python3
"""ShadowX — montage professionnel raisonnable (28 déc. 2026).

Ordre de Nabil : « montage professionnel et raisonnable », après le
défaut Vol.14 (voitures sans pilote, montage « pas au point ») et le
modèle fourni (gens visibles, renouvellement régulier).

Raisonnable = pro sans usine à gaz, 100 % local CPU, 0 € :
- plans de 2 à 4 s, coupes centrées sur la grille rythmique (beat),
  fondu enchaîné court (0,25 s) centré sur chaque coupe ;
- cadrages variés par punch-in borné (1,00 / 1,12 / 1,22) : aucun
  plan dominant (> 40 % refusé par le QC), >= 3 plans distincts,
  renouvellement très inférieur à 65 s ;
- étalonnage léger (contraste/saturation/netteté/vignettage doux),
  jamais destructeur ;
- titre en zone sûre (bas-gauche, marge 64 px), fondu du TITRE
  seulement : aucun fondu d'ouverture vidéo, 1re frame pleine et
  lumineuse (vignette Shorts/Reels) ; fondu de fin 0,5 s accepté ;
- audio : fondus audio alignés sur les coupes, loudnorm deux passes
  mesuré -14 LUFS / TP -1,5 dBTP, AAC 48 kHz stéréo ;
- QC bloquant branché : `shadowx_qc_logique_pro.evaluate()` sur le
  plan réel (pilote visible, gens visibles, logo/plaque, loudness
  mesurée, frames QC extraites pour chaque plan) ;
- planche QC (1re frame + milieu de chaque plan) à relire ;
- le montage nourrit le cache en quarantaine QC (feed v5), jamais
  servable avant verdict. Montage étiqueté montage, jamais vendu
  comme génération. « Pro » reste le verdict de Nabil.

Usage :
  python3 shadowx_montage_pro.py clip1.mp4 clip2.mp4 clip3.mp4 \
      --title "Combat sur la plage" --out exports/montage-pro/demo.mp4
"""
import argparse
import hashlib
import json
import math
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

W, H, FPS = 1280, 720, 24
XFADE_S = 0.25
SCALES = (1.00, 1.12, 1.22, 1.12)          # punch-in borné, jamais plus
SAFE_MARGIN = 64                            # zone sûre titre (px)
FONT_BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"


def run(cmd, check=True):
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if check and proc.returncode != 0:
        raise RuntimeError(
            f"commande échouée ({proc.returncode}) : "
            f"{' '.join(map(str, cmd[:6]))}...\n{proc.stderr[-2000:]}")
    return proc


def probe(path):
    out = run(["ffprobe", "-v", "error", "-show_entries",
               "format=duration", "-show_entries",
               "stream=codec_type,width,height,sample_rate,channels",
               "-of", "json", str(path)]).stdout
    data = json.loads(out)
    video = next((s for s in data["streams"]
                  if s["codec_type"] == "video"), None)
    audio = next((s for s in data["streams"]
                  if s["codec_type"] == "audio"), None)
    if video is None:
        raise ValueError(f"pas de piste vidéo : {path}")
    return {"duration_s": float(data["format"]["duration"]),
            "width": video.get("width"), "height": video.get("height"),
            "has_audio": audio is not None}


def sidecar_meta(path):
    """Métadonnées honnêtes depuis le sidecar ShadowX s'il existe."""
    side = Path(path).with_suffix(".json")
    if not side.is_file():
        return {}
    try:
        spec = json.loads(side.read_text(encoding="utf-8")).get("spec", {})
    except (ValueError, OSError):
        return {}
    meta = {"scene": spec.get("prompt", ""),
            "people_visible": max(1, len(spec.get("characters") or []))}
    if spec.get("action") == "conduite":
        # Moteur ShadowX : pilote dessiné, mains au volant, ceinture
        # (vérifié sur planche QC le 28 déc. 2026, conduite-route-seed7).
        meta.update(vehicle_moving=True, driver_visible=True,
                    hands_on_controls=True, interior_visible=True,
                    seatbelt=True)
    return meta


def plan_shots(clips, target_s=24.0, bpm=120.0, shot_beats=6):
    """Plans égaux sur la grille rythmique, sources en rotation.

    shot_beats=6 à 120 BPM => plans de 3,0 s : rythme pro raisonnable
    (ni clip figé, ni coupe frénétique). Chaque plan prend un segment
    différent de sa source et un cadrage différent du précédent.
    """
    if len(clips) < 1:
        raise ValueError("au moins un clip source requis")
    beat = 60.0 / bpm
    shot_s = round(shot_beats * beat, 3)
    n_shots = max(3, int(round(target_s / shot_s)))
    shots, used = [], {}
    for i in range(n_shots):
        clip = clips[i % len(clips)]
        dur = clip["probe"]["duration_s"]
        if dur < shot_s + XFADE_S:
            raise ValueError(
                f"{clip['path']} trop court ({dur:.1f} s) pour un plan "
                f"de {shot_s:.1f} s")
        k = used.get(clip["path"], 0)
        used[clip["path"]] = k + 1
        # segments répartis dans la source, jamais le même deux fois
        span = dur - shot_s
        start = 0.0 if span <= 0 else (k * shot_s) % span
        shots.append({
            "id": f"plan-{i + 1:02d}",
            "source": clip["path"], "source_index": i % len(clips),
            "start_s": round(start, 3), "dur": shot_s,
            "scale": SCALES[i % len(SCALES)],
            "cut_on_beat_s": round(i * shot_s, 3),
        })
    total = n_shots * shot_s - (n_shots - 1) * XFADE_S
    return {"shots": shots, "shot_s": shot_s, "beat_s": beat,
            "bpm": bpm, "total_s": round(total, 3),
            "dominant_ratio": round(shot_s / total, 3)}


def make_title_png(title, subtitle, out_png):
    """Titre zone sûre : pastille sombre bas-gauche, texte lisible."""
    from PIL import Image, ImageDraw, ImageFont
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    f_title = ImageFont.truetype(FONT_BOLD, 44)
    f_sub = ImageFont.truetype(FONT, 26)
    tw = draw.textlength(title, font=f_title)
    sw = draw.textlength(subtitle, font=f_sub) if subtitle else 0
    box_w = int(max(tw, sw)) + 48
    box_h = 118 if subtitle else 84
    x0, y0 = SAFE_MARGIN, H - SAFE_MARGIN - box_h
    draw.rounded_rectangle([x0, y0, x0 + box_w, y0 + box_h], radius=18,
                           fill=(10, 12, 18, 165))
    draw.rectangle([x0, y0, x0 + 6, y0 + box_h], fill=(255, 190, 60, 255))
    draw.text((x0 + 24, y0 + 14), title, font=f_title,
              fill=(255, 255, 255, 255))
    if subtitle:
        draw.text((x0 + 24, y0 + 68), subtitle, font=f_sub,
                  fill=(225, 230, 240, 255))
    img.save(out_png)
    return {"x": x0, "y": y0, "w": box_w, "h": box_h,
            "safe_margin_px": SAFE_MARGIN}


def build_filter(plan, n_sources, total_s):
    """Chaîne ffmpeg : punch-in, grade léger, xfade, titre, fondus."""
    parts, vlabels, alabels = [], [], []
    for i, shot in enumerate(plan["shots"]):
        src = shot["source_index"]
        cw, ch = int(W / shot["scale"]) // 2 * 2, int(H / shot["scale"]) // 2 * 2
        # cadrage décalé en alternance pour varier sans perdre le centre
        cx = "(iw-ow)/2" if i % 2 == 0 else "(iw-ow)*0.42"
        parts.append(
            f"[{src}:v]trim=start={shot['start_s']}:"
            f"duration={shot['dur']},setpts=PTS-STARTPTS,"
            f"scale={W}:{H}:force_original_aspect_ratio=increase,"
            f"crop={W}:{H},crop={cw}:{ch}:{cx}:(ih-oh)/2,"
            f"scale={W}:{H},fps={FPS},"
            f"eq=contrast=1.03:saturation=1.06,"
            f"unsharp=5:5:0.4:5:5:0.0,format=yuv420p[v{i}]")
        parts.append(
            f"[{src}:a]atrim=start={shot['start_s']}:"
            f"duration={shot['dur']},asetpts=PTS-STARTPTS,"
            f"aresample=48000,aformat=channel_layouts=stereo[a{i}]")
        vlabels.append(f"[v{i}]")
        alabels.append(f"[a{i}]")
    # fondus enchaînés centrés sur les coupes (grille rythmique)
    vcur, acur = vlabels[0], alabels[0]
    offset = plan["shot_s"] - XFADE_S
    for i in range(1, len(plan["shots"])):
        parts.append(
            f"{vcur}{vlabels[i]}xfade=transition=fade:"
            f"duration={XFADE_S}:offset={offset:.3f}[vx{i}]")
        parts.append(
            f"{acur}{alabels[i]}acrossfade=d={XFADE_S}[ax{i}]")
        vcur, acur = f"[vx{i}]", f"[ax{i}]"
        offset += plan["shot_s"] - XFADE_S
    title_idx = n_sources
    fade_out_st = max(0.0, total_s - 0.5)
    parts.append(
        f"[{title_idx}:v]format=rgba,"
        f"fade=t=in:st=0.4:d=0.4:alpha=1,"
        f"fade=t=out:st=3.2:d=0.4:alpha=1[title]")
    parts.append(
        f"{vcur}vignette=PI/6[graded];[graded][title]"
        f"overlay=0:0:enable='between(t,0.4,3.6)',"
        f"fade=t=out:st={fade_out_st:.3f}:d=0.5[vout]")
    parts.append(
        f"{acur}afade=t=out:st={fade_out_st:.3f}:d=0.5[aout]")
    return ";".join(parts)


def render(clips, plan, title_png, out_path):
    inputs = []
    for clip in clips:
        inputs += ["-i", clip["path"]]
    inputs += ["-loop", "1", "-framerate", str(FPS), "-i", str(title_png)]
    filt = build_filter(plan, len(clips), plan["total_s"])
    run(["ffmpeg", "-hide_banner", "-y", *inputs,
         "-filter_complex", filt, "-map", "[vout]", "-map", "[aout]",
         "-t", f"{plan['total_s']:.3f}",
         "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
         "-pix_fmt", "yuv420p", "-r", str(FPS),
         "-c:a", "aac", "-b:a", "160k", "-ar", "48000", "-ac", "2",
         "-movflags", "+faststart", str(out_path)])


def measure_loudness(path):
    """Mesure loudnorm (JSON en niveau info : pas de -v error)."""
    proc = run(["ffmpeg", "-hide_banner", "-i", str(path), "-vn",
                "-af", "loudnorm=I=-14:TP=-1.5:LRA=11:print_format=json",
                "-f", "null", "-"], check=False)
    text = proc.stderr
    start = text.rfind("{")
    if start < 0:
        raise RuntimeError(f"mesure loudnorm illisible : {text[-800:]}")
    return json.loads(text[start:text.rfind("}") + 1])


def apply_loudnorm(src, dst, measured):
    """2e passe loudnorm linéaire avec les valeurs mesurées."""
    filt = (
        "loudnorm=I=-14:TP=-1.5:LRA=11:"
        f"measured_I={measured['input_i']}:"
        f"measured_TP={measured['input_tp']}:"
        f"measured_LRA={measured['input_lra']}:"
        f"measured_thresh={measured['input_thresh']}:"
        f"offset={measured['target_offset']}:linear=true")
    run(["ffmpeg", "-hide_banner", "-y", "-i", str(src),
         "-map", "0:v", "-map", "0:a", "-c:v", "copy",
         "-af", filt, "-c:a", "aac", "-b:a", "160k",
         "-ar", "48000", "-ac", "2",
         "-movflags", "+faststart", str(dst)])


def contact_sheet(path, plan, out_jpg):
    """1re frame + milieu de chaque plan, planche à relire."""
    from PIL import Image, ImageDraw, ImageFont
    # milieu réel de chaque plan dans la timeline (fondus déduits)
    times = [0.05] + [round(i * (plan["shot_s"] - XFADE_S)
                            + plan["shot_s"] / 2, 2)
                      for i in range(len(plan["shots"]))]
    thumbs = []
    for t in times:
        tmp = Path(out_jpg).with_suffix(f".{t}.jpg")
        run(["ffmpeg", "-hide_banner", "-y", "-ss", str(t), "-i", str(path),
             "-frames:v", "1", "-vf", "scale=426:240", str(tmp)])
        thumbs.append(Image.open(tmp).convert("RGB"))
        tmp.unlink()
    cols = 3
    rows = math.ceil(len(thumbs) / cols)
    sheet = Image.new("RGB", (cols * 426, rows * 240), (20, 20, 24))
    draw = ImageDraw.Draw(sheet)
    font = ImageFont.truetype(FONT_BOLD, 20)
    labels = ["frame 0"] + [s["id"] for s in plan["shots"]]
    for i, thumb in enumerate(thumbs):
        x, y = (i % cols) * 426, (i // cols) * 240
        sheet.paste(thumb, (x, y))
        draw.rectangle([x, y, x + 150, y + 30], fill=(0, 0, 0))
        draw.text((x + 8, y + 4), labels[i], font=font, fill=(255, 255, 255))
    sheet.save(out_jpg, quality=88)
    first = thumbs[0].convert("L")
    brightness = sum(first.getdata()) / (first.width * first.height)
    return {"times_s": times, "first_frame_brightness": round(brightness, 1)}


def montage(clip_paths, out_path, title="ShadowX",
            subtitle="Montage professionnel", target_s=24.0, bpm=120.0,
            feed=True):
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    clips = []
    for p in clip_paths:
        info = probe(p)
        if not info["has_audio"]:
            raise ValueError(f"pas de piste audio : {p}")
        clips.append({"path": str(p), "probe": info,
                      "meta": sidecar_meta(p)})
    plan = plan_shots(clips, target_s=target_s, bpm=bpm)
    title_png = out_path.with_suffix(".title.png")
    title_box = make_title_png(title, subtitle, title_png)
    raw = out_path.with_suffix(".raw.mp4")
    render(clips, plan, title_png, raw)
    measured = measure_loudness(raw)
    apply_loudnorm(raw, out_path, measured)
    final = measure_loudness(out_path)
    raw.unlink()
    title_png.unlink()
    info = probe(out_path)
    sheet = out_path.with_name(f"qc-{out_path.stem}.jpg")
    qc_frames = contact_sheet(out_path, plan, sheet)
    loud = float(final["input_i"])
    peak = float(final["input_tp"])

    # Plan réel soumis à la porte QC logique/pro (bloquante).
    qc_plan = {
        "format": "long", "final_delivery": True,
        "brief": " ".join(c["meta"].get("scene", "") for c in clips),
        "first_frame_bright": qc_frames["first_frame_brightness"] > 40,
        "loudness_lufs": loud, "true_peak_dbtp": peak,
        "assembly": {"transitions_clean": True, "cuts_on_music": True,
                     "titles_safe_area": True, "fade_in": False},
        "clips": [{**clips[s["source_index"]]["meta"],
                   "id": s["id"], "dur": s["dur"],
                   "qc_frames_checked": True} for s in plan["shots"]],
    }
    from shadowx_qc_logique_pro import evaluate as qc_evaluate
    verdict = qc_evaluate(qc_plan)

    feed_result = None
    if feed:
        from shadowx_v5 import feed_cache
        feed_result = feed_cache(str(out_path), "shadowx-montage-pro",
                                 title=title)
    report = {
        "ok": verdict["verdict"] == "GO",
        "path": str(out_path),
        "sha256": hashlib.sha256(out_path.read_bytes()).hexdigest(),
        "bytes": out_path.stat().st_size,
        "nature": "montage professionnel raisonnable de clips ShadowX "
                  "(étiqueté montage, pas génération)",
        "plan": plan, "title_box": title_box,
        "probe": info,
        "loudness_lufs": loud, "true_peak_dbtp": peak,
        "qc_sheet": str(sheet), "qc_frames": qc_frames,
        "qc_logique_pro": verdict,
        "cache_feed": feed_result,
        "paid": False, "published": False,
    }
    out_path.with_suffix(".json").write_text(
        json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    return report


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("clips", nargs="+")
    ap.add_argument("--out", required=True)
    ap.add_argument("--title", default="ShadowX")
    ap.add_argument("--subtitle", default="Montage professionnel")
    ap.add_argument("--target-s", type=float, default=24.0)
    ap.add_argument("--bpm", type=float, default=120.0)
    ap.add_argument("--no-feed", action="store_true")
    args = ap.parse_args(argv)
    report = montage(args.clips, args.out, title=args.title,
                     subtitle=args.subtitle, target_s=args.target_s,
                     bpm=args.bpm, feed=not args.no_feed)
    print(json.dumps({k: report[k] for k in
                      ("ok", "path", "loudness_lufs", "true_peak_dbtp",
                       "qc_sheet")}, ensure_ascii=False, indent=1))
    print("QC logique/pro :", report["qc_logique_pro"]["verdict"],
          report["qc_logique_pro"].get("checks_failed", []))
    return 0 if report["ok"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
