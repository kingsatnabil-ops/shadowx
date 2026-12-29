# Équipe visuel — critères chiffrés sketch darija / mélodrame 3D / action
25 déc. 2026. Lecture seule sur `shadowx_styles.py` (DEMOS+frame),
`shadowx_dessin_anime.py`, `shadowx_qc.py` (STYLE_SPECS/qc_style/
qc_cartoon), `shadowx_qc_visuel.py` (SEUILS). Aucun fichier partagé
modifié ; sorties préfixées `equipe-visuel-*`. Rien publié.

Mesures : frames réelles `frame(sid, idx, u=0.55, t=1.0/1.5)`
réduites 360×640 (même analyse que qc_visuel), MAD/% pixels changés
à +0,5 s, entropie, fond uni dominant, saturation, lapvar, luma,
dHash inter-scènes. Détail : `equipe-visuel-mesures.json`,
planche : `equipe-visuel-planche-3styles.jpg` (vérifiée à l'œil).

## État mesuré de l'intégration en cours (honnête)

| Style | Durée plan* | Scènes | Layouts déclarés | dHash min/méd. | MAD méd. | Changés % | Entropie méd. | Fond uni | Saturation | Luma |
|---|---|---|---|---|---|---|---|---|---|---|
| sketch-darija | 16,0 s (cible 12-25 ✓) | 3,15×4+3,4 | 5/5 | **1 / 3** | 3,46 | 4,6-5,5 | 3,72 | 25 % | 0,62 | 96 |
| melodrame-3d | 46,2 s plancher (45-65 ✓) | **7,6×5+8,2** | 6/6 | 6 / 19 | 2,41 | 3,0-3,9 | **2,75** | 34 % | 0,47 | **69-85** |
| action | 19,8 s (18-35 ✓) | 3,2×5+3,8 | 6/6 | **3 / 11** | 8,07 | 8,5-9,1 | 3,27 | 33 % | 0,48 | 97 |

*voix fictives 2,6 s/scène ; les voix réelles allongent (mélodrame :
phrases ~25 mots → scènes réelles >7,6 s).

Verdict : palettes/mouvement/netteté (lapvar 674-1464 >> seuil 100)
sont sains, MAIS la diversité de layouts est déclarative, pas
visuelle : mêmes positions/tailles de personnages à chaque scène.
Le QC plan passe (layouts 100 % distincts ≥60 %), le QC visuel
bloquerait : sketch 10/10 paires dHash ≤6 (« quasi identiques »),
action 5/15 ≤6, mélodrame scènes 7,6 s > `scene_dur_max` 6,0 s.
C'est exactement le défaut « très basique » déjà vécu : gabarit
répété sous des noms de layouts différents.

## Critères par style (cibles 1080×1920, zones sûres SAFE existantes :
bas 15 % = y>1632, droite 120 px = x>960, gauche ≥60, haut ≥120)

### 1. Sketch darija animal anthropomorphe — 12-25 s, 5 scènes
- Cadrage : plan large héros tête 30-38 % de la largeur (actuel
  Felfel 350 px = 32 % ✓), partenaire 22-28 % (Zina 260 = 24 % ✓) ;
  ligne des yeux y = 32-42 % H (actuel 36 % ✓) ; oreilles à ≥120 px
  du haut (actuel ~430 ✓).
- **Chute = vrai gros plan : tête ≥45 % largeur (≥485 px) ou zoom
  ≥1,4× vs plan large.** Actuel : 32 % identique → BLOQUER. Idem
  escalade : échelle ≥1,15× ou angle/position différents ; un layout
  nommé « zoom/gros-plan » sans changement d'échelle mesuré ≥15 %
  = défaut bloquant (nom mensonger).
- Alternance champ/contrechamp réelle : le locuteur occupe ≥55 %
  de la largeur utile ou passe au premier plan (échelle +20 %),
  l'autre réduit/flou ; pas deux personnages figés côte à côte
  5 scènes. dHash min entre scènes >10, médiane ≥14 (actuel 1/3 ✗).
- Mouvement : 3-8 % pixels changés/0,5 s, MAD 1,5-8 (actuel
  4,6-5,5 % ✓ mais = simple bobbing sinusoïdal) + geste par réplique
  (bras/oreilles/tête, amplitude ≥40 px) synchronisé au mot accentué.
