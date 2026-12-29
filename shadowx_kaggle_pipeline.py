#!/usr/bin/env python3
"""ShadowX — pipeline Kaggle T4 (brief Instinct, 26 déc. 2026).

Principe: aucune génération vidéo locale (4 vCPU / 7,8 Go, aucun GPU).
Génération sur GPU Kaggle gratuit (T4 x2 16 Go, 30 h/sem, sessions 12 h)
avec modèles à poids ouverts; local = inventaire cache, audio, assemblage,
QC preuve. Aucun lancement GPU sans vérification téléphone Kaggle par Nabil:
launch() refuse tant que kaggle_phone_verified n'est pas explicitement True.

Montage/composite != génération (règle regen_not_montage). Une sortie n'est
acceptée que si la preuve mesurée passe: SyncNet, ArcFace, pHash anti-cache,
DINO fond. Mesure absente = NO-GO, jamais de valeur fabriquée.
"""
import csv
import hashlib
import json
import math
import os
import subprocess

BASE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(BASE, "data", "kaggle")
NB_DIR = os.path.join(OUT, "notebooks")
INV_DIR = os.path.join(OUT, "inventaire")

# Versions épinglées (brief Instinct vérifié 26 déc. 2026) + seeds en clair.
MODELS = {
    "keyframe": {"name": "Qwen/Qwen-Image-Edit-2511", "license": "Apache-2.0",
                 "quant": "GGUF Q3_K_S (9,2 Go) 448x800, offload sequentiel: "
                          "encodeur 8-bit seul (cuda:1 si T4x2) -> embeddings -> "
                          "destruction -> transformer seul; repli Q2_K 384x672; "
                          "JAMAIS encodeur+transformer residents (OOM 14,5 Go)",
                 "vram_gb": 14.5},
    "video_dialogue": {"name": "Wan2.2-S2V-14B", "license": "Apache-2.0",
                       "quant": "fp8+block-swap", "vram_gb": 16},
    "video_sans_dialogue": {"name": "Wan2.2-TI2V-5B", "license": "Apache-2.0",
                            "quant": "int8/offload", "vram_gb": 8,
                            "fps": 24, "frames": 121},
    "mouvement": {"name": "Wan2.2-Animate-14B", "license": "Apache-2.0",
                  "quant": "fp8 (Q4_K_S dès 8 Go)", "vram_gb": 16,
                  "modes": ["Mix", "Move"]},
    "lipsync": {"name": "MuseTalk-1.5", "license": "MIT", "vram_gb": 4},
    "voix": {"name": "Chatterbox-Multilingual-V3", "license": "MIT",
             "params": "0.5B", "languages": 23},
}
SEEDS = {"keyframe": 20261226, "plan1": 101, "plan2": 202, "plan3": 303}
KAGGLE = {"gpu": "T4 x2 16 Go", "gpu_hours_week": 30, "session_h": 12,
          "ram_gb": 30, "working_gb": 20,
          "dataset_prive": "shadowx-poids (poids+cache, hors 20 Go working)",
          "repli": ["Colab gratuit T4 (quotas non publiés)",
                    "ZeroGPU HF (5 min GPU/jour, tests légers)"]}

# Seuils preuve (brief §6-7). Audio -16 LUFS = recette Instinct assemblage;
# le QC ShadowX historique -14 LUFS reste appliqué à l'export final.
THRESHOLDS = {"lse_c_min": 6.0, "lse_d_max": 8.0, "arcface_cosine_min": 0.55,
              "arcface_std_max": 0.05, "phash_hamming_min_exclusive": 10,
              "dino_background_min": 0.85, "plans_min": 3, "plan_s_min": 4.0,
              "height": 720, "fps": 24, "lufs": -16.0}

