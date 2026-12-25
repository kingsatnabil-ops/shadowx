#!/usr/bin/env python3
"""ShadowX rendu rapide (2026-12-25) — même qualité visible, moins de CPU.

Leviers, mesurés par bench_render.py sur la démo 15 s 1080x1920 :
1. x264 `veryfast` + `subme=1` (au lieu de subme=2), crf 20 inchangé :
   le poste le plus cher de veryfast. SSIM (hors bande caption) quasi
   identique à la baseline, fichier +~3 %. On GARDE
   cabac, trellis, mbtree, bframes : les couper (superfast/ultrafast,
   mbtree=0) gonfle le fichier de 2 à 3x pour un gain moindre.
2. Captions pré-rendues en PNG (bandeau bas d'écran, PIL+RAQM pour l'arabe)
   et incrustées par `overlay` sur la seule bande, au lieu du filtre `ass`
   (libass re-rend le texte à chaque frame pleine résolution).
3. Encodage par segments (1 segment = 1 scène, bornes en frames) en
   parallèle, concaténation en copie de flux. Chaque segment est mis en
   cache (clé = hash source + frames + bandeaux + paramètres) : changer
   une caption ne ré-encode que son segment ; re-rendre à l'identique
   ne ré-encode rien.
4. Audio mezzanine cachée : mix SFX + loudnorm -14 LUFS / TP -1,5 encodé
   une fois (clé = hash source + SFX + délais), réutilisé par toutes les
   variantes vidéo. Mux final en copie de flux (+faststart).
5. Pas de ré-encodage inutile : si rien ne change côté vidéo (ni caption,
   ni format), la vidéo est copiée telle quelle, seul l'audio est refait
   si loudnorm/SFX l'exige.
6. Fond flouté en proxy (blur sur image réduite /4 puis upscale) au lieu
   d'un boxblur pleine résolution : visuellement identique, bien moins cher.

Aucun réseau, aucune dépense. Le cache vit dans data/render-cache/.
"""
import hashlib, json, os, subprocess, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).parent
CACHE = ROOT / "data" / "render-cache"
VERSION = "sx-render-2"

# Paramètres d'encodage livraison rapide (voir bench_render.py / RENDU-RAPIDE.md)
ENCODE_FAST = ["-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
               "-x264-params", "subme=1", "-profile:v", "high", "-level", "4.2",
               "-pix_fmt", "yuv420p"]
# Master qualité maximale (ancien ENCODE de shadowx_pro) : lent, à réserver
# à un master unique réutilisé, jamais à une personnalisation par client.
ENCODE_MASTER = ["-c:v", "libx264", "-preset", "slow", "-crf", "16",
                 "-profile:v", "high", "-level", "4.2", "-pix_fmt", "yuv420p"]
LOUDNORM = "loudnorm=I=-14:TP=-1.5:LRA=11"


def _hash_bytes(b):
    return hashlib.sha256(b).hexdigest()


def file_hash(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _key(obj):
    return _hash_bytes(json.dumps(obj, sort_keys=True, ensure_ascii=False).encode())


def probe(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries",
                        "stream=codec_type,codec_name,width,height,r_frame_rate,pix_fmt",
                        "-show_entries", "format=duration,size", "-of", "json", str(path)],
                       capture_output=True, text=True, check=True)
    return json.loads(r.stdout)


def _video_info(path):
    info = probe(path)
    v = next(s for s in info["streams"] if s["codec_type"] == "video")
    num, den = v["r_frame_rate"].split("/")
    fps = float(num) / float(den) if float(den) else 30.0
    return {"w": v["width"], "h": v["height"], "fps": fps,
            "duration": float(info["format"]["duration"]),
            "has_audio": any(s["codec_type"] == "audio" for s in info["streams"]),
            "codec": v["codec_name"], "pix_fmt": v.get("pix_fmt", "")}


