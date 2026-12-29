#!/usr/bin/env python3
"""Style قردوش/قردوشة : structure, QC bloquant, prompts, registre."""
import copy
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
try:
    import PIL  # noqa
except ImportError:
    raise unittest.SkipTest("Pillow absent (clone propre CI)")

from shadowx_qardouch import (EPISODES, ROLES, gemini_prompt,
                              qc_dialogue, status)
from shadowx_qc import STYLE_SPECS, detect_style, qc_plan, qc_style
from shadowx_styles import DEMOS, make_plan


def plan():
    return make_plan("qardouch", [3.0, 2.5, 3.0, 2.5, 2.5])


class TestQardouch(unittest.TestCase):
    def test_style_enregistre(self):
        self.assertIn("qardouch", STYLE_SPECS)
        self.assertEqual(STYLE_SPECS["qardouch"]["roles"], ROLES)
        self.assertIn("qardouch", DEMOS)
        self.assertEqual(detect_style(plan()), "qardouch")

    def test_plan_conforme_go(self):
        self.assertEqual(qc_plan(plan()), [])
        self.assertTrue(status()["ok"])

    def test_episodes_dialogues_ok(self):
        for ep in EPISODES.values():
            self.assertEqual(qc_dialogue(ep["lines"]), [], ep)

    def test_copie_tiktok_bloquee(self):
        bad = [("قردوشة", "نوض تصلي صلاة الفجر دابا"),
               ("قردوش", "واخا غادي نتزوج أربعة"),
               ("قردوشة", "بشرط تقول بسلامة قدامي"),
               ("قردوش", "وإلا سكت غادي نبقى"),
               ("قردوشة", "صافي نوض تصلي دابا")]
        errs = qc_dialogue(bad)
        self.assertTrue(any("copie TikTok" in e for e in errs), errs)

    def test_vulgarite_bloquee(self):
        p = plan()
        p["scenes"][1]["voice"] = p["scenes"][1]["text"] = \
            "نتا حمار ما غاديش نوض"
        self.assertTrue(any("vulgarité" in e for e in qc_style(p)))

    def test_sous_titre_exact_bloquant(self):
        p = plan()
        p["scenes"][0]["text"] = "قردوش نوض"
        self.assertTrue(any("sous-titre exact" in e
                            for e in qc_style(p)))
        p = plan()
        p["scenes"][0]["text"] = p["scenes"][0]["voice"] = \
            "kardouch nouḍ daba"
        self.assertTrue(qc_style(p))

    def test_condition_deux_temps_bloquante(self):
        p = plan()
        p["scenes"][2]["voice"] = p["scenes"][2]["text"] = \
            "واخا قول للمخدة بسلامة قدامي"
        self.assertTrue(any("condition-1" in e for e in qc_style(p)))

    def test_chute_sans_boucle_bloquee(self):
        p = plan()
        p["scenes"][4]["voice"] = p["scenes"][4]["text"] = \
            "صافي سالينا الهضرة يا قردوش"
        self.assertTrue(any("chute-boucle" in e for e in qc_style(p)))

    def test_prompts_gemini_prets(self):
        for eid in ("chambre-aube", "cafe"):
            prompt = gemini_prompt(eid)
            self.assertIn("قردوشة", prompt)
            self.assertIn("brown hoodie", prompt)
            self.assertIn("no text", prompt)
            for _, line in EPISODES[eid]["lines"]:
                self.assertIn(line, prompt)

    def test_registre_personnages(self):
        from shadowx_characters import BASE
        by_id = {c["id"]: c for c in BASE}
        self.assertEqual(by_id["kardouch"]["name"], "قردوش")
        self.assertEqual(by_id["qardoucha"]["name"], "قردوشة")
        self.assertTrue(by_id["qardoucha"]["requires_cache_face"])

    def test_echappatoire_sans_bloc(self):
        p = plan()
        del p["style"]
        self.assertEqual(detect_style(p), "qardouch")
        self.assertTrue(any("non déclaré" in e for e in qc_style(p)))


if __name__ == "__main__":
    unittest.main()
