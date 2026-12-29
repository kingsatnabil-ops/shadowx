#!/usr/bin/env python3
"""ShadowX humain pro LOCAL (29 déc. 2026, retour Nabil « très basique »).

Le moteur pictural CPU dessine des formes : il respecte les paramètres
(plage/conduite/vertical) mais ne fabrique ni humain ni voiture
crédibles. Ce module est le niveau supérieur local, 0 € :

1. image-clé NOUVELLE générée localement (DreamShaper 8 LCM via
   stable-diffusion.cpp CPU, shadowx_image_voix_locale) avec prompt
   photographique et négatif anti-défauts (mains, anatomie, cartoon,
   logo/plaque, téléphone, voiture sur sable) ;
2. animation caméra cinéma de cette image (poussée lente + panoramique,
   étalonnage chaud, grain, vignette) étiquetée honnêtement
   « image locale animée », jamais clip natif ni photoréaliste L3 ;
3. musique synthétisée locale + loudnorm mesuré, QC ffprobe/frames.

Le vrai clip photoréaliste en mouvement reste L3 (Gemini/Flow/Kaggle).
Ici : humain crédible à l'image, mouvement caméra seulement.
"""
import argparse
import hashlib
import json
import math
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
from PIL import Image, ImageEnhance, ImageFilter

ROOT = Path(__file__).resolve().parent
FPS = 24

# Plan large d'abord : un prompt centré femme donne un portrait
# serré sans volant ni route (mesuré seed 29421, 29 déc. 2026).
PROMPT_CONDUITE_PLAGE = (
    "wide cinematic photograph of a black luxury convertible sports "
    "car driving on a coastal asphalt road beside a tropical beach "
    "at golden sunset, entire car visible in frame, elegant woman "
    "driver with long dark hair sitting in the car, both hands on "
    "the steering wheel, seatbelt fastened, looking at the road, "
    "palm trees, turquoise ocean and white sand behind, people on "
    "the beach in the far background, photorealistic, sharp focus, "
    "natural light")

NEGATIVE_HUMAIN = (
    "worst quality, low quality, blurry, deformed, distorted, bad "
    "anatomy, deformed hands, extra fingers, missing fingers, extra "
    "limbs, distorted face, cartoon, illustration, painting, drawing, "
    "text, watermark, logo, license plate, sunglasses, phone in hand, "
    "car on sand, duplicate person, two drivers, closed eyes")


def generate_keyframe(out, seed=29421, width=320, height=576, steps=6,
                      prompt=PROMPT_CONDUITE_PLAGE):
    """Image-clé humaine locale. Échec = erreur explicite, pas de repli
    silencieux vers le dessin pictural."""
    import shadowx_image_voix_locale as image_locale
    return image_locale.generate_image(
        prompt, out, seed=seed, width=width, height=height, steps=steps,
        negative=NEGATIVE_HUMAIN)


def _grade(frame, t, duration):
    """Étalonnage chaud léger + vignette + grain cinéma."""
    img = ImageEnhance.Color(frame).enhance(1.08)
    img = ImageEnhance.Contrast(img).enhance(1.05)
    img = ImageEnhance.Brightness(img).enhance(1.14)
    arr = np.asarray(img).astype(np.float32)
    arr = arr + (255 - arr) * (arr / 255) * 0.10  # relever les ombres
    arr[..., 0] *= 1.04
    arr[..., 2] *= 0.96
    h, w = arr.shape[:2]
    if _grade._vig is None or _grade._vig.shape != (h, w):
        yy, xx = np.mgrid[0:h, 0:w]
        dist = np.sqrt(((xx - w / 2) / (w * 0.72)) ** 2
                       + ((yy - h / 2) / (h * 0.72)) ** 2)
        _grade._vig = 1 - 0.22 * np.clip(dist - 0.55, 0, 1) ** 2
    arr *= _grade._vig[..., None]
    rng = np.random.default_rng(int(t * FPS) + 7)
    arr += rng.normal(0, 2.2, arr.shape[:2])[..., None]
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))


_grade._vig = None


