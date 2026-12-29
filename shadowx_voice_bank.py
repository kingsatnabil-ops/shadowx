#!/usr/bin/env python3
"""ShadowX — banque de voix Gemini déjà générées (ordre Nabil 26 déc. 2026).

« Il faut profiter des voix déjà générées par Gemini sur d'autres
vidéos par ShadowX. »

Principe : chaque réplique GO déjà générée par Gemini est extraite
telle quelle (audio exact, jamais TTS, jamais clone) dans une banque
par personnage, avec son texte arabe exact vérifié (faster-whisper
concordant à l'ingest) et ses bornes dans la vidéo source brute
(sans sous-titres incrustés).

Nouveaux scénarios = réassemblage de segments voix exacts venus de
vidéos différentes. Règle bouche (permanente) : un segment voix ne
peut être posé que sur (a) son propre plan source — audio+image du
même segment, bouche synchronisée d'origine — ou (b) un plan
réaction/objet/dos sans bouche qui parle. Jamais une voix Gemini
sur la bouche d'un autre plan/personnage : ce serait le défaut
lip-sync rejeté le 26 déc. 2026. Sous-titre = texte exact de la
voix, mot pour mot. Étiquette honnête : recomposition L1/L2,
jamais génération/régénération.
"""
import hashlib
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
WORKSPACE = ROOT.parents[2]
BANK_DIR = ROOT / "data" / "voice-bank"
BANK_JSON = ROOT / "data" / "voice-bank.json"
OUT = ROOT / "exports" / "voix-gemini-banque"

# Sources brutes Gemini (sans sous-titres incrustés), clips GO ingérés.
SRC_QARDOUCH = ("browser_downloads/sess-2458897125/"
                "browser-download-20261226T154432.288735993Z-2-"
                "gemini_generated_video_c480d5ab.mp4")
SRC_FAMILLE = ("browser_downloads/sess-3564272338/"
               "browser-download-20261226T122714.644637187Z-0-"
               "gemini_generated_video_002760e0.mp4")
SRC_FAMILLE_KARDOUCH = ("browser_downloads/sess-2891636614/"
                        "browser-download-20261226T153949.782854691Z-1-"
                        "gemini_generated_video_e1a517fe.mp4")
SRC_VENDEUR = ("browser_downloads/sess-2977518181/"
               "browser-download-20261225T223243.835354644Z-0-"
               "gemini_generated_video_70c3a837.mp4")

