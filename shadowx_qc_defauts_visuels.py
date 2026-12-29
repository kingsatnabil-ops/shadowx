#!/usr/bin/env python3
"""ShadowX — QC défauts visuels visibles/logiques (29 déc. 2026).

Né du défaut Bedroom humain 33 s : le QC précédent déclarait
« mains au volant, aucun défaut » alors que la vidéo montrait yeux
fermés, regard caméra, une main, pas de ceinture, téléphone en
main, voiture sur piste cyclable/plage/foule, lunettes de soleil
la nuit, rétroviseurs/pare-brise déformés, chronologie
nuit→jour→nuit. Cause racine : `qc_frames_checked=True`, un simple
booléen, suffisait. Le système ne voyait rien et croyait la case.

Correctif, en deux couches honnêtes :

1. MESURES PIXELS (automatiques, numpy/PIL/ffmpeg) : première et
   dernière frame noires, fondu au noir de fin, plan quasi noir,
   flou (variance laplacienne), plans quasi identiques (dHash).
   Ce qui est mesurable est mesuré, jamais déclaré.

2. REVUE SÉMANTIQUE STRUCTURÉE (bloquante) : yeux/mains/ceinture/
   téléphone/lunettes/route/géométrie ne sont pas détectables de
   façon fiable en CPU sans modèle de vision — ce module ne
   prétend donc PAS les voir. Il rend impossible le GO sans une
   revue frame par frame structurée, plan par plan, liée à la
   planche contact (SHA-256) et à des timestamps couvrant chaque
   plan. Champ absent = NO-GO. Valeur mauvaise = NO-GO avec code
   précis. Un booléen seul ne vaut plus rien.

Verdict GO seulement si : mesures pixels propres + revue complète
et propre. « Pro » reste le verdict de Nabil.
Ne génère rien, ne publie rien, 0 €.
"""
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

ROOT = Path(__file__).parent

TIME_ORDER = {"jour": 2, "crepuscule": 1, "crépuscule": 1,
              "nuit": 0, "day": 2, "dusk": 1, "night": 0}
BAD_ROADS = {"piste_cyclable", "piste_velo", "plage", "foule",
             "promenade", "aucune", "sable", "bike_path", "beach",
             "crowd", "none"}
# Champs obligatoires par plan dès qu'un humain/véhicule est à
# l'écran en livraison finale. Absent = revue incomplète = NO-GO.
REQUIRED_ALWAYS = ("time_of_day", "fingers_ok", "face_ok",
                   "geometry_defects", "people_context_ok")
REQUIRED_DRIVING = ("driver_identifiable", "eyes_open",
                    "gaze_on_road", "hands_both_on_wheel",
                    "phone_or_object_in_hand", "sunglasses",
                    "road_surface")
SHA_RE = re.compile(r"^[0-9a-f]{64}$")


def _defect(code, message, shot=None):
    return {"code": code, "check": "qc_visuel_defauts",
            "severity": "critical", "shot": shot,
            "message": message,
            "solution": "régénérer le plan (prompt correctif, "
                        "gratuit L3) ou le retirer ; jamais "
                        "publier, jamais défendre le défaut"}


# ---------------------------------------------------------- revue --
def _shots_of(plan):
    raw = plan.get("clips") or plan.get("segments") \
        or plan.get("shots") or []
    return [c if isinstance(c, dict) else {"id": str(c)}
            for c in raw]


def _is_driving(shot, review_shot):
    if review_shot.get("driving") is not None:
        return bool(review_shot["driving"])
    if shot.get("vehicle_moving") is not None:
        return bool(shot["vehicle_moving"])
    text = " ".join(str(shot.get(k) or "") for k in
                    ("scene", "description", "prompt"))
    return bool(re.search(r"voiture|car\b|condui|driv|cabriolet|"
                          r"convertible|lowrider", text, re.I))


