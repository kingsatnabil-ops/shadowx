#!/usr/bin/env python3
"""ShadowX — catalogue de droits selon Build (21 déc. 2026), local, rien publié.

Cœur = AssetVersion immuable (SHA-256) + RightsRecord immuable + ProvenanceEvent
append-only. Statuts: quarantaine -> revue -> approuve/rejete/revoque.
Classes: Original | Vert | Bloque. Principe central: inconnu = bloqué.
Export bloqué si un élément est révoqué, non approuvé, Bloqué, ou droits
insuffisants (commercial/modifiable/sous-licence selon l'usage).
Commandes: ingest, review, approve, reject, revoke, classify, list, show,
           export-check, credits, migrate, stats, demo
"""
import argparse, hashlib, json, os, re, sys, tempfile, time, unicodedata
from pathlib import Path

HERE = Path(__file__).resolve().parent
DATA = (HERE.parent if HERE.name == "src" else HERE) / "data"
CATALOG = DATA / "rights-catalog.json"
PROVENANCE = DATA / "provenance.jsonl"

STATUSES = {"quarantaine", "revue", "approuve", "rejete", "revoque"}
TRANSITIONS = {  # revue humaine obligatoire avant approbation
    "quarantaine": {"revue", "rejete"},
    "revue": {"approuve", "rejete", "quarantaine"},
    "approuve": {"revoque"},
    "rejete": {"quarantaine"},
    "revoque": set(),  # terminal: nouvelle version/droits requis
}
# Licences pouvant être Vert SI commercial+modifiable+sous-licence attestés.
GREEN_LICENSES = {"cc0", "cc0-1.0", "cc-by", "cc-by-4.0", "mit", "mit-license", "bsd", "bsd-2-clause",
                  "bsd-3-clause", "isc", "apache-2.0", "domaine-public"}
# Licences conditionnelles: jamais Vert sans snapshot licence + sous-licence explicite.
CONDITIONAL = {"pexels", "pixabay", "unsplash", "wikimedia-cc0", "wikimedia-cc-by"}
ORIGINAL_LICENSES = {"own", "original", "interne", "consentement-ecrit"}
BLOCK_PATTERNS = [r"\bnc\b", r"non[- ]commercial", r"\bnd\b", r"no[- ]derivatives",
                  r"\bsa\b", r"share[- ]?alike", r"\bgpl\b", r"\bagpl\b", r"lgpl"]
KINDS = {"video", "photo", "musique", "prompt", "script", "voix", "sous-titres",
         "template", "police", "code", "autre"}

def norm(s):
    s = unicodedata.normalize("NFKD", str(s or "").lower())
    s = "".join(c for c in s if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9.\- ]", " ", s)).strip().replace(" ", "-")

def sha256_file(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()

def load_catalog(path=CATALOG):
    if Path(path).exists():
        return json.loads(Path(path).read_text(encoding="utf-8"))
    return {"schema": "shadowx-rights-v1", "assets": {}}

def save_catalog(cat, path=CATALOG):
    path = Path(path); path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(cat, ensure_ascii=False, indent=2, sort_keys=True), encoding="utf-8")
    os.replace(tmp, path)  # atomique

def provenance(event, asset_id, detail, path=PROVENANCE):
    rec = {"ts": time.time(), "event": event, "asset_id": asset_id, "detail": detail}
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a", encoding="utf-8") as f:  # append-only, jamais réécrit
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    return rec