- Bouche : lip-sync sur timings de mots (règle cartoon existante),
  ouverture ≥3 états ; indicateur locuteur (dot/échelle) sans
  chevaucher la caption. Actuel : bouche absente/statique, Zina sans
  bouche → BLOQUER.
- Palette : chaude domestique, saturation médiane 0,45-0,70
  (0,62 ✓), fond uni ≤40 % (25 % ✓), entropie ≥3,2 (3,72 ✓),
  luma 80-140 (96 ✓), accent partenaire ≠ héros (turquoise/violet ✓).
- Caption arabe : Noto Kufi + RAQM texte logique (déjà), 58 px,
  largeur mesurée 512-665 px, marges ≥138 px ✓ ; **mais « ! »
  rend un tofu □ visible sur accroche/escalade/chute → BLOQUER**
  (tester chaque glyphe : aucun .notdef ; sinon retirer le « ! »
  du texte écran arabe ou changer de police).
- Durées : scène 2,2-4,5 s, chute tenue ≥3,2 s après punchline,
  hook visuel (personnage + objet du gag) dès frame 1, pas de fondu noir.

### 2. Mélodrame 3D fruits/objets — 45-65 s, 6 actes, cliffhanger
- **Découper chaque acte en 2 plans de 3,5-4,5 s (12 plans)** :
  scène unique 7,6-8,2 s = bloqueur qc_visuel (>6,0 s) et ennui.
  Alterner plan large / gros plan émotion / insert objet
  (contrat, lettre, machine) ≥35 % largeur pour l'insert.
- Cadrage : fruit 26-34 % largeur en plan large (actuel 300 px =
  28 % ✓), gros plan révélation/cliffhanger ≥40 % ; hauteur perso
  35-45 % H (actuel ~37 % ✓) ; yeux ≥44 px (48 ✓) avec reflet.
- Contraste social MESURÉ : luma monde riche − monde pauvre ≥25
  et saturation +0,08 min. Actuel : 82,7 vs 69,0 = Δ13,7 ✗ →
  éclaircir le riche (colonnes/or) ou assombrir le pauvre.
- Palette : saturation 0,40-0,65 (0,47 ✓), entropie ≥3,0
  (2,75 ✗ : ajouter décor/plans, pas que dégradé+sol), fond uni
  ≤45 % (34 % ✓), luma médiane ≥80 (actuel 78, scènes pauvres 69 :
  limite basse, ne pas descendre sous 65).
