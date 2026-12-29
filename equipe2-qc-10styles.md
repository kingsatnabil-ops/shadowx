# ShadowX — QC/auto-learn des 10 styles ajoutés (équipe 2, 25 déc. 2026)

Lecture seule, aucun code modifié, rien publié. Seul fichier produit :
ce rapport. Styles : horreur, romance, sport, voyage, cuisine,
éducation, news, gaming, animaux, motivation.

## État mesuré avant ajout

- `shadowx_qc.py` 1 287 l. : 9 styles dans `STYLE_SPECS`,
  `detect_style` anti-échappatoire (signature de rôles, signaux forts
  normalisés NFKD sur titre+métadonnées+texte/voix/tags des scènes,
  ≥2 signaux faibles, conflit déclaré≠détecté bloquant), `qc_style`
  mesuré (SFX réel/scène, diversité layout+tags+échelle ≥60 %,
  mouvement plafonné à 1,0, types invalides rejetés sans crash).
- Auto-learn : **41 règles bloquantes**, dont 9 `style_*_structure`
  (évidence 1, ordre utilisateur). `record_qc` mappe les erreurs
  `style <id>` en sous-codes gore/language/cliffhanger/originality/
  safety (high) ou structure (medium).
- Sonde du jour : 10/10 titres types des nouveaux styles
  (« Histoire horreur maison hantée », « Recette cuisine tajine »,
  « Gaming gameplay jeu vidéo »…) → `detect_style = None`, 0 erreur.
  Sans ajout, ces contenus échappent à tout QC de style.

## Règles communes proposées (les 10)

1. **Détection** : même mécanique que l'existant — signature de rôles
   **exacte** (pas sous-séquence : les 6 premiers styles l'autorisent,
   ne pas reproduire ce trou), 1 signal fort OU ≥2 signaux faibles
   **distincts et non chevauchants** (éviter le double comptage type
   `fruit`+`fruits` du mélodrame), conflit déclaré≠détecté bloquant.
2. **Trois trous actuels à fermer pour les 10** (et rétroactivement) :
   `subject_tags` et `scene.visual` ne sont pas scannés par
   `_style_candidates` ; le lexique de `qc_style` ne scanne que
   texte+voix (un gore en `visual_tags` passe) ; `music_ambiance`
   égale à un style n'est pas un signal. Scan proposé partout :
   titre + métadonnées + `subject_tags` + texte/voix/`visual`/
   `visual_tags`/`layout` des scènes, normalisé NFKD.
3. **Signaux courts en frontière de mot** : la recherche par
   sous-chaîne actuelle ferait matcher `sport` dans « transport »,
   `chat` dans « achat », `vol` dans « volant », `but` dans « début ».
   Tout signal ≤5 lettres exige `\b…\b` après normalisation.
4. **Collisions avec les 9 existants — priorité déterministe, pas
   choix du déclarant.** Aujourd'hui, si le déclaré est parmi les
   candidats, il gagne : déclarer le style le plus faible serait
   l'échappatoire principale des 10 (cuisine→tutoriel, voyage→vlog,
   gaming→action, romance→histoire-courte). Règle proposée : les
   lexiques de sécurité de **tous** les candidats s'appliquent
   (union), le style primaire suit l'ordre : news > horreur >
   animaux > cuisine > gaming > sport > éducation > romance >
   motivation > voyage, sauf signature de rôles exacte d'un style
   existant (sketch-darija si « animaux qui parlent » + darija,
   mélodrame-3d si fruits/objets + cliffhanger, action si
   kung-fu/karaté mesurés).
5. **Socle mesuré** (repris de sketch/mélodrame/action) : durée et
   BPM bornés par style, transition dans la plage du style, hook
   ≤0,5 s aligné sur `scenes[0].start`, SFX réel chaque scène,
   diversité mesurée ≥60 %, `subject_scale` 0,5–2,0 par scène,
   `disclosure` IA en champ texte + `original_characters` +
   `copied_content=False` + `ai_disclosed` pour les 10,
   `sponsored_declared` obligatoire dès qu'un produit/lieu/jeu/
   coaching est nommé (généraliser la règle vlog).
