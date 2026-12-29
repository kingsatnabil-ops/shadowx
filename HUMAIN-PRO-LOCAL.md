# ShadowX humain pro local — 29 déc. 2026

Retour Nabil sur la vidéo conduite/plage verticale : « C'est très
basics », 😢, « Il faut améliorer », « Réglé ça ». Analyse frame par
frame : NO-GO, dessin vectoriel plat, conductrice disproportionnée,
voiture jouet, aucun volume ni histoire.

## Cause réelle

Le moteur pictural CPU (`shadowx_new_video.py`) dessine des formes.
Il respecte les paramètres (plage/conduite/vertical) mais ne sait
pas fabriquer un humain, une voiture ou un décor crédibles. Aucun
réglage du dessin ne donnera du « humain pro ».

## Correctif

Niveau supérieur local, 0 €, `shadowx_humain_pro.py` :

1. **Image-clé humaine générée localement** — DreamShaper 8 LCM via
   stable-diffusion.cpp CPU, prompt photographique (femme élégante,
   cabriolet noir, route côtière en asphalte devant la plage, deux
   mains au volant, ceinture, regard route, gens au loin) et négatif
   anti-défauts (mains déformées, doigts en trop, cartoon, logo,
   plaque, téléphone, voiture sur sable, yeux fermés).
2. **Animation caméra cinéma** — poussée lente + panoramique doux sur
   image suréchantillonnée, étalonnage chaud, vignette, grain,
   musique locale, loudnorm mesuré, QC ffprobe/frames.
3. **Étiquette honnête** — « image locale animée », jamais clip
   photoréaliste natif. Le vrai humain en mouvement = L3
   Gemini/Flow/Kaggle, puis QC frame par frame.

## Bug trouvé au passage

Le chemin quantifié `--type q8_0` (et q4_0) du binaire sd-cli
compilé meurt en **Illegal instruction** (exit 132) sur le CPU
actuel, avant le sampling : l'image locale était en fait cassée.
Mesuré le 29 déc. 2026 : q8_0/q4_0 = exit 132, **f16 passe**
(256×256, 1 step, 90 s). `shadowx_image_voix_locale.py` passe donc
en `--type f16 --vae-tiling`. Plus lent, mais il génère.

## Preuves mesurées (29 déc. 2026)

- Seed 29421 (prompt centré femme) : portrait humain crédible,
  plage derrière, mais regard caméra, aucun volant/ceinture lisible.
- Seed 29422 (plan large voiture) : échec, plage sombre sans
  voiture ni pilote. Rejeté, non livré.
- Seed 29423 (plan moyen profil) : conductrice de profil, regard
  route, main au volant, plage et palmier par la vitre. Animée :
  `exports/humain-pro/conduite-plage-humain-pro-seed29423.mp4`,
  6,0 s, 720×1280, QC ok, première frame 58,1, mouvement 15,46,
  −15,20 LUFS / TP −1,68, planche QC relue
  `exports/humain-pro/qc-planche-seed29423.jpg`.
  Défauts restants honnêtes : une seule main visible, ceinture non
  lisible, cheveux masse sombre, visage légèrement stylisé.
- Tests `tests/test_shadowx_humain_pro.py` 4/4. Déployé VPS
  (code + doc), santé ShadowX 200, BAM 200. Sur VPS le modèle est
  SD1.5 GGUF : qualité humaine inférieure au DreamShaper local.

## Limites

- Génération CPU lente : image-clé 320×576, 6 steps LCM, de l'ordre
  de 10-20 min. Pas un outil temps réel pour ChatGPT.
- Mouvement caméra seulement : le personnage ne bouge pas dans
  l'image. Ce n'est pas du photoréaliste L3.
- Mains/visage SD1.5 : à relire frame par frame avant tout GO ;
  un seed défectueux se régénère, il ne se livre pas.
