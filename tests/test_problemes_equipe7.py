#!/usr/bin/env python3
"""Tests équipe 7 : garde du registre problèmes/solutions ShadowX."""
import copy
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from shadowx_problemes_equipe7 import (  # noqa: E402
    PROBLEMES, STATUTS, RegistreInvalide, rendre_markdown, resume, valider)

ICI = pathlib.Path(__file__).resolve().parent.parent


def _rejete(entrees):
    try:
        valider(entrees)
    except RegistreInvalide:
        return True
    return False


def test_registre_reel_valide_et_complet():
    entrees = valider()
    assert len(entrees) == 26
    r = resume()
    assert r["total"] == 26
    assert sum(r["par_statut"].values()) == 26
    assert set(r["par_statut"]) == set(STATUTS)


def test_chaque_probleme_a_statut_cause_solution():
    for p in PROBLEMES:
        assert p["statut"] in STATUTS
        assert p["cause"].strip() and p["solution"].strip()
        assert p["preuve"].strip() and p["prochain_pas"].strip()


def test_entree_sans_cause_rejetee():
    casse = copy.deepcopy(list(PROBLEMES))
    casse[0]["cause"] = "  "
    assert _rejete(casse)


def test_entree_sans_solution_rejetee():
    casse = copy.deepcopy(list(PROBLEMES))
    del casse[1]["solution"]
    assert _rejete(casse)


def test_statut_inconnu_rejete():
    casse = copy.deepcopy(list(PROBLEMES))
    casse[2]["statut"] = "presque_regle"
    assert _rejete(casse)


def test_resolu_sans_preuve_test_ou_fichier_rejete():
    casse = copy.deepcopy(list(PROBLEMES))
    cible = next(p for p in casse if p["statut"] == "resolu_prouve")
    cible["preuve"] = "on a verifie a la main"
    assert _rejete(casse)


def test_non_resolu_sans_prochain_pas_rejete():
    casse = copy.deepcopy(list(PROBLEMES))
    cible = next(p for p in casse if p["statut"] == "mitige")
    cible["prochain_pas"] = "Aucun"
    assert _rejete(casse)


def test_id_en_double_rejete():
    casse = copy.deepcopy(list(PROBLEMES))
    casse[1]["id"] = casse[0]["id"]
    assert _rejete(casse)


def test_markdown_couvre_tout_le_registre():
    md = rendre_markdown()
    for p in PROBLEMES:
        assert p["id"] in md and p["titre"] in md
    fichier = ICI / "PROBLEMES-SOLUTIONS.md"
    assert fichier.exists(), "PROBLEMES-SOLUTIONS.md manquant"
    texte = fichier.read_text(encoding="utf-8")
    for p in PROBLEMES:
        assert p["id"] in texte, f"{p['id']} absent de PROBLEMES-SOLUTIONS.md"


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for t in tests:
        t()
        print(f"OK {t.__name__}")
    print(f"{len(tests)}/{len(tests)} tests OK")
