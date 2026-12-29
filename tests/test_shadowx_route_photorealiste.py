import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import shadowx_route_photorealiste as route

ETAT_SANS_JETON = {"image_locale_installee": True,
                   "jeton_kaggle_present": False,
                   "gemini_quota": route.FAITS["gemini_quota"]}
ETAT_AVEC_JETON = dict(ETAT_SANS_JETON, jeton_kaggle_present=True)
SOUS_MARIN = ("vidéo nature photoréaliste sous-marine, tortue, "
              "poissons, coraux")


def test_plan_cinq_routes_classees_zero_euro():
    p = route.plan(SOUS_MARIN, 10, "16:9", cache_hit=None,
                   etat=ETAT_SANS_JETON)
    assert [r["id"] for r in p["routes"]] == [
        "cache", "image_locale_animee", "kaggle_wan", "gemini_flow",
        "pictural_local"]
    assert [r["rank"] for r in p["routes"]] == [1, 2, 3, 4, 5]
    for r in p["routes"]:
        assert r["cost_eur"] == 0
        assert r["delay"] and r["quality"] and r["next_command"]
        assert "blocker" in r


def test_honnetete_etiquettes_pas_clip_natif():
    p = route.plan(SOUS_MARIN, 10, "16:9", cache_hit=None,
                   etat=ETAT_SANS_JETON)
    img = p["routes"][1]
    assert "image animée" in img["honest_label"]
    assert "PAS un clip natif" in img["quality"]
    pict = p["routes"][4]
    assert "NON photoréaliste" in pict["quality"]
    assert "aucune route" in p["verite"].lower()


def test_bloqueurs_exacts_jeton_et_quota():
    p = route.plan(SOUS_MARIN, 10, "16:9", cache_hit=None,
                   etat=ETAT_SANS_JETON)
    kaggle, gemini = p["routes"][2], p["routes"][3]
    assert kaggle["status"] == "blocked"
    assert "jeton Kaggle absent" in kaggle["blocker"]
    assert "jamais en chat" in kaggle["blocker"]
    assert gemini["status"] == "blocked_quota"
    assert "23:00" in gemini["blocker"]
    # Avec jeton et sans humain, Kaggle devient disponible.
    p2 = route.plan(SOUS_MARIN, 10, "16:9", cache_hit=None,
                    etat=ETAT_AVEC_JETON)
    assert p2["routes"][2]["status"] == "available"
    assert p2["recommandation"] == "kaggle_wan"


def test_prompt_sous_marin_en_et_qc():
    p = route.plan(SOUS_MARIN, 10, "16:9", cache_hit=None,
                   etat=ETAT_SANS_JETON)
    for mot in ("photorealistic underwater", "sea turtle",
                "tropical fish", "coral reef", "no people"):
        assert mot in p["prompt_en"], mot
    assert "standing man" in p["negative_prompt"]
    assert "logo" in p["negative_prompt"]
    qc = " ".join(p["qc_checklist"])
    for mot in ("tortue présente", "poissons présents",
                "coraux présents", "aucun humain",
                "debout", "aucun logo"):
        assert mot in qc, mot


def test_anti_visage_faux_description_exigee():
    # Humain sans âge/ethnie/vêtements : champs à remplir + bloqueur.
    p = route.plan("un homme qui conduit une voiture", 10, "16:9",
                   cache_hit=None, etat=ETAT_AVEC_JETON)
    assert p["detection"]["human"] is True
    assert p["detection"]["human_description_complete"] is False
    assert "[AGE to fill]" in p["prompt_en"]
    assert "wrong face" in p["negative_prompt"]
    assert p["routes"][2]["status"] == "blocked"
    assert "visage faux" in p["routes"][2]["blocker"]
    # Description complète : plus de bloqueur humain.
    p2 = route.plan(
        "un homme marocain de 40 ans en veste noire qui conduit "
        "une voiture", 10, "16:9", cache_hit=None, etat=ETAT_AVEC_JETON)
    assert p2["detection"]["human_description_complete"] is True
    assert "[AGE to fill]" not in p2["prompt_en"]
    assert p2["routes"][2]["status"] == "available"


def test_cache_hit_l0_l1_et_non_hit():
    tmp_path = Path(tempfile.mkdtemp())
    index = tmp_path / "index.json"
    index.write_text(json.dumps({"templates": [
        {"id": "t1", "title_fr": "Tortue sous-marine coraux",
         "status": "variant_cache", "format": "16:9",
         "keywords": ["tortue", "coraux"], "tags": []},
        {"id": "t2", "title_fr": "Tortue poissons prompt",
         "status": "prompt_pret_a_generer", "format": "16:9",
         "keywords": ["tortue", "poissons"], "tags": []},
    ]}), encoding="utf-8")
    # variant_cache sans QC/droits : jamais un hit servable.
    assert route.cache_lookup(SOUS_MARIN, index_path=index) is None
    index.write_text(json.dumps({"templates": [
        {"id": "t1", "title_fr": "Tortue sous-marine coraux",
         "status": "mp4_reel_extrait_exemple", "format": "16:9",
         "keywords": ["tortue", "coraux"], "tags": []}]}),
        encoding="utf-8")
    hit = route.cache_lookup(SOUS_MARIN, index_path=index)
    assert hit["level"] == "L0" and hit["template_id"] == "t1"
    p = route.plan(SOUS_MARIN, 10, "16:9", cache_hit=hit,
                   etat=ETAT_SANS_JETON)
    assert p["routes"][0]["status"] == "available"
    assert p["recommandation"] == "cache"
    # Un template prompt seul n'est jamais un hit servable.
    index.write_text(json.dumps({"templates": [
        {"id": "t2", "title_fr": "Tortue poissons",
         "status": "prompt_pret_a_generer", "keywords": ["tortue"],
         "tags": []}]}), encoding="utf-8")
    assert route.cache_lookup(SOUS_MARIN, index_path=index) is None
    assert route.cache_lookup("zzz qqq", index_path=index) is None


def test_formats_duree_et_brief_fichiers():
    tmp_path = Path(tempfile.mkdtemp())
    p = route.plan(SOUS_MARIN, 10, "9:16", cache_hit=None,
                   etat=ETAT_SANS_JETON)
    assert p["resolution_cible"] == "720x1280"
    assert "480x832" in p["routes"][2]["delay"]
    for bad in (lambda: route.plan("x", 0), lambda: route.plan("x", 99),
                lambda: route.plan("x", 10, "4:3")):
        try:
            bad()
            raise AssertionError("entrée invalide acceptée")
        except ValueError:
            pass
    j, m = route.write_brief(p, tmp_path)
    assert j.name == "brief-sous-marin.json"
    data = json.loads(j.read_text(encoding="utf-8"))
    assert data["prompt_en"] == p["prompt_en"]
    md = m.read_text(encoding="utf-8")
    assert "Prompt négatif" in md and "QC frames" in md
    assert "jeton Kaggle absent" in md
