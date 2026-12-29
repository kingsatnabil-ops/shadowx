#!/usr/bin/env python3
"""ShadowX — automatisation complète durable du pipeline réaliste.

Boucle pratique, sans GPU, sans achat, rien publié :

    demande -> job durable (shadowx_pipeline)
    run-once :
      1. index 21 styles régénéré + intégrité cache vérifiée (hash)
      2. jobs en attente -> paquet génération dans outbox/
         (<job>.prompt.txt prêt à coller dans Gemini pro compte
         existant + <job>.json machine) — génération = navigateur
         parent, seul geste externe, aucun achat
      3. inbox/ scannée : <job>.mp4 déposé (+ <job>.proof.json)
         -> planche + modèle de preuve si preuve absente
         -> ingest auto : normalisation audio, QC mesuré Claude,
            GO cache servable / NO-GO quarantaine
         -> source archivée inbox/done/ (jamais retraitée)
      4. quarantaine -> requeue auto (max 3 tentatives, backoff)
      5. jobs GO sans export -> export 9:16 QC automatique
      6. backup rotatif (store + index + cache) + STATUS.json/.md

Idempotent : relancer run-once sans changement ne régénère rien,
ne retraite rien, ne coûte rien. `watch` répète run-once.
La preuve réalisme (visage/mains frame par frame) reste un contrôle
humain/agent sur planche : l'automatisation prépare tout, elle ne
fabrique jamais un GO.
"""
import hashlib
import json
import os
import shutil
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

AUTO_VERSION = "automation-v1"
BASE = ROOT / "exports" / "pipeline"
INBOX = BASE / "inbox"
OUTBOX = BASE / "outbox"
PROOFS = BASE / "proofs"
BACKUPS = ROOT / "data" / "backups"
MAX_ATTEMPTS = 3
BACKOFF_MIN = (5, 30, 120)


def _now():
    return datetime.now(timezone.utc)


def _iso(dt=None):
    return (dt or _now()).isoformat(timespec="seconds")


def _atomic_json(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + f".tmp{os.getpid()}")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    os.replace(tmp, path)


def proof_template(style):
    from shadowx_gemini_realism import ANIMATION_STYLES
    if style in ANIMATION_STYLES:
        return {"anime_2d_cel": False, "frames_checked": False,
                "face_checked": False, "hands_checked": False,
                "identity_lock_checked": False,
                "burned_text_absent": False, "native_fps": False,
                "original_characters": False, "face_morph_defects": None,
                "hand_defects": None, "extra_limb_defects": None,
                "face_closeup_static_s": None,
                "_note": "contrôler la planche frame par frame, "
                         "mettre true / 0 seulement si prouvé"}
    return {"human_photoreal": False, "frames_checked": False,
            "face_checked": False, "hands_checked": False,
            "static_tail_excluded": False, "burned_text_handled": False,
            "native_fps": False, "face_morph_defects": None,
            "hand_defects": None, "extra_limb_defects": None,
            "face_closeup_static_s": None,
            "_note": "contrôler la planche frame par frame, "
                     "mettre true / 0 seulement si prouvé"}


def verify_cache(cache_index_path=None):
    """Intégrité : chaque GO doit exister avec le bon hash."""
    from shadowx_gemini_realism import CACHE_INDEX, _load_index
    entries = _load_index(cache_index_path or CACHE_INDEX)["entries"]
    bad = []
    for key, e in entries.items():
        if e.get("verdict") != "GO":
            continue
        clip = ROOT / e["clip"] if not Path(e["clip"]).is_absolute() \
            else Path(e["clip"])
        if not clip.exists() or hashlib.sha256(
                clip.read_bytes()).hexdigest() != e.get("clip_sha256"):
            bad.append(key)
    return {"entries": len(entries), "go_broken": bad,
            "ok": not bad}


