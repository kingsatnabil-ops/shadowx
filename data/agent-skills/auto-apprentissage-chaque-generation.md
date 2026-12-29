# Auto-apprentissage : apprendre de chaque génération

- name: auto-apprentissage-chaque-generation
- category: technique
- source: muse
- version: 1
- status: active
- updated: 2026-12-28T21:53:07+00:00
- tags: auto-apprentissage, cache, recettes, anti-doublon, qc

Chaque génération ou usage ShadowX nourrit le registre d'apprentissage (recettes, empreintes, succès, leçons) pour éviter les répétitions et réutiliser ce qui marche.

Quand utiliser : à chaque génération, usage, échec ou retour qualité ShadowX, sans exception, pour que le système apprenne au lieu de répéter. Procédure : enregistrer l'événement via shadowx_auto_apprentissage (données dans data/auto-apprentissage.json et data/auto-apprentissage-events.jsonl) avec source, type, empreinte, recette, seed, succès ou échec et défauts éventuels ; avant une nouvelle génération, consulter les empreintes et recettes connues pour refuser un doublon et préférer les recettes qui ont réussi. Règles QC : un clip généré n'entre au cache qu'après quarantaine QC et droits attestés ; inconnu = bloqué ; les leçons apprises ne relâchent jamais un gate (nouveauté, logique, voix exacte, droits) ; compteurs relus dans le registre, jamais inventés. État mesuré le 28 déc. 2026 au soir : registre actif, événements et générations comptés dans data/auto-apprentissage.json (voir récapitulatif AJOUTE-TOUT-2026-12-28.md pour les chiffres du moment, ils évoluent à chaque génération). Rien publié, 0 euro : l'apprentissage est local.
