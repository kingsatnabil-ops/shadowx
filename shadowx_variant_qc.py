#!/usr/bin/env python3
"""ShadowX — QC bloquant des variantes cache (rejet Nabil 26 déc. 2026 😢).

Défauts des 3 variantes « autres visages / autres blagues » rejetées :
lip-sync approximatif (voix TTS neuve posée sur des bouches cache qui
disaient autre chose), pas assez nouveau, même cadrage du début à la
fin. Elles avaient pourtant passé le QC fichier (loudness, gel, noir) :
le QC fichier ne prouve ni la synchro bouche, ni la nouveauté.

Règles permanentes, bloquantes, mesure absente = refus :
1. LIP-SYNC MESURÉ — tout dialogue NOUVEAU (TTS ou voix neuve) sur une
   bouche visible du cache exige une preuve mesurée : méthode reconnue
   (SyncNet LSE-C >= 6,0 et LSE-D <= 8,0, ou offset bouche/voix
   <= 40 ms avec couverture >= 90 %). « Approximatif » = refusé.
   Seules exemptions déclarées : audio d'origine du cache (la bouche
   dit exactement ce dialogue) ou bouche non visible / voix off
   déclarée sans gros plan bouche.
2. NOUVEAUTÉ MESURÉE — une variante présentée comme nouvelle exige un
   score de nouveauté >= 50/100 ET >= 2 axes de nouveauté parmi :
   dialogue nouveau (30), cadrages variés (25), structure
   (réordonnancement / multi-source 20, coupes 15), cast ou décor
   nouveau (15), captions/grade nouveaux (10). Changer seulement la
   voix TTS et les captions sur le même plan = 40/100, 1 axe utile :
   refusé (« pas assez nouveau »).
3. CADRAGE VARIÉ — au moins 2 cadrages distincts mesurés (échelle ou
   crop différents) et aucun cadrage unique sur > 80 % de la durée.
   Cadrage non déclaré/non mesuré = refusé.

Ce module ne génère rien, ne publie rien : il refuse ou laisse passer
un plan de variante AVANT rendu/livraison.
"""
import re

LSE_C_MIN = 6.0
LSE_D_MAX = 8.0
OFFSET_MS_MAX = 40.0
COVERAGE_MIN = 0.90
NOVELTY_MIN = 50
AXES_MIN = 2
DISTINCT_FRAMINGS_MIN = 2
SAME_FRAMING_RATIO_MAX = 0.80
DIALOGUE_OVERLAP_MAX = 0.50

LIPSYNC_METHODS = {"syncnet", "musetalk", "latentsync", "wav2lip",
                   "mouth_offset", "frame_mouth_offset"}
NEW_DIALOGUE_SOURCES = {"tts", "tts_new", "new_voice", "voix_neuve",
                        "voiceover_new"}
ORIGINAL_DIALOGUE_SOURCES = {"cache_audio", "original", "source_audio",
                             "cache", "gemini_bank", "gemini_voice_bank",
                             "voice_bank"}
APPROX_RE = re.compile(r"approxim|approx|à peu près|a peu pres|"
                       r"non mesur|unmeasured|estimé|estime", re.I)


def _defect(code, check, message):
    return {"code": code, "check": check, "severity": "critical",
            "message": message}


def is_cache_variant(plan):
    if not isinstance(plan, dict):
        return False
    kind = str(plan.get("kind") or plan.get("nature") or "").lower()
    if "variante" in kind or "cache_variant" in kind \
            or plan.get("cache_variant"):
        return True
    # Dialogue neuf sur matière cache = variante, même renommée.
    return bool(plan.get("source_clip") or plan.get("source_style")) \
        and str(plan.get("dialogue_source") or "").lower() \
        in NEW_DIALOGUE_SOURCES


def _framing_stats(plan):
    shots = plan.get("shots") or plan.get("framing_shots") or []
    framing = plan.get("framing") or {}
    if not shots and isinstance(framing, dict):
        shots = framing.get("shots") or []
    distinct, total, by_key = set(), 0.0, {}
    for s in shots:
        if not isinstance(s, dict):
            continue
        key = (str(s.get("scale") or s.get("cadrage") or ""),
               str(s.get("crop") or s.get("position") or ""))
        if not any(key):
            continue
        dur = float(s.get("dur") or s.get("duration_s") or 1.0)
        distinct.add(key)
        total += dur
        by_key[key] = by_key.get(key, 0.0) + dur
    if not distinct and isinstance(framing, dict) \
            and framing.get("distinct_framings") is not None:
        n = int(framing["distinct_framings"])
        ratio = framing.get("same_framing_ratio")
        return n, (float(ratio) if ratio is not None
                   else (1.0 if n <= 1 else 0.5))
    if not distinct:
        return 0, None
    return len(distinct), (max(by_key.values()) / total if total else 1.0)


