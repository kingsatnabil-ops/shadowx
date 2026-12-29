# ShadowX QC visuel sur frames + templates pro (25 déc. 2026)

## Pourquoi

La vidéo boutique v2 (`exports/metier-boutique-v2/…-v2.mp4`) passait le
QC plan mais a été jugée **« très basique »** par l'utilisateur : cartes
statiques sur fond crème uni, même gabarit répété, hook sans prix. Le QC
plan ne mesure que des déclarations. `shadowx_qc_visuel.py` mesure les
**pixels** et bloque la livraison sous le niveau pro.

## Calibration mesurée (frames réelles, 2 ips, 360×640)

Rapports complets : `exports/qc-visuel-calibration/rapports.{json,md}`.

| Vidéo | Score | Verdict | Mouvement (hors fin) | Fond uni médian | Entropie médiane | Saturation médiane | Colorfulness | Hash min | Netteté médiane |
|---|---|---|---|---|---|---|---|---|---|
| boutique v2 (« très basique ») | **49,7** | `basique_bloque` | 0/7 scènes | 90 % | 1,6 | 0,09 | 19 | 8/64 | 910 |
| café-lumière-v2 | **83,3** | `pro` | 75 % | 28 % | 3,4 | 0,75 | 55 | 13/64 | 360 |
| all-skills FR | **90,9** | `pro` | 100 % | 21 % | 4,2 | 0,52 | 49 | 10/64 | 503 |

Bloqueurs boutique v2 : mouvement absent (0/7), cartes plates
répétitives (fond uni 90 % + entropie 1,6 sans mouvement), hook sans
prix dans les 3 premières secondes, score < 70. Avertissements :
image pâle/délavée, deux scènes très semblables (hash 8/64).
La v2 est nette et lisible (texte 12/12) : c'est bien le niveau
« basique », pas un défaut technique, qui est détecté.

Faux positif corrigé pendant la calibration : café-lumière-v2 a un
micro-fondu de sortie sur les ~0,1 dernières secondes (netteté
360 → 25). La dernière frame complète est donc jugée à **−0,35 s**
(carte de fin tenue lisible) + contrôle « pas noire » sur la toute
dernière frame. Un fondu de sortie court reste accepté, un fondu au
noir ou une fin tronquée bloque.

## Score 0-100 et verdicts

Sous-scores : mouvement 22 · richesse visuelle 20 (entropie,
colorfulness, inverse du fond uni) · diversité 12 (hash perceptuel
dHash inter-scènes) · netteté/contraste 14 (variance laplacienne,
écart-type luminance) · couleur/grade 10 (cohérence saturation entre
scènes + saturation non pâle) · texte 12 (une couche, zones sûres,
hiérarchie, lisibilité) · structure 10 (durées, première/dernière
frame, hook prix).

- `pro` : score ≥ 70 **et** aucun bloqueur → livrable.
- `a_corriger` : 55 ≤ score < 70 ou bloqueur → non livrable.
- `basique_bloque` : score < 55 → non livrable.

## Bloqueurs (raisons lisibles FR dans le rapport)

- Mouvement : < 50 % des scènes hors fin en mouvement (diff
  inter-frames à 0,5 s : MAD < 0,35 et < 0,8 % de pixels changés =
  figé) ; ou mouvement chaotique (MAD médiane > 38).
- Cartes plates répétitives : fond uni dominant > 65 % **et** entropie
  < 2,2 (médianes) sans mouvement. Plat mais en mouvement = simple
  avertissement (un minimalisme luxe animé n'est pas bloqué).
- Deux scènes quasi identiques : distance dHash ≤ 6/64 (≤ 10 =
  avertissement).
- Netteté : variance laplacienne < 50 par scène ou médiane < 100.
- Luminance moyenne < 16 ou > 248 par scène ; contraste quasi nul
  (écart-type < 14).
- Saturation incohérente entre scènes : étendue > 0,50 ou écart-type
  > 0,20 (grade unique mesuré, pas seulement déclaré). Image pâle
  (saturation < 0,12 et colorfulness < 22) = avertissement + score.
- Durée de scène hors 1,8–6,0 s (cible 2–6 s, < 2 s = avertissement).
- Première frame quasi noire (luminance < 25 ou > 85 % de pixels
  noirs) : fondu noir interdit, couverture Shorts/Reels illisible.
- Dernière frame incomplète à −0,35 s ou finale noire.
- Texte : couches simultanées (réutilise `qc_text_layers`), marges
  déclarées hors zones sûres (bas 15 %, droite 120 px), `text_bbox`
  déclarée hors zone, contraste texte/fond estimé < 2,2:1 (couleur
  déclarée vs fond mesuré de la bande texte ; cible 4,5:1 en
  avertissement). Densité de bords élevée en zone interdite =
  avertissement seulement (le visuel peut y être, pas le texte).
- Commerce : aucun prix produit dans les 3 premières secondes.

Sans storyboard : scènes détectées par coupes (MAD > 18) ou fenêtres
3 s ; couches/zones déclarées/lisibilité sont signalées non
vérifiables (pénalité de score), jamais supposées bonnes.

## Auto-learn : retour « très basique » → 5 règles bloquantes

Enregistré le 25 déc. 2026 dans `data/learn-events.jsonl` (5 événements
`feedback`, source `user`, sévérité `high`, privés, anonymisés — le
retour décomposé en défauts mesurables, comme le retour ChatGPT).
`data/learned-rules.json` : **13 → 18 règles bloquantes**, les 13
existantes conservées à l'identique. Nouvelles règles (plans commerce,
défaut = pro) :

