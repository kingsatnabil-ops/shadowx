#!/usr/bin/env python3
"""Tests Axe 6 performance/cache (équipe 6) — exactitude d'abord.

Lancer : python3 -m unittest test_perf_equipe6 -v
Ne modifie aucune donnée cache : catalogue réel en lecture seule,
catalogues synthétiques en répertoire temporaire.
"""
import copy
import json
import sys
import tempfile
import threading
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import shadowx_semantic as sem
import shadowx_perf_equipe6 as perf


def tpl(tid, **kw):
    base = {"id": tid, "keywords": [], "title_fr": "", "title_ar": "",
            "description_fr": "", "tags": {}, "category": "",
            "parent_template": "", "prompt_canonical": "",
            "prompt_fr": "", "prompt_ar": ""}
    base.update(kw)
    return base


SYNTH = [
    tpl("plage-crepuscule", keywords=["plage", "crépuscule"],
        title_fr="Plage au crépuscule sans personnage",
        description_fr="Rivage vide, vagues douces, ciel orange",
        category="musique", tags={"scene": "plage", "moment": "crepuscule",
                                  "mood": "calme", "personnes": 0}),
    tpl("collier-tennis", keywords=["collier", "tennis", "éclat"],
        title_fr="Collier tennis éclat cadeau",
        description_fr="Bijou scintillant en studio", category="e-commerce"),
    tpl("medina-nuit", keywords=["médina", "lanternes", "nuit"],
        title_fr="Médina ruelle lanternes la nuit",
        title_ar="مدينة قديمة أزقة فوانيس ليلا", category="musique"),
    tpl("generique-studio", keywords=["studio", "produit"],
        title_fr="Produit en studio", category="e-commerce"),
    tpl("doublon-a", keywords=["plage"], title_fr="Plage"),
    tpl("doublon-b", keywords=["plage"], title_fr="Plage"),
]

QUERIES = [
    "plage au crépuscule sans personnage pour un slow jam",
    "colier tenis eclat cadeau",                    # fautes de frappe
    "plage crepuscul sans personage",
    "مدينة قديمة أزقة فوانيس ليلا",                  # arabe
    "beach at sunset no people",                    # anglais
    "studio produit musique ambiance",              # génériques seuls
    "fusée astronaute lune espace décollage",       # hors catalogue
    "", "   ", "le la les",                         # vides / stopwords
    "plage plage plage crépuscule crépuscule",      # doublons
    "coucher de soleil sur le rivage",              # phrase
    "xyzzy qwerty inconnu",                         # aucun token connu
]


def signature(rows):
    return [(r["template"]["id"], r["score"], r["cosine"], r["coverage"],
             tuple(r["matched"]), tuple(r["missing"]), r["accepted"],
             r["reason"]) for r in rows]


