#!/usr/bin/env python3
"""ShadowX axe 5 — couche de garde sécurité pour l'accès agent local.

Améliorations prouvées par test_agent_equipe5.py, SANS modifier
shadowx_agent.py / shadowx_api.py / shadowx_mcp.py (autres axes) :

1. Jeton Bearer FAIL-CLOSED : si aucun jeton attendu n'est configuré,
   tout est refusé (l'API HTTP actuelle autorise quand
   SHADOWX_AGENT_TOKEN est absent). Comparaison en temps constant sur
   empreintes SHA-256 (pas de fuite de longueur). Aucun secret n'est lu
   ici (ni fichier, ni environnement) ni journalisé : le jeton attendu
   est fourni par l'appelant, en mémoire.
2. Consentement strict : `consent` doit être le booléen True exact.
   Le dispatch actuel fait bool(a.get("consent")) : la chaîne "false"
   ou 1 valent True. Ici "false"/"true"/1/None = refus de rendu.
3. Rate-limit local par client et par catégorie d'outil (fenêtre
   glissante, horloge injectable pour les tests).
4. Journal d'accès JSONL SANS secrets : horodatage, outil, décision,
   code, empreinte tronquée du client, noms de clés d'arguments et
   longueurs seulement — jamais le jeton, jamais le contenu des textes,
   jamais les chemins. Fichier créé en 0600 si possible.
5. Validation d'entrées : outil en liste blanche, noms contenant
   share/publish/post/upload toujours refusés (partage/publication
   jamais via agent), arguments = objet JSON borné (taille, clés,
   longueurs), caractères de contrôle/NUL refusés, chemins confinés
   (relatifs, sans `..`, sans `~`, sans schéma file://, résolution des
   symlinks vérifiée sous la racine).
6. Audit de permissions pur (dict en entrée, aucun fichier lu) :
   allow_share, allow_render, voix réseau, max_text_chars excessif,
   types non booléens, clés inconnues.

Aucun réseau. Bibliothèque standard uniquement. Le dispatch réel reste
shadowx_agent.call_tool, injectable pour les tests.
"""
import hashlib
import hmac
import json
import os
import re
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent

# Liste blanche = outils déclarés par shadowx_agent.TOOLS (copie figée :
# tout nouvel outil doit être ajouté ici consciemment après revue).
READ_TOOLS = frozenset({
    "shadowx_capabilities", "shadowx_styles", "shadowx_stats",
    "shadowx_doctor", "shadowx_search", "shadowx_characters",
    "shadowx_request",
})
QC_TOOLS = frozenset({
    "shadowx_qc_plan", "shadowx_gemini_realism", "shadowx_pipeline",
    "shadowx_automation", "shadowx_generate",
})
RENDER_TOOLS = frozenset({"shadowx_render_style"})
ALLOWED_TOOLS = READ_TOOLS | QC_TOOLS | RENDER_TOOLS

FORBIDDEN_MARKERS = ("share", "publish", "post", "upload", "send",
                     "delete", "exec", "shell", "eval")

# Limites par catégorie : (appels max, fenêtre secondes)
RATE_LIMITS = {"read": (60, 60.0), "qc": (20, 60.0), "render": (3, 60.0)}

MAX_ARGS_BYTES = 64 * 1024
MAX_ARG_KEYS = 32
MAX_STRING_CHARS = 4000
PATH_KEYS = frozenset({"photo", "logo", "path", "file", "input",
                       "output", "plan_json"})
KNOWN_PERMS = frozenset({"allow_read", "allow_qc", "allow_render",
                         "allow_voice_network", "allow_share",
                         "max_text_chars"})


def _deny(code, message):
    return {"ok": False, "error": {"code": code, "message": message}}


# ---------- 1. jeton fail-closed ----------
def verify_token(provided, expected):
    """True seulement si un jeton attendu non vide est configuré ET que
    le jeton fourni correspond. Aucun des deux n'est journalisé."""
    if not isinstance(expected, str) or not expected:
        return False  # fail-closed : pas de jeton configuré = refus
    if not isinstance(provided, str) or not provided:
        return False
    # "Bearer xxx" accepté, jeton brut aussi ; comparaison sur empreintes
    candidate = provided[7:] if provided.startswith("Bearer ") else provided
    return hmac.compare_digest(
        hashlib.sha256(candidate.encode()).digest(),
        hashlib.sha256(expected.encode()).digest())


