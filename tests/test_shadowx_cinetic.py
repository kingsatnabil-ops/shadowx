"""Cinetic evaluation: clean-room motion-ad template, licence guards."""
import copy
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import shadowx_cinetic as C  # noqa: E402


class TestCineticTemplate(unittest.TestCase):
    def test_default_spec_go_and_limits_explicit(self):
        spec = copy.deepcopy(C.DEFAULT_SPEC)
        self.assertEqual(C.validate_spec(spec), [])
        self.assertFalse(spec["photorealistic_characters"])
        self.assertFalse(spec["agent_tokens_included"])
        self.assertEqual(spec["music"]["source"], "original_synth")

    def test_external_music_without_licence_blocked(self):
        spec = copy.deepcopy(C.DEFAULT_SPEC)
        spec["music"] = {"source": "catalog_link", "licence": ""}
        self.assertIn("external_music_without_recorded_licence_blocked",
                      C.validate_spec(spec))

    def test_off_beat_caption_blocked(self):
        spec = copy.deepcopy(C.DEFAULT_SPEC)
        spec["lines"][1]["at_s"] = 2.23
        self.assertTrue(any(e.startswith("line_off_beat_grid")
                            for e in C.validate_spec(spec)))

    def test_photorealistic_claim_blocked(self):
        spec = copy.deepcopy(C.DEFAULT_SPEC)
        spec["photorealistic_characters"] = True
        self.assertIn(
            "motion_template_cannot_claim_photorealistic_characters",
            C.validate_spec(spec))

    def test_frame_renders_editable_spec(self):
        spec = copy.deepcopy(C.DEFAULT_SPEC)
        spec["product"] = "ProduitTest"
        spec["lines"][0]["text"] = "ProduitTest"
        bg = C._background(spec)
        frame = C.render_frame(spec, bg, 0.5)
        self.assertEqual(frame.size, (1080, 1920))


if __name__ == "__main__":
    unittest.main()


class TestCineticExtractionQC(unittest.TestCase):
    """Extraction MIT approuvée + wrapper confiné (aucun tiers exécuté ici)."""

    def test_extraction_present_12_scripts_license(self):
        import shadowx_cinetic_qc as Q
        st = Q.extraction_status()
        self.assertTrue(st["extracted"])
        self.assertEqual(st["script_count"], 12)
        self.assertTrue(st["license_mit"])
        self.assertFalse(st["agent_tokens_included"])
        self.assertIn("tempo.py", st["scripts"])
        self.assertIn("review.py", st["scripts"])

    def test_url_input_refused(self):
        import shadowx_cinetic_qc as Q
        with self.assertRaises(ValueError):
            Q._local_file("https://example.com/video.mp4")

    def test_existing_out_dir_refused(self):
        import tempfile
        import shadowx_cinetic_qc as Q
        with tempfile.TemporaryDirectory() as td:
            old = Q.OUT_BASE
            try:
                Q.OUT_BASE = Path(td)
                (Path(td) / "deja").mkdir()
                with self.assertRaises(ValueError):
                    Q._fresh_out_dir("deja")
                with self.assertRaises(ValueError):
                    Q._fresh_out_dir("../dehors")
            finally:
                Q.OUT_BASE = old
