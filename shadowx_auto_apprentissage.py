#!/usr/bin/env python3
"""ShadowX — auto-apprentissage à chaque génération et utilisation.

Ordre Nabil (28 déc. 2026) : « auto apprentissage de chaque
génération ou utilisation ».

Ce module n'est pas un simple journal. Chaque événement mesuré met à
jour un état persistant qui influence la génération suivante :

- succès/échec, QC, nouveauté, mouvement, loudness, durée de rendu et
  verdict humain sont agrégés par caractéristique (sujet, lieu, action,
  style, format, image, voix, fournisseur, outil…) ;
- les recettes (combinaisons de caractéristiques) reçoivent un score ;
- un défaut vu au moins deux fois devient une leçon bloquante à
  appliquer avant le prochain rendu ;
- une caractéristique qui échoue durablement est signalée « éviter » ;
- une recette qui réussit durablement est signalée « préférée » ;
- ``recommend`` classe les options par qualité mesurée + exploration
  UCB (essayer ce qui est peu connu, sans répéter ce qui échoue) et
  propose le prochain seed jamais utilisé pour le même contexte.

Vie privée : aucun prompt brut, aucun chemin, aucun nom, aucune URL
n'est stocké. Seules des caractéristiques en liste blanche, des
métriques numériques et des empreintes SHA-256 sont conservées.
Local uniquement, 0 €, rien publié, aucun code appris exécuté.
"""
import argparse
import hashlib
import json
import math
import os
import re
import sys
import tempfile
import time
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).parent
SCHEMA = "shadowx-auto-apprentissage-1"
ENGINE = "shadowx-auto-apprentissage-1"

FEATURE_KEYS = {
    "action", "cache", "category", "chapter", "duration_bucket",
    "engine", "format", "image", "level", "location", "moment",
    "novelty", "outcome", "provider", "skill", "source", "style",
    "subject", "tool", "verdict",
    "verticale", "voix",
}
METRIC_KEYS = {
    "brightness", "bytes", "duration_s", "elapsed_s", "logic_score",
    "loudness_lufs", "motion_score", "novelty_distance", "quality",
    "qc_checks_passed", "qc_checks_total", "qc_score", "render_s",
    "score", "true_peak_dbtp",
}
_SLUG_RE = re.compile(r"[^a-z0-9_.\-]+")
_HEX_RE = re.compile(r"^[0-9a-f]{16,64}$")


def _state_dir(state_dir=None):
    if state_dir:
        return Path(state_dir)
    env = os.environ.get("SHADOWX_AUTO_LEARN_DIR")
    if env:
        return Path(env)
    if "pytest" in sys.modules:
        # Les tests ne doivent pas fausser l'apprentissage réel.
        return Path(tempfile.gettempdir()) / "shadowx-auto-apprentissage-tests"
    return ROOT / "data"


def _paths(state_dir=None):
    d = _state_dir(state_dir)
    return d / "auto-apprentissage.json", d / "auto-apprentissage-events.jsonl"


def _now():
    return datetime.now(timezone.utc).isoformat()


def _slug(value):
    if isinstance(value, bool):
        return "true" if value else "false"
    text = str(value).strip().lower()
    text = (text.replace("é", "e").replace("è", "e").replace("ê", "e")
            .replace("à", "a").replace("ç", "c").replace("ù", "u"))
    text = _SLUG_RE.sub("-", text).strip("-._")
    return text[:64] or None


def _clean_features(features):
    clean = {}
    if not isinstance(features, dict):
        return clean
    for key, value in features.items():
        key = _slug(key)
        if key not in FEATURE_KEYS or value is None:
            continue
        if isinstance(value, (list, tuple, set)):
            values = []
            for item in list(value)[:12]:
                slug = _slug(item)
                if slug and slug not in values:
                    values.append(slug)
            if values:
                clean[key] = values
        elif isinstance(value, (str, int, float, bool)):
            slug = _slug(value)
            if slug:
                clean[key] = slug
    return clean


