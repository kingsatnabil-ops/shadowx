import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import shadowx_auto_apprentissage as learn


def test_chaque_generation_apprend_et_recommande(tmp_path):
    out = learn.observe_generation(
        "documentaire-autonome",
        {"ok": True, "subject": "egypte", "format": "paysage",
         "duration": 90, "sha256": "a" * 64,
         "novelty_qc": {"min_distance": 22},
         "raisonnement": {"score": 96}},
        {"seed": 41, "image": "pictural", "voix": "aucune"},
        elapsed_s=91, state_dir=tmp_path)
    assert out["learned"] and out["total_events"] == 1
    assert out["recommendation"]["next_seed"] == 42
    rec = learn.recommend(
        {"subject": "egypte"},
        candidates={"subject": ["egypte", "ocean"],
                    "format": ["paysage", "vertical"]},
        seed=41, state_dir=tmp_path)
    assert rec["preferred"]["subject"] == "egypte"
    assert rec["next_seed"] == 42
    # même empreinte = déjà appris, pas de double comptage
    again = learn.observe_generation(
        "documentaire-autonome",
        {"ok": True, "subject": "egypte", "sha256": "a" * 64},
        {"seed": 41}, state_dir=tmp_path)
    assert again["duplicate"] and again["total_events"] == 1


def test_echecs_repetes_deviennent_lecon_bloquante(tmp_path):
    for seed in (1, 2):
        out = learn.observe_generation(
            "new-video", {"ok": False, "error": "doublon refusé"},
            {"seed": seed, "duration": 6}, state_dir=tmp_path)
    assert out["new_lessons"]
    assert out["new_lessons"][0]["kind"] == "blocking_defect"
    assert out["new_lessons"][0]["defect"] == "duplicate_refused"
    st = learn.status(state_dir=tmp_path)
    assert st["generations"] == 2 and st["failures"] == 2
    assert st["lessons_count"] >= 1


def test_utilisation_et_verdict_apprennent_sans_prompt_brut(tmp_path):
    out = learn.observe_use(
        "shadowx_search", {"ok": True, "hit": True},
        {"query": "texte prive a ne jamais stocker", "seed": 3},
        elapsed_s=0.2, state_dir=tmp_path)
    assert out["learned"] and out["uses"] == 1
    fb = learn.observe_feedback(
        "b" * 64, "negative", defects=["personnages_repetes"],
        features={"subject": "egypte"}, state_dir=tmp_path)
    assert fb["learned"] and fb["quality"] < 0.5
    journal = (tmp_path / "auto-apprentissage-events.jsonl").read_text()
    assert "texte prive" not in journal
    assert "query" not in journal
    state = json.loads((tmp_path / "auto-apprentissage.json").read_text())
    assert state["total_events"] == 2
    assert state["paid"] is False and state["published"] is False


def test_option_qui_echoue_est_eviter(tmp_path):
    for _ in range(3):
        learn.observe("generation", "test", False,
                      features={"image": "locale"},
                      defects=["generation_failed"], state_dir=tmp_path)
    for _ in range(3):
        learn.observe("generation", "test", True,
                      features={"image": "pictural"},
                      metrics={"novelty_distance": 24},
                      state_dir=tmp_path)
    rec = learn.recommend(
        {}, candidates={"image": ["locale", "pictural"]},
        state_dir=tmp_path)
    assert rec["preferred"]["image"] == "pictural"
    locale = next(o for o in rec["ranked_options"]["image"]
                  if o["value"] == "locale")
    assert locale["avoid"] is True


def test_backfill_idempotent(tmp_path):
    root = tmp_path / "root"
    (root / "data").mkdir(parents=True)
    (root / "data" / "documentaire-registry.json").write_text(json.dumps(
        {"egypte|7|90.0": {"sha256": "c" * 64}}))
    (root / "data" / "new-video-registry.json").write_text(json.dumps(
        {"entries": {"x": {"location": "souk", "action": "course",
                           "seed": 8, "sha256": "d" * 64}}}))
    first = learn.backfill_existing(root=root, state_dir=tmp_path / "learn")
    second = learn.backfill_existing(root=root, state_dir=tmp_path / "learn")
    assert first["learned"] == 2 and first["total_events"] == 2
    assert second["learned"] == 0 and second["duplicates"] == 2
    assert second["total_events"] == 2


def test_integration_documentaire_et_agent_apprennent(tmp_path):
    import shadowx_agent as agent
    import shadowx_documentaire_autonome as doc
    old_registry = doc.REGISTRY
    old_env = os.environ.get("SHADOWX_AUTO_LEARN_DIR")
    try:
        doc.REGISTRY = tmp_path / "reg.json"
        res = doc.build("egypte", seed=123, duration=12,
                        out=tmp_path / "doc.mp4")
        assert res["ok"]
        assert res["auto_apprentissage"]["learned"] is True
        assert res["auto_apprentissage"]["recommandation_suivante"][
            "next_seed"] == 124
        # doublon = échec aussi appris, puis refus toujours explicite
        try:
            doc.build("egypte", seed=123, duration=12,
                      out=tmp_path / "doc.mp4")
            raise AssertionError("doublon accepté")
        except RuntimeError as exc:
            assert "doublon refusé" in str(exc)
        st = learn.status(state_dir=tmp_path / "auto-apprentissage")
        assert st["generations"] == 2 and st["failures"] == 1

        os.environ["SHADOWX_AUTO_LEARN_DIR"] = str(tmp_path / "agent-learn")
        out = agent.call_tool(
            "shadowx_capabilities", {},
            {**agent.DEFAULT_PERMS, "allow_read": True})
        assert out["ok"] and out["auto_apprentissage"]["learned"] is True
        assert learn.status(
            state_dir=tmp_path / "agent-learn")["uses"] == 1
    finally:
        doc.REGISTRY = old_registry
        if old_env is None:
            os.environ.pop("SHADOWX_AUTO_LEARN_DIR", None)
        else:
            os.environ["SHADOWX_AUTO_LEARN_DIR"] = old_env


