#!/usr/bin/env python3
"""ShadowX — QC logique + montage pro automatique (27 déc. 2026).

Né du défaut Vol.14 : voitures sans pilote publiées, puis montage
jugé « pas au point » par Nabil. Règles bloquantes, automatiques,
branchées dans la porte unique `shadowx_defect_solutions.evaluate`
(donc dans tout plan évalué par ShadowX) :

LOGIQUE DE SCÈNE (chaque clip du lot, jamais un échantillon)
1. Véhicule en mouvement => pilote VISIBLE, mains sur les commandes
   (volant), ceinture si intérieur visible. Déclaration absente =
   refus (mesure absente = NO-GO), sauf brief explicite
   `empty_vehicle_ok` (plan produit/décor vide demandé).
2. Lieu peuplé au brief (plage, nature, mer, rue…) ou
   `people_required` => gens visibles à l'écran. Lieu vide alors
   que le brief le peuple = refus.
3. Logo de marque ou plaque lisible = refus (recadrer/régénérer).
4. Anatomie : mains/visages déformés déclarés = refus ; en
   livraison finale, frames QC relues exigées (chaque clip).

MONTAGE PRO (assemblage déclaré : assembly/montage/format/clips)
5. Renouvellement : aucun plan/segment > 65 s sans renouvellement
   (modèle fourni par Nabil : nouvel élément ~chaque minute),
   >= 3 plans distincts, plan dominant <= 40 % de la durée
   (boucle identique longue = refus).
6. Transitions propres déclarées, coupes calées sur la musique
   (beat), titres dans la zone sûre.
7. Shorts : 1re frame pleine et lumineuse, AUCUN fondu d'ouverture
   (vignette noire), loudness -14 LUFS ±1, true peak <= -1 dBTP.

Chaque défaut porte son action automatique : régénérer le clip
(prompt correctif fourni, gratuit L3, paid=false), recadrer,
remonter, ou remesurer. Ne génère rien, ne publie rien, 0 €.
« Pro » reste le verdict de Nabil : QC GO = défauts exclus par
preuve, pas un label qualité.
"""
import json
import re
import sys

MAX_SEGMENT_S = 65.0
MIN_DISTINCT_SHOTS = 3
MAX_DOMINANT_RATIO = 0.40
LOUDNESS_TARGET = -14.0
LOUDNESS_TOL = 1.0
TRUE_PEAK_MAX = -1.0

VEHICLE_RE = re.compile(
    r"voiture|car\b|auto\b|véhicule|vehicule|cabriolet|berline|"
    r"coupe|coupé|suv|sports car|convertible|lowrider|moto|"
    r"motorcycle|bateau|boat|avion|plane", re.I)
POPULATED_RE = re.compile(
    r"plage|beach|nature|mer\b|sea\b|océan|ocean|rue|street|"
    r"souk|marché|market|parc|park|piscine|pool", re.I)
PEOPLE_RE = re.compile(
    r"gens|people|femme|woman|homme|man\b|couple|pilote|driver|"
    r"personne|surfeur|promeneur|baigneur", re.I)

SOLUTIONS = {
    "logique_scene": "régénérer le clip (prompt correctif auto, "
                     "gratuit) ou recadrer ; jamais publier le "
                     "défaut, jamais le défendre comme voulu",
    "montage_pro": "remonter : renouvellement <=65 s, plans variés, "
                   "coupes sur le beat, titres zone sûre, 1re "
                   "frame lumineuse, -14 LUFS",
}


def _defect(code, check, message, action):
    return {"code": code, "check": check, "severity": "critical",
            "message": message, "solution": SOLUTIONS[check],
            "action": action}


def _clips(plan):
    raw = plan.get("clips") or plan.get("segments") or []
    return [c if isinstance(c, dict) else {"id": str(c)}
            for c in raw]


