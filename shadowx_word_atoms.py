#!/usr/bin/env python3
"""ShadowX — nouvelles paroles depuis le cache : mots-atomes.

Problème (Nabil, 26 déc. 2026) : les versions cache sont identiques
aux anciennes car la banque ne contient que 11 répliques entières.
Réassembler des répliques entières = même blague.

Solution appliquée : descendre d'un niveau. Chaque réplique Gemini
est découpée en atomes de 1 à 3 mots (frontières alignées par
faster-whisper small local, recalées au minimum d'énergie ±80 ms).
Un atome = vidéo + audio du MÊME instant source : la bouche qui
prononce le mot est exactement celle filmée. Composer des atomes
du même personnage = phrases JAMAIS dites, voix Gemini exacte,
lip-sync exact par construction, coût génération 0, aucun TTS,
aucun clone.

Limite honnête : vocabulaire = mots déjà générés (~45 atomes).
Un mot jamais généré (frigo, parapluie parlés) reste impossible
par cette voie : il faut élargir le cache (grille de phrases
Gemini/Flow, chaque génération récolte des dizaines d'atomes)
ou un moteur voix darija + lip-sync GPU (voir
SOLUTIONS-NOUVELLES-PAROLES.md : Habibi-TTS MAR Apache 2.0 +
MuseTalk Kaggle). Étiquette L2 recomposition, jamais génération.
"""
import hashlib
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from shadowx_voice_bank import BY_ID, WORKSPACE  # noqa: E402

OUT = ROOT / "exports" / "paroles-nouvelles"

# Atomes : (segment banque, début rel. s, fin rel. s, texte exact).
# Frontières = alignement faster-whisper small (26 déc. 2026),
# recalées au rendu au minimum d'énergie proche.
ATOMS = {
    # كاردوش vendeur (darija)
    "v-ana": ("vendeur-ahsan-jus", 0.00, 0.72, "أنا كاردوش"),
    "v-ahsan": ("vendeur-ahsan-jus", 0.72, 1.24, "أحسن"),
    "v-jus": ("vendeur-ahsan-jus", 1.24, 1.88, "جوس دورونج"),
    "v-medina": ("vendeur-ahsan-jus", 1.88, 2.43, "في المدينة"),
    "v-jarbou": ("vendeur-jarbou", 0.00, 0.30, "جرّبو"),
    "v-ghadi": ("vendeur-jarbou", 0.30, 0.94, "غادي ترجعو"),
    "v-jebt": ("vendeur-jus-blasetha", 0.00, 1.16, "جبت ليكم"),
    "v-blasetha": ("vendeur-jus-blasetha", 1.96, 2.62, "بلاصتها"),
    # زينب (darija)
    "z-wakha": ("zineb-wahad-kbir", 0.00, 1.45, "واخا أ كاردوش"),
    "z-dir": ("zineb-wahad-kbir", 1.90, 2.54, "دير ليا"),
    "z-kbir": ("zineb-wahad-kbir", 2.54, 3.04, "واحد كبير"),
    "z-bla": ("zineb-wahad-kbir", 3.04, 3.62, "بلا سكر"),
    # الأم (égyptien)
    "m-jamaa": ("mere-qardouch-konafa", 0.00, 0.52, "يا جماعة"),
    "m-min": ("mere-qardouch-konafa", 0.52, 0.94, "مين"),
    "m-akal": ("mere-qardouch-konafa", 0.94, 1.22, "أكل"),
    "m-akher": ("mere-qardouch-konafa", 1.22, 1.78, "آخر حتة"),
    "m-konafa": ("mere-qardouch-konafa", 1.78, 2.40, "كنافة؟"),
    # قردوش (égyptien)
    "q-ana": ("qardouch-akaltaha", 0.00, 0.84, "أنا قردوش"),
    "q-akaltaha": ("qardouch-akaltaha", 0.84, 1.56, "أكلتها"),
    "q-ayez": ("qardouch-akaltaha", 1.56, 2.24, "ولسه عايز"),
    "q-tanya": ("qardouch-akaltaha", 2.24, 2.60, "تانية!"),
    # الجدة (égyptien)
    "g-keseb": ("grandmere-qardouch-keseb", 0.00, 1.38, "قردوش كسب"),
    "g-netlob": ("grandmere-qardouch-keseb", 1.38, 1.76, "نطلب"),
    "g-konafa-tanya": ("grandmere-qardouch-keseb", 1.76, 2.45,
                       "كنافة تانية!"),
    "g-tanya": ("grandmere-qardouch-keseb", 2.06, 2.45, "تانية!"),
    "g-tetkessef": ("grandmere-egyptienne-tetkessef", 0.00, 0.70,
                    "تتكسف؟"),
    # الابن (égyptien)
    "f-ana": ("fils-egyptien-mesteniyani", 0.00, 0.86, "أنا يا حبيبي"),
    "f-di": ("fils-egyptien-mesteniyani", 0.86, 1.48, "دي كانت"),
    "f-mesteniyani": ("fils-egyptien-mesteniyani", 1.48, 2.37,
                      "مستنياني"),
}

