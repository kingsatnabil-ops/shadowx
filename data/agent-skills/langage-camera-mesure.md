# Langage caméra mesuré pour prompts L3

- name: langage-camera-mesure
- category: prompt
- source: muse-lot1-analyse
- version: 1
- status: active
- updated: 2026-12-28T19:04:42+00:00
- tags: camera, prompt, mouvement, flux-optique, lot1

Choisir et formuler le mouvement caméra exact dans le prompt, puis mesurer sa vitesse réelle au lieu de la deviner.

Quand l'utiliser : chaque prompt Gemini/Flow/Wan, et quand un clip généré bouge trop, trop peu, ou dans le mauvais sens.
Méthode : un seul mouvement par plan, nommé précisément (dolly-in lent, travelling latéral, panoramique, tilt, orbite partielle, caméra portée épaule, plan fixe) avec vitesse et point d'arrivée ; la caméra du prompt est exacte — ne pas laisser de clause générique contradictoire (ex. tracking latéral imposé sur une scène fixe).
Formulations : sujet + action, puis caméra, puis lumière ; indiquer ce qui reste fixe (horizon, décor) pour éviter la dérive ; plan de conduite = pilote visible, mains au volant, ceinture si intérieur visible.
QC mesurée : vitesse caméra par flux optique sur frames échantillonnées, cible médiane ≤ 1 px/frame pour un mouvement doux ; sauts de direction ou accélérations brutales = plan refusé ou remonté. Vérifier aussi première frame pleine et lumineuse (aucun fondu d'ouverture sur Short/Reel).
Connaissance réécrite pour ShadowX le 28 déc. 2026 d'après AUTRES-SKILLS-ANALYSE.md (sources types MIT citées là : klakix-ai/ai-video-skills, iamaanahmad/agents-video-editing-skills, catalogue AAS) ; aucun code tiers copié ni exécuté.
