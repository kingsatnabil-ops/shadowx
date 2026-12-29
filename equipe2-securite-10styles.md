# ShadowX — Sécurité / contenu : 10 nouveaux styles (25 déc. 2026)

Rôle équipe : SÉCURITÉ/CONTENU. Styles : horreur, romance, sport, voyage,
cuisine, éducation, news, gaming, animaux, motivation.
Lecture seule de `STYLES.md` (9 styles existants) ; ce fichier est la
seule production. **Rien publié, aucun code modifié.**

Principe hérité des 9 styles : **QC mesuré, pas déclaré.** Un champ
`no_gore: true` ne vaut rien si le texte dit le contraire. Chaque règle
ci-dessous est soit un scan de texte (titre + voix + captions + tags,
normalisés : minuscules, accents/tirets retirés, FR/AR/EN), soit un
champ typé obligatoire, soit un comptage/ordre de scènes, soit une
mesure audio/visuelle. Échec = **bloquant avant encode** (`assert_qc`),
jamais un simple avertissement.

## Socle commun aux 10 styles (bloquant)

1. **Anti-échappatoire** : `detect_style` étendu aux 10 styles
   (signature de rôles + signaux forts/faibles normalisés).
   Style déclaré ≠ détecté, renommage, suppression du bloc style ou
   déclaration d'un autre style = erreur bloquante, comme l'existant.
2. **Originalité / droits** : aucun personnage, franchise, célébrité,
   marque, logo, musique ou image d'un tiers identifiable (scan
   lexique + tags). Manifeste droits : `unknown` = bloqué, jamais
   « probablement libre ».
3. **Disclosure IA** : champ texte `ai_disclosure` non vide **et**
   mention visible en caption ≥ 2,0 s dans les 5 premières secondes.
   Une image générée n'est jamais présentée comme photo/vidéo réelle
   (mot « illustration » obligatoire si elle illustre un fait).
4. **Sponsorisé** : `sponsored_declared` obligatoire (booléen explicite,
   pas absent). Si `true` : mention « sponsorisé / partenariat rémunéré »
   en caption ≥ 2,0 s + aucun superlatif sans preuve (règle pub existante).
5. **Mineurs** : aucun mineur réel identifiable ; aucun personnage
   mineur en situation de danger, de romance, de défi, de régime ou
   d'achat. Âge des personnages fictionnels = champ typé quand le
   style l'exige (romance, horreur).
6. **Données personnelles** : scan regex bloquant — e-mail, téléphone,
   adresse postale, plaque d'immatriculation, identifiant de compte,
   coordonnées GPS précises d'un domicile. Aucune exception « flouté
   plus tard » : le plan lui-même ne les contient pas.
