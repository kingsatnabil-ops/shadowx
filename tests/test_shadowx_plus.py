import sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from shadowx_plus import (CAPACITES, analytics_resume, calendrier, catalogue,
                          declinaisons, plan, priorites, provenance_manifest,
                          quota_plan, verifier_provenance)

class TestPlus(unittest.TestCase):
    def test_37_capacites_6_familles(self):
        self.assertEqual(len(CAPACITES), 37)
        self.assertEqual(len(catalogue()), 37)
        self.assertEqual({v[0] for v in CAPACITES.values()},
                         {"distribution", "donnees", "confiance", "production",
                          "audio_image", "domaines"})
    def test_plans_complets_jamais_payes_publies(self):
        for k in CAPACITES:
            p = plan(k, "brief", flags={CAPACITES[k][5]: True} if CAPACITES[k][5] else {})
            self.assertFalse(p["bloque"], k)
            self.assertFalse(p["paid"]); self.assertFalse(p["publie"])
            self.assertTrue(p["qc_bloquant"] and p["cache_requis"] and p["manques"])
    def test_bloqueurs_durs(self):
        for k in ("sante", "finance", "juridique", "memoire_familiale",
                  "marketplace", "api_sdk", "agriculture_elevage"):
            self.assertTrue(plan(k)["bloque"], k)
        self.assertFalse(plan("finance", flags={"source_financiere_verifiee": True})["bloque"])
        self.assertFalse(plan("voyage")["bloque"])
    def test_inconnue_refusee(self):
        with self.assertRaises(ValueError): plan("crypto_lambo")
        with self.assertRaises(ValueError): declinaisons(30, ["myspace"])
    def test_declinaisons(self):
        d = declinaisons(600)
        self.assertEqual(len(d), 7)
        shorts = next(x for x in d if x["plateforme"] == "shorts")
        self.assertEqual(shorts["duree_cible_s"], 60); self.assertTrue(shorts["coupe_requise"])
        self.assertTrue(all(not x["publie"] for x in d))
    def test_provenance_chaine(self):
        m = provenance_manifest([{"id": "a", "niveau": "L3", "verdict": "GO"},
                                 {"id": "b", "niveau": "L2", "verdict": "GO"}])
        self.assertTrue(verifier_provenance(m))
        m["entries"][0]["verdict"] = "modifié"
        self.assertFalse(verifier_provenance(m))
        with self.assertRaises(ValueError):
            provenance_manifest([{"id": "x", "niveau": "génération", "verdict": "GO"}])
    def test_quota(self):
        q = quota_plan([{"id": "faible", "score": 40, "cout": 1},
                        {"id": "fort", "score": 90, "cout": 2},
                        {"id": "moyen", "score": 70, "cout": 2}], quota=3)
        self.assertEqual(q["choisis"], ["fort"]); self.assertFalse(q["paid"])
        self.assertEqual(set(q["differes"]), {"faible", "moyen"})
    def test_analytics(self):
        a = analytics_resume(10000, 980, 900, 1960, 4000)
        self.assertEqual(a["ctr_pct"], 9.8); self.assertEqual(a["retention_pct"], 49.0)
        self.assertIn("nourrir le cache", a["verdict"]); self.assertFalse(a["chiffres_inventes"])
        petit = analytics_resume(90, 3, 9, 100, 200)
        self.assertIn("trop petit", petit["verdict"])
    def test_calendrier_et_priorites(self):
        c = calendrier("2026-12-28", 3, 2)
        self.assertEqual([x["date"] for x in c],
                         ["2026-12-28", "2026-12-30", "2027-01-01"])
        self.assertTrue(all("rien publié" in x["statut"] for x in c))
        p = priorites()
        self.assertEqual(p[0]["priorite"], 5)
        self.assertTrue(all(p[i]["priorite"] >= p[i + 1]["priorite"]
                            for i in range(len(p) - 1)))

if __name__ == "__main__":
    unittest.main()
