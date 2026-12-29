#!/usr/bin/env python3
"""Tests pipeline réaliste durable ShadowX (25 déc. 2026)."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from shadowx_pipeline import (STYLE_ALIASES, STYLE_DEFAULTS,
                              build_style_index, export_9x16,
                              ingest_pipeline, request_pipeline,
                              resolve_style)

PROOF_OK = {"human_photoreal": True, "frames_checked": True,
            "face_checked": True, "hands_checked": True,
            "static_tail_excluded": True,
            "burned_text_handled": True, "native_fps": True,
            "face_morph_defects": 0, "hand_defects": 0,
            "extra_limb_defects": 0, "face_closeup_static_s": 0.5}


def make_clip(path, dur=3, volume=0.02):
    # Audio très bas (~-34 LUFS) : brut type Gemini, doit être
    # normalisé automatiquement par le pipeline, pas rejeté.
    subprocess.run(
        ["ffmpeg", "-y", "-v", "error",
         "-f", "lavfi", "-i",
         f"testsrc2=size=1280x720:rate=24:duration={dur}",
         "-f", "lavfi", "-i", f"sine=frequency=330:duration={dur}",
         "-af", f"volume={volume}", "-c:v", "libx264", "-pix_fmt",
         "yuv420p", "-c:a", "aac", "-ar", "48000", "-shortest",
         str(path)], check=True)


class TestPipeline(unittest.TestCase):
    def test_index_22_styles_beats_alias(self):
        with tempfile.TemporaryDirectory() as td:
            idx = build_style_index(Path(td) / "style-index.json")
            self.assertEqual(idx["styles_count"], 22)
            for s in idx["styles"]:
                self.assertTrue(s["beats"], s["id"])
                self.assertTrue(s["aliases"], s["id"])
                self.assertTrue(s["default_spec"]["subject"], s["id"])
                self.assertTrue(s["default_spec"]["environment"],
                                s["id"])
            self.assertEqual(set(STYLE_ALIASES), set(STYLE_DEFAULTS))

    def test_resolve_darija_arabe_fr(self):
        self.assertEqual(resolve_style("tkchab merghibi")["style"],
                         "sketch-darija")
        self.assertEqual(resolve_style("سكيتش مغربي")["style"],
                         "sketch-darija")
        self.assertEqual(resolve_style("combat épique kung-fu")["style"],
                         "action")
        self.assertEqual(resolve_style("animation ninja")["style"],
                         "animation-ninja")
        self.assertIsNone(resolve_style("xyzzy plugh")["style"])

    def test_request_idempotent_brief_gemini(self):
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            kw = dict(store_path=td / "jobs.json",
                      events_path=td / "events.jsonl",
                      cache_index_path=td / "cache.json")
            r1 = request_pipeline(text="tkchab merghibi", **kw)
            r2 = request_pipeline(text="tkchab merghibi", **kw)
            self.assertTrue(r1["ok"], r1)
            self.assertEqual(r1["job"]["id"], r2["job"]["id"])
            self.assertEqual(r1["job"]["status"],
                             "awaiting_generation")
            self.assertIn("darija", r1["job"]["brief"]["prompt"])
            self.assertIn("16:9", r1["job"]["brief"]["prompt"])
            store = json.loads((td / "jobs.json").read_text())
            self.assertEqual(len(store["jobs"]), 1)

    def test_ingest_normalise_audio_go_puis_hit_et_export(self):
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            kw = dict(store_path=td / "jobs.json",
                      events_path=td / "events.jsonl",
                      cache_index_path=td / "cache.json")
            r = request_pipeline(text="combat épique", **kw)
            job_id = r["job"]["id"]
            clip = td / "brut.mp4"
            make_clip(clip)
            out = ingest_pipeline(
                job_id, clip, PROOF_OK, work_dir=td / "work",
                cache_dir=td / "cache", quarantine_dir=td / "quar",
                **kw)
            self.assertTrue(out["ok"], out["job"].get("qc"))
            self.assertTrue(out["job"]["audio_normalized"])
            self.assertEqual(out["job"]["status"], "go")
            # Deuxième demande identique = hit cache, 0 génération.
            r2 = request_pipeline(text="combat épique", **kw)
            self.assertTrue(r2["hit"])
            self.assertEqual(r2["cost_generation"], 0)
            # Export 9:16 QC mesuré.
            exp = export_9x16(job_id, store_path=td / "jobs.json",
                              work_dir=td / "work")
            self.assertTrue(exp["ok"], exp.get("audit"))
            self.assertEqual(exp["audit"]["measured"]["width"], 1080)
            self.assertEqual(exp["audit"]["measured"]["height"], 1920)

    def test_ingest_sans_preuve_quarantaine(self):
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            kw = dict(store_path=td / "jobs.json",
                      events_path=td / "events.jsonl",
                      cache_index_path=td / "cache.json")
            r = request_pipeline(style="action", **kw)
            clip = td / "brut.mp4"
            make_clip(clip)
            out = ingest_pipeline(
                r["job"]["id"], clip, {}, work_dir=td / "work",
                cache_dir=td / "cache", quarantine_dir=td / "quar",
                **kw)
            self.assertFalse(out["ok"])
            self.assertEqual(out["job"]["status"], "quarantine")
            # Export refusé hors GO.
            exp = export_9x16(r["job"]["id"],
                              store_path=td / "jobs.json",
                              work_dir=td / "work")
            self.assertFalse(exp["ok"])

    def test_agent_tool_pipeline(self):
        from shadowx_agent import call_tool
        out = call_tool("shadowx_pipeline",
                        {"text": "tkchab merghibi"})
        self.assertTrue(out["ok"], out)
        self.assertEqual(out["job"]["spec"]["style"], "sketch-darija")


if __name__ == "__main__":
    unittest.main()


class TestForceNewBypassCache(unittest.TestCase):
    def test_force_new_prompt_personnalise_ne_sert_pas_cache(self):
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            kw = dict(store_path=td / "jobs.json",
                      events_path=td / "events.jsonl",
                      cache_index_path=td / "cache.json")
            # Job GO préexistant même style : ne doit pas être servi
            # ni écrasé par force_new.
            r0 = request_pipeline(style="qardouch", **kw)
            store = json.loads((td / "jobs.json").read_text())
            store["jobs"][r0["job"]["id"]].update(
                status="go", clip="exports/ancien-go.mp4")
            (td / "jobs.json").write_text(json.dumps(store))
            custom = "قردوش يخفي المفتاح تحت المخدة ثم يجلس عليها"
            r1 = request_pipeline(style="qardouch", prompt=custom,
                                  force_new=True, **kw)
            r2 = request_pipeline(style="qardouch", prompt=custom,
                                  bypass_cache=True, **kw)
            for r in (r1, r2):
                self.assertTrue(r["ok"], r)
                self.assertFalse(r["hit"])
                self.assertTrue(r["cache_bypassed"])
                self.assertTrue(r["custom_prompt_used"])
                self.assertEqual(r["level"], "L3")
                self.assertEqual(r["job"]["status"],
                                 "awaiting_generation")
                self.assertIn(custom, r["job"]["brief"]["prompt"])
                self.assertNotEqual(r["job"]["id"], r0["job"]["id"])
            self.assertNotEqual(r1["job"]["id"], r2["job"]["id"])
            store = json.loads((td / "jobs.json").read_text())
            self.assertEqual(
                store["jobs"][r0["job"]["id"]]["status"], "go")
            self.assertEqual(len(store["jobs"]), 3)


FRIGO_PROMPT = (
    "TITRE: LE FRIGO QUI A PEUR DU NOIR — نكتة ضوّ الثلاجة\n\n"
    "Vidéo réellement nouvelle, sketch familial marocain en Darija, "
    "style ShadowX « قردوش », 16:9. Cuisine familiale marocaine; "
    "réfrigérateur visible. قردوش ouvre le frigo et regarde la "
    "lumière; قردوشة réagit.\n\n"
    "Dialogue verrouillé, exactement 2 répliques:\n"
    "1. قردوش: «واش الثلاجة كتخدم حتى فالليل؟»\n"
    "2. قردوشة: «طبعاً، علاش؟»\n\n"
    "Sous-titres arabes identiques. QC bloquant: identité stable, "
    "aucun clip cache réutilisé.")


class TestCustomPromptText(unittest.TestCase):
    """Régression 26 déc. 2026 : prompt frigo de Claude perdu."""

    def _kw(self, td):
        td = Path(td)
        return dict(store_path=td / "jobs.json",
                    events_path=td / "events.jsonl",
                    cache_index_path=td / "cache.json")

    def test_text_prompt_complet_promu_verbatim_style_qardouch(self):
        with tempfile.TemporaryDirectory() as td:
            r = request_pipeline(text=FRIGO_PROMPT, force_new=True,
                                 **self._kw(td))
            self.assertTrue(r["ok"], r)
            self.assertTrue(r["custom_prompt_used"])
            self.assertEqual(r["custom_prompt_source"], "text")
            self.assertEqual(r["job"]["custom_prompt"], FRIGO_PROMPT)
            self.assertEqual(r["job"]["spec"]["style"], "qardouch")
            self.assertIn(FRIGO_PROMPT, r["job"]["brief"]["prompt"])
            self.assertFalse(r["hit"])

    def test_custom_prompt_alias_prioritaire(self):
        with tempfile.TemporaryDirectory() as td:
            r = request_pipeline(
                text="blague frigo", style="qardouch",
                custom_prompt=FRIGO_PROMPT, force_new=True,
                **self._kw(td))
            self.assertTrue(r["ok"], r)
            self.assertEqual(r["custom_prompt_source"], "custom_prompt")
            self.assertIn(FRIGO_PROMPT, r["job"]["brief"]["prompt"])

    def test_custom_prompt_sans_scenario_defaut_contradictoire(self):
        # Régression 26 déc. 2026 soir : le brief custom_prompt
        # gardait la timeline par défaut du style (demande/
        # condition قردوش, chambre à l'aube…) en plus de la
        # blague frigo = deux scénarios contradictoires.
        with tempfile.TemporaryDirectory() as td:
            r = request_pipeline(
                text="blague frigo", style="qardouch",
                custom_prompt=FRIGO_PROMPT, force_new=True,
                **self._kw(td))
            self.assertTrue(r["ok"], r)
            brief = r["job"]["brief"]["prompt"]
            self.assertIn(FRIGO_PROMPT, brief)
            for defaut in ("absurd condition", "concrete request",
                           "loops back to the request",
                           "Moroccan bedroom at dawn",
                           "remote control"):
                self.assertNotIn(defaut, brief)
            self.assertIn("only scenario", brief)
            self.assertIn("do not add any default scenario",
                          r["job"]["brief"]["timeline"])
        # Sans custom_prompt, la timeline par défaut reste.
        with tempfile.TemporaryDirectory() as td:
            r = request_pipeline(style="sketch-darija",
                                 **self._kw(td))
            self.assertIn("remote control",
                          r["job"]["brief"]["prompt"])

    def test_prompt_et_custom_prompt_differents_refuses(self):
        with tempfile.TemporaryDirectory() as td:
            r = request_pipeline(style="qardouch", prompt="a",
                                 custom_prompt="b", **self._kw(td))
            self.assertFalse(r["ok"])
            self.assertEqual(r["error"], "prompt_conflict")

    def test_demande_courte_non_promue(self):
        from shadowx_pipeline import looks_like_full_prompt
        self.assertFalse(looks_like_full_prompt("tkchab merghibi"))
        self.assertTrue(looks_like_full_prompt(FRIGO_PROMPT))

    def test_schemas_mcp_exposent_custom_prompt(self):
        from shadowx_mcp import SCHEMAS
        for tool in ("shadowx_pipeline", "shadowx_generate"):
            props = SCHEMAS[tool]["properties"]
            self.assertIn("custom_prompt", props, tool)
            self.assertIn("prompt", props, tool)
