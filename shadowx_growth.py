#!/usr/bin/env python3
"""ShadowX — croissance du cache après chaque utilisation.

Idée (Nabil, 21 déc. 2026) : après chaque utilisation, ShadowX grandit.
Chaque demande/export est ingéré au cache CacheX :
  - clip copié dans ../clips/ (si nouveau), prompt + métadonnées + variante
    (parent, marque, titre, prix, format, couleur, sous-titre) indexés ;
  - déduplication par SHA-256 : un export déjà connu n'est jamais recopié,
    il incrémente les usages et compte comme réutilisation coût GPU 0 ;
  - index data/index.json mis à jour atomiquement (templates, clips,
    compteurs, bloc growth) + journal data/growth-events.jsonl ;
  - statistiques par template : uses, variants, last_used_at, dedup_hits.

Honnêteté : une variante porte marque/prix incrustés. Elle sert de modèle
réutilisable (mouvement, rythme, prompt, paramètres) ; pour un autre client
on réincruste logo/texte/prix ou on régénère — jamais présenter le produit
d'un client comme celui d'un autre. Téléphone/WhatsApp jamais stockés.
"""
import hashlib, json, re, shutil, subprocess, sys, unicodedata
from datetime import datetime, timezone
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import shadowx_tags as tags_mod

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent if HERE.name == "src" else HERE
CACHE = ROOT if HERE.name == "src" else HERE.parent
INDEX = ROOT / "data/index.json"
EVENTS = ROOT / "data/growth-events.jsonl"
MANIFEST = CACHE / "clips/manifest.json"
# Champs variante conservés (jamais de coordonnées client).
VARIANT_FIELDS = ("brand", "title", "price", "old_price", "promo", "color",
                  "format", "subtitle", "photo", "logo")

def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")

def sha256(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()

def probe(p):
    r = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries",
         "stream=codec_type,width,height", "-show_entries",
         "format=duration,size", "-of", "json", str(p)],
        capture_output=True, text=True)
    if r.returncode:
        raise SystemExit(f"ffprobe échec {p}: {r.stderr[-500:]}")
    return json.loads(r.stdout)

