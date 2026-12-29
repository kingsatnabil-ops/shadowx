#!/usr/bin/env python3
"""Tests upscale cache — exécutables sans pytest."""
import sys, tempfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import shadowx_upscale as u


def test_target_size():
    assert u.target_size(640, 384, "4k") == (3600, 2160)
    assert u.target_size(640, 384, "1080p") == (1800, 1080)
    assert u.target_size(640, 384, "x3") == (1920, 1152)
    assert u.target_size(3840, 2160, "4k") == (3840, 2160)


def test_plan_and_cache_hit():
    src = (Path(__file__).resolve().parent.parent / "exports" /
           "image-locale-test" / "egypte-v3-dreamshaper-lcm-seed280701.png")
    if not src.exists():
        return  # image de démo absente : rien à prouver ici
    p = u.plan(src, "4k")
    assert p["target_size"] == "3600x2160" and p["native_4k"] is False
    r1 = u.upscale(src, "2k", kind="image")
    assert r1["ok"] and r1["target_size"] == "2400x1440"
    r2 = u.upscale(src, "2k", kind="image")
    assert r2["cache"] == "hit" and r2["hits"] >= 1


def test_doctor_honest():
    d = u.doctor()
    assert d["ffmpeg"] and "pas détail natif" in d["label"]
    assert d["paid"] is False and d["published"] is False


if __name__ == "__main__":
    test_target_size(); test_plan_and_cache_hit(); test_doctor_honest()
    print("test_shadowx_upscale: 3/3 OK")
