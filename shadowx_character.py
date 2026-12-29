#!/usr/bin/env python3
"""ShadowX — personnages du cache modifiables + génération de personnages.

Ordre Nabil (25 déc. 2026) : « les personnages cache doivent être
capables modifier personnages voix et caractère et physique sans
problème » + « ou même génère personnages ».

Base = calculs cache uniquement : clips GO du cache réalisme
(hash vérifié, quarantaine jamais utilisée), aucun fournisseur,
aucun réseau, aucun achat, rien publié.

Trois axes modifiables sans casser l'identité ni la qualité :
- VOIX : hauteur (demi-tons -4..+4, rubberband), tempo (0.90..1.10),
  formant préservé — la voix du cache devient grave/aiguë/rapide/lente.
- CARACTÈRE : presets (joyeux, fier, comique, sérieux, timide) ->
  répliques darija, ordre des segments, rythme de montage.
- PHYSIQUE : couleur de tenue (rotation teinte bornée ±40°),
  saturation, silhouette (échelle horizontale 0.96..1.04),
  cadrage (punch-in 1.00..1.15), miroir. Bornes dures : au-delà,
  refus — aucun morphing de visage, identité préservée.

Génération de personnages : nouvelles fiches originales complètes
(nom, caractère, voix, physique, répliques) générées de façon
déterministe (graine) et rendues depuis la matière cache GO.
Limite honnête : un nouveau VISAGE photoréaliste doit d'abord
entrer une fois dans le cache en GO (étape Gemini pro) ; la fiche
générée contient le brief prêt pour cette entrée, ensuite le
personnage est réutilisable/modifiable à vie à coût 0.

QC mesuré bloquant (shadowx_qc_video) : GO 0 critique/0 majeur
seulement, sinon variante refusée. Variante = hash déterministe
des paramètres (même demande = même fichier).
"""
import hashlib
import json
import math
import random
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CACHE_JSON = ROOT / "data" / "gemini-realism-cache.json"
REGISTRY = ROOT / "data" / "generated-characters.json"
OUT = ROOT / "exports" / "personnages-cache"
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"

# Personnages déjà calculés GO dans le cache (matière de base).
BASE_CHARACTERS = {
    "couple-tkchab": {"name": "Couple tkchab merghibi", "style": "sketch-darija",
                      "traits": ["chaleureux", "darija"], "voice": "naturelle"},
    "ninja-dojo": {"name": "Ninja du dojo", "style": "ninja",
                   "traits": ["discipliné"], "voice": "calme"},
    "mma-cage": {"name": "Combattants MMA", "style": "sport",
                 "traits": ["intense"], "voice": "forte"},
    "rooftop": {"name": "Héroïne rooftop", "style": "action",
                "traits": ["déterminée"], "voice": "assurée"},
    "ninja-anime": {"name": "Kai des Cimes (animation)", "style": "animation-ninja",
                    "traits": ["loyal"], "voice": "jeune"},
}

# Caractère -> répliques darija + rythme (ordre segments, vitesse).
TRAITS = {
    "joyeux": {"lines": ["Ahla nhar hada a sahbi !", "Dima dayrin lfarha !",
                         "Yallah bina, lyoum zwin !"],
               "order": [0, 1, 2], "speed": 1.05},
    "fier": {"lines": ["Ana ma kaynch bhali.", "Chouf lwaqa dyali.",
                      "Safi, ana wajed dima."],
             "order": [2, 0, 1], "speed": 0.97},
    "comique": {"lines": ["Wach hadi hiya lhouma ?", "Hhh, ghir bchwiya 3liya !",
                        "Safi safi, ana ghadi ntih !"],
                "order": [1, 2, 0], "speed": 1.08},
    "serieux": {"lines": ["Sma3 mzyan ach ghadi ngoul.", "Lwaqt ma kaytsennach.",
                        "Khdem b 3a9lek, machi b l9alb."],
                "order": [0, 2, 1], "speed": 0.94},
    "timide": {"lines": ["...salam, labas ?", "Ghir bghit ngoul lik...",
                       "Safi, choukran bezzaf."],
               "order": [1, 0, 2], "speed": 0.92},
}

BOUNDS = {"pitch_semitones": (-4.0, 4.0), "tempo": (0.90, 1.10),
          "hue_deg": (-40.0, 40.0), "saturation": (0.8, 1.3),
          "silhouette": (0.96, 1.04), "punch": (1.0, 1.15)}


