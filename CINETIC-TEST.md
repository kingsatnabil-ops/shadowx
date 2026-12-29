# Cinetic v3 — test local ShadowX (25 déc. 2026)

## Verdict
Utile pour ShadowX comme **méthode** d'annonce/شرح منتج en motion
design : brief → script minuté → typographie cinétique → score sur
grille BPM → QC mesuré → film + source éditable. Intégré en
clean-room dans `shadowx_cinetic.py` (code original Pillow/numpy/
ffmpeg), sans exécuter ni copier le code Cinetic.

## Vérifié (texte du dépôt, 25 déc. 2026)
- Dépôt `Leonxlnx/cinetic`, licence **MIT** (Copyright 2026 Leonxlnx).
- `skills/cinetic-studio` : skill pour Claude Code/Codex, défaut
  1920×1080 60 fps, outils locaux Python 3.10+ / FFmpeg, dépendances
  optionnelles numpy/scipy/skia-python/uharfbuzz/opencv.
- Le catalogue sonore **lie** des enregistrements tiers sous leurs
  propres termes : licence + crédits à vérifier par morceau.

## Limites (à ne jamais masquer)
- Cinetic gratuit ≠ agent gratuit : **tokens Claude Code/Codex non
  inclus**. Le template ShadowX contourne ce coût : rendu local
  déterministe, 0 token, 0 €.
- Musique externe **bloquée** dans `validate_spec` sans licence
  enregistrée ; score par défaut synthétisé localement (original).
- **Pas de personnages photoréalistes** : motion design seulement.
  Un nouveau visage réaliste entre toujours une fois en GO dans le
  cache ShadowX, puis variantes à coût génération 0.

## Usage
```sh
python3 shadowx_cinetic.py                 # démo ShadowX 9:16 + QC
python3 shadowx_cinetic.py --spec spec.json --out out.mp4
```
Spec éditable : produit, lignes minutées sur grille BPM, couleurs,
format 1080×1920 ou 1920×1080, durée 6–30 s. QC bloquant ShadowX :
GO seulement si 0 critique / 0 majeur mesuré sur le fichier exporté
(-14 ±0,5 LUFS, TP ≤ -1,5 dBTP, aucun gel/silence/noir d'ouverture).

Rien publié, aucun achat, aucune installation globale.

## Extraction approuvée et intégrée (25 déc. 2026, soir)
Nabil a approuvé (« Ok ») : extraction REA + intégration locale,
pas Claude/Codex payant.
- Copié sous MIT dans `methods/cinetic-rea/` : `cinetic-studio/`
  complet (28 fichiers, 688 Ko) + `LICENSE-Cinetic-MIT.txt` +
  `ATTRIBUTION.md` (commit 3f7836b, 19 déc. 2026).
- 12 scripts (7 002 lignes) audités ligne à ligne avant exécution :
  aucun shell/réseau/eval ; détail `methods/cinetic-rea/AUDIT-12-SCRIPTS.md`.
- Branchés en QC complémentaire : `tempo.py` + `review.py` via
  `shadowx_cinetic_qc.py` (fichier local, sortie neuve, timeout).
  Preuve sur la démo : **GO, 0 défaut**, -14,1 LUFS, TP -2,0 dBTP,
  360 frames 1080×1920, aucun passage calme
  (`exports/cinetic-qc/demo-shadowx-cinetic-qc/cinetic-qc.json`).
- Non branchés : fx/kinetic/lettering (cv2/skia/uharfbuzz absents),
  listen (copies musique privées), rhythm (pas de whitelist
  protocole), sound/stage/study/motion/fx_preview (extraits, audités).
- Catalogue sonore = index de liens tiers : aucune musique tierce
  sans licence + crédits vérifiés par morceau. Rien publié, 0 €.
