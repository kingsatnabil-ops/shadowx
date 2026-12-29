#!/usr/bin/env python3
"""Non-régression incidents ChatGPT 29 déc. 2026.

1. Demande vidéo voiture/plage -> ChatGPT écrivait un prompt et
   générait sa propre image au lieu d'appeler ShadowX.
2. « ShadowX » dans le prompt écrasait la scène : supercar sur
   plage -> ville/salut/nuit (promo).
3. MP4 local 3 s déclaré « non conforme », non joint, bascule
   Gemini/Flow proposée alors que l'utilisateur voulait ShadowX.
"""
import inspect
import unittest

import shadowx_agent as A
import shadowx_mcp as M
import shadowx_new_video as nv


class TestParseVoiturePlage(unittest.TestCase):
    def test_pluriel_et_supercar(self):
        for prompt in ("voiture et plages",
                       "supercar noire ShadowX sur plage tropicale",
                       "une voiture sur une plage au coucher du soleil"):
            spec = nv.parse_prompt(prompt, 1)
            # lieu demandé conservé (test ChatGPT 29 déc. soir :
            # location=route faisait échouer le QC sémantique)
            self.assertEqual((spec["location"], spec["action"]),
                             ("plage", "conduite"), prompt)
            self.assertIn("route_cotiere", spec["props"])
            self.assertEqual(spec["moment"], "coucher", prompt)

    def test_promo_sans_scene_application(self):
        # Retour Nabil 😢 : ville/salut = bonhomme géant sans
        # rapport. Pub sans scène explicite = application.
        spec = nv.parse_prompt("promo ShadowX", 1)
        self.assertEqual((spec["location"], spec["action"]),
                         ("application", "presentation"))
        self.assertEqual(spec["characters"], [])
        self.assertIsNone(spec["title"])


class TestInstructionsChatGPT(unittest.TestCase):
    def test_anti_image_prompt_et_detours(self):
        for needle in ("outil d'image natif", "prompt à "
                       "copier-coller", "AUCUN détour avant",
                       "PHOTORÉALISTE INDISPONIBLE",
                       "ne demande pas de basculer sur Gemini/Flow"):
            self.assertIn(needle, M.INSTRUCTIONS)

    def test_duree_defaut_6_partout(self):
        self.assertEqual(
            inspect.signature(A.generate_tool).parameters[
                "duration"].default, 6.0)
        self.assertIn("défaut 6",
                      M.SCHEMAS["shadowx_generate"]["properties"]
                      ["duration"]["description"])



class TestFormatRespecte(unittest.TestCase):
    """Test ChatGPT 29 déc. soir : vertical 9:16 demandé, 16:9
    livré ; aucun champ format dans l'outil."""

    def test_format_lu_dans_prompt(self):
        for prompt, fmt, dims in (
                ("voiture sur plage, format vertical 9:16",
                 "9:16", (720, 1280)),
                ("danse en ville, reel vertical", "9:16", (720, 1280)),
                ("combat sur une plage", "16:9", (1280, 720)),
                ("danse en ville format carre", "1:1", (960, 960))):
            spec = nv.parse_prompt(prompt, 1)
            self.assertEqual(spec["format"], fmt, prompt)
            self.assertEqual((spec["width"], spec["height"]), dims)

    def test_format_explicite_prioritaire_et_refus(self):
        spec = nv.parse_prompt("voiture sur plage", 1,
                               video_format="vertical")
        self.assertEqual((spec["format"], spec["format_source"]),
                         ("9:16", "explicite"))
        with self.assertRaises(ValueError):
            nv.normalize_format("21:9")

    def test_cadrage_dimensions_exactes(self):
        from PIL import Image
        frame = Image.new("RGB", (1280, 720), (90, 160, 200))
        for fmt, dims in nv.FORMATS.items():
            self.assertEqual(nv._frame_to_format(frame, fmt).size,
                             dims, fmt)

    def test_schema_et_dispatch_format(self):
        for tool in ("shadowx_new_video", "shadowx_generate"):
            self.assertIn("format",
                          M.SCHEMAS[tool]["properties"], tool)
        self.assertIn("video_format", inspect.signature(
            A.new_video_tool).parameters)
        self.assertIn("video_format", inspect.signature(
            A.generate_tool).parameters)


