# Prévisualisation 3D grey-box avant génération

- name: previz-3d-grey-box
- category: technique
- source: muse-lot2
- version: 1
- status: active
- updated: 2026-12-28T19:11:18+00:00
- tags: previz, 3d, grey-box, blockout, lot2

Blockout 3D grossier (volumes, caméra, trajectoires) pour valider la logique d'une scène avant de dépenser un clip L3.

Quand l'utiliser : scène à logique spatiale risquée avant génération L3 (voiture avec pilote, intérieur, entrée/sortie de champ, occlusion), ou quand un clip précédent a échoué sur la logique. Complète blender-camera-cinematography (cadrage) et threejs-animation-squelette (animation) : ici on valide la géométrie, pas le rendu.
Procédure :
1. Volumes simples aux vraies proportions : sol, murs, véhicule, personnage-capsule assis au poste de conduite, mains vers le volant, ceinture repérée.
2. Caméra aux paramètres visés (focale, hauteur, trajectoire, durée) ; animer le déplacement clé, rien d'autre.
3. Exporter une contact-sheet (début, milieu, fin + moments de contact) et la relire : pilote visible, aucun membre qui traverse un volume, ligne de regard cohérente, pas d'objet flottant.
4. Traduire le blockout validé en prompt L3 : positions relatives, axe caméra, qui fait quoi ; joindre la contact-sheet comme référence si l'outil l'accepte.
QC : aucun clip L3 lancé si la contact-sheet montre une impossibilité physique ; le grey-box ne prouve ni réalisme ni identité, seulement la logique. Étiqueter le résultat prévisualisation, jamais génération. Règles ShadowX : montage différent de génération (étiqueter L0-L3), droits inconnus = bloqué, voix Gemini exactes seulement, jamais de clonage de voix ni de TTS de personnage.
Connaissance réécrite pour ShadowX le 28 déc. 2026 d'après AUTRES-SKILLS-ANALYSE.md lot 2 (sources types MIT citées là : klakix-ai/ai-video-skills, iamaanahmad/agents-video-editing-skills, packs Antigravity/Grok Build v2 filtrés) ; aucun code tiers copié ni exécuté, 0 euro, rien publié.
