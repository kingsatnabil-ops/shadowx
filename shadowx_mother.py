#!/usr/bin/env python3
"""ShadowX — fichier mère / index central local (21 déc. 2026).

Où se rassemble le cache ?
- Le FICHIER MÈRE est `data/mother-index.json` : un seul index central local
  qui rassemble clés canoniques, templates, droits, statistiques et
  pointeurs vers les clips. Il ne contient pas les vidéos elles-mêmes.
- Les CLIPS restent distribués là où ils sont (dossier clips/ local,
  demain d'autres nœuds) : l'index ne garde que des pointeurs
  adressés par contenu (SHA-256 + nœud + chemin local).
- Le PARTAGE se fait par `data/mother-index.shared.json` : index
  anonymisé, uniquement les structures déjà consenties (bibliothèque
  commune), sans marque/prix/photo/chemin/contact. Tout le monde peut
  le synchroniser et profiter de la puissance de réutilisation.
- Un MISS (demande absente du cache) se génère une fois par la route
  gratuite existante (Gemini/Flow solde, Wan gratuit, montage local),
  puis `register-generation` enrichit le fichier mère : la demande
  suivante identique devient un HIT à coût GPU 0.

Puissance honnête : pas un GPU possédé. La puissance = calcul évité
par réutilisation (hit rate mesuré), qui grandit à chaque génération
ingérée et à chaque index partagé synchronisé.

Commandes: build, stats, lookup, register-generation, share, verify, demo
Rien publié, 0 dépense.
"""
import argparse, hashlib, json, os, re, shutil, sys, tempfile, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
# Local autonome: data/ à côté, clips/ au parent. Pack GitHub: src/ + data/ racine.
DATA = HERE.parent / "data" if HERE.name == "src" else HERE / "data"
CACHE = HERE.parent if HERE.name == "src" else HERE.parent  # racine des pointeurs clips/
MOTHER = DATA / "mother-index.json"      # LE fichier mère central local
SHARED = DATA / "mother-index.shared.json"
EVENTS = DATA / "mother-events.jsonl"
SCHEMA = "shadowx-mother-v1"
MODEL_VERSION = "shadowx-mother-2026-12-21"

try:  # réutilise la clé canonique v2 quand elle est à côté
    from shadowx_v2 import canonical_key, norm
except Exception:  # copie autonome (pack GitHub, src/)
    import unicodedata
    def norm(s):
        s = unicodedata.normalize("NFKD", str(s or "").lower())
        s = "".join(c for c in s if not unicodedata.combining(c))
        return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9 ]", " ", s)).strip()
    def canonical_key(op, inputs, params=None, model="shadowx-v2-2026-12-21"):
        payload = {"op": op, "inputs": {k: norm(v) for k, v in sorted(inputs.items())},
                   "params": params or {}, "model": model}
        raw = json.dumps(payload, sort_keys=True, ensure_ascii=False).encode()
        return hashlib.sha256(raw).hexdigest(), payload

