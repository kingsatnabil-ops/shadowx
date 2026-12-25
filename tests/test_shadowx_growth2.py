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
import sys, tempfile, os
sys.path.insert(0, str(__import__('pathlib').Path(__file__).parent.parent))
from shadowx_growth2 import MissQueue, dedup_check, quality_gate, demand_radar, compile_prompt
from shadowx_pro import dhash
from PIL import Image

def test_single_flight_and_radar():
    with tempfile.TemporaryDirectory() as d:
        q = MissQueue(os.path.join(d,"q.json"))
        r = {"scene":"voiture route","style":"pro"}
        assert q.enqueue(r)["status"] == "queued"
        assert q.enqueue(r)["status"] == "already-queued"   # génération unique
        assert q.enqueue(r)["demand"] == 3
        q.enqueue({"scene":"plage"})
        assert demand_radar(q)[0]["demand"] == 3

def test_dedup_and_gate():
    with tempfile.TemporaryDirectory() as d:
        p = os.path.join(d,"a.png"); Image.new("L",(64,64),180).save(p)
        assert dedup_check(p, {p: dhash(p)})["duplicate"] is True
    assert quality_gate({"width":1920,"height":1080,"fps":30,"lufs":-14,"tp":-1.5,
                         "black_frames":0,"logo_suspects":0})["pass"] is True
    assert quality_gate({"width":640,"fps":30,"lufs":-8,"tp":0})["pass"] is False

def test_prompt_compiler():
    fr = compile_prompt("voiture de luxe route côtière coucher de soleil couple")
    assert "luxury car" in fr and "coastal road" in fr and "no logo" in fr
    ar = compile_prompt("سيارة فاخرة طريق ساحلي غروب")
    assert "luxury car" in ar and "sunset" in ar

if __name__ == "__main__":
    for n,f in list(globals().items()):
        if n.startswith("test_"): f(); print("OK",n)
