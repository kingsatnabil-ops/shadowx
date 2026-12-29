# Briefs Build v3 — budget zéro (29 déc. 2026)

Grok Build a fourni 9 templates de briefs agents (`skills/templates/brief-*.yaml`) :
planning, testing, security, documentation, automation, memory, eval,
release, orchestration. Utiles pour cadrer les agents : objectif, contexte
minimal, critères d'acceptation, politique d'erreur, timeout.

**Problème réglé** : chaque template portait un `cost_usd_max` de 0,02 à
1,00 $. Nabil n'a pas de budget. Le budget n'est donc pas de l'argent à
dépenser, c'est un plafond à zéro :

- `cost_usd_max: 0.00` et `paid_allowed: false` sur les 9 templates ;
- contrainte explicite « budget zéro : aucun achat, abonnement, crédit ou
  API payante » dans chaque brief ;
- `error_policy.paid_route: abort_zero_budget` : une route payante arrête
  le run et propose l'équivalent gratuit ou un bloqué motivé ;
- `tokens_max` / `time_s_max` restent des plafonds de **quota gratuit**
  et de temps, jamais de l'argent ;
- critère d'acceptation ajouté partout : « Coût réel = 0 ».

## Validation bloquante

`shadowx_briefs_build.py` refuse tout brief avec coût > 0, `paid_allowed`
vrai, contrainte budget zéro absente, secret détecté ou champ manquant.
Branché au doctor (`briefs_build_budget_zero`).

```bash
python3 shadowx_briefs_build.py list
python3 shadowx_briefs_build.py validate
python3 shadowx_briefs_build.py render testing --goal "..." --run-id r1
python3 tests/test_shadowx_briefs_build.py
```

Preuve 29 déc. 2026 : 9/9 templates OK, coût total max 0,00 $, tests 4/4,
ancien plafond orchestration 1,00 $ refusé par le validateur.