# Bornes = timeline de la source brute. Dérivées des rapports
# d'ingest GO (exports/*/rapport.json) : famille et قردوش exportés
# après trim de 1,0 s ; vendeur segment retenu 10,175-17,80 s de la
# source ; famille+kardouch sans trim. Texte = sous-titre arabe
# exact vérifié à l'ingest (voix = sous-titre).
SEGMENTS = [
    # --- Famille égyptienne (salon du Caire) ---
    {"id": "mere-egyptienne-konafa", "character": "mere-famille-egyptienne",
     "name_ar": "الأم", "source": SRC_FAMILLE, "start_s": 1.26, "end_s": 3.61,
     "text": "يا جماعة، مين أكل آخر حتة كنافة؟", "dialect": "egyptien",
     "role": "demande"},
    {"id": "fils-egyptien-mesteniyani", "character": "fils-famille-egyptienne",
     "name_ar": "الابن", "source": SRC_FAMILLE, "start_s": 4.74, "end_s": 7.11,
     "text": "أنا يا حبيبي، دي كانت مستنياني", "dialect": "egyptien",
     "role": "aveu"},
    {"id": "grandmere-egyptienne-tetkessef",
     "character": "grandmere-famille-egyptienne", "name_ar": "الجدة",
     "source": SRC_FAMILLE, "start_s": 7.60, "end_s": 9.40,
     "text": "تتكسف؟ نطلب كنافة تانية!", "dialect": "egyptien",
     "role": "chute"},
    # --- قردوش singe + famille (salon du Caire) ---
    {"id": "mere-qardouch-konafa", "character": "mere-famille-egyptienne",
     "name_ar": "الأم", "source": SRC_QARDOUCH, "start_s": 1.30, "end_s": 3.70,
     "text": "يا جماعة، مين أكل آخر حتة كنافة؟", "dialect": "egyptien",
     "role": "demande"},
    {"id": "qardouch-akaltaha", "character": "kardouch", "name_ar": "قردوش",
     "source": SRC_QARDOUCH, "start_s": 4.20, "end_s": 6.80,
     "text": "أنا قردوش، أكلتها ولسه عايز تانية!", "dialect": "egyptien",
     "role": "aveu"},
    {"id": "grandmere-qardouch-keseb",
     "character": "grandmere-famille-egyptienne", "name_ar": "الجدة",
     "source": SRC_QARDOUCH, "start_s": 7.20, "end_s": 9.65,
     "text": "قردوش كسب، نطلب كنافة تانية!", "dialect": "egyptien",
     "role": "chute"},
    # --- كاردوش vendeur assis salon (famille) ---
    {"id": "vendeur-ana-kardouch", "character": "kardouch-vendeur-jus",
     "name_ar": "كاردوش بائع العصير", "source": SRC_FAMILLE_KARDOUCH,
     "start_s": 2.90, "end_s": 3.95, "text": "أنا كاردوش!",
     "dialect": "egyptien", "role": "presentation"},
    {"id": "vendeur-jus-blasetha", "character": "kardouch-vendeur-jus",
     "name_ar": "كاردوش بائع العصير", "source": SRC_FAMILLE_KARDOUCH,
     "start_s": 3.98, "end_s": 6.60,
     "text": "جبت ليكم جوس دورونج بلاصتها!", "dialect": "egyptien-darija",
     "role": "solution"},
    # --- كاردوش vendeur au stand + Zineb ---
    {"id": "vendeur-ahsan-jus", "character": "kardouch-vendeur-jus",
     "name_ar": "كاردوش بائع العصير", "source": SRC_VENDEUR,
     "start_s": 10.40, "end_s": 12.83,
     "text": "أنا كاردوش، أحسن جوس دورونج في المدينة", "dialect": "darija",
     "role": "presentation"},
    {"id": "vendeur-jarbou", "character": "kardouch-vendeur-jus",
     "name_ar": "كاردوش بائع العصير", "source": SRC_VENDEUR,
     "start_s": 12.83, "end_s": 13.77, "text": "جرّبو، غادي ترجعو!",
     "dialect": "darija", "role": "accroche"},
    {"id": "zineb-wahad-kbir", "character": "zineb", "name_ar": "زينب",
     "source": SRC_VENDEUR, "start_s": 13.77, "end_s": 17.39,
     "text": "واخا أ كاردوش، دير ليا واحد كبير بلا سكر", "dialect": "darija",
     "role": "commande"},
]

BY_ID = {s["id"]: s for s in SEGMENTS}

# Nouveau scénario assemblé depuis la banque : كنافة ولا عصير ؟
# Segments venus de 3 vidéos Gemini différentes, ordre nouveau,
# chaque voix sur son propre plan (bouche synchrone d'origine).
SCENARIO_TEST = {
    "name": "konafa-wala-asir",
    "titre": "كنافة ولا عصير؟",
    "nature": ("recomposition voix Gemini banque : segments voix exacts "
               "de 3 vidéos différentes, ordre nouveau, chaque voix sur "
               "son plan source (bouche synchrone d'origine), "
               "sous-titres arabes exacts = voix, pas une génération"),
    "segments": [
        "mere-egyptienne-konafa",      # demande : qui a mangé la كنافة ?
        "vendeur-ahsan-jus",           # كاردوش vendeur se présente
        "qardouch-akaltaha",           # قردوش avoue
        "vendeur-jus-blasetha",        # le vendeur propose le jus à la place
        "zineb-wahad-kbir",            # Zineb commande un grand sans sucre
        "grandmere-qardouch-keseb",    # chute : قردوش a gagné
    ],
}


