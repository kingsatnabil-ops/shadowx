#!/usr/bin/env python3
"""ShadowX régénération depuis cache (26 déc. 2026, ordre Nabil).

« Il faut que shadowx soit capable de faire la régénération de
lui-même avec son ancien cache » — après rejet du montage famille
égyptienne + Kardouch (« c'est la même vidéo, pas montage, pas
comme demandé de régénérer »).

RÈGLES PERMANENTES (26 déc. 2026, rejets Nabil successifs) :
montage != régénération ET compositing/segmentation != génération
(« Même la génération n'a rien fait », « C'est pas logique ça » :
Kardouch géant debout derrière la table, échelle/regards/dialogue
incohérents). `classify()` refuse les étiquettes « generation » /
« regeneration » sans modèle génératif réel prouvé : modèle nommé
+ poids, pixels NOUVEAUX synthétisés, identité depuis référence
cache, pose nouvelle générée (assis, échelle famille), QC logique
scène (pose/échelle/regard/dialogue question->réponse->réaction).
Segmentation + composite + re-éclairage + caméra + dialogue cache
= « composite », jamais génération.

Pipeline local 0 € : segmentation u2net_human_seg (rembg/onnx,
optionnel), compositing PIL/numpy, avant-plan table du décor
ré-appliqué (occlusion = illusion assis), push-in caméra, grain
unificateur, audio voix cache + loudnorm mesuré, QC mesuré
shadowx_qc_video. Limite honnête : ce n'est pas un modèle vidéo
diffusif ; la pose du personnage vient du cache (debout -> cadré
taille-haut derrière la table), pas de nouvelle pose inventée,
pas de lip-sync sur des mots absents du cache.
"""
import json, subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent
COMPOSITE_PROOFS = ("character_extracted", "new_decor_composite",
                    "relight", "new_camera", "new_dialogue")
REGEN_PROOFS = COMPOSITE_PROOFS  # compat, ne prouve PAS génération
GENERATION_PROOFS = ("generative_model", "synthesized_new_pixels",
                     "identity_from_cache_reference",
                     "new_pose_generated", "scene_logic_qc")
# Évaluation locale 26 déc. 2026 : machine 4 CPU, 7,8 Go RAM,
# aucun GPU (nvidia-smi absent), ni torch ni diffusers installés ;
# VPS Contabo 4 vCPU / 8 Go RAM, aucun GPU. Wan 2.2 TI2V-5B int8
# prouvé seulement sur Colab T4 16 Go VRAM (~15 min, 832x480,
# 5,04 s) : pas de génération pro locale depuis cache = NO-GO.
LOCAL_GENERATION = {"verdict": "NO-GO", "gpu": None, "cpu": 4,
                    "ram_gb": 7.8, "torch": False, "diffusers": False,
                    "vps_gpu": None, "wan_requires": "T4 16 Go VRAM"}


def classify(plan):
    """Montage, composite ou vraie génération ? Étiquette prouvée."""
    composite = {k: bool(plan.get(k)) for k in COMPOSITE_PROOFS}
    generation = {k: bool(plan.get(k)) for k in GENERATION_PROOFS}
    missing_gen = [k for k, v in generation.items() if not v]
    is_generation = not missing_gen
    is_composite = all(composite.values())
    kind = ("generation" if is_generation else
            "composite" if is_composite else "montage")
    claimed = str(plan.get("label") or "").lower()
    errors = []
    if claimed in ("generation", "génération", "regeneration",
                   "régénération", "regen") and not is_generation:
        errors.append(
            "compositing/segmentation != génération : étiquette "
            f"génération/régénération refusée, preuves génératives "
            f"manquantes {missing_gen} (retours Nabil 26 déc. 2026 : "
            "« C'est pas logique ça », « Même la génération n'a "
            "rien fait »)")
    return {"kind": kind, "proofs": composite,
            "generation_proofs": generation, "missing": missing_gen,
            "errors": errors, "ok": not errors}


def assert_regeneration(plan):
    c = classify({**plan, "label": "regeneration"})
    assert c["ok"], "; ".join(c["errors"])
    return c