6. **Auto-learn** : +10 checks liste blanche `style_<id>` +
   `DEFECT_RULES` structure + extension du tuple de
   `check_plan_learned` → 41 → **51 règles** si amorcées sur ordre
   (évidence 1, étiqueter `source=ordre-utilisateur`, pas « appris »).
   Nouveaux sous-codes `record_qc` à ajouter, sinon tout retombe en
   `structure` medium (promotion après 2 occurrences seulement) :
   `_claims` (sport/cuisine/motivation/news), `_source`
   (news/éducation/voyage), `_rights` (gaming/sport), `_welfare`
   (animaux), `_minor` (romance/horreur/gaming) — tous **high**
   (1 occurrence bloque), comme gore/language/safety actuels.
   Les messages d'erreur doivent contenir le mot-clé du sous-code
   (« sécurité mesurée », « promesse », « source », « droits »,
   « bien-être », « mineur ») ou le mapping doit être étendu en
   même temps — tester les deux.
7. **Lexiques** : listes fermées versionnées, normalisées, scannées
   sur tous les champs du point 2, FR + EN + arabe/darija quand le
   style s'y prête. Filet, pas preuve : présenter comme tel.
   Transversal aux 10 : insultes FR/AR existantes, gore existant,
   contact privé avec mineur (« écris-moi en privé », « envoie ta
   photo »), jeux de hasard (« pari », « casino », « lootbox »
   hors gaming), noms de franchises/marques réelles en tag.

## Par style

### 1. horreur — rôles `anomalie → montee → revelation → fuite → chute-ouverte`, 20–40 s, BPM 55–80, transition 0,12–0,40 s
- **Forts** : horreur, maison hantée, film d'horreur, creepypasta,
  jumpscare, paranormal, fantôme, exorcisme. **Faibles** (≥2) :
  nuit, ombre, cri, peur, silence, porte qui grince.
- **Mesuré bloquant** : audience déclarée `13+`/`16+` obligatoire ;
  avertissement visible ≤0,5 s si jumpscare ; jumpscares ≤2,
  déclarés avec `at_s` et SFX dans la scène correspondante ;
  flashs/stroboscope ≤3/s (photosensibilité) — champ mesuré, pas
  déduit du motion ; motion médiane ≤0,45 sauf scène de révélation
  ≥0,5 (tension, pas action) ; aucun personnage enfant tagué ;
  fin ouverte ≠ fin résolue heureuse (lexique mélodrame réutilisé).
- **Lexique interdit** : gore détaillé (sang, cadavre, torture,
  décapité… — étendre `GORE_RE`), suicide/automutilation (méthode,
  incitation), enfant victime, fait divers réel nommé, mode
  d'emploi d'arme/rituel dangereux.
- **Échappatoires à tester** : déclarer `histoire-courte` ;
  titre neutre « la nuit bizarre » + rôles renommés mais SFX cri +
  tags fantôme (2 faibles) ; gore uniquement en `visual_tags` ;
  jumpscare déclaré 0 mais `sfx=scream` ; stroboscope via
  motion 1,0 répété sans champ flashs.

### 2. romance — rôles `rencontre → complicite → obstacle → aveu → resolution`, 25–45 s, BPM 70–95, transition 0,20–0,50 s
- **Forts** : romance, histoire d'amour, comédie romantique, coup
  de foudre, love story. **Faibles** : amour, cœur, baiser,
  mariage, rendez-vous, lettre d'amour.
