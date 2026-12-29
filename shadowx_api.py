#!/usr/bin/env python3
"""ShadowX — API HTTP locale (127.0.0.1 uniquement), bibliothèque std.

Pour ChatGPT (Actions d'un GPT personnalisé / connecteur MCP distant)
et tout agent HTTP : ChatGPT ne peut pas lancer un processus local, il
faut donc un pont HTTPS appartenant à l'utilisateur (son tunnel, son
reverse-proxy) vers cette API locale. ShadowX ne fournit aucun serveur
public et ne reçoit aucune donnée.

Sécurité :
- écoute 127.0.0.1 seulement (jamais 0.0.0.0) ;
- jeton optionnel mais recommandé dès qu'un tunnel existe :
  variable d'environnement SHADOWX_AGENT_TOKEN, générée par
  l'utilisateur sur sa machine, jamais collée dans un chat ;
  en-tête `Authorization: Bearer <jeton>` ;
- mêmes permissions que CLI/MCP (shadowx_agent.py) : rendu opt-in +
  consentement, partage/publication impossibles ;
- corps limité à 256 Ko, réponses JSON.
Lancement : python3 shadowx_api.py [--port 8766]
"""
import argparse, hmac, json, os, sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from shadowx_agent import call_tool  # noqa: E402

ROUTES = {  # chemin -> outil (POST JSON = arguments)
    "/v1/capabilities": "shadowx_capabilities",
    "/v1/styles": "shadowx_styles",
    "/v1/stats": "shadowx_stats",
    "/v1/doctor": "shadowx_doctor",
    "/v1/search": "shadowx_search",
    "/v1/qc-plan": "shadowx_qc_plan",
    "/v1/gemini-realism": "shadowx_gemini_realism",
    "/v1/pipeline": "shadowx_pipeline",
    "/v1/automation": "shadowx_automation",
    "/v1/generate": "shadowx_generate",
    "/v1/characters": "shadowx_characters",
    "/v1/brain": "shadowx_brain",
    "/v1/request": "shadowx_request",
    "/v1/cache-versions": "shadowx_cache_versions",
    "/v1/new-video": "shadowx_new_video",
    "/v1/feed-skill": "shadowx_feed_skill",
    "/v1/skills": "shadowx_skills",
    "/v1/render-style": "shadowx_render_style",
    "/v1/cachex": "shadowx_cachex",
}
MAX_BODY = 256 * 1024


class Handler(BaseHTTPRequestHandler):
    def _send(self, code, payload):
        body = json.dumps(payload, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _authorized(self):
        token = os.environ.get("SHADOWX_AGENT_TOKEN", "")
        if not token:
            return False  # fail-closed: aucun jeton configure = tout refuse (equipe5)
        given = self.headers.get("Authorization", "")
        return hmac.compare_digest(given, f"Bearer {token}")

    def do_GET(self):
        if self.path == "/v1/health":
            return self._send(200, {"ok": True, "service": "shadowx-agent"})
        if self.path in ROUTES and ROUTES[self.path].endswith(
                ("capabilities", "styles", "stats", "doctor")):
            if not self._authorized():
                return self._send(401, {"ok": False, "error": {
                    "code": "unauthorized", "message": "jeton requis"}})
            return self._send(200, call_tool(ROUTES[self.path], {}))
        return self._send(404, {"ok": False, "error": {
            "code": "not_found", "message": self.path}})

    def do_POST(self):
        if self.path not in ROUTES:
            return self._send(404, {"ok": False, "error": {
                "code": "not_found", "message": self.path}})
        if not self._authorized():
            return self._send(401, {"ok": False, "error": {
                "code": "unauthorized", "message": "jeton requis"}})
        length = int(self.headers.get("Content-Length") or 0)
        if length > MAX_BODY:
            return self._send(413, {"ok": False, "error": {
                "code": "too_large", "message": "corps > 256 Ko"}})
        try:
            args = json.loads(self.rfile.read(length) or b"{}")
            if not isinstance(args, dict):
                raise ValueError("objet JSON requis")
        except Exception as e:
            return self._send(400, {"ok": False, "error": {
                "code": "invalid_json", "message": str(e)}})
        out = call_tool(ROUTES[self.path], args)
        return self._send(200 if out.get("ok") else 422, out)

    def log_message(self, *a):  # pas de journal bavard, pas de données
        pass


def main():
    ap = argparse.ArgumentParser(description="ShadowX API agent locale")
    ap.add_argument("--port", type=int, default=8766)
    args = ap.parse_args()
    if not os.environ.get("SHADOWX_AGENT_TOKEN"):
        print("ATTENTION : SHADOWX_AGENT_TOKEN non défini — API locale "
              "sans jeton. Définis-en un avant tout tunnel HTTPS.",
              file=sys.stderr)
    server = ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    print(f"ShadowX agent API : http://127.0.0.1:{args.port}/v1/health")
    server.serve_forever()


if __name__ == "__main__":
    main()
