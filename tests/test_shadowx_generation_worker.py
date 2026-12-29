#!/usr/bin/env python3
"""Tests worker génération durable Kaggle headless."""
import json
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import shadowx_generation_worker as w


def test_provider_chain_free_and_honest():
    assert all(p["paid"] is False for p in w.PROVIDERS)
    ids = [p["id"] for p in w.PROVIDERS]
    assert ids == ["cache", "shadowx-local", "kaggle-wan", "flow-gemini", "zerogpu-hf"]
    assert w.KAGGLE["auto"] is True and w.KAGGLE["quota_h_week"] == 30


def test_estimate_and_quota_refusal():
    assert w.estimate_batch_min(8) == 10 + 8 * 15
    jobs = [{"job_id": f"j{i}", "prompt": "plage combat"} for i in range(3)]
    old = w.QUOTA_FILE
    with tempfile.TemporaryDirectory() as td:
        w.QUOTA_FILE = os.path.join(td, "q.json")
        json.dump({"week_start": w._week_start(),
                   "minutes_used": 30 * 60 - 10, "runs": []},
                  open(w.QUOTA_FILE, "w"))
        r = w.build_package(jobs=jobs)
        assert r["ok"] is False and "quota" in r["reason"]
        w.QUOTA_FILE = old


def test_package_builds_kernel():
    # Package de test en dossier temporaire: ne JAMAIS écraser le
    # vrai package prêt à pousser (data/kaggle-worker/kernel/).
    jobs = [{"job_id": "pipe-test-1", "prompt": "combat plage"}]
    old = w.PKG_DIR
    with tempfile.TemporaryDirectory() as td:
        w.PKG_DIR = os.path.join(td, "kernel")
        try:
            r = w.build_package(jobs=jobs)
            assert r["ok"] and r["paid"] is False
            meta = json.load(open(os.path.join(w.PKG_DIR,
                                               "kernel-metadata.json")))
            assert meta["id"] == "nabilkingsat/shadowx-wan-batch"
            assert meta["title"] == "shadowx-wan-batch"  # slug == titre
            assert meta["is_private"] is True and meta["enable_gpu"] is True
            script = open(os.path.join(w.PKG_DIR, "script.py")).read()
            assert "pipe-test-1" in script and "/kaggle/working" in script
            assert "manifest.json" in script
            dry = w.push(go=False)  # dry-run sans jeton, aucun push
            assert dry["ok"] and dry["dry_run"] is True
            assert dry["pushed"] is False
            assert "kaggle kernels push" in dry["command"]
        finally:
            w.PKG_DIR = old


def test_push_dry_run_and_doctor_no_secret_read():
    d = w.doctor()
    assert "token_file_present" in d and d["paid"] is False
    assert d["can_fabricate_new_videos"] is True
    r = w.push(go=False)
    assert r["pushed"] is False  # jamais de push sans --go
    assert r.get("dry_run") is True and "command" in r


def test_plan_shape():
    p = w.plan()
    assert p["ok"] and p["paid"] is False
    assert p["clips_per_week_theoretical"] > 50
    assert p["quota_remaining_min"] <= 30 * 60


def test_classify_dialogue_refuse_ti2v():
    face = {"job_id": "j1", "kind": "face",
            "prompt": "Clip vertical 9:16, 10 s, il dit EXACTEMENT "
                      "ces répliques"}
    c = w.classify_job(face)
    assert c["dialogue_required"] and not c["ti2v_eligible"]
    assert c["segments_estimes"] == 2 and c["orientation"] == "9:16"
    ski = {"job_id": "j2", "kind": "miss",
           "prompt": "ski alpin, clip vertical 9:16, 10 s, aucun texte"}
    assert w.classify_job(ski)["ti2v_eligible"]
    r = w.build_package(jobs=[face])
    assert r["ok"] is False and "TI2V" in r["reason"]


def test_pending_robuste_et_paid_exclu():
    old_q, old_j = w.QUEUE_FILE, w.JOBS_FILE
    with tempfile.TemporaryDirectory() as td:
        w.QUEUE_FILE = os.path.join(td, "q.json")
        w.JOBS_FILE = os.path.join(td, "j.json")
        json.dump({"jobs": [
            {"status": "awaiting_generation"},  # sans id: ignoré
            "pas-un-dict",
            {"job_id": "../evil", "status": "awaiting_generation",
             "prompt": "x"},
            {"job_id": "paid-1", "status": "awaiting_generation",
             "prompt": "x", "paid": True},
            {"job_id": "ok-1", "status": "awaiting_generation",
             "prompt": "plage 16:9", "kind": "clip"},
        ]}, open(w.QUEUE_FILE, "w"))
        json.dump({"jobs": {"a": {"id": "pipe-1", "paid": True,
                                  "status": "awaiting_generation",
                                  "text": "x"}}},
                  open(w.JOBS_FILE, "w"))
        try:
            assert [j["job_id"] for j in w.pending_jobs()] == ["ok-1"]
        finally:
            w.QUEUE_FILE, w.JOBS_FILE = old_q, old_j


