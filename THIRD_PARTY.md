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

## segno (QR code) — 25 déc. 2026
- Bibliothèque pure Python segno 1.6.6, licence BSD
  (Copyright (c) 2016-2025 Lars Heuer), vendorée telle quelle dans
  `vendor/segno/` avec sa licence (`vendor/segno/LICENSE`).
- Usage : vrai QR code boutique v2 (`shadowx_boutique.py`), payload =
  URL affichée, vérifié par échantillonnage des modules de la frame fin.
