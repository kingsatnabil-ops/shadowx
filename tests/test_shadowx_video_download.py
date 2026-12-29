#!/usr/bin/env python3
"""Lien signé de téléchargement du MP4 shadowx_new_video (web/MCP)."""
import os, sys, unittest
from pathlib import Path
from urllib.parse import parse_qs, urlparse

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ.setdefault("SHADOWX_AGENT_TOKEN", "test-token-local")
import shadowx_web as W  # noqa: E402


class TestDownload(unittest.TestCase):
    def test_signed_url_valid_then_expired(self):
        url = W.download_url("https://x.example/shadowx",
                             "new-combat-plage-seed1-abcd1234.mp4",
                             now=1000)
        q = parse_qs(urlparse(url).query)
        name = "new-combat-plage-seed1-abcd1234.mp4"
        self.assertTrue(W.valid_download(
            name, q["exp"][0], q["sig"][0], now=2000))
        self.assertFalse(W.valid_download(
            name, q["exp"][0], q["sig"][0],
            now=1000 + W.DOWNLOAD_TTL + 1))
        self.assertFalse(W.valid_download(
            name, q["exp"][0], "0" * 64, now=2000))
        self.assertFalse(W.valid_download(
            "../secret.mp4", q["exp"][0], q["sig"][0], now=2000))

    def test_enrich_only_new_video_ok(self):
        out = {"ok": True, "tool": "shadowx_new_video",
               "path": "exports/agent/new-a-b-seed1-12345678.mp4"}
        enriched = W.enrich_video_result("https://x.example/shadowx",
                                         out)
        self.assertIn("/v1/download/new-a-b-seed1-12345678.mp4?",
                      enriched["download_url"])
        other = {"ok": True, "tool": "shadowx_stats"}
        self.assertIs(W.enrich_video_result("https://x", other), other)


if __name__ == "__main__":
    unittest.main()
