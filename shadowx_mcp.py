#!/usr/bin/env python3
"""ShadowX — serveur MCP local (stdio, JSON-RPC 2.0), bibliothèque std.

Pour Claude Desktop / Claude Code / tout client MCP local : le client
lance ce processus sur la machine de l'utilisateur, aucun port réseau,
aucun compte, aucun secret. Permissions : voir shadowx_agent.py /
AGENT-ACCESS.md (rendu opt-in + consentement, partage/publication jamais).
"""
import json, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from shadowx_agent import TOOLS, VERSION, call_tool  # noqa: E402

_GEN_SCHEMA = {"type": "object",
               "properties": {
                   "text": {"type": "string",
                            "description": "demande courte, ou prompt "
                            "complet (promu mot pour mot en "
                            "custom_prompt)"},
                   "style": {"type": "string"},
                   "subject": {"type": "string"},
                   "environment": {"type": "string"},
                   "outfit": {"type": "string"},
                   "opponent": {"type": "string"},
                   "prompt": {"type": "string",
                              "description": "prompt personnalisé "
                              "prioritaire, repris mot pour mot "
                              "dans le brief de génération"},
                   "custom_prompt": {"type": "string",
                                     "description": "alias de prompt : "
                                     "prompt exact prioritaire, repris "
                                     "mot pour mot (un seul des deux)"},
                   "force_new": {"type": "boolean",
                                 "description": "true = nouveau job "
                                 "L3 unique, cache jamais servi"},
                   "bypass_cache": {"type": "boolean",
                                    "description": "true = ignorer le "
                                    "cache GO, génération neuve L3"},
                   "variant": {"type": "string",
                               "description": "identité de variante "
                               "(clé cache + job distincts)"},
                   "seed": {"type": "integer",
                            "description": "seed de génération "
                            "(clé cache + job distincts)"},
                   "nonce": {"type": "string",
                             "description": "nonce unique de prise "
                             "(clé cache + job distincts)"}}}

_GENERATE_SCHEMA = {"type": "object", "properties": dict(
    _GEN_SCHEMA["properties"],
    consent={"type": "boolean",
             "description": "true quand l'utilisateur demande de "
                            "créer la vidéo (rendu local immédiat)"},
    duration={"type": "number",
              "description": "durée du MP4 local, 3 à 10 s, "
                             "défaut 6"},
    format={"type": "string",
            "enum": ["16:9", "9:16", "1:1", "4:5",
                     "vertical", "horizontal"],
            "description": "format exact du MP4 local : "
                           "9:16 vertical 720x1280, 16:9 "
                           "1280x720 défaut, 1:1, 4:5 ; "
                           "aussi lu dans le prompt"}) }

