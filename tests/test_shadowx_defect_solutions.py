"""Solutions défauts récents 26 déc. 2026 : porte QC unique bloquante."""
import copy
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import shadowx_defect_solutions as S  # noqa: E402
from shadowx_learn import check_plan_learned, load_rules  # noqa: E402

BLOCKED = ["qardoucha"]


def good(**kw):
    plan = copy.deepcopy(S._good_plan())
    plan.update(kw)
    return plan


def checks(plan):
    return S.evaluate(plan, blocked_characters=BLOCKED)["checks_failed"]


class TestDefectSolutions(unittest.TestCase):
    def test_status_plan_propre_go_rejete_7_defauts(self):
        st = S.status()
        self.assertTrue(st["ok"], st)
        self.assertEqual(set(st["bad_checks_failed"]),
                         {"doublon", "lip_sync", "nouveaute", "voix",
                          "sous_titres", "logique", "realisme"})

    def test_doublon_texte_voix_quasi_et_transcription(self):
        p = good()
        p["repliques"][1] = dict(p["repliques"][0])
        self.assertIn("doublon", checks(p))
        p = good(final_delivery=True)
        del p["transcript"]
        self.assertIn("doublon", checks(p))
        p = good()
        p["transcript"] = p["transcript"] + [p["transcript"][0]]
        self.assertIn("doublon", checks(p))

    def test_lipsync_bouche_visible_dialogue_neuf(self):
        p = good(dialogue_source="tts_new", new_joke=True)
        self.assertIn("lip_sync", checks(p))
        p = good(dialogue_source="tts_new", new_joke=True,
                 lip_sync={"measured": True, "method": "syncnet",
                           "lse_c": 7.0, "lse_d": 7.0})
        self.assertNotIn("lip_sync", checks(p))
        p = good()
        p["repliques"][0]["visual"] = "autre_personnage"
        self.assertIn("lip_sync", checks(p))

    def test_nouveaute_meme_cadrage_et_label_generation(self):
        p = good(shots=[{"scale": "large", "crop": "centre",
                         "dur": 9.0}], segment_reorder=False,
                 new_captions=False)
        self.assertIn("nouveaute", checks(p))
        self.assertIn("nouveaute",
                      checks(good(label="nouveau visage généré")))

    def test_voix_off_cache_tts_clone_refuses_banque_ok(self):
        for src in ("voiceover_new", "tts", "clone", ""):
            self.assertIn("voix", checks(good(dialogue_source=src)),
                          src)
        self.assertNotIn("voix", checks(good()))

    def test_sous_titres_exact_arabe_longueur_translitteration(self):
        p = good()
        p["repliques"][0]["caption"] = "autre texte"
        self.assertIn("sous_titres", checks(p))
        p = good()
        p["repliques"][0]["caption"] = p["repliques"][0]["texte"] = \
            "يا جماعة " * 10
        p["transcript"][0] = p["repliques"][0]["texte"]
        self.assertIn("sous_titres", checks(p))
        p = good()
        p["repliques"][0]["caption"] = "tkchab"
        self.assertIn("sous_titres", checks(p))
        self.assertIn("sous_titres",
                      checks(good(planche_relue=False)))

    def test_logique_cast_dialecte_objet_chute(self):
        self.assertIn("logique", checks(good(cast=["qardoucha"])))
        p = good()
        p["repliques"][0]["dialecte"] = "egyptien"
        self.assertIn("logique", checks(p))
        self.assertIn("logique", checks(good(objet="البراد")))
        self.assertIn("logique",
                      checks(good(lieu_objets=["الكنافة"])))

    def test_realisme_l3_identite_et_pro_validation(self):
        p = good(generative_model="wan", new_pixels=True,
                  dialogue_source="generative_l3", label="génération")
        self.assertIn("realisme", checks(p))
        p["identity"] = {"arcface_cosine": 0.7, "std": 0.02,
                         "samples": 25}
        self.assertNotIn("realisme", checks(p))
        self.assertIn("realisme",
                      checks(good(label="variante parfaite pro")))
        self.assertNotIn("realisme", checks(good(
            label="variante parfaite pro", human_validation=True)))

    def test_chaque_defaut_porte_sa_solution(self):
        r = S.evaluate(S._bad_plan(), blocked_characters=BLOCKED)
        self.assertTrue(all(d["solution"] for d in r["defects"]))

    def test_auto_learn_branche_porte_et_voix_banque(self):
        checks_rules = {r["check"] for r in load_rules()}
        self.assertIn("defect_solutions_gate", checks_rules)
        self.assertIn("gemini_voice_bank_reuse", checks_rules)
        self.assertTrue(check_plan_learned(S._bad_plan()))
        self.assertEqual(check_plan_learned(S._good_plan()), [])


if __name__ == "__main__":
    unittest.main()
