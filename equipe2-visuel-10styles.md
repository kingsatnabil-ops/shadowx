# Équipe ShadowX — VISUEL : 10 nouveaux styles (spec mesurable)
25 déc. 2026. Lecture seule : `STYLES.md` + `shadowx_styles.py`
(`DEMOS` : palette 3 RGB = dégradé haut→milieu + accent, scènes
(rôle, layout, tags, texte, voix, sfx), `scales/shots/cameras/motions`
par scène) + seuils `shadowx_qc_visuel.SEUILS` / `shadowx_qc.SAFE`.
Aucun code modifié, rien publié. Ce fichier = critères à brancher
dans `qc_style`/`qc_visuel` par l'intégrateur, pas une implémentation.

Styles ajoutés : horreur, romance, sport, voyage, cuisine,
éducation, news, gaming, animaux, motivation (total visé : 19).

## Socle commun bloquant (les 10 styles, 1080×1920)
Mesure : frame milieu de scène (u=0,55) réduite 360×640 comme
`qc_visuel` ; bbox sujet déclarée dans le plan (`subject_scale` +
bbox) ET re-mesurée sur la frame ; un critère « déclaré » seul ne passe pas.

1. **Zone sûre** : bbox sujet + texte intégralement dans
   x ∈ [60, 960], y ∈ [120, 1632] (bas 15 % et colonne boutons
   droite 120 px interdits). Densité de bords en zone interdite
   ≤0,035 (seuil existant) = avertissement, >0,07 = bloquant.
   Caption : baseline y ≤1540 (H−380 actuel), police ≥56 px,
   largeur mesurée ≤840 px, 1 seule couche texte à la fois
   (titre hook ≤1 s, jamais titre+caption+cartouche simultanés).
2. **dHash inter-scènes (64 bits, toutes paires)** : min >10
   (≤6 = quasi identique, seuil existant ; 7–10 = trop similaire
   pour un style narratif), médiane ≥14. Exception documentée
   par style ci-dessous uniquement (news/gaming : fond studio/HUD
   stable, voir seuils abaissés mais jamais ≤6).
3. **Layout mensonger interdit** : layouts distincts ≥60 % des
   scènes (existant) ET échelle sujet mesurée différente de ≥15 %
   entre deux scènes consécutives dès que le layout annonce
   « gros-plan/zoom/insert » (ratio `scales` ≥1,15, ≥1,35 pour le
   plan climax de chaque style : chute/révélation/but/plat final…).
   Même position+taille sous 2 noms de layouts = bloquant.
4. **Contraste** : ratio texte/fond (bande caption, médiane)
   ≥4,5 (bloquant <2,2 existant relevé à 4,5 pour les nouveaux
   styles) ; écart-type luminance par scène ≥14 (existant),
   cible par style ci-dessous ; contour/ombre caption obligatoires,
   pas de bloc sombre plein cadre.
5. **Richesse** : entropie médiane ≥3,0 (≥2,8 horreur/news),
   fond uni dominant médian ≤45 % (≤55 % news/gaming studio),
   lapvar médian ≥100, saturation médiane dans la fourchette du
   style, écart saturation inter-scènes ≤0,50 / σ ≤0,20 (grade unique).
6. **Première/dernière frame** : frame 1 pleine et lisible
   (luma ≥25, part sombre ≤85 % ; horreur : luma ≥18 mais sujet/
   accroche identifiable dès la frame 1, aucun fondu depuis le noir),
   dernière frame tenue ≥0,35 s, ratio luma fin/milieu ≥0,45,
   aucun fondu noir final.
7. **Mouvement** : MAD et % pixels changés à +0,5 s dans la
   fourchette du style ; médiane MAD <38 (anti-strobe existant) ;
   scène figée (MAD <0,35 et changés <0,8 %) interdite hors
   tenue finale/cliffhanger déclarée ≤2 s.
