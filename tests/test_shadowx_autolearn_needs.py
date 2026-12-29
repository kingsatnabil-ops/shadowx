import json, sys, tempfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))
from shadowx_autolearn_needs import (audit_cache, detect_needs,
                                     propose_new_models, make_job,
                                     run_once, record_outcome,
                                     HARVEST_GRID)


def fixture():
    root = Path(tempfile.mkdtemp())
    d = root / "data"
    d.mkdir(parents=True)
    (d / "characters.json").write_text(json.dumps({"characters": [
        {"id": "kardouch", "tenue": "hoodie marron"},
        {"id": "qardoucha", "requires_cache_face": True,
         "tenue": "abaya noire"},
        {"id": "hajja-fatima", "requires_cache_face": True,
         "tenue": "caftan vert"}]}))
    (d / "synthetic-faces.json").write_text(json.dumps({"faces": [
        {"id": "nour-patissiere", "status": "candidat",
         "requires_cache_face": True, "role": "pâtissière",
         "lieux": ["patisserie"]}]}))
    (d / "voice-bank.json").write_text(json.dumps({"segments": [
        {"character": "kardouch"}] * 11}))
    (d / "style-index.json").write_text(json.dumps({"styles": [
        {"id": "sketch-darija", "cache_go": 1},
        {"id": "voyage", "cache_go": 0},
        {"id": "cuisine", "cache_go": 0}]}))
    (d / "gemini-realism-cache.json").write_text(json.dumps(
        {"entries": {"a": {"verdict": "GO"}, "b": {"verdict": "NO-GO"}}}))
    (d / "pipeline-jobs.json").write_text(json.dumps({"jobs": {
        "j1": {"status": "awaiting_generation"}}}))
    # Même requête répétée 44x = 1 demande réelle, pas 44.
    (d / "misses.jsonl").write_text("\n".join(
        json.dumps({"query": "vidéo de ski"}) for _ in range(44)) + "\n")
    return root


def test_audit_real_counts_and_miss_dedup():
    a = audit_cache(fixture())
    assert a["characters"] == 3 and a["characters_servable"] == 1
    assert a["blocked_characters"] == ["qardoucha", "hajja-fatima"]
    assert a["voice_segments"] == 11 and a["realism_go"] == 1
    assert a["misses_total"] == 44 and a["misses_unique"] == ["vidéo de ski"]
    assert a["styles_without_go"] == ["voyage", "cuisine"]


def test_needs_prioritized_qardoucha_first():
    needs = detect_needs(audit_cache(fixture()))
    assert needs[0]["key"] == "qardoucha" and needs[0]["kind"] == "face"
    kinds = [n["kind"] for n in needs]
    assert "voice_atoms" in kinds and kinds.count("miss") == 1
    assert needs == sorted(needs, key=lambda n: (-n["score"], n["id"]))


def test_new_models_fill_gaps_never_servable():
    a = audit_cache(fixture())
    models = propose_new_models(a, limit=3)
    assert len(models) == 3
    assert all(m["requires_cache_face"] and m["status"] == "candidat"
               and not m["real_person"] for m in models)
    assert not ({m["id"] for m in models} & set(a["known_ids"]))


def test_job_l3_free_with_harvest_grid_and_qc():
    need = detect_needs(audit_cache(fixture()))[0]
    job = make_job(need, audit_cache(fixture()))
    assert job["level"] == "L3" and job["paid"] is False
    assert job["published"] is False
    assert job["harvest_grid"] == HARVEST_GRID
    assert HARVEST_GRID[0] in job["prompt"]
    assert any("lip-sync" in g for g in job["qc_gates"])


def test_run_idempotent_and_budget_capped():
    root = fixture()
    r1 = run_once(root=root, max_jobs=3)
    assert len(r1["new_jobs"]) == 3 and len(r1["queue"]) == 3
    r2 = run_once(root=root, max_jobs=3)
    # 2e cycle : les 3 premiers sont déjà en file, seuls les suivants
    # entrent, jamais de doublon de job_id.
    ids = [j["job_id"] for j in r2["queue"]]
    assert len(ids) == len(set(ids))
    r3 = run_once(root=root, max_jobs=50)
    r4 = run_once(root=root, max_jobs=50)
    assert r4["new_jobs"] == []  # tout est en file : boucle bornée
    report = Path(r1["report"]).read_text(encoding="utf-8")
    assert "qardoucha" in report and "paid=false" in report


def test_outcome_go_closes_need():
    root = fixture()
    r = run_once(root=root, max_jobs=5)
    nid = r["needs"][0]["id"]
    out = record_outcome(nid, "GO", root=root)
    assert out["need"]["status"] == "done"
    r2 = run_once(root=root, max_jobs=5)
    assert all(j["need_id"] != nid for j in r2["new_jobs"])
    try:
        record_outcome("need-inconnu", "GO", root=root)
        raise AssertionError("besoin inconnu accepté")
    except ValueError:
        pass
