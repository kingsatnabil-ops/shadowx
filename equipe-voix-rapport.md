# equipe-voix — voix/audio des 3 styles (25 déc. 2026)

Lecture seule sur le moteur + test court gratuit. Rien publié, 0 €.
Fichiers de cette équipe : `equipe-voix-test.py`,
`equipe-voix-resultats.json`, `exports/equipe-voix/*.mp3` (17 extraits),
ce rapport. Aucun module existant modifié.

## ⚠️ Verdict droits (à dire partout)
Edge TTS = service Microsoft **non officiel**, CGU grises en commercial
massif → **manifeste commercial BLOQUÉ** (`commercial: inconnu` dans
`shadowx_timeline.check_manifest`, règle du mix). Musique numpy et SFX
synthétisés/MIT, eux, sont propres. Toute démo avec voix Edge = interne/
non commercial tant qu'une voix licenciée ne remplace pas Edge.

## État du code lu
- `shadowx_voice.py` : 1 voix/langue (fr=Denise, ar=**ar-EG-Salma** —
  égyptienne, pas darija —, en=Aria), `rate` exposé, **pitch NON exposé**,
  timings mot-à-mot OK, correctif SSL proxy présent.
- `shadowx_audio_pro.py` : ambiances des 3 styles déjà là
  (sketch-darija **104 BPM**, melodrame-3d **76 BPM**, action **140 BPM**),
  ducking sidechain, VOICE_CHAIN, loudnorm 2 passes **-14 LUFS / TP -1,5 /
  LRA 11**, `EDGE_PRESETS` par rôle (rate+pitch) — mais **inutilisés par
  `shadowx_styles.build_demo`** (rate +0 % par défaut, pas de ducking,
  musique volume fixe 0,22, voix ×1,25, SFX ×0,45 uniformes).
- `build_soundtrack` (la bonne voie) ne sait synthétiser que
  whoosh/pop/chime/sting/tick/sparkle : un événement `punch`/`swish`
  (catalogue MIT) le ferait planter. `plan_sfx` = rôles boutique
  (prix/cta), pas les rôles des 3 styles.
- `build_demo` alterne les voix par **parité d'index**, pas par locuteur :
  en mélodrame la narration change de voix à chaque scène sans raison
  dramatique. Il faut un champ `speaker` par scène.

## Test réel Edge (17/17 OK, latence 1,3–3,7 s/réplique)
Liste Edge du jour : **309 voix** ; ar-MA = **Jamal (M) + Mouna (F)**
seulement ; fr-FR = **Yvette (F) + Yves (M)** seulement —
**Denise/Henri absents de la liste** mais synthétisent encore
(legacy, risque de retrait sans préavis : prévoir repli Yvette/Yves).
- Darija ar-MA : 6–12 mots/réplique, frontières de mots = tokens exacts
  (6/6, 7/7, 11/11, 12/12) → sous-titres mot-à-mot fiables.
  Débit mesuré : Jamal +0 % ≈ 81–106 mots/min selon réplique,
  +18 % ≈ 107, Mouna +8 % ≈ 113, Mouna -10 % ≈ 88.
  Négation « ما بغيتش… صافي… بزاف » et code-switch
  « التيليكوموند / الكوزينة / جوج دقايق » acceptés sans erreur ni
  mot perdu. Même phrase sur ar-EG-Salma : 4,90 s vs 4,44 s (Jamal) —
  plus lente, accent non marocain : **ne pas utiliser le défaut ar**.
- FR : Denise +0 % 148 mots/min, Yvette -6 % 139, Yvette +18 % 172
  (action/hook), Yves -15 % 150 sur longue phrase, Henri/Yves ~109–116
  sur réplique courte cliffhanger.
- Pitch (edge_tts direct, non exposé par `synthesize`) : Jamal F0 médiane
  mesurée 131 Hz → **+30 Hz = 157 Hz**, **-30 Hz = 104 Hz** ; Mouna 227 Hz ;
  Denise/Yvette 205 Hz ; Henri 112 / Yves 110 Hz. Pitch ±20–30 Hz =
  levier réel de différenciation personnages, durée inchangée.
- Loudness brute voix Edge : **-19,3 à -22,3 LUFS**, TP -3,1 à -5,9 dBTP
  → le loudnorm final doit remonter ~+7 dB : garder TP -1,5, limiter
  avant, sinon les impacts SFX écrasent la voix.
