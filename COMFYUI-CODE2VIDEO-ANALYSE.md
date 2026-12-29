# ComfyUI-Code2Video — analyse pour ShadowX (2026-12-28)

Source : https://github.com/jtydhr88/ComfyUI-Code2Video (README lu le 2026-12-28)
+ https://sloptvnews.com/comfyui-node-packs-december-26-28-2026/

## Verdict court
Utile pour nous, mais pour la **finition pro**, pas pour les humains.
Il ne génère aucun humain photoréaliste : les images viennent d'un modèle
de diffusion ou de nos clips. Il pose par-dessus, dans le même graphe
ComfyUI : titres animés, sous-titres exacts, graphiques, cartes, 3D,
transitions, audio calé au rythme. À cataloguer + tester isolé,
pas à installer en production tout de suite.

## Faits vérifiés
- Dépôt créé le 2026-12-26, 55 étoiles, 30 commits, GPL-3.0,
  version registre 1.0.2 (SlopTV). Très jeune : maturité à prouver.
- Composition = arbre de calques : texte (dont scripts droite-à-gauche),
  formes, image, vidéo, sous-titres SRT/VTT + karaoké, graphiques,
  cartes (Natural Earth inclus), particules, Lottie, shaders, scènes 3D
  glTF/GLB, code JavaScript. 74 effets, 70 transitions GL.
- Sorties : MP4 H.264 audio mixé, WebM transparent (overlay réutilisable),
  master ProRes 422 HQ / PNG 16-bit + WAV.
- Audio : ducking, fades, réverb, limiteur, coupes sur le beat,
  timings de mots pilotant l'animation.
- Films longs en sections : seule la section modifiée est re-rendue,
  puis rejointe — direct pour notre documentaire long.
- Agent : endpoint MCP intégré (9 outils) + `skills/code2video/` ;
  un agent écrit/modifie le film, rend, livre. Compatible Claude Code/Codex.
- Rendu natif Python (Skia, HarfBuzz, ANGLE, pygfx, ThorVG), Chrome en
  second backend, Blender Cycles optionnel pour la 3D.
- Linux : 2D sur **CPU**, 3D sur Vulkan (lavapipe logiciel possible, lent).
  Python ≥ 3.11 (nous : 3.12.3, 4 CPU). Vitesse annoncée ~8 ms/frame
  1080p pour un titre typique — chiffre auteur, machine de comparaison
  RTX 5090, à mesurer chez nous avant toute promesse.
- Benchmark auteur (2026-12-27, 7 films, Claude Opus) : 7/7 livrés,
  18,07 $ de sessions. Auto-évaluation, pas indépendant.

## Ce que ça nous apporte (vs PIL/ffmpeg actuel)
1. Typographie animée pro (lettre/mot/ligne, karaoké) au lieu de titres fixes.
2. Sous-titres exacts + timings de mots, RTL annoncé (arabe/darija à tester :
   HarfBuzz façonne, notre PIL+RAQM marche déjà — gain à prouver).
3. Cartes, graphiques, schémas documentaires (Égypte : carte du Nil, frise).
4. Overlays transparents réutilisables (lower-thirds, cartons chapitre)
   nourrissant le cache comme atomes.
5. Re-rendu par section du documentaire long (gain de temps réel).
6. MCP agent : même logique que ShadowX, pilotable par nos agents.

## Vs RAEA
RAEA = moteur Rust/Bevy, GPU Vulkan requis, licence FSL non-OSI,
expérimental, catalogué seulement. Code2Video = 2D CPU sous Linux,
GPL-3.0, mais exige l'hôte ComfyUI. Pour nos titres/sous-titres,
Code2Video est plus proche et sans GPU ; RAEA reste pour la 3D/jeu GPU.

## Bloqueurs / risques
- **Exige ComfyUI installé** (nous ne l'avons pas) : hôte lourd
  (PyTorch & co), quota disque tendu, RAM locale ~7,8 Go déjà saturée
  au contrôle du 2026-12-28. Installation = test isolé, jamais en prod.
- **GPL-3.0** : sortie vendable, mais code copyleft — interdit de copier
  son code dans le pack ShadowX MIT. Usage = outil externe séparé,
  attribution THIRD_PARTY, médias d'exemple sous licence séparée.
- Projet de 2 jours : API instable probable, épingler un commit au test.
- 3D sans GPU = lavapipe lent ; Blender Cycles = secondes/frame.
- Ne règle ni humains photoréalistes, ni visage Kaggle, ni qualité SD locale.

## Plan de test proposé (0 €, sur accord explicite d'exécution)
1. Environnement isolé jetable (ou notebook Kaggle gratuit) : ComfyUI CPU
   minimal + pack épinglé, mesurer disque/RAM/temps d'installation.
2. Test 10 s sur le clip Égypte Gemini : carton chapitre + lower-third +
   sous-titres FR exacts + une ligne arabe RTL ; mesurer temps de rendu
   720p/1080p, relire frames (texte exact, shaping arabe, zone sûre).
3. Comparer au rendu PIL actuel ; si gain net, brancher comme fournisseur
   externe `finition_code2video` du documentaire, QC inchangé
   (anti-répétition, logique, loudness, sous-titres = mots exacts).
4. Sinon : garder seulement les principes (sections, overlays cache)
   dans nos skills, sans dépendance.

État : **catalogué, rien installé, rien exécuté, 0 €.**