def evaluate_review(plan, review):
    """Revue structurée plan par plan -> défauts bloquants."""
    defects = []
    clips = _shots_of(plan)
    if not isinstance(review, dict):
        return [_defect(
            "revue_visuelle_absente",
            "livraison finale humain/véhicule sans revue visuelle "
            "structurée : qc_frames_checked (booléen) ne prouve "
            "rien, refusé")]
    if not SHA_RE.match(str(review.get("contact_sheet_sha256")
                             or "")):
        defects.append(_defect(
            "revue_sans_planche",
            "revue non liée à une planche contact (SHA-256 "
            "absent/invalide) : preuve non rattachée aux frames"))
    if not review.get("reviewer"):
        defects.append(_defect(
            "revue_sans_relecteur",
            "revue sans relecteur identifié"))
    rshots = review.get("shots")
    if not isinstance(rshots, list) or not rshots:
        return defects + [_defect(
            "revue_sans_plans",
            "revue sans détail plan par plan")]
    if clips and len(rshots) != len(clips):
        defects.append(_defect(
            "revue_plans_incomplets",
            f"revue {len(rshots)} plan(s) pour {len(clips)} "
            "clip(s) : lot entier exigé, pas un échantillon"))
    frame_times = review.get("frame_times") or []

    times_seq = []
    angles = []
    subjects = set()
    title_flags = []
    for i, rs in enumerate(rshots):
        if not isinstance(rs, dict):
            defects.append(_defect("revue_plan_invalide",
                                   f"plan {i+1} illisible", i + 1))
            continue
        clip = clips[i] if i < len(clips) else {}
        sid = rs.get("id") or clip.get("id") or f"plan-{i+1}"
        driving = _is_driving(clip, rs)
        required = list(REQUIRED_ALWAYS) + \
            (list(REQUIRED_DRIVING) if driving else [])
        if driving and (rs.get("interior_visible")
                        or clip.get("interior_visible")):
            required.append("seatbelt_visible")
        missing = [f for f in required if rs.get(f) is None]
        if missing:
            defects.append(_defect(
                "revue_visuelle_incomplete",
                f"{sid} : champs de revue absents {missing} — "
                "non vérifié = refusé, jamais supposé bon", sid))
        # couverture timestamps : >=1 frame relue dans le plan
        start = rs.get("start", clip.get("start"))
        dur = rs.get("dur", clip.get("dur")
                     or clip.get("duration_s"))
        if isinstance(start, (int, float)) \
                and isinstance(dur, (int, float)) and frame_times:
            if not any(start <= float(t) < start + dur
                       for t in frame_times):
                defects.append(_defect(
                    "plan_sans_frame_relue",
                    f"{sid} : aucune frame relue entre {start}s "
                    f"et {start + dur}s", sid))
        if driving:
            checks = [
                ("driver_identifiable", False,
                 "conducteur_non_identifiable",
                 "on ne sait pas qui conduit"),
                ("eyes_open", False, "yeux_fermes_conduite",
                 "yeux fermés en conduisant"),
                ("gaze_on_road", False, "regard_hors_route",
                 "regard caméra/côté, pas la route"),
                ("hands_both_on_wheel", False, "mains_hors_volant",
                 "deux mains sur le volant non prouvées "
                 "(une main / main sur portière)"),
                ("phone_or_object_in_hand", True,
                 "telephone_en_main",
                 "téléphone/objet tenu en conduisant"),
                ("seatbelt_visible", False, "sans_ceinture",
                 "intérieur visible sans ceinture"),
            ]
            for field, bad, code, msg in checks:
                if rs.get(field) is bad:
                    defects.append(_defect(code, f"{sid} : {msg}",
                                           sid))
            road = str(rs.get("road_surface") or "").lower()
            if road in BAD_ROADS:
                defects.append(_defect(
                    "route_illogique",
                    f"{sid} : véhicule sur « {road} » (piste "
                    "cyclable/plage/foule/sans route) : illogique "
                    "et dangereux", sid))
        tod = str(rs.get("time_of_day") or "").lower()
        if rs.get("sunglasses") is True \
                and TIME_ORDER.get(tod, 2) <= 1:
            defects.append(_defect(
                "lunettes_soleil_nuit",
                f"{sid} : lunettes de soleil au crépuscule/la "
                "nuit", sid))
        if tod in TIME_ORDER:
            times_seq.append((sid, TIME_ORDER[tod],
                              bool(rs.get("time_transition"))))
        geo = rs.get("geometry_defects")
        if isinstance(geo, list) and geo:
            defects.append(_defect(
                "geometrie_vehicule_deformee",
                f"{sid} : géométrie déformée {geo} "
                "(rétroviseur/pare-brise/tableau de bord)", sid))
        if rs.get("fingers_ok") is False:
            defects.append(_defect(
                "doigts_fusionnes",
                f"{sid} : doigts fusionnés/déformés", sid))
        if rs.get("face_ok") is False:
            defects.append(_defect(
                "visage_deforme", f"{sid} : visage déformé", sid))
        if rs.get("people_context_ok") is False:
            defects.append(_defect(
                "contexte_gens_illogique",
                f"{sid} : contexte des gens illogique (ex. "
                "maillot de bain la nuit, foule collée à la "
                "voiture)", sid))
        if rs.get("angle") or rs.get("shot_type"):
            angles.append((str(rs.get("shot_type") or ""),
                           str(rs.get("angle") or "")))
        if rs.get("subject"):
            subjects.add(str(rs["subject"]))
        if rs.get("title_present") is not None:
            title_flags.append(bool(rs["title_present"]))

    # Chronologie : le temps avance (jour->crépuscule->nuit) sauf
    # transition déclarée (lendemain/aube). nuit->jour sans
    # transition = incohérent.
    for (sid_a, a, _), (sid_b, b, transition) in zip(
            times_seq, times_seq[1:]):
        if b > a and not transition:
            defects.append(_defect(
                "chronologie_incoherente",
                f"{sid_a} -> {sid_b} : le temps recule "
                "(nuit vers jour) sans transition déclarée"))
    if len(angles) >= 4 and len(set(angles)) == 1 \
            and not plan.get("story_thread"):
        defects.append(_defect(
            "angle_repete_sans_histoire",
            f"{len(angles)} plans même type/même angle, aucun "
            "fil conducteur déclaré : concept répété, pas une "
            "histoire"))
    if len(subjects) >= 4 and not plan.get("story_thread"):
        defects.append(_defect(
            "pas_de_fil_conducteur",
            f"{len(subjects)} sujets différents sans fil "
            "conducteur déclaré"))
    if title_flags and any(title_flags) \
            and not all(title_flags) \
            and not plan.get("title_first_shot_only"):
        defects.append(_defect(
            "titre_incoherent",
            "titre présent sur certains plans seulement, sans "
            "intention déclarée"))
    return defects


