"""Accès agent : permissions, consentement, confinement, MCP, HTTP."""
import json, os, subprocess, sys, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import shadowx_agent as A  # noqa: E402
import shadowx_mcp as M  # noqa: E402

RESTRICTED = dict(A.DEFAULT_PERMS)


class TestPermissions(unittest.TestCase):
    def test_capabilities_sans_publication(self):
        out = A.call_tool("shadowx_capabilities", {}, RESTRICTED)
        self.assertTrue(out["ok"]); self.assertIsNone(out["publish_tool"])
        self.assertFalse(out["permissions"]["allow_share"])

    def test_rendu_refuse_par_defaut(self):
        out = A.call_tool("shadowx_render_style",
                          {"style_id": "vlog", "consent": True}, RESTRICTED)
        self.assertFalse(out["ok"])
        self.assertEqual(out["error"]["code"], "permission_denied")

    def test_rendu_exige_consentement(self):
        perms = dict(RESTRICTED, allow_render=True)
        out = A.call_tool("shadowx_render_style",
                          {"style_id": "vlog", "consent": False}, perms)
        self.assertEqual(out["error"]["code"], "consent_required")

    def test_voix_reseau_opt_in_separe(self):
        perms = dict(RESTRICTED, allow_render=True)
        out = A.call_tool("shadowx_render_style",
                          {"style_id": "vlog", "consent": True,
                           "voice": True}, perms)
        self.assertEqual(out["error"]["code"], "permission_denied")

    def test_outil_inconnu_et_partage_absent(self):
        for name in ("shadowx_share", "shadowx_publish", "rm"):
            self.assertFalse(A.call_tool(name, {}, RESTRICTED)["ok"])

    def test_styles_incluent_action(self):
        ids = [s["id"] for s in A.call_tool("shadowx_styles", {},
                                            RESTRICTED)["styles"]]
        self.assertIn("action", ids)
        self.assertIn("sketch-darija", ids)


class TestConfinement(unittest.TestCase):
    def test_traversee_rejetee(self):
        for bad in ("../x.mp4", "/etc/passwd", "a/b.mp4", ".."):
            with self.assertRaises(A.AgentError):
                A.safe_output(bad)
        with self.assertRaises(A.AgentError):
            A.safe_input("../../etc/passwd")

    def test_sortie_confinee(self):
        p = A.safe_output("demo.mp4")
        self.assertIn("exports/agent", str(p))


class TestMCP(unittest.TestCase):
    def test_handshake_et_outils(self):
        init = M.handle({"jsonrpc": "2.0", "id": 1, "method": "initialize",
                         "params": {"protocolVersion": "2024-11-05"}})
        self.assertEqual(init["result"]["serverInfo"]["name"], "shadowx")
        tools = M.handle({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
        names = [t["name"] for t in tools["result"]["tools"]]
        self.assertIn("shadowx_search", names)
        call = M.handle({"jsonrpc": "2.0", "id": 3, "method": "tools/call",
                         "params": {"name": "shadowx_capabilities",
                                    "arguments": {}}})
        self.assertFalse(call["result"]["isError"])


class TestCLI(unittest.TestCase):
    def test_cli_capabilities_json(self):
        r = subprocess.run([sys.executable, str(ROOT / "shadowx_agent.py"),
                            "capabilities"], capture_output=True, text=True,
                           timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue(json.loads(r.stdout)["ok"])


if __name__ == "__main__":
    unittest.main()
