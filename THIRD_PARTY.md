# Attributions tierces — ShadowX

## ContentSkills (Blotato)
- Dépôt : https://github.com/blotato/contentskills (commit 2f5c592, analysé 2026-12-24)
- Licence : MIT — Copyright (c) 2026 Blotato (texte intégral :
  `assets/sfx-contentskills/LICENSE-ContentSkills-MIT.txt`)
- Copié tel quel sous MIT : les 29 SFX synthétisés + `catalog.json`
  (`assets/sfx-contentskills/`).
- Adapté (implémentation propre dans `shadowx_content.py`, aucun code repris) :
  format storyboard + approbation humaine + QC, styles de captions,
  structure de thèmes (modern/minimal/editorial → modern-fr/minimal-ar/
  editorial-bilingue).
- Non repris : vidéos gallery/examples, UI kits de marques tierces, nom/logo
  Blotato, publication Blotato (payante), génération kie.ai/fal (payante).

## MoneyPrinterTurbo
- Dépôt : https://github.com/harry0703/MoneyPrinterTurbo (copie locale
  analysée 2026-12-24)
- Licence : MIT — Copyright (c) 2024 Harry
- Adapté (implémentation propre dans `shadowx_voice.py`, aucun code repris) :
  TTS Edge multilingue FR/AR/EN + frontières de mots, sous-titres
  mot-à-mot SRT/ASS, recherche stock Pexels/Pixabay (clés gratuites).
- Non repris : app Streamlit/API, polices Microsoft YaHei/STHeiti, musiques
  BGM aux droits non documentés, fournisseurs LLM/vidéo/TTS payants
  sponsorisés, publication Upload-Post (payante).
- Avertissement : Edge TTS est un service Microsoft non officiel, gratuit,
  CGU grises pour usage commercial massif.

## CapCut — idées clean-room uniquement (25 déc. 2026)
- Analyse : `ANALYSE-CAPCUT-REA.md`. Aucun asset, template, police, effet,
  SFX, musique, code ni format de brouillon CapCut copié ou redistribué ;
  aucune API communautaire branchée ; aucun paiement.
- Réimplémenté proprement dans `shadowx_timeline.py` (ffmpeg/numpy/PIL) :
  manifeste droits par asset + règle du mix, timeline JSON propre +
  keyframes/easing, speed ramp, beats locaux, auto-reframe suivi sujet,
  ducking, transitions xfade originales, animations texte ASS originales,
  templates à slots + A/B.

## Cinetic v3 — extraction MIT approuvée (25 déc. 2026)
- Dépôt : https://github.com/Leonxlnx/cinetic — licence MIT
  (Copyright (c) 2026 Leonxlnx), commit 3f7836b (19 déc. 2026).
- Sur approbation de Nabil : `skills/cinetic-studio` copié tel quel
  sous MIT dans `methods/cinetic-rea/cinetic-studio/` avec
  `LICENSE-Cinetic-MIT.txt` + `ATTRIBUTION.md`. 12 scripts audités
  ligne à ligne avant exécution (`methods/cinetic-rea/AUDIT-12-SCRIPTS.md`) ;
  seuls tempo.py + review.py sont exécutés, confinés par
  `shadowx_cinetic_qc.py` (QC complémentaire).
- Template pub propre : `shadowx_cinetic.py` (clean-room, score
  original synthétisé, source éditable).
- Non utilisés : skill/plugin Claude Code/Codex (tokens non inclus),
  musique du catalogue lié sans licence + crédits vérifiés par
  morceau, film de lancement et assets tiers. Détail : `CINETIC-TEST.md`.

## segno (QR code) — 25 déc. 2026
- Bibliothèque pure Python segno 1.6.6, licence BSD
  (Copyright (c) 2016-2025 Lars Heuer), vendorée telle quelle dans
  `vendor/segno/` avec sa licence (`vendor/segno/LICENSE`).
- Usage : vrai QR code boutique v2 (`shadowx_boutique.py`), payload =
  URL affichée, vérifié par échantillonnage des modules de la frame fin.

## 16 outils cartoon 2D/2.5D — référence seulement (28 déc. 2026)
- Source : Reel Facebook Mohsin Muntazir ; dépôts vérifiés via API
  GitHub le 28 déc. 2026. Catalogue : `shadowx_outils_cartoon.py`,
  doc `OUTILS-CARTOON-16.md`. Aucun code copié, vendoré ni exécuté.
- MIT : doorlessai/stickman-video-director, atharv01h/Stickman-Studio,
  krishnagoswami52/stickman-skill, juliangarnier/anime, jonobr1/two.js,
  mrdoob/three.js, airbnb/lottie-web, motion-canvas/motion-canvas,
  liabru/matter-js. Apache-2.0 : heygen-com/hyperframes.
  LGPL-2.1 : processing/p5.js.
- Licence à vérifier avant tout usage (bloqué copie commerciale) :
  i-amraj/free_stick_man_video_skill (inconnue), konvajs/konva,
  greensock/GSAP (personnalisée), metafizzy/zdog,
  remotion-dev/remotion (personnalisée, payant entreprises).

## RAEA / RunPod / Higgsfield — catalogue seulement (28 déc. 2026)
- RAEA : github.com/shinyobjectz/raea (Rust + Bevy, expérimental,
  GPU Vulkan requis). Licence FSL-1.1-ALv2 : source-available,
  PAS open source OSI, usage commercial/redistribution restreints.
  Aucun code copié, vendoré ni exécuté ; non installé (aucun GPU
  local). Routage : `shadowx_fournisseurs_gpu.py`, doc
  `FOURNISSEURS-GPU.md`. Avant tout usage : audit + relecture licence.
- RunPod / Higgsfield : services payants catalogués comme routes
  refusées par défaut (RunPod A5000 ~0,27 $/h Secure, ~0,16 $/h
  Community, relevé 28 déc. 2026 à revérifier ; Higgsfield seulement
  si « 30 days for $0 » confirmé dans le compte, non confirmé).
  Aucun compte créé, aucune dépense.

## Image + voix locales (28 déc. 2026)
- Voix : piper-tts 1.9.3 (GPL-3.0-or-later, programme séparé en
  venv isolé `tools/voix-locale/`, jamais importé ni redistribué)
  + voix fr_FR-siwis-medium (dataset SIWIS, CC-BY 4.0, attribution
  requise ; base de fine-tuning hifi_tts_92 non documentée).
  Détail : `IMAGE-VOIX-LOCALE.md`, `tools/voix-locale/README.md`.
- Image : leejet/stable-diffusion.cpp (MIT) cloné sous
  `tools/image-locale/`, NON compilé ni exécuté (accord explicite
  de Nabil requis + quota disque). Modèle visé non téléchargé :
  second-state/stable-diffusion-v1-5-GGUF Q4_0,
  licence creativeml-openrail-m.