def evaluate_plan(plan):
    """Porte plan : finale humain/véhicule/musique => revue exigée."""
    if not isinstance(plan, dict):
        return {"verdict": "NO-GO", "defects": [_defect(
            "plan_invalide", "plan absent/invalide")]}
    final = bool(plan.get("final_delivery") or plan.get("livraison"))
    review = plan.get("visual_review") or plan.get("revue_visuelle")
    clips = _shots_of(plan)
    fmt = str(plan.get("format") or "").lower()
    brief = " ".join(str(plan.get(k) or "") for k in
                     ("brief", "prompt", "theme", "title"))
    human_vehicle = bool(re.search(
        r"femme|homme|woman|man\b|people|gens|voiture|car\b|"
        r"condui|driv|pilote|bedroom|humain", brief, re.I)) \
        or any(_is_driving(c, {}) for c in clips)
    triggered = review is not None or (
        final and clips and (human_vehicle or fmt in
                             ("music", "long", "short", "reel")))
    if not triggered:
        return {"verdict": "GO", "defects": [],
                "triggered": False}
    defects = evaluate_review(plan, review)
    return {"verdict": "GO" if not defects else "NO-GO",
            "defects": defects, "triggered": True}


# ---------------------------------------------------------- pixels --
def _probe(path):
    out = subprocess.check_output(
        ["ffprobe", "-v", "error", "-show_entries",
         "stream=codec_type,width,height", "-show_entries",
         "format=duration", "-of", "json", str(path)], text=True)
    data = json.loads(out)
    vid = next(s for s in data["streams"]
               if s["codec_type"] == "video")
    return vid["width"], vid["height"], \
        float(data["format"]["duration"])