def _sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def build_bank():
    """Extrait chaque réplique en WAV 48 kHz exact + manifeste."""
    BANK_DIR.mkdir(parents=True, exist_ok=True)
    entries = []
    for seg in SEGMENTS:
        src = WORKSPACE / seg["source"]
        if not src.exists():
            raise SystemExit(f"source Gemini absente: {src}")
        out_dir = BANK_DIR / seg["character"]
        out_dir.mkdir(parents=True, exist_ok=True)
        wav = out_dir / f"{seg['id']}.wav"
        subprocess.run(
            ["ffmpeg", "-y", "-v", "error", "-ss", str(seg["start_s"]),
             "-to", str(seg["end_s"]), "-i", str(src), "-vn",
             "-ar", "48000", "-ac", "2", str(wav)], check=True)
        entries.append({**seg, "wav": str(wav.relative_to(ROOT)),
                        "wav_sha256": _sha(wav),
                        "duration_s": round(seg["end_s"] - seg["start_s"], 3),
                        "voice_source": "gemini_generated_exact",
                        "tts": False, "clone": False})
    bank = {"schema": "shadowx-voice-bank-1",
            "rule": ("voix Gemini déjà générées réutilisables telles "
                     "quelles par personnage ; jamais TTS/clone ; "
                     "voix posée seulement sur son plan source ou "
                     "plan réaction/objet sans bouche qui parle ; "
                     "sous-titre = texte exact de la voix"),
            "characters": sorted({e["character"] for e in entries}),
            "segments": entries}
    BANK_JSON.write_text(json.dumps(bank, ensure_ascii=False, indent=2),
                         encoding="utf-8")
    return bank


def validate_plan(plan):
    """Plan = liste de dicts {segment_id, caption, visual}.

    visual: 'source' (plan d'origine du segment) ou 'reaction'
    (objet/dos/réaction, bouche qui ne parle pas). Tout le reste
    est refusé : voix Gemini sur bouche étrangère = désync.
    """
    errors = []
    for i, shot in enumerate(plan):
        seg = BY_ID.get(shot.get("segment_id"))
        if seg is None:
            errors.append(f"plan {i}: segment voix inconnu "
                          f"{shot.get('segment_id')!r} (banque seulement)")
            continue
        if shot.get("caption") != seg["text"]:
            errors.append(f"plan {i}: sous-titre != voix exacte "
                          f"({shot.get('caption')!r} != {seg['text']!r})")
        visual = shot.get("visual")
        if visual not in ("source", "reaction"):
            errors.append(
                f"plan {i}: voix Gemini {seg['id']} sur visuel "
                f"{visual!r} refusée — seulement son plan source "
                "(bouche synchrone d'origine) ou réaction/objet "
                "sans bouche qui parle")
        if shot.get("tts") or shot.get("clone"):
            errors.append(f"plan {i}: TTS/clone interdit, voix Gemini "
                          "exacte seulement")
    return errors


