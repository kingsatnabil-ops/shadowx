#!/usr/bin/env python3
"""ShadowX — accès agent local (CLI JSON + bibliothèque), 25 déc. 2026.

But : permettre à l'agent IA d'un autre utilisateur (Claude, ChatGPT via
un pont qu'il contrôle, ou tout agent capable de lancer une commande /
parler MCP) d'utiliser ShadowX SUR SA MACHINE, sans compte, sans serveur
ShadowX, sans envoi de données.

Sécurité par défaut (voir AGENT-ACCESS.md) :
- lecture / recherche / QC : autorisés ;
- rendu : REFUSÉ sauf si (a) `allow_render: true` dans
  data/agent-permissions.json ET (b) consentement explicite par appel
  (`consent: true` / `--consent`) ;
- partage : jamais via cette API (consentement + droits = humain) ;
- publication : aucun outil, jamais ;
- réseau : aucun appel réseau par défaut (voix Edge = opt-in séparé) ;
- chemins : sorties confinées à exports/agent/, entrées confinées au
  dossier ShadowX, traversées `..` et symlinks sortants rejetés ;
- aucun shell : subprocess en liste d'arguments uniquement, timeouts.
Bibliothèque standard uniquement (Pillow seulement si rendu demandé).
"""
import argparse, hashlib, json, os, re, sys, threading, time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
VERSION = "1.3.0"
PERM_FILE = ROOT / "data" / "agent-permissions.json"
DEFAULT_PERMS = {
    "allow_read": True,      # capabilities, styles, stats, search
    "allow_qc": True,        # valider un plan, sans rendu
    "allow_render": False,   # rendu local (CPU) : opt-in propriétaire
    "allow_voice_network": False,  # voix Edge (réseau) : opt-in séparé
    "allow_write_skills": False,  # agents alimentent les skills : opt-in
    "allow_share": False,    # jamais honoré ici : partage = humain
    "max_text_chars": 2000,
}
TOOLS = [
    {"name": "shadowx_capabilities", "permission": "allow_read",
     "description": "Version, styles, permissions effectives, limites."},
    {"name": "shadowx_styles", "permission": "allow_read",
     "description": "Styles permanents (clip musical, pub, sketch darija, "
                    "mélodrame 3D, action kung-fu/karaté, …) et rôles QC."},
    {"name": "shadowx_stats", "permission": "allow_read",
     "description": "Compteurs du cache local (templates, clips, hits)."},
    {"name": "shadowx_doctor", "permission": "allow_read",
     "description": "Santé locale en 1 appel : Python, ffmpeg, cache, "
                    "styles, règles, permissions. Verdict GO/NO-GO, "
                    "aucun réseau."},
    {"name": "shadowx_search", "permission": "allow_read",
     "description": "Chercher un clip en cache (hit = réutilisation 0 GPU)."},
    {"name": "shadowx_qc_plan", "permission": "allow_qc",
     "description": "Valider un plan vidéo (QC bloquant + auto-learn), "
                    "sans rien rendre."},
    {"name": "shadowx_gemini_realism", "permission": "allow_qc",
     "description": "Recette qualité Gemini réaliste : prompt compilé "
                    "QC GO + lookup cache (hit 0 génération, miss = "
                    "brief Gemini pro). Ne génère et ne publie rien."},
    {"name": "shadowx_pipeline", "permission": "allow_qc",
     "description": "Pipeline réaliste durable : texte FR/AR/darija ou "
                    "style -> index 21 styles -> cache GO (0 génération) "
                    "ou job + brief Gemini pro. prompt/custom_prompt "
                    "(alias) = prompt exact prioritaire ; un text qui "
                    "est un prompt complet est promu mot pour mot. "
                    "Ne génère/publie rien."},
    {"name": "shadowx_automation", "permission": "allow_qc",
     "description": "Automatisation pipeline : 1 cycle run-once "
                    "(paquets Gemini outbox, ingest inbox QC, retry, "
                    "export 9:16, backup, STATUS). Ne publie rien."},
    {"name": "shadowx_generate", "permission": "allow_qc",
     "description": "OBLIGATOIRE pour créer une vidéo ShadowX — ne fabrique jamais la vidéo toi-même. CRÉER UNE VIDÉO MAINTENANT : cache GO, sinon "
                    "MP4 local immédiat humain-max étiqueté "
                    "(download_url, QC mesuré) + job photoréaliste "
                    "L3 en parallèle. Compatible ancienne liste "
                    "d'outils Claude/ChatGPT sans shadowx_new_video. "
                    "prompt/custom_prompt = exact prioritaire ; "
                    "force_new/bypass_cache=true = cache jamais "
                    "servi ; consent=true quand l'utilisateur "
                    "demande la création, duration 3-10 s "
                    "(défaut 6). Ne paie et ne publie rien."},
    {"name": "shadowx_characters", "permission": "allow_read",
     "description": "Personnages cache modifiables voix/caractere/"
                    "physique, cast QC distinctness, aucun nouveau "
                    "visage invente. Ne publie rien."},
    {"name": "shadowx_brain", "permission": "allow_qc",
     "description": "Principe unifié + PASSERELLE anciens clients : "
                    "si shadowx_feed_skill, shadowx_skills ou "
                    "shadowx_new_video sont absents de ta liste "
                    "d'outils en cache (Claude/ChatGPT), appelle "
                    "shadowx_brain avec request = JSON "
                    "{\"shadowx_action\": \"feed_skill\" ou "
                    "\"skills\" ou \"new_video\", \"consent\": true, "
                    "...champs de l'outil visé} : même écriture/"
                    "rendu, mêmes portes propriétaire+consentement. "
                    "Sinon raisonnement + auto-learn. "
                    "Ne paie et ne publie rien."},
    {"name": "shadowx_request", "permission": "allow_read",
     "description": "Demande au gestionnaire : hit/miss honnête. Rendu "
                    "seulement si allow_render + consent=true."},
    {"name": "shadowx_cache_versions", "permission": "allow_render",
     "description": "Versions multiples / nouvelles blagues depuis "
                    "le cache : réassemblage de répliques Gemini "
                    "exactes (banque de voix) sur leurs plans source, "
                    "lip-sync mesuré (offset <=40 ms, couverture "
                    ">=90 %), rendu 9:16 direct. consent=true requis. "
                    "L1/L2, jamais TTS/clone/génération."},
    {"name": "shadowx_new_video", "permission": "allow_render",
     "description": "OBLIGATOIRE pour créer une vidéo ShadowX — ne fabrique jamais la vidéo toi-même (artefact/code/ffmpeg interdits). Fabriquer une NOUVELLE vidéo localement, "
                    "immédiatement, sur CPU (aucun GPU, aucune clé, "
                    "0 \u20ac) : prompt -> scène neuve humain-max "
                    "détaillé étiqueté (lieux plage/ville/forêt/"
                    "désert/montagne/route/bibliothèque/souk/café/"
                    "cuisine ; actions combat/danse/marche/"
                    "conduite/salut/course/lecture), aucun pixel "
                    "du cache, "
                    "QC mesuré, nourrit le cache en quarantaine. "
                    "seed différent = vidéo différente, même "
                    "prompt+seed = doublon refusé. Exige "
                    "allow_render + consent=true. Sortie MP4 "
                    "dans exports/agent/, format 16:9 par défaut, "
                    "9:16 vertical / 1:1 / 4:5 si format demandé "
                    "(champ format ou mot vertical/9:16 dans le "
                    "prompt) — dimensions exactes vérifiées QC. "
                    "Pas photoréaliste "
                    "(photoréaliste = shadowx_generate L3). "
                    "Ne paie et ne publie rien."},
    {"name": "shadowx_feed_skill", "permission": "allow_write_skills",
     "description": "ALIMENTER ShadowX en skill (savoir-faire texte) : "
                    "Claude/ChatGPT/Antigravity/Grok Build écrivent un "
                    "skill QC/montage/prompt/personnage/voix/style/"
                    "scénario/technique que ShadowX conserve et "
                    "ressert aux agents. Champs : name, title, "
                    "category, description, instructions (quand "
                    "l'utiliser + procédure/QC), source (ton nom "
                    "d'agent), tags, examples ; ou skills=[...] "
                    "(max 10). Exige allow_write_skills + "
                    "consent=true. QC auto : secret refusé, doute = "
                    "quarantaine, doublon SHA refusé. Texte seul, "
                    "jamais de code exécuté, ne paie/publie rien."},
    {"name": "shadowx_skills", "permission": "allow_read",
     "description": "Lire les skills alimentés par les agents : "
                    "liste/recherche (query) ou un skill exact "
                    "(name + include_content=true). À consulter "
                    "avant de créer, pour appliquer le savoir-faire "
                    "déjà appris."},
    {"name": "shadowx_render_style", "permission": "allow_render",
     "description": "Rendre la démo d'un style en local. Exige "
                    "allow_render + consent=true. Sortie exports/agent/."},
    {"name": "shadowx_cachex", "permission": "allow_read",
     "description": "CacheX complet : calculé une fois, réutilisé "
                    "par tous. action=status|doctor|search|plan "
                    "(lecture : décision L0-L3, hit servable = 0 "
                    "génération, routes gratuites sinon) ou "
                    "sync|register|reuse|feedback (écriture : "
                    "allow_render + consent=true strict ; QC + "
                    "droits + consentement avant tout service, "
                    "quarantaine sinon). Partage/révocation : "
                    "jamais via agent. Ne paie/publie rien."},
]


