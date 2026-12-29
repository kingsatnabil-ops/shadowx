#!/usr/bin/env python3
"""ShadowX — règlement de chaque problème cache/génération.

Problèmes constatés (27-28 déc. 2026, job plage/combat ChatGPT) et
correctifs appliqués ici, un par un :

P1 force_new contournait le cache en aveugle : même quand le cache
   pouvait servir tout de suite, l'appelant ne voyait que l'attente.
   -> double voie : lookup cache en lecture seule TOUJOURS fait ;
      l'alternative cache est retournée étiquetée L0 (jamais vendue
      comme nouvelle), le job L3 neuf continue en parallèle.
P2 awaiting_generation = impasse éternelle : aucun fournisseur
   automatique (pas de GPU, pas d'API vidéo), aucun délai, aucun
   statut final. -> sonde fournisseur honnête + deadline ; sweep()
   bascule les jobs périmés en blocked_provider_unavailable avec
   alternative cache attachée et next_action explicite. Jamais de
   faux MP4, jamais d'ETA inventée.
P3 statut opaque pour les agents (ChatGPT ne pouvait pas confirmer).
   -> job_status() structuré : état, âge, fournisseur, eta=null+
      raison, next_action, fallback.
P4 feed pending_qc coincé : chemins relatifs faux (fichiers
   introuvables au chemin enregistré), aucune promotion.
   -> repair_feed_paths() retrouve les fichiers, vérifie SHA-256 +
      ffprobe ; promotion servable seulement si preuves QC présentes,
      sinon quarantaine motivée.
P5 accumulation de jobs doublons/périmés sans tri.
   -> sweep() compte, déduplique par spec, rapporte.

Aucune dépense, aucune publication, montage != génération.
"""
import hashlib
import json
import os
import shutil
import subprocess
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
JOBS_STORE = ROOT / "data" / "pipeline-jobs.json"
FEED_STORE = ROOT / "data" / "v5-feed.json"
DEADLINE_S = 900  # 15 min : au-delà, awaiting = bloqué, pas "en cours"
SEARCH_ROOTS = [ROOT, ROOT.parents[2] / "music-channel"]


def _now():
    return datetime.now(timezone.utc)


def _parse(ts):
    try:
        return datetime.fromisoformat(str(ts).replace("Z", "+00:00"))
    except (ValueError, TypeError):
        return None


def provider_probe(env=None):
    """Fournisseur de génération réellement disponible, ou rien.

    Présence d'une clé = nom seulement, jamais la valeur. Pas de GPU
    et pas de clé API vidéo => aucun rendu automatique possible :
    le dire tout de suite au lieu d'attendre pour toujours.
    """
    env = os.environ if env is None else env
    keys = [k for k in ("GEMINI_API_KEY", "GOOGLE_API_KEY",
                        "REPLICATE_API_TOKEN", "FAL_KEY")
            if env.get(k)]
    gpu = shutil.which("nvidia-smi") is not None
    available = bool(keys) or gpu
    # claude-max : routes réelles distinguées, jeton jamais lu.
    kaggle_token = (Path.home() / ".kaggle" / "kaggle.json").is_file()
    return {"available": available, "api_keys_present": keys,
            "gpu": gpu,
            "routes": {
                "cache_l0": True,
                "local_humain_2d_immediat": True,
                "kaggle_wan_photoreal": kaggle_token,
                "flow_gemini_heros": "manuel gratuit, crédits du compte",
                "api_video": bool(keys)},
            "kaggle_token_present": kaggle_token,
            "reason": None if available else
            "pas de rendu photoréaliste automatique (aucun GPU/clé "
            "API vidéo, jeton Kaggle "
            + ("présent" if kaggle_token else "absent")
            + ") ; nouvelle vidéo humain 2D locale immédiate, ou "
            "L3 gratuit Kaggle/Flow puis ingest"}


