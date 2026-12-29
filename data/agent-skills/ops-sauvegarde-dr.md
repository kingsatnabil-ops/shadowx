# Ops ShadowX : sauvegarde et reprise après incident

- name: ops-sauvegarde-dr
- category: technique
- source: muse-lot2
- version: 1
- status: active
- updated: 2026-12-28T19:11:18+00:00
- tags: ops, sauvegarde, dr, antigravity, lot2

Sauvegardes vérifiées du cache, du registre et des configurations, avec reprise testée plutôt que supposée.

Quand l'utiliser : en routine hebdomadaire et avant tout changement majeur (déploiement, migration, nettoyage du cache). Filtré du pack Antigravity, réécrit ShadowX.
Procédure :
1. Inventaire de ce qui compte : cache vidéo et métadonnées, registre des skills, configurations, journaux de décisions. Ce qui n'est pas listé n'est pas sauvegardé.
2. Copie datée et chiffrée hors de la machine principale ; les identifiants restent dans le coffre, jamais dans l'archive en clair.
3. Vérifier l'archive : taille, somme de contrôle, ouverture d'un échantillon de fichiers.
4. Tester la reprise sur un dossier séparé au moins une fois par trimestre : restaurer, lancer les tests, comparer les comptes (skills actifs, clips du cache).
QC : une sauvegarde jamais restaurée vaut zéro ; consigner date, taille et résultat du test de reprise. Ne jamais écraser la seule copie saine pendant un incident : restaurer à côté, comparer, puis basculer. Règles ShadowX : montage différent de génération (étiqueter L0-L3), droits inconnus = bloqué, voix Gemini exactes seulement, jamais de clonage de voix ni de TTS de personnage.
Connaissance réécrite pour ShadowX le 28 déc. 2026 d'après AUTRES-SKILLS-ANALYSE.md lot 2 (sources types MIT citées là : klakix-ai/ai-video-skills, iamaanahmad/agents-video-editing-skills, packs Antigravity/Grok Build v2 filtrés) ; aucun code tiers copié ni exécuté, 0 euro, rien publié.