def _run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError(f"ffmpeg échec: {(r.stderr or '')[-800:]}")
    return r


# --- Bandeaux caption pré-rendus (PIL), cachés par contenu -----------------
_FONTS = {"ar": ["/usr/share/fonts/truetype/noto/NotoSansArabic-Bold.ttf"],
          "fr": ["/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"]}


def _ass_color(c, default=(255, 255, 255, 255)):
    """&HAABBGGRR (ASS) -> (R,G,B,A) PIL."""
    try:
        s = c.replace("&H", "").rjust(8, "0")
        a, b, g, r = (int(s[i:i + 2], 16) for i in (0, 2, 4, 6))
        return (r, g, b, 255 - a)
    except Exception:
        return default


def caption_strip(text, w=1080, h=1920, lang="fr", theme=None):
    """PNG RGBA (w x bande) du caption, depuis le cache ou rendu PIL.
    Retourne (path, strip_h, strip_y). Wrap comme libass (marges ASS :
    gauche 60, droite 140, bas 320, police 56 à 1080 de large)."""
    from PIL import Image, ImageDraw, ImageFont, features
    theme = theme or {}
    scale = w / 1080.0
    strip_h = max(60, round(240 * h / 1920))
    strip_y = h - round(320 * h / 1920) - round(104 * h / 1920)
    key = _key({"v": VERSION, "text": text, "w": w, "h": h, "lang": lang,
                "primary": theme.get("primary"), "back": theme.get("back")})
    d = CACHE / "strips"; d.mkdir(parents=True, exist_ok=True)
    out = d / f"{key}.png"
    if out.exists() and out.stat().st_size > 0:
        return out, strip_h, strip_y
    rtl = lang == "ar"
    if rtl and not features.check("raqm"):
        raise RuntimeError("RAQM absent : caption arabe via filtre ass requis")
    font_path = next((p for p in _FONTS.get(lang, _FONTS["fr"]) if Path(p).exists()), None)
    if not font_path:
        raise RuntimeError(f"police introuvable pour lang={lang}")
    max_w = w - round(60 * scale) - round(140 * scale)
    size = max(14, round(56 * scale))
    while True:
        font = ImageFont.truetype(font_path, size)
        probe_img = ImageDraw.Draw(Image.new("RGBA", (8, 8)))
        kw = {"font": font, **({"direction": "rtl", "language": "ar"} if rtl else {})}
        # wrap glouton par mots (comme libass)
        lines, cur = [], ""
        for word in text.split():
            trial = f"{cur} {word}".strip()
            if probe_img.textbbox((0, 0), trial, **kw)[2] <= max_w or not cur:
                cur = trial
            else:
                lines.append(cur); cur = word
        if cur:
            lines.append(cur)
        widths = [probe_img.textbbox((0, 0), ln, **kw)[2] for ln in lines]
        if max(widths or [0]) <= max_w or size <= 14:
            break
        size -= 4
    im = Image.new("RGBA", (w, strip_h), (0, 0, 0, 0))
    dr = ImageDraw.Draw(im)
    fg = _ass_color(theme.get("primary", "&H00FFFFFF"))
    bg = _ass_color(theme.get("back", "&H80000000"), (0, 0, 0, 128))
    # libass BorderStyle=3 rend le fond quasi opaque malgré l'alpha ASS :
    # on rapproche l'opacité pour garder la même lisibilité.
    bg = (bg[0], bg[1], bg[2], max(bg[3], 200))
    line_h = round(size * 1.25)
    y0 = (strip_h - line_h * len(lines)) // 2
    pad_x, pad_y = round(18 * scale), round(8 * scale)
    for i, ln in enumerate(lines):
        bb = dr.textbbox((0, 0), ln, **kw)
        tw = bb[2] - bb[0]
        x = (w - tw) // 2 - bb[0]
        y = y0 + i * line_h - bb[1]
        dr.rectangle([x + bb[0] - pad_x, y + bb[1] - pad_y,
                      x + bb[2] + pad_x, y + bb[3] + pad_y], fill=bg)
        dr.text((x, y), ln, fill=fg, **kw)
    tmp = out.with_suffix(".tmp.png")
    im.save(tmp); os.replace(tmp, out)
    return out, strip_h, strip_y