def _clean_metrics(metrics):
    clean = {}
    if not isinstance(metrics, dict):
        return clean
    for key, value in metrics.items():
        if key not in METRIC_KEYS:
            continue
        try:
            number = float(value)
        except (TypeError, ValueError):
            continue
        if math.isfinite(number):
            clean[key] = round(number, 4)
    return clean


def _clean_defects(defects):
    out = []
    for defect in defects or []:
        slug = _slug(defect)
        if slug and slug not in out:
            out.append(slug)
    return out[:20]


def hash_prompt(text):
    """Empreinte SHA-256 d'un prompt : le texte brut n'est jamais stocké."""
    if not text or not isinstance(text, str):
        return None
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _duration_bucket(duration):
    try:
        d = float(duration)
    except (TypeError, ValueError):
        return None
    if d <= 5:
        return "0-5s"
    if d <= 10:
        return "6-10s"
    if d <= 30:
        return "11-30s"
    if d <= 90:
        return "31-90s"
    return "90s+"


def _quality(success, metrics, verdict=None, defects=None):
    """Qualité 0..1 dérivée uniquement de mesures fournies."""
    if "quality" in metrics:
        return max(0.0, min(1.0, metrics["quality"]))
    score = 0.62 if success else 0.45 if success is None else 0.18
    if "novelty_distance" in metrics:
        score += min(0.14, max(0.0, metrics["novelty_distance"]) / 64 * 0.14)
    if "motion_score" in metrics:
        score += min(0.08, max(0.0, metrics["motion_score"]) / 40 * 0.08)
    if "logic_score" in metrics:
        score += (max(0.0, min(100.0, metrics["logic_score"])) / 100 - 0.5) * 0.12
    if "loudness_lufs" in metrics:
        score -= min(0.18, abs(metrics["loudness_lufs"] + 14.0) * 0.025)
    if verdict in ("positive", "accepted", "go", "like"):
        score += 0.18
    elif verdict in ("negative", "rejected", "no-go", "dislike"):
        score -= 0.28
    score -= min(0.25, 0.06 * len(defects or []))
    return round(max(0.0, min(1.0, score)), 4)


def _empty_state():
    return {
        "schema": SCHEMA, "engine": ENGINE, "updated_at": None,
        "total_events": 0, "generations": 0, "uses": 0,
        "successes": 0, "failures": 0, "feedback": 0,
        "by_type": {}, "by_source": {}, "by_feature": {},
        "recipes": {}, "defects": {}, "lessons": {},
        "seen_seeds": {}, "fingerprints": {},
        "last_event": None, "paid": False, "published": False,
    }


def _load(state_path):
    if state_path.exists():
        try:
            state = json.loads(state_path.read_text(encoding="utf-8"))
            if isinstance(state, dict) and state.get("schema") == SCHEMA:
                base = _empty_state()
                base.update(state)
                return base
        except (OSError, ValueError):
            pass
    return _empty_state()


@contextmanager
def _locked(state_dir=None):
    d = _state_dir(state_dir)
    d.mkdir(parents=True, exist_ok=True)
    lock_path = d / ".auto-apprentissage.lock"
    handle = lock_path.open("a+")
    try:
        try:
            import fcntl
            fcntl.flock(handle.fileno(), fcntl.LOCK_EX)
        except Exception:
            pass
        yield d
    finally:
        try:
            import fcntl
            fcntl.flock(handle.fileno(), fcntl.LOCK_UN)
        except Exception:
            pass
        handle.close()


def _save(state_path, state):
    state["updated_at"] = _now()
    tmp = state_path.with_suffix(".tmp")
    tmp.write_text(json.dumps(state, ensure_ascii=False, indent=1,
                              sort_keys=True), encoding="utf-8")
    tmp.replace(state_path)


def _new_stats():
    return {"attempts": 0, "successes": 0, "failures": 0,
            "quality_ema": None, "defects": 0, "last_seen": None}


