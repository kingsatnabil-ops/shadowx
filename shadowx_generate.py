#!/usr/bin/env python3
"""ShadowX — génération qualité réaliste, tout automatique, durable.

Ordre Nabil (25 déc. 2026) : « Il faut qu'il puisse générer la
qualité et tout... » — ShadowX doit générer la qualité réaliste,
tout le pipeline automatique, durable, rien publié.

Réalité technique (honnête, jamais cachée) : le photoréalisme ne
sort pas du rendu local vectoriel et aucun GPU n'est acheté. La
génération réaliste passe donc par un fournisseur vidéo IA sur
compte/solde existants (Gemini pro en premier, Flow en secours).
ShadowX automatise TOUT le reste, de bout en bout, en une commande :

    generate "tkchab merghibi"
      -> résolution style (FR/AR/darija) + prompt qualité verrouillé
      -> cache GO ? export 9:16 QC mesuré, coût génération 0
      -> sinon job durable + paquet fournisseur (outbox) avec
         prompt, négatifs, beats datés, critères GO/NO-GO
      -> clip déposé en inbox -> normalisation audio auto,
         QC mesuré Claude (0 critique / 0 majeur), planche preuve
      -> GO = cache servable à vie + export 9:16 automatique
      -> NO-GO = quarantaine + prompt CORRIGÉ automatiquement
         (négatifs issus des codes d'échec) + régénération,
         max 3 tentatives, puis failed explicite
      -> journal, backup, statut à chaque cycle

Fournisseurs détectés sans jamais lire de secret : présence d'une
clé API en variable d'environnement (nom seulement), modèle local
Wan si installé, sinon file navigateur parent (Gemini pro / Flow,
solde existant, aucun achat). Aucun réseau, aucune publication,
aucun paiement dans ce module.
"""
import json
import os
import shutil
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

GENERATE_VERSION = "generate-v1"
MAX_ATTEMPTS = 3

# Codes d'échec QC -> correction prompt automatique (négatifs).
PROMPT_FIXES = {
    "static_tail": "end in motion, never a frozen final pose",
    "freeze": "continuous natural motion, no frozen frames",
    "black_opening": "bright full image from the very first frame",
    "loudness": "clear natural audio at broadcast level",
    "true_peak": "no clipped or distorted audio peaks",
    "av_offset": "perfect lip-sync and impact sync",
    "morphing": "stable identity, no morphing, no face deformation",
    "hands": "correct hands, five fingers, natural anatomy",
    "realism": "photorealistic skin, real light, cinema camera",
    "resolution": "full HD detail, sharp focus",
    "silence": "continuous sound, no dead silence",
}


def providers():
    """Fournisseurs de génération réaliste, détectés sans secret.

    On ne lit que la PRÉSENCE d'une variable, jamais sa valeur.
    Ordre : Gemini pro (jugé le plus réaliste par Nabil), Flow,
    modèle local Wan si présent. Aucun achat n'est jamais déclenché.
    """
    out = []
    out.append({
        "id": "gemini-pro", "kind": "browser_parent",
        "available": True, "cost": "solde existant, aucun achat",
        "note": "génération navigateur parent, compte pro existant",
        "api_key_env_present": bool(os.environ.get("GEMINI_API_KEY")
                                    or os.environ.get("GOOGLE_API_KEY")),
    })
    out.append({
        "id": "flow-veo", "kind": "browser_parent",
        "available": True, "cost": "crédits existants, aucun achat",
        "note": "secours si limite Gemini atteinte",
        "api_key_env_present": False,
    })
    wan = shutil.which("wan") or (ROOT / "models" / "wan").exists()
    out.append({
        "id": "wan-local", "kind": "local",
        "available": bool(wan), "cost": "0 € local",
        "note": "modèle local si installé (absent = non utilisé)",
        "api_key_env_present": False,
    })
    return out


def correct_prompt(prompt, failure_codes):
    """Prompt corrigé automatiquement depuis les codes d'échec QC."""
    fixes = []
    for code in failure_codes or []:
        for key, fix in PROMPT_FIXES.items():
            if key in str(code).lower() and fix not in fixes:
                fixes.append(fix)
    if not fixes:
        fixes = [PROMPT_FIXES["realism"], PROMPT_FIXES["morphing"]]
    return prompt.rstrip() + "\nCorrections obligatoires : " \
        + "; ".join(fixes) + "."


def _learn(result, arguments, started, tool="shadowx_generate",
           defects=None):
    """Auto-apprentissage de chaque génération/utilisation (28 déc.).

    Cache hit = utilisation apprise ; job L3 en attente = génération
    demandée neutre (ni succès ni échec, aucun clip promu sans QC/
    droits) ; refus = échec appris avec cause. Aucun prompt brut
    stocké (hash seulement). Un échec d'apprentissage est rapporté
    dans le résultat, jamais masqué ni bloquant pour la génération.
    """
    try:
        import shadowx_auto_apprentissage as apprentissage
        elapsed = time.monotonic() - started
        state_name = result.get("state")
        if state_name in ("awaiting_generation", "refused"):
            learned = apprentissage.observe(
                "generation", "generate",
                None if state_name == "awaiting_generation" else False,
                features={"tool": tool, "style": arguments.get("style"),
                          "subject": arguments.get("subject"),
                          "provider": result.get("provider"),
                          "level": result.get("level") or "L3",
                          "cache": "miss", "outcome": state_name},
                metrics={"elapsed_s": elapsed},
                defects=(["generation_refused"]
                         if state_name == "refused" else []),
                seed=result.get("seed") or arguments.get("seed"),
                prompt_hash=apprentissage.hash_prompt(
                    arguments.get("prompt") or arguments.get("text")))
        else:
            learned = apprentissage.observe_use(
                tool, result, arguments, elapsed_s=elapsed,
                source="generate", defects=defects)
        result["auto_apprentissage"] = learned
    except Exception as exc:
        result["auto_apprentissage"] = {
            "ok": False, "learned": False,
            "error": f"{type(exc).__name__}: {exc}"}
    return result