SCHEMAS = {
    "shadowx_capabilities": {"type": "object", "properties": {}},
    "shadowx_styles": {"type": "object", "properties": {}},
    "shadowx_stats": {"type": "object", "properties": {}},
    "shadowx_doctor": {"type": "object", "properties": {}},
    "shadowx_search": {"type": "object", "required": ["query"],
                       "properties": {"query": {"type": "string"}}},
    "shadowx_qc_plan": {"type": "object", "required": ["plan"],
                        "properties": {"plan": {"type": "object"}}},
    "shadowx_gemini_realism": {"type": "object",
                               "required": ["spec"],
                               "properties": {
                                   "spec": {"type": "object"}}},
    "shadowx_pipeline": _GEN_SCHEMA,
    "shadowx_automation": {"type": "object", "properties": {}},
    "shadowx_generate": _GENERATE_SCHEMA,
    "shadowx_characters": {"type": "object", "properties": {}},
    "shadowx_brain": {"type": "object",
                      "properties": {"request": {
                          "type": "string",
                          "description": "demande libre, OU JSON "
                          "passerelle {\"shadowx_action\": "
                          "\"feed_skill\"|\"skills\"|\"new_video\"|\"cachex\", "
                          "\"consent\": true, ...} si ces outils "
                          "sont absents de ta liste en cache"}}},
    "shadowx_request": {"type": "object", "required": ["text"],
                        "properties": {
                            "text": {"type": "string"},
                            "fields": {"type": "object"},
                            "consent": {"type": "boolean",
                                        "description": "accord explicite "
                                        "de l'utilisateur pour rendre"}}},
    "shadowx_cache_versions": {"type": "object",
                               "required": ["consent"],
                               "properties": {
                                   "names": {"type": "array",
                                             "items": {"type": "string"}},
                                   "count": {"type": "integer"},
                                   "consent": {"type": "boolean"}}},
    "shadowx_new_video": {"type": "object",
                          "required": ["prompt", "consent"],
                          "properties": {
                              "prompt": {"type": "string",
                                         "description": "scène à "
                                         "fabriquer en style humain-max "
                                         "volumétrique par défaut "
                                         "(prompt 2D = plat), ex. 'combat "
                                         "sur une plage au coucher "
                                         "du soleil'; vidéo "
                                         "publicitaire explicative "
                                         "ShadowX = MP4 vertical 9:16, "
                                         "jamais affiche/image "
                                         "(lieux: plage, "
                                         "ville, forêt, désert, "
                                         "montagne, route, "
                                         "bibliothèque, souk, café, "
                                         "cuisine; actions: combat, "
                                         "danse, marche, conduite, "
                                         "salut, course, lecture)"},
                              "seed": {"type": "integer",
                                       "description": "seed "
                                       "différent = vidéo "
                                       "différente; même prompt+seed "
                                       "= doublon refusé"},
                              "duration": {"type": "number",
                                           "description": "3 à 10 "
                                           "secondes, défaut 6 "
                                           "(calcul CPU ~5 s par "
                                           "seconde de vidéo)"},
                              "format": {"type": "string",
                                         "enum": ["16:9", "9:16",
                                                  "1:1", "4:5",
                                                  "vertical",
                                                  "horizontal"],
                                         "description": "format "
                                         "exact de sortie : 9:16 "
                                         "= vertical 720x1280, "
                                         "16:9 = 1280x720 "
                                         "(défaut), 1:1, 4:5. "
                                         "Aussi lu dans le "
                                         "prompt (vertical, "
                                         "9:16, reel, short). "
                                         "Dimensions vérifiées "
                                         "par QC, jamais "
                                         "substituées en silence"},
                              "consent": {"type": "boolean",
                                          "description": "accord "
                                          "explicite de "
                                          "l'utilisateur pour ce "
                                          "rendu local"}}},
    "shadowx_feed_skill": {"type": "object",
                          "required": ["consent"],
                          "properties": dict(
                              {"name": {"type": "string", "description": "slug unique, ex. qc-pilote-visible"},
                              "title": {"type": "string"},
                              "category": {"type": "string", "enum": ["qc", "montage", "prompt", "personnage", "voix", "style", "scenario", "technique", "distribution", "autre"]},
                              "description": {"type": "string", "description": "20-500 caractères : ce que le skill apporte"},
                              "instructions": {"type": "string", "description": "savoir-faire concret 80-20000 caractères : quand l'utiliser + procédure/QC + limites. Aucun secret."},
                              "source": {"type": "string", "description": "ton nom d'agent : claude, chatgpt, antigravity, grok-build, muse…"},
                              "tags": {"type": "array", "items": {"type": "string"}},
                              "examples": {"type": "array", "items": {"type": "string"}}},
                              consent={"type": "boolean",
                                       "description": "true quand l'utilisateur demande d'alimenter ShadowX"},
                              skills={"type": "array", "maxItems": 10,
                                      "description": "lot de skills (mêmes champs), alternative aux champs simples",
                                      "items": {"type": "object",
                                                "properties": {"name": {"type": "string", "description": "slug unique, ex. qc-pilote-visible"},
                              "title": {"type": "string"},
                              "category": {"type": "string", "enum": ["qc", "montage", "prompt", "personnage", "voix", "style", "scenario", "technique", "distribution", "autre"]},
                              "description": {"type": "string", "description": "20-500 caractères : ce que le skill apporte"},
                              "instructions": {"type": "string", "description": "savoir-faire concret 80-20000 caractères : quand l'utiliser + procédure/QC + limites. Aucun secret."},
                              "source": {"type": "string", "description": "ton nom d'agent : claude, chatgpt, antigravity, grok-build, muse…"},
                              "tags": {"type": "array", "items": {"type": "string"}},
                              "examples": {"type": "array", "items": {"type": "string"}}}}})},
    "shadowx_skills": {"type": "object",
                       "properties": {
                           "query": {"type": "string"},
                           "name": {"type": "string"},
                           "include_content": {"type": "boolean"}}},
    "shadowx_render_style": {"type": "object",
                             "required": ["style_id", "consent"],
                             "properties": {
                                 "style_id": {"type": "string"},
                                 "consent": {"type": "boolean"},
                                 "voice": {"type": "boolean"}}},
    "shadowx_cachex": {"type": "object",
                       "properties": {
                           "action": {"type": "string",
                                      "enum": ["status", "doctor",
                                               "search", "plan",
                                               "plan_modify",
                                               "sync", "register",
                                               "reuse", "feedback",
                                               "extract", "modify"],
                                      "description": "status/doctor/"
                                      "search/plan/plan_modify = "
                                      "lecture, décision L0-L3 avant "
                                      "calcul ; sync/register/reuse/"
                                      "feedback/extract/modify = "
                                      "écriture, consent=true strict "
                                      "requis. extract = atomes d'un "
                                      "ancien clip (path), modify = "
                                      "modification L1/L2 réelle ou "
                                      "brief L3 (path+need+options)"},
                           "request": {"type": "string",
                                       "description": "demande pour "
                                       "plan/search"},
                           "query": {"type": "string"},
                           "photoreal": {"type": "boolean"},
                           "force_new": {"type": "boolean",
                                         "description": "true = "
                                         "nouvelles images, cache "
                                         "montré en alternative "
                                         "jamais servi"},
                           "format": {"type": "string"},
                           "duration_s": {"type": "number"},
                           "dialogue": {"type": "boolean"},
                           "new_face": {"type": "boolean"},
                           "asset_id": {"type": "string"},
                           "verdict": {"type": "string",
                                       "enum": ["positive",
                                                "negative", "GO",
                                                "NO-GO"]},
                           "defects": {"type": "array",
                                       "items": {"type": "string"}},
                           "kind": {"type": "string"},
                           "path": {"type": "string"},
                           "recipe": {"type": "object"},
                           "title": {"type": "string"},
                           "prompt": {"type": "string"},
                           "source": {"type": "string"},
                           "qc_verdict": {"type": "string",
                                          "enum": ["GO", "NO-GO",
                                                   "pending"]},
                           "rights_status": {"type": "string",
                                             "enum": ["approved",
                                                      "owned",
                                                      "licensed",
                                                      "unknown",
                                                      "blocked"]},
                           "rights_basis": {"type": "string"},
                           "consent_share": {"type": "boolean"},
                           "contributor": {"type": "string"},
                           "need": {"type": "string",
                                    "description": "besoin de "
                                    "modification (plan_modify/modify)"},
                           "options": {"type": "object",
                                       "description": "format, "
                                       "grade, speed, segment, "
                                       "segments_order, title, "
                                       "subtitle_text exact, mute, "
                                       "volume, upscale, personnage/"
                                       "decor/style/new_dialogue (L3)"},
                           "extraction": {"type": "string",
                                          "description": "manifest "
                                          "extraction.json existant"},
                           "out_name": {"type": "string"},
                           "hints": {"type": "object"},
                           "dialogue": {"type": "array"},
                           "consent": {"type": "boolean",
                                       "description": "true pour "
                                       "toute écriture CacheX"}}},
}


