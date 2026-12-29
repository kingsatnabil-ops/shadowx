# Rythme de montage mesuré

- name: rythme-montage-mesure
- category: montage
- source: muse-lot1-analyse
- version: 1
- status: active
- updated: 2026-12-28T19:04:42+00:00
- tags: montage, rythme, plans, beats, lot1

Mesurer durées de plans et renouvellement visuel, caler les coupes sur la musique, sans jamais accélérer un clip généré.

Quand l'utiliser : assemblage longue durée (Bedroom Dark Slow), Shorts/Reels, et tout montage jugé « pas pro » ou monotone.
Méthode : mesurer, pas deviner — durées de plans réelles (ffprobe/scene-detect), plan dominant ≤ 40 % du total, renouvellement visuel ≤ 65 s en longue durée, au moins 3 plans distincts par séquence, coupes calées sur la grille rythmique (coupe perçue d'un fondu = son milieu). Shorts : mini-histoire, dialogues d'abord, coupes toutes les 2-3 s, aucun geste répété, première frame lumineuse sans fondu d'ouverture.
Interdits : accélérer/ralentir un clip généré pour remplir (déforme mouvement et voix), boucle visible d'un même clip, transition qui masque un défaut de logique.
Ordre de finition : upscale d'abord, étalonnage ensuite, loudnorm -14 LUFS ±1, true peak ≤ -1 dBTP, AAC 48 kHz.
QC : stats de plans jointes au rapport (nombre, durée médiane, plus long plan), synchro A/V vérifiée en 3 points, frames de contrôle relues.
Connaissance réécrite pour ShadowX le 28 déc. 2026 d'après AUTRES-SKILLS-ANALYSE.md (sources types MIT citées là : klakix-ai/ai-video-skills, iamaanahmad/agents-video-editing-skills, catalogue AAS) ; aucun code tiers copié ni exécuté.
