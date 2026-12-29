"""Lieu « sous-marin » + action « nage » (29 déc. 2026).

Régression visée: un prompt récif/tortue/poissons tropicaux retombait
en marche ville/plage avec un humain debout. Ici: récif pictural CPU,
tortue qui nage, aucun humain, aucun titre, QC existant vert.
Fonctions sans argument: compatibles runner stdlib (tests/run_all.py)
et pytest.
"""
import sys
import tempfile
import wave
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import shadowx_new_video as nv

PROMPT = ("vidéo nature sous-marine, récif corallien, poissons "
          "tropicaux, tortue, rayons de soleil, eau turquoise")


def test_parse_sous_marin_prioritaire_sur_plage():
    s = nv.parse_prompt(PROMPT, 290701)
    assert s["location"] == "sous-marin" and s["action"] == "nage"
    assert s["characters"] == [] and s["title"] is None
    assert s["populated"] is False and s["moment"] == "jour"
    assert s["style"] == "animation-picturale-cpu"
    assert s["photoreal"] is False and s["paid"] is False
    assert s["render"]["mesh_gpu"] is False
    assert "aucun personnage humain" in s["render"]["character"]
    # même avec tous les mots de la plage, le récif gagne
    p = nv.parse_prompt(
        "plage mer sable ocean, récif corallien, tortue marine", 2)
    assert p["location"] == "sous-marin" and p["action"] == "nage"


def test_parse_variantes_et_negation():
    for prompt in ("underwater coral reef, tropical fish, sea turtle",
                   "plongée au milieu des coraux",
                   "un poisson tropical près du corail",
                   "snorkeling over the reef"):
        s = nv.parse_prompt(prompt, 3)
        assert s["location"] == "sous-marin", prompt
        assert s["action"] == "nage", prompt
    # négation respectée: pas de plongée -> la plage reste la plage
    n = nv.parse_prompt("pas de plongée, marche sur la plage", 1)
    assert n["location"] == "plage" and n["action"] == "marche"
    # les anciens lieux/actions ne bougent pas
    b = nv.parse_prompt("combat sur une plage au coucher du soleil", 1)
    assert b["location"] == "plage" and b["action"] == "combat"
    d = nv.doctor()
    assert "sous-marin" in d["locations"] and "nage" in d["actions"]
    assert "sous-marin" not in d["populated_locations"]
    assert "animation-picturale-cpu" in d["styles"]


def test_rendu_recif_clair_et_en_mouvement():
    s = nv.parse_prompt(PROMPT, 290701)
    first = nv.render_frame(s, 0.0, 7.0)
    mid = nv.render_frame(s, 3.5, 7.0)
    assert first.size == (1280, 720) and mid.size == (1280, 720)
    a = np.asarray(first, dtype=np.int16)
    b = np.asarray(mid, dtype=np.int16)
    # seuils du QC existant (_qc): 1re frame claire, mouvement réel
    assert float(np.mean(a)) > 55
    assert float(np.mean(np.abs(a - b))) > 4.0
    # eau turquoise dominante: vert et bleu nettement au-dessus du rouge
    rgb = np.asarray(first).reshape(-1, 3).mean(axis=0)
    assert rgb[1] > rgb[0] + 40 and rgb[2] > rgb[0] + 40


def test_audio_ambiant_sous_marin_stereo():
    s = nv.parse_prompt(PROMPT, 290701)
    with tempfile.TemporaryDirectory() as d:
        wav = Path(d) / "a.wav"
        nv.synth_audio(s, 2.0, wav)
        with wave.open(str(wav)) as wf:
            assert wf.getnchannels() == 2
            assert wf.getframerate() == 48000
            assert wf.getnframes() == 96000


def test_generate_court_qc_vert():
    with tempfile.TemporaryDirectory() as d:
        old = nv.REGISTRY
        nv.REGISTRY = Path(d) / "registry.json"
        try:
            out = Path(d) / "recif.mp4"
            r = nv.generate(PROMPT, seed=290702, duration=2.0,
                            out=out, feed=False)
        finally:
            nv.REGISTRY = old
        assert r["ok"] and out.is_file() and out.stat().st_size > 10000
        assert r["spec"]["location"] == "sous-marin"
        assert r["spec"]["action"] == "nage"
        assert all(r["qc"]["checks"].values()), r["qc"]
        assert r["published"] is False and r["paid"] is False


if __name__ == "__main__":
    test_parse_sous_marin_prioritaire_sur_plage()
    test_parse_variantes_et_negation()
    test_rendu_recif_clair_et_en_mouvement()
    test_audio_ambiant_sous_marin_stereo()
    test_generate_court_qc_vert()
    print("5/5 sous-marin")
