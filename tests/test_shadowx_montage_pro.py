"""Montage pro raisonnable 28 déc. 2026 : beat, plans, QC, loudnorm."""
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import shadowx_montage_pro as M  # noqa: E402

CLIPS = [ROOT / "exports/nouvelles-videos/combat-plage-seed16.mp4",
         ROOT / "exports/nouvelles-videos/conduite-route-seed7.mp4",
         ROOT / "exports/nouvelles-videos/combat-plage-seed2.mp4"]


def fake_clips():
    return [{"path": f"c{i}.mp4", "probe": {"duration_s": 8.0},
             "meta": {}} for i in range(3)]


class TestMontagePro(unittest.TestCase):
    def test_plan_sur_beat_plans_varies_non_dominant(self):
        plan = M.plan_shots(fake_clips(), target_s=24.0, bpm=120.0)
        self.assertEqual(len(plan["shots"]), 8)
        self.assertEqual(plan["shot_s"], 3.0)          # 6 beats à 120 BPM
        self.assertLessEqual(plan["dominant_ratio"], 0.40)
        self.assertGreaterEqual(
            len({s["id"] for s in plan["shots"]}), 3)
        for shot in plan["shots"]:
            self.assertAlmostEqual(
                shot["cut_on_beat_s"] / plan["beat_s"],
                round(shot["cut_on_beat_s"] / plan["beat_s"]))
            self.assertLessEqual(shot["scale"], 1.22)  # punch borné
        scales = [s["scale"] for s in plan["shots"]]
        self.assertTrue(any(a != b for a, b in zip(scales, scales[1:])))

    def test_clip_trop_court_refuse(self):
        clips = fake_clips()
        clips[0]["probe"]["duration_s"] = 2.0
        with self.assertRaises(ValueError):
            M.plan_shots(clips, target_s=24.0)

    def test_filtre_xfade_sans_fondu_ouverture_video(self):
        plan = M.plan_shots(fake_clips(), target_s=24.0)
        filt = M.build_filter(plan, 3, plan["total_s"])
        self.assertIn("xfade=transition=fade", filt)
        self.assertIn("acrossfade", filt)
        # fondu d'ouverture : titre seulement (alpha), jamais la vidéo
        self.assertIn("fade=t=in:st=0.4:d=0.4:alpha=1", filt)
        self.assertNotIn("fade=t=in:st=0:", filt)
        self.assertIn("fade=t=out", filt)              # fin acceptée

    def test_titre_zone_sure(self):
        with tempfile.TemporaryDirectory() as td:
            box = M.make_title_png("Combat sur la plage",
                                   "ShadowX", Path(td) / "t.png")
        self.assertGreaterEqual(box["x"], M.SAFE_MARGIN)
        self.assertLessEqual(box["y"] + box["h"], M.H - M.SAFE_MARGIN)

    @unittest.skipUnless(all(c.is_file() for c in CLIPS),
                         "clips ShadowX absents")
    def test_montage_reel_qc_go_loudnorm(self):
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "montage.mp4"
            report = M.montage([str(c) for c in CLIPS], out,
                               title="Combat sur la plage",
                               target_s=9.0, feed=False)
            self.assertTrue(out.is_file())
            self.assertEqual(report["qc_logique_pro"]["verdict"], "GO",
                             report["qc_logique_pro"])
            self.assertAlmostEqual(report["loudness_lufs"], -14.0,
                                   delta=1.0)
            self.assertLessEqual(report["true_peak_dbtp"], -1.0)
            self.assertGreater(
                report["qc_frames"]["first_frame_brightness"], 40)
            self.assertEqual(report["probe"]["width"], 1280)
            self.assertFalse(report["published"])
            self.assertFalse(report["paid"])


if __name__ == "__main__":
    unittest.main()
