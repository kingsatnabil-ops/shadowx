# Raisonnement logique maximum avant rendu

- name: raisonnement-logique-maximum
- category: qc
- source: muse
- version: 2
- status: active
- updated: 2026-12-28T21:53:07+00:00
- tags: raisonnement, logique, qc, coherence

Contrôle bloquant avant tout rendu ou plan ShadowX : implications en cascade, contradictions, anachronismes et chaîne causale, score de cohérence 100 visé.

Quand utiliser : avant tout rendu, plan ou documentaire ShadowX, pour vérifier la logique de scène et d'histoire ; contrôle bloquant, jamais optionnel. Procédure : déclarer les faits de chaque scène ou chapitre (lieu, heure, époque, effets, progression), puis passer shadowx_raisonnement.evaluate_story / evaluate_subject, branché en gate pré-rendu du documentaire autonome et dans la porte unique shadowx_defect_solutions.evaluate dès qu'un plan déclare chapters, scene_facts ou era. Règles QC : implications en cascade (véhicule en mouvement = pilote + mains + ceinture ; bateau = eau + équipage ; feu = fumée ; pluie = sol mouillé ; lecture = livre + lumière ; espace = combinaison) ; contradictions bloquantes (nuit + soleil haut, feu sous l'eau, une seule personne + foule, enfant au volant, véhicule sans pilote) ; anachronismes d'époque refusés ; chaîne causale (effet sans cause = refus : bloc posé avant taillé et transporté, retour avant départ, repas servi avant cuisson) ; heure et progression monotones sauf marqueur de temps ; chapitre sans changement d'état = remplissage. NO-GO = aucun pixel fabriqué ; appliquer le plan de réparation ordonné, re-vérifier, viser un score de cohérence de 100. Étendre les règles dans IMPLICATIONS, CONTRADICTIONS ou CAUSAL ; le gate ne se saute jamais. Limite honnête : le raisonnement juge la scène déclarée, pas encore les pixels d'un clip externe ; les frames QC relues restent la preuve finale.
