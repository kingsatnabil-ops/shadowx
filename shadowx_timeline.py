#!/usr/bin/env python3
"""ShadowX Timeline (2026-12-25) — 3 briques CLEAN-ROOM inspirées d'idées
d'éditeurs type CapCut (voir ANALYSE-CAPCUT-REA.md). AUCUN asset, template,
police, effet, code ni format de brouillon CapCut : idées seulement,
réimplémentation propre ffmpeg/numpy/PIL, assets propres/MIT/CC0 uniquement.

Briques :
1. Manifeste droits par asset : commercial oui/non/inconnu, source, licence,
   territoire, expiration, attribution. Règle du mix : un seul asset non
   commercial (ou inconnu) bloque tout rendu commercial.
2. Timeline JSON propre (schema sx-timeline-1) : clips, keyframes
   (position/échelle/opacité/rotation) + easing compilés en expressions
   ffmpeg, speed ramp par courbe de vitesse, marqueurs de beats détectés
   localement (onsets), coupes calables sur les beats.
3. Auto-reframe suivi sujet (salience mouvement+saturation, numpy/PIL,
   aucun modèle externe), ducking audio (sidechaincompress), transitions
   xfade originales, animations texte ASS originales (pop/typewriter/
   karaoke), templates à slots {hook, prix, logo, produit, CTA} + A/B.
"""
import copy, hashlib, json, math, re, subprocess
from datetime import date
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).parent
SCHEMA = "sx-timeline-1"

# ---------------------------------------------------------------- easing ---
EASINGS = {
    "linear": lambda u: u,
    "ease_in": lambda u: u * u,
    "ease_out": lambda u: 1 - (1 - u) ** 2,
    "ease_in_out": lambda u: u * u * (3 - 2 * u),
    "smoothstep": lambda u: u * u * u * (u * (u * 6 - 15) + 10),
    "step": lambda u: 0.0 if u < 1 else 1.0,
}
# Formules équivalentes en expression ffmpeg (variable u déjà normalisée).
_EASING_EXPR = {
    "linear": "({u})",
    "ease_in": "({u}*{u})",
    "ease_out": "(1-(1-{u})*(1-{u}))",
    "ease_in_out": "({u}*{u}*(3-2*{u}))",
    "smoothstep": "({u}*{u}*{u}*({u}*({u}*6-15)+10))",
    "step": "(if(lt({u},1),0,1))",
}

def _sorted_kfs(kfs):
    return sorted(kfs, key=lambda k: k["t"])

def sample_keyframes(kfs, t, default=0.0):
    """Valeur interpolée à t. L'easing d'un keyframe gouverne le segment
    qui PART de ce keyframe. Hors bornes : clamp sur première/dernière."""
    if not kfs:
        return default
    ks = _sorted_kfs(kfs)
    if t <= ks[0]["t"]:
        return ks[0]["value"]
    if t >= ks[-1]["t"]:
        return ks[-1]["value"]
    for a, b in zip(ks, ks[1:]):
        if a["t"] <= t <= b["t"]:
            span = b["t"] - a["t"]
            u = 0.0 if span <= 0 else (t - a["t"]) / span
            e = EASINGS[a.get("easing", "linear")](u)
            return a["value"] + (b["value"] - a["value"]) * e
    return ks[-1]["value"]

def ffmpeg_expr(kfs, var="t"):
    """Compile des keyframes en expression ffmpeg if(lt(t,...),...)."""
    ks = _sorted_kfs(kfs)
    if not ks:
        return "0"
    if len(ks) == 1:
        return f"{ks[0]['value']:.4f}"
    expr = f"{ks[-1]['value']:.4f}"
    for a, b in reversed(list(zip(ks, ks[1:]))):
        span = max(b["t"] - a["t"], 1e-6)
        u = f"(({var}-{a['t']:.4f})/{span:.4f})"
        e = _EASING_EXPR[a.get("easing", "linear")].format(u=u)
        seg = f"({a['value']:.4f}+({b['value']:.4f}-{a['value']:.4f})*{e})"
        expr = f"if(lt({var},{b['t']:.4f}),{seg},{expr})"
    return f"if(lt({var},{ks[0]['t']:.4f}),{ks[0]['value']:.4f},{expr})"