def _brief(plan):
    return " ".join(str(plan.get(k) or "") for k in
                    ("brief", "prompt", "theme", "title", "label"))


def _regen_job(clip, reason, fix):
    return {"type": "regenerate_clip", "clip": clip.get("id"),
            "reason": reason, "paid": False, "route": "L3 gratuit "
            "(Flow/Gemini), ingestion QC avant cache",
            "prompt_fix": fix}


def evaluate(plan):
    """NO-GO dès qu'une règle logique/pro est violée ou non prouvée."""
    if not isinstance(plan, dict):
        return {"verdict": "NO-GO", "defects": [_defect(
            "plan_invalide", "logique_scene", "plan absent/invalide",
            {"type": "remeasure"})], "actions": []}
    defects = []
    clips = _clips(plan)
    brief = _brief(plan)
    final = bool(plan.get("final_delivery") or plan.get("livraison"))
    empty_ok = bool(plan.get("empty_vehicle_ok")
                    or plan.get("empty_scene_ok"))

    # --- Logique de scène, clip par clip (lot entier) -------------
    for i, clip in enumerate(clips):
        cid = clip.get("id") or f"clip-{i}"
        text = " ".join(str(clip.get(k) or "") for k in
                        ("scene", "description", "prompt", "setting"))
        vehicle = clip.get("vehicle_moving")
        if vehicle is None and (VEHICLE_RE.search(text)
                                or clip.get("vehicle")):
            vehicle = True
        if vehicle and not empty_ok \
                and not clip.get("empty_vehicle_ok"):
            if clip.get("driver_visible") is not True:
                defects.append(_defect(
                    "vehicule_sans_pilote", "logique_scene",
                    f"{cid} : véhicule en mouvement sans pilote "
                    "visible prouvé (défaut Vol.14, bloquant)",
                    _regen_job(clip, "pilote absent/non prouvé",
                               "beautiful woman or handsome man "
                               "visibly driving, hands on the "
                               "steering wheel, seatbelt on, "
                               "perfect hands and face, no logo, "
                               "no readable plate")))
            elif clip.get("hands_on_controls") is not True:
                defects.append(_defect(
                    "pilote_mains_absentes", "logique_scene",
                    f"{cid} : pilote visible mais mains sur le "
                    "volant non prouvées",
                    _regen_job(clip, "mains hors volant",
                               "both hands on the steering wheel, "
                               "five fingers per hand")))
            if clip.get("interior_visible") \
                    and clip.get("seatbelt") is not True:
                defects.append(_defect(
                    "pilote_sans_ceinture", "logique_scene",
                    f"{cid} : intérieur visible sans ceinture "
                    "prouvée",
                    _regen_job(clip, "ceinture absente",
                               "seatbelt fastened across chest")))
        populated = clip.get("people_required")
        if populated is None:
            populated = bool(plan.get("people_required")) or bool(
                POPULATED_RE.search(text)
                and PEOPLE_RE.search(brief + " " + text))
        if populated and not empty_ok:
            count = clip.get("people_visible")
            if not isinstance(count, (int, float)) or count < 1:
                defects.append(_defect(
                    "lieu_peuple_vide", "logique_scene",
                    f"{cid} : lieu peuplé au brief (plage/nature/"
                    "mer…) mais gens visibles non prouvés",
                    _regen_job(clip, "lieu vide",
                               "people enjoying the place, "
                               "natural activity, visible faces")))
        if clip.get("logo_readable") or clip.get("plate_readable"):
            defects.append(_defect(
                "logo_ou_plaque_lisible", "logique_scene",
                f"{cid} : logo de marque ou plaque lisible",
                {"type": "recrop_or_regenerate", "clip": cid,
                 "paid": False}))
        if clip.get("hands_ok") is False \
                or clip.get("faces_ok") is False \
                or clip.get("anatomy_ok") is False:
            defects.append(_defect(
                "anatomie_deformee", "logique_scene",
                f"{cid} : mains/visage/anatomie déformés",
                _regen_job(clip, "anatomie",
                           "perfect anatomy, five fingers per "
                           "hand, stable face")))
        if final and clips and clip.get("qc_frames_checked") \
                is not True:
            defects.append(_defect(
                "frames_qc_non_relues", "logique_scene",
                f"{cid} : livraison finale sans frames QC relues "
                "pour ce clip (lot entier, pas un échantillon)",
                {"type": "extract_and_review_frames", "clip": cid,
                 "frames": "début/milieu/fin + chaque coupe"}))

    # --- Montage pro (assemblage déclaré) -------------------------
    assembly = plan.get("assembly") or plan.get("montage") or {}
    fmt = str(plan.get("format") or "").lower()
    if assembly or clips or fmt in ("short", "shorts", "long",
                                    "music", "reel"):
        shots = plan.get("shots") or clips
        durations = [float(s.get("dur") or s.get("duration_s") or 0)
                     for s in shots if isinstance(s, dict)]
        durations = [d for d in durations if d > 0]
        total = sum(durations)
        if durations and max(durations) > MAX_SEGMENT_S:
            defects.append(_defect(
                "segment_trop_long_sans_renouvellement",
                "montage_pro",
                f"segment de {max(durations):.0f} s > "
                f"{MAX_SEGMENT_S:.0f} s sans renouvellement "
                "(modèle : nouvel élément ~chaque minute)",
                {"type": "remount", "fix": "découper/renouveler "
                 "avant 65 s"}))
        distinct = {str(s.get("id") or s.get("scale") or i)
                    for i, s in enumerate(shots)
                    if isinstance(s, dict)}
        if len(shots) >= MIN_DISTINCT_SHOTS \
                and len(distinct) < MIN_DISTINCT_SHOTS:
            defects.append(_defect(
                "plans_non_varies", "montage_pro",
                f"{len(distinct)} plan(s) distinct(s) < "
                f"{MIN_DISTINCT_SHOTS} : boucle identique",
                {"type": "remount", "fix": "varier plans/cadrages"}))
        if total and durations \
                and max(durations) / total > MAX_DOMINANT_RATIO \
                and len(durations) >= MIN_DISTINCT_SHOTS:
            defects.append(_defect(
                "plan_dominant", "montage_pro",
                f"plan dominant {max(durations)/total:.0%} > "
                f"{MAX_DOMINANT_RATIO:.0%} de la durée",
                {"type": "remount", "fix": "rééquilibrer les plans"}))
        if "assembly" in plan or "montage" in plan:
            for key, code, msg in (
                    ("transitions_clean", "transitions_non_propres",
                     "transitions propres non prouvées"),
                    ("cuts_on_music", "coupes_hors_musique",
                     "coupes calées sur la musique non prouvées"),
                    ("titles_safe_area", "titres_hors_zone_sure",
                     "titres en zone sûre non prouvés")):
                if assembly.get(key) is not True:
                    defects.append(_defect(
                        code, "montage_pro", msg,
                        {"type": "remount", "fix": key}))
        if fmt in ("short", "shorts", "reel") or plan.get("short"):
            if plan.get("fade_in") or assembly.get("fade_in"):
                defects.append(_defect(
                    "fondu_ouverture_short", "montage_pro",
                    "fondu d'ouverture sur un Short : vignette "
                    "noire, interdit",
                    {"type": "remount", "fix": "1re frame pleine "
                     "et lumineuse, aucun fade-in"}))
            if final and plan.get("first_frame_bright") is not True \
                    and assembly.get("first_frame_bright") is not True:
                defects.append(_defect(
                    "premiere_frame_non_prouvee", "montage_pro",
                    "Short final sans 1re frame lumineuse prouvée",
                    {"type": "remeasure", "fix": "frame 0 relue"}))
        loud = plan.get("loudness_lufs", assembly.get("loudness_lufs"))
        if final and (assembly or fmt):
            if not isinstance(loud, (int, float)) or abs(
                    loud - LOUDNESS_TARGET) > LOUDNESS_TOL:
                defects.append(_defect(
                    "loudness_hors_cible", "montage_pro",
                    f"loudness {loud} hors -14 LUFS ±1 en "
                    "livraison finale",
                    {"type": "remount", "fix": "loudnorm -14 LUFS"}))
            peak = plan.get("true_peak_dbtp",
                            assembly.get("true_peak_dbtp"))
            if isinstance(peak, (int, float)) and peak > TRUE_PEAK_MAX:
                defects.append(_defect(
                    "true_peak_trop_haut", "montage_pro",
                    f"true peak {peak} dBTP > -1",
                    {"type": "remount", "fix": "limiteur TP -1,5"}))

    return {"verdict": "GO" if not defects else "NO-GO",
            "defects": defects,
            "actions": [d["action"] for d in defects],
            "checks_failed": sorted({d["check"] for d in defects})}


