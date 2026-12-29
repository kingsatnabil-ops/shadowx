#!/usr/bin/env python3
"""ShadowX — sketchs depuis les CALCULS CACHE uniquement.

Ordre Nabil (25 déc. 2026) : « je veux que shadowx se base sur les
calculs cache » — pas Gemini, pas Flow, aucun fournisseur, aucun
réseau, aucun achat, rien publié.

Principe : les clips GO déjà calculés et validés dans le cache
réalisme sont la seule matière. ShadowX recompose de nouveaux
sketchs (autres personnages du cache, ordre, segments, punch-ins,
captions darija, audio du cache) par calcul local ffmpeg.
Limite honnête : aucun nouveau visage n'est inventé — les
personnages sont ceux déjà calculés et GO ; la nouveauté vient du
montage, des histoires et des captions. Un clip NO-GO/quarantaine
n'est jamais utilisé. Hash SHA-256 vérifié contre le manifeste
avant chaque recomposition. QC mesuré bloquant : GO seulement.
"""
import hashlib
import re
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CACHE_JSON = ROOT / "data" / "gemini-realism-cache.json"
OUT = ROOT / "exports" / "sketchs-cache-only"
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
FONT_AR = next((str(c) for c in (
    Path("/usr/share/fonts/truetype/noto/NotoNaskhArabic-Bold.ttf"),
    ROOT / "data" / "fonts" / "NotoNaskhArabic-Bold.ttf",
) if c.exists()), "/usr/share/fonts/truetype/noto/NotoNaskhArabic-Bold.ttf")

# Correction Nabil (25 déc. 2026) : on dit et on écrit en sous-titre
# « تكشيطة » et « المدمة », jamais les translittérations fausses
# « tkchab » / « lmdamma ». Garde bloquante avant tout rendu.
BANNED_CAPTION_TERMS = {
    "tkchab": "التكشيطة",
    "t9chab": "التكشيطة",
    "lmdamma": "المدمة",
    "mdamma": "المدمة",
}


def validate_captions(captions):
    """Refuse tout sous-titre avec un terme arabe mal transcrit."""
    for caption in captions:
        low = caption.lower()
        for wrong, correct in BANNED_CAPTION_TERMS.items():
            if re.search(rf"\b{wrong}\b", low):
                raise SystemExit(
                    f"sous-titre refusé: {wrong!r} -> écrire {correct!r} "
                    f"en arabe (correction Nabil 25 déc. 2026)")
    return True

# Sketchs recomposés : (style cache GO, début, fin, caption darija)
SKETCHS = {
    "sketch-couple-telecommande": [
        ("sketch-darija", 4.0, 7.0, "Finat telecommande a sahbi ?"),
        ("sketch-darija", 0.0, 3.0, "Kant hna, ghir daba !"),
        ("sketch-darija", 7.0, 10.0, "صافي لقيتها... تحت المدمة!"),
    ],
    # Sous-titres corrigés (Nabil, 25 déc. 2026) : تكشيطة / المدمة
    # en arabe, alignés sur le dialogue, jamais « tkchab/lmdamma ».
    "sketch-takchita-mdamma": [
        ("sketch-darija", 0.0, 3.5,
         "هاد التكشيطة المغربية زوينة بزاف، ياك أ صاحبي؟"),
        ("sketch-darija", 3.5, 7.0,
         "غادي تجيك واعرة، غير ما تنسايش المدمة!"),
        ("sketch-darija", 7.0, 10.0, "صافي، أنا واجدة!"),
    ],
    "sketch-entrainement": [
        ("ninja", 0.0, 3.5, "Lyoum ghadi netdarreb mzyan"),
        ("sport", 3.0, 6.5, "Zid zid, ma twaqqefch !"),
        ("action", 0.0, 3.5, "Ana wajed, yallah bina !"),
    ],
    # Défaut Claude corrigé : ne jamais nommer en caption un
    # personnage absent de l'image cache (Hajja sur le couple).
    "sketch-couple-atay": [
        ("sketch-darija", 0.0, 3.5, "Fin atay a sahbi ?"),
        ("sketch-darija", 3.5, 7.0, "Atay kaytsayeb, sabri chwiya"),
        ("sketch-darija", 7.0, 10.0, "Hada atay mzyan bezzaf !"),
    ],
    "sketch-ninja-marocain": [
        ("animation-ninja", 0.0, 3.5, "Ana ninja dyal lhouma"),
        ("ninja", 3.5, 7.0, "Wriini ach taellemti"),
        ("sketch-darija", 7.0, 10.0, "Bravo, daba l3cha 3lik !"),
    ],
}


