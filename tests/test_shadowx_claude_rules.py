#!/usr/bin/env python3
"""Règles Claude 27 déc. 2026 : résidus brief + variant/seed/nonce."""
import json, sys, tempfile, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from shadowx_gemini_realism import cache_key, compile_prompt
from shadowx_pipeline import request_pipeline, resolve_style

CUSTOM = ("قردوش شرا مظلة جديدة وكيسدها وسط الشتا باش ما تخسرش، "
          "وكيتبلل هو. Sous-titres arabes exacts.")
SPEC = {"style": "qardouch", "subject": "قردوش",
        "environment": "ruelle marocaine sous la pluie",
        "custom_prompt": CUSTOM}

class TestClaudeRules(unittest.TestCase):
    def test_brief_sans_residus(self):
        p = compile_prompt(SPEC)["prompt"]
        for bad in ("keeps both subjects", "stable lateral tracking",
                    "hips rotate before strikes", "blocks make real",
                    "exact same original adult hero",
                    "correct human anatomy",
                    "no subtitles burned", "هو.."):
            self.assertNotIn(bad, p, bad)
        self.assertIn(CUSTOM, p)
        self.assertIn("subtitles explicitly requested", p)

    def test_style_qardouch_pas_sketch(self):
        r = resolve_style("sketch familial marocain مغربي قردوشة وقردوش")
        self.assertEqual(r["style"], "qardouch", r)

    def test_variant_seed_nonce_cache_et_job(self):
        k1, c1 = cache_key({**SPEC, "variant": "v1", "seed": 101,
                            "nonce": "n1"})
        k2, _ = cache_key({**SPEC, "variant": "v2", "seed": 202,
                           "nonce": "n2"})
        self.assertNotEqual(k1, k2)
        self.assertEqual((c1["variant"], c1["seed"], c1["nonce"]),
                         ("v1", 101, "n1"))
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            kw = dict(store_path=td/"j.json", events_path=td/"e.jsonl",
                      cache_index_path=td/"c.json")
            a = request_pipeline(style="qardouch", custom_prompt=CUSTOM,
                                 force_new=True, variant="v1", seed=101,
                                 nonce="n1", **kw)
            b = request_pipeline(style="qardouch", custom_prompt=CUSTOM,
                                 force_new=True, variant="v2", seed=202,
                                 nonce="n2", **kw)
            a2 = request_pipeline(style="qardouch", custom_prompt=CUSTOM,
                                  force_new=True, variant="v1", seed=101,
                                  nonce="n1", **kw)
            self.assertTrue(a["ok"] and b["ok"], (a, b))
            self.assertNotEqual(a["job"]["id"], b["job"]["id"])
            self.assertEqual(a["job"]["id"], a2["job"]["id"])
            self.assertEqual((a["variant"], a["seed"], a["nonce"]),
                             ("v1", 101, "n1"))
            self.assertIn("variant v1", a["job"]["brief"]["prompt"])
            self.assertIn("seed 101", a["job"]["brief"]["prompt"])

    def test_seed_invalide_refuse(self):
        r = request_pipeline(style="qardouch", custom_prompt=CUSTOM,
                             seed="abc")
        self.assertFalse(r["ok"]); self.assertEqual(r["error"], "seed_invalide")

    def test_schemas_mcp_variant_seed_nonce(self):
        from shadowx_mcp import SCHEMAS
        for tool in ("shadowx_pipeline", "shadowx_generate"):
            props = SCHEMAS[tool]["properties"]
            for f in ("variant", "seed", "nonce"):
                self.assertIn(f, props, (tool, f))

if __name__ == "__main__":
    unittest.main()
