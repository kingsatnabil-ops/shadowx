# Cinetic équipe 3 — pub produit paramétrable (local, 0 €, rien publié)

## Amélioration livrée
Au-dessus de la démo fixe `shadowx_cinetic.py` : un template pub produit
**paramétrable** dans `shadowx_cinetic_equipe3.py` (607 lignes) —
marque, produit, accroche, 1–3 bénéfices, prix, prix barré, devise
(EUR/USD/MAD/CHF), CTA, couleurs hex (fond dégradé, accents, texte),
format (9:16, 16:9, 1:1 + aperçus), durée 6–30 s, BPM 80–160, seed.
Presets `hivernia` (Chaussettes Pilou Pilou 24,99 € / 39,99 € barré,
-38 %) et `shadowx` (sans prix). Scènes automatiques
accroche → produit → bénéfices → prix (badge remise + barré) → CTA,
calées sur la grille BPM (écart mesuré 0,0 s). Rendu local
déterministe Pillow + numpy + ffmpeg, score synthétisé original
réutilisé de `shadowx_cinetic.synth_score`, loudnorm 2 passes
-14 LUFS. Première frame pleine et lumineuse (aucun fondu noir :
couverture Shorts/Reels). Carte produit **abstraite** (monogramme +
barres animées + pastilles en orbite) : aucune fausse photo produit,
aucun asset tiers.

## Preuve mesurée (26 déc. 2026, fichier de preuve en /tmp, non publié)
Rendu preset Hivernia par défaut : 1080×1920, 30 fps, 12,0 s,
360 frames, 1,2 Mo, rendu en ~20–50 s selon charge machine.
SHA-256 `d86443e20fea20e47f307f82c3a63ee5b069e0010209edb3c249ddea0186b065`,
spec hash `2505f878aa34e0ed8a00c4246615757d956531820b485560d239ad4b46e14227`.
- **QC ShadowX** (`shadowx_qc_video`) : **GO, 0 critique / 0 majeur /
  0 mineur** ; -14,17 LUFS, TP -2,0 dBTP, AAC 48 kHz, écart A/V 0,0 s,
  silence/gel/noir d'ouverture 0,0 s, offsets coupes/captions 0,0 s.
- **QC Cinetic tempo/review** (`shadowx_cinetic_qc`, MIT Leonxlnx) :
  **GO, 0 défaut** ; review -14,1 LUFS, TP -2,0 dBTP, 0 erreur ;
  tempo : aucun passage calme, aire médiane changée 8,6 %,
  fraction large 74,5 %.
- Itération honnête : la v1 du template était **NO-GO tempo**
  (passage calme 1,5 s sur l'accroche, aire médiane 3,5 %) ; corrigée
  par mouvement large continu (orbites, bob, barres rapides), pas en
  abaissant le seuil.
- Planche frames 0/5/9/11 s inspectée visuellement : marque, accroche,
  bénéfice, prix + badge -38 % + barré, CTA en pill lisibles.

## Tests (`test_cinetic_equipe3.py`, 218 lignes, 12 tests, tous verts)
```sh
python3 -m unittest test_cinetic_equipe3 -v   # dernier run complet : 25,1 s
```
Couverts : presets valides + limites explicites ; paramétrage
texte/prix/couleur (ex. Kigurumi Pingouin 32,99 € / 49,99 € = -34 %) ;
gardes prix (≤ 0, barré ≤ prix, devise inconnue) ; **musique tierce
bloquée dans 5 cas** (catalogue sans licence, catalogue avec licence
déclarée, tiers CC-BY, chemin de fichier, URL) ; couleur invalide et
contraste texte/fond < 4,5 (WCAG) bloqués ; scènes sur grille à
90/100/120/128/140 BPM ; revendications photoréaliste/photo produit
bloquées ; hash spec stable et sensible au prix ; frames
déterministes et sensibles au prix/couleur ; frame 0 lumineuse ;
texte long replié ; **double rendu aperçu = MP4 identique au byte**
(threads=1, métadonnées neutralisées) ; rendu plein format 8 s +
QC ShadowX GO + tempo/review GO (-14 ± 0,6 LUFS, TP ≤ -1,5,
0 passage calme). L'aperçu 540×960 est mesuré NO-GO résolution au
QC ShadowX (2 majeurs) : le GO s'exige au format production.

## Usage
```sh
python3 shadowx_cinetic_equipe3.py --preset hivernia --qc
python3 shadowx_cinetic_equipe3.py --preset hivernia \
  --product "Kigurumi Pingouin" --price 32.99 --compare-at-price 49.99 \
  --accent "#00c2a8" --cta "Voir sur hivernia.com" --out pub.mp4 --qc
python3 shadowx_cinetic_equipe3.py --spec ma-spec.json --validate-only
```
`--qc` écrit le rapport à côté du MP4 et la sortie tempo/review dans
un dossier **neuf** sous `exports/cinetic-qc/` (garde existante).

## Limites tokens / licences (à ne jamais masquer)
- Cinetic v3 est MIT (Leonxlnx, extraction `methods/cinetic-rea/`
  inchangée), mais **les tokens Claude Code/Codex ne sont pas inclus**
  et ne sont pas utilisés ici : rendu local déterministe, 0 token, 0 €.
- **Musique originale seulement** : toute source externe est bloquée,
  même avec licence déclarée dans la spec (non vérifiable localement).
  Le catalogue sonore Cinetic reste un index de liens tiers sous leurs
  propres termes ; pour un morceau tiers il faudrait licence + crédits
  vérifiés par morceau, hors de ce template.
- Les 10 scripts Cinetic non branchés le restent (cv2/skia/uharfbuzz
  absents) ; seuls tempo + review audités sont utilisés, en QC
  complémentaire qui ne remplace pas le QC ShadowX.
- Motion design seulement : pas de personnage photoréaliste, pas de
  photo produit réelle, pas de voix. Un visage réaliste entre toujours
  une fois en GO dans le cache ShadowX ; une vraie photo produit
  demanderait un asset fourni avec droits vérifiés.
- Prix/bénéfices des presets = exemples paramétrables : revérifier
  prix, barré et promesse livraison sur la boutique avant toute
  publication. Rien n'a été publié ; aucun autre axe ni le doctor
  partagé n'a été touché (3 fichiers seulement : ce module, ses
  tests, ce rapport ; preuves de rendu en /tmp).
