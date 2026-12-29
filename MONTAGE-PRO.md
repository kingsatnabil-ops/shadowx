# ShadowX — montage professionnel raisonnable (28 déc. 2026)

Ordre de Nabil : « montage professionnel et raisonnable », après le
défaut Vol.14 et son modèle (gens visibles, renouvellement régulier).

## Commande
```sh
python3 shadowx_montage_pro.py clip1.mp4 clip2.mp4 clip3.mp4 \
    --title "Combat sur la plage" --target-s 24 \
    --out exports/montage-pro/combat-plage-montage-pro.mp4
```

## Ce qui est pro, ce qui reste raisonnable
- Plans de 3,0 s (6 beats à 120 BPM, réglable), coupes centrées sur
  la grille rythmique, fondu enchaîné court 0,25 s centré sur chaque
  coupe, fondus audio alignés.
- Cadrages variés par punch-in borné 1,00 / 1,12 / 1,22, segments
  différents de chaque source : aucun plan dominant (≤ 40 %),
  renouvellement très inférieur à 65 s.
- Étalonnage léger non destructeur (contraste 1,03, saturation 1,06,
  netteté douce, vignettage PI/6).
- Titre zone sûre bas-gauche (marge 64 px), fondu du titre seulement :
  aucun fondu d'ouverture vidéo, 1re frame pleine et lumineuse ;
  fondu de fin 0,5 s vidéo + audio.
- Audio loudnorm deux passes mesuré : -14 LUFS, TP ≤ -1,5 dBTP,
  AAC 48 kHz stéréo 160 kb/s, vidéo H.264 1280×720 24 fps CRF 20.
- QC bloquant `shadowx_qc_logique_pro` sur le plan réel : pilote
  visible + mains + ceinture si véhicule, gens visibles si lieu
  peuplé, logo/plaque, loudness mesurée, frames QC de chaque plan.
- Planche QC (frame 0 + milieu de chaque plan) à relire avant tout
  verdict ; montage nourri au cache en quarantaine QC (feed v5),
  jamais servable avant verdict.
- 100 % local CPU, 0 €, rien publié. Montage étiqueté montage,
  jamais vendu comme génération ; « pro » = verdict de Nabil.

## Preuve du 28 déc. 2026
- `exports/montage-pro/combat-plage-montage-pro.mp4` — 22,25 s,
  8 plans de 3,0 s, plan dominant 13,5 %, 1280×720 24 fps,
  loudness mesurée -14,0 LUFS / TP -2,03 dBTP, 1re frame
  luminosité 111,1, QC logique/pro GO, planche
  `exports/montage-pro/qc-combat-plage-montage-pro.jpg` relue :
  titre lisible en zone sûre, pilote visible mains au volant,
  plage peuplée, aucun logo/plaque, cadrages variés.
- Sources : combat-plage-seed16, conduite-route-seed7,
  combat-plage-seed2 (animation 2D ShadowX, étiquetée ; le titre
  incrusté en haut vient des clips sources).
- Tests `tests/test_shadowx_montage_pro.py` 5/5 (dont montage réel
  QC GO + loudnorm), avec QC logique/pro 15/15.
- Rendu mesuré : ~41 s de calcul pour 22,25 s de vidéo 720p.
