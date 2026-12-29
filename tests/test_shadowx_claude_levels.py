"""Plan Claude L0-L3 : étiquetage, lip-sync, identité, dédup, inventaire."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import shadowx_claude_levels as C  # noqa: E402
from shadowx_learn import check_plan_learned, load_rules  # noqa: E402

NEW_JOKE = ["القهوة واجدة، شكون غادي يشرب الأول؟",
            "أنا، غير ما تقوليش زد السكر!"]


class TestClaudeLevels(unittest.TestCase):
    def test_niveaux_calcules(self):
        self.assertEqual(C.compute_level({}), "L0")
        self.assertEqual(C.compute_level(
            {"dialogue_source": "cache_audio", "new_captions": True}), "L1")
        self.assertEqual(C.compute_level(
            {"dialogue_source": "tts_new"}), "L2")
        self.assertEqual(C.compute_level(
            {"generative_model": "wan", "new_pixels": True}), "L3")

    def test_label_generation_interdit_hors_l3(self):
        r = C.evaluate({"dialogue_source": "cache_audio",
                        "new_captions": True,
                        "label": "nouveau visage généré"})
        self.assertEqual(r["verdict"], "NO-GO")
        self.assertIn("generation_label_forbidden",
                      {d["code"] for d in r["defects"]})

    def test_niveau_declare_mensonger_refuse(self):
        r = C.evaluate({"claimed_level": "L3",
                        "dialogue_source": "cache_audio",
                        "new_captions": True})
        self.assertEqual(r["level"], "L1")
        self.assertEqual(r["verdict"], "NO-GO")

    def test_manifeste_honnete(self):
        m = C.build_manifest({"dialogue_source": "tts_new",
                              "mouth_visible": False, "voiceover": True,
                              "dialogue": NEW_JOKE})
        self.assertEqual(m["level"], "L2")
        self.assertFalse(m["is_generation"])
        self.assertTrue(m["joke_fingerprint"])

    def test_bouche_visible_nouvelle_blague_sans_lipsync_refusee(self):
        r = C.evaluate({"dialogue_source": "tts_new",
                        "mouth_visible": True, "dialogue": NEW_JOKE},
                       jokes=[])
        self.assertEqual(r["verdict"], "NO-GO")
        self.assertIn("new_joke_visible_mouth_no_lipsync",
                      {d["code"] for d in r["defects"]})

    def test_bouche_non_declaree_refusee(self):
        r = C.evaluate({"dialogue_source": "tts_new",
                        "dialogue": NEW_JOKE}, jokes=[])
        self.assertEqual(r["verdict"], "NO-GO")

    def test_lipsync_mesure_au_seuil_passe(self):
        for lip in ({"measured": True, "method": "syncnet",
                     "lse_c": 6.5, "lse_d": 7.5},
                    {"measured": True, "method": "mouth_offset",
                     "offset_ms": 25, "coverage": 0.95}):
            r = C.evaluate({"dialogue_source": "tts_new",
                            "mouth_visible": True, "lip_sync": lip,
                            "dialogue": NEW_JOKE}, jokes=[])
            self.assertEqual(r["verdict"], "GO", r["defects"])

    def test_lipsync_sous_seuil_refuse(self):
        r = C.evaluate({"dialogue_source": "tts_new",
                        "mouth_visible": True,
                        "lip_sync": {"measured": True, "method": "syncnet",
                                     "lse_c": 5.0, "lse_d": 9.0},
                        "dialogue": NEW_JOKE}, jokes=[])
        self.assertEqual(r["verdict"], "NO-GO")

    def test_voix_off_reaction_voie_sure(self):
        plan = C.make_voiceover_reaction_plan(
            {"dialogue_source": "tts_new", "mouth_visible": True,
             "dialogue": NEW_JOKE,
             "shots": [{"scale": "large", "dur": 3.0},
                       {"scale": "punch", "dur": 3.0}]})
        self.assertFalse(plan["mouth_visible"])
        self.assertTrue(all(not s["mouth_visible"]
                            for s in plan["shots"]))
        r = C.evaluate(plan, jokes=[])
        self.assertEqual((r["level"], r["verdict"]), ("L2", "GO"))

    def test_identite_l3_seuils(self):
        base = {"generative_model": "gemini-pro", "new_pixels": True,
                "label": "génération"}
        self.assertEqual(C.evaluate(base)["verdict"], "NO-GO")
        ok = dict(base, identity={"arcface_cosine": 0.62, "std": 0.03,
                                  "samples": 24})
        self.assertEqual(C.evaluate(ok)["verdict"], "GO")
        ko = dict(base, identity={"arcface_cosine": 0.40, "std": 0.03,
                                  "samples": 24})
        self.assertEqual(C.evaluate(ko)["verdict"], "NO-GO")

    def test_personnage_sans_visage_go_bloque(self):
        r = C.evaluate({"dialogue_source": "cache_audio",
                        "requires_cache_face": True})
        self.assertEqual(r["verdict"], "NO-GO")

    def test_dedup_blagues_exact_et_proche(self):
        jokes = [{"id": "x", "lines": NEW_JOKE,
                  "fingerprint": C.joke_fingerprint(NEW_JOKE)}]
        self.assertFalse(C.check_joke(NEW_JOKE, jokes)["ok"])
        proche = ["القهوة واجدة شكون غادي يشرب الأول",
                  "أنا غير ما تقوليش زد السكر"]
        self.assertFalse(C.check_joke(proche, jokes)["ok"])
        autre = ["الخبز سخون، شكون غادي يقطع؟", "أنا، بالسكين الكبير"]
        self.assertTrue(C.check_joke(autre, jokes)["ok"])

    def test_inventaire_cache_reel(self):
        inv = C.inventory()
        self.assertGreaterEqual(inv["cache_go_servables"], 1)
        self.assertIn("qardoucha",
                      inv["personnages_bloques_sans_visage_go"])
        self.assertIn("kardouch", inv["personnages_servables"])
        self.assertGreaterEqual(inv["blagues_enregistrees"], 1)

    def test_regles_apprises_bloquantes(self):
        checks = {r["check"] for r in load_rules()}
        self.assertTrue({"claude_level_label", "claude_lipsync_measured",
                         "claude_identity_threshold", "joke_dedup"}
                        <= checks)
        errs = check_plan_learned(
            {"dialogue_source": "tts_new", "mouth_visible": True,
             "label": "nouveau visage généré", "dialogue": NEW_JOKE})
        self.assertGreaterEqual(len(errs), 2)

    def test_status_doctor(self):
        self.assertTrue(C.status()["ok"])


if __name__ == "__main__":
    unittest.main()
