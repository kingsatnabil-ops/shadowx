# ShadowX équipe 2 — Rythme + voix : 10 nouveaux styles (25 déc. 2026)

Lecture seule de `STYLES.md` (9 styles), `equipe-rythme-rapport.md`,
`equipe-voix-rapport.md`, `AUDIO-PRO.md`. Aucun code modifié, rien publié.
Musiques/SFX = synthèse originale (numpy/MIT), aucun sample ni mélodie reprise.
Voix Edge = non officiel → manifeste commercial bloqué (règle existante).

## Socle commun mesurable (hérité des 9 styles, QC bloquant)
- Hook : image/enjeu lisible ≤ 0,5 s, voix démarre ≤ 0,5 s, aucun fondu
  d'entrée depuis le noir (couverture Shorts), titre hook ≤ 1 s.
- Audio : **−14 LUFS ± 0,5, TP ≤ −1,5 dBTP, LRA ≤ 11**, AAC 48 kHz
  192 kbps, ducking sidechain, musique −12 à −14 dB sous voix
  (exceptions notées), ≥ 1 SFX réel/scène, offset SFX mesuré.
- Captions segmentées ≤ 3,5 s, ≤ 20 car./s, punchline/révélation jamais
  spoilée avant son timing. Diversité layouts ≥ 60 %, disclosure IA en texte.
- Coupes calées beat : ≥ 70 % à ± 0,12 s (styles lents ± 0,18 s), point de
  coupe = milieu du fondu ; fondu rendu = fondu déclaré ± 0,03 s.
  Chute/cliffhanger/impact exemptés (priorité gag/émotion).
- Voix par locuteur (jamais par parité) : FR Yvette/Yves, AR-MA
  Jamal/Mouna ; débit FR mesuré ~140–150 mots/min à −6/+0 %, ~172 à +18 %.
  Silence ≥ 1,2 s bloquant hors pause déclarée du style (plafonds ci-dessous).
- Originalité : personnages, dialogues, intrigues, visuels originaux ;
  aucun gameplay, extrait, logo ou musique tiers (gaming/news surtout).

## Vue d'ensemble
| Style | Durée nominale (plage) | Scènes / plans | ASL | BPM (beat/mesure) | Motion méd. | Fondu |
|---|---|---|---|---|---|---|
| horreur | 28 s (22–35) | 6 / 12 | 2,33 s | 60 (1,000/4,000 s) | 0,28 | 0,25–0,35 |
| romance | 32 s (25–40) | 6 / 10 | 3,20 s | 80 (0,750/3,000 s) | 0,30 | 0,25–0,35 |
| sport | 20 s (15–25) | 6 / 16 | 1,25 s | 148 (0,405/1,622 s) | 0,78 | 0–0,15 |
| voyage | 30 s (24–38) | 6 / 14 | 2,14 s | 108 (0,556/2,222 s) | 0,50 | 0,20–0,30 |
| cuisine | 35 s (28–45) | 7 / 15 | 2,33 s | 102 (0,588/2,353 s) | 0,42 | 0,15–0,25 |
| éducation | 40 s (30–50) | 6 / 12 | 3,33 s | 88 (0,682/2,727 s) | 0,35 | 0,15–0,25 |
| news | 25 s (20–30) | 5 / 9 | 2,78 s | 118 (0,508/2,034 s) | 0,38 | 0–0,15 |
| gaming | 22 s (16–28) | 6 / 17 | 1,29 s | 144 (0,417/1,667 s) | 0,75 | 0–0,12 |
| animaux | 20 s (15–25) | 5 / 11 | 1,82 s | 120 (0,500/2,000 s) | 0,55 | 0,12–0,20 |
| motivation | 30 s (24–36) | 6 / 10 | 3,00 s | 126 (0,476/1,905 s) | 0,45 | 0,15–0,25 |

## 1. Horreur — 28 s, 6 scènes / 12 plans
- Structure : `accroche 3 → indice 5 → montée 6 → fausse-alerte 6 →
  révélation 5 → chute 3` (plans 2/2/3/2/2/1). Plafond scène 6,5 s,
  plans montée ≤ 2,0 s (resserrement), plan chute tenu ≥ 1,5 s.
- Musique originale 60 BPM : drone mineur + pulsation grave 1 Hz,
  densité croissante par scène, coupure nette 0,6 s avant la chute.
- Voix : chuchotée, Yvette −12 % pitch −12 Hz (ou Yves −15 %/−18 Hz),
  38–48 mots, ratio voix ~0,55, phrases ≤ 7 mots, pauses 0,5–0,9 s.
