"""Génération locale exposée aux agents : MCP + REST + CLI.

shadowx_new_video = nouvelle vidéo CPU immédiate (humain 2D étiqueté),
même porte que les autres rendus : allow_render + consent=true.
"""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import shadowx_agent as A  # noqa: E402
import shadowx_api as API  # noqa: E402
import shadowx_mcp as M  # noqa: E402

RESTRICTED = dict(A.DEFAULT_PERMS)
RENDER = dict(A.DEFAULT_PERMS, allow_render=True)


class TestExposition(unittest.TestCase):
    def test_outil_schema_route_alignes(self):
        names = {t["name"] for t in A.TOOLS}
        self.assertIn("shadowx_new_video", names)
        self.assertEqual(names, set(A.DISPATCH))
        self.assertEqual(names, set(M.SCHEMAS))
        self.assertEqual(API.ROUTES["/v1/new-video"],
                         "shadowx_new_video")
        schema = M.SCHEMAS["shadowx_new_video"]
        self.assertEqual(schema["required"], ["prompt", "consent"])

    def test_mcp_tools_list_expose_new_video(self):
        resp = M.handle({"jsonrpc": "2.0", "id": 1,
                         "method": "tools/list", "params": {}})
        tools = {t["name"]: t for t in resp["result"]["tools"]}
        self.assertIn("shadowx_new_video", tools)
        self.assertIn("prompt",
                      tools["shadowx_new_video"]["inputSchema"]
                      ["properties"])

    def test_annotations_chatgpt_explicites(self):
        # Sans annotations, ChatGPT classe tout en écriture
        # destructive ouverte : chaque outil doit porter titre +
        # readOnlyHint/destructiveHint/openWorldHint explicites.
        resp = M.handle({"jsonrpc": "2.0", "id": 1,
                         "method": "tools/list", "params": {}})
        tools = {t["name"]: t for t in resp["result"]["tools"]}
        self.assertEqual(set(tools), {t["name"] for t in A.TOOLS})
        for name, tool in tools.items():
            self.assertTrue(tool["title"], name)
            ann = tool["annotations"]
            for key in ("readOnlyHint", "destructiveHint",
                        "openWorldHint"):
                self.assertIsInstance(ann[key], bool, (name, key))
        nv = tools["shadowx_new_video"]["annotations"]
        self.assertFalse(nv["readOnlyHint"])       # crée un MP4
        self.assertFalse(nv["destructiveHint"])    # additif
        self.assertFalse(nv["openWorldHint"])      # local fermé
        self.assertTrue(
            tools["shadowx_doctor"]["annotations"]["readOnlyHint"])

    def test_initialize_instructions_creation(self):
        resp = M.handle({"jsonrpc": "2.0", "id": 1,
                         "method": "initialize",
                         "params": {"protocolVersion": "2025-06-18"}})
        self.assertIn("shadowx_new_video",
                      resp["result"]["instructions"])
        self.assertIn("download_url", resp["result"]["instructions"])

    def test_tools_call_structured_content(self):
        resp = M.handle({"jsonrpc": "2.0", "id": 1,
                         "method": "tools/call",
                         "params": {"name": "shadowx_capabilities",
                                    "arguments": {}}})
        self.assertTrue(resp["result"]["structuredContent"]["ok"])
        self.assertFalse(resp["result"]["isError"])

    def test_openapi_expose_new_video(self):
        from shadowx_web import openapi_spec
        spec = openapi_spec("https://example.invalid/shadowx")
        self.assertIn("/v1/new-video", spec["paths"])
        self.assertEqual(
            spec["paths"]["/v1/new-video"]["post"]["operationId"],
            "shadowx_new_video")


class TestPortes(unittest.TestCase):
    def test_refuse_sans_allow_render(self):
        out = A.call_tool("shadowx_new_video",
                          {"prompt": "combat plage", "consent": True},
                          RESTRICTED)
        self.assertFalse(out["ok"])
        self.assertEqual(out["error"]["code"], "permission_denied")

    def test_refuse_sans_consentement_exact(self):
        for consent in (False, None, "true", 1):
            out = A.call_tool("shadowx_new_video",
                              {"prompt": "combat plage",
                               "consent": consent}, RENDER)
            self.assertEqual(out["error"]["code"],
                             "consent_required", consent)

    def test_entrees_invalides_refusees(self):
        for args in ({"prompt": "", "consent": True},
                     {"prompt": "combat plage", "consent": True,
                      "seed": True},
                     {"prompt": "combat plage", "consent": True,
                      "seed": "3"},
                     {"prompt": "combat plage", "consent": True,
                      "duration": 2},
                     {"prompt": "combat plage", "consent": True,
                      "duration": 11},
                     {"prompt": "combat plage", "consent": True,
                      "duration": "6"}):
            out = A.call_tool("shadowx_new_video", args, RENDER)
            self.assertFalse(out["ok"], args)
            self.assertEqual(out["error"]["code"], "invalid_input",
                             args)

    def test_rendu_concurrent_refuse_busy(self):
        A._NEW_VIDEO_LOCK.acquire()
        try:
            out = A.call_tool("shadowx_new_video",
                              {"prompt": "combat plage",
                               "consent": True}, RENDER)
        finally:
            A._NEW_VIDEO_LOCK.release()
        self.assertFalse(out["ok"])
        self.assertEqual(out["error"]["code"], "busy")