def auto_actions(plan):
    """File d'actions correctives automatiques (gratuites)."""
    return evaluate(plan)["actions"]


def _good_plan():
    return {"format": "short", "final_delivery": True,
            "first_frame_bright": True, "loudness_lufs": -14.0,
            "true_peak_dbtp": -1.5,
            "brief": "belles femmes et hommes au volant, gens sur "
                     "plages nature mer",
            "assembly": {"transitions_clean": True,
                         "cuts_on_music": True,
                         "titles_safe_area": True},
            "clips": [
                {"id": "01a", "scene": "woman driving convertible "
                 "along beach, people on beach", "dur": 8.0,
                 "driver_visible": True, "hands_on_controls": True,
                 "interior_visible": True, "seatbelt": True,
                 "people_visible": 3, "qc_frames_checked": True},
                {"id": "01b", "scene": "man driving coupe by the sea",
                 "dur": 8.0, "driver_visible": True,
                 "hands_on_controls": True, "people_visible": 2,
                 "qc_frames_checked": True},
                {"id": "02a", "scene": "couple driving coastal road, "
                 "nature", "dur": 8.0, "driver_visible": True,
                 "hands_on_controls": True, "people_visible": 2,
                 "qc_frames_checked": True}]}


def _bad_plan():
    """Défaut Vol.14 reproduit : voiture seule, plage vide, boucle."""
    return {"format": "short", "final_delivery": True,
            "fade_in": True, "loudness_lufs": -20.0,
            "brief": "voitures, gens sur plages et mer",
            "assembly": {},
            "clips": [
                {"id": "v1", "scene": "luxury car driving on beach "
                 "road", "dur": 90.0, "driver_visible": False,
                 "people_visible": 0, "logo_readable": True,
                 "qc_frames_checked": False},
                {"id": "v1", "scene": "luxury car driving",
                 "dur": 90.0, "driver_visible": False},
                {"id": "v1", "scene": "luxury car driving",
                 "dur": 90.0, "driver_visible": False}]}


def status():
    good, bad = evaluate(_good_plan()), evaluate(_bad_plan())
    return {"ok": good["verdict"] == "GO"
            and bad["verdict"] == "NO-GO"
            and {"logique_scene", "montage_pro"}
            <= set(bad["checks_failed"]),
            "good_verdict": good["verdict"],
            "bad_verdict": bad["verdict"],
            "bad_codes": sorted({d["code"] for d in bad["defects"]}),
            "bad_actions": len(bad["actions"])}


if __name__ == "__main__":
    if len(sys.argv) > 1:
        with open(sys.argv[1], encoding="utf-8") as fh:
            result = evaluate(json.load(fh))
        print(json.dumps(result, ensure_ascii=False, indent=1))
        raise SystemExit(0 if result["verdict"] == "GO" else 2)
    print(json.dumps(status(), ensure_ascii=False, indent=1))