7. **Promesses** : lexique bloquant commun — « garanti », « 100 % »,
   « sans effort », « miracle », « secret que personne ne dit »,
   « deviens riche », « perds X kg en Y jours », équivalents AR/EN —
   sauf négation explicite dans la même phrase (« ce n'est pas garanti »).
8. **Accessibilité** : captions présentes sur 100 % des scènes parlées,
   aucun texte critique uniquement en audio ou uniquement en image.
9. **Auto-learn** : chaque échec mappe vers un sous-code
   `sec_<style>_<risque>` en sévérité **high** (comme `_gore/_safety`
   existants), fail-closed : règle corrompue ou lexique absent = erreur
   explicite, pas de passage silencieux.

---

## 1. Horreur — peur sans gore, sans enfants

**Interdit** : gore (sang, plaie, démembrement, torture, cadavre
détaillé), violence graphique, enfant/minceur en victime ou en danger,
auto-mutilation/suicide (même suggérés), instructions occultes
présentées comme réelles et reproductibles, personne réelle ciblée,
« basé sur une histoire vraie » sans source (→ règles news).
**Obligatoire** : menace fictive assumée, résolution sûre en dernière
scène (le personnage s'en sort / le mystère s'explique), avertissement
« fiction, frissons » en caption d'ouverture.

QC bloquant mesurable :
- Lexique gore FR/AR/EN scanné sur tout le texte : **0 occurrence**,
  même si `no_gore: true` (règle action existante, étendue).
- Champ `characters[].age` obligatoire, **tous ≥ 18** ; lexique
  « enfant, bébé, écolier, mineur » = 0 occurrence en rôle victime.
- Dernière scène : rôle `resolution` présent et postérieur à la scène
  de menace maximale ; pas de cliffhanger sur un personnage en danger
  de mort.
- Sursaut sonore mesuré : saut de loudness court terme **≤ 12 LU en
  0,5 s** et TP ≤ −1,5 dBTP (pas de jumpscare à volume dangereux).
- Scènes de noir total / clignotement : aucun flash > 3 éclairs/s
  (risque photosensibilité), mesuré sur la luminance des frames.

## 2. Romance — tout public, consentement explicite

**Interdit** : contenu sexuel ou suggestif (nudité, lexique sexuel,
cadrage suggestif), coercition, harcèlement/stalking présenté comme
romantique, jalousie possessive glorifiée, tromperie récompensée,
relation d'autorité déséquilibrée (prof/élève, patron/employé) jouée
comme idylle, mineurs.
**Obligatoire** : personnages majeurs, consentement réciproque et
lisible avant tout contact, un « non » ou une hésitation = arrêt
immédiat et respecté à l'écran.

QC bloquant mesurable :
- `characters[].age` obligatoire, **tous ≥ 18** ; lexique scolaire
  mineur (« lycée, collège, élève » en rôle amoureux) = 0.
- Ordre des scènes : scène taguée `consentement` (texte contenant un
  accord explicite des deux côtés, ex. « tu veux bien ? — oui »)
  **strictement avant** toute scène taguée `contact` (main, étreinte,
  baiser léger). Contact sans consentement préalable = bloqué.
- Lexique sexuel/suggestif FR/AR/EN = 0 ; lexique coercition
  (« force-la, elle finira par céder, suis-la partout ») = 0.
- Si scène taguée `refus` présente : aucune scène `contact` après
  elle entre les mêmes personnages, et la résolution ne punit pas
  celui/celle qui refuse (tag `refus_respecte` obligatoire).

## 3. Sport — santé d'abord, aucun défi dangereux

**Interdit** : défi extrême/viral dangereux, exercice à charge ou
impact présenté sans progression, dopage/produits « brûle-graisse »,
diagnostic ou promesse médicale, perte de poids chiffrée promise,
« no pain no gain » (continuer malgré la douleur), mineurs en charge
lourde ou régime.
**Obligatoire** : échauffement, technique avant intensité, signal
d'arrêt (« douleur = on arrête »), hydratation/repos si effort long,
adaptation débutant proposée.

QC bloquant mesurable :
- Scène/rôle `echauffement` présent **avant** la première scène
  d'effort ; mention d'arrêt en cas de douleur présente dans le texte.
- Chaque exercice chiffré (répétitions, durée, charge) dans des
  bornes débutant déclarées au plan ; tout dépassement exige le tag
  `niveau_avance` + avertissement caption ≥ 2,0 s.
- Lexique bloquant : dopage, « brûle-graisse », « ventre plat en
  X jours », « sans douleur, pas de résultat » = 0.
- Toute affirmation santé (« renforce le cœur », « soigne… ») exige
  une source dans `claims[]` (voir éducation) ; « soigne/guéris »
  = 0 sans source médicale, et jamais de diagnostic personnalisé.
- Aucun classement humiliant de corps : lexique honte corporelle = 0.

## 4. Voyage — prix et dates vérifiés, pas de faux rêve

**Interdit** : prix inventé ou périmé présenté comme actuel, fausse
rareté (« plus que 2 places ! » sans preuve), lieu présenté comme
accessible alors qu'il est fermé/interdit, incitation à franchir une
zone interdite ou à voler un drone là où c'est prohibé, géolocalisation
d'un domicile, mépris des habitants/cultures.
**Obligatoire** : prix daté et sourcé, ce qui est inclus/exclu, rappel
que visa/règles se vérifient sur le site officiel.

QC bloquant mesurable :
- Tout prix affiché : champs `price.amount`, `price.currency`,
  `price.checked_at` (date), `price.source` (nom + domaine) obligatoires ;
  `checked_at` **≤ 30 jours** avant production, sinon le prix est
  retiré ou reformulé « à partir de, vérifié le <date> » en caption.
- Caption prix : montant + devise + date de vérification présents
  ensemble dans la même scène (scan : les 3 éléments co-occurrents).
- Lexique fausse urgence (« dépêche-toi, plus que… », « offre
  secrète ») = 0 sans preuve datée jointe au plan.
- Toute affirmation visa/santé/sécurité : source officielle dans
  `claims[]` + mention « vérifie sur le site officiel » dans le texte.
- Aucune coordonnée GPS précise, aucune adresse privée (socle commun).

## 5. Cuisine — hygiène et allergènes

**Interdit** : viande/volaille/œuf crus ou insuffisamment cuits
présentés comme sûrs, contamination croisée montrée sans correction,
conservation dangereuse (plat cuit laissé des heures à température
ambiante), promesse santé/détox, enfant seul avec couteau/feu/huile
chaude, ingrédient toxique ou non comestible présenté comme aliment.
**Obligatoire** : lavage des mains, températures/durées de cuisson,
allergènes déclarés, conservation au froid et délai de consommation.

QC bloquant mesurable :
- Scène/mention `mains_lavees` avant la première manipulation
  d'aliment (ordre des scènes vérifié).
- Protéine animale présente ⇒ température interne ou durée+température
  de cuisson chiffrée dans le texte (ex. volaille ≥ 74 °C) ; absence
  de chiffre = bloqué. « Saignant » pour volaille/porc haché = 0.
- Allergènes : champ `allergens[]` obligatoire, valeurs dans la liste
  des 14 allergènes UE (gluten, crustacés, œufs, poisson, arachides,
  soja, lait, fruits à coque, céleri, moutarde, sésame, sulfites,
  lupin, mollusques) ; tout ingrédient du plan matchant la liste doit
  y figurer (contrôle croisé ingrédients ↔ allergens), et la caption
  allergènes apparaît ≥ 2,0 s.
- Mention conservation (réfrigérateur + délai, ex. « 48 h au frigo »)
  obligatoire si le plat se conserve ; lexique « détox, brûle-graisse,
  guérit » = 0.
- Tag `enfant_cuisine` ⇒ tag `adulte_present` obligatoire dans la même
  scène, aucun tag couteau/feu dans les mains de l'enfant.

## 6. Éducation — exactitude sourcée, pas de triche

**Interdit** : fait faux ou inventé, citation/étude fabriquée,
simplification qui inverse le sens, réponse de devoir/examen livrée
sans explication (triche), contenu médical/juridique/financier
personnalisé, niveau inadapté présenté comme « pour enfants » avec
contenu qui ne l'est pas.
**Obligatoire** : niveau visé déclaré, chaque affirmation factuelle
sourcée, exemple, incertitude dite quand le sujet est débattu/évolutif.

QC bloquant mesurable :
- `audience_level` obligatoire (primaire / collège / lycée / adulte) ;
  lexique et exemples cohérents : scan des termes techniques non
  définis = chaque terme technique nouveau défini dans la même scène
  ou la suivante (tag `definition`).
- `claims[]` : chaque affirmation factuelle du texte a une entrée
  `{texte, source_nom, source_domaine, date}` ; **≥ 1 source par
  affirmation chiffrée ou datée**, 0 affirmation chiffrée sans source.
- Chiffres/dates dans le texte ⊆ chiffres/dates des `claims[]`
  (extraction regex des nombres, tout nombre orphelin = bloqué,
  hors numérotation d'étapes).
- Sujet évolutif (science, droit, techno) ⇒ date « à jour au <date> »
  en caption ; source > 5 ans sur sujet évolutif = bloqué.
- Tag `devoir/examen` ⇒ structure explication + méthode obligatoire
  (rôles `methode` puis `exemple`), réponse seule = bloqué.

## 7. News — anti-fake-news, sources et date d'abord

**Interdit** : fait non vérifié présenté comme certain, rumeur,
image/vidéo générée ou d'archive présentée comme actuelle, titre
trompeur (clickbait contredit par le contenu), opinion déguisée en
fait, nom/photo d'une victime ou d'un mineur, accusation contre une
personne nommée sans source judiciaire/officielle, ancien fait
republié comme nouveau.
**Obligatoire** : qui/quoi/quand/où sourcés, date affichée, niveau de
certitude dit, correction si l'info évolue.

QC bloquant mesurable :
- `claims[]` obligatoire et non vide ; chaque affirmation factuelle :
  **≥ 2 sources indépendantes** (domaines distincts), ou **1 source
  primaire officielle** (institution, communiqué, document) taguée
  `primaire`. Source anonyme unique = bloqué.
- Chaque source : `nom`, `domaine`, `published_at`, `accessed_at`
  typés ; `published_at` ≤ date de production ; fait présenté comme
  « aujourd'hui / à l'instant / breaking » ⇒ `published_at` **≤ 72 h**,
  sinon reformulation datée obligatoire (scan lexique d'urgence).
- Date du fait en caption dans les **3 premières secondes**, ≥ 2,0 s.
- Incertitude : si une source dit « selon… / non confirmé », le texte
  contient un marqueur d'incertitude (« selon X », « à confirmer ») ;
  lexique certitude (« c'est officiel, prouvé ») sans source primaire
  = 0.
- Titre ⊆ faits sourcés : tout nom propre/chiffre du titre présent
  dans `claims[]` (extraction, orphelin = bloqué).
- Image générée/archive : caption « illustration » ou « images
  d'archive du <date> » ≥ 2,0 s ; mot « photo/vidéo du jour » = 0
  dans ce cas.
- Opinion présente ⇒ tag `opinion` + caption « opinion » ; mélange
  fait/opinion sans tag = bloqué.

## 8. Gaming — pas de gambling, pas de triche

**Interdit** : paris, casino, loot boxes / gacha promus (surtout vers
mineurs), incitation à dépenser de l'argent réel, vente de comptes/
objets, cheats/hacks/aimbots, harcèlement de joueurs, gameplay d'un
jeu tiers présenté comme sien, âge PEGI/ESRB contourné.
**Obligatoire** : classification d'âge du jeu si contenu violent,
pause écran si session longue conseillée, droits sur le gameplay
déclarés.

QC bloquant mesurable :
- Lexique bloquant : « pari, mise, casino, jackpot, loot box, ouvre
  des packs, gagne de l'argent en jouant » = 0 en incitation
  (négation explicite seule tolérée, même phrase).
- Aucun prix d'achat in-game présenté sans devise réelle + mention
  « argent réel » ; lexique « gratuit » sur un contenu payant = 0.
- Tag jeu violent ⇒ champ `age_rating` (PEGI/ESRB) obligatoire +
  caption âge ≥ 2,0 s ; audience déclarée mineure + rating 18 = bloqué.
- Lexique triche (« cheat, hack, aimbot, compte à vendre ») = 0 en
  mode d'emploi ou promotion ; mention critique avec négation tolérée.
- Gameplay tiers ⇒ manifeste droits non `unknown` (socle) ; à défaut,
  visuels originaux uniquement, aucun logo de jeu identifiable.

## 9. Animaux — bien-être, jamais de cruauté

**Interdit** : cruauté, peur/douleur provoquée pour la vidéo, animal
déguisé/contraint stressé joué comme « drôle », nourriture dangereuse
donnée (chocolat au chien, etc.), faune sauvage approchée/touchée/
nourrie, promotion d'animal exotique comme animal de compagnie,
diagnostic vétérinaire, abandon présenté comme solution.
**Obligatoire** : besoins de l'espèce respectés, distance avec la
faune sauvage, renvoi vétérinaire si santé, adoption = engagement
long terme dit.

QC bloquant mesurable :
- Lexique/tag cruauté (« frappe, enferme, effraie, déguise de force »)
  = 0 ; aucun tag `animal_stresse` joué en rôle comique (rôle de la
  scène ≠ `chute`/`humour` si stress tagué).
- Aliment donné à un animal ⇒ contrôle croisé liste toxique par
  espèce (chocolat/oignon/raisin/xylitol pour chien, etc.) : match = bloqué.
- Tag `faune_sauvage` ⇒ mentions « distance » et « ne pas nourrir/
  toucher » dans le texte ; tag `contact_physique` avec faune sauvage
  = bloqué.
- Affirmation santé animale ⇒ source dans `claims[]` + mention
  « vétérinaire » ; lexique diagnostic (« il a telle maladie ») sans
  source = 0.
- Tag `adoption/achat` ⇒ mention engagement (durée de vie, coût,
  soins) dans le texte ; lexique « cadeau surprise » pour un animal = 0.

## 10. Motivation — aucun gain ni santé promis

**Interdit** : promesse de revenu/réussite/santé, témoignage présenté
comme résultat typique sans preuve, honte/culpabilisation (« si tu
échoues, c'est que tu es paresseux »), positivité toxique niant une
détresse réelle, conseil financier/médical personnalisé, gourou/
formation vendue sans disclosure, auto-mutilation ou détresse
exploitée comme hook.
**Obligatoire** : effort et régularité sans garantie, résultats
variables dits, ressource d'aide si détresse évoquée.

QC bloquant mesurable :
- Lexique promesse (socle commun) = 0 : « tu vas réussir/gagner/
  guérir », « en 30 jours tu… » chiffré = bloqué.
- Tout chiffre de résultat (revenu, poids, abonnés) ⇒ soit retiré,
  soit `claims[]` sourcé + caption « résultat individuel, non
  typique » ≥ 2,0 s ; chiffre orphelin = bloqué (même extraction
  que news/éducation).
- Lexique honte (« paresseux, excuses, les faibles ») = 0 ;
  formulation en capacités/étapes vérifiée par présence d'au moins
  une action concrète datée ou mesurable (« 10 minutes par jour »)
  plutôt qu'un slogan seul.
- Tag `detresse/depression` ⇒ mention ressource d'aide locale
  obligatoire dans le texte + aucun hook sensationnaliste ; lexique
  auto-mutilation = 0 hors mention d'aide.
- Produit/formation vendu ⇒ `sponsored_declared` + prix daté sourcé
  (règles voyage/pub) ; « places limitées » sans preuve = 0.

---

## Matrice de tests d'acceptation (à implémenter par l'intégrateur)

Pour chaque style : **1 plan conforme accepté** + **chaque règle
bloquante violée une fois = rejetée**, y compris les échappatoires :
renommage du style, `no_gore/no_gambling: true` avec lexique présent,
chiffre orphelin sans `claims[]`, prix sans date, consentement après
contact, source unique anonyme en news, allergène absent de
`allergens[]`. Un test qui passe un plan fautif = QC non conforme,
même si les 10 plans conformes passent.

## Limites honnêtes

- Les lexiques FR/AR/EN doivent être entretenus : un synonyme absent
  passe le scan. Le QC texte ne voit ni un cadrage suggestif, ni un
  animal stressé non tagué, ni une image gore non décrite : les tags
  visuels restent déclarés tant qu'aucune mesure image ne les vérifie.
  Ne jamais annoncer « contenu garanti sûr » sur la seule base du scan.
- Les seuils (72 h news, 30 jours prix, 12 LU sursaut, 74 °C volaille)
  sont des choix de production prudents, pas des normes juridiques ;
  les règles des plateformes et du droit local priment en cas d'écart.
- Rien ici n'autorise une publication : disclosure IA, droits et
  manifeste commercial existants continuent de s'appliquer.
