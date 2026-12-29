"""Nouveauté bloquante vs historique (rejet Nabil 26 déc. 2026).

Versions identiques/cosmétiques refusées, réassemblage à moitié neuf
et vidéo vraiment neuve acceptés, mesure absente refusée.
"""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import shadowx_novelty as N  # noqa: E402


def video(vid, plans, repliques=None, cadrages=None, decor="cuisine",
          grade="chaud"):
    repliques = repliques or [f"réplique {p}" for p in plans]
    cadrages = cadrages or ["large centre"] * len(plans)
    return {"id": vid, "shots": [
        {"plan_id": p, "texte": r, "cadrage": c,
         "decor": decor, "grade": grade}
        for p, r, c in zip(plans, repliques, cadrages)]}


OLD = video("ancienne", ["a", "b", "c", "d"])


def codes(result):
    return {d["code"] for d in result["defects"]}


class TestNovelty(unittest.TestCase):
    def test_identique_refusee_nouveaute_zero(self):
        r = N.evaluate_novelty(video("copie", ["a", "b", "c", "d"]),
                               [OLD])
        self.assertEqual(r["verdict"], "NO-GO")
        self.assertEqual(r["novelty"], 0.0)
        self.assertIn("novelty_core_identical", codes(r))
        self.assertIn("novelty_same_montage", codes(r))
        self.assertIn("novelty_too_low", codes(r))

    def test_grade_seul_refuse(self):
        r = N.evaluate_novelty(
            video("regrade", ["a", "b", "c", "d"], grade="froid"),
            [OLD])
        self.assertEqual(r["verdict"], "NO-GO")
        self.assertEqual(r["novelty"], 8.0)

    def test_cosmetique_complet_refuse(self):
        # Cadrage + décor + grade neufs, même blague même ordre : 30.
        r = N.evaluate_novelty(video(
            "cosmetique", ["a", "b", "c", "d"],
            cadrages=["punch gauche"] * 4, decor="salon",
            grade="froid"), [OLD])
        self.assertEqual(r["verdict"], "NO-GO")
        self.assertEqual(r["novelty"], 30.0)

    def test_dialogue_neuf_meme_montage_refuse(self):
        # Le cas rejeté 26 déc. : voix/dialogue neufs, mêmes plans,
        # même ordre, même cadrage.
        r = N.evaluate_novelty(video(
            "tts-neuf", ["a", "b", "c", "d"],
            repliques=["autre blague 1", "autre blague 2",
                       "autre blague 3", "autre blague 4"]), [OLD])
        self.assertEqual(r["verdict"], "NO-GO")
        self.assertEqual(r["novelty"], 25.0)
        self.assertIn("novelty_same_montage", codes(r))

    def test_reordonner_meme_blague_refuse_meme_cosmetique(self):
        # Nouveauté brute > 40 mais coeur identique : bloqué quand même.
        r = N.evaluate_novelty(video(
            "reordonne", ["d", "c", "b", "a"],
            repliques=[f"réplique {p}" for p in "dcba"],
            cadrages=["punch gauche"] * 4, decor="salon",
            grade="froid"), [OLD])
        self.assertGreaterEqual(r["novelty"], N.NOVELTY_MIN)
        self.assertEqual(r["verdict"], "NO-GO")
        self.assertEqual(codes(r), {"novelty_core_identical",
                                    "novelty_core_unchanged"})

    def test_reassemblage_moitie_neuf_accepte(self):
        # Type recettes cache-versions : 2/4 segments repris, ordre
        # nouveau, cadrages/grade neufs, même décor.
        r = N.evaluate_novelty(video(
            "v-recette", ["e", "a", "f", "d"],
            repliques=["nouveau gag", "réplique a",
                       "autre gag", "réplique d"],
            cadrages=["large centre", "punch gauche",
                      "punch droite", "large centre"],
            grade="froid"), [OLD])
        self.assertEqual(r["verdict"], "GO", r["defects"])
        self.assertGreaterEqual(r["novelty"], N.NOVELTY_MIN)
        self.assertEqual(r["nearest"]["axes"]["plans"], 0.5)

    def test_video_neuve_meme_decor_acceptee(self):
        r = N.evaluate_novelty(video(
            "neuve", ["e", "f", "g", "h"],
            cadrages=["punch droite"] * 4, grade="froid"), [OLD])
        self.assertEqual(r["verdict"], "GO", r["defects"])
        self.assertGreater(r["novelty"], 80)

    def test_plus_proche_voisin_bloque_pas_la_moyenne(self):
        loin = video("loin", ["w", "x", "y", "z"], decor="plage")
        copie = video("copie", ["a", "b", "c", "d"])
        r = N.evaluate_novelty(copie, [loin, OLD])
        self.assertEqual(r["verdict"], "NO-GO")
        self.assertEqual(r["nearest"]["id"], "ancienne")

    def test_mesure_absente_refusee(self):
        incomplet = {"id": "recette", "segments": ["e", "f", "g"]}
        r = N.evaluate_novelty(incomplet, [OLD])
        self.assertEqual(r["verdict"], "NO-GO")
        self.assertIn("novelty_unmeasured", codes(r))
        # Ancienne sans empreinte complète : nouveauté non prouvable.
        r2 = N.evaluate_novelty(video("neuve", ["e", "f", "g", "h"]),
                                [incomplet])
        self.assertEqual(r2["verdict"], "NO-GO")
        self.assertIn("novelty_unmeasured", codes(r2))

    def test_historique_vide_empreinte_complete_go(self):
        r = N.evaluate_novelty(video("premiere", ["a", "b"]), [])
        self.assertEqual(r["verdict"], "GO")
        self.assertIsNone(r["novelty"])

    def test_normalisation_replique_ponctuation_casse(self):
        a = video("a", ["a"], repliques=["Écoute, ça va ?!"])
        b = video("b", ["a"], repliques=["ecoute ca va"])
        self.assertEqual(N.similarity_axes(a, b)["repliques"], 1.0)

    def test_meme_source_bornes_differentes_plans_differents(self):
        def src(vid, start, end):
            return {"id": vid, "shots": [
                {"source": "clip.mp4", "start_s": start,
                 "end_s": end, "texte": "même mot",
                 "cadrage": "large", "decor": "cuisine",
                 "grade": "chaud"}]}
        sims = N.similarity_axes(src("a", 0.0, 2.0), src("b", 5.0, 7.0))
        self.assertEqual(sims["plans"], 0.0)
        self.assertEqual(sims["repliques"], 1.0)

    def test_rapport_cache_versions_lu(self):
        rapport = {"name": "v1", "decor": "cuisine", "grade": "chaud",
                   "cadrage": "large centre",
                   "dialogues": [
                       {"segment_id": "s1", "texte": "مين كسب؟"},
                       {"segment_id": "s2", "texte": "أنا!"}]}
        fp = N.fingerprint(rapport)
        self.assertEqual(fp["missing"], [])
        self.assertEqual(fp["axes"]["plans"], ["s1", "s2"])

    def test_recettes_cache_versions_pas_bloquees(self):
        # Calibration réelle : les 4 recettes du 26 déc., cadrages en
        # rotation et grade par recette comme au rendu, même décor
        # supposé (pire cas) — aucune paire ne doit être bloquée.
        from shadowx_cache_versions import RECIPES
        rotations = [["large", "punch-g", "punch-d", "serre"],
                     ["punch-g", "punch-d", "serre", "large"],
                     ["punch-d", "serre", "large", "punch-g"],
                     ["serre", "large", "punch-g", "punch-d"]]
        fps = [{"id": r["name"], "segments": r["segments"],
                "cadrages": rotations[i][:len(r["segments"])],
                "decor": "mix", "grade": f"grade-{i}"}
               for i, r in enumerate(RECIPES)]
        for i, cand in enumerate(fps):
            history = fps[:i] + fps[i + 1:]
            r = N.evaluate_novelty(cand, history)
            self.assertEqual(r["verdict"], "GO",
                             (cand["id"], r["novelty"], r["defects"]))

    def test_assert_novel_leve_et_status(self):
        with self.assertRaises(SystemExit):
            N.assert_novel(video("copie", ["a", "b", "c", "d"]), [OLD])
        self.assertTrue(N.status()["ok"])


if __name__ == "__main__":
    unittest.main()
