#!/usr/bin/env python3
"""ShadowX — nouveauté bloquante vs TOUTES les anciennes vidéos.

Rejet Nabil 26 déc. 2026 : des « versions » présentées comme nouvelles
étaient la même vidéo (même plan, même cadrage, voix/captions changées).
`shadowx_variant_qc` juge une variante vs SA source, sur faits déclarés ;
il ne compare jamais à l'historique. Ce module comble ce trou, isolé
(aucun branchement pipeline ici) : empreinte mesurée de chaque vidéo sur
6 axes, comparaison au plus proche voisin de l'historique, refus si trop
ressemblante. Mesure absente = refus (règle ShadowX).

Empreinte attendue (dict, clés FR ou EN) :
  {"id": "...", "shots": [
      {"plan_id"|"segment_id"|"source"+"start_s"+"end_s": ...,
       "replica_id"|"texte"|"dialogue": ...,
       "cadrage"|"framing"|"scale"+"crop": ...,
       "decor"|"set": ..., "grade"|"etalonnage": ...}, ...]}
Formes plates acceptées : "segments"/"plans", "repliques"/"dialogues",
"cadrages", "decors", "grades" (listes alignées), ou valeurs uniques
"decor"/"grade"/"cadrage" appliquées à tous les plans. Une recette
cache {"name":..., "segments":[ids]} donne plans+répliques+ordre ;
cadrage/décor/grade doivent être fournis (sinon refus, pas d'invention).

Similarité par axe (0..1, 1 = identique) :
  plans     Dice multi-ensemble des identités de plan (source+bornes)
  repliques Dice multi-ensemble des répliques normalisées
  ordre     1/2 LCS(séquence de plans)/max + 1/2 Dice des bigrammes
            adjacents — réordonner les mêmes plans ne crée pas du neuf
  cadrage / decor / grade : Dice multi-ensemble par plan

Score : similarité pondérée (plans .30, répliques .25, ordre .15,
cadrage .12, décor .10, grade .08) ; nouveauté = 100 x (1 - similarité)
face à l'ancienne LA PLUS PROCHE (pas la moyenne : un seul doublon
suffit à refuser).

Seuils bloquants (calibrés sur le rejet du 26 déc.) :
  - nouveauté < 40/100 vs la plus proche ancienne  -> NO-GO
    (grade seul changé = 8 ; cadrage+décor+grade seuls = 30 ;
     dialogue neuf seul sur même montage = 25 : tous refusés)
  - coeur identique : plans >= .80 ET répliques >= .80 -> NO-GO,
    même réordonné/recadré/regradé (cosmétique sur même blague)
  - même montage : plans >= .80 ET ordre >= .80 -> NO-GO,
    même avec dialogue neuf (le cas rejeté ; lip-sync jugé ailleurs)
  - moins de 2 axes coeur (plans/répliques/ordre) matériellement
    changés (similarité <= .65) -> NO-GO
  - axe absent (candidate ou ancienne comparée) -> NO-GO non mesuré
Un réassemblage cache à moitié neuf (plans/répliques .50, ordre .25,
cadrage/grade neufs, même décor) = nouveauté ~59 : GO. Une vidéo
vraiment neuve (plans+répliques neufs, même décor/personnages) : GO.
"""
import re
import unicodedata
from collections import Counter

WEIGHTS = {"plans": 0.30, "repliques": 0.25, "ordre": 0.15,
           "cadrage": 0.12, "decor": 0.10, "grade": 0.08}
AXES = tuple(WEIGHTS)
CORE_AXES = ("plans", "repliques", "ordre")
NOVELTY_MIN = 40.0          # nouveauté /100 vs plus proche ancienne
CORE_IDENTICAL_MIN = 0.80   # plans ET répliques (ou plans ET ordre)
CORE_CHANGED_MAX = 0.65     # axe coeur « matériellement changé »
CORE_CHANGED_MIN = 2


def _norm_text(value):
    """Réplique comparable : casse/ponctuation/accents latins ignorés,
    arabe conservé (lettres), espaces normalisés."""
    s = unicodedata.normalize("NFKD", str(value or ""))
    s = "".join(c for c in s if not unicodedata.combining(c))
    s = re.sub(r"[^\w\s]", " ", s.casefold(), flags=re.UNICODE)
    return " ".join(s.split())


