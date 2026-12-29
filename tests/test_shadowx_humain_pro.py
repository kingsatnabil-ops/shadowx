#!/usr/bin/env python3
"""Tests humain pro local — sans génération SD (lente), pipeline seul."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import shadowx_humain_pro as hp


def test_prompt_et_negatif_anti_defauts():
    p = hp.PROMPT_CONDUITE_PLAGE.lower()
    for mot in ("woman", "convertible", "coastal asphalt road",
                "beach", "both hands on the steering wheel",
                "seatbelt", "photorealistic"):
        assert mot in p, mot
    n = hp.NEGATIVE_HUMAIN.lower()
    for mot in ("deformed hands", "extra fingers", "cartoon",
                "logo", "license plate", "car on sand", "closed eyes"):
        assert mot in n, mot


def test_image_locale_type_f16_pas_q8():
    # q8_0/q4_0 = Illegal instruction mesuré le 29 déc. 2026
    src = (Path(__file__).resolve().parent.parent
           / "shadowx_image_voix_locale.py").read_text(encoding="utf-8")
    assert '"--type", "f16"' in src
    assert '"--type", "q8_0"' not in src


def test_doctor_honnete():
    d = hp.doctor()
    assert d["ok"] and d["paid"] is False and d["published"] is False
    assert "L3" in d["label"]


def test_animation_pipeline(tmp_path=None):
    import tempfile
    from PIL import Image
    tmp = Path(tempfile.mkdtemp())
    img = tmp / "k.png"
    Image.new("RGB", (320, 576), (200, 140, 90)).save(img)
    out = tmp / "v.mp4"
    r = hp.animate_keyframe(img, out, duration=2.0)
    assert r["qc"]["checks"]["format_respecte"]
    assert r["qc"]["resolution"] == "720x1280"
    assert "pas un clip" in r["nature"]


if __name__ == "__main__":
    for name, fn in sorted(globals().items()):
        if name.startswith("test_"):
            fn(); print("OK", name)
