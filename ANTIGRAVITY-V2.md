# ShadowX — améliorations Antigravity v2 (25 déc. 2026, soir)

Route Antigravity web non utilisée par le sous-agent (navigateur live =
agent principal, Remote Control = appli de Nabil) : équivalent local
gratuit appliqué directement, **rien publié, 0 € dépensé**.

## Baseline mesurée avant
Suite complète : **220/223 tests, 3 échecs** (`tests/run_all.py`).

## Appliqué
1. **Doctor 1 commande** — `shadowx_doctor.py` (`--json` pour agents/CI,
   exit 1 si critique) : Python, ffmpeg/ffprobe, Pillow, voix Edge
   optionnelle, intégrité index cache, styles, règles auto-learn, cache
   réalisme GO/quarantaine, permissions agent sûres, disque, exports.
   Aucun réseau. Verdict local du 25 déc. : **GO** (21 styles,
   58 règles, 4 GO servables / 1 quarantaine, permissions restrictives).
2. **Branchement agents** — outil `shadowx_doctor` en CLI
   (`shadowx_agent.py doctor`), MCP et HTTP (`/v1/doctor`), permission
   `allow_read`, refus sans `allow_read`. OpenAPI complété
   (`/v1/doctor` + `/v1/gemini-realism` manquant), AGENT-ACCESS à jour.
3. **Faux positif cuisine corrigé** — « cuisine » seul (pièce,
   immobilier) imposait le style recette à tout plan immo : signal
   fort → faible, contexte culinaire requis (recette, ingrédients,
   dégustation, cuisiner…). Régression testée, anti-échappatoire
   intact (titre « Recette de tajine » toujours détecté).
4. **Tests fragiles durcis en invariants** — compte nature figé
   (20 → 36 avec la croissance du cache) remplacé par socle ≥ 20 ;
   ambiance `animation-ninja` ajoutée à la liste et invariant
   « chaque style a son ambiance musicale » (anti-récurrence).

## Vérification
- Nouveaux tests doctor : 6/6 (`tests/test_shadowx_doctor.py`).
- Suites anciennement rouges : métier 7/7, shadowx 27/27,
  audio ambiances + styles cuisine/signaux OK.
- Suite complète après correctifs : **230/230 tests, 0 échec**
  (220/223 avant ; +6 doctor, +1 régression cuisine).

## Limites honnêtes / reste à faire
- Antigravity lui-même n'a rien exécuté : si Nabil veut son avis,
  routage navigateur par l'agent principal ou son appli.
- Pack `~/workspace/shadowx-github/` toujours non resynchronisé
  (accès agents + styles + doctor absents) : publication GitHub en
  attente de son oui explicite, rien poussé.
- Doctor prouve l'environnement, pas le réalisme des clips
  (QC vidéo + jugement Nabil inchangés).