def novelty(plan):
    """Score /100 + axes, calculés depuis les faits déclarés/mesurés.

    Aucun axe n'est accordé sur une simple affirmation « nouveau » :
    chaque axe exige son fait (overlap dialogue, cadrages, structure,
    cast/décor, captions/grade).
    """
    axes, score = [], 0
    overlap = plan.get("dialogue_overlap_ratio")
    if overlap is None:
        overlap = (plan.get("novelty") or {}).get("dialogue_overlap_ratio")
    src = str(plan.get("dialogue_source") or "").lower()
    if src in NEW_DIALOGUE_SOURCES and overlap is not None \
            and float(overlap) <= DIALOGUE_OVERLAP_MAX:
        axes.append("dialogue_nouveau"); score += 30
    distinct, ratio = _framing_stats(plan)
    if distinct >= DISTINCT_FRAMINGS_MIN \
            and ratio is not None and ratio <= SAME_FRAMING_RATIO_MAX:
        axes.append("cadrages_varies"); score += 25
    structure = plan.get("structure") or {}
    if plan.get("segment_reorder") or plan.get("multi_source") \
            or structure.get("reorder") or structure.get("multi_source"):
        axes.append("structure"); score += 20
    elif int(plan.get("segments") or structure.get("segments") or 0) >= 2:
        axes.append("structure_coupes"); score += 15
    if plan.get("new_character") or plan.get("new_decor") \
            or plan.get("new_cast"):
        axes.append("cast_decor_nouveau"); score += 15
    if plan.get("new_captions") or plan.get("new_grade"):
        axes.append("captions_grade"); score += 10
    return {"score": min(score, 100), "axes": axes,
            "distinct_framings": distinct, "same_framing_ratio": ratio,
            "dialogue_overlap_ratio": overlap}


def _lipsync_defects(plan):
    src = str(plan.get("dialogue_source") or "").lower()
    if src in ORIGINAL_DIALOGUE_SOURCES:
        return []  # la bouche cache dit exactement ce dialogue
    if plan.get("mouth_visible") is False \
            or plan.get("voiceover_no_mouth"):
        return []  # exemption déclarée : pas de bouche à synchroniser
    if src not in NEW_DIALOGUE_SOURCES:
        return [_defect(
            "variant_lipsync_unmeasured", "variant_lipsync_measured",
            "variante cache: source du dialogue non déclarée "
            "(cache_audio d'origine ou dialogue neuf) — lip-sync "
            "non prouvé, refusé")]
    lip = plan.get("lip_sync") or {}
    note = " ".join(str(lip.get(k) or "") for k in
                    ("note", "method", "status"))
    if APPROX_RE.search(note) or APPROX_RE.search(
            str(plan.get("nature") or "")):
        return [_defect(
            "tts_on_cache_mouths", "variant_lipsync_measured",
            "variante cache: dialogue TTS/neuf sur bouches cache avec "
            "lip-sync approximatif/non mesuré — refusé (rejet "
            "26 déc. 2026), preuve SyncNet/offset exigée")]
    method = str(lip.get("method") or "").lower()
    measured = bool(lip.get("measured")) and method in LIPSYNC_METHODS
    if not measured:
        return [_defect(
            "tts_on_cache_mouths", "variant_lipsync_measured",
            "variante cache: dialogue TTS/neuf sur bouches cache sans "
            "preuve lip-sync mesurée (méthode reconnue requise: "
            + "/".join(sorted(LIPSYNC_METHODS)) + ") — refusé")]
    lse_c, lse_d = lip.get("lse_c"), lip.get("lse_d")
    offset, coverage = lip.get("offset_ms"), lip.get("coverage")
    syncnet_ok = lse_c is not None and lse_d is not None \
        and float(lse_c) >= LSE_C_MIN and float(lse_d) <= LSE_D_MAX
    offset_ok = offset is not None and coverage is not None \
        and abs(float(offset)) <= OFFSET_MS_MAX \
        and float(coverage) >= COVERAGE_MIN
    if not (syncnet_ok or offset_ok):
        return [_defect(
            "variant_lipsync_unmeasured", "variant_lipsync_measured",
            f"variante cache: lip-sync mesuré insuffisant "
            f"(LSE-C={lse_c} min {LSE_C_MIN}, LSE-D={lse_d} "
            f"max {LSE_D_MAX}, offset={offset}ms max "
            f"{OFFSET_MS_MAX:.0f}ms, couverture={coverage} "
            f"min {COVERAGE_MIN:.0%}) — refusé")]
    return []


