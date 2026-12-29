#!/usr/bin/env python3
"""Tests reproduction qualité Gemini réaliste (25 déc. 2026)."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from shadowx_gemini_realism import (REALISM_CLAUSES, cache_key,
                                    compile_prompt, ingest, lookup,
                                    qc_prompt, stats)

SPEC = {"style": "action",
        "subject": "original masked adult hero",
        "outfit": "black tactical outfit",
        "opponent": "adult rival in dark street clothes",
        "environment": "wet neon alley at night, light rain"}
PROOF_OK = {"human_photoreal": True, "frames_checked": True,
            "face_checked": True, "hands_checked": True,
            "static_tail_excluded": True,
            "burned_text_handled": True, "native_fps": True,
            "face_morph_defects": 0, "hand_defects": 0,
            "extra_limb_defects": 0, "face_closeup_static_s": 0.5}


def make_clip(path, dur=3):
    subprocess.run(
        ["ffmpeg", "-y", "-v", "error",
         "-f", "lavfi", "-i",
         f"testsrc2=size=1280x720:rate=24:duration={dur}",
         "-f", "lavfi", "-i",
         f"sine=frequency=220:duration={dur}",
         "-af", "volume=0.2", "-c:v", "libx264", "-pix_fmt",
         "yuv420p", "-c:a", "aac", "-ar", "48000", "-shortest",
         str(path)], check=True)


class TestGeminiRealism(unittest.TestCase):
    def test_prompt_go_toutes_clauses(self):
        r = qc_prompt(SPEC)
        self.assertEqual(r["verdict"], "GO", r["defects"])
        p = r["compiled"]["prompt"]
        for clause in REALISM_CLAUSES:
            self.assertIn(clause.replace("_", " "), p.lower())
        self.assertIn("16:9", p)
        self.assertIn("0-2s", p)
        self.assertIn("8-10s", p)
        self.assertIn("weight transfer", p)
        self.assertIn("lateral tracking", p)

    def test_prompt_vague_bloque(self):
        r = qc_prompt({"style": "action"})
        self.assertEqual(r["verdict"], "NO-GO")
        self.assertGreaterEqual(r["counts"]["critical"], 2)
        with self.assertRaises(ValueError):
            compile_prompt({"style": "action", "subject": "héros"})

    def test_styles_beats(self):
        for style in ("ninja", "sport", "romance", "cuisine",
                      "vlog", "horreur", "motivation", "animaux"):
            spec = {**SPEC, "style": style}
            self.assertEqual(qc_prompt(spec)["verdict"], "GO", style)

    def test_cache_key_stable_et_sensible(self):
        k1, _ = cache_key(SPEC)
        k2, _ = cache_key({**SPEC, "subject":
                           "  Original   Masked Adult Hero "})
        k3, _ = cache_key({**SPEC, "environment": "sunny beach"})
        self.assertEqual(k1, k2)
        self.assertNotEqual(k1, k3)

    def test_miss_puis_hit_apres_ingest_go(self):
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            idx = td / "index.json"
            self.assertFalse(lookup(SPEC, index_path=idx)["hit"])
            clip = td / "master.mp4"
            make_clip(clip)
            # Loudness sine/volume : on ne force pas le GO fichier,
            # on vérifie la mécanique selon le verdict réel.
            entry = ingest(clip, SPEC, PROOF_OK, index_path=idx,
                           cache_dir=td / "cache",
                           quarantine_dir=td / "quar")
            found = lookup(SPEC, index_path=idx)
            if entry["verdict"] == "GO":
                self.assertTrue(found["hit"])
                self.assertEqual(found["cost_generation"], 0)
            else:
                self.assertFalse(found["hit"],
                                 "NO-GO jamais servi du cache")
                self.assertTrue((td / "quar").exists())
            st = stats(index_path=idx)
            self.assertEqual(st["entries"], 1)

    def test_no_go_necrase_pas_go(self):
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            idx = td / "index.json"
            key, _ = cache_key(SPEC)
            clip = td / "c.mp4"
            make_clip(clip)
            # GO synthétique consigné, puis ingest sans preuve.
            import hashlib
            dest = td / "cache" / f"{key}.mp4"
            dest.parent.mkdir(parents=True)
            dest.write_bytes(clip.read_bytes())
            idx.write_text(json.dumps({"recipe": "x", "entries": {
                key: {"verdict": "GO", "clip": str(dest),
                      "clip_sha256": hashlib.sha256(
                          dest.read_bytes()).hexdigest(),
                      "canonical": {"style": "action"}}}}))
            entry = ingest(clip, SPEC, {}, index_path=idx,
                           cache_dir=td / "cache",
                           quarantine_dir=td / "quar")
            self.assertEqual(entry["verdict"], "NO-GO")
            self.assertTrue(lookup(SPEC, index_path=idx)["hit"],
                            "le GO existant survit au NO-GO")

    def test_learned_rule(self):
        from shadowx_learn import CHECKS, DEFECT_RULES
        self.assertIn("gemini_realism_pipeline", CHECKS)
        self.assertEqual(
            DEFECT_RULES["gemini_realism_missing"]({})["check"],
            "gemini_realism_pipeline")

    def test_animation_ninja_anime_pas_photoreal(self):
        from shadowx_gemini_realism import qc_animation_block
        spec = {"style": "animation-ninja",
                "subject": "original anime ninja hero, purple scarf",
                "environment": "bamboo forest at dusk",
                "opponent": "original rival in green armor"}
        out = qc_prompt(spec)
        self.assertEqual(out["verdict"], "GO", out["defects"])
        prompt = out["compiled"]["prompt"]
        self.assertIn("cel-shaded anime", prompt)
        self.assertIn("sakuga", prompt.lower())
        self.assertNotIn("Photorealistic", prompt)
        self.assertTrue(qc_animation_block({}))
        proof = {"anime_2d_cel": True, "frames_checked": True,
                 "face_checked": True, "hands_checked": True,
                 "identity_lock_checked": True,
                 "burned_text_absent": True, "native_fps": True,
                 "original_characters": True,
                 "face_morph_defects": 0, "hand_defects": 0,
                 "extra_limb_defects": 0,
                 "face_closeup_static_s": 0.6}
        self.assertEqual(qc_animation_block(proof), [])

    def test_agent_tool(self):
        from shadowx_agent import call_tool
        out = call_tool("shadowx_gemini_realism", {"spec": SPEC})
        self.assertTrue(out["ok"], out)
        self.assertEqual(out["verdict"], "GO")
        bad = call_tool("shadowx_gemini_realism",
                        {"spec": {"style": "action"}})
        self.assertFalse(bad["ok"])


if __name__ == "__main__":
    unittest.main()
