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
import math, subprocess, sys, tempfile
sys.path.insert(0, str(__import__('pathlib').Path(__file__).parent.parent))
from pathlib import Path
from shadowx_timeline import (EASINGS, SpeedRamp, ab_variants, anim_karaoke,
    anim_pop, anim_typewriter, ass_header, atempo_chain, check_manifest,
    crop_filter, detect_beats, ducking_filters, ffmpeg_expr, make_timeline,
    manifest_entry, reframe_keyframes, render_template, sample_keyframes,
    snap_to_beats, template_slots, track_subject, validate_timeline,
    xfade_chain)

def test_easing_keyframes():
    assert EASINGS["ease_out"](0) == 0 and EASINGS["ease_out"](1) == 1
    kfs = [{"t": 0, "value": 0, "easing": "ease_in_out"},
           {"t": 2, "value": 100, "easing": "linear"}]
    assert sample_keyframes(kfs, -1) == 0 and sample_keyframes(kfs, 9) == 100
    assert abs(sample_keyframes(kfs, 1) - 50) < 1e-9
    assert "if(lt(t,0.0000)" in ffmpeg_expr(kfs)

def test_speed_ramp():
    r = SpeedRamp([(0, 1.0), (4, 1.0)])          # vitesse constante
    assert abs(r.output_duration() - 4) < 1e-9
    r2 = SpeedRamp([(0, 0.5), (4, 2.0)])         # ralenti -> accéléré
    # ∫0..4 dt/(0.5+0.375t) = ln(4)/0.375
    assert abs(r2.output_duration() - math.log(4) / 0.375) < 1e-9
    assert abs(r2.out_to_src(r2.src_to_out(3.0)) - 3.0) < 1e-6
    segs = r2.segments(4)
    assert abs(sum(s["out_dur"] for s in segs) - r2.output_duration()) < 1e-3
    assert atempo_chain(0.25).count("atempo=") == 2

def test_manifest_mix_rule():
    ok = {"assets": [manifest_entry("clip", "video", "cache propre", "own", True),
                     manifest_entry("sfx", "audio", "ContentSkills", "MIT", True,
                                    attribution="Blotato MIT")]}
    res = check_manifest(ok, usage="commercial")
    assert res["allowed"] and res["credits"], res
    mixed = {"assets": ok["assets"] + [
        manifest_entry("musique", "audio", "plateforme X", "non-commercial", False)]}
    res = check_manifest(mixed, usage="commercial")
    assert not res["allowed"] and any("mix" in p for p in res["problems"])
    assert check_manifest(mixed, usage="personnel")["allowed"] is False  # licence bloquée
    inconnu = {"assets": [manifest_entry("x", "video", "?", "own", None)]}
    assert not check_manifest(inconnu, usage="commercial")["allowed"]
    expire = {"assets": [manifest_entry("y", "video", "stock", "pexels", True,
                                        expires="2020-01-01")]}
    assert not check_manifest(expire, on="2026-12-25")["allowed"]
    assert not check_manifest({"assets": []})["allowed"]
    capcut = {"assets": [manifest_entry("z", "template", "CapCut", "capcut", True)]}
    assert not check_manifest(capcut, usage="personnel")["allowed"]

def test_timeline_validate_xfade():
    tl = make_timeline("Démo", 30, 1080, 1920, [
        {"src": "a.mp4", "start": 0, "dur": 4, "transition": "glisse-gauche",
         "keyframes": {"scale": [{"t": 0, "value": 1.0, "easing": "ease_out"},
                                 {"t": 4, "value": 1.12}]},
         "speed_ramp": [[0, 1.0], [4, 0.6]]},
        {"src": "b.mp4", "start": 3.6, "dur": 4}])
    assert validate_timeline(tl) == []
    bad = make_timeline("x", 30, 0, 0, [
        {"src": "", "start": 9, "dur": 0, "transition": "nope",
         "keyframes": {"zoom": [{"t": 5, "value": 1, "easing": "bounce"}]}}])
    assert len(validate_timeline(bad)) >= 5
    filters, label, total = xfade_chain([4, 4], ["glisse-gauche"])
    assert "xfade=transition=slideleft" in filters[0] and total == 7.6

