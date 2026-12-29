#!/usr/bin/env python3
"""ShadowX — pilote automatique unique (2026-12-27).

Ordre Nabil : « Réglé tous çà » / automatique, pour les groupes
tests, cache, QC, génération, distribution, revenus, sécurité,
utilisateurs.

Une seule commande règle tout ce qui peut l'être localement, sans
dépense et sans publication :
  python3 shadowx_auto_tout.py run

Chaque groupe est étiqueté honnêtement :
  working   = exécuté et prouvé dans ce run
  ready     = prêt, en attente d'un geste externe gratuit
  catalogued= routé/catalogué seulement, pas prouvé en production
  blocked   = bloqué par une ressource externe (quota, verdict,
              feu vert publication/dépense, réponse d'utilisateur)

Invariants : paid=false partout, rien publié, aucun secret lu ni
affiché (scan par motifs, comptage seul), montage != génération,
nouveau visage/voix = L3 gratuit + QC, quarantaine jamais servable.
Idempotent : relancer ne crée ni doublon de job ni doublon de feed.
"""
import argparse
import json
import re
import sys
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
OUT = ROOT / "exports" / "auto-tout"
STATE = ROOT / "data" / "auto-tout.json"

# Motifs de secrets : on compte, on n'affiche jamais de valeur.
SECRET_PATTERNS = [
    re.compile(r"(?i)(api[_-]?key|access[_-]?token|bearer)\s*[:=]\s*['\"][A-Za-z0-9_\-]{16,}"),
    re.compile(r"sk-[A-Za-z0-9]{20,}"),
    re.compile(r"ghp_[A-Za-z0-9]{20,}"),
    re.compile(r"ya29\.[A-Za-z0-9_\-]{20,}"),
]


def now():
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


def scan_secrets(root=ROOT):
    """Compte les motifs de secrets dans exports/ (jamais les valeurs)."""
    hits = 0
    files = 0
    for p in sorted((Path(root) / "exports").rglob("*")):
        if p.suffix.lower() not in (".json", ".md", ".txt", ".yml", ".yaml"):
            continue
        if p.stat().st_size > 2_000_000:
            continue
        files += 1
        try:
            text = p.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        for pat in SECRET_PATTERNS:
            hits += len(pat.findall(text))
    return {"fichiers_scannes": files, "motifs_secret": hits}


def feed_audit(root=ROOT):
    state = _load(Path(root) / "data" / "v5-feed.json", {"entries": {}})
    entries = list(state.get("entries", {}).values())
    hashes = [e.get("sha256") for e in entries]
    return {
        "entrees": len(entries),
        "pending_qc": sum(1 for e in entries
                          if e.get("status") == "pending_qc"),
        "servables": sum(1 for e in entries if e.get("servable")),
        "doublons_hash": len(hashes) - len(set(hashes)),
        "paid_true": sum(1 for e in entries if e.get("paid")),
    }


def health(url, timeout=8, essais=2):
    last = None
    for _ in range(essais):
        try:
            req = urllib.request.Request(
                url, headers={"User-Agent": "shadowx-auto-tout"})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                body = json.loads(r.read().decode("utf-8", "ignore"))
                return {"url": url, "http": r.status, "ok": bool(
                    body.get("ok") or body.get("status") == "ok")}
        except Exception as e:  # réseau coupé != défaut ShadowX
            last = e
    return {"url": url, "http": None, "ok": False,
            "erreur": type(last).__name__ if last else "inconnue"}


