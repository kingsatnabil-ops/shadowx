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
import sys; sys.path.insert(0, str(__import__('pathlib').Path(__file__).parent.parent))
from shadowx_content import (THEMES, write_themes, make_storyboard, qc_storyboard,
                             captions_srt, captions_ass, sfx_path, SFX_DIR)

SB = make_storyboard("Démo", "editorial-bilingue", [
    {"dur": 3, "visual": "hook", "caption_fr": "Générer une fois", "caption_ar": "أنشئ مرة واحدة", "sfx": "whoosh"},
    {"dur": 4, "visual": "cache", "caption_fr": "Réutiliser toujours", "caption_ar": "أعد الاستخدام دائمًا", "sfx": "pop"},
])

def test_themes_fr_ar():
    assert set(write_themes()) == {"modern-fr", "minimal-ar", "editorial-bilingue"}
    assert THEMES["minimal-ar"]["rtl"] is True

def test_storyboard_qc_ok():
    assert qc_storyboard(SB) == [] and SB["duration_s"] == 7 and SB["approved"] is False

def test_qc_rejects():
    bad = make_storyboard("x", "modern-fr", [
        {"dur": 9, "visual": "v", "caption_fr": "", "caption_ar": "x" * 91, "sfx": "nope"}])
    errs = qc_storyboard(bad)
    assert len(errs) >= 4, errs

def test_captions_fr_ar():
    assert "Générer une fois" in captions_srt(SB, "fr")
    assert "أنشئ مرة واحدة" in captions_srt(SB, "ar")
    ass_ar = captions_ass(SB, "ar")
    assert "Noto Sans Arabic" in ass_ar and "Dialogue:" in ass_ar

def test_sfx_catalog_29():
    wavs = list(SFX_DIR.glob("*.wav")); assert len(wavs) == 29
    assert sfx_path("whoosh").exists()
    assert (SFX_DIR / "LICENSE-ContentSkills-MIT.txt").exists()

if __name__ == "__main__":
    for n, f in list(globals().items()):
        if n.startswith("test_"): f(); print("OK", n)