- Mouvement : lent mais vivant 2-6 % changés/0,5 s (3,0-3,9 ✓),
  MAD 1-6 ; zoom lent 1,5-3 %/scène sur émotion ; larme/clignement/
  tremblement sur sacrifice/trahison (actuel : seule la bouche
  change selon l'acte, pas selon le locuteur → corriger).
- Pseudo-3D minimal : reflet (présent), ombre portée au sol,
  dégradé sur le corps, parallaxe fond/perso ≥8 px d'écart.
  Actuel : reflet seul, pas d'ombre → aspect plat « basique ».
- Cliffhanger : silhouette dans la zone sûre (actuel porte
  x760-1010 → dépasse x960, zone boutons TikTok ✗, et masque Sami),
  « ? » non masqué (actuel coupé par la colonne), tenue ≥2 s
  quasi figée (mouvement <1 %) avant fin, texte suite ≤732 px ✓.
- dHash : min >10 (actuel 6 : interdit≈sacrifice, même décor),
  médiane ≥14 (19 ✓).

### 3. Action kung-fu/karaté sûre — 18-35 s, 6 scènes
- Cadrage plein corps : hauteur héros 55-70 % H. Actuel ~790 px
  = 41 % ✗ (trop petit, bas d'image vide) ; visage ≥16 % largeur
  (210 px = 19 % ✓, ne pas descendre sous 170 px en plan large).
- Marges des extrémités : main/pied ≥60 px gauche, ≥120 px droite
  à TOUT instant. Actuel : bras robot jusqu'à x≈1035 ✗, main gauche
  Nour x≈40 en pose combat ✗ → recentrer/échelle.
- Mouvement : 6-15 % changés/0,5 s (8,5-9,1 ✓), MAD 4-20
  (8,1 ✓, loin du chaos 38), intensité déclarée ≥0,45 moyenne
  (0,72 ✓) ; coupes 1,8-3,2 s, combat en sous-plans 0,9-1,8 s
  (prévoir exception storyboard au `scene_dur_min` 1,8 qc_visuel).
- Chorégraphie sûre mesurable : distance main↔adversaire ≥40 px
  sauf blocage sur coussin/mousse visible ; aucun contact
  main-visage ; aucun rouge d'impact/sang/étoile de douleur
  (étoiles d'impact jaunes/blanches OK, flash ≤2 frames) ;
  adversaire = robot/coussin/objets, jamais un personnage qui
  souffre ; chute = glissade/assise comique, pas KO. Actuel :
  main touche le robot (menace/combat) → écarter ou ajouter coussin.
- Poses distinctes : écart bras/jambes différent ≥120 px entre
  scènes consécutives (poses actuelles OK sur le papier) MAIS
  cadrage/échelle aussi : poursuite = travelling (fond défile
  ≥150 px/s), obstacle = contre-plongée/zoom, victoire = plan
  large tenu. Actuel même cadre 6/6, dHash min 3/méd. 11 ✗.
- Palette : saturation 0,40-0,65 (0,48 ✓), entropie ≥3,0
  (3,27 ✓), fond uni ≤45 % (33 % ✓), luma 80-140 (97 ✓),
  gi blanc détaché du fond (contour ≥5 px, présent).
- SFX impact synchronisés ±80 ms sur le geste (déjà exigé QC),
  lignes de vitesse seulement en poursuite/combat (actuel : 6/6
  scènes, dilue l'effet).

## Défauts communs à bloquer (ajouts QC proposés, non appliqués)
1. **Zone morte basse** : personnages finissent ~y1250, caption
   y1500-1606, puis 314 px vides (16 % H) dans les 3 styles.
   Critère : contenu visuel jusqu'à ≥82 % H ou caption remontée
   (marge bas caption 340 px règle cartoon = y≈1520 max, déjà
   proche) → agrandir les personnages (voir hauteurs cibles)
   plutôt que déplacer la caption dans la zone boutons.
2. **dHash inter-scènes** dans qc_style/qc_visuel par style :
   min ≤6 = bloqueur (existant qc_visuel), médiane <14 = bloqueur
   pour ces 3 styles narratifs.
3. **Layout mensonger** : échelle personnage mesurée par scène
   déclarée dans le plan (`subject_scale`) ; « gros-plan/zoom »
   exige ratio ≥1,15 vs scène précédente.
4. **Tofu glyphes** : contrôle .notdef sur tout texte écran
   (arabe surtout) avant encode.
5. **Bouche/locuteur** : appliquer `qc_cartoon` à ces 3 styles
   (ils y échappent : aucun signal cartoon dans titre/tags) —
   mouth_sync word_timings, halo, caption ≥56 px (56/58 ✓ mais
   bloc sombre présent : dark_block=True à déclarer/assumer ou
   retirer le bloc), safe_box par personnage, transition
   0,12-0,35 s (déclarées 0,18-0,30 ✓).
6. **Titre haut-gauche** 44 px à y120 : à la limite margin_top
   120, risque sous l'UI TikTok ; descendre à y≥150 ou intégrer
   au hook. Une seule couche texte à la fois (titre+caption+DOJO
   = 3 textes simultanés en action → hiérarchie à déclarer).
7. Première frame pleine/lumineuse (luma frame1 ≥25 : ✓ partout),
   dernière frame tenue ≥0,35 s sans fondu noir (à vérifier sur
   les MP4 quand l'autre agent les rendra ; exports style-sketch/
   melodrame/action absents au moment de l'analyse).

## Limites honnêtes
Mesures sur frames générées en code à u=0,55 (pas les MP4 finaux,
pas encore rendus pour ces 3 styles) ; géométrie lue dans le code
frame() ; mouvement = bobbing/lignes de vitesse procéduraux, pas
d'animation de personnages articulés ; aucun test plateforme.
