#!/usr/bin/env python3
"""ShadowX — partage des essais entre utilisateurs (bibliothèque commune).

Idée (Nabil, 21 déc. 2026) : chaque utilisateur profite des templates et
variantes créés par les autres. ShadowX grandit pour tout le monde.

Règles dures :
  - PRIVÉ PAR DÉFAUT : rien n'entre dans la bibliothèque commune sans
    consentement explicite du créateur (--consent) + attestation de droits
    (--rights-attested : il détient les droits photo/musique/stock ou une
    licence qui autorise la réutilisation dans ShadowX).
  - ANONYMISÉ : la vue commune ne contient ni marque, ni prix, ni photo,
    ni logo, ni téléphone/e-mail/URL du créateur. Le contributeur n'apparaît
    que sous un pseudonyme hashé (u-<8 hex>), jamais son identifiant brut.
  - STRUCTURE, PAS PRODUIT : une variante porte marque/prix incrustés dans
    le MP4. On partage donc la structure réutilisable (template parent,
    prompt nettoyé, format, couleur, emplacements logo/texte/prix) ; le
    réutilisateur réincruste SA marque, SON prix, SA photo sur le master
    parent. Jamais le produit/marque d'un client présenté comme celui
    d'un autre. Seul un master propre (--clean-master) partage son clip.
  - LICENCE shadowx-common-v1 : réutilisation dans ShadowX pour créer ses
    propres vidéos commerciales ; revente/redistribution du template brut
    interdite ; révocation possible à tout moment pour les réutilisations
    futures (les exports déjà livrés restent valides).
  - COÛT GPU 0 : réutiliser un template partagé = hit cache, aucune
    génération, aucune dépense.

Fichiers :
  data/common-library.json   vue commune anonymisée (partageable)
  data/share-consents.json   registre privé local (hash utilisateur,
                             consentements, révocations) — jamais exposé
  data/share-events.jsonl    journal anonymisé (pseudonymes seulement)
"""
import hashlib, json, re, subprocess, sys
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent if HERE.name == "src" else HERE
CACHE = ROOT if HERE.name == "src" else HERE.parent
INDEX = ROOT / "data/index.json"
COMMON = ROOT / "data/common-library.json"
RIGHTS_CATALOG = ROOT / "data/rights-catalog.json"
CONSENTS = ROOT / "data/share-consents.json"
EVENTS = ROOT / "data/share-events.jsonl"
LICENSE = "shadowx-common-v1"
# Champs jamais exposés dans la vue commune.
PRIVATE_FIELDS = ("brand", "price", "old_price", "promo", "photo", "logo",
                  "phone", "whatsapp", "email", "url", "subtitle")


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def pseudonym(user_id):
    """Pseudonyme stable non réversible pour l'affichage commun."""
    return "u-" + hashlib.sha256(("shadowx:" + str(user_id)).encode()).hexdigest()[:8]


def _load(path, default):
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else default