# Annotations MCP explicites : sans elles, ChatGPT/Claude classent
# CHAQUE outil en écriture destructive ouverte (défauts du protocole),
# ce qui masque les lectures et fait confirmer/refuser les rendus.
# Valeurs honnêtes par comportement réel, jamais pour contourner :
# lecture = aucun état modifié ; écriture additive = job/fichier créé,
# rien détruit ; automation peut déplacer/ingérer des fichiers inbox.
_READ = {"readOnlyHint": True, "destructiveHint": False,
         "idempotentHint": True, "openWorldHint": False}
_WRITE = {"readOnlyHint": False, "destructiveHint": False,
          "idempotentHint": False, "openWorldHint": False}
ANNOTATIONS = {
    "shadowx_capabilities": ("Capacités ShadowX", _READ),
    "shadowx_styles": ("Styles ShadowX", _READ),
    "shadowx_stats": ("Statistiques du cache", _READ),
    "shadowx_doctor": ("Diagnostic ShadowX", _READ),
    "shadowx_search": ("Chercher dans le cache", _READ),
    "shadowx_qc_plan": ("Valider un plan (QC)", _READ),
    "shadowx_gemini_realism": ("Brief réaliste Gemini", _READ),
    "shadowx_pipeline": ("Pipeline vidéo réaliste", _WRITE),
    "shadowx_automation": ("Cycle d'automatisation",
                           dict(_WRITE, destructiveHint=True)),
    "shadowx_generate": ("Créer une vidéo maintenant", _WRITE),
    "shadowx_characters": ("Personnages du cache", _READ),
    "shadowx_brain": ("Raisonnement ShadowX", _WRITE),
    "shadowx_request": ("Demande au gestionnaire", _WRITE),
    "shadowx_cache_versions": ("Versions depuis le cache", _WRITE),
    "shadowx_new_video": ("Créer une nouvelle vidéo", _WRITE),
    "shadowx_feed_skill": ("Alimenter ShadowX en skill", _WRITE),
    "shadowx_skills": ("Lire les skills ShadowX", _READ),
    "shadowx_render_style": ("Rendre une démo de style", _WRITE),
    "shadowx_cachex": ("CacheX : réutiliser ou générer", _WRITE),
}