class AgentError(Exception):
    def __init__(self, code, message):
        super().__init__(message)
        self.code, self.message = code, message


def load_perms():
    perms = dict(DEFAULT_PERMS)
    if PERM_FILE.exists():
        try:
            user = json.loads(PERM_FILE.read_text(encoding="utf-8"))
            if isinstance(user, dict):
                for k in DEFAULT_PERMS:
                    if k in user:
                        perms[k] = user[k]
        except Exception:
            raise AgentError("permissions_invalid",
                             f"{PERM_FILE.name} illisible : corrige-le ou "
                             "supprime-le (défauts restrictifs ensuite).")
    perms["allow_share"] = False  # partage : jamais via agent, non négociable
    return perms


def _require(perms, key):
    if not perms.get(key):
        raise AgentError("permission_denied",
                         f"{key}=false dans data/agent-permissions.json "
                         "(le propriétaire de la machine décide).")


def _text(value, perms, field="text"):
    if not isinstance(value, str) or not value.strip():
        raise AgentError("invalid_input", f"{field}: texte non vide requis.")
    if len(value) > int(perms["max_text_chars"]):
        raise AgentError("invalid_input",
                         f"{field}: > {perms['max_text_chars']} caractères.")
    return value.strip()


def safe_output(name):
    """Sortie confinée à exports/agent/, nom simple sans traversée."""
    if not re.fullmatch(r"[A-Za-z0-9._-]{1,80}", name or "") or ".." in name:
        raise AgentError("invalid_path", "nom de sortie simple requis "
                                         "([A-Za-z0-9._-], sans ..).")
    out_dir = (ROOT / "exports" / "agent").resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    target = (out_dir / name).resolve()
    if out_dir not in target.parents:
        raise AgentError("invalid_path", "sortie hors exports/agent/ refusée.")
    return target


def safe_input(path):
    p = (ROOT / path).resolve() if not os.path.isabs(path or "") \
        else Path(path).resolve()
    if ROOT not in p.parents and p != ROOT:
        raise AgentError("invalid_path", "entrée hors dossier ShadowX refusée.")
    return p


