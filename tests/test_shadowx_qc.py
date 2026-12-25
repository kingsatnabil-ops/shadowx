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
import copy, sys
sys.path.insert(0, str(__import__('pathlib').Path(__file__).parent.parent))
from shadowx_qc import qc_plan, assert_qc
from shadowx_content import make_storyboard, qc_storyboard

GOOD = {
 "subject_tags": ["cafe", "terrasse", "menu", "tasse"], "brand": "Café Lumière",
 "scenes": [
  {"start": 0, "dur": 2.5, "visual_tags": ["cafe", "terrasse"],
   "text": "Café Lumière", "voice": "Bienvenue au Café Lumière.", "layer": "caption"},
  {"start": 2.5, "dur": 3, "visual_tags": ["terrasse", "mer"],
   "text": "Terrasse face à la mer", "voice": "Une terrasse face à la mer.", "layer": "caption"},
  {"start": 5.5, "dur": 3, "visual_tags": ["menu", "cafe"],
   "text": "Café crème — 25 DH", "voice": "Le café crème, vingt-cinq dirhams.", "layer": "caption"},
  {"start": 8.5, "dur": 3.5, "visual_tags": ["cafe", "terrasse"],
   "text": "Café Lumière — venez goûter", "voice": "Café Lumière, venez goûter.", "layer": "cta"}],
 "styles": [{"font": "DejaVu Sans", "size": 56, "color": "&H00FFFFFF",
             "outline": 2, "margin_l": 60, "margin_r": 140,
             "margin_v": 320, "alignment": 2}],
 "grade": {"id": "warm-unified", "saturation": 1.05, "brightness": 0.0},
 "audio_dur": 12.0, "video_dur": 12.0, "voice_end": 11.4,
 "loudnorm": {"I": -14, "TP": -1.5}}

def bad(mut):
    p = copy.deepcopy(GOOD); mut(p); return qc_plan(p)

def test_good_plan_ok():
    assert qc_plan(GOOD) == [] and assert_qc(GOOD)

def test_reject_v1_defects():
    # reproduction v1 : 3 couches, forêt, prix+terrasse, fin courte triple
    p = copy.deepcopy(GOOD)
    p["extra_text_events"] = [{"start": 0, "dur": 3, "layer": "word", "text": "soleil"},
                              {"start": 0, "dur": 3, "layer": "hook", "text": "Le matin"}]
    p["scenes"][1]["visual_tags"] = ["foret"]
    p["scenes"][1]["text"] = "Terrasse face à la mer — 25 DH"
    p["scenes"][-1]["dur"] = 2
    p["scenes"][-1]["text"] = "25 DH dès 7 h venez"
    errs = qc_plan(p)
    assert len(errs) >= 5, errs

def test_reject_each_rule():
    assert bad(lambda p: p["scenes"][0].update(visual_tags=[]))
    assert bad(lambda p: p["scenes"][2].update(visual_tags=["terrasse"]))
    assert bad(lambda p: p["styles"][0].update(margin_v=180))
    assert bad(lambda p: p["styles"][0].update(margin_r=60))
    assert bad(lambda p: p["styles"].append({**p["styles"][0], "font": "Arial", "size": 84}))
    assert bad(lambda p: p["styles"][0].update(color="&H0000FFFF", outline=5))
    assert bad(lambda p: p.update(grade={"id": "x", "saturation": 1.4, "brightness": 0.1}))
    assert bad(lambda p: p["scenes"][1].update(grade_id="autre"))
    assert bad(lambda p: p.update(audio_dur=12.3))
    assert bad(lambda p: p.update(voice_end=11.9))
    assert bad(lambda p: p["scenes"][-1].update(text="Venez", voice="Venez."))

def test_storyboard_plan_blocking():
    sb = make_storyboard("Café", "modern-fr", [
        {"dur": s["dur"], "visual": "v", "caption_fr": s["text"],
         "caption_ar": "x", "visual_tags": s["visual_tags"],
         "text": s["text"], "voice": s["voice"], "layer": s["layer"]}
        for s in GOOD["scenes"]], plan={k: v for k, v in GOOD.items() if k != "scenes"})
    assert qc_storyboard(sb) == [], qc_storyboard(sb)
    sb["plan"]["audio_dur"] = 99
    assert qc_storyboard(sb), "plan invalide doit bloquer le storyboard"

def test_entree_texte_bornee_v3():
    """Assouplissement v3 : fade_slide_scale <=24px/<=0,55s puis statique
    passe ; tout hors plafond ou non déclaré reste bloqué."""
    import tempfile
    from pathlib import Path as _P
    from PIL import Image as _Im
    from shadowx_templates_pro import build_storyboard_pro
    with tempfile.TemporaryDirectory() as td:
        photos = []
        for i in range(4):
            pp = _P(td) / f"p{i}.jpg"
            _Im.new("RGB", (800, 800), (40 + i * 50, 30, 60)).save(pp)
            photos.append(str(pp))
        plan = build_storyboard_pro(
            {"lang": "fr", "product_photos": photos})["plan"]
    assert plan["commerce"]["animation"]["moving_text"] is True
    assert qc_plan(plan) == []                      # bornée : autorisée
    for mut in ({"max_slide_px": 60}, {"entrance_dur": 2.0},
                {"then_static": False}, {"text_motion": "scroll"}):
        badp = copy.deepcopy(plan)
        badp["commerce"]["animation"].update(mut)
        assert any("texte" in e or "slide" in e for e in qc_plan(badp)), mut
    badp = copy.deepcopy(plan)
    badp["commerce"]["animation"] = {"zoom_pct": 2.8, "transition_dur": 0.3,
                                     "moving_text": True}   # non déclarée
    assert qc_plan(badp)


if __name__ == "__main__":
    for n, f in list(globals().items()):
        if n.startswith("test_"): f(); print("OK", n)