def _update_stats(stats, success, quality, defect_count, at):
    stats["attempts"] += 1
    if success is not None:
        stats["successes" if success else "failures"] += 1
    stats["defects"] += defect_count
    stats["quality_ema"] = quality if stats["quality_ema"] is None else round(
        stats["quality_ema"] * 0.72 + quality * 0.28, 4)
    stats["last_seen"] = at


def _feature_items(features):
    for key, value in sorted(features.items()):
        values = value if isinstance(value, list) else [value]
        for item in values:
            yield key, item


def _context_signature(features):
    items = [f"{k}={v}" for k, v in _feature_items(features)
             if k not in ("outcome", "verdict")]
    return hashlib.sha256("|".join(items).encode()).hexdigest()[:20]


def _refresh_lessons(state):
    """Transforme les répétitions mesurées en leçons applicables."""
    lessons = {}
    for defect, info in state["defects"].items():
        if info["count"] >= 2:
            lessons[f"defect:{defect}"] = {
                "kind": "blocking_defect", "defect": defect,
                "evidence": info["count"],
                "action": "vérifier et bloquer ce défaut avant le "
                          "prochain rendu; ne pas livrer s'il réapparaît",
                "blocking": True,
            }
    for key, values in state["by_feature"].items():
        for value, stats in values.items():
            attempts = stats["successes"] + stats["failures"]
            if attempts < 3:
                continue
            rate = stats["successes"] / attempts
            if rate < 0.34:
                lessons[f"avoid:{key}={value}"] = {
                    "kind": "avoid_feature", "feature": key,
                    "value": value, "evidence": attempts,
                    "success_rate": round(rate, 3),
                    "action": "éviter ou corriger avant de réutiliser",
                    "blocking": False,
                }
            elif rate >= 0.8 and (stats["quality_ema"] or 0) >= 0.65:
                lessons[f"prefer:{key}={value}"] = {
                    "kind": "preferred_feature", "feature": key,
                    "value": value, "evidence": attempts,
                    "success_rate": round(rate, 3),
                    "quality_ema": stats["quality_ema"],
                    "action": "préférer quand le brief laisse le choix",
                    "blocking": False,
                }
    for signature, stats in state["recipes"].items():
        attempts = stats["successes"] + stats["failures"]
        if attempts >= 3 and stats["successes"] / attempts >= 0.8:
            lessons[f"recipe:{signature}"] = {
                "kind": "preferred_recipe", "recipe": signature,
                "features": stats.get("features", {}),
                "evidence": attempts,
                "success_rate": round(stats["successes"] / attempts, 3),
                "quality_ema": stats["quality_ema"],
                "action": "recette éprouvée : réutiliser la structure, "
                          "jamais les mêmes images/personnes",
                "blocking": False,
            }
    state["lessons"] = lessons
    return lessons


