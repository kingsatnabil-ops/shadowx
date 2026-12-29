#!/usr/bin/env python3
"""ShadowX CacheX — le cycle complet de l'idée de Nabil (29 déc. 2026).

« Calculé une fois, réutilisé par tous, jamais recopié, jamais monté
en douce. » Les briques existaient (index, récolte Gemini, feed v5,
partage, droits, auto-apprentissage, fournisseurs gratuits) mais pas
le chaînon qui les relie en UN cycle vérifiable. Ce module l'ajoute,
sans remplacer ni casser les anciens outils :

1. REGISTRE UNIFIÉ adressé par contenu (SHA-256) : clips, images,
   audio, recettes/prompts, templates, skills, structures partagées.
   Même contenu = même entrée (déduplication), provenance, parents,
   éléments de scène, QC, droits, consentement, révocation.
2. SYNCHRONISATION des sources existantes (index 140 templates /
   123 clips, récoltes Gemini, feed v5, bibliothèque commune, skills)
   sans promouvoir quoi que ce soit : un prompt n'est pas un clip,
   un clip sans droits attestés n'est pas partageable, une récolte
   pending_qc n'est jamais servie.
3. DÉCISION L0-L3 explicable pour chaque demande : hit exact
   servable = L0 (0 génération), proche servable = L1/L2 étiqueté
   montage/recomposition, recette connue = génération guidée,
   sinon routes gratuites ordonnées (local pictural/image/voix,
   Gemini/Flow, Kaggle Wan) avec bloqueur exact. Jamais de payant.
4. CYCLE COMPLET : résultat généré -> enregistrement -> QC +
   droits + consentement -> servable privé / partageable commun /
   quarantaine -> réutilisation comptée (générations et quota
   évités) -> feedback -> auto-apprentissage. Révocation par le
   contributeur : réutilisations futures bloquées.
5. BUNDLE COMMUN anonymisé exportable/importable : structure et
   recette seulement par défaut (jamais les pixels d'un client),
   manifeste SHA-256, licence shadowx-common-v1, scan anti-fuite ;
   à l'import, tout repart en quarantaine locale (QC + droits à
   revoir) — un bundle ne rend jamais un asset servable tout seul.

Garde-fous inchangés : montage != génération, droits inconnus =
quarantaine, partage seulement avec consentement + droits + QC GO,
aucun secret stocké (contributeur = pseudonyme hashé), paid=false,
rien publié. Bibliothèque standard uniquement, aucun réseau.
"""
import argparse
import hashlib
import json
import os
import re
import sys
import unicodedata
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

VERSION = "cachex-1"
DATA = ROOT / "data" / "cachex"
REGISTRY = DATA / "registry.json"
EVENTS = DATA / "events.jsonl"
LICENSE = "shadowx-common-v1"

KINDS = {"clip", "image", "audio", "recipe", "template", "skill",
         "character", "voice", "documentary", "structure"}
RIGHTS_OK = {"approved", "owned", "licensed"}
RIGHTS_ALL = RIGHTS_OK | {"unknown", "blocked", "quarantined",
                          "private_unattested"}
QC_ALL = {"GO", "NO-GO", "pending"}
PRIVATE_KEYS = {"brand", "price", "old_price", "promo", "photo",
                "logo", "phone", "whatsapp", "email", "url",
                "subtitle", "user_id", "contributor_raw", "path"}

# Synonymes FR/EN/AR pour la recherche : la demande de Nabil et le
# prompt stocké ne partagent pas toujours les mêmes mots.
SYNONYMS = {
    "sous-marin": ["underwater", "recif", "corail", "coral", "reef",
                   "tortue", "turtle", "poissons", "fish", "ocean",
                   "mer", "sea"],
    "egypte": ["egypt", "pyramide", "pyramid", "nil", "nile",
               "pharaon", "chantier"],
    "chantier": ["construction", "ouvriers", "workers", "bloc",
                 "traineau", "rampe"],
    "plage": ["beach", "sable", "sand", "mer", "sea"],
    "ville": ["city", "rue", "street", "urbain"],
    "souk": ["marche", "market", "medina"],
    "voiture": ["car", "conduite", "driving", "pilote", "driver"],
    "femme": ["woman", "fille", "girl"],
    "homme": ["man", "garcon", "boy"],
    "enfant": ["child", "kid", "bebe", "baby"],
    "singe": ["monkey", "qardouch"],
    "nuit": ["night", "nocturne", "etoiles"],
    "aube": ["dawn", "sunrise", "matin"],
    "coucher": ["sunset", "crepuscule"],
    "produit": ["product", "boutique", "ecommerce", "vente"],
    "documentaire": ["documentary", "chapitre", "narration"],
}
STOP = {"le", "la", "les", "un", "une", "des", "de", "du", "au",
        "aux", "et", "en", "dans", "sur", "avec", "pour", "par",
        "qui", "que", "est", "the", "a", "an", "of", "in", "on",
        "with", "for", "and", "video", "clip", "scene", "plan"}


class CacheXError(Exception):
    def __init__(self, code, message):
        super().__init__(message)
        self.code, self.message = code, message


def _now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _load(path, default):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except Exception:
        return default


