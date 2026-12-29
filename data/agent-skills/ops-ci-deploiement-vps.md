# Ops ShadowX : CI et déploiement VPS sûr

- name: ops-ci-deploiement-vps
- category: technique
- source: muse-lot2
- version: 1
- status: active
- updated: 2026-12-28T19:11:18+00:00
- tags: ops, ci, deploiement, vps, antigravity, lot2

Tests avant déploiement, déploiement réversible et vérification après coup, sans casser le service en ligne.

Quand l'utiliser : avant toute mise en ligne d'une nouvelle version ShadowX sur le VPS. Filtré du pack Antigravity, réécrit ShadowX.
Procédure :
1. Tests locaux verts d'abord, y compris les tests du registre des skills ; un test rouge bloque le déploiement, on corrige ou on retire le changement.
2. Sauvegarde datée de l'état en ligne avant de toucher quoi que ce soit (voir ops-sauvegarde-dr) et note de la version actuelle.
3. Déployer de façon réversible : nouvelle version à côté, bascule, ancienne version conservée jusqu'à validation.
4. Vérifier après coup sur le service réel : santé, lecture du registre (comptes actifs et quarantaine), un appel d'outil en lecture, journaux sans erreur nouvelle.
QC : si la vérification échoue, revenir à la version précédente d'abord, diagnostiquer ensuite ; ne jamais empiler un correctif sur un état cassé non compris. Consigner version, date, comptes avant/après et résultat des tests dans le journal de déploiement. Règles ShadowX : montage différent de génération (étiqueter L0-L3), droits inconnus = bloqué, voix Gemini exactes seulement, jamais de clonage de voix ni de TTS de personnage.
Connaissance réécrite pour ShadowX le 28 déc. 2026 d'après AUTRES-SKILLS-ANALYSE.md lot 2 (sources types MIT citées là : klakix-ai/ai-video-skills, iamaanahmad/agents-video-editing-skills, packs Antigravity/Grok Build v2 filtrés) ; aucun code tiers copié ni exécuté, 0 euro, rien publié.
