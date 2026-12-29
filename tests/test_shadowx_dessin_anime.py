"""Dessin animé Milo & Louna v2 : les défauts v1 (halo opaque, gabarit
répété, caption bloc sombre, poses statiques, continuité, bouche
désynchronisée, musique café) doivent être rejetés par QC + auto-learn,
et le plan v2 réel du module doit passer."""
import copy, sys
sys.path.insert(0, str(__import__('pathlib').Path(__file__).parent.parent))
from shadowx_qc import qc_plan, qc_cartoon
from shadowx_learn import load_rules, check_plan_learned
import shadowx_dessin_anime as da


def v2_plan():
    durs = {(i, j): 2.0 for i in range(6) for j in range(2)}
    scenes, total = da.build_timeline(durs)
    sb, errs = da.storyboard_qc(scenes, total)
    assert errs == [], errs
    plan = dict(sb["plan"]); plan["scenes"] = sb["scenes"]
    return plan


def test_plan_v2_ok_qc_et_auto_learn():
    plan = v2_plan()
    assert qc_cartoon(plan) == []
    assert qc_plan(plan) == [], qc_plan(plan)
    cartoon_rules = [r for r in load_rules()
                     if r["check"].startswith("cartoon_")]
    assert len(cartoon_rules) == 7, cartoon_rules
    assert check_plan_learned(plan, rules=cartoon_rules) == []


def test_reproduction_defauts_v1_rejetee():
    plan = v2_plan()
    bad = copy.deepcopy(plan)
    bad["cartoon"]["halo_max_alpha"] = 255
    bad["cartoon"]["halo_max_radius_px"] = 330
    for s in bad["scenes"]:
        s["layout"] = "frontal-meme-gabarit"
        s["motion"] = {"parallax": False, "squash_stretch": False,
                       "intensity": 0.0}
    bad["cartoon"]["caption"] = {"dark_block": True, "font_px": 54,
                                 "bottom_margin_px": 320}
    bad["cartoon"]["time_progression_declared"] = False
    bad["cartoon"]["mouth_sync"] = "sinus-libre"
    bad["cartoon"]["music_ambiance"] = "cafe"
    bad["cartoon"]["transition_dur"] = 0
    bad["cartoon"]["hook"] = {"title_at_s": 99, "title_dur_s": 0}
    errs = qc_plan(bad)
    for mot in ("halo", "gabarit", "caption", "pose", "continuité",
                "bouche", "musique", "transition", "accroche"):
        assert any(mot in e for e in errs), (mot, errs)
    learned = check_plan_learned(bad)
    assert sum("appris" in e and "cartoon" in e for e in learned) >= 6, learned


def test_lip_sync_sur_timings_mots():
    # bouche fermée entre les mots, ouverte pendant un mot (voix v1 en cache)
    spans = da.word_spans(0, 0, "milo")
    assert spans, "timings de mots absents"
    durs = {(i, j): 2.0 for i in range(6) for j in range(2)}
    scenes, _ = da.build_timeline(durs)
    start = scenes[0]["lines_timed"][0]["start"]
    who, mouth = da.speaking(scenes, start + (spans[0][0] + spans[0][1]) / 2)
    assert who == "milo" and mouth > 0.3
    if len(spans) > 1 and spans[1][0] - spans[0][1] > 0.05:
        _, mouth_gap = da.speaking(
            scenes, start + (spans[0][1] + spans[1][0]) / 2)
        assert mouth_gap == 0.0


def _generic_future_cartoon():
    """Autre dessin animé futur (robot + chat), aucun lien Milo/Louna."""
    from shadowx_qc import cartoon_defaults
    scenes = []
    for i, lay in enumerate(["atelier", "rue", "toit", "jardin", "fin"]):
        scenes.append({
            "start": i * 3.0, "dur": 3.0, "layout": lay,
            "time_of_day": "jour", "visual_tags": ["robot", "chat"],
            "visual": "Le personnage robot suit le chat",
            "characters": ["robot", "chat"],
            "text": "Robot : Allons-y !" if i < 4 else "ShadowX",
            "voice": "Allons-y !", "layer": "caption",
            "motion": {"parallax": True, "squash_stretch": True,
                       "intensity": 0.3},
            "safe_box": {"margin_l": 80, "margin_r": 140,
                         "margin_top": 160}})
    return {"title": "Robot et Chat — dessin animé", "brand": "ShadowX",
            "subject_tags": ["robot", "chat"], "scenes": scenes,
            "styles": [{"font": "DejaVu Sans", "size": 58,
                        "color": "&H00FFFFFF", "outline": 2,
                        "margin_l": 60, "margin_r": 140,
                        "margin_v": 340, "alignment": 2}],
            "grade": {"id": "cartoon-chaud", "saturation": 1.05,
                      "brightness": 0.0},
            "audio_dur": 15.0, "video_dur": 15.0, "voice_end": 14.2,
            "loudnorm": {"I": -14, "TP": -1.5},
            "cartoon": cartoon_defaults()}


def test_permanent_tous_futurs_dessins_animes():
    """Règles permanentes : un AUTRE dessin animé conforme passe, le
    même avec les défauts v1 est rejeté, et omettre vertical/niveau/
    cartoon ne permet pas d'échapper (détection par personnages/titre)."""
    from shadowx_qc import is_cartoon_plan
    from shadowx_content import make_storyboard, qc_storyboard
    plan = _generic_future_cartoon()
    assert is_cartoon_plan(plan) and qc_plan(plan) == [], qc_plan(plan)
    # échappatoire 1 : aucun vertical/niveau (déjà le cas) + défauts v1
    bad = copy.deepcopy(plan)
    bad["cartoon"]["halo_cumulative_alpha"] = 0.9
    bad["cartoon"]["caption"]["speaker_dot_overlap"] = True
    bad["cartoon"]["mouth_sync"] = "sinus"
    for sc in bad["scenes"]:
        sc["layout"] = "frontal"
    errs = qc_plan(bad)
    assert any("halo" in e for e in errs) and any("gabarit" in e for e in errs)
    assert any("appris" in e and "cartoon" in e
               for e in check_plan_learned(bad))
    # échappatoire 2 : supprimer tout le bloc cartoon
    evasion = copy.deepcopy(plan); del evasion["cartoon"]
    assert is_cartoon_plan(evasion)
    assert any("non déclaré" in e for e in qc_plan(evasion))
    assert any("appris" in e for e in check_plan_learned(evasion))
    # échappatoire 3 : storyboard dessin animé sans plan du tout
    sb = make_storyboard("Robot et Chat — dessin animé", "modern-fr", [
        {"dur": 3, "visual": "Le personnage robot court",
         "caption_fr": "Robot : Go !", "caption_ar": "هيا",
         "visual_tags": ["robot"], "text": "Robot : Go !",
         "voice": "Go !", "layer": "caption",
         "characters": ["robot"]}])
    assert qc_storyboard(sb), "dessin animé sans plan doit bloquer"
    # pas de faux positif : le plan café/commerce n'est pas un cartoon
    from test_shadowx_qc import GOOD
    assert not is_cartoon_plan(GOOD) and qc_cartoon(GOOD) == []


if __name__ == "__main__":
    for n, f in list(globals().items()):
        if n.startswith("test_"):
            f(); print("OK", n)
