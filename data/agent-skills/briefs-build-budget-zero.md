# Briefs Build budget zéro bloquant

- name: briefs-build-budget-zero
- category: technique
- source: grok-build-v3-adapte
- version: 2
- status: active
- updated: 2026-12-29T01:47:01+00:00
- tags: brief, budget-zero, agents, build

Cadrer chaque agent avec un brief Build v3 dont le coût max est zéro, route payante refusée.

Quand utiliser : avant de déléguer un travail à un agent (planning, testing, security, documentation, automation, memory, eval, release, orchestration). Procédure : 1) python3 shadowx_briefs_build.py render <skill> --goal ... --run-id ... ; 2) donner le brief rendu à l'agent tel quel ; 3) vérifier le retour contre acceptance_criteria. Règles bloquantes : cost_usd_max=0, paid_allowed=false, aucun achat/abonnement/crédit/API payante ; route payante = abort_zero_budget puis équivalent gratuit ou bloqué motivé. tokens_max/time_s_max = plafonds de quota gratuit et de temps, jamais de l'argent. QC : python3 shadowx_briefs_build.py validate doit rendre 9/9 templates OK et coût total 0 ; security a priorité absolue et peut abort le run ; aucun secret dans un brief.
