#!/usr/bin/env python3
"""Régression plan Claude traduit vidéo (25 déc. 2026) : seuils
mesurés, réalisme général, go/no-go 0 critique / 0 majeur."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from shadowx_qc import qc_video_pro
from shadowx_qc_video import (THRESHOLDS, qc_measured_video,
                              qc_realism_block, verdict)

GOOD_MEASURED = {
    "width": 1080, "height": 1920, "fps": 24.0, "duration_s": 13.7,
    "av_gap_s": 0.012, "loudness_lufs": -14.3, "true_peak_dbtp": -1.88,
    "silence_max_s": 0.0, "dead_max_s": 0.0, "static_tail_s": 0.0,
    "black_opening_s": 0.0, "black_max_s": 0.0,
    "audio_sample_rate": 48000, "impact_offset_max_s": 0.0,
    "caption_offset_max_s": 0.001, "cut_grid_offset_max_s": 0.001,
}
GOOD_REALISM = {
    "human_photoreal": True, "frames_checked": True,
    "face_checked": True, "hands_checked": True,
    "static_tail_excluded": True, "burned_text_handled": True,
    "native_fps": True, "face_morph_defects": 0, "hand_defects": 0,
    "extra_limb_defects": 0, "face_closeup_static_s": 0.8,
}


class TestSeuils(unittest.TestCase):
    def test_mesures_conformes_go(self):
        v = verdict(qc_measured_video(GOOD_MEASURED))
        self.assertEqual(v["verdict"], "GO", v)

    def test_defauts_historiques_rejetes(self):
        # Défauts réels 25 déc. : queue statique 2,75 s, impact
        # désaligné, loudness source -20,36 LUFS.
        bad = dict(GOOD_MEASURED, static_tail_s=2.75,
                   impact_offset_max_s=0.30, loudness_lufs=-20.36,
                   av_gap_s=0.30)
        v = verdict(qc_measured_video(bad))
        self.assertEqual(v["verdict"], "NO-GO")
        codes = {d["code"] for d in v["defects"]}
        self.assertTrue({"static_tail", "impact_desync", "loudness",
                         "av_desync"} <= codes, codes)
        self.assertGreaterEqual(v["counts"]["critical"], 3)

    def test_mesure_absente_majeur(self):
        v = verdict(qc_measured_video({}))
        self.assertEqual(v["verdict"], "NO-GO")
        self.assertGreaterEqual(v["counts"]["major"], 10)

    def test_noir_ouverture_critique(self):
        v = verdict(qc_measured_video(
            dict(GOOD_MEASURED, black_opening_s=0.4)))
        self.assertEqual(v["counts"]["critical"], 1)

    def test_seuils_uniques(self):
        self.assertEqual(THRESHOLDS["impact_offset_max_s"], 0.04)
        self.assertEqual(THRESHOLDS["static_tail_max_s"], 1.2)
        self.assertEqual(THRESHOLDS["face_morph_defects_max"], 0)


class TestRealismeGeneral(unittest.TestCase):
    def test_bloc_conforme(self):
        self.assertEqual(qc_realism_block(GOOD_REALISM), [])

    def test_morphing_critique(self):
        defects = qc_realism_block(
            dict(GOOD_REALISM, face_morph_defects=1))
        self.assertEqual([d["severity"] for d in defects], ["critical"])

    def test_tag_humain_sans_preuve_bloque_hors_action(self):
        # Renommer le style ne contourne plus : tag humain suffit.
        plan = {"subject_tags": ["vrai-humain"],
                "scenes": [{"visual_tags": ["humain"]}]}
        errs = qc_video_pro(plan)
        self.assertTrue(any("NO-GO" in e for e in errs), errs)
        self.assertTrue(any("réalisme pro" in e for e in errs), errs)

    def test_plan_humain_conforme(self):
        plan = {"subject_tags": ["humain"], "scenes": [],
                "realism": GOOD_REALISM,
                "measured_video": GOOD_MEASURED}
        self.assertEqual(qc_video_pro(plan), [])

    def test_plan_neutre_non_concerne(self):
        plan = {"scenes": [{"visual_tags": ["cafe"]}]}
        self.assertEqual(qc_video_pro(plan), [])


if __name__ == "__main__":
    unittest.main()
