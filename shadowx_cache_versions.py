#!/usr/bin/env python3
"""ShadowX — versions multiples depuis le cache + banque de voix.

Ordre Nabil 26 déc. 2026 : « pourquoi pas ajouter un outil ou
programme ou créer pour que ça serait possible » — générer plusieurs
versions / nouvelles blagues directement depuis le cache déjà testé.

Principe honnête :
- nouvelles blagues = réassemblage combinatoire de répliques Gemini
  EXACTES de la banque (jamais TTS, jamais clone, aucune réplique
  inventée : le dialogue entendu est mot pour mot celui déjà généré) ;
- chaque voix reste posée sur SON plan source (même segment vidéo
  que l'audio d'origine) : la bouche est celle qui a produit la voix ;
- lip-sync MESURÉ sur le fichier final : corrélation croisée entre
  l'audio final de chaque segment et le WAV banque exact -> offset
  en ms + couverture. GO seulement si |offset| <= 40 ms et
  couverture >= 90 % pour chaque réplique (seuils ShadowX) ;
- versions distinctes : ordre des répliques, cadrages et grade
  varient par recette ; doublon de réplique dans une version refusé ;
- étiquette L1/L2 recomposition cache, jamais génération L3.
  Une blague parlée entièrement nouvelle (mots jamais générés)
  reste L3 Gemini/Flow : cet outil ne fabrique pas de voix.
"""
import hashlib
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from shadowx_voice_bank import BY_ID, WORKSPACE, validate_plan  # noqa: E402

OUT = ROOT / "exports" / "versions-cache"
MAX_OFFSET_MS = 40.0
MIN_COVERAGE = 0.90
MIN_CORRELATION = 0.80

# Recettes = nouvelles blagues par réassemblage (rôles demande ->
# aveu/présentation -> solution/commande -> chute). Chaque recette
# est un ordre nouveau, jamais la vidéo d'origine rejouée.
RECIPES = [
    {"name": "v1-mine-keseb-elkonafa", "titre": "مين كسب الكنافة؟",
     "segments": ["mere-qardouch-konafa", "fils-egyptien-mesteniyani",
                  "qardouch-akaltaha", "grandmere-qardouch-keseb"]},
    {"name": "v2-konafa-wala-jus", "titre": "كنافة تانية ولا جوس؟",
     "segments": ["mere-egyptienne-konafa", "qardouch-akaltaha",
                  "vendeur-jus-blasetha",
                  "grandmere-egyptienne-tetkessef"]},
    {"name": "v3-ana-kardouch", "titre": "أنا كاردوش!",
     "segments": ["vendeur-ana-kardouch", "mere-egyptienne-konafa",
                  "fils-egyptien-mesteniyani",
                  "grandmere-qardouch-keseb"]},
    {"name": "v4-wahad-kbir-bla-sokkar", "titre": "واحد كبير بلا سكر",
     "segments": ["vendeur-ahsan-jus", "zineb-wahad-kbir",
                  "vendeur-jarbou"]},
]
BY_NAME = {r["name"]: r for r in RECIPES}

_FRAMINGS = ["scale=1080:1920",
             "scale=1188:2112,crop=1080:1920:0:96",
             "scale=1188:2112,crop=1080:1920:108:96",
             "scale=1296:2304,crop=1080:1920:108:192"]
_GRADES = ["eq=saturation=1.05:contrast=1.03",
           "eq=saturation=1.12:contrast=1.05:brightness=0.01",
           "eq=saturation=0.98:contrast=1.06",
           "eq=saturation=1.08:contrast=1.02:brightness=-0.01"]


def _source_path(seg):
    local = WORKSPACE / seg["source"]
    if local.exists():
        return local
    return ROOT / "data" / "cache-sources" / Path(seg["source"]).name


def _sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def validate_recipe(recipe):
    errors = []
    segs = recipe.get("segments") or []
    if len(segs) < 3:
        errors.append("version trop courte (<3 répliques)")
    if len(set(segs)) != len(segs):
        errors.append("réplique en double dans la version (refusé)")
    plan = [{"segment_id": sid,
             "caption": BY_ID[sid]["text"] if sid in BY_ID else "",
             "visual": "source"} for sid in segs]
    errors += validate_plan(plan)
    dialects = {BY_ID[s]["dialect"] for s in segs if s in BY_ID}
    base = {d.split("-")[0] for d in dialects}
    if len(base) > 1:
        errors.append(f"dialectes mélangés non déclarés: {sorted(dialects)}")
    return errors


