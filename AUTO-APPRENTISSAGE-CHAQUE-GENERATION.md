# ShadowX — auto-apprentissage à chaque génération ou utilisation

Ordre Nabil (28 déc. 2026) : « auto apprentissage de chaque
génération ou utilisation ».

## Ce qui est branché

- **Chaque génération documentaire autonome**
  (`shadowx_documentaire_autonome.build`) : succès, doublon refusé,
  QC nouveauté NO-GO, raisonnement NO-GO et échec ffmpeg apprennent.
- **Chaque nouvelle vidéo locale** (`shadowx_new_video.generate`) :
  succès, doublon refusé, QC et échec apprennent.
- **Chaque utilisation d'outil agent** (`shadowx_agent.call_tool`,
  donc CLI/MCP/HTTP) : outil, succès/échec, code d'erreur, cache
  hit/miss et durée apprennent.
- **Chaque ingestion cache** (`shadowx_v5.feed_cache`) : nouvel
  enregistrement et doublon apprennent.
- **Chaque `shadowx_generate` direct** (module/CLI, pas seulement
  l'outil agent) : cache hit = utilisation apprise ; job L3 en
  attente = génération demandée **neutre** (ni succès ni échec,
  aucun clip promu sans QC/droits) ; refus = échec avec cause ;
  cycle `auto` appris avec les codes QC de quarantaine.
- **Chaque skill lu/alimenté** (`shadowx_skills` /
  `shadowx_feed_skill`) : nom/catégorie appris, jamais le contenu.
- **Chaque verdict** via
  `python3 shadowx_auto_apprentissage.py feedback <sha256> positive|negative --defect <code>`.

## Ce que ShadowX apprend réellement

Module : `shadowx_auto_apprentissage.py`
État : `data/auto-apprentissage.json`
Journal : `data/auto-apprentissage-events.jsonl`

- Scores par caractéristique : sujet, lieu, action, style, format,
  image, voix, fournisseur, outil, chapitre, durée.
- Qualité mesurée : succès, nouveauté dHash, mouvement, logique,
  loudness quand elle est fournie, défauts QC, verdict humain.
- Chaque événement porte : empreinte du clip, **hash du prompt**
  (jamais le prompt brut), seed, niveau L0-L3 (montage ≠
  génération), nouveauté novel/duplicate, score QC chiffré
  (checks réussis/total), durée, cause (premier défaut ou issue).
- **Besoins détectés** scorés dans `status`/`recommend` : preuve
  faible (< 3 essais), option à éviter, défaut récurrent, clips en
  attente QC/verdict, absence de verdict humain.
- Recettes : combinaisons de caractéristiques qui réussissent.
- Défaut vu au moins 2 fois = leçon bloquante à appliquer avant le
  prochain rendu.
- Caractéristique en échec durable = « éviter » ; recette éprouvée =
  « préférée » quand le brief laisse le choix.
- Recommandation suivante : options classées par succès/qualité
  mesurés + exploration UCB, leçons à appliquer, prochain seed jamais
  utilisé pour le même contexte.
- Structure éprouvée réutilisable, mais images, personnes et seed
  jamais répétés : l'apprentissage ne sert jamais à recopier.

## Preuve du 28 déc. 2026

- Backfill idempotent des registres existants : 65 générations
  apprises, 55 succès décidés, 10 en attente QC neutres (pas comptés
  comme échecs), 13 recettes, 5 recettes préférées ; second backfill
  = 0 nouvel événement.
- Utilisation réelle `shadowx_search` : événement appris.
- Génération réelle souk 3 s, QC 5/5 : événement appris, ingestion
  cache apprise, prochain seed proposé = seed + 1 jamais utilisé.
- Tests : `tests/test_shadowx_auto_apprentissage.py` 9/9, dont
  intégration documentaire (succès + doublon appris), agent,
  `shadowx_generate` direct (hit/miss/refus), prompt hash, score QC,
  niveau/nouveauté, skill lu et besoins. Non-régression
  `tests.test_shadowx_generate` 8/8.
- État après vérifications du 28 déc. au soir : 76 événements
  (70 générations, 6 utilisations, 63 succès, 1 échec, 12 en
  attente/neutres), 21 recettes, 8 leçons ; backfill relancé =
  0 nouvel événement (idempotent).

## Commandes

```bash
python3 shadowx_auto_apprentissage.py status
python3 shadowx_auto_apprentissage.py recommend --subject egypte --seed 41
python3 shadowx_auto_apprentissage.py backfill
python3 shadowx_auto_apprentissage.py feedback <sha256> negative --defect personnages_repetes
```

## Limites honnêtes

- Aucun prompt brut, chemin, nom ou URL n'est stocké : caractéristiques
  en liste blanche, métriques et empreintes seulement.
- Un clip `pending_qc` est neutre : ni succès ni échec avant verdict.
- L'apprentissage local améliore choix, seeds, recettes et blocages ;
  il ne transforme pas le moteur pictural CPU en photoréaliste et ne
  remplace pas le verdict de Nabil sur la qualité visuelle.
- 0 €, local, rien publié, aucun code appris exécuté.
