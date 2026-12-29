# ShadowX — Axe 4 : 2 styles d'animation manquants (26 déc. 2026)

Local, 0 €, rien publié, aucun fichier partagé touché. Proposition
mecha / magical girl / cyberpunk / fantasy / chibi / horreur anime /
sport anime (❤️ Nabil, pas d'ordre d'ajouter les 7) : **2 styles
choisis et implémentés en module autonome prêt à brancher** —
`shadowx_styles_equipe4.py` (870 lignes, stdlib uniquement) +
`test_styles_equipe4.py` (33 tests). L'intégration aux 21 styles
existants reste une décision du parent/Nabil.

## Choix : matrice chiffrée (estimation interne, pas des données de marché)

Critères pondérés : audience/rétention 25, monétisation 25,
réutilisabilité cache 20, coût de rendu 15, risque IP/sécurité
inversé 15. Notes /5 par critère, total /100.

| Style proposé | Aud. | Monét. | Cache | Coût | Risque inv. | Total |
|---|---|---|---|---|---|---|
| **animation-chibi** | 5 | 5 | 5 | 5 | 4 | **97** |
| **animation-cyberpunk** | 5 | 5 | 4 | 4 | 3 | **87** |
| fantasy | 4 | 4 | 4 | 3 | 4 | 77 |
| magical girl | 4 | 5 | 4 | 3 | 2 | 76 |
| sport anime | 4 | 3 | 3 | 3 | 4 | 68 |
| mecha | 4 | 4 | 3 | 2 | 2 | 64 |
| horreur anime | 3 | 2 | 3 | 4 | 2 | 55 |

- **Chibi (97)** : famille/enfants (canal Léo & Lila), mascotte de
  boutique (Hivernia), stickers/merch, gag en boucle très
  réutilisable en cache, rendu vectoriel simple, risque faible.
- **Cyberpunk (87)** : ado/adulte gaming/tech/musique (complète le
  chibi au lieu de le doubler), néon facile en cache/vectoriel,
  sponsorisable produits tech/gaming, distinct des 21 styles.
