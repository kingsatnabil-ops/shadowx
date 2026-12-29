import json, sys, tempfile, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import shadowx_gemini_max as gm

class TestGeminiMax(unittest.TestCase):
    def test_elements_et_score(self):
        s, el = gm.reuse_score("قردوش singe marche en ville sous la pluie avec un parapluie, il dit en darija")
        self.assertIn("personnage", el); self.assertIn("prop", el)
        self.assertGreaterEqual(s, 5)
    def test_plan_classe_par_reutilisation(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td)/"jobs.json"
            p.write_text(json.dumps({"jobs":[
                {"id":"a","state":"awaiting_generation","brief":{"prompt":"une plage"}},
                {"id":"b","state":"awaiting_generation","brief":{"prompt":"قردوش singe parle darija plage parapluie nuit"}},
                {"id":"c","state":"go","brief":{"prompt":"x"}}]}))
            r = gm.plan_session(quota=1, jobs_path=p)
            self.assertEqual(r["session"][0]["job_id"], "b")
            self.assertEqual(r["en_attente"], 2)
    def test_harvest_et_next_time(self):
        clip = Path(__file__).resolve().parent.parent/"exports/agent/new-marche-ville-seed280312-4481922f.mp4"
        if not clip.is_file(): self.skipTest("démo absente")
        with tempfile.TemporaryDirectory() as td:
            st = Path(td)/"h.json"
            r = gm.harvest(clip, prompt="singe marche ville pluie parapluie",
                           dialogue="salam sahbi", state_path=st,
                           out_dir=Path(td)/"out")
            e = r["entry"]
            self.assertEqual(e["status"], "pending_qc")
            self.assertFalse(e["servable"])
            self.assertTrue(e["assets"]["keyframes"])
            self.assertEqual(e["atomes_dialogue"], ["salam","sahbi"])
            r2 = gm.harvest(clip, state_path=st, out_dir=Path(td)/"out")
            self.assertTrue(r2["duplicate"])
            n = gm.next_time("singe marche ville pluie parapluie", state_path=st)
            # Récolte pending_qc non servable : jamais L1, génération L3.
            self.assertEqual(n["niveau"], "L3"); self.assertEqual(n["quota_gemini"], 1)
            n3 = gm.next_time("astronaute danse sur mars", state_path=st)
            self.assertEqual(n3["niveau"], "L3")
if __name__ == "__main__":
    unittest.main()

class TestGeminiMaxV2(unittest.TestCase):
    def test_gaps_et_combo_coherent(self):
        with tempfile.TemporaryDirectory() as td:
            st = Path(td)/"h.json"
            g = gm.gaps(st); self.assertEqual(g["couverture_pct"], 0.0)
            c = gm.combo_prompts(quota=3, state_path=st)
            self.assertEqual(len(c["prompts"]), 3)
            for pr in c["prompts"]:
                self.assertGreaterEqual(pr["axes_manquants_couverts"], 4)
                self.assertIn(pr["dialogue_exact"], pr["prompt_pret_a_coller"])
                self.assertFalse(pr["paid"])
    def test_quota_refuse_epuise(self):
        with tempfile.TemporaryDirectory() as td:
            st = Path(td)/"q.json"
            self.assertTrue(gm.quota_use("a", quota_jour=1, state_path=st)["ok"])
            r = gm.quota_use("b", quota_jour=1, state_path=st)
            self.assertFalse(r["ok"]); self.assertEqual(r["restants"], 0)
    def test_scan_inbox_vide(self):
        with tempfile.TemporaryDirectory() as td:
            r = gm.scan_inbox(inbox=Path(td), state_path=Path(td)/"h.json")
            self.assertEqual(r["recoltes"], [])
    def test_prompt_inconnu_pas_nom_de_fichier_et_doublon_qc(self):
        # Régression 28 déc. 2026 : les 3 modèles Gemini avaient pour
        # "prompt" leur nom de fichier browser-download, éléments=0,
        # et un re-harvest ne mettait rien à jour.
        clip = Path(__file__).resolve().parent.parent/"exports/agent/new-marche-ville-seed280312-4481922f.mp4"
        if not clip.is_file(): self.skipTest("démo absente")
        with tempfile.TemporaryDirectory() as td:
            inbox = Path(td)/"inbox"; inbox.mkdir()
            import shutil; shutil.copy(clip, inbox/"browser-download-x.mp4")
            st = Path(td)/"h.json"
            r = gm.scan_inbox(inbox=inbox, state_path=st)
            e = list(json.loads(st.read_text())["entries"].values())[0]
            self.assertEqual(e["prompt"], "")
            self.assertEqual(e["prompt_status"], "inconnu")
            self.assertEqual(r["couverture"]["prompt_inconnu"], 1)
            # Sidecars identification + prompt INCONNU : doublon fusionné
            (inbox/"browser-download-x.prompt.txt").write_text("INCONNU\n")
            (inbox/"browser-download-x.identification.json").write_text(json.dumps({
                "identification": "femme takchita défilé",
                "prompt_status": "inconnu",
                "elements_observes": {"personnage": ["femme"]},
                "qc": {"verdict": "NO-GO", "raisons": ["loudness"]}}))
            gm.scan_inbox(inbox=inbox, state_path=st)
            e = list(json.loads(st.read_text())["entries"].values())[0]
            self.assertEqual(e["status"], "pending_qc")
            self.assertFalse(e["servable"])
            self.assertEqual(e["qc"]["verdict"], "NO-GO")
            cov = gm.coverage(st)
            self.assertEqual(cov["axes"]["personnage"], ["femme"])
            self.assertEqual(cov["servables"], 0)
            self.assertEqual(cov["pending_qc"], 1)
