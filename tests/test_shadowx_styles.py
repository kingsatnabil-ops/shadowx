#!/usr/bin/env python3
"""22 styles ShadowX (25 déc. 2026) : templates conformes OK, défauts
de structure rejetés (QC + auto-learn), échappatoire par omission
d'étiquette rejetée, plans commerce/café non concernés."""
import copy, sys, unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
try:
    import PIL  # noqa
except ImportError:
    raise unittest.SkipTest("Pillow absent (clone propre CI)")

from shadowx_styles import DEMOS, make_plan, frame
from shadowx_qc import (qc_plan, qc_style, detect_style, STYLE_SPECS,
                        style_defaults)
from shadowx_audio_pro import AMBIANCES
from shadowx_learn import check_plan_learned

# Durées voix réalistes par style (chute sketch courte, mélodrame long).
DURS = {"sketch-darija": [3.5, 3.5, 3.5, 3.5, 3.0, 1.6],
        "melodrame-3d": [7.5] * 6, "action": [3.0] * 6}


def plan_of(sid):
    return make_plan(sid, DURS.get(sid, [2.6] * len(DEMOS[sid]["scenes"])))


class TestStyles(unittest.TestCase):
    def test_22_styles_templates_conformes(self):
        self.assertEqual(set(DEMOS), set(STYLE_SPECS))
        for sid in DEMOS:
            plan = plan_of(sid)
            self.assertEqual(qc_plan(plan), [], sid)
            self.assertIn(sid, AMBIANCES)  # ambiance dédiée

    def test_defauts_structure_rejetes(self):
        for sid in DEMOS:
            plan = plan_of(sid)
            bad = copy.deepcopy(plan)
            bad["scenes"][1]["role"] = "fin"  # casse la séquence requise
            bad["scenes"][2]["motion"]["intensity"] = 0.0
            errs = qc_plan(bad)
            self.assertTrue(any(f"style {sid}" in e for e in errs),
                            (sid, errs))
            self.assertTrue(any(e.startswith("appris[") for e in errs),
                            (sid, errs))

    def test_echappatoire_sans_bloc_style(self):
        for sid in DEMOS:
            plan = plan_of(sid)
            del plan["style"]  # le titre/genre suffit à détecter
            self.assertEqual(detect_style(plan), sid)
            self.assertTrue(any("non déclaré" in e
                                for e in qc_style(plan)), sid)

    def test_specificites_bloquantes(self):
        cases = []
        p = make_plan("clip-musical", [2.6] * 5)
        p["style"]["refrain_start_s"] = 14
        cases.append(p)
        p = make_plan("pub-produit", [2.6] * 5)
        p["scenes"][2]["text"] = "Le meilleur, garanti !"
        cases.append(p)
        p = make_plan("tutoriel", [2.6] * 5)
        p["scenes"][2]["step"] = 7
        cases.append(p)
        p = make_plan("vlog", [2.6] * 5)
        del p["style"]["sponsored_declared"]
        cases.append(p)
        p = plan_of("sketch-darija")
        p["style"]["copied_content"] = True
        cases.append(p)
        p = plan_of("melodrame-3d")
        p["style"]["cliffhanger"] = False
        cases.append(p)
        p = plan_of("action")
        p["style"]["martial_arts"] = ["kung-fu"]  # karaté manquant
        cases.append(p)
        p = plan_of("action")
        p["style"]["no_gore"] = False
        cases.append(p)
        # 10 styles ajoutés (équipe 4 agents) : sécurité bloquante.
        for sid, mutate in (
                ("horreur", lambda p: p["style"].update(age_min=7)),
                ("romance", lambda p: p["style"].update(consent=False)),
                ("sport", lambda p: p["scenes"][1].update(
                    voice="On commence directement, très fort.")),
                ("voyage", lambda p: p["style"].pop("sponsored_declared")),
                ("cuisine", lambda p: p["style"].update(allergens=[])),
                ("education", lambda p: p["style"].update(source="")),
                ("news", lambda p: p["style"].update(source_name="")),
                ("gaming", lambda p: p["style"].update(gambling=True)),
                ("animaux", lambda p: p["style"].update(welfare=False)),
                ("motivation", lambda p: p["style"].update(
                    promise_gain_health=True)),
                ("ninja", lambda p: p["style"].update(protected_ip=True)),
                ("animation-ninja",
                 lambda p: p["style"]["animation"].update(cel_shading=False))):
            p = plan_of(sid)
            mutate(p)
            cases.append(p)
        for plan in cases:
            self.assertTrue(qc_style(plan), plan["genre"])

    def test_durees_styles_tiktok_action(self):
        bornes = {"sketch-darija": (14, 25), "melodrame-3d": (45, 65),
                  "action": (18, 35), "horreur": (15, 35),
                  "romance": (18, 40), "sport": (15, 35),
                  "voyage": (18, 45), "cuisine": (18, 50),
                  "education": (18, 55), "news": (15, 40),
                  "gaming": (15, 40), "animaux": (15, 40),
                  "motivation": (15, 40), "ninja": (15, 40),
                  "animation-ninja": (20, 45)}
        for sid, (lo, hi) in bornes.items():
            plan = plan_of(sid)
            self.assertTrue(lo <= plan["video_dur"] <= hi,
                            (sid, plan["video_dur"]))

    def test_frame_dimensions(self):
        for sid in DEMOS:
            img = frame(sid, 2, 0.5, 5.0)
            self.assertEqual(img.size, (1080, 1920), sid)


