#!/usr/bin/env python3
"""Tests shadowx_audio_pro : musique originale bouclable, SFX, rythme,
voix (texte/présélections/sous-titres), mix ducking + loudnorm mesurés."""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent.parent))
import shadowx_audio_pro as ap


class TestMusique(unittest.TestCase):
    def test_ambiances_bpm_90_105(self):
        # commerce 90-105 ; dessin animé + 20 styles (25 déc. 2026)
        # ont leurs tempos propres, déclarés et bornés.
        self.assertEqual(set(ap.AMBIANCES),
                         {"boutique-luxe", "cafe", "salon", "dessin-anime",
                          "clip-musical", "pub-produit", "histoire-courte",
                          "humour-manga", "tutoriel", "vlog",
                          "sketch-darija", "melodrame-3d", "action",
                          "horreur", "romance", "sport", "voyage",
                          "cuisine", "education", "news", "gaming",
                          "animaux", "motivation", "ninja",
                          "animation-ninja", "qardouch"})
        # Invariant anti-récurrence : chaque style a son ambiance.
        from shadowx_qc import STYLE_SPECS
        for sid, spec in STYLE_SPECS.items():
            self.assertIn(spec["music"], ap.AMBIANCES, sid)
        for name in ("boutique-luxe", "cafe", "salon"):
            self.assertTrue(90 <= ap.AMBIANCES[name]["bpm"] <= 105)
        for a in ap.AMBIANCES.values():
            self.assertTrue(60 <= a["bpm"] <= 155)

    def test_boucle_sans_clic_deterministe(self):
        for amb in ap.AMBIANCES:
            buf, meta = ap.render_music(amb, bars=4)
            buf2, _ = ap.render_music(amb, bars=4)
            self.assertTrue(np.array_equal(buf, buf2))          # déterministe
            self.assertLess(np.max(np.abs(buf[0] - buf[-1])), 0.02)  # couture
            self.assertLessEqual(np.max(np.abs(buf)), 0.73)     # pas de clip
            self.assertGreater(np.sqrt((buf ** 2).mean()), 0.05)  # pas muet
            self.assertTrue(meta["commercial"])

    def test_ambiance_inconnue(self):
        with self.assertRaises(ValueError):
            ap.render_music("techno")


class TestSfxRythme(unittest.TestCase):
    def test_sfx_synthetises(self):
        for name in ("whoosh", "pop", "chime", "sting", "tick", "sparkle"):
            y = ap.synth_sfx(name)
            self.assertGreater(np.max(np.abs(y)), 0.1, name)
            self.assertLessEqual(np.max(np.abs(y)), 0.81, name)

    def test_plan_sfx_hook_prix_fin(self):
        scenes = [{"start": 0, "role": "produit"}, {"start": 5, "role": "prix"},
                  {"start": 8, "role": "fin"}]
        ev = ap.plan_sfx(scenes, 12.0)
        self.assertEqual(ev[0]["t"], 0.0)                       # hook dès 0 s
        self.assertTrue(any(e["sfx"] == "pop" and abs(e["t"] - 5.05) < 1e-9
                            for e in ev))
        self.assertEqual(ev[-1]["role"], "fin")                 # sting final

    def test_snap_et_fit_bpm(self):
        snapped = ap.snap_cuts([1.22, 3.7], 98, subdiv=2)
        self.assertTrue(snapped[0]["on_beat"])
        fit = ap.fit_bpm([3.49, 6.31, 9.08, 11.85, 16.13, 19.13, 23.87])
        self.assertTrue(90 <= fit["bpm"] <= 105)
        self.assertLessEqual(fit["max_err_s"], 0.11)


class TestVoix(unittest.TestCase):
    def test_texte_et_presets(self):
        self.assertEqual(ap.prepare_voice_text("Sac — 349 DH, livraison 24 h"),
                         "Sac, 349 dirhams, livraison 24 heures.")
        for lang in ("fr", "ar", "en"):
            self.assertIn("hook", ap.EDGE_PRESETS[lang])

    def test_sous_titres_mot_a_mot_globaux(self):
        seg = [([{"text": "Bonjour", "start": 0.1, "end": 0.5}], 0.3),
               ([{"text": "merci", "start": 0.0, "end": 0.4}], 5.0)]
        srt, ass = ap.global_word_subtitles(seg)
        self.assertIn("00:00:00,400", srt)
        self.assertIn("merci", ass)


class TestMix(unittest.TestCase):
    def test_mix_ducking_loudnorm_silence(self):
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            # Fausse voix : salves 300 Hz façon parole (pas de TTS en test).
            t = np.arange(int(2.5 * ap.SR)) / ap.SR
            voice = 0.4 * np.sin(2 * np.pi * 300 * t) * (np.sin(2 * np.pi * 2 * t) > 0)
            vp = ap.write_wav(td / "voix.wav", np.column_stack([voice, voice]))
            scenes = [{"start": 0, "role": "produit"},
                      {"start": 3, "role": "prix"}, {"start": 5, "role": "fin"}]
            rep = ap.build_soundtrack([(vp, 0.3), (vp, 3.3)], scenes, 7.0,
                                      td / "mix.wav", "cafe")
            self.assertIn("sidechaincompress", rep["ducking"])
            self.assertAlmostEqual(rep["loudness"]["I"], -14, delta=1.0)
            self.assertLessEqual(rep["loudness"]["TP"], -1.3)
            self.assertLess(rep["max_silence_s"], 2.0)
            dur = float(subprocess.check_output(
                ["ffprobe", "-v", "error", "-show_entries", "format=duration",
                 "-of", "csv=p=0", str(td / "mix.wav")]))
            self.assertAlmostEqual(dur, 7.0, delta=0.05)


if __name__ == "__main__":
    unittest.main()