def _label(value):
    if value is None:
        return None
    if isinstance(value, dict):  # grade numérique {saturation:..,...}
        items = sorted((str(k), round(float(v), 3))
                       for k, v in value.items()
                       if isinstance(v, (int, float)))
        return ";".join(f"{k}={v}" for k, v in items) or None
    s = _norm_text(value)
    return s or None


def _first(d, keys):
    for k in keys:
        if isinstance(d, dict) and d.get(k) not in (None, ""):
            return d[k]
    return None


def _plan_id(shot):
    if isinstance(shot, str):
        return _norm_text(shot) or None
    pid = _first(shot, ("plan_id", "segment_id", "clip_id", "id"))
    src = _first(shot, ("source", "source_clip", "clip", "fichier"))
    start = _first(shot, ("start_s", "de_s", "start", "in_s"))
    end = _first(shot, ("end_s", "a_s", "end", "out_s"))
    if src is not None and start is not None and end is not None:
        # Même source, bornes différentes = plans différents.
        return f"{_norm_text(src)}@{float(start):.1f}-{float(end):.1f}"
    if pid is not None:
        return _norm_text(pid)
    return _norm_text(src) if src is not None else None


def _replica_id(shot):
    if isinstance(shot, str):
        return _norm_text(shot) or None
    rid = _first(shot, ("replica_id", "dialogue_id", "segment_id"))
    txt = _first(shot, ("texte", "text", "dialogue", "replique",
                        "caption"))
    # Le texte entendu prime : même segment_id, mots changés = neuf.
    if txt is not None:
        return _norm_text(txt) or None
    return _norm_text(rid) if rid is not None else None


def _framing_id(shot, video):
    if isinstance(shot, dict):
        f = _first(shot, ("cadrage", "framing", "shot_scale"))
        if f is not None:
            return _label(f)
        scale = _first(shot, ("scale", "echelle"))
        crop = _first(shot, ("crop", "position"))
        if scale is not None or crop is not None:
            return f"{_norm_text(scale)}|{_norm_text(crop)}"
    return _label(_first(video, ("cadrage", "framing")))


def _axis_list(video, shot_key, flat_keys, single_keys, extract):
    shots = video.get("shots") or video.get("plans_detail") or []
    if shots:
        return [extract(s) for s in shots]
    for k in flat_keys:
        if isinstance(video.get(k), list) and video[k]:
            return [extract(x) for x in video[k]]
    single = _first(video, single_keys)
    n = len(video.get("segments") or video.get("plans") or [])
    if single is not None and n:
        return [_label(single)] * n
    return []


def fingerprint(video):
    """Empreinte 6 axes d'une vidéo/recette/rapport. Listes alignées
    par plan ; None dans une liste = axe non mesuré sur ce plan."""
    if not isinstance(video, dict):
        return {"id": None, "axes": {a: [] for a in AXES},
                "missing": list(AXES)}
    shots = video.get("shots") or video.get("plans_detail") or []
    segments = video.get("segments") or video.get("plans") or []
    dialogues = video.get("dialogues") or video.get("repliques") or []
    if shots:
        plans = [_plan_id(s) for s in shots]
        repliques = [_replica_id(s) for s in shots]
    elif dialogues and isinstance(dialogues[0], dict) \
            and _first(dialogues[0], ("segment_id", "texte", "text")):
        # rapport.json cache-versions : dialogues[{segment_id,texte}]
        plans = [_plan_id(d) for d in dialogues]
        repliques = [_replica_id(d) for d in dialogues]
    else:
        plans = [_plan_id(s) for s in segments]
        repliques = ([_replica_id(r) for r in dialogues]
                     if dialogues else list(plans))
    axes = {
        "plans": plans,
        "repliques": repliques,
        "ordre": list(plans),  # séquence, comparée en ordre
        "cadrage": _axis_list(
            video, "cadrage", ("cadrages", "framings"),
            ("cadrage", "framing"),
            lambda s: _label(s) if isinstance(s, str)
            else _framing_id(s, video)),
        "decor": _axis_list(
            video, "decor", ("decors", "sets"), ("decor", "set"),
            lambda s: _label(_first(s, ("decor", "set", "lieu")))
            if isinstance(s, dict) else _label(s)),
        "grade": _axis_list(
            video, "grade", ("grades", "etalonnages"),
            ("grade", "etalonnage"),
            lambda s: _label(_first(s, ("grade", "etalonnage")))
            if isinstance(s, dict) and _first(
                s, ("grade", "etalonnage")) is not None
            else _label(s)),
    }
    # Valeur unique décor/grade/cadrage + plans connus : broadcast.
    for axis, keys in (("cadrage", ("cadrage", "framing")),
                       ("decor", ("decor", "set")),
                       ("grade", ("grade", "etalonnage"))):
        if not axes[axis] and plans:
            single = _label(_first(video, keys))
            if single:
                axes[axis] = [single] * len(plans)
    missing = [a for a in AXES
               if not axes[a] or any(v is None for v in axes[a])]
    return {"id": video.get("id") or video.get("name")
            or video.get("titre"),
            "axes": axes, "missing": missing}


