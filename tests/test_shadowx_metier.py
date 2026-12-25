"""Tests ShadowX métier : templates 5 métiers FR/AR, QC bloquant,
manifeste droits, auto-learn, et e2e demande->recherche->storyboard->
QC->rendu->hit (voix factice locale, aucun réseau, aucun paiement)."""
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
import copy, json, subprocess, sys, tempfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))
from shadowx_metier import (VERTICALS, normalize_request, parse_request,
                            search_templates, build_storyboard, build_plan,
                            build_scenes, build_manifest, run_e2e,
                            write_templates)
from shadowx_qc import qc_plan, PRICE_RE

def _boutique_photos():
    import tempfile
    from PIL import Image
    td = tempfile.mkdtemp()
    paths = []
    for i in range(4):
        p = Path(td) / f"produit-{i}.jpg"
        Image.new("RGB", (600, 600), (40 + i * 50, 30, 60)).save(p)
        paths.append(str(p))
    return paths

def test_5_metiers_fr_ar_qc_ok():
    assert set(VERTICALS) == {"cafe_restaurant", "boutique_ecommerce",
                              "immobilier", "salon_beaute", "artisan"}
    for vid in VERTICALS:
        for lang in ("fr", "ar"):
            if vid == "boutique_ecommerce" and lang == "ar":
                continue  # boutique v2 FR d'abord (photo réelle obligatoire)
            extra = ({"product_photos": _boutique_photos()}
                     if vid == "boutique_ecommerce" else {})
            req = normalize_request({"vertical": vid, "lang": lang, **extra})
            sb = build_storyboard(req)          # QC + auto-learn inclus
            assert sb["qc_errors"] == []
            assert len(sb["scenes"]) == (8 if vid == "boutique_ecommerce" else 5)
            if vid == "boutique_ecommerce":
                # v2 : prix scène prix + fin complète, fin >= 4 s lisible
                end = sb["scenes"][-1]
                assert end["dur"] >= 4.0 and req["brand"] in end["text"]
                assert PRICE_RE.search(end["text"])
                continue
            # prix uniquement sur la scène produit (index 2)
            for i, s in enumerate(sb["scenes"]):
                has_price = bool(PRICE_RE.search(s["text"] + s["voice"]))
                assert has_price == (i == 2), (vid, lang, i, s)
                assert len(s["text"]) <= 48 and s["layer"] == "caption"
            end = sb["scenes"][-1]              # fin marque + CTA seule
            assert end["dur"] >= 3.5 and req["brand"] in end["text"]
            assert req["cta"] in end["text"] and not PRICE_RE.search(end["text"])
            st = sb["plan"]["styles"][0]        # zones sûres
            assert st["margin_v"] >= 320 and st["margin_r"] >= 140

def test_templates_json_ecrits():
    paths = write_templates()
    assert len(paths) == 5
    for p in paths:
        doc = json.loads(Path(p).read_text(encoding="utf-8"))
        assert set(doc["scenes"]) == {"fr", "ar"}
        assert all(len(doc["scenes"][l]) == 5 for l in ("fr", "ar"))

def test_demande_libre_fr_ar():
    r = parse_request("pub pour mon café, café crème 30 DH")
    assert r["vertical"] == "cafe_restaurant" and r["lang"] == "fr"
    assert r["price"] == "30 DH" and r["price_source"] == "demande"
    r = parse_request("إعلان لصالون تجميل، عناية بالبشرة 199 درهم")
    assert r["vertical"] == "salon_beaute" and r["lang"] == "ar"
    assert "199" in r["price"]
    r = parse_request("vidéo immobilier appartement à vendre")
    assert r["vertical"] == "immobilier" and r["price_source"] == "defaut-demo"