8. **Palette distincte** : ΔE2000 ≥20 entre l'accent du style et
   les 9 accents existants (rose clip, cyan pub, crème histoire,
   rouge manga, bleu ciel tutoriel, crème vlog, jaune sketch,
   or mélodrame, jaune action) et entre les 10 nouveaux accents ;
   palette déclarée = palette mesurée (teinte dominante ±25°).
9. **Tofu** : aucun glyphe .notdef dans tout texte écran
   (contrôle par police avant encode, leçon sketch « ! » arabe).
10. **Zone morte basse interdite** : contenu visuel utile jusqu'à
    y ≥1570 (≈82 % H) ou sujet agrandi en conséquence ; pas de
    bande vide >180 px entre bas du sujet et caption.

---

## 1. Horreur (`horreur`)
- **Palette** : haut (10,14,18) noir bleuté, milieu (22,38,42)
  pétrole sombre, accent (196,30,42) rouge sang **en accent
  seulement** (≤3 % des pixels, jamais fond ni éclaboussure).
- **Layouts (6)** : `couloir-profondeur`, `porte-entrouverte`,
  `silhouette-lointaine`, `insert-objet-qui-bouge`,
  `visage-torche`, `revelation-gros-plan`.
- **Échelle sujet** : menace lointaine 12–20 % largeur (silhouette,
  jamais plein cadre avant la révélation), héros 28–36 %,
  révélation ≥45 % largeur ou ratio ≥1,5× vs scène précédente ;
  `scales` type [1.0, 1.1, 0.7, 1.2, 1.3, 1.6].
- **Bloquants spécifiques** : luma médiane 28–70 (plancher 22/scène,
  jamais <16), contraste std ≥22 (clair-obscur réel, pas image
  juste sombre), saturation médiane 0,15–0,40, dHash min >10 /
  médiane ≥15, mouvement 1–5 % changés (lent) sauf sursaut
  ≤0,4 s à 8–15 % puis retour au calme ; source de lumière
  visible et unique par scène (torche/bougie/fenêtre), visage
  éclairé ≥60 % de sa surface en `visage-torche`.
- **Interdits** : gore/sang/corps, jumpscare plein écran sans
  montée (sursaut = échelle + lumière, pas visage monstrueux
  collé), noir total >0,5 s, strobe, enfant en danger, texte
  rouge sur noir (ratio <4,5), silhouette dans la colonne
  boutons (x>960) ou coupée par le bord.

## 2. Romance (`romance`)
- **Palette** : haut (58,32,52) prune doux, milieu (150,84,104)
  rose poudré, accent (255,214,170) pêche crème.
- **Layouts (6)** : `rencontre-large`, `regards-croises`,
  `detail-mains`, `promenade-deux`, `aveu-gros-plan`,
  `baiser-silhouette` (ou `etreinte-finale`).
- **Échelle sujet** : deux personnages 24–32 % largeur chacun en
  plan large, regards/aveu 38–48 % (un seul visage dominant),
  insert mains/objet ≥35 % largeur ; distance entre visages
  décroissante mesurée (rapprochement ≥10 % entre rencontre et aveu).
- **Bloquants spécifiques** : luma 85–150, saturation 0,35–0,60,
  contraste std 14–32 (doux mais pas délavé), dHash min >10 /
  médiane ≥14, mouvement 2–6 % changés, peau non cramée
  (pixels luma >245 ≤2 %), fond uni ≤40 %, bokeh/particules
  ≤15 % de surface (pas un voile qui mange le contraste caption).
- **Interdits** : filtre beauté qui efface les traits (lapvar
  visage <60), cœurs/particules couvrant visages ou caption,
  couple figé côte à côte 6 scènes (même défaut que sketch v1),
  rouge saturé type mélodrame/clip (ΔE accent), baiser explicite
  ou cadrage sexualisé, texte manuscrit illisible <56 px.

