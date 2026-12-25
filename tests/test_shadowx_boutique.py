"""Tests ShadowX Boutique v2 : manques ChatGPT test boutique 4/10
(photo réelle obligatoire, vues, fiche, URL/QR/CTA, infos, logo/charte,
animation minimale, typo sans blocs noirs, fin complète) = QC bloquant
+ règles auto-learn, e2e rendu -> hit (voix factice, aucun réseau)."""
# CI / clone propre : dépendance(s) optionnelle(s) absente(s) -> suite
# skippée proprement par unittest discover, au lieu d'un échec d'import.
# Avec Pillow/numpy installés (local), tous les tests tournent comme avant.
import unittest as _unittest
try:
    import PIL  # noqa: F401
except ImportError as _e:
    raise _unittest.SkipTest(
        f"dépendance optionnelle absente: {_e.name} "
        "(pip install Pillow numpy)")
import copy, subprocess, sys, tempfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))
from PIL import Image
import shadowx_boutique as B
from shadowx_qc import qc_plan


def _photos(td, n=4):
    paths = []
    for i in range(n):
        p = Path(td) / f"produit-{i}.jpg"
        Image.new("RGB", (600, 600), (40 + i * 50, 30, 60)).save(p)
        paths.append(str(p))
    return paths


def _req(td):
    return {"vertical": "boutique_ecommerce", "lang": "fr",
            "product_photos": _photos(td)}


def test_slot_vide_bloque():
    for req in ({}, {"product_photos": []}):
        try:
            B.build_storyboard(req)
            raise AssertionError("slot vide non bloqué")
        except ValueError as e:
            assert "slot photo produit VIDE" in str(e)
            assert "appris" in str(e)      # règle auto-learn aussi


def test_storyboard_complet_qc_ok():
    with tempfile.TemporaryDirectory() as td:
        sb = B.build_storyboard(_req(td))
        assert sb["qc_errors"] == [] and len(sb["scenes"]) == 8
        roles = [s["role"] for s in sb["scenes"]]
        assert roles.count("vues") == 3 and "fiche" in roles
        assert "infos" in roles and sb["scenes"][-1]["dur"] >= 4.0
        c = sb["plan"]["commerce"]
        assert len(c["product_photos"]) == 4 and len(c["specs"]) >= 3
        assert c["qr"]["payload"] == c["url"]
        assert c["animation"]["zoom_pct"] == 0
        assert c["typography"]["black_blocks"] is False


def test_qc_bloque_chaque_manque():
    with tempfile.TemporaryDirectory() as td:
        plan = B.build_storyboard(_req(td))["plan"]
        def bad(mut):
            p = copy.deepcopy(plan); mut(p); return qc_plan(p)
        assert bad(lambda p: p["commerce"].update(product_photos=[]))
        assert bad(lambda p: p["commerce"].update(
            product_photos=p["commerce"]["product_photos"][:1]))
        assert bad(lambda p: p["commerce"].update(specs=["x"]))
        assert bad(lambda p: p["commerce"].update(url="", qr={}))
        assert bad(lambda p: p["commerce"].update(
            qr={"present": True, "payload": "https://autre.example"}))
        assert bad(lambda p: p["commerce"].update(delivery=""))
        assert bad(lambda p: p["commerce"].update(payment=""))
        assert bad(lambda p: p["commerce"].update(returns=""))
        assert bad(lambda p: p["commerce"].update(contact="06 00 00 00 00"))
        assert bad(lambda p: p["commerce"].update(logo={}))
        assert bad(lambda p: p["commerce"].update(brand_colors=["rouge"]))
        assert bad(lambda p: p["commerce"]["animation"].update(zoom_pct=12))
        assert bad(lambda p: p["commerce"]["typography"].update(
            black_blocks=True, border_style=3))
        assert bad(lambda p: p["scenes"][-1].update(dur=2.0))
        assert bad(lambda p: p["scenes"][-1].update(
            text="Maison Lina\nCommandez en ligne", voice="Commandez."))
        # usage commercial + URL .example de démo = bloqué
        assert bad(lambda p: p.update(usage="commercial"))


def test_manifeste_commercial_bloque():
    with tempfile.TemporaryDirectory() as td:
        req = B.normalize(_req(td))
        assert B.build_manifest(req)["verdict"]["allowed"]   # démo interne
        req["usage"] = "commercial"
        m = B.build_manifest(req)
        assert not m["verdict"]["allowed"]  # droits photo/voix non vérifiés


def _fake_voice(text, lang, path):
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i",
                    "sine=frequency=440:sample_rate=48000:duration=1.2",
                    "-af", "volume=0.4", str(path)], check=True)
    return 1.2


def test_e2e_rendu_hit_qr():
    with tempfile.TemporaryDirectory() as td:
        rep = B.run_e2e(_req(td), Path(td) / "out", voice_fn=_fake_voice,
                        size=(540, 960),
                        min_dur=[1.6, 1.4, 1.4, 1.4, 2.0, 1.6, 2.2, 4.2])
        f = rep["first"]
        assert f["storyboard"]["qc_errors"] == []
        assert rep["second_cache"]["status"] == "hit"
        v = f["verification"]
        assert (v["width"], v["height"]) == (540, 960)
        assert v["ecart_av_s"] <= 0.10 and not v["silence_2s"]
        assert len(v["frames"]) == 8
        assert f["qr"]["payload"] == f["request"]["url"]


if __name__ == "__main__":
    for n, fn in list(globals().items()):
        if n.startswith("test_"):
            fn(); print("OK", n)
