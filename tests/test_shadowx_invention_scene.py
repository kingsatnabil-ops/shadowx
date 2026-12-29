"""Tests invention de scènes inconnues — aucun fallback silencieux.

Style runner stdlib du projet (fonctions sans fixture) ; journaux en
répertoire temporaire, le vrai data/inventions-scenes.jsonl n'est
jamais touché par les tests.
"""
import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import shadowx_invention_scene as inv


def _journal():
    return Path(tempfile.mkdtemp()) / "inventions-scenes.jsonl"


def test_sous_marin_invente_pas_ville_plage():
    r = inv.analyser("un sous-marin explore les profondeurs avec "
                     "des baleines", journal_path=_journal())
    assert r["invention"] and not r["fallback_silencieux"]
    assert "sous_marin" in r["inconnus"]["concepts"]
    assert "sous-marin" in r["scene"]["lieu"]
    assert r["scene"]["lieu"] not in ("ville", "plage")
    assert r["scene"]["milieu"] == "sous_eau"
    assert r["decision"] == "generer_local_pictural"
    assert r["confiance"] >= 0.8
    regles = " ".join(r["scene"]["regles_logique"])
    assert "bulles" in regles and "pilote" in regles
    assert "baleine" in r["inconnus"]["entites"]
    assert "ville/plage" in r["message"]  # dit explicitement


def test_volcan_invente_regles_securite():
    r = inv.analyser("un randonneur observe un volcan en éruption, "
                     "coulée de lave au loin", journal_path=_journal())
    assert r["inconnus"]["concepts"] == ["volcan"]
    assert r["scene"]["milieu"] == "volcanique"
    assert r["decision"] == "generer_local_pictural"
    regles = " ".join(r["scene"]["regles_logique"])
    assert "distance de sécurité" in regles and "fumée" in regles
    assert r["scene"]["palette"] and r["scene"]["camera"]


def test_station_spatiale_routee_L3():
    r = inv.analyser("un astronaute flotte dans une station "
                     "spatiale, la Terre par le hublot",
                     journal_path=_journal())
    assert r["inconnus"]["concepts"] == ["station_spatiale"]
    assert r["decision"] == "router_L3_photorealiste"
    assert r["routage"]["fournisseurs_L3"]
    assert r["routage"]["paid"] is False
    regles = " ".join(r["scene"]["regles_logique"])
    assert "apesanteur" in regles and "casque" in regles
    assert r["prompt_generation"]


def test_prompt_connu_sans_invention():
    j = _journal()
    r = inv.analyser("une femme marche au souk le matin",
                     journal_path=j)
    assert not r["invention"]
    assert r["connus"]["lieux"] == ["souk"]
    assert r["decision"] == "generer_local_pictural"
    assert r["confiance"] >= 0.9
    assert not j.exists()  # rien d'inventé = rien à apprendre ici


def test_prompt_absurde_contradictoire_refuse():
    j = _journal()
    r = inv.analyser(
        "un poisson conduit un sous-marin dans le désert sec, un "
        "feu ouvert brûle sous l'eau, un homme respire sans casque "
        "dans l'espace en plein jour sous un soleil de minuit",
        journal_path=j)
    assert r["decision"] == "refuser_motive"
    codes = {c["code"] for c in r["contradictions"]}
    assert {"feu_sous_eau", "espace_sans_protection",
            "vehicule_aquatique_hors_eau",
            "poisson_hors_eau_actif", "jour_et_minuit"} <= codes
    assert r["scene"]["lieu"] not in ("ville", "plage")
    # le refus est journalisé comme leçon, sans le prompt brut
    texte = j.read_text(encoding="utf-8")
    assert "lecon_rejet" in texte
    assert "poisson conduit" not in texte


def test_aucun_lieu_refus_sans_substitution():
    r = inv.analyser("une vidéo sympa et jolie",
                     journal_path=_journal())
    assert r["decision"] == "refuser_motive"
    assert r["scene"]["lieu"] is None
    assert "ville/plage" in r["raison"]