def observe(event_type, source, success, features=None, metrics=None,
            defects=None, verdict=None, seed=None, fingerprint=None,
            prompt_hash=None, state_dir=None):
    """Enregistre un événement et met à jour l'apprentissage.

    Retourne ce qui a été appris, les nouvelles leçons et la
    recommandation pour la suite. Ne lève jamais pour un prompt ou un
    chemin : ils ne sont tout simplement pas stockés.
    """
    event_type = _slug(event_type) or "use"
    source = _slug(source) or "shadowx"
    features = _clean_features(features)
    features.setdefault("source", source)
    if verdict:
        features["verdict"] = _slug(verdict)
    metrics = _clean_metrics(metrics)
    defects = _clean_defects(defects)
    quality = _quality(success, metrics, _slug(verdict), defects)
    at = _now()
    raw = json.dumps([event_type, source, success, features,
                      metrics, defects, seed, at], sort_keys=True)
    event_id = "learn-" + hashlib.sha256(raw.encode()).hexdigest()[:16]
    fp = fingerprint if fingerprint and _HEX_RE.match(str(fingerprint)) else None
    ph = prompt_hash if prompt_hash and _HEX_RE.match(str(prompt_hash)) else None
    cause = defects[0] if defects else features.get("outcome")

    with _locked(state_dir) as directory:
        state_path = directory / "auto-apprentissage.json"
        events_path = directory / "auto-apprentissage-events.jsonl"
        state = _load(state_path)
        if fp and fp in state["fingerprints"]:
            return {"ok": True, "learned": False, "duplicate": True,
                    "event_id": state["fingerprints"][fp],
                    "total_events": state["total_events"],
                    "lessons": len(state["lessons"]),
                    "note": "déjà appris : aucun double comptage"}
        before_lessons = set(state["lessons"])
        state["total_events"] += 1
        if success is not None:
            state["successes" if success else "failures"] += 1
        if event_type == "generation":
            state["generations"] += 1
        elif event_type == "feedback":
            state["feedback"] += 1
        else:
            state["uses"] += 1
        for bucket, key in ((state["by_type"], event_type),
                            (state["by_source"], source)):
            stats = bucket.setdefault(key, _new_stats())
            _update_stats(stats, success, quality, len(defects), at)
        for key, value in _feature_items(features):
            stats = state["by_feature"].setdefault(key, {}).setdefault(
                value, _new_stats())
            _update_stats(stats, success, quality, len(defects), at)
        signature = _context_signature(features)
        recipe = state["recipes"].setdefault(
            signature, dict(_new_stats(), features=features))
        recipe["features"] = features
        _update_stats(recipe, success, quality, len(defects), at)
        for defect in defects:
            info = state["defects"].setdefault(
                defect, {"count": 0, "first_seen": at, "last_seen": at})
            info["count"] += 1
            info["last_seen"] = at
        if seed is not None:
            try:
                seed_int = int(seed)
            except (TypeError, ValueError):
                seed_int = None
            if seed_int is not None:
                seeds = state["seen_seeds"].setdefault(signature, [])
                if seed_int not in seeds:
                    seeds.append(seed_int)
                    del seeds[:-500]
        if fp:
            state["fingerprints"][fp] = event_id
            if len(state["fingerprints"]) > 5000:
                for old in list(state["fingerprints"])[:-5000]:
                    del state["fingerprints"][old]
        _refresh_lessons(state)
        event = {
            "id": event_id, "at": at, "type": event_type,
            "source": source, "success": success,
            "features": features, "metrics": metrics,
            "defects": defects, "quality": quality,
            "seed": seed if isinstance(seed, int) else None,
            "fingerprint": fp, "prompt_hash": ph, "cause": cause,
            "paid": False, "published": False,
        }
        state["last_event"] = {k: event[k] for k in
                               ("id", "at", "type", "source", "success",
                                "quality", "defects")}
        with events_path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(event, ensure_ascii=False,
                                sort_keys=True) + "\n")
        _save(state_path, state)
        new_lessons = [state["lessons"][k] for k in
                       sorted(set(state["lessons"]) - before_lessons)]
        return {
            "ok": True, "learned": True, "duplicate": False,
            "event_id": event_id, "quality": quality,
            "total_events": state["total_events"],
            "generations": state["generations"], "uses": state["uses"],
            "success_rate": round(state["successes"] / max(
                1, state["successes"] + state["failures"]), 3),
            "lessons": len(state["lessons"]),
            "new_lessons": new_lessons,
            "recommendation": _recommend_from_state(
                state, features, seed=seed),
            "paid": False, "published": False,
        }


