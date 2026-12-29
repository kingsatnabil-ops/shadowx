import os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import shadowx_principle as pr
from shadowx_agent import call_tool


class TestPrinciple(unittest.TestCase):
    def test_8_piliers_ok(self):
        st = pr.status()
        self.assertTrue(st["ok"], st["pillars"])
        self.assertEqual(len(st["pillars"]), 8)
        self.assertTrue(all(st["pillars"].values()))
        self.assertGreaterEqual(st["rules_total"], 67)
        self.assertFalse(st["paid"])

    def test_invariants(self):
        blob = " ".join(pr.INVARIANTS)
        for needle in ("génération", "décryptage", "absent", "tracée",
                       "quarantaine", "NO-GO"):
            self.assertIn(needle, blob)

    def test_agent_brain(self):
        r = call_tool("shadowx_brain",
                      {"request": "génère Kardouch salon famille كنافة"})
        self.assertTrue(r["ok"], r)
        self.assertTrue(r["principle"]["ok"])
        self.assertIn("kardouch", r["reasoning"]["understanding"]
                      ["intents"])


if __name__ == "__main__":
    unittest.main()
