#!/usr/bin/env python3
"""ShadowX — worker génération durable, voie photoréaliste gratuite
(28 déc. 2026, durci le même jour — volet B).

Chaîne 0 €, aucun fournisseur payant :
  1. Cache L0 immédiat, étiqueté cache (jamais vendu comme neuf).
  2. Moteur local CPU `shadowx_new_video.py` : nouvelles vidéos 2D
     immédiates, étiquetées, pas photoréalistes (fallback).
  3. Kaggle GPU gratuit headless (compte nabilkingsat, vérifié
     téléphone 26 déc. 2026, quota ~30 h/sem, T4 x2 16 Go) :
     `kaggle kernels push` -> `status` -> `output`, aucun navigateur.
     Modèle Wan2.2 TI2V-5B int8 via Wan2GP. Interface headless RÉELLE
     de Wan2GP : `wgp.py --process <settings.json> --output-dir <dir>`
     (docs/CLI.md du dépôt Wan2GP ; `--prompt/--output` n'existent
     pas — bug corrigé). Le kernel découvre le `model_type` 5B dans
     les `defaults/*.json` du clone et ne passe que des flags
     présents dans `wgp.py --help` ; il échoue bruyamment sinon.
  4. Flow/Gemini manuel : clips héros + tout dialogue exact.

Limite structurante, appliquée par `classify_job` : TI2V-5B est MUET
(~5 s, 121 images). Un job qui exige dialogue exact / lip-sync /
voix / sous-titres = voix n'est JAMAIS mis dans un package TI2V :
il est routé S2V+MuseTalk (kernel non implémenté) ou Gemini/Flow.
Le premier run est un run de VALIDATION 1 clip : `push --go` refuse
tout batch > 1 tant qu'un clip de validation n'a pas été ingéré QC GO.

Garde-fous :
  - paid=false partout ; routage dépense = shadowx_fournisseurs_gpu.
  - Le jeton Kaggle n'est JAMAIS lu ni affiché : existence + taille
    > 0 du fichier seulement (`~/.kaggle/kaggle.json` ou
    `access_token`, déposés par Nabil via la voie sécurisée).
  - Quota hebdo réservé AVANT push (remboursé si le push échoue),
    écritures atomiques + verrou, push idempotent par hash de
    package (pas de double run / double débit sans --force).
  - job_id validé (anti path-traversal) partout où il devient un
    nom de fichier, côté local comme côté kernel.
  - Ingest = quarantaine QC d'abord : SHA-256 obligatoire, ffprobe
    (durée/résolution/fps/audio), nouveauté pHash vs inbox,
    orientation vs prompt, image non noire/plate, dialogue =
    NO-GO (lip-sync non mesuré). GO -> inbox/ + <job>.qc.json ;
    NO-GO -> inbox/quarantine/. Jamais d'entrée cache directe.

CLI :
  python3 shadowx_generation_worker.py doctor
  python3 shadowx_generation_worker.py plan [--batch 8]
  python3 shadowx_generation_worker.py package [--batch 1]
  python3 shadowx_generation_worker.py validate
  python3 shadowx_generation_worker.py push [--go] [--force]
  python3 shadowx_generation_worker.py status
  python3 shadowx_generation_worker.py pull
  python3 shadowx_generation_worker.py ingest <dossier_sortie>
  python3 shadowx_generation_worker.py fallback "prompt" [--go]
"""
import hashlib
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time

try:
    import fcntl
except ImportError:  # pragma: no cover - cible Linux
    fcntl = None

BASE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(BASE, "data")
PKG_DIR = os.path.join(DATA, "kaggle-worker", "kernel")
OUT_DIR = os.path.join(DATA, "kaggle-worker", "output")
STATE_FILE = os.path.join(DATA, "kaggle-worker", "state.json")
INBOX = os.path.join(BASE, "inbox")
QUARANTINE = os.path.join(INBOX, "quarantine")
QUOTA_FILE = os.path.join(DATA, "generation-quota.json")
QUEUE_FILE = os.path.join(BASE, "exports", "autolearn", "queue.json")
JOBS_FILE = os.path.join(DATA, "pipeline-jobs.json")

KAGGLE_USER = "nabilkingsat"
KERNEL_SLUG = "shadowx-wan-batch"
KERNEL_REF = f"{KAGGLE_USER}/{KERNEL_SLUG}"

JOB_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,127}$")
MAX_BATCH = 32
MAX_PROMPT_CHARS = 8000
SEGMENT_S = 5.04          # 121 images / 24 fps, recette Colab 15 déc.
MIN_CLIP_S = 3.0
MAX_CLIP_S = 65.0         # règle renouvellement ShadowX
PHASH_DUP_HAMMING = 10    # <= 10 = doublon (seuil KAGGLE-INSTINCT)

PROVIDERS = [
    {"id": "cache", "kind": "L0", "paid": False, "auto": True,
     "note": "réponse immédiate étiquetée cache, jamais vendue comme neuve"},
    {"id": "shadowx-local", "kind": "generation-locale", "paid": False,
     "auto": True, "gpu": None,
     "note": "fabrique de NOUVELLES vidéos immédiatement sur CPU "
             "(animation 2D, aucun pixel du cache) via "
             "shadowx_new_video.py; étiquetée, pas photoréaliste"},
    {"id": "kaggle-wan", "kind": "L3", "paid": False, "auto": True,
     "gpu": "T4 x2 16 Go", "quota_h_week": 30, "min_per_clip_est": 15,
     "overhead_min_per_run": 10, "batch_default": 8,
     "model": "Wan2.2 TI2V-5B int8 (Apache-2.0) via Wan2GP headless "
              "--process settings.json; MUET, ~5 s/segment",
     "note": "voie photoréaliste par défaut SANS dialogue; "
             "dialogue exact = S2V/MuseTalk ou Gemini/Flow"},
    {"id": "flow-gemini", "kind": "L3", "paid": False, "auto": False,
     "note": "paquet manuel, clips héros et dialogue exact, crédits mensuels"},
    {"id": "zerogpu-hf", "kind": "L3", "paid": False, "auto": False,
     "quota_min_day": 5,
     "note": "écarté pour la vidéo: 5 min GPU/jour gratuit, tests légers"},
]
KAGGLE = next(p for p in PROVIDERS if p["id"] == "kaggle-wan")

_DIALOGUE_KINDS = {"face", "voice_atoms", "dialogue", "lipsync"}
_DIALOGUE_MARKERS = (
    "dit exactement", "répliques", "repliques", "lip-sync", "lip sync",
    "lipsync", "lip movement", "sous-titres arabes intégrés",
    "voix mot pour mot", "dialogue exactly", "clear lip",
    "arguing in moroccan darija", "argument in moroccan darija",
)


