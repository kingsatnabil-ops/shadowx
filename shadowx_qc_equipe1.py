#!/usr/bin/env python3
"""ShadowX QC équipe 1 — garde bloquante voix = sous-titre (26 déc. 2026).

Local, 0 €, aucun réseau, rien publié. Module autonome : il ne modifie
ni shadowx_qc.py, ni shadowx_learn.py, ni shadowx_doctor.py (intégration
à brancher par le parent, voir QC-EQUIPE1.md).

Pourquoi ce module, alors que subtitle_arabic_terms existe déjà ?
Mesure du code au 25 déc. 2026 : la garde existante ne bloque que
4 formes exactes (tkchab, t9chab, lmdamma, mdamma), uniquement dans le
sous-titre, et ne vérifie AUCUN timing par segment. Elle laisse donc
passer, entre autres :
  - les variantes takchita / tekchitta / tkchabek / lmdama / madamma ;
  - les fautes arabes التكشاب / المدامة / المدمه (ه pour ة) ;
  - le texte arabe déjà « reshaped » (formes de présentation
    U+FB50–U+FEFF) = double traitement bidi, illisible à l'écran ;
  - un sous-titre qui dit التكشيطة alors que la voix ne le dit pas
    (caption mensongère, sens inverse non couvert) ;
  - une voix sans sous-titre, un sous-titre en retard/avance sur la
    voix, une couverture partielle, une lecture impossible (CPS),
    une queue statique après la fin de la voix.

Règle Nabil (25 déc. 2026) : on dit et on écrit « تكشيطة » et
« المدمة » en arabe exact, jamais tkchab/lmdamma ; voix = sous-titre,
synchronisés, sans faute. Verdict GO seulement si 0 critique ET
0 majeur. Mesure absente (timings voix non déclarés sur un dialogue)
= majeur : la synchro n'est pas prouvée, on ne dit pas « ça marche ».

Entrée : un plan dict compatible qc_plan, enrichi par segment :
  scenes[]: {start, dur, text|caption, voice,
             voice_start, voice_end,          # timings voix mesurés
             caption_start, caption_end,      # défaut: start/start+dur
             caption_segments: [{text, voice, start, end,
                                 voice_start, voice_end}],
             caption_summary: bool,           # résumé assumé: pas
                                              # d'égalité mot à mot
             motion_ratio: float}             # optionnel, mesuré
  plan: {video_dur, voice_end, last_visual_change_at,
         beats|beat_grid_s, beat_sync, extra_text_events, captions}

Usage CLI : python3 shadowx_qc_equipe1.py plan.json   (exit 1 si NO-GO)
"""
import json
import re
import sys
from collections import Counter

# --- Seuils (mesurés, bloquants) -------------------------------------------
MAX_ONSET_OFFSET_S = 0.15     # |début sous-titre − début voix|
MAX_EARLY_END_S = 0.12        # sous-titre fini avant la voix
MAX_LINGER_S = 0.80           # sous-titre encore là après la voix
MIN_COVERAGE = 0.90           # part de la durée voix couverte
MAX_CPS = 20.0                # caractères/seconde lisibles
MIN_CAPTION_DUR_S = 0.70      # en dessous: illisible si texte long
MIN_TOKEN_RECALL = 0.85       # mots de la voix présents au sous-titre
MIN_TOKEN_PRECISION = 0.85    # mots du sous-titre réellement dits
MAX_BEAT_OFFSET_S = 0.04      # grille beat (aligné sur qc_style)
MAX_CAPTION_OVERLAP_S = 0.04  # deux sous-titres en même temps
MAX_STATIC_TAIL_S = 1.00      # après voix + dernier changement visuel
MAX_STATIC_HEAD_S = 1.50      # avant la première voix

