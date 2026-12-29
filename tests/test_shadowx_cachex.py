#!/usr/bin/env python3
"""Tests CacheX complet : cycle, droits, partage, décision L0-L3."""
import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import shadowx_cachex as cx  # noqa: E402


def _clip(tmp, name="clip.mp4", data=b"fake-video-bytes"):
    p = Path(tmp) / name
    p.write_bytes(data)
    return p


def test_register_dedup_and_status_gates():
    with tempfile.TemporaryDirectory() as tmp:
        state = Path(tmp) / "state"
        clip = _clip(tmp)
        r1 = cx.register(path=clip, prompt="tortue récif corail",
                         source="test", state_dir=state, learn=False)
        assert r1["asset"]["status"] == "pending_qc"
        assert r1["asset"]["servable_private"] is False
        # Même contenu : déduplication, pas de second asset.
        r2 = cx.register(path=clip, prompt="tortue récif corail",
                         source="test", state_dir=state, learn=False)
        assert r2["duplicate"] is True
        assert cx.status(state_dir=state)["assets"] == 1
        # QC GO sans droits : pending_rights, jamais servi.
        r3 = cx.register(path=clip, qc_verdict="GO",
                         source="test", state_dir=state, learn=False)
        assert r3["asset"]["status"] == "pending_rights"
        try:
            cx.record_reuse(r3["asset"]["id"], state_dir=state)
            raise AssertionError("pending_rights servi !")
        except cx.CacheXError as e:
            assert e.code == "not_servable"
        # Droits OK : servable, mais pas partageable sans consentement.
        r4 = cx.register(path=clip, qc_verdict="GO",
                         rights_status="owned",
                         rights_basis="généré par le contributeur",
                         source="test", state_dir=state, learn=False)
        assert r4["asset"]["status"] == "servable"
        assert r4["asset"]["shareable_common"] is False
        # Consentement : partageable commun.
        r5 = cx.register(path=clip, qc_verdict="GO",
                         rights_status="owned", consent_share=True,
                         contributor="alice", source="test",
                         state_dir=state, learn=False)
        assert r5["asset"]["shareable_common"] is True
        assert r5["asset"]["consent"]["contributor"].startswith("u-")
        assert "alice" not in json.dumps(r5["asset"])


def test_reuse_savings_and_feedback_quarantine():
    with tempfile.TemporaryDirectory() as tmp:
        state = Path(tmp) / "state"
        clip = _clip(tmp)
        r = cx.register(path=clip, prompt="chantier egypte ouvriers",
                        qc_verdict="GO", rights_status="owned",
                        source="test", state_dir=state, learn=False)
        aid = r["asset"]["id"]
        u1 = cx.record_reuse(aid, user_id="bob", state_dir=state)
        u2 = cx.record_reuse(aid, user_id="carol", state_dir=state)
        assert u1["generation_cost"] == 0
        assert u2["generations_avoided_total"] == 2
        # Feedback négatif : quarantaine immédiate, plus jamais servi.
        f = cx.feedback(aid, "negative", defects=["mains_deformees"],
                        state_dir=state)
        assert f["asset"]["status"] == "quarantine"
        try:
            cx.record_reuse(aid, state_dir=state)
            raise AssertionError("quarantaine servie !")
        except cx.CacheXError:
            pass
        assert cx.doctor(state_dir=state)["ok"] is True


def test_plan_levels_and_force_new():
    with tempfile.TemporaryDirectory() as tmp:
        state = Path(tmp) / "state"
        clip = _clip(tmp)
        cx.register(path=clip,
                    prompt="tortue marine récif corail poissons "
                           "sous-marin soleil",
                    elements={"decor": ["recif"],
                              "personnage": ["tortue"]},
                    qc_verdict="GO", rights_status="owned",
                    source="test", state_dir=state, learn=False)
        hit = cx.plan("vidéo sous-marine tortue récif corail",
                      state_dir=state)
        assert hit["decision"] == "reuse"
        assert hit["level"] in ("L0", "L1")
        assert hit["generation_cost"] == 0
        # force_new : jamais les anciens répétés, alternative montrée.
        new = cx.plan("vidéo sous-marine tortue récif corail",
                      force_new=True, photoreal=True,
                      state_dir=state)
        assert new["decision"] in ("generate_new",
                                   "recipe_guided_generation")
        assert new["alternative_cache"] is not None
        assert all(r["cost"] == 0 for r in new["routes"])
        # Miss photoréaliste : routes gratuites + bloqueurs honnêtes.
        miss = cx.plan("documentaire espace station orbitale",
                       photoreal=True, state_dir=state)
        assert miss["decision"] == "generate_new"
        assert miss["level"] == "L3"
        providers = [r["provider"] for r in miss["routes"]]
        assert "gemini-flow" in providers
        assert "kaggle-wan" in providers


