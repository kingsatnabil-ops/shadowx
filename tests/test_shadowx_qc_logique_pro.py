"""QC logique/pro automatique 27 déc. 2026 : défaut Vol.14 bloqué."""
import copy
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import shadowx_defect_solutions as D  # noqa: E402
import shadowx_qc_logique_pro as Q  # noqa: E402


def good(**kw):
    plan = copy.deepcopy(Q._good_plan())
    plan.update(kw)
    return plan


def codes(plan):
    return {d["code"] for d in Q.evaluate(plan)["defects"]}


class TestQcLogiquePro(unittest.TestCase):
    def test_status_bon_go_vol14_nogo(self):
        st = Q.status()
        self.assertTrue(st["ok"], st)
        self.assertIn("vehicule_sans_pilote", st["bad_codes"])

    def test_voiture_sans_pilote_refusee_action_auto(self):
        p = good()
        p["clips"][0]["driver_visible"] = False
        r = Q.evaluate(p)
        self.assertEqual(r["verdict"], "NO-GO")
        acts = [a for a in r["actions"]
                if a["type"] == "regenerate_clip"]
        self.assertTrue(acts and acts[0]["paid"] is False)
        self.assertIn("steering wheel", acts[0]["prompt_fix"])

    def test_pilote_non_declare_mesure_absente_refus(self):
        p = good()
        del p["clips"][1]["driver_visible"]
        self.assertIn("vehicule_sans_pilote", codes(p))

    def test_mains_ceinture_logo_anatomie(self):
        p = good()
        p["clips"][0]["hands_on_controls"] = False
        p["clips"][0]["seatbelt"] = False
        p["clips"][1]["plate_readable"] = True
        p["clips"][2]["hands_ok"] = False
        self.assertTrue({"pilote_mains_absentes",
                         "pilote_sans_ceinture",
                         "logo_ou_plaque_lisible",
                         "anatomie_deformee"} <= codes(p))

    def test_plage_vide_refusee_gens_ok(self):
        p = good()
        p["clips"][0]["people_visible"] = 0
        self.assertIn("lieu_peuple_vide", codes(p))
        self.assertEqual(Q.evaluate(good())["verdict"], "GO")

    def test_vide_explicite_brief_ok(self):
        p = good(empty_vehicle_ok=True)
        p["clips"][0]["driver_visible"] = False
        p["clips"][0]["people_visible"] = 0
        self.assertNotIn("vehicule_sans_pilote", codes(p))

    def test_montage_pro_renouvellement_boucle_beat(self):
        p = good(assembly={})
        p["clips"] = [dict(p["clips"][0], id="x", dur=90.0)] * 3
        self.assertTrue(
            {"segment_trop_long_sans_renouvellement",
             "plans_non_varies", "transitions_non_propres",
             "coupes_hors_musique", "titres_hors_zone_sure"}
            <= codes(p))

    def test_short_fadein_premiere_frame_loudness(self):
        p = good(fade_in=True, loudness_lufs=-20.0,
                 true_peak_dbtp=0.0)
        del p["first_frame_bright"]
        self.assertTrue({"fondu_ouverture_short",
                         "premiere_frame_non_prouvee",
                         "loudness_hors_cible",
                         "true_peak_trop_haut"} <= codes(p))

    def test_frames_qc_chaque_clip_final(self):
        p = good()
        p["clips"][2]["qc_frames_checked"] = False
        self.assertIn("frames_qc_non_relues", codes(p))

    def test_branche_porte_unique_defect_solutions(self):
        plan = dict(D._good_plan())
        plan.update(Q._bad_plan())
        r = D.evaluate(plan, blocked_characters=["qardoucha"])
        self.assertEqual(r["verdict"], "NO-GO")
        self.assertTrue({"logique_scene", "montage_pro"}
                        <= set(r["checks_failed"]))
        # plan propre historique toujours GO (aucune régression)
        self.assertEqual(
            D.evaluate(D._good_plan(),
                       blocked_characters=["qardoucha"])["verdict"],
            "GO")


if __name__ == "__main__":
    unittest.main()