# ---------- 3. rate-limit local ----------
class RateLimiter:
    """Fenêtre glissante par (client, catégorie). Horloge injectable."""

    def __init__(self, limits=None, clock=time.monotonic):
        self.limits = dict(limits or RATE_LIMITS)
        self.clock = clock
        self._hits = {}
        self._lock = threading.Lock()

    def category(self, tool):
        if tool in RENDER_TOOLS:
            return "render"
        if tool in QC_TOOLS:
            return "qc"
        return "read"

    def allow(self, client_id, tool):
        cat = self.category(tool)
        max_calls, window = self.limits[cat]
        now = self.clock()
        key = (str(client_id), cat)
        with self._lock:
            hits = [t for t in self._hits.get(key, []) if now - t < window]
            if len(hits) >= max_calls:
                self._hits[key] = hits
                return False
            hits.append(now)
            self._hits[key] = hits
            return True


# ---------- 4. journal sans secrets ----------
def _client_fingerprint(client_id):
    return hashlib.sha256(str(client_id).encode()).hexdigest()[:12]


def journal(journal_path, *, tool, decision, code, client_id, arguments):
    """Une ligne JSONL. Ne contient ni jeton, ni valeurs d'arguments :
    seulement les noms de clés et la longueur des chaînes."""
    if journal_path is None:
        return
    keys = sorted(arguments) if isinstance(arguments, dict) else []
    entry = {
        "ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "tool": tool if isinstance(tool, str) else "?",
        "decision": decision,          # "allow" | "deny"
        "code": code,
        "client": _client_fingerprint(client_id),
        "arg_keys": keys,
        "arg_str_lens": {k: len(arguments[k]) for k in keys
                         if isinstance(arguments.get(k), str)},
    }
    path = Path(journal_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
    try:
        os.write(fd, (json.dumps(entry, ensure_ascii=False) + "\n").encode())
    finally:
        os.close(fd)


# ---------- 5. validation d'entrées / traversées ----------
def validate_relative_path(value, root=ROOT):
    """Chemin d'entrée confiné : relatif, sans .., ~, schéma, absolu ;
    après résolution des symlinks, doit rester sous root."""
    if not isinstance(value, str) or not value.strip():
        return _deny("invalid_path", "chemin non vide requis")
    v = value.strip()
    if "\x00" in v or re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*://", v):
        return _deny("invalid_path", "schéma/NUL refusé")
    if v.startswith(("~", "/", "\\")) or re.match(r"^[a-zA-Z]:", v):
        return _deny("invalid_path", "chemin absolu/~ refusé")
    parts = re.split(r"[/\\]", v)
    if ".." in parts:
        return _deny("invalid_path", "traversée .. refusée")
    root_resolved = Path(root).resolve()
    target = (root_resolved / v).resolve()
    if target != root_resolved and root_resolved not in target.parents:
        return _deny("invalid_path", "sortie de la racine refusée (symlink ?)")
    return None


def _check_strings(obj, depth=0):
    if depth > 6:
        return _deny("invalid_input", "arguments trop imbriqués")
    if isinstance(obj, str):
        if len(obj) > MAX_STRING_CHARS:
            return _deny("invalid_input",
                         f"chaîne > {MAX_STRING_CHARS} caractères")
        if any(ord(c) < 0x20 and c not in "\n\t" for c in obj):
            return _deny("invalid_input", "caractère de contrôle refusé")
    elif isinstance(obj, dict):
        for k, v in obj.items():
            err = _check_strings(v, depth + 1)
            if err:
                return err
            if k in PATH_KEYS and isinstance(v, str):
                err = validate_relative_path(v)
                if err:
                    return err
    elif isinstance(obj, (list, tuple)):
        for v in obj:
            err = _check_strings(v, depth + 1)
            if err:
                return err
    return None


def validate_call(tool, arguments):
    """Retourne None si l'appel est recevable, sinon un dict de refus."""
    if not isinstance(tool, str) or not tool:
        return _deny("unknown_tool", "nom d'outil requis")
    lowered = tool.lower()
    if any(m in lowered for m in FORBIDDEN_MARKERS):
        return _deny("forbidden_tool",
                     "partage/publication/envoi : jamais via agent")
    if tool not in ALLOWED_TOOLS:
        return _deny("unknown_tool", f"outil hors liste blanche: {tool}")
    if arguments is None:
        arguments = {}
    if not isinstance(arguments, dict):
        return _deny("invalid_input", "arguments: objet JSON requis")
    if len(arguments) > MAX_ARG_KEYS:
        return _deny("invalid_input", f"> {MAX_ARG_KEYS} clés")
    try:
        size = len(json.dumps(arguments).encode())
    except (TypeError, ValueError):
        return _deny("invalid_input", "arguments non sérialisables JSON")
    if size > MAX_ARGS_BYTES:
        return _deny("invalid_input", f"arguments > {MAX_ARGS_BYTES} octets")
    return _check_strings(arguments)


# ---------- 2. consentement strict + permissions ----------
def check_render_gate(tool, arguments, perms):
    """Rendu = allow_render vrai (booléen exact) ET consent is True.
    shadowx_request ne rend que si consent demandé : même règle."""
    wants_render = tool in RENDER_TOOLS or (
        tool == "shadowx_request" and arguments.get("consent") is not None
        and arguments.get("consent") is not False)
    if not wants_render:
        return None
    if arguments.get("consent") is not True:
        return _deny("consent_required",
                     "consent doit être le booléen true exact "
                     "(chaîne/1/absent = refus)")
    if perms.get("allow_render") is not True:
        return _deny("permission_denied",
                     "allow_render != true (opt-in propriétaire requis)")
    if arguments.get("voice") is True and \
            perms.get("allow_voice_network") is not True:
        return _deny("permission_denied",
                     "voix réseau non autorisée (opt-in séparé)")
    return None


# ---------- 6. audit de permissions (pur, aucun fichier lu) ----------
def audit_permissions(perms):
    """Retourne une liste de constats {severity, code, detail}."""
    findings = []
    if not isinstance(perms, dict):
        return [{"severity": "critical", "code": "perms_not_object",
                 "detail": "permissions: objet requis"}]
    for key in sorted(set(perms) - KNOWN_PERMS):
        findings.append({"severity": "warn", "code": "unknown_key",
                         "detail": f"clé inconnue ignorée: {key}"})
    for key in ("allow_read", "allow_qc", "allow_render",
                "allow_voice_network", "allow_share"):
        if key in perms and not isinstance(perms[key], bool):
            findings.append({"severity": "critical", "code": "non_bool",
                             "detail": f"{key} doit être un booléen, "
                                       f"pas {type(perms[key]).__name__}"})
    if perms.get("allow_share") is True:
        findings.append({"severity": "critical", "code": "share_enabled",
                         "detail": "allow_share=true : le partage reste "
                                   "refusé par la garde, à retirer"})
    if perms.get("allow_render") is True:
        findings.append({"severity": "warn", "code": "render_enabled",
                         "detail": "rendu local activé (consent par appel "
                                   "toujours exigé)"})
    if perms.get("allow_voice_network") is True:
        findings.append({"severity": "warn", "code": "voice_network",
                         "detail": "voix Edge = appel réseau sortant"})
    mtc = perms.get("max_text_chars")
    if mtc is not None and (not isinstance(mtc, int)
                            or isinstance(mtc, bool)
                            or mtc <= 0 or mtc > 10000):
        findings.append({"severity": "warn", "code": "max_text_chars",
                         "detail": "max_text_chars hors [1, 10000]"})
    return findings


def audit_tool_registry(tool_names):
    """Aucun outil partage/publication ne doit exister dans le registre."""
    bad = [t for t in tool_names
           if any(m in str(t).lower() for m in FORBIDDEN_MARKERS)]
    return [{"severity": "critical", "code": "forbidden_tool_registered",
             "detail": t} for t in bad]


# ---------- point d'entrée gardé ----------
def guarded_call(tool, arguments=None, *, perms, provided_token,
                 expected_token, client_id="local", limiter=None,
                 journal_path=None, dispatcher=None):
    """Chaîne : validation → jeton fail-closed → rate-limit →
    porte rendu/consent → dispatch. Chaque décision est journalisée
    sans secret. `dispatcher(tool, arguments, perms)` injectable ;
    défaut : shadowx_agent.call_tool (import paresseux, lecture seule).
    """
    arguments = arguments if arguments is not None else {}

    def refuse(err):
        journal(journal_path, tool=tool, decision="deny",
                code=err["error"]["code"], client_id=client_id,
                arguments=arguments if isinstance(arguments, dict) else {})
        return err

    err = validate_call(tool, arguments)
    if err:
        return refuse(err)
    if not verify_token(provided_token, expected_token):
        return refuse(_deny("unauthorized",
                            "jeton Bearer absent/invalide/non configuré"))
    if limiter is not None and not limiter.allow(client_id, tool):
        return refuse(_deny("rate_limited",
                            "limite locale atteinte, réessaie plus tard"))
    err = check_render_gate(tool, arguments, perms or {})
    if err:
        return refuse(err)
    if dispatcher is None:
        from shadowx_agent import call_tool
        dispatcher = lambda t, a, p: call_tool(t, a, p)  # noqa: E731
    out = dispatcher(tool, arguments, perms)
    journal(journal_path, tool=tool,
            decision="allow" if out.get("ok") else "deny",
            code="ok" if out.get("ok")
            else out.get("error", {}).get("code", "internal"),
            client_id=client_id, arguments=arguments)
    return out