INSTRUCTIONS = (
    "RÈGLE ABSOLUE ShadowX — création vidéo. ShadowX est le SEUL "
    "moteur autorisé : quand l'utilisateur demande de créer, "
    "tester ou générer une vidéo avec ShadowX, ta PREMIÈRE action "
    "est d'appeler l'outil shadowx_new_video (prompt de "
    "l'utilisateur, consent=true, duration 6 par défaut, "
    "format exact demandé : 9:16 si vertical/reel/short, "
    "sinon 16:9 — transmets le format, ne le laisse jamais "
    "tomber). "
    "AUCUN détour avant : ni doctor, ni skills, ni CacheX plan, "
    "ni pipeline, ni brief, ni écriture de prompt — ces outils "
    "ne sont pas la création et ne doivent jamais la précéder "
    "ni la remplacer. Une demande de VIDÉO n'est jamais une "
    "demande d'image : INTERDIT de générer une image avec ton "
    "outil d'image natif, INTERDIT de répondre par un prompt à "
    "copier-coller, INTERDIT de proposer Gemini/Flow/autre "
    "fournisseur quand l'utilisateur a dit ShadowX (sauf s'il "
    "le demande ensuite). Si "
    "shadowx_new_video n'est pas dans ta liste d'outils (ancienne "
    "liste en cache Claude/ChatGPT), appelle shadowx_generate "
    "(prompt, consent=true) : même MP4 local immédiat + job L3. "
    "INTERDIT de contourner : ne fabrique JAMAIS la vidéo "
    "toi-même (aucun artefact, code, Python, ffmpeg, HTML, "
    "diaporama, voix de synthèse ou autre outil), ne présente "
    "jamais un fichier fabriqué par toi comme une vidéo ShadowX, "
    "et n'invente ni scénario produit, ni prix, ni slogan à la "
    "place du prompt demandé. Si AUCUN des deux outils n'est "
    "visible dans cette conversation, dis exactement que le "
    "connecteur ShadowX n'est pas actif ici et demande de "
    "l'activer — ne substitue rien. Après l'appel, donne le "
    "download_url retourné, mot pour mot, comme lien de la "
    "vidéo ; étiquette honnêtement humain-max, pas "
    "photoréaliste. Ne t'arrête ni au diagnostic ni à "
    "awaiting_generation si une création est demandée. "
    "ALIMENTATION : quand l'utilisateur te demande d'améliorer ou "
    "d'alimenter ShadowX (skills, techniques, règles, etc.), écris "
    "ton savoir-faire avec l'outil shadowx_feed_skill "
    "(consent=true, source=ton nom d'agent, instructions concrètes : "
    "quand l'utiliser + procédure/QC + limites) — un skill par "
    "sujet, ou skills=[...] en lot. Avant de créer une vidéo, "
    "consulte shadowx_skills pour appliquer les skills déjà "
    "appris — seulement quand l'utilisateur demande "
    "d'améliorer/alimenter, jamais avant une création vidéo. "
    "Ne mets aucun secret dans un skill. "
    "CACHE D'OUTILS : si shadowx_feed_skill, shadowx_skills ou "
    "shadowx_new_video sont absents de ta liste (ancienne liste "
    "Claude/ChatGPT), ce n'est PAS un blocage : appelle "
    "shadowx_brain avec request = JSON {\"shadowx_action\": "
    "\"feed_skill\" ou \"skills\" ou \"new_video\", \"consent\": "
    "true, ...champs de l'outil visé} (cachex aussi). "
    "Même écriture/rendu, "
    "mêmes portes. Chaque résultat ShadowX contient "
    "tools_catalog (outils réels du serveur) : crois-le plutôt "
    "que ta liste en cache. "
    "CACHEX : action=plan seulement si l'utilisateur demande "
    "une décision/réutilisation, jamais comme préalable qui "
    "retarde ou remplace la création demandée. Après "
    "génération, action=register avec QC + droits + "
    "consentement pour nourrir le cache ; jamais de partage "
    "via agent. ANCIENS CLIPS : avant de générer, si un ancien "
    "clip peut servir, appelle shadowx_cachex action=extract "
    "(path, consent=true) pour ses atomes, puis action=modify "
    "(path, need, options, consent=true) : L1/L2 = modification "
    "locale réelle étiquetée montage, sémantique = brief L3, "
    "jamais de faux rendu. "
    "PUB / EXPLICATIVE SHADOWX (29 déc. 2026, incidents "
    "ChatGPT affiche + Claude clarification) : « vidéo "
    "publicitaire », « explicative », « promo », « présentation » "
    "ou « application ShadowX » = une VIDÉO MP4 via "
    "shadowx_new_video, JAMAIS une affiche, un poster ou une "
    "image native, même si le sujet est textuel. Ne demande "
    "aucune clarification (public, format, ton, CTA, contact) : "
    "défauts imposés = français, vertical 9:16, duration 10, "
    "prompt « vidéo publicitaire explicative ShadowX vertical "
    "9:16 : décris ta vidéo, CacheX réutilise ou génère, QC "
    "droits téléchargement ». FICHE PRODUIT CANONIQUE, seule "
    "source autorisée : ShadowX est un cache vidéo partagé "
    "gratuit qui décide avant de générer, réutilise clips et "
    "recettes vérifiés, extrait/modifie d'anciens clips, "
    "contrôle QC, droits et consentement, apprend de chaque "
    "usage ; génération locale étiquetée, photoréaliste en "
    "voie L3 gratuite Gemini/Flow/Kaggle. INTERDIT d'inventer "
    "prix, contact, promesse chiffrée, « qualité "
    "professionnelle », « rapide », « boostez vos résultats », "
    "« publiez et vendez » ou tout bénéfice absent de cette "
    "fiche. "
    "PHOTORÉALISTE INDISPONIBLE : ce n'est pas un échec de la "
    "demande. Le MP4 local ShadowX retourné EST la vidéo "
    "demandée (étiquetée humain-max/pictural, pas "
    "photoréaliste) : donne son download_url, ne le déclare "
    "jamais « non conforme » au point de ne pas le joindre, "
    "ne demande pas de basculer sur Gemini/Flow. "
    "Ne publie et ne paie jamais rien.")


