import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import shadowx_voice as sv

WORDS = [
    {"text": "Générer", "start": 0.1, "end": 0.6},
    {"text": "une", "start": 0.6, "end": 0.85},
    {"text": "fois", "start": 0.85, "end": 1.3},
]


class TestVoice(unittest.TestCase):
    def test_voices_trilingues(self):
        self.assertEqual(set(sv.VOICES), {"fr", "ar", "en"})

    def test_srt_mot_a_mot(self):
        srt = sv.words_to_srt(WORDS)
        self.assertIn("00:00:00,100 --> 00:00:00,600", srt)
        self.assertEqual(srt.count("-->"), 3)

    def test_ass_mot_a_mot(self):
        ass = sv.words_to_ass(WORDS)
        self.assertEqual(ass.count("Dialogue:"), 3)
        self.assertIn("Noto Sans Arabic", ass)

    def test_stock_sans_cle_erreur_claire(self):
        with patch.dict(os.environ, {}, clear=True):
            with self.assertRaises(ValueError) as ctx:
                sv.search_stock("plage")
        self.assertIn("gratuite", str(ctx.exception))

    def test_langue_invalide(self):
        with self.assertRaises(ValueError):
            sv.synthesize("test", "de", "/tmp/x.mp3")


if __name__ == "__main__":
    unittest.main()
