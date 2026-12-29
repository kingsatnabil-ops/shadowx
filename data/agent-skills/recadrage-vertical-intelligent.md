# Recadrage vertical intelligent 16:9 vers 9:16

- name: recadrage-vertical-intelligent
- category: montage
- source: muse-lot1-analyse
- version: 1
- status: active
- updated: 2026-12-28T19:04:42+00:00
- tags: vertical, 9-16, recadrage, shorts, lot1

Convertir un plan horizontal en vertical en suivant le sujet et en protégeant visages, action et zones sûres des plateformes.

Quand l'utiliser : dériver un Short/Reel/TikTok d'une vidéo 16:9, ou cadrer un clip cache en vertical sans couper le sujet.
Procédure :
1. Détecter le sujet principal (visage/corps) par échantillonnage de frames ; fenêtre 9:16 qui le suit avec mouvement amorti (pas de sauts), jamais de recadrage centré aveugle sur un portrait vertical ou un sujet excentré.
2. Si deux sujets comptent (duo, pilote + route) : plan vertical en fond flouté + sujet entier plutôt que couper l'un des deux ; étiqueter honnêtement montage.
3. Zones sûres : visage et sous-titres hors des zones d'interface (bas, droite, haut) ; sous-titres mots exacts relus sur le vertical final.
QC pixels : frames de contrôle début/milieu/fin du vertical — visage entier, mains/action visibles, aucun texte coupé, première frame lumineuse ; mesurer netteté après upscale, refuser un vertical flou présenté comme pro.
Connaissance réécrite pour ShadowX le 28 déc. 2026 d'après AUTRES-SKILLS-ANALYSE.md (sources types MIT citées là : klakix-ai/ai-video-skills, iamaanahmad/agents-video-editing-skills, catalogue AAS) ; aucun code tiers copié ni exécuté.