# --- Segments ---------------------------------------------------------------
def plan_segments(scenes, fps, total_frames, max_frames=180):
    """Bornes en frames alignées sur les scènes, scènes longues découpées.
    Retourne [{start_frame, frames, scenes:[indices]}] couvrant tout."""
    bounds = {0, total_frames}
    for s in scenes:
        bounds.add(min(total_frames, max(0, round(s["start"] * fps))))
        bounds.add(min(total_frames, max(0, round((s["start"] + s["dur"]) * fps))))
    pts = sorted(bounds)
    segs = []
    for a, b in zip(pts, pts[1:]):
        if b <= a:
            continue
        n = b - a
        chunks = [n] if n <= max_frames else \
            [n // -(-n // max_frames)] * (-(-n // max_frames))
        # répartir le reste sur les premiers chunks
        rest = n - sum(chunks)
        for i in range(rest):
            chunks[i % len(chunks)] += 1
        cur = a
        for c in chunks:
            idx = [i for i, s in enumerate(scenes)
                   if round(s["start"] * fps) < cur + c
                   and round((s["start"] + s["dur"]) * fps) > cur]
            segs.append({"start_frame": cur, "frames": c, "scenes": idx})
            cur += c
    return segs


def _encode_segment(src, seg, strips, fps, threads, encode_args, cache_dir, src_hash):
    """strips: [(png_path, strip_y, local_start_s, local_end_s)] pour ce segment."""
    key = _key({"v": VERSION, "src": src_hash, "start": seg["start_frame"],
                "frames": seg["frames"], "fps": fps, "encode": encode_args,
                "strips": [[file_hash(p), y, round(a, 3), round(b, 3)]
                           for p, y, a, b in strips]})
    out = cache_dir / f"{key}.mp4"
    if out.exists() and out.stat().st_size > 0:
        return out, True
    inputs = ["-ss", f"{seg['start_frame'] / fps:.6f}", "-i", str(src)]
    for p, _y, _a, _b in strips:
        inputs += ["-i", str(p)]  # image unique, eof_action=repeat (pas de -loop)
    if strips:
        # overlay en yuv420 + bandeau yuva420p : format=auto convertissait
        # toute la frame en RGB puis retour (+~20 % CPU mesuré).
        fc, prev = [], "0:v"
        for i, (_p, y, a, b) in enumerate(strips, 1):
            label = f"v{i}"
            enable = f":enable='between(t,{a:.3f},{b:.3f})'" \
                if not (a <= 0 and b >= seg["frames"] / fps) else ""
            fc.append(f"[{i}:v]format=yuva420p[ov{i}]")
            fc.append(f"[{prev}][ov{i}]overlay=0:{y}:format=yuv420"
                      f":eof_action=repeat{enable}[{label}]")
            prev = label
        fc.append(f"[{prev}]format=yuv420p[vout]")
        filt = ["-filter_complex", ";".join(fc), "-map", "[vout]"]
    else:
        filt = ["-vf", "format=yuv420p", "-map", "0:v"]
    tmp = out.with_suffix(".tmp.mp4")
    _run(["ffmpeg", "-v", "error", "-y", *inputs, *filt,
          "-frames:v", str(seg["frames"]), "-an", *encode_args,
          "-threads", str(threads), str(tmp)])
    os.replace(tmp, out)
    return out, False


# --- Audio mezzanine cachée --------------------------------------------------
def _audio_mezzanine(src, src_hash, sfx, duration, cache_dir=None):
    """Mix SFX + loudnorm -14, AAC 192k, caché. sfx: [(path,start_s,gain_db)].
    Retourne (path, hit)."""
    key = _key({"v": VERSION, "src": src_hash, "loudnorm": LOUDNORM,
                "sfx": [[file_hash(p), round(a, 3), g] for p, a, g in sfx]})
    d = cache_dir or (CACHE / "audio"); d.mkdir(parents=True, exist_ok=True)
    out = d / f"{key}.m4a"
    if out.exists() and out.stat().st_size > 0:
        return out, True
    inputs, filt, labels = ["-i", str(src)], [], []
    for i, (p, start, gain) in enumerate(sfx, 1):
        inputs += ["-i", str(p)]
        delay = int(round(start * 1000))
        filt.append(f"[{i}:a]adelay={delay}|{delay},volume={gain}dB[s{i}]")
        labels.append(f"[s{i}]")
    if labels:
        filt.append(f"[0:a]{''.join(labels)}amix=inputs={1 + len(labels)}"
                    f":duration=first:normalize=0,{LOUDNORM},aresample=48000[a]")
    else:
        filt.append(f"[0:a]{LOUDNORM},aresample=48000[a]")
    tmp = out.with_suffix(".tmp.m4a")
    _run(["ffmpeg", "-v", "error", "-y", *inputs, "-filter_complex", ";".join(filt),
          "-map", "[a]", "-c:a", "aac", "-b:a", "192k", "-ar", "48000", str(tmp)])
    os.replace(tmp, out)
    return out, False


# --- Rendu principal ---------------------------------------------------------
def render_captioned(src, scenes, out, lang="fr", theme=None, sfx=(),
                     workers=None, encode_args=None, use_cache=True):
    """Rend src (déjà au format cible) + captions par scène + SFX + loudnorm.
    scenes: [{start,dur,text}] ; sfx: [(path,start_s,gain_db)].
    Retourne dict de stats (segments, hits cache, durée mur)."""
    t0 = time.perf_counter()
    src, out = Path(src), Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    info = _video_info(src)
    fps, w, h = info["fps"], info["w"], info["h"]
    total_frames = round(info["duration"] * fps)
    src_hash = file_hash(src)
    encode_args = encode_args or ENCODE_FAST
    texts = [s.get("text", "") for s in scenes]

    # 5) rien à incruster : copie vidéo, audio refait seulement si besoin
    if not any(texts):
        audio, ahit = (None, False)
        if info["has_audio"] or sfx:
            audio, ahit = _audio_mezzanine(src, src_hash, list(sfx), info["duration"]) \
                if use_cache else (None, False)
        cmd = ["ffmpeg", "-v", "error", "-y", "-i", str(src)]
        if audio:
            cmd += ["-i", str(audio), "-map", "0:v", "-map", "1:a", "-c", "copy"]
        elif info["has_audio"]:
            cmd += ["-map", "0:v", "-map", "0:a", "-c", "copy"]
        else:
            cmd += ["-map", "0:v", "-c:v", "copy", "-an"]
        cmd += ["-movflags", "+faststart", str(out)]
        _run(cmd)
        return {"out": str(out), "mode": "copy", "segments": 0, "segment_hits": 0,
                "audio_hit": ahit, "wall_s": round(time.perf_counter() - t0, 3)}

    strips_by_scene = {}
    for i, s in enumerate(scenes):
        if texts[i]:
            strips_by_scene[i] = caption_strip(texts[i], w, h, lang, theme)
    segs = plan_segments(scenes, fps, total_frames)
    cpu = os.cpu_count() or 2
    # workers=cpu/2 : mesuré aussi rapide que cpu workers sur cette machine
    # (quota 1,5 CPU), moins d'overhead ; SHADOWX_RENDER_WORKERS pour forcer.
    workers = workers or int(os.environ.get("SHADOWX_RENDER_WORKERS", 0)) \
        or max(1, min(len(segs), cpu // 2))
    threads = max(1, cpu // workers)
    seg_dir = CACHE / "segments"; seg_dir.mkdir(parents=True, exist_ok=True)
    if not use_cache:  # bench miss froid : dossier éphémère, rien de réutilisé
        import tempfile
        seg_dir = Path(tempfile.mkdtemp(prefix="sx-seg-"))

    def job(seg):
        strips = []
        seg_start_s = seg["start_frame"] / fps
        seg_end_s = (seg["start_frame"] + seg["frames"]) / fps
        for i in seg["scenes"]:
            if i not in strips_by_scene:
                continue
            png, _sh, sy = strips_by_scene[i]
            a = max(0.0, scenes[i]["start"] - seg_start_s)
            b = min(seg_end_s, scenes[i]["start"] + scenes[i]["dur"]) - seg_start_s
            strips.append((png, sy, a, b))
        return _encode_segment(src, seg, strips, fps, threads, encode_args,
                               seg_dir, src_hash)

    with ThreadPoolExecutor(max_workers=workers) as ex:
        results = list(ex.map(job, segs))  # ordre des segments préservé
    seg_files = [p for p, _ in results]
    seg_hits = sum(1 for _, hit in results if hit)

    audio, ahit = (None, False)
    if info["has_audio"] or sfx:
        aud_dir = None
        if not use_cache:
            import tempfile
            aud_dir = Path(tempfile.mkdtemp(prefix="sx-aud-"))
        audio, ahit = _audio_mezzanine(src, src_hash, list(sfx),
                                       info["duration"], cache_dir=aud_dir)

    lst = seg_dir / f"concat-{_key([str(p) for p in seg_files])[:16]}.txt"
    lst.write_text("".join(f"file '{p.resolve()}'\n" for p in seg_files))
    cmd = ["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(lst)]
    if audio:
        cmd += ["-i", str(audio), "-map", "0:v", "-map", "1:a", "-c", "copy"]
    else:
        cmd += ["-map", "0:v", "-c:v", "copy", "-an"]
    cmd += ["-movflags", "+faststart", str(out)]
    _run(cmd)
    return {"out": str(out), "mode": "segments", "segments": len(segs),
            "segment_hits": seg_hits, "audio_hit": ahit, "workers": workers,
            "threads_per_worker": threads, "frames": total_frames,
            "wall_s": round(time.perf_counter() - t0, 3)}


def blur_bg_filter(w, h, label_in="0:v", label_out="base"):
    """Fond flouté proxy : blur sur /4 puis upscale (au lieu de boxblur
    pleine résolution). Entrée label_in -> fond flou + premier plan centré."""
    pw, ph = max(16, w // 4), max(16, h // 4)
    return (f"[{label_in}]split[a][b];"
            f"[a]scale={pw}:{ph}:force_original_aspect_ratio=increase,"
            f"crop={pw}:{ph},boxblur=7:2,scale={w}:{h}:flags=bilinear,"
            f"eq=brightness=-0.08[bg];"
            f"[b]scale={w}:{h}:force_original_aspect_ratio=decrease[fg];"
            f"[bg][fg]overlay=(W-w)/2:(H-h)/2[{label_out}]")


def export_filter_fast(fmt):
    """Filtres d'export : bicubic (plus rapide que lanczos, écart invisible
    en upscale 607->1080, vérifié SSIM dans RENDU-RAPIDE.md)."""
    if fmt == "16x9":
        return "scale=1920:1080:flags=bicubic,setsar=1,format=yuv420p"
    if fmt == "9x16":
        return ("crop=w=607:h=1080:x='(iw-ow)*(0.5+0.32*sin(t/3.5))':y=0,"
                "scale=1080:1920:flags=bicubic,setsar=1,format=yuv420p")
    if fmt == "1x1":
        return ("crop=1080:1080:(iw-1080)/2:(ih-1080)/2,setsar=1,format=yuv420p")
    raise ValueError(fmt)