def test_beats_snap():
    with tempfile.TemporaryDirectory() as d:
        wav = Path(d) / "clicks.wav"  # clics synthétiques à 120 BPM (0,5 s)
        expr = "+".join(f"if(eq(mod(n\\,{22050//2})\\,0)\\,0.9\\,0)" for _ in [0])
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i",
                        f"aevalsrc='{expr}':s=22050:d=4", str(wav)], check=True)
        res = detect_beats(wav)
        assert res["onsets"] >= 5, res
        assert res["bpm"] and 100 <= res["bpm"] <= 140, res
    assert snap_to_beats([1.02, 2.4], [1.0, 2.0], tol=0.15) == [1.0, 2.4]

def test_reframe_ducking():
    track = [{"t": i * 0.5, "cx": 0.2 + 0.1 * i, "cy": 0.5, "score": 1}
             for i in range(5)]
    rf = reframe_keyframes(track, 1920, 1080, 9 / 16)
    assert rf["crop_w"] == 606 and rf["crop_h"] == 1080, rf
    assert all(0 <= k["value"] <= 1920 - 606 for k in rf["x_keyframes"])
    assert "crop=w=606:h=1080" in crop_filter(rf, 1080, 1920)
    duck = ducking_filters()
    assert "sidechaincompress" in duck[1] and "asplit" in duck[0]

def test_track_subject_synthetic():
    with tempfile.TemporaryDirectory() as d:
        vid = Path(d) / "move.mp4"  # carré blanc qui traverse gauche->droite
        import numpy as np
        frames = b""
        for i in range(30):
            img = np.zeros((360, 640, 3), np.uint8)
            img[140:220, 40 + 14 * i:120 + 14 * i] = 255
            frames += img.tobytes()
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo",
                        "-pix_fmt", "rgb24", "-s", "640x360", "-r", "10",
                        "-i", "-", "-c:v", "libx264", "-pix_fmt", "yuv420p",
                        str(vid)], input=frames, check=True)
        track = track_subject(vid, sample_fps=2, width=320)
        assert len(track) >= 5
        scored = [p for p in track if p["score"] > 0]
        assert scored[-1]["cx"] > scored[0]["cx"] + 0.2, track

def test_text_animations_templates():
    ass = ass_header() + anim_pop("Hook {prix}", 0, 2) + "\n" + \
        "\n".join(anim_typewriter("Salut", 2, 4)) + "\n" + \
        anim_karaoke(["un", "deux"], 4, 6)
    assert r"\fscx60" in ass and r"\k100" in ass and "Dialogue:" in ass
    tpl = {"hook": "{hook}", "prix": "{prix} €", "cta": "{CTA}",
           "scenes": [{"caption": "{produit} — {hook}"}]}
    assert template_slots(tpl) == ["CTA", "hook", "prix", "produit"]
    out = render_template(tpl, {"hook": "Stop", "prix": "24,99",
                                "CTA": "Lien en bio", "produit": "Collier"})
    assert out["prix"] == "24,99 €" and "Collier — Stop" in out["scenes"][0]["caption"]
    try:
        render_template(tpl, {"hook": "x"}); assert False
    except ValueError as e:
        assert "prix" in str(e)
    variants = ab_variants(tpl, [
        {"hook": "A", "prix": "1", "CTA": "c", "produit": "p"},
        {"hook": "B", "prix": "2", "CTA": "c", "produit": "p"}])
    assert [v["hook"] for v in variants] == ["A", "B"]

if __name__ == "__main__":
    for n, f in list(globals().items()):
        if n.startswith("test_"): f(); print("OK", n)