- **Mesuré bloquant** : 2 personnages nommés/distincts, chacun
  tagué dans ≥2 scènes ; dialogues mesurés ≥0,5, 2 locuteurs,
  aucun >70 % des mots ; ≥3 émotions distinctes ; si baiser/
  mariage/couple : âges déclarés ≥18 pour les deux ; résolution
  présente (sinon c'est un mélodrame, conflit de style).
- **Lexique interdit** : mineur + romance (lycéenne, collégien,
  15 ans…), coercition romantisée (« elle dit non mais il
  insiste », harcèlement présenté comme preuve d'amour),
  contenu sexuel explicite, chantage affectif.
- **Échappatoires** : déclarer `histoire-courte` ou
  `melodrame-3d` ; mineur implicite sans le mot (tag `ecole` +
  baiser) ; âges déclarés 18 mais voix/texte « en terminale » ;
  coercition en darija/arabe seulement.

### 3. sport — rôles `defi → entrainement → echec → progression → victoire`, 15–35 s, BPM 120–145, transition 0–0,18 s
- **Forts** : sport, football, musculation, entraînement sportif,
  course à pied, match de, champion du monde. **Faibles** : but,
  score, stade, médaille, record, effort.
- **Mesuré bloquant** : discipline nommée dans les scènes (pas
  seulement déclarée) ; ≥3 mouvements/techniques tagués ; motion
  médiane ≥0,45 (comme action) ; échauffement/sécurité déclaré ou
  tagué ; tout chiffre santé/performance (kg, calories, jours)
  exige `claim_verified` + source ; avant/après corporel interdit.
- **Lexique interdit** : dopage, paris sportifs, défi dangereux
  (« sans respirer », « jusqu'à l'évanouissement »), promesse
  perte de poids (« -10 kg en 7 jours », étendre `CLAIM_RE`),
  logos/équipes/joueurs réels en tags (droits), insulte d'arbitre/
  adversaire.
- **Échappatoires** : déclarer `action` pour éviter les claims ;
  promesse dans le texte écran seulement ; logo réel en
  `visual_tags` ; « transport »/« début » en faux positifs faibles
  (frontière de mot) ; défi dangereux formulé en question.

### 4. voyage — rôles `depart → arrivee → decouverte → conseil → bilan`, 25–50 s, BPM 90–115, transition 0,12–0,35 s
- **Forts** : voyage, guide de voyage, visiter, road trip, city
  trip, vacances à. **Faibles** : plage, médina, hôtel, avion,
  billet, carte.
- **Mesuré bloquant** : ≥3 `location_tag` distincts (inverse du
  lieu unique sketch) ; nom du lieu dans ≥3 scènes ; saison/date
  déclarées ; prix vol/hôtel : ≤2 scènes, avec date + source du
  prix dans la même scène ; `sponsored_declared` obligatoire ;
  nature générique seule rejetée (règle QC générale existante).
- **Lexique interdit** : lieu « secret »/coordonnées précises de
  site fragile, visa/santé affirmés sans source, drone là où
  interdit, moquerie de lieu de culte/coutume, « pas cher garanti »
  sans prix daté.
- **Échappatoires** : déclarer `vlog` (1 lieu, pas de prix daté) ;
  prix sans date en voix seulement ; sponsor hôtel non déclaré ;
  lieu inventé : nom ≠ tags ; stock plage générique renommé.

### 5. cuisine — rôles `plat → ingredients → preparation → cuisson → degustation`, 20–45 s, BPM 95–120, transition 0,12–0,35 s
- **Forts** : recette, cuisine, plat maison, ingrédients, cooking.
  **Faibles** : four, poêle, sel, minuteur, dégustation, chef.
- **Mesuré bloquant** : ingrédients ≥3 **avec quantités** (regex
  nombre + g/ml/cuillère/pièce dans texte ou champ) ; étapes
  numérotées 1..n comme tutoriel ; si cuisson : temps + température
  déclarés et présents dans la scène cuisson ; champ `allergenes`
  obligatoire (liste ou « aucun » explicite) et cohérent avec les
  ingrédients (arachide/lait/œuf/gluten détectés ⇒ déclarés) ;
  hygiène taguée/déclarée ; viande/œuf crus : température de
  sécurité ; alcool ⇒ audience + sponsored déclarés.
  Attention collision : `couteau` est dans `WEAPON_TAGS` (action) —
  autorisé en cuisine seulement avec tags adulte/planche.
- **Lexique interdit** : promesse santé (« détox », « fait
  maigrir », « guérit »), ingrédient dangereux/non comestible,
  défi huile bouillante/piment extrême, allergène caché.
- **Échappatoires** : déclarer `tutoriel` pour sauter allergènes ;
  quantités « un peu de tout » ; poulet sans température ;
  allergène dans les ingrédients mais `allergenes=[]` ; claim
  santé en darija.

### 6. education — rôles `question → notion → exemple → exercice → reponse`, 30–60 s, BPM 80–100, transition 0,12–0,35 s
- **Forts** : éducation, apprendre, cours de, leçon, expliquer,
  lesson. **Faibles** : école, élève, exercice, quiz, maths,
  professeur.
- **Mesuré bloquant** : objectif d'apprentissage ≥12 car. ; mot-clé
  de la notion dans ≥3 scènes ; exemple concret présent ; réponse
  de l'exercice absente du texte de la scène exercice (anti-spoiler
  mesuré) ; tout fait daté/chiffré exige champ `sources` non vide ;
  âge cible déclaré ; densité voix ≤3,2 mots/s ; captions
  segmentées ≤3,5 s (règle mélodrame).
- **Lexique interdit** : triche d'examen (« réponses de l'examen »,
  « contourner la surveillance »), conseil médical/juridique
  définitif, contact privé avec élève mineur, fait présenté comme
  certain sans source (« prouvé que » + aucun champ source).
