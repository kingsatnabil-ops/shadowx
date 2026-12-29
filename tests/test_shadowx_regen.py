"""Régénération depuis cache : montage != régénération (26 déc. 2026)."""
import sys, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from shadowx_regen import SCENE, classify, assert_regeneration  # noqa: E402


class TestRegen(unittest.TestCase):
    def test_scene_composite_pas_generation(self):
        # Rejets Nabil 26 déc. : « C'est pas logique ça »,
        # « Même la génération n'a rien fait ».
        c = classify(SCENE)
        self.assertEqual(c["kind"], "composite"); self.assertTrue(c["ok"])
        faux = classify({**SCENE, "label": "regeneration"})
        self.assertFalse(faux["ok"])
        self.assertIn("compositing/segmentation != génération",
                      faux["errors"][0])
        with self.assertRaises(AssertionError):
            assert_regeneration(SCENE)

    def test_vraie_generation_exige_modele_et_logique(self):
        plan = {"label": "generation", "generative_model": "wan-test",
                "synthesized_new_pixels": True,
                "identity_from_cache_reference": True,
                "new_pose_generated": True, "scene_logic_qc": True}
        self.assertEqual(classify(plan)["kind"], "generation")
        for k in list(plan)[1:]:
            q = dict(plan); q[k] = False
            self.assertFalse(classify(q)["ok"], k)

    def test_montage_refuse_etiquette_regeneration(self):
        # Le cas rejeté par Nabil : segments inchangés remontés.
        plan = {"label": "regeneration", "segments": ["famille", "kardouch"],
                "new_camera": True}
        c = classify(plan)
        self.assertEqual(c["kind"], "montage"); self.assertFalse(c["ok"])
        self.assertIn("!= génération", c["errors"][0])
        with self.assertRaises(AssertionError):
            assert_regeneration(plan)

    def test_montage_honnete_autorise_sans_etiquette(self):
        c = classify({"label": "montage", "segments": ["a", "b"]})
        self.assertEqual(c["kind"], "montage"); self.assertTrue(c["ok"])

    def test_chaque_preuve_est_obligatoire(self):
        for k in ("character_extracted", "new_decor_composite", "relight",
                  "new_camera", "new_dialogue"):
            plan = dict(SCENE); plan[k] = False
            self.assertEqual(classify(plan)["kind"], "montage", k)

    def test_dialogue_sous_titres_exacts(self):
        textes = [d[4] for d in SCENE["dialogue"]]
        self.assertIn("أنا كاردوش، أحسن جوس دورونج في المدينة", textes)
        self.assertTrue(all("tkchab" not in t and "lmdamma" not in t
                            for t in textes))
        # Couverture parole : intervalles ordonnés, sans chevauchement
        iv = [(d[0], d[1]) for d in SCENE["dialogue"]]
        self.assertEqual(iv, sorted(iv))
        for (_, a), (b, _) in zip(iv, iv[1:]):
            self.assertLessEqual(a, b)

    def test_learn_bloque_montage_appele_regeneration(self):
        from shadowx_learn import check_plan_learned
        rules = [{"id": "regen-test", "check": "regen_not_montage", "params": {},
                  "defect_code": "montage_called_regeneration"}]
        errs = check_plan_learned({"label": "regeneration"}, rules=rules)
        self.assertTrue(errs)
        self.assertEqual(check_plan_learned(SCENE, rules=rules), [])
        self.assertTrue(check_plan_learned(
            {**SCENE, "label": "generation"}, rules=rules))


if __name__ == "__main__":
    unittest.main()
