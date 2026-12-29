#!/usr/bin/env python3
"""Tests ShadowX v5 unifié : étiquettes L, routage, feed cache,
cycle idempotent, release-check. Stdlib seulement."""
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import shadowx_v5 as v5  # noqa: E402


def test_label_levels_calcules():
    assert v5.label_level({"exact_cache": True})["level"] == "L0"
    assert v5.label_level({"same_dialogue_variant": True})["level"] == "L1"
    assert v5.label_level({"recomposition": True})["level"] == "L2"
    # nouveau visage/voix/pixels = L3 même si cache exact prétendu
    assert v5.label_level({"exact_cache": True,
                           "new_face": True})["level"] == "L3"
    assert v5.label_level({"new_voice_line": True})["level"] == "L3"
    assert v5.label_level({})["paid"] is False


def test_plan_routage_et_bloqueurs():
    p = v5.plan("voitures", brief="Vol.14")
    assert p["kind"] == "verticale" and p["paid"] is False
    assert p["niveau"]["level"] == "L2"
    p2 = v5.plan("avatar", facts={"new_face": True})
    assert p2["kind"] == "verticale" and p2["bloque"] is True
    assert p2["niveau"]["level"] == "L3"
    p3 = v5.plan("accessibilite")
    assert p3["kind"] == "capacite" and p3["publie"] is False
    p4 = v5.plan("demande-libre", facts={"exact_cache": True})
    assert p4["kind"] == "generique" and p4["niveau"]["level"] == "L0"
    assert p4["qc_bloquant"]


def test_feed_cache_quarantaine_dedup():
    with tempfile.TemporaryDirectory() as td:
        clip = Path(td) / "vol14-clip.mp4"
        clip.write_bytes(b"fake-mp4-for-hash-only")
        state = Path(td) / "feed.json"
        r1 = v5.feed_cache(clip, source="flow-vol14", state_path=state)
        assert r1["duplicate"] is False
        assert r1["entry"]["status"] == "pending_qc"
        assert r1["servable"] is False and r1["entry"]["servable"] is False
        r2 = v5.feed_cache(clip, source="flow-vol14", state_path=state)
        assert r2["duplicate"] is True
        assert r2["entry"]["id"] == r1["entry"]["id"]
        try:
            v5.feed_cache(Path(td) / "absent.mp4", source="x",
                          state_path=state)
            raise AssertionError("fichier absent accepté")
        except FileNotFoundError:
            pass


def test_status_reel():
    st = v5.status()
    assert st["version"] == v5.VERSION
    assert st["doctor"]["ok"] is True
    assert st["catalogues"]["techniques"] >= 54
    assert st["catalogues"]["verticales"] >= 13
    assert st["catalogues"]["capacites"] >= 37
    assert st["catalogues"]["modules"] >= 50
    assert st["paid"] is False and st["publie"] is False
    assert st["audit_cache"]["characters"] >= 1


def test_cycle_idempotent():
    c1 = v5.cycle(max_jobs=5, quota=5)
    c2 = v5.cycle(max_jobs=5, quota=5)
    assert c1["paid"] is False and c2["paid"] is False
    assert c2["nouveaux_jobs"] == []  # borné, aucun doublon
    assert c2["jobs_en_file"] >= 1
    assert c2["plan_quota"]["paid"] is False
    assert (ROOT / "exports" / "v5" / "CYCLE.md").is_file()


def test_release_check_go():
    m = v5.release_check()
    assert m["verdict"] == "GO", m["checks"]
    assert all(m["checks"].values())
    assert m["compile_errors"] == []
    assert len(m["modules"]) >= 50
    assert all(len(x["sha256"]) == 64 for x in m["modules"])
    assert (ROOT / "exports" / "v5" / "RELEASE-MANIFEST.json").is_file()
