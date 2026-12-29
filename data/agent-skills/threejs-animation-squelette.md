# Three.js : animation squelette et morphs

- name: threejs-animation-squelette
- category: technique
- source: agentic-awesome-skills
- version: 1
- status: active
- updated: 2026-12-28T18:46:24+00:00
- tags: threejs, gltf, animation, aas, threejs-animation

Animer un modèle glTF en Three.js : clips, mélange, morph targets, boucle de rendu stable et vérifiée par frames.

Adapté de sickn33/agentic-awesome-skills, skill threejs-animation (licence MIT dans l'index du 28 déc. 2026), réécrit pour ShadowX : aucun code externe installé ni exécuté, gratuit d'abord, rien publié sans feu vert du propriétaire.
Quand utiliser : scène 3D web ou RAEA-like. Procédure : 1) charger glTF, lister clips et morphs disponibles ; 2) mélanger les clips avec fondu court, jamais de saut sec ; 3) horloge unique, rendu à pas fixe pour export déterministe ; 4) exporter frames de contrôle et les relire ; 5) budget GPU et résolution annoncés avant rendu long. QC : pieds au sol, pas d'interpénétration visible, étiquetage 3D stylisée.
