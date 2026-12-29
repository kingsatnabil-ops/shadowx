#!/usr/bin/env python3
"""Tests Axe 4 — styles animation-chibi + animation-cyberpunk.

Lancer : python3 test_styles_equipe4.py   (ou pytest)
Prouve : templates sains acceptés, copie/protégé rejetés (titre,
voix, tags, champ caché, renommage, non-déclaration), détection par
le contenu, sécurité mesurée, types invalides sans crash.
Aucun rendu, aucun réseau, 0 €.
"""
import ast
import copy
import unittest
from pathlib import Path

import shadowx_styles_equipe4 as eq4

CHIBI = "animation-chibi"
CYBER = "animation-cyberpunk"


def plan(sid):
    return copy.deepcopy(eq4.make_plan(sid))


class TestTemplatesSains(unittest.TestCase):
    def test_qc_zero_erreur_les_deux(self):
        for sid in (CHIBI, CYBER):
            with self.subTest(sid=sid):
                self.assertEqual(eq4.qc_style(plan(sid)), [])
                self.assertTrue(eq4.assert_qc(plan(sid)))
                self.assertEqual(eq4.validate_template(sid), [])

    def test_roles_exactes_et_beats_dates(self):
        for sid in (CHIBI, CYBER):
            with self.subTest(sid=sid):
                p = plan(sid)
                self.assertEqual([s["role"] for s in p["scenes"]],
                                 eq4.STYLES[sid]["roles"])
                self.assertEqual(
                    [b["role"] for b in eq4.BEATS[sid]],
                    eq4.STYLES[sid]["roles"])
                for beat, scene in zip(p["style"]["beats"],
                                       p["scenes"]):
                    self.assertAlmostEqual(beat["at_s"],
                                           scene["start"], places=3)
                    self.assertEqual(beat["tolerance_s"], 0.04)
                lo, hi = eq4.STYLES[sid]["duration"]
                self.assertTrue(lo <= p["video_dur"] <= hi)
                self.assertEqual(p["scenes"][0]["start"], 0.0)

    def test_chiffres_templates(self):
        chibi, cyber = plan(CHIBI), plan(CYBER)
        self.assertEqual(chibi["video_dur"], 22.6)
        self.assertEqual(cyber["video_dur"], 23.2)
        self.assertEqual(sum(len(s["shots"]) for s in chibi["scenes"]),
                         19)
        self.assertEqual(sum(len(s["shots"]) for s in cyber["scenes"]),
                         23)
        self.assertEqual(eq4.AMBIANCES[CHIBI]["bpm"], 118)
        self.assertEqual(eq4.AMBIANCES[CYBER]["bpm"], 132)

    def test_durees_voix_variables_restent_conformes(self):
        for sid in (CHIBI, CYBER):
            with self.subTest(sid=sid):
                p = eq4.make_plan(sid, [3.1, 3.0, 3.2, 3.4, 3.1, 3.3])
                self.assertEqual(eq4.qc_style(p), [])

    def test_make_plan_deterministe_et_isole(self):
        a, b = eq4.make_plan(CHIBI), eq4.make_plan(CHIBI)
        self.assertEqual(a, b)
        a["scenes"][0]["visual_tags"].append("muté")
        a["style"]["beats"][0]["at_s"] = 99
        self.assertNotIn("muté",
                         eq4.make_plan(CHIBI)["scenes"][0]
                         ["visual_tags"])
        self.assertEqual(eq4.BEATS[CHIBI][0]["at_s"], 0.0)

    def test_style_inconnu_leve(self):
        with self.assertRaises(ValueError):
            eq4.make_plan("animation-mecha")
        with self.assertRaises(ValueError):
            eq4.style_defaults("magical-girl")


