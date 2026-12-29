import json, os, sys, tempfile, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import shadowx_architecture as arch

FAM = os.path.join(arch.ROOT, "exports/analyse-inverse/famille-egyptienne",
                   "analyse-inverse.json")


class TestArchitecture(unittest.TestCase):
    def test_7_couches(self):
        st = arch.status()
        self.assertTrue(st["ok"], st["layers"])
        self.assertEqual(len(st["layers"]), 7)
        self.assertEqual(len(st["durable_rules"]), 5)
        self.assertEqual(st["cache"]["altered"], [])
        self.assertGreaterEqual(st["cache"]["verified"], 25)

    def test_6_passes(self):
        fam = json.load(open(FAM, encoding="utf-8"))
        self.assertEqual(len(arch.six_passes(fam)), 6)

    def test_plan_strict(self):
        self.assertTrue(arch.validate_plan_strict(
            {"request": "x", "cast_names": ["kardouch"],
             "changes": {"mouvement": "push-in", "s2v": True}})["ok"])
        bad = arch.validate_plan_strict({"token": "abc", "inconnu": 1})
        self.assertFalse(bad["ok"])
        self.assertTrue(any("secret" in e for e in bad["errors"]))

    def test_job_immuable(self):
        with tempfile.TemporaryDirectory() as d:
            a = arch.immutable_job({"x": 1}, d)
            b = arch.immutable_job({"x": 1}, d)
            self.assertEqual(a["job_sha256"], b["job_sha256"])
            self.assertTrue(b["reused"])

    def test_qc_pass_fail(self):
        fam = json.load(open(FAM, encoding="utf-8"))
        self.assertEqual(arch.qc_pass_fail(fam)["verdict"], "FAIL")
        ok = arch.qc_pass_fail(fam, measures={
            "phash_hamming_min": 18, "identity_cosine": 0.62,
            "identity_std": 0.03, "scene_logic": 95,
            "dialogue_exact_pct": 100})
        self.assertEqual(ok["verdict"], "PASS")


if __name__ == "__main__":
    unittest.main()
