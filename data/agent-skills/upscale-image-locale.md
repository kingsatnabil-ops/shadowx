# Image locale petite puis upscale : voie raisonnable CPU

- name: upscale-image-locale
- category: technique
- source: muse-upscale
- version: 1
- status: active
- updated: 2026-12-29T00:12:34+00:00
- tags: upscale, image-locale, cpu

Générer l image locale en 640x384 puis upscale cache 1080p ou 4k au lieu de générer grand sur CPU.

Quand utiliser : image locale DreamShaper LCM, documentaire chapitres, miniature. Méthode : génération 640x384 environ 9 minutes mesurées, puis shadowx_upscale image --preset 1080p ou 4k en moins d une seconde, cache réutilisé par tous les chapitres et exports. QC : planche relue à taille réelle, personnages petits restent stylisés, aucun logo. Règles : pas de 4K natif CPU, pas de promesse photoréaliste.