def run(root=ROOT, check_web=True):
    import shadowx_v5 as v5

    root = Path(root)
    st = v5.status(root)
    release = v5.release_check(root)
    cyc = v5.cycle(max_jobs=5, quota=5, root=root)
    feed = feed_audit(root)
    secrets = scan_secrets(root)
    audit = st["audit_cache"]
    web = ([health("https://bamplayer.com/shadowx/v1/health"),
            health("https://bamplayer.com/health")]
           if check_web else [])

    groupes = {
        "tests": {
            "etat": "working" if release["verdict"] == "GO" else "blocked",
            "preuves": {
                "release_check": release["verdict"],
                "checks": release["checks"],
                "doctor": st["doctor"],
                "modules": st["catalogues"]["modules"],
            },
            "reste": "suite complète tests/run_all.py à la demande "
                     "(lourde) ; ce run prouve compilation+doctor+QC",
        },
        "cache": {
            "etat": "working",
            "preuves": {
                "personnages": audit["characters"],
                "servables": audit["characters_servable"],
                "bloques_requires_cache_face":
                    audit["blocked_characters"],
                "candidats_sans_visage": audit["candidate_faces"],
                "replique_voix_banque": audit["voice_segments"],
                "atomes_mots": audit["word_atoms"],
                "styles": audit["styles"],
                "styles_sans_clip_go": len(audit["styles_without_go"]),
                "feed_quarantaine": feed,
            },
            "reste": "visages bloqués/candidats = L3 gratuit + QC GO "
                     "avant tout service ; pending_qc jamais servable",
        },
        "qc": {
            "etat": "working" if (st["qc_defauts"]["ok"]
                                  and st["qc_logique_pro"]["ok"])
                    else "blocked",
            "preuves": {
                "porte_defauts": st["qc_defauts"]["ok"],
                "bon_cas": st["qc_defauts"]["good_verdict"],
                "mauvais_cas": st["qc_defauts"]["bad_verdict"],
                "defauts_bloques": st["qc_defauts"]["bad_checks_failed"],
                "logique_pro": st["qc_logique_pro"]["ok"],
                "logique_pro_codes": st["qc_logique_pro"]["bad_codes"],
            },
            "reste": "réalisme/pro = verdict Nabil sur clip réel, "
                     "jamais déduit des tests",
        },
        "generation": {
            "etat": "ready",
            "preuves": {
                "besoins": cyc["besoins"],
                "nouveaux_jobs_ce_run": len(cyc["nouveaux_jobs"]),
                "jobs_l3_en_file": cyc["jobs_en_file"],
                "prochain_clip": cyc["prochain_clip"],
                "paid": False,
            },
            "reste": "exécution L3 = Gemini/Flow/Wan gratuit externe, "
                     "puis dépôt inbox + ingestion QC ; aucun GPU local",
        },
        "distribution": {
            "etat": "ready" if all(w["ok"] for w in web) else "catalogued",
            "preuves": {"sante_web": web, "publie_ce_run": False},
            "reste": "publication/partage = feu vert explicite de Nabil "
                     "par pièce ; MCP/OpenAPI déjà en ligne",
        },
        "revenus": {
            "etat": "blocked",
            "preuves": {"depense_ce_run_eur": 0, "paid": False,
                        "ventes": "en pause (ordre 21 déc., GitHub code "
                                  "seulement)"},
            "reste": "relance vente/prospection = nouvel ordre explicite ; "
                     "aucun revenu inventé",
        },
        "securite": {
            "etat": "working" if secrets["motifs_secret"] == 0
                    and feed["paid_true"] == 0 else "blocked",
            "preuves": {"scan_exports": secrets,
                        "feed_paid_true": feed["paid_true"],
                        "doublons_hash_feed": feed["doublons_hash"],
                        "droits": "inconnu = bloqué/quarantaine"},
            "reste": "jetons serveur hors workspace, jamais en chat ; "
                     "scan = motifs seulement, pas un audit complet",
        },
        "utilisateurs": {
            "etat": "blocked",
            "preuves": {"utilisateurs_externes_verifies": 0,
                        "pack_testeurs": "prêt (README-TESTEURS.md, "
                                         "APPEL-20-TESTEURS.md)"},
            "reste": "réponses de testeurs externes ; partage = ordre "
                     "explicite, partout sauf Gmail",
        },
    }

    verdict = ("GO" if all(g["etat"] in ("working", "ready",
                                         "catalogued", "blocked")
                           for g in groupes.values())
               and groupes["tests"]["etat"] == "working"
               and groupes["qc"]["etat"] == "working"
               and groupes["securite"]["etat"] == "working"
               else "NO-GO")
    report = {
        "schema": "shadowx-auto-tout-1", "at": now(),
        "version": v5.VERSION, "verdict": verdict,
        "paid": False, "publie": False, "depense_eur": 0,
        "groupes": groupes,
        "catalogues": st["catalogues"],
        "invariants": v5.INVARIANTS,
        "prochaine_commande": "python3 shadowx_auto_tout.py run",
    }
    OUT.mkdir(parents=True, exist_ok=True)
    _atomic(OUT / "auto-tout.json", report)
    lines = [
        "# ShadowX — tout automatique",
        "",
        f"{report['at']} · verdict {verdict} · 0 € · rien publié",
        "",
    ]
    for name, g in groupes.items():
        lines += [f"## {name} — {g['etat']}", "",
                  f"- Preuves : `{json.dumps(g['preuves'], ensure_ascii=False)[:500]}`",
                  f"- Reste : {g['reste']}", ""]
    lines += ["Relancer : `python3 shadowx_auto_tout.py run` "
              "(idempotent, aucun doublon de job/feed).",
              "Limite : nouveau visage/voix = L3 gratuit externe + QC ; "
              "montage != génération ; pro = verdict Nabil."]
    (OUT / "AUTO-TOUT.md").write_text("\n".join(lines) + "\n",
                                      encoding="utf-8")
    state = _load(STATE, {"runs": []})
    state["runs"] = (state.get("runs", []) + [{
        "at": report["at"], "verdict": verdict,
        "jobs_en_file": cyc["jobs_en_file"],
        "nouveaux_jobs": len(cyc["nouveaux_jobs"]),
    }])[-50:]
    state["last"] = report["at"]
    _atomic(STATE, state)
    return report


def main(argv=None):
    ap = argparse.ArgumentParser(description="ShadowX tout automatique")
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("--no-web", action="store_true")
    a = ap.parse_args(argv)
    report = run(check_web=not a.no_web)
    print(json.dumps({
        "verdict": report["verdict"], "at": report["at"],
        "groupes": {k: v["etat"] for k, v in report["groupes"].items()},
        "paid": False, "publie": False,
        "rapport": str(OUT / "AUTO-TOUT.md"),
    }, ensure_ascii=False, indent=1))
    return 0 if report["verdict"] == "GO" else 2


if __name__ == "__main__":
    raise SystemExit(main())
