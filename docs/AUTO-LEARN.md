# ShadowX auto-learn (2026-12-25)

ShadowX apprend des retours, des échecs QC et des performances, et
transforme les défauts critiques ou répétés en **règles bloquantes**
appliquées par le QC (`shadowx_qc.qc_plan`) avant tout rendu.

## Journal
- `data/learn-events.jsonl` — événements `feedback` / `qc` /
  `performance`, anonymisés (contributeur `u-<8 hex>`), **privés par
  défaut**. Aucune donnée perso : e-mails, téléphones, URLs, marques et
  chemins sont retirés des textes ; tout champ personnel est refusé.
- `data/learned-rules.json` — règles bloquantes apprises, avec preuve
  (nombre d'occurrences, sources, dates).

## Promotion en règle bloquante
- Retour/QC `critical` ou `high` : 1 occurrence suffit.
- Retour/QC `medium`/`low` : 2 occurrences du même défaut.
- Performance : 3 occurrences (une métrique isolée ne bloque rien) ;
  moyennes par format/thème/langue + recommandation si rétention
  faible répétée (`performance_stats`).
- Checks en liste blanche fermée seulement (aucun code/regex arbitraire
  appris d'un retour) : couches de texte, visuel interdit, nature
  générique, prix sans produit, longueur texte/scène, fin, zone sûre,
  écart audio/vidéo, motif texte interdit, fin triple info.

## Consentement anonymisé
- Partage = `consent_share=True` explicite, événement par événement.
  Sans consentement, rien ne sort (`export_shareable` = 0).
- Export revérifié sans PII ; révocation par le contributeur seul
  (`revoke_share`) ; effacement complet possible
  (`forget_contributor`), ré-apprentissage immédiat sans ses données.

## État réel au 2026-12-25
Amorcé avec les retours réels de l'analyse ChatGPT Café Lumière v1
(5/10) + le blocage QC réel du build v2 AR, puis retours ChatGPT
boutique v1 (4/10), utilisateur « très basique » v2, et ChatGPT
boutique v3 (7,5/10 : accroche 0-1 s, statique/transitions vides,
textes petits, prix répété, CTA scan seul, URL illisible, matière
non vérifiée) : 28 événements locaux, 0 partageable (aucun
consentement demandé ni donné), **25 règles bloquantes**. Aucune
performance inventée : le journal performance est vide tant
qu'aucune métrique réelle n'est fournie. Détail v4 : `V4.md`.

## Usage
```python
from shadowx_learn import record_event, record_qc, stats
record_event("feedback", {"defect_code": "text_overlap",
                          "severity": "critical", "source": "tester",
                          "summary": "Deux textes en même temps"})
record_qc(["texte: couches simultanées ..."])   # codes déduits
record_event("performance", {"format": "9:16", "theme": "modern-fr",
                             "lang": "fr", "views": 216, "retention": 0.42})
print(stats())
```
Le QC applique ensuite les règles apprises tout seul ; un plan qui
reproduit un défaut appris est rejeté avec le préfixe `appris[...]`.
