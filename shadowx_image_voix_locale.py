#!/usr/bin/env python3
"""ShadowX image + voix LOCALES (CPU, 0 €, aucun service en ligne).

Ajouté le 28 déc. 2026 sur ordre Nabil (« Oui » à image locale +
voix locale), suite GITHUB-AIDE-SHADOWX.md :
- Image : stable-diffusion.cpp (MIT) compilé CPU sous
  tools/image-locale/, modèle GGUF quantifié local. Une image
  NOUVELLE par chapitre (prompt + seed), QC nouveauté dHash du
  documentaire ensuite. Étiquette honnête : image générée locale
  animée (caméra), pas un clip vidéo natif, pas Gemini.
- Voix : Piper (programme séparé, GPL-3.0 moteur ; licence de la
  voix dans son MODEL_CARD) sous tools/voix-locale/, voix FR locale.
  Narration documentaire = voix synthétique locale étiquetée,
  jamais clonage, jamais voix d'un personnage cache.

Aucun téléchargement ici : ce module ne fait que découvrir les
outils déjà installés localement et les appeler. Absent = doctor
le dit honnêtement, rien n'est promis.

Usage :
  python3 shadowx_image_voix_locale.py doctor
  python3 shadowx_image_voix_locale.py voix "Texte." --out /tmp/v.wav
  python3 shadowx_image_voix_locale.py image "prompt" --seed 1 --out /tmp/i.png
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
TOOLS = ROOT / "tools"
IMAGE_DIR = TOOLS / "image-locale"
VOIX_DIR = TOOLS / "voix-locale"

NEGATIVE_DEFAULT = ("worst quality, low quality, blurry, deformed, "
                    "distorted, bad anatomy, deformed hands, extra "
                    "fingers, extra limbs, distorted face, cartoon, "
                    "painting, illustration, text, watermark, logo, "
                    "modern clothes, oversaturated, orange blobs")

# Réglages pro SD1.5 (28 déc. 2026, retour Nabil « Réglé ça » sur
# l'image test faible : masses oranges, aucun ouvrier). Causes :
# modèle de base + sampler euler_a par défaut + prompt trop chargé.
# Correctifs mesurés : DPM++ 2M + Karras (convergence propre),
# 28 steps, CFG 7.5, prompt renforcé qualité, négatif fort,
# format 640x384 (multiple de 64, proche natif SD1.5).
QUALITY_SUFFIX = (", highly detailed, sharp focus, natural light, "
                  "documentary photography")


def model_preset(model_name):
    """Réglages selon le modèle installé (LCM distillé != SD1.5)."""
    name = (model_name or "").lower()
    if "lcm" in name:
        # Modèle distillé LCM : peu de steps, CFG bas, sinon brûlé.
        return dict(sampler="lcm", scheduler="lcm", steps=8,
                    cfg_scale=2.0)
    return dict(sampler="dpm++2m", scheduler="karras", steps=28,
                cfg_scale=7.5)


def enhance_prompt(prompt):
    p = prompt.strip().rstrip(",")
    if "highly detailed" not in p.lower():
        p += QUALITY_SUFFIX
    return p


def _first(patterns, base):
    for pat in patterns:
        hits = sorted(base.glob(pat)) if base.exists() else []
        hits = [h for h in hits if h.is_file()]
        if hits:
            return hits[0]
    return None


def find_image_engine():
    """(binaire sd-cli, modèle) installés localement, sinon (None, None)."""
    env_bin = os.environ.get("SHADOWX_SD_CLI")
    env_model = os.environ.get("SHADOWX_SD_MODEL")
    binary = Path(env_bin) if env_bin else _first(
        ["sd-cli", "build/bin/sd-cli", "stable-diffusion.cpp/build/bin/sd-cli",
         "**/sd-cli"], IMAGE_DIR)
    if binary is None and shutil.which("sd-cli"):
        binary = Path(shutil.which("sd-cli"))
    model = Path(env_model) if env_model else _first(
        ["*.gguf", "models/*.gguf", "**/*.gguf",
         "*.safetensors", "models/*.safetensors"], IMAGE_DIR)
    return binary, model


def find_voice_engine():
    """(binaire piper, modèle voix .onnx) locaux, sinon (None, None)."""
    env_bin = os.environ.get("SHADOWX_PIPER")
    env_model = os.environ.get("SHADOWX_PIPER_VOICE")
    binary = Path(env_bin) if env_bin else _first(
        ["venv/bin/piper", ".venv/bin/piper", "bin/piper", "**/bin/piper"],
        VOIX_DIR)
    if binary is None and shutil.which("piper"):
        binary = Path(shutil.which("piper"))
    model = Path(env_model) if env_model else _first(
        ["*.onnx", "voices/*.onnx", "**/*.onnx"], VOIX_DIR)
    return binary, model


def doctor():
    sd_bin, sd_model = find_image_engine()
    piper_bin, voice = find_voice_engine()
    return dict(
        ok=True,
        image_locale=dict(
            available=bool(sd_bin and sd_model),
            engine="stable-diffusion.cpp CPU (MIT)" if sd_bin else None,
            binary=str(sd_bin) if sd_bin else None,
            model=str(sd_model) if sd_model else None,
            model_size=(sd_model.stat().st_size
                        if sd_model and sd_model.exists() else None),
            label="image générée locale animée, pas clip natif"),
        voix_locale=dict(
            available=bool(piper_bin and voice),
            engine="Piper CPU (programme séparé)" if piper_bin else None,
            binary=str(piper_bin) if piper_bin else None,
            voice=str(voice) if voice else None,
            label="voix synthétique locale, jamais clonage"),
        paid=False, published=False, needs_network=False)


def synth_voice(text, out, length_scale=1.1):
    """Texte FR -> WAV local via Piper. Refus explicite si absent."""
    binary, voice = find_voice_engine()
    if not binary or not voice:
        raise RuntimeError(
            "voix locale absente: installer Piper + voix FR sous "
            f"{VOIX_DIR} (voir IMAGE-VOIX-LOCALE.md)")
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    # débit documentaire : 1.1 par défaut (mesuré ~190 mots/min à 1.0)
    cmd = [str(binary), "-m", str(voice), "-f", str(out),
           "--length-scale", str(length_scale),
           "--sentence-silence", "0.35"]
    proc = subprocess.run(cmd, input=text.encode("utf-8"),
                          capture_output=True)
    if proc.returncode != 0 or not out.exists() or out.stat().st_size == 0:
        raise RuntimeError(
            "échec Piper: " + proc.stderr.decode("utf-8", "replace")[-500:])
    return dict(ok=True, file=str(out), size=out.stat().st_size,
                seconds=round(time.time() - t0, 2),
                engine="piper-local", voice=voice.name)


def generate_image(prompt, out, seed=1, width=640, height=384,
                   steps=None, cfg_scale=None,
                   negative=NEGATIVE_DEFAULT, threads=4,
                   sampler=None, scheduler=None):
    """Prompt -> image NOUVELLE locale via stable-diffusion.cpp CPU.

    steps/cfg/sampler/scheduler à None = preset du modèle installé
    (SD1.5 : dpm++2m+karras 28 steps CFG 7.5 ; LCM : 8 steps CFG 2).
    """
    binary, model = find_image_engine()
    if not binary or not model:
        raise RuntimeError(
            "image locale absente: compiler stable-diffusion.cpp + "
            f"modèle GGUF sous {IMAGE_DIR} (voir IMAGE-VOIX-LOCALE.md)")
    preset = model_preset(model.name)
    steps = preset["steps"] if steps is None else steps
    cfg_scale = preset["cfg_scale"] if cfg_scale is None else cfg_scale
    sampler = sampler or preset["sampler"]
    scheduler = scheduler or preset["scheduler"]
    prompt = enhance_prompt(prompt)
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    cmd = [str(binary), "-m", str(model), "-p", prompt,
           "-n", negative, "-W", str(width), "-H", str(height),
           "--steps", str(steps), "--cfg-scale", str(cfg_scale),
           "--sampling-method", sampler, "--scheduler", scheduler,
           "--seed", str(seed), "-t", str(threads), "-o", str(out)]
    if model.suffix == ".safetensors":
        # VAE en tuiles pour tenir en RAM. Type f16 : le chemin
        # quantifié q8_0/q4_0 du binaire compilé meurt en
        # « Illegal instruction » sur le CPU actuel (mesuré
        # 29 déc. 2026, exit 132 avant sampling), f16 passe
        # (256x256, 1 step, 90 s). Plus lent, mais il génère.
        cmd += ["--type", "f16", "--vae-tiling"]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0 or not out.exists() or out.stat().st_size == 0:
        raise RuntimeError(
            "échec stable-diffusion.cpp: " + (proc.stderr or "")[-500:])
    return dict(ok=True, file=str(out), size=out.stat().st_size,
                seconds=round(time.time() - t0, 2), seed=seed,
                width=width, height=height, steps=steps,
                cfg_scale=cfg_scale, sampler=sampler,
                scheduler=scheduler, prompt=prompt,
                engine="stable-diffusion.cpp-cpu", model=model.name,
                label="image générée locale, pas clip natif")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("action", choices=["doctor", "voix", "image"])
    ap.add_argument("text", nargs="?", default="")
    ap.add_argument("--out", default=None)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--width", type=int, default=640)
    ap.add_argument("--height", type=int, default=384)
    ap.add_argument("--steps", type=int, default=None,
                    help="défaut : preset du modèle (SD1.5 28, LCM 8)")
    args = ap.parse_args(argv)
    try:
        if args.action == "doctor":
            res = doctor()
        elif args.action == "voix":
            res = synth_voice(args.text, args.out or "/tmp/shadowx-voix.wav")
        else:
            res = generate_image(args.text, args.out or "/tmp/shadowx-image.png",
                                 seed=args.seed, width=args.width,
                                 height=args.height, steps=args.steps)
    except RuntimeError as e:
        print(json.dumps(dict(ok=False, error=str(e)), ensure_ascii=False))
        return 1
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