class TestGenerationReelle(unittest.TestCase):
    def test_mcp_call_fabrique_mp4_qc_go(self):
        # seed improbable : le registre anti-doublon est réel
        import random
        seed = random.randint(10**8, 10**9)
        # call_tool direct avec perms de rendu (le fichier de perms
        # local n'est pas touché par le test)
        out = A.call_tool(
            "shadowx_new_video",
            {"prompt": "danse en ville la nuit", "seed": seed,
             "duration": 3, "consent": True}, RENDER)
        self.assertTrue(out["ok"], out)
        self.assertFalse(out["paid"])
        self.assertFalse(out["published"])
        self.assertFalse(out["spec"]["photoreal"])
        self.assertTrue(out["qc"]["ok"], out["qc"])
        path = ROOT / out["path"]
        self.assertTrue(path.is_file())
        self.assertIn("exports/agent", out["path"])
        self.assertGreater(out["bytes"], 10000)
        # même prompt + même seed = doublon refusé, pas de faux MP4
        again = A.call_tool(
            "shadowx_new_video",
            {"prompt": "danse en ville la nuit", "seed": seed,
             "duration": 3, "consent": True}, RENDER)
        self.assertFalse(again["ok"])
        self.assertEqual(again["error"]["code"],
                         "generation_refused")
        self.assertIn("doublon", again["error"]["message"])


if __name__ == "__main__":
    unittest.main()


class TestAncienClientGenerate(unittest.TestCase):
    """Claude/ChatGPT avec ancienne liste d'outils en cache.

    Ils ne voient que shadowx_generate (pas shadowx_new_video) :
    cet appel, même sans consent/duration (ancien schéma), doit
    fabriquer le MP4 local immédiat au lieu d'attendre un
    fournisseur L3 absent.
    """

    def test_generate_ancien_schema_fabrique_mp4(self):
        import random
        seed = random.randint(10**8, 10**9)
        out = A.call_tool(
            "shadowx_generate",
            {"prompt": "un personnage marche sous la pluie avec "
                      "un parapluie dans une rue",
             "force_new": True, "seed": seed,
             "variant": f"ancien-client-{seed}"}, RENDER)
        self.assertTrue(out["ok"], out)
        self.assertEqual(out["state"], "go_local_video")
        self.assertIn(out["l3_state"],
                      ("awaiting_generation", "refused"))
        self.assertEqual(out["spec"]["location"], "ville")
        self.assertEqual(out["spec"]["action"], "marche")
        self.assertFalse(out["photoreal"])
        self.assertFalse(out["paid"])
        self.assertFalse(out["published"])
        self.assertTrue(out["qc"]["ok"], out["qc"])
        self.assertTrue((ROOT / out["path"]).is_file())
        self.assertEqual(out["export"]["path"], out["path"])
        # lien signé web aussi pour la voie generate
        import os
        os.environ.setdefault("SHADOWX_AGENT_TOKEN",
                              "test-token-local")
        import shadowx_web as W
        enriched = W.enrich_video_result(
            "https://x.example/shadowx", out)
        self.assertIn("/v1/download/", enriched["download_url"])
        self.assertEqual(enriched["video"]["download_url"],
                         enriched["download_url"])

    def test_generate_schema_et_instructions_compat(self):
        schema = M.SCHEMAS["shadowx_generate"]
        self.assertIn("consent", schema["properties"])
        self.assertIn("duration", schema["properties"])
        self.assertIn("shadowx_generate", M.INSTRUCTIONS)
        self.assertIn("ancienne liste", M.INSTRUCTIONS)
        desc = {t["name"]: t for t in A.TOOLS}[
            "shadowx_generate"]["description"]
        self.assertIn("MP4 local immédiat", desc)


class TestAntiContournementClaude(unittest.TestCase):
    """Claude a fabriqué sa propre vidéo au lieu d'appeler ShadowX."""

    def test_instructions_interdisent_substitution(self):
        for mot in ("INTERDIT de contourner", "artefact",
                    "ffmpeg", "connecteur ShadowX n'est pas "
                    "actif", "download_url", "PREMIÈRE action"):
            self.assertIn(mot, M.INSTRUCTIONS)

    def test_descriptions_outils_obligatoires(self):
        desc = {t["name"]: t["description"] for t in A.TOOLS}
        for name in ("shadowx_new_video", "shadowx_generate"):
            self.assertIn("OBLIGATOIRE", desc[name], name)
            self.assertIn("jamais la vidéo toi-même",
                          desc[name], name)

    def test_prompt_mcp_anti_contournement(self):
        resp = M.handle({"jsonrpc": "2.0", "id": 1,
                         "method": "prompts/list", "params": {}})
        names = [p["name"] for p in resp["result"]["prompts"]]
        self.assertIn("shadowx_creer_video", names)
        got = M.handle({"jsonrpc": "2.0", "id": 2,
                        "method": "prompts/get",
                        "params": {"name": "shadowx_creer_video",
                                   "arguments": {
                                       "prompt": "parapluie "
                                                 "sous la pluie"}}})
        text = got["result"]["messages"][0]["content"]["text"]
        self.assertIn("shadowx_new_video", text)
        self.assertIn("Ne fabrique jamais", text)
        self.assertIn("download_url", text)
        init = M.handle({"jsonrpc": "2.0", "id": 3,
                         "method": "initialize", "params": {}})
        self.assertIn("prompts",
                      init["result"]["capabilities"])