def sha256_file(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()

def node_id():
    """Pseudonyme de nœud stable, jamais le nom réel de la machine."""
    raw = os.environ.get("SHADOWX_NODE", "local")
    return "node-" + hashlib.sha256(raw.encode()).hexdigest()[:8]

def load_json(p, default):
    p = Path(p)
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else default

def save_atomic(obj, p):
    p = Path(p); p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(p.suffix + ".tmp")
    tmp.write_text(json.dumps(obj, ensure_ascii=False, indent=2, sort_keys=True), encoding="utf-8")
    os.replace(tmp, p)

def event(kind, detail, path=EVENTS):
    rec = {"ts": time.time(), "event": kind, "detail": detail}
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    return rec

def template_key(t):
    """Clé canonique d'une structure : même structure = même clé, dédup."""
    structure = t.get("prompt_canonical") or " ".join(
        [t.get("title_fr", ""), t.get("category", ""),
         " ".join(t.get("keywords", [])), t.get("parent_template") or ""])
    key, _ = canonical_key("template", {"structure": structure},
                           {"format": t.get("format", "9:16"),
                            "duration_s": t.get("duration_s")},
                           model=MODEL_VERSION)
    return key

def rights_by_sha():
    cat = load_json(DATA / "rights-catalog.json", {"assets": {}})
    out = {}
    for aid, a in cat.get("assets", {}).items():
        rec = a["rights_records"][-1] if a.get("rights_records") else {}
        for v in a.get("versions", []):
            out[v["sha256"]] = {"asset_id": aid, "status": a.get("status", "quarantaine"),
                                "class": rec.get("class", "Bloque"),
                                "license": (rec.get("rights") or {}).get("license", "")}
    return out

def build(mother_path=MOTHER):
    """Rassemble index templates/clips + manifest + droits + commun + lookups
    dans le fichier mère unique. Lecture seule sur les sources."""
    idx = load_json(DATA / "index.json", {"templates": [], "clips": []})
    manifest = load_json(CACHE / "clips" / "manifest.json", {"clips": []})
    common = load_json(DATA / "common-library.json", {"entries": []})
    rights = rights_by_sha()
    common_by_template = {e["source_template"]: e for e in common.get("entries", [])}
    entries = {}
    for t in idx.get("templates", []):
        key = template_key(t)
        e = entries.setdefault(key, {
            "canonical_key": key, "template_ids": [], "title_fr": t.get("title_fr", ""),
            "category": t.get("category", ""), "format": t.get("format", "9:16"),
            "duration_s": t.get("duration_s"), "keywords": t.get("keywords", []),
            "overlay_slots": t.get("overlay_slots", ["logo", "texte", "prix"]),
            "statuses": [], "parent_templates": [], "clip_pointers": [],
            "rights": {"class": "Bloque", "status": "quarantaine",
                       "license": "", "note": "inconnu = bloqué tant que non revu"},
            "shared": None,
            "stats": {"uses": 0, "variants": 0, "dedup_hits": 0, "reuses": 0,
                      "last_used_at": None}})
        e["template_ids"].append(t["id"])
        if t.get("status") and t["status"] not in e["statuses"]:
            e["statuses"].append(t["status"])
        if t.get("parent_template") and t["parent_template"] not in e["parent_templates"]:
            e["parent_templates"].append(t["parent_template"])
        for k in set(t.get("keywords", [])) - set(e["keywords"]):
            e["keywords"].append(k)
        st = t.get("stats") or {}
        for f in ("uses", "variants", "dedup_hits"):
            e["stats"][f] += int(st.get(f, 0) or 0)
        if st.get("last_used_at"):
            e["stats"]["last_used_at"] = max(e["stats"]["last_used_at"] or "", st["last_used_at"])
        if t.get("sha256") in rights:
            e["rights"] = rights[t["sha256"]]
        c = common_by_template.get(t["id"])
        if c:
            e["shared"] = {"shared_id": c["shared_id"], "contributor": c.get("contributor"),
                           "license": c.get("license", "shadowx-common-v1"),
                           "asset": c.get("asset", "structure_only")}
            e["stats"]["reuses"] += int((c.get("stats") or {}).get("reuses", 0) or 0)
    # Templates du manifest clips (aperçus resto/ecom/immo + bijoux) absents
    # de l'index templates : ils entrent aussi au fichier mère.
    known_ids = {tid for e in entries.values() for tid in e["template_ids"]}
    for m in manifest.get("clips", []):
        if m.get("id") in known_ids:
            continue
        pseudo = {"id": m["id"], "title_fr": m.get("titre", m["id"]),
                  "category": norm(m.get("categorie", "clip")).replace(" ", "-"),
                  "format": "9:16", "duration_s": m.get("duree_s"),
                  "keywords": norm(m["id"] + " " + m.get("titre", "")).split(),
                  "status": "manifest_preview"}
        key = template_key(pseudo)
        e = entries.setdefault(key, {
            "canonical_key": key, "template_ids": [], "title_fr": pseudo["title_fr"],
            "category": pseudo["category"], "format": "9:16",
            "duration_s": pseudo["duration_s"], "keywords": pseudo["keywords"],
            "overlay_slots": ["logo", "texte", "prix"], "statuses": [],
            "parent_templates": [], "clip_pointers": [], "shared": None,
            "rights": {"class": "Bloque", "status": "quarantaine", "license": "",
                       "note": "inconnu = bloqué tant que non revu"},
            "stats": {"uses": 0, "variants": 0, "dedup_hits": 0, "reuses": 0,
                      "last_used_at": None}})
        e["template_ids"].append(m["id"]); e["statuses"].append("manifest_preview")
        if m.get("sha256") in rights:
            e["rights"] = rights[m["sha256"]]
    # Pointeurs clips distribués : index d'abord, manifest en complément.
    by_template = {}
    for key, e in entries.items():
        for tid in e["template_ids"]:
            by_template[tid] = e
    seen_sha = set()
    def add_pointer(e, file_rel, sha, nbytes, duration, template_id, source):
        if sha in seen_sha:
            return
        seen_sha.add(sha)
        e["clip_pointers"].append({
            "node": node_id(), "uri": file_rel, "sha256": sha,
            "bytes": nbytes, "duration_s": duration,
            "template_id": template_id, "source": source,
            "availability": "local"})
        if sha in rights and e["rights"]["class"] == "Bloque":
            e["rights"] = rights[sha]
    man_id_by_file = {Path(m.get("fichier", "")).name: m.get("id")
                      for m in manifest.get("clips", [])}
    for c in idx.get("clips", []):
        tid = c.get("template_id") or man_id_by_file.get(Path(c["file"]).name)
        e = by_template.get(tid)
        if e is None:  # clip sans template : entrée orpheline adressée par contenu
            key, _ = canonical_key("clip", {"sha256": c["sha256"]}, {}, model=MODEL_VERSION)
            e = entries.setdefault(key, {
                "canonical_key": key, "template_ids": [], "title_fr": Path(c["file"]).stem,
                "category": "clip", "format": "9:16", "duration_s": c.get("duration_s"),
                "keywords": [], "overlay_slots": ["logo", "texte", "prix"],
                "statuses": ["clip_orphelin"], "parent_templates": [],
                "clip_pointers": [], "shared": None,
                "rights": rights.get(c["sha256"], {"class": "Bloque", "status": "quarantaine",
                                                   "license": "", "note": "inconnu = bloqué"}),
                "stats": {"uses": 0, "variants": 0, "dedup_hits": 0, "reuses": 0,
                          "last_used_at": None}})
        add_pointer(e, c["file"], c["sha256"], c.get("bytes"), c.get("duration_s"),
                    tid, c.get("source", "index"))
    man_by_file = {Path(m.get("fichier", "")).name: m for m in manifest.get("clips", [])}
    for e in entries.values():
        for p in e["clip_pointers"]:
            m = man_by_file.get(Path(p["uri"]).name)
            if m:
                p["manifest_id"] = m.get("id"); p["verified"] = bool(m.get("verifie"))
    # Préserver les générations enregistrées via register-generation :
    # elles ne sont ni dans index.json ni dans le manifest, build ne doit
    # jamais effacer le cache enrichi par un miss.
    if Path(mother_path).exists():
        try:
            prev = load_json(mother_path, {"entries": []})
            for e in prev.get("entries", []):
                if "generation_miss_ingeree" in (e.get("statuses") or []) \
                        and e.get("canonical_key") not in entries:
                    entries[e["canonical_key"]] = e
        except Exception:
            pass
    prev_pending = {}
    if Path(mother_path).exists():
        try:
            prev_pending = {e["canonical_key"]: e.get("shared_pending")
                            for e in load_json(mother_path, {"entries": []}).get("entries", [])}
        except Exception:
            prev_pending = {}
    for e in entries.values():
        if e.get("shared") and not shareable(e.get("rights")):
            e["shared_pending"] = e["shared"]; e["shared"] = None
        elif not e.get("shared") and prev_pending.get(e["canonical_key"]):
            e["shared_pending"] = prev_pending[e["canonical_key"]]
    mother = {"schema": SCHEMA, "brand": "ShadowX", "engine": "CacheX",
              "role": "fichier mère : index central local, clips distribués par pointeurs",
              "node": node_id(), "built_at": time.time(),
              "entries": sorted(entries.values(), key=lambda e: e["canonical_key"]),
              "sources": {"templates_index": len(idx.get("templates", [])),
                          "clips_index": len(idx.get("clips", [])),
                          "manifest_clips": len(manifest.get("clips", [])),
                          "common_entries": len(common.get("entries", [])),
                          "rights_assets": len(load_json(DATA / "rights-catalog.json",
                                                          {"assets": {}}).get("assets", {}))}}
    mother["stats"] = compute_stats(mother)
    save_atomic(mother, mother_path)
    event("mother_build", {"entries": len(mother["entries"]),
                           "pointers": mother["stats"]["clip_pointers"]})
    return mother

def compute_stats(mother):
    entries = mother["entries"]
    pointers = [p for e in entries for p in e["clip_pointers"]]
    by_rights, by_status, by_category = {}, {}, {}
    for e in entries:
        by_rights[e["rights"]["class"]] = by_rights.get(e["rights"]["class"], 0) + 1
        by_status[e["rights"]["status"]] = by_status.get(e["rights"]["status"], 0) + 1
        by_category[e["category"]] = by_category.get(e["category"], 0) + 1
    lookups, demo_lookups = [], []
    lp = DATA / "lookups.jsonl"
    if lp.exists():
        for l in lp.read_text(encoding="utf-8").splitlines():
            if not l.strip():
                continue
            try:
                r = json.loads(l)
            except Exception:
                continue
            env = str(r.get("env") or "").lower()
            if env not in {"demo", "production"}:
                sess = str(r.get("session") or "")
                env = "demo" if sess in {"s0", "s1", "agent:agent-demo", "demo-analyse"} or sess.startswith("demo") else "production"
            (demo_lookups if env == "demo" else lookups).append(r)
    hits = sum(1 for r in lookups if r.get("hit"))
    sec = sum(r.get("seconds_saved", 0) for r in lookups if r.get("served"))
    total = sec + (len(lookups) - hits) * 60
    return {"entries": len(entries),
            "templates": sum(len(e["template_ids"]) for e in entries),
            "clip_pointers": len(pointers),
            "clip_bytes_pointed": sum(p.get("bytes") or 0 for p in pointers),
            "nodes": sorted({p["node"] for p in pointers}),
            "shared_entries": sum(1 for e in entries if e.get("shared")),
            "by_category": by_category, "rights_by_class": by_rights,
            "rights_by_status": by_status,
            "uses": sum(e["stats"]["uses"] for e in entries),
            "reuses": sum(e["stats"]["reuses"] for e in entries),
            "dedup_hits": sum(e["stats"]["dedup_hits"] for e in entries),
            "lookups": len(lookups), "lookup_hits": hits, "demo_lookups_excluded": len(demo_lookups),
            "hit_rate_pct": round(100 * hits / len(lookups), 1) if lookups else 0,
            "weighted_hit_pct": round(100 * sec / total, 1) if total else 0,
            "gpu_equivalent": "0 démontré sans hit réel mesuré ; 123 hits/jour ≈ 1× RTX 4090 évitée, jamais possédée"}

def shareable(rights):
    """Partage seulement après approbation droits (revue humaine) :
    statut approuve ET classe non bloquée. Quarantaine = jamais partagé."""
    return bool(rights) and rights.get("status") == "approuve" and rights.get("class") != "Bloque"

def load_mother(path=MOTHER):
    if not Path(path).exists():
        return build(path)
    return load_json(path, {"entries": []})

def lookup(query, mother=None):
    """Hit = structure déjà dans le fichier mère (coût GPU 0).
    Miss = à générer une fois, puis register-generation enrichit l'index."""
    mother = mother or load_mother()
    tokens = set(norm(query).split())
    best, best_score = None, 0
    for e in mother["entries"]:
        hay = set(norm(" ".join([e["title_fr"], e["category"],
                                 " ".join(e["keywords"]),
                                 " ".join(e["template_ids"])])).split())
        score = len(tokens & hay)
        if score > best_score:
            best, best_score = e, score
    key, _ = canonical_key("personalize", {"q": query})
    rights = (best or {}).get("rights") or {}
    servable = (rights.get("status") in ("approuve", "approved")
                and rights.get("class") != "Bloque")
    hit = (best is not None and servable
           and best_score >= max(1, (len(tokens) + 1) // 2))
    event("mother_lookup", {"hit": bool(hit), "score": best_score,
                            "key": key[:16],
                            "entry": best["canonical_key"][:16] if hit else None})
    return {"query": query, "hit": bool(hit), "score": best_score,
            "request_key": key,
            "entry": ({"canonical_key": best["canonical_key"],
                       "template_ids": best["template_ids"],
                       "title_fr": best["title_fr"], "category": best["category"],
                       "rights": best["rights"],
                       "clip_pointers": best["clip_pointers"]} if hit else None),
            "servable": bool(hit),
            "next": "personnaliser localement, coût GPU 0" if hit else
                    "MISS ou quarantaine droits : générer une fois "
                    "(route gratuite) puis register-generation + QC/droits"}

def register_generation(query, clip_path, title="", category="generation",
                        license_="own", share_consent=False, mother_path=MOTHER,
                        clips_dir=None):
    """Après un MISS généré : le nouveau clip entre au fichier mère.
    La demande suivante identique devient un hit. Droits: quarantaine,
    inconnu = bloqué ; partage seulement avec consentement explicite."""
    p = Path(clip_path)
    if not p.exists():
        raise SystemExit(f"REFUS fichier absent: {p}")
    sha = sha256_file(p)
    mother = load_mother(mother_path)
    for e in mother["entries"]:
        if any(ptr["sha256"] == sha for ptr in e["clip_pointers"]):
            cat_r = rights_by_sha().get(sha)
            if cat_r and shareable(cat_r):
                e["rights"] = cat_r
            if e.get("shared") and not shareable(e.get("rights")):
                e["shared_pending"] = e["shared"]; e["shared"] = None
            if share_consent and shareable(e.get("rights")) and not e.get("shared"):
                e["shared"] = {"shared_id": f"shared-mother-{sha[:8]}",
                               "contributor": "u-" + node_id().split("-")[-1],
                               "license": "shadowx-common-v1", "asset": "structure_only"}
                e["shared_pending"] = None
            e["stats"]["dedup_hits"] += 1
            mother["stats"] = compute_stats(mother); save_atomic(mother, mother_path)
            event("mother_register_dedup", {"sha256": sha[:16]})
            return {"dedup": True, "canonical_key": e["canonical_key"], "sha256": sha,
                    "shared": bool(e.get("shared")), "shared_pending": bool(e.get("shared_pending"))}
    clips_dir = Path(clips_dir) if clips_dir else CACHE / "clips"
    clips_dir.mkdir(parents=True, exist_ok=True)
    dest = clips_dir / f"var-mother-{sha[:8]}{p.suffix.lower() or '.mp4'}"
    if p.resolve() != dest.resolve() and not dest.exists():
        shutil.copyfile(p, dest)
    try:
        uri = str(dest.relative_to(CACHE))
    except ValueError:
        uri = dest.name
    key, _ = canonical_key("template", {"structure": query},
                           {"format": "9:16", "duration_s": None}, model=MODEL_VERSION)
    lic = norm(license_).replace(" ", "-")
    catalog_rights = rights_by_sha().get(sha)
    rights = (catalog_rights if catalog_rights and shareable(catalog_rights) else
              {"class": "Original", "status": "quarantaine", "license": lic,
               "note": "génération propre, revue avant approbation/partage"}
              if lic in {"own", "original", "interne", "consentement-ecrit"}
              else {"class": "Bloque", "status": "quarantaine", "license": lic,
                    "note": "licence à prouver, inconnu = bloqué"})
    entry = {"canonical_key": key, "template_ids": [f"mother-{sha[:8]}"],
             "title_fr": title or query, "category": category, "format": "9:16",
             "duration_s": None, "keywords": sorted(set(norm(query).split())),
             "overlay_slots": ["logo", "texte", "prix"],
             "statuses": ["generation_miss_ingeree"], "parent_templates": [],
             "clip_pointers": [{"node": node_id(), "uri": uri, "sha256": sha,
                                "bytes": dest.stat().st_size, "duration_s": None,
                                "template_id": f"mother-{sha[:8]}",
                                "source": "generation-miss", "availability": "local"}],
             "rights": rights,
             "shared": ({"shared_id": f"shared-mother-{sha[:8]}",
                         "contributor": "u-" + node_id().split("-")[-1],
                         "license": "shadowx-common-v1", "asset": "structure_only"}
                        if share_consent and shareable(rights) else None),
             "shared_pending": ({"shared_id": f"shared-mother-{sha[:8]}",
                                 "reason": "consentement reçu, partage après approbation droits seulement"}
                                if share_consent and not shareable(rights) else None),
             "stats": {"uses": 1, "variants": 0, "dedup_hits": 0, "reuses": 0,
                       "last_used_at": None}}
    mother["entries"] = [e for e in mother["entries"] if e["canonical_key"] != key] + [entry]
    mother["entries"].sort(key=lambda e: e["canonical_key"])
    mother["stats"] = compute_stats(mother)
    save_atomic(mother, mother_path)
    event("mother_register_generation", {"key": key[:16], "sha256": sha[:16],
                                         "shared": bool(entry["shared"])})
    return {"dedup": False, "canonical_key": key, "sha256": sha, "uri": uri,
            "shared": bool(entry["shared"]), "shared_pending": bool(entry["shared_pending"]),
            "entries": mother["stats"]["entries"],
            "note": "miss enrichi : prochaine demande identique = hit coût GPU 0"}

LEAK_PATTERNS = [r"[\w.+-]+@[\w-]+\.[\w.]+", r"https?://",
                 r"\+\d{2}[\s.]\d(?:[\s.]\d{2}){4}", r"/home/", r"clips/", r"\.mp4"]
BRAND_WORDS = {"hivernia", "leo", "lila", "bedroom", "shonen", "maboutique"}

def clean_text(s):
    words = [w for w in norm(s).split() if w not in BRAND_WORDS]
    return " ".join(words)

def share(mother=None, shared_path=SHARED):
    """Index partagé anonymisé : structures consenties seulement,
    pointeurs adressés par contenu (SHA), aucun chemin/marque/contact."""
    mother = mother or load_mother()
    out = []
    for e in mother["entries"]:
        if not e.get("shared") or not shareable(e.get("rights")):
            continue  # quarantaine/non approuvé : jamais dans l'index partagé
        out.append({"canonical_key": e["canonical_key"],
                    "shared_id": e["shared"]["shared_id"],
                    "contributor": e["shared"]["contributor"],
                    "license": e["shared"]["license"],
                    "category": e["category"], "format": e["format"],
                    "duration_s": e["duration_s"],
                    "keywords": [clean_text(k) for k in e["keywords"]],
                    "overlay_slots": e["overlay_slots"],
                    "rights": {"class": e["rights"]["class"],
                               "status": e["rights"]["status"],
                               "license": e["rights"].get("license", "")},
                    "clip_pointers": [{"sha256": p["sha256"], "bytes": p.get("bytes"),
                                       "duration_s": p.get("duration_s"),
                                       "availability": "content-addressed"}
                                      for p in e["clip_pointers"]],
                    "stats": {"uses": e["stats"]["uses"], "reuses": e["stats"]["reuses"]}})
    shared = {"schema": SCHEMA + "-shared", "brand": "ShadowX", "engine": "CacheX",
              "note": "index anonymisé partageable : structures consenties, "
                      "pointeurs par SHA-256, aucune marque/prix/photo/chemin/contact",
              "entries": out, "entries_count": len(out), "shared_at": time.time()}
    raw = json.dumps(shared, ensure_ascii=False)
    leaks = [pat for pat in LEAK_PATTERNS if re.search(pat, raw, re.I)]
    brand_leaks = [w for w in BRAND_WORDS if re.search(rf"\b{w}\b", norm(raw))]
    if leaks or brand_leaks:
        raise SystemExit(f"REFUS partage: fuites détectées {leaks} marques {brand_leaks}")
    save_atomic(shared, shared_path)
    event("mother_share", {"entries": len(out)})
    return shared

def verify(mother_path=MOTHER, shared_path=SHARED, hash_clips=False):
    mother = load_mother(mother_path)
    keys = [e["canonical_key"] for e in mother["entries"]]
    problems = []
    if len(keys) != len(set(keys)):
        problems.append("clés canoniques en double")
    pointers = [p for e in mother["entries"] for p in e["clip_pointers"]]
    missing = [p["uri"] for p in pointers
               if p.get("availability") == "local" and not (CACHE / p["uri"]).exists()]
    if missing:
        problems.append(f"pointeurs locaux absents: {missing[:5]}")
    bad_sha = []
    if hash_clips:
        for p in pointers:
            f = CACHE / p["uri"]
            if f.exists() and sha256_file(f) != p["sha256"]:
                bad_sha.append(p["uri"])
        if bad_sha:
            problems.append(f"SHA divergents: {bad_sha[:5]}")
    shared = share(mother, shared_path)
    return {"ok": not problems, "problems": problems,
            "mother_file": str(mother_path), "shared_file": str(shared_path),
            "stats": mother["stats"], "shared_entries": shared["entries_count"],
            "pointers_checked": len(pointers), "hash_clips": hash_clips}

def demo():
    """Preuve miss -> génération -> enrichissement -> hit, en temporaire."""
    with tempfile.TemporaryDirectory() as td:
        td = Path(td); mp = td / "mother-index.json"; sp = td / "shared.json"
        mother = {"schema": SCHEMA, "entries": [], "stats": {}}
        save_atomic(mother, mp)
        before = lookup("collier tennis eclat", mother=load_mother(mp))
        clip = td / "genere.mp4"; clip.write_bytes(b"shadowx-demo-clip" * 100)
        reg = register_generation("collier tennis eclat", clip,
                                  title="Collier tennis (démo)", category="e-commerce",
                                  license_="own", share_consent=True,
                                  mother_path=mp, clips_dir=td / "clips")
        after = lookup("collier tennis eclat", mother=load_mother(mp))
        again = register_generation("collier tennis eclat", clip, mother_path=mp,
                                    clips_dir=td / "clips")
        shared = share(load_mother(mp), sp)
        out = {"miss_before": before["hit"], "registered": reg,
               "hit_after": after["hit"], "dedup_second": again["dedup"],
               "shared_entries": shared["entries_count"],
               "shared_raw_has_path": "clips/" in sp.read_text(encoding="utf-8")}
        assert not before["hit"] and after["hit"] and again["dedup"]
        assert shared["entries_count"] == 0 and reg["shared_pending"] and not reg["shared"] and not out["shared_raw_has_path"]
        print(json.dumps(out, ensure_ascii=False, indent=2))
        print("DEMO OK: miss -> génération ingérée -> fichier mère enrichi -> hit ; partage en attente d'approbation droits (0 partagé)")

def main():
    ap = argparse.ArgumentParser(); sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("build"); sub.add_parser("stats"); sub.add_parser("share")
    sub.add_parser("demo")
    s = sub.add_parser("lookup"); s.add_argument("query")
    s = sub.add_parser("register-generation"); s.add_argument("query"); s.add_argument("clip")
    s.add_argument("--title", default=""); s.add_argument("--category", default="generation")
    s.add_argument("--license", default="own"); s.add_argument("--share-consent", action="store_true")
    s = sub.add_parser("verify"); s.add_argument("--hash-clips", action="store_true")
    a = ap.parse_args()
    if a.cmd == "build":
        m = build(); print(json.dumps(m["stats"], ensure_ascii=False, indent=2))
    elif a.cmd == "stats":
        print(json.dumps(load_mother()["stats"], ensure_ascii=False, indent=2))
    elif a.cmd == "lookup":
        print(json.dumps(lookup(a.query), ensure_ascii=False, indent=2))
    elif a.cmd == "register-generation":
        print(json.dumps(register_generation(a.query, a.clip, a.title, a.category,
                                             a.license, a.share_consent),
                         ensure_ascii=False, indent=2))
    elif a.cmd == "share":
        s = share(); print(json.dumps({"shared_entries": s["entries_count"],
                                       "file": str(SHARED)}, ensure_ascii=False))
    elif a.cmd == "verify":
        r = verify(hash_clips=a.hash_clips)
        print(json.dumps(r, ensure_ascii=False, indent=2)); sys.exit(0 if r["ok"] else 1)
    elif a.cmd == "demo":
        demo()

if __name__ == "__main__":
    main()
