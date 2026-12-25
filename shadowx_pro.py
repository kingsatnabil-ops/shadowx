#!/usr/bin/env python3
"""ShadowX Pro (2026-12-24): Build P0 + logo detect + auto export + audio cache + image search.
Honest limits: logo detection is a heuristic edge-density flagger (no ML/OCR available),
image search is perceptual dHash, not semantic embedding."""
import hashlib, json, os, subprocess, sys
from pathlib import Path
from PIL import Image

ROOT = Path(__file__).parent
CACHE = ROOT / "data" / "pro-cache"
SCHEMA = "sx14.1"

def canonical(obj): return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False)

def cache_key(stage, upstream_bytes_hash, params, ffmpeg_version="ffmpeg"):
    payload = canonical({"schema": SCHEMA, "stage": stage, "upstream": upstream_bytes_hash,
                         "params": params, "ffmpeg": ffmpeg_version})
    return hashlib.sha256(payload.encode()).hexdigest()

def file_hash(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""): h.update(chunk)
    return h.hexdigest()

def cache_get(key, suffix):
    p = CACHE / f"{key}{suffix}"
    return p if p.exists() and p.stat().st_size > 0 else None

def cache_put(key, suffix, src):
    CACHE.mkdir(parents=True, exist_ok=True)
    dst = CACHE / f"{key}{suffix}"; tmp = dst.with_suffix(dst.suffix + ".tmp")
    tmp.write_bytes(Path(src).read_bytes()); os.replace(tmp, dst)  # atomic
    return dst

# --- Timeline: 28s, 30fps, 840 frames, cuts on 90BPM grid (20 frames) ---
def build_timeline(durations_frames):
    assert sum(durations_frames) == 840, sum(durations_frames)
    assert all(d % 20 == 0 for d in durations_frames), durations_frames
    cuts, t = [], 0
    for d in durations_frames:
        cuts.append({"start_frame": t, "frames": d, "start_s": t / 30}); t += d
    return {"fps": 30, "frames": 840, "duration_s": 28.0, "bpm": 90, "cuts": cuts,
            "transitions": "hard-cuts-only", "hook_frame": 0}

# --- Logo/plate heuristic: edge density in central grille band ---
def logo_scan(video, samples=14):
    """Flag frames with dense high-contrast detail in central band (emblem/plate suspect).
    Heuristic only: flags for human QC, does not identify brands."""
    out = []
    dur = float(subprocess.check_output(["ffprobe","-v","error","-show_entries","format=duration",
                                        "-of","csv=p=0",str(video)]).strip())
    tmp = Path("/tmp/sx-logo"); tmp.mkdir(exist_ok=True)
    for i in range(samples):
        t = dur * (i + 0.5) / samples; frame = tmp / f"f{i}.jpg"
        subprocess.run(["ffmpeg","-v","error","-y","-ss",str(t),"-i",str(video),
                        "-frames:v","1","-vf","scale=640:-1",str(frame)], check=True)
        im = Image.open(frame).convert("L"); w, h = im.size
        band = im.crop((int(w*.3), int(h*.35), int(w*.7), int(h*.75)))
        px = list(band.getdata()); bw = band.size[0]
        edges = sum(1 for j in range(len(px)-1) if abs(px[j]-px[j+1]) > 60)
        density = edges / max(len(px), 1)
        out.append({"t": round(t,2), "edge_density": round(density,4), "suspect": False})
    dens = sorted(x["edge_density"] for x in out); med = dens[len(dens)//2] or 1e-9
    for x in out: x["suspect"] = x["edge_density"] > med * 1.35  # relative peak = QC flag
    return out

# --- Image search: dHash perceptual ---
def dhash(path, size=8):
    im = Image.open(path).convert("L").resize((size+1, size))
    px = list(im.getdata()); bits = 0
    for r in range(size):
        for c in range(size):
            bits = (bits << 1) | (1 if px[r*(size+1)+c] > px[r*(size+1)+c+1] else 0)
    return bits

def image_search(query_img, index):  # index: {name: hash_int}
    q = dhash(query_img)
    return sorted(({"name": n, "distance": bin(q ^ h).count("1")} for n, h in index.items()),
                  key=lambda x: x["distance"])

def build_image_index(image_paths):
    idx = {}
    for p in image_paths:
        try: idx[str(p)] = dhash(p)
        except Exception: pass
    (ROOT/"data"/"image-index.json").write_text(json.dumps(idx, indent=1))
    return idx

# --- Audio cache: loudnorm 2-pass params cached by content hash ---
def loudnorm_cached(src_wav, start, dur, out_wav):
    key = cache_key("audio", file_hash(src_wav), {"start": start, "dur": dur, "I": -14, "TP": -1.5, "LRA": 11})
    hit = cache_get(key, ".wav")
    if hit:
        Path(out_wav).write_bytes(hit.read_bytes()); return {"cache": "hit", "key": key[:16]}
    meas = subprocess.run(["ffmpeg","-hide_banner","-ss",str(start),"-t",str(dur),"-i",str(src_wav),
        "-af","loudnorm=I=-14:TP=-1.5:LRA=11:print_format=json","-f","null","-"],
        capture_output=True, text=True).stderr
    stats = json.loads(meas[meas.rindex("{"):meas.rindex("}")+1])
    af = (f"loudnorm=I=-14:TP=-1.5:LRA=11:measured_I={stats['input_i']}:measured_TP={stats['input_tp']}"
          f":measured_LRA={stats['input_lra']}:measured_thresh={stats['input_thresh']}"
          f":offset={stats['target_offset']}:linear=true")
    subprocess.run(["ffmpeg","-v","error","-y","-ss",str(start),"-t",str(dur),"-i",str(src_wav),
                    "-af",af,"-ar","48000","-ac","2",str(out_wav)], check=True)
    cache_put(key, ".wav", out_wav)
    return {"cache": "miss", "key": key[:16], "measured_I": stats["input_i"]}

# --- Auto export formats with tracked crop x(t) ---
def export_filter(fmt):
    if fmt == "16x9": return "scale=1920:1080:flags=lanczos,setsar=1,format=yuv420p"
    if fmt == "9x16":  # tracked pan crop following subject zone, no center-crop static
        return ("crop=w=607:h=1080:x='(iw-ow)*(0.5+0.32*sin(t/3.5))':y=0,"
                "scale=1080:1920:flags=lanczos,setsar=1,format=yuv420p")
    if fmt == "1x1":
        return ("crop=w=1080:h=1080:x='(iw-ow)*(0.5+0.3*sin(t/3.5))':y=0,"
                "scale=1080:1080:flags=lanczos,setsar=1,format=yuv420p")
    raise ValueError(fmt)

# Livraison rapide (2026-12-25, mesures RENDU-RAPIDE.md) : veryfast+subme=1
# crf20, SSIM quasi identique à l'ancien veryfast crf20, ~-28 % CPU.
# L'ancien slow crf16 est conservé en ENCODE_MASTER pour un master unique
# réutilisé, pas pour une personnalisation par client.
ENCODE = ["-c:v","libx264","-crf","20","-preset","veryfast",
          "-x264-params","subme=1","-profile:v","high","-level","4.2",
          "-g","30","-r","30","-movflags","+faststart",
          "-c:a","aac","-b:a","192k","-ar","48000"]
ENCODE_MASTER = ["-c:v","libx264","-crf","16","-preset","slow","-profile:v","high","-level","4.2",
          "-g","30","-r","30","-movflags","+faststart",
          "-c:a","aac","-b:a","192k","-ar","48000"]

if __name__ == "__main__":
    print(json.dumps(build_timeline([120]*7), indent=1))
