#!/usr/bin/env python3
"""Tests catalogue 16 outils cartoon (28 déc. 2026)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import shadowx_outils_cartoon as oc


def test_16_outils_4_categories():
    assert len(oc.OUTILS) == 16
    for c in oc.CATEGORIES:
        assert len(oc.catalogue(c)) == 4, c
    assert oc.doctor()["ok"] is True


def test_repos_uniques_et_urls():
    repos = [o["repo"] for o in oc.OUTILS]
    assert len(set(repos)) == 16
    assert all("/" in r for r in repos)


def test_droits_honnetes():
    r = oc.resume()
    assert r["droits"]["a-verifier"] == 5
    assert r["droits"]["copyleft"] == 1
    assert r["droits"]["libre"] == 10
    assert r["code_copie"] is False and r["paid"] is False


def test_routage():
    noms = [x["nom"] for x in oc.recommander("stickman explainer")]
    assert "Stickman Director" in noms
    noms = [x["nom"] for x in oc.recommander("physique rebond chute")]
    assert noms == ["Matter.js"]
    rec = oc.recommander("montage code react")
    rem = next(x for x in rec if x["nom"] == "Remotion")
    assert rem["droits"] == "a-verifier"
    assert "vérifier" in rem["note"]


if __name__ == "__main__":
    for fn in (test_16_outils_4_categories, test_repos_uniques_et_urls,
               test_droits_honnetes, test_routage):
        fn()
        print("ok", fn.__name__)
    print("4/4")