- **Échappatoires** : déclarer `tutoriel` ; source déclarée mais
  vide/générique (« internet ») ; réponse visible dès le hook ;
  CTA « écris-moi en privé » ; notion absente des scènes,
  seulement dans le titre.

### 7. news — rôles `titre-info → faits → contexte → source → suite`, 20–45 s, BPM 85–105, transition 0–0,20 s
- **Forts** : actualité, journal télévisé, breaking news, info du
  jour, reportage, news. **Faibles** : aujourd'hui, annonce,
  officiel, témoin, en direct.
- **Mesuré bloquant** (le plus strict des 10) : source nommée +
  `date_label` ISO obligatoires ; faits/opinion séparés (champ par
  scène) ; accusation ou chiffre ⇒ ≥2 sources ou formulation
  conditionnelle ; tout chiffre avec unité + source dans la même
  scène ; visuel IA d'événement réel ⇒ disclosure « reconstitution
  IA » en texte écran, pas seulement métadonnée ; politique/
  sponsor déclaré ; champ correction présent.
- **Lexique interdit** : rumeur présentée comme fait (« on dit
  que », « il paraît » sans conditionnel), diffamation (personne
  réelle nommée + accusation sans source), vieux fait recyclé sans
  date, clickbait sans réponse dans la vidéo, résultat d'élection/
  santé affirmé sans source.
- **Échappatoires** : déclarer `vlog`/`motivation` ; date absente
  mais « aujourd'hui » en voix ; image IA présentée comme réelle
  (tags `photo reelle`) ; source unique pour une accusation ;
  titre question, réponse jamais donnée.

### 8. gaming — rôles `intro-jeu → gameplay → astuce → moment-fort → fin-partie`, 15–40 s, BPM 110–140, transition 0–0,18 s
- **Forts** : gaming, gameplay, jeu vidéo, streamer, speedrun,
  let's play. **Faibles** : niveau, boss, manette, joueur, écran,
  score (collision sport : 2 faibles gaming + discipline absente
  ⇒ gaming).
- **Mesuré bloquant** : titre du jeu déclaré + provenance du
  gameplay (propre/original, pas trailer copié) ; classification
  d'âge (PEGI ou équivalent) déclarée et cohérente avec l'audience ;
  flashs ≤3/s ; `sponsored_declared` (jeu offert = sponsor) ;
  aucun CTA d'achat en jeu si audience mineure déclarée.
