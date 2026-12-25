"""Tests ShadowX Photo : QC bloquant, détourage studio (anse fermée incluse),
refus propre en lifestyle, étalonnage harmonisé, cartes/badge, séquence.
Images synthétiques uniquement, aucun réseau, rendu miniature."""
# CI / clone propre : dépendance(s) optionnelle(s) absente(s) -> suite
# skippée proprement par unittest discover, au lieu d'un échec d'import.
# Avec Pillow/numpy installés (local), tous les tests tournent comme avant.
import unittest as _unittest
try:
    import numpy  # noqa: F401
    import PIL  # noqa: F401
except ImportError as _e:
    raise _unittest.SkipTest(
        f"dépendance optionnelle absente: {_e.name} "
        "(pip install Pillow numpy)")
import subprocess, sys, tempfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
import shadowx_photo as P


def _studio_photo(td, name="studio.jpg", body=(30, 28, 30), bg=(237, 236, 237)):
    """Produit sombre + anse fermée sur fond uni (cas du sac)."""
    im = Image.new("RGB", (800, 800), bg)
    d = ImageDraw.Draw(im)
    d.arc([250, 90, 550, 470], 180, 360, fill=(20, 20, 20), width=14)
    d.line([250, 280, 250, 470], fill=(20, 20, 20), width=14)
    d.line([550, 280, 550, 470], fill=(20, 20, 20), width=14)
    d.rounded_rectangle([170, 440, 630, 700], 60, fill=body)
    for x in range(190, 620, 26):                      # grain = texture
        for y in range(460, 690, 26):
            d.point((x, y), fill=tuple(min(255, c + 46) for c in body))
    p = Path(td) / name
    im.save(p, quality=92)
    return str(p)


def _lifestyle_photo(td, name="life.jpg"):
    a = np.zeros((800, 800, 3), dtype=np.uint8)
    a[:, :, 0] = np.linspace(90, 210, 800)[None, :]
    a[:, :, 1] = np.linspace(70, 170, 800)[:, None]
    a[:, :, 2] = 120
    im = Image.fromarray(a)
    ImageDraw.Draw(im).rounded_rectangle([220, 380, 580, 660], 50,
                                         fill=(235, 225, 210))
    p = Path(td) / name
    im.save(p, quality=92)
    return str(p)


def test_qc_rejette_petite_et_floue():
    with tempfile.TemporaryDirectory() as td:
        small = Path(td) / "small.jpg"
        Image.new("RGB", (300, 300), (200, 200, 200)).save(small)
        m = P.analyze_photo(small)
        assert not m["ok"] and any("trop petite" in e for e in m["errors"])
        blur = Path(td) / "blur.jpg"
        Image.open(_studio_photo(td)).filter(
            ImageFilter.GaussianBlur(4)).save(blur)
        m = P.analyze_photo(blur)
        assert not m["ok"] and any("floue" in e for e in m["errors"])
        assert not P.analyze_photo(Path(td) / "absente.jpg")["ok"]


def test_qc_lot_signale_fonds_incoherents():
    with tempfile.TemporaryDirectory() as td:
        rep = P.check_photo_set([_studio_photo(td), _lifestyle_photo(td)])
        assert rep["ok"]                       # pas bloquant, mais signalé
        assert any("incohérents" in w for w in rep["warnings"])
        assert rep["photos"][0]["studio"] and not rep["photos"][1]["studio"]


def test_detourage_studio_anse_fermee_sans_halo():
    with tempfile.TemporaryDirectory() as td:
        path = _studio_photo(td)
        meta = P.analyze_photo(path)
        cut, info = P.detourage(P.prepare(path, meta), meta)
        assert cut is not None and info["bg_removed_pct"] > 55
        alpha = np.asarray(cut.split()[3])
        # intérieur de l'anse : transparent (fond enfermé retiré)
        cy, cx = alpha.shape[0] // 3, alpha.shape[1] // 2
        assert alpha[cy, cx] < 24
        # corps du produit : opaque
        assert alpha[int(alpha.shape[0] * 0.85), cx] > 230


def test_detourage_refuse_lifestyle_carte_premium():
    with tempfile.TemporaryDirectory() as td:
        path = _lifestyle_photo(td)
        meta = P.analyze_photo(path)
        cut, info = P.detourage(P.prepare(path, meta), meta)
        assert cut is None and "non uni" in info["reason"]
        card = P.rounded_card(P.prepare(path, meta), 600, 800)
        assert card.size == (690, 890)         # + marge d'ombre
        assert card.split()[3].getpixel((2, 2)) == 0   # coin transparent


def test_etalonnage_reduit_ecart_exposition():
    with tempfile.TemporaryDirectory() as td:
        sombre = _studio_photo(td, "sombre.jpg", bg=(205, 200, 198))
        claire = _studio_photo(td, "claire.jpg", bg=(244, 243, 244))
        rep = P.check_photo_set([sombre, claire])
        apres = []
        for path, meta in zip([sombre, claire], rep["photos"]):
            a = np.asarray(P.prepare(path, meta)).astype(float)
            apres.append(float(np.percentile(a.mean(axis=2), 95)))
        assert abs(apres[0] - apres[1]) < rep["p95_spread_before"] / 2


def test_badge_et_fond_studio():
    badge = P.price_badge("349 DH")
    assert badge.width > 200 and badge.split()[3].getextrema()[1] == 255
    bg = P.studio_background(540, 960)
    assert bg.size == (540, 960)
    # vignettage : coin plus sombre que le centre
    assert sum(bg.getpixel((4, 4))) < sum(bg.getpixel((270, 400)))


def test_sequence_rend_mp4_et_rejette_photo_floue():
    with tempfile.TemporaryDirectory() as td:
        out = Path(td) / "demo.mp4"
        res = P.render_sequence([
            {"type": "hero", "photo": _studio_photo(td), "dur": 1.0,
             "title": "Sac", "badge": "349 DH"},
            {"type": "card", "photo": _lifestyle_photo(td), "dur": 1.0,
             "title": "Porté"},
            {"type": "macro", "photo": _studio_photo(td, "m.jpg"), "dur": 1.0,
             "title": "Détail", "focus": (0.5, 0.7)},
        ], out, size=(270, 480), fps=10)
        assert res["dur"] == 3.0 and res["frames"] == 30
        assert [s["type"] for s in res["scenes"]] == ["hero", "card", "macro"]
        probe = subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries", "stream=width,height",
             "-of", "csv=p=0", str(out)], capture_output=True, text=True)
        assert "270,480" in probe.stdout
        blur = Path(td) / "blur.jpg"
        Image.open(_studio_photo(td, "b.jpg")).filter(
            ImageFilter.GaussianBlur(4)).save(blur)
        try:
            P.render_sequence([{"type": "hero", "photo": str(blur), "dur": 1}],
                              Path(td) / "x.mp4", size=(270, 480), fps=10)
            raise AssertionError("photo floue non rejetée")
        except ValueError as e:
            assert "QC" in str(e)


if __name__ == "__main__":
    for name, fn in sorted(list(globals().items())):
        if name.startswith("test_"):
            fn()
            print("OK", name)
    print("tous les tests photo passent")