def generate(text=None, style=None, subject=None, environment=None,
             provider=None, prompt=None, custom_prompt=None,
             force_new=False,
             bypass_cache=False, outfit=None, opponent=None,
             variant=None, seed=None, nonce=None):
    """Une commande : demande -> clip qualité ou job de génération.

    Cache hit GO : export 9:16 automatique, coût génération 0.
    Miss : job durable + paquet fournisseur prêt, état explicite.
    """
    from shadowx_pipeline import request_pipeline, export_9x16
    from shadowx_automation import run_once
    started = time.monotonic()
    arguments = {"text": text, "style": style, "subject": subject,
                 "prompt": prompt or custom_prompt, "seed": seed}
    req = request_pipeline(text=text, style=style, subject=subject,
                           environment=environment, outfit=outfit,
                           opponent=opponent, prompt=prompt,
                           custom_prompt=custom_prompt,
                           force_new=force_new is True,
                           bypass_cache=bypass_cache is True,
                           variant=variant, seed=seed, nonce=nonce)
    prov = provider or "gemini-pro"
    if not req.get("ok"):
        return _learn({"ok": False, "state": "refused", "request": req,
                       "provider": prov, "level": "L3",
                       "next": "corriger la demande, aucun GO fabriqué"},
                      arguments, started)
    if req.get("hit"):
        job_id = (req.get("job") or {}).get("id")
        exp = export_9x16(job_id) if job_id else None
        return _learn({"ok": True, "state": "go_cache_hit", "hit": True,
                       "generation_cost": 0, "provider": None,
                       "request": req, "export": exp,
                       "next": "clip servi depuis le cache GO, "
                               "rien à générer"}, arguments, started)
    cycle = run_once()
    return _learn({"ok": True, "state": "awaiting_generation",
            "force_new": force_new is True,
            "bypass_cache": bypass_cache is True or force_new is True,
            "cache_bypassed": bypass_cache is True or force_new is True,
            "custom_prompt_used": bool(req.get("custom_prompt_used")),
            "custom_prompt_source": req.get("custom_prompt_source"),
            "variant": req.get("variant"), "seed": req.get("seed"),
            "nonce": req.get("nonce"),
            "level": "L3",
            "generation_cost": "solde existant, aucun achat",
            "provider": prov, "providers": providers(),
            "request": req, "cycle": cycle,
            "next": "générer le paquet outbox sur " + prov
                    + " (navigateur parent), déposer le clip en "
                      "inbox/<job>.mp4, puis : shadowx_generate.py auto"},
                  arguments, started)


def auto():
    """Cycle automatique complet : inbox -> QC -> GO/quarantaine
    -> prompt corrigé + retry -> export 9:16 -> statut/backup."""
    from shadowx_automation import run_once
    from shadowx_pipeline import list_jobs, pipeline_stats
    started = time.monotonic()
    cycle = run_once()
    jobs = list_jobs()["jobs"]
    retries = []
    for job in jobs:
        if job.get("status") == "quarantine":
            attempts = int(job.get("attempts") or 1)
            codes = job.get("failure_codes") or []
            if attempts < MAX_ATTEMPTS:
                retries.append({
                    "job_id": job.get("id"), "attempt": attempts + 1,
                    "corrected_prompt": correct_prompt(
                        job.get("prompt") or "", codes),
                    "provider": "gemini-pro"})
            else:
                retries.append({"job_id": job.get("id"),
                                "state": "failed",
                                "reason": "3 tentatives NO-GO, arrêt "
                                          "explicite, aucun GO fabriqué"})
    defects = [code for job in jobs
               if job.get("status") == "quarantine"
               for code in (job.get("failure_codes") or [])]
    return _learn({"ok": True, "state": "auto_cycle", "cycle": cycle,
                   "retries": retries, "stats": pipeline_stats(),
                   "providers": providers()}, {}, started,
                  tool="shadowx_generate_auto", defects=defects)


def status():
    from shadowx_pipeline import pipeline_stats
    from shadowx_doctor import run_doctor
    doc = run_doctor()
    return {"ok": doc.get("verdict") == "GO",
            "version": GENERATE_VERSION,
            "providers": providers(), "stats": pipeline_stats(),
            "doctor_verdict": doc.get("verdict")}


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    cmd = argv[0] if argv else "status"
    if cmd == "generate":
        args = argv[1:]
        force_new = "--force-new" in args
        bypass_cache = "--bypass-cache" in args
        args = [a for a in args
                if a not in ("--force-new", "--bypass-cache")]
        prompt = custom_prompt = None
        for flag in ("--prompt", "--custom-prompt"):
            if flag in args:
                i = args.index(flag)
                value = args[i + 1] if i + 1 < len(args) else None
                if flag == "--prompt":
                    prompt = value
                else:
                    custom_prompt = value
                args = args[:i] + args[i + 2:]
        out = generate(text=" ".join(args) or None, prompt=prompt,
                       custom_prompt=custom_prompt,
                       force_new=force_new, bypass_cache=bypass_cache)
    elif cmd == "auto":
        out = auto()
    elif cmd == "providers":
        out = {"providers": providers()}
    else:
        out = status()
    print(json.dumps(out, ensure_ascii=False, indent=2, default=str))
    return 0 if out.get("ok", True) else 1


if __name__ == "__main__":
    raise SystemExit(main())
