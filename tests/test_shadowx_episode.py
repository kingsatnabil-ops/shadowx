"""Socle Build permanent : WorldState, config unique, QC avant encode,
LINES source unique, graine déterministe, preview 6, formulaire
4 champs, 3 épisodes verts avant suite."""
import copy, hashlib, sys, tempfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))
from shadowx_episode import (CONFIG, EPISODE_FORMS, FORM_FIELDS,
                             episode_from_form, validate_form,
                             validate_world, make_preview,
                             assert_pre_encode, three_episodes_green, rng)
import shadowx_dessin_anime as da


def test_config_unique_et_graine_deterministe():
    assert (da.W, da.H, da.FPS) == (CONFIG.width, CONFIG.height, CONFIG.fps)
    assert rng().random() == rng().random()
    # même frame, même graine -> mêmes octets
    durs = {(i, j): 2.0 for i in range(6) for j in range(2)}
    scenes, _ = da.build_timeline(durs)
    h = [hashlib.sha256(da.frame(2, scenes[2], scenes[2]["start"] + 1.0,
                                 scenes).tobytes()).hexdigest()
         for _ in range(2)]
    assert h[0] == h[1]


def test_lines_source_unique():
    ep = episode_from_form(EPISODE_FORMS[0])
    assert da.LINES == ep["lines"]
    assert [s["lines"] for s in da.SCENES] == da.LINES
    src = Path(da.__file__).read_text(encoding="utf-8")
    for scene_lines in da.LINES:
        for _, text in scene_lines:
            assert src.count(text) == 0, f"copie de ligne: {text}"


def test_formulaire_4_champs():
    assert FORM_FIELDS == ("titre", "personnages", "objet", "morale")
    for form in EPISODE_FORMS:
        assert validate_form(form) == []
    assert validate_form({**EPISODE_FORMS[0], "prix": "10"})  # 5e champ
    assert validate_form({k: v for k, v in EPISODE_FORMS[0].items()
                          if k != "morale"})
    assert validate_form({**EPISODE_FORMS[0], "objet": "pomme 25 DH"})


def test_worldstate_continuite():
    ep = episode_from_form(EPISODE_FORMS[0])
    assert validate_world(ep["world"]) == []
    bad = copy.deepcopy(ep["world"])
    bad[2].prop_state = "partage"      # perdu -> partage : téléportation
    bad[3].time_of_day = "jour"        # le temps recule
    bad[4].characters["milo"]["x"] = 5000
    errs = validate_world(bad)
    assert len(errs) >= 3, errs


def test_preview_6_et_porte_pre_encode():
    durs = {(i, j): 2.0 for i in range(6) for j in range(2)}
    scenes, total = da.build_timeline(durs)
    sb, errs = da.storyboard_qc(scenes, total)
    assert errs == []
    plan = dict(sb["plan"]); plan["scenes"] = sb["scenes"]
    ep = episode_from_form(EPISODE_FORMS[0])
    with tempfile.TemporaryDirectory() as td:
        preview = make_preview(da.frame, scenes, Path(td) / "preview")
        assert preview["ok"] and len(preview["images"]) == 6
        assert assert_pre_encode(plan, ep["world"], preview)
        # preview rouge ou monde cassé = aucun encode
        for bad_preview, bad_world in (
                ({"ok": False, "images": []}, ep["world"]),
                (preview, [copy.deepcopy(ep["world"][0])] * 6)):
            try:
                assert_pre_encode(plan, bad_world, bad_preview)
                raise AssertionError("porte pré-encode ouverte à tort")
            except AssertionError as e:
                assert "pré-encode" in str(e)


def test_3_episodes_verts_avant_suite():
    def check(ep):
        errs = validate_world(ep["world"])
        if len(ep["scenes"]) != CONFIG.scenes_per_episode:
            errs.append("scènes != 6")
        if any(len(s["lines"]) != CONFIG.lines_per_scene
               for s in ep["scenes"]):
            errs.append("lignes/scène != 2")
        return errs
    res = three_episodes_green(check)
    assert res["tous_verts"] and res["suite_autorisee"], res
    assert len(res["episodes"]) == 3
    rouge = three_episodes_green(lambda ep: ["rouge"])
    assert not rouge["suite_autorisee"]


if __name__ == "__main__":
    for n, f in list(globals().items()):
        if n.startswith("test_"):
            f(); print("OK", n)
