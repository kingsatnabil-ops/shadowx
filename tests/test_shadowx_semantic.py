#!/usr/bin/env python3
"""Tests recherche sémantique locale ShadowX (FR/AR/EN, rejet honnête)."""
import sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import shadowx_manager as mgr
import shadowx_semantic as sem

IDX = mgr.load_index()


def top(query):
    return mgr.score_templates_detailed(mgr.parse_request(query, {}), IDX)[0]


def key(d):
    t = d["template"]
    return t["id"] + " " + (t.get("parent_template") or "")


class TestSemantic(unittest.TestCase):
    def test_cross_langue_en_ar_vers_templates_fr(self):
        for q in ("beach at sunset no people slow song",
                  "شاطئ عند الغروب بدون أشخاص أغنية هادئة",
                  "rivage à la tombée du jour, personne, ambiance romantique"):
            d = top(q)
            self.assertTrue(d["accepted"], (q, d))
            self.assertTrue(any(x in key(d) for x in
                                ("nature-01", "nature-03", "vol13-nature-01a",
                                 "vol13-nature-04a", "test-plage")), (q, key(d)))

    def test_synonymes_et_fautes_de_frappe(self):
        # clone propre : index d'exemple sans les templates locaux parfum/etc.
        ids = " ".join(t["id"] for t in IDX.get("templates", []))
        if "parfum" not in ids:
            self.skipTest("catalogue local absent (clone propre)")
        self.assertIn("parfum", key(top("senteur dorée flacon vaporisation")))
        self.assertIn("chaussure", key(top("baskets qui tournent en studio")))
        self.assertIn("collier-tennis", key(top("colier tenis eclat cadeau")))
        self.assertIn("pizza", key(top("restorant piza fromage fondan")))

    def test_rejet_honnete_hors_catalogue(self):
        for q in ("vidéo de ski alpin sur glacier avec téléphérique",
                  "cours de surf pour chiens, marque WoufSurf, prix 59,99 €",
                  "fusée astronaute lune espace",
                  "football stade penalty joueur",
                  "صاروخ رائد فضاء قمر",
                  "bonhomme de neige luge hiver montagne"):
            d = top(q)
            self.assertFalse(d["accepted"], (q, d))
            self.assertLess(d["score"], mgr.HIT_THRESHOLD, (q, d))
            self.assertTrue(d["reason"], q)

    def test_invariant_score_seuil(self):
        # score >= seuil <=> accepté, sur tout le classement
        for q in ("plage crépuscule", "ski glacier", "collier tennis",
                  "beach sunset", "قهوة لاتيه"):
            for d in mgr.score_templates_detailed(mgr.parse_request(q, {}), IDX):
                self.assertEqual(d["score"] >= mgr.HIT_THRESHOLD,
                                 d["accepted"], (q, d["template"]["id"]))

    def test_filtres_durs_personnes_moment_conserves(self):
        job = mgr.handle(mgr.parse_request(
            "plage à l'aube slow jam sans personnage", {}),
            do_render=False, record=False)
        self.assertEqual(job["status"], "cache_hits")
        for h in job["hits"]:
            t = next(x for x in IDX["templates"] if x["id"] == h["id"])
            self.assertIn(t["tags"]["moment"], ("aube", None))
            self.assertNotEqual(t["tags"]["personnes"], 1)

    def test_manager_no_hit_et_miss_honnetes(self):
        job = mgr.handle(mgr.parse_request(
            "vidéo de ski alpin sur glacier en hiver avec téléphérique", {}),
            do_render=False, record=False)
        self.assertEqual(job["status"], "no_hit")
        self.assertEqual(job["hits"], [])
        self.assertFalse(job["semantic"]["accepted"])

    def test_index_cache_et_reconstruction(self):
        a = sem.get_index(IDX)
        self.assertIs(a, sem.get_index(IDX))          # cache mémoire
        idx2 = {"templates": IDX["templates"] + [
            {"id": "test-zz-ski", "title_fr": "Ski glacier téléphérique",
             "keywords": ["ski", "glacier"], "category": "variante-cache"}]}
        b = sem.get_index(idx2)                        # catalogue changé
        self.assertIsNot(a, b)
        self.assertEqual(b.search("ski glacier")[0]["template"]["id"],
                         "test-zz-ski")
        sem.get_index(IDX)                             # restaurer le cache

    def test_normalisation_arabe(self):
        self.assertEqual(sem.norm("أشخاص"), sem.norm("اشخاص"))
        self.assertIn("plage", sem.concepts_of(sem.stem(sem.norm("شاطئ"))))
        self.assertTrue(sem.concepts_of(sem.stem(sem.norm("الغروب"))))


if __name__ == "__main__":
    unittest.main()