def _option_score(state, dimension, value):
    stats = state["by_feature"].get(dimension, {}).get(value)
    total = max(1, state["total_events"])
    if not stats:
        return {"value": value, "attempts": 0, "success_rate": None,
                "quality_ema": None, "score": 0.62, "avoid": False,
                "reason": "jamais essayé : exploration UCB"}
    attempts = stats["attempts"]
    decided = stats["successes"] + stats["failures"]
    posterior = (stats["successes"] + 1) / (decided + 2)
    quality = stats["quality_ema"] if stats["quality_ema"] is not None else 0.5
    exploration = math.sqrt(2 * math.log(total + 2) / (attempts + 1)) * 0.08
    defect_penalty = min(0.25, stats["defects"] / max(1, attempts) * 0.12)
    score = posterior * 0.55 + quality * 0.35 + exploration - defect_penalty
    rate = stats["successes"] / decided if decided else None
    avoid = decided >= 3 and rate is not None and rate < 0.34
    return {"value": value, "attempts": attempts,
            "success_rate": round(rate, 3) if rate is not None else None,
            "quality_ema": quality, "score": round(score, 4),
            "avoid": avoid,
            "reason": ("échecs répétés mesurés" if avoid else
                       "qualité et succès mesurés + exploration")}


def _needs(state):
    """Besoins détectés depuis les faits mesurés, scorés, jamais inventés."""
    needs = []
    for dim in ("subject", "style", "provider", "location", "action"):
        for value, st in state["by_feature"].get(dim, {}).items():
            decided = st["successes"] + st["failures"]
            if decided >= 3 and st["successes"] / decided < 0.34:
                needs.append({"kind": "avoid_or_fix", "dimension": dim,
                              "value": value, "evidence": decided,
                              "score": round(1 - st["successes"] / decided, 3),
                              "action": "éviter ou corriger avant de "
                                        "réutiliser cette option"})
            elif decided < 3:
                needs.append({"kind": "low_evidence", "dimension": dim,
                              "value": value, "evidence": decided,
                              "score": round(0.5 - decided * 0.1, 3),
                              "action": "explorer avec images/seed "
                                        "nouveaux avant de conclure"})
    for defect, info in state["defects"].items():
        if info["count"] >= 2:
            needs.append({"kind": "recurring_defect", "defect": defect,
                          "evidence": info["count"],
                          "score": round(min(1.0, 0.6 + info["count"] * 0.1), 3),
                          "action": "appliquer la leçon bloquante "
                                    "avant le prochain rendu"})
    pending = (state["total_events"] - state["successes"]
               - state["failures"])
    if pending:
        needs.append({"kind": "pending_qc_or_verdict",
                      "evidence": pending, "score": 0.7,
                      "action": "QC/droits/verdict requis : aucun clip "
                                "en attente n'est promu ni servable"})
    if state["total_events"] and not state["feedback"]:
        needs.append({"kind": "no_human_verdict_yet", "evidence": 0,
                      "score": 0.65,
                      "action": "recueillir un verdict humain : les "
                                "scores mesurés ne valident pas "
                                "l'esthétique"})
    return sorted(needs, key=lambda n: -n["score"])[:20]


def _recommend_from_state(state, features=None, candidates=None, seed=None):
    features = _clean_features(features)
    ranked = {}
    for dimension, options in (candidates or {}).items():
        dimension = _slug(dimension)
        if dimension not in FEATURE_KEYS:
            continue
        scored = [_option_score(state, dimension, _slug(o))
                  for o in options if _slug(o)]
        ranked[dimension] = sorted(
            scored, key=lambda x: (x["avoid"], -x["score"]))
    signature = _context_signature(features) if features else None
    seen = set(state["seen_seeds"].get(signature, [])) if signature else set()
    try:
        next_seed = int(seed) + 1 if seed is not None else 1
    except (TypeError, ValueError):
        next_seed = 1
    while next_seed in seen:
        next_seed += 1
    relevant = []
    feature_pairs = {(k, v) for k, v in _feature_items(features)}
    for lesson in state["lessons"].values():
        if lesson["kind"] == "blocking_defect":
            relevant.append(lesson)
        elif (lesson.get("feature"), lesson.get("value")) in feature_pairs:
            relevant.append(lesson)
    return {
        "ranked_options": ranked,
        "preferred": {d: next((o["value"] for o in opts if not o["avoid"]),
                              None) for d, opts in ranked.items()},
        "next_seed": next_seed,
        "seen_seeds_for_context": len(seen),
        "lessons_to_apply": relevant[:20],
        "needs": _needs(state),
        "rule": "structure éprouvée réutilisable, images/personnes/"
                "seed jamais répétés; défaut appris = bloquant",
    }


