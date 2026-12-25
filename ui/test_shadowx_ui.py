#!/usr/bin/env python3
"""Tests réels de l'UI ShadowX : serveur local éphémère + requêtes HTTP.

Lancement : python3 -m unittest ui.test_shadowx_ui -v   (depuis shadowx-autonome/)
        ou : python3 ui/test_shadowx_ui.py
"""
import base64
import hashlib
import json
import subprocess
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import shadowx_ui  # noqa: E402


class ShadowXUITest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = shadowx_ui.make_server("127.0.0.1", 0)  # port éphémère
        cls.port = cls.server.server_address[1]
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def get(self, path):
        with urllib.request.urlopen(f"http://127.0.0.1:{self.port}{path}",
                                    timeout=30) as r:
            return r.status, r.read()

    def post(self, payload):
        req = urllib.request.Request(
            f"http://127.0.0.1:{self.port}/api/generate",
            data=json.dumps(payload).encode(),
            headers={"Content-Type": "application/json"}, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=180) as r:
                return r.status, json.loads(r.read())
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read())

    def test_page_fr_et_bouton(self):
        code, body = self.get("/")
        self.assertEqual(code, 200)
        html = body.decode()
        self.assertIn("Générer / Réutiliser", html)
        self.assertIn("العربية", html)          # bascule AR présente
        self.assertIn('value="9:16"', html)
        self.assertIn('value="16:9"', html)
        self.assertIn('value="1:1"', html)

    def test_health_stats(self):
        code, body = self.get("/api/health")
        self.assertEqual((code, json.loads(body)["ok"]), (200, True))
        code, body = self.get("/api/stats")
        stats = json.loads(body)
        self.assertEqual(code, 200)
        self.assertGreaterEqual(stats["templates"], 100)

    def test_hit_export_reel(self):
        code, d = self.post({"text": "vidéo collier tennis bijoux cadeau étrennes",
                             "lang": "fr", "format": "9:16"})
        self.assertEqual(code, 200)
        self.assertEqual(d["status"], "hit")
        self.assertTrue(d["hit"])
        self.assertFalse(d["ai_generation"])
        self.assertEqual(d["export"]["width"], 720)
        self.assertEqual(d["export"]["height"], 1280)
        self.assertGreater(d["export"]["duration_s"], 0)
        code, data = self.get(d["download_url"])
        self.assertEqual(code, 200)
        self.assertGreater(len(data), 10_000)
        self.assertEqual(data[4:8], b"ftyp")    # vrai MP4

    def test_hit_16x9_et_reutilisation(self):
        payload = {"text": "plage coucher de soleil nature musique slow",
                   "lang": "ar", "format": "16:9"}
        code, d1 = self.post(payload)
        self.assertEqual(code, 200)
        self.assertEqual(d1["status"], "hit")
        self.assertEqual((d1["export"]["width"], d1["export"]["height"]), (1280, 720))
        code, d2 = self.post(payload)           # même demande = export réutilisé
        self.assertEqual(code, 200)
        self.assertTrue(d2["export_reused"])
        self.assertEqual(d1["download_url"], d2["download_url"])

    def test_miss_honnete_sans_fichier(self):
        code, d = self.post({"text": "zzzz qqqq xxxx inconnue",
                             "lang": "en", "format": "1:1"})
        self.assertEqual(code, 200)
        self.assertEqual(d["status"], "miss")
        self.assertFalse(d["hit"])
        self.assertIsNone(d["download_url"])

    def test_risque_revue_humaine(self):
        code, d = self.post({"text": "vidéo montre Rolex marque boutique prix 99 €",
                             "lang": "fr", "format": "9:16"})
        self.assertEqual(code, 200)
        self.assertEqual(d["status"], "human_review")
        self.assertIsNone(d["download_url"])

    def test_entrees_invalides(self):
        for payload in ({"text": "", "lang": "fr", "format": "9:16"},
                        {"text": "x" * 501, "lang": "fr", "format": "9:16"},
                        {"text": "collier tennis", "lang": "de", "format": "9:16"},
                        {"text": "collier tennis", "lang": "fr", "format": "4:3"}):
            code, _ = self.post(payload)
            self.assertEqual(code, 400, payload)

    def test_telechargement_confine(self):
        for path in ("/download/..%2f..%2fdata%2findex.json",
                     "/download/shadowx-000000000000-9x16.mp4",
                     "/inconnu"):
            with self.assertRaises(urllib.error.HTTPError) as ctx:
                self.get(path)
            self.assertEqual(ctx.exception.code, 404, path)

    def test_host_non_local_refuse(self):
        with self.assertRaises(SystemExit):
            shadowx_ui.make_server("0.0.0.0", 0)

    # --- Personnalisation logo / prix / photo -----------------------------
    @staticmethod
    def _image_b64(lavfi, suffix=".png"):
        with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as fh:
            path = Path(fh.name)
        try:
            subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi",
                            "-i", lavfi, "-frames:v", "1", str(path)],
                           check=True, capture_output=True, timeout=60)
            data = path.read_bytes()
        finally:
            path.unlink(missing_ok=True)
        return data, base64.b64encode(data).decode()

    @classmethod
    def _perso_assets(cls):
        # Logo RGBA 600×200 (fond semi-transparent + bloc doré), photo 800×800.
        logo_data, logo_b64 = cls._image_b64(
            "color=c=0x7c2d4e@0.85:s=600x200,format=rgba,"
            "drawbox=x=20:y=20:w=120:h=160:color=0xffd700@1:t=fill")
        photo_data, photo_b64 = cls._image_b64(
            "gradients=s=800x800:c0=0x2a2145:c1=0xffd700:nb_colors=2")
        return ({"name": "logo.png", "data_base64": logo_b64},
                {"name": "produit.png", "data_base64": photo_b64},
                logo_data, photo_data)

    def test_page_champs_perso(self):
        _, body = self.get("/")
        html = body.decode()
        for marker in ('id="price"', 'id="logo"', 'id="photo"', 'id="rights"',
                       'accept="image/png"', "Personnalisation",
                       "Je détiens les droits"):
            self.assertIn(marker, html)

    def test_perso_hit_reel_manifeste_et_reuse(self):
        logo, photo, logo_data, photo_data = self._perso_assets()
        payload = {"text": "plage coucher de soleil nature musique slow",
                   "lang": "fr", "format": "9:16", "price": "24,99 €",
                   "logo": logo, "photo": photo, "rights_declared": True}
        code, d = self.post(payload)
        self.assertEqual(code, 200, d)
        self.assertEqual(d["status"], "hit")
        p = d["personalization"]
        self.assertEqual((p["logo"], p["photo"], p["price"]),
                         (True, True, "24,99 €"))
        self.assertEqual(p["text_layers_added"], 1)
        self.assertEqual(p["qc_errors"], [])
        self.assertEqual((d["export"]["width"], d["export"]["height"]), (720, 1280))
        code, data = self.get(d["download_url"])
        self.assertEqual(code, 200)
        self.assertEqual(data[4:8], b"ftyp")
        code, mdata = self.get(p["manifest_url"])
        self.assertEqual(code, 200)
        manifest = json.loads(mdata)
        self.assertEqual(manifest["schema"], "shadowx-perso-manifest-v1")
        self.assertEqual(manifest["price"], "24,99 €")
        hashes = {a["kind"]: a["sha256"] for a in manifest["assets"]}
        self.assertEqual(hashes["logo"], hashlib.sha256(logo_data).hexdigest())
        self.assertEqual(hashes["photo"], hashlib.sha256(photo_data).hexdigest())
        self.assertTrue(all(a["rights_declared"] for a in manifest["assets"]))
        code, d2 = self.post(payload)           # déterministe : réutilisé
        self.assertEqual(code, 200)
        self.assertTrue(d2["export_reused"])
        self.assertEqual(d2["download_url"], d["download_url"])

    def test_perso_rejets_400(self):
        logo, photo, _, _ = self._perso_assets()
        base = {"text": "plage coucher de soleil nature musique slow",
                "lang": "fr", "format": "9:16"}
        jpeg = base64.b64encode(b"\xff\xd8\xff" + b"\x00" * 200).decode()
        corrupt_png = base64.b64encode(
            b"\x89PNG\r\n\x1a\n" + b"garbage" * 50).decode()
        cases = [
            {**base, "price": "24 € terrasse"},                    # prix + lieu
            {**base, "price": "gratuit"},                          # texte libre
            {**base, "price": "0 €"},                              # prix nul
            {**base, "logo": {"name": "l.jpg", "data_base64": jpeg},
             "rights_declared": True},                             # logo non PNG
            {**base, "logo": {"name": "l.png", "data_base64": corrupt_png},
             "rights_declared": True},                             # PNG corrompu
            {**base, "logo": logo, "photo": photo},                # droits absents
            {**base, "photo": {"name": "p.png", "data_base64": "!!!"},
             "rights_declared": True},                             # base64 invalide
        ]
        for payload in cases:
            code, d = self.post(payload)
            self.assertEqual(code, 400, (payload.get("price"), d))
            self.assertIn("error", d)

    def test_perso_prix_sans_produit_bloque_qc(self):
        # Template nature + prix sans photo produit = prix non synchronisé.
        code, d = self.post({"text": "plage coucher de soleil nature musique slow",
                             "lang": "fr", "format": "9:16", "price": "24,99 €"})
        self.assertEqual(code, 200)
        self.assertEqual(d["status"], "qc_blocked")
        self.assertIsNone(d["download_url"])
        self.assertTrue(d["qc_errors"])

    def test_perso_layout_zones_sures(self):
        perso = {"price": "24,99 €", "logo": {"width": 600, "height": 200},
                 "photo": {"width": 800, "height": 800}}
        for fmt in shadowx_ui.FORMATS:
            boxes = shadowx_ui.layout_perso(fmt, perso)
            safe = boxes["safe"]
            for kind in ("logo", "photo", "price"):
                b = boxes[kind]
                self.assertGreaterEqual(b["x"], safe["margin_l"], (fmt, kind))
                self.assertLessEqual(b["x"] + b["w"],
                                     safe["width"] - safe["margin_r"], (fmt, kind))
                self.assertGreaterEqual(b["y"], safe["margin_top"], (fmt, kind))
                self.assertLessEqual(
                    b["y"] + b["h"], safe["height"] - safe["bottom_reserved"],
                    (fmt, kind))
            self.assertEqual(
                shadowx_ui.qc_perso(perso, boxes,
                                    {"category": "variante-cache",
                                     "tags": {"scene": "plage"}}), [])

    def test_parse_price(self):
        self.assertEqual(shadowx_ui.parse_price("24.99"), "24,99 €")
        self.assertEqual(shadowx_ui.parse_price("49 DH"), "49 DH")
        self.assertIsNone(shadowx_ui.parse_price(""))
        with self.assertRaises(shadowx_ui.PersoError):
            shadowx_ui.parse_price("24,99 € livraison offerte")

    # --- Mode Boutique PRO v3 (vague 5) ----------------------------------
    def test_page_mode_pro(self):
        _, body = self.get("/")
        html = body.decode()
        for marker in ('id="mode"', 'value="boutique-pro-v3"',
                       'id="pro-theme"', 'value="ivoire-prune"',
                       'value="noir-or"', 'value="sauge-atelier"',
                       'value="terracotta-sable"', 'id="pro-metier"',
                       'value="boutique_ecommerce"', 'id="qc-line"',
                       "QC visuel ≥ 70"):
            self.assertIn(marker, html)
        code, body = self.get("/api/stats")
        pro = json.loads(body)["pro"]
        self.assertEqual(pro["themes"], list(shadowx_ui.PRO_THEMES))
        self.assertEqual(pro["qc_min"], 70)

    def test_pro_rejets_400(self):
        base = {"mode": "boutique-pro-v3", "theme": "ivoire-prune",
                "voice": "cache", "photos": []}
        cases = [
            {**base, "theme": "inconnu"},
            {**base, "metier": "cafe_restaurant"},   # pas niveau pro
            {**base, "brand": "Autre Marque"},       # voix cache incohérente
            {**base, "price": "999 DH"},             # idem prix
            {**base, "url": "pas une url"},
            {**base, "url": "https://x.example/a?b=1"},
            {**base, "voice": "robot"},
            {**base, "photos": [{"name": "p.png", "data_base64": "!!!"}]},
            {"mode": "mode-inconnu"},
        ]
        for payload in cases:
            code, d = self.post(payload)
            self.assertEqual(code, 400, (payload, d))
            self.assertIn("error", d)

    def _seed_pro(self, tmp, key, score, verdict, blocking):
        out_dir = Path(tmp) / f"pro-{key}"
        out_dir.mkdir(parents=True)
        (out_dir / "metier-boutique_ecommerce-fr-9x16-v3.mp4") \
            .write_bytes(b"\x00\x00\x00\x18ftypmp42" + b"\x00" * 100)
        manifest = {"assets": [], "verdict": {"ok": True},
                    "verdict_commercial": {"ok": False,
                                           "problems": ["démo"]}}
        (out_dir / "manifeste-v3.json").write_text(
            json.dumps(manifest), encoding="utf-8")
        report = {"theme": "noir-or", "voice_mode": "cache",
                  "qc_visuel": {"score": score, "verdict": verdict,
                                "livrable": verdict == "pro" and not blocking,
                                "blocking": blocking, "warnings": []}}
        (out_dir / "rapport-qc-v3.json").write_text(
            json.dumps(report), encoding="utf-8")
        return out_dir, manifest

    def test_pro_porte_qc_bloque_sous_70(self):
        # Score < 70 : avertissement bloquant, aucun téléchargement
        # vidéo, manifeste inchangé téléchargeable quand même.
        with tempfile.TemporaryDirectory() as tmp:
            old = shadowx_ui.EXPORTS
            shadowx_ui.EXPORTS = Path(tmp)
            try:
                out_dir, manifest = self._seed_pro(
                    tmp, "aaaaaaaaaaaa", 55.0, "basique_bloque",
                    ["mouvement absent"])
                d = shadowx_ui._pro_result("aaaaaaaaaaaa", out_dir,
                                           False, 0.1, [])
                self.assertEqual(d["status"], "qc_blocked_pro")
                self.assertFalse(d["livrable"])
                self.assertIsNone(d["download_url"])
                self.assertIn("LIVRAISON BLOQUÉE", d["message"])
                self.assertFalse(
                    (Path(tmp) / "shadowx-pro-aaaaaaaaaaaa.mp4").exists())
                flat = Path(tmp) / "shadowx-pro-aaaaaaaaaaaa.manifest.json"
                self.assertEqual(flat.read_bytes(),
                                 (out_dir / "manifeste-v3.json").read_bytes())
                self.assertEqual(json.loads(flat.read_text()), manifest)
            finally:
                shadowx_ui.EXPORTS = old

    def test_pro_porte_qc_livre_a_70_et_plus(self):
        with tempfile.TemporaryDirectory() as tmp:
            old = shadowx_ui.EXPORTS
            shadowx_ui.EXPORTS = Path(tmp)
            try:
                out_dir, _ = self._seed_pro(tmp, "bbbbbbbbbbbb", 88.5,
                                            "pro", [])
                d = shadowx_ui._pro_result("bbbbbbbbbbbb", out_dir,
                                           True, 0.01, [])
                self.assertEqual(d["status"], "pro_hit")
                self.assertTrue(d["livrable"])
                self.assertEqual(d["qc_score"], 88.5)
                self.assertTrue(
                    (Path(tmp) / "shadowx-pro-bbbbbbbbbbbb.mp4").is_file())
                # score >= 70 mais bloqueur présent = toujours bloqué
                out_dir2, _ = self._seed_pro(tmp, "cccccccccccc", 86.9,
                                             "a_corriger", ["contraste"])
                d2 = shadowx_ui._pro_result("cccccccccccc", out_dir2,
                                            False, 0.1, [])
                self.assertEqual(d2["status"], "qc_blocked_pro")
                self.assertIsNone(d2["download_url"])
            finally:
                shadowx_ui.EXPORTS = old


if __name__ == "__main__":
    unittest.main(verbosity=2)
