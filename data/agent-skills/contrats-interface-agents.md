# Contrats d'interface entre agents ShadowX

- name: contrats-interface-agents
- category: technique
- source: muse-lot2
- version: 1
- status: active
- updated: 2026-12-28T19:11:18+00:00
- tags: agents, handoff, contrat, grok-v2, lot2

Handoffs formalisés entre agents : entrée, sortie, checkpoints, journal de session et politique retry, fallback, abort.

Quand l'utiliser : dès que deux agents se passent un travail ShadowX (analyse, génération, QC, déploiement) ou qu'une tâche longue peut être reprise par un autre. Réécrit ShadowX d'après les contrats Grok Build v2, sans reprendre leur texte.
Procédure :
1. Contrat d'entrée écrit : objectif, périmètre exact, entrées fournies, interdits (dépense, publication, secrets), critère de fin mesurable.
2. Handoff de sortie : ce qui a été fait, preuves (fichiers, comptes, résultats de tests), ce qui reste, blocages nommés. Jamais un simple terminé sans preuve.
3. Checkpoints sur les tâches longues : état sauvegardé à chaque étape validée, reprise possible sans refaire le travail prouvé.
4. Politique d'échec : retry limité avec changement de paramètre, fallback nommé à l'avance, abort propre quand le critère de fin devient impossible ; chaque tentative journalisée avec sa cause.
5. Journal de session unique par tâche : décisions, versions, qui a fait quoi, pour que le suivant reprenne sans deviner.
QC : relire le handoff comme un étranger : si l'état, les preuves ou la prochaine action ne sont pas évidents, le contrat a échoué, pas le lecteur. Un agent ne valide jamais son propre travail comme preuve finale quand un contrôle indépendant est prévu. Règles ShadowX : montage différent de génération (étiqueter L0-L3), droits inconnus = bloqué, voix Gemini exactes seulement, jamais de clonage de voix ni de TTS de personnage.
Connaissance réécrite pour ShadowX le 28 déc. 2026 d'après AUTRES-SKILLS-ANALYSE.md lot 2 (sources types MIT citées là : klakix-ai/ai-video-skills, iamaanahmad/agents-video-editing-skills, packs Antigravity/Grok Build v2 filtrés) ; aucun code tiers copié ni exécuté, 0 euro, rien publié.
