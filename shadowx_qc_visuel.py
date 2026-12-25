#!/usr/bin/env python3
"""ShadowX QC VISUEL sur frames réelles (2026-12-25).

Pourquoi : la vidéo boutique v2 passait le QC plan (shadowx_qc) mais a
été jugée « très basique » par l'utilisateur : cartes statiques sur fond
crème uni, aucun mouvement, même gabarit répété, hook sans prix. Le QC
plan ne mesure que des déclarations ; ce module mesure les PIXELS.

Il extrait les frames (ffmpeg, 2 ips, 360x640), calcule par scène :
netteté (variance laplacienne), luminance/contraste, saturation et
cohérence de grade, colorfulness, entropie, part du fond uni dominant,
hash perceptuel (dHash) et diversité inter-scènes, mouvement intra-scène
(diff inter-frames : ni figé « basique », ni chaotique), zones sûres
texte (métadonnées storyboard bloquantes + heuristique de bords en
avertissement), une seule couche texte, lisibilité (contraste texte/fond
estimé), durées 2-6 s, première frame pleine (pas de fondu noir),
dernière frame complète, hook commerce produit+prix dans les 3 s.

Verdict : score 0-100 + bloqueurs lisibles en français.
  score >= 70 et aucun bloqueur  -> "pro" (livrable)
  55 <= score < 70 ou bloqueur   -> "a_corriger" (non livrable)
  score < 55                     -> "basique_bloque" (non livrable)
`assert_qc_visuel` lève si non livrable : c'est la porte de livraison v3,
à appeler APRÈS rendu, en plus de `shadowx_qc.qc_plan` avant rendu.

Seuils calibrés le 25 déc. 2026 sur exports/metier-boutique-v2 (jugée
« très basique » : mouvement 0, fond uni 67-94 %, entropie 0,9-2,5,
saturation ~0,09) vs exports/cafe-lumiere-v2 et exports/all-skills
(mouvement MAD 10-26, entropie 2,7-4,6, fond uni 18-44 %). Voir
QC-VISUEL.md pour les chiffres et les limites honnêtes.
"""
import json, re, subprocess, sys
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).parent
sys.path.insert(0, str(ROOT))
from shadowx_qc import PRICE_RE, SAFE, qc_text_layers  # noqa: E402

ANALYSIS_W, ANALYSIS_H, ANALYSIS_FPS = 360, 640, 2

SEUILS = {
    # score
    "score_pro": 70, "score_basique": 55,
    # mouvement intra-scène (diff à 0,5 s, échelle 0-255)
    "motion_mad_min": 0.35,        # en dessous : scène figée
    "motion_changed_min": 0.008,   # ou >= 0,8 % de pixels changés
    "motion_ratio_min": 0.50,      # part de scènes (hors fin) en mouvement
    "motion_mad_chaos": 38.0,      # médiane au-delà : chaotique/strobe
    # richesse / platitude
    "dominant_share_flat": 0.65,   # fond uni dominant (médiane scènes)
    "entropy_flat": 2.2,           # entropie luminance basse (médiane)
    "saturation_pale": 0.12, "colorfulness_pale": 22.0,
    # netteté / contraste / luminance
    "lapvar_scene_min": 50.0, "lapvar_median_min": 100.0,
    "luma_min": 16.0, "luma_max": 248.0, "contrast_std_min": 14.0,
    # cohérence saturation entre scènes (grade unique mesuré)
    "saturation_range_max": 0.50, "saturation_std_max": 0.20,
    # diversité (dHash 64 bits)
    "hash_dist_identical": 6, "hash_dist_similar": 10,
    # durées de scène
    "scene_dur_min": 1.8, "scene_dur_max": 6.0, "scene_dur_warn_min": 2.0,
    # première / dernière frame
    "first_luma_min": 25.0, "first_dark_max": 0.85,
    "last_luma_min": 20.0, "last_dark_max": 0.90, "last_lapvar_min": 40.0,
    "last_fade_ratio_min": 0.45,   # luma dernière frame / milieu dernière scène
    # texte
    "safe_edge_density_warn": 0.035,   # heuristique bords zone interdite
    "readability_ratio_block": 2.2, "readability_ratio_warn": 4.5,
    "typo_ratio_warn": 1.25,
}


