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
        self.assertEqual(set(sv.VOICES), {"fr", "ar", "ar-ma", "en"})
        self.assertEqual(sv.VOICES["ar-ma"], "ar-MA-JamalNeural")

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


class TestPitchFallback(unittest.TestCase):
    def test_pitch_et_repli_legacy(self):
        import asyncio
        calls = []

        async def fake(text, voice, out, rate="+0%", pitch="+0Hz"):
            calls.append((voice, rate, pitch))
            if voice == "fr-FR-DeniseNeural":
                raise RuntimeError("legacy retirée")
            Path(out).write_bytes(b"x" * 2000)
            return [{"text": "test", "start": 0.0, "end": 1.0}]

        with patch.object(sv, "_synthesize_async", fake):
            info = sv.synthesize("test", "fr", "/tmp/sx-voice-test.mp3",
                                 rate="+16%", pitch="+10Hz")
        self.assertEqual(info["voice"], "fr-FR-YvetteNeural")
        self.assertIn("Denise", info["voice_fallback"])
        self.assertEqual(calls[-1], ("fr-FR-YvetteNeural", "+16%", "+10Hz"))
