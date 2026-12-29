# ShadowX pour les agents des autres utilisateurs

ShadowX tourne **sur la machine de chaque utilisateur**. Son agent IA
(Claude, ChatGPT, autre) le pilote localement : aucun compte ShadowX,
aucun serveur ShadowX, aucune donnée envoyée chez nous. Le cache de
chacun reste chez lui ; le partage anonymisé reste un acte humain,
avec consentement et droits attestés (jamais via agent).

## Installation (2 minutes)

Prérequis : Python 3.9+ et ffmpeg (rendu seulement).

```bash
git clone https://github.com/kingsatnabil-ops/shadowx.git
cd shadowx
./install.sh --check     # vérifie, n'écrit rien
./install.sh             # Pillow en venv local si absent, rien en global
python3 shadowx_agent.py capabilities
```

## Trois voies d'accès, mêmes permissions

| Voie | Pour qui | Lancement |
|---|---|---|
| **MCP local** (stdio) | Claude Desktop, Claude Code, clients MCP | le client lance `shadowx_mcp.py` |
| **CLI JSON** | tout agent capable de lancer une commande | `python3 shadowx_agent.py …` |
| **API HTTP locale** | ChatGPT (Actions / connecteur distant), agents HTTP | `python3 shadowx_api.py` → `127.0.0.1:8766` |

### Claude (Desktop / Code) — MCP local, aucun secret

Ajoute dans la configuration MCP de Claude (voir
`mcp-config.example.json`), en remplaçant le chemin :

```json
{ "mcpServers": { "shadowx": {
  "command": "python3",
  "args": ["/CHEMIN/VERS/shadowx/shadowx_mcp.py"] } } }
```

Redémarre Claude : 7 outils `shadowx_*` apparaissent. Aucun port
réseau, aucun jeton : le processus vit sur ta machine.

### ChatGPT — honnêteté d'abord

ChatGPT ne peut pas lancer un processus sur ta machine. Deux voies
réelles, toutes deux sous ton contrôle :

1. **GPT personnalisé + Actions** : lance `shadowx_api.py`, expose-le
   en HTTPS via **ton** tunnel (Cloudflare Tunnel, Tailscale Funnel,
   ngrok…) vers `127.0.0.1:8766`, puis importe `openapi-agent.json`
   dans les Actions du GPT en remplaçant l'URL serveur par celle de
   ton tunnel.
2. **Connecteur MCP distant** (si ton offre ChatGPT le propose) :
   même principe, ton pont HTTPS devant l'API locale.

**Jeton, sans secret dans un chat** : avant tout tunnel, génère un
jeton sur ta machine et mets-le dans l'environnement du serveur, puis
colle-le uniquement dans le champ d'authentification de ChatGPT
(interface prévue pour ça) — jamais dans une conversation :

```bash
export SHADOWX_AGENT_TOKEN="$(python3 -c 'import secrets;print(secrets.token_urlsafe(32))')"
python3 shadowx_api.py
```

Sans jeton, l'API reste utilisable en local strict (127.0.0.1) mais
affiche un avertissement : ne tunnelise jamais sans jeton.

### CLI JSON (tout agent)

```bash
python3 shadowx_agent.py capabilities
python3 shadowx_agent.py styles
python3 shadowx_agent.py search "bijou tennis"
python3 shadowx_agent.py qc-plan mon-plan.json
python3 shadowx_agent.py request "pub pour ma gourde"          # sans rendu
python3 shadowx_agent.py render-style action --consent # si autorisé
```

Sortie toujours JSON, code retour 0 = ok, 1 = refus/erreur expliquée.

## Permissions et consentement (le propriétaire décide)

Fichier `data/agent-permissions.json` (modèle :
`agent-permissions.example.json`). Défauts restrictifs :