def classify(rights):
    """Retourne (classe, raisons). Inconnu = Bloqué, toujours."""
    reasons = []
    lic = norm(rights.get("license"))
    if not lic or lic in {"inconnu", "unknown", "none"}:
        return "Bloque", ["licence absente/inconnue"]
    if any(re.search(p, lic) for p in BLOCK_PATTERNS):
        return "Bloque", [f"licence contaminante/restrictive: {lic} (NC/ND/SA/GPL)"]
    if rights.get("person_recognizable") and not rights.get("person_release"):
        return "Bloque", ["personne reconnaissable sans autorisation"]
    if rights.get("voice_cloned") or rights.get("impersonation"):
        return "Bloque", ["voix clonée/impersonation interdite"]
    if rights.get("embedded_music_uncertain"):
        return "Bloque", ["musique incrustée incertaine"]
    if rights.get("territory_unclear"):
        return "Bloque", ["territoire flou"]
    if lic in ORIGINAL_LICENSES:
        if lic == "consentement-ecrit" and not rights.get("consent_written"):
            return "Bloque", ["consentement écrit manquant"]
        return "Original", ["créé en interne / propre, droits détenus"]
    if lic in CONDITIONAL and not (rights.get("license_snapshot") and rights.get("sublicense")):
        return "Bloque", [f"{lic}: snapshot licence + sous-licence explicite requis (Build)"]
    if lic in GREEN_LICENSES or lic in CONDITIONAL:
        missing = [k for k in ("commercial", "modifiable", "sublicense") if not rights.get(k)]
        if missing:
            return "Bloque", [f"droits insuffisants, manquant: {','.join(missing)}"]
        return "Vert", ["commercial + modifiable + sous-licenciable attestés"]
    return "Bloque", [f"licence non reconnue: {lic}"]

def ingest(cat, asset_id, kind, file_path=None, content=None, rights=None,
           source="", actor="local", prov_path=PROVENANCE):
    """Dépôt privé en quarantaine. Version immuable identifiée par hash."""
    rights = dict(rights or {})
    if kind not in KINDS:
        raise SystemExit(f"REFUS kind inconnu: {kind} (autorisés {sorted(KINDS)})")
    if file_path:
        p = Path(file_path)
        if not p.exists():
            raise SystemExit(f"REFUS fichier absent: {p}")
        sha, size, name = sha256_file(p), p.stat().st_size, p.name
    elif content is not None:
        raw = content.encode() if isinstance(content, str) else content
        sha, size, name = hashlib.sha256(raw).hexdigest(), len(raw), asset_id
    else:
        raise SystemExit("REFUS: fichier ou contenu requis (hash impossible = inconnu = bloqué)")
    asset = cat["assets"].setdefault(asset_id, {
        "id": asset_id, "kind": kind, "status": "quarantaine",
        "versions": [], "rights_records": [], "created_ts": time.time()})
    if asset["kind"] != kind:
        raise SystemExit(f"REFUS asset {asset_id} déjà kind={asset['kind']}, reçu {kind}")
    # Déduplication: même hash = même version immuable, aucun recopiage.
    # MAIS des droits différents créent un nouveau RightsRecord + quarantaine
    # (sinon un asset bloqué faute de licence resterait bloqué à vie).
    if any(v["sha256"] == sha for v in asset["versions"]):
        last = asset["rights_records"][-1] if asset["rights_records"] else None
        if last and last.get("rights") == rights and last.get("source") == source:
            provenance("ingest_dedup", asset_id, {"sha256": sha, "actor": actor}, prov_path)
            return {"dedup": True, "asset_id": asset_id, "sha256": sha, "status": asset["status"]}
        cls, reasons = classify(rights)
        asset["rights_records"].append(
            {"record": len(asset["rights_records"]) + 1, "version_sha256": sha,
             "rights": rights, "source": source, "class": cls, "reasons": reasons,
             "ts": time.time(), "immutable": True})
        asset["status"] = "quarantaine"
        provenance("ingest_rights_updated", asset_id,
                   {"sha256": sha, "class": cls, "reasons": reasons, "actor": actor}, prov_path)
        return {"dedup": True, "rights_updated": True, "asset_id": asset_id,
                "sha256": sha, "class": cls, "reasons": reasons, "status": "quarantaine"}
    version = {"version": len(asset["versions"]) + 1, "sha256": sha, "size": size,
               "file": name, "ts": time.time(), "immutable": True,
               "exif_stripped": bool(rights.pop("exif_stripped", False))}
    asset["versions"].append(version)
    cls, reasons = classify(rights)
    record = {"record": len(asset["rights_records"]) + 1, "version_sha256": sha,
              "rights": rights, "source": source, "class": cls, "reasons": reasons,
              "ts": time.time(), "immutable": True}
    asset["rights_records"].append(record)
    # Toute nouvelle version repasse en quarantaine (revue requise).
    asset["status"] = "quarantaine"
    provenance("ingest_quarantaine", asset_id,
               {"sha256": sha, "class": cls, "reasons": reasons, "actor": actor}, prov_path)
    return {"asset_id": asset_id, "sha256": sha, "class": cls, "reasons": reasons,
            "status": "quarantaine"}