- **Limite honnête** : pas d'écoute humaine ni d'ASR ici — prononciation
  darija exacte (ex. « قلبتي », « كتهضر », voyelles non écrites) NON
  vérifiée à l'oreille. Vérifiés : acceptation, durées, frontières,
  F0, loudness. Écoute par Nabil des 17 MP3 = étape restante.
  Autres limites Edge : 2 voix ar-MA seulement (pas d'enfant/vieillard
  sans pitch), pas d'émotion/SSML expressif fiable (ponctuation =
  seul levier : ! ? ، …), débit darija lent à +0 % pour un sketch.

## Recettes par style (propositions à l'intégrateur)
### Sketch darija (12–25 s, dialogue ≥ 85 %)
- Voix : **Jamal +14 % / pitch +18 Hz** (Felfel, excité),
  **Mouna +10 % / pitch +8 Hz** (Zina, sèche) ; chute : Jamal +6 %
  pitch -10 Hz (faux-cul). Répliques 5–9 mots, 1 MP3/réplique,
  pause 0,12–0,20 s entre répliques (pas de chevauchement TTS).
- Texte : darija en script arabe, voyelles sur les mots ambigus,
  « ! »/« ؟ » systématiques, éviter latin sauf noms propres.
- Musique : ambiance `sketch-darija` 104 BPM mais **gain -14 dB +
  ducking** (voix devant), coupure nette 0,15 s avant la chute,
  sting/pop sur la chute. SFX : pop/pop_hi/click/whoosh_fast (MIT)
  à -14…-18 dB sous la voix, jamais sur un mot-clé.
### Mélodrame FR multi-voix (45–65 s)
- 3 voix, pas 2 : narratrice **Yvette -8 % pitch -6 Hz** (ou Denise
  tant qu'elle répond, repli Yvette), héroïne Yvette +2 % pitch +16 Hz,
  héros **Yves -6 % pitch -8 Hz**, méchant Yves -12 % pitch -20 Hz.
  Champ `speaker` obligatoire ; narration ≠ dialogue.
- Musique `melodrame-3d` 76 BPM, nappes -12 dB duckées, silence
  musical 0,4 s avant révélation, trailer_hit (1,4 s, pic -3 dBFS)
  atténué -16 dB sur cliffhanger seulement.
- SFX sobres : sparkle/ding/thump/glitch, 1/scène max, -18 dB.
### Action kung-fu/karaté (18–35 s, impacts sûrs)
- Voix courte et punchy : Yvette **+16 % pitch +10 Hz** (Nour),
  Yves -4 % pitch -14 Hz (robot/maître) ; phrases ≤ 11 mots,
  jamais de voix pendant l'impact (impact = respiration du montage).
- Musique `action` 140 BPM, coupes sur temps (0,429 s/temps),
  ducking plus rapide (attack 8 ms, release 220 ms).
- SFX impacts catalogue MIT (pic -3 dBFS chacun, mesurés) :
  swish 0,15 s (esquive), whoosh_fast 0,20 s (déplacement),
  punch 0,20 s / stamp 0,22 s (blocage), impact 0,34 s / thump 0,32 s
  (chute mousse, 1–2 max), sub_drop 0,40 s (retournement).
  Gains : impacts -10…-13 dB, déplacements -16…-20 dB ; **aucun**
  explosion/siren/trailer_hit en boucle, aucun son d'arme réelle —
  impacts « sûrs » = mousse/dojo, cohérent QC `no_gore`.
  Aligner le pic SFX sur la frame de contact (±30 ms), pas sur le
  début de scène (+0,05 s actuel = trop tôt pour un coup).

## Loudness cible (commun)
**-14 LUFS intégré, TP -1,5 dBTP, LRA ≤ 11**, AAC 48 kHz 192 kbps —
déjà la cible du code ; démos styles existantes mesurées
-14,0…-14,4 LUFS / TP -1,45…-1,48 (rapports exports/style-*).
Ajouts : voix seule visée -16 LUFS avant mix, musique duckée
-18…-20 LUFS sous dialogue, silence max < 1,5 s hors chute/cliffhanger
volontaires (0,4 s max), vérifier `max_silence_gap` + LUFS par rendu.

## Correctifs proposés (fichiers séparés, intégrateur décide)
1. `synthesize(..., pitch="+0Hz")` + presets par style/locuteur
   (remplacer EDGE_PRESETS boutique pour ces styles).
2. `build_demo` → utiliser `build_soundtrack` étendu au catalogue MIT
   (punch/swish/impact…) avec gains par type, ducking, VOICE_CHAIN.
3. Champ `speaker` + `rate`/`pitch` par scène dans les plans ;
   défaut ar = ar-MA (Jamal/Mouna), jamais ar-EG pour darija.
4. Repli voix : si Denise/Henri échouent → Yvette/Yves automatique,
   journalisé (pas de démo muette silencieuse).