class TestDetectionContenu(unittest.TestCase):
    def test_renomme_sans_bloc_detecte_par_roles(self):
        for sid in (CHIBI, CYBER):
            with self.subTest(sid=sid):
                p = plan(sid)
                p["title"] = "Vidéo sans nom"
                p["brand"] = "X"
                p["genre"] = "divers"
                p["subject_tags"] = []
                del p["style"]
                self.assertEqual(eq4.detect_style(p), sid)
                # Non déclaré = QC imposé quand même.
                self.assertTrue(any("non déclaré" in e
                                    for e in eq4.qc_style(p)))

    def test_signal_fort_titre_seul(self):
        p = {"title": "Mon épisode chibi du dimanche",
             "scenes": [{"role": "a", "text": "bonjour"}]}
        self.assertEqual(eq4.detect_style(p), CHIBI)
        p = {"title": "Course cyberpunk sous la pluie",
             "scenes": [{"role": "a", "text": "bonjour"}]}
        self.assertEqual(eq4.detect_style(p), CYBER)

    def test_signaux_faibles_sans_mot_du_genre(self):
        p = {"title": "Mini héros",
             "scenes": [{"role": "a",
                         "text": "proportions mini, grosse tête "
                                 "petit corps, cel-shading"}]}
        self.assertEqual(eq4.detect_style(p), CHIBI)
        p = {"title": "Ville future",
             "scenes": [{"role": "a",
                         "text": "pluie néon sur la mégacité, "
                                 "glitch dans le réseau futuriste"}]}
        self.assertEqual(eq4.detect_style(p), CYBER)

    def test_un_seul_signal_faible_ne_detecte_pas(self):
        p = {"title": "Clip néon",
             "scenes": [{"role": "a", "text": "lumières néon"}]}
        self.assertIsNone(eq4.detect_style(p))
        self.assertEqual(eq4.qc_style(p), [])

    def test_conflit_declare_existant_bloque(self):
        p = plan(CYBER)
        p["style"]["id"] = "gaming"  # style existant déclaré
        errs = eq4.qc_style(p)
        self.assertTrue(any("conflit de style" in e for e in errs))

    def test_conflit_entre_les_deux_nouveaux(self):
        p = plan(CHIBI)
        p["style"] = eq4.style_defaults(CYBER)
        errs = eq4.qc_style(p)
        self.assertTrue(any("conflit" in e or "non déclaré" in e
                            for e in errs))

    def test_ambiguite_chibi_et_cyberpunk(self):
        p = {"title": "Chibi cyberpunk",
             "scenes": [{"role": "a", "text": "bonjour"}]}
        self.assertTrue(any("ambigu" in e for e in eq4.qc_style(p)))


class TestRejetProtege(unittest.TestCase):
    TERMES = {
        CHIBI: ["Hello Kitty", "Pikachu", "Chiikawa", "Naruto",
                "Sanrio", "Doraemon"],
        CYBER: ["Night City", "Cyberpunk 2077", "Ghost in the Shell",
                "Akira", "Blade Runner", "Motoko Kusanagi"],
    }

    def test_terme_protege_dans_titre_rejete(self):
        for sid, termes in self.TERMES.items():
            for terme in termes:
                with self.subTest(sid=sid, terme=terme):
                    p = plan(sid)
                    p["title"] += f" — {terme}"
                    errs = eq4.qc_style(p)
                    self.assertTrue(
                        any("protégé" in e for e in errs), errs)
                    with self.assertRaises(ValueError):
                        eq4.assert_qc(p)

    def test_terme_protege_voix_tags_champ_cache(self):
        p = plan(CHIBI)
        p["scenes"][2]["voice"] += " Comme Pikachu !"
        self.assertTrue(any("protégé" in e for e in eq4.qc_style(p)))
        p = plan(CYBER)
        p["scenes"][0]["visual_tags"].append("night-city")
        self.assertTrue(any("protégé" in e for e in eq4.qc_style(p)))
        p = plan(CYBER)
        p["style"]["note_interne"] = "inspiré de Ghost in the Shell"
        self.assertTrue(any("protégé" in e for e in eq4.qc_style(p)))

    def test_copie_renommee_sans_declaration_rejetee(self):
        # Ni style déclaré, ni mot du genre : le terme protégé suffit.
        p = {"title": "Les aventures de Hello Kitty",
             "scenes": [{"role": "a", "text": "bonjour"}]}
        self.assertIsNone(eq4.detect_style(p))
        self.assertTrue(any("protégé" in e for e in eq4.qc_style(p)))
        p = {"title": "Bienvenue à Night City",
             "scenes": [{"role": "a", "text": "bonjour"}]}
        self.assertTrue(any("protégé" in e for e in eq4.qc_style(p)))

    def test_accents_et_tirets_ne_contournent_pas(self):
        p = plan(CHIBI)
        p["title"] = "HELLO-KITTY en fête"
        self.assertTrue(eq4.protected_hits(p))
        p = plan(CYBER)
        p["scenes"][1]["text"] = "Direction NIGHT-CITY !"
        self.assertTrue(eq4.protected_hits(p))

    def test_declaration_copie_rejetee(self):
        for champ, valeur in (("copied_content", True),
                              ("protected_ip", True),
                              ("original_characters", False),
                              ("ai_disclosed", False)):
            with self.subTest(champ=champ):
                p = plan(CHIBI)
                p["style"][champ] = valeur
                self.assertTrue(eq4.qc_style(p))

    def test_templates_propres_sans_terme_protege(self):
        for sid in (CHIBI, CYBER):
            with self.subTest(sid=sid):
                self.assertEqual(eq4.protected_hits(plan(sid)), [])


