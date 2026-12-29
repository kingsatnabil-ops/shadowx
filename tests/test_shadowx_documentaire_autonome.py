import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import shadowx_documentaire_autonome as m


def test_doctor_autonome_sans_gpu_ni_cle():
    d = m.doctor()
    assert d["can_fabricate_alone"] is True
    assert d["needs_gpu"] is False and d["needs_browser"] is False
    assert d["photorealistic"] is False  # honnête, jamais prétendu


def test_chapitres_distincts_qc_nouveaute():
    specs = [m.chapter_spec(c, 280701, i)
             for i, c in enumerate(m.CHAPTERS_EGYPTE)]
    qc = m.novelty_qc(specs, 15)
    assert qc["ok"] and qc["min_distance"] >= m.MIN_DHASH_DISTANCE
    assert len({s["spec_hash"] for s in specs}) == 6


def test_seed_different_nouvelles_personnes():
    a = m.chapter_spec(m.CHAPTERS_EGYPTE[2], 1, 2)
    b = m.chapter_spec(m.CHAPTERS_EGYPTE[2], 2, 2)
    assert a["spec_hash"] != b["spec_hash"]
    assert a["workers"] != b["workers"]


def test_build_court_et_doublon_refuse(tmp_path, monkeypatch):
    monkeypatch.setattr(m, "REGISTRY", tmp_path / "reg.json")
    out = tmp_path / "doc.mp4"
    res = m.build("egypte", seed=99, duration=12, out=out)
    assert res["ok"] and out.exists() and res["external_pixels"] == 0
    assert abs(res["duration"] - 12) < 0.2
    try:
        m.build("egypte", seed=99, duration=12, out=out)
        raise AssertionError("doublon accepté")
    except RuntimeError as e:
        assert "doublon refusé" in str(e)


def test_cinq_sujets_chapitres_personnages_palettes_propres():
    assert set(m.SUBJECTS) == {"egypte", "ocean", "espace",
                               "montagne", "maroc"}
    palettes = set()
    for subj, spec in m.SUBJECTS.items():
        assert len(spec["chapters"]) == 6
        assert len({c["key"] for c in spec["chapters"]}) == 6
        palettes.add(tuple(spec["clothes"]))
    assert len(palettes) == 5  # vêtements propres à chaque sujet


def test_qc_nouveaute_chaque_sujet():
    for subj, spec in m.SUBJECTS.items():
        specs = [m.chapter_spec(c, 7, i, subj)
                 for i, c in enumerate(spec["chapters"])]
        qc = m.novelty_qc(specs, 10)
        assert qc["ok"], (subj, qc["min_distance"])
        assert len({s["people_hash"] for s in specs}) == 6


def test_personnes_jamais_repetees_entre_seeds_et_sujets():
    a = m.chapter_spec(m.SUBJECTS["ocean"]["chapters"][0], 1, 0, "ocean")
    b = m.chapter_spec(m.SUBJECTS["ocean"]["chapters"][0], 2, 0, "ocean")
    c = m.chapter_spec(m.SUBJECTS["maroc"]["chapters"][0], 1, 0, "maroc")
    assert len({a["people_hash"], b["people_hash"],
                c["people_hash"]}) == 3


def test_voix_locale_detection_honnete():
    d = m.doctor()
    assert d["local_tts"] == m.detect_local_tts()
    if d["local_tts"] is None:
        assert "sous-titres" in d["narration"]


def test_build_vertical_nouveau_sujet(tmp_path, monkeypatch):
    monkeypatch.setattr(m, "REGISTRY", tmp_path / "reg.json")
    out = tmp_path / "doc-vertical.mp4"
    res = m.build("ocean", seed=5, duration=12, out=out, fmt="vertical")
    assert res["ok"] and (res["width"], res["height"]) == (720, 1280)
    assert res["format"] == "vertical" and res["subject"] == "ocean"
    assert abs(res["duration"] - 12) < 0.2
    # même seed en paysage = autre format, autorisé ; doublon vertical refusé
    try:
        m.build("ocean", seed=5, duration=12, out=out, fmt="vertical")
        raise AssertionError("doublon vertical accepté")
    except RuntimeError as e:
        assert "doublon refusé" in str(e)