# ------------------------------------------------------------- speed ramp ---
class SpeedRamp:
    """Courbe de vitesse piecewise-linéaire : points (temps source, vitesse).
    out = ∫ dt / vitesse(t), intégrale analytique par segment linéaire."""
    def __init__(self, points):
        pts = sorted(points)
        assert len(pts) >= 2 and all(s > 0 for _, s in pts), points
        self.pts = [(float(t), float(s)) for t, s in pts]

    def speed_at(self, t):
        if t <= self.pts[0][0]:
            return self.pts[0][1]
        if t >= self.pts[-1][0]:
            return self.pts[-1][1]
        for (t0, s0), (t1, s1) in zip(self.pts, self.pts[1:]):
            if t0 <= t <= t1:
                return s0 + (s1 - s0) * (t - t0) / max(t1 - t0, 1e-9)
        return self.pts[-1][1]

    def _integral(self, a, b):
        """∫_a^b dt/vitesse(t) exacte (vitesse linéaire par morceaux)."""
        cuts = [a] + [t for t, _ in self.pts if a < t < b] + [b]
        total = 0.0
        for x, y in zip(cuts, cuts[1:]):
            sx, sy = self.speed_at(x), self.speed_at(y)
            if abs(sy - sx) < 1e-12:
                total += (y - x) / sx
            else:  # vitesse linéaire : ∫ = Δt/(sy-sx) * ln(sy/sx)
                total += (y - x) / (sy - sx) * math.log(sy / sx)
        return total

    def src_to_out(self, t, src_start=None):
        start = self.pts[0][0] if src_start is None else src_start
        return self._integral(start, t)

    def output_duration(self):
        return self._integral(self.pts[0][0], self.pts[-1][0])

    def out_to_src(self, out_t):
        lo, hi = self.pts[0][0], self.pts[-1][0]
        for _ in range(60):  # bisection, src_to_out monotone croissante
            mid = (lo + hi) / 2
            if self.src_to_out(mid) < out_t:
                lo = mid
            else:
                hi = mid
        return (lo + hi) / 2

    def segments(self, n=6):
        """Approximation en n segments à vitesse constante (rendu ffmpeg)."""
        t0, t1 = self.pts[0][0], self.pts[-1][0]
        out = []
        for i in range(n):
            a = t0 + (t1 - t0) * i / n
            b = t0 + (t1 - t0) * (i + 1) / n
            out.append({"src_start": round(a, 4), "src_end": round(b, 4),
                        "speed": round(self.speed_at((a + b) / 2), 4),
                        "out_dur": round(self._integral(a, b), 4)})
        return out

def atempo_chain(speed):
    """atempo ffmpeg borné [0.5, 100] par filtre : chaîner si besoin."""
    parts = []
    s = speed
    while s < 0.5:
        parts.append("atempo=0.5"); s /= 0.5
    while s > 100:
        parts.append("atempo=100"); s /= 100
    parts.append(f"atempo={s:.4f}")
    return ",".join(parts)