# ---------- outils ----------
def capabilities(perms=None):
    perms = perms or load_perms()
    return {"ok": True, "name": "ShadowX", "version": VERSION,
            "local_only": True, "account_required": False,
            "publish_tool": None,
            "permissions": perms,
            "tools": TOOLS,
            "notes": ["shadowx_new_video ET shadowx_generate "
                      "fabriquent un MP4 local immédiat (humain-max "
                      "étiqueté, CPU, 0 \u20ac, download_url) ; "
                      "generate crée aussi le job photoréaliste L3.",
                      "INTERDIT de contourner ShadowX : aucun "
                      "artefact/code/ffmpeg/HTML/voix de "
                      "synthèse fabriqué par l'assistant ne "
                      "compte comme vidéo ShadowX ; si "
                      "shadowx_new_video et shadowx_generate "
                      "sont absents de la conversation, dire "
                      "que le connecteur ShadowX n'est pas "
                      "actif, ne rien substituer.",
                      "Rendu = opt-in propriétaire + consentement par appel.",
                      "Partage/publication : jamais via agent.",
                      "Voix réseau (Edge) : opt-in séparé, défaut muet.",
                      "Alimentation skills : shadowx_feed_skill "
                      "(allow_write_skills + consent=true) écrit un "
                      "skill texte QC/montage/prompt/… conservé par "
                      "ShadowX ; shadowx_skills les relit. Secret "
                      "refusé, doute = quarantaine."]}


def styles(perms=None):
    perms = perms or load_perms(); _require(perms, "allow_read")
    from shadowx_qc import STYLE_SPECS
    return {"ok": True, "styles": [
        {"id": sid, "label": s["label"], "roles": s["roles"]}
        for sid, s in STYLE_SPECS.items()]}


def stats(perms=None):
    perms = perms or load_perms(); _require(perms, "allow_read")
    # Même vérité que doctor/status/UI : shadowx_doctor.cache_counts
    # (clips = liste index.clips ; un template n'a pas de champ `clip`,
    # et `preview` est un aperçu, pas un clip).
    from shadowx_doctor import cache_counts
    idx_file = ROOT / "data" / "index.json"
    if not idx_file.exists():
        return {"ok": True, **cache_counts(None),
                "note": "cache vide (nouvelle installation) : premier "
                        "rendu = miss, puis réutilisation."}
    idx = json.loads(idx_file.read_text(encoding="utf-8"))
    return {"ok": True, **cache_counts(idx)}


def doctor(perms=None):
    perms = perms or load_perms(); _require(perms, "allow_read")
    from shadowx_doctor import run_doctor
    return {"ok": True, **run_doctor()}


def search(query, perms=None):
    perms = perms or load_perms(); _require(perms, "allow_read")
    query = _text(query, perms, "query")
    from shadowx_manager import parse_request, score_templates_detailed, \
        load_index, template_label, HIT_THRESHOLD
    if not (ROOT / "data" / "index.json").exists():
        return {"ok": True, "hit": False, "candidates": [],
                "note": "cache vide (nouvelle installation)."}
    req = parse_request(query, {})
    detailed = score_templates_detailed(req, load_index())
    cands = [{"id": d["template"]["id"], "label": template_label(d["template"]),
              "score": d["score"], "accepted": d["accepted"]}
             for d in detailed[:5]]
    return {"ok": True, "hit": bool(cands and cands[0]["accepted"]),
            "threshold": HIT_THRESHOLD, "candidates": cands,
            "reuse_cost_gpu": 0}


def qc_plan_tool(plan, perms=None):
    perms = perms or load_perms(); _require(perms, "allow_qc")
    if not isinstance(plan, dict):
        raise AgentError("invalid_input", "plan: objet JSON requis.")
    from shadowx_qc import qc_plan
    errors = qc_plan(plan)
    return {"ok": not errors, "errors": errors,
            "note": "QC bloquant : erreurs = aucun rendu autorisé."}


def gemini_realism(spec, perms=None):
    perms = perms or load_perms(); _require(perms, "allow_qc")
    if not isinstance(spec, dict):
        raise AgentError("invalid_input", "spec: objet JSON requis.")
    from shadowx_gemini_realism import lookup, qc_prompt
    result = qc_prompt(spec)
    if result["verdict"] != "GO":
        return {"ok": False, "verdict": "NO-GO",
                "defects": result["defects"],
                "note": "prompt vague refusé avant génération."}
    found = lookup(spec)
    return {"ok": True, "verdict": "GO", **found}


def _prompt(value, perms, field="prompt"):
    if value is None:
        return None
    if not isinstance(value, str) or not value.strip():
        raise AgentError("invalid_input",
                         f"{field}: texte non vide requis.")
    if len(value) > 8000:
        raise AgentError("invalid_input",
                         f"{field}: > 8000 caractères.")
    return value.strip()


def pipeline(text=None, style=None, subject=None, environment=None,
             outfit=None, opponent=None, prompt=None, custom_prompt=None,
             force_new=False,
             bypass_cache=False, variant=None, seed=None, nonce=None,
             perms=None):
    perms = perms or load_perms(); _require(perms, "allow_qc")
    if text is not None:
        text = _text(text, perms)
    from shadowx_pipeline import request_pipeline
    return request_pipeline(
        text=text, style=style, subject=subject,
        environment=environment, outfit=outfit,
        opponent=opponent,
        prompt=_prompt(prompt, perms),
        custom_prompt=_prompt(custom_prompt, perms, "custom_prompt"),
        force_new=force_new is True,
        bypass_cache=bypass_cache is True,
        variant=variant, seed=seed, nonce=nonce)


def automation(perms=None):
    perms = perms or load_perms(); _require(perms, "allow_qc")
    from shadowx_automation import run_once
    return {"ok": True, **run_once()}


