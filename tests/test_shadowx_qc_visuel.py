"""Tests QC visuel frames + templates pro + règles auto-learn anti-basique.

Vidéos synthétiques locales (ffmpeg/PIL, aucun réseau) : diaporama plat
statique type boutique v2 = bloqué « basique » ; vidéo riche en
mouvement = pro ; fondu noir d'ouverture = bloqué. Calibration réelle
25 déc. 2026 : boutique v2 49,7 basique_bloque, café-lumière-v2 83,3
pro, all-skills 90,9 pro (exports/qc-visuel-calibration/).
"""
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
import copy, subprocess, sys, tempfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from shadowx_qc_visuel import analyze, assert_qc_visuel, frame_metrics
from shadowx_qc import qc_plan
from shadowx_learn import load_rules, check_plan_learned
import shadowx_templates_pro as T

FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
W, H, FPS = 360, 640, 15


def _encode(frames, path):
    raw = b"".join(f.tobytes() for f in frames)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo",
                    "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
                    "-i", "-", "-c:v", "libx264", "-crf", "20",
                    "-pix_fmt", "yuv420p", str(path)],
                   input=raw, check=True)


def _static_basique(path):
    """Cartes crème plates statiques, même gabarit (repro boutique v2)."""
    frames = []
    for label in ("Maison Lina", "Coloris creme", "Porte main"):
        im = Image.new("RGB", (W, H), (250, 243, 230))
        d = ImageDraw.Draw(im)
        d.rectangle([60, 110, 300, 350], outline=(176, 141, 32), width=3)
        d.ellipse([140, 170, 220, 250], fill=(46, 26, 51))
        d.text((70, 470), label, font=ImageFont.truetype(FONT, 24),
               fill=(46, 26, 51))
        frames += [np.asarray(im)] * (3 * FPS)
    _encode(frames, path)


def _moving_riche(path):
    """3 scènes colorées en mouvement, palettes/cadrages distincts."""
    palettes = [((0, 90, 110), (240, 140, 40)), ((70, 20, 110), (240, 90, 160)),
                ((10, 100, 60), (60, 160, 240))]
    yy, xx = np.mgrid[0:H, 0:W]
    frames = []
    for si, (c1, c2) in enumerate(palettes):
        base = (xx + yy) / (W + H)
        for f in range(3 * FPS):
            u = (base + f * 0.02 + si * 0.33) % 1.0
            img = np.zeros((H, W, 3), dtype=np.uint8)
            for ch in range(3):
                img[:, :, ch] = (c1[ch] * (1 - u) + c2[ch] * u).astype(np.uint8)
            im = Image.fromarray(img)
            d = ImageDraw.Draw(im)
            cx = 60 + (f * 6) % 240
            d.ellipse([cx, 150 + si * 60, cx + 110, 260 + si * 60],
                      fill=(255, 255, 255))
            d.rectangle([0, 480, W, 545], fill=(20, 20, 30))
            d.text((30, 498), f"Scene {si + 1} produit",
                   font=ImageFont.truetype(FONT, 24), fill=(255, 255, 255))
            frames.append(np.asarray(im))
    _encode(frames, path)


def _storyboard(commerce=False):
    scenes = [{"start": i * 3.0, "dur": 3.0,
               "role": ["hook", "detail", "fin"][i],
               "text": ["Sac en cuir — 349 DH", "Detail matiere",
                        "Maison Lina — 349 DH"][i],
               "voice": "", "layer": "caption",
               "visual_tags": ["produit"]} for i in range(3)]
    plan = {"scenes": scenes,
            "styles": [{"font": "DejaVu Sans", "size": s,
                        "color": "&H00FFFFFF", "outline": 2,
                        "margin_l": 80, "margin_r": 140, "margin_v": 340,
                        "alignment": 2} for s in (54, 84)]}
    if commerce:
        plan["vertical"] = "boutique_ecommerce"
    return {"scenes": scenes, "plan": plan,
            **({"vertical": "boutique_ecommerce"} if commerce else {})}


def test_frame_metrics_flat_vs_riche():
    flat = frame_metrics(np.full((H, W, 3), (250, 243, 230), dtype=np.uint8))
    rng = np.random.default_rng(1)
    riche = frame_metrics(rng.integers(0, 256, (H, W, 3), dtype=np.uint8))
    assert flat["dominant_share"] > 0.9 and flat["entropy"] < 0.5
    assert riche["entropy"] > 4 and riche["lapvar"] > flat["lapvar"]