def current(cat, asset_id):
    a = cat["assets"].get(asset_id)
    if not a:
        return None, None, None
    v = a["versions"][-1] if a["versions"] else None
    r = a["rights_records"][-1] if a["rights_records"] else None
    return a, v, r

def transition(cat, asset_id, to, actor="revue-humaine", note="", prov_path=PROVENANCE):
    a, v, r = current(cat, asset_id)
    if not a:
        raise SystemExit(f"REFUS asset inconnu: {asset_id}")
    if to not in TRANSITIONS.get(a["status"], set()):
        raise SystemExit(f"REFUS transition {a['status']} -> {to} interdite")
    if to == "approuve":
        if not r or r["class"] == "Bloque":
            raise SystemExit(f"REFUS approbation: classe Bloqué ({r['reasons'] if r else 'aucun droits'})")
        if r["class"] == "Vert" and not r["rights"].get("license_snapshot") \
                and norm(r["rights"].get("license")) not in GREEN_LICENSES:
            raise SystemExit("REFUS approbation Vert sans snapshot licence")
    old, a["status"] = a["status"], to
    provenance(f"status_{old}_to_{to}", asset_id, {"actor": actor, "note": note}, prov_path)
    return {"asset_id": asset_id, "from": old, "to": to,
            "class": r["class"] if r else "Bloque"}

def export_check(cat, asset_ids, usage="commercial"):
    """Bloque si révoqué/non approuvé/Bloqué/droits insuffisants. Générique auto."""
    problems, credits = [], []
    if not asset_ids:
        problems.append("aucun asset: export vide = bloqué (inconnu = bloqué)")
    for aid in asset_ids:
        a, v, r = current(cat, aid)
        if not a:
            problems.append(f"{aid}: inconnu = bloqué"); continue
        if a["status"] == "revoque":
            problems.append(f"{aid}: RÉVOQUÉ, export bloqué"); continue
        if a["status"] != "approuve":
            problems.append(f"{aid}: statut {a['status']} (approuvé requis)"); continue
        if not r or r["class"] == "Bloque":
            problems.append(f"{aid}: classe Bloqué {r['reasons'] if r else ''}"); continue
        if usage == "commercial" and r["class"] == "Vert" and not r["rights"].get("commercial"):
            problems.append(f"{aid}: usage commercial non couvert"); continue
        if r["rights"].get("attribution"):
            credits.append(f"{aid}: {r['rights']['attribution']}")
    return {"export_allowed": not problems, "problems": problems,
            "credits_generique": credits, "usage": usage, "assets": list(asset_ids)}