# Phrases nouvelles : suites d'atomes du même personnage, jamais
# dites telles quelles dans le cache (vérifié par validate()).
RECIPES = [
    {"name": "p1-ahsan-jus-medina", "titre": "أحسن جوس في المدينة",
     "sentences": [
         ["z-dir", "z-kbir", "z-bla"],
         ["v-jarbou", "v-ahsan", "v-jus", "v-medina"],
         ["z-wakha"],
         ["v-ahsan", "v-jus", "v-ghadi"],
     ]},
    {"name": "p2-min-akal-konafa", "titre": "مين أكل كنافة؟",
     "sentences": [
         ["m-jamaa", "m-min", "m-akal", "m-konafa"],
         ["q-ana", "q-ayez", "q-tanya"],
         ["g-keseb", "g-netlob", "g-konafa-tanya"],
     ]},
    {"name": "p3-mesteniyani", "titre": "دي كانت مستنياني",
     "sentences": [
         ["m-jamaa", "m-akher", "m-konafa"],
         ["f-di", "f-mesteniyani", "f-ana"],
         ["g-tetkessef", "g-netlob", "g-tanya"],
     ]},
]
BY_NAME = {r["name"]: r for r in RECIPES}
_FRAMINGS = ["scale=1080:1920",
             "scale=1188:2112,crop=1080:1920:54:96",
             "scale=1296:2304,crop=1080:1920:108:192",
             "scale=1188:2112,crop=1080:1920:0:96"]


def sentence_text(atom_ids):
    return " ".join(ATOMS[a][3] for a in atom_ids)


def validate(recipe):
    errors = []
    bank_texts = {s["text"] for s in BY_ID.values()}
    for ids in recipe["sentences"]:
        chars = {BY_ID[ATOMS[a][0]]["character"] for a in ids
                 if a in ATOMS}
        if len(chars) != 1:
            errors.append(f"phrase multi-voix refusée: {ids}")
        if sentence_text(ids) in bank_texts:
            errors.append(f"phrase déjà dans le cache: "
                          f"{sentence_text(ids)}")
        if len(set(ids)) != len(ids):
            errors.append(f"atome en double: {ids}")
    return errors


def _refine_cut(wav, t, window=0.08):
    """Recale une frontière au minimum d'énergie ±80 ms."""
    import numpy as np
    raw = subprocess.run(
        ["ffmpeg", "-v", "error", "-i", str(wav), "-ac", "1",
         "-ar", "16000", "-f", "f32le", "-"],
        capture_output=True, check=True).stdout
    x = np.frombuffer(raw, dtype=np.float32)
    hop = 160
    n = len(x) // hop
    if n == 0:
        return t
    env = np.sqrt((x[:n * hop].reshape(n, hop) ** 2).mean(1))
    lo = max(0, int((t - window) * 100))
    hi = min(n, int((t + window) * 100) + 1)
    if hi <= lo:
        return t
    return (lo + int(np.argmin(env[lo:hi]))) / 100.0


def _atom_span(atom_id):
    seg_id, a, b, _ = ATOMS[atom_id]
    seg = BY_ID[seg_id]
    wav = ROOT / "data" / "voice-bank" / seg["character"] \
        / f"{seg_id}.wav"
    dur = seg["end_s"] - seg["start_s"]
    a2 = a if a == 0 else _refine_cut(wav, a)
    b2 = b if b >= dur - 0.01 else _refine_cut(wav, b)
    return seg, seg["start_s"] + a2, seg["start_s"] + b2