def _save(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(path)  # écriture atomique


def _event(event):
    EVENTS.parent.mkdir(parents=True, exist_ok=True)
    with EVENTS.open("a", encoding="utf-8") as f:
        f.write(json.dumps({"at": now(), **event}, ensure_ascii=False) + "\n")


def scrub(text, secrets=()):
    """Retire marques connues, e-mails, téléphones, URLs d'un texte partagé."""
    out = text or ""
    for s in secrets:
        if s and len(str(s)) > 2:
            out = re.sub(re.escape(str(s)), "[marque]", out, flags=re.I)
    out = re.sub(r"[\w.+-]+@[\w-]+\.[\w.]+", "[e-mail]", out)
    out = re.sub(r"https?://\S+|www\.\S+", "[lien]", out)
    out = re.sub(r"\b[\w-]+\.(?:com|fr|shop|store|net|io)\b", "[site]", out, flags=re.I)
    out = re.sub(r"(?:assets|clips|exports)/[\w./-]+", "[fichier]", out)
    out = re.sub(r"(?:\+?\d[\s.-]?){8,}\d", "[téléphone]", out)
    out = re.sub(r"\b\d+[.,]\d{2}\s*€", "[prix]", out)
    return out.strip()


def _template(idx, tid):
    for t in idx.get("templates", []):
        if t.get("id") == tid:
            return t
    raise SystemExit(f"template introuvable: {tid}")


def anonymized_entry(t, contributor, *, clean_master=False, extra_secrets=()):
    """Vue commune d'un template : structure seulement, zéro donnée client."""
    variant = t.get("variant") or {}
    secrets = [variant.get("brand"), t.get("brand"), *extra_secrets]
    title = scrub(t.get("title_fr") or t["id"], secrets)
    entry = {
        "shared_id": "shared-" + t["id"],
        "source_template": t["id"],
        "parent_template": t.get("parent_template"),
        "title_fr": title,
        "category": t.get("category", "e-commerce"),
        "format": t.get("format", "9:16"),
        "duration_s": t.get("duration_s"),
        "keywords": t.get("keywords", []),
        "overlay_slots": t.get("overlay_slots", ["logo", "texte", "prix"]),
        "structure": {  # paramètres réutilisables, aucun champ privé
            "color": variant.get("color"),
            "format": variant.get("format") or t.get("format", "9:16"),
        },
        "prompt_fr": scrub(t.get("prompt_fr") or "", secrets)[:600],
        "contributor": contributor,
        "license": LICENSE,
        "asset": "clean_master_clip" if clean_master else "structure_only",
        "clip": t.get("preview") if clean_master else None,
        "reuse_note": ("Master propre partagé : clip réutilisable tel quel, "
                       "réincruster sa marque/prix/photo."
                       if clean_master else
                       "Structure partagée : réutilisation via le template "
                       "parent, réincruster sa marque/prix/photo. Le MP4 "
                       "d'origine (marque incrustée) n'est pas exposé."),
        "stats": {"reuses": 0, "last_reused_at": None},
        "shared_at": now(),
    }
    blob = json.dumps(entry, ensure_ascii=False)
    for field in PRIVATE_FIELDS:
        val = variant.get(field)
        if val and len(str(val)) > 3 and str(val) in blob:
            raise SystemExit(f"fuite champ privé {field} dans la vue commune, partage refusé")
    return entry


def rights_approved(template):
    """Partage seulement après approbation droits : asset du catalogue
    (par sha256 du template ou asset_id = template id) au statut approuve
    et classe non bloquée. Attestation seule ne suffit plus."""
    cat = _load(RIGHTS_CATALOG, {"assets": {}})
    sha = template.get("sha256")
    for aid, a in cat.get("assets", {}).items():
        rec = (a.get("rights_records") or [{}])[-1]
        shas = {v.get("sha256") for v in a.get("versions", [])}
        if (sha and sha in shas) or aid == template.get("id"):
            return a.get("status") == "approuve" and rec.get("class") != "Bloque"
    return False

def share(template_id, user_id, *, consent=False, rights_attested=False,
          clean_master=False):
    if not consent:
        raise SystemExit("refusé : consentement explicite requis (--consent). "
                         "Privé par défaut, rien n'est partagé sans l'accord du créateur.")
    if not rights_attested:
        raise SystemExit("refusé : attestation de droits requise (--rights-attested) : "
                         "photo/musique/stock détenus ou licence autorisant la réutilisation ShadowX.")
    idx = _load(INDEX, {})
    t = _template(idx, template_id)
    if not rights_approved(t):
        raise SystemExit("refusé : partage seulement après approbation droits "
                         "(revue humaine, statut approuve au catalogue). "
                         "Quarantaine/non revu = privé.")
    pseudo = pseudonym(user_id)
    common = _load(COMMON, {"library": "shadowx-common", "license": LICENSE, "entries": []})
    shared_id = "shared-" + template_id
    if any(e["shared_id"] == shared_id for e in common["entries"]):
        return {"shared": False, "reason": "déjà dans la bibliothèque commune",
                "shared_id": shared_id}
    known_brands = {(x.get("variant") or {}).get("brand")
                    for x in idx.get("templates", [])}
    entry = anonymized_entry(t, pseudo, clean_master=clean_master,
                             extra_secrets=[b for b in known_brands if b])
    common["entries"].append(entry)
    common["entries_count"] = len(common["entries"])
    common["updated_at"] = now()
    _save(COMMON, common)
    reg = _load(CONSENTS, {"consents": []})
    reg["consents"].append({
        "user_hash": pseudo, "template_id": template_id, "shared_id": shared_id,
        "consent": True, "rights_attested": True, "license": LICENSE,
        "clean_master": clean_master, "at": now(), "revoked_at": None})
    _save(CONSENTS, reg)
    _event({"event": "shared", "shared_id": shared_id, "contributor": pseudo,
            "asset": entry["asset"]})
    return {"shared": True, "shared_id": shared_id, "contributor": pseudo,
            "asset": entry["asset"], "common_entries": len(common["entries"])}


def revoke(shared_id, user_id):
    pseudo = pseudonym(user_id)
    common = _load(COMMON, {"entries": []})
    entry = next((e for e in common["entries"] if e["shared_id"] == shared_id), None)
    if not entry:
        raise SystemExit(f"entrée commune introuvable: {shared_id}")
    if entry["contributor"] != pseudo:
        raise SystemExit("refusé : seul le contributeur peut révoquer son partage.")
    common["entries"] = [e for e in common["entries"] if e["shared_id"] != shared_id]
    common["entries_count"] = len(common["entries"])
    common["updated_at"] = now()
    _save(COMMON, common)
    reg = _load(CONSENTS, {"consents": []})
    for c in reg["consents"]:
        if c["shared_id"] == shared_id and not c.get("revoked_at"):
            c["revoked_at"] = now()
    _save(CONSENTS, reg)
    _event({"event": "revoked", "shared_id": shared_id, "contributor": pseudo})
    return {"revoked": True, "shared_id": shared_id,
            "note": "réutilisations futures bloquées ; exports déjà livrés inchangés"}


def list_common(query=""):
    common = _load(COMMON, {"entries": []})
    entries = common["entries"]
    if query:
        q = query.lower()
        entries = [e for e in entries
                   if q in json.dumps(e, ensure_ascii=False).lower()
                   or any(w in json.dumps(e, ensure_ascii=False).lower()
                          for w in q.split())]
    return entries


def reuse(shared_id, user_id, *, brand, title, price, photo="", color="",
          subtitle="", out=None):
    """Utilisateur B réutilise le template partagé par A : hit cache, coût GPU 0.
    Sa marque/prix/photo sont réincrustés sur le master parent ; son export
    entre au cache privé (croissance) mais n'est PAS partagé sans son
    propre consentement."""
    common = _load(COMMON, {"entries": []})
    entry = next((e for e in common["entries"] if e["shared_id"] == shared_id), None)
    if not entry:
        raise SystemExit(f"entrée commune introuvable ou révoquée: {shared_id}")
    # Re-contrôle à chaque réutilisation : droits révoqués ou
    # consentement retiré après partage = refus, jamais servi.
    consents = _load(CONSENTS, {"consents": []}).get("consents", [])
    consent = next((c for c in consents
                    if c.get("shared_id") == shared_id), None)
    if consent is not None and (consent.get("revoked_at")
                                or consent.get("consent") is not True):
        raise SystemExit("consentement révoqué : réutilisation refusée")
    if not rights_approved(entry.get("source_template") or ""):
        raise SystemExit("droits non approuvés/revoqués : "
                         "réutilisation refusée")
    base = entry.get("parent_template") or entry["source_template"]
    out = out or str(HERE / f"exports/reuse-{shared_id}-{pseudonym(user_id)}.mp4")
    cmd = [sys.executable, str(HERE / "shadowx.py"), "personalize",
           "--template", base, "--template-id", base,
           "--brand", brand, "--title", title, "--price", price,
           "--color", color or entry["structure"].get("color") or "#7C2D4E",
           "--format", entry["structure"].get("format") or "9:16",
           "--subtitle", subtitle, "--out", out,
           "--prompt", f"Réutilisation commune {shared_id} (licence {LICENSE})"]
    if photo:
        cmd += ["--photo", photo]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode:
        raise SystemExit(f"réutilisation échec: {r.stderr[-800:]}")
    entry["stats"]["reuses"] += 1
    entry["stats"]["last_reused_at"] = now()
    common["updated_at"] = now()
    _save(COMMON, common)
    _event({"event": "reused", "shared_id": shared_id,
            "contributor": entry["contributor"], "reuser": pseudonym(user_id),
            "reuse_cost_gpu": 0})
    return {"reused": True, "shared_id": shared_id, "base_template": base,
            "contributor": entry["contributor"], "reuser": pseudonym(user_id),
            "export": out, "reuse_cost_gpu": 0,
            "note": "export privé par défaut : non partagé sans consentement du réutilisateur"}


def stats():
    common = _load(COMMON, {"entries": []})
    entries = common["entries"]
    return {
        "common_entries": len(entries),
        "contributors": len({e["contributor"] for e in entries}),
        "total_reuses": sum(e["stats"]["reuses"] for e in entries),
        "generations_saved": sum(e["stats"]["reuses"] for e in entries),
        "reuse_cost_gpu": 0,
        "license": LICENSE,
        "top_shared": sorted(
            ({"shared_id": e["shared_id"], "title_fr": e["title_fr"],
              "contributor": e["contributor"], "reuses": e["stats"]["reuses"]}
             for e in entries), key=lambda x: -x["reuses"])[:10],
    }


def seed_base_catalogue():
    """Templates de base approuvés droits seulement : sans approbation au
    catalogue, seed = 0 (partage après approbation, jamais avant)."""
    idx = _load(INDEX, {})
    added = 0
    for t in idx.get("templates", []):
        if t.get("status") == "variant_cache":
            continue  # variante client : privée par défaut
        try:
            rep = share(t["id"], "shadowx-base", consent=True,
                        rights_attested=True, clean_master=False)
            added += 1 if rep.get("shared") else 0
        except SystemExit:
            continue
    return {"seeded": added, **stats()}


if __name__ == "__main__":
    print(json.dumps(stats(), ensure_ascii=False, indent=2))
