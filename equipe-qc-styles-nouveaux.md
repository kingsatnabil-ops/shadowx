# ShadowX — QC/auto-learn des 3 nouveaux styles (agent QC, 25 déc. 2026)

Lecture seule du code de l'autre agent + propositions. Aucun fichier
existant modifié, rien publié. Fichiers livrés (préfixe `equipe-qc-`) :
ce rapport + `equipe-qc-test_styles_proposals.py` (18 tests proposés).

## État mesuré à l'analyse (15:46 UTC, intégration déjà en cours)

- `shadowx_qc.py` 865 l. : 9 styles dans `STYLE_SPECS`, `qc_style()`
  branché dans `qc_plan()` ; `shadowx_learn.py` 699 l. : 9 checks
  `style_*` en liste blanche.
- Règles bloquantes apprises : **41** (pas 38 : +3 styles), 45
  événements, les 3 règles `style_sketch_darija / style_melodrame_3d /
  style_action` à `evidence_count=1` (ordre manuel, pas un échec vécu).
- Démos conformes : sketch 16,0 s / 5 scènes, mélodrame 46,2 s / 6,
  action 19,8 s / 6 ; `qc_plan == []` pour les 3.
- Tests existants : `tests/run_all.py` = **179/180** (168 s ; l'échec
  n'est pas dans styles/qc/learn : 6/6, 5/5, 6/6 verts).
- Tests proposés ici : 18, dont **13 échecs + 1 erreur sur le code
  actuel** — ce sont les échappatoires ci-dessous, à faire passer.

## Verdict

La structure déclarée est bonne (rôles, durées 12-25 / 45-65 / 18-35 s,
ambiance dédiée, originalité/IA déclarées). Le trou : **presque tout
est déclaré, presque rien n'est mesuré**, et la détection
anti-échappatoire ne tient que si le titre dit le style. 16 sondes
d'échappatoire sur 16 passent aujourd'hui.

## Échappatoires mesurées (à fermer, par gravité)

1. **Renommage** : titre/genre neutres + bloc `style` supprimé →
   `detect_style = None`, 0 erreur QC, 0 erreur apprise, pour les
   3 styles. La séquence de rôles (unique par style) n'est pas utilisée
   comme signature.
2. **Style déclaré contradictoire** : sketch déclaré `vlog`,
   mélodrame/action déclarés `histoire-courte` → le QC du style réel
   ne tourne pas (1 erreur de l'autre style seulement). `detect_style`
   rend le déclaré sans comparer au contenu.
3. **Signaux trop étroits** : 10/10 titres seuls non détectés —
   « Darija drôle », « Sketch animaux qui parlent », « Fruits qui
   parlent », « Telenovela fruits », « Kung-fu au dojo », « Karaté
   combat », « Arts martiaux », « Mélodrame fruits »… `kung-fu` et
   `karaté` ne sont même pas des signaux action. Aucune normalisation
   accents/tirets, texte des scènes jamais scanné.
4. **Seuils déclarés** : voix vides + `dialogue_ratio=0,99` → OK
   (sketch + mélodrame) ; voix 100 % françaises + `language=darija`
   → OK ; aucun `sfx` par scène + `sfx_per_scene_min=1` → OK (3/3) ;
   `characters=["",""]`, `["x","x"]`, `"ab"` → OK ; layouts renommés
   `plan-0..5` → diversité 100 % ; action 5 scènes à 0,15 + 1 à 2,0
   → moyenne 0,46 ≥ 0,45 OK (compensation).
5. **Contenu non scanné** : insulte darija en arabe (« نتا حمار ») OK
   (`OFFENSIVE_RE` FR seulement) ; gore en voix action (« casse le
   bras, sang partout, il le tue ») OK si `no_gore=True` ; hook
   mélodrame générique « la suite bientôt !! » (18 car. ≥ 8) OK ;
   arts martiaux absents des scènes mais déclarés → OK.
6. **Crash au lieu de rejet** : `dialogue_ratio="abc"` et
   `scene.dur="x"` → `ValueError` non rattrapée (le QC doit rendre
   une erreur, pas planter le pipeline).
7. **Fail-open** : `qc_plan(plan, learned_rules=[])` désactive
   l'auto-learn (paramètre public) ; `load_rules()` rend `[]` si le
   JSON est corrompu (41 règles disparaissent en silence) ;
   `ImportError` de `shadowx_learn` avalée dans `qc_plan`.
8. **Auto-learn aveugle aux styles** : `record_qc()` ne mappe aucune
   erreur `style …` → `qc_other` sévérité medium, jamais promue. Les
   3 règles styles ne viennent que d'événements manuels high.
   Et quand elle s'applique, la règle apprise **duplique** l'erreur
   QC (1 défaut action = 2 erreurs identiques).

## Checks bloquants proposés — communs (mesuré, pas déclaré)

| Check | Seuil |
|---|---|
| Détection | signature rôles exacte OU ambiance OU signal fort = style imposé ; déclaré ≠ détecté = erreur `conflit de style` ; normalisation NFKD sans accents, `-`/`_`→espace ; scan titre+genre+tags+texte/voix des scènes ; signaux forts : `darija, ar-ma, kung fu, karate, arts martiaux, melodrame, telenovela, fruits qui parlent, animaux qui parlent` ; faibles (≥2 requis) : `sketch, skit, dojo, combat, cliffhanger, fruit, anthropomorphe` |
| Types | helper `_num()` : non-numérique/booléen = erreur QC, jamais d'exception ; `characters` = liste de noms distincts ≥3 car. |
| SFX | `scene.sfx` non vide **chaque** scène (pas le champ déclaré) |
| Layouts | diversité sur signature `(layout, frozenset(visual_tags))` ≥60 % (sketch ≥80 %) |
| Motion | intensité plafonnée à 1,0 dans la moyenne ; médiane + min par scène (par style ci-dessous) |
| Hook/transition | `hook_at_s == scenes[0].start ≤0,5` ; transition par scène dans la plage du style |
| Musique | BPM de l'ambiance dans la plage du style (sketch 95-115, mélodrame 65-90, action 130-150 ; démos 104/76/140) |
| IA déclarée | champ `disclosure` présent en dernière scène ou métadonnées, pas seulement le booléen |

## Par style

### Sketch darija (démo : voix 34-52 car./scène, 100 % lettres arabes)
- Durée 12-25 s (bornes testées 11,9/12/25/25,1), 5-7 scènes,
  scène 1,8-5,0 s, chute dernière ≥2,5 s.
- **Langue mesurée** : lettres arabes ≥70 % des lettres de la voix
  (démo 100 %), ou darija latine avec ≥3 marqueurs d'une liste fermée
  (`daba, chnou, wakha, safi, bezzaf, bghit, 3lach…`) ; captions ≥50 %.
- Dialogues mesurés : champ `speaker` par scène, ≥2 locuteurs,
  chacun ≥1 réplique, ≥3 changements de locuteur, aucun >70 % des
  mots, scènes parlées ≥70 % ; densité voix 8-18 car./s (démo
  10,8-16,5).
- Lieu unique mesuré : 1 seul tag lieu sur toutes les scènes ; chaque
  personnage dans les `visual_tags` de ≥2 scènes.
- Chute : locuteur chute ≠ locuteur réaction, SFX chute ∈
  {win, pop_hi, record_scratch}, texte chute ≠ texte réaction.
- Lexique bloquant darija/arabe (insultes + moquerie religieuse),
  liste fermée versionnée ; `respectful_humour` ne suffit pas.
- Motion ≥0,25/scène (démo 0,42).

### Mélodrame 3D (démo : 19-23 mots/scène, 2,5-3,0 mots/s)
- Durée 45-65 s (44,9/45/65/65,1 testés), 6-8 scènes, scène 5-11 s,
  cliffhanger 6-10 s ; chaque rôle **exactement une fois**, dans
  l'ordre (la sous-séquence actuelle autorise doublons/extras).
- Voix mesurée : ≥14 mots/scène, densité 2,2-3,4 mots/s, dialogues
  ≥50 % des scènes parlées, narrateur ≤40 % des mots, ≥2 locuteurs.
- Contraste social mesuré : les 2 pôles (tags `riche/luxe` et
  `pauvre/simple` ou paire déclarée) présents chacun dans ≥2 scènes ;
  espèce de chaque personnage taguée dans ≥3 scènes ; signature
  d'apparence (couleur/accessoire) constante ≥80 % des scènes.
- Cliffhanger réel : hook ≥20 car. **contenant un nom de personnage**
  (démo : « …le nom de Lina ») ; marqueur suspense (`?`, « suite »,
  « prochain épisode ») ; fin heureuse résolue interdite (lexique
  « tout est réglé », « ils vécurent »…).
- Émotions : champ `emotion` par scène, ≥4 distinctes, jamais la
  même 3 scènes de suite. Motion 0,15-0,60/scène (au-delà = dérive
  action), transition 0,25-0,50 s (plage style, remplace le 0,35
  global).

### Action kung-fu/karaté (démo : motion 0,72, 10-12 mots/scène)
- Durée 18-35 s (17,9/18/35/35,1 testés), 6-9 scènes, scène
  2,0-5,0 s (resserrer le 6,5 actuel), scène combat ≤4,5 s,
  médiane des scènes ≤4,0 s.
- Motion : min ≥0,35/scène (menace/victoire ≥0,25), médiane ≥0,45,
  moyenne plafonnée ≥0,50 — tue le cas 5×0,15+2,0.
- Arts martiaux **dans les scènes** : `kung-fu` et `karaté` chacun
  dans ≥1 scène (voix/texte/tag), ≥3 techniques distinctes taguées
  (blocage, parade, esquive, roulade…), adversaire tagué ≥3 scènes.
- Sécurité mesurée : lexique gore/blessure grave bloquant même si
  `no_gore=True` ; tags armes interdits ; impacts 2-6 au total, SFX
  d'impact ∈ {punch, whoosh_fast, thump} avec `sfx_offset_s`
  |offset| ≤0,08 s sur les scènes d'impact.
- Caméra par scène : ≥3 mouvements distincts, ≤1 scène statique.
- Objectif/enjeu ≥12 car. ; nom du héros dans ≥2 scènes ; mot-clé de
  l'objectif repris en victoire. Densité voix ≤3,8 mots/s.

## Auto-learn proposé
- `record_qc()` : parser le préfixe `style <id>` → defect
  `style_<id>_structure` ; sous-codes par famille (`_language`,
  `_gore`, `_cliffhanger`, `_safety`) pour ne pas conflater
  l'évidence. Sévérité : sécurité/langue/originalité = high
  (1 occurrence), structure = medium (2).
- Dédupliquer erreurs QC et apprises identiques (garder le tag
  `appris[…]`), sinon les compteurs d'erreurs gonflent ×2.
- Fermer le fail-open : `learned_rules=[]` réservé aux tests (nom
  `_learned_rules_for_tests` ou garde d'environnement), `load_rules`
  corrompu = erreur bloquante explicite, `ImportError` non avalée.
- Étiqueter les 3 règles styles `source=ordre-utilisateur` tant que
  `evidence_count=1` sans échec vécu : permanence assumée, pas
  « appris » au sens empirique.

## Risques
- **Faux positifs détection** : « sketch » dans un tutoriel dessin,
  « combat » dans une histoire — d'où signaux faibles ≥2 et conflit
  déclaré/détecté en erreur explicite plutôt qu'écrasement silencieux.
- **Lexiques** (insultes darija, gore) : listes fermées à relire par
  un locuteur darija ; un lexique incomplet donne une fausse
  assurance — le présenter comme filet, pas comme preuve.
- **Originalité non prouvable par QC** : `copied_content=False` reste
  déclaratif ; exiger un champ provenance (source des personnages/
  intrigue) et bloquer les noms de franchises connues, sans prétendre
  détecter une copie d'intrigue.
- **Conflits de seuils globaux** : fin ≥3 s (QC général) vs sketch
  12 s/5 scènes (reste 2,25 s/scène moyenne, faisable mais serré) ;
  transition globale ≤0,35 vs mélodrame proposé 0,50 — plages par
  style à faire primer explicitement.
- **Dérive des chiffres** : l'autre agent intègre en parallèle
  (41 règles à 15:46, STYLES.md dit encore 38/6 styles) — revérifier
  compteurs et `detect_style` avant d'appliquer ces propositions.