class TestExactitudeRecherche(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base = sem.SemanticIndex(SYNTH)
        cls.fast = perf.FastIndex(SYNTH)

    def test_complet_identique_synthetique(self):
        for q in QUERIES:
            with self.subTest(q=q):
                self.assertEqual(signature(self.fast.search(q)),
                                 signature(self.base.search(q)))

    def test_top_k_est_prefixe_exact(self):
        for q in QUERIES:
            full = signature(self.base.search(q))
            for k in (0, 1, 2, 5, 100):
                with self.subTest(q=q, k=k):
                    self.assertEqual(
                        signature(self.fast.search(q, top_k=k)), full[:k])

    def test_extra_text_identique(self):
        for q, extra in [("plage", "crépuscule"), ("collier", "cadeau"),
                         ("", "plage nuit")]:
            with self.subTest(q=q, extra=extra):
                self.assertEqual(
                    signature(self.fast.search(q, extra)),
                    signature(self.base.search(q, extra)))

    def test_top_k_negatif_rejete(self):
        with self.assertRaises(ValueError):
            self.fast.search("plage", top_k=-1)

    def test_catalogue_reel_84_requetes(self):
        """Le vrai catalogue (lecture seule) + cas étiquetés du banc :
        zéro écart, P@1 identique avant/après."""
        idx = json.loads(perf.INDEX_PATH.read_bytes())
        base = sem.SemanticIndex(idx["templates"])
        fast = perf.FastIndex(idx["templates"])
        cases = perf._bench_cases()
        self.assertGreaterEqual(len(cases), 80)
        for _lang, q, _accept in cases:
            with self.subTest(q=q):
                self.assertEqual(signature(fast.search(q)),
                                 signature(base.search(q)))
                self.assertEqual(signature(fast.search(q, top_k=5)),
                                 signature(base.search(q))[:5])

        def p1(fn):
            pos = ok = 0
            for _lang, q, accept in cases:
                if not accept:
                    continue
                pos += 1
                top = fn(q)[0]["template"]
                blob = (top["id"] + " " +
                        (top.get("parent_template") or "")).lower()
                ok += any(a in blob for a in accept)
            return ok, pos
        self.assertEqual(p1(lambda q: fast.search(q, top_k=1)),
                         p1(lambda q: base.search(q)))

    def test_typo_candidates_identiques(self):
        idx = json.loads(perf.INDEX_PATH.read_bytes())
        base = sem.SemanticIndex(idx["templates"])
        fast = perf.FastIndex(idx["templates"])
        for tok in ("colier", "crepuscul", "restorant", "voitur",
                    "personage", "plage", "xyzzy", "ab", "phrase:plage"):
            with self.subTest(tok=tok):
                self.assertEqual(fast._typo_candidates(tok),
                                 base._typo_candidates(tok))


class TestLookup(unittest.TestCase):
    def test_lookup_o1_et_absent(self):
        fast = perf.FastIndex(SYNTH)
        self.assertEqual(fast.lookup("collier-tennis")["id"],
                         "collier-tennis")
        self.assertIsNone(fast.lookup("absent"))

    def test_lookup_doublon_premier_gagnant(self):
        dup = [tpl("meme", title_fr="premier"), tpl("meme", title_fr="second")]
        self.assertEqual(perf.FastIndex(dup).lookup("meme")["title_fr"],
                         "premier")


class TestCleCanonique(unittest.TestCase):
    def test_ordre_dict_et_set_indifferent(self):
        self.assertEqual(perf.canonical_key({"a": 1, "b": [2, 3]}),
                         perf.canonical_key({"b": [2, 3], "a": 1}))
        self.assertEqual(perf.canonical_key({"x": {3, 1, 2}}),
                         perf.canonical_key({"x": {2, 3, 1}}))

    def test_types_distincts_pas_de_collision(self):
        keys = {perf.canonical_key(v)
                for v in (1, "1", True, 1.0, [1], {"1": 1}, None, b"1")}
        self.assertEqual(len(keys), 8)

    def test_nfc_et_equivalences_documentees(self):
        self.assertEqual(perf.canonical_key("café"),          # composé
                         perf.canonical_key("café"))    # décomposé
        self.assertEqual(perf.canonical_key((1, 2)),
                         perf.canonical_key([1, 2]))          # tuple==list
        self.assertEqual(perf.canonical_key(-0.0),
                         perf.canonical_key(0.0))

    def test_refus_explicites(self):
        with self.assertRaises(ValueError):
            perf.canonical_key(float("nan"))
        with self.assertRaises(ValueError):
            perf.canonical_key(float("inf"))
        with self.assertRaises(TypeError):
            perf.canonical_key(object())

    def test_prefixe_domaine(self):
        self.assertNotEqual(perf.canonical_key({"a": 1}, prefix="render"),
                            perf.canonical_key({"a": 1}, prefix="query"))


class TestBoundedLRU(unittest.TestCase):
    def test_borne_entrees_et_eviction_lru(self):
        c = perf.BoundedLRU(max_entries=3, max_bytes=10 ** 6,
                            size_fn=lambda v: 1)
        for k in "abc":
            c.put(k, k.upper())
        self.assertEqual(c.get("a"), "A")       # a devient récent
        c.put("d", "D")                          # évince b (plus ancien)
        self.assertIsNone(c.get("b"))
        self.assertEqual(len(c), 3)
        self.assertEqual(c.stats()["evictions"], 1)

    def test_borne_octets(self):
        c = perf.BoundedLRU(max_entries=100, max_bytes=10,
                            size_fn=lambda v: v)
        c.put("a", 6)
        c.put("b", 6)                            # 12 > 10 -> a évincé
        self.assertIsNone(c.get("a"))
        self.assertLessEqual(c.stats()["bytes"], 10)

    def test_trop_gros_jamais_stocke(self):
        c = perf.BoundedLRU(max_entries=10, max_bytes=5,
                            size_fn=lambda v: v)
        self.assertFalse(c.put("gros", 99))
        self.assertEqual(len(c), 0)
        self.assertEqual(c.stats()["rejected_oversized"], 1)

    def test_remplacement_ajuste_octets(self):
        c = perf.BoundedLRU(max_entries=10, max_bytes=100,
                            size_fn=lambda v: v)
        c.put("a", 40)
        c.put("a", 10)
        self.assertEqual(c.stats()["bytes"], 10)
        self.assertEqual(len(c), 1)

    def test_bornes_invalides(self):
        with self.assertRaises(ValueError):
            perf.BoundedLRU(max_entries=0)
        with self.assertRaises(ValueError):
            perf.BoundedLRU(max_bytes=0)

    def test_thread_safe_bornes_respectees(self):
        c = perf.BoundedLRU(max_entries=50, max_bytes=500,
                            size_fn=lambda v: 10)

        def worker(n):
            for i in range(500):
                c.put(f"k{(n * 500 + i) % 200}", 10)
                c.get(f"k{i % 200}")
        threads = [threading.Thread(target=worker, args=(n,))
                   for n in range(4)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        s = c.stats()
        self.assertLessEqual(s["entries"], 50)
        self.assertLessEqual(s["bytes"], 500)


class TestCacheRequetes(unittest.TestCase):
    def test_resultat_identique_et_hit(self):
        fast = perf.FastIndex(SYNTH)
        r1 = fast.search_cached("plage crépuscule", top_k=3)
        r2 = fast.search_cached("plage crépuscule", top_k=3)
        self.assertEqual(signature(r1), signature(r2))
        self.assertEqual(signature(r1),
                         signature(fast.search("plage crépuscule", top_k=3)))
        self.assertEqual(fast.cache_stats()["hits"], 1)

    def test_mutation_appelant_ne_pollue_pas(self):
        fast = perf.FastIndex(SYNTH)
        r1 = fast.search_cached("plage", top_k=2)
        r1[0]["matched"].append("POLLUTION")
        r1[0]["score"] = -999
        r2 = fast.search_cached("plage", top_k=2)
        self.assertNotIn("POLLUTION", r2[0]["matched"])
        self.assertNotEqual(r2[0]["score"], -999)

    def test_cache_borne(self):
        fast = perf.FastIndex(SYNTH, query_cache_entries=4)
        for i in range(20):
            fast.search_cached(f"plage variante {i}", top_k=2)
        self.assertLessEqual(fast.cache_stats()["entries"], 4)


class TestEmpreinteEtCatalogue(unittest.TestCase):
    def test_empreinte_complete_voit_description(self):
        """Le trou historique : description changée, id/kw/titre idem ->
        ancienne empreinte aveugle, nouvelle empreinte différente."""
        a = copy.deepcopy(SYNTH)
        b = copy.deepcopy(SYNTH)
        b[0]["description_fr"] = "Description complètement différente"
        self.assertEqual(sem.fingerprint(a), sem.fingerprint(b))  # trou
        self.assertNotEqual(perf.catalog_fingerprint(a),
                            perf.catalog_fingerprint(b))

    def test_empreinte_stable_et_ordre_compte(self):
        self.assertEqual(perf.catalog_fingerprint(SYNTH),
                         perf.catalog_fingerprint(copy.deepcopy(SYNTH)))
        self.assertNotEqual(perf.catalog_fingerprint(SYNTH),
                            perf.catalog_fingerprint(SYNTH[::-1]))

    def _write_catalog(self, path, templates, extra=None):
        idx = {"templates": templates, "clips": []}
        if extra:
            idx.update(extra)
        path.write_text(json.dumps(idx, ensure_ascii=False),
                        encoding="utf-8")

    def test_catalog_cache_hit_et_rechargement(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "index.json"
            self._write_catalog(path, SYNTH)
            cache = perf.CatalogCache(path)
            idx1, fast1 = cache.get()
            idx2, fast2 = cache.get()
            self.assertIs(idx1, idx2)            # pas de relecture
            self.assertIs(fast1, fast2)
            self.assertEqual(cache.stats()["loads"], 1)
            self.assertEqual(cache.stats()["hits"], 1)
            # Changement hors templates : relu, index NON reconstruit.
            self._write_catalog(path, SYNTH, extra={"clips_count": 42})
            idx3, fast3 = cache.get()
            self.assertEqual(idx3["clips_count"], 42)
            self.assertIs(fast3, fast1)
            self.assertEqual(cache.stats()["rebuilds"], 1)
            # Changement de template : index reconstruit.
            changed = copy.deepcopy(SYNTH)
            changed[0]["description_fr"] = "Nouvelle description plage"
            self._write_catalog(path, changed)
            _idx4, fast4 = cache.get()
            self.assertIsNot(fast4, fast1)
            self.assertEqual(cache.stats()["rebuilds"], 2)

    def test_catalog_cache_verify_hash(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "index.json"
            self._write_catalog(path, SYNTH)
            cache = perf.CatalogCache(path, verify_hash=True)
            cache.get()
            cache.get()                          # même hash -> hit
            self.assertEqual(cache.stats()["loads"], 1)
            self.assertEqual(cache.stats()["hits"], 1)


if __name__ == "__main__":
    unittest.main(verbosity=2)