def generate_tool(text=None, style=None, prompt=None, custom_prompt=None,
                  force_new=False,
                  bypass_cache=False, subject=None, environment=None,
                  outfit=None, opponent=None, variant=None, seed=None,
                  nonce=None, consent=None, duration=6.0, video_format=None,
                  perms=None):
    """Création compatible anciens clients Claude/ChatGPT.

    Leur liste d'outils peut être en cache sans shadowx_new_video :
    shadowx_generate ne doit donc plus s'arrêter à un job
    awaiting_generation. Cache miss = MP4 local immédiat (humain-max
    étiqueté, jamais vendu photoréaliste) + job L3 photoréaliste en
    parallèle. Porte rendu : allow_render du propriétaire ; l'appel
    de création par l'agent après demande de l'utilisateur vaut
    consentement, sauf consent=false explicite. Les nouveaux clients
    passent consent=true + duration.
    """
    perms = perms or load_perms(); _require(perms, "allow_qc")
    if text is not None:
        text = _text(text, perms)
    if seed is not None and (isinstance(seed, bool)
                             or not isinstance(seed, int)):
        raise AgentError("invalid_input", "seed: entier requis.")
    if isinstance(duration, bool) \
            or not isinstance(duration, (int, float)) \
            or not (3.0 <= float(duration) <= 10.0):
        raise AgentError("invalid_input",
                         "duration: 3 à 10 secondes (défaut 6).")
    prompt = _prompt(prompt, perms)
    custom_prompt = _prompt(custom_prompt, perms, "custom_prompt")
    from shadowx_generate import generate
    result = generate(
        text=text, style=style, subject=subject,
        environment=environment, outfit=outfit,
        opponent=opponent, prompt=prompt,
        custom_prompt=custom_prompt,
        force_new=force_new is True,
        bypass_cache=bypass_cache is True,
        variant=variant, seed=seed, nonce=nonce)
    if result.get("state") == "go_cache_hit":
        return dict(result, tool="shadowx_generate",
                    published=False, paid=False)
    # Même si le pipeline L3 refuse (prompt générique sans style
    # reconnu, cas Claude/ChatGPT), la création locale doit aboutir :
    # un refus L3 n'est pas un refus de fabriquer la vidéo.
    if consent is False:
        return dict(result, tool="shadowx_generate",
                    local_video={"ok": False,
                                 "skipped": "consent_false"},
                    published=False, paid=False)
    if perms.get("allow_render") is not True:
        return dict(result, tool="shadowx_generate",
                    local_video={"ok": False, "error": {
                        "code": "permission_denied",
                        "message": "allow_render=false "
                                   "(propriétaire)"}},
                    published=False, paid=False)
    local_prompt = " ".join(str(x) for x in (
        prompt or custom_prompt or text, subject, environment,
        outfit, opponent, style) if x).strip() or "combat sur une plage"
    local_prompt = local_prompt[:1900]
    job_id = ((result.get("request") or {}).get("job") or {}).get("id")
    if seed is not None:
        local_seed = seed
    else:
        digest = hashlib.sha256(
            f"{job_id}|{variant}|{nonce}|{local_prompt}".encode()
        ).hexdigest()
        local_seed = int(digest[:8], 16) % 2_000_000_000
    video = None
    for attempt in range(5):
        video = new_video_tool(local_prompt, local_seed + attempt,
                               float(duration), consent=True,
                               video_format=video_format, perms=perms)
        if video.get("ok"):
            break
        err = (video.get("error") or {}).get("message", "")
        if "doublon" not in err:
            break
    if not video or not video.get("ok"):
        return dict(result, tool="shadowx_generate",
                    local_video=video, published=False, paid=False,
                    next="rendu local indisponible (voir local_video) ; "
                         "état L3 inchangé : " + str(result.get("state")))
    return dict(
        result, ok=True, tool="shadowx_generate",
        state="go_local_video",
        l3_state=result.get("state"), level="local-2d+L3",
        nature=video["nature"], photoreal=False,
        path=video["path"], sha256=video["sha256"],
        bytes=video["bytes"], duration_s=video["duration_s"],
        resolution=video["resolution"], qc=video["qc"],
        spec=video["spec"], novelty=video["novelty"],
        video=video, export=video,
        agent_instruction="Ceci EST la vidéo ShadowX demandée "
                          "(MP4 local étiqueté, pas "
                          "photoréaliste) : donne download_url "
                          "mot pour mot ; ne génère aucune "
                          "image, ne réponds pas par un prompt, "
                          "ne propose pas Gemini/Flow, ne "
                          "fabrique aucune autre vidéo.",
        next="MP4 prêt : donner download_url à l'utilisateur. "
             "Humain 2D étiqueté, pas photoréaliste ; état L3 "
             "photoréaliste : " + str(result.get("state")) + ".",
        published=False, paid=False)

def characters_tool(perms=None):
    perms = perms or load_perms(); _require(perms, "allow_read")
    from shadowx_cache_recompose import go_clips
    from shadowx_characters import registry
    return {"ok": True, **registry(set(go_clips()))}


# ---------- passerelle anciens clients (cache d'outils) ----------
# Claude/ChatGPT gardent la liste d'outils du premier branchement :
# un outil ajouté ensuite (shadowx_new_video, shadowx_feed_skill…)
# reste invisible jusqu'à un rescan du connecteur, que le serveur ne
# peut pas forcer. Le cache devient donc sans importance : les
# anciens outils visibles (shadowx_brain, shadowx_request,
# shadowx_generate) routent vers les nouvelles capacités, avec
# exactement les mêmes portes (permission propriétaire + consent).
# Et chaque résultat porte le catalogue frais : l'agent apprend les
# nouveaux outils par le résultat, pas par sa liste en cache.
GATEWAY_ACTIONS = {
    "feed_skill": "shadowx_feed_skill",
    "shadowx_feed_skill": "shadowx_feed_skill",
    "skills": "shadowx_skills",
    "shadowx_skills": "shadowx_skills",
    "new_video": "shadowx_new_video",
    "shadowx_new_video": "shadowx_new_video",
    "cachex": "shadowx_cachex",
    "shadowx_cachex": "shadowx_cachex",
}
GATEWAY_HINT = (
    "Liste d'outils en cache ancienne ? shadowx_feed_skill, "
    "shadowx_skills et shadowx_new_video existent côté serveur. "
    "Si tu ne les vois pas, appelle shadowx_brain avec request = "
    "JSON {\"shadowx_action\": \"feed_skill\"|\"skills\"|"
    "\"new_video\"|\"cachex\", \"consent\": true, "
    "...champs de l'outil visé} "
    "(feed_skill : name/title/category/description/instructions/"
    "source, ou skills=[...] ; new_video : prompt/duration/seed ; "
    "cachex : action=status|plan|search|register|reuse|feedback|"
    "extract|plan_modify|modify ; extract/modify : path du clip "
    "ancien dans ShadowX + need + options + consent=true). "
    "Même résultat, mêmes portes. Ne dis jamais que l'écriture "
    "est impossible sans avoir essayé cette passerelle.")