def render(recipe, out_dir=None):
    from shadowx_cache_recompose import caption_png, planche, qc
    errors = validate(recipe)
    if errors:
        return {"ok": False, "name": recipe["name"], "errors": errors}
    work = Path(out_dir) if out_dir else OUT / recipe["name"]
    work.mkdir(parents=True, exist_ok=True)
    inputs, filters, vlabels, alabels, timings = [], [], [], [], []
    t, idx = 0.0, 0
    for si, ids in enumerate(recipe["sentences"]):
        cap = work / f"cap{si}.png"
        caption_png(sentence_text(ids), cap)
        sent_start = t
        for aid in ids:
            seg, a, b = _atom_span(aid)
            src = WORKSPACE / seg["source"]
            if not src.exists():
                return {"ok": False, "name": recipe["name"],
                        "errors": [f"source absente {seg['source']}"]}
            dur = b - a
            inputs += ["-i", str(src)]
            zoom = _FRAMINGS[idx % len(_FRAMINGS)]
            filters.append(
                f"[{idx}:v]trim={a:.3f}:{b:.3f},setpts=PTS-STARTPTS,"
                f"{zoom},eq=saturation=1.06:contrast=1.03,fps=24,"
                f"format=yuv420p[v{idx}];"
                f"[{idx}:a]atrim={a:.3f}:{b:.3f},"
                f"asetpts=PTS-STARTPTS,aresample=48000,"
                f"afade=t=in:d=0.02,afade=t=out:st={max(dur-0.02,0):.3f}"
                f":d=0.02[aud{idx}]")
            vlabels.append(f"[v{idx}]"); alabels.append(f"[aud{idx}]")
            timings.append({"atom": aid, "texte": ATOMS[aid][3],
                            "character": seg["character"],
                            "de_s": round(t, 3),
                            "a_s": round(t + dur, 3)})
            t += dur; idx += 1
        timings.append({"phrase": sentence_text(ids),
                        "de_s": round(sent_start, 3),
                        "a_s": round(t, 3)})
    n = idx
    filters.append("".join(vlabels) + f"concat=n={n}:v=1:a=0[vraw]")
    filters.append("".join(alabels) + f"concat=n={n}:v=0:a=1[aout]")
    raw = work / "raw.mp4"
    cmd = ["ffmpeg", "-y", "-v", "error", *inputs,
           "-filter_complex", ";".join(filters),
           "-map", "[vraw]", "-map", "[aout]",
           "-c:v", "libx264", "-preset", "veryfast", "-crf", "18",
           "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
           str(raw)]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        return {"ok": False, "name": recipe["name"],
                "errors": [r.stderr[-800:]]}
    # Sous-titres phrase par phrase sur le concat.
    cap_inputs, cap_filters, prev = [], [], "[vraw]"
    for si, ids in enumerate(recipe["sentences"]):
        ph = [x for x in timings if "phrase" in x][si]
        cap_inputs += ["-i", str(work / f"cap{si}.png")]
        cap_filters.append(
            f"{prev}[{si+1}:v]overlay=0:H-320:enable="
            f"'between(t,{ph['de_s']+0.1:.2f},{ph['a_s']-0.05:.2f})'"
            f"[vc{si}]")
        prev = f"[vc{si}]"
    capped = work / "capped.mp4"
    subprocess.run(
        ["ffmpeg", "-y", "-v", "error", "-i", str(raw), *cap_inputs,
         "-filter_complex", ";".join(cap_filters),
         "-map", prev, "-map", "0:a", "-c:v", "libx264",
         "-preset", "veryfast", "-crf", "18", "-c:a", "copy",
         str(capped)], check=True)
    probe = subprocess.run(
        ["ffmpeg", "-i", str(capped), "-af",
         "loudnorm=I=-14:TP=-2:LRA=11:print_format=json",
         "-f", "null", "-"], capture_output=True, text=True)
    stats, _ = json.JSONDecoder().raw_decode(
        probe.stderr[probe.stderr.rindex("{"):])
    af = ("loudnorm=I=-14:TP=-2:LRA=11:linear=true"
          f":measured_I={stats['input_i']}:measured_TP={stats['input_tp']}"
          f":measured_LRA={stats['input_lra']}"
          f":measured_thresh={stats['input_thresh']}"
          f":offset={stats['target_offset']}")
    vdur = float(subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "v:0",
         "-show_entries", "stream=duration", "-of", "csv=p=0",
         str(capped)], capture_output=True, text=True,
        check=True).stdout.strip())
    final = work / f"{recipe['name']}-9x16.mp4"
    subprocess.run(
        ["ffmpeg", "-y", "-v", "error", "-i", str(capped),
         "-c:v", "copy", "-af",
         af + f",apad,atrim=0:{vdur-0.01:.3f},asetpts=PTS-STARTPTS",
         "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
         str(final)], check=True)
    raw.unlink(); capped.unlink()
    measured, defects, verd = qc(final)
    planche(final, work / "planche.jpg")
    qc_verdict = verd.get("verdict") if isinstance(verd, dict) else verd
    rapport = {
        "ok": qc_verdict == "GO", "name": recipe["name"],
        "titre": recipe["titre"], "verdict": qc_verdict,
        "level": "L2 mots-atomes cache (phrases nouvelles, voix "
                 "Gemini exacte, bouche source par mot)",
        "is_generation": False, "tts": False, "clone": False,
        "cout_generation": 0, "published": False,
        "file": str(final),
        "sha256": hashlib.sha256(final.read_bytes()).hexdigest(),
        "duration_s": round(t, 2),
        "phrases_nouvelles": [sentence_text(i)
                              for i in recipe["sentences"]],
        "atomes": [x for x in timings if "atom" in x],
        "qc_defects": defects, "measured": measured,
        "limite": ("vocabulaire limité aux mots déjà générés ; "
                   "mot jamais généré = élargir cache ou moteur "
                   "voix darija + lip-sync ; jugement final à Nabil"),
    }
    (work / "rapport.json").write_text(
        json.dumps(rapport, ensure_ascii=False, indent=2, default=str),
        encoding="utf-8")
    return rapport


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    recipes = [BY_NAME[n] for n in argv] if argv else RECIPES
    results = [render(r) for r in recipes]
    print(json.dumps(
        {"ok": all(r.get("ok") for r in results),
         "results": [{k: r.get(k) for k in
                      ("name", "verdict", "file", "duration_s",
                       "phrases_nouvelles", "errors")}
                     for r in results]},
        ensure_ascii=False, indent=2))
    return 0 if all(r.get("ok") for r in results) else 1


if __name__ == "__main__":
    sys.exit(main())