def test_kernel_headless_reel():
    s = w.KERNEL_SCRIPT
    assert "--process" in s and "defaults/*.json" in s
    assert '"--prompt"' not in s and '"--output"' not in s
    assert "JOB_TIMEOUT_S" in s and "manifest.json" in s
    assert "__file__" not in s  # jobs embarqués, pas de jobs.json Kaggle


def test_batch_bornes_et_cli():
    for bad in (0, -1, 33, "8"):
        try:
            w.plan(bad)
            raise AssertionError(bad)
        except ValueError:
            pass
    assert w.main(["x", "plan", "--batch"]) == 2  # pas de traceback
    assert w.main(["x", "plan", "--batch", "abc"]) == 2
    assert w.main(["x", "inconnue"]) == 2


def _fake_mp4(path, source="testsrc2=size=832x480:rate=24"):
    import subprocess
    r = subprocess.run(
        ["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", source,
         "-t", "5", "-c:v", "libx264", "-pix_fmt", "yuv420p", path],
        capture_output=True, text=True)
    assert r.returncode == 0, r.stderr


def test_ingest_qc_go_doublon_dialogue_traversal():
    import hashlib
    saved = {k: getattr(w, k) for k in
             ("INBOX", "QUARANTINE", "STATE_FILE", "PKG_DIR")}
    with tempfile.TemporaryDirectory() as td:
        w.INBOX = os.path.join(td, "inbox")
        w.QUARANTINE = os.path.join(w.INBOX, "quarantine")
        w.STATE_FILE = os.path.join(td, "state.json")
        w.PKG_DIR = os.path.join(td, "kernel")
        os.makedirs(w.PKG_DIR)
        out = os.path.join(td, "out")
        os.makedirs(out)
        job = w._clean_job({"job_id": "val-1", "kind": "clip",
                            "prompt": "plage 16:9, 5 s"}, "test")
        _fake_mp4(os.path.join(out, "val-1.mp4"))
        digest = hashlib.sha256(
            open(os.path.join(out, "val-1.mp4"), "rb").read()).hexdigest()
        json.dump([{"job_id": "val-1", "status": "ok",
                    "file": "val-1.mp4", "sha256": digest}],
                  open(os.path.join(out, "manifest.json"), "w"))
        try:
            r = w.ingest_output(out, {"val-1": job})
            assert r["ok"] and r["ingested"][0]["verdict"] == "GO", r
            assert os.path.isfile(os.path.join(w.INBOX, "val-1.qc.json"))
            assert w.load_state()["validation_done"] is True
            # Reprise idempotente : même sha, pas d'écrasement.
            r2 = w.ingest_output(out, {"val-1": job})
            assert r2["ingested"][0]["already_ingested"] is True
            # Doublon sous un autre job -> quarantaine nouveauté.
            import shutil
            shutil.copyfile(os.path.join(out, "val-1.mp4"),
                            os.path.join(out, "dup-1.mp4"))
            json.dump([{"job_id": "dup-1", "status": "ok",
                        "file": "dup-1.mp4", "sha256": digest}],
                      open(os.path.join(out, "manifest.json"), "w"))
            dup = w._clean_job({"job_id": "dup-1", "kind": "clip",
                                "prompt": "plage 16:9, 5 s"}, "test")
            r3 = w.ingest_output(out, {"dup-1": dup})
            assert r3["ingested"][0]["verdict"] == "NO-GO"
            assert "doublon" in " ".join(r3["ingested"][0]["defects"])
            # Dialogue en TI2V -> NO-GO lip-sync non mesuré.
            face = w._clean_job({"job_id": "dup-1", "kind": "face",
                                 "prompt": "dit EXACTEMENT"}, "test")
            qc = w.qc_clip(os.path.join(out, "dup-1.mp4"), face)
            assert not qc["ok"]
            # Traversal / sha absent / manifest absent : refus nets.
            json.dump([{"job_id": "val-1", "status": "ok",
                        "file": "../val-1.mp4", "sha256": digest}],
                      open(os.path.join(out, "manifest.json"), "w"))
            assert not w.ingest_output(out, {})["ok"]
            json.dump([{"job_id": "val-1", "status": "ok",
                        "file": "val-1.mp4"}],
                      open(os.path.join(out, "manifest.json"), "w"))
            assert not w.ingest_output(out, {})["ok"]
            assert not w.ingest_output(td, {})["ok"]
        finally:
            for k, v in saved.items():
                setattr(w, k, v)


