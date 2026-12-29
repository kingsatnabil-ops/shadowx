"""QC défauts visuels 29 déc. 2026 : Bedroom 33 s bloqué.

Cause racine corrigée : qc_frames_checked=True (booléen) suffisait
à déclarer « aucun défaut » sur une vidéo pleine de défauts
visibles/logiques. Maintenant : revue structurée plan par plan
liée à la planche contact + mesures pixels, champ absent = NO-GO.
"""
import copy
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import shadowx_defect_solutions as D  # noqa: E402
import shadowx_qc_defauts_visuels as Q  # noqa: E402


def bedroom_plan(**kw):
    plan = {"final_delivery": True, "format": "music",
            "brief": "belles femmes au volant",
            "clips": [{"id": s["id"], "start": s["start"],
                       "dur": 5.5}
                      for s in Q._bedroom_review()["shots"]],
            "visual_review": Q._bedroom_review()}
    plan.update(kw)
    return plan


def codes(plan):
    return {d["code"] for d in Q.evaluate_plan(plan)["defects"]}


class TestQcDefautsVisuels(unittest.TestCase):
    def test_status(self):
        st = Q.status()
        self.assertTrue(st["ok"], st)

    def test_bedroom_tous_defauts_detectes(self):
        r = Q.evaluate_plan(bedroom_plan())
        self.assertEqual(r["verdict"], "NO-GO")
        for code in ("yeux_fermes_conduite", "regard_hors_route",
                     "mains_hors_volant", "sans_ceinture",
                     "telephone_en_main", "route_illogique",
                     "lunettes_soleil_nuit",
                     "conducteur_non_identifiable",
                     "geometrie_vehicule_deformee",
                     "doigts_fusionnes", "chronologie_incoherente",
                     "angle_repete_sans_histoire",
                     "titre_incoherent"):
            self.assertIn(code, codes(bedroom_plan()))

    def test_booleen_seul_ne_suffit_plus(self):
        plan = bedroom_plan()
        del plan["visual_review"]
        plan["clips"] = [{**c, "qc_frames_checked": True}
                         for c in plan["clips"]]
        r = Q.evaluate_plan(plan)
        self.assertEqual(r["verdict"], "NO-GO")
        self.assertIn("revue_visuelle_absente",
                      {d["code"] for d in r["defects"]})

    def test_champ_absent_refuse_pas_suppose_bon(self):
        plan = bedroom_plan()
        review = copy.deepcopy(Q._good_review())
        del review["shots"][0]["eyes_open"]
        plan["clips"] = [{"id": f"s{i+1}", "start": i * 6.0,
                          "dur": 6.0} for i in range(4)]
        plan["visual_review"] = review
        plan["story_thread"] = "meme femme"
        self.assertIn("revue_visuelle_incomplete", codes(plan))

    def test_revue_sans_planche_refusee(self):
        plan = bedroom_plan()
        plan["visual_review"] = {**Q._bedroom_review(),
                                 "contact_sheet_sha256": "x"}
        self.assertIn("revue_sans_planche", codes(plan))

    def test_plan_propre_go(self):
        plan = {"final_delivery": True, "format": "music",
                "brief": "femme au volant jour vers nuit",
                "story_thread": "meme femme, jour vers nuit",
                "clips": [{"id": f"s{i+1}", "start": i * 6.0,
                           "dur": 6.0} for i in range(4)],
                "visual_review": Q._good_review()}
        self.assertEqual(Q.evaluate_plan(plan)["verdict"], "GO")

    def test_non_final_non_declenche(self):
        plan = bedroom_plan(final_delivery=False)
        del plan["visual_review"]
        self.assertEqual(Q.evaluate_plan(plan)["verdict"], "GO")

    def test_branche_porte_unique(self):
        r = D.evaluate(bedroom_plan(),
                       blocked_characters=["qardoucha"])
        self.assertEqual(r["verdict"], "NO-GO")
        self.assertIn("qc_visuel_defauts", r["checks_failed"])
        # plan propre historique toujours GO
        self.assertEqual(
            D.evaluate(D._good_plan(),
                       blocked_characters=["qardoucha"])["verdict"],
            "GO")


if __name__ == "__main__":
    unittest.main()