def migrate(cat, prov_path=PROVENANCE):
    """Registre existant (own/privé) -> Original quarantaine; index -> inconnu bloqué
    sauf templates déjà couverts. Rien n'est approuvé automatiquement."""
    reg_path = DATA / "rights-registry.json"
    reg = json.loads(reg_path.read_text(encoding="utf-8")) if reg_path.exists() else []
    added = 0
    for e in reg:
        aid = e.get("id") or f"registre-{e['sha256'][:12]}"
        if aid in cat["assets"]:
            continue
        rights = {"license": e.get("license", ""), "commercial": True,
                  "modifiable": True, "sublicense": bool(e.get("consent_share")),
                  "consent_written": bool(e.get("consent"))}
        # Hash déjà connu: version sans recopier le fichier.
        cls, reasons = classify(rights)
        cat["assets"][aid] = {"id": aid, "kind": "video", "status": "quarantaine",
            "versions": [{"version": 1, "sha256": e["sha256"], "size": e.get("size", 0),
                          "file": e.get("file", ""), "ts": time.time(), "immutable": True,
                          "exif_stripped": False}],
            "rights_records": [{"record": 1, "version_sha256": e["sha256"], "rights": rights,
                                "source": e.get("source", ""), "class": cls,
                                "reasons": reasons + ["privé, partage non consenti"
                                if not e.get("consent_share") else "partage consenti"],
                                "ts": time.time(), "immutable": True}],
            "created_ts": time.time()}
        provenance("migrate_registre", aid, {"class": cls}, prov_path); added += 1
    return {"migrated": added, "registry_entries": len(reg),
            "note": "quarantaine: revue humaine avant approbation, rien auto-approuvé"}

def stats(cat):
    by_status, by_class = {}, {}
    for a in cat["assets"].values():
        by_status[a["status"]] = by_status.get(a["status"], 0) + 1
        cls = a["rights_records"][-1]["class"] if a["rights_records"] else "Bloque"
        by_class[cls] = by_class.get(cls, 0) + 1
    return {"assets": len(cat["assets"]), "by_status": by_status, "by_class": by_class,
            "versions": sum(len(a["versions"]) for a in cat["assets"].values()),
            "rights_records": sum(len(a["rights_records"]) for a in cat["assets"].values())}

def demo():
    """Preuve complète sur catalogue temporaire, sans toucher au catalogue réel."""
    with tempfile.TemporaryDirectory() as td:
        prov = Path(td) / "provenance.jsonl"; cat = {"schema": "shadowx-rights-v1", "assets": {}}
        out = {}
        out["inconnu"] = ingest(cat, "demo-inconnu", "video", content="x", rights={}, prov_path=prov)
        out["nc"] = ingest(cat, "demo-nc", "photo", content="y",
                           rights={"license": "cc-by-nc", "commercial": True,
                                   "modifiable": True, "sublicense": True}, prov_path=prov)
        out["personne"] = ingest(cat, "demo-personne", "photo", content="z",
                                 rights={"license": "cc0", "commercial": True, "modifiable": True,
                                         "sublicense": True, "person_recognizable": True},
                                 prov_path=prov)
        out["vert"] = ingest(cat, "demo-vert", "photo", content="w",
                             rights={"license": "cc0", "commercial": True, "modifiable": True,
                                     "sublicense": True, "license_snapshot": "cc0-texte-archive",
                                     "attribution": "Photo CC0, source démo"}, prov_path=prov)
        out["original"] = ingest(cat, "demo-original", "template", content="t",
                                 rights={"license": "own"}, prov_path=prov)
        for aid in ("demo-vert", "demo-original"):
            transition(cat, aid, "revue", prov_path=prov)
            transition(cat, aid, "approuve", prov_path=prov)
        out["export_ok"] = export_check(cat, ["demo-vert", "demo-original"])
        out["export_bloque_inconnu"] = export_check(cat, ["demo-vert", "demo-inconnu"])
        out["export_bloque_quarantaine"] = export_check(cat, ["demo-nc"])
        transition(cat, "demo-vert", "revoque", note="retrait démo", prov_path=prov)
        out["export_bloque_revoque"] = export_check(cat, ["demo-vert", "demo-original"])
        try:
            transition(cat, "demo-inconnu", "revue", prov_path=prov)
            transition(cat, "demo-inconnu", "approuve", prov_path=prov)
            out["approbation_bloque_refusee"] = False
        except SystemExit:
            out["approbation_bloque_refusee"] = True
        out["dedup"] = ingest(cat, "demo-original", "template", content="t",
                              rights={"license": "own"}, prov_path=prov)
        out["stats"] = stats(cat)
        out["provenance_events"] = len(prov.read_text(encoding="utf-8").splitlines())
        assert out["export_ok"]["export_allowed"] and out["export_ok"]["credits_generique"]
        assert not out["export_bloque_inconnu"]["export_allowed"]
        assert not out["export_bloque_revoque"]["export_allowed"]
        assert out["approbation_bloque_refusee"] and out["dedup"]["dedup"]
        assert out["inconnu"]["class"] == out["nc"]["class"] == out["personne"]["class"] == "Bloque"
        print(json.dumps(out, ensure_ascii=False, indent=2))
        print("DEMO OK: inconnu/NC/personne bloqués, Vert+Original approuvés exportent, révoqué bloque")