def backup(store_path=None, backups_dir=BACKUPS, keep=7):
    from shadowx_pipeline import JOBS_STORE, STYLE_INDEX
    from shadowx_gemini_realism import CACHE_INDEX
    snap = {"version": AUTO_VERSION, "at": _iso(), "files": {}}
    for name, path in (("jobs", store_path or JOBS_STORE),
                       ("style_index", STYLE_INDEX),
                       ("gemini_cache", CACHE_INDEX)):
        path = Path(path)
        if path.exists():
            snap["files"][name] = json.loads(
                path.read_text(encoding="utf-8"))
    backups_dir = Path(backups_dir)
    backups_dir.mkdir(parents=True, exist_ok=True)
    out = backups_dir / f"pipeline-{_now():%Y%m%dT%H%M%S}.json"
    _atomic_json(out, snap)
    old = sorted(backups_dir.glob("pipeline-*.json"))
    for f in old[:-keep]:
        f.unlink()
    return str(out)


def _write_packets(jobs, outbox):
    outbox = Path(outbox)
    outbox.mkdir(parents=True, exist_ok=True)
    written = []
    for job in jobs:
        if job.get("status") != "awaiting_generation":
            continue
        prompt = (job.get("brief") or {}).get("prompt", "")
        ptxt = outbox / f"{job['id']}.prompt.txt"
        pjson = outbox / f"{job['id']}.json"
        packet = {"job": job["id"], "style": job["spec"]["style"],
                  "spec": job["spec"], "prompt": prompt,
                  "generator": "Gemini pro (compte/solde existants, "
                               "aucun achat)",
                  "deposit": f"inbox/{job['id']}.mp4 + "
                             f"inbox/{job['id']}.proof.json",
                  "published": False}
        if not ptxt.exists() or ptxt.read_text(
                encoding="utf-8") != prompt + "\n":
            ptxt.write_text(prompt + "\n", encoding="utf-8")
            _atomic_json(pjson, packet)
            written.append(job["id"])
    return written


