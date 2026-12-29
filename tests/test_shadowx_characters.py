import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import shadowx_characters as c
from shadowx_cache_recompose import SKETCHS, go_clips


class Characters(unittest.TestCase):
    def test_cast_go_distinct(self):
        data = c.registry(set(go_clips()))
        self.assertEqual(data["qc"]["verdict"], "GO")
        self.assertGreaterEqual(len(data["characters"]), 6)
        for p in data["characters"]:
            self.assertTrue(p["voice"].startswith("ar-MA-"))
            self.assertTrue(p["dialogue"])
            self.assertEqual(len(p["fingerprint"]), 16)

    def test_modify_voice_character_physique(self):
        base = c.BASE[0]
        v = c.variant(base, id="salma-sage", traits=["sage"],
                      voice_pitch_semitones=-3.0, voice_rate=0.9,
                      physique_hue_deg=30.0, physique_zoom=1.2)
        self.assertIn("Sber", v["dialogue"])
        self.assertGreater(c.distinctness(c.variant(base), v), 1.0)
        vf, af = c.ffmpeg_filters(v)
        self.assertIn("hue=h=30.0", vf)
        self.assertIn("asetrate", af)

    def test_bounds_block_deformation(self):
        with self.assertRaises(ValueError):
            c.variant(c.BASE[0], physique_zoom=1.6)
        with self.assertRaises(ValueError):
            c.variant(c.BASE[0], voice_pitch_semitones=9.0)

    def test_protected_and_quarantine_blocked(self):
        bad = {**c.BASE[0], "name": "Naruto"}
        self.assertEqual(c.qc_cast([bad])["verdict"], "NO-GO")
        absent = {**c.BASE[0], "cache_style": "style-absent"}
        qc = c.qc_cast([absent], set(go_clips()))
        self.assertEqual(qc["verdict"], "NO-GO")
        self.assertTrue(any(d["code"] == "character_cache_absent"
                            for d in qc["defects"]))

    def test_identical_variants_not_distinct(self):
        a = c.variant(c.BASE[0])
        b = c.variant(c.BASE[0], id="copie")
        self.assertEqual(c.qc_cast([a, b])["verdict"], "NO-GO")

    def test_no_caption_names_absent_character(self):
        # Défaut Hajja/couple : aucun sketch cache ne nomme Hajja/Yassine
        # tant que leur visage n'est pas GO dans le cache.
        for segments in SKETCHS.values():
            for *_x, caption in segments:
                self.assertNotIn("Hajja", caption)
                self.assertNotIn("Yassine", caption)


if __name__ == "__main__":
    unittest.main()