# ------------------------------------------------------------- extraction --
def probe_video(path):
    out = subprocess.check_output(
        ["ffprobe", "-v", "error", "-show_entries",
         "stream=codec_type,width,height,duration", "-show_entries",
         "format=duration", "-of", "json", str(path)], text=True)
    data = json.loads(out)
    vid = next(s for s in data["streams"] if s["codec_type"] == "video")
    return {"width": vid["width"], "height": vid["height"],
            "duration_s": float(data["format"]["duration"])}


def extract_frames(path, fps=ANALYSIS_FPS, w=ANALYSIS_W, h=ANALYSIS_H):
    """Un seul passage ffmpeg -> tableau (n, h, w, 3) uint8 + temps.
    fps=2 : assez pour mouvement/diversité, rapide même sur 30 s."""
    raw = subprocess.check_output(
        ["ffmpeg", "-v", "error", "-i", str(path), "-vf",
         f"fps={fps},scale={w}:{h}", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"])
    frame_bytes = w * h * 3
    n = len(raw) // frame_bytes
    if n == 0:
        raise ValueError(f"aucune frame extraite de {path}")
    frames = np.frombuffer(raw[:n * frame_bytes], dtype=np.uint8)
    frames = frames.reshape(n, h, w, 3)
    times = [round(i / fps, 3) for i in range(n)]
    return times, frames


def extract_one_frame(path, t, w=ANALYSIS_W, h=ANALYSIS_H):
    raw = b""
    for tt in (t, t - 0.15, t - 0.3):   # fps bas : dernière frame avant t
        raw = subprocess.check_output(
            ["ffmpeg", "-v", "error", "-ss", str(max(tt, 0.0)), "-i",
             str(path), "-frames:v", "1", "-vf", f"scale={w}:{h}",
             "-f", "rawvideo", "-pix_fmt", "rgb24", "-"])
        if len(raw) >= w * h * 3:
            break
    if len(raw) < w * h * 3:
        raise ValueError(f"frame introuvable à {t}s dans {path}")
    return np.frombuffer(raw[:w * h * 3], dtype=np.uint8).reshape(h, w, 3)


# --------------------------------------------------------------- métriques --
def _dhash(gray):
    small = np.asarray(Image.fromarray(gray.astype(np.uint8)).resize((9, 8)))
    return (small[:, :-1] > small[:, 1:]).flatten()


def _edge_density(gray):
    gx = np.abs(np.diff(gray, axis=1))
    gy = np.abs(np.diff(gray, axis=0))
    e = np.zeros_like(gray)
    e[:, :-1] += gx
    e[:-1, :] += gy
    return float((e > 40).mean())


def frame_metrics(rgb):
    """Métriques d'une frame RGB (h, w, 3). Toutes mesurées, rien déclaré."""
    a = rgb.astype(float)
    g = a.mean(axis=2)
    lap = (-4 * g[1:-1, 1:-1] + g[:-2, 1:-1] + g[2:, 1:-1]
           + g[1:-1, :-2] + g[1:-1, 2:])
    mx, mn = a.max(axis=2), a.min(axis=2)
    sat = np.where(mx > 0, (mx - mn) / np.maximum(mx, 1.0), 0.0)
    rg = a[:, :, 0] - a[:, :, 1]
    yb = 0.5 * (a[:, :, 0] + a[:, :, 1]) - a[:, :, 2]
    colorfulness = float(np.sqrt(rg.std() ** 2 + yb.std() ** 2)
                         + 0.3 * np.sqrt(rg.mean() ** 2 + yb.mean() ** 2))
    hist = np.histogram(g, bins=32, range=(0, 256))[0] / g.size
    entropy = float(-(hist[hist > 0] * np.log2(hist[hist > 0])).sum())
    q = (rgb // 32).astype(int)
    codes = q[:, :, 0] * 64 + q[:, :, 1] * 8 + q[:, :, 2]
    _, counts = np.unique(codes, return_counts=True)
    h, w = g.shape
    bottom = g[int(h * (1 - SAFE["bottom_frac"])):, :]
    right = g[:, int(w * (1 - SAFE["margin_r"] / SAFE["w"])):]
    caption_band = g[int(h * 0.62):int(h * (1 - SAFE["bottom_frac"])), :]
    return {
        "luma_mean": round(float(g.mean()), 1),
        "luma_std": round(float(g.std()), 1),
        "luma_p5": round(float(np.percentile(g, 5)), 1),
        "luma_p95": round(float(np.percentile(g, 95)), 1),
        "dark_frac": round(float((g < 16).mean()), 3),
        "lapvar": round(float(lap.var()), 1),
        "saturation": round(float(sat.mean()), 3),
        "colorfulness": round(colorfulness, 1),
        "entropy": round(entropy, 2),
        "dominant_share": round(float(counts.max() / codes.size), 3),
        "edge_bottom": round(_edge_density(bottom), 4),
        "edge_right": round(_edge_density(right), 4),
        "caption_band_luma_median": round(float(np.median(caption_band)), 1),
        "_hash": _dhash(g),
    }


def _motion_pair(a, b):
    diff = np.abs(a.astype(float) - b.astype(float))
    return float(diff.mean()), float((diff.mean(axis=2) > 12).mean())


def _ass_color_luma(color):
    """Couleur ASS &HAABBGGRR -> luminance relative 0-255 (approx)."""
    m = re.match(r"&H[0-9A-Fa-f]{2}([0-9A-Fa-f]{2})([0-9A-Fa-f]{2})"
                 r"([0-9A-Fa-f]{2})", str(color or ""))
    if not m:
        return None
    b, g, r = (int(x, 16) for x in m.groups())
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def _contrast_ratio(l1, l2):
    hi, lo = max(l1, l2), min(l1, l2)
    return (hi + 12.75) / (lo + 12.75)   # ratio type WCAG, échelle 0-255


# -------------------------------------------------------------- storyboard --
def _normalize_scenes(storyboard, duration_s, times, frames):
    """Scènes depuis storyboard/plan si fourni, sinon détection de coupes
    sur les frames échantillonnées (MAD inter-frames), sinon fenêtres 3 s."""
    raw = []
    plan = {}
    if storyboard:
        plan = storyboard.get("plan") or storyboard
        raw = storyboard.get("scenes") or plan.get("scenes") or []
    scenes = []
    for s in raw:
        if s.get("dur") is None:
            continue
        scenes.append({
            "start": float(s.get("start", 0.0)), "dur": float(s["dur"]),
            "role": s.get("role") or s.get("visual") or "",
            "text": s.get("text") or s.get("caption_fr") or "",
            "voice": s.get("voice") or "", "layer": s.get("layer", "caption"),
            "visual_tags": s.get("visual_tags") or [],
            "text_bbox": s.get("text_bbox"), "layout": s.get("layout"),
            "motion": s.get("motion")})
    if scenes:
        return scenes, plan, "storyboard"
    cuts = [0.0]
    for i in range(1, len(frames)):
        mad, _ = _motion_pair(frames[i - 1], frames[i])
        if mad > 18 and times[i] - cuts[-1] >= 1.5:
            cuts.append(times[i])
    bounds = cuts + [duration_s]
    if len(bounds) > 2:
        scenes = [{"start": bounds[i], "dur": round(bounds[i + 1] - bounds[i], 2),
                   "role": "", "text": "", "voice": "", "layer": "caption",
                   "visual_tags": [], "text_bbox": None, "layout": None,
                   "motion": None} for i in range(len(bounds) - 1)]
        return scenes, plan, "coupes-detectees"
    scenes = [{"start": t, "dur": min(3.0, duration_s - t), "role": "",
               "text": "", "voice": "", "layer": "caption", "visual_tags": [],
               "text_bbox": None, "layout": None, "motion": None}
              for t in np.arange(0, duration_s, 3.0)]
    return scenes, plan, "fenetres-3s"


# ------------------------------------------------------------------ analyse --
def analyze(video_path, storyboard=None, seuils=None):
    """Analyse complète -> rapport dict (score, bloqueurs, avertissements,
    métriques par scène). `storyboard` : dict chargé ou chemin JSON."""
    S = {**SEUILS, **(seuils or {})}
    if isinstance(storyboard, (str, Path)):
        storyboard = json.loads(Path(storyboard).read_text(encoding="utf-8"))
    info = probe_video(video_path)
    times, frames = extract_frames(video_path)
    scenes, plan, scenes_source = _normalize_scenes(
        storyboard, info["duration_s"], times, frames)
    commerce = bool(plan.get("commerce")) or \
        plan.get("vertical") == "boutique_ecommerce" or \
        (storyboard or {}).get("vertical") == "boutique_ecommerce"

    blocking, warnings = [], []
    scene_reports, hashes = [], []
    for i, s in enumerate(scenes):
        idx = [j for j, t in enumerate(times)
               if s["start"] + 0.15 <= t < s["start"] + s["dur"] - 0.05]
        if not idx:   # scène très courte : frame la plus proche du milieu
            mid = s["start"] + s["dur"] / 2
            idx = [int(np.argmin([abs(t - mid) for t in times]))]
        mid_idx = idx[len(idx) // 2]
        m = frame_metrics(frames[mid_idx])
        hashes.append(m.pop("_hash"))
        pairs = [_motion_pair(frames[a], frames[b])
                 for a, b in zip(idx, idx[1:])]
        if pairs:
            mad_med = float(np.median([p[0] for p in pairs]))
            changed_med = float(np.median([p[1] for p in pairs]))
        else:
            mad_med = changed_med = 0.0
        moving = mad_med >= S["motion_mad_min"] or \
            changed_med >= S["motion_changed_min"]
        scene_reports.append({
            "scene": i + 1, "role": s["role"], "start": s["start"],
            "dur": s["dur"], **m,
            "motion_mad": round(mad_med, 2),
            "motion_changed_frac": round(changed_med, 4),
            "moving": bool(moving)})
        # durées 2-6 s
        if s["dur"] < S["scene_dur_min"] or s["dur"] > S["scene_dur_max"]:
            blocking.append(
                f"scène {i+1} ({s['role'] or 'sans rôle'}) : durée "
                f"{s['dur']}s hors fourchette 2-6 s")
        elif s["dur"] < S["scene_dur_warn_min"]:
            warnings.append(f"scène {i+1} : durée {s['dur']}s < 2 s (rapide)")
        # netteté / luminance / contraste par scène
        if m["lapvar"] < S["lapvar_scene_min"]:
            blocking.append(
                f"scène {i+1} : image floue (variance laplacienne "
                f"{m['lapvar']} < {S['lapvar_scene_min']})")
        if m["luma_mean"] < S["luma_min"] or m["luma_mean"] > S["luma_max"]:
            blocking.append(
                f"scène {i+1} : luminance moyenne {m['luma_mean']} "
                f"(quasi noir ou cramé)")
        elif m["luma_mean"] < 32 or m["luma_mean"] > 238:
            warnings.append(
                f"scène {i+1} : luminance {m['luma_mean']} "
                f"(très sombre ou très pâle)")
        if m["luma_std"] < S["contrast_std_min"]:
            blocking.append(
                f"scène {i+1} : contraste quasi nul "
                f"(écart-type luminance {m['luma_std']})")
        # zones sûres : heuristique bords (avertissement seulement, le
        # visuel lui-même peut occuper la zone ; le texte est jugé sur
        # les métadonnées ci-dessous)
        if m["edge_bottom"] > S["safe_edge_density_warn"]:
            warnings.append(
                f"scène {i+1} : détails denses dans les derniers 15 % "
                f"(densité de bords {m['edge_bottom']}) — vérifier "
                f"qu'aucun texte n'y est")
        if m["edge_right"] > S["safe_edge_density_warn"]:
            warnings.append(
                f"scène {i+1} : détails denses dans la marge droite "
                f"120 px (densité {m['edge_right']}) — vérifier le texte")
        # bbox texte déclarée : bloquant si hors zone sûre
        bbox = s.get("text_bbox")
        if bbox:
            x, y, w, h = (bbox.get(k, 0) for k in ("x", "y", "w", "h"))
            if y + h > SAFE["h"] * (1 - SAFE["bottom_frac"]):
                blocking.append(
                    f"scène {i+1} : texte déclaré dans les derniers 15 % "
                    f"(bas à {y + h}px > {int(SAFE['h'] * 0.85)}px)")
            if x + w > SAFE["w"] - SAFE["margin_r"]:
                blocking.append(
                    f"scène {i+1} : texte déclaré dans la marge droite "
                    f"(bord à {x + w}px > {SAFE['w'] - SAFE['margin_r']}px)")
            if x < SAFE["margin_l"] or y < SAFE["margin_top"]:
                blocking.append(
                    f"scène {i+1} : texte déclaré trop près du bord "
                    f"gauche/haut (x={x}, y={y})")

    n = len(scene_reports)
    eligible = [r for r in scene_reports[:-1]] or scene_reports
    moving_ratio = (sum(r["moving"] for r in eligible) / len(eligible)
                    if eligible else 0.0)
    med = lambda key: float(np.median([r[key] for r in scene_reports]))
    lap_med, dom_med, ent_med = med("lapvar"), med("dominant_share"), med("entropy")
    sat_vals = [r["saturation"] for r in scene_reports]
    sat_med = float(np.median(sat_vals))
    sat_range = max(sat_vals) - min(sat_vals)
    sat_std = float(np.std(sat_vals))
    color_med = med("colorfulness")
    hash_dists = [int((hashes[i] != hashes[j]).sum())
                  for i in range(n) for j in range(i + 1, n)]
    hash_min = min(hash_dists) if hash_dists else 64
    hash_mean = float(np.mean(hash_dists)) if hash_dists else 64.0

    # mouvement : présent mais contrôlé
    if moving_ratio < S["motion_ratio_min"]:
        blocking.append(
            f"mouvement absent : {sum(r['moving'] for r in eligible)}/"
            f"{len(eligible)} scènes en mouvement (min "
            f"{int(S['motion_ratio_min'] * 100)} % hors fin) — diaporama "
            f"statique, niveau « basique »")
    for r in scene_reports:
        if r["motion_mad"] > S["motion_mad_chaos"]:
            blocking.append(
                f"scène {r['scene']} : mouvement chaotique "
                f"(diff médiane {r['motion_mad']} > {S['motion_mad_chaos']})")
    # platitude/répétition : fond uni + faible entropie, surtout si statique
    flat = dom_med > S["dominant_share_flat"] and ent_med < S["entropy_flat"]
    if flat and moving_ratio < S["motion_ratio_min"]:
        blocking.append(
            f"cartes plates répétitives : fond uni dominant "
            f"{int(dom_med * 100)} % de l'image et entropie {ent_med:.1f} "
            f"(médianes) sans mouvement — gabarit « basique »")
    elif flat:
        warnings.append(
            f"fond uni dominant {int(dom_med * 100)} % et entropie "
            f"{ent_med:.1f} : risque d'aspect plat malgré le mouvement")
    if sat_med < S["saturation_pale"] and color_med < S["colorfulness_pale"]:
        warnings.append(
            f"image pâle/délavée : saturation médiane {sat_med:.2f}, "
            f"colorfulness {color_med:.0f} — grade plus riche attendu")
    # netteté globale + cohérence grade mesurée
    if lap_med < S["lapvar_median_min"]:
        blocking.append(
            f"netteté insuffisante : variance laplacienne médiane "
            f"{lap_med:.0f} < {S['lapvar_median_min']:.0f}")
    if sat_range > S["saturation_range_max"] or sat_std > S["saturation_std_max"]:
        blocking.append(
            f"saturation incohérente entre scènes (min {min(sat_vals):.2f}, "
            f"max {max(sat_vals):.2f}) — grade unique non tenu")
    # diversité visuelle
    if hash_min <= S["hash_dist_identical"]:
        blocking.append(
            f"deux scènes quasi identiques (distance hash perceptuel "
            f"{hash_min}/64 <= {S['hash_dist_identical']})")
    elif hash_min <= S["hash_dist_similar"]:
        warnings.append(
            f"deux scènes très semblables (distance hash {hash_min}/64) — "
            f"varier cadrage/gabarit")

    # première frame pleine et lumineuse (couverture Shorts/Reels)
    first = frame_metrics(frames[0]); first.pop("_hash")
    if first["luma_mean"] < S["first_luma_min"] or \
            first["dark_frac"] > S["first_dark_max"]:
        blocking.append(
            f"première frame quasi noire (luminance {first['luma_mean']}, "
            f"{int(first['dark_frac'] * 100)} % de pixels noirs) — fondu "
            f"noir interdit, couverture illisible")
    elif first["luma_mean"] < 40:
        warnings.append(
            f"première frame sombre (luminance {first['luma_mean']})")
    # dernière frame complète : la carte de fin doit être tenue lisible
    # jusqu'à ~0,35 s de la fin (un micro-fondu de sortie < 0,35 s est
    # normal et accepté, calibré sur café-lumière-v2) ; la toute
    # dernière frame ne doit pas être noire.
    last_frame = extract_one_frame(
        video_path, max(info["duration_s"] - 0.35, 0.0))
    last = frame_metrics(last_frame); last.pop("_hash")
    final = frame_metrics(extract_one_frame(
        video_path, max(info["duration_s"] - 0.05, 0.0)))
    final.pop("_hash")
    last["final_frame_luma"] = final["luma_mean"]
    last_mid_luma = scene_reports[-1]["luma_mean"] if scene_reports else 0
    fade_ratio = last["luma_mean"] / last_mid_luma if last_mid_luma else 1.0
    if last["luma_mean"] < S["last_luma_min"] or \
            last["dark_frac"] > S["last_dark_max"] or \
            last["lapvar"] < S["last_lapvar_min"] or \
            fade_ratio < S["last_fade_ratio_min"] or \
            final["luma_mean"] < 12 or final["dark_frac"] > 0.95:
        blocking.append(
            f"dernière frame incomplète (luminance {last['luma_mean']} à "
            f"-0,35 s, netteté {last['lapvar']}, ratio vs milieu de fin "
            f"{fade_ratio:.2f}, luminance finale {final['luma_mean']}) "
            f"— fin tronquée ou fondue au noir")

    # texte : une seule couche + zones sûres + hiérarchie (métadonnées)
    text_score_penalty = 0.0
    if scenes_source == "storyboard":
        events = [{"start": s["start"], "dur": s["dur"], "layer": s["layer"],
                   "text": s["text"]} for s in scenes]
        events += plan.get("extra_text_events", [])
        layer_errs = qc_text_layers(events)
        blocking += [f"texte : {e}" for e in layer_errs]
        text_score_penalty += 6 * bool(layer_errs)
        styles = plan.get("styles") or []
        for st in styles:
            if st.get("alignment", 2) in (1, 2, 3) and \
                    st.get("margin_v", 0) < SAFE["h"] * SAFE["bottom_frac"]:
                blocking.append(
                    f"zone sûre : texte bas margin_v {st.get('margin_v')} "
                    f"< {int(SAFE['h'] * SAFE['bottom_frac'])} (derniers 15 %)")
                text_score_penalty += 3
            if st.get("margin_r", 0) < SAFE["margin_r"]:
                blocking.append(
                    f"zone sûre : marge droite {st.get('margin_r')} < 120")
                text_score_penalty += 2
        sizes = [st["size"] for st in styles if st.get("size")]
        typo_ratio = max(sizes) / min(sizes) if len(sizes) >= 2 else 1.0
        if sizes and typo_ratio < S["typo_ratio_warn"]:
            warnings.append(
                f"hiérarchie typographique plate (tailles {sorted(set(sizes))}, "
                f"ratio {typo_ratio:.2f} < {S['typo_ratio_warn']}) — hook/prix "
                f"doivent dominer")
            text_score_penalty += 2
        # lisibilité : couleur texte déclarée vs fond mesuré de la bande texte
        text_lumas = [x for x in (_ass_color_luma(st.get("color"))
                                  for st in styles) if x is not None]
        if text_lumas and scene_reports:
            ratios = [_contrast_ratio(tl, r["caption_band_luma_median"])
                      for tl in text_lumas for r in scene_reports]
            ratio_med = float(np.median(ratios))
            if ratio_med < S["readability_ratio_block"]:
                blocking.append(
                    f"texte illisible : contraste texte/fond estimé "
                    f"{ratio_med:.1f}:1 < {S['readability_ratio_block']}:1")
                text_score_penalty += 4
            elif ratio_med < S["readability_ratio_warn"]:
                warnings.append(
                    f"contraste texte/fond faible ({ratio_med:.1f}:1, "
                    f"cible >= {S['readability_ratio_warn']}:1)")
                text_score_penalty += 1.5
        else:
            ratio_med = None
            warnings.append(
                "lisibilité non mesurable : styles texte non déclarés "
                "dans le storyboard")
            text_score_penalty += 1.5
    else:
        typo_ratio, ratio_med = None, None
        warnings.append(
            "storyboard absent : couches de texte, zones sûres déclarées "
            "et lisibilité non vérifiables (fournir le storyboard)")
        text_score_penalty += 3

    # hook commerce : produit + prix dans les 3 premières secondes
    hook_ok = None
    if commerce and scenes:
        early = [s for s in scenes if s["start"] < 3.0]
        hook_ok = any(PRICE_RE.search(s["text"] + " " + s["voice"])
                      for s in early)
        if not hook_ok:
            blocking.append(
                "hook faible : aucun prix produit dans les 3 premières "
                "secondes (commerce : produit + prix dès le hook)")

    # ---------------------------------------------------------------- score --
    def clamp(x, lo, hi):
        return max(lo, min(hi, x))
    motion_pts = 22 * clamp(moving_ratio / 0.85, 0, 1)
    if any(r["motion_mad"] > S["motion_mad_chaos"] for r in scene_reports):
        motion_pts *= 0.6
    richness_pts = (20 * (0.45 * clamp((ent_med - 1.2) / 2.6, 0, 1)
                          + 0.30 * clamp(color_med / 55.0, 0, 1)
                          + 0.25 * clamp((0.75 - dom_med) / 0.55, 0, 1)))
    diversity_pts = 12 * (0.6 * clamp(hash_min / 16.0, 0, 1)
                          + 0.4 * clamp(hash_mean / 26.0, 0, 1))
    sharp_pts = 14 * (0.65 * clamp(lap_med / 600.0, 0, 1)
                      + 0.35 * clamp(med("luma_std") / 55.0, 0, 1))
    grade_pts = 10 * (0.55 * clamp(1 - sat_range / 0.55, 0, 1)
                      + 0.45 * clamp(sat_med / 0.35, 0, 1))
    text_pts = clamp(12 - text_score_penalty, 0, 12)
    structure_pts = 10.0
    structure_pts -= 2.5 * sum(
        1 for r in scene_reports
        if r["dur"] < S["scene_dur_min"] or r["dur"] > S["scene_dur_max"])
    if first["luma_mean"] < S["first_luma_min"]:
        structure_pts -= 3
    if fade_ratio < S["last_fade_ratio_min"]:
        structure_pts -= 2
    if hook_ok is False:
        structure_pts -= 3
    structure_pts = clamp(structure_pts, 0, 10)
    subscores = {"mouvement": round(motion_pts, 1),
                 "richesse_visuelle": round(richness_pts, 1),
                 "diversite": round(diversity_pts, 1),
                 "nettete_contraste": round(sharp_pts, 1),
                 "couleur_grade": round(grade_pts, 1),
                 "texte": round(text_pts, 1),
                 "structure": round(structure_pts, 1)}
    score = round(sum(subscores.values()), 1)
    if score < S["score_pro"]:
        blocking.append(
            f"score qualité visuelle {score}/100 < {S['score_pro']} "
            f"(niveau pro non atteint)")
    verdict = ("pro" if score >= S["score_pro"] and not blocking
               else "basique_bloque" if score < S["score_basique"]
               else "a_corriger")
    return {
        "video": str(video_path), "width": info["width"],
        "height": info["height"], "duration_s": round(info["duration_s"], 2),
        "scenes_source": scenes_source, "commerce": commerce,
        "score": score, "verdict": verdict, "livrable": verdict == "pro",
        "subscores": subscores,
        "blocking": blocking, "warnings": warnings,
        "global": {
            "moving_ratio_hors_fin": round(moving_ratio, 2),
            "lapvar_median": lap_med, "dominant_share_median": dom_med,
            "entropy_median": ent_med, "saturation_median": round(sat_med, 3),
            "saturation_range": round(sat_range, 3),
            "colorfulness_median": color_med,
            "hash_dist_min": hash_min, "hash_dist_mean": round(hash_mean, 1),
            "typo_ratio": round(typo_ratio, 2) if typo_ratio else None,
            "readability_ratio_median": round(ratio_med, 2) if ratio_med else None,
            "hook_prix_3s": hook_ok,
            "first_frame": first, "last_frame": last,
            "last_fade_ratio": round(fade_ratio, 2)},
        "scenes": scene_reports,
    }


def assert_qc_visuel(video_path, storyboard=None, seuils=None):
    """Porte de livraison : lève AssertionError si la vidéo n'est pas
    au niveau pro (score + bloqueurs), sinon retourne le rapport."""
    report = analyze(video_path, storyboard, seuils)
    assert report["livrable"], (
        f"QC visuel ShadowX bloquant (score {report['score']}/100, "
        f"verdict {report['verdict']}):\n- " + "\n- ".join(report["blocking"]))
    return report


def rapport_markdown(report):
    lines = [f"# QC visuel — {Path(report['video']).name}",
             f"Score **{report['score']}/100** · verdict **{report['verdict']}**"
             f" · {report['width']}x{report['height']} · "
             f"{report['duration_s']}s · scènes: {report['scenes_source']}",
             "", "Sous-scores : " + ", ".join(
                 f"{k} {v}" for k, v in report["subscores"].items()), ""]
    if report["blocking"]:
        lines += ["## Bloqueurs"] + [f"- {b}" for b in report["blocking"]] + [""]
    if report["warnings"]:
        lines += ["## Avertissements"] + [f"- {w}" for w in report["warnings"]]
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if not args:
        print("usage: shadowx_qc_visuel.py VIDEO [STORYBOARD.json] [--md]",
              file=sys.stderr)
        raise SystemExit(2)
    rep = analyze(args[0], args[1] if len(args) > 1 else None)
    print(rapport_markdown(rep) if "--md" in sys.argv
          else json.dumps(rep, ensure_ascii=False, indent=1))
    raise SystemExit(0 if rep["livrable"] else 1)
