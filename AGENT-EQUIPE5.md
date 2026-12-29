# ShadowX axe 5 — sécurité accès agents (ChatGPT/Claude), 26 déc. 2026

0 €, aucun réseau externe, aucun secret lu/affiché, rien publié.
Fichiers de cet axe uniquement : `shadowx_agent_equipe5.py` (334 lignes),
`test_agent_equipe5.py` (244 lignes), ce rapport. Aucun autre fichier
touché (ni doctor partagé, ni les autres axes).

## Failles constatées dans l'existant (lecture seule)

1. **Jeton HTTP optionnel** — `shadowx_api.py:57` : si
   `SHADOWX_AGENT_TOKEN` est absent, `_authorized()` retourne `True`.
   Un tunnel ouvert avant de définir le jeton = API ouverte.
2. **Consentement coercé** — `shadowx_agent.py:316,318` :
   `bool(a.get("consent"))` ; or `bool("false") == True` (vérifié).
   Un agent envoyant `"consent": "false"` déclenchait le chemin rendu.
3. **Aucun rate-limit** : un client HTTP peut marteler QC/rendu.
4. **Aucun journal** : `log_message` est un `pass` — impossible de
   savoir après coup qui a appelé quoi.
5. Validation d'entrées partielle : pas de borne globale de taille/
   clés/longueurs côté dispatch (le corps HTTP est borné à 256 Ko,
   mais MCP/CLI non), chemins vérifiés seulement pour photo/logo.

## Amélioration livrée : couche de garde `guarded_call()`

Chaîne, dans l'ordre, avant tout dispatch :
validation → jeton fail-closed → rate-limit → porte rendu → dispatch
(`shadowx_agent.call_tool` par défaut, injectable pour les tests).

| Protection | Règle |
|---|---|
| Jeton Bearer | **fail-closed** : jeton attendu absent/vide = tout refusé ; comparaison `hmac.compare_digest` sur empreintes SHA-256 (pas de fuite de longueur) ; le module ne lit aucun secret (ni fichier ni environnement), l'appelant fournit le jeton en mémoire |
| Consentement | `consent is True` exact ; `"false"`, `"true"`, `1`, absent = refus ; rendu exige aussi `allow_render is True`, voix réseau son opt-in séparé |
| Partage/publication | tout outil contenant share/publish/post/upload/send/delete/exec/shell/eval refusé ; liste blanche figée des 13 outils actuels (vérifié : écart avec `TOOLS` = ∅) |
| Traversées | chemins (clés photo/logo/path/file/input/output/plan_json, y compris imbriqués) : relatifs seulement, `..`, `~`, absolus, `C:\`, schémas `file://`, NUL refusés ; symlinks résolus et confinement sous la racine vérifié |
| Entrées | arguments = objet JSON, ≤ 64 Ko sérialisés, ≤ 32 clés, chaînes ≤ 4 000 car., caractères de contrôle refusés, imbrication ≤ 6 |
| Rate-limit local | fenêtre glissante par client et catégorie : lecture 60/min, QC 20/min, rendu 3/min ; horloge injectable |
| Journal sans secrets | JSONL en `0600` : horodatage, outil, décision allow/deny, code, empreinte SHA-256 tronquée (12 car.) du client, noms de clés et longueurs de chaînes — jamais le jeton, jamais le contenu, jamais les chemins |
| Audit permissions | fonction pure (dict en entrée) : `allow_share`, non-booléens = critique ; rendu/voix réseau activés, clé inconnue, `max_text_chars` hors [1, 10 000] = avertissement ; audit du registre d'outils inclus |

## Preuve : 27 tests, 27 verts (0,009 s)

`python3 -m unittest test_agent_equipe5 -v` → `Ran 27 tests … OK`.
Refus prouvés **sans dispatch** (compteur d'appels factice = 0) :
sans jeton, jeton vide/faux, aucun jeton configuré, 6 noms d'outils
partage/publication, outil inconnu, 8 formes de traversée + symlink
sortant réel (tmp), traversée imbriquée dans `fields.photo`, rendu
sans consent, consent `"false"/"true"/1/"oui"`, consent sans
`allow_render`, voix réseau sans opt-in, arguments non-objet, chaîne
4 001 car., caractère de contrôle, rate-limit (4ᵉ appel refusé à
limite 3, autre client et autre catégorie épargnés, fenêtre rouverte
après 61 s simulées).
Acceptations prouvées : lecture avec jeton (brut et `Bearer`),
`shadowx_capabilities` **réel** via le vrai dispatch
(`publish_tool: null`, `allow_share: false`), chemin interne, rendu
consent + opt-in, requête sans rendu, journal vérifié par lecture du
fichier (jeton/contenu/client absents, décisions allow+deny, mode
`0600`), audit : défauts restrictifs = 0 constat, registre actuel =
0 outil interdit.

## Branchement (à faire par le propriétaire des fichiers API/MCP)

Non branché ici : la consigne de l'axe interdit de toucher
`shadowx_api.py` / `shadowx_mcp.py` / `shadowx_agent.py`. Le branchement
tient en un remplacement d'appel, ex. côté API :

```python
from shadowx_agent_equipe5 import guarded_call, RateLimiter
limiter = RateLimiter()
out = guarded_call(tool, args, perms=load_perms(),
                   provided_token=self.headers.get("Authorization"),
                   expected_token=os.environ.get("SHADOWX_AGENT_TOKEN"),
                   client_id=self.client_address[0], limiter=limiter,
                   journal_path=ROOT / "data" / "agent-access.jsonl")
```

Effet immédiat : API sans jeton configuré = 401 partout (fail-closed),
`"consent": "false"` ne rend plus rien.

## Limites honnêtes

- **Pas encore branché** : tant que l'appel ci-dessus n'est pas fait
  dans l'API/MCP, les failles 1-4 restent présentes dans l'existant.
- Rate-limit **en mémoire, par processus** : redémarrage = compteurs à
  zéro ; plusieurs processus = limites multipliées. Suffisant en local
  mono-processus, pas un pare-feu.
- Journal sans rotation (croissance lente : 1 ligne/appel) ; à
  purger/archiver par le propriétaire.
- `client_id` est fourni par l'appelant : côté tunnel, utiliser l'IP
  ou une empreinte du jeton, sinon un client peut changer d'identité
  pour contourner le rate-limit (le jeton reste exigé de toute façon).
- MCP stdio : pas de jeton (confiance = processus local lancé par
  l'utilisateur) ; la garde y apporte validation/consent/journal,
  pas d'authentification.
- Confinement de chemin : fenêtre TOCTOU théorique si un symlink est
  échangé entre résolution et ouverture (risque local faible).
- Seules les clés de chemin connues sont confinées ; un chemin glissé
  dans un texte libre n'est pas scanné (le dispatch ne l'ouvre pas).