def assemble(scenario=SCENARIO_TEST):
    from shadowx_cache_recompose import caption_png, planche, qc
    plan = [{"segment_id": sid, "caption": BY_ID[sid]["text"],
             "visual": "source"} for sid in scenario["segments"]]
    errors = validate_plan(plan)
    if errors:
        raise SystemExit("plan voix banque refusé: " + "; ".join(errors))
    work = OUT / scenario["name"]
    work.mkdir(parents=True, exist_ok=True)
    inputs, filters, vlabels, alabels = [], [], [], []
    timings, t = [], 0.0
    for i, sid in enumerate(scenario["segments"]):
        seg = BY_ID[sid]
        src = WORKSPACE / seg["source"]
        inputs += ["-i", str(src)]
        cap = work / f"cap{i}.png"
        caption_png(seg["text"], cap)
        inputs += ["-i", str(cap)]
        dur = seg["end_s"] - seg["start_s"]
        # Cadrages variés (large / punch gauche / punch droite).
        zoom = ["scale=1080:1920",
                "scale=1188:2112,crop=1080:1920:0:96",
                "scale=1188:2112,crop=1080:1920:108:96"][i % 3]
        filters.append(
            f"[{2*i}:v]trim={seg['start_s']}:{seg['end_s']},"
            f"setpts=PTS-STARTPTS,{zoom},fps=24,format=yuv420p[base{i}];"
            f"[base{i}][{2*i+1}:v]overlay=0:H-320:enable="
            f"'between(t,0.15,{dur-0.15:.2f})'[v{i}];"
            f"[{2*i}:a]atrim={seg['start_s']}:{seg['end_s']},"
            f"asetpts=PTS-STARTPTS,aresample=48000[aud{i}]")
        vlabels.append(f"[v{i}]")
        alabels.append(f"[aud{i}]")
        timings.append({"de_s": round(t, 2), "a_s": round(t + dur, 2),
                        "segment_id": sid, "character": seg["character"],
                        "texte": seg["text"]})
        t += dur
    n = len(scenario["segments"])
    filters.append("".join(vlabels) + f"concat=n={n}:v=1:a=0[vout]")
    filters.append("".join(alabels) + f"concat=n={n}:v=0:a=1[aout]")
    raw = work / "raw.mp4"
    subprocess.run(
        ["ffmpeg", "-y", "-v", "error", *inputs,
         "-filter_complex", ";".join(filters),
         "-map", "[vout]", "-map", "[aout]",
         "-c:v", "libx264", "-preset", "veryfast", "-crf", "18",
         "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
         str(raw)], check=True)
    # Loudnorm mesuré 2 passes -14 LUFS / TP -2.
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
    final = work / f"{scenario['name']}-9x16.mp4"
    subprocess.run(
        ["ffmpeg", "-y", "-v", "error", "-i", str(raw), "-c:v", "copy",
         "-af", af, "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
         "-ac", "2", str(final)], check=True)
    raw.unlink()
    measured, defects, verd = qc(final)
    planche(final, work / "planche.jpg")
    (work / "sous-titres-arabes-exacts.txt").write_text(
        "\n".join(f"{x['de_s']:.2f}-{x['a_s']:.2f}  {x['texte']}"
                  for x in timings), encoding="utf-8")
    rapport = {"titre": scenario["titre"], "nature": scenario["nature"],
               "level": "L1/L2 recomposition voix banque",
               "is_generation": False, "tts": False,
               "dialogues": timings, "file": str(final),
               "sha256": _sha(final), "verdict": verd,
               "defects": defects, "measured": measured,
               "published": False,
               "limite": ("voix et plans Gemini d'origine réassemblés "
                          "en scénario nouveau ; aucun nouveau visage, "
                          "aucune nouvelle réplique ; jugement final "
                          "à Nabil")}
    (work / "rapport.json").write_text(
        json.dumps(rapport, ensure_ascii=False, indent=2, default=str),
        encoding="utf-8")
    return rapport


def status():
    ok = BANK_JSON.exists()
    bank = json.loads(BANK_JSON.read_text(encoding="utf-8")) if ok else {}
    segs = bank.get("segments", [])
    wav_ok = ok and all(
        (ROOT / e["wav"]).exists()
        and _sha(ROOT / e["wav"]) == e["wav_sha256"] for e in segs)
    plan_errors = validate_plan(
        [{"segment_id": s, "caption": BY_ID[s]["text"],
          "visual": "source"} for s in SCENARIO_TEST["segments"]])
    bad = validate_plan([{"segment_id": "qardouch-akaltaha",
                          "caption": BY_ID["qardouch-akaltaha"]["text"],
                          "visual": "autre-bouche"}])
    return {"ok": bool(ok and wav_ok and not plan_errors and bad),
            "segments": len(segs),
            "characters": bank.get("characters", []),
            "wav_hash_ok": wav_ok, "scenario_plan_errors": plan_errors,
            "foreign_mouth_refused": bool(bad)}


