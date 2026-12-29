# Upscale vidéo documentaire en finition, après montage

- name: upscale-video-documentaire
- category: montage
- source: muse-upscale
- version: 1
- status: active
- updated: 2026-12-29T00:12:34+00:00
- tags: upscale, video, documentaire

Upscaler le documentaire fini une fois en 1080p ou 4k via cache, après narration sous-titres et QC logique.

Quand utiliser : documentaire autonome terminé, export YouTube, version verticale. Procédure : --upscale 1080p ou 4k sur shadowx_documentaire_autonome.py, ou shadowx_upscale.py video. Ordre finition : montage, sous-titres exacts, loudnorm, puis upscale cache en dernier. QC : ffprobe dimensions et durée inchangée, audio copié, première frame lumineuse, aucun sous-titre coupé. Règles : un seul calcul par source et preset, hits ensuite.