def _frames(path, fps=2):
    w, h, dur = _probe(path)
    aw, ah = (640, 360) if w >= h else (360, 640)
    raw = subprocess.check_output(
        ["ffmpeg", "-v", "error", "-i", str(path), "-vf",
         f"fps={fps},scale={aw}:{ah}", "-f", "rawvideo",
         "-pix_fmt", "rgb24", "-"])
    n = len(raw) // (aw * ah * 3)
    frames = np.frombuffer(raw[:n * aw * ah * 3],
                           dtype=np.uint8).reshape(n, ah, aw, 3)
    return [round(i / fps, 3) for i in range(n)], frames, dur


def _luma(frame):
    return frame.astype(np.float32) @ np.array(
        [0.299, 0.587, 0.114], dtype=np.float32)


def _dhash(gray):
    small = np.asarray(Image.fromarray(
        gray.astype(np.uint8)).resize((9, 8)), dtype=np.int16)
    return (small[:, 1:] > small[:, :-1]).flatten()


def _lapvar(gray):
    g = gray.astype(np.float32)
    lap = -4 * g[1:-1, 1:-1] + g[:-2, 1:-1] + g[2:, 1:-1] \
        + g[1:-1, :-2] + g[1:-1, 2:]
    return float(lap.var())


def contact_sheet(path, out, times):
    """Planche contact horodatée ; retourne son SHA-256."""
    w, h, _ = _probe(path)
    tw, th = (426, 240) if w >= h else (240, 426)
    cols = 4
    rows = (len(times) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * tw, rows * (th + 22)),
                      (16, 16, 16))
    draw = ImageDraw.Draw(sheet)
    for i, t in enumerate(times):
        raw = subprocess.check_output(
            ["ffmpeg", "-v", "error", "-ss", str(t), "-i",
             str(path), "-frames:v", "1", "-vf",
             f"scale={tw}:{th}", "-f", "rawvideo",
             "-pix_fmt", "rgb24", "-"])
        if len(raw) < tw * th * 3:
            continue
        img = Image.frombytes("RGB", (tw, th),
                              raw[:tw * th * 3])
        x, y = (i % cols) * tw, (i // cols) * (th + 22)
        sheet.paste(img, (x, y))
        draw.text((x + 6, y + th + 4), f"t={t:.1f}s",
                  fill=(255, 255, 0))
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out, quality=88)
    return hashlib.sha256(Path(out).read_bytes()).hexdigest()


