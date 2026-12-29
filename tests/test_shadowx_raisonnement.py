#!/usr/bin/env python3
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))
import shadowx_raisonnement as r


def test_implications_chain():
    res = r.evaluate_scene(
        {"facts": ["vehicule_en_mouvement", "interieur_vehicule"]})
    assert "pilote_visible" in res["derived"]
    assert "mains_commandes" in res["derived"]
    assert "ceinture" in res["derived"]
    assert res["prompt_additions"]


def test_absent_blocking():
    res = r.evaluate_scene(
        {"facts": ["vehicule_en_mouvement"],
         "absent": ["pilote_visible"]})
    assert res["verdict"] == "NO-GO"


def test_contradictions():
    for facts in (["nuit", "soleil_haut"],
                  ["sous_eau", "feu"],
                  ["espace", "respiration_sans_casque"],
                  ["une_seule_personne", "foule"],
                  ["enfant_au_volant"]):
        assert r.evaluate_scene({"facts": facts})["verdict"] \
            == "NO-GO", facts


def test_anachronism():
    res = r.evaluate_scene(
        {"scene": "ouvriers avec un téléphone et une grue"},
        era="egypte_ancienne")
    assert res["verdict"] == "NO-GO"
    assert len(res["defects"]) >= 2


def test_causal_chain():
    bad = r.evaluate_story([
        {"key": "a", "effects": ["bloc_pose"]}])
    assert bad["verdict"] == "NO-GO"
    good = r.evaluate_story([
        {"key": "a", "effects": ["bloc_taille"]},
        {"key": "b", "effects": ["bloc_transporte"]},
        {"key": "c", "effects": ["bloc_pose"]}])
    assert good["verdict"] == "GO"


def test_time_and_progression():
    bad = r.evaluate_story([
        {"key": "a", "heure": 18, "effects": ["depart"],
         "progression": {"pyramide": 0.8}},
        {"key": "b", "heure": 6, "effects": ["retour"],
         "progression": {"pyramide": 0.2}}])
    codes = {d["code"] for d in bad["defects"]}
    assert "heure_qui_recule" in codes
    assert "progression_qui_recule" in codes
    ok = r.evaluate_story([
        {"key": "a", "heure": 18, "effects": ["depart"]},
        {"key": "b", "heure": 6, "effects": ["retour"],
         "marqueur_temps": "lendemain"}])
    assert ok["verdict"] == "GO"


def test_all_subjects_go():
    import shadowx_documentaire_autonome as d
    for subject in d.SUBJECTS:
        res = r.evaluate_subject(
            subject, d.SUBJECTS[subject]["chapters"])
        assert res["verdict"] == "GO", (subject, res["defects"])
        assert res["score"] == 100


def test_status():
    assert r.status()["ok"] is True


if __name__ == "__main__":
    for name, fn in sorted(globals().items()):
        if name.startswith("test_"):
            fn()
            print("OK", name)