def _dice(a, b):
    if not a or not b:
        return 0.0
    inter = sum((Counter(a) & Counter(b)).values())
    return 2.0 * inter / (len(a) + len(b))


def _lcs_len(a, b):
    prev = [0] * (len(b) + 1)
    for x in a:
        cur = [0]
        for j, y in enumerate(b, 1):
            cur.append(prev[j - 1] + 1 if x == y
                       else max(prev[j], cur[-1]))
        prev = cur
    return prev[-1]


def _order_similarity(a, b):
    if not a or not b:
        return 0.0
    if len(a) == 1 and len(b) == 1:
        return 1.0 if a == b else 0.0
    lcs = _lcs_len(a, b) / max(len(a), len(b))
    big_a = list(zip(a, a[1:]))
    big_b = list(zip(b, b[1:]))
    return 0.5 * lcs + 0.5 * _dice(big_a, big_b)


def similarity_axes(candidate, previous):
    """Similarité 0..1 par axe entre deux empreintes (ou vidéos)."""
    fa = candidate if "axes" in candidate else fingerprint(candidate)
    fb = previous if "axes" in previous else fingerprint(previous)
    sims = {}
    for axis in AXES:
        a, b = fa["axes"][axis], fb["axes"][axis]
        sims[axis] = round(_order_similarity(a, b) if axis == "ordre"
                           else _dice(a, b), 4)
    return sims


def _defect(code, message):
    return {"code": code, "check": "novelty_vs_history",
            "severity": "critical", "message": message}