def test_push_idempotent_quota_et_validation_gate():
    saved = {k: getattr(w, k) for k in
             ("PKG_DIR", "QUOTA_FILE", "STATE_FILE", "doctor", "_kaggle")}
    with tempfile.TemporaryDirectory() as td:
        w.PKG_DIR = os.path.join(td, "kernel")
        w.QUOTA_FILE = os.path.join(td, "quota.json")
        w.STATE_FILE = os.path.join(td, "state.json")
        w.doctor = lambda: {"kaggle_ok": True,
                            "token_file_present": True,
                            "photoreal_blocked_reason": None}
        calls = []

        class R:
            returncode = 0
            stdout = "ok"
            stderr = ""
        w._kaggle = lambda *a, **k: (calls.append(a), R())[1]
        jobs = [{"job_id": f"v{i}", "kind": "clip",
                 "prompt": "plage 16:9"} for i in range(2)]
        try:
            assert w.build_package(jobs=jobs)["ok"]
            r = w.push(go=True)  # batch 2 avant validation : refus
            assert r["pushed"] is False and "validation" in r["reason"]
            assert calls == []
            assert w.build_package(jobs=jobs[:1])["ok"]
            r = w.push(go=True)
            assert r["pushed"] is True and len(calls) == 1
            assert w.quota_remaining_min() == 1800 - 25
            r = w.push(go=True)  # même hash : pas de double run/débit
            assert r["pushed"] is False and len(calls) == 1
            assert w.quota_remaining_min() == 1800 - 25
            # Échec CLI : remboursement quota.
            w.save_state({**w.load_state(), "status": "idle",
                          "package_hash": "autre"})
            R.returncode = 1
            R.stderr = "boom"
            r = w.push(go=True)
            assert r["pushed"] is False
            assert r["quota_refunded_min"] == 25
            assert w.quota_remaining_min() == 1800 - 25
        finally:
            for k, v in saved.items():
                setattr(w, k, v)


def test_fallback_local_sans_lancement():
    r = w.fallback("plage au coucher du soleil")
    assert r["ran"] is False and r["paid"] is False
    assert "shadowx_new_video.py" in r["commande_exacte"]



def test_kernel_simulation_fake_wan2gp():
    """Kernel exécuté en local avec faux GPU + faux Wan2GP : prouve
    settings.json, --process, manifest SHA, sans Kaggle ni jeton."""
    import stat
    import subprocess
    saved = w.PKG_DIR
    with tempfile.TemporaryDirectory() as td:
        w.PKG_DIR = os.path.join(td, "kernel")
        try:
            r = w.build_package(jobs=[{"job_id": "sim-1", "kind": "clip",
                                       "prompt": "plage 16:9, 5 s"}])
            assert r["ok"], r
            script = open(os.path.join(w.PKG_DIR, "script.py")).read()
        finally:
            w.PKG_DIR = saved
        work = os.path.join(td, "working")
        wan = os.path.join(work, "Wan2GP")
        os.makedirs(os.path.join(wan, "defaults"))
        json.dump({"model_type": "wan2.2_text2video_5B",
                   "negative_prompt": ""},
                  open(os.path.join(
                      wan, "defaults",
                      "wan2.2_text2video_5B.json"), "w"))
        open(os.path.join(wan, "requirements.txt"), "w").close()
        with open(os.path.join(wan, "wgp.py"), "w") as f:
            f.write(
                "import json, os, subprocess, sys\n"
                "if '--help' in sys.argv:\n"
                "    print('--process --output-dir --attention "
                "--profile --fp16 --verbose')\n"
                "    raise SystemExit(0)\n"
                "settings = json.load(open("
                "sys.argv[sys.argv.index('--process') + 1]))\n"
                "assert settings['model_type'] == "
                "'wan2.2_text2video_5B'\n"
                "assert settings['resolution'] == '832x480'\n"
                "assert settings['video_length'] == 121\n"
                "out = sys.argv[sys.argv.index('--output-dir') + 1]\n"
                "subprocess.run(['ffmpeg', '-y', '-v', 'error', "
                "'-f', 'lavfi', '-i', "
                "'testsrc2=size=832x480:rate=24', '-t', '5', "
                "'-c:v', 'libx264', '-pix_fmt', 'yuv420p', "
                "os.path.join(out, 'clip.mp4')], check=True)\n")
        bindir = os.path.join(td, "bin")
        os.makedirs(bindir)
        fake = os.path.join(bindir, "nvidia-smi")
        with open(fake, "w") as f:
            f.write("#!/bin/sh\necho 'Tesla T4 (simulé)'\n")
        os.chmod(fake, os.stat(fake).st_mode | stat.S_IEXEC)
        script_path = os.path.join(td, "script.py")
        with open(script_path, "w") as f:
            f.write(script.replace('WORK = "/kaggle/working"',
                                   f'WORK = {work!r}'))
        env = dict(os.environ,
                   PATH=bindir + os.pathsep + os.environ["PATH"])
        r = subprocess.run([sys.executable, script_path],
                           capture_output=True, text=True, env=env,
                           timeout=180)
        assert r.returncode == 0, r.stdout + r.stderr
        manifest = json.load(open(os.path.join(work, "manifest.json")))
        assert manifest[0]["status"] == "ok", manifest
        assert manifest[0]["sha256"] and manifest[0]["bytes"] > 100000
        assert manifest[0]["probe"]["duration_s"] >= 3
        assert "--process" in manifest[0]["command"]


if __name__ == "__main__":
    n = 0
    for name, fn in sorted(globals().items()):
        if name.startswith("test_"):
            fn()
            n += 1
            print("OK", name)
    print(f"{n}/{n}")