def test_recherche_cache_pertinente():
    assert search_templates("cafe_restaurant")[0]["category"] == "restaurant"
    assert search_templates("immobilier")[0]["category"] == "immobilier"
    assert search_templates("boutique_ecommerce")[0]["category"] == "e-commerce"
    assert search_templates("salon_beaute")[0]["id"] == "services-salon-coiffure"

def test_qc_bloque_les_defauts():
    # slot photo vide boutique = bloqué (v2)
    try:
        build_storyboard(normalize_request(
            {"vertical": "boutique_ecommerce", "lang": "fr"}))
        raise AssertionError("slot vide non bloqué")
    except ValueError as e:
        assert "slot photo produit VIDE" in str(e)
    req = normalize_request({"vertical": "cafe_restaurant", "lang": "fr"})
    plan = build_storyboard(req)["plan"]
    def bad(mut):
        p = copy.deepcopy(plan); mut(p); return qc_plan(p)
    # 2 couches de texte simultanées
    assert bad(lambda p: p.update(extra_text_events=[
        {"start": 0.5, "dur": 2, "layer": "word", "text": "mot"}]))
    # prix déplacé hors scène produit
    assert bad(lambda p: p["scenes"][0].update(text="Terrasse — 25 DH", visual_tags=["terrasse"]))
    # zone sûre violée
    assert bad(lambda p: p["styles"][0].update(margin_v=100))
    # fin sans marque / trop courte
    assert bad(lambda p: p["scenes"][-1].update(text="Merci", voice="Merci."))
    assert bad(lambda p: p["scenes"][-1].update(dur=2.0))
    # auto-learn : forêt hors sujet café déjà apprise = bloquante
    req2 = normalize_request({"vertical": "cafe_restaurant", "lang": "fr"})
    p2 = build_storyboard(req2)["plan"]
    p2["scenes"][1]["visual_tags"] = ["foret", "cafe"]
    errs = qc_plan(p2)
    assert any("appris" in e for e in errs), errs

def test_manifeste_droits_bloquant():
    req = normalize_request({"vertical": "artisan", "lang": "fr",
                             "usage": "commercial"})
    m = build_manifest(req, voice_provider="edge-tts")
    assert not m["verdict"]["allowed"]          # voix inconnue = bloqué
    assert any("voix-off" in p for p in m["verdict"]["problems"])
    m = build_manifest(req, voice_provider="propre")
    assert m["verdict"]["allowed"], m["verdict"]
    req["usage"] = "demo-interne"
    assert build_manifest(req, "edge-tts")["verdict"]["allowed"]

def _fake_voice(text, lang, path):
    """Voix factice locale (sinus) : teste le pipeline sans réseau."""
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i",
                    "sine=frequency=440:sample_rate=48000:duration=1.2",
                    "-af", "volume=0.4", str(path)], check=True)
    return 1.2

def test_e2e_demande_rendu_hit():
    with tempfile.TemporaryDirectory() as td:
        rep = run_e2e({"vertical": "boutique_ecommerce", "lang": "fr",
                       "demande": "pub boutique en ligne, sac en cuir 349 DH",
                       "product_photos": _boutique_photos()}, td,
                      voice_fn=_fake_voice, size=(540, 960),
                      min_dur=[1.6, 1.4, 1.4, 1.4, 2.0, 1.6, 2.2, 4.2])
        f = rep["first"]
        assert f["storyboard"]["qc_errors"] == []
        assert f["manifest"]["verdict"]["allowed"]
        assert f["cache"]["status"] in ("miss->stored", "hit")
        v = f["verification"]
        assert (v["width"], v["height"]) == (540, 960)
        assert v["ecart_av_s"] <= 0.10 and not v["silence_2s"]
        assert len(v["frames"]) == 8
        assert rep["second_cache"]["status"] == "hit"
        assert Path(td, "rapport-e2e.json").exists()
        assert Path(td, "manifeste-v2.json").exists()

if __name__ == "__main__":
    for n, fn in list(globals().items()):
        if n.startswith("test_"):
            fn(); print("OK", n)