# ------------------------------------------------------------------ beats ---
def detect_beats(media, sr=22050, min_sep=0.25):
    """Onsets locaux : décode mono via ffmpeg, nouveauté = hausse d'énergie
    par fenêtre, pics au-dessus de moyenne+écart-type. Aucun modèle externe.
    Retourne {beats:[s], bpm:float|None, onsets:int}."""
    raw = subprocess.check_output(
        ["ffmpeg", "-v", "error", "-i", str(media), "-ac", "1", "-ar", str(sr),
         "-f", "s16le", "-"])
    x = np.frombuffer(raw, dtype=np.int16).astype(np.float64) / 32768.0
    win, hop = 1024, 512
    if len(x) < win * 4:
        return {"beats": [], "bpm": None, "onsets": 0}
    frames = np.lib.stride_tricks.sliding_window_view(x, win)[::hop]
    energy = np.sqrt((frames ** 2).mean(axis=1))
    novelty = np.maximum(np.diff(energy, prepend=energy[0]), 0)
    thresh = novelty.mean() + novelty.std()
    beats, last = [], -1e9
    for i in range(1, len(novelty) - 1):
        t = i * hop / sr
        if (novelty[i] > thresh and novelty[i] >= novelty[i - 1]
                and novelty[i] >= novelty[i + 1] and t - last >= min_sep):
            beats.append(round(t, 3)); last = t
    bpm = None
    if len(beats) >= 3:
        iv = np.median(np.diff(beats))
        if iv > 0:
            bpm = 60.0 / iv
            while bpm < 60: bpm *= 2
            while bpm > 180: bpm /= 2
            bpm = round(bpm, 1)
    return {"beats": beats, "bpm": bpm, "onsets": len(beats)}

def snap_to_beats(times, beats, tol=0.15):
    """Cale chaque temps sur le beat le plus proche si dans la tolérance."""
    out = []
    for t in times:
        near = min(beats, key=lambda b: abs(b - t), default=None)
        out.append(near if near is not None and abs(near - t) <= tol else t)
    return out

# ------------------------------------------------------ manifeste droits ---
# Licences/origines qui bloquent toujours un rendu commercial ShadowX.
_BLOCKED_LICENSE_HINTS = ("capcut", "platform-material", "non-commercial",
                          "noncommercial", "cc-by-nc", "cc-nc", "-nc", "nd-",
                          "no-derivatives", "inconnu", "unknown")

