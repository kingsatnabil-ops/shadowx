import json, os, sys, tempfile, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import shadowx_brain as br
from shadowx_learn import check_plan_learned

FAM = os.path.join(br.ROOT, "exports/analyse-inverse/famille-egyptienne",
                   "analyse-inverse.json")


class TestBrain(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.a = json.load(open(FAM, encoding="utf-8"))

    def test_status_base(self):
        st = br.status()
        self.assertTrue(st["ok"], st)
        self.assertGreaterEqual(st["recipes"], 2)
        self.assertGreaterEqual(st["counts"]["facts"], 39)
        self.assertGreaterEqual(st["counts"]["references"], 25)
        self.assertGreaterEqual(st["rules_total"], 67)

    def test_raisonnement_comprend_et_choisit(self):
        r = br.reason("génère Kardouch dans le salon famille كنافة",
                      self.a, {})
        self.assertIn("kardouch", r["understanding"]["intents"])
        self.assertTrue(r["selected"]["facts"])
        self.assertEqual(len(r["variants"]), 3)
        self.assertEqual(r["verdict"], "GO_PLAN")

    def test_incoherences_bloquantes(self):
        inc = br.detect_incoherences({
            "cast_names": ["father"], "replaced_person": "father",
            "captions": ["tkchab", "Kardouch arrive"],
            "dialogue": [{"texte": "sans locuteur"}],
            "phash_hamming_min": 3})
        codes = {i["code"] for i in inc if i["severity"] == "blocking"}
        self.assertTrue({"replaced_person_still_present",
                         "subtitle_wrong_arabic_term",
                         "caption_on_absent_character",
                         "dialogue_without_speaker",
                         "copied_source_pixels"} <= codes)

    def test_generate_from_db_trace(self):
        with tempfile.TemporaryDirectory() as d:
            db = os.path.join(d, "t.db")
            br.ingest_analysis(self.a, db_path=db, learn=False)
            r = br.generate_from_db(
                "génère Kardouch salon famille", self.a,
                {"personnage": "Kardouch assis"},
                plan={"cast_names": ["kardouch"],
                      "rights_status": "cache GO"},
                db_path=db, learn=False)
            self.assertEqual(r["verdict"], "GO_PLAN")
            self.assertTrue(r["db_trace_id"].startswith("trace-"))
            self.assertEqual(r["job"]["kaggle"]["model"], "Wan2.2-TI2V-5B")

    def test_autolearn_regles_bloquantes(self):
        errs = check_plan_learned({
            "from_database": True, "cast_names": ["father"],
            "replaced_person": "father", "phash_hamming_min": 0,
            "incoherences": [{"code": "x", "severity": "blocking"}]})
        self.assertGreaterEqual(len(errs), 3, errs)


if __name__ == "__main__":
    unittest.main()
