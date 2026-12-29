import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import shadowx_cache_recompose as r


class CacheOnly(unittest.TestCase):
    def test_go_only_no_quarantine(self):
        clips = r.go_clips()
        self.assertEqual(set(clips), {"action", "animation-ninja",
                                      "ninja", "sketch-darija", "sport",
                                      "sketch-famille-egyptienne",
                                      "sketch-qardouch-singe"})
        for p in clips.values():
            self.assertNotIn("quarantaine", str(p))

    def test_sketchs_use_cache_styles_only(self):
        clips = r.go_clips()
        for segments in r.SKETCHS.values():
            for style, *_ in segments:
                self.assertIn(style, clips)

    def test_subtitle_arabic_terms_permanent(self):
        # Correction Nabil 25 déc. 2026 : تكشيطة / المدمة en arabe,
        # jamais tkchab/lmdamma en sous-titre.
        for bad in ("Had tkchab zwin", "ma tnsaych lmdamma",
                    "ceinture mdamma"):
            with self.assertRaises(SystemExit):
                r.validate_captions([bad])
        self.assertTrue(r.validate_captions(
            ["هاد التكشيطة المغربية زوينة بزاف، ياك أ صاحبي؟",
             "غادي تجيك واعرة، غير ما تنسايش المدمة!"]))
        caps = [s[3] for segs in r.SKETCHS.values() for s in segs]
        self.assertTrue(r.validate_captions(caps))
        joined = " ".join(caps)
        self.assertIn("التكشيطة", joined)
        self.assertIn("المدمة", joined)

    def test_no_provider_in_module(self):
        src = (ROOT / "shadowx_cache_recompose.py").read_text()
        for banned in ("gemini-pro", "flow-veo", "requests.", "urllib"):
            self.assertNotIn(banned, src)


if __name__ == "__main__":
    unittest.main()


class QardouchSinge(unittest.TestCase):
    def test_qardouch_singe_pas_vendeur(self):
        import json
        reg = json.loads((ROOT / "data/characters.json").read_text(encoding="utf-8"))
        by = {p["id"]: p for p in reg["characters"]}
        self.assertEqual(by["kardouch"]["name"], "قردوش")
        self.assertIn("hoodie marron", by["kardouch"]["tenue"])
        self.assertEqual(by["kardouch-vendeur-jus"]["name"], "كاردوش بائع العصير")
        rapport = json.loads((ROOT / "exports/sketch-qardouch-singe/rapport.json").read_text(encoding="utf-8"))
        self.assertEqual(rapport["verdict_ingest"], "GO")
        self.assertFalse(rapport["published"])
        lines = [c["texte"] for c in rapport["sous_titres_arabes_exacts"]]
        self.assertTrue(any("قردوش" in l for l in lines))
        self.assertFalse(any("كاردوش" in l for l in lines))