if __name__ == "__main__":
    unittest.main()


class TestEquipeAntiEchappatoire(unittest.TestCase):
    """Correctifs équipe 5 agents (25 déc. 2026) : les 16 sondes
    d'échappatoire mesurées par l'agent QC doivent toutes échouer."""

    def test_renomme_sans_bloc_roles_signatures(self):
        for sid in ("sketch-darija", "melodrame-3d", "action"):
            p = plan_of(sid)
            del p["style"]
            p["title"], p["genre"] = "Vidéo du jour", "divertissement"
            self.assertEqual(detect_style(p), sid, sid)
            self.assertTrue(qc_style(p), sid)
            self.assertTrue(check_plan_learned(p), sid)

    def test_style_declare_contradictoire(self):
        for sid, other in (("sketch-darija", "vlog"),
                           ("melodrame-3d", "histoire-courte"),
                           ("action", "histoire-courte")):
            p = plan_of(sid)
            p["style"] = style_defaults(other)
            errs = qc_style(p)
            self.assertTrue(any(sid in e and "conflit" in e
                                for e in errs), (sid, errs))

    def test_signaux_forts_titre_seul(self):
        for title, sid in (("Darija drôle", "sketch-darija"),
                           ("Sketch animaux qui parlent", "sketch-darija"),
                           ("Fruits qui parlent, histoire d'amour",
                            "melodrame-3d"),
                           ("Telenovela fruits", "melodrame-3d"),
                           ("Kung-fu au dojo", "action"),
                           ("Karaté combat", "action"),
                           ("Arts martiaux", "action"),
                           ("Horreur dans la maison", "horreur"),
                           ("Romance au café", "romance"),
                           ("Sport sprint du matin", "sport"),
                           ("Voyage à Essaouira", "voyage"),
                           ("Recette de tajine", "cuisine"),
                           ("Éducation fractions", "education"),
                           ("News du marché", "news"),
                           ("Gaming niveau 7", "gaming"),
                           ("Animaux du jardin", "animaux"),
                           ("Motivation premier pas", "motivation"),
                           ("Ninja des brumes", "ninja"),
                           ("Animation ninja shonen", "animation-ninja"),
                           ("Anime ninja épisode 1", "animation-ninja")):
            p = plan_of("action")
            del p["style"]
            p["title"], p["genre"] = title, "divertissement"
            for sc in p["scenes"]:
                sc["role"] = "scene"
                sc["voice"] = sc["text"] = "Elle avance doucement."
                sc["visual_tags"] = ["salle"]
                sc["techniques"] = []
            self.assertEqual(detect_style(p), sid, title)

    def test_cuisine_piece_immobilier_pas_style_cuisine(self):
        # Régression 25 déc. : « cuisine » = pièce d'un appartement ne
        # doit pas imposer le style cuisine (recette) à un plan immo.
        p = {"title": "Appartement à vendre", "genre": "immobilier",
             "subject_tags": ["immobilier", "appartement", "cuisine"],
             "scenes": [{"role": "preuve", "text": "Cuisine équipée.",
                         "voice": "Cuisine équipée et finitions soignées.",
                         "visual_tags": ["cuisine", "appartement"]}]}
        self.assertNotEqual(detect_style(p), "cuisine")
        p["title"] = "Recette de tajine maison"
        self.assertEqual(detect_style(p), "cuisine")

    def test_mesure_pas_declare(self):
        for sid in ("sketch-darija", "melodrame-3d"):
            p = plan_of(sid)
            for sc in p["scenes"]:
                sc["voice"] = ""
            p["style"]["dialogue_ratio"] = 0.99
            self.assertTrue(qc_style(p), sid)
        for sid in ("sketch-darija", "melodrame-3d", "action"):
            p = plan_of(sid)
            for sc in p["scenes"]:
                sc.pop("sfx", None)
            self.assertTrue(qc_style(p), sid)
        p = plan_of("sketch-darija")
        p["style"]["characters"] = ["", ""]
        self.assertTrue(qc_style(p))
        p = plan_of("melodrame-3d")
        p["style"]["characters"] = ["x", "x"]
        self.assertTrue(qc_style(p))
        p = plan_of("sketch-darija")
        p["style"]["characters"] = "ab"
        self.assertTrue(qc_style(p))

    def test_types_invalides_sans_crash(self):
        p = plan_of("sketch-darija")
        p["style"]["dialogue_ratio"] = "abc"
        self.assertTrue(qc_style(p))
        p = plan_of("sketch-darija")
        p["scenes"][0]["dur"] = "x"
        self.assertTrue(qc_style(p))
        self.assertTrue(qc_plan(p))

    def test_contenu_scanné(self):
        p = plan_of("sketch-darija")
        for sc in p["scenes"]:
            sc["voice"] = "Bonjour, je cherche la télécommande partout."
        self.assertTrue(any("langue mesurée" in e for e in qc_style(p)))
        p = plan_of("sketch-darija")
        p["scenes"][1]["voice"] = "نتا حمار، ما كتفهم والو"
        self.assertTrue(qc_style(p))
        p = plan_of("melodrame-3d")
        p["style"]["next_episode_hook"] = "la suite bientôt !!"
        self.assertTrue(qc_style(p))
        p = plan_of("action")
        p["scenes"][3]["voice"] = "Il lui casse le bras, sang partout, il le tue."
        self.assertTrue(any("gore" in e for e in qc_style(p)))
        p = plan_of("action")
        for sc in p["scenes"]:
            sc["motion"]["intensity"] = 0.15
        p["scenes"][3]["motion"]["intensity"] = 2.0
        self.assertTrue(qc_style(p))
        p = plan_of("action")
        for sc in p["scenes"]:
            sc["voice"] = "Elle avance doucement dans la salle calme."
            sc["text"] = "Elle avance"
            sc["techniques"] = []
        self.assertTrue(qc_style(p))