def evaluate_variant(plan):
    """Verdict GO/NO-GO d'un plan de variante cache. [] défaut = GO."""
    if not is_cache_variant(plan):
        return {"verdict": "GO", "defects": [], "applies": False,
                "novelty": novelty(plan)}
    defects = list(_lipsync_defects(plan))
    nov = novelty(plan)
    distinct, ratio = nov["distinct_framings"], nov["same_framing_ratio"]
    if distinct == 0:
        defects.append(_defect(
            "variant_same_framing", "variant_framing_diversity",
            "variante cache: cadrage non déclaré/non mesuré — "
            "même cadrage non exclu, refusé"))
    elif distinct < DISTINCT_FRAMINGS_MIN \
            or (ratio is not None and ratio > SAME_FRAMING_RATIO_MAX):
        defects.append(_defect(
            "variant_same_framing", "variant_framing_diversity",
            f"variante cache: même cadrage ({distinct} cadrage(s) "
            f"distinct(s), ratio dominant {ratio}) — minimum "
            f"{DISTINCT_FRAMINGS_MIN} cadrages, dominant "
            f"<= {SAME_FRAMING_RATIO_MAX:.0%}, refusé"))
    overlap = nov["dialogue_overlap_ratio"]
    if str(plan.get("dialogue_source") or "").lower() \
            in NEW_DIALOGUE_SOURCES and overlap is None:
        defects.append(_defect(
            "variant_novelty_weak", "variant_novelty_min",
            "variante cache: nouveauté du dialogue non mesurée "
            "(dialogue_overlap_ratio absent) — refusé"))
    elif overlap is not None and float(overlap) > DIALOGUE_OVERLAP_MAX \
            and plan.get("claim_new_dialogue", True):
        defects.append(_defect(
            "variant_novelty_weak", "variant_novelty_min",
            f"variante cache: dialogue quasi identique à la source "
            f"(overlap {float(overlap):.0%} > "
            f"{DIALOGUE_OVERLAP_MAX:.0%}) présenté comme autre "
            f"blague — refusé"))
    if nov["score"] < NOVELTY_MIN or len(nov["axes"]) < AXES_MIN:
        defects.append(_defect(
            "variant_novelty_weak", "variant_novelty_min",
            f"variante cache: nouveauté faible {nov['score']}/100 "
            f"(min {NOVELTY_MIN}), axes {nov['axes']} "
            f"(min {AXES_MIN}) — changer voix/captions sur le même "
            f"plan ne suffit pas, refusé"))
    return {"verdict": "GO" if not defects else "NO-GO",
            "defects": defects, "applies": True, "novelty": nov,
            "counts": {"critical": len(defects), "major": 0,
                       "minor": 0}}


def assert_variant_go(plan):
    result = evaluate_variant(plan)
    if result["verdict"] != "GO":
        raise SystemExit(
            "variante cache refusée (QC bloquant 26 déc. 2026):\n- "
            + "\n- ".join(d["message"] for d in result["defects"]))
    return result


def rejected_variants_plan():
    """Reproduction du plan rejeté : TTS neuf, même cadrage, captions."""
    return {"kind": "cache_variant", "source_style": "sketch-darija",
            "dialogue_source": "tts_new", "mouth_visible": True,
            "nature": "variante cache: vidéo cache muette + voix TTS "
                      "nouvelle, lip-sync approximatif",
            "dialogue_overlap_ratio": 0.1, "new_captions": True,
            "shots": [{"scale": "large", "crop": "centre", "dur": 9.0}]}


def status():
    bad = evaluate_variant(rejected_variants_plan())
    good = evaluate_variant({
        "kind": "cache_variant", "source_style": "sketch-darija",
        "dialogue_source": "cache_audio", "mouth_visible": True,
        "segment_reorder": True, "new_captions": True,
        "shots": [{"scale": "large", "crop": "centre", "dur": 3.0},
                  {"scale": "punch", "crop": "gauche", "dur": 3.0},
                  {"scale": "punch", "crop": "droite", "dur": 3.0}]})
    checks = {d["check"] for d in bad["defects"]}
    return {"ok": bad["verdict"] == "NO-GO" and good["verdict"] == "GO"
            and checks == {"variant_lipsync_measured",
                           "variant_framing_diversity",
                           "variant_novelty_min"},
            "rejected_verdict": bad["verdict"],
            "rejected_checks": sorted(checks),
            "rejected_novelty": bad["novelty"],
            "good_verdict": good["verdict"],
            "thresholds": {"lse_c_min": LSE_C_MIN, "lse_d_max": LSE_D_MAX,
                           "offset_ms_max": OFFSET_MS_MAX,
                           "novelty_min": NOVELTY_MIN,
                           "axes_min": AXES_MIN}}
