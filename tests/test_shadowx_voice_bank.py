#!/usr/bin/env python3
"""Tests banque voix Gemini ShadowX (26 déc. 2026)."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from shadowx_voice_bank import (BY_ID, NEW_CHARACTER, SCENARIO_TEST,
                                SEGMENTS, status, validate_plan)


class TestVoiceBank(unittest.TestCase):
    def test_bank_segments(self):
        self.assertGreaterEqual(len(SEGMENTS), 11)
        chars = {s["character"] for s in SEGMENTS}
        self.assertIn("kardouch", chars)
        self.assertIn("kardouch-vendeur-jus", chars)
        for s in SEGMENTS:
            self.assertLess(s["start_s"], s["end_s"])
            self.assertTrue(any("\u0600" <= c <= "\u06ff"
                                for c in s["text"]))

    def test_status_ok(self):
        st = status()
        self.assertTrue(st["ok"], st)
        self.assertTrue(st["wav_hash_ok"])
        self.assertTrue(st["foreign_mouth_refused"])

    def test_scenario_plan_go(self):
        plan = [{"segment_id": s, "caption": BY_ID[s]["text"],
                 "visual": "source"} for s in SCENARIO_TEST["segments"]]
        self.assertEqual(validate_plan(plan), [])
        # Scénario nouveau : segments de plusieurs vidéos différentes
        sources = {BY_ID[s]["source"] for s in SCENARIO_TEST["segments"]}
        self.assertGreaterEqual(len(sources), 3)

    def test_foreign_mouth_refused(self):
        seg = BY_ID["qardouch-akaltaha"]
        errs = validate_plan([{"segment_id": seg["id"],
                               "caption": seg["text"],
                               "visual": "autre-bouche"}])
        self.assertTrue(errs)

    def test_caption_must_equal_voice(self):
        errs = validate_plan([{"segment_id": "qardouch-akaltaha",
                               "caption": "autre texte",
                               "visual": "source"}])
        self.assertTrue(errs)

    def test_tts_clone_refused(self):
        seg = BY_ID["qardouch-akaltaha"]
        for flag in ("tts", "clone"):
            errs = validate_plan([{"segment_id": seg["id"],
                                   "caption": seg["text"],
                                   "visual": "reaction", flag: True}])
            self.assertTrue(errs, flag)

    def test_unknown_segment_refused(self):
        errs = validate_plan([{"segment_id": "inconnu",
                               "caption": "x", "visual": "source"}])
        self.assertTrue(errs)

    def test_new_character_original(self):
        c = NEW_CHARACTER
        self.assertEqual(c["name"], "ميمون")
        self.assertTrue(c["requires_cache_face"])
        self.assertFalse(c["scenario_nouveau"]["copie_tiktok"])
        texts = " ".join(d["text"]
                         for d in c["scenario_nouveau"]["dialogues"])
        for banned in ("صلاة", "الفجر", "أربعة", "سلف", "ألف درهم"):
            self.assertNotIn(banned, texts)
        self.assertIn(c["voice_bank_reference"], BY_ID)


if __name__ == "__main__":
    unittest.main()
