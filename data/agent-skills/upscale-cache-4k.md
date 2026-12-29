# Upscale 4K calculé une fois, servi par le cache

- name: upscale-cache-4k
- category: technique
- source: muse-upscale
- version: 1
- status: active
- updated: 2026-12-29T00:12:34+00:00
- tags: upscale, 4k, cache

Agrandir image ou vidéo en 1080p/2k/4k une seule fois puis réutiliser depuis le cache ShadowX, jamais recalculer.

Quand utiliser : demande 4K, grande résolution, export documentaire ou miniature. Procédure : python3 shadowx_upscale.py plan <fichier> --preset 4k puis image|video <fichier> --preset 4k. Clé cache = SHA-256 source + preset + méthode ; hit = zéro recalcul, compteur hits. QC : vérifier dimensions ffprobe, étiquette obligatoire upscale interpolé pas détail natif, netteté par pixel qui baisse = preuve honnête. Règles : jamais générer en 4K natif sur CPU local (heures), générer petit puis upscale une fois.