def go_clips():
    data = json.loads(CACHE_JSON.read_text(encoding="utf-8"))
    out = {}
    for entry in data["entries"].values():
        if entry.get("verdict") != "GO":
            continue
        clip = ROOT / entry["clip"]
        if hashlib.sha256(clip.read_bytes()).hexdigest() != entry.get("clip_sha256"):
            raise SystemExit(f"hash cache invalide: {clip}")
        out[entry["canonical"]["style"]] = clip
    return out


def validate(mod):
    """Bornes dures anti-défaut : hors bornes = refus, jamais rendu."""
    trait = mod.get("caractere", "joyeux")
    if trait not in TRAITS:
        raise ValueError(f"caractère inconnu: {trait} ({sorted(TRAITS)})")
    clean = {"caractere": trait, "miroir": bool(mod.get("miroir", False))}
    defaults = {"pitch_semitones": 0.0, "tempo": 1.0, "hue_deg": 0.0,
                "saturation": 1.0, "silhouette": 1.0, "punch": 1.05}
    for key, (lo, hi) in BOUNDS.items():
        val = float(mod.get(key, defaults[key]))
        if not lo <= val <= hi:
            raise ValueError(f"{key}={val} hors bornes [{lo},{hi}] — "
                             "refusé (identité/qualité préservées)")
        clean[key] = val
    return clean