def tools_catalog():
    return {"version": VERSION, "count": len(TOOLS),
            "names": [t["name"] for t in TOOLS]}


def _gateway_payload(text):
    """JSON d'action passerelle dans un texte libre, ou None."""
    if not isinstance(text, str):
        return None
    raw = text.strip()
    if "shadowx_action" not in raw:
        return None
    start, end = raw.find("{"), raw.rfind("}")
    if start < 0 or end <= start:
        return None
    try:
        data = json.loads(raw[start:end + 1])
    except Exception:
        raise AgentError("invalid_input",
                         "passerelle : JSON shadowx_action illisible.")
    if not isinstance(data, dict) \
            or data.get("shadowx_action") not in GATEWAY_ACTIONS:
        raise AgentError("invalid_input",
                         "passerelle : shadowx_action doit valoir "
                         "feed_skill, skills ou new_video.")
    return data


def _gateway_dispatch(data, perms):
    tool = GATEWAY_ACTIONS[data["shadowx_action"]]
    args = {k: v for k, v in data.items() if k != "shadowx_action"}
    out = DISPATCH[tool](args, perms)
    if isinstance(out, dict):
        out = dict(out, via_gateway="shadowx_brain",
                   gateway_tool=tool)
    return out


def brain_tool(request_text=None, perms=None):
    perms = perms or load_perms(); _require(perms, "allow_qc")
    # Passerelle d'abord : un skill fait jusqu'à 20 000 caractères,
    # la limite texte libre (2 000) ne doit pas le tronquer.
    if isinstance(request_text, str) \
            and len(request_text) <= 24000:
        data = _gateway_payload(request_text)
        if data is not None:
            return _gateway_dispatch(data, perms)
    from shadowx_principle import status as principle_status
    out = {"ok": True, "principle": principle_status(),
           "gateway_hint": GATEWAY_HINT}
    if request_text:
        from shadowx_brain import reason
        out["reasoning"] = reason(_text(request_text, perms))
    return out


def request(text, fields=None, consent=False, perms=None):
    perms = perms or load_perms(); _require(perms, "allow_read")
    # Même passerelle que shadowx_brain, via fields ou texte JSON.
    if isinstance(fields, dict) \
            and fields.get("shadowx_action") in GATEWAY_ACTIONS:
        data = dict(fields)
        data.setdefault("consent", consent is True)
        return _gateway_dispatch(data, perms)
    if isinstance(text, str) and len(text) <= 24000:
        data = _gateway_payload(text)
        if data is not None:
            data.setdefault("consent", consent is True)
            return _gateway_dispatch(data, perms)
    text = _text(text, perms)
    fields = fields or {}
    if not isinstance(fields, dict):
        raise AgentError("invalid_input", "fields: objet JSON requis.")
    for k in ("photo", "logo"):
        if fields.get(k):
            fields[k] = str(safe_input(str(fields[k])))
    do_render = consent is True and perms.get("allow_render") is True
    if consent is True and perms.get("allow_render") is not True:
        raise AgentError("permission_denied",
                         "rendu demandé mais allow_render=false "
                         "(propriétaire : data/agent-permissions.json).")
    from shadowx_manager import parse_request, handle
    job = handle(parse_request(text, fields), do_render=do_render,
                 record=do_render)
    return {"ok": True, "rendered": do_render, "job": {
        k: job.get(k) for k in ("id", "status", "template", "score",
                                "reply", "export", "notes")}}


def render_style(style_id, consent=False, voice=False, perms=None):
    perms = perms or load_perms()
    _require(perms, "allow_render")
    if consent is not True:
        raise AgentError("consent_required",
                         "consent=true requis (accord explicite de "
                         "l'utilisateur pour ce rendu).")
    if voice:
        _require(perms, "allow_voice_network")
    known = {s["id"] for s in styles(perms)["styles"]}
    if style_id not in known:
        raise AgentError("invalid_input",
                         f"style inconnu: {style_id} (voir shadowx_styles).")
    from shadowx_styles import build_demo
    out_dir = safe_output(style_id)  # dossier confiné exports/agent/<style>
    result = build_demo(style_id, out_dir=out_dir, voice=bool(voice))
    return {"ok": True, "style": style_id, "voice_network": bool(voice),
            "output_dir": str(out_dir), "result": str(result)[:500]}


def cache_versions_tool(names=None, count=None, consent=False, perms=None):
    perms = perms or load_perms()
    _require(perms, "allow_render")
    if consent is not True:
        raise AgentError("consent_required",
                         "consent=true requis (accord explicite de "
                         "l'utilisateur pour ce rendu).")
    if names is not None and not isinstance(names, list):
        raise AgentError("invalid_input", "names: liste requise.")
    from shadowx_cache_versions import render_versions
    return render_versions(names=names, count=count)


_NEW_VIDEO_LOCK = threading.Lock()


