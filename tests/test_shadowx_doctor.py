"""Doctor Antigravity v2 : santé locale, verdict, branchement agent/MCP."""
import json, subprocess, sys, tempfile, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import shadowx_agent as A  # noqa: E402
import shadowx_doctor as D  # noqa: E402
import shadowx_mcp as M  # noqa: E402


class TestDoctor(unittest.TestCase):
    def test_rapport_complet_local_sans_reseau(self):
        rep = D.run_doctor()
        names = {c["name"] for c in rep["checks"]}
        self.assertTrue({"python", "ffmpeg", "ffprobe", "pillow",
                         "index_cache", "styles", "auto_learn",
                         "permissions_agent", "espace_disque",
                         "exports_inscriptibles"} <= names)
        self.assertFalse(rep["network"]); self.assertEqual(rep["cost_eur"], 0)
        json.dumps(rep)  # sérialisable agents/CI

    def test_verdict_coherent_avec_critiques(self):
        rep = D.run_doctor()
        crit = [c for c in rep["checks"] if c["critical"] and not c["ok"]]
        self.assertEqual(rep["ok"], not crit)
        self.assertEqual(rep["verdict"], "GO" if not crit else "NO-GO")
        self.assertEqual(rep["critical_failures"],
                         [c["name"] for c in crit])

    def test_nouvelle_installation_cache_vide_pas_critique(self):
        with tempfile.TemporaryDirectory() as d:
            rep = D.run_doctor(root=d)
            idx = next(c for c in rep["checks"]
                       if c["name"] == "index_cache")
            self.assertTrue(idx["ok"]); self.assertFalse(idx["critical"])

    def test_cli_json_exit_coherent(self):
        p = subprocess.run([sys.executable, str(ROOT / "shadowx_doctor.py"),
                            "--json"], capture_output=True, text=True,
                           timeout=60)
        rep = json.loads(p.stdout)
        self.assertEqual(p.returncode, 0 if rep["ok"] else 1)

    def test_outil_agent_et_mcp(self):
        out = A.call_tool("shadowx_doctor", {}, dict(A.DEFAULT_PERMS))
        self.assertTrue(out["ok"]); self.assertIn(out["verdict"],
                                                  ("GO", "NO-GO"))
        tools = M.handle({"jsonrpc": "2.0", "id": 1,
                          "method": "tools/list"})["result"]["tools"]
        self.assertIn("shadowx_doctor", {t["name"] for t in tools})

    def test_doctor_refuse_sans_allow_read(self):
        perms = dict(A.DEFAULT_PERMS, allow_read=False)
        out = A.call_tool("shadowx_doctor", {}, perms)
        self.assertFalse(out["ok"])
        self.assertEqual(out["error"]["code"], "permission_denied")


class TestCacheCounts(unittest.TestCase):
    """Régression 28 déc. 2026 : doctor comptait les `preview` des
    templates comme clips (140), shadowx_stats cherchait un champ
    `clip` inexistant sur les templates (clips:0), la vérité est la
    liste index.clips (123). Une seule source : cache_counts."""

    SYNTH = {"templates_count": 999, "clips_count": 999,  # périmés
             "templates": [{"id": "a", "preview": "clips/a.mp4"},
                           {"id": "b", "preview": "clips/b.mp4"},
                           {"id": "c"}],
             "clips": [{"file": "clips/a.mp4"}]}

    def test_preview_nest_pas_un_clip_et_counts_stockes_ignores(self):
        c = D.cache_counts(self.SYNTH)
        self.assertEqual(c["templates"], 3)
        self.assertEqual(c["clips"], 1)
        self.assertEqual(c["templates_with_preview"], 2)

    def test_doctor_sur_index_synthetique(self):
        with tempfile.TemporaryDirectory() as d:
            data = Path(d) / "data"; data.mkdir()
            (data / "index.json").write_text(
                json.dumps(self.SYNTH), encoding="utf-8")
            rep = D.run_doctor(root=d)
            self.assertEqual(rep["cache_counts"]["templates"], 3)
            self.assertEqual(rep["cache_counts"]["clips"], 1)
            detail = next(c["detail"] for c in rep["checks"]
                          if c["name"] == "index_cache")
            self.assertIn("3 templates, 1 clips", detail)
            self.assertIn("preview != clip", detail)

    def test_stats_doctor_status_meme_verite_sur_index_reel(self):
        idx = json.loads((ROOT / "data" / "index.json")
                         .read_text(encoding="utf-8"))
        truth = D.cache_counts(idx)
        self.assertEqual(truth["templates"], len(idx["templates"]))
        self.assertEqual(truth["clips"], len(idx["clips"]))
        st = A.stats(dict(A.DEFAULT_PERMS))
        self.assertEqual((st["templates"], st["clips"],
                          st["templates_with_preview"]),
                         (truth["templates"], truth["clips"],
                          truth["templates_with_preview"]))
        self.assertEqual(D.run_doctor()["cache_counts"], truth)
        import shadowx_v5
        self.assertEqual(shadowx_v5.status()["cache_counts"], truth)


if __name__ == "__main__":
    unittest.main()
