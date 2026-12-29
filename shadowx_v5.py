#!/usr/bin/env python3
"""ShadowX v5 — version unifiée locale (2026-12-27).

Ordre Nabil : « prépare ça toi même » après l'interruption Grok Build
(limite gratuite). Cette version rassemble, en un seul point d'entrée
testé, tout ce qui a été dit et ajouté :

- cache qui se nourrit : chaque clip généré (Vol.14, Gemini/Flow,
  Claude/ChatGPT, agents) est enregistré, haché, mis en quarantaine
  QC, et n'entre au cache servable qu'après verdict GO ;
- auto-apprentissage automatique : audit réel du cache, besoins
  scorés/dédupliqués, nouveaux modèles proposés, jobs L3 gratuits
  bornés (paid=false), verdict -> règle bloquante ;
- technique : 54 techniques cataloguées/scorées, bandit UCB,
  embeddings locaux, valeur cache, active learning, calibration QC,
  manifeste LoRA ;
- 13 verticales + 37 capacités (distribution, confiance, production,
  domaines) avec bloqueurs durs par domaine ;
- QC sans défaut : porte défauts, nouveauté bloquante, étiquettes
  L0-L3 calculées depuis les faits (montage != génération).

Limites honnêtes : aucun GPU local, aucun pixel/voix nouveau fabriqué
ici. Nouveau visage/réplique = L3 Gemini/Flow/Wan gratuit, puis
ingestion QC. Rien publié, 0 €, aucun achat automatique.
"""
import argparse
import hashlib
import json
import py_compile
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

VERSION = "5.0.0"
CODENAME = "cache-autonome"
OUT = ROOT / "exports" / "v5"
FEED_STATE = ROOT / "data" / "v5-feed.json"
V5_STATE = ROOT / "data" / "v5-state.json"

INVARIANTS = [
    "montage/compositing != génération (étiquette L0-L3 calculée)",
    "nouveau visage/voix = L3 gratuit + QC, jamais fabriqué localement",
    "voix Gemini exacte de la banque, jamais TTS/clone de remplacement",
    "sous-titres = voix mot pour mot (التكشيطة/المدمة protégés)",
    "doublon de réplique refusé, nouveauté mesurée bloquante",
    "personnage requires_cache_face jamais servi avant visage GO",
    "droits inconnus = bloqué/quarantaine, consentement pour le partage",
    "paid=false partout, aucun achat, rien publié sans feu vert",
    "chaque clip généré nourrit le cache après QC GO seulement",
    "défaut constaté = règle bloquante permanente (auto-learn)",
    "chaque génération et chaque utilisation met à jour "
    "l'auto-apprentissage (scores, leçons, prochain seed)",
]

