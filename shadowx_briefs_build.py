#!/usr/bin/env python3
"""Briefs Build v3 adaptés ShadowX — budget zéro bloquant (29 déc. 2026).

Les 9 templates fournis par Grok Build (planning, testing, security,
documentation, automation, memory, eval, release, orchestration)
portaient des cost_usd_max de 0,02 à 1,00 $. Nabil : « j'ai pas de
budget ». Ici le budget n'est pas un plafond d'argent à dépenser,
c'est un plafond à zéro : cost_usd_max=0, paid_allowed=false, et
toute route payante = abort_zero_budget. tokens_max/time_s_max
restent des plafonds de quota gratuit et de temps, pas de l'argent.

    python3 shadowx_briefs_build.py list
    python3 shadowx_briefs_build.py validate
    python3 shadowx_briefs_build.py render testing --goal "..." --run-id r1
"""
import argparse, json, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
TEMPLATES = ROOT / "skills" / "templates"
SKILLS = ("planning", "testing", "security", "documentation",
          "automation", "memory", "eval", "release", "orchestration")
REQUIRED = ("run_id", "skill", "goal", "dry_run", "budget",
            "context_min", "expected_output", "timeout_s",
            "acceptance_criteria", "error_policy")
_SECRET = re.compile(
    r"(sk-[A-Za-z0-9]{16,}|ghp_[A-Za-z0-9]{16,}|AKIA[0-9A-Z]{16}|"
    r"-----BEGIN [A-Z ]*PRIVATE KEY-----)")


def _load(path):
    import yaml
    return yaml.safe_load(Path(path).read_text(encoding="utf-8"))


def validate_brief(data, name="?"):
    """Erreurs bloquantes d'un brief ; budget > 0 = refus net."""
    errs = []
    if not isinstance(data, dict):
        return [f"{name}: pas un mapping YAML"]
    for k in REQUIRED:
        if k not in data:
            errs.append(f"{name}: champ manquant {k}")
    b = data.get("budget") or {}
    cost = b.get("cost_usd_max")
    if cost is None or float(cost) != 0.0:
        errs.append(f"{name}: cost_usd_max={cost} != 0 (budget zéro)")
    if b.get("paid_allowed") is not False:
        errs.append(f"{name}: paid_allowed doit être false")
    for k in ("tokens_max", "time_s_max"):
        if not isinstance(b.get(k), (int, float)) or b[k] <= 0:
            errs.append(f"{name}: budget.{k} invalide")
    ctx = data.get("context_min") or {}
    constraints = " ".join(ctx.get("constraints") or [])
    if "budget zéro" not in constraints:
        errs.append(f"{name}: contrainte budget zéro absente")
    if (data.get("error_policy") or {}).get("paid_route") != \
            "abort_zero_budget":
        errs.append(f"{name}: error_policy.paid_route != abort_zero_budget")
    if not data.get("acceptance_criteria"):
        errs.append(f"{name}: acceptance_criteria vide")
    if _SECRET.search(json.dumps(data, ensure_ascii=False)):
        errs.append(f"{name}: secret détecté, refusé")
    return errs


def validate_all():
    results, errors = {}, []
    for skill in SKILLS:
        p = TEMPLATES / f"brief-{skill}.yaml"
        if not p.exists():
            errors.append(f"{skill}: template absent {p}")
            results[skill] = {"ok": False, "errors": ["absent"]}
            continue
        errs = validate_brief(_load(p), skill)
        results[skill] = {"ok": not errs, "errors": errs,
                          "cost_usd_max": 0.0}
        errors += errs
    return {"ok": not errors, "templates": len(SKILLS),
            "total_cost_usd_max": 0.0, "results": results,
            "errors": errors, "paid": False, "published": False}


def render(skill, goal, run_id, dry_run=None, **extra):
    """Brief prêt à donner à un agent, placeholders remplis."""
    if skill not in SKILLS:
        raise ValueError(f"skill inconnu: {skill} ({', '.join(SKILLS)})")
    data = _load(TEMPLATES / f"brief-{skill}.yaml")
    errs = validate_brief(data, skill)
    if errs:
        raise ValueError("; ".join(errs))
    text = json.dumps(data, ensure_ascii=False)
    default_dry = data["dry_run"] if isinstance(
        data["dry_run"], bool) else False
    values = {"run_id": run_id, "goal": goal,
              "dry_run": bool(dry_run) if dry_run is not None
              else default_dry, **extra}
    for k, v in values.items():
        text = text.replace("{{" + k + "}}", str(v))
    out = json.loads(text)
    out["dry_run"] = values["dry_run"] if isinstance(
        values["dry_run"], bool) else out["dry_run"]
    out["budget"]["cost_usd_max"] = 0.0
    out["budget"]["paid_allowed"] = False
    return out


def status():
    v = validate_all()
    return {"ok": v["ok"], "templates": v["templates"],
            "total_cost_usd_max": v["total_cost_usd_max"],
            "errors": v["errors"]}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list")
    sub.add_parser("validate")
    r = sub.add_parser("render")
    r.add_argument("skill", choices=SKILLS)
    r.add_argument("--goal", required=True)
    r.add_argument("--run-id", required=True)
    r.add_argument("--dry-run", action="store_true")
    a = ap.parse_args(argv)
    if a.cmd == "list":
        print(json.dumps({"skills": list(SKILLS),
                          "cost_usd_max": 0.0}, ensure_ascii=False))
    elif a.cmd == "validate":
        v = validate_all()
        print(json.dumps(v, ensure_ascii=False, indent=1))
        return 0 if v["ok"] else 1
    else:
        print(json.dumps(render(a.skill, a.goal, a.run_id,
                                dry_run=a.dry_run or None),
                         ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
