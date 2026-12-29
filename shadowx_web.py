#!/usr/bin/env python3
"""ShadowX — accès WEB pour Claude / ChatGPT (MCP HTTP + API OpenAPI).

Un seul serveur, bibliothèque standard uniquement :

- ``POST /mcp``        : MCP « Streamable HTTP » (JSON-RPC 2.0) pour les
  connecteurs distants Claude (claude.ai) et ChatGPT (mode développeur).
  ``initialize`` / ``ping`` / ``tools/list`` / ``tools/call`` ;
  les notifications répondent 202 sans corps.
- ``POST /v1/<outil>`` : mêmes outils en REST JSON (Actions ChatGPT).
- ``GET  /openapi.json`` : schéma OpenAPI 3.1 généré depuis les outils
  réels (aucune dérive possible avec le code).
- ``GET  /v1/health``  : seul endpoint sans auth (ne révèle rien).
- OAuth 2.1 minimal (client_credentials) pour les écrans connecteur qui
  exigent OAuth plutôt qu'un jeton statique :
  ``GET /.well-known/oauth-authorization-server``, ``POST /oauth/token``.

Sécurité (fail-closed) :
- écoute ``127.0.0.1`` par défaut ; un bind non-loopback est REFUSÉ sauf
  ``SHADOWX_WEB_ALLOW_PUBLIC=1`` explicite (déploiement = ordre du
  propriétaire, rien n'est public par défaut) ;
- auth obligatoire partout sauf health/découverte : jeton statique
  ``SHADOWX_AGENT_TOKEN`` (en-tête ``Authorization: Bearer …``) ou jeton
  OAuth signé HMAC à durée limitée ; aucun jeton configuré = tout refusé ;
- secrets uniquement via variables d'environnement, jamais en dur,
  jamais journalisés, comparaison en temps constant ;
- corps ≤ 256 Ko, limite de débit par IP, en-têtes de sécurité,
  aucune CORS permissive, aucun journal de données ;
- mêmes permissions que CLI/MCP stdio (shadowx_agent.py) : lecture/QC
  oui, rendu opt-in + ``consent: true`` par appel, partage/publication
  impossibles (aucun outil).

Lancement local :
    SHADOWX_AGENT_TOKEN=… python3 shadowx_web.py [--port 8767]
Générer un jeton sans l'afficher :
    python3 shadowx_web.py --init-token   # écrit .env.web (0600)
Déploiement HTTPS (tunnel/VPS du propriétaire) : voir web-access/README-WEB.md
"""
import argparse, base64, hashlib, hmac, json, os, re, secrets, sys, threading, time
from collections import defaultdict, deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, quote, urlparse

sys.path.insert(0, str(Path(__file__).resolve().parent))
from shadowx_agent import TOOLS, VERSION, call_tool  # noqa: E402
from shadowx_api import ROUTES  # noqa: E402
from shadowx_mcp import SCHEMAS, handle as mcp_handle  # noqa: E402

MAX_BODY = 256 * 1024
RATE_MAX, RATE_WINDOW = 120, 60.0          # requêtes / minute / IP
TOKEN_TTL = 3600                            # jeton OAuth : 1 h
LOOPBACK = {"127.0.0.1", "::1", "localhost"}


# ---------------------------------------------------------------- auth
def _static_token():
    return os.environ.get("SHADOWX_AGENT_TOKEN", "")


def _oauth_secret():
    return os.environ.get("SHADOWX_OAUTH_CLIENT_SECRET", "") or _static_token()