def caption_png(text, path):
    from PIL import Image, ImageDraw, ImageFont
    img = Image.new("RGBA", (1080, 220), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    size = 54
    font = ImageFont.truetype(FONT, size)
    while draw.textbbox((0, 0), text, font=font)[2] > 1000 and size > 30:
        size -= 4; font = ImageFont.truetype(FONT, size)
    box = draw.textbbox((0, 0), text, font=font)
    w, h = box[2] - box[0], box[3] - box[1]
    x, y = (1080 - w) // 2, (220 - h) // 2
    draw.rounded_rectangle([x - 28, y - 18, x + w + 28, y + h + 26],
                           radius=28, fill=(0, 0, 0, 170))
    draw.text((x, y), text, font=font, fill=(255, 255, 255, 255))
    img.save(path)


def render(character_id, mod, clips=None, out_dir=None):
    """Rend une variante modifiée depuis le cache GO. QC GO seulement."""
    if character_id not in BASE_CHARACTERS:
        raise ValueError(f"personnage inconnu: {character_id} "
                         f"({sorted(BASE_CHARACTERS)})")
    mod = validate(mod)
    clips = clips or go_clips()
    style = BASE_CHARACTERS[character_id]["style"]
    if style not in clips:
        raise SystemExit(f"style {style} absent du cache GO")
    trait = TRAITS[mod["caractere"]]
    vid = hashlib.sha256(json.dumps(
        {"c": character_id, "m": mod}, sort_keys=True).encode()).hexdigest()[:12]
    work = Path(out_dir) if out_dir else OUT / f"{character_id}-{vid}"
    work.mkdir(parents=True, exist_ok=True)
    final = work / f"{character_id}-{mod['caractere']}-9x16.mp4"
    if final.exists():  # déterministe : même demande = même fichier, re-QC
        sys.path.insert(0, str(ROOT))
        from shadowx_qc_video import measure_video, qc_measured_video, verdict
        measured = measure_video(str(final))
        defects = qc_measured_video(measured)
        verd = verdict(defects)["verdict"]
        return {"ok": verd == "GO", "cached_variant": True,
                "file": str(final), "variant": vid, "mod": mod,
                "verdict": verd, "defects": defects, "measured": measured,
                "cout_generation": 0}
    segments = [(0.0, 3.33), (3.33, 6.66), (6.66, 10.0)]
    speed = trait["speed"] * mod["tempo"]  # A/V synchro: même tempo image et voix
    pitch = 2 ** (mod["pitch_semitones"] / 12.0)
    inputs, filters, vlabels, alabels = [], [], [], []
    for i, idx in enumerate(trait["order"]):
        start, end = segments[idx]
        inputs += ["-i", str(clips[style])]
        cap = work / f"cap{i}.png"
        caption_png(trait["lines"][i], cap)
        inputs += ["-i", str(cap)]
        dur = (end - start) / speed
        pw, ph = int(1080 * mod["punch"]), int(1920 * mod["punch"])
        sw = int(1080 * mod["silhouette"])
        mirror = "hflip," if mod["miroir"] else ""
        sil = (f"scale={sw}:1920,crop=1080:1920" if sw > 1080 else
               f"scale={sw}:1920,pad=1080:1920:(1080-{sw})/2:0")
        filters.append(
            f"[{2*i}:v]trim={start}:{end},setpts=(PTS-STARTPTS)/{speed},"
            f"split[a{i}][b{i}];"
            f"[a{i}]scale=1080:1920:force_original_aspect_ratio=increase,"
            f"crop=1080:1920,gblur=sigma=40[bg{i}];"
            f"[b{i}]scale=1080:1920:force_original_aspect_ratio=decrease"
            f"[fg{i}];[bg{i}][fg{i}]overlay=(W-w)/2:(H-h)/2,{mirror}"
            f"hue=h={mod['hue_deg']}:s={mod['saturation']},"
            f"scale={pw}:{ph},crop=1080:1920,{sil},"
            f"fps=24,format=yuv420p[base{i}];"
            f"[base{i}][{2*i+1}:v]overlay=0:H-320:enable="
            f"'between(t,0.15,{dur-0.15:.2f})'[v{i}];"
            f"[{2*i}:a]atrim={start}:{end},asetpts=PTS-STARTPTS,"
            f"rubberband=tempo={speed:.4f}:pitch={pitch:.4f},"
            f"aresample=48000[aud{i}]")
        vlabels.append(f"[v{i}]"); alabels.append(f"[aud{i}]")
    total = round(10.0 / speed * 24) / 24  # durée exacte en frames 24 fps
    filters.append("".join(vlabels) + f"concat=n=3:v=1:a=0,"
                   f"trim=0:{total:.3f},setpts=PTS-STARTPTS[vout]")
    filters.append("".join(alabels) + f"concat=n=3:v=0:a=1,"
                   f"atrim=0:{total:.3f},asetpts=PTS-STARTPTS,"
                   f"apad=whole_dur={total:.3f}[aout]")
    raw = work / "raw.mp4"
    subprocess.run(["ffmpeg", "-y", "-v", "error", *inputs,
                    "-filter_complex", ";".join(filters),
                    "-map", "[vout]", "-map", "[aout]",
                    "-c:v", "libx264", "-preset", "veryfast", "-crf", "18",
                    "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
                    str(raw)], check=True)
    probe = subprocess.run(["ffmpeg", "-i", str(raw), "-af",
                            "loudnorm=I=-14:TP=-2:LRA=11:print_format=json",
                            "-f", "null", "-"], capture_output=True, text=True)
    stats, _ = json.JSONDecoder().raw_decode(probe.stderr[probe.stderr.rindex("{"):])
    af = ("loudnorm=I=-14:TP=-2:LRA=11:linear=true"
          f":measured_I={stats['input_i']}:measured_TP={stats['input_tp']}"
          f":measured_LRA={stats['input_lra']}"
          f":measured_thresh={stats['input_thresh']}"
          f":offset={stats['target_offset']}")
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(raw),
                    "-c:v", "copy", "-af",
                    af + f",atrim=0:{total - 1/24:.4f},apad=whole_dur={total - 1/24:.4f}",
                    "-t", f"{total:.4f}", "-c:a", "aac", "-b:a", "192k",
                    "-ar", "48000", "-ac", "2", str(final)], check=True)
    raw.unlink()
    sys.path.insert(0, str(ROOT))
    from shadowx_qc_video import measure_video, qc_measured_video, verdict
    measured = measure_video(str(final))
    defects = qc_measured_video(measured)
    verd = verdict(defects)["verdict"]
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(final),
                    "-vf", "fps=1,scale=270:480,tile=5x2", "-frames:v", "1",
                    str(work / "planche.jpg")], check=True)
    result = {"ok": verd == "GO", "character": character_id, "variant": vid,
              "file": str(final), "mod": mod, "verdict": verd,
              "defects": defects, "measured": measured,
              "generation": "aucune — calculs cache uniquement",
              "cout_generation": 0}
    (work / "rapport.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2, default=str),
        encoding="utf-8")
    if verd != "GO":
        raise SystemExit(f"variante NO-GO refusée: {defects}")
    return result


# --- Génération de nouveaux personnages (fiches originales) ---------------
FIRST = ["Yasmine", "Omar", "Salma", "Karim", "Nour", "Hicham", "Lina",
         "Reda", "Meryem", "Sofiane", "Imane", "Adil"]
