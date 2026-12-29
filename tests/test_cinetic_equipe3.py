"""Tests équipe 3 Cinetic : pub produit paramétrable, musique originale
seulement, rendu déterministe, QC tempo/review. Local, 0 €, rien publié.

Lancer : python3 -m unittest test_cinetic_equipe3 -v
(le rendu complet + QC prennent ~1-2 min ; les tests unitaires seuls :
 python3 -m unittest test_cinetic_equipe3.TestSpec -v)
"""
import copy
import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
import shadowx_cinetic_equipe3 as E3  # noqa: E402


def preview_spec(**overrides):
    base = {"format": "9x16-preview", "duration_s": 8.0, "fps": 24}
    base.update(overrides)
    return E3.build_spec("hivernia", **base)


class TestSpec(unittest.TestCase):
    def test_presets_valid_limits_explicit(self):
        for preset in ("hivernia", "shadowx"):
            spec = E3.build_spec(preset)
            self.assertEqual(E3.validate_spec(spec), [], preset)
            self.assertFalse(spec["photorealistic_characters"])
            self.assertFalse(spec["product_photo"])
            self.assertFalse(spec["agent_tokens_included"])
            self.assertFalse(spec["published"])
            self.assertEqual(spec["cost_eur"], 0)
            self.assertEqual(spec["music"]["source"], "original_synth")

    def test_parametrable_text_price_color(self):
        spec = E3.build_spec(
            "hivernia", product="Kigurumi Pingouin", hook="Il fait froid ?",
            price=32.99, compare_at_price=49.99, currency="EUR",
            cta="Voir sur hivernia.com",
            colors={"accent": "#00c2a8", "bg_top": "#0b1e3a"})
        self.assertEqual(E3.validate_spec(spec), [])
        self.assertEqual(E3.format_price(spec), "32,99 €")
        self.assertEqual(E3.discount_pct(spec), 34)
        kinds = [s["kind"] for s in spec["scenes"]]
        self.assertEqual(kinds, ["hook", "product", "benefit", "benefit",
                                 "price", "cta"])
        price_scene = [s for s in spec["scenes"] if s["kind"] == "price"][0]
        self.assertEqual(price_scene["text"], "32,99 €")

    def test_price_guards(self):
        for overrides, code in (
                ({"price": 0}, "price_invalid"),
                ({"price": -5}, "price_invalid"),
                ({"price": 30, "compare_at_price": 30},
                 "compare_at_price_must_exceed_price"),
                ({"price": 30, "compare_at_price": 20},
                 "compare_at_price_must_exceed_price"),
                ({"currency": "BTC"}, "currency_not_supported:BTC")):
            spec = E3.build_spec("hivernia", **overrides)
            self.assertIn(code, E3.validate_spec(spec), overrides)

    def test_external_music_blocked_with_or_without_licence(self):
        for music in (
                {"source": "catalog_link", "licence": ""},
                {"source": "catalog_link",
                 "licence": "licence déclarée, non vérifiée"},
                {"source": "third_party", "licence": "CC-BY"},
                {"source": "original_synth", "path": "/tmp/morceau.mp3"},
                {"source": "original_synth",
                 "url": "https://example.invalid/track.mp3"}):
            spec = E3.build_spec("hivernia")
            spec["music"] = music
            errors = E3.validate_spec(spec)
            self.assertTrue(
                any("music" in e and "blocked" in e for e in errors),
                (music, errors))

    def test_color_and_contrast_guards(self):
        spec = E3.build_spec("hivernia", colors={"accent": "orange"})
        self.assertIn("color_invalid:accent", E3.validate_spec(spec))
        # Texte blanc sur fond quasi blanc : contraste < 4,5 bloqué.
        spec = E3.build_spec("hivernia", colors={
            "bg_top": "#f5f5f5", "bg_bottom": "#eeeeee",
            "text": "#ffffff"})
        errors = E3.validate_spec(spec)
        self.assertTrue(any(e.startswith("text_contrast_below_4_5")
                            for e in errors), errors)
        self.assertGreaterEqual(
            E3.contrast_ratio("#ffffff", "#1b1035"), 4.5)

    def test_scenes_on_beat_grid_various_bpm(self):
        for bpm in (90, 100, 120, 128, 140):
            spec = E3.build_spec("hivernia", bpm=bpm, duration_s=15.0)
            self.assertEqual(E3.validate_spec(spec), [], bpm)
            beat = 60.0 / bpm
            for scene in spec["scenes"]:
                offset = abs(scene["at_s"] / beat
                             - round(scene["at_s"] / beat)) * beat
                self.assertLessEqual(offset, 0.04, (bpm, scene))

    def test_text_limits_and_claims_blocked(self):
        spec = E3.build_spec("hivernia", product="x" * 43)
        self.assertIn("product_invalid", E3.validate_spec(spec))
        spec = E3.build_spec("hivernia")
        spec["photorealistic_characters"] = True
        self.assertIn(
            "motion_template_cannot_claim_photorealistic_characters",
            E3.validate_spec(spec))
        spec = E3.build_spec("hivernia")
        spec["product_photo"] = True
        self.assertIn("abstract_card_cannot_claim_product_photo",
                      E3.validate_spec(spec))

    def test_spec_hash_stable_and_sensitive(self):
        a = E3.build_spec("hivernia")
        b = E3.build_spec("hivernia")
        self.assertEqual(E3.spec_hash(a), E3.spec_hash(b))
        c = E3.build_spec("hivernia", price=19.99)
        self.assertNotEqual(E3.spec_hash(a), E3.spec_hash(c))