def _b64(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()


def issue_oauth_token(now=None) -> str:
    """Jeton signé HMAC-SHA256, sans état serveur : exp + signature."""
    exp = int(now if now is not None else time.time()) + TOKEN_TTL
    payload = _b64(json.dumps({"exp": exp, "scope": "shadowx"},
                              separators=(",", ":")).encode())
    sig = hmac.new(_oauth_secret().encode(), payload.encode(),
                   hashlib.sha256).digest()
    return f"{payload}.{_b64(sig)}"


def _valid_oauth_token(token: str, now=None) -> bool:
    secret = _oauth_secret()
    if not secret or "." not in token:
        return False
    payload, _, sig = token.partition(".")
    expect = _b64(hmac.new(secret.encode(), payload.encode(),
                           hashlib.sha256).digest())
    if not hmac.compare_digest(sig, expect):
        return False
    try:
        pad = "=" * (-len(payload) % 4)
        data = json.loads(base64.urlsafe_b64decode(payload + pad))
    except Exception:
        return False
    return data.get("scope") == "shadowx" and \
        int(data.get("exp", 0)) > int(now if now is not None else time.time())


def _sign(payload: dict) -> str:
    raw=_b64(json.dumps(payload,separators=(",",":"),sort_keys=True).encode())
    sig=hmac.new(_oauth_secret().encode(),raw.encode(),hashlib.sha256).digest()
    return f"{raw}.{_b64(sig)}"

def _unsign(token: str):
    if not _oauth_secret() or "." not in token: return None
    raw,_,sig=token.partition(".")
    expect=_b64(hmac.new(_oauth_secret().encode(),raw.encode(),hashlib.sha256).digest())
    if not hmac.compare_digest(sig,expect): return None
    try:
        pad="="*(-len(raw)%4)
        return json.loads(base64.urlsafe_b64decode(raw+pad))
    except Exception: return None

def _refresh_token():
    return _sign({"exp":int(time.time())+30*86400,"scope":"shadowx","typ":"refresh"})

ALLOWED_REDIRECT_HOSTS={"claude.ai","chatgpt.com","platform.openai.com"}
def _redirect_ok(client_id, redirect_uri):
    try: u=urlparse(redirect_uri)
    except Exception: return False
    if u.scheme!="https": return False
    if client_id.startswith("dcr."):
        data=_unsign(client_id[4:])
        return bool(data) and redirect_uri in data.get("redirect_uris",[])
    return u.hostname in ALLOWED_REDIRECT_HOSTS

# ------------------------------------------- approbation propriétaire
# Fenêtre courte ouverte par le propriétaire côté serveur (SSH/CLI) pour
# autoriser Claude/ChatGPT SANS saisir ni transmettre le jeton : fichier
# local {exp, max_uses, uses, hosts}, hôtes de redirection exacts,
# usages comptés, expiration automatique. Aucun fichier = inactif.
_APPROVAL_LOCK = threading.Lock()


def _approval_path():
    return Path(os.environ.get(
        "SHADOWX_OWNER_APPROVAL_FILE",
        str(Path(__file__).resolve().parent / "data" / ".owner-approval.json")))


def _approval_state():
    try:
        data = json.loads(_approval_path().read_text())
    except Exception:
        return None
    if not isinstance(data, dict) or data.get("exp", 0) <= time.time() \
            or int(data.get("uses", 0)) >= int(data.get("max_uses", 0)):
        return None
    return data


def _approval_peek(redirect_uri):
    data = _approval_state()
    if not data:
        return False
    try:
        host = urlparse(redirect_uri).hostname
    except Exception:
        return False
    return host in data.get("hosts", [])


def _approval_consume(redirect_uri):
    with _APPROVAL_LOCK:
        if not _approval_peek(redirect_uri):
            return False
        data = _approval_state()
        data["uses"] = int(data.get("uses", 0)) + 1
        path = _approval_path()
        tmp = path.with_suffix(".tmp")
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
            with os.fdopen(fd, "w") as f:
                json.dump(data, f)
            os.replace(tmp, path)
        except OSError:
            return False
        return True


def approve_owner(minutes=10, max_uses=2,
                  hosts=("claude.ai", "chatgpt.com")):
    """Ouvre la fenêtre d'approbation (propriétaire, côté serveur)."""
    path = _approval_path()
    data = {"exp": int(time.time()) + int(minutes) * 60,
            "max_uses": int(max_uses), "uses": 0, "hosts": list(hosts)}
    path.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        json.dump(data, f)
    print(f"Approbation propriétaire ouverte {minutes} min, "
          f"{max_uses} usages, hôtes {list(hosts)} ({path}).")
    return path


def authorized(header: str) -> bool:
    """Fail-closed : aucun secret configuré = aucun accès."""
    if not header.startswith("Bearer "):
        return False
    given = header[7:].strip()
    static = _static_token()
    if static and hmac.compare_digest(given, static):
        return True
    return _valid_oauth_token(given)


# ------------------------------------------------------------- OpenAPI
def openapi_spec(base_url="https://REMPLACER-PAR-TON-HTTPS.example"):
    paths = {}
    for route, tool in sorted(ROUTES.items()):
        schema = SCHEMAS.get(tool, {"type": "object", "properties": {}})
        desc = next((t["description"] for t in TOOLS
                     if t["name"] == tool), tool)
        paths[route] = {"post": {
            "operationId": tool, "summary": desc,
            "requestBody": {"required": bool(schema.get("required")),
                            "content": {"application/json":
                                        {"schema": schema}}},
            "responses": {"200": {"description": "Résultat JSON ShadowX"},
                          "401": {"description": "Jeton requis"},
                          "422": {"description": "Refus QC/permission"}}}}
    paths["/mcp"] = {"post": {
        "operationId": "mcp_streamable_http",
        "summary": "MCP Streamable HTTP (Claude/ChatGPT connecteurs)",
        "requestBody": {"required": True, "content": {
            "application/json": {"schema": {"type": "object"}}}},
        "responses": {"200": {"description": "Réponse JSON-RPC 2.0"},
                      "202": {"description": "Notification acceptée"}}}}
    return {
        "openapi": "3.1.0",
        "info": {"title": "ShadowX Agent API (web)", "version": VERSION,
                 "description": "Outils ShadowX pour Claude/ChatGPT. "
                 "Serveur = HTTPS du propriétaire vers shadowx_web.py "
                 "local. Rendu opt-in + consentement, aucune "
                 "publication, aucun partage via agent."},
        "servers": [{"url": base_url}],
        "components": {"securitySchemes": {"bearerAuth": {
            "type": "http", "scheme": "bearer"}}},
        "security": [{"bearerAuth": []}],
        "paths": paths}


# ------------------------------------------- téléchargement vidéo signé
# Le MP4 rendu localement (shadowx_new_video / shadowx_generate)
# vit dans exports/agent/ sur le
# serveur : l'agent distant reçoit un lien signé HMAC (24 h) plutôt
# qu'un chemin local inutilisable. Aucun accès sans signature valide,
# nom simple .mp4 confiné à exports/agent/.
DOWNLOAD_TTL = 24 * 3600
_DL_NAME = re.compile(r"[A-Za-z0-9._-]{1,80}\.mp4")


def _download_sig(name, exp):
    return hmac.new(_oauth_secret().encode(),
                    f"download:{name}:{exp}".encode(),
                    hashlib.sha256).hexdigest()


def download_url(base, name, now=None):
    exp = int(now if now is not None else time.time()) + DOWNLOAD_TTL
    return (f"{base}/v1/download/{quote(name)}"
            f"?exp={exp}&sig={_download_sig(name, exp)}")


def valid_download(name, exp, sig, now=None):
    if not _oauth_secret() or not _DL_NAME.fullmatch(name or "") \
            or ".." in name:
        return False
    try:
        exp = int(exp)
    except (TypeError, ValueError):
        return False
    if exp <= (now if now is not None else time.time()):
        return False
    return hmac.compare_digest(str(sig or ""), _download_sig(name, exp))


def enrich_video_result(base, out):
    """Ajoute download_url signé aux MP4 locaux (new_video/generate).

    shadowx_generate est la voie des anciens clients Claude/ChatGPT
    dont la liste d'outils en cache ne contient pas
    shadowx_new_video : son MP4 local doit recevoir le même lien.
    """
    if not (isinstance(out, dict) and out.get("ok")
            and (out.get("tool") in ("shadowx_new_video",
                                     "shadowx_generate")
                 or (out.get("tool") == "shadowx_cachex"
                     and out.get("action") == "modify"))):
        return out
    path = out.get("path")
    if not isinstance(path, str) \
            or not path.startswith("exports/agent/"):
        return out
    name = Path(path).name
    if not _DL_NAME.fullmatch(name):
        return out
    url = download_url(base, name)
    out = dict(out)
    out["download_url"] = url
    out["download_expires_in_s"] = DOWNLOAD_TTL
    for key in ("video", "export"):
        if isinstance(out.get(key), dict):
            nested = dict(out[key])
            nested["download_url"] = url
            nested["download_expires_in_s"] = DOWNLOAD_TTL
            out[key] = nested
    return out


# -------------------------------------------------------------- serveur
class Handler(BaseHTTPRequestHandler):
    server_version = "ShadowXWeb/" + VERSION
    _hits = defaultdict(deque)

    def _send(self, code, payload=None, ctype="application/json", extra=None):
        body = b"" if payload is None else json.dumps(
            payload, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype + "; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Referrer-Policy", "no-referrer")
        for k,v in (extra or {}).items(): self.send_header(k,v)
        self.end_headers()
        if body:
            self.wfile.write(body)

    def _base(self):
        host=self.headers.get("Host","localhost")
        prefix=self.headers.get("X-Forwarded-Prefix","").rstrip("/")
        return f"https://{host}{prefix}"
    def _rate_ok(self):
        now, q = time.time(), self._hits[self.client_address[0]]
        while q and q[0] < now - RATE_WINDOW:
            q.popleft()
        if len(q) >= RATE_MAX:
            return False
        q.append(now)
        return True

    def _guard(self):
        """True si la requête peut continuer (débit + auth)."""
        if not self._rate_ok():
            self._send(429, {"ok": False, "error": {
                "code": "rate_limited", "message": "trop de requêtes"}})
            return False
        if not authorized(self.headers.get("Authorization", "")):
            self._send(401, {"ok": False, "error": {
                "code": "unauthorized", "message": "jeton requis"}},
                extra={"WWW-Authenticate": 'Bearer resource_metadata="'+self._base()+'/.well-known/oauth-protected-resource", scope="shadowx"'})
            return False
        return True

    def _body(self):
        length = int(self.headers.get("Content-Length") or 0)
        if length > MAX_BODY:
            self._send(413, {"ok": False, "error": {
                "code": "too_large", "message": "corps > 256 Ko"}})
            return None
        return self.rfile.read(length) if length else b"{}"

    def do_GET(self):
        path = self.path.split("?")[0]
        if path == "/v1/health":
            return self._send(200, {"ok": True, "service": "shadowx-web",
                                    "version": VERSION})
        if path in ("/.well-known/oauth-protected-resource",
                    "/.well-known/oauth-protected-resource/mcp"):
            base=self._base()
            return self._send(200, {"resource": base+"/mcp",
                "authorization_servers":[base],
                "scopes_supported":["shadowx"],
                "bearer_methods_supported":["header"]})
        if path in ("/.well-known/oauth-authorization-server",
                    "/.well-known/openid-configuration"):
            base=self._base()
            return self._send(200, {
                "issuer": base,
                "authorization_endpoint": base+"/oauth/authorize",
                "token_endpoint": base+"/oauth/token",
                "registration_endpoint": base+"/oauth/register",
                "response_types_supported":["code"],
                "grant_types_supported":["authorization_code","refresh_token","client_credentials"],
                "code_challenge_methods_supported":["S256"],
                "token_endpoint_auth_methods_supported":["none","client_secret_post","client_secret_basic"],
                "client_id_metadata_document_supported": True,
                "scopes_supported":["shadowx"]})
        if path == "/oauth/authorize":
            return self._authorize_form()
        if path == "/openapi.json":
            if not self._guard():
                return
            base = self._base()
            return self._send(200, openapi_spec(base))
        if path == "/mcp":
            # Flux SSE serveur->client (Streamable HTTP) : dès
            # l'ouverture, notifier tools/prompts list_changed pour
            # que Claude/ChatGPT relisent la liste réelle au lieu
            # de leur cache du premier branchement (cause des
            # outils invisibles shadowx_new_video/feed_skill).
            if not self._guard():
                return
            return self._mcp_sse()
        if path.startswith("/v1/download/"):
            return self._download(path[len("/v1/download/"):])
        return self._send(404, {"ok": False, "error": {
            "code": "not_found", "message": path}})

    def _mcp_sse(self):
        try:
            seconds = float(os.environ.get(
                "SHADOWX_SSE_SECONDS", "25"))
        except ValueError:
            seconds = 25.0
        seconds = max(0.0, min(seconds, 120.0))
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        events = [
            {"jsonrpc": "2.0",
             "method": "notifications/tools/list_changed"},
            {"jsonrpc": "2.0",
             "method": "notifications/prompts/list_changed"}]
        try:
            for ev in events:
                self.wfile.write(("event: message\ndata: " + json.dumps(
                    ev, ensure_ascii=False) + "\n\n").encode())
            self.wfile.flush()
            deadline = time.time() + seconds
            while time.time() < deadline:
                time.sleep(min(5.0, max(0.0, deadline - time.time())))
                if time.time() < deadline:
                    self.wfile.write(b": heartbeat\n\n")
                    self.wfile.flush()
        except (BrokenPipeError, ConnectionResetError, OSError):
            pass  # client parti : rien à journaliser

    def _download(self, name):
        from urllib.parse import unquote
        name = unquote(name)
        q = parse_qs(self.path.split("?", 1)[1]) \
            if "?" in self.path else {}
        if not self._rate_ok():
            return self._send(429, {"ok": False, "error": {
                "code": "rate_limited", "message": "trop de requêtes"}})
        if not valid_download(name, q.get("exp", [""])[0],
                              q.get("sig", [""])[0]):
            return self._send(403, {"ok": False, "error": {
                "code": "invalid_download_link",
                "message": "lien expiré ou signature invalide"}})
        root = (Path(__file__).resolve().parent
                / "exports" / "agent").resolve()
        target = (root / name).resolve()
        if root not in target.parents or not target.is_file():
            return self._send(404, {"ok": False, "error": {
                "code": "not_found", "message": name}})
        body = target.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", "video/mp4")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Content-Disposition",
                         f'attachment; filename="{name}"')
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        path = self.path.split("?")[0]
        if path == "/oauth/token":
            return self._oauth_token()
        if path == "/oauth/register":
            return self._oauth_register()
        if path == "/oauth/authorize":
            return self._authorize_submit()
        if path != "/mcp" and path not in ROUTES:
            return self._send(404, {"ok": False, "error": {
                "code": "not_found", "message": path}})
        if not self._guard():
            return
        raw = self._body()
        if raw is None:
            return
        try:
            data = json.loads(raw or b"{}")
            if not isinstance(data, dict):
                raise ValueError("objet JSON requis")
        except Exception as e:
            return self._send(400, {"ok": False, "error": {
                "code": "invalid_json", "message": str(e)}})
        if path == "/mcp":
            resp = mcp_handle(data)
            if resp is None:            # notification MCP
                return self._send(202)
            # Lien signé de téléchargement dans le résultat vidéo MCP.
            try:
                content = resp["result"]["content"]
                out = json.loads(content[0]["text"])
                enriched = enrich_video_result(self._base(), out)
                if enriched is not out:
                    content[0]["text"] = json.dumps(
                        enriched, ensure_ascii=False)
                    if isinstance(resp["result"].get(
                            "structuredContent"), dict):
                        resp["result"]["structuredContent"] = enriched
            except Exception:
                pass
            return self._send(200, resp)
        out = enrich_video_result(self._base(),
                                  call_tool(ROUTES[path], data))
        return self._send(200 if out.get("ok") else 422, out)

    def _oauth_register(self):
        if not self._rate_ok(): return self._send(429,{"error":"rate_limited"})
        raw=self._body()
        if raw is None: return
        try: data=json.loads(raw or b"{}")
        except Exception: data={}
        uris=[u for u in data.get("redirect_uris",[]) if isinstance(u,str) and u.startswith("https://")]
        if not uris: return self._send(400,{"error":"invalid_redirect_uri"})
        cid="dcr."+_sign({"redirect_uris":uris})
        return self._send(201,{"client_id":cid,"redirect_uris":uris,
            "grant_types":["authorization_code","refresh_token"],
            "response_types":["code"],"token_endpoint_auth_method":"none",
            "client_name":data.get("client_name","MCP client")})

    def _authorize_params(self, form=None):
        if form is None:
            q=self.path.split("?",1)[1] if "?" in self.path else ""
            form={k:v[0] for k,v in parse_qs(q).items()}
        return form

    @staticmethod
    def _authorize_request_ok(f):
        """Même validation GET (formulaire) et POST (soumission).

        Le GET ne doit jamais annoncer une approbation propriétaire
        pour une requête que le POST rejetterait ensuite (PKCE absent,
        redirect_uri non enregistrée pour un client DCR, etc.).
        """
        return f.get("response_type") == "code" \
            and bool(f.get("code_challenge")) \
            and f.get("code_challenge_method", "S256") == "S256" \
            and _redirect_ok(f.get("client_id", ""),
                             f.get("redirect_uri", ""))

    def _authorize_form(self, form=None, error=""):
        import html as _h
        f=self._authorize_params(form)
        if not self._authorize_request_ok(f):
            return self._send(400, {"error": "invalid_request"})
        hidden="".join(f'<input type="hidden" name="{_h.escape(k)}" value="{_h.escape(v)}">'
                       for k,v in f.items())
        approved=_approval_peek(f.get("redirect_uri",""))
        # Action absolue (préfixe public inclus) : le POST retombe
        # toujours sur le même endpoint que le GET, sans dépendre de
        # la résolution relative du navigateur.
        prefix=self.headers.get("X-Forwarded-Prefix","").rstrip("/")
        action=_h.escape(prefix+"/oauth/authorize")
        page=("<!doctype html><html lang=fr><meta charset=utf-8>"
          "<title>ShadowX — autoriser</title>"
          "<body style='font-family:sans-serif;max-width:420px;margin:40px auto'>"
          "<h1>ShadowX</h1><p>Autoriser Claude/ChatGPT a utiliser ShadowX ? "
          +("Autorisation proprietaire confirmee cote serveur, "
            "aucun jeton a saisir.</p>" if approved else
            "Entre le jeton proprietaire (jamais dans un chat).</p>")
          +("<p style='color:red'>"+_h.escape(error)+"</p>" if error else "")
          +f"<form method=post action=\"{action}\">"+hidden+
          ("" if approved else
           "<input type=password name=owner_token required autocomplete=current-password "
           "style='width:100%;padding:10px' placeholder='Jeton proprietaire'>")
          +"<button style='margin-top:12px;padding:10px 20px'>Autoriser</button>"
          "</form></body></html>")
        body=page.encode()
        self.send_response(200); self.send_header("Content-Type","text/html; charset=utf-8")
        self.send_header("Content-Length",str(len(body)))
        # form-action doit autoriser la redirection 302 finale vers le
        # client OAuth, sinon le navigateur bloque le retour après le
        # POST (usage d'approbation consommé, connecteur jamais lié).
        self.send_header("Content-Security-Policy",
            "default-src 'none'; style-src 'unsafe-inline'; "
            "form-action 'self' https://claude.ai https://chatgpt.com "
            "https://platform.openai.com; base-uri 'none'; "
            "frame-ancestors 'none'")
        self.send_header("X-Frame-Options","DENY")
        self.send_header("X-Content-Type-Options","nosniff")
        self.send_header("Referrer-Policy","no-referrer")
        self.send_header("Cache-Control","no-store"); self.end_headers()
        self.wfile.write(body)

    def _authorize_submit(self):
        if not self._rate_ok(): return self._send(429,{"error":"rate_limited"})
        raw=self._body()
        if raw is None: return
        f={k:v[0] for k,v in parse_qs(raw.decode("utf-8","replace")).items()}
        cid=f.get("client_id",""); redir=f.get("redirect_uri","")
        chal=f.get("code_challenge","")
        if not self._authorize_request_ok(f):
            return self._send(400,{"error":"invalid_request"})
        owner=f.get("owner_token","")
        ok=bool(owner) and ((bool(_static_token()) and hmac.compare_digest(owner,_static_token()))
             or (bool(_oauth_secret()) and hmac.compare_digest(owner,_oauth_secret())))
        if not ok and not _approval_consume(redir):
            return self._authorize_form(f,"Jeton refuse.")
        code=_sign({"exp":int(time.time())+300,"typ":"code","client_id":cid,
                    "redirect_uri":redir,"code_challenge":chal,
                    "resource":f.get("resource","")})
        loc=redir+("?" if "?" not in redir else "&")+"code="+quote(code)
        if f.get("state"): loc+="&state="+quote(f["state"])
        loc+="&iss="+quote(self._base())
        self.send_response(302); self.send_header("Location",loc)
        self.send_header("Cache-Control","no-store"); self.end_headers()

    def _oauth_token(self):
        if not self._rate_ok():
            return self._send(429, {"error": "rate_limited"})
        raw = self._body()
        if raw is None:
            return
        form = {k: v[0] for k, v in
                parse_qs(raw.decode("utf-8", "replace")).items()}
        client_id = form.get("client_id", "")
        client_secret = form.get("client_secret", "")
        auth = self.headers.get("Authorization", "")
        if auth.startswith("Basic "):
            try:
                decoded = base64.b64decode(auth[6:]).decode()
                client_id, _, client_secret = decoded.partition(":")
            except Exception:
                pass
        grant=form.get("grant_type","")
        if grant=="authorization_code":
            data=_unsign(form.get("code",""))
            verifier=form.get("code_verifier","")
            chal=_b64(hashlib.sha256(verifier.encode()).digest()) if verifier else ""
            if not data or data.get("typ")!="code" or data.get("exp",0)<=time.time() \
               or not hmac.compare_digest(chal,data.get("code_challenge","")) \
               or (form.get("redirect_uri") and form["redirect_uri"]!=data.get("redirect_uri")):
                return self._send(400,{"error":"invalid_grant"})
            return self._send(200,{"access_token":issue_oauth_token(),
                "token_type":"Bearer","expires_in":TOKEN_TTL,"scope":"shadowx",
                "refresh_token":_refresh_token()})
        if grant=="refresh_token":
            data=_unsign(form.get("refresh_token",""))
            if not data or data.get("typ")!="refresh" or data.get("exp",0)<=time.time():
                return self._send(400,{"error":"invalid_grant"})
            return self._send(200,{"access_token":issue_oauth_token(),
                "token_type":"Bearer","expires_in":TOKEN_TTL,"scope":"shadowx",
                "refresh_token":_refresh_token()})
        expect_id = os.environ.get("SHADOWX_OAUTH_CLIENT_ID", "shadowx")
        secret = _oauth_secret()
        ok = bool(secret) and grant == "client_credentials" \
            and hmac.compare_digest(client_id, expect_id) \
            and hmac.compare_digest(client_secret, secret)
        if not ok:
            return self._send(401, {"error": "invalid_client"})
        return self._send(200, {"access_token": issue_oauth_token(),
                                "token_type": "Bearer",
                                "expires_in": TOKEN_TTL, "scope": "shadowx",
                                "refresh_token": _refresh_token()})

    def log_message(self, *a):  # aucun journal de données/secrets
        pass


