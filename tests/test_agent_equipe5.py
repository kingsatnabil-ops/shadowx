#!/usr/bin/env python3
"""Tests axe 5 — garde sécurité accès agent. Aucun réseau, aucun secret
réel : jeton synthétique en mémoire, dispatch factice sauf 1 lecture
réelle (capabilities, locale). Lancement :
    python3 -m unittest test_agent_equipe5 -v
"""
import json
import os
import stat
import tempfile
import unittest
from pathlib import Path

from shadowx_agent_equipe5 import (
    RateLimiter, audit_permissions, audit_tool_registry, guarded_call,
    validate_relative_path, verify_token,
)

TOKEN = "jeton-synthetique-de-test-0000"  # factice, jamais un vrai secret
PERMS_READ = {"allow_read": True, "allow_qc": True, "allow_render": False,
              "allow_voice_network": False, "allow_share": False,
              "max_text_chars": 2000}
PERMS_RENDER = dict(PERMS_READ, allow_render=True)


class FakeDispatch:
    def __init__(self):
        self.calls = []

    def __call__(self, tool, arguments, perms):
        self.calls.append(tool)
        return {"ok": True, "tool": tool}


def call(tool, args=None, perms=PERMS_READ, provided=TOKEN, expected=TOKEN,
         dispatch=None, **kw):
    return guarded_call(tool, args or {}, perms=perms,
                        provided_token=provided, expected_token=expected,
                        dispatcher=dispatch or FakeDispatch(), **kw)


class TestTokenFailClosed(unittest.TestCase):
    def test_sans_jeton_fourni_refuse(self):
        d = FakeDispatch()
        out = call("shadowx_capabilities", provided=None, dispatch=d)
        self.assertEqual(out["error"]["code"], "unauthorized")
        self.assertEqual(d.calls, [])  # jamais dispatché

    def test_jeton_vide_refuse(self):
        self.assertFalse(verify_token("", TOKEN))

    def test_mauvais_jeton_refuse(self):
        out = call("shadowx_capabilities", provided="mauvais")
        self.assertEqual(out["error"]["code"], "unauthorized")

    def test_aucun_jeton_configure_refuse_tout(self):
        # Différence clé vs shadowx_api.py actuel (autorise si absent)
        for expected in (None, ""):
            out = call("shadowx_capabilities", expected=expected)
            self.assertEqual(out["error"]["code"], "unauthorized")

    def test_bon_jeton_brut_et_bearer_acceptes(self):
        self.assertTrue(verify_token(TOKEN, TOKEN))
        self.assertTrue(verify_token(f"Bearer {TOKEN}", TOKEN))
        self.assertFalse(verify_token(f"Bearer {TOKEN}x", TOKEN))


class TestLectureAcceptee(unittest.TestCase):
    def test_lecture_avec_jeton_ok(self):
        out = call("shadowx_search", {"query": "bijou tennis"})
        self.assertTrue(out["ok"])

    def test_capabilities_reelle_locale(self):
        # Vrai dispatch shadowx_agent, lecture seule, aucun réseau
        out = guarded_call("shadowx_capabilities", {}, perms=PERMS_READ,
                           provided_token=TOKEN, expected_token=TOKEN)
        self.assertTrue(out["ok"])
        self.assertIsNone(out["publish_tool"])
        self.assertFalse(out["permissions"]["allow_share"])


class TestPartagePublication(unittest.TestCase):
    def test_outils_partage_publication_refuses(self):
        for tool in ("shadowx_share", "shadowx_publish", "share_cache",
                     "post_video", "upload_clip", "shadowx_send"):
            out = call(tool)
            self.assertEqual(out["error"]["code"], "forbidden_tool", tool)

    def test_outil_inconnu_refuse(self):
        out = call("shadowx_inexistant")
        self.assertEqual(out["error"]["code"], "unknown_tool")

    def test_registre_actuel_sans_outil_interdit(self):
        from shadowx_agent import TOOLS
        self.assertEqual(audit_tool_registry([t["name"] for t in TOOLS]), [])