def _audio_mono(path, start=None, dur=None, rate=16000):
    """PCM float32 mono via ffmpeg (aucune dépendance lourde)."""
    import numpy as np
    cmd = ["ffmpeg", "-v", "error"]
    if start is not None:
        cmd += ["-ss", f"{start:.3f}"]
    cmd += ["-i", str(path)]
    if dur is not None:
        cmd += ["-t", f"{dur:.3f}"]
    cmd += ["-vn", "-ac", "1", "-ar", str(rate), "-f", "f32le", "-"]
    raw = subprocess.run(cmd, capture_output=True, check=True).stdout
    return np.frombuffer(raw, dtype=np.float32).astype(np.float64)


def measure_lipsync(final, timings):
    """Offset voix finale vs WAV banque exact, par réplique.

    Corrélation croisée normalisée sur l'enveloppe d'énergie
    (robuste au loudnorm/AAC) dans une fenêtre ±250 ms.
    """
    import numpy as np
    rate = 16000
    # Extraction complète puis découpe en mémoire : le seek ffmpeg
    # (-ss) sur AAC est imprécis et faussait l'offset mesuré.
    full = _audio_mono(final, rate=rate)
    results = []
    for t in timings:
        seg = BY_ID[t["segment_id"]]
        ref = _audio_mono(ROOT / "data" / "voice-bank" / seg["character"]
                          / f"{seg['id']}.wav", rate=rate)
        dur = seg["end_s"] - seg["start_s"]
        win_start = max(0.0, t["de_s"] - 0.25)
        got = full[int(win_start * rate):
                   int((t["de_s"] + dur + 0.25) * rate)]
        # Enveloppe 5 ms.
        hop = rate // 200
        def env(x):
            n = len(x) // hop
            return np.sqrt((x[:n * hop].reshape(n, hop) ** 2).mean(1))
        r, g = env(ref), env(got)
        r = r - r.mean()
        best = (-2.0, 0)
        max_lag = int(0.25 * 200)
        for lag in range(-max_lag, max_lag + 1):
            lo = max(0, lag)
            hi = min(len(g), lag + len(r))
            if hi - lo < len(r) * 0.5:
                continue
            gg = g[lo:hi] - g[lo:hi].mean()
            rr = r[lo - lag:hi - lag]
            denom = np.linalg.norm(gg) * np.linalg.norm(rr)
            if denom == 0:
                continue
            corr = float(gg @ rr / denom)
            if corr > best[0]:
                best = (corr, lag)
        corr, lag = best
        offset_ms = (win_start + lag / 200.0 - t["de_s"]) * 1000.0
        coverage = min(1.0, max(0.0, len(full) / rate - t["de_s"]) / dur)
        ok = (abs(offset_ms) <= MAX_OFFSET_MS
              and coverage >= MIN_COVERAGE and corr >= MIN_CORRELATION)
        results.append({"segment_id": seg["id"],
                        "offset_ms": round(offset_ms, 1),
                        "correlation": round(corr, 3),
                        "coverage": round(coverage, 3),
                        "mouth": "plan source de la voix (même segment)",
                        "verdict": "GO" if ok else "NO-GO"})
    return results


