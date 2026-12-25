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
from shadowx_pro import cache_key, build_timeline, export_filter, dhash, image_search
from PIL import Image
import tempfile, os

def test_cache_deterministic():
    a = cache_key("master", "abc", {"crf": 16}); b = cache_key("master", "abc", {"crf": 16})
    assert a == b
    assert cache_key("master", "abd", {"crf": 16}) != a          # 1 byte changed = miss
    assert cache_key("mezzanine", "abc", {"crf": 20}) != a       # stage/params differ

def test_timeline():
    tl = build_timeline([120]*7)
    assert tl["frames"] == 840 and tl["duration_s"] == 28.0 and tl["hook_frame"] == 0
    assert all(c["start_frame"] % 20 == 0 for c in tl["cuts"])

def test_export_filters():
    assert "1080:1920" in export_filter("9x16") and "sin(t" in export_filter("9x16")
    assert "1920:1080" in export_filter("16x9")

def test_image_search():
    with tempfile.TemporaryDirectory() as d:
        p1, p2 = os.path.join(d,"a.png"), os.path.join(d,"b.png")
        Image.new("L",(64,64),200).save(p1); Image.new("L",(64,64),200).save(p2)
        res = image_search(p1, {p2: dhash(p2)})
        assert res[0]["distance"] == 0

if __name__ == "__main__":
    for n,f in list(globals().items()):
        if n.startswith("test_"): f(); print("OK",n)