def sha256_file(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()

def manifest_entry(asset_id, kind, source, license_, commercial, path=None,
                   territory=("world",), expires=None, attribution=""):
    """commercial : True / False / None (inconnu = bloqué en commercial)."""
    e = {"id": asset_id, "kind": kind, "source": source, "license": license_,
         "commercial": commercial, "territory": list(territory),
         "expires": expires, "attribution": attribution}
    if path:
        e["path"] = str(path); e["sha256"] = sha256_file(path)
    return e

def check_manifest(manifest, usage="commercial", territory="world", on=None):
    """Règle du mix : usage commercial refusé si UN asset est non commercial,
    inconnu, expiré, hors territoire ou de licence bloquée. Le manifeste est
    une déclaration traçable, pas une vérification juridique des sources."""
    on = on or date.today().isoformat()
    assets = manifest.get("assets", []) if isinstance(manifest, dict) else manifest
    problems, credits = [], []
    if not assets:
        problems.append("manifeste vide : inconnu = bloqué")
    for a in assets:
        aid = a.get("id", "?")
        for field in ("id", "kind", "source", "license"):
            if not a.get(field):
                problems.append(f"{aid}: champ {field} manquant")
        lic = str(a.get("license", "")).lower()
        if any(h in lic for h in _BLOCKED_LICENSE_HINTS):
            problems.append(f"{aid}: licence bloquée pour ShadowX ({a.get('license')})")
        if usage == "commercial":
            if a.get("commercial") is False:
                problems.append(f"{aid}: NON COMMERCIAL -> tout le rendu "
                                f"devient non commercial (règle du mix)")
            elif a.get("commercial") is not True:
                problems.append(f"{aid}: commercial inconnu = bloqué")
        if a.get("expires") and a["expires"] < on:
            problems.append(f"{aid}: licence expirée le {a['expires']}")
        terr = a.get("territory") or []
        if territory != "world" and terr and "world" not in terr \
                and territory not in terr:
            problems.append(f"{aid}: territoire {terr} ne couvre pas {territory}")
        if a.get("attribution"):
            credits.append(f"{aid}: {a['attribution']}")
    return {"allowed": not problems, "problems": problems, "credits": credits,
            "usage": usage, "territory": territory, "checked_on": on,
            "assets": [a.get("id") for a in assets]}

# --------------------------------------------------------------- timeline ---
TRANSITIONS = {  # catalogue original : nom ShadowX -> (xfade, durée défaut)
    "fondu": ("fade", 0.5), "glisse-gauche": ("slideleft", 0.4),
    "glisse-droite": ("slideright", 0.4), "volet-gauche": ("wipeleft", 0.4),
    "doux-gauche": ("smoothleft", 0.5), "cercle": ("circleopen", 0.6),
    "zoom": ("zoomin", 0.4), "fondu-noir": ("fadeblack", 0.5),
}
KEYFRAME_PROPS = {"x", "y", "scale", "opacity", "rotation"}

def make_timeline(title, fps, width, height, clips, beats=None, slots=None):
    """clips: [{src, start, dur, src_start?, keyframes?: {prop: [kf]},
    speed_ramp?: [[t, vitesse]...], transition?: nom}]"""
    return {"schema": SCHEMA, "title": title, "fps": fps, "width": width,
            "height": height, "clips": clips, "beats": beats or [],
            "slots": slots or {}}

def validate_timeline(tl):
    errs = []
    if tl.get("schema") != SCHEMA:
        errs.append(f"schema != {SCHEMA}")
    if not tl.get("clips"):
        errs.append("aucun clip")
    expect = 0.0
    for i, c in enumerate(tl.get("clips", [])):
        if not c.get("src"):
            errs.append(f"clip {i}: src manquant")
        if c.get("dur", 0) <= 0:
            errs.append(f"clip {i}: dur <= 0")
        if abs(c.get("start", expect) - expect) > 0.51:  # xfade recouvre <=0,6 s
            errs.append(f"clip {i}: start {c.get('start')} != attendu ~{expect:.2f}")
        expect = c.get("start", expect) + c.get("dur", 0)
        for prop, kfs in (c.get("keyframes") or {}).items():
            if prop not in KEYFRAME_PROPS:
                errs.append(f"clip {i}: propriété keyframe inconnue {prop}")
            for kf in kfs:
                if kf.get("easing", "linear") not in EASINGS:
                    errs.append(f"clip {i}: easing inconnu {kf.get('easing')}")
                if not (0 <= kf["t"] <= c.get("dur", 0) + 0.01):
                    errs.append(f"clip {i}: keyframe t={kf['t']} hors clip")
        if c.get("speed_ramp"):
            try:
                SpeedRamp([tuple(p) for p in c["speed_ramp"]])
            except Exception as e:
                errs.append(f"clip {i}: speed_ramp invalide ({e})")
        if c.get("transition") and c["transition"] not in TRANSITIONS:
            errs.append(f"clip {i}: transition inconnue {c['transition']}")
    return errs

def xfade_chain(durations, transitions):
    """Filtres xfade enchaînant [v0][v1]... ; transitions[i] entre i et i+1.
    Retourne (filtres, label_final, durée_totale)."""
    filters, label, total = [], "v0", durations[0]
    for i, name in enumerate(transitions):
        xf, dur = TRANSITIONS[name]
        offset = total - dur
        out = f"vx{i}"
        filters.append(f"[{label}][v{i+1}]xfade=transition={xf}:"
                       f"duration={dur}:offset={offset:.3f}[{out}]")
        total = offset + durations[i + 1]
        label = out
    return filters, label, round(total, 3)

# ------------------------------------------------------------ auto-reframe ---
def track_subject(video, start=0.0, dur=None, sample_fps=2, width=320):
    """Suivi sujet sans modèle externe : salience = mouvement (différence
    d'images) + saturation, centroïde pondéré, lissage EMA + pas borné.
    Retourne [{t, cx, cy, score}] cx/cy normalisés [0,1]. Honnête limite :
    suit la zone la plus mobile/colorée, pas une identité de personne."""
    cmd = ["ffmpeg", "-v", "error", "-ss", str(start)]
    if dur:
        cmd += ["-t", str(dur)]
    cmd += ["-i", str(video), "-vf", f"fps={sample_fps},scale={width}:-2",
            "-f", "rawvideo", "-pix_fmt", "rgb24", "-"]
    raw = subprocess.check_output(cmd)
    # Hauteur déduite du premier frame via ffprobe (scale -2 = pair).
    probe = subprocess.check_output(
        ["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
         "stream=width,height", "-of", "csv=p=0", str(video)]).decode().strip()
    sw, sh = (int(v) for v in probe.split(","))
    h = max(2, round(width * sh / sw / 2) * 2)
    frame = width * h * 3
    n = len(raw) // frame
    track, prev, cx, cy, seen = [], None, 0.5, 0.5, False
    ys, xs = np.mgrid[0:h, 0:width]
    for i in range(n):
        img = np.frombuffer(raw[i*frame:(i+1)*frame], np.uint8) \
            .reshape(h, width, 3).astype(np.float64)
        sat = img.max(axis=2) - img.min(axis=2)
        gray = img.mean(axis=2)
        motion = np.abs(gray - prev) if prev is not None else np.zeros_like(gray)
        prev = gray
        w = (motion * 2.0 + sat * 0.5) ** 2
        score = float(w.sum())
        if score > 1e-6:
            tx = float((w * xs).sum() / score) / width
            ty = float((w * ys).sum() / score) / h
            if not seen:  # premier score : cadrage direct sur le sujet
                cx, cy, seen = tx, ty, True
            else:  # EMA + pas borné : caméra virtuelle stable, pas de sauts
                cx += max(-0.12, min(0.12, 0.5 * (tx - cx)))
                cy += max(-0.12, min(0.12, 0.5 * (ty - cy)))
        track.append({"t": round(i / sample_fps, 3), "cx": round(cx, 4),
                      "cy": round(cy, 4), "score": round(score, 1)})
    return track

def reframe_keyframes(track, src_w, src_h, target_aspect):
    """Crop maximal au format cible suivant cx ; keyframes x (pixels source)."""
    if src_w / src_h > target_aspect:  # source trop large : hauteur pleine
        crop_h, crop_w = src_h, int(src_h * target_aspect)
    else:                              # source trop haute : largeur pleine
        crop_w, crop_h = src_w, int(src_w / target_aspect)
    crop_w -= crop_w % 2; crop_h -= crop_h % 2
    kfs = []
    for p in track:
        x = min(max(p["cx"] * src_w - crop_w / 2, 0), src_w - crop_w)
        kfs.append({"t": p["t"], "value": round(x, 1), "easing": "smoothstep"})
    return {"crop_w": crop_w, "crop_h": crop_h, "x_keyframes": kfs}

def crop_filter(reframe, out_w, out_h):
    expr = ffmpeg_expr(reframe["x_keyframes"])
    return (f"crop=w={reframe['crop_w']}:h={reframe['crop_h']}:x='{expr}':y=0,"
            f"scale={out_w}:{out_h}:flags=lanczos,setsar=1,format=yuv420p")

# ----------------------------------------------------------------- audio ---
def ducking_filters(music_label="mus", voice_label="voix", out_label="aduck",
                    threshold=0.03, ratio=8, attack=20, release=300):
    """Musique baissée sous la voix (sidechaincompress, paramètres propres).
    La voix est splittée : une copie pilote le compresseur, l'autre est mixée
    par l'appelant."""
    return [f"[{voice_label}]asplit=2[voix_mix][voix_sc]",
            f"[{music_label}][voix_sc]sidechaincompress=threshold={threshold}:"
            f"ratio={ratio}:attack={attack}:release={release}:"
            f"makeup=1[{out_label}]"]

# ------------------------------------------------------- animations texte ---
def _ass_ts(t):
    h, rem = divmod(t, 3600); m, s = divmod(rem, 60)
    return f"{int(h)}:{int(m):02d}:{s:05.2f}"

def _ass_escape(text):
    return str(text).replace("\\", "").replace("{", "(").replace("}", ")") \
        .replace("\n", r"\N")

def ass_header(width=1080, height=1920, font="DejaVu Sans", size=64):
    return ("[Script Info]\nScriptType: v4.00+\n"
            f"PlayResX: {width}\nPlayResY: {height}\n\n[V4+ Styles]\n"
            "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, "
            "OutlineColour, BackColour, Bold, Alignment, MarginL, MarginR, "
            "MarginV, Outline, Shadow\n"
            f"Style: Hook,{font},{size},&H00FFFFFF,&H0000D7FF,&H00000000,"
            "&H80000000,-1,8,60,60,180,4,2\n"
            f"Style: Bas,{font},{int(size*0.8)},&H00FFFFFF,&H0000D7FF,"
            "&H00000000,&H80000000,-1,2,60,60,220,4,2\n\n[Events]\n"
            "Format: Layer, Start, End, Style, Text\n")

def anim_pop(text, start, end, style="Hook"):
    """Pop original : échelle 60% -> 110% -> 100% + fondu."""
    return (f"Dialogue: 0,{_ass_ts(start)},{_ass_ts(end)},{style},"
            r"{\fad(120,200)\fscx60\fscy60\t(0,220,\fscx110\fscy110)"
            r"\t(220,380,\fscx100\fscy100)}" + _ass_escape(text))

def anim_typewriter(text, start, end, style="Bas", cps=18):
    """Machine à écrire : un événement par préfixe croissant."""
    lines, n = [], len(text)
    step = 1.0 / cps
    for i in range(1, n + 1):
        t0 = start + (i - 1) * step
        t1 = end if i == n else start + i * step
        if t0 >= end:
            break
        lines.append(f"Dialogue: 0,{_ass_ts(t0)},{_ass_ts(min(t1, end))},"
                     f"{style}," + _ass_escape(text[:i]))
    return lines

def anim_karaoke(words, start, end, style="Bas"):
    """Karaoke ASS \\k : surbrillance mot à mot, durées égales ou fournies
    en [(mot, durée_s), ...]."""
    if words and isinstance(words[0], str):
        each = (end - start) / len(words)
        words = [(w, each) for w in words]
    body = "".join(rf"{{\k{max(1, round(d*100))}}}{_ass_escape(w)} "
                   for w, d in words).strip()
    return f"Dialogue: 0,{_ass_ts(start)},{_ass_ts(end)},{style},{body}"

# --------------------------------------------------------- templates slots ---
_SLOT_RE = re.compile(r"\{([a-zA-Z_][a-zA-Z0-9_]*)\}")

def template_slots(template):
    return sorted(set(_SLOT_RE.findall(json.dumps(template, ensure_ascii=False))))

def render_template(template, values):
    """Substitue {hook}/{prix}/{logo}/{produit}/{CTA}... partout (chaînes
    imbriquées). Slot manquant = erreur explicite, jamais de trou silencieux."""
    missing = [s for s in template_slots(template) if s not in values]
    if missing:
        raise ValueError(f"slots manquants: {missing}")
    def sub(obj):
        if isinstance(obj, str):
            return _SLOT_RE.sub(lambda m: str(values[m.group(1)]), obj)
        if isinstance(obj, list):
            return [sub(v) for v in obj]
        if isinstance(obj, dict):
            return {k: sub(v) for k, v in obj.items()}
        return obj
    return sub(copy.deepcopy(template))

def ab_variants(template, variants):
    """Variantes A/B : chaque variante = dict de valeurs de slots."""
    return [render_template(template, v) for v in variants]
