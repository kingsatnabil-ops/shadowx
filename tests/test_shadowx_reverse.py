import json, os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import shadowx_reverse as rv

FAM = os.path.join(rv.ROOT, "exports/analyse-inverse/famille-egyptienne",
                   "analyse-inverse.json")


class TestReverse(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.a = json.load(open(FAM, encoding="utf-8"))

    def test_impossible_honnete(self):
        self.assertTrue(any("latent" in x for x in rv.IMPOSSIBLE))
        self.assertEqual(self.a["prompt_reconstruit"]["kind"],
                         "reconstruction")
        self.assertIn("PAS le prompt original",
                      self.a["prompt_reconstruit"]["warning"])

    def test_mesures_famille(self):
        self.assertEqual(self.a["format"], "9:16")
        self.assertEqual(self.a["duration_s"], 9.0)
        self.assertGreaterEqual(self.a["frames"]["count"], 8)
        self.assertEqual(len(self.a["frames"]["phashes"]),
                         self.a["frames"]["count"])
        self.assertEqual(self.a["light_palette"]["lumiere_dominante"],
                         "chaude")
        self.assertEqual(
            self.a["audio"]["transcription"]["status"], "verified")
        self.assertIn("كنافة", self.a["prompt_reconstruit"]["prompt"])

    def test_semantique_unknown_sans_fiche(self):
        # poses jamais fournies -> unknown, jamais devinées
        self.assertEqual(self.a["semantic"]["poses"]["status"], "unknown")
        self.assertEqual(self.a["semantic"]["personnages"]["status"],
                         "verified")

    def test_variante_axes(self):
        job = rv.make_variant(self.a, {
            "personnage": "Kardouch assis à la place du père",
            "dialogue": [{"de_s": 0, "a_s": 2, "texte": "أنا كاردوش"}]})
        self.assertEqual(job["kaggle"]["model"], "Wan2.2-S2V-14B")
        self.assertIn("Kardouch", job["prompt"])
        self.assertFalse(job["paid"])
        with self.assertRaises(ValueError):
            rv.make_variant(self.a, {"seed_original": 42})

    def test_qc_anti_copie(self):
        src = os.path.join(rv.ROOT, "exports/sketch-famille-egyptienne",
                           "sketch-famille-egyptienne-9x16.mp4")
        good = {"identity_cosine": 0.62, "identity_std": 0.03,
                "scene_logic": 95, "dialogue_exact_pct": 100}
        copie = rv.evaluate_candidate(self.a, src, good)
        self.assertEqual(copie["verdict"], "NO-GO")
        self.assertEqual(copie["measures"]["phash_hamming_min"], 0)
        self.assertEqual(rv.evaluate_candidate(self.a)["verdict"], "NO-GO")
        ok = rv.evaluate_candidate(
            self.a, measures={**good, "phash_hamming_min": 18})
        self.assertEqual(ok["verdict"], "GO")

    def test_status(self):
        st = rv.status()
        self.assertTrue(st["ok"])
        self.assertGreaterEqual(len(st["analyses"]), 2)
        self.assertFalse(st["paid"])


if __name__ == "__main__":
    unittest.main()