def recommend(features=None, candidates=None, seed=None, state_dir=None):
    """Recommandation pour la prochaine génération, depuis l'état appris."""
    with _locked(state_dir) as directory:
        state = _load(directory / "auto-apprentissage.json")
    return {"ok": True, "total_events": state["total_events"],
            **_recommend_from_state(state, features, candidates, seed)}


def observe_generation(source, result=None, context=None, elapsed_s=None,
                       state_dir=None):
    result = result if isinstance(result, dict) else {}
    context = context if isinstance(context, dict) else {}
    spec = result.get("spec") if isinstance(result.get("spec"), dict) else {}
    qc = result.get("qc") if isinstance(result.get("qc"), dict) else {}
    novelty = result.get("novelty_qc") or result.get("novelty") or {}
    features = {
        "subject": context.get("subject") or result.get("subject"),
        "location": context.get("location") or spec.get("location"),
        "action": context.get("action") or spec.get("action"),
        "style": context.get("style") or spec.get("style") or result.get("style"),
        "format": context.get("format") or result.get("format"),
        "image": context.get("image") or (result.get("image") or {}).get("mode"),
        "voix": context.get("voix") or (result.get("voice") or {}).get("mode"),
        "moment": spec.get("moment"),
        "provider": (context.get("provider") or result.get("provider")
                     or "local-cpu"),
        "level": context.get("level") or result.get("level"),
        "novelty": ("duplicate" if novelty.get("duplicate") else
                    "novel" if novelty.get("novel") else None),
        "outcome": context.get("outcome") or result.get("state"),
        "engine": result.get("engine") or spec.get("engine"),
        "chapter": result.get("chapters"),
        "duration_bucket": _duration_bucket(
            context.get("duration") or result.get("duration") or
            qc.get("duration_s")),
    }
    defects = list(context.get("defects") or [])
    error = str(context.get("error") or result.get("error") or "")
    if error:
        if "doublon" in error:
            defects.append("duplicate_refused")
        elif "nouveauté" in error or "nouveaute" in error:
            defects.append("novelty_too_low")
        elif "raisonnement" in error:
            defects.append("logic_no_go")
        elif "ffmpeg" in error:
            defects.append("ffmpeg_failed")
        else:
            defects.append("generation_failed")
    checks = qc.get("checks") if isinstance(qc.get("checks"), dict) else {}
    defects += [f"qc_{name}" for name, ok in checks.items() if not ok]
    qc_passed = sum(1 for ok in checks.values() if ok)
    metrics = {
        "duration_s": result.get("duration") or qc.get("duration_s"),
        "bytes": result.get("size") or result.get("bytes"),
        "motion_score": qc.get("motion_score"),
        "brightness": qc.get("first_frame_brightness"),
        "novelty_distance": (novelty.get("min_distance")
                             or result.get("cross_registry_min_distance")),
        "qc_score": (qc_passed / len(checks)) if checks else None,
        "qc_checks_passed": qc_passed if checks else None,
        "qc_checks_total": len(checks) if checks else None,
        "loudness_lufs": qc.get("loudness_lufs") or qc.get("lufs"),
        "true_peak_dbtp": qc.get("true_peak_dbtp"),
        "logic_score": (result.get("raisonnement") or {}).get("score"),
        "elapsed_s": elapsed_s,
        "render_s": elapsed_s,
    }
    fingerprint = result.get("sha256") or context.get("fingerprint")
    return observe(
        "generation", source, bool(result.get("ok", context.get("ok"))),
        features=features, metrics=metrics, defects=defects,
        seed=context.get("seed", spec.get("seed")),
        fingerprint=fingerprint,
        prompt_hash=(context.get("prompt_hash") or spec.get("spec_hash")
                     or hash_prompt(context.get("prompt"))),
        state_dir=state_dir)