def animate_keyframe(image_path, out, duration=6.0, width=720,
                     height=1280, seed=29421):
    """Image-clé -> MP4 vertical caméra cinéma + musique locale."""
    import shadowx_new_video as nv
    src = Image.open(image_path).convert("RGB")
    # suréchantillonner pour une poussée nette, jamais un zoom flou
    scale = max(width * 1.25 / src.width, height * 1.25 / src.height)
    big = src.resize((int(src.width * scale) + 2,
                      int(src.height * scale) + 2), Image.LANCZOS)
    big = big.filter(ImageFilter.UnsharpMask(radius=2, percent=65,
                                             threshold=2))
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    spec = {"action": "conduite", "location": "plage",
            "spec_hash": hashlib.sha256(
                f"humain-pro-{seed}".encode()).hexdigest()}
    wav = out.with_suffix(".wav")
    nv.synth_audio(spec, duration, wav)
    gain_db = nv._loudness_gain_db(wav)
    frames = int(duration * FPS)
    cmd = ["ffmpeg", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
           "-s", f"{width}x{height}", "-r", str(FPS), "-i", "-",
           "-i", str(wav), "-c:v", "libx264", "-preset", "medium",
           "-crf", "17", "-pix_fmt", "yuv420p", "-r", str(FPS),
           "-af", f"volume={gain_db:.2f}dB,"
                  "alimiter=limit=0.70:level=false",
           "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
           "-t", str(duration), "-movflags", "+faststart", str(out)]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE,
                            stdout=subprocess.DEVNULL,
                            stderr=subprocess.DEVNULL)
    first = mid = None
    try:
        for i in range(frames):
            p = i / max(1, frames - 1)
            ease = p * p * (3 - 2 * p)
            zoom = 1.0 + 0.09 * ease          # poussée lente
            cw, ch = int(width / zoom), int(height / zoom)
            # recadrage dans l'image suréchantillonnée, panoramique doux
            bw = int(cw * big.width / width)
            bh = int(ch * big.height / height)
            bw, bh = min(bw, big.width), min(bh, big.height)
            x = int((big.width - bw) * (0.35 + 0.30 * ease))
            y = int((big.height - bh) * (0.30 + 0.25 * ease))
            frame = big.crop((x, y, x + bw, y + bh)).resize(
                (width, height), Image.LANCZOS)
            frame = _grade(frame, i / FPS, duration)
            if i == 0:
                first = frame.copy()
            if i == frames // 2:
                mid = frame.copy()
            proc.stdin.write(frame.tobytes())
    finally:
        proc.stdin.close()
    proc.wait()
    wav.unlink(missing_ok=True)
    if proc.returncode != 0 or not out.is_file():
        raise RuntimeError("rendu ffmpeg humain-pro échoué")
    qc = nv._qc(out, first, mid, duration,
                {"width": width, "height": height, "format": "9:16",
                 "location": "plage", "action": "conduite"})
    return {"ok": qc["ok"], "path": str(out), "qc": qc,
            "sha256": hashlib.sha256(out.read_bytes()).hexdigest(),
            "bytes": out.stat().st_size,
            "nature": "image humaine générée localement (DreamShaper "
                      "LCM CPU) animée caméra cinéma; pas un clip "
                      "photoréaliste natif (L3 Gemini/Flow/Kaggle)",
            "paid": False, "published": False}


def doctor():
    import shadowx_image_voix_locale as image_locale
    d = image_locale.doctor()
    return {"ok": True, "engine": "shadowx-humain-pro-local",
            "image_locale": d["image_locale"],
            "label": "humain crédible à l'image, mouvement caméra; "
                     "clip photoréaliste = L3",
            "paid": False, "published": False}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("action", choices=["doctor", "keyframe", "video"])
    ap.add_argument("--seed", type=int, default=29421)
    ap.add_argument("--image", default=None)
    ap.add_argument("--out", default=None)
    ap.add_argument("--duration", type=float, default=6.0)
    a = ap.parse_args(argv)
    t0 = time.time()
    if a.action == "doctor":
        res = doctor()
    elif a.action == "keyframe":
        res = generate_keyframe(
            a.out or ROOT / "exports/humain-pro/keyframe.png", a.seed)
    else:
        image = a.image
        if not image:
            image = str(ROOT / "exports/humain-pro"
                        / f"keyframe-seed{a.seed}.png")
            generate_keyframe(image, a.seed)
        res = animate_keyframe(
            image,
            a.out or ROOT / "exports/humain-pro"
            / f"conduite-plage-humain-pro-seed{a.seed}.mp4",
            duration=a.duration, seed=a.seed)
    res["seconds"] = round(time.time() - t0, 1)
    print(json.dumps(res, ensure_ascii=False, indent=1))
    return 0 if res.get("ok", True) else 2


if __name__ == "__main__":
    sys.exit(main())
