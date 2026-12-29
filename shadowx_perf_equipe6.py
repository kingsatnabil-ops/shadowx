#!/usr/bin/env python3
"""ShadowX — Axe 6 performance / cache hit (équipe 6, local, 0 €, rien publié).

Optimisations PROUVÉES par le banc intégré (`bench`), sans changer aucun
résultat de `shadowx_semantic.SemanticIndex.search` :

1. Recherche exacte accélérée (`FastIndex.search`) :
   - candidats « faute de frappe » par index inversé de char n-grammes
     (avant : balayage de tout le vocabulaire de longueur ±2, ~42 % du
     temps profilé le 2026-12-26) — même seuil 0,45, même ensemble ;
   - couverture calculée par index inversés stem/concept -> documents
     (avant : `_unit_matched` pour chaque unité × chaque template) —
     additions dans le même ordre par document, donc flottants identiques ;
   - `top_k` optionnel : classement par `heapq.nsmallest` sur la même clé
     totale (-score arrondi, -cosinus arrondi, id) que le tri d'origine,
     détails (matched/missing/raison) construits seulement pour le top-k.
     ATTENTION : un appelant qui filtre/ajuste ensuite (manager) doit
     garder le classement complet (`top_k=None`, aussi accéléré).
2. Cache mémoire BORNÉ (`BoundedLRU`, entrées + octets approx., thread-safe)
   pour les résultats de requêtes répétées (`search_cached`) : copies
   défensives des listes, le dict template partagé comme dans l'original.
3. Clé canonique typée (`canonical_key`) : ordre des dict/set indifférent,
   mais 1 ≠ "1" ≠ True ≠ 1.0, chaînes normalisées NFC, NaN/Inf rejetés,
   types inconnus rejetés (jamais de `str()` silencieux qui collisionne).
4. Empreinte catalogue COMPLÈTE (`catalog_fingerprint`) : l'empreinte
   historique ne couvrait que id+keywords+title_fr — un changement de
   description/prompt/tags gardait un index périmé. Ici tous les champs
   qui alimentent `template_fields` comptent.
5. `CatalogCache` : évite de relire/re-parser `data/index.json` et de
   reconstruire l'index sémantique quand le fichier n'a pas changé
   (contrôle stat ino+mtime_ns+taille ; `verify_hash=True` = contrôle
   SHA-256 exact, plus lent, pour les cas paranoïaques).
6. Lookup template par id en O(1) (`FastIndex.lookup`).

Ce module ne modifie AUCUNE donnée cache, n'écrit aucun fichier (le banc
copie le fichier hit vers un répertoire temporaire puis l'efface), ne
touche ni au doctor partagé ni aux autres axes. Intégration dans le
manager/pipeline = décision séparée, non faite ici.

Usage :
  python3 shadowx_perf_equipe6.py bench [--rounds 5] [--json]
  python3 shadowx_perf_equipe6.py search "plage au crépuscule" [--top-k 5]
"""
import argparse
import ast
import hashlib
import heapq
import json
import math
import os
import shutil
import statistics
import sys
import tempfile
import threading
import time
import unicodedata
from collections import OrderedDict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import shadowx_semantic as sem

ROOT = Path(__file__).resolve().parent
INDEX_PATH = ROOT / "data" / "index.json"
# Fichier hit historique du banc PREUVE-HIT (lecture seule ici).
HIT_FILE = (ROOT / "data" / "pro-cache" /
            "31bb8e300cda29912f83076ec4aec798e7726ddb4cea37d2303801b323fcfd8d.mp4")


