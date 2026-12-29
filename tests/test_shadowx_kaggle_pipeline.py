import json
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import shadowx_kaggle_pipeline as kp


def good_row(**kw):
    row = {"plan": 1, "seed": 101, "model": "Wan2.2-S2V-14B",
           "duree_s": 4.0, "dialogue": True, "lse_c": 6.5, "lse_d": 7.0,
           "arcface_cosine": 0.62, "arcface_std": 0.03,
           "phash_hamming_min": 18, "dino_background": 0.9,
           "height": 720, "fps": 24}
    row.update(kw)
    return row


class TestKagglePipeline(unittest.TestCase):
    def test_status_inventaire_notebooks(self):
        st = kp.status()
        self.assertTrue(st["ok"], st)
        self.assertTrue(20 <= st["kardouch_images"] <= 40)
        self.assertTrue(1 <= st["salon_plaques"] <= 3)
        self.assertEqual(len(st["notebooks"]), 5)
        self.assertFalse(st["gpu_launched"])

    def test_launch_refuse_sans_verification_telephone(self):
        self.assertFalse(kp.launch()["launched"])
        self.assertFalse(kp.launch(kaggle_phone_verified=True)["launched"])

    def test_modeles_licences_libres_epingles(self):
        for m in kp.MODELS.values():
            self.assertIn(m["license"], ("Apache-2.0", "MIT"))
        self.assertEqual(kp.MODELS["lipsync"]["name"], "MuseTalk-1.5")

    def test_script_3_plans_dialogue_verrouille(self):
        self.assertEqual(len(kp.SCRIPT["plans"]), 3)
        self.assertTrue(all(p["duree_s"] >= 4 for p in kp.SCRIPT["plans"]))
        self.assertTrue(kp.SCRIPT["regles"]
                        ["dialogue_verrouille_avant_generation"])

    def test_preuve_go_et_nogo(self):
        rows = [good_row(plan=i) for i in (1, 2, 3)]
        self.assertTrue(kp.evaluate_proof(rows)["ok"])
        bad = [good_row(), good_row(lse_c=5.0), good_row(phash_hamming_min=3)]
        verdict = kp.evaluate_proof(bad)
        self.assertFalse(verdict["ok"])
        self.assertTrue(any("LSE-C" in f for f in verdict["failures"]))
        self.assertTrue(any("pHash" in f for f in verdict["failures"]))

    def test_mesure_absente_nogo(self):
        rows = [good_row(arcface_cosine=None)] * 3
        self.assertFalse(kp.evaluate_proof(rows)["ok"])

    def test_phash_hamming(self):
        inv = json.load(open(os.path.join(kp.OUT, "inventaire.json"),
                             encoding="utf-8"))
        first = inv["kardouch_images"][0]
        path = os.path.join(kp.INV_DIR, first["file"])
        self.assertEqual(kp.phash64(path), first["phash"])
        self.assertEqual(kp.hamming(first["phash"], first["phash"]), 0)

    def test_csv_preuve(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            path = kp.write_proof_csv([good_row()], os.path.join(d, "p.csv"))
            self.assertIn("lse_c", open(path, encoding="utf-8").read())

    def test_keyframe_oom_vram_offload_sequentiel(self):
        src = open(os.path.join(kp.OUT, "paquet-01", "01-keyframe-run.py"),
                   encoding="utf-8").read()
        compile(src, "01-keyframe-run.py", "exec")
        # encodeur détruit avant chargement transformer, jamais co-résidents
        self.assertLess(src.index("del enc_pipe, text_encoder"),
                        src.index("from_single_file"))
        self.assertIn("text_encoder=None", src)
        self.assertIn("cuda:1", src)          # 2e GPU si T4 x2
        self.assertIn("Q3_K_S", src)          # 9,2 Go, pas Q4 12,47
        self.assertIn('"w": 448, "h": 800', src)
        self.assertIn("Q2_K", src)            # repli OOM sous-processus
        self.assertNotIn("Q4_K_S.gguf", src)


if __name__ == "__main__":
    unittest.main()