# --- Termes arabes exacts et fautes interdites ------------------------------
# Forme canonique exigée dans le sous-titre (ال accepté des deux côtés).
CANONICAL_TERMS = ("تكشيطة", "المدمة")
# Translittérations fausses, variantes réelles incluses. Le suffixe libre
# (\w*) attrape tkchabek, lmdammat… ; l'ancre \b évite les faux positifs
# au milieu d'un autre mot. « damma » seul n'est PAS bloqué (mot français
# légitime : le signe diacritique) ; seules les formes mdamma/lmdama le sont.
BANNED_TRANSLIT = (
    (re.compile(r"\b(?:t[ae]?[kq]ch(?:ab|ita|itta)|t9ch(?:ab|ita))\w*",
                re.I), "التكشيطة"),
    (re.compile(r"\b(?:l|al|el)?m[ae]?damma\w*", re.I), "المدمة"),
    (re.compile(r"\b(?:l|al|el)?mdama\w*", re.I), "المدمة"),
)
# Fautes en écriture arabe (mot entier, après retrait des diacritiques).
BANNED_ARABIC = {
    "تكشاب": "التكشيطة", "التكشاب": "التكشيطة",
    "تكشيته": "التكشيطة", "التكشيته": "التكشيطة",
    "تكشيطه": "التكشيطة", "التكشيطه": "التكشيطة",
    "المدامه": "المدمة", "المدامة": "المدمة", "مدامة": "المدمة",
    "المدمه": "المدمة", "مدمه": "المدمة",
    "لمدامة": "المدمة", "لمدامه": "المدمة",
}
_URL_RE = re.compile(
    r"https?://\S+|www\.\S+|\S+\.(?:com|fr|ma|net)(?:/\S*)?", re.I)
_STAGE_RE = re.compile(r"\[[^\]]*\]|\([^)]*\)")  # [rire], (pause)…
_DIACRITICS = dict.fromkeys(
    [0x064B, 0x064C, 0x064D, 0x064E, 0x064F, 0x0650, 0x0651, 0x0652,
     0x0670, 0x0640], None)  # tanwin/harakat/shadda/sukun + tatweel


def _strip_diacritics(text):
    return str(text or "").translate(_DIACRITICS)


def _norm_token(tok):
    """Normalisation de COMPARAISON voix/sous-titre uniquement.

    Ne sert jamais à valider l'orthographe exacte (المدمه reste une
    faute bloquée par BANNED_ARABIC avant cette étape)."""
    tok = _strip_diacritics(tok).lower()
    tok = tok.translate({0x0625: "ا", 0x0623: "ا", 0x0622: "ا",
                         0x0649: "ي", 0x0624: "و", 0x0626: "ي",
                         0x0629: "ه"})
    if len(tok) > 4 and tok.startswith("ال"):
        tok = tok[2:]  # التكشيطة == تكشيطة pour la présence du terme
    return tok


def _tokens(text):
    text = _STAGE_RE.sub(" ", _URL_RE.sub(" ", str(text or "")))
    raw = re.findall(r"[^\W_]+", text, flags=re.UNICODE)
    return [t for t in (_norm_token(r) for r in raw) if t]


def _num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def _defect(code, severity, scene, message, measured=None, threshold=None):
    return {"code": code, "severity": severity, "scene": scene,
            "message": message, "measured": measured,
            "threshold": threshold}


def check_terms(text, scene, field):
    """Termes interdits + formes de présentation dans un champ texte."""
    defects = []
    raw = str(text or "")
    if not raw.strip():
        return defects
    pres = [c for c in raw if "\ufb50" <= c <= "\ufefe"]
    if pres:
        defects.append(_defect(
            "arabic_presentation_forms", "critical", scene,
            f"scène {scene} {field}: {len(pres)} caractère(s) arabe en "
            "forme de présentation (texte reshaped/bidi, illisible) — "
            "passer l'arabe logique brut au rendu RAQM",
            measured=len(pres), threshold=0))
    scanned = _URL_RE.sub(" ", raw)
    for pattern, correct in BANNED_TRANSLIT:
        for m in pattern.finditer(scanned):
            defects.append(_defect(
                "banned_transliteration", "critical", scene,
                f"scène {scene} {field}: {m.group(0)!r} interdit, "
                f"écrire {correct!r} en arabe exact",
                measured=m.group(0), threshold=correct))
    for tok in re.findall(r"[^\W_]+", _strip_diacritics(scanned),
                          flags=re.UNICODE):
        if tok in BANNED_ARABIC:
            defects.append(_defect(
                "banned_arabic_spelling", "critical", scene,
                f"scène {scene} {field}: {tok!r} faute d'arabe, "
                f"écrire {BANNED_ARABIC[tok]!r}",
                measured=tok, threshold=BANNED_ARABIC[tok]))
    return defects