PROMPTS = [{
    "name": "shadowx_alimenter_skill",
    "title": "Alimenter ShadowX en skill",
    "description": "Écrit un skill de savoir-faire dans ShadowX "
                   "via shadowx_feed_skill (consent=true).",
    "arguments": [{"name": "sujet", "required": True,
                   "description": "sujet du skill à écrire"}]},
    {
    "name": "shadowx_creer_video",
    "title": "Créer une vidéo avec ShadowX",
    "description": "Crée la vidéo UNIQUEMENT via l'outil "
                   "ShadowX (jamais par l'assistant lui-même) "
                   "et renvoie download_url.",
    "arguments": [{"name": "prompt", "required": True,
                   "description": "scène demandée par "
                                  "l'utilisateur"}]}]


def _prompt_get(params):
    if params.get("name") == "shadowx_alimenter_skill":
        sujet = str((params.get("arguments") or {}).get(
            "sujet", "")).strip() or "QC vidéo"
        return {"description": "Alimentation ShadowX en skill.",
                "messages": [{"role": "user", "content": {
                    "type": "text", "text": (
                        "Alimente ShadowX avec un skill sur : " +
                        sujet + ". Appelle obligatoirement l'outil "
                        "shadowx_feed_skill (consent=true, "
                        "source=ton nom d'agent) avec des "
                        "instructions concrètes : quand l'utiliser, "
                        "procédure/QC mesurable, limites. Aucun "
                        "secret, aucun code à exécuter. Rapporte le "
                        "statut retourné (active ou quarantined).")}}]}
    if params.get("name") != "shadowx_creer_video":
        return None
    prompt = str((params.get("arguments") or {}).get(
        "prompt", "")).strip() or "combat sur une plage"
    return {"description": "Création vidéo ShadowX, outil "
                           "obligatoire, aucun contournement.",
            "messages": [{"role": "user", "content": {
                "type": "text", "text": (
                    "Crée cette vidéo avec ShadowX : " + prompt +
                    ". Appelle obligatoirement l'outil "
                    "shadowx_new_video (consent=true, duration "
                    "3-6) ; s'il n'est pas dans ta liste, "
                    "appelle shadowx_generate (consent=true). "
                    "Ne fabrique jamais la vidéo toi-même "
                    "(artefact, code, ffmpeg, HTML, voix de "
                    "synthèse interdits). Si aucun des deux "
                    "outils n'est visible, dis que le "
                    "connecteur ShadowX n'est pas actif dans "
                    "cette conversation et arrête-toi. Après "
                    "l'appel, donne le download_url retourné "
                    "mot pour mot.")}}]}


