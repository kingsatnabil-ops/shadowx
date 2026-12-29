"""Scène = code éditable versionné, rendu déterministe local."""
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import shadowx_scenario as S  # noqa: E402
import shadowx_scene_code as SC  # noqa: E402


class TestSceneCode(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.scenario = S.generate_scenarios(1)[0]
        cls.spec = SC.scene_from_scenario(cls.scenario)

    def test_spec_versionnee(self):
        self.assertEqual(self.spec["schema"], SC.SCHEMA)
        self.assertEqual(self.spec["version"], 1)
        self.assertTrue(self.spec["hash"])
        self.assertEqual(len(self.spec["dialogue"]), 5)

    def test_rendu_deterministe(self):
        self.assertEqual(SC.render_svg(self.spec),
                         SC.render_svg(self.spec))
        self.assertEqual(SC.validate_svg(
            SC.render_svg(self.spec))["verdict"], "GO")

    def test_edition_chainee_sans_ecrasement(self):
        edited = SC.edit_scene(self.spec, {
            "camera": {"zoom_end": 1.12},
            "decor": {"objet": "القهوة"}})
        self.assertEqual(edited["version"], 2)
        self.assertEqual(edited["parent_hash"], self.spec["hash"])
        self.assertNotEqual(edited["hash"], self.spec["hash"])
        self.assertEqual(self.spec["camera"]["zoom_end"], 1.05)

    def test_champ_protege_refuse(self):
        with self.assertRaises(ValueError):
            SC.edit_scene(self.spec, {"hash": "x"})

    def test_svg_malveillant_bloque(self):
        for bad in ('<svg><script>alert(1)</script></svg>',
                    '<svg><image href="https://example.com/x.png"/>'
                    '</svg>',
                    '<svg onload="alert(1)"></svg>'):
            self.assertEqual(SC.validate_svg(bad)["verdict"], "NO-GO")

    def test_prompt_qwen_local(self):
        prompt = SC.qwen_svg_prompt(self.spec)
        self.assertIn("no script", prompt)
        self.assertIn("Deterministic", prompt)

    def test_render_png_deterministe(self):
        with tempfile.TemporaryDirectory() as tmp:
            a = SC.render_png(self.spec, Path(tmp) / "a.png")
            b = SC.render_png(self.spec, Path(tmp) / "b.png")
            self.assertEqual(a["sha256"], b["sha256"])

    def test_status(self):
        self.assertTrue(SC.status()["ok"])


if __name__ == "__main__":
    unittest.main()
