# ShadowX — auto-apprentissage besoins + nouveaux modèles (2026-12-27)

Ordre Nabil : « notre cache doit apprendre à réaliser de nouveaux
modèles et ce qu'il a besoin, automatique, auto-apprentissage ».

## Boucle (`shadowx_autolearn_needs.py`, locale, 0 €, rien publié)
1. **Audit réel** du cache : personnages bloqués sans visage GO,
   candidats synthétiques, banque de voix, atomes, styles sans clip
   GO, jobs en attente, demandes sans réponse **dédupliquées**
   (44× la même requête = 1 demande).
2. **Besoins scorés** (impact bloquant × demande) et dédupliqués par
   empreinte : relancer ne recrée jamais le même besoin/job.
3. **Nouveaux modèles** proposés automatiquement : personnages
   originaux comblant métier/lieu absents, toujours candidats
   `requires_cache_face`, jamais servis/nommés avant QC GO.
4. **Jobs L3 prêts** (Gemini/Flow gratuit, `paid=false`) pour les
   besoins score ≥ 55 seulement — les styles faibles sont notés sans
   brûler de quota. Budget borné par run (`--max-jobs`, défaut 5).
   Chaque job visage/voix porte la **grille de récolte d'atomes**
   (20 répliques darija : pronoms, verbes, négation, questions,
   objets, lieux) : un clip généré = des dizaines d'atomes, pas une
   blague jetable.
5. **Auto-learn** : `outcome <need_id> GO|NO-GO [--defect code
   --learn]` ferme/rouvre le besoin ; un défaut devient règle
   bloquante via `shadowx_learn`.

## État réel au premier cycle (2026-12-27)
- Audit : 9 personnages (6 servables ; bloqués hajja-fatima,
  yassine-souk, qardoucha), 4 candidats sans visage, 11 répliques
  voix / 29 atomes, 22 styles (17 sans clip GO), réalisme 7/8 GO.
- 26 besoins détectés ; **9 jobs L3 en file** : qardoucha [100],
  grille atomes [90], hajja-fatima [80], yassine-souk [75],
  4 candidats [65], demande ski dédupliquée [55].
- 3 nouveaux modèles proposés : Salim le pêcheur (سالم), Khadija la
  coiffeuse (خديجة), Driss le mécanicien (إدريس).
- 3e cycle consécutif : **0 nouveau job** (idempotent, boucle bornée).
- Fichiers : `data/autolearn-needs.json`,
  `data/autolearn-events.jsonl`, `exports/autolearn/BESOINS.md`,
  `exports/autolearn/queue.json`.
- Tests : `tests/test_shadowx_autolearn_needs.py` 6/6.

## Limite honnête
La boucle décide, priorise et prépare les prompts ; elle ne génère
aucun pixel. Nouveau visage / nouvelle réplique = L3 Gemini/Flow
gratuit, dépôt `inbox/<job>.mp4`, ingestion QC (identité, lip-sync
mesuré, sous-titres = voix, nouveauté, doublon refusé), atomisation,
entrée cache seulement si GO. Montage ≠ génération.