def test_prompt_hash_qc_score_niveau_nouveaute_et_besoins(tmp_path):
    out = learn.observe_generation(
        "new-video",
        {"ok": True, "sha256": "e" * 64, "level": "L3",
         "spec": {"location": "souk", "action": "marche", "seed": 9,
                  "spec_hash": "f" * 32},
         "novelty": {"novel": True, "duplicate": False},
         "qc": {"duration_s": 6, "motion_score": 30,
                "loudness_lufs": -14.2,
                "checks": {"bright": True, "motion": True,
                           "sync": False}}},
        {"seed": 9, "duration": 6, "provider": "gemini-pro"},
        elapsed_s=12, state_dir=tmp_path)
    assert out["learned"]
    event = json.loads(
        (tmp_path / "auto-apprentissage-events.jsonl").read_text())
    assert event["prompt_hash"] == "f" * 32
    assert event["features"]["level"] == "l3"
    assert event["features"]["novelty"] == "novel"
    assert event["metrics"]["qc_score"] == round(2 / 3, 4)
    assert event["metrics"]["qc_checks_passed"] == 2
    assert event["metrics"]["loudness_lufs"] == -14.2
    assert event["defects"] == ["qc_sync"] and event["cause"] == "qc_sync"
    st = learn.status(state_dir=tmp_path)
    kinds = {n["kind"] for n in st["needs"]}
    assert "low_evidence" in kinds and "no_human_verdict_yet" in kinds
    rec = learn.recommend({"subject": "egypte"}, seed=9, state_dir=tmp_path)
    assert rec["needs"] and rec["next_seed"] == 10


def test_skill_lu_et_cache_miss_apprennent_sans_contenu(tmp_path):
    out = learn.observe_use(
        "shadowx_skills", {"ok": True},
        {"name": "montage-pro", "query": "contenu prive"}, state_dir=tmp_path)
    assert out["learned"]
    out = learn.observe_use(
        "shadowx_generate", {"ok": True, "state": "awaiting_generation",
                             "provider": "gemini-pro", "level": "L3"},
        {"text": "prompt prive", "seed": 5}, state_dir=tmp_path)
    assert out["learned"]
    lines = (tmp_path / "auto-apprentissage-events.jsonl").read_text()
    assert "contenu prive" not in lines and "prompt prive" not in lines
    events = [json.loads(x) for x in lines.splitlines()]
    assert events[0]["features"]["skill"] == "montage-pro"
    assert events[1]["features"]["cache"] == "miss"
    assert events[1]["features"]["provider"] == "gemini-pro"
    assert events[1]["prompt_hash"] == learn.hash_prompt("prompt prive")


def test_generate_direct_apprend_hit_miss_refus(tmp_path, monkeypatch):
    import shadowx_automation
    import shadowx_generate as gen
    import shadowx_pipeline
    monkeypatch.setenv("SHADOWX_AUTO_LEARN_DIR", str(tmp_path))
    monkeypatch.setattr(shadowx_automation, "run_once", lambda: {"ok": True})
    # miss -> génération L3 demandée, neutre (pas promue)
    monkeypatch.setattr(shadowx_pipeline, "request_pipeline",
                        lambda **kw: {"ok": True, "hit": False,
                                      "seed": kw.get("seed")})
    out = gen.generate(text="femme au souk", seed=77)
    assert out["state"] == "awaiting_generation"
    assert out["auto_apprentissage"]["learned"] is True
    st = learn.status(state_dir=tmp_path)
    assert st["generations"] == 1 and st["successes"] == 0
    assert st["pending_or_neutral"] == 1
    # hit -> utilisation cache apprise
    monkeypatch.setattr(shadowx_pipeline, "request_pipeline",
                        lambda **kw: {"ok": True, "hit": True,
                                      "job": {"id": "j1"}})
    monkeypatch.setattr(shadowx_pipeline, "export_9x16",
                        lambda job_id: {"ok": True})
    out = gen.generate(text="femme au souk", seed=78)
    assert out["state"] == "go_cache_hit"
    assert out["auto_apprentissage"]["learned"] is True
    # refus -> échec appris avec cause
    monkeypatch.setattr(shadowx_pipeline, "request_pipeline",
                        lambda **kw: {"ok": False})
    out = gen.generate(text="interdit", seed=79)
    assert out["state"] == "refused"
    st = learn.status(state_dir=tmp_path)
    assert st["total_events"] == 3 and st["failures"] == 1
    assert st["uses"] == 1 and st["generations"] == 2
    journal = (tmp_path / "auto-apprentissage-events.jsonl").read_text()
    assert "femme au souk" not in journal