- SFX : `tick` cœur (accélère 60→90 BPM), craquement synthétisé,
  `whoosh_low`, `sub_drop` révélation, `sting` chute — gains −12…−18 dB.
- Timing : menace lisible ≤ 0,5 s ; révélation ∈ [total−5,5 ; total−4,5],
  pic chute ∈ [total−2,3 ; total−1,7], silence pré-chute 0,4–0,6 s,
  freeze final 0,4–0,8 s, boucle propre.
- Critères : aucun gore/lexique gore (bloquant même si `no_gore`),
  montée du pic chute ≤ 12 dB en 0,3 s et pic SFX ≤ −6 dBFS avant
  loudnorm (pas de jumpscare agressif), silence max 1,2 s hors
  pré-chute, révélation absente des captions avant son timing.

## 2. Romance — 32 s, 6 scènes / 10 plans
- Structure : `rencontre 4 → étincelle 5 → obstacle 6 → geste 6 →
  aveu 6 → fin 5` (plans 2/2/2/2/1/1). Plafond scène 7 s.
- Musique originale 80 BPM : piano/arpège majeur 7e/9e, nappe chaude,
  crescendo léger sur l'aveu, résolution sur la fin.
- Voix duo dialogue ≥ 0,65 : Yvette +0 % pitch +8 Hz, Yves −4 %/−6 Hz,
  62–75 mots, répliques 5–10 mots, gap inter-répliques 0,25–0,5 s.
- SFX : `sparkle` étincelle, `chime` geste, `whoosh` doux transitions,
  1 SFX/scène max hors fin, −16…−20 dB.
- Timing : regard/rencontre lisible ≤ 0,5 s ; aveu ∈ [total−11 ; total−6],
  mot-clé de l'aveu ≤ total−4, hold final ≥ 1,2 s, aucun cliffhanger
  (fin résolue, inverse du mélodrame).
- Critères : 2 locuteurs alternés mesurés, obstacle explicite avant
  l'aveu (rôle + tag), consentement/réciproque tagués, silence max 0,9 s,
  gros plan aveu ≥ 1,25× échelle sujet.

## 3. Sport — 20 s, 6 scènes / 16 plans
- Structure : `défi 2,5 → préparation 3 → effort 5 → difficulté 3,5 →
  exploit 4 → victoire 2` (plans 2/2/5/3/3/1). Plans effort ≤ 1,2 s,
  plafond scène 5,5 s.
- Musique originale 148 BPM percussive, coupes sur temps (0,405 s),
  ducking rapide (attack 8 ms, release 220 ms, comme action).
- Voix coach punchy : Yvette +16 % pitch +10 Hz, 28–36 mots,
  ratio ~0,50, phrases ≤ 8 mots, jamais de voix sur l'impact/exploit.
- SFX : sifflet synthétisé, `whoosh_fast`, `thump`/`stamp` appuis,
  `pop` chrono, `sting` victoire ; impacts −10…−13 dB, offset ± 0,04 s.
