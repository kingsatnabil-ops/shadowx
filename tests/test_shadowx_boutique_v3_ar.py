"""Tests boutique v3 AR (RTL RAQM, miroir des scènes FR)."""
# CI / clone propre : dépendance(s) optionnelle(s) absente(s) -> suite
# skippée proprement par unittest discover, au lieu d'un échec d'import.
# Avec Pillow/numpy installés (local), tous les tests tournent comme avant.
import unittest as _unittest
try:
    import numpy  # noqa: F401
    import PIL  # noqa: F401
except ImportError as _e:
    raise _unittest.SkipTest(
        f"dépendance optionnelle absente: {_e.name} "
        "(pip install Pillow numpy)")
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
import numpy as np
import shadowx_art as art
import shadowx_boutique_v3 as v3
import shadowx_boutique_v3_ar as ar
from shadowx_qc import qc_plan
from shadowx_templates_pro import build_storyboard_pro, DURATIONS


def _sb():
    return build_storyboard_pro({"lang": "ar",
                                "product_photos": v3.DEFAULT_PHOTOS,
                                "usage": "demo-interne"})


def test_raqm_et_polices_arabes():
    assert ar.RAQM, "RAQM requis pour l'arabe (ligatures/RTL)"
    for role in ("kufi_semi", "naskh_bold", "sans_ar"):
        assert ar.font_ar_path(role), role


def test_headline_rtl_accent_a_gauche():
    """Lecture RTL : 1re partie à droite, mot accentué doré à gauche."""
    th = art.get_theme("ivoire-prune")
    sp = ar.headline_ar([("الحقيبة ", False), ("المميزة", True)],
                        104, th["ink"], th["accent"])
    a = np.asarray(sp).astype(int)
    alpha = a[:, :, 3] > 40
    gold = alpha & (np.abs(a[:, :, 0] - th["accent"][0]) < 40) \
        & (np.abs(a[:, :, 1] - th["accent"][1]) < 40)
    ink = alpha & ~gold
    assert gold.any() and ink.any()
    xs = np.arange(sp.width)
    assert (xs * gold).sum() / gold.sum() < (xs * ink).sum() / ink.sum()


def test_prix_et_pill_lisibles_sans_tofu():
    th = art.get_theme("ivoire-prune")
    price = ar.ar_sprite("349 درهم", "kufi_bold", 196,
                         (*th["ink"], 255), leading=1.25)
    assert 600 < price.width < 1000 and price.height > 120
    pill = ar.pill_ar(th, "الدفع عند الاستلام، 24 إلى 48 ساعة", 32)
    assert pill.width < 980           # tient dans la zone sûre
    badge = ar.badge_ar(th, "349 درهم", r=126)
    assert badge.size == (260, 260)


def test_sprites_rtl_transparents():
    th = art.get_theme("ivoire-prune")
    for sp in (ar.pill_ar(th, "باليد", 30),
               ar.info_card_ar(th, "01", "الدفع عند الاستلام",
                               "الدفع نقدًا عند الوصول"),
               ar.spec_row_ar(th, "01", "سلسلة ذهبية"),
               ar.monogram_ar(th, "متجر لينا", 46),
               ar.eyebrow_ar(th, "تشكيلة جديدة")):
        assert sp.mode == "RGBA" and sp.getpixel((0, 0))[3] == 0


def test_plan_ar_qc_pro():
    sb = _sb()
    assert sb["lang"] == "ar" and sb["request"]["price"] == "349 درهم"
    assert qc_plan(sb["plan"]) == []


def test_scenes_ar_huit_roles_miroir():
    sb = _sb()
    prep = v3._prep_photos(v3.DEFAULT_PHOTOS)
    scenes = ar.build_scenes_ar(sb["request"], DURATIONS, prep)
    assert len(scenes) == 8
    assert [round(s.dur, 2) for s in scenes] == DURATIONS
    # fantôme arabe + arche sous le produit (pile photos)
    assert isinstance(scenes[0].photos[0], ar.GhostLayer)
    assert isinstance(scenes[0].photos[1], v3.SpriteLayer)
    frame = scenes[0].render(1.6, "fade_slide_scale")
    assert frame.size == (1080, 1920)
    first = scenes[0].render(0.12, "fade_slide_scale")
    assert np.asarray(first).mean() < 235   # produit déjà présent
    fin = scenes[7].render(4.5, "fade_slide_scale")
    assert fin.size == (1080, 1920)


if __name__ == "__main__":
    for n, f in list(globals().items()):
        if n.startswith("test_"):
            f(); print("OK", n)
