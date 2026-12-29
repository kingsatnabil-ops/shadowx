#!/usr/bin/env python3
"""Tests accès web ShadowX : MCP HTTP + OpenAPI + auth fail-closed."""
import base64, hashlib, json, os, sys, tempfile, threading, unittest
import urllib.parse, urllib.request, urllib.error
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ["SHADOWX_AGENT_TOKEN"] = "test-token-local-only"
os.environ["SHADOWX_OAUTH_CLIENT_SECRET"] = "test-oauth-secret-local"
import shadowx_web as W  # noqa: E402

TOKEN = "test-token-local-only"


class WebTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.srv = W.make_server("127.0.0.1", 0)
        cls.port = cls.srv.server_address[1]
        cls.t = threading.Thread(target=cls.srv.serve_forever, daemon=True)
        cls.t.start()

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()

    def req(self, path, data=None, token=None, headers=None, raw=None):
        url = f"http://127.0.0.1:{self.port}{path}"
        body = raw if raw is not None else (
            None if data is None else json.dumps(data).encode())
        r = urllib.request.Request(url, data=body, method=
                                   "GET" if body is None else "POST")
        if token:
            r.add_header("Authorization", f"Bearer {token}")
        for k, v in (headers or {}).items():
            r.add_header(k, v)
        try:
            with urllib.request.urlopen(r, timeout=10) as resp:
                b = resp.read()
                return resp.status, json.loads(b) if b else None
        except urllib.error.HTTPError as e:
            b = e.read()
            return e.code, json.loads(b) if b else None

    def test_health_sans_auth(self):
        code, out = self.req("/v1/health")
        self.assertEqual((code, out["ok"]), (200, True))

    def test_fail_closed_sans_jeton(self):
        for path, data in [("/mcp", {"jsonrpc": "2.0", "id": 1,
                                     "method": "ping"}),
                           ("/v1/capabilities", {}),
                           ("/v1/generate", {"text": "x"})]:
            code, _ = self.req(path, data)
            self.assertEqual(code, 401, path)
        code, _ = self.req("/openapi.json")
        self.assertEqual(code, 401)

    def test_mauvais_jeton_refuse(self):
        code, _ = self.req("/v1/capabilities", {}, token="faux")
        self.assertEqual(code, 401)

    def test_mcp_initialize_tools_call(self):
        code, out = self.req("/mcp", {"jsonrpc": "2.0", "id": 1,
                             "method": "initialize", "params":
                             {"protocolVersion": "2025-03-26"}}, TOKEN)
        self.assertEqual(code, 200)
        self.assertEqual(out["result"]["serverInfo"]["name"], "shadowx")
        code, out = self.req("/mcp", {"jsonrpc": "2.0", "id": 2,
                             "method": "tools/list"}, TOKEN)
        names = [t["name"] for t in out["result"]["tools"]]
        self.assertEqual(len(names), 19)
        self.assertIn("shadowx_generate", names)
        self.assertIn("shadowx_new_video", names)
        code, out = self.req("/mcp", {"jsonrpc": "2.0", "id": 3,
                             "method": "tools/call", "params":
                             {"name": "shadowx_capabilities",
                              "arguments": {}}}, TOKEN)
        self.assertEqual(code, 200)
        self.assertFalse(out["result"]["isError"])

    def test_mcp_notification_202(self):
        code, out = self.req("/mcp", {"jsonrpc": "2.0",
                             "method": "notifications/initialized"}, TOKEN)
        self.assertEqual((code, out), (202, None))

    def test_rest_generate_et_openapi(self):
        code, out = self.req("/v1/capabilities", {}, TOKEN)
        self.assertEqual((code, out["ok"]), (200, True))
        code, spec = self.req("/openapi.json", token=TOKEN)
        self.assertEqual(code, 200)
        self.assertEqual(spec["openapi"], "3.1.0")
        self.assertIn("/v1/generate", spec["paths"])
        self.assertIn("/mcp", spec["paths"])
        self.assertNotIn(TOKEN, json.dumps(spec))

    def test_oauth_client_credentials(self):
        code, out = self.req("/.well-known/oauth-authorization-server")
        self.assertEqual(code, 200)
        self.assertIn("client_credentials", out["grant_types_supported"])
        form = (b"grant_type=client_credentials&client_id=shadowx"
                b"&client_secret=test-oauth-secret-local")
        code, out = self.req("/oauth/token", raw=form, headers={
            "Content-Type": "application/x-www-form-urlencoded"})
        self.assertEqual(code, 200)
        code, out2 = self.req("/v1/capabilities", {},
                              token=out["access_token"])
        self.assertEqual((code, out2["ok"]), (200, True))
        bad = (b"grant_type=client_credentials&client_id=shadowx"
               b"&client_secret=faux")
        code, _ = self.req("/oauth/token", raw=bad, headers={
            "Content-Type": "application/x-www-form-urlencoded"})
        self.assertEqual(code, 401)

    def test_oauth_token_expire_refuse(self):
        old = W.issue_oauth_token(now=1000)
        self.assertFalse(W.authorized(f"Bearer {old}"))

    def test_bind_public_refuse_sans_ordre(self):
        os.environ.pop("SHADOWX_WEB_ALLOW_PUBLIC", None)
        with self.assertRaises(SystemExit):
            W.make_server("0.0.0.0", 0)

    def test_json_invalide_400(self):
        code, _ = self.req("/mcp", raw=b"{pas json", token=TOKEN)
        self.assertEqual(code, 400)

    def req_raw(self, path, form=None, headers=None):
        """Requête navigateur (formulaire), sans suivre les redirections."""
        body = None if form is None else urllib.parse.urlencode(form).encode()
        r = urllib.request.Request(
            f"http://127.0.0.1:{self.port}{path}", data=body,
            method="GET" if body is None else "POST")
        if body is not None:
            r.add_header("Content-Type", "application/x-www-form-urlencoded")
        for k, v in (headers or {}).items():
            r.add_header(k, v)

        class NoRedirect(urllib.request.HTTPRedirectHandler):
            def redirect_request(self, *a, **kw):
                return None

        opener = urllib.request.build_opener(NoRedirect)
        try:
            with opener.open(r, timeout=10) as resp:
                return resp.status, dict(resp.headers), resp.read()
        except urllib.error.HTTPError as e:
            return e.code, dict(e.headers), e.read()

    def test_approbation_get_post_coherents(self):
        """GET approuvé == POST accepté ; GET invalide refusé d'emblée."""
        with tempfile.TemporaryDirectory() as td:
            approval = Path(td) / ".owner-approval.json"
            os.environ["SHADOWX_OWNER_APPROVAL_FILE"] = str(approval)
            try:
                W.approve_owner(minutes=5, max_uses=2)
                redir = "https://claude.ai/callback"
                code, reg = self.req("/oauth/register",
                                     {"redirect_uris": [redir]})
                self.assertEqual(code, 201)
                verifier = "verifier-test-0123456789-abcdefghijklmnopqrstuvwxyz"
                chal = W._b64(hashlib.sha256(verifier.encode()).digest())
                params = {"response_type": "code",
                          "client_id": reg["client_id"],
                          "redirect_uri": redir,
                          "code_challenge": chal,
                          "code_challenge_method": "S256",
                          "state": "etat-test"}
                qs = urllib.parse.urlencode(params)
                # GET valide + fenêtre ouverte : approuvé, pas de jeton,
                # action absolue avec préfixe public, CSP form-action OK.
                code, headers, body = self.req_raw(
                    f"/oauth/authorize?{qs}",
                    headers={"X-Forwarded-Prefix": "/shadowx"})
                self.assertEqual(code, 200)
                self.assertIn("Autorisation proprietaire confirmee",
                              body.decode())
                self.assertNotIn("owner_token", body.decode())
                self.assertIn('action="/shadowx/oauth/authorize"',
                              body.decode())
                self.assertIn("form-action 'self' https://claude.ai",
                              headers.get("Content-Security-Policy", ""))
                # GET même hôte mais redirect_uri non enregistrée (DCR) :
                # refusé dès le GET, jamais annoncé approuvé, 0 usage.
                bad = dict(params, redirect_uri="https://claude.ai/autre")
                code, _, body = self.req_raw(
                    "/oauth/authorize?" + urllib.parse.urlencode(bad))
                self.assertEqual(code, 400)
                self.assertNotIn("confirmee", body.decode())
                self.assertEqual(json.loads(approval.read_text())["uses"], 0)
                # POST du formulaire affiché : 302 vers le client, 1 usage.
                code, headers, _ = self.req_raw("/oauth/authorize",
                                                form=params)
                self.assertEqual(code, 302)
                loc = headers["Location"]
                self.assertTrue(loc.startswith(redir + "?code="), loc)
                self.assertIn("state=etat-test", loc)
                self.assertEqual(json.loads(approval.read_text())["uses"], 1)
                # Échange du code (PKCE) : jeton émis, flux complet.
                auth_code = urllib.parse.parse_qs(
                    urllib.parse.urlparse(loc).query)["code"][0]
                code, out = self.req("/oauth/token", raw=urllib.parse.urlencode({
                    "grant_type": "authorization_code", "code": auth_code,
                    "code_verifier": verifier, "redirect_uri": redir,
                    "client_id": reg["client_id"]}).encode(), headers={
                    "Content-Type": "application/x-www-form-urlencoded"})
                self.assertEqual(code, 200)
                self.assertIn("access_token", out)
                # POST invalide : refusé sans consommer le 2e usage.
                code, _, _ = self.req_raw("/oauth/authorize", form=bad)
                self.assertEqual(code, 400)
                self.assertEqual(json.loads(approval.read_text())["uses"], 1)
            finally:
                os.environ.pop("SHADOWX_OWNER_APPROVAL_FILE", None)

    def test_aucun_secret_dans_le_code(self):
        src = Path(W.__file__).read_text()
        self.assertNotIn(TOKEN, src)
        self.assertNotIn("test-oauth-secret-local", src)


if __name__ == "__main__":
    unittest.main(verbosity=2)
