# Upscale 4K + cache + skills — ShadowX (29 déc. 2026)

Demande Nabil : « Pas mal pour la résolution images 4k par exemple »,
« Mais avec le cachex », « Les skill », « Ok fait le ».

## Ce qui fonctionne (mesuré)
- Module `shadowx_upscale.py` : presets `1080p / 2k / 4k / x2 / x3 / x4 / x6`,
  image et vidéo, ffmpeg Lanczos + netteté légère, CPU, 0 €.
- **Cachex** : clé = SHA-256(source) + preset + méthode, registre
  `exports/upscale-cache/registry.json`. Calculé une fois, hits ensuite.
- Preuve image Égypte v3 (640×384) :
  - 4k → **3600×2160 en 0,35 s**, 656 Ko ; 2e appel = hit, 0 recalcul.
  - 1080p → 1800×1080 en 0,16 s.
- Preuve vidéo souk (1280×720, 3 s) → 1920×1080 en ~16 s, en cache.
- Documentaire branché : `--upscale 1080p|2k|4k|x2|x3` en finition.
- Auto-apprentissage branché : chaque hit/miss appris (outil, preset, cache).
- Tests `tests/test_shadowx_upscale.py` : 3/3.

## Skills ajoutés (registre local 66 → 71 actifs, 0 quarantaine)
1. `upscale-cache-4k` — calculé une fois, servi par le cache.
2. `upscale-vs-natif-honnete` — étiquetage honnête, QC.
3. `upscale-image-locale` — générer petit, upscale ensuite.
4. `upscale-video-documentaire` — finition après montage.
5. `upscale-realesrgan-kaggle` — vrai détail via GPU gratuit.

## Limite honnête (à dire toujours)
- C'est de l'**upscale interpolé, pas du détail natif 4K** : les pixels
  sont agrandis, aucun détail nouveau n'est inventé. Preuve mesurée :
  netteté par pixel 9,878 (source) → 1,03 (4k) — l'image 4k est plus
  douce, pas plus détaillée.
- Générer directement en 4K sur CPU local = des heures (640×384 prend
  déjà ~9 min) : voie raisonnable = petit + upscale cache.
- Vrai détail = Real-ESRGAN sur Kaggle GPU gratuit (wrappers AGPL +
  Vulkan, jamais promis en CPU local), dès le jeton déposé par Nabil.
- Verdict qualité visuelle : à Nabil.

## Usage
```
python3 shadowx_upscale.py doctor
python3 shadowx_upscale.py plan <fichier> --preset 4k
python3 shadowx_upscale.py image <fichier> --preset 4k
python3 shadowx_upscale.py video <fichier> --preset 1080p
python3 shadowx_documentaire_autonome.py egypte --seed 1 --upscale 1080p
```
Rien publié, 0 €. Déploiement VPS : à faire avec le lot VPS en cours
(éviter deux déploiements simultanés).