# --- Scène prouvée : famille égyptienne, Kardouch remplace le père
SCENE = {
    "label": "composite",  # rejeté par Nabil, PAS une génération
    "character_extracted": True,    # Kardouch segmenté (u2net_human_seg)
    "new_decor_composite": True,    # salon famille égyptienne, père couvert
    "relight": True,                # balance chaude intérieure
    "new_camera": True,             # push-in 1.00 -> 1.07 + pan
    "new_dialogue": True,           # voix cache réassemblées, ordre nouveau
    "decor": "exports/sketch-famille-egyptienne/sketch-famille-egyptienne-9x16.mp4",
    "character": "exports/sketchs-cache-only/sketch-kardouch/sketch-kardouch-9x16.mp4",
    "duration_s": 9.0, "fps": 24,
    # (début sortie, fin sortie, source, début source, texte exact)
    "dialogue": [
        (0.15, 2.58, "character", 0.22,
         "أنا كاردوش، أحسن جوس دورونج في المدينة"),
        (2.75, 3.69, "character", 2.65, "جرّبو، غادي ترجعو!"),
        (3.85, 6.22, "decor", 3.74, "أنا يا حبيبي، دي كانت مستنياني"),
        (6.45, 8.25, "decor", 6.60, "تتكسف؟ نطلب كنافة تانية!"),
    ],
}


def _run(cmd):
    p = subprocess.run(cmd, capture_output=True, text=True)
    if p.returncode:
        raise RuntimeError(f"{cmd[0]}: {p.stderr[-500:]}")
    return p


def extract_frames(video, outdir, fps, scale="720:1280"):
    outdir.mkdir(parents=True, exist_ok=True)
    _run(["ffmpeg", "-v", "error", "-y", "-i", str(video),
          "-vf", f"fps={fps},scale={scale}", str(outdir / "%04d.jpg")])
    return sorted(outdir.glob("*.jpg"))


def segment_character(frames, outdir):
    """Alpha par frame (rembg u2net_human_seg, local). Personnage
    de gauche uniquement (crop x<55 % avant segmentation fine)."""
    from rembg import new_session, remove
    from PIL import Image
    outdir.mkdir(parents=True, exist_ok=True)
    session = new_session("u2net_human_seg")
    done = []
    for f in frames:
        dst = outdir / (f.stem + ".png")
        if not dst.exists():
            im = Image.open(f).convert("RGB").resize((540, 960))
            remove(im, session=session).save(dst)
        done.append(dst)
    return done


