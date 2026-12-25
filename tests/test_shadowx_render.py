import sys, subprocess, tempfile, os, json
sys.path.insert(0, str(__import__('pathlib').Path(__file__).parent.parent))
from shadowx_render import (ENCODE_FAST, ENCODE_MASTER, plan_segments,
                            caption_strip, blur_bg_filter, export_filter_fast,
                            render_captioned, probe)

def test_encode_params():
    # livraison rapide : subme=1 mais cabac/mbtree conservés (pas superfast)
    assert "subme=1" in ENCODE_FAST and "veryfast" in ENCODE_FAST
    assert "superfast" not in ENCODE_FAST and "ultrafast" not in ENCODE_FAST
    assert "slow" in ENCODE_MASTER  # master qualité conservé, séparé

def test_plan_segments_frames():
    scenes = [{"start": 0, "dur": 3.75}, {"start": 3.75, "dur": 3.75},
              {"start": 7.5, "dur": 3.75}, {"start": 11.25, "dur": 3.81}]
    segs = plan_segments(scenes, 30, 452)
    assert sum(s["frames"] for s in segs) == 452
    assert segs[0]["start_frame"] == 0
    assert all(segs[i]["start_frame"] + segs[i]["frames"] == segs[i + 1]["start_frame"]
               for i in range(len(segs) - 1))
    # scène longue découpée
    segs2 = plan_segments([{"start": 0, "dur": 20}], 30, 600)
    assert sum(s["frames"] for s in segs2) == 600 and len(segs2) >= 3

def test_caption_strip_wrap_and_cache():
    p1, sh, sy = caption_strip("Captions et effets, sans régénérer", 1080, 1920, "fr")
    p2, _, _ = caption_strip("Captions et effets, sans régénérer", 1080, 1920, "fr")
    assert p1 == p2 and p1.exists() and sh > 0 and 0 < sy < 1920
    p3, _, _ = caption_strip("Autre texte", 1080, 1920, "fr")
    assert p3 != p1
    from PIL import Image
    assert Image.open(p1).size == (1080, sh)

def test_caption_strip_arabic():
    p, sh, sy = caption_strip("أنشئ مرة واحدة", 1080, 1920, "ar")
    assert p.exists()

def test_filters():
    assert "boxblur" in blur_bg_filter(1080, 1920) and "270:480" in blur_bg_filter(1080, 1920)
    assert "1080:1920" in export_filter_fast("9x16")
    assert "lanczos" not in export_filter_fast("9x16")

def _synthetic(d):
    src = os.path.join(d, "src.mp4")
    subprocess.run(["ffmpeg", "-v", "error", "-y",
                    "-f", "lavfi", "-i", "testsrc2=size=360x640:rate=30:duration=4",
                    "-f", "lavfi", "-i", "sine=frequency=440:duration=4",
                    "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
                    "-c:a", "aac", "-shortest", src], check=True)
    return src

def test_render_captioned_and_segment_cache():
    import shadowx_render
    from pathlib import Path
    with tempfile.TemporaryDirectory() as d:
        shadowx_render.CACHE = Path(d) / "render-cache"  # isolation du cache réel
        src = _synthetic(d)
        scenes = [{"start": 0, "dur": 2, "text": "Bonjour ShadowX"},
                  {"start": 2, "dur": 2, "text": "Deuxième scène"}]
        out = os.path.join(d, "out.mp4")
        r1 = render_captioned(src, scenes, out, workers=2)
        assert r1["segments"] == 2 and os.path.getsize(out) > 0
        info = probe(out)
        v = next(s for s in info["streams"] if s["codec_type"] == "video")
        assert (v["width"], v["height"]) == (360, 640)
        assert abs(float(info["format"]["duration"]) - 4) < 0.2
        # re-rendu identique : tous les segments + audio en cache
        r2 = render_captioned(src, scenes, os.path.join(d, "out2.mp4"), workers=2)
        assert r2["segment_hits"] == 2 and r2["audio_hit"] is True
        # changer une caption ne ré-encode qu'un segment
        scenes[1]["text"] = "Scène modifiée"
        r3 = render_captioned(src, scenes, os.path.join(d, "out3.mp4"), workers=2)
        assert r3["segment_hits"] == 1

def test_render_copy_no_caption():
    import shadowx_render
    from pathlib import Path
    with tempfile.TemporaryDirectory() as d:
        shadowx_render.CACHE = Path(d) / "render-cache"
        src = _synthetic(d)
        out = os.path.join(d, "copy.mp4")
        r = render_captioned(src, [{"start": 0, "dur": 4, "text": ""}], out)
        assert r["mode"] == "copy" and os.path.getsize(out) > 0

if __name__ == "__main__":
    for n, f in list(globals().items()):
        if n.startswith("test_"):
            f(); print("OK", n)