def test_statique_plat_bloque_basique():
    with tempfile.TemporaryDirectory() as td:
        v = Path(td) / "basique.mp4"
        _static_basique(v)
        rep = analyze(v, _storyboard(commerce=True))
        assert rep["verdict"] == "basique_bloque", rep
        assert rep["score"] < 55 and not rep["livrable"]
        assert any("mouvement absent" in b for b in rep["blocking"])
        assert rep["global"]["moving_ratio_hors_fin"] == 0.0
        try:
            assert_qc_visuel(v, _storyboard(commerce=True))
            raise AssertionError("basique livrable à tort")
        except AssertionError as e:
            assert "QC visuel" in str(e)


def test_mouvement_riche_pro():
    with tempfile.TemporaryDirectory() as td:
        v = Path(td) / "riche.mp4"
        _moving_riche(v)
        rep = assert_qc_visuel(v, _storyboard())
        assert rep["score"] >= 70 and rep["verdict"] == "pro", rep
        assert rep["global"]["moving_ratio_hors_fin"] == 1.0


def test_fondu_noir_premiere_frame_bloque():
    with tempfile.TemporaryDirectory() as td:
        v, faded = Path(td) / "riche.mp4", Path(td) / "fade.mp4"
        _moving_riche(v)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(v),
                        "-vf", "fade=t=in:st=0:d=1.5", "-c:a", "copy",
                        str(faded)], check=True)
        rep = analyze(faded, _storyboard())
        assert any("première frame quasi noire" in b
                   for b in rep["blocking"]), rep["blocking"]


def _photos(td, n=4):
    paths = []
    for i in range(n):
        p = Path(td) / f"produit-{i}.jpg"
        Image.new("RGB", (800, 800), (40 + i * 50, 30, 60)).save(p)
        paths.append(str(p))
    return paths


def test_templates_pro_fr_ar_qc_ok():
    with tempfile.TemporaryDirectory() as td:
        photos = _photos(td)
        for lang in ("fr", "ar"):
            sb = T.build_storyboard_pro({"lang": lang, "product_photos": photos})
            assert qc_plan(sb["plan"]) == []
            roles = [s["role"] for s in sb["scenes"]]
            assert roles == ["hook", "detail", "vues", "benefice",
                             "fiche", "prix", "infos", "fin"]
            assert sb["scenes"][0]["dur"] <= 3.0          # hook 0-3 s
            assert "349" in sb["scenes"][0]["text"]       # prix dès le hook
            assert sb["scenes"][-1]["dur"] >= 4.0         # fin lisible
            layouts = [s["layout"] for s in sb["scenes"]]
            assert len(set(layouts)) == len(layouts)      # diversité totale
            for s in sb["scenes"][:-1]:                   # mouvement contrôlé
                mo = s["motion"]
                assert 1.2 <= max(mo.get("zoom_pct", 0),
                                  mo.get("pan_pct", 0)) <= 3.0
            sizes = [st["size"] for st in sb["plan"]["styles"]]
            assert max(sizes) / min(sizes) >= 1.3         # hiérarchie typo
            assert sb["plan"]["niveau"] == "pro"


def test_regles_apprises_anti_basique_bloquantes():
    checks = {r["check"] for r in load_rules() if r["blocking"]}
    assert {"min_motion_ratio", "hook_price_first_3s",
            "visual_layout_diversity_min", "typo_hierarchy_min_ratio",
            "qc_visuel_score_min"} <= checks
    # les 13 règles d'avant le retour « très basique » sont toujours là
    assert {"max_text_layers", "forbidden_visual_tag",
            "product_photo_required", "end_complete_min_dur"} <= checks
    with tempfile.TemporaryDirectory() as td:
        sb = T.build_storyboard_pro(
            {"lang": "fr", "product_photos": _photos(td)})
        bad = copy.deepcopy(sb["plan"])   # régression type v2
        for s in bad["scenes"]:
            s.pop("motion", None)
            s.pop("layout", None)
        bad["commerce"]["animation"]["zoom_pct"] = 0
        bad["scenes"][0]["text"] = "Maison Lina"
        bad["scenes"][0]["voice"] = "Bienvenue."
        bad["styles"] = [{**bad["styles"][0], "size": 64}]
        bad["qc_visuel"] = {"score": 49.7}
        errs = check_plan_learned(bad)
        assert len(errs) >= 5, errs
        assert qc_plan(bad)                  # bloqué aussi via qc_plan
        assert check_plan_learned(sb["plan"]) == []


if __name__ == "__main__":
    for n, f in list(globals().items()):
        if n.startswith("test_"):
            f(); print("OK", n)