def _segments(plan):
    """Aplatit scènes/caption_segments/extra/captions en segments."""
    segs = []
    for i, s in enumerate(plan.get("scenes") or []):
        if not isinstance(s, dict):
            continue
        subs = s.get("caption_segments") or []
        if subs:
            for j, sub in enumerate(subs):
                if not isinstance(sub, dict):
                    continue
                segs.append({
                    "scene": i, "sub": j,
                    "caption": sub.get("text") or sub.get("caption") or "",
                    "voice": sub.get("voice") or "",
                    "caption_start": _num(sub.get("caption_start",
                                                  sub.get("start"))),
                    "caption_end": _num(sub.get("caption_end",
                                                sub.get("end"))),
                    "voice_start": _num(sub.get("voice_start")),
                    "voice_end": _num(sub.get("voice_end")),
                    "summary": bool(sub.get("caption_summary")
                                    or s.get("caption_summary")),
                    "motion_ratio": _num(s.get("motion_ratio")),
                    "scene_dur": _num(s.get("dur")),
                })
        else:
            start, dur = _num(s.get("start")), _num(s.get("dur"))
            segs.append({
                "scene": i, "sub": None,
                "caption": s.get("text") or s.get("caption") or "",
                "voice": s.get("voice") or "",
                "caption_start": _num(s.get("caption_start", start)),
                "caption_end": _num(s.get(
                    "caption_end",
                    start + dur if start is not None and dur is not None
                    else None)),
                "voice_start": _num(s.get("voice_start")),
                "voice_end": _num(s.get("voice_end")),
                "summary": bool(s.get("caption_summary")),
                "motion_ratio": _num(s.get("motion_ratio")),
                "scene_dur": dur,
            })
    for k, ev in enumerate(plan.get("extra_text_events") or []):
        if isinstance(ev, dict):
            start, dur = _num(ev.get("start")), _num(ev.get("dur"))
            segs.append({
                "scene": f"extra{k}", "sub": None,
                "caption": ev.get("text") or ev.get("caption") or "",
                "voice": ev.get("voice") or "",
                "caption_start": start,
                "caption_end": (start + dur if start is not None
                                and dur is not None else None),
                "voice_start": _num(ev.get("voice_start")),
                "voice_end": _num(ev.get("voice_end")),
                "summary": True,  # hook/CTA: pas d'égalité mot à mot
                "motion_ratio": None, "scene_dur": dur})
    for k, cap in enumerate(plan.get("captions") or []):
        if isinstance(cap, dict):
            segs.append({
                "scene": f"caption{k}", "sub": None,
                "caption": cap.get("text") or cap.get("caption") or "",
                "voice": cap.get("voice") or "",
                "caption_start": _num(cap.get("caption_start",
                                              cap.get("start"))),
                "caption_end": _num(cap.get("caption_end",
                                            cap.get("end"))),
                "voice_start": _num(cap.get("voice_start")),
                "voice_end": _num(cap.get("voice_end")),
                "summary": bool(cap.get("caption_summary")),
                "motion_ratio": None, "scene_dur": None})
        elif isinstance(cap, str):
            segs.append({"scene": f"caption{k}", "sub": None,
                         "caption": cap, "voice": "",
                         "caption_start": None, "caption_end": None,
                         "voice_start": None, "voice_end": None,
                         "summary": True, "motion_ratio": None,
                         "scene_dur": None})
    return segs


