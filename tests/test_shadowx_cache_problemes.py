import json, sys, tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from shadowx_cache_problemes import (provider_probe, job_status,
                                     sweep, repair_and_promote_feed)

NOW = datetime(2026, 12, 28, tzinfo=timezone.utc)

def test_probe_honnete_sans_cle():
    p = provider_probe(env={})
    assert p["available"] is False and p["reason"]

def test_status_pas_eta_inventee():
    job = {"id": "j1", "status": "awaiting_generation",
           "created_at": NOW.isoformat(), "level": "L3"}
    st = job_status(job, now=NOW, probe=provider_probe(env={}))
    assert st["eta_s"] is None and st["eta_reason"]
    assert st["next_action"]

def test_sweep_bloque_perime_idempotent():
    with tempfile.TemporaryDirectory() as d:
        store = Path(d) / "jobs.json"
        old = (NOW - timedelta(hours=2)).isoformat()
        store.write_text(json.dumps({"jobs": {
            "a": {"id": "a", "status": "awaiting_generation",
                  "created_at": old, "spec": {"style": "action"}},
            "b": {"id": "b", "status": "go", "created_at": old,
                  "spec": {"style": "action"}}}}))
        r1 = sweep(store, now=NOW, probe=provider_probe(env={}))
        assert r1["blocked_now"] == ["a"]
        assert r1["counts"]["blocked_provider_unavailable"] == 1
        r2 = sweep(store, now=NOW, probe=provider_probe(env={}))
        assert r2["blocked_now"] == []

def test_feed_fichier_absent_quarantaine():
    with tempfile.TemporaryDirectory() as d:
        feed = Path(d) / "feed.json"
        feed.write_text(json.dumps({"entries": {
            "e1": {"id": "e1", "path": "introuvable-xyz.mp4",
                   "status": "pending_qc", "servable": False}}}))
        r = repair_and_promote_feed(feed)
        assert r["quarantined"] == ["e1"] and r["servable"] == 0

if __name__ == "__main__":
    for name, fn in sorted(globals().items()):
        if name.startswith("test_"):
            fn(); print("OK", name)
    print("4/4")
