"""Tests QC équipe 1 : chaque défaut historique rejeté, cas sain accepté.

Régression du défaut du 25 déc. 2026 (sous-titre tkchab/lmdamma au lieu
de التكشيطة/المدمة, désaligné de la voix) + variantes que la garde
existante (4 formes exactes, caption seul, aucun timing) laissait passer.
"""
import copy
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
from shadowx_qc_equipe1 import (assert_qc_equipe1, check_terms,
                                qc_equipe1)

# Cas sain de référence : dialogue darija, voix = sous-titre mot à mot,
# timings mesurés alignés, termes arabes exacts, pas de queue statique.
GOOD = {
    "video_dur": 7.6, "voice_end": 7.0, "last_visual_change_at": 7.2,
    "scenes": [
        {"start": 0.2, "dur": 3.3,
         "text": "هاد التكشيطة المغربية زوينة بزاف",
         "voice": "هاد التكشيطة المغربية زوينة بزاف",
         "voice_start": 0.2, "voice_end": 3.4,
         "caption_start": 0.2, "caption_end": 3.5},
        {"start": 3.6, "dur": 3.4,
         "text": "غير ما تنسايش المدمة",
         "voice": "غير ما تنسايش المدمة",
         "voice_start": 3.6, "voice_end": 7.0,
         "caption_start": 3.65, "caption_end": 7.1},
    ],
}


def codes(plan, **kw):
    return {d["code"] for d in qc_equipe1(plan, **kw)["defects"]}


def mut(fn):
    plan = copy.deepcopy(GOOD)
    fn(plan)
    return plan


def test_cas_sain_go_mesure():
    out = qc_equipe1(GOOD)
    assert out["verdict"] == "GO", out
    assert out["critical"] == 0 and out["major"] == 0
    assert out["metrics"]["max_onset_offset_s"] == 0.05
    assert out["metrics"]["min_coverage"] == 0.985
    assert out["metrics"]["min_token_recall"] == 1.0
    assert assert_qc_equipe1(GOOD)


def test_defaut_historique_tkchab_lmdamma_rejete():
    plan = mut(lambda p: p["scenes"][0].update(
        text="Had tkchab zwin", voice="هاد التكشيطة زوينة"))
    out = qc_equipe1(plan)
    assert out["verdict"] == "NO-GO" and out["critical"] >= 1
    assert "banned_transliteration" in codes(plan)
    plan2 = mut(lambda p: p["scenes"][1].update(
        text="ma tnsaych lmdamma"))
    assert "banned_transliteration" in codes(plan2)


def test_variantes_translitteration_rejetees():
    # Formes que l'ancienne garde (4 mots exacts) laissait passer.
    for bad in ("takchita", "tekchitta", "tkchita", "t9chita",
                "taqchita", "tkchabek", "lmdama", "mdama",
                "madamma", "almdamma"):
        plan = mut(lambda p, b=bad: p["scenes"][0].update(
            text=f"Had {b} zwina", voice="هاد زوينة"))
        assert "banned_transliteration" in codes(plan), bad


def test_fautes_arabes_rejetees():
    for bad in ("التكشاب", "تكشيته", "المدامة", "المدمه", "لمدامه"):
        plan = mut(lambda p, b=bad: p["scenes"][0].update(
            text=f"هاد {b} زوينة", voice="هاد زوينة"))
        assert "banned_arabic_spelling" in codes(plan), bad


def test_terme_exact_avec_diacritiques_accepte():
    plan = mut(lambda p: p["scenes"][0].update(
        text="هاد التَّكْشِيطَة المغربية زوينة بزاف"))
    assert "banned_arabic_spelling" not in codes(plan)


def test_texte_reshape_presentation_rejete():
    reshaped = "ﺍﻟﺘﻜﺸﻴﻄﺔ"  # formes de présentation = double bidi
    plan = mut(lambda p: p["scenes"][0].update(text=reshaped))
    assert "arabic_presentation_forms" in codes(plan)


def test_caption_mensongere_inverse_rejetee():
    # Sous-titre dit المدمة, voix ne le dit pas : sens inverse du
    # défaut historique, non couvert par l'ancienne garde.
    plan = mut(lambda p: p["scenes"][1].update(
        voice="غير ما تنسايش الحزام"))
    assert "term_captioned_not_spoken" in codes(plan)


def test_voix_sans_sous_titre_rejetee():
    plan = mut(lambda p: p["scenes"][1].update(text=""))
    out = qc_equipe1(plan)
    assert "caption_missing" in codes(plan) and out["critical"] >= 1


def test_voix_script_translittere_rejete():
    # Le script voix lui-même : TTS lirait tkchab, pas تكشيطة.
    plan = mut(lambda p: p["scenes"][0].update(voice="Had tkchab zwin"))
    assert "banned_transliteration" in codes(plan)


def test_offset_onset_mesure_rejete():
    plan = mut(lambda p: p["scenes"][0].update(
        caption_start=0.9, caption_end=3.5))
    out = qc_equipe1(plan)
    assert "caption_onset_offset" in codes(plan)
    assert out["metrics"]["max_onset_offset_s"] == 0.7


def test_couverture_partielle_rejetee():
    plan = mut(lambda p: p["scenes"][0].update(caption_end=1.6))
    assert "caption_coverage_low" in codes(plan)
    assert "caption_ends_before_voice" in codes(plan)