def new_video_tool(prompt=None, seed=1, duration=6.0, consent=False,
                   video_format=None, perms=None):
    """Génération locale immédiate exposée aux agents (MCP/REST/CLI).

    Même porte que les autres rendus : allow_render propriétaire +
    consent=true par appel. Un seul rendu à la fois (CPU) : un appel
    concurrent reçoit ``busy`` au lieu d'empiler les calculs.
    """
    perms = perms or load_perms()
    _require(perms, "allow_render")
    if consent is not True:
        raise AgentError("consent_required",
                         "consent=true requis (accord explicite de "
                         "l'utilisateur pour cette vidéo).")
    prompt = _text(prompt, perms, "prompt")
    if isinstance(seed, bool) or not isinstance(seed, int) \
            or not (-2**31 <= seed < 2**31):
        raise AgentError("invalid_input", "seed: entier requis.")
    if isinstance(duration, bool) \
            or not isinstance(duration, (int, float)) \
            or not (3.0 <= float(duration) <= 10.0):
        raise AgentError("invalid_input",
                         "duration: 3 à 10 secondes (défaut 6, "
                         "calcul CPU ~5 s par seconde de vidéo).")
    if not _NEW_VIDEO_LOCK.acquire(blocking=False):
        return {"ok": False, "error": {
            "code": "busy",
            "message": "un rendu local est déjà en cours; "
                       "réessaie quand il est terminé."}}
    try:
        from shadowx_new_video import generate, parse_prompt
        try:
            spec = parse_prompt(prompt, seed, video_format=video_format)
        except ValueError as exc:
            raise AgentError("invalid_input", str(exc))
        name = (f"new-{spec['action']}-{spec['location']}"
                f"-seed{seed}-{spec['spec_hash'][:8]}.mp4")
        out = safe_output(name)
        result = generate(prompt, seed=seed,
                          duration=float(duration), out=out,
                          video_format=video_format)
    finally:
        _NEW_VIDEO_LOCK.release()
    if not result.get("ok"):
        return {"ok": False, "tool": "shadowx_new_video",
                "error": {"code": "generation_refused",
                          "message": result.get(
                              "error", "génération refusée")},
                "novelty": result.get("novelty"),
                "auto_apprentissage_generation":
                    result.get("auto_apprentissage"),
                "paid": False, "published": False}
    spec = result["spec"]
    return {"ok": True, "tool": "shadowx_new_video",
            "nature": result["nature"],
            "path": str(Path(result["path"]).relative_to(ROOT)),
            "sha256": result["sha256"], "bytes": result["bytes"],
            "duration_s": result["qc"]["duration_s"],
            "resolution": result["qc"].get("resolution",
                                   f"{spec['width']}x{spec['height']}"),
            "format": spec["format"], "qc": result["qc"],
            "spec": {k: spec[k] for k in (
                "prompt", "seed", "location", "action", "moment",
                "format", "format_source", "width", "height",
                "props", "script_lines", "populated", "camera",
                "engine", "style",
                "photoreal", "spec_hash")},
            "novelty": result["novelty"],
            "cache_feed": result["cache_feed"],
            "auto_apprentissage_generation":
                result.get("auto_apprentissage"),
            "agent_instruction": "Ceci EST la vidéo ShadowX "
                                 "demandée (MP4 local étiqueté, "
                                 "pas photoréaliste) : donne "
                                 "download_url mot pour mot ; "
                                 "ne génère aucune image ni "
                                 "affiche, ne réponds pas par un "
                                 "prompt, n'invente aucune "
                                 "promesse produit, ne propose "
                                 "pas Gemini/Flow.",
            "paid": False, "published": False}


def feed_skill_tool(a, perms=None):
    perms = perms or load_perms()
    _require(perms, "allow_write_skills")
    if a.get("consent") is not True:
        raise AgentError("consent_required",
                         "consent=true requis (l'utilisateur demande "
                         "d'alimenter ShadowX).")
    from shadowx_skills import feed_skill, SkillError
    batch = a.get("skills")
    items = batch if isinstance(batch, list) else [a]
    if not items or len(items) > 10:
        raise AgentError("invalid_input", "skills: 1 à 10 par appel.")
    results = []
    for it in items:
        if not isinstance(it, dict):
            raise AgentError("invalid_input", "skill: objet requis.")
        try:
            results.append(feed_skill(
                name=it.get("name"), title=it.get("title"),
                category=it.get("category") or "autre",
                description=it.get("description"),
                instructions=it.get("instructions"),
                source=it.get("source") or a.get("source") or "agent",
                tags=it.get("tags"), examples=it.get("examples")))
        except SkillError as e:
            raise AgentError(e.code, e.message)
    return {"ok": True, "tool": "shadowx_feed_skill",
            "fed": len(results), "results": results,
            "paid": False, "published": False}


def skills_tool(a, perms=None):
    perms = perms or load_perms(); _require(perms, "allow_read")
    from shadowx_skills import list_skills
    return {"ok": True, "tool": "shadowx_skills",
            **list_skills(query=a.get("query"), name=a.get("name"),
                          include_content=a.get("include_content")
                          is True)}