# --------------------------------------------------------------------------
# 1. Clé canonique typée
# --------------------------------------------------------------------------
def _canonical(obj):
    """Forme canonique JSON-able, typée : deux valeurs sémantiquement
    différentes ne produisent jamais la même forme (hors équivalences
    documentées : tuple == list, -0.0 == 0.0, NFC pour les chaînes)."""
    if obj is None:
        return ["n"]
    if isinstance(obj, bool):            # avant int : bool est un int
        return ["b", obj]
    if isinstance(obj, int):
        return ["i", obj]
    if isinstance(obj, float):
        if not math.isfinite(obj):
            raise ValueError(f"float non fini interdit en clé canonique: {obj!r}")
        return ["f", repr(obj + 0.0)]    # -0.0 -> 0.0
    if isinstance(obj, str):
        return ["s", unicodedata.normalize("NFC", obj)]
    if isinstance(obj, (bytes, bytearray)):
        raw = bytes(obj)
        return ["y", len(raw), hashlib.sha256(raw).hexdigest()]
    if isinstance(obj, (list, tuple)):
        return ["l", [_canonical(v) for v in obj]]
    if isinstance(obj, (set, frozenset)):
        items = sorted((_canonical(v) for v in obj),
                       key=lambda c: json.dumps(c, ensure_ascii=False,
                                                sort_keys=True))
        return ["e", items]
    if isinstance(obj, dict):
        pairs = [(_canonical(k), _canonical(v)) for k, v in obj.items()]
        pairs.sort(key=lambda p: json.dumps(p[0], ensure_ascii=False,
                                            sort_keys=True))
        return ["d", [[k, v] for k, v in pairs]]
    if isinstance(obj, Path):
        return ["p", unicodedata.normalize("NFC", str(obj))]
    raise TypeError(f"type non canonisable (refus, pas de str() silencieux): "
                    f"{type(obj).__name__}")


def canonical_dumps(obj):
    return json.dumps(_canonical(obj), ensure_ascii=False,
                      separators=(",", ":"), sort_keys=True)


def canonical_key(obj, prefix=""):
    """SHA-256 hex de la forme canonique (+ préfixe de domaine optionnel)."""
    blob = (prefix + "\x00" + canonical_dumps(obj)).encode("utf-8")
    return hashlib.sha256(blob).hexdigest()


# --------------------------------------------------------------------------
# 2. Cache mémoire borné (LRU, entrées + octets approximatifs)
# --------------------------------------------------------------------------
class BoundedLRU:
    """LRU thread-safe borné en nombre d'entrées ET en octets approx.

    `size_fn(value) -> int` estime la taille ; défaut : longueur de la
    forme canonique si possible, sinon 256. Un élément plus gros que le
    budget n'est jamais stocké (pas d'éviction de tout le cache pour lui).
    """

    def __init__(self, max_entries=512, max_bytes=8 * 1024 * 1024,
                 size_fn=None):
        if max_entries < 1 or max_bytes < 1:
            raise ValueError("bornes du cache strictement positives requises")
        self.max_entries = max_entries
        self.max_bytes = max_bytes
        self._size_fn = size_fn or self._default_size
        self._data = OrderedDict()       # key -> (value, size)
        self._bytes = 0
        self._lock = threading.Lock()
        self.hits = self.misses = self.evictions = self.rejected = 0

    @staticmethod
    def _default_size(value):
        try:
            return len(canonical_dumps(value).encode("utf-8"))
        except (TypeError, ValueError):
            return 256

    def get(self, key, default=None):
        with self._lock:
            item = self._data.get(key)
            if item is None:
                self.misses += 1
                return default
            self._data.move_to_end(key)
            self.hits += 1
            return item[0]

    def put(self, key, value):
        size = max(1, int(self._size_fn(value)))
        with self._lock:
            if size > self.max_bytes:
                self.rejected += 1
                return False
            old = self._data.pop(key, None)
            if old is not None:
                self._bytes -= old[1]
            self._data[key] = (value, size)
            self._bytes += size
            while (len(self._data) > self.max_entries
                   or self._bytes > self.max_bytes):
                _, (_, evicted_size) = self._data.popitem(last=False)
                self._bytes -= evicted_size
                self.evictions += 1
            return True

    def clear(self):
        with self._lock:
            self._data.clear()
            self._bytes = 0

    def stats(self):
        with self._lock:
            total = self.hits + self.misses
            return {"entries": len(self._data), "bytes": self._bytes,
                    "max_entries": self.max_entries,
                    "max_bytes": self.max_bytes, "hits": self.hits,
                    "misses": self.misses, "evictions": self.evictions,
                    "rejected_oversized": self.rejected,
                    "hit_rate": round(self.hits / total, 4) if total else None}

    def __len__(self):
        with self._lock:
            return len(self._data)

    def __contains__(self, key):
        with self._lock:
            return key in self._data