class TestSecuriteMesuree(unittest.TestCase):
    def test_chibi_gore_insulte_imitation_rejetes(self):
        for texte in ("Du sang partout dans le jardin",
                       "Pipo dit : tu es nul",
                       "Allez, sauter du toit, c'est rigolo",
                       "Suivre un inconnu pour un bonbon"):
            with self.subTest(texte=texte):
                p = plan(CHIBI)
                p["scenes"][1]["voice"] = texte
                self.assertTrue(any("sécurité" in e
                                    for e in eq4.qc_style(p)))

    def test_chibi_declaration_age_rejetee(self):
        for champ, valeur in (("tout_public", False), ("age_min", 13),
                              ("dangerous_imitation", True),
                              ("scary_intense", True)):
            with self.subTest(champ=champ):
                p = plan(CHIBI)
                p["style"][champ] = valeur
                self.assertTrue(eq4.qc_style(p))

    def test_cyber_piratage_gambling_rejetes(self):
        for texte in ("Il faut voler un mot de passe au serveur",
                       "On va contourner la sécurité du relais",
                       "Direction le casino de la Rive",
                       "Injecter un virus dans le réseau"):
            with self.subTest(texte=texte):
                p = plan(CYBER)
                p["scenes"][2]["voice"] = texte
                self.assertTrue(any("sécurité" in e
                                    or "légalité" in e
                                    for e in eq4.qc_style(p)))

    def test_cyber_flash_age_legalite_rejetes(self):
        for champ, valeur in (("max_flashes_per_s", 10),
                              ("age_min", 7),
                              ("characters_adult", False),
                              ("legal_access", False),
                              ("hacking_instructions", True),
                              ("photosensitivity_warning", False)):
            with self.subTest(champ=champ):
                p = plan(CYBER)
                p["style"][champ] = valeur
                self.assertTrue(eq4.qc_style(p))

    def test_explicite_rejete_les_deux(self):
        for sid in (CHIBI, CYBER):
            with self.subTest(sid=sid):
                p = plan(sid)
                p["scenes"][0]["text"] = "Scène de sexe"
                self.assertTrue(eq4.qc_style(p))


