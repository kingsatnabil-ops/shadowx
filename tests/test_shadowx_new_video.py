import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import shadowx_new_video as nv


def test_parse_beach_combat_and_driver():
    s = nv.parse_prompt("combat sur une plage au coucher du soleil", 1)
    assert s["location"] == "plage" and s["action"] == "combat"
    assert len(s["characters"]) == 2 and s["paid"] is False
    assert s["style"] == "humain-max" and s["photoreal"] is False
    assert s["render"]["dimension"] == "humain-max" and s["render"]["mesh_gpu"] is False
    c = nv.parse_prompt("conduite voiture sur route", 3)
    assert c["action"] == "conduite" and c["location"] == "route"


def test_long_brief_not_hijacked_by_substrings():
    # Régression 28 déc. : « camera »/« premium » contiennent « mer »,
    # le brief parapluie de Claude et la promo ChatGPT sortaient en
    # combat sur la plage.
    s = nv.parse_prompt(
        "قردوش the monkey with an umbrella in the rain, street scene, "
        "stable lateral tracking camera, no fighting, premium quality",
        707)
    assert s["location"] == "ville" and s["action"] == "marche"
    assert "parapluie" in s["props"] and "pluie" in s["props"]
    assert s["characters"][0]["species"] == "singe"
    p = nv.parse_prompt(
        "SHADOWX premium product presentation, slogan, modern promo "
        "video, camera slowly pushes in", 1)
    assert p["location"] == "ville" and p["action"] == "salut"
    assert p["title"] == "SHADOWX" and p["moment"] == "nuit"


def test_seed_changes_video_spec():
    a = nv.parse_prompt("danse en ville la nuit", 1)
    b = nv.parse_prompt("danse en ville la nuit", 2)
    assert a["spec_hash"] != b["spec_hash"]


def test_doctor_can_fabricate_without_gpu_or_key():
    d = nv.doctor()
    assert d["ok"] and d["can_fabricate_new_videos"]
    assert d["gpu_required"] is False and d["api_key_required"] is False
    assert d["paid"] is False and "humain-max" in d["style"]
    assert "humain-max" in d["styles"] and "3d-volumetrique" in d["styles"]


def test_generate_real_new_mp4_and_duplicate_refused(tmp_path, monkeypatch):
    monkeypatch.setattr(nv, "REGISTRY", tmp_path / "registry.json")
    out = tmp_path / "new.mp4"
    r = nv.generate("combat plage coucher du soleil", seed=42,
                    duration=2.0, out=out, feed=False)
    assert r["ok"] and out.is_file() and out.stat().st_size > 10000
    assert r["qc"]["checks"]["motion_between_frames"]
    assert r["qc"]["checks"]["first_frame_bright_no_fadein"]
    again = nv.generate("combat plage coucher du soleil", seed=42,
                        duration=2.0, out=tmp_path / "dup.mp4", feed=False)
    assert again["ok"] is False and "doublon" in again["error"]
    other = nv.generate("combat plage coucher du soleil", seed=43,
                        duration=2.0, out=tmp_path / "other.mp4", feed=False)
    assert other["ok"] and other["sha256"] != r["sha256"]


if __name__ == "__main__":
    import tempfile
    test_parse_beach_combat_and_driver()
    test_seed_changes_video_spec()
    test_doctor_can_fabricate_without_gpu_or_key()
    print("3/3 (generate test via pytest)")


def test_humain_max_default_3d_and_2d_on_request():
    b = nv.parse_prompt("bibliothèque des étoiles la nuit, marche, style 3D", 7)
    assert b["location"] == "bibliotheque" and b["action"] == "marche"
    assert b["style"] == "3d-volumetrique" and b["moment"] == "nuit"
    f = nv.parse_prompt("danse en ville dessin anime 2d", 7)
    assert f["style"] == "humain-2d-detaille"
    h = nv.parse_prompt("une femme marche en ville, style humain", 7)
    assert h["style"] == "humain-max"
    assert h["characters"][0]["female"] is True
    pose = nv._pose("marche", 1.0, 0.0)
    assert pose["hip_sway"] * pose["shoulder_sway"] <= 0  # contre-rotation
    frame = nv.render_frame(b, 2.0, 6.0)
    assert frame.size == (1280, 720)


def test_bibliotheque_recit_beau_sense():
    # Retour Nabil 28 déc. soir: « pas jolie ni sensée » -> récit,
    # puis « encore améliorer à maximum » -> v6 cinéma pictural
    s = nv.parse_prompt(
        "une femme marche dans une bibliothèque des étoiles la nuit, "
        "style humain", 280402)
    assert s["engine"] == "shadowx-new-video-7"
    assert s["location"] == "bibliotheque" and s["characters"][0]["female"]
    for t in (0.4, 3.6, 7.4):  # marcher -> prendre -> étoiles
        assert nv.render_frame(s, t, 8.0).size == (1280, 720)
    # marche sensée: traverse le cadre, ne fait pas de sur-place
    v = nv.parse_prompt("un homme marche en ville la nuit", 5)
    assert nv.render_frame(v, 1.0, 8.0).size == (1280, 720)