def slug(s, maxlen=40):
    s = unicodedata.normalize("NFKD", (s or "").lower())
    s = "".join(c for c in s if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")[:maxlen] or "variante"

def load_index():
    return json.loads(INDEX.read_text(encoding="utf-8"))

def save_index(idx):
    tmp = INDEX.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(idx, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(INDEX)  # écriture atomique

def counters(idx):
    g = idx.get("growth", {})
    return {"templates": len(idx.get("templates", [])),
            "clips": len(idx.get("clips", [])),
            "total_uses": g.get("total_uses", 0),
            "unique_exports_ingested": g.get("unique_exports_ingested", 0),
            "dedup_hits": g.get("dedup_hits", 0),
            "reuse_cost_gpu": 0}

def _find_by_sha(idx, digest):
    for c in idx.get("clips", []):
        if c.get("sha256") == digest:
            return c
    for t in idx.get("templates", []):
        if t.get("sha256") == digest:
            return {"file": t.get("preview") or f"clips/{t['id']}.mp4",
                    "sha256": digest, "template_id": t["id"]}
    return None

def _bump_template_stats(idx, template_id, *, new_variant=False, dedup=False):
    for t in idx.get("templates", []):
        if t.get("id") == template_id:
            st = t.setdefault("stats", {"uses": 0, "variants": 0,
                                        "dedup_hits": 0, "last_used_at": None})
            st["uses"] += 1
            st["variants"] += 1 if new_variant else 0
            st["dedup_hits"] += 1 if dedup else 0
            st["last_used_at"] = now()
            return st
    return None

def _sync_manifest(idx):
    """Aligne clips/manifest.json (nombre) sur l'index, sans le réécrire en entier."""
    if not MANIFEST.exists():
        return
    try:
        m = json.loads(MANIFEST.read_text(encoding="utf-8"))
    except Exception:
        return
    m["nombre"] = len(idx.get("clips", []))
    m["growth_note"] = ("ShadowX grandit après chaque utilisation : exports "
                        "ingérés dédupliqués SHA-256, voir "
                        "shadowx-autonome/data/growth-events.jsonl")
    MANIFEST.write_text(json.dumps(m, ensure_ascii=False, indent=2), encoding="utf-8")

def record_use(export_path, *, parent_template="", prompt="", title="",
               variant=None, source="personalize", keywords=None, description=""):
    """Ingère un export au cache. Retourne le rapport de croissance."""
    src = Path(export_path)
    if not src.exists():
        raise SystemExit(f"export introuvable: {src}")
    variant = {k: v for k, v in (variant or {}).items()
               if k in VARIANT_FIELDS and v}
    idx = load_index()
    before = counters(idx)
    digest = sha256(src)
    g = idx.setdefault("growth", {"total_uses": 0,
                                  "unique_exports_ingested": 0,
                                  "dedup_hits": 0, "since": now()})
    g["total_uses"] += 1
    existing = _find_by_sha(idx, digest)
    if existing:  # dédup : déjà au cache, réutilisation coût GPU 0
        g["dedup_hits"] += 1
        tid = existing.get("template_id") or parent_template
        if tid:
            _bump_template_stats(idx, tid, dedup=True)
        event = {"at": now(), "event": "dedup_hit", "sha256": digest,
                 "file": existing.get("file"), "parent_template": parent_template,
                 "variant": variant, "source": source, "reuse_cost_gpu": 0}
        result = {"grew": False, "dedup": True, "template_id": tid,
                  "file": existing.get("file"), "sha256": digest}
    else:  # nouveau clip : le cache grandit d'une variante réutilisable
        info = probe(src)
        fmt, streams = info.get("format", {}), info.get("streams", [])
        vid = next((s for s in streams if s.get("codec_type") == "video"), {})
        base = slug(parent_template or title or src.stem)
        tid = f"var-{base}-{digest[:8]}"
        dst = CACHE / "clips" / f"{tid}.mp4"
        if src.resolve() != dst.resolve():
            shutil.copy(src, dst)
        clip = {"file": f"clips/{tid}.mp4", "sha256": digest,
                "duration_s": round(float(fmt.get("duration", 0)), 2),
                "width": vid.get("width"), "height": vid.get("height"),
                "bytes": int(fmt.get("size", dst.stat().st_size)),
                "template_id": tid, "parent_template": parent_template or None,
                "ingested_at": now(), "source": source,
                "qc_status": "pending", "rights_status": "unknown",
                "servable": False}
        new_tpl = {
            "id": tid, "title_fr": title or tid, "category": "variante-cache",
            "format": variant.get("format", "9:16"), "status": "pending_qc",
            "qc_status": "pending", "rights_status": "unknown",
            "servable": False,
            "parent_template": parent_template or None,
            "prompt_fr": prompt or "", "variant": variant,
            "preview": clip["file"], "sha256": digest,
            "duration_s": clip["duration_s"], "ingested_at": clip["ingested_at"],
            "keywords": list(keywords or []),
            "description_fr": description or "",
            "stats": {"uses": 1, "variants": 0, "dedup_hits": 0,
                      "last_used_at": now()},
            "honesty_note": ("Variante issue d'une utilisation réelle, marque/prix "
                             "incrustés : modèle réutilisable, réincruster "
                             "logo/texte/prix pour un autre client."),
        }
        # Tags durs + keywords dérivés dès l'ingestion (Build 2026-12-23) :
        # un clip sans mots-clés est invisible pour le gestionnaire.
        tags_mod.enrich_template(new_tpl)
        clip["tags"] = new_tpl["tags"]
        idx.setdefault("clips", []).append(clip)
        idx.setdefault("templates", []).append(new_tpl)
        g["unique_exports_ingested"] += 1
        if parent_template:
            _bump_template_stats(idx, parent_template, new_variant=True)
        event = {"at": now(), "event": "ingested", "sha256": digest,
                 "template_id": tid, "file": clip["file"],
                 "parent_template": parent_template, "prompt": prompt,
                 "variant": variant, "source": source}
        result = {"grew": True, "dedup": False, "template_id": tid,
                  "file": clip["file"], "sha256": digest}
    idx["templates_count"] = len(idx.get("templates", []))
    idx["clips_count"] = len(idx.get("clips", []))
    g["last_use_at"] = now()
    save_index(idx)
    _sync_manifest(idx)
    EVENTS.parent.mkdir(parents=True, exist_ok=True)
    with EVENTS.open("a", encoding="utf-8") as f:
        f.write(json.dumps(event, ensure_ascii=False) + "\n")
    result.update({"before": before, "after": counters(idx),
                   "status": "pending_qc", "servable": False,
                   "note": "ingéré en quarantaine CacheX : QC + droits "
                           "avant toute réutilisation servable"})
    try:
        import shadowx_cachex as _cx
        _cx.register(path=str(src), title=title or tid if not result.get("dedup") else title,
                     prompt=prompt, source=source, learn=False)
    except Exception:
        pass
    return result

def stats():
    idx = load_index()
    per = sorted(
        ({"id": t["id"], **t.get("stats", {})}
         for t in idx.get("templates", []) if t.get("stats")),
        key=lambda s: -s.get("uses", 0))
    return {"counters": counters(idx), "growth": idx.get("growth", {}),
            "top_templates": per[:10]}

if __name__ == "__main__":
    print(json.dumps(stats(), ensure_ascii=False, indent=2))