class TestFrames(unittest.TestCase):
    def test_frame_deterministic_and_param_sensitive(self):
        spec = preview_spec()
        self.assertEqual(E3.frame_hash(spec, 1.0), E3.frame_hash(spec, 1.0))
        other_price = preview_spec(price=19.99)
        price_at = [s["at_s"] for s in spec["scenes"]
                    if s["kind"] == "price"][0] + 0.5
        self.assertNotEqual(E3.frame_hash(spec, price_at),
                            E3.frame_hash(other_price, price_at))
        other_color = preview_spec(colors={"accent": "#00c2a8"})
        self.assertNotEqual(E3.frame_hash(spec, 1.0),
                            E3.frame_hash(other_color, 1.0))

    def test_first_frame_bright_no_black_fade(self):
        import numpy as np
        spec = preview_spec()
        frame = E3.render_frame(spec, E3._background(spec), 0.0)
        self.assertEqual(frame.size, (540, 960))
        mean_lum = float(np.asarray(frame, dtype=float).mean())
        self.assertGreater(mean_lum, 40.0)  # pleine, pas une vignette noire

    def test_long_text_wraps_within_frame(self):
        spec = preview_spec(
            product="Ensemble pyjama polaire très doux hiver",
            benefits=["Matière douce qui tient chaud toute la nuit"])
        self.assertEqual(E3.validate_spec(spec), [])
        frame = E3.render_frame(spec, E3._background(spec), 3.0)
        self.assertEqual(frame.size, (540, 960))


class TestRenderAndQC(unittest.TestCase):
    """Preuve bout en bout : rendu aperçu + QC ShadowX + tempo/review."""

    def test_render_deterministic_bytes_and_qc_go(self):
        spec = preview_spec()
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            out1, out2 = td / "pub1.mp4", td / "pub2.mp4"
            E3.render(spec, out1)
            E3.render(copy.deepcopy(spec), out2)
            sha1 = hashlib.sha256(out1.read_bytes()).hexdigest()
            sha2 = hashlib.sha256(out2.read_bytes()).hexdigest()
            self.assertEqual(sha1, sha2)  # même spec -> même MP4

            probe = subprocess.run(
                ["ffprobe", "-v", "error", "-show_entries",
                 "stream=codec_type,width,height,r_frame_rate,sample_rate",
                 "-show_entries", "format=duration", "-of", "json",
                 str(out1)], capture_output=True, text=True, check=True)
            info = json.loads(probe.stdout)
            video = [s for s in info["streams"]
                     if s["codec_type"] == "video"][0]
            audio = [s for s in info["streams"]
                     if s["codec_type"] == "audio"][0]
            self.assertEqual((video["width"], video["height"]), (540, 960))
            self.assertEqual(audio["sample_rate"], "48000")
            self.assertAlmostEqual(float(info["format"]["duration"]), 8.0,
                                   delta=0.2)

            # L'aperçu 540x960 est NO-GO résolution au QC ShadowX
            # (mesuré : 2 majeurs) : le GO s'exige au format production.
            full_spec = E3.build_spec("hivernia", duration_s=8.0, fps=24)
            full_out = td / "pub-plein-format.mp4"
            E3.render(full_spec, full_out)
            # QC complet, sortie Cinetic confinée au dossier temporaire
            # du test (aucun dossier partagé touché).
            import shadowx_cinetic_qc as Q
            old_base = Q.OUT_BASE
            try:
                Q.OUT_BASE = td / "cinetic-qc"
                qc = E3.run_qc(full_spec, full_out,
                               cinetic_out_name="pub-equipe3")
            finally:
                Q.OUT_BASE = old_base
            self.assertEqual(qc["shadowx_qc"]["verdict"], "GO",
                             qc["shadowx_qc"])
            self.assertEqual(qc["cinetic_qc"]["verdict"], "GO",
                             qc["cinetic_qc"]["defects"])
            self.assertEqual(qc["verdict"], "GO")
            lufs = qc["cinetic_qc"]["review"]["integrated_lufs"]
            self.assertAlmostEqual(lufs, -14.0, delta=0.6)
            self.assertLessEqual(
                qc["cinetic_qc"]["review"]["true_peak_dbtp"], -1.5)
            self.assertEqual(qc["cinetic_qc"]["tempo"]["quiet_runs"], [])
            rapport = json.loads(
                Path(qc["rapport"]).read_text(encoding="utf-8"))
            self.assertFalse(rapport["published"])
            self.assertEqual(rapport["music"]["source"], "original_synth")


if __name__ == "__main__":
    unittest.main()