def test_v7_cinema_stereo_et_constellation(tmp_path=None):
    # v6/v7: récit 5 temps rendu à chaque beat + audio bibliothèque stéréo
    import tempfile, wave
    from pathlib import Path as _P
    s = nv.parse_prompt(
        "une femme marche dans une bibliothèque des étoiles la nuit, "
        "style humain", 280601)
    assert s["engine"] == "shadowx-new-video-7"
    for t in (0.4, 2.8, 3.6, 4.8, 6.0, 7.7):
        assert nv.render_frame(s, t, 8.0).size == (1280, 720)
    with tempfile.TemporaryDirectory() as d:
        wav = _P(d) / "a.wav"
        nv.synth_audio(s, 2.0, wav)
        with wave.open(str(wav)) as wf:
            assert wf.getnchannels() == 2
            assert wf.getframerate() == 48000
    assert nv.doctor()["engine"] == "shadowx-new-video-7"


def test_v7_nouveaux_lieux_actions_et_negations():
    # v7: +3 lieux (souk/café/cuisine), +2 actions (course/lecture)
    c = nv.parse_prompt(
        "une femme court dans le souk vers un etal d'oranges, le matin",
        280701)
    assert c["engine"] == "shadowx-new-video-7"
    assert c["location"] == "souk" and c["action"] == "course"
    assert c["populated"] is True and "marchand" in c["recit"]
    f = nv.parse_prompt("une femme lit un livre au cafe, le matin", 2)
    assert f["location"] == "cafe" and f["action"] == "lecture"
    assert f["populated"] is True
    k = nv.parse_prompt("un homme lit dans la cuisine", 3)
    assert k["location"] == "cuisine" and k["action"] == "lecture"
    # « marché » = lieu seulement en locution, pas l'action marche
    assert nv.parse_prompt("marche en ville", 1)["location"] == "ville"
    m = nv.parse_prompt("assis au marche aux epices", 1)
    assert m["location"] == "souk" and m["action"] == "lecture"
    # négations: clause niée seulement, la suite compte toujours
    n = nv.parse_prompt("pas de course, marche au souk", 1)
    assert n["location"] == "souk" and n["action"] == "marche"
    n = nv.parse_prompt("elle ne court pas, elle marche au souk", 1)
    assert n["location"] == "souk" and n["action"] == "marche"
    n = nv.parse_prompt("no running, reading in a cafe", 1)
    assert n["location"] == "cafe" and n["action"] == "lecture"
    n = nv.parse_prompt("sans cafe, lecture dans la cuisine", 1)
    assert n["location"] == "cuisine" and n["action"] == "lecture"
    n = nv.parse_prompt("no fighting in the souk, just walking", 1)
    assert n["location"] == "souk" and n["action"] != "combat"
    # logique: véhicule = route, pas de course en bibliothèque
    assert nv.parse_prompt("conduite au cafe", 1)["location"] == "route"
    b = nv.parse_prompt("course dans la bibliotheque", 1)
    assert b["location"] == "bibliotheque" and b["action"] == "marche"
    d = nv.doctor()
    assert {"souk", "cafe", "cuisine"} <= set(d["locations"])
    assert {"course", "lecture"} <= set(d["actions"])
    assert "souk" in d["populated_locations"]


def test_v7_rendu_et_audio_stereo():
    import tempfile, wave
    from pathlib import Path as _P
    # course: départ, pleine vitesse, arrivée devant l'étal
    s = nv.parse_prompt(
        "une femme court dans le souk vers un etal d'oranges, le matin",
        280701)
    for t in (0.3, 2.5, 5.5, 6.95):
        assert nv.render_frame(s, t, 7.0).size == (1280, 720)
    # lecture assise café + cuisine, page tournée incluse
    for prompt in ("une femme lit un livre au cafe, le matin",
                   "un homme lit dans la cuisine, le matin"):
        s = nv.parse_prompt(prompt, 280702)
        for t in (1.0, 2.45):
            assert nv.render_frame(s, t, 7.0).size == (1280, 720)
    # poses: course penchée, lecture assise (hanches abaissées)
    assert nv._pose("course", 1.0, 0.0, speed=1.0)["lean"] > 15
    assert nv._pose("lecture", 1.0, 0.0)["hip_drop"] > 0.2
    # profil de course: vitesse pleine puis décélération, temps
    # déformé croissant (foulée et sol synchronisés)
    spd_mid, tw_mid, _ = nv._course_state(0.5, 7.0)
    spd_end, tw_end, x_end = nv._course_state(1.0, 7.0)
    assert spd_mid == 1.0 and spd_end < 0.2 and tw_end > tw_mid
    assert x_end > 0.55
    # audio stéréo souk/course et café/lecture
    for prompt in ("une femme court dans le souk", "lecture au cafe"):
        s = nv.parse_prompt(prompt, 7)
        with tempfile.TemporaryDirectory() as dd:
            wav = _P(dd) / "a.wav"
            nv.synth_audio(s, 2.0, wav)
            with wave.open(str(wav)) as wf:
                assert wf.getnchannels() == 2
                assert wf.getframerate() == 48000