def _now():
    return time.time()


def _week_start(ts=None):
    ts = _now() if ts is None else ts
    lt = time.localtime(ts)
    monday = ts - (lt.tm_wday * 86400 + lt.tm_hour * 3600
                   + lt.tm_min * 60 + lt.tm_sec)
    return time.strftime("%Y-%m-%d", time.localtime(monday))


def _atomic_write_json(path, data):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(os.path.abspath(path)),
                               suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=1)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def _sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


class _FileLock:
    """Verrou inter-processus (quota/état) ; no-op sans fcntl."""

    def __init__(self, path):
        self.path = path + ".lock"
        self.fd = None

    def __enter__(self):
        os.makedirs(os.path.dirname(os.path.abspath(self.path)),
                    exist_ok=True)
        self.fd = os.open(self.path, os.O_CREAT | os.O_RDWR, 0o644)
        if fcntl is not None:
            fcntl.flock(self.fd, fcntl.LOCK_EX)
        return self

    def __exit__(self, *exc):
        if self.fd is not None:
            if fcntl is not None:
                fcntl.flock(self.fd, fcntl.LOCK_UN)
            os.close(self.fd)
            self.fd = None
        return False


# ---------------------------------------------------------------- quota
def load_quota():
    try:
        with open(QUOTA_FILE, encoding="utf-8") as f:
            q = json.load(f)
    except (OSError, ValueError):
        q = {}
    if not isinstance(q, dict) or q.get("week_start") != _week_start():
        return {"week_start": _week_start(), "minutes_used": 0, "runs": []}
    used = q.get("minutes_used")
    if (not isinstance(used, (int, float)) or isinstance(used, bool)
            or not math.isfinite(used) or used < 0):
        used = KAGGLE["quota_h_week"] * 60  # registre corrompu = plein
        q["quota_corrompu"] = True
    q["minutes_used"] = used
    if not isinstance(q.get("runs"), list):
        q["runs"] = []
    return q


def save_quota(q):
    _atomic_write_json(QUOTA_FILE, q)


def quota_remaining_min(q=None):
    q = load_quota() if q is None else q
    return KAGGLE["quota_h_week"] * 60 - q.get("minutes_used", 0)


def estimate_batch_min(n_clips):
    if not isinstance(n_clips, int) or n_clips < 0:
        raise ValueError("n_clips doit être un entier >= 0")
    return KAGGLE["overhead_min_per_run"] + n_clips * KAGGLE["min_per_clip_est"]


def _check_batch(batch):
    if (not isinstance(batch, int) or isinstance(batch, bool)
            or not 1 <= batch <= MAX_BATCH):
        raise ValueError(f"batch doit être un entier entre 1 et {MAX_BATCH}")
    return batch


# ------------------------------------------------------- classification
def valid_job_id(job_id):
    return (isinstance(job_id, str) and bool(JOB_ID_RE.match(job_id))
            and ".." not in job_id)


def classify_job(job):
    """Un job TI2V doit être muet et tenir en segments de ~5 s.

    Retourne {ti2v_eligible, dialogue_required, route, reasons,
    orientation, duree_demandee_s, segments_estimes}."""
    prompt = (job.get("prompt") or "")
    low = prompt.lower()
    kind = (job.get("kind") or "").lower()
    dialogue = kind in _DIALOGUE_KINDS or any(
        m in low for m in _DIALOGUE_MARKERS)
    orientation = ("9:16" if "9:16" in prompt else
                   "16:9" if "16:9" in prompt else None)
    m = re.search(r"(\d+(?:[.,]\d+)?)\s*(?:s\b|seconds?\b|secondes?\b)",
                  low)
    duree = float(m.group(1).replace(",", ".")) if m else None
    segments = (max(1, math.ceil(duree / SEGMENT_S)) if duree else 1)
    reasons = []
    if dialogue:
        reasons.append(
            "dialogue exact/lip-sync/voix exigés : TI2V-5B est muet, "
            "route S2V+MuseTalk (kernel non implémenté) ou Gemini/Flow")
    if segments > 1:
        reasons.append(
            f"durée demandée {duree:g} s > segment {SEGMENT_S} s : "
            f"{segments} segments à générer puis assembler (QC continuité)")
    return {
        "ti2v_eligible": not dialogue,
        "dialogue_required": dialogue,
        "route": ("kaggle-wan-ti2v" if not dialogue
                  else "s2v-musetalk-ou-gemini-flow"),
        "reasons": reasons,
        "orientation": orientation,
        "duree_demandee_s": duree,
        "segments_estimes": segments,
    }


def _clean_job(raw, source):
    if not isinstance(raw, dict):
        return None
    job_id = raw.get("job_id") or raw.get("id")
    prompt = raw.get("prompt")
    if prompt is None:
        brief = raw.get("brief") or {}
        prompt = brief.get("prompt") if isinstance(brief, dict) else None
        prompt = prompt or raw.get("text") or ""
    if not valid_job_id(job_id) or not isinstance(prompt, str):
        return None
    prompt = prompt.strip()
    if not prompt or len(prompt) > MAX_PROMPT_CHARS or raw.get("paid"):
        return None
    job = {"job_id": job_id, "prompt": prompt, "source": source,
           "kind": raw.get("kind") or "clip"}
    job["classification"] = classify_job(job)
    return job


def pending_jobs(limit=None):
    """Jobs L3 en attente (file auto-apprentissage + pipeline bloqués).

    Robuste : entrées malformées/payées/id invalide ignorées, jamais
    de crash de toute la file pour une entrée."""
    jobs = []
    try:
        with open(QUEUE_FILE, encoding="utf-8") as f:
            data = json.load(f)
        for j in data.get("jobs", []) if isinstance(data, dict) else []:
            if isinstance(j, dict) and j.get("status") == "awaiting_generation":
                jobs.append(_clean_job(j, "autolearn"))
    except (OSError, ValueError):
        pass
    try:
        with open(JOBS_FILE, encoding="utf-8") as f:
            data = json.load(f)
        values = data.get("jobs", {}) if isinstance(data, dict) else {}
        iterable = values.values() if isinstance(values, dict) else values
        for j in iterable or []:
            if isinstance(j, dict) and j.get("status") in (
                    "awaiting_generation", "blocked_provider_unavailable"):
                jobs.append(_clean_job(j, "pipeline"))
    except (OSError, ValueError):
        pass
    seen, out = set(), []
    for j in jobs:
        if j and j["job_id"] not in seen:
            seen.add(j["job_id"])
            out.append(j)
    return out[:limit] if limit else out