# --------------------------------------------------------------------------
# 3. Empreinte catalogue complète
# --------------------------------------------------------------------------
_RELEVANT_FIELDS = ("id", "parent_template", "keywords", "title_fr",
                    "title_ar", "description_fr", "tags", "category",
                    "prompt_canonical", "prompt_fr", "prompt_ar")


def catalog_fingerprint(templates):
    """Empreinte de TOUS les champs qui influencent la recherche.

    Contrairement à `shadowx_semantic.fingerprint` (id+keywords+title_fr),
    un changement de description/prompt/tags/catégorie la modifie.
    L'ordre des templates compte (départage stable des égalités)."""
    slim = [{k: t.get(k) for k in _RELEVANT_FIELDS} for t in templates]
    # Chemin rapide : les champs catalogue sont JSON-natifs (index.json) ;
    # json.dumps(sort_keys) est déterministe et bien moins cher que la
    # canonisation typée récursive sur 120 templates (~18 ms mesurées).
    # Repli canonique typé si un champ n'est pas JSON-natif.
    try:
        blob = json.dumps(slim, ensure_ascii=False, sort_keys=True,
                          separators=(",", ":"))
    except (TypeError, ValueError):
        return canonical_key(slim, prefix="shadowx-catalog-v1")
    return hashlib.sha256(
        ("shadowx-catalog-v1\x00" + blob).encode("utf-8")).hexdigest()