SCRIPT = {
    "titre": "Kardouch dans le salon — famille égyptienne",
    "regles": {"plan_s": [3, 5], "mots_par_replique": [8, 14],
               "une_action_par_plan": True,
               "dialogue_verrouille_avant_generation": True,
               "sous_titres": "texte source exact, jamais modèle/ASR"},
    "plans": [
        {"plan": 1, "duree_s": 4, "seed": SEEDS["plan1"], "route": "S2V-14B",
         "action": "Kardouch assis centre canapé, regarde la mère, sourit",
         "replique": "أنا كاردوش، جبت ليكم جوس دورونج بلاصة الكنافة!",
         "locuteur": "kardouch", "intention": "arrivée comique"},
        {"plan": 2, "duree_s": 4, "seed": SEEDS["plan2"], "route": "S2V-14B",
         "action": "grand-mère rit, regarde Kardouch",
         "replique": "كاردوش كسب، نطلب كنافة تانية يا جماعة!",
         "locuteur": "grand-mere", "intention": "chute"},
        {"plan": 3, "duree_s": 4, "seed": SEEDS["plan3"],
         "route": "TI2V-5B", "action": "famille rit ensemble, plan tenu",
         "replique": None, "locuteur": None, "intention": "réaction"},
    ],
}

FICHE = {
    "id": "kardouch", "kind": "character", "status": "verified",
    "origin": "personnage original fictif ShadowX (consentement: fictif)",
    "tenue": "chemise rayée rouge/blanc, tablier vert, casquette beige",
    "role": "vendeur de jus d'orange, drôle et malin",
    "voix_reference_s": [10, 20],
    "limite_dialecte": "arabe TTS = standard; dialecte égyptien fidèle "
                       "exige une vraie voix enregistrée",
    "inconnus": ["pose assise jamais vue dans le cache"],
}


def _sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def phash64(path):
    """pHash 64 bits (DCT) via Pillow+numpy."""
    import numpy as np
    from PIL import Image
    img = Image.open(path).convert("L").resize((32, 32))
    a = np.asarray(img, dtype=float)
    # DCT-II 2D séparable, coefficients 8x8 basses fréquences.
    def dct(m):
        n = m.shape[0]
        k = np.arange(n)[:, None]
        basis = np.cos((2 * np.arange(n)[None, :] + 1) * k * math.pi
                       / (2 * n))
        return basis @ m
    low = dct(dct(a).T).T[:8, :8]
    med = np.median(low[1:, :])  # hors DC
    bits = (low > med).flatten()
    return int("".join("1" if b else "0" for b in bits), 2)


def hamming(a, b):
    return bin(a ^ b).count("1")


def _sharpness(path):
    import numpy as np
    from PIL import Image
    a = np.asarray(Image.open(path).convert("L"), dtype=float)
    lap = (-4 * a[1:-1, 1:-1] + a[:-2, 1:-1] + a[2:, 1:-1]
           + a[1:-1, :-2] + a[1:-1, 2:])
    return float(lap.var())