- Timing : action déjà en cours à 0 s (pas de plan d'installation) ;
  exploit démarre ∈ [total−6,5 ; total−5,5], pic ∈ [total−3,5 ; total−2,5],
  victoire tenue ≥ 1,2 s.
- Critères : ≥ 14 plans, ASL ≤ 1,5 s, speed-ramp 0,5–1,6 hors voix
  (≤ 1,1 sur dialogue), aucun geste dangereux non encadré tagué
  (sécurité bloquante), score/chrono à l'écran ≥ 1,5 s si annoncé.

## 4. Voyage — 30 s, 6 scènes / 14 plans
- Structure : `arrivée 3 → lieu-1 6 → lieu-2 6 → rencontre 6 →
  moment-doré 5 → bilan 4` (plans 2/3/3/2/2/2). Plafond scène 7 s.
- Musique originale 108 BPM : guitare/arpège ensoleillé, shaker,
  progression majeure ascendante, plein niveau entre les voix.
- Voix vlog voyage : Yvette +6 % pitch +4 Hz, 55–68 mots, ratio ~0,65,
  face caméra ≥ 1 scène (arrivée ou bilan).
- SFX : `whoosh` transitions lieu, `ding` épingle carte, `chime`
  moment-doré, ambiance synthétisée −20 dB max, −14…−18 dB sinon.
- Timing : lieu + nom en caption ≤ 1,0 s (hook) ; moment-doré
  ∈ [total−9 ; total−4], bilan/CTA dans les 4 dernières secondes.
- Critères : ≥ 3 lieux/chapitres tagués distincts, nom de lieu à
  l'écran ≥ 1,5 s chacun, `sponsored_declared` obligatoire si
  partenariat (comme vlog), aucun lieu présenté comme visité sans tag
  source, silence max 0,9 s.

## 5. Cuisine — 35 s, 7 scènes / 15 plans
- Structure : `résultat 3 → ingrédients 4 → étape-1 6 → étape-2 7 →
  étape-3 6 → dressage 5 → dégustation 4` (plans 1/2/3/3/3/2/1).
  Étapes numérotées 1..3 obligatoires, plafond scène 8 s.
- Musique originale 102 BPM : bossa/pop légère, baisse −14 dB sous voix,
  remonte sur dressage/dégustation.
- Voix claire : Yvette +8 % pitch +4 Hz, quantités à +0 % (chiffres
  lents), 70–85 mots, ratio ~0,75, 1 consigne par phrase.
- SFX : `pop` ingrédients, découpe/grésillement synthétisés (bruit
  filtré original), `ding` minuteur, `sparkle` dressage, −14…−18 dB.
- Timing : plat fini plein cadre ≤ 0,5 s (hook résultat d'abord) ;
  quantités affichées ≥ 2,0 s chacune ; dégustation ∈ [total−4,5 ; total−2],
  récap ingrédients/temps dans les 4 dernières secondes ou caption finale.
- Critères : étapes 1..n sans trou, chaque quantité voix = quantité
  caption (contrôle texte), hygiène taguée (mains/plan de travail),
  allergène principal déclaré en caption ≥ 2 s, silence max 0,9 s.

## 6. Éducation — 40 s, 6 scènes / 12 plans
- Structure : `question 4 → idée-fausse 5 → explication-1 9 →
  explication-2 9 → exemple 8 → récap 5` (plans 1/2/3/3/2/1).
  Plafond scène 10 s, beat visuel interne ≤ 3,0 s (schéma/insert).
- Musique originale 88 BPM : nappe régulière discrète −14 dB, aucun
  crescendo dramatique, `chime` récap seulement.
- Voix posée : Yves −4 % pitch −4 Hz ou Yvette −2 %/+0 Hz, 85–100 mots,
  ratio ~0,80, phrases ≤ 14 mots, pause 0,3 s avant la réponse.
- SFX : `tick` question, `pop` éléments de schéma, `ding` réponse,
  1 SFX/scène, −16…−20 dB, jamais sur un terme-clé.
- Timing : question lisible/dite ≤ 0,5 s ; réponse principale
  ∈ [total−18 ; total−10] (pas avant l'idée-fausse), récap
  ∈ [total−5,5 ; total−3], source affichée ≥ 3,0 s.
- Critères : source citée (champ texte + caption), chiffres voix =
  chiffres caption, aucun superlatif sans preuve (comme pub),
  captions ≤ 18 car./s (plus lent que le socle), silence max 0,9 s.

## 7. News — 25 s, 5 scènes / 9 plans
- Structure : `titre 3 → faits 6 → contexte 6 → réaction 5 → suite 5`
  (plans 1/2/2/2/2). Plafond scène 7 s, bandeau bas à chaque scène.
- Musique originale 118 BPM : pulsation neutre discrète −16 dB,
  `sting` d'ouverture 0,5 s max, aucun effet dramatique.
- Voix neutre : Yves +8 % pitch −4 Hz (ou Yvette +6 %/+0 Hz),
  58–68 mots, ratio ~0,85, débit ~160 mots/min, ton déclaratif.
- SFX : `sting` titre, `whoosh` transitions, `tick` bandeau,
  −16…−20 dB, aucun `trailer_hit`/`sub_drop` (anti-sensationnel).
- Timing : qui/quoi dit ≤ 1,5 s ; date + lieu en caption ≤ 3,0 s ;
  « suite » (prochaine étape/heure) dans les 5 dernières secondes,
  source réaffichée en scène finale ≥ 2,0 s.
- Critères : source + date obligatoires (champs texte, bloquant si
  absents), lexique opinion/superlatif bloquant, faits chiffrés
  voix = caption, disclosure IA, silence max 0,7 s, aucun visage
  généré présenté comme personne réelle (tag bloquant).

## 8. Gaming — 22 s, 6 scènes / 17 plans
- Structure : `hook 3 → objectif 3 → montée 5 → climax 6 →
  victoire 3 → cta 2` (plans 3/2/4/5/2/1). Plans climax ≤ 1,4 s,
  plafond scène 6,5 s.
- Musique originale 144 BPM : arpège chiptune synthétisé (onde carrée
  originale, aucune mélodie de jeu existant), coupes sur temps 0,417 s.
- Voix excitée : Yvette +18 % pitch +12 Hz, 35–45 mots, ratio ~0,55,
  phrases ≤ 8 mots, jamais de voix sur le pic du climax.
- SFX 100 % synthétisés : `pop`/`pop_hi` collectes, `impact`/`thump`
  climax, `chime` victoire (arpège original), `click` CTA ;
  impacts −10…−13 dB, offset ± 0,04 s.
- Timing : action de jeu dès 0 s, objectif dit ≤ 3,5 s ; climax
  ∈ [total−9 ; total−5], victoire ∈ [total−5,5 ; total−3,5],
  CTA dernière 2,0 s max.
- Critères : ≥ 15 plans, ASL ≤ 1,5 s, aucun asset/musique/personnage
  de jeu tiers (originalité bloquante), score/niveau à l'écran ≥ 1,5 s,
  clignotements ≤ 3/s (photosensibilité, bloquant), silence max 0,7 s.

## 9. Animaux — 20 s, 5 scènes / 11 plans
- Structure : `accroche 2,5 → découverte 4 → jeu 5 → tendresse 4,5 →
  chute 4` (plans 1/2/4/2/2). Plafond scène 5,5 s.
- Musique originale 120 BPM : ukulélé/pop douce synthétisée, swing
  léger, plein niveau sur le jeu, douceur sur tendresse/chute.
- Voix tendre : Yvette +10 % pitch +14 Hz, 30–40 mots, ratio ~0,55,
  phrases ≤ 9 mots, aucun cri ; sons d'animal synthétisés seulement,
  jamais présentés comme enregistrement réel.
- SFX : `pop`/`sparkle` jeu, `whoosh` doux, `chime` chute,
  −14…−18 dB, aucun son de détresse/alarme.
- Timing : museau/regard animal ≤ 0,5 s (hook) ; pic mignon/chute
  ∈ [total−4,5 ; total−2,0], hold final ≥ 1,0 s, boucle propre.
- Critères : bien-être tagué (aucune détresse, aucun déguisement
  gênant, lexique bloquant), espèce/race nommée en caption ≥ 1,5 s
  si annoncée, gros plan chute ≥ 1,25×, silence max 0,9 s.

## 10. Motivation — 30 s, 6 scènes / 10 plans
- Structure : `douleur 4 → vérité 5 → effort 7 → bascule 6 →
  preuve 5 → mantra 3` (plans 1/2/3/2/1/1). Plafond scène 8 s.
- Musique originale 126 BPM en crescendo mesuré : −16 dB douleur →
  −10 dB mantra (avant ducking), pulsation régulière type entraînement.
- Voix grave posée : Yves −6 % pitch −10 Hz (ou Yvette −4 %/−8 Hz),
  55–68 mots, ratio ~0,70, phrases ≤ 10 mots, pause 0,4 s avant mantra.
- SFX : `thump` battement effort, `sub_drop` bascule, `sting` mantra,
  1 SFX/scène, −12…−16 dB.
- Timing : douleur/question ≤ 0,5 s ; bascule ∈ [total−14 ; total−9],
  mantra (≤ 6 mots) ∈ [total−3,5 ; total−1,5], répété exactement 2×
  (bascule + fin) ou 1× en fin, hold final ≥ 1,0 s.
- Critères : aucune promesse santé/argent/résultat garanti (lexique
  bloquant), preuve = fait daté/chiffré ou tag « témoignage »,
  mantra caption = mantra voix mot pour mot, silence max 0,9 s.

## Branchement proposé (intégrateur, non fait ici)
1. 10 ambiances dans `shadowx_audio_pro.AMBIANCES` aux BPM ci-dessus,
   QC impose la bonne (comme les 9 styles) ; progressions originales.
2. `qc_style` : séquences de rôles exactes ci-dessus, durées/plafonds
   scène, timings hook/chute par style, critères bloquants notés.
3. Presets voix par style/locuteur (rate+pitch ci-dessus) via champ
   `speaker` par scène ; SFX synthétisés nouveaux à créer : craquement,
   sifflet, découpe/grésillement, arpège chiptune — sinon repli catalogue
   MIT existant (`whoosh/pop/chime/sting/tick/sparkle/impact/thump`).
4. Tests : 10 templates conformes, chute anticipée rejetée par style,
   pic horreur > −6 dBFS rejeté, news sans source/date rejetée,
   gaming clignotement > 3/s rejeté, non-régression 9 styles.
