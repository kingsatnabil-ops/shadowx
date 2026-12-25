# ShadowX Photo — pipeline photo produit pro (`shadowx_photo.py`)

100 % local (PIL + numpy + scipy si présent), 0 €, aucun modèle téléchargé.
Remplace le « photo collée sur fond plat » de la boutique v2 par un rendu
studio : détourage, ombre, reflet, étalonnage harmonisé, cartes premium,
zoom matière, raccords en fondu.

**Droits** : le module ne vérifie pas les droits des photos fournies. Photos
aux droits non vérifiés = démo interne uniquement (manifeste de l'appelant).

## Pipeline

1. **QC bloquant** — `analyze_photo(path)` / `check_photo_set(paths)` :
   rejet si côté < 400 px ou netteté (variance du laplacien à 800 px) < 25 ;
   classification fond studio uni (std des bords ≤ 12) vs lifestyle ;
   avertissements lot : fonds mélangés, exposition dispersée (écart p95 > 25).
2. **Étalonnage** — `prepare(path, meta)` : balance des blancs sur le fond
   neutre (studio), exposition alignée sur le percentile 95 (hautes
   lumières, gains bornés 0,90–1,14 — un sac noir reste noir, un crème
   reste crème), débruitage léger (médian fondu 35 %), unsharp, micro-
   contraste/saturation. Sur le lot sac Maison Lina : écart p95 entre vues
   24,7 → 4,7.
3. **Détourage** — `detourage(img, meta)` : seulement si fond uni, sinon
   `(None, raison)` et bascule carte premium. Composantes connexes du fond
   depuis les bords + fond enfermé plat retiré (intérieur d'anse fermée par
   des chaînes) sans trouer un produit clair texturé ; érosion 1 px
   anti-halo, contour adouci.
4. **Compositing hero** : fond studio dégradé chaud + halo radial +
   vignettage, ombre portée (silhouette écrasée + ellipse de contact),
   reflet sol subtil en fondu (≤ 20 % d'opacité), cadre fin doré, badge
   prix, push-in lent (+4,5 %).
5. **Carte premium** (lifestyle) : recadrage intelligent (centroïde
   d'énergie de gradient, tiers supérieur), coins arrondis, cadre fin,
   ombre portée.
6. **Macro matière** : crop animé lent (zoom 1,55→2,05 + dérive) sur un
   point d'intérêt (`focus=(fx, fy)` ou auto via `smart_focus`).
7. **Séquence** — `render_sequence(scenes, out, size=(1080,1920), fps=30,
   xfade=0.45)` : fondu enchaîné entre vues, textes en montée/fondu, badge
   en pop. Retourne durées, frames et type effectif de chaque scène
   (un `hero` non détourable devient `card`, signalé dans le retour).

## Scènes

```python
{"type": "hero"|"card"|"macro", "photo": chemin, "dur": 3.5,
 "kicker": "Maison Lina", "title": "Sac en cuir",
 "subtitle": "Noir — chaîne dorée", "caption": "Vue porté",
 "badge": "349 DH",            # optionnel
 "focus": (0.70, 0.55),        # macro : point d'intérêt 0..1
 "zoom": (1.55, 2.05),         # macro : zoom début/fin
 "product_w": 0.84}            # hero : largeur produit / largeur cadre
```

## Branchement intégrateur v3

- Appeler `check_photo_set` avant le storyboard : `ok=False` = QC bloquant
  (même esprit que `shadowx_qc`) ; `warnings` à journaliser, pas bloquantes.
- Remplacer les cartes statiques de `shadowx_boutique.py` par des scènes
  `hero` (face studio), `macro` (détail), `card` (porté) passées à
  `render_sequence` ; voix/musique/ASS restent gérés par l'intégrateur
  (le module rend la vidéo muette, à muxer).
- Ordre conseillé : face coloris 1 → face coloris 2 (même cadrage = raccord
  propre) → macro → porté main → porté épaule + badge/CTA.
- Palette dans `PALETTE` (fond, encre, doré) : dupliquer le dict pour une
  autre charte ; les polices cherchent DejaVu/Noto système, repli PIL.

## Limites honnêtes

- Détourage = fond uni uniquement. Fond lifestyle complexe, cheveux,
  transparences : pas de segmentation IA locale ici — carte premium.
- Source 800×800 upscalée en 1080 de large : netteté correcte, pas de
  détail inventé. ≥ 1200 px recommandé pour un hero plein cadre.
- Reflet/ombre = plausibles et subtils, pas un rendu physique.
- Rendu PIL frame par frame : ~1–3 min pour 16 s en 1080×1920 selon CPU.

## Démo

`exports/photo-demo/photo-boutique-demo-9x16.mp4` (16 s, 1080×1920, muette)
+ `planche-contact.jpg`. Tests : `python3 tests/test_shadowx_photo.py`.