| Défaut | Check | Seuil |
|---|---|---|
| `too_basic_static` | `min_motion_ratio` | ≥ 50 % des scènes hors fin bougent, mouvement déclaré entre 1,2 % et 3 % |
| `weak_hook_no_price` | `hook_price_first_3s` | prix produit dès les 3 premières secondes |
| `repetitive_layout` | `visual_layout_diversity_min` | layouts distincts / scènes ≥ 0,5 |
| `flat_typo_hierarchy` | `typo_hierarchy_min_ratio` | ratio tailles ≥ 1,3 |
| `basic_visual_quality` | `qc_visuel_score_min` | score QC visuel attaché au plan ≥ 70 |

Fenêtre mouvement : le retour ChatGPT (« trop d'animation », zoom
≤ 3 %) et le retour utilisateur (« très basique », mouvement minimal)
se rejoignent en **1,2 % ≤ zoom/pan ≤ 3 %** par scène, fin QR statique
exemptée. Le plan historique v2 est bloqué par 3 des nouvelles règles
(mouvement 0 %, hook sans prix, layouts 12 % ; sa typo 54/72 passe
honnêtement). Le gabarit actuel `shadowx_boutique` porte le marqueur
explicite `niveau="legacy-v2"` : dette visible, pas de blocage avant
rendu, mais **livraison bloquée par le QC visuel frames** (49,7).
Tout plan commerce sans ce marqueur est jugé au niveau pro.

## Templates pro boutique FR/AR

`shadowx_templates_pro.py` (+ `templates_pro.json` sérialisé) :
`build_storyboard_pro(req)` → storyboard validé par `qc_plan` complet
(commerce + auto-learn pro), FR et AR, 29,4 s, 8 scènes :

1. **hook** 2,8 s produit plein cadre + prix, kenburns 2,8 %
2. **detail** 3,0 s preuve/gros plan, spec n°1, pan 2,4 %
3. **vues** 3,0 s coloris/porté, gabarit décalé, kenburns out 2,2 %
4. **benefice** 3,2 s bénéfice client, parallaxe 2,0 %
5. **fiche** 4,2 s ≥ 3 specs déclarées, pan 1,6 %
6. **prix** 3,2 s offre produit+prix en grand, kenburns 2,6 %
7. **infos** 4,6 s livraison/paiement/retours, pan 1,4 %
8. **fin** 5,4 s logo + marque + produit/prix + QR + URL, statique

Chaque scène déclare `layout` distinct, `motion`, `text_size`
(hiérarchie 54/84, ratio 1,56) ; plan `niveau="pro"`. Specs, prix,
infos et photos viennent de la demande (jamais inventés, slot photo
vide toujours bloqué par le QC commerce).

## Branchement intégrateur v3

```python
from shadowx_templates_pro import build_storyboard_pro
from shadowx_qc_visuel import assert_qc_visuel

sb = build_storyboard_pro(req)        # QC plan + commerce + appris pro
# ... rendu v3 : appliquer layout/motion par scène (kenburns/pan
# 1,2-3 %, fin QR statique), une seule couche texte, grade unique ...
report = assert_qc_visuel(video, sb)  # porte de livraison, score >= 70
plan["qc_visuel"] = {"score": report["score"]}  # règle apprise ensuite
```

CLI : `python3 shadowx_qc_visuel.py VIDEO [STORYBOARD.json] [--md]`
(sortie 0 si livrable, 1 sinon). Analyse ≈ 15 s pour une vidéo
1080×1920 de 15–30 s (décodage ffmpeg 2 ips) : acceptable en porte de
livraison, pas en boucle interactive.

## Limites honnêtes

- Le score garantit un plancher mesurable (mouvement, richesse,
  diversité, netteté, lisibilité), pas le goût : une vidéo peut passer
  à 75 et rester médiocre artistiquement. Il bloque le « basique »
  constaté, il ne certifie pas le « top » créatif.
- Seuils calibrés sur 3 vidéos réelles + synthétiques : à re-calibrer
  quand de vrais rendus pro v3 existeront (surtout richesse/platitude
  pour les marques minimalistes assumées).
- Zones sûres texte : bloquant sur métadonnées déclarées, heuristique
  de bords en avertissement seulement (pas d'OCR ; un texte brûlé non
  déclaré en bas d'image peut passer si ses bords sont peu denses).
- Lisibilité estimée par couleur déclarée vs fond médian de la bande
  texte : approximative sur fond photo chargé (le contour/ombre du
  texte n'est pas mesuré).
- Mouvement mesuré à 2 ips : un micro-mouvement < 0,5 s ou un
  kenburns < 1,2 % peut être lu « figé » — c'est voulu (plancher pro),
  mais un produit quasi statique assumé devra être compensé ailleurs
  (score) ou assoupli par `seuils=` explicite et tracé.
- Aucune vérification audio ici (loudnorm/synchro restent au QC plan
  et aux vérifications de rendu existantes).