# --------------------------------------------------------------------------
# 4. Index rapide, résultats strictement identiques à shadowx_semantic
# --------------------------------------------------------------------------
class FastIndex:
    """Enveloppe exacte autour de `sem.SemanticIndex` (même scoring).

    Réutilise volontairement les internes du module sémantique
    (`query_units`, `_features`, `_vectorize`, `_unit_matched`,
    `phrase_concepts`, constantes) : c'est ce qui garantit l'identité
    des scores. Si ces internes changent, les tests d'égalité échouent
    bruyamment au lieu de dériver en silence."""

    def __init__(self, templates, query_cache_entries=512,
                 query_cache_bytes=8 * 1024 * 1024):
        self.templates = list(templates)
        self.index = sem.SemanticIndex(self.templates)
        self.fingerprint = catalog_fingerprint(self.templates)
        self._by_id = {}
        for t in self.templates:         # premier gagnant, comme un scan
            self._by_id.setdefault(t["id"], t)
        # Index inversés couverture : stem/concept -> indices documents.
        self._stem_docs = {}
        self._concept_docs = {}
        for i in range(len(self.templates)):
            for s in self.index.doc_stems[i]:
                self._stem_docs.setdefault(s, []).append(i)
            for c in self.index.doc_concepts[i]:
                self._concept_docs.setdefault(c, []).append(i)
        self._stem_docs = {k: tuple(v) for k, v in self._stem_docs.items()}
        self._concept_docs = {k: tuple(v)
                              for k, v in self._concept_docs.items()}
        # Index inversé grammes -> mots du vocabulaire (fautes de frappe).
        self._gram_words = {}
        self._word_gram_count = {}
        for w in self.index.vocab:
            if len(w) < 4:
                continue
            grams = set(sem._char_grams(w))
            self._word_gram_count[w] = len(grams)
            for g in grams:
                self._gram_words.setdefault(g, []).append(w)
        self._gram_words = {k: tuple(v) for k, v in self._gram_words.items()}
        self._query_cache = BoundedLRU(
            max_entries=query_cache_entries, max_bytes=query_cache_bytes,
            size_fn=lambda rows: 256 + 192 * len(rows))

    # -- lookup ------------------------------------------------------------
    def lookup(self, template_id):
        """Template par id en O(1), ou None (premier en cas de doublon)."""
        return self._by_id.get(template_id)

    # -- fautes de frappe, ensemble strictement identique ------------------
    def _typo_candidates(self, tok):
        idx = self.index
        if len(tok) < 4 or tok.startswith("phrase:") or tok in idx.vocab:
            return set()
        grams = set(sem._char_grams(tok))
        if not grams:
            return set()
        overlap = {}
        for g in grams:
            for w in self._gram_words.get(g, ()):
                if abs(len(w) - len(tok)) <= 2:
                    overlap[w] = overlap.get(w, 0) + 1
        n_grams = len(grams)
        return {w for w, ov in overlap.items()
                if ov / min(n_grams, self._word_gram_count[w]) >= 0.45}

    # -- recherche exacte ---------------------------------------------------
    def search(self, text, extra_text="", top_k=None):
        """Même contrat et mêmes valeurs que `SemanticIndex.search`.

        `top_k=None` : classement complet. `top_k=k` : exactement les k
        premiers du classement complet (pas une approximation)."""
        if top_k is not None and top_k < 0:
            raise ValueError("top_k >= 0 ou None")
        idx = self.index
        query = (text or "") + " " + (extra_text or "")
        units = idx.query_units(query)
        for u in units:
            u["typo"] = self._typo_candidates(u["token"])
        qfeats = sem._features(sem.content_tokens(query), 1.0)
        for c in sem.phrase_concepts(query):
            qfeats["c:" + c] += 0.95
        qvec = idx._vectorize(qfeats)
        total_w = sum(0.3 if u["generic"] else 1.0 for u in units) or 1.0
        n = len(self.templates)
        cosines = [0.0] * n
        for f, qv in qvec.items():       # même ordre d'addition qu'avant
            for i, dv in idx.postings.get(f, ()):
                cosines[i] += qv * dv
        # Couverture par index inversés ; additions par document dans
        # l'ordre des unités, comme la boucle d'origine.
        matched_w = [0.0] * n
        specific = bytearray(n)
        for u in units:
            docs = set(self._stem_docs.get(u["token"], ()))
            for c in u["concepts"]:
                docs.update(self._concept_docs.get(c, ()))
            for w in u["typo"]:
                docs.update(self._stem_docs.get(w, ()))
            w = 0.3 if u["generic"] else 1.0
            if u["generic"]:
                for i in docs:
                    matched_w[i] += w
            else:
                for i in docs:
                    matched_w[i] += w
                    specific[i] = 1
        scored = []                      # (clé de tri, i, score, cosine, cov, ok)
        for i, t in enumerate(self.templates):
            cosine = cosines[i]
            coverage = matched_w[i] / total_w if units else 0.0
            score = 100.0 * (0.6 * min(1.0, cosine / sem.COS_NORM)
                             + 0.4 * coverage)
            accepted = bool(units) and score >= sem.HIT_THRESHOLD \
                and coverage >= sem.MIN_COVERAGE and bool(specific[i])
            r_score, r_cosine = round(score, 1), round(cosine, 3)
            # Clé identique au tri d'origine (valeurs ARRONDIES, puis id).
            scored.append(((-r_score, -r_cosine, t["id"]), i, r_score,
                           r_cosine, round(coverage, 3), accepted,
                           coverage, score))
        if top_k is None:
            chosen = sorted(scored, key=lambda r: r[0])
        else:
            chosen = heapq.nsmallest(top_k, scored, key=lambda r: r[0])
        results = []
        for (_key, i, r_score, r_cosine, r_cov, accepted, coverage,
             raw_score) in chosen:
            matched, missing = [], []
            for u in units:
                (matched if idx._unit_matched(u, i) else missing).append(
                    u["token"])
            if accepted:
                reason = "pertinence suffisante"
            elif not units:
                reason = "requête sans unité de contenu"
            elif not specific[i]:
                reason = "seuls des mots génériques correspondent"
            elif coverage < sem.MIN_COVERAGE:
                reason = (f"couverture {coverage:.0%} < "
                          f"{sem.MIN_COVERAGE:.0%} "
                          f"(manque : {', '.join(missing[:4])})")
            else:
                # Score BRUT formaté, comme l'original (l'arrondi à 0,1
                # avant formatage changeait le texte : 35,5 -> 35 vs 36).
                reason = f"score {raw_score:.0f} < seuil {sem.HIT_THRESHOLD:.0f}"
            results.append({"template": self.templates[i], "score": r_score,
                            "cosine": r_cosine, "coverage": r_cov,
                            "matched": matched, "missing": missing,
                            "accepted": accepted, "reason": reason})
        return results

    def search_cached(self, text, extra_text="", top_k=None):
        """Recherche mémoïsée (LRU borné), clé canonique incluant
        l'empreinte catalogue : un catalogue différent ne peut pas
        recevoir un résultat périmé via cette instance. Copies défensives
        des listes matched/missing à chaque retour."""
        key = canonical_key([self.fingerprint, text or "", extra_text or "",
                             top_k], prefix="shadowx-query-v1")
        rows = self._query_cache.get(key)
        if rows is None:
            rows = self.search(text, extra_text, top_k=top_k)
            self._query_cache.put(key, rows)
        return [dict(r, matched=list(r["matched"]),
                     missing=list(r["missing"])) for r in rows]

    def cache_stats(self):
        return self._query_cache.stats()


