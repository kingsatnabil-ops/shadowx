#!/usr/bin/env python3
"""ShadowX motion-ad template — clean-room, editable, local, 0 EUR.

Inspired by the *method* evaluated in Cinetic v3 (Leonxlnx/cinetic,
MIT, inspected as text on 2026-12-25): brief -> timed script ->
kinetic type/motion -> original score on a beat grid -> measured QC
-> movie + editable source. No Cinetic code, asset, music or text is
copied or executed here; this renderer is original ShadowX code
(Pillow + numpy + ffmpeg only).

Limits that stay explicit in every spec/report:
- Cinetic itself is MIT/free, but Claude Code/Codex tokens are NOT
  included; this template needs neither (local deterministic render).
- External music is blocked unless a clear licence is recorded.
  Default score is synthesized locally (original, no third party).
- Motion design / product explainer only: NOT photorealistic
  characters. Real faces still enter ShadowX once via a GO clip.
"""
import argparse
import json
import math
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent

DEFAULT_SPEC = {
    "template": "shadowx-motion-ad-v1",
    "product": "ShadowX",
    "tagline": "Calculé une fois.",
    "lines": [
        {"at_s": 0.0, "text": "ShadowX"},
        {"at_s": 2.0, "text": "Calculé une fois."},
        {"at_s": 4.5, "text": "Personnalisé pour toi."},
        {"at_s": 7.0, "text": "Cache · QC · Export"},
        {"at_s": 9.5, "text": "Hit cache : 0 génération"},
    ],
    "duration_s": 12.0,
    "width": 1080,
    "height": 1920,
    "fps": 30,
    "bpm": 120,
    "colors": {"bg_top": [18, 24, 64], "bg_bottom": [88, 28, 110],
               "accent": [64, 224, 208], "accent2": [255, 196, 64],
               "text": [255, 255, 255]},
    "music": {"source": "original_synth", "licence": "original ShadowX synth, no third-party recording"},
    "photorealistic_characters": False,
    "agent_tokens_included": False,
}


def validate_spec(spec):
    """Blocking validation. Returns list of error strings (empty = GO)."""
    errors = []
    if not isinstance(spec, dict):
        return ["spec_not_object"]
    dur = spec.get("duration_s", 0)
    if not (6 <= float(dur or 0) <= 30):
        errors.append("duration_out_of_range_6_30s")
    if (spec.get("width"), spec.get("height")) not in (
            (1080, 1920), (1920, 1080)):
        errors.append("format_must_be_1080x1920_or_1920x1080")
    if spec.get("fps") not in (24, 25, 30, 60):
        errors.append("fps_not_supported")
    bpm = float(spec.get("bpm") or 0)
    if not (80 <= bpm <= 160):
        errors.append("bpm_out_of_range")
    lines = spec.get("lines") or []
    if len(lines) < 3:
        errors.append("at_least_3_timed_lines")
    beat = 60.0 / bpm if bpm else 0.5
    last = -1.0
    for line in lines:
        text = str(line.get("text", "")).strip()
        at = float(line.get("at_s", -1))
        if not text or len(text) > 42:
            errors.append(f"line_text_invalid:{text[:20]}")
        if at < last or at >= float(dur or 0):
            errors.append(f"line_time_invalid:{at}")
        # Captions land on the beat grid (ShadowX QC rule, <=0.04 s).
        if abs(at / beat - round(at / beat)) * beat > 0.04:
            errors.append(f"line_off_beat_grid:{at}")
        last = at
    music = spec.get("music") or {}
    if music.get("source") != "original_synth" and not str(
            music.get("licence", "")).strip():
        errors.append("external_music_without_recorded_licence_blocked")
    if spec.get("photorealistic_characters"):
        errors.append("motion_template_cannot_claim_photorealistic_characters")
    return errors


def _font(size, bold=True):
    from PIL import ImageFont
    candidates = [
        "/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf" if bold
        else "/usr/share/fonts/truetype/noto/NotoSans-Regular.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold
        else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    ]
    for path in candidates:
        if Path(path).exists():
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def _ease(x):
    x = max(0.0, min(1.0, x))
    return 1 - (1 - x) ** 3


def _background(spec):
    import numpy as np
    from PIL import Image
    w, h = spec["width"], spec["height"]
    top = np.array(spec["colors"]["bg_top"], dtype=float)
    bot = np.array(spec["colors"]["bg_bottom"], dtype=float)
    grad = np.linspace(0, 1, h)[:, None, None]
    img = (top[None, None, :] * (1 - grad)
           + bot[None, None, :] * grad)
    img = np.repeat(img, w, axis=1).astype("uint8")
    return Image.fromarray(img, "RGB")


