#!/usr/bin/env python3
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import shadowx_claude_max as cm


class ClaudeMaxTests(unittest.TestCase):
    def test_audit_clean(self):
        a = cm.audit()
        self.assertEqual(a["compile_errors"], [])
        self.assertEqual(a["secret_pattern_hits"], 0)
        self.assertGreater(a["modules"], 50)
        self.assertFalse(a["paid"])

    def test_plan_routing_honest(self):
        p = cm.plan_video("combat plage", 30, vertical=True,
                          dialogue=["On y va !"])
        self.assertEqual(p["format"], "1080x1920 9:16")
        self.assertLessEqual(p["renewal_max_s"], 3)
        self.assertEqual(p["dialogue_exact"], ["On y va !"])
        labels = " ".join(r["label"] for r in p["routing"])
        self.assertIn("jamais vendu comme neuf", labels)
        self.assertIn("2D étiquetée", labels)

    def test_pixel_qc_real_video_and_black_rejected(self):
        src = ROOT / "exports/nouvelles-videos/combat-plage-humain-seed21.mp4"
        if not src.is_file():
            self.skipTest("vidéo preuve absente")
        qc = cm.pixel_qc(src)
        self.assertEqual((qc["width"], qc["height"]), (1280, 720))
        self.assertTrue(qc["frames"])
        self.assertGreater(max(qc["motion_between_frames"]), 0.8)
        with tempfile.TemporaryDirectory() as tmp:
            black = Path(tmp) / "black.mp4"
            subprocess.run(
                ["ffmpeg", "-y", "-f", "lavfi", "-i",
                 "color=black:s=320x240:d=2:r=24", "-f", "lavfi",
                 "-i", "sine=frequency=440:d=2", "-shortest",
                 "-c:v", "libx264", "-pix_fmt", "yuv420p",
                 "-c:a", "aac", str(black)],
                capture_output=True, check=True)
            bad = cm.pixel_qc(black)
            self.assertFalse(bad["ok"])
            self.assertIn("premiere_frame_noire_ou_fondu_ouverture",
                          bad["codes"])

    def test_verticalize_and_pack(self):
        src = ROOT / "exports/nouvelles-videos/combat-plage-humain-seed21.mp4"
        if not src.is_file():
            self.skipTest("vidéo preuve absente")
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "v.mp4"
            r = cm.verticalize(src, out)
            self.assertTrue(out.is_file())
            self.assertEqual((r["pixel_qc"]["width"],
                              r["pixel_qc"]["height"]), (1080, 1920))
            pack = cm.release_pack(Path(tmp))
            manifest = json.loads(
                Path(pack["manifest"]).read_text(encoding="utf-8"))
            paths = [f["path"] for f in manifest["files"]]
            # data/ exclu sauf les skills texte (liste blanche)
            self.assertFalse(any(
                p.startswith(("exports/", "jobs/", "inbox/"))
                or (p.startswith("data/")
                    and not p.startswith("data/agent-skills/"))
                for p in paths))
            for required in ("LICENSE", "requirements.txt", ".gitignore"):
                self.assertIn(required, paths)
            self.assertGreater(manifest["skills_included"], 0)
            self.assertFalse(manifest["published"])

    def test_auto_sweep_on_list_jobs(self):
        import shadowx_pipeline as pipe
        with tempfile.TemporaryDirectory() as tmp:
            store = Path(tmp) / "jobs.json"
            store.write_text(json.dumps({"jobs": {"j1": {
                "id": "j1", "status": "awaiting_generation",
                "created_at": "2026-01-01T00:00:00+00:00",
                "spec": {"x": 1}}}}), encoding="utf-8")
            out = pipe.list_jobs(store_path=store)
            self.assertEqual(out["jobs"][0]["status"],
                             "blocked_provider_unavailable")
            self.assertEqual(
                out["counts"]["blocked_provider_unavailable"], 1)


if __name__ == "__main__":
    unittest.main(verbosity=2)