class TestTraversees(unittest.TestCase):
    def test_chemins_refuses(self):
        for bad in ("../secret.txt", "a/../../etc/passwd", "/etc/passwd",
                    "~/id_rsa", "file:///etc/passwd", "C:\\Windows\\x",
                    "..\\secret", "a/\x00b"):
            self.assertIsNotNone(validate_relative_path(bad), bad)

    def test_chemin_interne_accepte(self):
        self.assertIsNone(validate_relative_path("assets/photo.jpg"))

    def test_symlink_sortant_refuse(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "root"; root.mkdir()
            outside = Path(td) / "outside"; outside.mkdir()
            (root / "lien").symlink_to(outside, target_is_directory=True)
            self.assertIsNotNone(
                validate_relative_path("lien/evil.txt", root=root))
            (root / "ok.txt").write_text("x")
            self.assertIsNone(validate_relative_path("ok.txt", root=root))

    def test_traversee_dans_arguments_refusee_sans_dispatch(self):
        d = FakeDispatch()
        out = call("shadowx_request",
                   {"text": "pub", "fields": {"photo": "../secret.jpg"}},
                   dispatch=d)
        self.assertEqual(out["error"]["code"], "invalid_path")
        self.assertEqual(d.calls, [])


class TestConsentementRendu(unittest.TestCase):
    def test_rendu_sans_consent_refuse(self):
        out = call("shadowx_render_style", {"style_id": "action"},
                   perms=PERMS_RENDER)
        self.assertEqual(out["error"]["code"], "consent_required")

    def test_consent_chaine_false_refuse(self):
        # bool("false") == True dans le dispatch actuel : corrigé ici
        for fake in ("false", "true", 1, "oui"):
            out = call("shadowx_render_style",
                       {"style_id": "action", "consent": fake},
                       perms=PERMS_RENDER)
            self.assertEqual(out["error"]["code"], "consent_required", fake)

    def test_consent_vrai_sans_allow_render_refuse(self):
        out = call("shadowx_render_style",
                   {"style_id": "action", "consent": True},
                   perms=PERMS_READ)
        self.assertEqual(out["error"]["code"], "permission_denied")

    def test_rendu_consent_et_optin_acceptes(self):
        out = call("shadowx_render_style",
                   {"style_id": "action", "consent": True},
                   perms=PERMS_RENDER)
        self.assertTrue(out["ok"])

    def test_request_consent_chaine_refuse_sans_consent_ok(self):
        out = call("shadowx_request", {"text": "pub", "consent": "false"})
        self.assertEqual(out["error"]["code"], "consent_required")
        out = call("shadowx_request", {"text": "pub"})
        self.assertTrue(out["ok"])  # lecture/requête sans rendu

    def test_voix_reseau_sans_optin_refusee(self):
        out = call("shadowx_render_style",
                   {"style_id": "action", "consent": True, "voice": True},
                   perms=PERMS_RENDER)
        self.assertEqual(out["error"]["code"], "permission_denied")


class TestValidationEntrees(unittest.TestCase):
    def test_arguments_non_objet_refuses(self):
        out = guarded_call("shadowx_search", "query", perms=PERMS_READ,
                           provided_token=TOKEN, expected_token=TOKEN,
                           dispatcher=FakeDispatch())
        self.assertEqual(out["error"]["code"], "invalid_input")

    def test_chaine_trop_longue_et_controle_refuses(self):
        out = call("shadowx_search", {"query": "x" * 4001})
        self.assertEqual(out["error"]["code"], "invalid_input")
        out = call("shadowx_search", {"query": "a\x07b"})
        self.assertEqual(out["error"]["code"], "invalid_input")


class TestRateLimit(unittest.TestCase):
    def test_limite_puis_reouverture_fenetre(self):
        now = [1000.0]
        limiter = RateLimiter(limits={"read": (3, 60.0), "qc": (2, 60.0),
                                      "render": (1, 60.0)},
                              clock=lambda: now[0])
        for _ in range(3):
            self.assertTrue(call("shadowx_stats", limiter=limiter)["ok"])
        out = call("shadowx_stats", limiter=limiter)
        self.assertEqual(out["error"]["code"], "rate_limited")
        # autre client non affecté, autre catégorie non affectée
        self.assertTrue(call("shadowx_stats", limiter=limiter,
                             client_id="autre")["ok"])
        self.assertTrue(call("shadowx_qc_plan", {"plan": {}},
                             limiter=limiter)["ok"])
        now[0] += 61.0  # fenêtre écoulée
        self.assertTrue(call("shadowx_stats", limiter=limiter)["ok"])


class TestJournalSansSecrets(unittest.TestCase):
    def test_journal_ne_contient_ni_jeton_ni_contenu(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "acces.jsonl"
            secret_text = "texte-prive-a-ne-pas-journaliser"
            call("shadowx_search", {"query": secret_text},
                 journal_path=path, client_id="client-test")
            call("shadowx_capabilities", provided="mauvais",
                 journal_path=path, client_id="client-test")
            raw = path.read_text(encoding="utf-8")
            self.assertNotIn(TOKEN, raw)
            self.assertNotIn(secret_text, raw)
            self.assertNotIn("client-test", raw)  # empreinte seulement
            lines = [json.loads(l) for l in raw.splitlines()]
            self.assertEqual([l["decision"] for l in lines],
                             ["allow", "deny"])
            self.assertEqual(lines[0]["arg_keys"], ["query"])
            self.assertEqual(lines[0]["arg_str_lens"]["query"],
                             len(secret_text))
            self.assertEqual(stat.S_IMODE(os.stat(path).st_mode), 0o600)


class TestAuditPermissions(unittest.TestCase):
    def test_defauts_restrictifs_sans_constat(self):
        self.assertEqual(audit_permissions(PERMS_READ), [])

    def test_share_et_non_booleen_critiques(self):
        findings = audit_permissions(
            dict(PERMS_READ, allow_share=True, allow_render="oui"))
        codes = {f["code"] for f in findings}
        self.assertIn("share_enabled", codes)
        self.assertIn("non_bool", codes)
        self.assertTrue(all(f["severity"] == "critical"
                            for f in findings))

    def test_render_voix_cle_inconnue_et_max_text(self):
        findings = audit_permissions(
            dict(PERMS_READ, allow_render=True, allow_voice_network=True,
                 cle_surprise=True, max_text_chars=999999))
        self.assertEqual({f["code"] for f in findings},
                         {"render_enabled", "voice_network",
                          "unknown_key", "max_text_chars"})


if __name__ == "__main__":
    unittest.main()