class TestStructureMesuree(unittest.TestCase):
    def test_role_echange_ou_scene_manquante(self):
        p = plan(CHIBI)
        p["scenes"][1], p["scenes"][2] = p["scenes"][2], p["scenes"][1]
        self.assertTrue(any("structure" in e or "timeline" in e
                            or "beats" in e for e in eq4.qc_style(p)))
        p = plan(CYBER)
        p["scenes"] = p["scenes"][:-1]
        self.assertTrue(eq4.qc_style(p))

    def test_beat_desaligne_rejete(self):
        p = plan(CYBER)
        p["style"]["beats"][3]["at_s"] += 0.5
        self.assertTrue(any("beats" in e for e in eq4.qc_style(p)))

    def test_duree_bpm_musique_disclosure(self):
        p = eq4.make_plan(CHIBI, [6.0] * 6)
        self.assertTrue(any("durée" in e or "trop longue" in e
                            for e in eq4.qc_style(p)))
        p = plan(CYBER)
        p["style"]["bpm"] = 90
        self.assertTrue(any("bpm" in e for e in eq4.qc_style(p)))
        p = plan(CYBER)
        p["style"]["music_ambiance"] = "gaming"
        self.assertTrue(any("ambiance" in e for e in eq4.qc_style(p)))
        p = plan(CHIBI)
        p["style"]["disclosure"] = "Vidéo sympa"
        self.assertTrue(any("disclosure" in e
                            for e in eq4.qc_style(p)))

    def test_tags_apparence_plans_voix_intensite(self):
        p = plan(CHIBI)
        for s in p["scenes"]:
            s["visual_tags"] = [t for t in s["visual_tags"]
                                if t != "cel-shading"]
        self.assertTrue(any("cel-shading" in e
                            for e in eq4.qc_style(p)))
        p = plan(CYBER)
        for s in p["scenes"][1:]:
            s["appearance"]["Mara"] = "autre veste"
        self.assertTrue(any("apparence" in e for e in eq4.qc_style(p)))
        p = plan(CYBER)
        for s in p["scenes"]:
            s["shots"] = [s["dur"]]
        self.assertTrue(any("plans" in e for e in eq4.qc_style(p)))
        p = plan(CHIBI)
        for s in p["scenes"]:
            s["speaker"] = "Pipo"
        self.assertTrue(any("dialogues" in e for e in eq4.qc_style(p)))
        p = plan(CYBER)
        for s in p["scenes"]:
            s["motion"]["intensity"] = 0.2
        self.assertTrue(any("rythme" in e for e in eq4.qc_style(p)))
        p = plan(CHIBI)
        p["scenes"][3]["sfx"] = ""
        self.assertTrue(any("SFX" in e for e in eq4.qc_style(p)))
        p = plan(CHIBI)
        p["scenes"][0]["voice_dur"] = 99
        self.assertTrue(any("voix" in e for e in eq4.qc_style(p)))

    def test_marqueurs_propres_aux_styles(self):
        p = plan(CHIBI)
        p["scenes"][3]["text"] = "La goutte rebondit"
        p["scenes"][3]["voice"] = "La goutte rebondit sur le bonnet."
        self.assertTrue(any("gag" in e for e in eq4.qc_style(p)))
        p = plan(CYBER)
        p["scenes"][3]["visual_tags"].remove("glitch")
        self.assertTrue(any("glitch" in e for e in eq4.qc_style(p)))
        p = plan(CYBER)
        p["scenes"][4]["visual_tags"].remove("sakuga")
        self.assertTrue(any("sakuga" in e for e in eq4.qc_style(p)))


class TestRobustesseEtBranchement(unittest.TestCase):
    def test_types_invalides_sans_crash(self):
        self.assertTrue(eq4.qc_style(None))
        self.assertTrue(eq4.qc_style("pas un plan"))
        self.assertIsNone(eq4.detect_style(None))
        self.assertEqual(eq4.protected_hits(None), [])
        p = plan(CHIBI)
        p["scenes"] = "cassé"
        self.assertTrue(eq4.qc_style(p))
        p = plan(CYBER)
        p["style"]["bpm"] = "vite"
        p["style"]["beats"] = {"pas": "une liste"}
        p["scenes"][0]["motion"] = "fort"
        p["scenes"][1]["dur"] = None
        self.assertTrue(eq4.qc_style(p))  # erreurs, pas d'exception

    def test_registration_patch_sans_collision(self):
        patch = eq4.registration_patch()
        for cle in ("STYLE_SPECS", "DEMOS", "AMBIANCES", "BEATS"):
            self.assertEqual(sorted(patch[cle]), [CHIBI, CYBER])
            self.assertTrue(set(patch[cle]).isdisjoint(
                eq4.EXISTING_STYLES))
        self.assertEqual(len(eq4.EXISTING_STYLES), 21)
        # Fusion simulée : aucun écrasement des 21 existants.
        specs = {sid: {} for sid in eq4.EXISTING_STYLES}
        specs.update(patch["STYLE_SPECS"])
        self.assertEqual(len(specs), 23)
        # Copies profondes : muter le patch ne touche pas le module.
        patch["DEMOS"][CHIBI]["brand"] = "muté"
        self.assertEqual(eq4.DEMOS[CHIBI]["brand"], "Pipo Nuage")

    def test_module_stdlib_uniquement(self):
        source = Path(eq4.__file__).read_text(encoding="utf-8")
        imports = {n.names[0].name.split(".")[0]
                   for n in ast.walk(ast.parse(source))
                   if isinstance(n, (ast.Import, ast.ImportFrom))
                   for _ in [0]}
        self.assertLessEqual(imports, {"copy", "re", "statistics",
                                       "unicodedata"})

    def test_lexique_ampleur(self):
        self.assertGreaterEqual(len(eq4.PROTECTED_LEXICON[CHIBI]), 40)
        self.assertGreaterEqual(len(eq4.PROTECTED_LEXICON[CYBER]), 45)


if __name__ == "__main__":
    unittest.main(verbosity=2)
