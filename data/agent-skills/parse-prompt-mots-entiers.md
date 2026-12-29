# Parser un prompt en mots entiers

- name: parse-prompt-mots-entiers
- category: technique
- source: muse
- version: 1
- status: active
- updated: 2026-12-28T02:36:15+00:00
- tags: prompt, parsing, qc

Éviter qu'un brief long soit mal classé par sous-chaînes (ex. mer dans camera) et produise la mauvaise scène.

Quand utiliser : tout parsing de prompt/scène par mots-clés. Procédure QC : matcher en mots entiers avec score (occurrences + bonus début de prompt, le sujet est annoncé en premier), ignorer les mentions niées (sans combat, no fighting), rendre les props demandés (parapluie, pluie, singe), défaut générique neutre ville/marche jamais combat/plage. Vérifier sur briefs longs réels avant livraison. Limites : ne remplace pas la QC pixels de la vidéo rendue.
