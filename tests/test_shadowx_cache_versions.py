#!/usr/bin/env python3
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from shadowx_cache_versions import RECIPES, status, validate_recipe
from shadowx_agent import TOOLS, call_tool
from shadowx_mcp import SCHEMAS

def test_recipes_valides_sans_doublon():
    assert status()["ok"]
    assert len(RECIPES) >= 4
    orders = [tuple(r["segments"]) for r in RECIPES]
    assert len(set(orders)) == len(orders)

def test_doublon_refuse():
    bad = {"name": "x", "titre": "x",
           "segments": ["qardouch-akaltaha"] * 3}
    assert validate_recipe(bad)

def test_outil_expose_consent_requis():
    assert "shadowx_cache_versions" in {t["name"] for t in TOOLS}
    assert "shadowx_cache_versions" in SCHEMAS
    out = call_tool("shadowx_cache_versions", {"consent": False},
                    perms={"allow_read": True, "allow_qc": True,
                           "allow_render": True,
                           "allow_voice_network": False,
                           "allow_share": False, "max_text_chars": 2000})
    assert not out["ok"]

if __name__ == "__main__":
    test_recipes_valides_sans_doublon()
    test_doublon_refuse()
    test_outil_expose_consent_requis()
    print("3/3 OK")
