# Ops ShadowX : observabilité et alertes utiles

- name: ops-observabilite-alertes
- category: technique
- source: muse-lot2
- version: 1
- status: active
- updated: 2026-12-28T19:11:18+00:00
- tags: ops, observabilite, alertes, antigravity, lot2

Journaux et alertes qui signalent les vraies pannes (service, quota, échecs répétés) sans noyer le propriétaire.

Quand l'utiliser : service ShadowX en ligne, jobs de génération récurrents, ou après un incident découvert trop tard. Filtré du pack Antigravity, réécrit ShadowX.
Procédure :
1. Journaliser les événements qui comptent : début et fin de job, résultat QC, erreurs avec cause, quotas consommés ; jamais d'identifiant ni de contenu personnel dans les journaux.
2. Trois niveaux d'alerte maximum : information (résumé périodique), attention (échecs répétés, quota proche), urgent (service arrêté, données en risque). Chaque alerte dit quoi, depuis quand, et le premier geste.
3. Vérification de santé externe simple et régulière : le service répond, le registre se lit, le dernier job a abouti.
4. Revue mensuelle des alertes : supprimer celles qui ne déclenchent jamais d'action, ajouter le signal qui a manqué au dernier incident.
QC : tester chaque alerte en provoquant la panne en conditions contrôlées ; une alerte jamais reçue en test ne protège de rien. Garder les journaux assez longtemps pour diagnostiquer, pas indéfiniment. Règles ShadowX : montage différent de génération (étiqueter L0-L3), droits inconnus = bloqué, voix Gemini exactes seulement, jamais de clonage de voix ni de TTS de personnage.
Connaissance réécrite pour ShadowX le 28 déc. 2026 d'après AUTRES-SKILLS-ANALYSE.md lot 2 (sources types MIT citées là : klakix-ai/ai-video-skills, iamaanahmad/agents-video-editing-skills, packs Antigravity/Grok Build v2 filtrés) ; aucun code tiers copié ni exécuté, 0 euro, rien publié.
