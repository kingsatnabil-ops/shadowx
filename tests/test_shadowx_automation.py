#!/usr/bin/env python3
"""Tests automatisation complète ShadowX (25 déc. 2026)."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from shadowx_automation import run_once, verify_cache, watch
from shadowx_pipeline import request_pipeline
from tests.test_shadowx_pipeline import PROOF_OK, make_clip


class TestAutomation(unittest.TestCase):
    def _dirs(self, td):
        return dict(store_path=td / "jobs.json", inbox=td / "inbox",
                    outbox=td / "outbox", proofs=td / "proofs",
                    work_dir=td / "work", backups_dir=td / "backups",
                    cache_index_path=td / "cache.json",
                    cache_dir=td / "cache", quarantine_dir=td / "quar")

    def _request(self, td, d):
        return request_pipeline(
            text="tkchab merghibi", store_path=d["store_path"],
            events_path=td / "events.jsonl",
            cache_index_path=d["cache_index_path"])

    def test_cycle_complet_packet_inbox_go_export(self):
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            d = self._dirs(td)
            r = self._request(td, d)
            job_id = r["job"]["id"]
            rep = run_once(**d)
            self.assertEqual(rep["styles_indexed"], 22)
            self.assertTrue((d["outbox"] / f"{job_id}.prompt.txt")
                            .exists())
            self.assertIn("darija", (d["outbox"] /
                                     f"{job_id}.prompt.txt")
                          .read_text(encoding="utf-8"))
            # Idempotent : 2e cycle sans dépôt = aucun paquet réécrit.
            rep2 = run_once(**d)
            self.assertFalse(any("packets_written" in a
                                 for a in rep2["actions"]))
            # Dépôt clip sans preuve -> planche + modèle, pas de GO.
            d["inbox"].mkdir(parents=True, exist_ok=True)
            make_clip(d["inbox"] / f"{job_id}.mp4")
            rep3 = run_once(**d)
            self.assertTrue(any("awaiting_proof" in a
                                for a in rep3["actions"]))
            self.assertTrue((d["proofs"] / f"{job_id}-planche.jpg")
                            .exists())
            self.assertTrue((d["proofs"] / f"{job_id}.proof.json")
                            .exists())
            # Preuve remplie -> ingest auto GO + export auto + archive.
            (d["inbox"] / f"{job_id}.proof.json").write_text(
                json.dumps(PROOF_OK), encoding="utf-8")
            rep4 = run_once(**d)
            self.assertEqual(rep4["jobs"]["go"], 1, rep4["actions"])
            self.assertTrue(any(a.get("exported") == job_id
                                for a in rep4["actions"]))
            self.assertTrue((d["inbox"] / "done" /
                             f"{job_id}-attempt1.mp4").exists())
            self.assertTrue(Path(rep4["backup"]).exists())
            self.assertTrue((d["work_dir"] / "STATUS.md").exists())
            # Re-demande = hit cache 0 génération.
            r2 = self._request(td, d)
            self.assertTrue(r2["hit"])
            self.assertEqual(r2["cost_generation"], 0)

    def test_quarantaine_requeue_puis_failed(self):
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            d = self._dirs(td)
            r = self._request(td, d)
            job_id = r["job"]["id"]
            d["inbox"].mkdir(parents=True, exist_ok=True)
            for attempt in (1, 2, 3):
                make_clip(d["inbox"] / f"{job_id}.mp4")
                (d["inbox"] / f"{job_id}.proof.json").write_text(
                    "{}", encoding="utf-8")
                rep = run_once(force_retry=True, **d)
            store = json.loads(d["store_path"].read_text())
            self.assertEqual(store["jobs"][job_id]["status"], "failed")
            self.assertEqual(store["jobs"][job_id]["attempts"], 3)

    def test_watch_et_integrite(self):
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            d = self._dirs(td)
            self.assertEqual(watch(interval_s=0, iterations=2, **d), 2)
            self.assertTrue(verify_cache(d["cache_index_path"])["ok"])


if __name__ == "__main__":
    unittest.main()