def test_heuristique_lieu_hors_catalogue():
    r = inv.analyser("un enfant explore dans une serre tropicale "
                     "pleine de papillons", journal_path=_journal())
    assert r["inconnus"]["lieu_heuristique"]
    assert "serre" in r["scene"]["lieu"]
    assert r["scene"]["milieu"] == "tropical"
    assert r["invention"] and not r["fallback_silencieux"]


def test_arabe_et_anglais_detectes():
    r = inv.analyser("غواصة تحت الماء مع حوت كبير",
                     journal_path=_journal())
    assert r["langue"] == "ar"
    assert "sous_marin" in r["inconnus"]["concepts"]
    r2 = inv.analyser("a woman walks in a castle with a knight",
                      journal_path=_journal())
    assert r2["langue"] == "en"
    assert "chateau" in r2["inconnus"]["concepts"]
    # فضائية (spatiale) ne doit pas matcher فضائي (extraterrestre)
    r3 = inv.analyser("رائد فضاء يطفو في محطة فضائية",
                      journal_path=_journal())
    assert "station_spatiale" in r3["inconnus"]["concepts"]
    assert "extraterrestre" not in r3["inconnus"]["entites"]


def test_photorealiste_route_L3_meme_connu():
    r = inv.analyser("une femme photoréaliste marche au souk, "
                     "vraie photo", journal_path=_journal())
    assert r["decision"] == "router_L3_photorealiste"


def test_journal_reutilisation_sans_prompt_brut():
    j = _journal()
    r1 = inv.analyser("un sous-marin secret numéro 42 explore",
                      journal_path=j)
    r2 = inv.analyser("le sous-marin remonte vers la lumière",
                      journal_path=j)
    assert not r1["apprentissage"]["reutilise"]
    assert r2["apprentissage"]["reutilise"]
    assert r2["apprentissage"]["occurrences_precedentes"] == 1
    # réutiliser le savoir, jamais recopier la scène
    assert (r1["scene"]["variation"]["graine"]
            != r2["scene"]["variation"]["graine"])
    texte = j.read_text(encoding="utf-8")
    assert "secret numéro 42" not in texte
    assert r1["apprentissage"]["prompt_hash"] in texte
    resume = inv.inventions(journal_path=j)
    assert resume["concepts"]["sous_marin"]["occurrences"] == 2


def test_rejets_repetees_baissent_confiance_puis_L3():
    j = _journal()
    avant = inv.analyser("un volcan au loin", journal_path=j,
                         enregistrer=False)["confiance"]
    inv.marquer_rejet("volcan", "trop plat", journal_path=j)
    apres = inv.analyser("un volcan au loin", journal_path=j,
                         enregistrer=False)
    assert apres["confiance"] < avant
    assert apres["apprentissage"]["rejets_precedents"] == 1
    inv.marquer_rejet("volcan", "encore plat", journal_path=j)
    inv.marquer_rejet("volcan", "toujours plat", journal_path=j)
    r = inv.analyser("un volcan au loin", journal_path=j,
                     enregistrer=False)
    assert r["decision"] == "router_L3_photorealiste"


def test_doctor_vert():
    d = inv.doctor(journal_path=_journal())
    assert d["ok"], [c for c in d["checks"] if not c["ok"]]
    assert d["paid"] is False and d["publie"] is False


def test_scene_spec_complete_et_json():
    r = inv.analyser("un train traverse la campagne, passagers "
                     "aux fenêtres", journal_path=_journal())
    s = r["scene"]
    for cle in ("lieu", "milieu", "entites", "actions", "palette",
                "camera", "regles_logique", "interdits",
                "foule_requise", "variation"):
        assert cle in s, cle
    assert s["foule_requise"]  # train habité = gens visibles
    json.dumps(r, ensure_ascii=False)  # sérialisable tel quel