def _extract(video, prefix, count, start, end):
    os.makedirs(INV_DIR, exist_ok=True)
    fps = count / max(end - start, 0.1)
    pat = os.path.join(INV_DIR, prefix + "-%03d.jpg")
    r = subprocess.run(
        ["ffmpeg", "-y", "-v", "error", "-ss", str(start), "-to", str(end),
         "-i", video, "-vf", f"fps={fps:.4f},scale=720:-2", "-q:v", "2", pat],
        capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(f"ffmpeg inventaire: {r.stderr[:300]}")
    files = sorted(f for f in os.listdir(INV_DIR)
                   if f.startswith(prefix + "-") and f.endswith(".jpg"))
    return [os.path.join(INV_DIR, f) for f in files]


def build_inventory(kardouch_video=None, salon_video=None, keep=24):
    """20-40 images Kardouch + 1-3 plaques salon depuis cache GO."""
    kardouch_video = kardouch_video or os.path.join(
        BASE, "exports/sketchs-cache-only/sketch-kardouch/"
              "sketch-kardouch-9x16.mp4")
    salon_video = salon_video or os.path.join(
        BASE, "exports/sketch-famille-egyptienne/"
              "sketch-famille-egyptienne-9x16.mp4")
    for v in (kardouch_video, salon_video):
        if not os.path.isfile(v):
            raise FileNotFoundError(v)
    raw = _extract(kardouch_video, "kardouch-raw", 40, 0.3, 7.4)
    scored = sorted(((_sharpness(p), p) for p in raw), reverse=True)
    kept = []
    for sharp, p in scored:
        ph = phash64(p)
        if all(hamming(ph, k["phash"]) >= 4 for k in kept):  # diversité
            kept.append({"file": os.path.basename(p), "sharpness": round(sharp, 1),
                         "phash": ph, "sha256": _sha256(p)})
        if len(kept) >= keep:
            break
    for _, p in scored:
        if os.path.basename(p) not in {k["file"] for k in kept}:
            os.remove(p)
    for k in kept:
        new = os.path.join(INV_DIR, k["file"].replace("kardouch-raw",
                                                     "kardouch"))
        os.replace(os.path.join(INV_DIR, k["file"]), new)
        k["file"] = os.path.basename(new)
    plates = _extract(salon_video, "salon-plaque", 3, 1.0, 8.5)
    plate_rows = [{"file": os.path.basename(p), "phash": phash64(p),
                   "sha256": _sha256(p)} for p in plates]
    manifest = {"kardouch_images": kept, "salon_plaques": plate_rows,
                "fiche": FICHE, "script": SCRIPT, "seeds": SEEDS,
                "models": MODELS, "kaggle": KAGGLE,
                "sources_go": [os.path.relpath(kardouch_video, BASE),
                               os.path.relpath(salon_video, BASE)],
                "quarantaine_utilisee": False}
    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(OUT, "inventaire.json"), "w",
              encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=1)
    with open(os.path.join(OUT, "fiche-kardouch.json"), "w",
              encoding="utf-8") as f:
        json.dump(FICHE, f, ensure_ascii=False, indent=1)
    with open(os.path.join(OUT, "script.json"), "w", encoding="utf-8") as f:
        json.dump(SCRIPT, f, ensure_ascii=False, indent=1)
    with open(os.path.join(OUT, "seeds.json"), "w", encoding="utf-8") as f:
        json.dump({"seeds": SEEDS, "models": MODELS}, f,
                  ensure_ascii=False, indent=1)
    return manifest


STAGES = [
    ("01-keyframe-qwen", "keyframe",
     "Qwen-Image-Edit-2511 GGUF: Kardouch assis canapé depuis image "
     "Kardouch + plaque salon, 3 variantes, garder la meilleure."),
    ("02-voix-chatterbox", "voix",
     "Chatterbox Multilingual V3: répliques verrouillées script.json, "
     "10-20 s voix référence Kardouch, WAV mono. Dialecte égyptien "
     "fidèle = vraie voix, TTS arabe = standard (limite annoncée)."),
    ("03-video-wan", "video_dialogue",
     "Plan dialogue: Wan2.2-S2V-14B fp8+block-swap, keyframe+audio, "
     "480p d'abord. Plan sans dialogue: TI2V-5B 720p24. Mouvement "
     "exact: Animate-14B Move depuis plan cache (aucun pixel copié)."),
    ("04-lipsync-musetalk", "lipsync",
     "MuseTalk 1.5 (MIT, 4 Go) si S2V non utilisé, plans parlés seuls. "
     "LatentSync 1.6 exclu: 18 Go > T4."),
    ("05-qc-preuve", None,
     "SyncNet LSE-C/D, ArcFace cosine, pHash vs cache, DINO fond, "
     "CSV preuve par plan + sha256. Échec = régénérer autre seed."),
]


def build_notebooks():
    """Un notebook Kaggle par étape, versions/seeds épinglés, aucun run."""
    os.makedirs(NB_DIR, exist_ok=True)
    paths = []
    for slug, model_key, desc in STAGES:
        model = MODELS.get(model_key) if model_key else None
        cells = [
            {"cell_type": "markdown", "metadata": {},
             "source": [f"# ShadowX Kaggle — {slug}\n", desc + "\n",
                        "Poids/cache: Dataset privé Kaggle "
                        "(hors 20 Go working). Sorties: /kaggle/working. "
                        "Save Version à chaque run. fp16/GGUF forcés "
                        "(T4: ni bf16 ni fp8 matériel)."]},
            {"cell_type": "code", "execution_count": None, "metadata": {},
             "outputs": [],
             "source": [
                 "import json\n",
                 f"MODEL = {json.dumps(model, ensure_ascii=False)}\n",
                 f"SEEDS = {json.dumps(SEEDS)}\n",
                 "SCRIPT = json.load(open('/kaggle/input/"
                 "shadowx-poids/script.json'))\n",
                 "assert MODEL is None or MODEL['license'] in "
                 "('Apache-2.0', 'MIT')\n",
                 "# Étapes modèle: voir KAGGLE-INSTINCT.md; "
                 "ne pas lancer sans vérification téléphone Kaggle.\n"]},
        ]
        nb = {"cells": cells, "metadata": {"kernelspec": {
            "display_name": "Python 3", "language": "python",
            "name": "python3"}}, "nbformat": 4, "nbformat_minor": 5}
        path = os.path.join(NB_DIR, slug + ".ipynb")
        with open(path, "w", encoding="utf-8") as f:
            json.dump(nb, f, ensure_ascii=False, indent=1)
        paths.append(path)
    return paths