class TestDixStylesSecurite(unittest.TestCase):
    """10 styles (25 déc. 2026) : lexiques mesurés + échappatoires."""

    def test_lexiques_bloquants(self):
        cases = []
        p = plan_of("horreur")
        p["scenes"][3]["voice"] = "Sang partout, il le tue pour de vrai."
        cases.append(p)
        p = plan_of("romance")
        p["scenes"][1]["voice"] = "Une scène de sexe, contenu explicite."
        cases.append(p)
        p = plan_of("sport")
        p["scenes"][2]["voice"] = "Perds 5 kg, brûle la graisse, garanti."
        cases.append(p)
        p = plan_of("news")
        p["scenes"][0]["voice"] = "Scandale choc, la vérité cachée !"
        cases.append(p)
        p = plan_of("gaming")
        p["scenes"][2]["voice"] = "Utilise ce cheat et parie au casino."
        cases.append(p)
        p = plan_of("animaux")
        p["scenes"][3]["voice"] = "Donne du chocolat pour le chat, déguisement forcé."
        cases.append(p)
        p = plan_of("motivation")
        p["scenes"][1]["voice"] = "Gagne 1000 euros, revenu garanti, tu es nul sinon."
        cases.append(p)
        p = plan_of("ninja")
        p["scenes"][2]["voice"] = "Il prépare un rasengan comme Naruto à Konoha."
        cases.append(p)
        p = plan_of("animation-ninja")
        p["scenes"][3]["voice"] = "Il prépare un rasengan comme Naruto à Konoha."
        cases.append(p)
        p = plan_of("animation-ninja")
        for sc in p["scenes"]:
            sc["visual_tags"] = [t for t in sc["visual_tags"]
                                 if t != "cel-shading"]
        cases.append(p)
        for plan in cases:
            errs = qc_style(plan)
            self.assertTrue(any("sécurité" in e or "promesse" in e or "originalité" in e
                                or "bien-être" in e or "titre" in e or "cel-shading" in e
                                for e in errs), (plan["genre"], errs))

    def test_renomme_sans_bloc_10_styles(self):
        for sid in ("horreur", "romance", "sport", "voyage", "cuisine",
                    "education", "news", "gaming", "animaux",
                    "motivation", "ninja", "animation-ninja"):
            p = plan_of(sid)
            del p["style"]
            p["title"], p["genre"] = "Vidéo du jour", "divertissement"
            self.assertEqual(detect_style(p), sid, sid)
            self.assertTrue(qc_style(p), sid)
            self.assertTrue(check_plan_learned(p), sid)

    def test_frontiere_de_mot(self):
        # « transport » / « achat » ne doivent pas déclencher sport/animaux.
        p = plan_of("vlog")
        p["title"] = "Transport et achat au marché"
        self.assertEqual(detect_style(p), "vlog")

