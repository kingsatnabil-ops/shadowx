"""Tests boutique v4 — corrections ChatGPT v3 7,5/10 (QC + auto-learn)."""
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
import copy
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
from shadowx_boutique_v4 import build_storyboard_v4, CACHE_VOICE_MAP_V4
from shadowx_qc import qc_plan, PRICE_RE


def _plan():
    return copy.deepcopy(build_storyboard_v4()["plan"])


def test_storyboard_v4_qc_ok():
    sb = build_storyboard_v4()
    assert [s["role"] for s in sb["scenes"]] == [
        "hook", "detail", "vues", "benefice", "fiche", "infos", "fin"]
    assert qc_plan(sb["plan"]) == []
    # prix : hook + fin à l'écran, une fois en voix, pas de scène prix
    assert sum(bool(PRICE_RE.search(s["text"])) for s in sb["scenes"]) == 2
    assert sum(bool(PRICE_RE.search(s["voice"])) for s in sb["scenes"]) == 1
    assert "cuir" not in " ".join(
        s["text"] + s["voice"] for s in sb["scenes"]).lower()
    assert "ou tapez le lien" in sb["scenes"][-1]["text"]


def test_corrections_v3_bloquantes():
    mutations = [
        lambda p: p["commerce"]["hook"].update(complete_by_s=1.4),
        lambda p: p["scenes"][2]["motion"].update(first_delay_s=0.5),
        lambda p: p["scenes"][2]["motion"].update(zoom_pct=1.0),
        lambda p: p["commerce"]["typography"].update(min_body_px=44),
        lambda p: p["scenes"][3].update(text="349 DH"),
        lambda p: p["scenes"][-1].update(
            text=p["scenes"][-1]["text"].replace("ou tapez le lien",
                                                 "pour commander")),
        lambda p: p["commerce"]["typography"].update(url_font_px=34),
        lambda p: p["commerce"].update(product="Sac en cuir"),
    ]
    for fn in mutations:
        plan = _plan()
        fn(plan)
        errs = qc_plan(plan)
        assert any("v4" in e for e in errs), errs
        assert any(e.startswith("appris[") for e in errs), errs


def test_voix_cache_v4_sans_matiere_ni_prix_repete():
    texts = [t for _, _, t in CACHE_VOICE_MAP_V4]
    assert sum(bool(PRICE_RE.search(t)) for t in texts) == 1
    assert "cuir" not in " ".join(texts).lower()


if __name__ == "__main__":
    for n, f in list(globals().items()):
        if n.startswith("test_"):
            f()
            print("OK", n)