class TestPortraitNatifQualite(unittest.TestCase):
    """Retour Nabil 😢 : vertical = bande 16:9 dans fond flou,
    voiture plate, personnage géant. Composition native exigée."""

    def test_portrait_plein_cadre_pas_bande_floue(self):
        import numpy as np
        spec = nv.parse_prompt(
            "supercar cabriolet, femme au volant, plage tropicale "
            "coucher du soleil, vertical 9:16", 29419)
        frame = nv._portrait_drive_frame(spec, 1.0, 6.0)
        self.assertEqual(frame.size, (720, 1280))
        arr = np.asarray(frame).astype(float)
        # ciel en haut, route en bas : la scène remplit tout le cadre
        self.assertGreater(arr[:160].mean(), 40)
        self.assertLess(arr[-160:].mean(), arr[:160].mean())
        # pas de bande floue uniforme : détail réel haut et bas
        self.assertGreater(arr[:300].std(), 18)
        self.assertGreater(arr[500:800].std(), 25)

    def test_soft_ne_noircit_pas(self):
        from PIL import Image
        img = Image.new("RGB", (400, 400), (240, 180, 120))
        nv._soft(img, [100, 100, 300, 300], (255, 200, 140, 80), blur=30)
        import numpy as np
        self.assertGreater(np.asarray(img).mean(), 150)


if __name__ == "__main__":
    unittest.main()


class TestPubExplicativeChatGPTClaude(unittest.TestCase):
    """29 déc. 2026 : ChatGPT = affiche inventée au lieu d'une
    vidéo ; Claude = clarification demandée faute de fiche
    produit et de valeurs par défaut."""

    def test_parse_pub_explicative(self):
        spec = nv.parse_prompt(
            "vidéo publicitaire et explicative pour notre "
            "application shadowx vertical 9:16", 29430)
        self.assertIn("promo", spec["props"])
        self.assertIn("explicatif", spec["props"])
        self.assertEqual(spec["format"], "9:16")
        self.assertEqual(spec["script_lines"][0], "SHADOWX")
        self.assertIn("CacheX", spec["script_lines"][2])
        joined = " ".join(spec["script_lines"]).lower()
        for invented in ("professionnelle", "boostez", "vendez",
                         "rapide"):
            self.assertNotIn(invented, joined)

    def test_scene_application_pas_salut_ville(self):
        spec = nv.parse_prompt(
            "vidéo publicitaire et explicative pour notre "
            "application shadowx vertical 9:16", 29432)
        self.assertEqual((spec["location"], spec["action"]),
                         ("application", "presentation"))
        self.assertEqual(spec["characters"], [])
        self.assertIsNone(spec["title"])  # wordmark une seule fois
        frames = [nv._app_promo_frame(spec, t, 10.0)
                  for t in (0.1, 3.0, 6.0, 9.0)]
        self.assertTrue(all(f.size == (720, 1280) for f in frames))
        # chaque étape change VRAIMENT l'écran, pas que le texte
        screens = [f.crop((180, 300, 540, 900)).tobytes()
                   for f in frames]
        self.assertEqual(len(set(screens)), 4)
        import numpy as np
        self.assertGreater(np.asarray(frames[0]).mean(), 55)

    def test_overlay_etapes_dans_cadre(self):
        from PIL import Image
        spec = nv.parse_prompt(
            "vidéo publicitaire explicative ShadowX vertical",
            29430)
        base = Image.new("RGB", (720, 1280), (30, 30, 60))
        frames = [nv._explicatif_overlay(base.copy(), spec, t, 10.0)
                  for t in (0.1, 3.0, 6.0, 9.0)]
        self.assertTrue(all(f.size == (720, 1280) for f in frames))
        # chaque étape change le panneau bas
        bottoms = [f.crop((0, 1100, 720, 1280)).tobytes()
                   for f in frames]
        self.assertEqual(len(set(bottoms)), 4)

    def test_instructions_anti_affiche_et_defauts(self):
        for needle in ("JAMAIS une affiche", "Ne demande "
                       "aucune clarification",
                       "FICHE PRODUIT CANONIQUE",
                       "duration 10", "vertical 9:16",
                       "boostez vos résultats"):
            self.assertIn(needle, M.INSTRUCTIONS)