def eligible_jobs(jobs=None):
    jobs = pending_jobs() if jobs is None else jobs
    return [j for j in jobs if j["classification"]["ti2v_eligible"]]


def plan(batch=KAGGLE["batch_default"]):
    _check_batch(batch)
    jobs = pending_jobs()
    elig = eligible_jobs(jobs)
    blocked = [j for j in jobs if not j["classification"]["ti2v_eligible"]]
    take = elig[:batch]
    est = estimate_batch_min(len(take)) if take else 0
    remaining = quota_remaining_min()
    state = load_state()
    if take and est <= remaining:
        nxt = ("package --batch 1 (validation) puis push"
               if not state.get("validation_done")
               else "package puis push")
    elif take:
        nxt = ("quota Kaggle hebdo insuffisant : fallback moteur local "
               "(2D étiqueté) ou cache L0 en attendant le reset")
    elif blocked:
        nxt = ("aucun job TI2V éligible : les jobs en attente exigent "
               "dialogue/lip-sync -> Gemini/Flow ou kernel S2V à faire ; "
               "fallback local 2D étiqueté en attendant")
    else:
        nxt = "rien à générer : cache L0 / moteur local"
    routing = None
    try:
        import shadowx_fournisseurs_gpu as fg
        d = doctor()
        p = fg.plan("visage photoréaliste", kaggle_dispo=d["kaggle_ok"],
                    gemini_dispo=True)
        routing = {"recommande": p["recommande"], "paid": p["paid"],
                   "refus": p["refus"]}
    except Exception as exc:  # routage = info, jamais bloquant ici
        routing = {"erreur": str(exc)[:200]}
    return {
        "ok": True, "paid": False,
        "providers": PROVIDERS,
        "pending_total": len(jobs),
        "ti2v_eligible_total": len(elig),
        "dialogue_bloques_total": len(blocked),
        "dialogue_bloques": [j["job_id"] for j in blocked],
        "batch": [j["job_id"] for j in take],
        "batch_size": len(take),
        "estimate_min": est,
        "quota_week_h": KAGGLE["quota_h_week"],
        "quota_remaining_min": remaining,
        "fits_quota": est <= remaining,
        "validation_done": bool(state.get("validation_done")),
        "clips_per_week_theoretical": int(
            (KAGGLE["quota_h_week"] * 60 - KAGGLE["overhead_min_per_run"])
            // KAGGLE["min_per_clip_est"]),
        "routage_fournisseurs": routing,
        "fallback": fallback_info(),
        "next_action": nxt,
    }


# ----------------------------------------------------------------- état
def load_state():
    try:
        with open(STATE_FILE, encoding="utf-8") as f:
            s = json.load(f)
        return s if isinstance(s, dict) else {}
    except (OSError, ValueError):
        return {}


def save_state(state):
    _atomic_write_json(STATE_FILE, state)


# --------------------------------------------------------------- kernel
KERNEL_SCRIPT = '''#!/usr/bin/env python3
"""Kernel Kaggle ShadowX — batch Wan2.2 TI2V-5B (généré, ne pas éditer).

Headless RÉEL Wan2GP : wgp.py --process <settings.json> --output-dir
<dir> (docs/CLI.md). Le model_type 5B est découvert dans
defaults/*.json + finetunes/*.json du clone ; seuls les flags
présents dans `wgp.py --help` sont passés. Échec bruyant + manifest
si le modèle/les flags sont introuvables : le run de validation
1 clip sert exactement à confirmer ces points sur T4 réel.
Recette visée (Colab T4 gratuit 15 déc. 2026) : int8, profil 5
Low RAM, sdpa, fp16, 832x480 ou 480x832, 121 images, 30 pas,
guidance 5. TI2V est MUET : aucun dialogue/lip-sync promis ici.
Sorties : /kaggle/working/<job_id>.mp4 + manifest.json (SHA-256).
"""
import glob, hashlib, json, os, re, shutil, subprocess, sys, time

JOBS = __JOBS_JSON__
PACKAGE_HASH = "__PACKAGE_HASH__"
WORK = "/kaggle/working"
WAN_DIR = os.path.join(WORK, "Wan2GP")
JOB_TIMEOUT_S = 3000  # 50 min/job : protège le quota d'un hang
os.makedirs(WORK, exist_ok=True)


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def write_manifest(manifest):
    tmp = os.path.join(WORK, "manifest.json.tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=1)
    os.replace(tmp, os.path.join(WORK, "manifest.json"))


def probe(path):
    ff = shutil.which("ffprobe")
    if not ff:
        return None
    r = subprocess.run(
        [ff, "-v", "error", "-show_entries",
         "stream=codec_type,width,height,avg_frame_rate",
         "-show_entries", "format=duration", "-of", "json", path],
        capture_output=True, text=True, timeout=60)
    if r.returncode != 0:
        return None
    try:
        d = json.loads(r.stdout)
        v = next(s for s in d["streams"] if s["codec_type"] == "video")
        num, _, den = (v.get("avg_frame_rate") or "0/1").partition("/")
        return {"duration_s": float(d["format"]["duration"]),
                "width": v.get("width"), "height": v.get("height"),
                "fps": float(num) / float(den or 1),
                "has_audio": any(s["codec_type"] == "audio"
                                 for s in d["streams"])}
    except Exception:
        return None


def valid_clip(path):
    if not os.path.isfile(path) or os.path.getsize(path) < 100000:
        return None
    p = probe(path)
    if p is not None and p["duration_s"] < 3.0:
        return None
    return p or {"duration_s": None}


manifest = []
gpu = shutil.which("nvidia-smi")
gpu_info = (subprocess.run([gpu], capture_output=True, text=True)
            .stdout[:500] if gpu else "nvidia-smi absent")
print(gpu_info)
if not gpu:
    for job in JOBS:
        manifest.append({"job_id": job["job_id"], "status": "error",
                         "error": "aucun GPU (nvidia-smi absent)",
                         "package_hash": PACKAGE_HASH})
    write_manifest(manifest)
    sys.exit(1)

# 1) Wan2GP — commit enregistré (clone non épinglé assumé et tracé).
if not os.path.isdir(WAN_DIR):
    subprocess.run(["git", "clone", "--depth", "1",
                    "https://github.com/deepbeepmeep/Wan2GP", WAN_DIR],
                   check=True)
commit = subprocess.run(["git", "-C", WAN_DIR, "rev-parse", "HEAD"],
                        capture_output=True, text=True).stdout.strip()
pip_cmd = [sys.executable, "-m", "pip", "install", "-q",
           "-r", os.path.join(WAN_DIR, "requirements.txt")]
pip = subprocess.run(pip_cmd, capture_output=True, text=True)
if pip.returncode != 0:  # PEP 668 (env externally-managed)
    pip = subprocess.run(pip_cmd + ["--break-system-packages"],
                         capture_output=True, text=True)
if pip.returncode != 0:
    for job in JOBS:
        manifest.append({"job_id": job["job_id"], "status": "error",
                         "error": "pip install Wan2GP en échec",
                         "log_tail": (pip.stderr or pip.stdout)[-1000:],
                         "wan2gp_commit": commit,
                         "package_hash": PACKAGE_HASH})
    write_manifest(manifest)
    sys.exit(1)

# 2) Découverte du modèle 5B dans les defaults du clone.
candidates = []
for pat in ("defaults/*.json", "finetunes/*.json"):
    for path in sorted(glob.glob(os.path.join(WAN_DIR, pat))):
        try:
            data = json.load(open(path, encoding="utf-8"))
        except Exception:
            continue
        if not isinstance(data, dict):
            continue
        blob = (os.path.basename(path) + " "
                + str(data.get("model_type", "")) + " "
                + str(data.get("name", ""))).lower()
        if "5b" in blob and ("wan" in blob or "text2video" in blob
                             or "ti2v" in blob):
            candidates.append((path, data))
print("modeles 5B trouves:", [os.path.basename(p) for p, _ in candidates])
if not candidates:
    for job in JOBS:
        manifest.append({"job_id": job["job_id"], "status": "error",
                         "error": "aucun defaults/finetunes Wan 5B "
                                  "dans ce clone Wan2GP",
                         "wan2gp_commit": commit,
                         "package_hash": PACKAGE_HASH})
    write_manifest(manifest)
    sys.exit(1)
defaults_path, base_settings = candidates[0]
model_type = base_settings.get("model_type") or os.path.splitext(
    os.path.basename(defaults_path))[0]

# 3) Flags réellement supportés par cette version de wgp.py.
help_txt = subprocess.run([sys.executable, os.path.join(WAN_DIR, "wgp.py"),
                           "--help"], capture_output=True, text=True,
                          cwd=WAN_DIR).stdout
if "--process" not in help_txt:
    for job in JOBS:
        manifest.append({"job_id": job["job_id"], "status": "error",
                         "error": "wgp.py sans --process (headless "
                                  "absent dans cette version)",
                         "wan2gp_commit": commit,
                         "package_hash": PACKAGE_HASH})
    write_manifest(manifest)
    sys.exit(1)
extra = []
for flag, value in (("--attention", "sdpa"), ("--profile", "5"),
                    ("--fp16", None), ("--max-ram", "12")):
    if flag in help_txt:
        extra.append(flag)
        if value is not None:
            extra.append(value)
print("model_type:", model_type, "flags:", extra)

for job in JOBS:
    t0 = time.time()
    out = os.path.join(WORK, job["job_id"] + ".mp4")
    entry = {"job_id": job["job_id"], "package_hash": PACKAGE_HASH,
             "wan2gp_commit": commit, "model_type": model_type,
             "prompt_sha256": hashlib.sha256(
                 job["prompt"].encode()).hexdigest()}
    if valid_clip(out):
        entry["status"] = "already_done"
    else:
        if os.path.exists(out):  # partiel/périmé : jamais réutilisé
            os.replace(out, out + ".partial")
        settings = dict(base_settings)
        settings.update({
            "model_type": model_type,
            "prompt": job["prompt"],
            "negative_prompt": settings.get("negative_prompt") or (
                "blurry, distorted, morphing, extra fingers, text, "
                "logo, watermark, subtitles"),
            "resolution": ("480x832" if "9:16" in job["prompt"]
                           else "832x480"),
            "video_length": 121,
            "num_inference_steps": 30,
            "guidance_scale": 5,
            "seed": int(hashlib.sha256(
                job["job_id"].encode()).hexdigest()[:8], 16) % 1000000,
        })
        out_dir = os.path.join(WORK, "out", job["job_id"])
        os.makedirs(out_dir, exist_ok=True)
        settings_path = os.path.join(out_dir, "settings.json")
        json.dump(settings, open(settings_path, "w"), indent=1)
        cmd = [sys.executable, os.path.join(WAN_DIR, "wgp.py"),
               "--process", settings_path, "--output-dir", out_dir,
               "--verbose", "1"] + extra
        entry["command"] = " ".join(cmd[1:])
        entry["settings"] = {k: settings[k] for k in (
            "model_type", "resolution", "video_length",
            "num_inference_steps", "guidance_scale", "seed")}
        try:
            r = subprocess.run(cmd, capture_output=True, text=True,
                               cwd=WAN_DIR, timeout=JOB_TIMEOUT_S)
            entry["returncode"] = r.returncode
            entry["log_tail"] = (r.stdout + r.stderr)[-1500:]
        except subprocess.TimeoutExpired:
            entry["returncode"] = None
            entry["error"] = f"timeout {JOB_TIMEOUT_S}s"
        mp4s = [p for p in glob.glob(os.path.join(out_dir, "**", "*.mp4"),
                                     recursive=True)
                if valid_clip(p)]
        if entry.get("returncode") == 0 and mp4s:
            newest = max(mp4s, key=os.path.getmtime)
            shutil.copyfile(newest, out)
            entry["status"] = "ok"
        else:
            entry["status"] = "error"
            entry.setdefault("error",
                             "aucun mp4 valide produit (voir log_tail)")
    if os.path.isfile(out) and entry["status"] in ("ok", "already_done"):
        entry["file"] = os.path.basename(out)
        entry["sha256"] = sha256(out)
        entry["bytes"] = os.path.getsize(out)
        entry["probe"] = probe(out)
    entry["elapsed_s"] = round(time.time() - t0, 1)
    manifest.append(entry)
    write_manifest(manifest)
    print(job["job_id"], entry["status"], entry["elapsed_s"], "s")
print("BATCH_DONE", json.dumps(
    [{"job_id": e["job_id"], "status": e["status"]} for e in manifest]))
sys.exit(0 if all(e["status"] in ("ok", "already_done")
                  for e in manifest) else 1)
'''


def _package_hash(jobs):
    blob = json.dumps({"kernel": KERNEL_REF, "jobs": jobs},
                      ensure_ascii=False, sort_keys=True)
    return hashlib.sha256(blob.encode()).hexdigest()


def build_package(batch=KAGGLE["batch_default"], jobs=None):
    _check_batch(batch)
    if jobs is None:
        jobs = eligible_jobs()[:batch]
    else:
        cleaned = []
        for j in jobs[:batch]:
            c = _clean_job(j, j.get("source", "manuel")
                           if isinstance(j, dict) else "manuel")
            if c is None:
                return {"ok": False,
                        "reason": f"job invalide/payé/id dangereux: {j!r:.120}"}
            cleaned.append(c)
        jobs = cleaned
    if not jobs:
        return {"ok": False,
                "reason": "aucun job TI2V éligible (muet) en attente ; "
                          "les jobs dialogue partent en Gemini/Flow "
                          "ou S2V, pas en TI2V"}
    inelig = [j for j in jobs
              if not j["classification"]["ti2v_eligible"]]
    if inelig:
        return {"ok": False,
                "reason": "jobs dialogue/lip-sync refusés en TI2V muet",
                "jobs": [j["job_id"] for j in inelig],
                "details": {j["job_id"]: j["classification"]["reasons"]
                            for j in inelig}}
    est = estimate_batch_min(len(jobs))
    if est > quota_remaining_min():
        return {"ok": False, "reason": "quota Kaggle hebdo insuffisant",
                "estimate_min": est, "remaining_min": quota_remaining_min()}
    pkg_jobs = [{"job_id": j["job_id"], "prompt": j["prompt"],
                 "source": j["source"], "kind": j["kind"]} for j in jobs]
    phash = _package_hash(pkg_jobs)
    os.makedirs(PKG_DIR, exist_ok=True)
    script = (KERNEL_SCRIPT
              .replace("__JOBS_JSON__",
                       json.dumps(pkg_jobs, ensure_ascii=False))
              .replace("__PACKAGE_HASH__", phash))
    compile(script, "script.py", "exec")  # syntaxe prouvée avant push
    with open(os.path.join(PKG_DIR, "script.py"), "w",
              encoding="utf-8") as f:
        f.write(script)
    _atomic_write_json(os.path.join(PKG_DIR, "jobs.json"), pkg_jobs)
    metadata = {
        "id": KERNEL_REF, "title": KERNEL_SLUG,
        "code_file": "script.py", "language": "python",
        "kernel_type": "script", "is_private": True,
        "enable_gpu": True, "enable_internet": True,
        "dataset_sources": [], "competition_sources": [],
        "kernel_sources": [],
    }
    _atomic_write_json(os.path.join(PKG_DIR, "kernel-metadata.json"),
                       metadata)
    return {"ok": True, "package": PKG_DIR,
            "jobs": [j["job_id"] for j in pkg_jobs],
            "estimate_min": est, "paid": False, "kernel": KERNEL_REF,
            "package_hash": phash,
            "validation_1_clip": len(pkg_jobs) == 1}


def validate_package(pkg_dir=None):
    """Validation complète SANS jeton ni réseau (dry-run réel)."""
    pkg_dir = pkg_dir or PKG_DIR
    errors, warnings = [], []
    meta_path = os.path.join(pkg_dir, "kernel-metadata.json")
    jobs_path = os.path.join(pkg_dir, "jobs.json")
    script_path = os.path.join(pkg_dir, "script.py")
    meta = jobs = None
    for path, label in ((meta_path, "kernel-metadata.json"),
                        (jobs_path, "jobs.json"),
                        (script_path, "script.py")):
        if not os.path.isfile(path):
            errors.append(f"{label} absent")
    if errors:
        return {"ok": False, "errors": errors, "warnings": warnings}
    try:
        meta = json.load(open(meta_path, encoding="utf-8"))
        jobs = json.load(open(jobs_path, encoding="utf-8"))
    except ValueError as exc:
        return {"ok": False, "errors": [f"JSON illisible: {exc}"],
                "warnings": warnings}
    if meta.get("id") != KERNEL_REF or meta.get("title") != KERNEL_SLUG:
        errors.append("id/title kernel incohérents (slug != titre)")
    if meta.get("is_private") is not True:
        errors.append("kernel non privé")
    if meta.get("enable_gpu") is not True:
        errors.append("GPU non activé dans les métadonnées")
    if meta.get("code_file") != "script.py":
        errors.append("code_file != script.py")
    if not isinstance(jobs, list) or not jobs:
        errors.append("jobs.json vide ou non-liste")
        jobs = []
    if len(jobs) > MAX_BATCH:
        errors.append(f"batch {len(jobs)} > max {MAX_BATCH}")
    cleaned = []
    for j in jobs:
        c = _clean_job(j, "package") if isinstance(j, dict) else None
        if c is None:
            errors.append(f"job invalide dans le package: {j!r:.120}")
        elif not c["classification"]["ti2v_eligible"]:
            errors.append(f"{c['job_id']}: dialogue/lip-sync en TI2V muet")
        else:
            cleaned.append(c)
    script = open(script_path, encoding="utf-8").read()
    try:
        compile(script, "script.py", "exec")
    except SyntaxError as exc:
        errors.append(f"script.py syntaxe: {exc}")
    if "--prompt" in script or '"--output"' in script:
        errors.append("flags Wan2GP inventés (--prompt/--output) présents")
    if "--process" not in script:
        errors.append("headless Wan2GP --process absent du kernel")
    phash = _package_hash(jobs) if jobs else None
    if phash and phash not in script:
        errors.append("hash package absent du script (package périmé/"
                      "modifié à la main : relancer package)")
    for j in jobs if isinstance(jobs, list) else []:
        if isinstance(j, dict) and j.get("job_id") not in script:
            errors.append(f"{j.get('job_id')} absent du script embarqué")
    est = estimate_batch_min(len(jobs)) if jobs else 0
    if est > quota_remaining_min():
        errors.append(f"estimation {est} min > quota restant "
                      f"{quota_remaining_min()} min")
    state = load_state()
    if len(jobs) > 1 and not state.get("validation_done"):
        warnings.append("batch > 1 avant validation 1 clip : "
                        "push --go refusera")
    if state.get("package_hash") == phash and state.get("status") in (
            "pushed", "pushing"):
        warnings.append("package déjà poussé (même hash) : "
                        "push --go refusera sans --force")
    return {"ok": not errors, "errors": errors, "warnings": warnings,
            "jobs": [j.get("job_id") for j in jobs
                     if isinstance(j, dict)],
            "estimate_min": est, "package_hash": phash,
            "kernel": KERNEL_REF, "paid": False}


# ---------------------------------------------------------------- doctor
def _cli_path():
    cli = shutil.which("kaggle")
    if cli:
        return cli
    venv = os.path.join(BASE, ".venv-kaggle", "bin", "kaggle")
    return venv if os.path.exists(venv) else None


def _token_present():
    """Existence + taille seulement. Le contenu n'est JAMAIS lu."""
    for name in ("kaggle.json", "access_token"):
        p = os.path.expanduser(os.path.join("~/.kaggle", name))
        try:
            if os.path.isfile(p) and os.path.getsize(p) > 0:
                return True
        except OSError:
            continue
    return False


def fallback_info():
    engine = os.path.join(BASE, "shadowx_new_video.py")
    return {
        "moteur": "shadowx_new_video.py (CPU, immédiat, 2D étiqueté, "
                  "pas photoréaliste)",
        "present": os.path.isfile(engine),
        "commande": f'python3 shadowx_new_video.py "PROMPT" --out '
                    f'exports/fallback.mp4',
    }


def doctor():
    cli = _cli_path()
    token_present = _token_present()
    kaggle_ok = bool(cli) and token_present
    local_ok = os.path.isfile(os.path.join(BASE, "shadowx_new_video.py"))
    pkg = validate_package()
    jobs = pending_jobs()
    return {
        "ok": local_ok,
        "can_fabricate_new_videos": local_ok,
        "local_engine": "shadowx_new_video.py (CPU, immédiat)",
        "ffmpeg": shutil.which("ffmpeg"),
        "ffprobe": shutil.which("ffprobe"),
        "kaggle_ok": kaggle_ok,
        "kaggle_cli": cli,
        "token_file_present": token_present,  # jamais lu
        "account": KAGGLE_USER, "phone_verified": True,
        "quota_remaining_min": quota_remaining_min(),
        "pending": len(jobs),
        "ti2v_eligible": len(eligible_jobs(jobs)),
        "dialogue_bloques": len(jobs) - len(eligible_jobs(jobs)),
        "package_valide": pkg["ok"],
        "package_errors": pkg["errors"],
        "validation_done": bool(load_state().get("validation_done")),
        "photoreal_blocked_reason": None if kaggle_ok else (
            "photoréaliste seulement: CLI kaggle installé (.venv-kaggle), "
            "reste le seul geste de Nabil — déposer le jeton via la voie "
            "sécurisée dans ~/.kaggle/access_token ou kaggle.json "
            "(jamais en chat, jamais lu par ShadowX)"),
        "paid": False,
    }


def _kaggle(*args, timeout=300):
    return subprocess.run([_cli_path() or "kaggle", *args],
                          capture_output=True, text=True, timeout=timeout)


def push(go=False, force=False):
    pkg = validate_package()
    if not pkg["ok"]:
        return {"ok": False, "pushed": False,
                "reason": "package invalide: " + "; ".join(pkg["errors"]),
                "validation": pkg}
    d = doctor()
    state = load_state()
    already = (state.get("package_hash") == pkg["package_hash"]
               and state.get("status") in ("pushed", "pushing"))
    if not go:
        return {"ok": True, "pushed": False, "dry_run": True,
                "token_file_present": d["token_file_present"],
                "kernel": KERNEL_REF, "validation": pkg,
                "already_pushed": already,
                "command": f"kaggle kernels push -p {PKG_DIR} "
                           f"--accelerator NvidiaTeslaT4 --timeout 43200",
                "next": ("déposer le jeton via la voie sécurisée "
                         "(~/.kaggle/, jamais en chat), puis push --go"
                         if not d["kaggle_ok"] else
                         "déjà poussé : status/pull, ou push --go --force"
                         if already and not force else "push --go")}
    if not d["kaggle_ok"]:
        return {"ok": False, "pushed": False,
                "reason": d["photoreal_blocked_reason"]}
    if already and not force:
        return {"ok": False, "pushed": False,
                "reason": "package déjà poussé (même hash) : status/pull "
                          "d'abord, --force seulement si run perdu"}
    if len(pkg["jobs"]) > 1 and not state.get("validation_done") \
            and not force:
        return {"ok": False, "pushed": False,
                "reason": "premier run = validation 1 clip : package "
                          "--batch 1, push, pull QC GO, ensuite batchs"}
    # Réserve quota + état AVANT l'appel réseau, sous verrou.
    with _FileLock(QUOTA_FILE):
        q = load_quota()
        if pkg["estimate_min"] > quota_remaining_min(q):
            return {"ok": False, "pushed": False,
                    "reason": "quota Kaggle hebdo insuffisant",
                    "estimate_min": pkg["estimate_min"],
                    "remaining_min": quota_remaining_min(q)}
        q["minutes_used"] += pkg["estimate_min"]
        q["runs"].append({
            "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "jobs": len(pkg["jobs"]),
            "estimate_min": pkg["estimate_min"],
            "package_hash": pkg["package_hash"], "status": "pushing"})
        save_quota(q)
        save_state({**state, "status": "pushing",
                    "package_hash": pkg["package_hash"],
                    "jobs": pkg["jobs"],
                    "pushed_at": time.strftime("%Y-%m-%dT%H:%M:%SZ",
                                               time.gmtime())})
    try:
        r = _kaggle("kernels", "push", "-p", PKG_DIR,
                    "--accelerator", "NvidiaTeslaT4",
                    "--timeout", "43200")
    except (OSError, subprocess.TimeoutExpired) as exc:
        r = None
        err = str(exc)
    if r is None or r.returncode != 0:
        err = err if r is None else (r.stderr or r.stdout)[-500:]
        with _FileLock(QUOTA_FILE):  # remboursement : rien n'a tourné
            q = load_quota()
            q["minutes_used"] = max(
                0, q["minutes_used"] - pkg["estimate_min"])
            if q["runs"]:
                q["runs"][-1]["status"] = "push_failed_refunded"
            save_quota(q)
            save_state({**load_state(), "status": "push_failed",
                        "error": err})
        return {"ok": False, "pushed": False, "error": err,
                "quota_refunded_min": pkg["estimate_min"]}
    with _FileLock(QUOTA_FILE):
        q = load_quota()
        if q["runs"]:
            q["runs"][-1]["status"] = "pushed"
        save_quota(q)
        save_state({**load_state(), "status": "pushed"})
        remaining = quota_remaining_min(q)
    return {"ok": True, "pushed": True, "kernel": KERNEL_REF,
            "jobs": len(pkg["jobs"]), "package_hash": pkg["package_hash"],
            "quota_remaining_min": remaining, "paid": False,
            "next": "status (poll), puis pull quand complete"}


def status():
    d = doctor()
    state = load_state()
    if not d["kaggle_ok"]:
        return {"ok": False, "kernel": KERNEL_REF, "state": state,
                "reason": d["photoreal_blocked_reason"]}
    r = _kaggle("kernels", "status", KERNEL_REF)
    text = (r.stdout or r.stderr).strip()
    low = text.lower()
    phase = ("complete" if "complete" in low else
             "error" if "error" in low or "failed" in low else
             "running" if "running" in low or "queued" in low else
             "unknown")
    return {"ok": r.returncode == 0, "kernel": KERNEL_REF,
            "phase": phase, "status": text[-500:], "state": state,
            "next": {"complete": "pull", "error": "pull (manifest/log) "
                     "puis corriger, ne pas re-push en boucle",
                     "running": "attendre, re-status",
                     "unknown": "re-status"}[phase]}


# ------------------------------------------------------------- QC ingest
def probe_video(path):
    ff = shutil.which("ffprobe")
    if not ff:
        return None
    r = subprocess.run(
        [ff, "-v", "error", "-show_entries",
         "stream=codec_type,width,height,avg_frame_rate",
         "-show_entries", "format=duration", "-of", "json", path],
        capture_output=True, text=True, timeout=60)
    if r.returncode != 0:
        return None
    try:
        data = json.loads(r.stdout)
        v = next(s for s in data["streams"]
                 if s["codec_type"] == "video")
        num, _, den = (v.get("avg_frame_rate") or "0/1").partition("/")
        return {"duration_s": float(data["format"]["duration"]),
                "width": v.get("width"), "height": v.get("height"),
                "fps": float(num) / float(den or 1),
                "has_audio": any(s["codec_type"] == "audio"
                                 for s in data["streams"])}
    except Exception:
        return None


def _frame_phash_and_stats(video):
    """pHash + luminance d'une frame médiane. None si non mesurable."""
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        return None
    with tempfile.TemporaryDirectory() as td:
        frame = os.path.join(td, "frame.jpg")
        r = subprocess.run(
            [ffmpeg, "-y", "-v", "error", "-ss", "1", "-i", video,
             "-frames:v", "1", "-q:v", "2", frame],
            capture_output=True, text=True, timeout=60)
        if r.returncode != 0 or not os.path.isfile(frame):
            return None
        try:
            from shadowx_kaggle_pipeline import phash64
            import numpy as np
            from PIL import Image
            a = np.asarray(Image.open(frame).convert("L"), dtype=float)
            return {"phash": phash64(frame),
                    "luminance_mean": round(float(a.mean()), 1),
                    "luminance_std": round(float(a.std()), 1)}
        except Exception:
            return None


def _inbox_phashes(exclude_job=None):
    out = []
    if not os.path.isdir(INBOX):
        return out
    for name in sorted(os.listdir(INBOX)):
        if not name.endswith(".mp4"):
            continue
        if exclude_job and name == exclude_job + ".mp4":
            continue
        stats = _frame_phash_and_stats(os.path.join(INBOX, name))
        if stats:
            out.append((name, stats["phash"]))
    return out


def qc_clip(path, job):
    """QC bloquante à l'ingest. Mesure absente = NO-GO."""
    defects, measures = [], {}
    probe = probe_video(path)
    measures["probe"] = probe
    if probe is None:
        defects.append("ffprobe illisible : mesure absente = NO-GO")
    else:
        if not MIN_CLIP_S <= probe["duration_s"] <= MAX_CLIP_S:
            defects.append(f"durée {probe['duration_s']:.2f} s hors "
                           f"[{MIN_CLIP_S}, {MAX_CLIP_S}] s")
        if not probe["width"] or not probe["height"]:
            defects.append("résolution absente")
        elif job:
            orient = job["classification"]["orientation"]
            portrait = probe["height"] > probe["width"]
            if orient == "9:16" and not portrait:
                defects.append("orientation paysage, prompt 9:16")
            if orient == "16:9" and portrait:
                defects.append("orientation portrait, prompt 16:9")
        if not 10 <= probe["fps"] <= 60:
            defects.append(f"fps {probe['fps']:.1f} anormal")
        measures["audio"] = ("présent" if probe["has_audio"]
                             else "absent (TI2V muet, étiqueté tel quel)")
    if job and job["classification"]["dialogue_required"]:
        defects.append("dialogue/lip-sync exigés mais TI2V muet : "
                       "lip-sync et voix non mesurés = NO-GO")
    stats = _frame_phash_and_stats(path)
    measures["frame"] = stats
    if stats is None:
        defects.append("frame/pHash non mesurables = NO-GO")
    else:
        if stats["luminance_mean"] < 8 or stats["luminance_std"] < 3:
            defects.append("image quasi noire/plate "
                           f"(moy {stats['luminance_mean']}, "
                           f"std {stats['luminance_std']})")
        from shadowx_kaggle_pipeline import hamming
        for name, other in _inbox_phashes(
                exclude_job=job["job_id"] if job else None):
            dist = hamming(stats["phash"], other)
            if dist <= PHASH_DUP_HAMMING:
                defects.append(f"doublon probable de {name} "
                               f"(pHash Hamming {dist} <= "
                               f"{PHASH_DUP_HAMMING})")
                break
    return {"ok": not defects, "defects": defects, "measures": measures,
            "verdict": "GO" if not defects else "NO-GO",
            "limites": "QC machine seulement : identité/logique/pro "
                       "restent au verdict humain avant cache/publication"}


def ingest_output(out_dir, jobs_by_id=None):
    """Ingest d'un dossier de sortie kernel (testable sans jeton)."""
    manifest_path = os.path.join(out_dir, "manifest.json")
    if not os.path.isfile(manifest_path):
        return {"ok": False, "ingested": [],
                "reason": "manifest.json absent : run incomplet ou "
                          "output pas prêt, rien ingéré"}
    try:
        entries = json.load(open(manifest_path, encoding="utf-8"))
    except ValueError as exc:
        return {"ok": False, "ingested": [],
                "reason": f"manifest illisible: {exc}"}
    if not isinstance(entries, list):
        return {"ok": False, "ingested": [],
                "reason": "manifest non-liste, rien ingéré"}
    if jobs_by_id is None:
        jobs_by_id = {j["job_id"]: j for j in pending_jobs()}
        try:
            for j in json.load(open(os.path.join(PKG_DIR, "jobs.json"),
                                    encoding="utf-8")):
                c = _clean_job(j, "package")
                if c:
                    jobs_by_id.setdefault(c["job_id"], c)
        except (OSError, ValueError):
            pass
    os.makedirs(INBOX, exist_ok=True)
    os.makedirs(QUARANTINE, exist_ok=True)
    results = []
    for e in entries:
        if not isinstance(e, dict) or not valid_job_id(e.get("job_id")):
            results.append({"job_id": str(e)[:60], "ok": False,
                            "reason": "entrée manifest invalide"})
            continue
        job_id = e["job_id"]
        if e.get("status") not in ("ok", "already_done"):
            results.append({"job_id": job_id, "ok": False,
                            "reason": f"kernel status={e.get('status')}: "
                                      f"{e.get('error', '')}"[:300]})
            continue
        fname = e.get("file") or ""
        if fname != job_id + ".mp4":  # égalité stricte, pas de basename
            results.append({"job_id": job_id, "ok": False,
                            "reason": "file manifest incohérent/"
                                      "traversal refusé"})
            continue
        src = os.path.join(out_dir, fname)
        if not os.path.isfile(src) or os.path.getsize(src) == 0:
            results.append({"job_id": job_id, "ok": False,
                            "reason": "mp4 absent ou vide"})
            continue
        if not e.get("sha256"):
            results.append({"job_id": job_id, "ok": False,
                            "reason": "sha256 absent du manifest : refus"})
            continue
        digest = _sha256_file(src)
        if digest != e["sha256"]:
            results.append({"job_id": job_id, "ok": False,
                            "reason": "sha256 mismatch, non ingéré"})
            continue
        dst = os.path.join(INBOX, fname)
        if os.path.isfile(dst) and _sha256_file(dst) == digest:
            results.append({"job_id": job_id, "ok": True,
                            "already_ingested": True, "inbox": dst})
            continue
        job = jobs_by_id.get(job_id)
        qc = qc_clip(src, job)
        conflict = os.path.isfile(dst)
        if conflict:
            qc["defects"].append("inbox contient déjà un autre clip "
                                 "pour ce job : conflit, quarantaine")
            qc["ok"] = False
            qc["verdict"] = "NO-GO"
        target_dir = INBOX if qc["ok"] else QUARANTINE
        target = os.path.join(target_dir, fname)
        fd, tmp = tempfile.mkstemp(dir=target_dir, suffix=".tmp")
        os.close(fd)
        shutil.copyfile(src, tmp)
        os.replace(tmp, target)
        _atomic_write_json(os.path.join(target_dir, job_id + ".qc.json"),
                           {"job_id": job_id, "sha256": digest,
                            "kernel_entry": {k: e.get(k) for k in (
                                "status", "model_type", "wan2gp_commit",
                                "package_hash", "elapsed_s", "probe")},
                            "qc": qc, "paid": False,
                            "next": "verdict humain identité/logique/pro "
                                    "avant cache" if qc["ok"] else
                                    "quarantaine : régénérer autre seed/"
                                    "route, ne pas monter"})
        results.append({"job_id": job_id, "ok": qc["ok"],
                        "verdict": qc["verdict"],
                        "defects": qc["defects"],
                        "inbox": target if qc["ok"] else None,
                        "quarantine": None if qc["ok"] else target})
    # Validation 1 clip réussie = batchs débloqués.
    state = load_state()
    if (len(entries) == 1 and results and results[0].get("ok")
            and not state.get("validation_done")):
        save_state({**state, "validation_done": True,
                    "validation_job": results[0]["job_id"],
                    "validation_at": time.strftime(
                        "%Y-%m-%dT%H:%M:%SZ", time.gmtime())})
    return {"ok": bool(results) and all(r["ok"] for r in results),
            "ingested": results, "paid": False}


def pull():
    d = doctor()
    if not d["kaggle_ok"]:
        return {"ok": False, "ingested": [],
                "reason": d["photoreal_blocked_reason"]}
    os.makedirs(OUT_DIR, exist_ok=True)
    r = _kaggle("kernels", "output", KERNEL_REF, "-p", OUT_DIR, "-o")
    if r.returncode != 0:
        return {"ok": False, "ingested": [],
                "error": (r.stderr or r.stdout)[-500:]}
    return ingest_output(OUT_DIR)


def fallback(prompt, go=False, out=None):
    info = fallback_info()
    out = out or os.path.join(BASE, "exports", "fallback-local.mp4")
    cmd = [sys.executable, os.path.join(BASE, "shadowx_new_video.py"),
           prompt or "clip ShadowX", "--out", out]
    if not go:
        return {"ok": info["present"], "ran": False, "paid": False,
                **info, "commande_exacte": " ".join(cmd),
                "note": "2D étiqueté, pas photoréaliste ; --go pour lancer"}
    if not info["present"]:
        return {"ok": False, "ran": False,
                "reason": "moteur local absent"}
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=600)
    return {"ok": r.returncode == 0 and os.path.isfile(out),
            "ran": True, "out": out, "paid": False,
            "log_tail": (r.stdout + r.stderr)[-500:]}