def go_clips():
    """Clips GO servables du cache, hash vérifié. Quarantaine exclue."""
    data = json.loads(CACHE_JSON.read_text(encoding="utf-8"))
    out = {}
    for entry in data["entries"].values():
        if entry.get("verdict") != "GO":
            continue
        clip = ROOT / entry["clip"]
        digest = hashlib.sha256(clip.read_bytes()).hexdigest()
        if digest != entry.get("clip_sha256"):
            raise SystemExit(f"hash cache invalide: {clip}")
        out[entry["canonical"]["style"]] = clip
    return out


def caption_png(text, path):
    validate_captions([text])
    from PIL import Image, ImageDraw, ImageFont
    img = Image.new("RGBA", (1080, 220), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    arabic = any("\u0600" <= c <= "\u06ff" for c in text)
    if arabic:
        # Arabe logique brut + RAQM (jamais reshaper/bidi avant :
        # double traitement = texte inversé, leçon 15 nov. 2026).
        font = ImageFont.truetype(
            FONT_AR, 58, layout_engine=ImageFont.Layout.RAQM)
        kw = {"direction": "rtl", "language": "ar"}
    else:
        font = ImageFont.truetype(FONT, 54)
        kw = {}
    box = draw.textbbox((0, 0), text, font=font, **kw)
    w, h = box[2] - box[0], box[3] - box[1]
    x, y = (1080 - w) // 2 - box[0], (220 - h) // 2 - box[1]
    draw.rounded_rectangle([x + box[0] - 28, y + box[1] - 18,
                            x + box[0] + w + 28, y + box[1] + h + 26],
                           radius=28, fill=(0, 0, 0, 170))
    draw.text((x, y), text, font=font, fill=(255, 255, 255, 255), **kw)
    img.save(path)


FRAMINGS = [("large", "centre", "scale=1080:1920"),
            ("punch", "gauche",
             "scale=1188:2112,crop=1080:1920:0:96"),
            ("punch", "droite",
             "scale=1188:2112,crop=1080:1920:108:96")]


def variant_plan(name, segments):
    """Plan QC variante dérivé du montage réel (26 déc. 2026).

    Audio = dialogue d'origine du cache (bouche synchrone par
    construction) ; cadrages mesurés = FRAMINGS appliqués par segment.
    Un dialogue TTS neuf ne passe JAMAIS par ce chemin sans preuve
    lip-sync mesurée (shadowx_variant_qc).
    """
    starts = [s[1] for s in segments]
    return {"kind": "cache_variant", "name": name,
            "source_style": segments[0][0],
            "dialogue_source": "cache_audio", "mouth_visible": True,
            "segment_reorder": starts != sorted(starts),
            "multi_source": len({s[0] for s in segments}) > 1,
            "segments": len(segments), "new_captions": True,
            "new_grade": True,
            "shots": [{"scale": FRAMINGS[i % 3][0],
                       "crop": FRAMINGS[i % 3][1],
                       "dur": s[2] - s[1]}
                      for i, s in enumerate(segments)]}


def build(name, segments, clips):
    validate_captions([s[3] for s in segments])
    from shadowx_variant_qc import assert_variant_go
    assert_variant_go(variant_plan(name, segments))
    work = OUT / name
    work.mkdir(parents=True, exist_ok=True)
    inputs, filters, vlabels, alabels = [], [], [], []
    t = 0.0
    for i, (style, start, end, caption) in enumerate(segments):
        if style not in clips:
            raise SystemExit(f"style absent du cache GO: {style}")
        inputs += ["-i", str(clips[style])]
        cap = work / f"cap{i}.png"
        caption_png(caption, cap)
        inputs += ["-i", str(cap)]
        dur = end - start
        # 3 cadrages distincts en rotation + grade léger par segment :
        # jamais le même cadrage du début à la fin (rejet 26 déc. 2026).
        zoom = FRAMINGS[i % 3][2] + f",eq=saturation={1.0 + 0.04 * (i % 3):.2f}"
        filters.append(
            f"[{2*i}:v]trim={start}:{end},setpts=PTS-STARTPTS,"
            f"split[a{i}][b{i}];"
            f"[a{i}]scale=1080:1920:force_original_aspect_ratio=increase,"
            f"crop=1080:1920,gblur=sigma=40[bg{i}];"
            f"[b{i}]scale=1080:1920:force_original_aspect_ratio=decrease"
            f"[fg{i}];[bg{i}][fg{i}]overlay=(W-w)/2:(H-h)/2,{zoom},"
            f"fps=24,format=yuv420p[base{i}];"
            f"[base{i}][{2*i+1}:v]overlay=0:H-320:enable="
            f"'between(t,0.15,{dur-0.15:.2f})'[v{i}];"
            f"[{2*i}:a]atrim={start}:{end},asetpts=PTS-STARTPTS,"
            f"aresample=48000[aud{i}]")
        vlabels.append(f"[v{i}]")
        alabels.append(f"[aud{i}]")
        t += dur
    n = len(segments)
    filters.append("".join(vlabels) + f"concat=n={n}:v=1:a=0[vout]")
    filters.append("".join(alabels) + f"concat=n={n}:v=0:a=1[aout]")
    raw = work / "raw.mp4"
    cmd = ["ffmpeg", "-y", "-v", "error", *inputs,
           "-filter_complex", ";".join(filters),
           "-map", "[vout]", "-map", "[aout]",
           "-c:v", "libx264", "-preset", "veryfast", "-crf", "18",
           "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
           str(raw)]
    subprocess.run(cmd, check=True)
    # Normalisation mesurée 2 passes -14 LUFS / TP -2 (cache seul).
    final = work / f"{name}-9x16.mp4"
    probe = subprocess.run(
        ["ffmpeg", "-i", str(raw), "-af",
         "loudnorm=I=-14:TP=-2:LRA=11:print_format=json",
         "-f", "null", "-"], capture_output=True, text=True)
    stats, _ = json.JSONDecoder().raw_decode(
        probe.stderr[probe.stderr.rindex("{"):])
    af = ("loudnorm=I=-14:TP=-2:LRA=11:linear=true"
          f":measured_I={stats['input_i']}:measured_TP={stats['input_tp']}"
          f":measured_LRA={stats['input_lra']}"
          f":measured_thresh={stats['input_thresh']}"
          f":offset={stats['target_offset']}")
    subprocess.run(
        ["ffmpeg", "-y", "-v", "error", "-i", str(raw), "-c:v", "copy",
         "-af", af, "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
         "-ac", "2", str(final)], check=True)
    raw.unlink()
    return final


def qc(path):
    sys.path.insert(0, str(ROOT))
    from shadowx_qc_video import measure_video, qc_measured_video, verdict
    measured = measure_video(str(path))
    defects = qc_measured_video(measured)
    return measured, defects, verdict(defects)


def planche(video, out):
    subprocess.run(
        ["ffmpeg", "-y", "-v", "error", "-i", str(video),
         "-vf", "fps=1,scale=270:480,tile=5x2", "-frames:v", "1",
         str(out)], check=True)


def main():
    clips = go_clips()
    results = []
    for name, segments in SKETCHS.items():
        final = build(name, segments, clips)
        measured, defects, verd = qc(final)
        planche(final, OUT / name / "planche.jpg")
        results.append({"sketch": name, "file": str(final),
                        "personnages_cache": [s[0] for s in segments],
                        "generation": "aucune — calculs cache uniquement",
                        "cout_generation": 0, "verdict": verd,
                        "defects": defects, "measured": measured})
        print(name, verd, measured.get("loudness_lufs"),
              measured.get("true_peak_dbtp"))
    (OUT / "rapport.json").write_text(
        json.dumps(results, ensure_ascii=False, indent=2, default=str),
        encoding="utf-8")
    ok = all(r["verdict"] == "GO" for r in results)
    print(json.dumps({"ok": ok, "sketchs": len(results),
                      "cache_go_styles": sorted(clips)}, indent=2))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
