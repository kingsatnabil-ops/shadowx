import sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import shadowx_tech_autolearn as T

class TestTech(unittest.TestCase):
    def test_catalogue(self):
        r = T.report(); self.assertGreaterEqual(r["techniques"], 45)
        self.assertTrue(all(x["priorite"] >= 0 for x in r["catalogue"]))
        self.assertEqual(r["catalogue"], sorted(r["catalogue"], key=lambda x: -x["priorite"]))
    def test_bandit_explore_then_exploit(self):
        b = T.Bandit(["a", "b"])
        self.assertIn(b.choose(["a", "b"]), ("a", "b"))  # inconnu d'abord
        for _ in range(10): b.update("a", 1.0); b.update("b", 0.0)
        self.assertEqual(b.choose(["a", "b"]), "a")
        with self.assertRaises(ValueError): b.update("a", 2)
    def test_embed_search(self):
        docs = ["qardouch singe hoodie marron", "voiture luxe nuit rooftop", "كنافة famille egyptienne"]
        self.assertIn("singe", T.search("singe qardouch", docs)[0]["doc"])
        self.assertAlmostEqual(T.cosine(T.embed("abc"), T.embed("abc")), 1.0, places=6)
    def test_cache_value(self):
        self.assertEqual(T.cache_value({"reuse": 9, "size_mb": 5, "novelty": 80})["decision"], "garder")
        self.assertEqual(T.cache_value({"rights_ok": False})["decision"], "quarantaine")
        self.assertNotEqual(T.cache_value({"reuse": 0, "size_mb": 500, "novelty": 0})["decision"], "supprimer")
    def test_active_learning(self):
        n = [{"key": "x", "score": 50, "uncertainty": 0.1, "coverage_gap": 0.1},
             {"key": "y", "score": 50, "uncertainty": 1.0, "coverage_gap": 1.0}]
        self.assertEqual(T.next_generation(n)[0]["key"], "y")
    def test_calibrate_floor(self):
        pairs = [(0.9, True)] * 10 + [(0.2, False)] * 10
        c = T.calibrate(pairs); self.assertGreaterEqual(c["seuil"], 0.50)
        self.assertEqual(c["precision"], 1.0)
        self.assertEqual(T.calibrate([])["n"], 0)
    def test_lora_manifest_gates(self):
        m = T.lora_manifest([{"id": 1, "qc": "GO", "rights_ok": True},
                             {"id": 2, "qc": "GO", "rights_ok": False},
                             {"id": 3, "qc": "NO-GO", "rights_ok": True}])
        self.assertEqual((m["count"], m["excluded"]), (1, 2))

if __name__ == "__main__":
    unittest.main()
