#!/usr/bin/env python3
"""Tests shadowx_art : thèmes, typo, motion borné QC, transitions, rendu."""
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

PHOTOS = [str(Path(__file__).parent.parent / "examples" / f"sac_{i}.jpg")
          for i in (1, 2, 3, 4)]  # photos locales optionnelles, absentes du repo


def test_themes_complets():
    assert len(art.THEMES) >= 3
    for name in art.THEMES:
        th = art.get_theme(name)
        for k in ("bg_top", "bg_bottom", "ink", "accent", "soft", "shape"):
            assert k in th, (name, k)
        # contraste encre/fond : écart de luminance net, jamais noir sur noir
        lum = lambda c: 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]
        assert abs(lum(th["ink"]) - lum(th["bg_top"])) > 90, name


def test_theme_inconnu_rejete():
    try:
        art.get_theme("capcut-flashy")
        assert False
    except ValueError:
        pass


def test_polices_locales():
    for role in ("display", "display_italic", "sans", "sans_med", "arabic"):
        assert art.font_path(role), role
        assert art.font(role, 48).size == 48


def test_easings_bornes():
    for name, fn in art.EASINGS.items():
        assert abs(fn(0)) < 0.01 and abs(fn(1) - 1) < 0.01, name
    assert art.anim_p(0, delay=0.5) == 0
    assert art.anim_p(10, delay=0.5, dur=0.45) == 1


def test_ken_burns_plafond_qc():
    for p in (0, 0.5, 1):
        scale, dx, dy = art.ken_burns(p, zoom_pct=25)   # demande excessive
        assert scale <= 1.03 + 1e-9, scale              # plafonné à 3 %
        assert abs(dx) <= 6 and abs(dy) <= 6


def test_qc_animation_block_honnete():
    strict = art.qc_animation_block(zoom_pct=9, transition_dur=2.0,
                                    text_motion="fade")
    assert strict["zoom_pct"] == 3.0 and strict["transition_dur"] == 0.30
    assert strict["moving_text"] is False
    slide = art.qc_animation_block(text_motion="fade_slide_scale")
    assert slide["moving_text"] is True     # déclaré, pas maquillé


def test_slide_borne():
    ly = art.Layer(art.text_sprite("Test", "sans", 40, (0, 0, 0, 255)),
                   0, 0, dx=500, dy=-500)
    assert abs(ly.dx) <= art.MAX_SLIDE_PX and abs(ly.dy) <= art.MAX_SLIDE_PX


def test_typo_sans_bloc_noir():
    sp = art.text_sprite("Maison Lina", "display", 80, (46, 26, 51, 255))
    assert sp.mode == "RGBA"
    assert sp.getpixel((0, 0))[3] == 0      # fond transparent, aucun bloc
    hl = art.headline_sprite([("Le sac ", False), ("signature", True)],
                             80, (46, 26, 51), (166, 124, 38))
    assert hl.width > 300 and hl.getpixel((0, 0))[3] == 0


def test_tracking_elargit():
    d = __import__("PIL.ImageDraw", fromlist=["Draw"]).Draw(
        Image.new("RGBA", (8, 8)))
    f = art.font("sans_med", 34)
    assert art.tracked_width(d, "COLLECTION", f, 10) > \
        art.tracked_width(d, "COLLECTION", f, 0)


def test_vecteurs():
    th = art.get_theme("ivoire-prune")
    for sp in (art.monogram_sprite(th, "ML", 54, "Maison Lina"),
               art.price_badge_sprite(th, "349 DH"),
               art.frame_sprite(400, 600, th),
               art.progress_sprite(th, 0.5, 2, 6),
               art.hairline_sprite(200, th["accent"])):
        assert sp.mode == "RGBA" and sp.width > 10 and sp.height > 2


def test_masque_arche():
    m = art.shape_mask(400, 600, "arch")
    assert m.getpixel((200, 300)) > 200     # centre plein
    assert m.getpixel((2, 2)) < 60          # coin haut vide (arche)


def test_transitions():
    th = art.get_theme("noir-or")
    a = Image.new("RGB", (art.W, art.H), (240, 230, 210))
    b = Image.new("RGB", (art.W, art.H), (20, 16, 12))
    for kind in art.TRANSITIONS:
        mid = art.apply_transition(a, b, 0.5, kind, th)
        assert mid.size == (art.W, art.H)
        end = art.apply_transition(a, b, 1.0, kind, th)
        assert end.getpixel((540, 960)) == (20, 16, 12), kind


def test_scene_render_zones_sures():
    th = art.get_theme("sauge-atelier")
    s = art.Scene(3.0, th)
    s.add(art._eyebrow(th, "Test"), 100, 200)
    frame = s.render(1.5)
    assert frame.size == (1080, 1920) and frame.mode == "RGB"
    # fond clair (pas de noir) pour un thème clair
    assert sum(frame.getpixel((540, 1500))) > 480


def test_demo_storyboard():
    scenes = art.build_boutique_demo(PHOTOS, "ivoire-prune")
    assert len(scenes) == 6
    total = sum(s.dur for s in scenes)
    assert 15 <= total <= 25, total
    assert all(s.transition in art.TRANSITIONS for s in scenes)
    for name in art.THEMES:                 # tous les thèmes construisent
        assert len(art.build_boutique_demo(PHOTOS, name)) == 6


def test_render_video_court(tmp=None):
    import tempfile
    th = art.get_theme("terracotta-sable")
    s1 = art.Scene(0.6, th, transition="wipe")
    s1.add_photo(PHOTOS[0], (230, 352, 620, 742))
    s2 = art.Scene(0.6, th)
    s2.add(art._eyebrow(th, "Fin"), 540, 900, anchor="topcenter")
    with tempfile.TemporaryDirectory() as d:
        out = Path(d) / "mini.mp4"
        r = art.render_video([s1, s2], out, fps=10)
        assert out.exists() and r["size"] > 5000 and r["frames"] == 12


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for fn in fns:
        fn()
        print("OK", fn.__name__)
    print(f"{len(fns)}/{len(fns)} tests shadowx_art OK")
