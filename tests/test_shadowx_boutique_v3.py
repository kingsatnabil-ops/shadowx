"""Tests intégrateur boutique v3 (fusion art+photo+audio+template pro)."""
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
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
from PIL import Image
import shadowx_art as art
import shadowx_boutique_v3 as v3
from shadowx_qc import qc_plan
from shadowx_templates_pro import build_storyboard_pro, DURATIONS


def test_scenes_v3_huit_roles():
    sb = build_storyboard_pro({"lang": "fr",
                               "product_photos": v3.DEFAULT_PHOTOS,
                               "usage": "demo-interne"})
    prep = v3._prep_photos(v3.DEFAULT_PHOTOS)
    assert prep["qc"]["ok"] and prep["p95_spread_after"] < \
        prep["qc"]["p95_spread_before"]
    assert set(prep["cutouts"]) == {0, 2}      # faces studio détourées
    scenes = v3.build_scenes_v3(sb["request"], DURATIONS, prep)
    assert len(scenes) == 8
    assert [round(s.dur, 2) for s in scenes] == DURATIONS
    # arche sous le produit (pile photos), pas en layer texte par-dessus
    assert isinstance(scenes[0].photos[0], v3.SpriteLayer)
    assert isinstance(scenes[0].photos[1], v3.ProductLayer)
    frame = scenes[0].render(1.6, "fade_slide_scale")
    assert frame.size == (1080, 1920)
    # première frame quasi pleine (couverture Shorts/Reels, pas de fondu)
    first = scenes[0].render(0.12, "fade_slide_scale")
    import numpy as np
    assert np.asarray(first).mean() < 235      # produit déjà présent


def test_plan_v3_qc_et_entree_bornee():
    sb = build_storyboard_pro({"lang": "fr",
                               "product_photos": v3.DEFAULT_PHOTOS,
                               "usage": "demo-interne"})
    anim = sb["plan"]["commerce"]["animation"]
    assert anim["moving_text"] is True
    assert anim["max_slide_px"] <= 24 and anim["entrance_dur"] <= 0.55
    assert anim["then_static"] is True
    assert qc_plan(sb["plan"]) == []


def test_voix_cache_map_coherente():
    roles = [r for r, _, _ in v3.CACHE_VOICE_MAP]
    assert roles == ["hook", "detail", "vues", "benefice", "fiche",
                     "prix", "infos", "fin"]
    assert "349 DH" in v3.CACHE_VOICE_MAP[0][2]     # prix dès le hook
    for _, parts, _ in v3.CACHE_VOICE_MAP:
        for fname, a, b in parts:
            assert (v3.V2_DIR / fname).exists(), fname
            assert 0 <= a < b


def test_sprites_v3_sans_bloc_noir():
    th = art.get_theme("ivoire-prune")
    for sp in (v3.pill_sprite(th, "Test", 32),
               v3.info_card(th, "01", "Livraison", "Avec suivi"),
               v3.spec_row(th, "01", "Anse chaîne dorée"),
               v3.arch_backdrop(th, 400, 500)):
        assert sp.mode == "RGBA" and sp.getpixel((0, 0))[3] == 0


if __name__ == "__main__":
    for n, f in list(globals().items()):
        if n.startswith("test_"):
            f(); print("OK", n)
