#!/usr/bin/env python3
"""Tests génération qualité tout automatique ShadowX (25 déc. 2026)."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


class TestGenerate(unittest.TestCase):
    def test_providers_gemini_first_no_secret(self):
        from shadowx_generate import providers
        prov = providers()
        self.assertEqual(prov[0]["id"], "gemini-pro")
        self.assertTrue(prov[0]["available"])
        for p in prov:  # jamais de valeur de secret, présence seulement
            self.assertIn("api_key_env_present", p)
            self.assertIsInstance(p["api_key_env_present"], bool)

    def test_correct_prompt_from_failures(self):
        from shadowx_generate import correct_prompt
        out = correct_prompt("base prompt", ["static_tail", "hands"])
        self.assertIn("frozen", out)
        self.assertIn("five fingers", out)
        self.assertTrue(out.startswith("base prompt"))

    def test_correct_prompt_default_realism(self):
        from shadowx_generate import correct_prompt
        out = correct_prompt("base", [])
        self.assertIn("photorealistic", out)

    def test_generate_tkchab_awaiting_or_go(self):
        from shadowx_generate import generate
        out = generate(text="tkchab merghibi")
        self.assertTrue(out["ok"])
        self.assertIn(out["state"], ("awaiting_generation",
                                     "go_cache_hit"))
        if out["state"] == "awaiting_generation":
            self.assertEqual(out["provider"], "gemini-pro")
            self.assertIn("aucun achat", out["generation_cost"])

    def test_generate_unknown_refused_no_fake_go(self):
        from shadowx_generate import generate
        out = generate(text="zzzqqq xxxx")
        self.assertFalse(out["ok"])
        self.assertEqual(out["state"], "refused")

    def test_auto_cycle(self):
        from shadowx_generate import auto
        out = auto()
        self.assertTrue(out["ok"])
        self.assertIn("stats", out)
        self.assertIn("retries", out)

    def test_agent_tool_exposed(self):
        from shadowx_agent import call_tool
        out = call_tool("shadowx_generate", {"text": "combat épique"})
        self.assertTrue(out.get("ok"), out)

    def test_learn_rule_seeded(self):
        from shadowx_learn import CHECKS, DEFECT_RULES
        self.assertIn("generation_quality_loop", CHECKS)
        self.assertIn("generation_not_automatic", DEFECT_RULES)


if __name__ == "__main__":
    unittest.main()