- Écartés pour l'instant : fantasy (générique, recoupe
  ninja/histoire), magical girl (silhouettes iconiques protégées,
  vigilance sexualisation), sport anime (style sport déjà présent,
  saisonnier, droits d'équipes), mecha (rendu coûteux, IP
  robot géant très identifiable), horreur anime (style horreur
  déjà présent, peu d'annonceurs).
- Ces notes sont un jugement interne argumenté, **pas une mesure
  d'audience ni de revenu** : à valider par un test réel si Nabil
  ordonne la production/publication.

## Les 2 templates originaux

Personnages, univers, techniques, dialogues, musiques inventés
pour ShadowX ; inspiration de genre seulement, aucune copie.

### animation-chibi — « Pipo Nuage et la goutte perdue »
Pipo Nuage (bonnet goutte turquoise), Romy (ruban corail),
Biscotte le chat (collier cloche dorée). Techniques : danse des
nuages, parapluie feuille, goutte rebond, arrosoir de rosée.
Musique originale 118 BPM (C–G–Am–F), ambiance `animation-chibi`.
Durée nominale **22,6 s** (plage QC 18–32), **19 plans**.

| Beat daté | Rôle exact | Durée | Contenu |
|---|---|---|---|
| 0,0 s | ouverture-chibi | 3,6 s | Pipo danse au-dessus du jardin (hook) |
| 3,6 s | probleme-mini | 3,6 s | la pousse a soif, goutte perdue |
| 7,2 s | idee-mignonne | 3,6 s | parapluie feuille de Romy |
| 10,8 s | gag-visuel | 4,0 s | « Boing ! » goutte rebond, gros plan 1,35× |
| 14,8 s | entraide | 3,8 s | on partage la rosée, ensemble |
| 18,6 s | fin-douce | 4,0 s | pousse souriante, « demain… en douceur » |

### animation-cyberpunk — « Rive Néon, le signal libre »
Mara, technicienne adulte (veste prisme magenta), Ilan
(casquette circuit cyan), Orbe-7 (anneau lumineux cyan).
Techniques : pas magnétique, clé harmonique, fil d'aurore,
bouclier prisme. Musique originale 132 BPM (Dm–Bb–F–C), ambiance
`animation-cyberpunk`. Durée nominale **23,2 s** (plage QC
20–40), **23 plans**.

| Beat daté | Rôle exact | Durée | Contenu |
|---|---|---|---|
| 0,0 s | opening-neon | 3,8 s | Mara traverse la Rive Néon (hook) |
| 3,8 s | alerte-reseau | 3,6 s | le relais nord s'éteint |
| 7,4 s | infiltration | 3,8 s | réparation **autorisée**, clé harmonique |
| 11,2 s | glitch | 3,8 s | image dédoublée stabilisée en douceur |
| 15,0 s | course-neon | 4,2 s | course sakuga, bouclier prisme, sans blesser |
| 19,2 s | signal-libre | 4,0 s | lumière rétablie pour tout le quartier |

Beats = coupes/captions datées, tolérance de synchro **±0,04 s**
(leçon action pro du 25 déc.) ; le QC vérifie l'alignement beat ↔
début de scène réel, pas la déclaration.

## QC bloquant mesuré (`qc_style` / `assert_qc`)

- **Détection par le contenu** (`detect_style`, `style_candidates`) :
  signature de rôles exacte (score 3) > signal fort (2 : « chibi »,
  « cyberpunk », phrases du genre…) > ≥2 signaux faibles (1 :
  proportions mini + cel-shading, pluie néon + mégacité + glitch…).
  Titre/marque/tags + texte/voix/layout/rôle/tags des scènes,
  normalisés (accents, tirets, ponctuation) ; le bloc déclaré est
  exclu de la détection. Renommer, supprimer le bloc ou déclarer un
  des 21 styles existants (ou l'autre nouveau) = conflit bloquant ;
  contenu chibi+cyberpunk à égalité = ambigu bloquant.
- **Lexique protégé bloquant** : 40 termes communs (Naruto, Dragon
  Ball, Pokémon/Pikachu, Hello Kitty/Sanrio, Doraemon, Sailor Moon,
  Gundam, Ghibli/Totoro…) + 12 chibi (Chiikawa, Rilakkuma,
  Pusheen, Kuromi…) + 18 cyberpunk (Cyberpunk 2077, Night City,
  Edgerunners, Ghost in the Shell, Akira, Blade Runner, Matrix…) =
  **70 termes uniques**, scannés en mots entiers dans **tout** le
  plan (titre, voix, tags, champs cachés, clés comprises), même
  sans style détecté : une copie renommée est rejetée.
- **Structure/rythme mesurés** : rôles exacts 6/6, timeline contiguë,
  hook à 0 s (≤0,5 déclaré), durée dans la plage, scène ≤5,0 s
  (chibi) / 5,5 s (cyberpunk), beats alignés ±0,04 s, BPM et
  transition dans les plafonds, ambiance du style, ≥5 layouts,
  ≥3 caméras (≤1 statique), ≥15 plans (chibi) / ≥18 (cyberpunk),
  ≥2 voix et ≥2 changements, intensité médiane ≥0,45 / ≥0,55,
  apparences des 3 héros stables ≥80 % des scènes, 1 SFX/scène
  offset 0–0,25 s, voix contenue dans sa scène (synchro),
  cel-shading tagué ≥4 scènes, lignes de vitesse ≥2, ≥3 techniques
  déclarées **et** présentes dans les scènes, disclosure IA +
  originalité, hook prochain épisode ≥20 car.
- **Sécurité chibi (tout public)** : age_min 3–7, tout_public,
  aucune imitation dangereuse ni peur intense ; lexique mesuré
  gore/explicite/insultes/peur (« monstre qui dévore »)/
  imitation (« sauter du toit », « suivre un inconnu »…) ;
  proportions-chibi taguées ≥4 scènes, onomatopée de gag et gros
  plan ≥1,25× mesurés, entraide et fin douce mesurées au texte.
- **Sécurité cyberpunk (13+)** : personnages adultes, accès légal,
  aucune instruction de piratage, **flashs ≤3/s + avertissement
  photosensibilité** ; lexique mesuré piratage réel (« voler un
  mot de passe », « contourner la sécurité », ransomware…)/
  gambling/drogue/arme glorifiée ; néon tagué ≥4 scènes, tags
  glitch et sakuga sur leurs scènes, gros plan course ≥1,25×,
  légalité mesurée au texte d'infiltration (autorisée/réparation),
  signal libre mesuré en fin.
- Types invalides = erreurs QC, jamais d'exception ; plan non-dict
  rejeté (fail-closed).

## API / branchement (parent, sur décision)

```python
import shadowx_styles_equipe4 as eq4
plan = eq4.make_plan("animation-chibi")        # ou durs voix [...]
eq4.assert_qc(plan)                            # bloque si défaut
patch = eq4.registration_patch()               # copies profondes
# patch["STYLE_SPECS"] -> shadowx_qc.STYLE_SPECS
# patch["DEMOS"]       -> shadowx_styles.DEMOS
# patch["AMBIANCES"]   -> shadowx_audio_pro.AMBIANCES
# patch["BEATS"]       -> beats datés nominaux
```

Formes compatibles avec l'existant (`STYLE_SPECS`, `DEMOS` tuples
rôle/layout/tags/texte/voix/SFX, `AMBIANCES` accords MIDI,
`style_defaults`, plan type `make_plan`). Reste à faire côté
partagé le jour du branchement (non fait ici, hors périmètre) :
brancher `qc_style` dans `qc_plan`, checks auto-learn
`style_animation_chibi` / `style_animation_cyberpunk`, rendu
`frame()` par style, démo vérifiée + planche relue par style,
exposition agents. Aucune collision d'id avec les 21 styles
(testé : fusion simulée 21 → 23).

## Tests (mesurés le 26 déc. 2026)

`python3 test_styles_equipe4.py` → **33 tests, OK, ~0,7 s**.
Couverture : templates sains acceptés (QC 0 erreur, beats/durées/
plans/BPM chiffrés), durées voix variables conformes, déterminisme
et isolation des copies ; détection renommé/sans bloc/titre seul/
signaux faibles, non-détection à 1 signal faible, conflits et
ambiguïté ; **rejet protégé** : 12 termes × titre, voix, tags,
champ caché, copie renommée sans déclaration, accents/tirets,
déclarations copie/protected_ip/ai_disclosed fausses ; sécurité
gore/insulte/imitation (chibi), piratage/gambling/flashs/âge/
légalité (cyberpunk), explicite (les deux) ; structure rôles/
beat désaligné +0,5 s/durée/BPM/ambiance/disclosure/tags/
apparence/plans/voix/intensité/SFX/marqueurs gag-glitch-sakuga ;
types invalides sans crash, patch sans collision, module stdlib
uniquement (vérifié par AST), ampleur du lexique (≥40/≥45).
`python3 shadowx_styles_equipe4.py` → chibi 22,6 s/19 plans/
118 BPM/QC 0 ; cyberpunk 23,2 s/23 plans/132 BPM/QC 0.
QC d'un plan ≈ 14 ms sur ce CPU partagé.

## Limites honnêtes

- **Pas de démo vidéo** : volontaire (tâche = templates + QC ;
  le rendu partagé ne connaît pas ces styles). Aucun QC vidéo
  mesuré (LUFS, synchro réelle, dHash, frames) et aucun jugement
  visuel : ne pas annoncer « pro/sans faute » avant démo rendue,
  planche relue et validation de Nabil.
- Lexique fermé = filet, pas preuve exhaustive d'originalité
  (une copie visuelle sans nom protégé passerait) : relecture
  humaine requise, comme pour animation-ninja.
- Flashs/photosensibilité et proportions chibi : déclarés + tagués,
  pas mesurés sur frames rendues.
- Scores de choix = estimation interne ; rentabilité réelle non
  mesurée (0 publication, 0 vente sur ces styles).
- Voix Edge = service Microsoft non officiel : manifeste
  commercial bloqué, comme le reste de ShadowX, tant que la voix
  n'est pas remplacée/licenciée.
- Si `qc_style` de ce module est branché sur **tous** les plans,
  tout terme protégé (ex. mention Pikachu dans une news) sera
  bloqué partout : choix d'intégration du parent — branchement
  recommandé sur les plans animation, ou global en connaissance
  de cause.