# --------------------------------------------------------------------------
# 5. Catalogue : pas de relecture/rebuild si le fichier n'a pas changé
# --------------------------------------------------------------------------
class CatalogCache:
    """`get()` -> (idx dict, FastIndex), relu seulement si nécessaire.

    Contrôle par défaut : (inode, mtime_ns, taille). Limite honnête :
    une réécriture même taille avec mtime_ns restauré à l'identique
    passerait inaperçue ; `verify_hash=True` relit et hache le fichier
    à chaque `get()` (exact, mais on perd le gain de lecture, on garde
    le gain de parsing+rebuild). L'index n'est reconstruit que si
    l'empreinte complète des templates change."""

    def __init__(self, path=INDEX_PATH, verify_hash=False, **fast_kwargs):
        self.path = Path(path)
        self.verify_hash = verify_hash
        self._fast_kwargs = fast_kwargs
        self._stamp = None
        self._digest = None
        self._idx = None
        self._fast = None
        self.loads = self.rebuilds = self.hits = 0
        self._lock = threading.Lock()

    def get(self):
        with self._lock:
            st = self.path.stat()
            stamp = (st.st_ino, st.st_mtime_ns, st.st_size)
            if self._idx is not None and stamp == self._stamp \
                    and not self.verify_hash:
                self.hits += 1
                return self._idx, self._fast
            raw = self.path.read_bytes()
            digest = hashlib.sha256(raw).hexdigest()
            if self._idx is not None and digest == self._digest:
                self._stamp = stamp
                self.hits += 1
                return self._idx, self._fast
            idx = json.loads(raw)
            self.loads += 1
            fp = catalog_fingerprint(idx["templates"])
            if self._fast is None or fp != self._fast.fingerprint:
                self._fast = FastIndex(idx["templates"], **self._fast_kwargs)
                self.rebuilds += 1
            self._idx, self._stamp, self._digest = idx, stamp, digest
            return self._idx, self._fast

    def stats(self):
        return {"loads": self.loads, "rebuilds": self.rebuilds,
                "hits": self.hits, "verify_hash": self.verify_hash}


# --------------------------------------------------------------------------
# 6. Banc reproductible (lecture seule, aucun fichier écrit dans le cache)
# --------------------------------------------------------------------------
def _bench_cases():
    """Cas étiquetés de bench_semantic.py, lus par AST (aucun import du
    manager, aucune écriture). Repli : mini-jeu intégré."""
    path = ROOT / "bench_semantic.py"
    try:
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in tree.body:
            if isinstance(node, ast.Assign) and any(
                    isinstance(t, ast.Name) and t.id == "CASES"
                    for t in node.targets):
                return ast.literal_eval(node.value)
    except (OSError, SyntaxError, ValueError):
        pass
    return [("fr", "plage au crépuscule sans personnage", ["nature"]),
            ("fr", "collier tennis éclat cadeau", ["collier"]),
            ("fr", "fusée astronaute lune espace", None)]