## 3. Sport (`sport`)
- **Palette** : haut (8,26,44) navy stade, milieu (16,84,72)
  vert terrain nuit, accent (178,242,60) lime électrique.
- **Layouts (6)** : `entree-stade`, `sprint-travelling`,
  `geste-technique`, `ralenti-impact`, `score-cartouche`,
  `victoire-bras-leves`.
- **Échelle sujet** : plein corps hauteur 55–72 % H en action,
  visage ≥14 % largeur en plan large, geste technique (pied/
  raquette/ballon) ≥30 % largeur en insert ; ballon/objet de jeu
  visible ≥4 % largeur dès qu'il est l'enjeu.
- **Bloquants spécifiques** : mouvement 6–16 % changés, MAD 4–22,
  dHash min >11 / médiane ≥16 (le plus diversifié des 10),
  saturation 0,40–0,70, luma 80–145, lignes de vitesse seulement
  en sprint/geste (≤2 scènes), cartouche score dans la zone sûre
  (x≤960, y≥150) et ≤18 % de surface, extrémités (main/pied/
  raquette) ≥60 px gauche / ≥120 px droite à tout instant.
- **Interdits** : logo/maillot de club réel, numéro de joueur
  identifiable copié, chute/blessure, ralenti >2 s sans
  progression, score qui change sans action montrée, sujet
  coupé aux pieds en plein corps, fond stade générique identique
  6 scènes (dHash le détecte).

## 4. Voyage (`voyage`)
- **Palette** : haut (26,84,128) bleu ciel profond, milieu
  (64,164,180) lagon, accent (255,170,64) sable doré.
- **Layouts (6)** : `panorama-ouverture`, `rue-immersion`,
  `monument-contre-plongee`, `detail-artisanat`,
  `point-de-vue-personnage`, `coucher-soleil-final`.
- **Échelle sujet** : paysage dominant autorisé : personnage
  14–24 % largeur en panorama **à condition** que le lieu
  identifiable occupe ≥50 % largeur ; monument ≥45 % hauteur ;
  détail (plat/objet/artisan) ≥40 % largeur ; personnage ≥30 %
  en immersion/point de vue.
- **Bloquants spécifiques** : horizon entre 28 % et 62 % H
  (jamais au centre ±3 % sur >2 scènes), luma 95–165,
  saturation 0,40–0,68, entropie ≥3,4 (le plus riche),
  fond uni ≤35 %, dHash min >12 / médiane ≥18 (chaque lieu doit
  visuellement différer), mouvement 3–9 % (travelling/panoramique
  fond ≥80 px/s en immersion), ciel ≤45 % de surface (pas de
  carte postale vide).
- **Interdits** : lieu générique non identifiable présenté comme
  une ville nommée, drapeau/logo touristique copié, foule de
  dos sans point focal, carte/itinéraire illisible (<44 px),
  personnage minuscule <10 % sans lieu dominant, saturation
  HDR criarde >0,75.

## 5. Cuisine (`cuisine`)
- **Palette** : haut (46,30,22) brun four, milieu (122,72,44)
  terracotta, accent (255,196,86) beurre doré ; vert herbes
  (86,160,84) en accent secondaire aliments uniquement.
- **Layouts (6)** : `plat-hero`, `ingredients-flatlay`,
  `mains-preparation`, `cuisson-gros-plan`, `dressage`,
  `degustation-reaction`.
- **Échelle sujet** : plat 55–75 % largeur en hero/final,
  ingrédient vedette ≥30 % en flat-lay, mains+ustensile 35–50 %
  en préparation, surface de cuisson (bulles/vapeur) ≥40 % en
  gros plan ; hauteur plat ≤45 % H (laisser la caption respirer).
- **Bloquants spécifiques** : luma 90–155, saturation 0,42–0,68
  (appétissant, pas fluo), contraste std ≥20, dHash min >10 /
  médiane ≥15, mouvement 2–7 % (vapeur/bulles/geste), vapeur
  visible mais ≤12 % surface et jamais sur la caption,
  couleurs aliments plausibles (teinte dominante du plat à
  ±30° de la teinte déclarée : pas de poulet bleu), netteté
  plat lapvar ≥140 (le plus net des 10).
