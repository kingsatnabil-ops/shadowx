import json, sqlite3, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import shadowx_memory_core as mc

def test_statuses_and_thresholds():
    assert mc.STATUSES == ("verified", "approved", "inferred",
                           "unknown", "rejected")
    assert mc.QUALITY_THRESHOLDS["dialogue"] == 100
    assert mc.QUALITY_THRESHOLDS["scene_logic"] == 90
    assert mc.QUALITY_THRESHOLDS["total"] == 88

def test_init_db_cards_references():
    out = mc.init_memory()
    assert out["counts"]["entities"] >= 3
    assert out["references"] >= 8
    for name in ("kardouch.json", "family.json", "living_room.json"):
        card = json.loads((mc.MEMORY / name).read_text(encoding="utf-8"))
        assert card["status"] in mc.STATUSES
    con = sqlite3.connect(mc.DB_PATH)
    tables = {r[0] for r in con.execute(
        "SELECT name FROM sqlite_master WHERE type='table'")}
    assert {"entities", "facts", "references", "generation_history",
            "scene_plans", "quality_evaluations", "jobs"} <= tables
    # statut invalide refusé par CHECK
    try:
        con.execute("INSERT INTO facts(entity_id,key,value,status,source) "
                    "VALUES('kardouch','x','y','invented','test')")
        con.commit(); assert False, "statut inventé accepté"
    except sqlite3.IntegrityError:
        con.rollback()
    # job payant refusé par CHECK paid=0
    try:
        con.execute("INSERT INTO jobs VALUES('j','t','k','p','s','{}',1)")
        con.commit(); assert False, "job payant accepté"
    except sqlite3.IntegrityError:
        con.rollback()
    con.close()

def test_scene_planner_locked_dialogue():
    plan = mc.plan_scene()
    assert plan["generation"]["montage_allowed"] is False
    assert plan["generation"]["composite_allowed"] is False
    assert plan["generation"]["paid_gpu"] is False
    texts = [d["text"] for d in plan["dialogue_locked"]]
    assert any("كنافة" in t for t in texts)
    assert any("كاردوش" in t for t in texts)
    kard = [c for c in plan["cast"] if c["entity"] == "kardouch"][0]
    assert "ASSIS" in kard["position"] and "père absent" in kard["position"]
    prompt = mc.wan_prompt(plan)
    assert "seated" in prompt and "father who is absent" in prompt

def test_wan_job_prepared_not_launched():
    job = mc.prepare_wan_job(provider="wan-kaggle")
    assert job["status"] == "prepared_not_launched"
    assert job["payload"]["paid"] is False
    assert "non garanti" in job["payload"]["known_limits"]
    try:
        mc.prepare_wan_job(provider="gpu-payant"); assert False
    except ValueError:
        pass

def test_quality_gate_go_and_rejects():
    good = {"identity": 92, "scene_logic": 95, "anatomy": 90,
            "temporal": 90, "dialogue": 100, "audio": 95}
    assert mc.quality_gate(good, subject="test-go")["verdict"] == "GO"
    bad = dict(good, scene_logic=40)
    r = mc.quality_gate(bad, subject="test-logique")
    assert r["verdict"] == "NO-GO" and r["reasons"]
    r = mc.quality_gate(good, defects=["montage_called_generation"],
                        subject="test-montage")
    assert r["verdict"] == "NO-GO"
    r = mc.quality_gate({"identity": 99}, subject="test-absent")
    assert r["verdict"] == "NO-GO"  # mesure absente = rejet

def test_status_ok():
    mc.init_memory(); mc.plan_scene(); mc.prepare_wan_job()
    st = mc.status()
    assert st["ok"] and st["paid_gpu"] is False and st["published"] is False
    assert st["counts"]["generation_history"] >= 4