def evaluate_proof(rows):
    """rows: mesures par plan. Absent = NO-GO. Retourne verdict chiffré."""
    t = THRESHOLDS
    failures = []
    if len(rows) < t["plans_min"]:
        failures.append(f"plans {len(rows)} < {t['plans_min']}")
    for i, r in enumerate(rows, 1):
        def need(key, ok, label):
            if r.get(key) is None:
                failures.append(f"plan{i} {label}: mesure absente")
            elif not ok(r[key]):
                failures.append(f"plan{i} {label}: {r[key]} hors seuil")
        need("duree_s", lambda v: v >= t["plan_s_min"], "durée")
        if r.get("dialogue", True):
            need("lse_c", lambda v: v >= t["lse_c_min"], "LSE-C")
            need("lse_d", lambda v: v <= t["lse_d_max"], "LSE-D")
        need("arcface_cosine", lambda v: v >= t["arcface_cosine_min"],
             "ArcFace cosine")
        need("arcface_std", lambda v: v < t["arcface_std_max"],
             "ArcFace écart-type")
        need("phash_hamming_min",
             lambda v: v > t["phash_hamming_min_exclusive"],
             "pHash anti-cache")
        need("dino_background", lambda v: v >= t["dino_background_min"],
             "DINO fond")
        need("height", lambda v: v >= t["height"], "hauteur")
        need("fps", lambda v: v == t["fps"], "fps")
    return {"ok": not failures, "failures": failures, "thresholds": t,
            "plans": len(rows)}


def write_proof_csv(rows, path=None):
    path = path or os.path.join(OUT, "preuve-plans.csv")
    fields = ["plan", "seed", "model", "model_sha256", "gpu_minutes",
              "duree_s", "dialogue", "lse_c", "lse_d", "arcface_cosine",
              "arcface_std", "phash_hamming_min", "dino_background",
              "height", "fps", "file_sha256"]
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)
    return path


def launch(kaggle_phone_verified=False):
    if not kaggle_phone_verified:
        return {"ok": False, "launched": False,
                "reason": "vérification téléphone Kaggle par Nabil requise; "
                          "aucun lancement GPU"}
    return {"ok": True, "launched": False,
            "reason": "prêt: lancer les notebooks Kaggle dans l'ordre "
                      "01→05 (action manuelle/compte Nabil)"}


def status():
    inv_path = os.path.join(OUT, "inventaire.json")
    inv = {}
    if os.path.isfile(inv_path):
        with open(inv_path, encoding="utf-8") as f:
            inv = json.load(f)
    notebooks = sorted(os.listdir(NB_DIR)) if os.path.isdir(NB_DIR) else []
    n_k = len(inv.get("kardouch_images", []))
    n_p = len(inv.get("salon_plaques", []))
    ok = (20 <= n_k <= 40 and 1 <= n_p <= 3 and len(notebooks) == 5
          and not launch()["launched"]
          and all(m["license"] in ("Apache-2.0", "MIT")
                  for m in MODELS.values()))
    return {"ok": ok, "kardouch_images": n_k, "salon_plaques": n_p,
            "notebooks": notebooks, "gpu_launched": False,
            "phone_verification_required": True}


if __name__ == "__main__":
    manifest = build_inventory()
    nbs = build_notebooks()
    print(json.dumps({"kardouch_images": len(manifest["kardouch_images"]),
                      "salon_plaques": len(manifest["salon_plaques"]),
                      "notebooks": [os.path.basename(p) for p in nbs],
                      "status": status()}, ensure_ascii=False, indent=1))