def run_once(store_path=None, inbox=INBOX, outbox=OUTBOX,
             proofs=PROOFS, work_dir=BASE, backups_dir=BACKUPS,
             cache_index_path=None, cache_dir=None,
             quarantine_dir=None, force_retry=False):
    """Un cycle complet idempotent. Retourne le rapport STATUS."""
    from shadowx_pipeline import (JOBS_STORE, build_style_index,
                                  export_9x16, ingest_pipeline,
                                  list_jobs, _load_jobs, _locked,
                                  _atomic_json as pipe_atomic)
    store_path = store_path or JOBS_STORE
    inbox, proofs = Path(inbox), Path(proofs)
    (inbox / "done").mkdir(parents=True, exist_ok=True)
    proofs.mkdir(parents=True, exist_ok=True)
    report = {"version": AUTO_VERSION, "at": _iso(), "actions": []}

    index = build_style_index()
    report["styles_indexed"] = index["styles_count"]
    report["cache_integrity"] = verify_cache(cache_index_path)

    jobs = list_jobs(store_path)["jobs"]
    packets = _write_packets(jobs, outbox)
    if packets:
        report["actions"].append({"packets_written": packets})

    # Inbox : ingest automatique des clips déposés.
    for clip in sorted(inbox.glob("pipe-*.mp4")):
        job_id = clip.stem
        job = next((j for j in list_jobs(store_path)["jobs"]
                    if j["id"] == job_id), None)
        if job is None:
            report["actions"].append({"inbox_unknown_job": job_id})
            continue
        if job.get("status") == "go":
            clip.replace(inbox / "done" / clip.name)
            report["actions"].append({"inbox_already_go": job_id})
            continue
        proof_file = inbox / f"{job_id}.proof.json"
        if not proof_file.exists():
            # Préparer planche + modèle de preuve, attendre le contrôle.
            from shadowx_gemini_realism import extract_planche
            try:
                extract_planche(clip, proofs / f"{job_id}-planche.jpg")
            except Exception as e:
                report["actions"].append(
                    {"planche_failed": job_id, "error": str(e)[:200]})
            tmpl = proofs / f"{job_id}.proof.json"
            if not tmpl.exists():
                _atomic_json(tmpl, proof_template(job["spec"]["style"]))
            report["actions"].append({"awaiting_proof": job_id,
                                      "planche": str(
                                          proofs / f"{job_id}-planche.jpg"),
                                      "proof_template": str(tmpl)})
            continue
        proof = json.loads(proof_file.read_text(encoding="utf-8"))
        proof.pop("_note", None)
        out = ingest_pipeline(
            job_id, clip, proof, store_path=store_path,
            cache_index_path=cache_index_path, cache_dir=cache_dir,
            quarantine_dir=quarantine_dir, work_dir=work_dir)
        attempt = out["job"].get("attempts", 1)
        clip.replace(inbox / "done" / f"{job_id}-attempt{attempt}.mp4")
        proof_file.replace(
            inbox / "done" / f"{job_id}-attempt{attempt}.proof.json")
        report["actions"].append(
            {"ingested": job_id, "status": out["job"]["status"],
             "audio_normalized": out["job"].get("audio_normalized")})

    # Quarantaine : requeue auto avec backoff, max tentatives.
    now = _now()
    with _locked(store_path):
        store = _load_jobs(store_path)
        for job in store["jobs"].values():
            if job.get("status") != "quarantine":
                continue
            if job.get("attempts", 0) >= MAX_ATTEMPTS:
                job["status"] = "failed"
                job["next"] = "3 tentatives NO-GO : changer de spec"
                report["actions"].append({"failed": job["id"]})
                continue
            due = job.get("next_retry_at")
            if due and not force_retry and \
                    datetime.fromisoformat(due) > now:
                continue
            wait = BACKOFF_MIN[min(job.get("attempts", 1) - 1,
                                   len(BACKOFF_MIN) - 1)]
            job["status"] = "awaiting_generation"
            job["next_retry_at"] = _iso(now + timedelta(minutes=wait))
            job["next"] = (f"régénérer une nouvelle prise Gemini "
                           f"(tentative {job.get('attempts', 0) + 1}/"
                           f"{MAX_ATTEMPTS}), déposer dans inbox/")
            report["actions"].append({"requeued": job["id"],
                                      "backoff_min": wait})
        pipe_atomic(store_path, store)

    jobs = list_jobs(store_path)["jobs"]
    packets = _write_packets(jobs, outbox)
    if packets:
        report["actions"].append({"packets_written": packets})

    # Export 9:16 automatique des GO pas encore exportés.
    for job in jobs:
        if job.get("status") == "go" and not job.get("export_9x16"):
            exp = export_9x16(job["id"], store_path=store_path,
                              work_dir=work_dir)
            report["actions"].append(
                {"exported": job["id"], "ok": exp.get("ok")})

    report["jobs"] = list_jobs(store_path)["counts"]
    report["backup"] = backup(store_path, backups_dir)
    report["published"] = False
    _atomic_json(Path(work_dir) / "STATUS.json", report)
    lines = [f"# ShadowX pipeline — {_iso()}", "",
             f"- Styles indexés : {report['styles_indexed']}",
             f"- Cache intègre : {report['cache_integrity']['ok']}",
             f"- Jobs : {report['jobs']}",
             f"- Actions ce cycle : {len(report['actions'])}"]
    for a in report["actions"]:
        lines.append(f"  - {json.dumps(a, ensure_ascii=False)}")
    lines += ["", "Rien publié, aucun achat. Génération Gemini pro "
              "= paquets outbox/, dépôt inbox/."]
    (Path(work_dir) / "STATUS.md").write_text(
        "\n".join(lines) + "\n", encoding="utf-8")
    return report


def watch(interval_s=60, iterations=None, **kw):
    """Boucle durable (Ctrl-C pour arrêter). iterations pour tests."""
    n = 0
    while iterations is None or n < iterations:
        report = run_once(**kw)
        print(json.dumps({"at": report["at"], "jobs": report["jobs"],
                          "actions": len(report["actions"])},
                         ensure_ascii=False), flush=True)
        n += 1
        if iterations is None or n < iterations:
            time.sleep(interval_s)
    return n


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    cmd = argv[0] if argv else "run-once"
    if cmd == "run-once":
        out = run_once(force_retry="--force" in argv)
    elif cmd == "watch":
        interval = 60
        if "--interval" in argv:
            interval = int(argv[argv.index("--interval") + 1])
        watch(interval)
        return 0
    elif cmd == "backup":
        out = {"backup": backup()}
    elif cmd == "status":
        from shadowx_pipeline import pipeline_stats
        out = {**pipeline_stats(), "cache_integrity": verify_cache()}
    else:
        print(f"commande inconnue: {cmd}", file=sys.stderr)
        return 2
    print(json.dumps(out, ensure_ascii=False, indent=1, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