def observe_use(tool, result=None, arguments=None, elapsed_s=None,
                state_dir=None, source="agent", defects=None):
    result = result if isinstance(result, dict) else {}
    arguments = arguments if isinstance(arguments, dict) else {}
    spec = result.get("spec") if isinstance(result.get("spec"), dict) else {}
    error = result.get("error")
    code = error.get("code") if isinstance(error, dict) else None
    state_name = result.get("state")
    cache = ("hit" if result.get("hit") or state_name == "go_cache_hit"
             else "miss" if tool == "shadowx_search"
             or state_name == "awaiting_generation" else None)
    features = {
        "tool": tool,
        "style": arguments.get("style") or spec.get("style"),
        "subject": arguments.get("subject"),
        "location": spec.get("location"),
        "action": spec.get("action"),
        "cache": cache,
        "provider": result.get("provider") or arguments.get("provider"),
        "level": result.get("level") or arguments.get("level"),
        # skill lu/alimenté : nom/catégorie seulement, jamais le contenu
        "skill": (arguments.get("name") or arguments.get("category")
                  if tool in ("shadowx_skills", "shadowx_feed_skill")
                  else None),
        "outcome": code or state_name or ("ok" if result.get("ok")
                                          else "failed"),
    }
    return observe(
        "use", source, bool(result.get("ok")), features=features,
        metrics={"elapsed_s": elapsed_s},
        defects=([code] if code else []) + list(defects or []),
        seed=arguments.get("seed"),
        prompt_hash=hash_prompt(arguments.get("prompt")
                                or arguments.get("text")
                                or arguments.get("query")),
        state_dir=state_dir)


def observe_feedback(artifact_hash, verdict, defects=None, features=None,
                     state_dir=None):
    verdict_slug = _slug(verdict)
    positive = verdict_slug in ("positive", "accepted", "go", "like")
    return observe(
        "feedback", "verdict", positive, features=features,
        defects=defects, verdict=verdict_slug,
        fingerprint=artifact_hash, state_dir=state_dir)


def backfill_existing(root=ROOT, state_dir=None):
    """Apprend des générations déjà fabriquées, sans double comptage."""
    root = Path(root)
    learned = duplicates = 0
    doc_reg = root / "data" / "documentaire-registry.json"
    if doc_reg.exists():
        try:
            registry = json.loads(doc_reg.read_text(encoding="utf-8"))
        except ValueError:
            registry = {}
        for key, entry in registry.items() if isinstance(registry, dict) else []:
            parts = str(key).split("|")
            result = {"ok": True, "subject": parts[0] if parts else None,
                      "duration": float(parts[2]) if len(parts) > 2 else None,
                      "format": parts[3] if len(parts) > 3 else "paysage",
                      "sha256": entry.get("sha256")}
            out = observe_generation(
                "documentaire-autonome", result,
                {"seed": int(parts[1]) if len(parts) > 1 and
                 parts[1].lstrip("-").isdigit() else None},
                state_dir=state_dir)
            learned += bool(out.get("learned"))
            duplicates += bool(out.get("duplicate"))
    video_reg = root / "data" / "new-video-registry.json"
    if video_reg.exists():
        try:
            entries = json.loads(video_reg.read_text(
                encoding="utf-8")).get("entries", {})
        except ValueError:
            entries = {}
        for entry in entries.values() if isinstance(entries, dict) else []:
            result = {"ok": True, "sha256": entry.get("sha256"),
                      "spec": {"location": entry.get("location"),
                               "action": entry.get("action"),
                               "seed": entry.get("seed")}}
            out = observe_generation("new-video", result, {},
                                     state_dir=state_dir)
            learned += bool(out.get("learned"))
            duplicates += bool(out.get("duplicate"))
    feed = root / "data" / "v5-feed.json"
    if feed.exists():
        try:
            entries = json.loads(feed.read_text(
                encoding="utf-8")).get("entries", {})
        except ValueError:
            entries = {}
        for entry in entries.values() if isinstance(entries, dict) else []:
            entry_status = entry.get("status")
            out = observe(
                "generation", entry.get("source") or "feed",
                True if entry_status == "go" else
                None if entry_status == "pending_qc" else False,
                features={"provider": entry.get("source"),
                          "outcome": entry_status},
                metrics={"duration_s": (entry.get("probe") or {}).get(
                    "duration_s"), "bytes": entry.get("bytes")},
                defects=[] if entry_status in ("go", "pending_qc")
                else ["qc_no_go"],
                fingerprint=entry.get("sha256"), state_dir=state_dir)
            learned += bool(out.get("learned"))
            duplicates += bool(out.get("duplicate"))
    return {"ok": True, "learned": learned, "duplicates": duplicates,
            **status(state_dir=state_dir)}