def test_sous_titre_qui_traine_rejete():
    plan = mut(lambda p: p["scenes"][0].update(
        caption_end=5.0, start=0.2, dur=4.8))
    # fenêtre décalée aussi sur la scène 2 -> overlap possible, on ne
    # teste que le code linger
    assert "caption_lingers" in codes(plan)


def test_cps_illisible_rejete():
    plan = mut(lambda p: p["scenes"][0].update(
        text="هاد التكشيطة المغربية زوينة بزاف ياك أ صاحبي غادي تجيك واعرة",
        voice="هاد التكشيطة المغربية زوينة بزاف ياك أ صاحبي غادي تجيك واعرة",
        caption_start=0.2, caption_end=1.2, voice_end=1.2))
    assert "caption_cps_too_high" in codes(plan)


def test_voix_differente_sous_titre_rejete():
    plan = mut(lambda p: p["scenes"][0].update(
        voice="هاد القفطان المغربي زوين بزاف"))
    assert "voice_caption_token_mismatch" in codes(plan)


def test_resume_assume_passe_mais_termes_restent_bloquants():
    plan = mut(lambda p: p["scenes"][0].update(
        text="التكشيطة زوينة", caption_summary=True))
    assert "voice_caption_token_mismatch" not in codes(plan)
    plan_bad = mut(lambda p: p["scenes"][0].update(
        text="tkchab zwina", caption_summary=True))
    assert "banned_transliteration" in codes(plan_bad)


def test_timings_absents_majeur_mode_strict():
    plan = mut(lambda p: [s.pop(k) for s in p["scenes"]
                          for k in ("voice_start", "voice_end",
                                    "caption_start", "caption_end")])
    assert "voice_timing_missing" in codes(plan)
    # Mode rapport explicite pour plans historiques : plus de majeur
    # timing, mais les gardes termes restent actives.
    assert "voice_timing_missing" not in codes(plan, require_timings=False)
    plan["qc_equipe1"] = {"require_timings": False}
    assert "voice_timing_missing" not in codes(plan)


def test_queue_statique_rejetee():
    plan = mut(lambda p: p.update(video_dur=11.0))
    out = qc_equipe1(plan)
    assert "static_tail" in codes(plan)
    assert out["metrics"]["static_tail_s"] == 3.8


def test_tete_statique_rejetee():
    plan = mut(lambda p: p["scenes"][0].update(
        voice_start=2.5, caption_start=2.5))
    assert "static_head" in codes(plan)


def test_caption_hors_beat_rejetee():
    plan = copy.deepcopy(GOOD)
    plan["beats"] = [0.2, 3.6]
    assert "caption_off_beat" in codes(plan)  # 3.65 vs beat 3.6
    plan["scenes"][1]["caption_start"] = 3.6
    assert "caption_off_beat" not in codes(plan)


def test_caption_segments_et_overlap():
    plan = {
        "video_dur": 4.4, "voice_end": 4.0,
        "last_visual_change_at": 4.2,
        "scenes": [{"start": 0.0, "dur": 4.0, "caption_segments": [
            {"text": "هاد التكشيطة زوينة", "voice": "هاد التكشيطة زوينة",
             "start": 0.0, "end": 2.0,
             "voice_start": 0.0, "voice_end": 2.0},
            {"text": "وما تنسايش المدمة", "voice": "وما تنسايش المدمة",
             "start": 2.0, "end": 4.0,
             "voice_start": 2.0, "voice_end": 4.0}]}]}
    assert qc_equipe1(plan)["verdict"] == "GO", qc_equipe1(plan)
    plan["scenes"][0]["caption_segments"][1]["start"] = 1.5
    plan["scenes"][0]["caption_segments"][1]["voice_start"] = 1.5
    assert "caption_overlap" in codes(plan)


def test_extra_events_et_captions_liste_scannes():
    plan = copy.deepcopy(GOOD)
    plan["extra_text_events"] = [
        {"start": 0.0, "dur": 1.0, "layer": "hook", "text": "tkchab !"}]
    assert "banned_transliteration" in codes(plan)
    plan2 = copy.deepcopy(GOOD)
    plan2["captions"] = ["lmdamma zwina"]
    assert "banned_transliteration" in codes(plan2)


def test_faux_positifs_evites():
    # URL, mot français « damma » (signe diacritique), mot contenant
    # la suite sans frontière : aucun blocage.
    assert check_terms("Voir hivernia.com/tkchab", 0, "sous-titre") == []
    assert check_terms("la damma est un signe", 0, "sous-titre") == []
    assert check_terms("التكشيطة والمدمة", 0, "sous-titre") == []


def test_entrees_invalides_sans_crash():
    assert qc_equipe1(None)["verdict"] == "GO"  # rien à prouver, 0 segment
    assert qc_equipe1({"scenes": ["x", {"start": "a"}]})["metrics"]["segments"] == 1
    out = qc_equipe1({"scenes": [{"text": 123, "voice": None,
                                  "start": "a", "dur": None}]})
    assert out["verdict"] in ("GO", "NO-GO")  # rejet propre, pas de crash


def test_scene_statique_mesuree_rejetee():
    plan = mut(lambda p: p["scenes"][0].update(motion_ratio=0.01))
    assert "static_scene" in codes(plan)
    plan_ok = mut(lambda p: p["scenes"][0].update(motion_ratio=0.4))
    assert "static_scene" not in codes(plan_ok)