| Permission | Défaut | Effet |
|---|---|---|
| `allow_read` | oui | capacités, styles, stats, recherche |
| `allow_qc` | oui | valider un plan, sans rendu |
| `allow_render` | **non** | rendu local CPU |
| `allow_voice_network` | **non** | voix Edge (appel réseau Microsoft) |
| partage | **jamais** | non négociable via agent |
| publication | **aucun outil** | l'agent ne peut rien publier |

Même avec `allow_render: true`, chaque rendu exige en plus
`consent: true` dans l'appel : l'agent doit avoir l'accord explicite
de son utilisateur pour ce rendu précis. Sorties confinées à
`exports/agent/`, entrées confinées au dossier ShadowX, traversées de
chemin rejetées, aucun shell, corps HTTP ≤ 256 Ko, API sur 127.0.0.1
uniquement.

## Outils

`shadowx_capabilities` · `shadowx_styles` · `shadowx_stats` ·
`shadowx_doctor` (santé locale GO/NO-GO, aucun réseau) ·
`shadowx_search` · `shadowx_qc_plan` · `shadowx_gemini_realism` · `shadowx_pipeline` ·
`shadowx_automation` ·
`shadowx_request` · `shadowx_cache_versions` ·
`shadowx_new_video` (nouvelle vidéo locale immédiate, humain 2D
étiqueté, `allow_render` + `consent=true`) ·
`shadowx_generate` (compat anciens clients Claude/ChatGPT dont la
liste d'outils en cache ne contient pas `shadowx_new_video` : même
MP4 local immédiat + `download_url`, en plus du job L3
photoréaliste ; même sans `consent`/`duration` dans l'ancien
schéma, si `allow_render` propriétaire est actif) ·
`shadowx_render_style`
— identiques en MCP, CLI
(`python3 shadowx_agent.py doctor`) et HTTP (`/v1/doctor`).

## Écriture de skills par les agents (28 déc. 2026)
- `shadowx_feed_skill` (MCP) / `POST /v1/feed-skill` (REST) : Claude,
  ChatGPT, Antigravity, Grok Build écrivent un skill texte
  (name/title/category/description/instructions/source/tags/examples,
  ou lot `skills=[...]` max 10). Exige `allow_write_skills: true`
  (propriétaire, data/agent-permissions.json) + `consent: true`.
- QC auto : secret refusé (rien enregistré), injection/contournement
  ou structure incomplète = quarantaine, doublon SHA-256 refusé,
  même name = nouvelle version. Stockage data/agent-skills/.
- `shadowx_skills` (MCP) / `POST /v1/skills` : liste/recherche/relecture.
- Texte de connaissance seulement, jamais de code exécuté.

## Cache d'outils Claude/ChatGPT — réglé 28 déc. 2026 (v1.1.0)

Cause : le client garde la liste d'outils du premier branchement ;
`listChanged` valait false et `GET /mcp` répondait 405, donc aucun
signal de relire la liste — `shadowx_new_video`/`shadowx_feed_skill`
restaient invisibles, et `shadowx_brain` raisonnait sans écrire.

Correctif (le cache devient sans importance) :
1. **Passerelle anciens outils** : `shadowx_brain` (request = JSON
   `{"shadowx_action":"feed_skill"|"skills"|"new_video",
   "consent":true, ...}`) et `shadowx_request` (fields) routent vers
   les nouveaux outils, mêmes portes propriétaire + consentement.
2. **Catalogue frais** : chaque résultat contient `tools_catalog`
   (version, count, names) ; capabilities/doctor/stats/brain
   ajoutent `gateway_hint`.
3. **Notification** : `listChanged=true` + flux SSE `GET /mcp`
   (auth requise) émettant `notifications/tools/list_changed` et
   `notifications/prompts/list_changed` dès l'ouverture.
4. Version serveur 1.0.0 → 1.1.0.

Phrase à donner à Claude/ChatGPT si l'outil reste invisible :
« Alimente ShadowX : si shadowx_feed_skill est absent de ta liste,
appelle shadowx_brain avec request = JSON shadowx_action
feed_skill, consent=true et les champs du skill ; rapporte
via_gateway et le statut. »
