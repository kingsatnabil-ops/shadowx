"""Tests métiers pro (généralisation boutique v3 : café + salon)."""
# CI / clone propre : dépendance(s) optionnelle(s) absente(s) -> suite
# skippée proprement par unittest discover, au lieu d'un échec d'import.
# Avec Pillow/numpy installés (local), tous les tests tournent comme avant.
import unittest as _unittest
try:
    import PIL  # noqa: F401
except ImportError as _e:
    raise _unittest.SkipTest(
        f"dépendance optionnelle absente: {_e.name} "
        "(pip install Pillow numpy)")
import copy, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
import shadowx_metier_pro as mp
from shadowx_qc import qc_plan
from shadowx_templates_pro import DURATIONS


def test_storyboards_pro_qc_plan_et_gate():
    for key in ("cafe", "salon"):
        for mode in ("edge", "sans-voix"):
            sb = mp.build_storyboard_metier(key, voice_mode=mode)
            assert [s["role"] for s in sb["scenes"]] == mp.ROLES
            assert qc_plan(sb["plan"]) == []
            assert mp.validate_pro(sb["plan"]) == []
            assert sb["scenes"][0]["dur"] <= 3.0          # hook prix <=3 s
            assert sb["scenes"][-1]["dur"] >= 4.0         # fin CTA QR
            assert len({s["layout"] for s in sb["scenes"]}) == 8
            assert ".example" in sb["plan"]["metier_pro"]["url"]


def test_gate_pro_bloque_regressions():
    sb = mp.build_storyboard_metier("cafe", voice_mode="sans-voix")
    plan = copy.deepcopy(sb["plan"])
    plan["scenes"][0]["text"] = "Bienvenue"               # hook sans prix
    assert any("hook" in e for e in mp.validate_pro(plan))
    plan = copy.deepcopy(sb["plan"])
    for s in plan["scenes"]:
        s["motion"] = {"type": "statique", "zoom_pct": 0.0}
    assert any("mouvement" in e for e in mp.validate_pro(plan))
    plan = copy.deepcopy(sb["plan"])
    plan["scenes"][-1]["dur"] = 2.0
    assert any("fin" in e for e in mp.validate_pro(plan))


def test_scenes_render_et_premiere_frame():
    import numpy as np
    for key in ("cafe", "salon"):
        scenes = mp.build_scenes_metier(key, DURATIONS)
        assert len(scenes) == 8
        frame = scenes[0].render(1.6, "fade_slide_scale")
        assert frame.size == (1080, 1920)
        first = np.asarray(scenes[0].render(0.05, "fade_slide_scale")).astype(float)
        assert first.mean() > 25                          # pas de fondu noir
        assert (first.mean(axis=2) < 16).mean() < 0.85


def test_panneaux_illustrations_riches():
    import shadowx_art as art
    for key in ("cafe", "salon"):
        v = mp.VERTICALS[key]
        th = art.get_theme(v["theme"])
        for spec in v["scenes"]:
            if spec["kind"] in ("infos", "fin"):
                continue
            panel = mp._panel(spec["kind"], v["palette"], th, 528, 620)
            assert panel.size == (528, 620) and panel.mode == "RGBA"


def test_manifeste_commercial_bloque_demo():
    for key in ("cafe", "salon"):
        m = mp.build_manifest(key, {}, "sans-voix")
        assert m["verdict_commercial"] != m["verdict"] or \
            "bloqu" in str(m["verdict_commercial"]).lower() or \
            m["verdict_commercial"].get("ok") is False
