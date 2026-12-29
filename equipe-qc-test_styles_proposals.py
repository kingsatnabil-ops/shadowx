#!/usr/bin/env python3
"""Tests QC PROPOSÉS (agent QC, 25 déc. 2026) pour sketch-darija,
melodrame-3d, action. Fichier séparé, préfixe equipe-qc- : aucun
fichier de l'agent styles n'est touché.

Intégré le 25 déc. 2026 : tous les cas passent sur le code
corrigé (bornes durée isolées via set_total). Lancer :
  python3 equipe-qc-test_styles_proposals.py
"""
import copy
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from shadowx_styles import DEMOS, make_plan          # noqa: E402
from shadowx_qc import detect_style, qc_style        # noqa: E402
from shadowx_learn import check_plan_learned         # noqa: E402


DURS = {"sketch-darija": [3.5, 3.5, 3.5, 3.5, 3.0, 1.6],
        "melodrame-3d": [7.5] * 6, "action": [3.0] * 6}


def base(sid):
    return make_plan(sid, DURS[sid])


def set_total(p, sid, total):
    """Durées valides au total visé (isole la borne durée des autres
    règles mesurées : plans, punchline/révélation recalés)."""
    if sid == "action" and total > 30:
        import copy as _copy
        combat = next(sc for sc in p["scenes"] if sc["role"] == "combat")
        idx = p["scenes"].index(combat)
        p["scenes"][idx:idx] = [_copy.deepcopy(combat)] * 3
    n = len(p["scenes"])
    each = total / n
    durs = [each] * n
    if sid == "melodrame-3d" and each > 10:
        durs[-1] = 10.0
        rest = (total - 10.0) / (n - 1)
        durs[:-1] = [rest] * (n - 1)
    for sc, dur in zip(p["scenes"], durs):
        each = dur
        sc["dur"] = each
        if sc.get("caption_segments"):
            while each / len(sc["caption_segments"]) > 3.5:
                sc["caption_segments"].append(sc["caption_segments"][-1])
        n_shots = max(2, int(each // 4.5) + 1) if sid == "melodrame-3d" \
            else len(sc["shots"])
        sc["shots"] = [each / n_shots] * n_shots
    if sid == "sketch-darija":
        p["style"]["punchline_at_s"] = total - 2.3
    if sid == "melodrame-3d":
        p["style"]["reveal_at_s"] = total - 3.0
    return p


class TestAcceptation(unittest.TestCase):
    def test_templates_conformes(self):
        for sid in ("sketch-darija", "melodrame-3d", "action"):
            self.assertEqual(qc_style(base(sid)), [], sid)


class TestAntiEchappatoire(unittest.TestCase):
    def test_renomme_sans_bloc_mais_roles_signatures(self):
        # La séquence de rôles est unique par style : elle doit suffire
        # à détecter, même titre/genre neutres et bloc style supprimé.
        for sid in ("sketch-darija", "melodrame-3d", "action"):
            p = base(sid)
            del p["style"]
            p["title"], p["genre"] = "Vidéo du jour", "divertissement"
            self.assertEqual(detect_style(p), sid, sid)
            self.assertTrue(qc_style(p), sid)

    def test_style_declare_contradictoire(self):
        # Déclarer un autre style ne doit pas éteindre le QC du style
        # présent dans le titre/contenu : conflit = erreur bloquante.
        from shadowx_qc import style_defaults
        for sid, other in (("sketch-darija", "vlog"),
                           ("melodrame-3d", "histoire-courte"),
                           ("action", "histoire-courte")):
            p = base(sid)
            p["style"] = style_defaults(other)
            errs = qc_style(p)
            self.assertTrue(any(sid in e for e in errs), (sid, errs))

    def test_signaux_forts_titre_seul(self):
        for title, sid in (("Darija drôle", "sketch-darija"),
                           ("Sketch animaux qui parlent", "sketch-darija"),
                           ("Fruits qui parlent, histoire d'amour",
                            "melodrame-3d"),
                           ("Telenovela fruits", "melodrame-3d"),
                           ("Kung-fu au dojo", "action"),
                           ("Karaté combat", "action"),
                           ("Arts martiaux", "action")):
            p = base("action")
            del p["style"]
            p["title"], p["genre"] = title, "divertissement"
            for s in p["scenes"]:
                s["role"] = "scene"  # neutralise la signature rôles
                s["voice"] = s["text"] = "Elle avance doucement."
                s["visual_tags"] = ["salle"]
                s["techniques"] = []
            self.assertEqual(detect_style(p), sid, title)

    def test_appris_suit_la_detection(self):
        p = base("sketch-darija")
        del p["style"]
        p["title"], p["genre"] = "Vidéo", "divertissement"
        self.assertTrue(check_plan_learned(p))


class TestMesurePasDeclare(unittest.TestCase):
    def test_dialogue_ratio_mesure_voix_vides(self):
        for sid in ("sketch-darija", "melodrame-3d"):
            p = base(sid)
            for s in p["scenes"]:
                s["voice"] = ""
            p["style"]["dialogue_ratio"] = 0.99
            self.assertTrue(qc_style(p), sid)

    def test_personnages_distincts_non_vides(self):
        p = base("sketch-darija")
        p["style"]["characters"] = ["", ""]
        self.assertTrue(qc_style(p))
        p = base("melodrame-3d")
        p["style"]["characters"] = ["x", "x"]
        self.assertTrue(qc_style(p))
        p = base("sketch-darija")
        p["style"]["characters"] = "ab"  # chaîne != liste de 2
        self.assertTrue(qc_style(p))

    def test_sfx_par_scene_mesure(self):
        for sid in ("sketch-darija", "melodrame-3d", "action"):
            p = base(sid)
            for s in p["scenes"]:
                s.pop("sfx", None)
            self.assertTrue(qc_style(p), sid)

    def test_types_invalides_rejetes_sans_crash(self):
        p = base("sketch-darija")
        p["style"]["dialogue_ratio"] = "abc"
        self.assertTrue(qc_style(p))  # erreur QC, pas ValueError
        p = base("sketch-darija")
        p["scenes"][0]["dur"] = "x"
        self.assertTrue(qc_style(p))


class TestSketchDarija(unittest.TestCase):
    def test_voix_francaise_rejetee(self):
        p = base("sketch-darija")  # language="darija" déclaré
        for s in p["scenes"]:
            s["voice"] = ("Bonjour, je cherche la télécommande "
                          "partout dans le salon.")
        self.assertTrue(qc_style(p))

    def test_insulte_darija_rejetee(self):
        p = base("sketch-darija")
        p["scenes"][1]["voice"] = "نتا حمار، ما كتفهم والو"
        self.assertTrue(qc_style(p))

    def test_bornes_duree(self):
        for total, ok in ((13.9, False), (14.0, True),
                          (25.0, True), (25.1, False)):
            p = set_total(base("sketch-darija"), "sketch-darija", total)
            self.assertEqual(not qc_style(p), ok, total)


class TestMelodrame(unittest.TestCase):
    def test_hook_generique_rejete(self):
        p = base("melodrame-3d")
        p["style"]["next_episode_hook"] = "la suite bientôt !!"
        self.assertTrue(qc_style(p))

    def test_bornes_duree(self):
        for total, ok in ((44.9, False), (45.0, True),
                          (65.0, True), (65.1, False)):
            p = set_total(base("melodrame-3d"), "melodrame-3d", total)
            self.assertEqual(not qc_style(p), ok, total)


class TestAction(unittest.TestCase):
    def test_gore_texte_rejete_meme_si_declare_sur(self):
        p = base("action")  # no_gore=True déclaré
        p["scenes"][3]["voice"] = ("Il lui casse le bras, sang "
                                   "partout, il le tue.")
        self.assertTrue(qc_style(p))

    def test_moyenne_motion_non_compensable(self):
        p = base("action")
        for s in p["scenes"]:
            s["motion"]["intensity"] = 0.15
        p["scenes"][3]["motion"]["intensity"] = 2.0
        self.assertTrue(qc_style(p))

    def test_arts_martiaux_dans_les_scenes(self):
        p = base("action")  # déclarés kung-fu + karaté
        for s in p["scenes"]:
            s["voice"] = "Elle avance doucement dans la salle calme."
            s["text"] = "Elle avance"
        self.assertTrue(qc_style(p))

    def test_bornes_duree(self):
        for total, ok in ((17.9, False), (18.0, True),
                          (35.0, True), (35.1, False)):
            p = set_total(base("action"), "action", total)
            self.assertEqual(not qc_style(p), ok, total)


if __name__ == "__main__":
    unittest.main(verbosity=2)