def qc_equipe1(plan, require_timings=True):
    """Verdict mesuré. GO seulement si 0 critique et 0 majeur.

    require_timings=False = mode rapport pour les plans historiques
    sans timings voix (les autres gardes restent bloquantes) ; le
    défaut strict est le mode dialogue/sketch exigé par Nabil."""
    if not isinstance(plan, dict):
        plan = {}
    opts = plan.get("qc_equipe1") or {}
    if isinstance(opts, dict) and "require_timings" in opts:
        require_timings = bool(opts["require_timings"])
    defects, segs = [], _segments(plan)
    metrics = {"segments": len(segs), "max_onset_offset_s": None,
               "min_coverage": None, "max_cps": None,
               "min_token_recall": None, "min_token_precision": None,
               "static_tail_s": None, "static_head_s": None}

    def bump(key, value, fn):
        if value is not None:
            metrics[key] = (value if metrics[key] is None
                            else fn(metrics[key], value))

    beats = [b for b in (_num(x) for x in
                         (plan.get("beats") or plan.get("beat_grid_s")
                          or [])) if b is not None]
    beat_sync = bool(plan.get("beat_sync")) or bool(beats)
    caption_windows = []

    for seg in segs:
        i, cap, voice = seg["scene"], str(seg["caption"]), str(seg["voice"])
        defects += check_terms(cap, i, "sous-titre")
        defects += check_terms(voice, i, "voix")
        cap_toks, voice_toks = _tokens(cap), _tokens(voice)
        cap_norm = {_norm_token(t) for t in cap_toks}
        voice_norm = {_norm_token(t) for t in voice_toks}

        # Terme canonique : présent des deux côtés ou d'aucun.
        for term in CANONICAL_TERMS:
            key = _norm_token(term)
            in_voice, in_cap = key in voice_norm, key in cap_norm
            if in_voice and cap.strip() and not in_cap:
                defects.append(_defect(
                    "term_voice_not_captioned", "critical", i,
                    f"scène {i}: voix dit {term!r} mais le sous-titre "
                    "ne l'écrit pas (désaligné)", measured=term))
            if in_cap and voice.strip() and not in_voice:
                defects.append(_defect(
                    "term_captioned_not_spoken", "critical", i,
                    f"scène {i}: sous-titre écrit {term!r} mais la voix "
                    "ne le dit pas (caption mensongère)", measured=term))

        if voice.strip() and not cap.strip():
            defects.append(_defect(
                "caption_missing", "critical", i,
                f"scène {i}: voix sans sous-titre "
                f"({voice.strip()[:60]!r})"))
            continue

        # Égalité mot à mot (sauf résumé explicitement assumé).
        if voice_toks and cap_toks and not seg["summary"]:
            inter = sum((Counter(voice_toks) & Counter(cap_toks)).values())
            recall = inter / len(voice_toks)
            precision = inter / len(cap_toks)
            bump("min_token_recall", round(recall, 3), min)
            bump("min_token_precision", round(precision, 3), min)
            if recall < MIN_TOKEN_RECALL or precision < MIN_TOKEN_PRECISION:
                defects.append(_defect(
                    "voice_caption_token_mismatch", "major", i,
                    f"scène {i}: voix != sous-titre "
                    f"(rappel {recall:.2f}, précision {precision:.2f})",
                    measured={"recall": round(recall, 3),
                              "precision": round(precision, 3)},
                    threshold=MIN_TOKEN_RECALL))

        cs, ce = seg["caption_start"], seg["caption_end"]
        vs, ve = seg["voice_start"], seg["voice_end"]
        if cap.strip() and cs is not None and ce is not None:
            caption_windows.append((cs, ce, i))
            dur = ce - cs
            if dur <= 0:
                defects.append(_defect(
                    "caption_window_invalid", "major", i,
                    f"scène {i}: fenêtre sous-titre {cs}s->{ce}s "
                    "invalide", measured=round(dur, 3), threshold=">0"))
            else:
                cps = len(re.sub(r"\s+", "", cap)) / dur
                bump("max_cps", round(cps, 2), max)
                if cps > MAX_CPS:
                    defects.append(_defect(
                        "caption_cps_too_high", "major", i,
                        f"scène {i}: sous-titre illisible "
                        f"{cps:.1f} car./s sur {dur:.2f}s",
                        measured=round(cps, 2), threshold=MAX_CPS))
                if dur < MIN_CAPTION_DUR_S and len(cap.strip()) > 12:
                    defects.append(_defect(
                        "caption_too_brief", "major", i,
                        f"scène {i}: sous-titre de {dur:.2f}s pour "
                        f"{len(cap.strip())} caractères",
                        measured=round(dur, 3),
                        threshold=MIN_CAPTION_DUR_S))
            if beat_sync and beats:
                off = min(abs(cs - b) for b in beats)
                if off > MAX_BEAT_OFFSET_S:
                    defects.append(_defect(
                        "caption_off_beat", "major", i,
                        f"scène {i}: début sous-titre {cs}s hors grille "
                        f"beat de {off:.3f}s",
                        measured=round(off, 3),
                        threshold=MAX_BEAT_OFFSET_S))

        if voice.strip():
            if vs is None or ve is None:
                if require_timings:
                    defects.append(_defect(
                        "voice_timing_missing", "major", i,
                        f"scène {i}: timings voix non déclarés, "
                        "synchro voix/sous-titre non prouvée "
                        "(mesure absente = majeur)"))
            elif cs is None or ce is None:
                defects.append(_defect(
                    "caption_timing_missing", "major", i,
                    f"scène {i}: timings sous-titre non déclarés, "
                    "synchro non prouvée"))
            else:
                onset = abs(cs - vs)
                bump("max_onset_offset_s", round(onset, 3), max)
                if onset > MAX_ONSET_OFFSET_S:
                    defects.append(_defect(
                        "caption_onset_offset", "major", i,
                        f"scène {i}: sous-titre décalé de {onset:.3f}s "
                        f"sur la voix (début {cs}s, voix {vs}s)",
                        measured=round(onset, 3),
                        threshold=MAX_ONSET_OFFSET_S))
                if ce < ve - MAX_EARLY_END_S:
                    defects.append(_defect(
                        "caption_ends_before_voice", "major", i,
                        f"scène {i}: sous-titre fini à {ce}s, voix "
                        f"jusqu'à {ve}s",
                        measured=round(ve - ce, 3),
                        threshold=MAX_EARLY_END_S))
                if ce > ve + MAX_LINGER_S:
                    defects.append(_defect(
                        "caption_lingers", "major", i,
                        f"scène {i}: sous-titre encore affiché "
                        f"{ce - ve:.3f}s après la voix",
                        measured=round(ce - ve, 3),
                        threshold=MAX_LINGER_S))
                voice_dur = ve - vs
                if voice_dur > 0:
                    covered = max(0.0, min(ce, ve) - max(cs, vs))
                    coverage = covered / voice_dur
                    bump("min_coverage", round(coverage, 3), min)
                    if coverage < MIN_COVERAGE:
                        defects.append(_defect(
                            "caption_coverage_low", "major", i,
                            f"scène {i}: sous-titre couvre "
                            f"{coverage:.0%} de la voix",
                            measured=round(coverage, 3),
                            threshold=MIN_COVERAGE))

        mr, sd = seg["motion_ratio"], seg["scene_dur"]
        if mr is not None and sd is not None and sd > 2.0 and mr < 0.05:
            defects.append(_defect(
                "static_scene", "major", i,
                f"scène {i}: image quasi statique "
                f"(motion_ratio {mr:.3f} sur {sd:.1f}s)",
                measured=mr, threshold=0.05))

    # Deux sous-titres en même temps = deux couches de texte.
    caption_windows.sort()
    for (a0, a1, ai), (b0, b1, bi) in zip(caption_windows,
                                          caption_windows[1:]):
        overlap = a1 - b0
        if overlap > MAX_CAPTION_OVERLAP_S:
            defects.append(_defect(
                "caption_overlap", "major", bi,
                f"sous-titres scènes {ai}/{bi} superposés "
                f"{overlap:.3f}s",
                measured=round(overlap, 3),
                threshold=MAX_CAPTION_OVERLAP_S))

    # Queue/tête statiques mesurées au niveau plan.
    vd, ve = _num(plan.get("video_dur")), _num(plan.get("voice_end"))
    if vd is not None and ve is not None:
        last_change = _num(plan.get("last_visual_change_at"))
        last_cap = max((w[1] for w in caption_windows), default=None)
        activity_end = max(x for x in (ve, last_change, last_cap)
                           if x is not None)
        tail = vd - activity_end
        metrics["static_tail_s"] = round(tail, 3)
        if tail > MAX_STATIC_TAIL_S:
            defects.append(_defect(
                "static_tail", "major", None,
                f"queue statique de {tail:.2f}s après voix/dernier "
                f"changement visuel (vidéo {vd}s)",
                measured=round(tail, 3), threshold=MAX_STATIC_TAIL_S))
    first_voice = min((s["voice_start"] for s in segs
                       if s["voice_start"] is not None), default=None)
    if first_voice is not None:
        metrics["static_head_s"] = round(first_voice, 3)
        if first_voice > MAX_STATIC_HEAD_S:
            defects.append(_defect(
                "static_head", "major", None,
                f"tête statique de {first_voice:.2f}s avant la "
                "première voix",
                measured=round(first_voice, 3),
                threshold=MAX_STATIC_HEAD_S))

    critical = sum(1 for d in defects if d["severity"] == "critical")
    major = sum(1 for d in defects if d["severity"] == "major")
    return {"verdict": "GO" if critical == 0 and major == 0 else "NO-GO",
            "critical": critical, "major": major,
            "defects": defects, "metrics": metrics}


def assert_qc_equipe1(plan, require_timings=True):
    out = qc_equipe1(plan, require_timings=require_timings)
    assert out["verdict"] == "GO", (
        "QC équipe1 NO-GO:\n- " + "\n- ".join(
            f"[{d['severity']}] {d['message']}" for d in out["defects"]))
    return True


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if len(argv) != 1:
        print(__doc__.splitlines()[-2].strip(), file=sys.stderr)
        return 2
    with open(argv[0], encoding="utf-8") as fh:
        plan = json.load(fh)
    out = qc_equipe1(plan)
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0 if out["verdict"] == "GO" else 1


if __name__ == "__main__":
    raise SystemExit(main())