def evaluate_novelty(candidate, history, novelty_min=NOVELTY_MIN):
    """Verdict GO/NO-GO d'une candidate vs l'historique complet.

    GO seulement si, face à l'ancienne la plus proche : nouveauté
    >= novelty_min, pas de coeur/montage identique, >= 2 axes coeur
    changés, et les 6 axes mesurés des deux côtés.
    """
    fc = fingerprint(candidate)
    defects = []
    if fc["missing"]:
        defects.append(_defect(
            "novelty_unmeasured",
            "nouveauté non mesurée: axe(s) absent(s) "
            f"{fc['missing']} sur la candidate — refusé "
            "(mesure absente = refus)"))
    comparisons = []
    for old in history or []:
        fo = fingerprint(old)
        if fo["missing"]:
            comparisons.append({"id": fo["id"], "unmeasured": True,
                                "missing": fo["missing"]})
            continue
        sims = similarity_axes(fc, fo)
        similarity = sum(WEIGHTS[a] * sims[a] for a in AXES)
        comparisons.append({
            "id": fo["id"], "unmeasured": False,
            "similarity": round(similarity, 4),
            "novelty": round(100.0 * (1.0 - similarity), 1),
            "axes": sims,
            "core_changed": [a for a in CORE_AXES
                             if sims[a] <= CORE_CHANGED_MAX]})
    measured = [c for c in comparisons if not c["unmeasured"]]
    unmeasured = [c for c in comparisons if c["unmeasured"]]
    if unmeasured and not defects:
        defects.append(_defect(
            "novelty_unmeasured",
            "nouveauté non prouvable: ancienne(s) sans empreinte "
            f"complète {[c['id'] for c in unmeasured]} — backfill "
            "cadrage/décor/grade exigé avant GO"))
    nearest = min(measured, key=lambda c: c["novelty"], default=None)
    if nearest is not None and not fc["missing"]:
        sims, nov = nearest["axes"], nearest["novelty"]
        who = nearest["id"] or "ancienne sans id"
        if sims["plans"] >= CORE_IDENTICAL_MIN \
                and sims["repliques"] >= CORE_IDENTICAL_MIN:
            defects.append(_defect(
                "novelty_core_identical",
                f"coeur identique à « {who} » (plans "
                f"{sims['plans']:.0%}, répliques "
                f"{sims['repliques']:.0%}) : réordonner/recadrer/"
                "regrader la même blague n'est pas une nouvelle "
                "vidéo — refusé"))
        if sims["plans"] >= CORE_IDENTICAL_MIN \
                and sims["ordre"] >= CORE_IDENTICAL_MIN:
            defects.append(_defect(
                "novelty_same_montage",
                f"même montage que « {who} » (plans "
                f"{sims['plans']:.0%}, ordre {sims['ordre']:.0%}) : "
                "dialogue/voix/captions neufs sur les mêmes plans "
                "dans le même ordre — refusé (rejet 26 déc. 2026)"))
        if nov < novelty_min:
            defects.append(_defect(
                "novelty_too_low",
                f"nouveauté {nov}/100 vs « {who} » < {novelty_min} "
                f"(axes {sims}) — version trop identique, refusée"))
        if len(nearest["core_changed"]) < CORE_CHANGED_MIN:
            defects.append(_defect(
                "novelty_core_unchanged",
                f"axes coeur changés {nearest['core_changed']} "
                f"< {CORE_CHANGED_MIN} vs « {who} » (plans/"
                "répliques/ordre quasi inchangés) — refusé"))
    return {"verdict": "GO" if not defects else "NO-GO",
            "defects": defects,
            "novelty": nearest["novelty"] if nearest else None,
            "nearest": nearest,
            "comparisons": comparisons,
            "thresholds": {"novelty_min": novelty_min,
                           "weights": dict(WEIGHTS),
                           "core_identical_min": CORE_IDENTICAL_MIN,
                           "core_changed_max": CORE_CHANGED_MAX,
                           "core_changed_min": CORE_CHANGED_MIN}}


def assert_novel(candidate, history, novelty_min=NOVELTY_MIN):
    result = evaluate_novelty(candidate, history, novelty_min)
    if result["verdict"] != "GO":
        raise SystemExit(
            "version refusée (nouveauté bloquante vs historique):\n- "
            + "\n- ".join(d["message"] for d in result["defects"]))
    return result


def _demo_video(vid, plans, repliques=None, cadrage="large centre",
                decor="cuisine", grade="chaud"):
    repliques = repliques or [f"réplique {p}" for p in plans]
    return {"id": vid, "shots": [
        {"plan_id": p, "texte": r, "cadrage": cadrage,
         "decor": decor, "grade": grade}
        for p, r in zip(plans, repliques)]}


def status():
    old = _demo_video("ancienne", ["a", "b", "c", "d"])
    identique = evaluate_novelty(
        _demo_video("copie", ["a", "b", "c", "d"]), [old])
    cosmetique = evaluate_novelty(_demo_video(
        "cosmetique", ["d", "c", "b", "a"],
        [f"réplique {p}" for p in "dcba"],
        cadrage="punch gauche", decor="salon", grade="froid"), [old])
    neuve = evaluate_novelty(_demo_video(
        "neuve", ["e", "f", "g", "h"],
        cadrage="punch droite", grade="froid"), [old])
    return {"ok": identique["verdict"] == "NO-GO"
            and identique["novelty"] == 0.0
            and cosmetique["verdict"] == "NO-GO"
            and neuve["verdict"] == "GO",
            "identique": identique["novelty"],
            "cosmetique_reordonne": cosmetique["novelty"],
            "neuve": neuve["novelty"],
            "thresholds": {"novelty_min": NOVELTY_MIN,
                           "weights": dict(WEIGHTS)}}