def main():
    ap = argparse.ArgumentParser(); sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("ingest"); s.add_argument("asset_id"); s.add_argument("--kind", required=True)
    s.add_argument("--file", default=""); s.add_argument("--license", default="")
    s.add_argument("--source", default=""); s.add_argument("--attribution", default="")
    for f in ("commercial", "modifiable", "sublicense", "license-snapshot",
              "person-recognizable", "person-release", "embedded-music-uncertain",
              "territory-unclear", "consent-written", "exif-stripped"):
        s.add_argument(f"--{f}", action="store_true")
    for c in ("review", "approve", "reject", "revoke"):
        s = sub.add_parser(c); s.add_argument("asset_id"); s.add_argument("--note", default="")
    s = sub.add_parser("export-check"); s.add_argument("asset_ids", nargs="+")
    sub.add_parser("list"); sub.add_parser("stats"); sub.add_parser("migrate"); sub.add_parser("demo")
    s = sub.add_parser("show"); s.add_argument("asset_id")
    a = ap.parse_args()
    if a.cmd == "demo":
        demo(); return
    cat = load_catalog()
    if a.cmd == "ingest":
        rights = {"license": a.license, "commercial": a.commercial, "modifiable": a.modifiable,
                  "sublicense": a.sublicense, "license_snapshot": a.license_snapshot,
                  "person_recognizable": a.person_recognizable, "person_release": a.person_release,
                  "embedded_music_uncertain": a.embedded_music_uncertain,
                  "territory_unclear": a.territory_unclear, "consent_written": a.consent_written,
                  "exif_stripped": a.exif_stripped, "attribution": a.attribution}
        print(json.dumps(ingest(cat, a.asset_id, a.kind, file_path=a.file or None,
                                rights=rights, source=a.source), ensure_ascii=False))
    elif a.cmd in ("review", "approve", "reject", "revoke"):
        to = {"review": "revue", "approve": "approuve", "reject": "rejete", "revoke": "revoque"}[a.cmd]
        print(json.dumps(transition(cat, a.asset_id, to, note=a.note), ensure_ascii=False))
    elif a.cmd == "export-check":
        res = export_check(cat, a.asset_ids); print(json.dumps(res, ensure_ascii=False, indent=2))
        save_catalog(cat); sys.exit(0 if res["export_allowed"] else 1)
    elif a.cmd == "migrate":
        print(json.dumps(migrate(cat), ensure_ascii=False))
    elif a.cmd == "list":
        for aid, asset in sorted(cat["assets"].items()):
            cls = asset["rights_records"][-1]["class"] if asset["rights_records"] else "Bloque"
            print(f"{aid}\t{asset['kind']}\t{asset['status']}\t{cls}")
        return
    elif a.cmd == "show":
        print(json.dumps(cat["assets"].get(a.asset_id, {"error": "inconnu = bloqué"}),
                         ensure_ascii=False, indent=2)); return
    elif a.cmd == "stats":
        print(json.dumps(stats(cat), ensure_ascii=False, indent=2)); return
    save_catalog(cat)

if __name__ == "__main__":
    main()