- **Interdits** : mains qui masquent >40 % du plat, ustensile
  coupé par la zone boutons, éclaboussure/liquide hors cadre
  présenté comme « propre », quantités/temps illisibles ou
  absents quand le texte les annonce, plat final différent du
  plat hero (même assiette/composition requise, dHash hero↔final
  ≤18 mais échelle/angle différents ≥15 %), cru présenté comme cuit.

## 6. Éducation (`education`)
- **Palette** : haut (24,32,72) indigo tableau nuit, milieu
  (44,72,128) bleu ardoise, accent (255,214,64) jaune craie.
- **Layouts (6)** : `question-accroche`, `schema-construction`,
  `exemple-anime`, `piege-a-eviter`, `recap-3-points`,
  `defi-final`.
- **Échelle sujet** : schéma/diagramme 50–80 % largeur utile,
  présentateur/personnage 20–30 % (jamais >40 % : le savoir est
  le sujet), élément clé surligné ≥18 % largeur au moment où il
  est nommé, ≤5 éléments visuels nouveaux par scène.
- **Bloquants spécifiques** : contraste texte tableau ≥7,0
  (le plus strict), texte schéma ≥44 px, caption ≥56 px,
  luma 70–140, saturation 0,30–0,55, dHash min >10 / médiane ≥14,
  mouvement 1,5–6 % (construction progressive mesurée : surface
  d'encre du schéma croissante entre scènes de construction),
  surlignage synchronisé au mot (±0,3 s), fond uni ≤50 %
  (tableau assumé) mais entropie ≥2,9.
- **Interdits** : mur de texte (>28 mots écran/scène), schéma
  complet affiché d'un coup puis lu, flèches/étiquettes croisées
  illisibles, réponse révélée avant la question (spoiler visuel),
  personnage qui masque le schéma, formules fausses ou unités
  absentes quand un chiffre est affiché.

## 7. News (`news`)
- **Palette** : haut (16,24,40) bleu nuit studio, milieu
  (232,236,242) blanc cassé plateau, accent (214,32,44) rouge
  alerte **en bandeau seulement** (≤8 % surface).
- **Layouts (6)** : `presentateur-ouverture`, `image-illustration`,
  `carte-ou-chiffre`, `temoignage-cadre`, `recap-3-faits`,
  `cloture-presentateur`.
- **Échelle sujet** : présentateur buste hauteur 48–62 % H,
  visage 26–36 % largeur, yeux y = 30–40 % H ; illustration/
  carte ≥55 % largeur quand elle porte l'info ; bandeau bas
  (lower-third) hauteur ≤11 % H, entièrement au-dessus de
  y=1632 (jamais dans les 15 % bas plateforme).
- **Bloquants spécifiques** : luma 100–170 (le plus clair),
  saturation 0,18–0,42 (sobre), contraste texte bandeau ≥7,0,
  dHash min >8 / médiane ≥12 (fond studio stable toléré, jamais
  ≤6), fond uni ≤55 %, entropie ≥2,8, mouvement 1–4 % hors
  illustration (présentateur vivant : bouche/yeux, pas statue),
  source/date affichée ≥36 px dès qu'un chiffre est affirmé,
  ticker défilant interdit dans la zone basse (voir interdits).
- **Interdits** : logo/chaîne réelle ou imitation de JT existant,
  bandeau « URGENT/BREAKING » sans fait daté, image d'archive
  présentée comme du jour, carte sans échelle/nord quand elle
  localise, présentateur coupé par le bandeau, chiffre à
  l'écran ≠ chiffre dit (contrôle texte/voix), fond vert non
  détouré visible.

## 8. Gaming (`gaming`)
- **Palette** : haut (12,14,26) noir console, milieu (34,44,84)
  bleu nuit écran, accent (64,255,170) vert néon ; magenta
  (255,64,200) secondaire ≤5 % surface.
- **Layouts (6)** : `ecran-plein-action`, `facecam-coin`,
  `hud-explique`, `boss-ou-niveau-cle`, `reaction-joueur`,
  `victoire-ecran-score`.
- **Échelle sujet** : écran de jeu 70–92 % largeur en plein
  action, facecam 22–32 % largeur (coin haut-gauche ou
  haut-droit **hors** colonne boutons : bord droit x≤960),
  élément HUD expliqué ≥20 % largeur en insert, visage réaction
  ≥38 % largeur.
- **Bloquants spécifiques** : luma 45–115, saturation 0,45–0,75,
  contraste std ≥24, dHash min >8 / médiane ≥13 (HUD stable
  toléré, jamais ≤6), fond uni ≤55 %, mouvement 5–15 % changés
  en action, **anti-strobe dur** : variation luma frame à frame
  >60 sur >10 % surface = bloquant, ≤3 flashs/s, aucun motif
  clignotant rouge saturé ; HUD/score lisible ≥36 px, aucun
  élément de jeu utile dans x>960 ou y>1632.
- **Interdits** : gameplay copié d'un jeu réel identifiable
  (personnages/UI/logo), facecam qui masque l'action ou la
  caption, réaction surjouée figée >1,5 s, écran de défaite
  présenté comme victoire (score incohérent), texte de chat
  illisible/défilant dans la zone basse, néon qui sature la
  caption (ratio <4,5).

## 9. Animaux (`animaux`)
- **Palette** : haut (34,64,44) vert forêt, milieu (96,140,72)
  prairie, accent (255,176,66) ocre soleil.
- **Layouts (6)** : `animal-ouverture`, `comportement-large`,
  `museau-gros-plan`, `interaction-deux-animaux`,
  `detail-patte-ou-plume`, `repos-final`.
- **Échelle sujet** : animal 38–58 % largeur en comportement,
  museau/yeux ≥42 % en gros plan, œil ≥6 % largeur dès qu'il
  est le point focal, second animal 24–38 % (hiérarchie nette),
  hauteur animal 35–55 % H.
- **Bloquants spécifiques** : luma 85–150, saturation 0,38–0,62,
  entropie ≥3,3, fond uni ≤38 %, dHash min >11 / médiane ≥16,
  mouvement 3–10 % changés, netteté pelage/plume lapvar ≥130,
  regard/oreilles lisibles (pas de visage dans l'ombre :
  luma visage ≥60 % de la luma médiane scène), sol/habitat
  visible ≥20 % surface (pas d'animal flottant sur dégradé).
- **Interdits** : anthropomorphisme incohérent (bouche humaine,
  vêtements non déclarés en sketch), animal en détresse/
  chasse sanglante, espèce présentée sous un faux nom à
  l'écran, pattes/queue coupées par la zone sûre en plan large,
  fond zoo/cage présenté comme nature sauvage, humain dominant
  > animal en surface.

## 10. Motivation (`motivation`)
- **Palette** : haut (20,22,34) anthracite aube, milieu
  (120,72,52) cuivre levant, accent (255,190,84) or sunrise.
- **Layouts (6)** : `aube-accroche`, `effort-en-cours`,
  `obstacle-face`, `phrase-cle-plein-cadre`, `sommet-vue`,
  `appel-action-final`.
- **Échelle sujet** : personnage 26–42 % largeur en effort,
  silhouette sommet 16–28 % **avec** paysage dominant ≥55 %
  (exception type voyage), phrase clé texte 60–84 % largeur
  utile en plein cadre, obstacle ≥35 % largeur quand il est nommé.
- **Bloquants spécifiques** : progression lumineuse mesurée
  (luma médiane dernière scène − première ≥+25 : l'aube avance),
  luma globale 55–145, saturation 0,35–0,60, contraste phrase
  clé ≥7,0 et ≥64 px, dHash min >10 / médiane ≥15, mouvement
  2–8 %, fond uni ≤42 %, une seule phrase clé plein cadre
  (pas un diaporama de citations : ≤2 scènes texte-dominant).
- **Interdits** : citation attribuée à un auteur réel sans
  source, promesse de gain/réussite chiffrée à l'écran,
  avant/après corporel ou financier, personnage générique de
  dos identique 6 scènes, soleil/lens-flare qui crame la caption,
  texte clé dans la zone basse ou <64 px, fin sur écran noir.

---

## Récapitulatif chiffré (seuils par style)
| Style | Luma méd. | Saturation | dHash min/méd. | Mouv. % changés | Contraste texte | Échelle climax |
|---|---|---|---|---|---|---|
| horreur | 28–70 | 0,15–0,40 | >10 / ≥15 | 1–5 (sursaut 8–15) | ≥4,5 | ≥45 % larg. (≥1,5×) |
| romance | 85–150 | 0,35–0,60 | >10 / ≥14 | 2–6 | ≥4,5 | 38–48 % larg. |
| sport | 80–145 | 0,40–0,70 | >11 / ≥16 | 6–16 | ≥4,5 | geste ≥30 % larg. |
| voyage | 95–165 | 0,40–0,68 | >12 / ≥18 | 3–9 | ≥4,5 | lieu ≥50 % larg. |
| cuisine | 90–155 | 0,42–0,68 | >10 / ≥15 | 2–7 | ≥4,5 | plat 55–75 % larg. |
| éducation | 70–140 | 0,30–0,55 | >10 / ≥14 | 1,5–6 | ≥7,0 tableau | schéma 50–80 % |
| news | 100–170 | 0,18–0,42 | >8 / ≥12 | 1–4 | ≥7,0 bandeau | visage 26–36 % |
| gaming | 45–115 | 0,45–0,75 | >8 / ≥13 | 5–15 | ≥4,5 | écran 70–92 % |
| animaux | 85–150 | 0,38–0,62 | >11 / ≥16 | 3–10 | ≥4,5 | museau ≥42 % |
| motivation | 55–145 (+25 fin) | 0,35–0,60 | >10 / ≥15 | 2–8 | ≥7,0 phrase clé | phrase 60–84 % |

## Branchement proposé (sans toucher au code ici)
- Chaque style entre dans `DEMOS` au format existant : palette
  3 RGB ci-dessus, 6 scènes (rôle, layout, tags, texte, voix, sfx),
  `scales/shots/cameras/motions` par scène ; layouts nommés
  ci-dessus = uniques sur les 19 styles (contrôle d'unicité).
- `qc_style` : ajouter par style les fourchettes du tableau +
  échelle climax + interdits textuels (logos réels, gore,
  citation non sourcée, breaking sans date…) en lexiques bloquants,
  sur le modèle action (gore) / sketch (insultes).
- `qc_visuel` : seuils par style en surcharge de `SEUILS`
  (dHash médiane, luma, saturation, fond uni, entropie) +
  bbox sujet/zone sûre + ratio contraste relevé ; anti-strobe
  gaming/horreur = nouveau contrôle frame à frame.
- Auto-learn : 10 checks `style_<id>` bloquants, comme les 9
  existants (sévérité high si sécurité : strobe, gore, breaking).

## Limites honnêtes
Spec sur papier, aucune démo rendue ni mesure réelle pour ces
10 styles ; fourchettes calibrées sur les mesures des 9 styles
existants (dHash démos 11–18 min / 23–28 médiane, saturation
0,47–0,62, luma 69–97) et les seuils `qc_visuel` en vigueur.
À valider par démos + planches relues avant de figer les seuils
dans le QC, comme fait pour sketch/mélodrame/action.