def _summarize(samples_ms):
    s = sorted(samples_ms)
    return {"n": len(s), "median_ms": round(statistics.median(s), 3),
            "p95_ms": round(s[min(len(s) - 1, int(0.95 * len(s)))], 3),
            "min_ms": round(s[0], 3),
            "mean_ms": round(statistics.mean(s), 3)}


def _time_each(fn, items, rounds):
    """Temps par item, rounds entrelacés par l'appelant pour l'A/B."""
    samples = []
    for _ in range(rounds):
        for item in items:
            t0 = time.perf_counter()
            fn(item)
            samples.append((time.perf_counter() - t0) * 1e3)
    return samples


def _rows_signature(rows):
    return [(r["template"]["id"], r["score"], r["cosine"], r["coverage"],
             tuple(r["matched"]), tuple(r["missing"]), r["accepted"],
             r["reason"]) for r in rows]


def bench(rounds=5):
    cases = _bench_cases()
    queries = [q for _lang, q, _acc in cases]
    raw = INDEX_PATH.read_bytes()
    idx = json.loads(raw)
    templates = idx["templates"]

    # --- exactitude d'abord (sinon les chiffres ne valent rien) ---
    base = sem.SemanticIndex(templates)
    fast = FastIndex(templates)
    exact = {}
    for top_k in (1, 5, 10, None):
        bad = 0
        for q in queries:
            want = _rows_signature(base.search(q))
            got = _rows_signature(fast.search(q, top_k=top_k))
            if got != (want if top_k is None else want[:top_k]):
                bad += 1
        exact[f"top_k={top_k}"] = {"queries": len(queries), "mismatch": bad}
    # P@1 (positives) des deux moteurs, mêmes étiquettes que bench_semantic.
    def p1(search_fn):
        pos = ok = 0
        for _lang, q, accept in cases:
            if not accept:
                continue
            pos += 1
            top = search_fn(q)[0]["template"]
            blob = (top["id"] + " " + (top.get("parent_template") or "")).lower()
            ok += any(a in blob for a in accept)
        return {"positives": pos, "p1_pct": round(100 * ok / pos, 1) if pos else None}
    exact["p1_avant"] = p1(lambda q: base.search(q))
    exact["p1_apres"] = p1(lambda q: fast.search(q, top_k=1))

    # --- latences A/B entrelacées (dérive machine répartie) ---
    for q in queries:                    # chauffe (caches lru internes)
        base.search(q)
        fast.search(q)
    lat = {k: [] for k in ("search_complet_avant", "search_complet_apres",
                           "search_top5_avant_slice", "search_top5_apres",
                           "search_top5_cache_hit")}
    for r in range(rounds):
        order = [("search_complet_avant", lambda q: base.search(q)),
                 ("search_complet_apres", lambda q: fast.search(q)),
                 ("search_top5_avant_slice", lambda q: base.search(q)[:5]),
                 ("search_top5_apres", lambda q: fast.search(q, top_k=5)),
                 ("search_top5_cache_hit",
                  lambda q: fast.search_cached(q, top_k=5))]
        if r % 2:
            order.reverse()
        for name, fn in order:
            lat[name] += _time_each(fn, queries, 1)
    latences = {k: _summarize(v) for k, v in lat.items()}
    for avant, apres in (("search_complet_avant", "search_complet_apres"),
                         ("search_top5_avant_slice", "search_top5_apres"),
                         ("search_top5_avant_slice", "search_top5_cache_hit")):
        a, b = latences[avant]["median_ms"], latences[apres]["median_ms"]
        latences[f"gain_{apres}"] = {
            "median_speedup_x": round(a / b, 2) if b else None,
            "median_reduction_pct": round(100 * (1 - b / a), 1) if a else None}

    # --- construction d'index, empreintes, lookup, chargement ---
    build_base = _time_each(lambda _: sem.SemanticIndex(templates),
                            [None], max(3, rounds))
    build_fast = _time_each(lambda _: FastIndex(templates),
                            [None], max(3, rounds))
    fp_old = _time_each(lambda _: sem.fingerprint(templates), [None], 200)
    fp_new = _time_each(lambda _: catalog_fingerprint(templates), [None], 50)
    last_id = templates[-1]["id"]
    lookup_linear = _time_each(
        lambda _: next((t for t in templates if t["id"] == last_id), None),
        [None], 2000)
    lookup_dict = _time_each(lambda _: fast.lookup(last_id), [None], 2000)
    json_load = _time_each(lambda _: json.loads(raw), [None], 100)
    catalog = CatalogCache()
    catalog.get()
    catalog_hit = _time_each(lambda _: catalog.get(), [None], 2000)
    key_obj = {"v": "sx-render-2", "text": "Collier tennis éclat", "w": 1080,
               "h": 1920, "lang": "fr", "primary": None, "back": None}
    key_old = _time_each(
        lambda _: hashlib.sha256(json.dumps(
            key_obj, sort_keys=True, ensure_ascii=False).encode()).hexdigest(),
        [None], 2000)
    key_new = _time_each(lambda _: canonical_key(key_obj), [None], 2000)

    # --- hit fichier (lecture seule ; copie vers temporaire effacée) ---
    hit = {"path": str(HIT_FILE.relative_to(ROOT)), "exists": HIT_FILE.exists()}
    if HIT_FILE.exists():
        hit["bytes"] = HIT_FILE.stat().st_size
        hit["stat"] = _summarize(_time_each(lambda _: HIT_FILE.stat(),
                                            [None], 2000))
        hit["sha256_verify"] = _summarize(_time_each(
            lambda _: hashlib.sha256(HIT_FILE.read_bytes()).hexdigest(),
            [None], 5))
        with tempfile.TemporaryDirectory(prefix="sx-perf6-") as td:
            dst = Path(td) / "hit.mp4"
            hit["copy_to_tmp"] = _summarize(_time_each(
                lambda _: shutil.copyfile(HIT_FILE, dst), [None], 5))

    # --- échelle : catalogue synthétique x10 (ids suffixés, mêmes textes) ---
    big = []
    for rep_i in range(10):
        for t in templates:
            clone = dict(t)
            clone["id"] = f"{t['id']}-x{rep_i}"
            big.append(clone)
    base_big = sem.SemanticIndex(big)
    fast_big = FastIndex(big)
    big_bad = sum(
        _rows_signature(fast_big.search(q, top_k=5))
        != _rows_signature(base_big.search(q))[:5] for q in queries)
    scale = {"templates": len(big), "mismatch_top5": big_bad,
             "search_top5_avant_slice": _summarize(
                 _time_each(lambda q: base_big.search(q)[:5], queries, 2)),
             "search_top5_apres": _summarize(
                 _time_each(lambda q: fast_big.search(q, top_k=5),
                            queries, 2))}

    return {
        "date_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "machine": {"cpu_count": os.cpu_count(),
                    "loadavg": [round(x, 2) for x in os.getloadavg()],
                    "python": sys.version.split()[0]},
        "catalogue": {"templates": len(templates),
                      "clips": len(idx.get("clips", [])),
                      "index_bytes": len(raw),
                      "vocab": len(base.vocab),
                      "postings_features": len(base.postings),
                      "postings_entries": sum(len(v) for v in
                                              base.postings.values())},
        "rounds": rounds, "queries": len(queries),
        "exactitude": exact,
        "latences_recherche": latences,
        "construction": {"index_avant": _summarize(build_base),
                         "index_apres_fast": _summarize(build_fast)},
        "empreinte": {"ancienne_partielle": _summarize(fp_old),
                      "nouvelle_complete": _summarize(fp_new)},
        "lookup_dernier_id": {"lineaire": _summarize(lookup_linear),
                              "dict_o1": _summarize(lookup_dict)},
        "chargement_catalogue": {"json_loads": _summarize(json_load),
                                 "catalog_cache_hit": _summarize(catalog_hit),
                                 "catalog_stats": catalog.stats()},
        "cle_cache": {"render_json_sha256": _summarize(key_old),
                      "canonique_typee": _summarize(key_new)},
        "hit_fichier": hit,
        "echelle_x10": scale,
        "query_cache_stats": fast.cache_stats(),
    }