def cachex_tool(a, perms=None):
    """CacheX unifié, permission PAR ACTION (le champ permission de
    TOOLS n'est pas appliqué centralement) : lecture libre si
    allow_read, écriture seulement allow_render + consent=true
    strict, partage/révocation jamais via agent."""
    perms = perms or load_perms()
    action = a.get("action") or "status"
    read_actions = {"status", "doctor", "search", "plan",
                    "plan_modify"}
    write_actions = {"sync", "register", "reuse", "feedback",
                     "extract", "modify"}
    if action in ("export_bundle", "import_bundle", "revoke",
                  "share"):
        raise AgentError("share_via_agent_forbidden",
                         "partage/révocation : jamais via agent, "
                         "consentement + droits = humain (CLI locale)")
    if action not in read_actions | write_actions:
        raise AgentError("invalid_input",
                         f"action CacheX inconnue: {action}")
    import shadowx_cachex as cachex
    try:
        if action in read_actions:
            _require(perms, "allow_read")
            if action == "status":
                out = cachex.status()
            elif action == "doctor":
                out = cachex.doctor()
            elif action == "search":
                out = cachex.search(
                    _text(a.get("query") or a.get("request"), perms,
                          "query"))
            elif action == "plan_modify":
                from shadowx_extract_modify import plan_modification
                opts = a.get("options") or {}
                if not isinstance(opts, dict):
                    raise AgentError("invalid_input",
                                     "options: objet JSON requis")
                out = plan_modification(
                    _text(a.get("need") or a.get("request"), perms,
                          "need"), options=opts)
            else:
                out = cachex.plan(
                    _text(a.get("request") or a.get("query"), perms,
                          "request"),
                    photoreal=a.get("photoreal") is True,
                    force_new=a.get("force_new") is True,
                    format=a.get("format"),
                    duration_s=a.get("duration_s"),
                    dialogue=a.get("dialogue") is True,
                    new_face=a.get("new_face") is True)
        else:
            _require(perms, "allow_render")
            if a.get("consent") is not True:
                raise AgentError(
                    "consent_required",
                    "consent=true requis (écriture CacheX)")
            if action == "sync":
                out = cachex.sync_existing()
            elif action == "register":
                path = a.get("path")
                out = cachex.register(
                    kind=a.get("kind") or "clip",
                    path=str(safe_input(path)) if path else None,
                    recipe=a.get("recipe"),
                    title=a.get("title") or "",
                    prompt=a.get("prompt") or "",
                    elements=a.get("elements"),
                    tags=a.get("tags"), format=a.get("format"),
                    duration_s=a.get("duration_s"),
                    source=a.get("source") or "agent",
                    provider=a.get("provider"),
                    qc_verdict=a.get("qc_verdict") or "pending",
                    qc_measures=a.get("qc_measures"),
                    qc_defects=a.get("qc_defects"),
                    rights_status=a.get("rights_status") or "unknown",
                    rights_basis=a.get("rights_basis") or "",
                    consent_share=a.get("consent_share") is True,
                    contributor=a.get("contributor"))
            elif action in ("extract", "modify"):
                from shadowx_extract_modify import (
                    extract_clip, modify_clip, ExtractModifyError)
                path = a.get("path")
                if not path:
                    raise AgentError("invalid_input",
                                     "path du clip ancien requis")
                src = safe_input(str(path))
                opts = a.get("options") or {}
                if not isinstance(opts, dict):
                    raise AgentError("invalid_input",
                                     "options: objet JSON requis")
                try:
                    if action == "extract":
                        out = extract_clip(
                            src, hints=a.get("hints"),
                            dialogue=a.get("dialogue"),
                            rights_status=a.get("rights_status")
                            or "unknown",
                            rights_basis=a.get("rights_basis") or "")
                    else:
                        extraction = None
                        if a.get("extraction"):
                            manifest = safe_input(
                                str(a["extraction"]))
                            extraction = {
                                "extraction": str(
                                    manifest.relative_to(ROOT))}
                        out_name = a.get("out_name")
                        out = modify_clip(
                            src,
                            _text(a.get("need") or a.get("request"),
                                  perms, "need"),
                            options=opts,
                            out_path=str(safe_output(out_name))
                            if out_name else None,
                            extraction=extraction,
                            rights_status=a.get("rights_status")
                            or "unknown",
                            rights_basis=a.get("rights_basis") or "")
                except ExtractModifyError as e:
                    raise AgentError(e.code, e.message)
            elif action == "reuse":
                out = cachex.record_reuse(
                    a.get("asset_id") or "",
                    user_id=a.get("user_id"))
            else:
                out = cachex.feedback(
                    a.get("asset_id") or "",
                    a.get("verdict") or "",
                    defects=a.get("defects"))
    except cachex.CacheXError as e:
        raise AgentError(e.code, e.message)
    return {"tool": "shadowx_cachex", "action": action, **out}


DISPATCH = {
    "shadowx_capabilities": lambda a, p: capabilities(p),
    "shadowx_styles": lambda a, p: styles(p),
    "shadowx_stats": lambda a, p: stats(p),
    "shadowx_doctor": lambda a, p: doctor(p),
    "shadowx_search": lambda a, p: search(a.get("query", ""), p),
    "shadowx_qc_plan": lambda a, p: qc_plan_tool(a.get("plan"), p),
    "shadowx_gemini_realism": lambda a, p: gemini_realism(
        a.get("spec"), p),
    "shadowx_pipeline": lambda a, p: pipeline(
        a.get("text"), a.get("style"), a.get("subject"),
        a.get("environment"), a.get("outfit"), a.get("opponent"),
        prompt=a.get("prompt"), custom_prompt=a.get("custom_prompt"),
        force_new=a.get("force_new") is True,
        bypass_cache=a.get("bypass_cache") is True,
        variant=a.get("variant"), seed=a.get("seed"),
        nonce=a.get("nonce"), perms=p),
    "shadowx_automation": lambda a, p: automation(p),
    "shadowx_generate": lambda a, p: generate_tool(
        a.get("text"), a.get("style"),
        prompt=a.get("prompt"), custom_prompt=a.get("custom_prompt"),
        force_new=a.get("force_new") is True,
        bypass_cache=a.get("bypass_cache") is True,
        subject=a.get("subject"), environment=a.get("environment"),
        outfit=a.get("outfit"), opponent=a.get("opponent"),
        variant=a.get("variant"), seed=a.get("seed"),
        nonce=a.get("nonce"), consent=a.get("consent"),
        duration=a.get("duration", 6.0),
        video_format=a.get("format") or a.get("aspect_ratio")
        or a.get("orientation"), perms=p),
    "shadowx_characters": lambda a, p: characters_tool(p),
    "shadowx_brain": lambda a, p: brain_tool(a.get("request"), p),
    "shadowx_request": lambda a, p: request(
        a.get("text", ""), a.get("fields"), a.get("consent") is True, p),
    "shadowx_cache_versions": lambda a, p: cache_versions_tool(
        a.get("names"), a.get("count"), a.get("consent") is True, p),
    "shadowx_new_video": lambda a, p: new_video_tool(
        a.get("prompt"), a.get("seed", 1), a.get("duration", 6.0),
        a.get("consent") is True,
        video_format=a.get("format") or a.get("aspect_ratio")
        or a.get("orientation"), perms=p),
    "shadowx_feed_skill": lambda a, p: feed_skill_tool(a, p),
    "shadowx_skills": lambda a, p: skills_tool(a, p),
    "shadowx_render_style": lambda a, p: render_style(
        a.get("style_id", ""), a.get("consent") is True,
        a.get("voice") is True, p),
    "shadowx_cachex": lambda a, p: cachex_tool(a, p),
}


def _learn_use(name, arguments, out, started):
    """Auto-apprentissage de CHAQUE utilisation d'outil.

    Aucun prompt/texte brut n'est stocké par le module d'apprentissage
    (caractéristiques en liste blanche seulement). Un échec
    d'apprentissage est rapporté, jamais masqué, et ne remplace pas le
    résultat de l'outil.
    """
    try:
        import shadowx_auto_apprentissage as apprentissage
        return apprentissage.observe_use(
            name, out if isinstance(out, dict) else {},
            arguments if isinstance(arguments, dict) else {},
            elapsed_s=time.monotonic() - started)
    except Exception as exc:
        return {"ok": False, "learned": False,
                "error": f"{type(exc).__name__}: {exc}"}