def cache_alternative(spec, index_path=None):
    """P1 : alternative cache immédiate, étiquetée honnêtement."""
    from shadowx_gemini_realism import lookup, CACHE_INDEX
    found = lookup(spec, index_path=index_path or CACHE_INDEX)
    if not found["hit"]:
        return None
    return {"level": "L0", "clip": found["entry"]["clip"],
            "cache_key": found["key"], "cost_generation": 0,
            "note": "clip cache exact, servi tout de suite ; "
                    "ce n'est pas une nouvelle génération"}


def job_status(job, now=None, probe=None):
    """P3 : statut structuré et honnête pour les agents."""
    now = now or _now()
    probe = probe or provider_probe()
    created = _parse(job.get("created_at"))
    age = int((now - created).total_seconds()) if created else None
    status = job.get("status")
    stale = (status == "awaiting_generation" and age is not None
             and age > DEADLINE_S)
    if status == "go":
        nxt = "clip prêt (cache ou ingéré), QC puis publication "
        nxt += "seulement sur feu vert"
    elif stale or status == "blocked_provider_unavailable":
        nxt = ("servir l'alternative cache si présente, sinon "
               "générer manuellement gratuit (Gemini/Flow) avec "
               "brief.prompt puis ingest_pipeline")
    elif status == "awaiting_generation":
        nxt = ("générer avec brief.prompt (Gemini/Flow gratuit) "
               "puis ingest_pipeline ; aucun rendu automatique")
    else:
        nxt = job.get("next") or "voir le job"
    return {"id": job.get("id"), "status": status, "stale": stale,
            "age_s": age, "level": job.get("level"),
            "provider_available": probe["available"],
            "provider_reason": probe["reason"],
            "eta_s": None,
            "eta_reason": "aucun fournisseur automatique : pas "
                          "d'ETA honnête possible"
                          if not probe["available"] else None,
            "fallback_cache": job.get("cache_alternative"),
            "next_action": nxt,
            "published": bool(job.get("published"))}


def sweep(store_path=JOBS_STORE, now=None, probe=None, apply=True):
    """P2+P5 : jobs périmés -> bloqués motivés + fallback cache ;
    doublons de spec comptés. Idempotent."""
    now = now or _now()
    probe = probe or provider_probe()
    store_path = Path(store_path)
    store = json.loads(store_path.read_text(encoding="utf-8")) \
        if store_path.exists() else {"jobs": {}}
    jobs = store.get("jobs", {})
    changed, seen_specs, dupes = [], {}, []
    for job in jobs.values():
        sig = json.dumps(job.get("spec") or {}, sort_keys=True,
                         ensure_ascii=False)
        if sig in seen_specs and job.get("status") != "go":
            dupes.append({"id": job.get("id"),
                          "duplicate_of": seen_specs[sig]})
        else:
            seen_specs.setdefault(sig, job.get("id"))
        st = job_status(job, now=now, probe=probe)
        if st["stale"]:
            job["status"] = "blocked_provider_unavailable"
            job["blocked_at"] = now.isoformat()
            job["blocked_reason"] = probe["reason"] or \
                "deadline dépassée sans rendu"
            if not job.get("cache_alternative") and job.get("spec"):
                try:
                    job["cache_alternative"] = cache_alternative(
                        job["spec"])
                except Exception:
                    job["cache_alternative"] = None
            job["next"] = st["next_action"]
            changed.append(job.get("id"))
    if apply and changed:
        tmp = store_path.with_suffix(".tmp")
        tmp.write_text(json.dumps(store, ensure_ascii=False,
                                  indent=1), encoding="utf-8")
        tmp.replace(store_path)
    from collections import Counter
    return {"jobs": len(jobs),
            "counts": dict(Counter(j.get("status")
                                   for j in jobs.values())),
            "blocked_now": changed, "duplicates": dupes,
            "provider": probe}


def _find_file(rel):
    p = Path(rel)
    if p.is_absolute() and p.exists():
        return p
    for root in SEARCH_ROOTS:
        cand = root / rel
        if cand.exists():
            return cand
        hits = list(root.rglob(p.name)) if root.exists() else []
        for h in hits:
            if str(h).endswith(rel):
                return h
    return None


