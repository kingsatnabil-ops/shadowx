import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import shadowx_personnages_equipe2 as e2


class PersonnagesEquipe2(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.reg = e2.effective_registry()
        cls.chars = cls.reg["characters"]
        cls.by_id = {p["id"]: p for p in cls.chars}

    def test_registre_8_et_kardouch_singe_prouve(self):
        self.assertEqual(len(self.chars), 9)
        ev = self.reg["kardouch_evidence"]
        self.assertTrue(ev["ok"], ev)
        self.assertTrue(all(ev["checks"].values()))
        k = self.by_id["kardouch"]
        self.assertFalse(k["requires_cache_face"])
        self.assertEqual(k["voice_pitch_semitones"], 0.0)
        self.assertEqual(k["name"], "قردوش")
        self.assertIn("singe", k["tenue"])
        self.assertIn("hoodie marron", k["tenue"])
        self.assertIn("قردوش", k["dialogue"])
        # Ancien vendeur renommé distinct, preuve séparée.
        v = self.by_id["kardouch-vendeur-jus"]
        self.assertTrue(self.reg["vendeur_evidence"]["ok"])
        self.assertFalse(v["requires_cache_face"])
        self.assertIn("tablier vert", v["tenue"])
        self.assertNotEqual(k["name"], v["name"])
        self.assertEqual(len(k["exact_lines"]), 3)

    def test_overlay_ne_reecrit_pas_le_registre(self):
        before = e2.REGISTRY.read_bytes()
        e2.effective_registry()
        self.assertEqual(e2.REGISTRY.read_bytes(), before)

    def test_preuve_fausse_kardouch_reste_bloque(self):
        with tempfile.TemporaryDirectory() as tmp:
            clip = Path(tmp) / "clip.mp4"
            clip.write_bytes(b"pas le vrai clip")
            rapport = Path(tmp) / "rapport.json"
            rapport.write_text(json.dumps({
                "verdict_ingest": "GO", "published": False,
                "sha256": "0" * 64,
                "qc_mesure": {"verdict": "GO", "critical": 0, "major": 0,
                              "duration_s": 9.0},
                "sous_titres_arabes_exacts": [
                    {"texte": "أنا قردوش"}, {"texte": "أكلتها"},
                    {"texte": "تانية"}]}), encoding="utf-8")
            ev = e2.verify_kardouch_evidence(clip, rapport)
            self.assertFalse(ev["ok"])
            self.assertFalse(ev["checks"]["hash_clip"])
            reg = e2.effective_registry(clip=clip, rapport=rapport)
            k = next(p for p in reg["characters"] if p["id"] == "kardouch")
            self.assertTrue(k["requires_cache_face"])
            with self.assertRaises(ValueError):
                e2.assert_renderable(k)

    def test_hajja_yassine_bloques_rendu_et_caption(self):
        for pid in ("hajja-fatima", "yassine-souk"):
            p = self.by_id[pid]
            self.assertTrue(p["requires_cache_face"])
            with self.assertRaises(ValueError):
                e2.assert_renderable(p, registry_chars=self.chars)
        # Caption nommant un absent sur le clip de Kardouch : refusee.
        with self.assertRaises(ValueError):
            e2.assert_renderable(self.by_id["kardouch"],
                                 caption="Hajja Fatima arrive",
                                 registry_chars=self.chars)

    def test_caption_kardouch_exacte_seulement(self):
        k = self.by_id["kardouch"]
        self.assertTrue(e2.assert_renderable(
            k, caption=k["exact_lines"][0], registry_chars=self.chars))
        with self.assertRaises(ValueError):
            e2.assert_renderable(k, caption="قردوش vend du jus",
                                 registry_chars=self.chars)

    def test_variantes_kardouch_distinctes_3_axes_qc_go(self):
        kv = e2.kardouch_variants(self.chars)
        self.assertEqual(kv["qc_cast"]["verdict"], "GO", kv["qc_cast"])
        self.assertEqual(kv["qc_variants"]["verdict"], "GO", kv["qc_variants"])
        for pair, d in kv["deltas"].items():
            self.assertGreaterEqual(d["distance"], 1.0, pair)
            self.assertTrue(d["caractere"], pair)
        # Mots verrouilles : le caractere ne change pas la replique exacte.
        for v in kv["variants"]:
            self.assertEqual(v["dialogue"], kv["base"]["dialogue"])
            self.assertFalse(v["requires_cache_face"])

    def test_bornes_dures_refus(self):
        k = self.by_id["kardouch"]
        bad = [
            {"voice_pitch_semitones": 3.5},      # borne equipe2 (absolue: 4)
            {"voice_pitch_semitones": 9.0},
            {"voice_rate": 1.30},
            {"voice_rate": 0.80},
            {"physique_zoom": 1.30},
            {"physique_zoom": 0.90},
            {"physique_hue_deg": 40.0},
            {"physique_saturation": 1.5},
            {"physique_contrast": 1.3},
            {"voice_pitch_semitones": float("nan")},
            {"voice_pitch_semitones": float("inf")},
            {"voice_pitch_semitones": True},
            {"voice_pitch_semitones": "grave"},
            {"traits": ["inconnu"]},
            {"traits": []},
            {"traits": ["drole", "drole"]},
            {"pitch": -2.0},                     # cle inconnue / faute frappe
            {"morphing_visage": 1.0},
        ]
        for changes in bad:
            with self.assertRaises(ValueError, msg=str(changes)):
                e2.make_variant(k, **changes)

    def test_bornes_exactes_acceptees(self):
        k = self.by_id["kardouch"]
        v = e2.make_variant(k, id="kardouch-limite", traits=["sage"],
                            voice_pitch_semitones=-3.0, voice_rate=0.92,
                            physique_zoom=1.15, physique_hue_deg=-25.0,
                            physique_saturation=1.20,
                            physique_contrast=1.10)
        self.assertEqual(v["id"], "kardouch-limite")
        self.assertEqual(len(v["fingerprint"]), 16)

    def test_variante_copie_non_distincte(self):
        k = self.by_id["kardouch"]
        copie = e2.make_variant(k, id="kardouch-copie")
        qc = e2.qc_variants([k, copie])
        self.assertEqual(qc["verdict"], "NO-GO")
        codes = {d["code"] for d in qc["defects"]}
        self.assertIn("voice_not_distinct", codes)
        self.assertIn("physique_not_distinct", codes)

    def test_fiche_generee_deterministe_coherente(self):
        a = e2.generate_fiche(7, self.chars)
        b = e2.generate_fiche(7, self.chars)
        self.assertEqual(a, b)
        existing = {p["name"].lower() for p in self.chars}
        self.assertNotIn(a["name"].lower(), existing)
        # Role/tenue/nom coherents entre fiche et brief (bug re-tirage corrige).
        prompt = a["brief_entree_cache"]["prompt"]
        self.assertIn(a["name"], prompt)
        self.assertIn(a["role"], prompt)
        self.assertIn(a["tenue"], prompt)
        self.assertIn(a["dialogue_brief"], prompt)
        self.assertTrue(a["requires_cache_face"])
        self.assertFalse(a["renderable"])
        self.assertEqual(a["statut"], "en_attente_entree_cache")
        self.assertEqual(a["cout_generation_actuel"], 0)
        self.assertIn("qc_entree", a["brief_entree_cache"])
        with self.assertRaises(ValueError):
            e2.assert_renderable(a, registry_chars=self.chars)

    def test_fiches_graines_variees_dans_les_bornes(self):
        names = set()
        for seed in range(30):
            f = e2.generate_fiche(seed, self.chars)
            names.add(f["name"])
            for key, (lo, hi) in e2.BOUNDS2.items():
                self.assertTrue(lo <= f[key] <= hi, (seed, key, f[key]))
            self.assertIsNotNone(f["distance_min_registre"])
        self.assertGreaterEqual(len(names), 5)
        for bad_seed in (-1, 1_000_000, True, "7", 1.5):
            with self.assertRaises(ValueError):
                e2.generate_fiche(bad_seed, self.chars)

    def test_aucun_reseau_ni_publication_dans_module(self):
        src = (ROOT / "shadowx_personnages_equipe2.py").read_text(
            encoding="utf-8")
        for banned in ("urllib", "requests.", "http://", "https://",
                       "gemini.google.com"):
            self.assertNotIn(banned, src)


if __name__ == "__main__":
    unittest.main()