def evaluate_video(path, review=None, plan=None, final=True):
    """Mesures pixels + revue structurée. GO seulement si les
    deux couches sont propres. Sans revue en finale : NO-GO."""
    times, frames, dur = _frames(path)
    defects = []
    lumas = [float(_luma(f).mean()) for f in frames]
    dark = [float((_luma(f) < 16).mean()) for f in frames]
    if lumas[0] < 25 or dark[0] > 0.85:
        defects.append(_defect(
            "premiere_frame_noire",
            f"1re frame quasi noire (luminance {lumas[0]:.0f})"))
    if lumas[-1] < 20 or dark[-1] > 0.90:
        defects.append(_defect(
            "fin_quasi_noire",
            f"dernière frame quasi noire (luminance "
            f"{lumas[-1]:.0f}, {dark[-1]:.0%} de pixels noirs)"))
    # fondu au noir de fin : dernière seconde vs milieu du
    # dernier tiers
    tail = lumas[-2:] if len(lumas) >= 2 else lumas
    ref = lumas[max(0, len(lumas) * 2 // 3)] or 1.0
    if ref > 0 and min(tail) / ref < 0.45 and lumas[-1] >= 20:
        defects.append(_defect(
            "fondu_noir_fin",
            f"fin assombrie (luminance {min(tail):.0f} vs "
            f"{ref:.0f} avant, ratio {min(tail)/ref:.2f})"))
    # plans : revue si fournie, sinon coupes MAD
    shots = []
    if review and isinstance(review.get("shots"), list):
        for rs in review["shots"]:
            if isinstance(rs, dict) \
                    and isinstance(rs.get("start"), (int, float)):
                shots.append((float(rs["start"]),
                              float(rs.get("dur") or 0)))
    if not shots:
        cuts = [0.0]
        for i in range(1, len(frames)):
            mad = float(np.abs(frames[i].astype(np.int16)
                               - frames[i - 1].astype(np.int16)
                               ).mean())
            if mad > 18:
                cuts.append(times[i])
        shots = [(cuts[i], (cuts[i + 1] if i + 1 < len(cuts)
                            else dur) - cuts[i])
                 for i in range(len(cuts))]
    hashes = []
    shot_reports = []
    for i, (start, sdur) in enumerate(shots):
        idx = [j for j, t in enumerate(times)
               if start + 0.15 <= t < start + max(sdur, 0.6) - 0.05]
        if not idx:
            idx = [min(len(times) - 1,
                       max(0, int((start + sdur / 2) * 2)))]
        mid = idx[len(idx) // 2]
        gray = _luma(frames[mid])
        hashes.append(_dhash(gray))
        lap = _lapvar(gray)
        shot_reports.append({
            "shot": i + 1, "start": start, "dur": round(sdur, 2),
            "luma_mean": round(lumas[mid], 1),
            "dark_frac": round(dark[mid], 3),
            "lapvar": round(lap, 1)})
        if lumas[mid] < 16:
            defects.append(_defect(
                "plan_quasi_noir",
                f"plan {i+1} quasi noir (luminance "
                f"{lumas[mid]:.0f})", i + 1))
        if lap < 50:
            defects.append(_defect(
                "plan_flou",
                f"plan {i+1} flou (variance laplacienne "
                f"{lap:.0f} < 50)", i + 1))
    for i in range(len(hashes)):
        for j in range(i + 1, len(hashes)):
            dist = int((hashes[i] != hashes[j]).sum())
            if dist <= 6:
                defects.append(_defect(
                    "plans_quasi_identiques",
                    f"plans {i+1}/{j+1} quasi identiques "
                    f"(dHash {dist}/64)"))
    plan = plan or {"final_delivery": final,
                    "clips": [{"id": f"plan-{i+1}",
                               "start": s, "dur": d}
                              for i, (s, d) in enumerate(shots)]}
    if final:
        defects += evaluate_review(plan, review)
    return {"verdict": "GO" if not defects else "NO-GO",
            "duration_s": round(dur, 2),
            "semantic_vision": False,
            "note": "pixels mesurés + revue structurée exigée ; "
                    "le système ne prétend pas voir yeux/mains",
            "shots": shot_reports, "defects": defects,
            "codes": sorted({d["code"] for d in defects})}


# ------------------------------------------------- fixtures/statut --
def _bedroom_review():
    """Revue réelle du 29 déc. : défauts vus frame par frame."""
    base = {"fingers_ok": True, "face_ok": True,
            "geometry_defects": [], "people_context_ok": True,
            "driving": True, "interior_visible": True,
            "driver_identifiable": True, "eyes_open": True,
            "gaze_on_road": True, "hands_both_on_wheel": True,
            "phone_or_object_in_hand": False, "sunglasses": False,
            "seatbelt_visible": True, "road_surface": "route",
            "shot_type": "cabriolet_profil", "angle": "profil",
            "title_present": False, "dur": 5.5}
    shots = []
    patches = [
        {"id": "rouge-nuit", "time_of_day": "nuit",
         "eyes_open": False, "gaze_on_road": False,
         "hands_both_on_wheel": False, "seatbelt_visible": False,
         "road_surface": "foule", "people_context_ok": False,
         "geometry_defects": ["retroviseur", "pare_brise"],
         "title_present": True, "subject": "femme-rouge"},
        {"id": "orange", "time_of_day": "crepuscule",
         "gaze_on_road": False, "phone_or_object_in_hand": True,
         "seatbelt_visible": False,
         "road_surface": "piste_cyclable",
         "geometry_defects": ["pare_brise"],
         "subject": "homme-orange"},
        {"id": "turquoise", "time_of_day": "jour",
         "driver_identifiable": False, "seatbelt_visible": False,
         "road_surface": "promenade",
         "geometry_defects": ["pare_brise", "retroviseur"],
         "subject": "femmes-turquoise"},
        {"id": "argent", "time_of_day": "jour",
         "hands_both_on_wheel": False, "gaze_on_road": False,
         "seatbelt_visible": False,
         "geometry_defects": ["retroviseur", "carrosserie"],
         "subject": "homme-argent"},
        {"id": "creme", "time_of_day": "crepuscule",
         "sunglasses": True, "fingers_ok": False,
         "seatbelt_visible": False, "road_surface": "plage",
         "people_context_ok": False,
         "geometry_defects": ["pare_brise", "retroviseur"],
         "subject": "blonde-creme"},
        {"id": "nuit", "time_of_day": "nuit", "sunglasses": True,
         "seatbelt_visible": False,
         "geometry_defects": ["retroviseur", "tableau_de_bord"],
         "subject": "femme-nuit"},
    ]
    for i, patch in enumerate(patches):
        shots.append({**base, **patch, "start": i * 5.5})
    return {"reviewer": "qc-frame-par-frame-2026-12-29",
            "contact_sheet_sha256": "a" * 64,
            "frame_times": [1, 5, 7, 13, 18, 23, 28, 32],
            "shots": shots}


def _good_review():
    base = {"fingers_ok": True, "face_ok": True,
            "geometry_defects": [], "people_context_ok": True,
            "driving": True, "interior_visible": True,
            "driver_identifiable": True, "eyes_open": True,
            "gaze_on_road": True, "hands_both_on_wheel": True,
            "phone_or_object_in_hand": False, "sunglasses": False,
            "seatbelt_visible": True, "road_surface": "route",
            "title_present": True, "dur": 6.0}
    tods = ["jour", "jour", "crepuscule", "nuit"]
    return {"reviewer": "test",
            "contact_sheet_sha256": "b" * 64,
            "frame_times": [3, 9, 15, 21],
            "shots": [{**base, "id": f"s{i+1}", "start": i * 6.0,
                       "time_of_day": tods[i],
                       "shot_type": ["large", "punch", "profil",
                                     "interieur"][i],
                       "angle": ["face", "3/4", "profil",
                                 "dessus"][i],
                       "subject": "meme-femme"}
                      for i in range(4)]}


def status():
    plan = {"final_delivery": True, "format": "music",
            "brief": "belles femmes au volant",
            "clips": [{"id": s["id"], "start": s["start"],
                       "dur": 5.5}
                      for s in _bedroom_review()["shots"]]}
    bad = evaluate_plan({**plan,
                         "visual_review": _bedroom_review()})
    boolean_only = evaluate_plan(
        {**plan, "clips": [{**c, "qc_frames_checked": True}
                           for c in plan["clips"]]})
    good_plan = {"final_delivery": True, "format": "music",
                 "brief": "femme au volant, progression jour nuit",
                 "story_thread": "meme femme, jour vers nuit",
                 "clips": [{"id": f"s{i+1}", "start": i * 6.0,
                            "dur": 6.0} for i in range(4)],
                 "visual_review": _good_review()}
    good = evaluate_plan(good_plan)
    expected = {"yeux_fermes_conduite", "regard_hors_route",
                "mains_hors_volant", "sans_ceinture",
                "telephone_en_main", "route_illogique",
                "lunettes_soleil_nuit",
                "conducteur_non_identifiable",
                "geometrie_vehicule_deformee", "doigts_fusionnes",
                "chronologie_incoherente",
                "angle_repete_sans_histoire", "titre_incoherent"}
    bad_codes = {d["code"] for d in bad["defects"]}
    return {"ok": bad["verdict"] == "NO-GO"
            and expected <= bad_codes
            and boolean_only["verdict"] == "NO-GO"
            and good["verdict"] == "GO",
            "bad_verdict": bad["verdict"],
            "bad_codes": sorted(bad_codes),
            "boolean_only_verdict": boolean_only["verdict"],
            "good_verdict": good["verdict"]}


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "video":
        review = None
        if len(sys.argv) > 3:
            review = json.loads(Path(sys.argv[3]).read_text(
                encoding="utf-8"))
        result = evaluate_video(sys.argv[2], review=review)
        print(json.dumps(result, ensure_ascii=False, indent=1))
        raise SystemExit(0 if result["verdict"] == "GO" else 2)
    if len(sys.argv) > 1:
        result = evaluate_plan(json.loads(Path(
            sys.argv[1]).read_text(encoding="utf-8")))
        print(json.dumps(result, ensure_ascii=False, indent=1))
        raise SystemExit(0 if result["verdict"] == "GO" else 2)
    print(json.dumps(status(), ensure_ascii=False, indent=1))