def main(argv):
    cmd = argv[1] if len(argv) > 1 else "doctor"
    try:
        batch = KAGGLE["batch_default"]
        if "--batch" in argv:
            batch = _check_batch(int(argv[argv.index("--batch") + 1]))
        if cmd == "doctor":
            out = doctor()
        elif cmd == "plan":
            out = plan(batch)
        elif cmd == "package":
            out = build_package(batch)
        elif cmd == "validate":
            out = validate_package()
        elif cmd == "push":
            out = push(go="--go" in argv, force="--force" in argv)
        elif cmd == "status":
            out = status()
        elif cmd == "pull":
            out = pull()
        elif cmd == "ingest":
            if len(argv) < 3:
                out = {"ok": False,
                       "reason": "usage: ingest <dossier_sortie>"}
            else:
                out = ingest_output(argv[2])
        elif cmd == "fallback":
            prompt = argv[2] if len(argv) > 2 and \
                not argv[2].startswith("--") else ""
            out = fallback(prompt, go="--go" in argv)
        else:
            out = {"ok": False, "reason": f"commande inconnue: {cmd}"}
    except (ValueError, IndexError) as exc:
        out = {"ok": False, "reason": f"argument invalide: {exc}"}
    print(json.dumps(out, ensure_ascii=False, indent=1))
    return 0 if out.get("ok") else 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