def _print_bench(rep):
    print(f"ShadowX perf équipe 6 — {rep['date_utc']} — "
          f"{rep['catalogue']['templates']} templates, "
          f"{rep['queries']} requêtes étiquetées, {rep['rounds']} rounds A/B")
    ex = rep["exactitude"]
    print(f"Exactitude : mismatches " +
          ", ".join(f"{k}={v['mismatch']}/{v['queries']}"
                    for k, v in ex.items() if isinstance(v, dict)
                    and "mismatch" in v) +
          f" ; P@1 avant {ex['p1_avant']['p1_pct']} % -> "
          f"après {ex['p1_apres']['p1_pct']} % "
          f"({ex['p1_avant']['positives']} positives)")
    for name, s in rep["latences_recherche"].items():
        if "median_ms" in s:
            print(f"  {name:28s} méd {s['median_ms']:7.3f} ms  "
                  f"p95 {s['p95_ms']:7.3f}  min {s['min_ms']:7.3f}  n={s['n']}")
        else:
            print(f"  {name:28s} speedup méd x{s['median_speedup_x']} "
                  f"(-{s['median_reduction_pct']} %)")
    for section in ("construction", "empreinte", "lookup_dernier_id",
                    "chargement_catalogue", "cle_cache"):
        for name, s in rep[section].items():
            if isinstance(s, dict) and "median_ms" in s:
                print(f"  {section}/{name:24s} méd {s['median_ms']:7.3f} ms  "
                      f"p95 {s['p95_ms']:7.3f}  n={s['n']}")
    hit = rep["hit_fichier"]
    if hit["exists"]:
        print(f"  hit {hit['path']} ({hit['bytes']} octets) : "
              f"stat méd {hit['stat']['median_ms']} ms, "
              f"copie méd {hit['copy_to_tmp']['median_ms']} ms, "
              f"sha256 méd {hit['sha256_verify']['median_ms']} ms")
    sc = rep["echelle_x10"]
    print(f"  échelle x10 ({sc['templates']} templates, mismatch top5 "
          f"{sc['mismatch_top5']}) : avant méd "
          f"{sc['search_top5_avant_slice']['median_ms']} ms -> après méd "
          f"{sc['search_top5_apres']['median_ms']} ms")
    print(f"  query cache : {rep['query_cache_stats']}")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("bench", help="banc A/B reproductible (lecture seule)")
    b.add_argument("--rounds", type=int, default=5)
    b.add_argument("--json", action="store_true")
    s = sub.add_parser("search", help="recherche rapide exacte")
    s.add_argument("query")
    s.add_argument("--top-k", type=int, default=5)
    a = ap.parse_args(argv)
    if a.cmd == "bench":
        rep = bench(rounds=max(1, a.rounds))
        print(json.dumps(rep, ensure_ascii=False, indent=2) if a.json
              else "", end="")
        if not a.json:
            _print_bench(rep)
        bad = sum(v["mismatch"] for v in rep["exactitude"].values()
                  if isinstance(v, dict) and "mismatch" in v)
        return 1 if bad else 0
    _idx, fast = CatalogCache().get()
    for r in fast.search(a.query, top_k=a.top_k):
        print(f"{r['score']:5.1f} cos={r['cosine']:.3f} "
              f"couv={r['coverage']:.0%} "
              f"{'ACCEPTÉ' if r['accepted'] else 'rejeté '} "
              f"{r['template']['id']} — {r['reason']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
