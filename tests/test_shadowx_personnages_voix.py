#!/usr/bin/env python3
"""Tests volet C : bible personnages + routage voix banque."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import shadowx_personnages_voix as pv
from shadowx_voice_bank import BY_ID


class TestBible(unittest.TestCase):
    def test_blocked_never_servable_or_captioned(self):
        entries = {e["id"]: e for e in pv.bible()}
        for cid in ("qardoucha", "hajja-fatima", "yassine-souk",
                    "maimoun"):
            self.assertIn(cid, entries)
            self.assertTrue(entries[cid]["requires_cache_face"], cid)
            self.assertFalse(entries[cid]["servable"], cid)
            self.assertFalse(entries[cid]["caption_autorisee"], cid)

    def test_kardouch_distinct_from_juice_seller(self):
        entries = {e["id"]: e for e in pv.bible()}
        self.assertIn("kardouch", entries)
        self.assertIn("kardouch-vendeur-jus", entries)
        self.assertTrue(entries["kardouch"]["servable"])
        self.assertEqual(entries["kardouch"]["voix_banque_segments"],
                         ["qardouch-akaltaha"])
        self.assertGreaterEqual(
            len(entries["kardouch-vendeur-jus"]
                ["voix_banque_segments"]), 4)

    def test_audit_counts_and_bank_hash(self):
        out = pv.audit()
        self.assertTrue(out["banque_voix"]["ok"], out["banque_voix"])
        self.assertTrue(out["banque_voix"]["wav_hash_ok"])
        self.assertGreaterEqual(out["banque_voix"]["segments"], 11)
        self.assertFalse(out["published"])
        self.assertFalse(out["paid"])
        # Servables sans banque = audio cache d'origine ou L3,
        # jamais TTS : ils doivent être listés, pas masqués.
        self.assertIn("salma-tkchab",
                      out["servables_sans_voix_banque"])


class TestRoute(unittest.TestCase):
    def test_exact_replica_routes(self):
        seg = BY_ID["qardouch-akaltaha"]
        r = pv.route_voice("kardouch", requested_text=seg["text"])
        self.assertTrue(r["ok"], r)
        self.assertEqual(r["segment_id"], "qardouch-akaltaha")
        self.assertEqual(r["caption"], seg["text"])
        self.assertFalse(r["tts"])
        self.assertEqual(r["pitch_semitones"], 0)

    def test_invented_replica_refused_with_alternatives(self):
        r = pv.route_voice("kardouch",
                           requested_text="réplique jamais générée")
        self.assertFalse(r["ok"])
        self.assertEqual(r["route"], "replique_absente_banque")
        self.assertTrue(r["repliques_disponibles"])

    def test_blocked_character_refused(self):
        for cid in ("qardoucha", "hajja-fatima", "yassine-souk"):
            r = pv.route_voice(cid)
            self.assertFalse(r["ok"], cid)
            self.assertEqual(r["route"],
                             "bloque_requires_cache_face")

    def test_no_bank_no_tts_fallback(self):
        r = pv.route_voice("salma-tkchab")
        self.assertFalse(r["ok"])
        self.assertEqual(r["route"], "aucune_voix_banque")
        self.assertIn("TTS", r["raison"])

    def test_foreign_mouth_refused(self):
        r = pv.route_voice("kardouch", visual="autre-bouche")
        self.assertFalse(r["ok"])


class TestQcPlan(unittest.TestCase):
    def _good_shot(self):
        seg = BY_ID["qardouch-akaltaha"]
        return {"character_id": "kardouch",
                "segment_id": seg["id"], "caption": seg["text"],
                "visual": "source", "rights": "own"}

    def test_good_plan_go(self):
        self.assertEqual(pv.qc_plan([self._good_shot()])["verdict"],
                         "GO")

    def test_tts_clone_pitch_blocked(self):
        for extra in ({"tts": True}, {"clone": True},
                      {"voice_source": "edge_tts"},
                      {"pitch_semitones": 2}, {"tempo": 1.1}):
            shot = {**self._good_shot(), **extra}
            self.assertEqual(pv.qc_plan([shot])["verdict"], "NO-GO",
                             extra)

    def test_unknown_rights_quarantine(self):
        for rights in (None, "inconnu", "unknown", ""):
            shot = {**self._good_shot(), "rights": rights}
            qc = pv.qc_plan([shot])
            self.assertEqual(qc["verdict"], "NO-GO", rights)
            self.assertTrue(any(
                d["code"] == "droits_inconnus_quarantaine"
                for d in qc["defects"]))

    def test_caption_must_equal_voice_and_character(self):
        shot = {**self._good_shot(), "caption": "autre texte"}
        self.assertEqual(pv.qc_plan([shot])["verdict"], "NO-GO")
        shot = {**self._good_shot(),
                "character_id": "kardouch-vendeur-jus"}
        self.assertEqual(pv.qc_plan([shot])["verdict"], "NO-GO")

    def test_blocked_character_and_caption_name_blocked(self):
        seg = BY_ID["qardouch-akaltaha"]
        shot = {"character_id": "qardoucha", "caption": seg["text"],
                "visual": "source", "rights": "own"}
        self.assertEqual(pv.qc_plan([shot])["verdict"], "NO-GO")
        shot = {**self._good_shot(),
                "caption": "Hajja Fatima : " + seg["text"]}
        qc = pv.qc_plan([shot])
        self.assertEqual(qc["verdict"], "NO-GO")


class TestBrief(unittest.TestCase):
    def test_brief_blocked_only_no_invention(self):
        b = pv.brief_deblocage("qardoucha")
        self.assertTrue(b["ok"], b)
        self.assertFalse(b["published"])
        self.assertIn("hijab", b["prompt"])  # tenue déjà écrite
        self.assertTrue(any("droits" in c
                            for c in b["checklist_entree_cache"]))
        self.assertFalse(pv.brief_deblocage("kardouch")["ok"])
        self.assertFalse(pv.brief_deblocage("inconnu")["ok"])


if __name__ == "__main__":
    unittest.main()
