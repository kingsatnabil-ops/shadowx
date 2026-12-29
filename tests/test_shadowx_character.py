import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import shadowx_character as c


class CharacterModifiable(unittest.TestCase):
    def test_bounds_refuse_morphing(self):
        for bad in ({"pitch_semitones": 9}, {"hue_deg": 120},
                    {"silhouette": 1.5}, {"punch": 2.0},
                    {"caractere": "inconnu"}):
            with self.assertRaises(ValueError):
                c.validate(bad)

    def test_traits_lines_complete(self):
        for trait in c.TRAITS.values():
            self.assertEqual(len(trait["lines"]), 3)
            self.assertEqual(sorted(trait["order"]), [0, 1, 2])

    def test_base_characters_in_go_cache(self):
        clips = c.go_clips()
        for ch in c.BASE_CHARACTERS.values():
            self.assertIn(ch["style"], clips)

    def test_no_provider_in_module(self):
        src = (ROOT / "shadowx_character.py").read_text()
        for banned in ("urllib", "requests.", "gemini.google.com"):
            self.assertNotIn(banned, src)


if __name__ == "__main__":
    unittest.main()
