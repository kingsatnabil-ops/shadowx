# Animation 2D web : anime.js, Two.js, Konva, GSAP

- name: cartoon-2d-web
- category: technique
- source: muse
- version: 1
- status: active
- updated: 2026-12-28T18:45:02+00:00
- tags: cartoon, outils, 2d, stickman

Bibliothèques d'animation 2D navigateur pour scènes cartoon en code, capture frames puis ffmpeg.

Catalogue complet et routage : module shadowx_outils_cartoon.py (list / plan / doctor), doc OUTILS-CARTOON-16.md. Règles : aucun code tiers copié à l'ajout ; avant usage réel relire la licence, auditer le code, tester en isolé, QC avant cache ; licence inconnue ou personnalisée = bloqué pour copie commerciale ; moteur local shadowx_new_video reste le défaut 0 euro CPU. Outils : anime.js (MIT, easing/timelines DOM-SVG-canvas), Two.js (MIT, dessin vectoriel), Konva (canvas interactif, licence a verifier), GSAP (licence personnalisee GreenSock, verifier usage commercial). Procedure : scene deterministe par frame (seed), capture image par image, assemblage ffmpeg, loudnorm -14 LUFS, QC pixels ; jamais dependre d'un CDN en prod.