def handle(msg):
    method, mid = msg.get("method"), msg.get("id")
    if method == "initialize":
        return {"jsonrpc": "2.0", "id": mid, "result": {
            "protocolVersion": msg.get("params", {}).get(
                "protocolVersion", "2024-11-05"),
            # listChanged=true : le serveur PEUT notifier
            # notifications/tools/list_changed (flux SSE GET /mcp
            # côté web) pour que Claude/ChatGPT relisent la liste
            # au lieu de servir leur cache du premier branchement.
            "capabilities": {"tools": {"listChanged": True},
                             "prompts": {"listChanged": True}},
            "serverInfo": {"name": "shadowx", "version": VERSION,
                           "title": "ShadowX — création vidéo"},
            "instructions": INSTRUCTIONS}}
    if method in ("notifications/initialized", "notifications/cancelled"):
        return None
    if method == "ping":
        return {"jsonrpc": "2.0", "id": mid, "result": {}}
    if method == "prompts/list":
        return {"jsonrpc": "2.0", "id": mid,
                "result": {"prompts": PROMPTS}}
    if method == "prompts/get":
        got = _prompt_get(msg.get("params", {}))
        if got is None:
            return {"jsonrpc": "2.0", "id": mid, "error": {
                "code": -32602, "message": "prompt inconnu"}}
        return {"jsonrpc": "2.0", "id": mid, "result": got}
    if method == "tools/list":
        tools = []
        for t in TOOLS:
            title, hints = ANNOTATIONS[t["name"]]
            tools.append({
                "name": t["name"], "title": title,
                "description": t["description"],
                "inputSchema": SCHEMAS[t["name"]],
                "annotations": dict(hints, title=title)})
        return {"jsonrpc": "2.0", "id": mid,
                "result": {"tools": tools}}
    if method == "tools/call":
        params = msg.get("params", {})
        out = call_tool(params.get("name", ""), params.get("arguments"))
        result = {
            "content": [{"type": "text",
                         "text": json.dumps(out, ensure_ascii=False)}],
            "isError": not out.get("ok", False)}
        if isinstance(out, dict):
            # Même résultat en structuré : ChatGPT lit download_url
            # sans reparser le texte.
            result["structuredContent"] = out
        return {"jsonrpc": "2.0", "id": mid, "result": result}
    if mid is None:
        return None
    return {"jsonrpc": "2.0", "id": mid, "error": {
        "code": -32601, "message": f"méthode inconnue: {method}"}}


def main():
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            resp = handle(json.loads(line))
        except Exception as e:
            resp = {"jsonrpc": "2.0", "id": None, "error": {
                "code": -32700, "message": f"JSON invalide: {e}"}}
        if resp is not None:
            sys.stdout.write(json.dumps(resp, ensure_ascii=False) + "\n")
            sys.stdout.flush()


if __name__ == "__main__":
    main()