def render_frame(spec, bg, t):
    from PIL import ImageDraw
    w, h = spec["width"], spec["height"]
    portrait = h > w
    img = bg.copy()
    d = ImageDraw.Draw(img, "RGBA")
    accent = tuple(spec["colors"]["accent"])
    accent2 = tuple(spec["colors"]["accent2"])
    beat = 60.0 / spec["bpm"]
    pulse = 1 + 0.05 * math.exp(-((t % beat) / 0.09))

    # Moving cache cards: one visual rule carried through every line.
    cx, cy = w // 2, int(h * (0.30 if portrait else 0.42))
    for i in range(5):
        ang = t * 0.55 + i * (2 * math.pi / 5)
        rx = int(w * 0.30 * math.cos(ang))
        ry = int(h * 0.075 * math.sin(ang))
        cw, ch = int(w * 0.20 * pulse), int(h * 0.055 * pulse)
        x0, y0 = cx + rx - cw // 2, cy + ry - ch // 2
        col = accent if i % 2 == 0 else accent2
        d.rounded_rectangle([x0, y0, x0 + cw, y0 + ch], radius=28,
                            fill=col + (215,))
        d.rounded_rectangle([x0 + 18, y0 + 18, x0 + cw - 18, y0 + 34],
                            radius=8, fill=(10, 14, 40, 180))
    # Central mark, always moving slightly (no static tail).
    r = int(w * 0.085 * pulse)
    bob = int(10 * math.sin(t * 2.2))
    d.ellipse([cx - r, cy - r + bob, cx + r, cy + r + bob],
              fill=(255, 255, 255, 255))
    d.ellipse([cx - r // 2, cy - r // 2 + bob,
               cx + r // 2, cy + r // 2 + bob], fill=accent + (255,))

    lines = spec["lines"]
    current = lines[0]
    for line in lines:
        if t >= line["at_s"]:
            current = line
    local = t - current["at_s"]
    enter = _ease(local / 0.45)
    size = int(w * (0.105 if len(current["text"]) <= 12 else 0.072))
    font = _font(size)
    bbox = d.textbbox((0, 0), current["text"], font=font)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    tx = (w - tw) // 2 - bbox[0]
    ty = int(h * (0.58 if portrait else 0.68)) - th // 2 \
        + int((1 - enter) * 70)
    alpha = int(255 * enter)
    d.text((tx + 4, ty + 5), current["text"], font=font,
           fill=(0, 0, 0, int(alpha * 0.45)))
    d.text((tx, ty), current["text"], font=font,
           fill=tuple(spec["colors"]["text"]) + (alpha,))
    # Accent rule grows on the beat under the line.
    rule_w = int(tw * enter)
    ry = ty + th + int(h * 0.025)
    d.rounded_rectangle([(w - rule_w) // 2, ry, (w + rule_w) // 2,
                         ry + 12], radius=6, fill=accent2 + (alpha,))
    # Beat dots + progress: readable on mute, motion to the last frame.
    for i in range(4):
        on = int(t / beat) % 4 == i
        x = cx + (i - 1.5) * int(w * 0.07)
        rr = int(w * (0.016 if on else 0.010))
        y = int(h * 0.88)
        d.ellipse([x - rr, y - rr, x + rr, y + rr],
                  fill=(accent if on else (255, 255, 255)) + (230,))
    prog = t / spec["duration_s"]
    d.rectangle([0, h - 14, int(w * prog), h], fill=accent + (255,))
    return img


def synth_score(spec, wav_path):
    """Original local score: pad + kick + pluck on the beat grid."""
    import numpy as np
    sr = 48000
    dur = float(spec["duration_s"])
    n = int(sr * dur)
    t = np.arange(n) / sr
    audio = np.zeros((n, 2), dtype=float)
    chords = [(220.0, 261.63, 329.63), (174.61, 220.0, 261.63),
              (196.0, 246.94, 293.66), (164.81, 196.0, 246.94)]
    bar = 4 * 60.0 / spec["bpm"]
    for start in np.arange(0, dur, bar):
        chord = chords[int(start / bar) % len(chords)]
        seg = (t >= start) & (t < min(start + bar, dur))
        env = np.minimum(1, (t[seg] - start) / 0.25) * np.exp(
            -(t[seg] - start) / (bar * 0.9))
        wave = sum(np.sin(2 * np.pi * f * t[seg]) for f in chord) / 3
        audio[seg, 0] += 0.16 * env * wave
        audio[seg, 1] += 0.16 * env * wave
    beat = 60.0 / spec["bpm"]
    notes = [440.0, 523.25, 659.25, 587.33, 523.25, 440.0, 392.0, 440.0]
    for i, start in enumerate(np.arange(0, dur, beat)):
        seg = (t >= start) & (t < min(start + beat, dur))
        local = t[seg] - start
        kick = np.sin(2 * np.pi * (120 - 55 * local / beat) * local) \
            * np.exp(-local / 0.09)
        pluck = np.sin(2 * np.pi * notes[i % len(notes)] * local) \
            * np.exp(-local / 0.22)
        audio[seg, 0] += 0.30 * kick + 0.13 * pluck
        audio[seg, 1] += 0.30 * kick + 0.13 * pluck
    fade = min(int(sr * 0.4), n)
    audio[-fade:] *= np.linspace(1, 0.25, fade)[:, None]
    audio = np.clip(audio, -0.92, 0.92)
    pcm = (audio * 32767).astype("<i2")
    import wave
    with wave.open(str(wav_path), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())
    return wav_path


def render(spec, out_mp4):
    errors = validate_spec(spec)
    if errors:
        raise ValueError("spec blocked: " + ", ".join(errors))
    out_mp4 = Path(out_mp4)
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    wav = out_mp4.with_suffix(".score.wav")
    synth_score(spec, wav)
    bg = _background(spec)
    frames = int(spec["duration_s"] * spec["fps"])
    raw = out_mp4.with_suffix(".raw.mp4")
    cmd = ["ffmpeg", "-y", "-v", "error", "-f", "rawvideo",
           "-pix_fmt", "rgb24", "-s",
           f"{spec['width']}x{spec['height']}", "-r", str(spec["fps"]),
           "-i", "-", "-i", str(wav), "-c:v", "libx264",
           "-pix_fmt", "yuv420p", "-crf", "18", "-preset", "medium",
           "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
           "-shortest", str(raw)]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    try:
        for i in range(frames):
            frame = render_frame(spec, bg, i / spec["fps"])
            proc.stdin.write(frame.tobytes())
    finally:
        proc.stdin.close()
    if proc.wait() != 0:
        raise RuntimeError("ffmpeg render failed")
    # Two-pass loudnorm to ShadowX target -14 LUFS / TP <= -1.5.
    probe = subprocess.run(
        ["ffmpeg", "-hide_banner", "-i", str(raw), "-vn", "-af",
         "loudnorm=I=-14:TP=-2:LRA=11:print_format=json",
         "-f", "null", "-"], capture_output=True, text=True)
    import re
    match = re.search(r"\{\s*\"input_i\".*?\}", probe.stderr, re.S)
    if not match:
        raise RuntimeError("loudnorm measure failed")
    m = json.loads(match.group(0))
    filt = (f"loudnorm=I=-14:TP=-2:LRA=11:"
            f"measured_I={m['input_i']}:measured_TP={m['input_tp']}:"
            f"measured_LRA={m['input_lra']}:"
            f"measured_thresh={m['input_thresh']}:"
            f"offset={m['target_offset']}:linear=true")
    done = subprocess.run(
        ["ffmpeg", "-y", "-v", "error", "-i", str(raw), "-c:v", "copy",
         "-af", filt, "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
         str(out_mp4)], capture_output=True, text=True)
    if done.returncode != 0:
        raise RuntimeError("loudnorm apply failed: " + done.stderr[:300])
    raw.unlink(missing_ok=True)
    return out_mp4


def main(argv=None):
    ap = argparse.ArgumentParser(description="ShadowX motion-ad template")
    ap.add_argument("--spec", help="JSON spec (default: ShadowX demo)")
    ap.add_argument("--out", default=str(
        ROOT / "exports" / "cinetic-shadowx-demo"
        / "shadowx-motion-ad-9x16.mp4"))
    a = ap.parse_args(argv)
    spec = (json.loads(Path(a.spec).read_text(encoding="utf-8"))
            if a.spec else dict(DEFAULT_SPEC))
    errors = validate_spec(spec)
    if errors:
        print(json.dumps({"verdict": "NO-GO", "errors": errors},
                         ensure_ascii=False))
        return 1
    out = render(spec, a.out)
    sys.path.insert(0, str(ROOT))
    from shadowx_qc_video import audit_file
    report = {"spec": spec, "cuts_s": [l["at_s"] for l in spec["lines"]],
              "captions": spec["lines"], "bpm": spec["bpm"],
              "impact_offset_s": 0.0}
    rapport = Path(a.out).with_name("rapport.json")
    rapport.write_text(json.dumps(report, ensure_ascii=False, indent=2),
                       encoding="utf-8")
    qc = audit_file(out, rapport)
    qc_path = Path(a.out).with_name("qc-video.json")
    qc_path.write_text(json.dumps(qc, ensure_ascii=False, indent=2),
                       encoding="utf-8")
    print(json.dumps({"file": str(out), "qc": qc["verdict"],
                      "counts": qc["counts"],
                      "measured": qc["measured"]},
                     ensure_ascii=False, indent=2))
    return 0 if qc["verdict"] == "GO" else 1


if __name__ == "__main__":
    raise SystemExit(main())
