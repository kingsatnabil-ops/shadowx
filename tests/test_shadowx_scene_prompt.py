#!/usr/bin/env python3
"""Prompt scène v2 (28 déc. 2026) : custom = seul scénario.

Régressions corrigées : « no subtitles » activait les sous-titres,
« aucun combat » gardait les frappes sakuga, verbatim modifié par
une ponctuation ajoutée, peau/mouillé imposés à un singe, plan
unique imposé malgré champ-contrechamp, durée/format du custom
contredisant la spec sans blocage."""
import sys, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from shadowx_gemini_realism import compile_prompt, qc_prompt

PLACEHOLDER = {
    "subject": "exactly the characters described in the custom prompt",
    "environment": "exactly the location described in the custom prompt"}


def spec(style, custom, **kw):
    return {"style": style, **PLACEHOLDER,
            "custom_prompt": custom, **kw}


class TestScenePrompt(unittest.TestCase):
    def test_no_subtitles_ne_les_active_pas(self):
        custom = ("قردوش كيسد المظلة وسط الشتا وكيتبلل هو. "
                  "Fixed camera, one monkey only, no subtitles")
        out = compile_prompt(spec("qardouch", custom))
        p = out["prompt"]
        self.assertIn(custom, p)  # verbatim, sans point ajouté
        self.assertIn(f"<<<CUSTOM_PROMPT>>>{custom}"
                      "<<<END_CUSTOM_PROMPT>>>", p)
        self.assertNotIn("subtitles explicitly requested", p)
        self.assertIn("no subtitles burned", p)
        self.assertFalse(out["scene_flags"]["subtitles_requested"])
        for bad in ("pores and sweat", "realistic skin",
                    "keeps both subjects", "adult hero",
                    "human anatomy", "lateral tracking",
                    "exactly the characters described"):
            self.assertNotIn(bad, p, bad)
        self.assertIn("exactly the single described subject", p)

    def test_aucun_combat_anime_sans_frappes(self):
        out = compile_prompt(spec(
            "animation-ninja",
            "Un seul ninja marche lentement, caméra fixe, "
            "aucun combat"))
        p = out["prompt"]
        self.assertNotIn("smear frames on fast strikes", p)
        self.assertNotIn("speed lines, impact", p)
        self.assertFalse(out["scene_flags"]["combat_requested"])

    def test_combat_demande_garde_physique(self):
        out = compile_prompt(spec(
            "action", "Combat chorégraphié sur une plage, "
                      "deux adultes, caméra fixe"))
        self.assertIn("hips rotate before strikes", out["prompt"])
        self.assertTrue(out["scene_flags"]["combat_requested"])

    def test_sous_titres_et_dialogue_exacts(self):
        out = compile_prompt(spec(
            "sketch-darija",
            "Dialogue: «سلام» avec sous-titres arabes exacts, "
            "un seul personnage"))
        p = out["prompt"]
        self.assertIn("subtitles explicitly requested", p)
        self.assertNotIn("subtitles", out["negative"])
        self.assertIn("word for word", p)
        self.assertIn("lip movement synchronized", p)

    def test_conduite_pilote_et_plage_peuplee(self):
        p = compile_prompt(spec(
            "voyage", "Une femme élégante conduit au volant, "
                      "plage peuplée"))["prompt"]
        self.assertIn("driver is clearly visible", p)
        self.assertIn("seatbelt", p)
        self.assertIn("never an empty location", p)
        self.assertNotIn("grounded steps", p)

    def test_coupes_sans_plan_unique(self):
        out = compile_prompt(spec(
            "sketch-darija", "Champ-contrechamp, dialogue «سلام»"))
        self.assertNotIn("one continuous shot", out["prompt"])
        self.assertTrue(out["scene_flags"]["cuts_requested"])

    def test_duree_format_contradictoires_bloques(self):
        r = qc_prompt(spec(
            "action", "Combat plage, durée de 15 secondes, "
                      "format 9:16"))
        self.assertEqual(r["verdict"], "NO-GO")
        codes = {d["code"] for d in r["defects"]}
        self.assertIn("duree_contradictoire", codes)
        self.assertIn("format_contradictoire", codes)
        ok = qc_prompt(spec(
            "action", "Combat plage, durée de 10 secondes, "
                      "format 16:9"))
        self.assertEqual(ok["verdict"], "GO", ok["defects"])

    def test_defaut_sans_adversaire_pas_both_subjects(self):
        p = compile_prompt({
            "style": "voyage", "subject": "a traveler",
            "environment": "historic street"})["prompt"]
        self.assertNotIn("both subjects", p)


if __name__ == "__main__":
    unittest.main()
