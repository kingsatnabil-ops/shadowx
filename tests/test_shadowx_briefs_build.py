#!/usr/bin/env python3
"""Tests briefs Build budget zéro — exécutables sans pytest."""
import copy, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import shadowx_briefs_build as bb


def test_all_templates_zero_budget():
    v = bb.validate_all()
    assert v["ok"], v["errors"]
    assert v["templates"] == 9 and v["total_cost_usd_max"] == 0.0
    assert v["paid"] is False


def test_paid_brief_refused():
    data = bb.render("orchestration", "test", "r1")
    bad = copy.deepcopy(data)
    bad["budget"]["cost_usd_max"] = 1.00  # ancien plafond Build
    errs = bb.validate_brief(bad, "orchestration")
    assert any("budget zéro" in e for e in errs), errs
    bad2 = copy.deepcopy(data)
    bad2["budget"]["paid_allowed"] = True
    assert bb.validate_brief(bad2, "x")


def test_render_fills_placeholders():
    out = bb.render("testing", "tester CacheX", "run-42", dry_run=True)
    assert out["run_id"] == "run-42" and out["goal"] == "tester CacheX"
    assert out["dry_run"] is True
    assert out["budget"]["cost_usd_max"] == 0.0
    assert out["error_policy"]["paid_route"] == "abort_zero_budget"


def test_status():
    st = bb.status()
    assert st["ok"] and st["templates"] == 9


if __name__ == "__main__":
    for name, fn in sorted(globals().items()):
        if name.startswith("test_"):
            fn(); print("OK", name)
