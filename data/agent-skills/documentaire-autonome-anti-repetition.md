# Documentaire autonome : nouvelles images, jamais les anciens répétés

- name: documentaire-autonome-anti-repetition
- category: scenario
- source: muse
- version: 1
- status: active
- updated: 2026-12-28T21:53:07+00:00
- tags: documentaire, autonome, anti-repetition, dhash, qc, cpu

Fabriquer seul un documentaire multi-chapitres en CPU (5 sujets, paysage ou vertical), chaque chapitre nouveau, sans Gemini ni cache, avec QC nouveauté bloquant.

Quand utiliser : dès qu'un documentaire ou une vidéo multi-chapitres doit être fabriquée par ShadowX seul, sans Gemini, sans navigateur et sans reprendre d'anciens clips. Procédure : lancer shadowx_documentaire_autonome.py avec sujet (egypte, ocean, espace, montagne, maroc), seed nouveau, durée et format (paysage 1280x720 ou vertical 720x1280) ; chaque chapitre reçoit lieu, personnages, palette, caméra et action propres, composés localement en CPU. Règles QC bloquantes : empreinte perceptuelle dHash entre chapitres, distance minimale 12/64 (mesuré 19 à 22 selon sujet, seed 7) ; registre anti-doublon : même sujet + seed + durée = refus explicite, personnes déjà fabriquées ou chapitre quasi identique (distance 2 ou moins) = refus ; gate raisonnement logique avant tout pixel ; sous-titres exacts incrustés + SRT ; loudnorm mesuré autour de -14 LUFS. Étiquette honnête obligatoire : animation picturale CPU, non photoréaliste. Seed différent = nouvelles personnes et compositions ; ne jamais présenter un recadrage ou un clip cache comme une nouvelle image.
