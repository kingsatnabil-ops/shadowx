# ShadowX — Rythme/montage : sketch darija, mélodrame 3D, action (25 déc. 2026)

Lecture seule de `shadowx_styles.py` (702 l.), `shadowx_timeline.py` (463 l.),
`shadowx_content.py` (151 l.) + seuils `shadowx_qc.py`/`shadowx_audio_pro.py`.
Aucun code modifié, rien publié. Tests existants verts : styles 6/6 (unittest),
timeline + content OK en script direct (pytest absent de l'environnement).

## 1. État mesuré (code actuel)

| Style | Scènes | Plancher make_plan | Spec QC durée | BPM / beat / mesure | Motion | Fondu déclaré / rendu |
|---|---|---|---|---|---|---|
| sketch-darija | 5 | 14,6 s (4×2,8+3,4) ; 16,0 s voix 2,6 s | 12–25 s | 104 / 0,577 / 2,308 s | 0,42 | 0,20 / **0,25 codé en dur** |
| melodrame-3d | 6 | 46,2 s (5×7,6+8,2) | 45–65 s | 76 / 0,789 / 3,158 s | 0,32 | 0,30 / **0,25 codé en dur** |
| action | 6 | 19,8 s (5×3,2+3,8) ; 27,3 s voix 4 s | 18–35 s | 140 / 0,429 / 1,714 s | 0,72 | 0,18 / **0,25 codé en dur** |

Formule unique : `dur = max(scene_min, voix+0,55)`, finale `max(fin_min, dur)`.
Coupes = cumul voix, **jamais calées sur le beat** pour ces 3 styles
(`beat_sync` QC seulement pour clip-musical). SFX à `start+0,05`, voix à
`start+0,00`, caption pleine scène. Aucune démo exportée pour ces 3 styles
(`exports/style-*` = 6 anciens seulement).

### Défauts chiffrés à corriger (priorité)
1. **Storyboard vs mélodrame incompatibles** : `qc_storyboard` rejette toute
   scène > 6 s ; le mélodrame a un plancher de 7,6 s/scène → 6/6 scènes
   rejetées (vérifié). Plafond par style requis (voir RY-0).
2. **Chute sketch trop tôt** : scène chute 3,4 s, caption-punchline visible
   dès son début (+ fondu qui la révèle 0,25 s avant) → révélation à
   total−3,65 s, pas dans les 2 dernières secondes.
3. **Spec sketch 12 s inatteignable** : plancher 14,6 s. Baisser les minima
   (2,2/2,6 → plancher 11,4 s) ou relever la spec à 14,5–25 s.
4. **Fondu déclaré ≠ rendu** : `build_demo` blend uniforme 0,25 s avant chaque
   coupe, quel que soit `transition_dur` QC (0,18/0,20/0,30). Et catalogue
   timeline `TRANSITIONS` = 0,4–0,6 s, hors plafond QC 0,12–0,35 s.
5. **xfade mange la durée** : 6 clips × 3,2 s + 5 fondus 0,5 = 16,7 s au lieu
   de 19,2 (−2,5 s) ; `validate_timeline` tolère 0,51 s d'écart de start mais
   `cercle` dure 0,6 s. Coupe perçue = **milieu** du fondu : caler les beats
   sur `start − fondu/2`, pas sur `start`.
6. **Beats action** : croche à 140 BPM = 0,214 s < `min_sep=0,25` de
   `detect_beats` → croches indétectables, seuls les temps. Tolérances
   incohérentes : `snap_to_beats` 0,15 vs `snap_cuts` 0,16.
7. **Silences non bloquants** : si `scene_min` domine (voix courte), le trou
   voix→coupe peut dépasser 2 s (mélodrame) ; `verify` ne fait que rapporter
   les silences ≥1,5 s. `voice_end = total−0,55` est une hypothèse, pas mesuré.
8. **Action = 6 plans** si rendu tel quel : coupe toutes les 3,2–4,6 s, trop
   lent. Aucun QC de sous-plans/impacts ; seul plafond scène 6,5 s + motion
   moyenne ≥0,45.
9. **Caption mélodrame figée 7,6–9 s** (pleine scène, ≤90 car.) : utiliser
   `anim_karaoke`/segments ≤3,5 s déjà présents dans timeline.
10. `SpeedRamp` sans bornes (vitesse >0 seulement) ; `validate_timeline` sans
    durée totale, sans fondu < clip, sans alignement beat.

## 2. Structures temporelles proposées

### Sketch darija — nominal 16,0 s (12,5–22 s utile, 25 max avec gag ajouté)
| Temps | Rôle | Durée | Règle |
|---|---|---|---|
| 0,0–2,8 | accroche | 2,8 | image gag/question lisible ≤0,4 s, voix ≤0,15 s, pas de fondu d'entrée (couverture Shorts) |
| 2,8–5,8 | dialogue | 3,0 | champ/contrechamp, coupe franche 0–0,08 s, réplique 6–8 mots |
| 5,8–9,0 | escalade | 3,2 | 3–4 micro-plans 0,8 s, fondu 0,20 max, accélération |
| 9,0–11,8 | réaction | 2,8 | pause comique 0,30–0,45 s avant la réplique clé |
| 11,8–14,0 | fausse piste | 2,2 | setup de chute, caption SANS punchline |
| **14,0–16,0** | **chute** | **2,0** | révélation à total−2,0±0,3, mot-chute ≤+0,15, SFX ≤+0,05, zoom/freeze 0,5, hold jusqu'à total−0,2, boucle propre |
Beats 104 BPM : coupes dialogue sur demi-mesure (1,154 s) ±0,12 ; la chute
prime sur le beat (décaler la musique, pas la chute). Ratio dialogue mesuré
≥0,70, alternance locuteurs, gap inter-répliques 0,12–0,35 s.

### Mélodrame 3D — nominal 55 s (45–65)
| Temps | Rôle | Durée | Règle |
|---|---|---|---|
| 0–8,5 | interdit | 8,5 | hook émotionnel : question/enjeu posé ≤3,0 s |
| 8,5–17,5 | sacrifice | 9,0 | beat interne toutes 2,0–2,8 s (large/close/insert) |
| 17,5–26,0 | ascension | 8,5 | contraste riche/pauvre visible dès la 1re s |
| 26,0–35,5 | trahison | 9,5 | retournement ~60 % du total, coupe franche/glitch 0,12 |
| 35,5–45,0 | révélation | 9,5 | insert preuve (lettre/contrat) tenu ≥1,5 s |
| 45,0–55,0 | cliffhanger | 10,0 | silhouette/révélation à total−3,0±0,5, freeze 0,4–0,8, `trailer_hit` synchro ±0,05, carte « suite » dernière 0,8 s, AUCUNE résolution |
Scènes 7,6–10,5 s, voix 19–24 mots/scène (actuel 19–23 : OK, total ~52–59 s
à 140–160 mots/min), pauses dialogue 0,4–0,7 s, fondus 0,30–0,50 (exception
QC mélodrame à créer, timeline `fondu` 0,5 convient), coupes sur mesure
3,158 s ±0,18. Captions segmentées ≤3,5 s, ≤20 car./s.

### Action kung-fu/karaté sûr — nominal 24 s (18–35)
| Temps | Rôle | Durée | Plans |
|---|---|---|---|
| 0–3,6 | menace | 3,6 | 2 plans, robot/enjeu lisible ≤0,5 s |
| 3,6–7,8 | poursuite | 4,2 | 3 plans 1,2–1,6 s, travelling |
| 7,8–12,0 | obstacle | 4,2 | 3 plans, esquives mousse/roulade |
| 12,0–17,5 | combat | 5,5 | 5 plans 0,9–1,3 s, impact tous les 1–2 beats (0,43/0,86 s) |
| 17,5–20,5 | retournement | 3,0 | 2 plans, bouton/arrêt visible ≥1,0 s |
| 20,5–24,0 | victoire | 3,5 | 1 plan tenu, salut/respiration ≥1,2 s en fin |
Total 16 plans, ASL ~1,5 s (combat ≤1,3). SFX impact offset ≤0,04 s
(1 frame à 30 fps = 0,033), whoosh démarre 0,12 s avant le geste. Fondus
0,12–0,18 ou coupe franche. Speed-ramp combat : 1,0 → 0,6 à l'impact
(hold 0,25 s) → 1,4 en sortie ; dialogue jamais >1,1×. Sécurité : aucun
contact tête, distance visible, robot arrêté à l'écran, `no_gore` déjà QC.

## 3. Règles QC rythme bloquantes proposées (à brancher dans qc_style/qc_storyboard)
- **RY-0** Plafond scène par style dans `qc_storyboard` : sketch 6,0 /
  mélodrame 11,0 / action 6,5 s (remplace le 6 s universel).
- **RY-1** Hook : voix/scène 1 démarre ≤0,5 s, enjeu lisible ≤0,5 s (sketch/
  action) / ≤3,0 s (mélodrame) ; aucun fondu d'entrée depuis le noir.
- **RY-2** Sketch : `punchline_at ∈ [total−2,3 ; total−1,7]`, caption
  punchline absente avant `punchline_at−0,1`, silence pré-chute 0,25–0,45 s.
- **RY-3** Mélodrame : révélation cliffhanger ∈ [total−3,5 ; total−2,5],
  freeze final 0,4–0,8 s, scène ≤10,5 s, beat visuel interne ≤2,8 s.
- **RY-4** Action : ≥14 plans, plan combat ≤1,5 s, ASL ≤1,8 s, offset SFX
  impact ≤0,04 s, plan victoire final tenu ≥1,2 s.
- **RY-5** Beat : ≥70 % des coupes à ±0,12 s (sketch/action) / ±0,18 s
  (mélodrame) d'un beat/mesure, milieu de fondu comme point de coupe ;
  chute/cliffhanger/impact exemptés (priorité gag/émotion).
- **RY-6** Fondu rendu = fondu déclaré ±0,03 s ; bornes par style : sketch
  0–0,20, mélodrame 0,12–0,50, action 0–0,18 ; fondu < 25 % du clip le plus court.
- **RY-7** Trou voix→coupe suivant : 0,25–0,90 s (pause comique sketch
  jusqu'à 0,45 avant chute) ; silence ≥1,2 s = bloquant hors freeze déclaré.
- **RY-8** Captions : segment ≤3,5 s, ≤20 car./s, hook caption dès 0 s
  (déjà), punchline non spoilée (RY-2).
- **RY-9** Speed-ramp borné par style : sketch 0,9–1,1, mélodrame 0,85–1,15,
  action 0,5–2,0 hors dialogue (≤1,1) ; durée de sortie recalculée = plan.
- **RY-10** Durées : sketch plancher réel déclaré (14,6 actuel) cohérent avec
  spec ; total xfade (après recouvrements) dans la spec, pas la somme brute.

## 4. Tests à ajouter (`tests/test_shadowx_rythme.py`, proposition)
1. `make_plan` planchers : sketch 14,6 / mélodrame 46,2 / action 19,8 ;
   voix 4 s → sketch 22,75 (dans spec), voix 8 s → rejeté durée.
2. Storyboard mélodrame 7,6 s/scène accepté (RY-0), scène 11,5 s rejetée.
3. Sketch chute à total−3,4 rejetée (RY-2), à total−2,0 acceptée ;
   caption punchline anticipée rejetée.
4. Mélodrame sans freeze/reveal tardif rejeté ; action 6 plans rejetée,
   16 plans ASL 1,5 acceptée ; impact offset 0,10 s rejeté.
5. `xfade_chain` : total = somme − Σfondus ; coupe perçue = offset+fondu/2 ;
   `cercle` 0,6 sur clip 1,0 s rejeté (RY-6).
6. Beat : coupes sur grille 104/76/140 BPM acceptées, coupes décalées
   0,3 s rejetées sauf chute ; `detect_beats` action min_sep ≤0,20 si croches visées.
7. Trou voix 2,0 s rejeté (RY-7) ; speed-ramp 3,0× rejeté (RY-9).
8. Non-régression : 9 templates `qc_plan == []` inchangés, démos 6 styles OK.
