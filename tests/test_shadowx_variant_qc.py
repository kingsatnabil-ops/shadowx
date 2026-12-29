"""Variantes cache rejetées 26 déc. 2026 : lip-sync/nouveauté/cadrage."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import shadowx_variant_qc as V  # noqa: E402
import shadowx_cache_recompose as R  # noqa: E402
from shadowx_learn import check_plan_learned, load_rules  # noqa: E402

SHOTS3 = [{"scale": "large", "crop": "centre", "dur": 3.0},
          {"scale": "punch", "crop": "gauche", "dur": 3.0},
          {"scale": "punch", "crop": "droite", "dur": 3.0}]


def tts_plan(**kw):
    plan = {"kind": "cache_variant", "source_style": "sketch-darija",
            "dialogue_source": "tts_new", "mouth_visible": True,
            "dialogue_overlap_ratio": 0.1, "new_captions": True,
            "segments": 3, "shots": list(SHOTS3)}
    plan.update(kw)
    return plan


class TestVariantQC(unittest.TestCase):
    def test_plan_rejete_no_go_3_regles(self):
        r = V.evaluate_variant(V.rejected_variants_plan())
        self.assertEqual(r["verdict"], "NO-GO")
        self.assertEqual({d["check"] for d in r["defects"]},
                         {"variant_lipsync_measured",
                          "variant_novelty_min",
                          "variant_framing_diversity"})
        self.assertEqual(r["novelty"]["score"], 40)

    def test_tts_sans_preuve_refuse_meme_nouveau_et_cadre(self):
        r = V.evaluate_variant(tts_plan())
        self.assertEqual(r["verdict"], "NO-GO")
        self.assertEqual([d["code"] for d in r["defects"]],
                         ["tts_on_cache_mouths"])

    def test_tts_approximatif_refuse_meme_avec_chiffres(self):
        r = V.evaluate_variant(tts_plan(lip_sync={
            "measured": True, "method": "syncnet", "lse_c": 7.0,
            "lse_d": 7.0, "note": "approximatif"}))
        self.assertEqual(r["verdict"], "NO-GO")

    def test_tts_preuve_syncnet_ok(self):
        r = V.evaluate_variant(tts_plan(lip_sync={
            "measured": True, "method": "syncnet",
            "lse_c": 6.5, "lse_d": 7.5}))
        self.assertEqual(r["verdict"], "GO", r["defects"])

    def test_tts_preuve_offset_ok_et_insuffisante_refusee(self):
        ok = V.evaluate_variant(tts_plan(lip_sync={
            "measured": True, "method": "mouth_offset",
            "offset_ms": 25, "coverage": 0.95}))
        self.assertEqual(ok["verdict"], "GO", ok["defects"])
        ko = V.evaluate_variant(tts_plan(lip_sync={
            "measured": True, "method": "mouth_offset",
            "offset_ms": 120, "coverage": 0.95}))
        self.assertEqual(ko["verdict"], "NO-GO")

    def test_audio_cache_original_exempte_lipsync(self):
        r = V.evaluate_variant(tts_plan(dialogue_source="cache_audio",
                                        dialogue_overlap_ratio=None))
        self.assertEqual(r["verdict"], "GO", r["defects"])

    def test_bouche_non_visible_declaree_exemptee(self):
        r = V.evaluate_variant(tts_plan(mouth_visible=False))
        self.assertEqual(r["verdict"], "GO", r["defects"])

    def test_meme_cadrage_refuse(self):
        r = V.evaluate_variant(tts_plan(
            dialogue_source="cache_audio", dialogue_overlap_ratio=None,
            shots=[{"scale": "large", "crop": "centre", "dur": 9.0}]))
        self.assertEqual(r["verdict"], "NO-GO")
        self.assertIn("variant_same_framing",
                      {d["code"] for d in r["defects"]})

    def test_cadrage_non_mesure_refuse(self):
        plan = tts_plan(dialogue_source="cache_audio",
                        dialogue_overlap_ratio=None)
        del plan["shots"]
        self.assertEqual(V.evaluate_variant(plan)["verdict"], "NO-GO")

    def test_nouveaute_faible_voix_captions_seules_refusee(self):
        # Le défaut exact rejeté : dialogue neuf + captions, rien d'autre.
        plan = V.rejected_variants_plan()
        plan["nature"] = "variante cache"
        plan["lip_sync"] = {"measured": True, "method": "syncnet",
                            "lse_c": 7.0, "lse_d": 7.0}
        r = V.evaluate_variant(plan)
        self.assertEqual(r["verdict"], "NO-GO")
        self.assertIn("variant_novelty_weak",
                      {d["code"] for d in r["defects"]})

    def test_dialogue_quasi_identique_refuse(self):
        r = V.evaluate_variant(tts_plan(
            dialogue_overlap_ratio=0.9, lip_sync={
                "measured": True, "method": "syncnet",
                "lse_c": 7.0, "lse_d": 7.0}))
        self.assertEqual(r["verdict"], "NO-GO")

    def test_renommer_ne_contourne_pas(self):
        plan = tts_plan()
        del plan["kind"]
        self.assertTrue(V.is_cache_variant(plan))
        self.assertEqual(V.evaluate_variant(plan)["verdict"], "NO-GO")

    def test_sketchs_recompose_passent_la_porte(self):
        for name, segs in R.SKETCHS.items():
            r = V.evaluate_variant(R.variant_plan(name, segs))
            self.assertEqual(r["verdict"], "GO", (name, r["defects"]))
            self.assertGreaterEqual(r["novelty"]["distinct_framings"], 2)

    def test_regles_apprises_bloquantes(self):
        checks = {r["check"] for r in load_rules()}
        self.assertTrue({"variant_lipsync_measured",
                         "variant_novelty_min",
                         "variant_framing_diversity"} <= checks)
        errs = check_plan_learned(V.rejected_variants_plan())
        self.assertGreaterEqual(len(errs), 3)
        good = R.variant_plan("sketch-couple-telecommande",
                              R.SKETCHS["sketch-couple-telecommande"])
        self.assertEqual(
            [e for e in check_plan_learned(good) if "variante" in e], [])

    def test_status_doctor(self):
        self.assertTrue(V.status()["ok"])


if __name__ == "__main__":
    unittest.main()