def _ffprobe(path):
    try:
        out = subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries",
             "format=duration:stream=codec_type,width,height",
             "-of", "json", str(path)],
            capture_output=True, text=True, timeout=30)
        d = json.loads(out.stdout)
        v = next((s for s in d.get("streams", [])
                  if s.get("codec_type") == "video"), {})
        return {"duration_s": float(d["format"]["duration"]),
                "width": v.get("width"), "height": v.get("height")}
    except Exception:
        return None


def repair_and_promote_feed(feed_path=FEED_STORE, apply=True):
    """P4 : répare les chemins, vérifie hash+ffprobe, promeut
    seulement avec preuves QC ; sinon quarantaine motivée."""
    feed_path = Path(feed_path)
    feed = json.loads(feed_path.read_text(encoding="utf-8"))
    entries = feed.get("entries", {})
    hashes, promoted, quarantined, repaired = {}, [], [], []
    for e in entries.values():
        if e.get("status") not in ("pending_qc", "quarantine"):
            continue
        found = _find_file(e.get("path", ""))
        if not found:
            e.update(status="quarantine", servable=False,
                     quarantine_reason="fichier introuvable")
            quarantined.append(e["id"])
            continue
        if str(found) != e.get("path"):
            e["path_repaired_from"] = e.get("path")
            e["path"] = str(found)
            repaired.append(e["id"])
        digest = hashlib.sha256(found.read_bytes()).hexdigest()
        if e.get("sha256") and digest != e["sha256"]:
            e.update(status="quarantine", servable=False,
                     quarantine_reason="sha256 différent du feed")
            quarantined.append(e["id"])
            continue
        if digest in hashes:
            e.update(status="quarantine", servable=False,
                     quarantine_reason=f"doublon de {hashes[digest]}")
            quarantined.append(e["id"])
            continue
        hashes[digest] = e["id"]
        probe = _ffprobe(found)
        if not probe or not probe["duration_s"]:
            e.update(status="quarantine", servable=False,
                     quarantine_reason="ffprobe illisible")
            quarantined.append(e["id"])
            continue
        e["probe"] = probe
        # Preuves QC : verdict GO déjà enregistré (ex. QC Vol.14
        # frames relues) ou champ qc_go explicite. Sans preuve,
        # pas de promotion aveugle.
        if e.get("qc_go") is True or e.get("qc_verdict") == "GO":
            e.update(status="go", servable=True,
                     promoted_at=_now().isoformat(),
                     next="servable depuis le cache")
            promoted.append(e["id"])
        else:
            e["next"] = ("fichier vérifié (hash+ffprobe) ; reste "
                         "QC frames/logique puis qc_go=true")
    if apply:
        tmp = feed_path.with_suffix(".tmp")
        tmp.write_text(json.dumps(feed, ensure_ascii=False,
                                  indent=1), encoding="utf-8")
        tmp.replace(feed_path)
    from collections import Counter
    return {"entries": len(entries),
            "counts": dict(Counter(e.get("status")
                                   for e in entries.values())),
            "repaired_paths": repaired, "promoted": promoted,
            "quarantined": quarantined,
            "servable": sum(1 for e in entries.values()
                            if e.get("servable"))}


if __name__ == "__main__":
    import sys
    cmd = sys.argv[1] if len(sys.argv) > 1 else "all"
    out = {}
    if cmd in ("all", "sweep"):
        out["sweep"] = sweep()
    if cmd in ("all", "feed"):
        out["feed"] = repair_and_promote_feed()
    if cmd == "status":
        store = json.loads(JOBS_STORE.read_text(encoding="utf-8"))
        out["jobs"] = [job_status(j)
                       for j in store.get("jobs", {}).values()]
    print(json.dumps(out, ensure_ascii=False, indent=1))