def main(argv=None):
    bank = build_bank()
    print(f"banque voix Gemini: {len(bank['segments'])} répliques, "
          f"{len(bank['characters'])} personnages "
          f"{bank['characters']}")
    rapport = assemble()
    print(rapport["titre"], rapport["verdict"],
          rapport["measured"].get("loudness_lufs"),
          rapport["measured"].get("true_peak_dbtp"),
          rapport["file"])
    v = rapport["verdict"]
    return 0 if (v == "GO" or v.get("verdict") == "GO") else 1


if __name__ == "__main__":
    sys.exit(main())


# Nouveau personnage singe anthropomorphe original, dans l'esprit
# قردوش TikTok mais sans copie : ni dialogue prière/polygamie, ni
# prêt/condition vulgaire. Candidat requires_cache_face : jamais
# servi/nommé en caption avant son clip GO propre (Gemini après
# réinitialisation limite, ou Wan Kaggle). En attendant, sa voix de
# référence = segment Gemini قردوش de la banque (même famille de
# voix, pas un clone), scénario prêt à générer.
NEW_CHARACTER = {
    "id": "maimoun", "name": "ميمون", "name_fr": "Maimoun",
    "synthetic": True, "real_person": False, "status": "candidat",
    "requires_cache_face": True,
    "role": "cousin de قردوش, livreur de pain du quartier, toujours pressé",
    "caractere": ["malin", "bavard", "chaleureux"],
    "voice_bank_reference": "qardouch-akaltaha",
    "tenue": "singe anthropomorphe, hoodie bleu pétrole, casquette "
             "orange à l'envers, sac de livraison en toile",
    "physique": "singe original plus petit que قردوش, oreilles plus "
                "grandes, museau clair, yeux verts, sourire de travers",
    "relations": {"kardouch": "cousins, rivalité gourmande",
                  "kardouch-vendeur-jus": "client qui négocie le jus"},
    "lieux": ["cafe", "salon-marocain", "rue-medina"],
    "scenario_nouveau": {
        "titre": "ميمون والخبز السخون",
        "mecanique": "demande concrete -> refus -> condition absurde "
                     "2 temps -> chute boucle, darija propre",
        "dialogues": [
            {"speaker": "ميمون",
             "text": "أنا ميمون، جبت الخبز السخون، شكون غادي يخلص؟"},
            {"speaker": "كاردوش بائع العصير",
             "text": "أنا نخلص، بشرط تعطيني أول خبزة"},
            {"speaker": "ميمون",
             "text": "وإلا الخبز يبرد، وتبقى بلا فطور"},
            {"speaker": "زينب",
             "text": "صافي، الخبز عليا والعصير عليك يا ميمون"},
            {"speaker": "ميمون",
             "text": "ميمون كسب، الخبز السخون ما كيستناش!"},
        ],
        "copie_tiktok": False,
    },
    "prompt_generation": (
        "Photorealistic vertical 9:16 video, 10 seconds, one fixed "
        "shot, Moroccan cafe terrace, warm morning light. Original "
        "fictional anthropomorphic monkey Maimoun (ميمون), smaller "
        "than his cousin, big ears, light muzzle, green eyes, teal "
        "hoodie, orange cap backwards, canvas delivery bag with "
        "warm bread, sitting at a small round table with a juice "
        "seller. Clean family humour, exact darija dialogue given, "
        "no burned-in text, no logo, no real person, no protected "
        "character."),
    "cache_entry": ("GO seulement après QC preuve (identité, "
                    "sous-titres arabes exacts = voix, planche relue) ; "
                    "candidat jamais servi/nommé avant"),
}
