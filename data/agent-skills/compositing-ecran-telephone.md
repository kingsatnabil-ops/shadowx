# Compositing d'écran de téléphone suivi

- name: compositing-ecran-telephone
- category: montage
- source: muse-lot2
- version: 1
- status: active
- updated: 2026-12-28T19:11:18+00:00
- tags: compositing, telephone, tracking, hivernia, bam, lot2

Remplacer l'écran d'un téléphone filmé par une interface propre, avec suivi sub-pixel et occlusion des doigts respectée.

Quand l'utiliser : pub Hivernia ou démo BAM où un téléphone tenu en main doit montrer une interface nette, lisible et à jour, sans refilmer l'écran réel.
Procédure :
1. Filmer ou générer la prise avec écran uni contrasté (vert ou repères aux coins) ; garder les doigts hors des coins quand c'est possible.
2. Suivi des 4 coins image par image, lissage du suivi pour éviter le tremblement sub-pixel ; vérifier sur les frames de mouvement rapide.
3. Composer l'interface à la résolution de l'écran, appliquer la perspective, puis réintégrer : reflet léger, luminosité et grain assortis à la prise, bords adoucis d'un pixel.
4. Occlusion : masquer les doigts qui passent devant l'écran (rotoscopie courte ou masque par luminance) pour qu'ils restent devant l'interface.
QC : zoom 200 pour cent sur 3 frames (début, mouvement max, fin) : aucun glissement de coin, aucun doigt coupé, texte de l'interface lisible et exact (prix, libellés vérifiés sur la source réelle). Droits de l'interface montrée prouvés avant usage. Règles ShadowX : montage différent de génération (étiqueter L0-L3), droits inconnus = bloqué, voix Gemini exactes seulement, jamais de clonage de voix ni de TTS de personnage.
Connaissance réécrite pour ShadowX le 28 déc. 2026 d'après AUTRES-SKILLS-ANALYSE.md lot 2 (sources types MIT citées là : klakix-ai/ai-video-skills, iamaanahmad/agents-video-editing-skills, packs Antigravity/Grok Build v2 filtrés) ; aucun code tiers copié ni exécuté, 0 euro, rien publié.