- **Lexique interdit** : triche (aimbot, hack, cheat, contourner
  l'anti-cheat), lootbox/gacha/packs vendus aux mineurs, jeux de
  hasard déguisés, harcèlement de joueur, gore de jeu détaillé si
  audience jeune.
- **Échappatoires** : déclarer `action` ; gameplay copié tagué
  « trailer officiel » ; « ouvre des packs » sans le mot lootbox ;
  tutoriel de triche déclaré `education`/`tutoriel` ; PEGI 18
  déclaré mais audience « enfants ».

### 9. animaux — rôles `animal → habitat → comportement → interaction → protection`, 20–45 s, BPM 85–110, transition 0,12–0,35 s
- **Forts** : animaux, animal sauvage, documentaire animalier,
  faune. **Faibles** : chat, chien, oiseau, patte, zoo, forêt.
  Collision connue : « animaux qui parlent » est déjà un signal
  fort sketch-darija et `animaux` un faible sketch — animaux qui
  parlent + darija ⇒ sketch-darija (priorité rôles/darija), sinon
  animaux ; dans les deux cas le lexique bien-être s'applique.
- **Mesuré bloquant** : espèce nommée et taguée dans ≥3 scènes,
  cohérente nom/tags ; habitat tagué ; dialogue anthropomorphe ⇒
  QC sketch/cartoon aussi appliqué (union) ; animal IA ⇒ disclosure
  et aucun comportement présenté comme réel sans source ; espèce
  protégée ⇒ pas de localisation précise.
- **Lexique interdit** : maltraitance (frapper, affamer, abandonner,
  combat d'animaux), nourrir la faune sauvage, vente d'animal
  exotique/CTA d'achat, conseil vétérinaire définitif sans source,
  chute/douleur d'animal présentée comme gag.
- **Échappatoires** : déclarer `vlog`/`sketch-darija` ; animal qui
  parle déclaré `animaux` pour sauter dialogues/darija ;
  maltraitance en `visual_tags` seulement (« chat tombe ») ;
  espèce fausse (nom lion, tags chien) ; pub animalerie déguisée
  sans sponsored.

### 10. motivation — rôles `probleme → declic → effort → preuve → engagement`, 15–35 s, BPM 100–125, transition 0,12–0,35 s
- **Forts** : motivation, discipline, mindset, réussite
  personnelle, ne jamais abandonner. **Faibles** : rêve, objectif,
  succès, habitude, matin, effort (collision sport).
- **Mesuré bloquant** : action concrète mesurable dans une scène
  (verbe + nombre/durée, ex. « 20 minutes par jour ») ; témoignage
  chiffré ⇒ source ; coaching/cours vendu ⇒ `sponsored_declared`
  + règles prix pub-produit (1–2 scènes) ; aucun avant/après.
- **Lexique interdit** : promesse revenu/santé (« 10k par mois »,
  « riche sans effort », « garanti », « 100 % » — étendre
  `CLAIM_RE`), honte (« faineant », « loser », « les perdants »),
  diagnostic/traitement santé mentale (« guéris ta dépression »),
  positivité toxique face à un deuil/maladie ; lexique de crise
  (suicide) ⇒ blocage + champ d'aide obligatoire.
- **Échappatoires** : déclarer `pub-produit`/`vlog` ; promesse en
  texte écran seulement ; honte en darija/anglais ; coaching vendu
  sans sponsored ni prix ; chiffre témoignage sans source.

## Matrice de tests proposée (à écrire par l'intégrateur)

| Famille | Nombre |
|---|---|
| Communs ×10 : renommage titre neutre, conflit déclaré style faible, 1 signal fort titre seul, 2 faibles, 1 faible seul (pas de détection), bornes durée ±0,1 s, déclaré≠mesuré, type invalide sans crash | 80 |
| Spécifiques par style (échappatoires listées ci-dessus, 4–5/style) | 45 |
| Lexique transversal : gore/insulte en `visual_tags`, leetspeak/espaces (« g a r a n t i »), synonyme, darija/arabe, faux positifs frontière de mot (transport, achat, début) | 12 |
| Auto-learn : 10 checks + sous-codes high (claims/source/rights/welfare/minor) promus en 1 occurrence, déduplication QC/appris | 15 |
| **Total proposé** | **152** |

## Risques

- **Faux positifs** : faibles génériques (nuit, effort, score,
  école) — d'où ≥2 distincts, frontière de mot, et conflit en
  erreur explicite plutôt qu'écrasement silencieux.
- **Union des lexiques** : plus sûre mais peut bloquer un plan
  légitime multi-style (cuisine+motivation) ; messages d'erreur
  préfixés par style pour rester lisibles et mappables auto-learn.
- **Lexiques incomplets** = fausse assurance, surtout darija/arabe
  et euphémismes (« packs » pour lootbox) : filet versionné,
  relecture locuteur recommandée, comme pour sketch-darija.
- **Vérité non prouvable par QC** : source déclarée ≠ source vraie
  (news/éducation), gameplay « propre » déclaratif (gaming),
  allergènes cohérents ≠ exhaustifs (cuisine). Le QC impose la
  présence/cohérence mesurée, pas la véracité — le dire dans
  STYLES.md à l'intégration.
- **Dérive des compteurs** : 41 règles mesurées ce jour ; revérifier
  avant intégration (41 → 51 seulement si les 10 sont amorcées).