def render(recipe, out_dir=None):
    from shadowx_cache_recompose import caption_png, planche, qc
    errors = validate_recipe(recipe)
    if errors:
        return {"ok": False, "name": recipe.get("name"),
                "errors": errors}
    work = Path(out_dir) if out_dir else OUT / recipe["name"]
    work.mkdir(parents=True, exist_ok=True)
    seed = int(hashlib.sha256(recipe["name"].encode()).hexdigest(), 16)
    grade = _GRADES[seed % len(_GRADES)]
    inputs, filters, vlabels, alabels, timings = [], [], [], [], []
    t = 0.0
    for i, sid in enumerate(recipe["segments"]):
        seg = BY_ID[sid]
        src = _source_path(seg)
        if not src.exists():
            return {"ok": False, "name": recipe["name"],
                    "errors": [f"source cache absente: {seg['source']}"]}
        cap = work / f"cap{i}.png"
        caption_png(seg["text"], cap)
        inputs += ["-i", str(src), "-i", str(cap)]
        dur = seg["end_s"] - seg["start_s"]
        zoom = _FRAMINGS[(seed + i) % len(_FRAMINGS)]
        filters.append(
            f"[{2*i}:v]trim={seg['start_s']}:{seg['end_s']},"
            f"setpts=PTS-STARTPTS,{zoom},{grade},fps=24,"
            f"format=yuv420p[base{i}];"
            f"[base{i}][{2*i+1}:v]overlay=0:H-320:enable="
            f"'between(t,0.15,{dur-0.15:.2f})'[v{i}];"
            f"[{2*i}:a]atrim={seg['start_s']}:{seg['end_s']},"
            f"asetpts=PTS-STARTPTS,aresample=48000[aud{i}]")
        vlabels.append(f"[v{i}]"); alabels.append(f"[aud{i}]")
        timings.append({"de_s": round(t, 3), "a_s": round(t + dur, 3),
                        "segment_id": sid, "character": seg["character"],
                        "texte": seg["text"]})
        t += dur
    n = len(recipe["segments"])
    filters.append("".join(vlabels) + f"concat=n={n}:v=1:a=0[vout]")
    filters.append("".join(alabels) + f"concat=n={n}:v=0:a=1[aout]")
    raw = work / "raw.mp4"
    subprocess.run(
        ["ffmpeg", "-y", "-v", "error", *inputs, "-filter_complex",
         ";".join(filters), "-map", "[vout]", "-map", "[aout]",
         "-c:v", "libx264", "-preset", "veryfast", "-crf", "18",
         "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
         str(raw)], check=True)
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
    final = work / f"{recipe['name']}-9x16.mp4"
    subprocess.run(
        ["ffmpeg", "-y", "-v", "error", "-i", str(raw), "-c:v", "copy",
         "-af", af + f",apad,atrim=0:{t:.3f},asetpts=PTS-STARTPTS",
         "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
         "-ac", "2", str(final)], check=True)
    raw.unlink()
    lipsync = measure_lipsync(final, timings)
    measured, defects, verd = qc(final)
    planche(final, work / "planche.jpg")
    lip_ok = all(x["verdict"] == "GO" for x in lipsync)
    qc_verdict = verd.get("verdict") if isinstance(verd, dict) else verd
    verdict = "GO" if (lip_ok and qc_verdict == "GO") else "NO-GO"
    rapport = {
        "ok": verdict == "GO", "name": recipe["name"],
        "titre": recipe["titre"], "verdict": verdict,
        "level": "L1/L2 recomposition cache + voix banque",
        "is_generation": False, "tts": False, "clone": False,
        "cout_generation": 0, "published": False,
        "file": str(final), "sha256": _sha(final),
        "duration_s": round(t, 2), "dialogues": timings,
        "lipsync_mesure": lipsync,
        "lipsync_seuils": {"offset_max_ms": MAX_OFFSET_MS,
                           "coverage_min": MIN_COVERAGE,
                           "correlation_min": MIN_CORRELATION},
        "qc_defects": defects, "measured": measured,
        "limite": ("nouvelles blagues par réassemblage de répliques "
                   "Gemini exactes sur leurs plans source ; aucune "
                   "réplique/voix/visage nouveau ; mots jamais "
                   "générés = L3 Gemini/Flow ; jugement final à Nabil"),
    }
    (work / "rapport.json").write_text(
        json.dumps(rapport, ensure_ascii=False, indent=2, default=str),
        encoding="utf-8")
    return rapport


def render_versions(names=None, count=None):
    """Rend plusieurs versions distinctes (défaut : toutes)."""
    recipes = RECIPES
    if names:
        recipes = [BY_NAME[n] for n in names if n in BY_NAME]
        if len(recipes) != len(names):
            return {"ok": False, "error": "recette inconnue",
                    "connues": list(BY_NAME)}
    if count:
        recipes = recipes[:max(1, int(count))]
    results = [render(r) for r in recipes]
    return {"ok": all(r.get("ok") for r in results),
            "versions": len(results),
            "go": sum(1 for r in results if r.get("verdict") == "GO"),
            "results": [{k: r.get(k) for k in
                         ("name", "titre", "verdict", "file",
                          "duration_s", "lipsync_mesure", "errors")}
                        for r in results],
            "level": "L1/L2 cache", "is_generation": False,
            "published": False}


def status():
    return {"ok": all(not validate_recipe(r) for r in RECIPES),
            "recipes": [{"name": r["name"], "titre": r["titre"],
                         "segments": r["segments"]} for r in RECIPES],
            "bank_segments": len(BY_ID)}


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    out = render_versions(names=argv or None)
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0 if out["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