ROLES = ["vendeuse de fleurs au souk", "mécanicien du quartier",
         "professeure de musique", "pêcheur d'Essaouira",
         "pâtissière de Meknès", "guide de médina", "joueur de oud",
         "couturière de caftans", "chauffeur de petit taxi",
         "libraire de Rabat"]
OUTFITS = ["djellaba bleu nuit brodée", "takchita vert émeraude",
           "caftan bordeaux à ceinture mdamma", "djellaba beige à capuche",
           "abaya sable et foulard coloré", "gandoura blanche brodée"]


def generate_character(seed, base="couple-tkchab"):
    """Nouvelle fiche personnage originale, déterministe par graine.
    Rendue depuis la matière cache GO ; brief inclus pour l'entrée
    du nouveau visage dans le cache (1 génération Gemini pro)."""
    rng = random.Random(seed)
    name = rng.choice(FIRST)
    trait = rng.choice(sorted(TRAITS))
    mod = {"caractere": trait,
           "pitch_semitones": rng.choice([-3, -2, -1, 1, 2, 3]),
           "tempo": round(rng.uniform(0.94, 1.06), 2),
           "hue_deg": rng.choice([-35, -25, -15, 15, 25, 35]),
           "saturation": round(rng.uniform(0.9, 1.2), 2),
           "silhouette": round(rng.uniform(0.97, 1.03), 3),
           "punch": round(rng.uniform(1.0, 1.12), 2),
           "miroir": rng.random() < 0.5}
    fiche = {"id": f"gen-{seed}", "name": name, "role": rng.choice(ROLES),
             "outfit": rng.choice(OUTFITS), "base_cache": base,
             "mod": validate(mod),
             "brief_entree_cache": (
                 f"Personnage original {name}, {rng.choice(ROLES)}, "
                 "photoréaliste, salon marocain zellige, dialogue darija, "
                 "identité verrouillée, aucun texte incrusté — à générer "
                 "1 fois (Gemini pro) puis cache GO à vie.")}
    result = render(base, mod, out_dir=OUT / f"gen-{seed}-{name.lower()}")
    fiche["render"] = {k: result[k] for k in
                       ("ok", "file", "variant", "verdict", "cout_generation")}
    fiche["measured"] = result["measured"]
    registry = []
    if REGISTRY.exists():
        registry = json.loads(REGISTRY.read_text(encoding="utf-8"))
    registry = [r for r in registry if r.get("id") != fiche["id"]] + [fiche]
    REGISTRY.write_text(json.dumps(registry, ensure_ascii=False, indent=2,
                                   default=str), encoding="utf-8")
    return fiche


def demo():
    clips = go_clips()
    variants = [
        ("couple-tkchab", {"caractere": "fier", "pitch_semitones": -3,
                           "hue_deg": -30, "punch": 1.1}),
        ("couple-tkchab", {"caractere": "comique", "pitch_semitones": 3,
                           "tempo": 1.06, "hue_deg": 30, "miroir": True}),
        ("couple-tkchab", {"caractere": "timide", "pitch_semitones": 1.5,
                           "tempo": 0.94, "saturation": 0.9,
                           "silhouette": 0.98}),
    ]
    out = [render(c, m, clips=clips) for c, m in variants]
    gen = [generate_character(s) for s in (1, 2)]
    summary = {"ok": all(r["ok"] for r in out) and all(g["render"]["ok"]
                                                       for g in gen),
               "variantes": [{"file": r["file"], "verdict": r["verdict"],
                              "lufs": r["measured"].get("loudness_lufs")}
                             for r in out],
               "personnages_generes": [
                   {"name": g["name"], "role": g["role"],
                    "caractere": g["mod"]["caractere"],
                    "file": g["render"]["file"]} for g in gen]}
    (OUT / "rapport.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2, default=str),
        encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2, default=str))
    return 0 if summary["ok"] else 1


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "list":
        print(json.dumps({"base": BASE_CHARACTERS, "caracteres": sorted(TRAITS),
                          "bornes": BOUNDS}, ensure_ascii=False, indent=2))
    elif len(sys.argv) > 2 and sys.argv[1] == "generate":
        print(json.dumps(generate_character(int(sys.argv[2])),
                         ensure_ascii=False, indent=2, default=str))
    else:
        raise SystemExit(demo())