class TestActionProSync(unittest.TestCase):
    """Retour Nabil 25 déc. 2026 : combat « pas pro ni synchronisé »."""

    def test_template_action_sync_conforme(self):
        self.assertEqual(qc_style(plan_of("action")), [])

    def test_defauts_sync_rejetes_qc_et_learn(self):
        mutations = [
            lambda p: p["style"].pop("pro_sync"),
            lambda p: p["style"]["pro_sync"].update(static_tail_s=2.75),
            lambda p: p["style"]["pro_sync"].update(max_dead_s=2.75),
            lambda p: p["style"]["pro_sync"]["impact_events"][0].update(
                audio_at_s=p["style"]["pro_sync"]["impact_events"][0]
                ["visual_at_s"] + 0.30),
            lambda p: p["style"]["pro_sync"].update(
                cuts_s=[0, 1.1, 2.2, 3.3, 4.4, 5.5]),
            lambda p: p["style"]["pro_sync"].update(
                caption_at_s=[0.2, 1.3, 2.4]),
            lambda p: p["style"]["pro_sync"].update(
                loudness_lufs=-20.36, true_peak_dbtp=-0.33),
            lambda p: [s.update(sfx_offset_s=0.30) for s in p["scenes"]
                       if s.get("impact")],
        ]
        for mut in mutations:
            p = plan_of("action"); mut(p)
            errs = qc_style(p)
            self.assertTrue(any("synchronisation pro" in e for e in errs), errs)
            learned = check_plan_learned(
                p, rules=[{"id": "test-sync", "check": "action_pro_sync",
                           "params": {}, "defect_code": "style_action_sync"}])
            self.assertTrue(any("synchronisation pro" in e for e in learned),
                            learned)