def render_scene(workdir, out_mp4):
    """Rend la scène SCENE. Retourne le rapport (QC inclus)."""
    import numpy as np
    from PIL import Image, ImageDraw, ImageFilter, ImageFont
    assert classify(SCENE)["kind"] == "composite"
    workdir = Path(workdir); workdir.mkdir(parents=True, exist_ok=True)
    decor = ROOT / SCENE["decor"]; char = ROOT / SCENE["character"]
    fps = SCENE["fps"]; total = int(SCENE["duration_s"] * fps)
    base_frames = extract_frames(decor, workdir / "decor", fps)
    char_frames = extract_frames(char, workdir / "char", 12)
    alpha_frames = segment_character(char_frames, workdir / "alpha")

    def char_alpha_at(t):
        # Temps personnage : parle 0.22->3.76, écoute/rit ensuite,
        # ping-pong en fin pour ne jamais geler.
        if t < 3.69:
            ct = 0.22 + t
        elif t < 7.14:
            ct = 3.91 + (t - 3.69)
        else:
            ct = 7.21 - (t - 7.14)
        idx = max(0, min(len(alpha_frames) - 1, int(ct * 12)))
        return Image.open(alpha_frames[idx]).convert("RGBA")

    font = ImageFont.truetype(
        "/usr/share/fonts/truetype/noto/NotoNaskhArabic-Bold.ttf", 39,
        layout_engine=ImageFont.Layout.RAQM)
    rng = np.random.default_rng(26)
    frames_dir = workdir / "out"; frames_dir.mkdir(exist_ok=True)
    for n in range(total):
        t = n / fps
        base = Image.open(base_frames[min(n, len(base_frames) - 1)]) \
            .convert("RGB").resize((720, 1280))
        k = char_alpha_at(t).crop((0, 80, 300, 960))
        arr = np.asarray(k).astype(np.float32)
        arr[..., :3] *= np.array([0.92, 0.78, 0.62])  # re-éclairage chaud
        # Érosion douce du bord alpha (anti-halo fond clair)
        a = arr[..., 3] / 255.0
        a = np.clip((a - 0.08) / 0.84, 0, 1)
        arr[..., 3] = a * 255
        k = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8)) \
            .resize((505, 1480), Image.LANCZOS)
        out = base.convert("RGBA")
        out.alpha_composite(k, (-90, 60))
        # Avant-plan : table du décor par-dessus (occlusion assis)
        strip = base.crop((0, 980, 720, 1280)).convert("RGBA")
        m = Image.new("L", (720, 300), 0)
        ImageDraw.Draw(m).rectangle([0, 60, 720, 300], fill=255)
        out.paste(strip, (0, 980), m.filter(ImageFilter.GaussianBlur(25)))
        # Caméra nouvelle : push-in + léger pan droite
        z = 1.0 + 0.07 * (n / max(1, total - 1))
        w, h = int(720 / z), int(1280 / z)
        x = int((720 - w) * (0.35 + 0.3 * n / total))
        y = int((1280 - h) * 0.4)
        frame = out.crop((x, y, x + w, y + h)).resize((720, 1280),
                                                       Image.LANCZOS)
        # Sous-titre arabe exact (couvre celui incrusté du décor)
        d = ImageDraw.Draw(frame, "RGBA")
        if t < 8.4:  # couvre le sous-titre incrusté du décor
            d.rounded_rectangle([36, 1092, 684, 1218], 28,
                                fill=(0, 0, 0, 215))
        for (de, a_, _src, _ss, texte) in SCENE["dialogue"]:
            if de <= t <= a_:
                d.text((360, 1155), texte, font=font, fill=(255, 255, 255),
                       anchor="mm", layout_engine=ImageFont.Layout.RAQM)
        # Grain unificateur léger
        fa = np.asarray(frame.convert("RGB")).astype(np.float32)
        fa += rng.normal(0, 2.2, fa.shape[:2])[..., None]
        Image.fromarray(np.clip(fa, 0, 255).astype(np.uint8)) \
            .save(frames_dir / f"{n:04d}.jpg", quality=92)

    # Audio : voix cache réassemblées dans l'ordre nouveau
    inputs, filters = [], []
    for i, (de, a_, src, ss, _t) in enumerate(SCENE["dialogue"]):
        inputs += ["-i", str(char if src == "character" else decor)]
        filters.append(
            f"[{i + 1}:a]atrim={ss}:{ss + (a_ - de)},asetpts=N/SR/TB,"
            f"aresample=48000,adelay={int(de * 1000)}|{int(de * 1000)},"
            f"asetpts=N/SR/TB[a{i}]")
    mix = "".join(f"[a{i}]" for i in range(len(SCENE["dialogue"])))
    filters.append(f"{mix}amix=inputs={len(SCENE['dialogue'])}:normalize=0,"
                   f"apad=whole_dur={SCENE['duration_s']}[aout]")
    raw = workdir / "raw.mp4"
    _run(["ffmpeg", "-v", "error", "-y", "-framerate", str(fps),
          "-i", str(frames_dir / "%04d.jpg"), *inputs,
          "-filter_complex", ";".join(filters),
          "-map", "0:v", "-map", "[aout]", "-t", str(SCENE["duration_s"]),
          "-vf", "scale=1080:1920:flags=lanczos",
          "-c:v", "libx264", "-crf", "17", "-pix_fmt", "yuv420p",
          "-c:a", "aac", "-ar", "48000", "-ac", "2", str(raw)])
    # Loudnorm mesuré 2 passes
    p = subprocess.run(
        ["ffmpeg", "-hide_banner", "-i", str(raw), "-af",
         "loudnorm=I=-14:TP=-1.5:LRA=11:print_format=json",
         "-f", "null", "-"], capture_output=True, text=True)
    stats = json.loads(p.stderr[p.stderr.rindex("{"):p.stderr.rindex("}") + 1])
    _run(["ffmpeg", "-v", "error", "-y", "-i", str(raw), "-af",
          "loudnorm=I=-14:TP=-1.5:LRA=11:measured_I={input_i}:"
          "measured_TP={input_tp}:measured_LRA={input_lra}:"
          "measured_thresh={input_thresh}:offset={target_offset}:"
          "linear=true".format(**stats),
          "-c:v", "copy", "-c:a", "aac", "-ar", "48000", "-ac", "2",
          str(out_mp4)])
    from shadowx_qc_video import measure_video
    qc = measure_video(str(out_mp4))
    return {"scene": SCENE["label"], "classify": classify(SCENE),
            "export": str(out_mp4), "qc": qc,
            "dialogue": [{"de_s": d[0], "a_s": d[1], "texte": d[4]}
                         for d in SCENE["dialogue"]]}


if __name__ == "__main__":
    import sys
    out = ROOT / "exports/regen-famille-kardouch/regen-famille-kardouch-9x16.mp4"
    out.parent.mkdir(parents=True, exist_ok=True)
    rep = render_scene(ROOT / "exports/regen-famille-kardouch/work", out)
    (out.parent / "rapport.json").write_text(
        json.dumps(rep, ensure_ascii=False, indent=1, default=str))
    print(json.dumps(rep["qc"], ensure_ascii=False, indent=1, default=str))
