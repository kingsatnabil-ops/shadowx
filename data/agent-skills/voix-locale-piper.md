# Voix locale Piper : narration FR autonome, texte exact

- name: voix-locale-piper
- category: voix
- source: muse
- version: 1
- status: active
- updated: 2026-12-28T21:53:07+00:00
- tags: voix, piper, tts, local, francais, documentaire

Narration française 100 % locale avec Piper CPU (fr_FR-siwis-medium, CC-BY 4.0), un segment par chapitre, texte exact des sous-titres, loudnorm -14 LUFS.

Quand utiliser : quand une narration doit être produite par ShadowX seul, sans service en ligne, sans Gemini et sans voix de personnage cache. Procédure : vérifier d'abord shadowx_image_voix_locale.py doctor, puis documentaire avec --voix locale ; Piper 1.9.3 tourne en programme séparé dans un venv isolé sous tools/voix-locale (moteur GPL-3.0-or-later, jamais importé dans le code ShadowX, venv non redistribué), voix fr_FR-siwis-medium (dataset SIWIS CC-BY 4.0, attribution requise ; réserve : base de fine-tuning hifi_tts_92 non documentée dans la carte). Un segment synthétisé par chapitre, texte exact des sous-titres, calé au début du chapitre, musique baissée dessous, ré-échantillonnage 48 kHz au mixage, loudnorm -14 LUFS. Mesuré le 28 déc. 2026 : synthèse environ 2 à 4 s par segment, RAM environ 287 Mio ; démo Égypte 60 s seed 281947, -14,85 LUFS / TP -1,45, QC nouveauté 20/64. Règles QC : jamais de clonage, jamais la voix d'un personnage cache, sous-titres = mots exacts prononcés ; si l'outil est absent, refus explicite et repli sous-titres + musique, jamais de voix en ligne présentée comme locale.