AGENT_ROLES = {
    "claude_chatgpt": "scénarios + prompts via MCP ShadowX (19 outils)",
    "grok_build": "code de régénération (limite gratuite, non vérifié)",
    "gemini_flow": "clips L3 gratuits (visages/voix nouveaux)",
    "agents_locaux": "QC, atomisation, audit, auto-apprentissage",
    "nabil": "verdict final réalisme + feu vert publication/dépense",
}


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _atomic(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    tmp.replace(path)


def _load(path, default):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except Exception:
        return default


def label_level(facts):
    """Étiquette L0-L3 calculée depuis les faits, jamais déclarée.

    facts: exact_cache, same_dialogue_variant, recomposition,
    new_face, new_voice_line, generated_pixels.
    """
    f = facts or {}
    if f.get("new_face") or f.get("new_voice_line") \
            or f.get("generated_pixels"):
        return {"level": "L3", "label": "génération vraie",
                "provider": "gemini/flow/wan gratuit",
                "paid": False}
    if f.get("exact_cache"):
        return {"level": "L0", "label": "cache exact",
                "provider": "cache", "paid": False}
    if f.get("same_dialogue_variant"):
        return {"level": "L1", "label": "variante cache, même dialogue",
                "provider": "cache", "paid": False}
    return {"level": "L2", "label": "recomposition cache, pas génération",
            "provider": "cache", "paid": False}


def module_inventory(root=ROOT):
    """Inventaire haché des modules shadowx_*.py (preuve de version)."""
    mods = []
    for p in sorted(Path(root).glob("shadowx_*.py")):
        data = p.read_bytes()
        mods.append({"module": p.name, "bytes": len(data),
                     "sha256": hashlib.sha256(data).hexdigest()})
    return mods


def status(root=ROOT):
    """État réel v5 : doctor, QC, catalogues, audit cache. Aucun chiffre
    inventé : tout est lu depuis les modules/fichiers existants."""
    import shadowx_autolearn_needs as needs_mod
    import shadowx_defect_solutions as defect
    import shadowx_doctor as doctor
    import shadowx_plus as plus
    import shadowx_tech_autolearn as tech
    import shadowx_verticales as vert

    doc = doctor.run_doctor()
    audit = needs_mod.audit_cache(root)
    audit.pop("known_text", None)
    techniques = tech.catalogue()
    return {
        "version": VERSION, "codename": CODENAME, "at": now(),
        "paid": False, "publie": False, "local_only": True,
        "doctor": {"ok": doc.get("ok"), "verdict": doc.get("verdict"),
                   "checks": len(doc.get("checks", [])),
                   "critical_failures": doc.get("critical_failures"),
                   "warnings": doc.get("warnings")},
        # Même vérité que doctor/shadowx_stats : cache_counts du doctor
        # (clips = liste index.clips, preview étiqueté à part).
        "cache_counts": doc.get("cache_counts"),
        "qc_defauts": defect.status(),
        "qc_logique_pro": __import__(
            "shadowx_qc_logique_pro").status(),
        "nouvelles_videos": __import__(
            "shadowx_new_video").doctor(),
        "claude_max": __import__("shadowx_claude_max").doctor(),
        "outils_cartoon": __import__(
            "shadowx_outils_cartoon").doctor(),
        # RAEA/RunPod/Higgsfield : catalogue/routage seulement,
        # paid=false par défaut, refus dépense sans oui explicite.
        "fournisseurs_gpu": __import__(
            "shadowx_fournisseurs_gpu").doctor(),
        "auto_apprentissage": __import__(
            "shadowx_auto_apprentissage").doctor(),
        # CacheX complet : registre unifié, décision L0-L3,
        # cycle QC/droits/consentement/partage/révocation.
        "cachex": __import__("shadowx_cachex").doctor(),
        "extraction_modification": __import__(
            "shadowx_extract_modify").status(),
        "catalogues": {
            "techniques": len(techniques),
            "techniques_presentes": sum(
                1 for t in techniques if t["statut"] == "present"),
            "techniques_partielles": sum(
                1 for t in techniques if t["statut"] == "partial"),
            "techniques_manquantes": sum(
                1 for t in techniques if t["statut"] == "missing"),
            "verticales": len(vert.catalogue()),
            "capacites": len(plus.catalogue()),
            "modules": len(module_inventory(root)),
        },
        "audit_cache": audit,
        "invariants": INVARIANTS,
        "roles_agents": AGENT_ROLES,
    }


def plan(request, brief="", flags=None, facts=None):
    """Route une demande : verticale, capacité, ou plan générique cache
    d'abord avec étiquette L calculée et portes QC."""
    import shadowx_plus as plus
    import shadowx_verticales as vert

    flags = flags or {}
    level = label_level(facts)
    verticales = {v["verticale"] for v in vert.catalogue()}
    capacites = {c["capacite"] for c in plus.catalogue()}
    if request in verticales:
        base = vert.plan(request, brief=brief, flags=flags)
        kind = "verticale"
    elif request in capacites:
        base = plus.plan(request, brief=brief, flags=flags)
        kind = "capacite"
    else:
        base = {
            "demande": request, "brief": brief,
            "strategie": "cache d'abord (hit = coût GPU 0), sinon job "
                         "L3 gratuit borné, ingestion QC, cache nourri",
            "qc_bloquant": ["doublon refusé", "nouveauté mesurée",
                            "sous-titres = voix",
                            "lip-sync mesuré si bouche visible",
                            "droits vérifiés ou quarantaine"],
            "bloque": False, "raison_blocage": None,
            "paid": False, "publie": False,
        }
        kind = "generique"
    return {"version": VERSION, "kind": kind, **base, "niveau": level}


def feed_cache(path, source, title="", state_path=FEED_STATE):
    """Nourrir le cache : enregistrer un clip généré (Vol.14, Gemini,
    agent...) en quarantaine QC. Jamais servable avant verdict GO.
    Déduplication SHA-256 : ré-enregistrer le même fichier = même entrée.
    """
    p = Path(path)
    if not p.is_file():
        raise FileNotFoundError(f"fichier introuvable: {path}")
    sha = hashlib.sha256(p.read_bytes()).hexdigest()
    state = _load(state_path, {"schema": "shadowx-v5-feed-1",
                                "entries": {}})
    entry_id = "feed-" + sha[:16]
    learn_dir = None if Path(state_path).parent == ROOT / "data" else \
        Path(state_path).parent / "auto-apprentissage"
    if entry_id in state["entries"]:
        try:
            import shadowx_auto_apprentissage as apprentissage
            learned = apprentissage.observe(
                "use", "feed-cache", False,
                features={"tool": "feed_cache", "provider": source,
                          "cache": "duplicate", "outcome": "duplicate"},
                metrics={"bytes": p.stat().st_size},
                defects=["duplicate_refused"], state_dir=learn_dir)
        except Exception as exc:
            learned = {"ok": False, "learned": False, "error": str(exc)}
        return {"entry": state["entries"][entry_id], "duplicate": True,
                "servable": False, "auto_apprentissage": learned}
    entry = {
        "id": entry_id, "path": str(p), "source": source,
        "title": title, "sha256": sha, "bytes": p.stat().st_size,
        "status": "pending_qc", "servable": False,
        "registered_at": now(), "paid": False,
        "next": "QC (doublon, nouveauté, lip-sync, droits, identité) "
                "puis entrée cache seulement si GO",
    }
    state["entries"][entry_id] = entry
    _atomic(state_path, state)
    try:
        import shadowx_auto_apprentissage as apprentissage
        learned = apprentissage.observe(
            "use", "feed-cache", True,
            features={"tool": "feed_cache", "provider": source,
                      "cache": "pending-qc", "outcome": "registered"},
            metrics={"bytes": entry["bytes"]}, state_dir=learn_dir)
    except Exception as exc:
        learned = {"ok": False, "learned": False, "error": str(exc)}
    return {"entry": entry, "duplicate": False, "servable": False,
            "auto_apprentissage": learned}


def cycle(max_jobs=5, quota=5, root=ROOT):
    """Un cycle d'auto-apprentissage complet et borné : audit -> besoins
    -> nouveaux modèles -> jobs L3 gratuits -> plan quota -> prochain
    clip à générer (active learning). Idempotent via run_once."""
    import shadowx_autolearn_needs as needs_mod
    import shadowx_plus as plus
    import shadowx_tech_autolearn as tech

    result = needs_mod.run_once(root=root, max_jobs=max_jobs)
    queue = result["queue"]
    scores = {n["id"]: n["score"] for n in result["needs"]}
    quota_jobs = [{"id": j["job_id"], "cout": 1,
                   "score": scores.get(j.get("need_id"), 0)}
                  for j in queue]
    report = {
        "version": VERSION, "at": now(), "paid": False, "publie": False,
        "besoins": len(result["needs"]),
        "nouveaux_jobs": [j["job_id"] for j in result["new_jobs"]],
        "jobs_en_file": len(queue),
        "nouveaux_modeles": [m["id"] for m in result["models"]],
        "prochain_clip": tech.next_generation(result["needs"]),
        "plan_quota": plus.quota_plan(quota_jobs, quota),
        "rapport_besoins": result["report"],
    }
    out = Path(root) / "exports" / "v5"
    out.mkdir(parents=True, exist_ok=True)
    _atomic(out / "cycle.json", report)
    lines = [
        f"# ShadowX v{VERSION} — cycle auto-apprentissage",
        "",
        f"{report['at']} · 0 € · rien publié · budget {max_jobs} jobs/run",
        f"- Besoins détectés : {report['besoins']}",
        f"- Nouveaux jobs L3 gratuits : {len(report['nouveaux_jobs'])}",
        f"- Jobs en file : {report['jobs_en_file']}",
        f"- Nouveaux modèles proposés : "
        f"{', '.join(report['nouveaux_modeles']) or 'aucun'}",
        f"- Prochain clip (gain d'info max) : {report['prochain_clip']}",
        "",
        "Limite honnête : la boucle décide/prépare ; nouveau visage/"
        "réplique = L3 Gemini/Flow gratuit + ingestion QC.",
    ]
    (out / "CYCLE.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return report


def release_check(root=ROOT):
    """Vérification de version : compilation de tous les modules, doctor,
    porte défauts, catalogues, manifeste haché. GO seulement si tout vert.
    """
    root = Path(root)
    compile_errors = []
    for p in sorted(root.glob("shadowx_*.py")):
        try:
            py_compile.compile(str(p), doraise=True)
        except Exception as e:  # noqa: BLE001 - rapporté, pas masqué
            compile_errors.append({"module": p.name, "error": str(e)[:300]})
    st = status(root)
    checks = {
        "compilation_modules": not compile_errors,
        "doctor_go": bool(st["doctor"]["ok"]),
        "porte_defauts": bool(st["qc_defauts"]["ok"]),
        "techniques_54": st["catalogues"]["techniques"] >= 54,
        "verticales_13": st["catalogues"]["verticales"] >= 13,
        "capacites_37": st["catalogues"]["capacites"] >= 37,
        "paid_false": st["paid"] is False,
        "rien_publie": st["publie"] is False,
    }
    manifest = {
        "version": VERSION, "codename": CODENAME, "at": now(),
        "verdict": "GO" if all(checks.values()) else "NO-GO",
        "checks": checks, "compile_errors": compile_errors,
        "catalogues": st["catalogues"], "doctor": st["doctor"],
        "modules": module_inventory(root),
        "invariants": INVARIANTS, "roles_agents": AGENT_ROLES,
        "paid": False, "publie": False,
        "limite": "aucun GPU local ; nouveau visage/voix = L3 gratuit "
                  "+ QC ; montage != génération",
    }
    out = root / "exports" / "v5"
    out.mkdir(parents=True, exist_ok=True)
    _atomic(out / "RELEASE-MANIFEST.json", manifest)
    _atomic(root / "data" / "v5-state.json",
            {"version": VERSION, "verdict": manifest["verdict"],
             "checked_at": manifest["at"], "checks": checks})
    return manifest


def main(argv=None):
    ap = argparse.ArgumentParser(description="ShadowX v5 unifié local")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("status")
    sub.add_parser("release-check")
    c = sub.add_parser("cycle")
    c.add_argument("--max-jobs", type=int, default=5)
    c.add_argument("--quota", type=int, default=5)
    p = sub.add_parser("plan")
    p.add_argument("request")
    p.add_argument("brief", nargs="?", default="")
    p.add_argument("--new-face", action="store_true")
    p.add_argument("--new-voice", action="store_true")
    p.add_argument("--exact-cache", action="store_true")
    f = sub.add_parser("feed")
    f.add_argument("path")
    f.add_argument("--source", default="manuel")
    f.add_argument("--title", default="")
    a = ap.parse_args(argv)
    if a.cmd == "status":
        data = status()
    elif a.cmd == "release-check":
        data = release_check()
        data = {k: v for k, v in data.items() if k != "modules"}
    elif a.cmd == "cycle":
        data = cycle(max_jobs=a.max_jobs, quota=a.quota)
    elif a.cmd == "plan":
        data = plan(a.request, brief=a.brief, facts={
            "new_face": a.new_face, "new_voice_line": a.new_voice,
            "exact_cache": a.exact_cache})
    else:
        data = feed_cache(a.path, source=a.source, title=a.title)
    print(json.dumps(data, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