def test_bundle_export_import_quarantine_and_revoke():
    with tempfile.TemporaryDirectory() as tmp:
        state = Path(tmp) / "state"
        clip = _clip(tmp)
        r = cx.register(
            path=clip, prompt="produit zoom studio",
            recipe={"prompt": "produit zoom",
                    "brand": "MarqueSecrete",
                    "email": "a@b.example"},
            qc_verdict="GO", rights_status="owned",
            consent_share=True, contributor="alice",
            source="test", state_dir=state, learn=False)
        aid = r["asset"]["id"]
        bundle = Path(tmp) / "bundle.json"
        out = cx.export_bundle(bundle, state_dir=state)
        assert out["entries"] == 1
        blob = bundle.read_text(encoding="utf-8")
        assert "MarqueSecrete" not in blob
        assert "a@b.example" not in blob
        assert '"path"' not in blob
        # Import dans un autre registre : quarantaine, jamais servable.
        other = Path(tmp) / "other"
        imp = cx.import_bundle(bundle, state_dir=other)
        assert imp["imported"] == 1
        st = cx.status(state_dir=other)
        assert st["servable_private"] == 0
        assert st["by_status"].get("pending_qc") == 1
        # Manifeste falsifié : refus.
        data = json.loads(blob)
        data["entries"][0]["title"] = "falsifié"
        bad = Path(tmp) / "bad.json"
        bad.write_text(json.dumps(data), encoding="utf-8")
        try:
            cx.import_bundle(bad, state_dir=other)
            raise AssertionError("bundle falsifié accepté !")
        except cx.CacheXError as e:
            assert e.code == "manifest_mismatch"
        # Révocation : seul le contributeur, futures réutilisations KO.
        try:
            cx.revoke(aid, "mallory", state_dir=state)
            raise AssertionError("révocation par un tiers !")
        except cx.CacheXError as e:
            assert e.code == "not_owner"
        rev = cx.revoke(aid, "alice", state_dir=state)
        assert rev["asset"]["status"] == "revoked"
        assert cx.export_bundle(Path(tmp) / "b2.json",
                                state_dir=state)["entries"] == 0


def test_sync_existing_no_promotion():
    with tempfile.TemporaryDirectory() as tmp:
        state = Path(tmp) / "state"
        out = cx.sync_existing(state_dir=state)
        assert out["ok"] is True
        # Clone propre (CI) : seuls les skills versionnés sont là.
        # En local, les registres data/ portent le total > 100.
        if (ROOT / "data" / "index.json").exists():
            assert out["assets_after"] > 100
        else:
            assert out["assets_after"] > 0
        st = cx.status(state_dir=state)
        # Feed GO historiques : privés, non partageables (15 en
        # local, 0 sur VPS avant promotion : jamais inventés).
        assert st["servable_private"] == st["by_status"].get(
            "servable_private", 0)
        assert st["shareable_common"] == 0
        if (ROOT / "data" / "index.json").exists():
            assert st["reusable_recipes"] > 100
        else:
            assert st["reusable_recipes"] > 0
        # Idempotent : second sync sans nouvel asset.
        out2 = cx.sync_existing(state_dir=state)
        assert out2["assets_after"] == out["assets_after"]
        assert sum(out2["added"].values()) == 0
        assert cx.doctor(state_dir=state)["ok"] is True


def test_agent_surface_parity_and_gateway():
    import shadowx_agent as agent
    import shadowx_api as api
    import shadowx_mcp as mcp
    names = [t["name"] for t in agent.TOOLS]
    assert names[-1] == "shadowx_cachex"
    assert set(names) == set(agent.DISPATCH) == set(mcp.SCHEMAS) \
        == set(mcp.ANNOTATIONS) == set(api.ROUTES.values())
    assert agent.GATEWAY_ACTIONS["cachex"] == "shadowx_cachex"
    # Lecture via passerelle anciens clients.
    out = agent.call_tool("shadowx_brain", {"request": json.dumps(
        {"shadowx_action": "cachex", "action": "status"})})
    assert out["ok"] is True
    assert out["via_gateway"] == "shadowx_brain"
    # Écriture sans consentement strict : refusée.
    out = agent.call_tool("shadowx_cachex",
                          {"action": "reuse", "asset_id": "cx-x"})
    assert out["ok"] is False
    assert out["error"]["code"] == "consent_required"
    # Partage via agent : jamais.
    out = agent.call_tool("shadowx_cachex",
                          {"action": "export_bundle",
                           "consent": True})
    assert out["ok"] is False
    assert out["error"]["code"] == "share_via_agent_forbidden"


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items())
             if k.startswith("test_")]
    for t in tests:
        t()
        print("OK", t.__name__)
    print(f"{len(tests)}/{len(tests)} tests CacheX")
