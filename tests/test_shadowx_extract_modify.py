#!/usr/bin/env python3
"""Tests extraction + modification des anciens clips."""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import shadowx_cachex as cx  # noqa: E402
import shadowx_extract_modify as em  # noqa: E402


def _make_clip(path, seconds=3):
    # Deux plans colorés + tonalité : coupes/atomes mesurables.
    subprocess.run([
        "ffmpeg", "-v", "error",
        "-f", "lavfi", "-i",
        f"color=c=teal:s=320x180:d={seconds}:r=24",
        "-f", "lavfi", "-i",
        f"sine=frequency=440:d={seconds}",
        "-shortest", "-c:v", "libx264", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-y", str(path)], check=True)
    return path


def test_plan_classification_honnete():
    local = em.plan_modification(
        "format vertical, plus chaud, sous-titre exact",
        options={"format": "9:16", "grade": "chaud",
                 "subtitle_text": "La tortue avance."})
    assert local["level"] == "L2"
    assert local["semantic_axes"] == []
    semantic = em.plan_modification(
        "remplace le personnage par une femme, change le decor "
        "en plage")
    assert semantic["level"] == "L3"
    assert "personnage" in semantic["semantic_axes"]
    # Fond flouté = format local, pas un nouveau décor sémantique.
    blurred = em.plan_modification(
        "vertical avec fond floute", options={"format": "9:16"})
    assert blurred["level"] in ("L1", "L2")


def test_extract_atoms_and_cachex_pending():
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        clip = _make_clip(tmp / "ancien.mp4")
        state = tmp / "state"
        out = em.extract_clip(
            clip, out_dir=tmp / "extraction",
            rights_status="unknown", state_dir=state)
        assert out["ok"] is True
        assert out["segments"] >= 1
        assert out["atom_kinds"]["clip"] >= 1
        assert out["atom_kinds"]["image"] >= 3
        assert out["atom_kinds"]["audio"] == 1
        assert out["atom_kinds"]["recipe"] >= 1
        manifest = json.loads(
            (tmp / "extraction" / "extraction.json").read_text())
        assert all(a["parent_sha256"] == out["source_sha256"]
                   for a in manifest["atoms"])
        assert all(a["rights_status"] == "unknown"
                   for a in manifest["atoms"])
        # Droits inconnus : rien de servable ni partageable.
        st = cx.status(state_dir=state)
        assert st["servable_private"] == 0
        assert st["shareable_common"] == 0
        assert st["extraction_assets"] >= 1
        assert cx.doctor(state_dir=state)["ok"] is True


def test_modify_local_real_and_l3_brief():
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        clip = _make_clip(tmp / "ancien.mp4")
        state = tmp / "state"
        extraction = em.extract_clip(
            clip, out_dir=tmp / "extraction",
            rights_status="owned",
            rights_basis="clip de test généré localement",
            state_dir=state)
        # Extraction manifest hors ROOT : modify relit via chemin.
        extraction["extraction"] = str(
            tmp / "extraction" / "extraction.json")
        result = em.modify_clip(
            clip, "format vertical, plus chaud, sous-titre exact",
            options={"format": "9:16", "grade": "chaud",
                     "subtitle_text": "La tortue avance."},
            out_path=tmp / "modifie.mp4", extraction=extraction,
            rights_status="owned",
            rights_basis="clip de test généré localement",
            state_dir=state)
        assert result["ok"] is True
        assert result["level"] == "L2"
        assert "montage/recomposition" in result["label"]
        assert result["qc"]["width"] == 720
        assert result["qc"]["height"] == 1280
        assert result["qc"]["first_frame_brightness"] > 0.03
        assert result["cachex"]["status"] == "pending_qc"
        # Sémantique : brief L3, aucun faux MP4.
        brief = em.modify_clip(
            clip, "remplace le personnage par une femme",
            options={"personnage": "une femme adulte"},
            extraction=extraction, rights_status="owned",
            state_dir=state)
        assert brief["level"] == "L3"
        assert brief["state"] == "brief_l3_pret"
        assert brief["reference_keyframes"]
        assert "path" not in brief


def test_cachex_plan_and_agent_surface():
    plan = cx.plan(
        "extraire les atomes de l'ancien clip tortue et modifier "
        "le clip en vertical")
    assert plan["decision"] == "extract_modify"
    assert plan["level"] in ("L1", "L2")
    import shadowx_agent as agent
    out = agent.call_tool("shadowx_cachex", {
        "action": "plan_modify",
        "need": "format vertical plus chaud",
        "options": {"format": "9:16", "grade": "chaud"}})
    assert out["ok"] is True
    assert out["level"] == "L2"
    # Écriture sans consentement strict : refusée.
    out = agent.call_tool("shadowx_cachex", {
        "action": "extract", "path": "exports/agent/x.mp4"})
    assert out["ok"] is False
    assert out["error"]["code"] == "consent_required"
    # Passerelle anciens clients.
    out = agent.call_tool("shadowx_brain", {"request": json.dumps({
        "shadowx_action": "cachex", "action": "plan_modify",
        "need": "ralenti", "options": {"speed": 0.5}})})
    assert out["ok"] is True
    assert out["via_gateway"] == "shadowx_brain"


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items())
             if k.startswith("test_")]
    for t in tests:
        t()
        print("OK", t.__name__)
    print(f"{len(tests)}/{len(tests)} tests extraction/modification")