def make_server(host="127.0.0.1", port=8767):
    if host not in LOOPBACK and \
            os.environ.get("SHADOWX_WEB_ALLOW_PUBLIC") != "1":
        raise SystemExit(
            f"REFUS bind non-loopback ({host}) : déploiement public = "
            "ordre explicite du propriétaire, puis "
            "SHADOWX_WEB_ALLOW_PUBLIC=1 + HTTPS devant (voir "
            "web-access/README-WEB.md).")
    if not _static_token() and not _oauth_secret():
        print("ATTENTION : aucun jeton configuré — tout accès sera "
              "refusé (fail-closed). Voir --init-token.", file=sys.stderr)
    return ThreadingHTTPServer((host, port), Handler)


def init_token(path=None):
    """Génère un jeton, l'écrit en 0600, ne l'affiche jamais."""
    path = Path(path or Path(__file__).resolve().parent / ".env.web")
    if path.exists():
        raise SystemExit(f"{path} existe déjà — rien écrasé.")
    token = secrets.token_urlsafe(32)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w") as f:
        f.write(f"SHADOWX_AGENT_TOKEN={token}\n"
                f"SHADOWX_OAUTH_CLIENT_ID=shadowx\n"
                f"SHADOWX_OAUTH_CLIENT_SECRET={secrets.token_urlsafe(32)}\n")
    print(f"Jetons écrits dans {path} (0600, non affichés). "
          "Charge-les via ton gestionnaire de secrets / systemd "
          "EnvironmentFile, colle le jeton uniquement dans l'écran "
          "connecteur Claude/ChatGPT, jamais dans un chat.")
    return path


def main():
    ap = argparse.ArgumentParser(description="ShadowX accès web "
                                 "(MCP HTTP + OpenAPI), local par défaut")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8767)
    ap.add_argument("--init-token", action="store_true")
    ap.add_argument("--approve-owner", type=int, metavar="MINUTES",
                    help="fenêtre d'approbation OAuth côté serveur "
                         "(Claude/ChatGPT, 2 usages, sans jeton saisi)")
    args = ap.parse_args()
    if args.init_token:
        init_token()
        return
    if args.approve_owner:
        approve_owner(minutes=args.approve_owner)
        return
    server = make_server(args.host, args.port)
    print(f"ShadowX web : http://{args.host}:{args.port}/v1/health "
          f"(MCP: /mcp, OpenAPI: /openapi.json)")
    server.serve_forever()


if __name__ == "__main__":
    main()