def status(state_dir=None):
    with _locked(state_dir) as directory:
        state = _load(directory / "auto-apprentissage.json")
    top_features = {}
    for dimension, values in state["by_feature"].items():
        ranked = sorted(
            ({"value": v, **s} for v, s in values.items()),
            key=lambda x: (-x["attempts"], x["value"]))[:5]
        if ranked:
            top_features[dimension] = ranked
    return {
        "ok": True, "engine": ENGINE,
        "total_events": state["total_events"],
        "generations": state["generations"], "uses": state["uses"],
        "feedback": state["feedback"],
        "successes": state["successes"], "failures": state["failures"],
        "pending_or_neutral": state["total_events"] -
        state["successes"] - state["failures"],
        "success_rate": round(state["successes"] / max(
            1, state["successes"] + state["failures"]), 3),
        "lessons": list(state["lessons"].values()),
        "lessons_count": len(state["lessons"]),
        "defects": state["defects"],
        "top_features": top_features,
        "recipes_known": len(state["recipes"]),
        "needs": _needs(state),
        "last_event": state["last_event"],
        "updated_at": state["updated_at"],
        "paid": False, "published": False,
        "note": "chaque génération/utilisation met à jour scores, "
                "leçons et prochain seed; aucun prompt brut stocké",
    }


def doctor(state_dir=None):
    st = status(state_dir=state_dir)
    return {"ok": True, "engine": ENGINE, "active": True,
            "learns_each_generation": True, "learns_each_use": True,
            "total_events": st["total_events"],
            "generations": st["generations"], "uses": st["uses"],
            "lessons_count": st["lessons_count"],
            "paid": False, "published": False}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("status")
    sub.add_parser("doctor")
    sub.add_parser("backfill")
    r = sub.add_parser("recommend")
    r.add_argument("--subject")
    r.add_argument("--seed", type=int)
    f = sub.add_parser("feedback")
    f.add_argument("artifact_hash")
    f.add_argument("verdict", choices=["positive", "negative", "go", "no-go"])
    f.add_argument("--defect", action="append", default=[])
    args = ap.parse_args(argv)
    if args.cmd == "status":
        out = status()
    elif args.cmd == "doctor":
        out = doctor()
    elif args.cmd == "backfill":
        out = backfill_existing()
    elif args.cmd == "recommend":
        out = recommend(
            {"subject": args.subject},
            candidates={"subject": ["egypte", "ocean", "espace",
                                    "montagne", "maroc"],
                        "format": ["paysage", "vertical"],
                        "image": ["pictural", "locale"],
                        "voix": ["aucune", "locale"]},
            seed=args.seed)
    else:
        out = observe_feedback(args.artifact_hash, args.verdict,
                               defects=args.defect)
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0 if out.get("ok") else 1


if __name__ == "__main__":
    sys.exit(main())