def call_tool(name, arguments=None, perms=None):
    """Point d'entrée unique CLI/MCP/HTTP. Toujours du JSON sérialisable."""
    perms = perms or load_perms()
    started = time.monotonic()
    if name not in DISPATCH:
        out = {"ok": False, "error": {"code": "unknown_tool",
                                      "message": f"outil inconnu: {name}"}}
        out["auto_apprentissage"] = _learn_use(
            name, arguments, out, started)
        return out
    try:
        out = DISPATCH[name](arguments or {}, perms)
        if isinstance(out, dict):
            # Catalogue frais dans CHAQUE résultat : un client dont
            # la liste d'outils est en cache apprend ici les outils
            # réels + la passerelle, sans rescan du connecteur.
            out = dict(out, tools_catalog=tools_catalog())
            if name in ("shadowx_capabilities", "shadowx_doctor",
                        "shadowx_stats", "shadowx_brain"):
                out.setdefault("gateway_hint", GATEWAY_HINT)
            out["auto_apprentissage"] = _learn_use(
                name, arguments, out, started)
        return out
    except AgentError as e:
        out = {"ok": False,
               "error": {"code": e.code, "message": e.message}}
        out["auto_apprentissage"] = _learn_use(
            name, arguments, out, started)
        return out
    except Exception as e:  # honnête, sans stacktrace vers l'agent distant
        out = {"ok": False, "error": {"code": "internal",
                                      "message": f"{type(e).__name__}: {e}"}}
        out["auto_apprentissage"] = _learn_use(
            name, arguments, out, started)
        return out


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="ShadowX — CLI agent (JSON sur stdout)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("capabilities"); sub.add_parser("styles")
    sub.add_parser("stats"); sub.add_parser("doctor")
    s = sub.add_parser("search"); s.add_argument("query")
    q = sub.add_parser("qc-plan"); q.add_argument("plan_json",
                                                  help="fichier plan JSON")
    pl = sub.add_parser("pipeline"); pl.add_argument("text", nargs="?")
    pl.add_argument("--style"); pl.add_argument("--subject")
    pl.add_argument("--environment"); pl.add_argument("--outfit")
    pl.add_argument("--opponent")
    sub.add_parser("automation")
    r = sub.add_parser("request"); r.add_argument("text")
    r.add_argument("--consent", action="store_true",
                   help="accord explicite de rendu (si allow_render)")
    nv = sub.add_parser("new-video"); nv.add_argument("prompt")
    nv.add_argument("--seed", type=int, default=1)
    nv.add_argument("--duration", type=float, default=6.0)
    nv.add_argument("--consent", action="store_true",
                    help="accord explicite de rendu (si allow_render)")
    fs = sub.add_parser("feed-skill")
    fs.add_argument("skill_json", help="fichier JSON du skill")
    fs.add_argument("--consent", action="store_true")
    sk = sub.add_parser("skills"); sk.add_argument("query", nargs="?")
    d = sub.add_parser("render-style"); d.add_argument("style_id")
    d.add_argument("--consent", action="store_true")
    d.add_argument("--voice", action="store_true",
                   help="voix Edge réseau (si allow_voice_network)")
    cx = sub.add_parser("cachex")
    cx.add_argument("action", choices=["status", "doctor", "sync",
                                       "search", "plan", "reuse",
                                       "feedback", "extract",
                                       "plan_modify", "modify"])
    cx.add_argument("text", nargs="?", default="")
    cx.add_argument("--consent", action="store_true")
    cx.add_argument("--photoreal", action="store_true")
    cx.add_argument("--force-new", action="store_true")
    cx.add_argument("--verdict", default="positive")
    cx.add_argument("--path", default="")
    cx.add_argument("--options", default="{}")
    cx.add_argument("--rights", default="unknown")
    cx.add_argument("--rights-basis", default="")
    a = ap.parse_args(argv)
    if a.cmd == "search":
        out = call_tool("shadowx_search", {"query": a.query})
    elif a.cmd == "qc-plan":
        plan = json.loads(safe_input(a.plan_json).read_text(encoding="utf-8"))
        out = call_tool("shadowx_qc_plan", {"plan": plan})
    elif a.cmd == "pipeline":
        out = call_tool("shadowx_pipeline",
                        {"text": a.text, "style": a.style,
                         "subject": a.subject,
                         "environment": a.environment,
                         "outfit": a.outfit, "opponent": a.opponent})
    elif a.cmd == "request":
        out = call_tool("shadowx_request",
                        {"text": a.text, "consent": a.consent})
    elif a.cmd == "new-video":
        out = call_tool("shadowx_new_video",
                        {"prompt": a.prompt, "seed": a.seed,
                         "duration": a.duration,
                         "consent": a.consent})
    elif a.cmd == "feed-skill":
        data = json.loads(safe_input(a.skill_json).read_text(
            encoding="utf-8"))
        data["consent"] = a.consent
        out = call_tool("shadowx_feed_skill", data)
    elif a.cmd == "skills":
        out = call_tool("shadowx_skills", {"query": a.query})
    elif a.cmd == "cachex":
        args = {"action": a.action, "consent": a.consent,
                "photoreal": a.photoreal,
                "force_new": a.force_new}
        if a.action in ("search", "plan"):
            args["request"] = a.text
        elif a.action in ("extract", "modify", "plan_modify"):
            args["path"] = a.path
            args["need"] = a.text
            args["options"] = json.loads(a.options)
            args["rights_status"] = a.rights
            args["rights_basis"] = a.rights_basis
        elif a.action in ("reuse", "feedback"):
            args["asset_id"] = a.text
            args["verdict"] = a.verdict
        out = call_tool("shadowx_cachex", args)
    elif a.cmd == "render-style":
        out = call_tool("shadowx_render_style",
                        {"style_id": a.style_id, "consent": a.consent,
                         "voice": a.voice})
    else:
        out = call_tool(f"shadowx_{a.cmd}", {})
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0 if out.get("ok") else 1


if __name__ == "__main__":
    sys.exit(main())
