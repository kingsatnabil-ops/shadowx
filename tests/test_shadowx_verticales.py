import sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from shadowx_verticales import VERTICALES, catalogue, plan

EXPECTED = {"series","traduction","hivernia","musique","enfants","avatar",
            "films","jeux","education","actu","immobilier","voitures","restaurants"}

class TestVerticales(unittest.TestCase):
    def test_toutes_presentes(self):
        self.assertEqual(set(VERTICALES), EXPECTED)
        self.assertEqual(len(catalogue()), 13)
    def test_plan_complet(self):
        for k in EXPECTED:
            p = plan(k, "brief test", flags={b: True for b in
                 ["consentement","source_verifiee","bien_reel_verifie","vehicule_verifie",
                  "accord_restaurant","produit_prix_verifies","droits_musique","securite_enfants"]})
            self.assertFalse(p["bloque"], k)
            self.assertFalse(p["paid"]); self.assertFalse(p["publie"])
            self.assertGreater(p["duree_totale_s"], 0)
            self.assertTrue(p["qc_bloquant"] and p["cache_requis"] and p["manques"])
    def test_bloqueurs(self):
        self.assertTrue(plan("avatar")["bloque"])          # pas de consentement
        self.assertTrue(plan("actu")["bloque"])            # pas de source vérifiée
        self.assertTrue(plan("immobilier")["bloque"])
        self.assertFalse(plan("avatar", flags={"consentement": True})["bloque"])
        self.assertFalse(plan("series")["bloque"])
    def test_inconnue_refusee(self):
        with self.assertRaises(ValueError): plan("crypto")
    def test_qc_domaine(self):
        self.assertTrue(any("prix" in q for q in plan("hivernia")["qc_bloquant"]))
        self.assertTrue(any("plaque" in q for q in plan("voitures")["qc_bloquant"]))
        self.assertTrue(any("mot pour mot" in q for q in plan("traduction")["qc_bloquant"]))

if __name__ == "__main__":
    unittest.main()