def _atomic(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    tmp.replace(path)


@contextmanager
def _locked(state_dir):
    """Verrou fichier simple (serveur web threadé : pas d'écriture
    concurrente du registre)."""
    state_dir = Path(state_dir)
    state_dir.mkdir(parents=True, exist_ok=True)
    lock = state_dir / ".cachex.lock"
    fd = None
    for _ in range(200):
        try:
            fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            break
        except FileExistsError:
            import time
            time.sleep(0.05)
    if fd is None:
        raise CacheXError("busy", "registre CacheX occupé, réessaie")
    try:
        yield
    finally:
        os.close(fd)
        try:
            lock.unlink()
        except FileNotFoundError:
            pass


def _paths(state_dir=None):
    base = Path(state_dir) if state_dir else DATA
    return base, base / "registry.json", base / "events.jsonl"


def _empty():
    return {"schema": VERSION, "assets": {}, "counters": {
        "registered": 0, "duplicates": 0, "reuses": 0,
        "generations_avoided": 0, "quota_clips_avoided": 0,
        "feedback": 0, "revocations": 0},
        "updated_at": None, "paid": False, "published": False}


def _event(events_path, event):
    events_path.parent.mkdir(parents=True, exist_ok=True)
    with events_path.open("a", encoding="utf-8") as f:
        f.write(json.dumps({"at": _now(), **event},
                           ensure_ascii=False) + "\n")


def pseudonym(user_id):
    if not user_id:
        return None
    return "u-" + hashlib.sha256(
        ("shadowx:" + str(user_id)).encode()).hexdigest()[:8]


def _norm(text):
    text = unicodedata.normalize("NFKD", str(text or "").lower())
    text = "".join(c for c in text if not unicodedata.combining(c))
    return text


def tokens(text, expand=True):
    raw = re.findall(r"[a-z0-9\u0600-\u06ff][a-z0-9\u0600-\u06ff-]*",
                     _norm(text))
    out = []
    for tok in raw:
        tok = tok.strip("-")
        if len(tok) < 3 or tok in STOP:
            continue
        out.append(tok)
        if not expand:
            continue
        for key, syns in SYNONYMS.items():
            if tok == key or tok in syns:
                out.append(key)
                out.extend(syns)
    return sorted(set(out))


def _sha_bytes(data):
    return hashlib.sha256(data).hexdigest()


def _canonical(obj):
    return json.dumps(obj, ensure_ascii=False, sort_keys=True,
                      separators=(",", ":")).encode()


def _status(asset):
    """Statut calculé depuis les faits, jamais déclaré."""
    if asset.get("revoked_at"):
        return "revoked"
    rights = (asset.get("rights") or {}).get("status", "unknown")
    qc = (asset.get("qc") or {}).get("verdict", "pending")
    if rights == "blocked":
        return "blocked_rights"
    if asset["kind"] in ("recipe", "template", "structure", "skill"):
        if qc == "NO-GO":
            return "quarantine"
        if asset["kind"] == "structure" and rights not in RIGHTS_OK:
            return "pending_qc"  # commune consentie, droits non approuvés
        return "recipe_ready"
    if qc == "NO-GO":
        return "quarantine"
    if qc != "GO":
        return "pending_qc"
    if rights in RIGHTS_OK:
        return "servable"
    if rights == "private_unattested" and asset.get("private_go"):
        return "servable_private"
    return "pending_rights"


def _refresh(asset):
    asset["status"] = _status(asset)
    asset["servable_private"] = asset["status"] in (
        "servable", "servable_private")
    asset["reusable_recipe"] = asset["status"] == "recipe_ready"
    consent = (asset.get("consent") or {}).get("share") is True
    rights = (asset.get("rights") or {}).get("status")
    asset["shareable_common"] = bool(
        asset["status"] == "servable" and consent
        and rights in RIGHTS_OK and not asset.get("revoked_at"))
    return asset


def _public(asset, include_path=False):
    out = {k: v for k, v in asset.items()
           if k not in ("path", "contributor_raw")}
    if include_path:
        out["path"] = asset.get("path")
    return out


# ------------------------------------------------------------------
# Enregistrement : le point d'entrée unique du cycle
# ------------------------------------------------------------------
def _merge_existing(existing, qc_verdict, qc_measures, qc_defects,
                    rights_status, rights_basis, consent_share,
                    contributor, prompt):
    existing["sightings"] = existing.get("sightings", 1) + 1
    existing["updated_at"] = _now()
    # Fusion prudente : on n'améliore que sur preuve, on ne
    # dégrade jamais QC GO / droits OK / consentement donné.
    if qc_verdict == "GO":
        existing["qc"] = {"verdict": "GO",
                          "measures": qc_measures or
                          existing["qc"].get("measures"),
                          "defects": qc_defects or []}
    elif qc_verdict == "NO-GO" and \
            existing["qc"].get("verdict") != "GO":
        existing["qc"]["verdict"] = "NO-GO"
        existing["qc"]["defects"] = qc_defects or []
    if rights_status in RIGHTS_OK:
        existing["rights"] = {"status": rights_status,
                              "basis": rights_basis}
    if consent_share:
        existing["consent"] = {
            "share": True,
            "contributor": pseudonym(contributor) or
            (existing.get("consent") or {}).get("contributor")}
    if prompt and not existing.get("prompt"):
        existing["prompt"] = prompt
    return _refresh(existing)


def _new_asset(asset_id, sha, size, file_path, kind, recipe, title,
               prompt, elements, tags, format, duration_s, source,
               provider, level_origin, parents, qc_verdict,
               qc_measures, qc_defects, rights_status, rights_basis,
               consent_share, contributor, private_go):
    rel = None
    if file_path is not None:
        try:
            rel = str(file_path.resolve().relative_to(ROOT))
        except Exception:
            rel = str(file_path)
    asset = {
        "id": asset_id, "sha256": sha, "kind": kind,
        "title": title or (file_path.name if file_path else kind),
        "prompt": prompt or "", "elements": elements or {},
        "tags": sorted(set(tags or [])),
        "tokens": tokens(" ".join(
            [title or "", prompt or "", " ".join(tags or []),
             json.dumps(elements or {}, ensure_ascii=False)]),
            expand=False),
        "format": format, "duration_s": duration_s,
        "source": source, "provider": provider,
        "level_origin": level_origin, "parents": parents or [],
        "recipe": recipe, "path": rel, "bytes": size,
        "qc": {"verdict": qc_verdict, "measures": qc_measures,
               "defects": qc_defects or []},
        "rights": {"status": rights_status, "basis": rights_basis},
        "consent": {"share": consent_share is True,
                    "contributor": pseudonym(contributor)},
        "private_go": private_go is True,
        "uses": 0, "reuses": 0, "sightings": 1, "revoked_at": None,
        "created_at": _now(), "updated_at": _now(),
        "paid": False, "published": False}
    return _refresh(asset)


_ACTIVE_BATCHES = {}


def _begin_batch(state_dir=None):
    """Lot d'enregistrements en mémoire, une seule écriture atomique
    à la fin (sync de ~400 assets sans O(n^2) disque)."""
    base, reg_path, events_path = _paths(state_dir)
    lock = _locked(base)
    lock.__enter__()
    batch = {"base": base, "reg_path": reg_path,
             "events_path": events_path,
             "reg": _load(reg_path, _empty()), "events": [],
             "lock": lock}
    _ACTIVE_BATCHES[str(base)] = batch
    return batch


def _end_batch(batch):
    try:
        batch["reg"]["updated_at"] = _now()
        _atomic(batch["reg_path"], batch["reg"])
        for event in batch["events"]:
            _event(batch["events_path"], event)
    finally:
        _ACTIVE_BATCHES.pop(str(batch["base"]), None)
        batch["lock"].__exit__(None, None, None)


def register(kind="clip", path=None, recipe=None, title="",
             prompt="", elements=None, tags=None, format=None,
             duration_s=None, source="manuel", provider=None,
             level_origin=None, parents=None, qc_verdict="pending",
             qc_measures=None, qc_defects=None, rights_status="unknown",
             rights_basis="", consent_share=False, contributor=None,
             private_go=False, state_dir=None, learn=True):
    """Enregistrer un résultat (fichier ou recette) dans CacheX.

    Déduplication SHA-256 : même contenu = même entrée, les
    métadonnées prouvées se fusionnent sans jamais dégrader un
    verdict QC GO ni des droits approuvés. Le statut est calculé :
    servable seulement si QC GO + droits OK (ou GO privé historique
    explicitement marqué, jamais partageable)."""
    if kind not in KINDS:
        raise CacheXError("invalid_kind", f"kind inconnu: {kind}")
    if rights_status not in RIGHTS_ALL:
        raise CacheXError("invalid_rights",
                          f"rights_status inconnu: {rights_status}")
    if qc_verdict not in QC_ALL:
        raise CacheXError("invalid_qc", f"qc_verdict: {qc_verdict}")
    file_path = None
    if path:
        file_path = Path(path)
        if not file_path.is_file():
            raise CacheXError("file_absent", f"fichier absent: {path}")
        data = file_path.read_bytes()
        sha, size = _sha_bytes(data), len(data)
    elif recipe is not None:
        if not isinstance(recipe, dict) or not recipe:
            raise CacheXError("invalid_recipe", "recette dict requise")
        sha, size = _sha_bytes(_canonical(recipe)), None
    else:
        raise CacheXError("invalid_input", "path ou recipe requis")
    base, reg_path, events_path = _paths(state_dir)
    asset_id = "cx-" + sha[:16]

    def _apply(reg, events):
        existing = reg["assets"].get(asset_id)
        if existing:
            _merge_existing(existing, qc_verdict, qc_measures,
                            qc_defects, rights_status, rights_basis,
                            consent_share, contributor, prompt)
            reg["counters"]["duplicates"] += 1
            events.append({"event": "duplicate", "asset": asset_id,
                           "status": existing["status"]})
            return {"ok": True, "duplicate": True,
                    "asset": _public(existing, include_path=True),
                    "paid": False, "published": False}
        asset = _new_asset(
            asset_id, sha, size, file_path, kind, recipe, title,
            prompt, elements, tags, format, duration_s, source,
            provider, level_origin, parents, qc_verdict, qc_measures,
            qc_defects, rights_status, rights_basis, consent_share,
            contributor, private_go)
        reg["assets"][asset_id] = asset
        reg["counters"]["registered"] += 1
        events.append({"event": "registered", "asset": asset_id,
                       "kind": kind, "status": asset["status"],
                       "source": source})
        return {"ok": True, "duplicate": False,
                "asset": _public(asset, include_path=True),
                "paid": False, "published": False}

    batch = _ACTIVE_BATCHES.get(str(base))
    if batch is not None:
        result = _apply(batch["reg"], batch["events"])
    else:
        with _locked(base):
            reg = _load(reg_path, _empty())
            events = []
            result = _apply(reg, events)
            reg["updated_at"] = _now()
            _atomic(reg_path, reg)
            for event in events:
                _event(events_path, event)
    if learn:
        result["auto_apprentissage"] = _learn(
            "register", result, {"kind": kind, "source": source,
                                 "provider": provider,
                                 "status": result["asset"]["status"]},
            state_dir)
    return result

def _learn(action, result, features, state_dir=None):
    try:
        import shadowx_auto_apprentissage as apprentissage
        learn_dir = None
        if state_dir and Path(state_dir) != DATA:
            learn_dir = Path(state_dir) / "auto-apprentissage"
        ok = bool(result.get("ok")) and \
            result.get("asset", {}).get("status") not in (
                "quarantine", "blocked_rights", "revoked")
        return apprentissage.observe(
            "use", "cachex", ok,
            features={"tool": "cachex_" + action, **{
                k: v for k, v in features.items() if v}},
            metrics={}, defects=[] if ok else ["cachex_not_servable"],
            state_dir=learn_dir)
    except Exception as exc:  # rapporté, jamais masqué
        return {"ok": False, "learned": False, "error": str(exc)}


# ------------------------------------------------------------------
# Synchronisation des sources existantes (lecture, zéro promotion)
# ------------------------------------------------------------------
def sync_existing(state_dir=None, root=ROOT):
    """Importer l'existant dans le registre unifié, idempotent.

    Aucune promotion : templates = recettes, clips index sans QC ni
    droits = pending, récoltes = leur statut réel, feed v5 GO =
    servable privé non partageable, skills actifs = connaissance
    réutilisable, bibliothèque commune = structures déjà partagées."""
    root = Path(root)
    before = status(state_dir=state_dir)["assets"]
    added = {"templates": 0, "clips": 0, "harvest": 0, "feed": 0,
             "skills": 0, "common": 0}
    batch = _begin_batch(state_dir)
    try:
        _sync_loops(root, added, state_dir)
    finally:
        _end_batch(batch)
    after = status(state_dir=state_dir)
    return {"ok": True, "added": added, "assets_before": before,
            "assets_after": after["assets"],
            "by_status": after["by_status"],
            "note": "synchronisation sans promotion : pending reste "
                    "pending, privé reste non partageable",
            "paid": False, "published": False}


def _sync_loops(root, added, state_dir):
    idx = _load(root / "data/index.json", {})
    for t in idx.get("templates", []):
        recipe = {"template_id": t.get("id"),
                  "prompt_fr": t.get("prompt_fr"),
                  "keywords": t.get("keywords"),
                  "overlay_slots": t.get("overlay_slots"),
                  "status_source": t.get("status")}
        r = register(kind="template", recipe=recipe,
                     title=t.get("title_fr") or t.get("id") or "",
                     prompt=t.get("prompt_fr") or "",
                     tags=(t.get("keywords") or []) +
                     [t.get("category") or ""],
                     format=t.get("format"),
                     duration_s=t.get("duration_s"),
                     source="index-templates",
                     qc_verdict="GO" if t.get("status") in (
                         "mp4_reel_extrait_exemple",
                         "mp4_reel_exemple_personnalise") else "pending",
                     state_dir=state_dir, learn=False)
        added["templates"] += 0 if r["duplicate"] else 1
    for c in idx.get("clips", []):
        # Pas de relecture des pixels : le SHA de l'index fait foi,
        # QC/droits non attestés dans l'index = pending, jamais servi.
        recipe = {"clip_file": c.get("file"), "sha256": c.get("sha256"),
                  "template_id": c.get("template_id")}
        r = register(kind="clip", recipe=recipe,
                     title=c.get("file") or "clip",
                     tags=[str(v) for v in (c.get("tags") or {}).values()
                           if v],
                     duration_s=c.get("duration_s"),
                     source=c.get("source") or "index-clips",
                     state_dir=state_dir, learn=False)
        added["clips"] += 0 if r["duplicate"] else 1
    harvest = _load(root / "data/gemini-harvest.json", {})
    for e in (harvest.get("entries") or {}).values():
        r = register(kind="clip",
                     recipe={"harvest_id": e.get("id"),
                             "sha256": e.get("sha256")},
                     title=e.get("id") or "harvest",
                     prompt=e.get("prompt") or "",
                     elements=e.get("elements_observes") or
                     e.get("elements") or {},
                     duration_s=e.get("duration_s"),
                     source=e.get("source") or "gemini-harvest",
                     provider="gemini/flow",
                     qc_verdict=("NO-GO" if (e.get("qc") or {}).get(
                         "verdict") == "NO-GO" else "pending"),
                     qc_defects=[str(x) for x in
                                 ((e.get("qc") or {}).get("raisons")
                                  or [])][:5],
                     state_dir=state_dir, learn=False)
        added["harvest"] += 0 if r["duplicate"] else 1
    feed = _load(root / "data/v5-feed.json", {})
    for e in (feed.get("entries") or {}).values():
        go = e.get("status") == "go" and e.get("servable") is True
        r = register(kind="clip",
                     recipe={"feed_id": e.get("id"),
                             "sha256": e.get("sha256")},
                     title=e.get("title") or e.get("id") or "feed",
                     source=e.get("source") or "v5-feed",
                     qc_verdict="GO" if go else "pending",
                     rights_status="private_unattested" if go
                     else "unknown",
                     rights_basis=("QC GO historique, droits non "
                                   "attestés : privé seulement"
                                   if go else ""),
                     private_go=go,
                     state_dir=state_dir, learn=False)
        added["feed"] += 0 if r["duplicate"] else 1
    skills_idx = _load(root / "data/agent-skills/index.json", {})
    for s in skills_idx.get("skills", []):
        if s.get("status") not in (None, "active"):
            continue
        r = register(kind="skill",
                     recipe={"skill": s.get("name"),
                             "sha256": s.get("sha256")},
                     title=s.get("title") or s.get("name") or "",
                     prompt=s.get("description") or "",
                     tags=s.get("tags") or [],
                     source=s.get("source") or "agent-skills",
                     qc_verdict="GO", rights_status="licensed",
                     rights_basis="skill texte du registre ShadowX",
                     state_dir=state_dir, learn=False)
        added["skills"] += 0 if r["duplicate"] else 1
    common = _load(root / "data/common-library.json", {})
    for e in common.get("entries", []):
        r = register(kind="structure",
                     recipe={"shared_id": e.get("shared_id"),
                             "prompt_fr": e.get("prompt_fr")},
                     title=e.get("title_fr") or "",
                     prompt=e.get("prompt_fr") or "",
                     tags=e.get("keywords") or [],
                     format=e.get("format"),
                     duration_s=e.get("duration_s"),
                     source="common-library", qc_verdict="GO",
                     rights_status="licensed",
                     rights_basis=LICENSE, consent_share=True,
                     contributor=e.get("contributor"),
                     state_dir=state_dir, learn=False)
        added["common"] += 0 if r["duplicate"] else 1
    # Commune en attente (30 structures consenties, droits non
    # approuvés) : importées pending, jamais servies/partageables.
    pending = _load(root / "data/common-library.pending.json", {})
    for e in pending.get("entries", []):
        r = register(kind="structure",
                     recipe={"shared_id": e.get("shared_id"),
                             "structure": e.get("structure"),
                             "pending_common": True},
                     title=e.get("title_fr") or "",
                     prompt=e.get("prompt_fr") or "",
                     tags=e.get("keywords") or [],
                     format=e.get("format"),
                     duration_s=e.get("duration_s"),
                     source="common-library-pending",
                     qc_verdict="pending", rights_status="unknown",
                     rights_basis="consenti, droits non approuvés",
                     consent_share=True,
                     contributor=e.get("contributor"),
                     state_dir=state_dir, learn=False)
        added["common"] += 0 if r["duplicate"] else 1


# ------------------------------------------------------------------
# Recherche + décision L0-L3
# ------------------------------------------------------------------
def _score(asset, query_tokens, fmt=None, duration_s=None):
    # Tokens asset bruts (sans expansion) : sinon un clip "mer"
    # matcherait tortue/corail/poissons par synonymes interposés.
    asset_tokens = set(tokens(" ".join(
        [asset.get("title") or "", asset.get("prompt") or "",
         " ".join(asset.get("tags") or []),
         json.dumps(asset.get("elements") or {},
                    ensure_ascii=False)]), expand=False))
    common = sorted(asset_tokens & set(query_tokens))
    if not common:
        return 0, []
    score = len(common) * 10
    # Bonus éléments de scène couverts (personnage/décor/action…)
    elements = asset.get("elements") or {}
    covered = [axis for axis, words in elements.items()
               if set(tokens(" ".join(words))) & set(query_tokens)]
    score += len(covered) * 5
    if fmt and asset.get("format") == fmt:
        score += 5
    if duration_s and asset.get("duration_s"):
        if abs(float(asset["duration_s"]) - float(duration_s)) <= 2:
            score += 3
    if asset.get("servable_private"):
        score += 20
    elif asset.get("reusable_recipe"):
        score += 8
    score += min(asset.get("reuses", 0), 10)
    return score, common


def search(query, limit=8, format=None, duration_s=None,
           state_dir=None, include_pending=False):
    base, reg_path, _ = _paths(state_dir)
    reg = _load(reg_path, _empty())
    qt = tokens(query)
    results, pending = [], []
    for asset in reg["assets"].values():
        _refresh(asset)
        score, common = _score(asset, qt, format, duration_s)
        if score <= 0:
            continue
        item = {"id": asset["id"], "kind": asset["kind"],
                "title": asset["title"], "status": asset["status"],
                "servable_private": asset["servable_private"],
                "shareable_common": asset["shareable_common"],
                "reusable_recipe": asset["reusable_recipe"],
                "score": score, "matched": common,
                "source": asset["source"],
                "reuses": asset.get("reuses", 0)}
        if asset["servable_private"] or asset["reusable_recipe"]:
            results.append(item)
        else:
            pending.append(item)
    results.sort(key=lambda x: -x["score"])
    pending.sort(key=lambda x: -x["score"])
    out = {"ok": True, "query": query, "results": results[:limit],
           "pending_not_served": pending[:limit],
           "note": "pending/quarantaine jamais servis, listés pour "
                   "transparence seulement",
           "paid": False, "published": False}
    if not include_pending:
        out["pending_count"] = len(pending)
    return out


def _provider_routes(photoreal=False, dialogue=False):
    kaggle_token = (Path.home() / ".kaggle/access_token").is_file() or \
        (Path.home() / ".kaggle/kaggle.json").is_file()
    routes = []
    if not photoreal:
        routes.append({
            "provider": "local-pictural", "cost": 0,
            "delai": "immédiat CPU",
            "qualite": "animation picturale étiquetée, nouvelles "
                       "images/personnes, anti-répétition dHash",
            "bloqueur": None})
        routes.append({
            "provider": "local-image-voix", "cost": 0,
            "delai": "~9 min/image CPU + animation",
            "qualite": "image DreamShaper LCM animée + voix Piper FR, "
                       "pas un clip natif",
            "bloqueur": None})
    routes.append({
        "provider": "gemini-flow", "cost": 0,
        "delai": "quota gratuit du compte, ~1-3 min/clip",
        "qualite": "meilleur photoréalisme gratuit, mouvement natif",
        "bloqueur": "quota vidéo du compte à vérifier ; génération "
                    "dans le compte de Nabil, puis ingest CacheX"})
    routes.append({
        "provider": "kaggle-wan", "cost": 0,
        "delai": "batch GPU gratuit, segments ~5 s muets 480p",
        "qualite": "photoréaliste 480p possible, visage à décrire "
                   "explicitement",
        "bloqueur": None if kaggle_token else
                    "jeton Kaggle absent (dépôt par Nabil via voie "
                    "sécurisée, jamais en chat)"})
    if dialogue:
        routes.append({
            "provider": "dialogue-lipsync", "cost": 0,
            "delai": "selon fournisseur",
            "qualite": "nouvelle réplique = L3 seulement",
            "bloqueur": "bouche visible sans lip-sync mesuré "
                        "(LSE-C>=6, LSE-D<=8 ou offset<=40ms) = NO-GO"})
    return routes


def plan(request, photoreal=False, force_new=False, format=None,
         duration_s=None, dialogue=False, new_face=False,
         state_dir=None):
    """Décision CacheX pour une demande, avant tout calcul.

    L0 hit exact servable, L1 variante proche servable, L2
    recomposition étiquetée, recette guidée, ou L3 génération
    gratuite routée. force_new : le cache est montré en alternative
    mais jamais servi à la place du neuf demandé."""
    found = search(request, limit=8, format=format,
                   duration_s=duration_s, state_dir=state_dir)
    servable = [r for r in found["results"]
                if r["servable_private"] and r["kind"] == "clip"]
    recipes = [r for r in found["results"] if r["reusable_recipe"]]
    skills = [r for r in found["results"]
              if r["kind"] == "skill" and r["score"] >= 25
              and len(r["matched"]) >= 2][:3]
    logic = None
    try:
        import shadowx_raisonnement as raisonnement
        era = "egypte_ancienne" if any(
            w in _norm(request) for w in
            ("egypte ancienne", "ancient egypt", "pharaon")) else None
        logic = raisonnement.evaluate_scene(
            {"prompt": request}, era=era)
    except Exception as exc:
        logic = {"verdict": "unknown", "error": str(exc)}
    base = {"ok": True, "request": request, "photoreal": photoreal,
            "force_new": force_new, "skills_a_appliquer": skills,
            "pending_not_served": found["pending_not_served"][:3],
            "logic": logic, "paid": False, "published": False}
    # Anciens clips : extraire les atomes puis modifier selon le
    # besoin, avant toute génération. L1/L2 local étiqueté montage,
    # sémantique (personnage/décor/action/dialogue) = brief L3.
    norm_req = _norm(request)
    if not force_new and any(w in norm_req for w in (
            "extraire", "extraction", "atomes", "ancien clip",
            "anciens clips", "ancienne video", "anciennes videos",
            "modifier le clip", "modifie le clip",
            "a partir du clip", "reutiliser le clip")):
        try:
            from shadowx_extract_modify import plan_modification
            mod_plan = plan_modification(request)
        except Exception as exc:
            mod_plan = {"level": "L1", "error": str(exc)}
        candidates = [r for r in found["results"]
                      if r["kind"] == "clip"][:3]
        return {**base, "decision": "extract_modify",
                "level": mod_plan.get("level", "L1"),
                "label": "extraire les atomes d'un ancien clip puis "
                         "modifier selon le besoin (L1/L2 local "
                         "étiqueté, L3 si sémantique)",
                "modification_plan": mod_plan,
                "candidates_servables": candidates,
                "candidates_pending_reference_seulement":
                    found["pending_not_served"][:3],
                "generation_cost": 0 if mod_plan.get("level")
                    != "L3" else None,
                "next": "shadowx_cachex action=extract sur le clip "
                        "source (consent=true), puis action=modify "
                        "avec le besoin ; droits hérités, pending "
                        "tant que QC humain + droits non réunis"}
    if servable and not force_new and not new_face and not dialogue:
        best = servable[0]
        level = "L0" if best["score"] >= 60 else "L1"
        return {**base, "decision": "reuse", "level": level,
                "label": "cache exact, 0 génération" if level == "L0"
                         else "variante cache proche, étiquetée "
                              "montage si recadrée",
                "asset": best, "generation_cost": 0,
                "next": "servir/réutiliser puis record_reuse ; "
                        "feedback après verdict"}
    if recipes and not force_new:
        return {**base, "decision": "recipe_guided_generation",
                "level": "L3" if photoreal or new_face or dialogue
                         else "local",
                "label": "recette CacheX connue, pixels nouveaux à "
                         "fabriquer (la recette n'est pas un clip)",
                "recipe": recipes[0],
                "alternative_cache": servable[0] if servable else None,
                "routes": _provider_routes(photoreal, dialogue),
                "next": "générer via la première route libre, puis "
                        "register + QC + droits + consentement"}
    return {**base, "decision": "generate_new",
            "level": "L3" if photoreal or new_face or dialogue
                     else "local",
            "label": "aucun hit servable : nouvelles images "
                     "obligatoires, jamais les anciennes répétées",
            "alternative_cache": servable[0] if servable else None,
            "routes": _provider_routes(photoreal, dialogue),
            "qc_gates": ["nouveauté dHash >= 12/64 entre chapitres",
                         "logique scène (pilote/gens/logo/anachronisme)",
                         "droits attestés ou quarantaine",
                         "lip-sync mesuré si bouche visible",
                         "sous-titres = voix mot pour mot",
                         "verdict humain avant partage commun"],
            "next": "générer via la première route libre, puis "
                    "register + QC + droits + consentement"}


# ------------------------------------------------------------------
# Réutilisation, feedback, révocation : la boucle qui fait grandir
# ------------------------------------------------------------------
def record_reuse(asset_id, user_id=None, state_dir=None):
    base, reg_path, events_path = _paths(state_dir)
    with _locked(base):
        reg = _load(reg_path, _empty())
        asset = reg["assets"].get(asset_id)
        if not asset:
            raise CacheXError("asset_absent", asset_id)
        _refresh(asset)
        if not (asset["servable_private"] or
                asset["reusable_recipe"]):
            raise CacheXError(
                "not_servable",
                f"{asset_id} statut {asset['status']} : jamais servi")
        asset["uses"] = asset.get("uses", 0) + 1
        asset["reuses"] = asset.get("reuses", 0) + 1
        asset["updated_at"] = _now()
        reg["counters"]["reuses"] += 1
        avoided = 1 if asset["kind"] == "clip" else 0
        reg["counters"]["generations_avoided"] += avoided
        reg["counters"]["quota_clips_avoided"] += avoided
        reg["updated_at"] = _now()
        _atomic(reg_path, reg)
        _event(events_path, {"event": "reuse", "asset": asset_id,
                             "by": pseudonym(user_id),
                             "generations_avoided": avoided})
        out = {"ok": True, "asset": _public(asset),
               "generations_avoided_total":
                   reg["counters"]["generations_avoided"],
               "generation_cost": 0, "paid": False,
               "published": False}
    out["auto_apprentissage"] = _learn(
        "reuse", out, {"kind": asset["kind"], "cache": "hit"},
        state_dir)
    return out


def feedback(asset_id, verdict, defects=None, state_dir=None):
    """Verdict humain : GO promeut seulement si droits OK, NO-GO
    met en quarantaine et devient leçon auto-apprentissage."""
    if verdict not in ("positive", "negative", "GO", "NO-GO"):
        raise CacheXError("invalid_verdict", str(verdict))
    positive = verdict in ("positive", "GO")
    base, reg_path, events_path = _paths(state_dir)
    with _locked(base):
        reg = _load(reg_path, _empty())
        asset = reg["assets"].get(asset_id)
        if not asset:
            raise CacheXError("asset_absent", asset_id)
        if positive:
            asset["qc"] = {"verdict": "GO",
                           "measures": asset["qc"].get("measures"),
                           "defects": []}
        else:
            asset["qc"] = {"verdict": "NO-GO",
                           "measures": asset["qc"].get("measures"),
                           "defects": defects or ["verdict_humain"]}
        asset["updated_at"] = _now()
        _refresh(asset)
        reg["counters"]["feedback"] += 1
        reg["updated_at"] = _now()
        _atomic(reg_path, reg)
        _event(events_path, {"event": "feedback", "asset": asset_id,
                             "verdict": verdict,
                             "status": asset["status"]})
        out = {"ok": True, "asset": _public(asset),
               "note": "GO + droits inconnus = pending_rights, "
                       "pas servable" if positive and
                       asset["status"] == "pending_rights" else
                       "statut recalculé depuis les faits",
               "paid": False, "published": False}
    try:
        import shadowx_auto_apprentissage as apprentissage
        learn_dir = None
        if state_dir and Path(state_dir) != DATA:
            learn_dir = Path(state_dir) / "auto-apprentissage"
        out["auto_apprentissage"] = apprentissage.observe_feedback(
            asset["sha256"], "positive" if positive else "negative",
            defects=defects or [], state_dir=learn_dir)
    except Exception as exc:
        out["auto_apprentissage"] = {"ok": False, "learned": False,
                                     "error": str(exc)}
    return out


def revoke(asset_id, user_id, state_dir=None):
    base, reg_path, events_path = _paths(state_dir)
    with _locked(base):
        reg = _load(reg_path, _empty())
        asset = reg["assets"].get(asset_id)
        if not asset:
            raise CacheXError("asset_absent", asset_id)
        owner = (asset.get("consent") or {}).get("contributor")
        if not owner or owner != pseudonym(user_id):
            raise CacheXError("not_owner",
                              "seul le contributeur peut révoquer")
        asset["revoked_at"] = _now()
        _refresh(asset)
        reg["counters"]["revocations"] += 1
        reg["updated_at"] = _now()
        _atomic(reg_path, reg)
        _event(events_path, {"event": "revoked", "asset": asset_id})
        return {"ok": True, "asset": _public(asset),
                "note": "réutilisations futures bloquées ; exports "
                        "déjà livrés inchangés",
                "paid": False, "published": False}


# ------------------------------------------------------------------
# Bundle commun : partager la structure, jamais le produit d'autrui
# ------------------------------------------------------------------
def _scrubbed_recipe(asset):
    recipe = asset.get("recipe") or {}
    clean = {}
    for key, value in recipe.items():
        if key in PRIVATE_KEYS:
            continue
        if isinstance(value, str):
            try:
                from shadowx_share import scrub
                value = scrub(value)
            except Exception:
                value = re.sub(r"[\w.+-]+@[\w-]+\.[\w.]+",
                               "[e-mail]", value)
                value = re.sub(r"https?://\S+", "[lien]", value)
        clean[key] = value
    return clean


def export_bundle(out_path, state_dir=None):
    """Exporter les assets partageables en bundle anonymisé.

    Structure/recette seulement : aucun chemin, aucun pixel client,
    aucun champ privé. Manifeste SHA-256 du contenu canonique."""
    base, reg_path, events_path = _paths(state_dir)
    reg = _load(reg_path, _empty())
    entries = []
    for asset in reg["assets"].values():
        _refresh(asset)
        if not asset["shareable_common"]:
            continue
        entries.append({
            "id": asset["id"], "sha256": asset["sha256"],
            "kind": asset["kind"], "title": asset["title"],
            "prompt": asset["prompt"], "elements": asset["elements"],
            "tags": asset["tags"], "format": asset["format"],
            "duration_s": asset["duration_s"],
            "recipe": _scrubbed_recipe(asset),
            "contributor": (asset.get("consent") or {}).get(
                "contributor"),
            "license": LICENSE, "asset": "structure_only"})
    bundle = {"schema": "cachex-bundle-1", "license": LICENSE,
              "exported_at": _now(), "entries": entries,
              "entries_count": len(entries),
              "note": "structure/recette seulement, aucun pixel "
                      "client ; import = quarantaine locale",
              "paid": False, "published": False}
    bundle["manifest_sha256"] = _sha_bytes(_canonical(
        {"entries": entries, "license": LICENSE}))
    blob = json.dumps(bundle, ensure_ascii=False)
    for key in PRIVATE_KEYS:
        if f'"{key}"' in blob:
            raise CacheXError("private_leak",
                              f"champ privé {key} dans le bundle")
    _atomic(Path(out_path), bundle)
    _event(events_path, {"event": "bundle_exported",
                         "entries": len(entries)})
    return {"ok": True, "path": str(out_path),
            "entries": len(entries),
            "manifest_sha256": bundle["manifest_sha256"],
            "paid": False, "published": False}


def import_bundle(bundle_path, state_dir=None):
    """Importer un bundle : vérification manifeste + anti-fuite,
    puis quarantaine locale. Rien ne devient servable par import."""
    bundle = _load(Path(bundle_path), None)
    if not isinstance(bundle, dict) or \
            bundle.get("schema") != "cachex-bundle-1":
        raise CacheXError("invalid_bundle", "schéma cachex-bundle-1 "
                                            "requis")
    entries = bundle.get("entries") or []
    expected = _sha_bytes(_canonical(
        {"entries": entries, "license": bundle.get("license")}))
    if bundle.get("manifest_sha256") != expected:
        raise CacheXError("manifest_mismatch",
                          "manifeste SHA-256 invalide, import refusé")
    imported = duplicates = 0
    for e in entries:
        blob = json.dumps(e, ensure_ascii=False)
        if any(f'"{k}"' in blob for k in PRIVATE_KEYS):
            raise CacheXError("private_leak",
                              "champ privé dans une entrée importée")
        r = register(kind=e.get("kind") if e.get("kind") in KINDS
                     else "structure",
                     recipe={"imported": e.get("id"),
                             "recipe": e.get("recipe") or {},
                             "sha256": e.get("sha256")},
                     title=e.get("title") or "",
                     prompt=e.get("prompt") or "",
                     elements=e.get("elements") or {},
                     tags=e.get("tags") or [],
                     format=e.get("format"),
                     duration_s=e.get("duration_s"),
                     source="bundle-import",
                     qc_verdict="pending", rights_status="unknown",
                     rights_basis="import bundle : revue locale "
                                  "requise",
                     state_dir=state_dir, learn=False)
        imported += 0 if r["duplicate"] else 1
        duplicates += 1 if r["duplicate"] else 0
    return {"ok": True, "imported": imported,
            "duplicates": duplicates,
            "status": "pending_qc (quarantaine locale)",
            "paid": False, "published": False}


# ------------------------------------------------------------------
# État / doctor / besoins
# ------------------------------------------------------------------
def status(state_dir=None):
    base, reg_path, _ = _paths(state_dir)
    reg = _load(reg_path, _empty())
    by_status, by_kind, by_source = {}, {}, {}
    servable = shareable = recipes = 0
    axes = {}
    for asset in reg["assets"].values():
        _refresh(asset)
        by_status[asset["status"]] = by_status.get(
            asset["status"], 0) + 1
        by_kind[asset["kind"]] = by_kind.get(asset["kind"], 0) + 1
        by_source[asset["source"]] = by_source.get(
            asset["source"], 0) + 1
        servable += 1 if asset["servable_private"] else 0
        shareable += 1 if asset["shareable_common"] else 0
        recipes += 1 if asset["reusable_recipe"] else 0
        for axis in (asset.get("elements") or {}):
            axes[axis] = axes.get(axis, 0) + 1
    needs = []
    if by_status.get("pending_rights"):
        needs.append({"need": "attester les droits des clips GO",
                      "count": by_status["pending_rights"],
                      "gain": "deviennent servables/partageables"})
    if by_status.get("pending_qc"):
        needs.append({"need": "QC des clips en attente",
                      "count": by_status["pending_qc"],
                      "gain": "GO = cache servable, NO-GO = leçon"})
    if shareable == 0:
        needs.append({"need": "premier partage commun consenti",
                      "count": 0,
                      "gain": "la boucle A->B démarre"})
    return {"ok": True, "version": VERSION,
            "assets": len(reg["assets"]),
            "by_status": by_status, "by_kind": by_kind,
            "by_source": by_source,
            "servable_private": servable,
            "shareable_common": shareable,
            "reusable_recipes": recipes,
            "extraction_assets": by_source.get(
                "extraction-modification", 0),
            "axes_covered": axes,
            "counters": reg["counters"], "needs": needs,
            "principle": "calculé une fois, réutilisé par tous, "
                         "jamais recopié, jamais monté en douce",
            "paid": False, "published": False}


def _extract_modify_ok():
    try:
        from shadowx_extract_modify import status as em_status
        return em_status()["ok"] is True
    except Exception:
        return False


def doctor(state_dir=None):
    st = status(state_dir=state_dir)
    checks = {
        "registre_lisible": True,
        "paid_false": st["paid"] is False,
        "rien_publie": st["published"] is False,
        "partageable_sans_consentement": 0,
        "servable_en_quarantaine": 0,
        "extraction_modification": _extract_modify_ok(),
    }
    base, reg_path, _ = _paths(state_dir)
    reg = _load(reg_path, _empty())
    for asset in reg["assets"].values():
        _refresh(asset)
        if asset["shareable_common"] and not (
                (asset.get("consent") or {}).get("share") is True):
            checks["partageable_sans_consentement"] += 1
        if asset["servable_private"] and asset["status"] in (
                "quarantine", "pending_qc", "pending_rights",
                "blocked_rights", "revoked"):
            checks["servable_en_quarantaine"] += 1
    ok = checks["partageable_sans_consentement"] == 0 and \
        checks["servable_en_quarantaine"] == 0 and \
        checks["extraction_modification"] is True
    return {"ok": ok, "verdict": "GO" if ok else "NO-GO",
            "checks": checks, "status": st}


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="ShadowX CacheX — cycle complet")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("status")
    sub.add_parser("doctor")
    sub.add_parser("sync")
    p = sub.add_parser("plan"); p.add_argument("request")
    p.add_argument("--photoreal", action="store_true")
    p.add_argument("--force-new", action="store_true")
    p.add_argument("--format"); p.add_argument("--duration",
                                               type=float)
    p.add_argument("--dialogue", action="store_true")
    s = sub.add_parser("search"); s.add_argument("query")
    r = sub.add_parser("register"); r.add_argument("path")
    r.add_argument("--kind", default="clip")
    r.add_argument("--title", default="")
    r.add_argument("--prompt", default="")
    r.add_argument("--source", default="manuel")
    r.add_argument("--qc", default="pending",
                   choices=sorted(QC_ALL))
    r.add_argument("--rights", default="unknown",
                   choices=sorted(RIGHTS_ALL))
    r.add_argument("--rights-basis", default="")
    r.add_argument("--consent-share", action="store_true")
    r.add_argument("--contributor")
    u = sub.add_parser("reuse"); u.add_argument("asset_id")
    u.add_argument("--user")
    f = sub.add_parser("feedback"); f.add_argument("asset_id")
    f.add_argument("verdict",
                   choices=["positive", "negative", "GO", "NO-GO"])
    f.add_argument("--defect", action="append", default=[])
    v = sub.add_parser("revoke"); v.add_argument("asset_id")
    v.add_argument("--user", required=True)
    e = sub.add_parser("export-bundle"); e.add_argument("out")
    i = sub.add_parser("import-bundle"); i.add_argument("bundle")
    a = ap.parse_args(argv)
    try:
        if a.cmd == "status":
            out = status()
        elif a.cmd == "doctor":
            out = doctor()
        elif a.cmd == "sync":
            out = sync_existing()
        elif a.cmd == "plan":
            out = plan(a.request, photoreal=a.photoreal,
                       force_new=a.force_new, format=a.format,
                       duration_s=a.duration, dialogue=a.dialogue)
        elif a.cmd == "search":
            out = search(a.query)
        elif a.cmd == "register":
            out = register(kind=a.kind, path=a.path, title=a.title,
                           prompt=a.prompt, source=a.source,
                           qc_verdict=a.qc, rights_status=a.rights,
                           rights_basis=a.rights_basis,
                           consent_share=a.consent_share,
                           contributor=a.contributor)
        elif a.cmd == "reuse":
            out = record_reuse(a.asset_id, user_id=a.user)
        elif a.cmd == "feedback":
            out = feedback(a.asset_id, a.verdict, defects=a.defect)
        elif a.cmd == "revoke":
            out = revoke(a.asset_id, a.user)
        elif a.cmd == "export-bundle":
            out = export_bundle(a.out)
        else:
            out = import_bundle(a.bundle)
    except CacheXError as exc:
        out = {"ok": False,
               "error": {"code": exc.code, "message": exc.message}}
    print(json.dumps(out, ensure_ascii=False, indent=1))
    return 0 if out.get("ok") else 1


if __name__ == "__main__":
    sys.exit(main())
