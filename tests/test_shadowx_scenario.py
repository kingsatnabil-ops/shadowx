"""Moteur scénarios cache + visages synthétiques + personnages."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import shadowx_scenario as S  # noqa: E402


class TestScenario(unittest.TestCase):
    def test_cinq_scenarios_go_dedup(self):
        scenarios = S.generate_scenarios(5)
        self.assertEqual(len(scenarios), 5)
        for sc in scenarios:
            self.assertEqual(sc["qc"]["verdict"], "GO", sc)
            self.assertEqual(len(sc["lines"]), 5)
            self.assertIn(sc["objet"], sc["lines"][0]["text"])
            self.assertIn(sc["objet"], sc["lines"][-1]["text"])
        fps = {sc["qc"]["joke"]["fingerprint"] for sc in scenarios}
        self.assertEqual(len(fps), 5)

    def test_nouveaux_personnages_complets(self):
        self.assertEqual(len(S.NEW_CHARACTERS), 3)
        for c in S.NEW_CHARACTERS:
            for field in ("name", "role", "caractere", "voice",
                          "tenue", "physique", "relations",
                          "scenarios", "lieux"):
                self.assertTrue(c[field], (c["id"], field))
            self.assertTrue(c["synthetic"])
            self.assertTrue(c["requires_cache_face"])

    def test_fiche_canonique_references_prompt(self):
        sheet = S.canonical_face_sheet(S.NEW_CHARACTERS[0])
        self.assertEqual(sheet["status"], "candidat")
        self.assertEqual(len(sheet["references_required"]), 5)
        self.assertIn("no resemblance to any real person",
                      sheet["prompt_generation"])
        self.assertEqual(
            sheet["anti_ressemblance"]["similarite_max_autre_personne"],
            0.40)

    def test_entree_cache_sans_preuve_refusee(self):
        sheet = S.canonical_face_sheet(S.NEW_CHARACTERS[0])
        r = S.admit_face_to_cache(sheet, {})
        self.assertEqual(r["verdict"], "NO-GO")
        self.assertTrue(r["requires_cache_face"])

    def test_entree_cache_avec_preuve_go(self):
        sheet = S.canonical_face_sheet(S.NEW_CHARACTERS[0])
        r = S.admit_face_to_cache(sheet, {
            "arcface_cosine": 0.72, "std": 0.03, "samples": 24,
            "similarite_autre_personne": 0.21, "qc_verdict": "GO",
            "synthetic_declared": True,
            "references": S.REFERENCE_VIEWS})
        self.assertEqual(r["verdict"], "GO")
        self.assertFalse(r["requires_cache_face"])

    def test_ressemblance_bloquee(self):
        sheet = S.canonical_face_sheet(S.NEW_CHARACTERS[0])
        r = S.admit_face_to_cache(sheet, {
            "arcface_cosine": 0.72, "std": 0.03, "samples": 24,
            "similarite_autre_personne": 0.61, "qc_verdict": "GO",
            "synthetic_declared": True,
            "references": S.REFERENCE_VIEWS})
        self.assertEqual(r["verdict"], "NO-GO")

    def test_vulgarite_copie_bloquees(self):
        sc = S.generate_scenarios(1)[0]
        bad = {**sc, "lines": [dict(l) for l in sc["lines"]]}
        bad["lines"][1]["text"] = bad["lines"][1]["caption"] = \
            "يا حمار، نتزوج أربعة"
        r = S.qc_scenario(bad, jokes=[])
        self.assertEqual(r["verdict"], "NO-GO")
        codes = {d["code"] for d in r["defects"]}
        self.assertIn("vulgarite", codes)
        self.assertIn("copie_reference", codes)

    def test_bouche_visible_sans_lipsync_bloquee(self):
        sc = S.generate_scenarios(5)[-1]
        bad = {**sc, "plans": {"L2": {
            "dialogue_source": "tts_new", "new_joke": True,
            "mouth_visible": True, "dialogue": ["x"]}}}
        self.assertEqual(S.qc_scenario(bad, jokes=[])["verdict"],
                         "NO-GO")

    def test_coherence_lieu_objet_personnage(self):
        sc = S.generate_scenarios(5)[-1]
        bad = {**sc, "objet": "الساعة", "location": "cafe"}
        codes = {d["code"] for d in
                 S.qc_scenario(bad, jokes=[])["defects"]}
        self.assertIn("coherence_lieu_objet", codes)

    def test_plans_l2_l3_honnetes(self):
        scenarios = S.generate_scenarios(5)
        # Nouveaux personnages : L2 bloqué (pas de visage GO),
        # L3 prompt prêt mais NO-GO sans identité mesurée.
        for sc in scenarios[:3]:
            self.assertEqual(sc["qc"]["plan_verdicts"]["L2"], "NO-GO")
            self.assertEqual(sc["qc"]["plan_verdicts"]["L3"], "NO-GO")
            self.assertFalse(sc["job_kaggle"]["paid"])
        # Servables cache : L2 voix off GO.
        for sc in scenarios[3:]:
            self.assertEqual(sc["qc"]["plan_verdicts"]["L2"], "GO")

    def test_inventaire_manques(self):
        gaps = S.inventory_gaps()
        self.assertGreaterEqual(len(gaps["manques"]), 5)
        self.assertTrue(gaps["limites_honnetes"])

    def test_status(self):
        self.assertTrue(S.status()["ok"])


if __name__ == "__main__":
    unittest.main()
