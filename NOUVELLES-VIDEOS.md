# ShadowX fabrique de nouvelles vidéos (28 déc. 2026)

Exigence Nabil : « Il faut qu'il soit capable de faire ça. »

## Maintenant : oui, immédiatement, en local
`python3 shadowx_new_video.py "combat sur une plage au coucher du soleil" --seed 1`

- Aucun GPU, aucune clé API, aucun navigateur, 0 €.
- Le prompt est analysé (lieu, action, moment, personnages), une scène
  **nouvelle** est composée et rendue image par image : décor en
  parallaxe, personnages articulés avec visage, chorégraphie
  (combat / danse / marche / conduite / salut), caméra, particules,
  musique synthétisée à -14 LUFS. **Aucun pixel ne vient du cache** —
  c'est de la génération, pas du montage.
- Lieux (v7) : plage, ville, forêt, désert, montagne, route,
  bibliothèque, souk, café, cuisine ; actions : combat, danse,
  marche, conduite, salut, course, lecture.
- Seed différent = vidéo différente (personnages, palette, caméra) ;
  même prompt + même seed = doublon refusé par le registre.
- QC mesuré à chaque fabrication : 1280×720, durée, audio présent,
  1re frame lumineuse (aucun fondu d'ouverture), mouvement entre
  frames. Pilote visible + ceinture + mains au volant si véhicule ;
  gens visibles si lieu peuplé ; aucun logo/plaque.
- Chaque vidéo nourrit le cache en quarantaine QC (feed v5), jamais
  servable avant verdict.
- Style humain maximal (v2, 28 déc. 2026) : proportions humaines,
  membres fuselés ombrés, visage détaillé (yeux/iris/pupille/reflet,
  sourcils, nez, lèvres, oreille, mâchoire, pommettes, clignement,
  regard vers l'adversaire), cheveux en mèches avec balancement,
  mains avec doigts/phalanges, vêtements à plis/col/ceinture/chaussures
  à lacets, respiration, transfert de poids, lumière rasante chaude,
  ombre de contact floue, rendu x2 antialiasé, étalonnage couleur.
  **Humain 2D détaillé, étiqueté** — jamais vendu comme photoréaliste.

## Preuves du 28 déc. 2026
- `exports/nouvelles-videos/combat-plage-seed16.mp4` — 8,0 s, 720p,
  QC OK, mouvement 14,82, loudness mesurée -14,71 LUFS / TP -1,57,
  planche QC relue (combat lisible, plage peuplée, visages visibles).
- `combat-plage-seed2.mp4` — même prompt, seed différent, hash différent.
- `conduite-route-seed7.mp4` — pilote visible, ceinture, mains au volant.
- Fabrication mesurée : ~17 s de calcul pour 8 s de vidéo 720p.

## Photoréaliste : la deuxième voie, déjà construite
Nouveau visage photoréaliste = Wan2.2 sur Kaggle GPU gratuit headless
(`shadowx_generation_worker.py`, batch automatique), dès que Nabil
dépose son jeton Kaggle dans `~/.kaggle/` (jamais en chat) ; Flow/Gemini
pour les clips héros. Le routeur expose les deux voies :
`shadowx_generation_worker.py doctor` → `can_fabricate_new_videos: true`.
Rien publié sans oui explicite.

## Exposé aux agents (MCP / REST / CLI, 28 déc. 2026)
- Outil MCP **`shadowx_new_video`** (16e outil) : `prompt` + `consent=true`
  requis, `seed` et `duration` (3-10 s, défaut 6) optionnels. Identique en
  REST (`POST /v1/new-video`, OpenAPI généré) et CLI
  (`python3 shadowx_agent.py new-video "combat plage" --consent`).
- Même porte que les autres rendus : `allow_render: true` du propriétaire
  dans `data/agent-permissions.json` + `consent: true` par appel ; sinon
  refus explicite `permission_denied` / `consent_required`.
- Un seul rendu à la fois (CPU) : appel concurrent = erreur `busy`.
  Calcul mesuré ~5 s par seconde de vidéo 720p (6 s ≈ 30 s).
- Retour : chemin confiné `exports/agent/new-<action>-<lieu>-seed<N>-<hash>.mp4`,
  SHA-256, QC mesuré, spec étiquetée humain 2D non photoréaliste,
  `paid=false`, `published=false`, feed cache en quarantaine.
  Même prompt+seed = doublon refusé (`generation_refused`).
- Les agents distants (Claude/ChatGPT via MCP web) voient l'outil dès le
  déploiement du code sur le serveur. Ancienne liste d'outils en cache
  sans `shadowx_new_video` : `shadowx_generate` fabrique le même MP4
  local immédiat (état `go_local_video`, `download_url` signé 24 h)
  en plus du job L3 — corrigé et prouvé sur le VPS le 28 déc. 2026.
  Aucun outil de publication.


## Style 3D volumétrique (28 déc. 2026 soir)

Retour Nabil « pourquoi c'est aussi basic / 3d ou autre style » : moteur `shadowx-new-video-3`, style par défaut `3d-volumetrique` — perspective point de fuite au sol, bâtiments extrudés 3 faces, bibliothèque des étoiles (étagères, fenêtre étoilée, parquet en perspective, lampes), ombrage cylindrique des membres + sphérique du visage, ombre portée allongée, brume de profondeur, bloom, premier plan flou/bokeh, dolly-in caméra 1,00→1,13, foulée réduite. Prompt « 2D / dessin animé » = ancien style plat. Honnête : 3D stylisée CPU, pas du maillage GPU/Pixar ni photoréaliste (Kaggle/Wan ou Flow).

## Style humain-max (28 déc. 2026 soir)

Retour Nabil « style humain » après la démo 3D : moteur `shadowx-new-video-4`, style par défaut `humain-max`. Personnage grand dans le cadre (562 px en solo), proportions ~6,3 têtes, marche biomécanique (hanches/épaules en contre-rotation, bras opposés aux jambes, flexion genoux en phase oscillante, coudes fléchis, bob vertical, inclinaison talon/pointe, chaussure décollée en oscillation), articulations 3/4, membres musclés fuselés, mains proportionnées, visage affiné (orbites, paupières, mâchoire, bouche douce, yeux symétriques selon direction), genre explicite du prompt respecté (femme/homme), tissu à coutures/ourlet/grain, lumière clé/remplissage/rasante discrète, rendu x3 antialiasé, dolly ancré bas (pieds jamais coupés). Prompt « 3D » = `3d-volumetrique`, « 2D » = plat. Honnête : humain stylisé CPU, pas photoréaliste (Kaggle/Wan ou Flow).

## Beau et sensé (v5, 28 déc. 2026 soir)

Retour Nabil sur la démo humain-max : 😢 « pas jolie ni sensée » — marche
sur place sur un tapis ovale, livres arc-en-ciel criards, bandeau titre,
aucun but. Moteur `shadowx-new-video-5` : récit lisible en
bibliothèque (elle traverse vers un livre qui brille, le prend,
l'ouvre, les étoiles montent des pages vers la fenêtre), profil
élégant en robe longue (plus de visage frontal), palette feutrée
(livres et tenues désaturés), tapis couloir en perspective, lumière
chaude, titre serif discret sans bandeau, audio doux adapté
(arpège + nappe, scintillement à l'ouverture, -14,1 LUFS mesuré).
Marche générale : traverse le cadre dans un sens, plus de sur-place
en aller-retour. Démo vérifiée :
`exports/agent/new-bibliotheque-histoire-seed280402.mp4` (8,0 s,
1280×720, QC 5/5, planche `qc-bibliotheque-histoire.jpg` relue,
cache `pending_qc`). Honnête : animation stylisée CPU, pas
photoréaliste ; verdict qualité à Nabil. Pas déployé VPS/GitHub.

## Cinéma pictural (v6, 28 déc. 2026 soir)

Retour Nabil « vous pouvez encore améliorer à maximum » après la
v5. Moteur `shadowx-new-video-6` : récit bibliothèque en 5 temps
(traverser, s'arrêter regarder, tendre le bras, ouvrir, étoiles en
spirale qui dessinent une constellation dans la fenêtre),
géométrie du bras atteignable, lumière du livre sur le visage,
robe profonde à plis courbes et voile, cheveux ondulés derrière le
corps, profil raffiné, voie lactée + lune croissant décalée,
étagères feutrées (piles, vases, échelle), reflet de fenêtre au
sol, bloom + vignette + grain fin, audio bibliothèque **stéréo**
(arpège panoramique, nappe désaccordée, scintillement à
l'ouverture). Scènes générales : marche moins croisée, yeux moins
écarquillés, grain cinéma. Démo vérifiée :
`exports/agent/new-bibliotheque-cinema-seed280602.mp4`, planche
`qc-bibliotheque-cinema.jpg` relue, cache `pending_qc`. Honnête :
animation picturale CPU, pas photoréaliste (Kaggle/Wan ou Flow) ;
verdict qualité à Nabil. Pas déployé VPS/GitHub.

## Souk, café, cuisine + course et lecture (v7, 28 déc. 2026 soir)

Élargissement sans casser la v6. Moteur `shadowx-new-video-7` :
10 lieux (plage, ville, forêt, désert, montagne, route,
bibliothèque, **souk, café, cuisine/maison**) et 7 actions
(combat, danse, marche, conduite, salut, **course, lecture
assise**). Décors nouveaux au niveau v6 : ruelle de souk
(façades en perspective, arche lumineuse au fond, étals à
auvents rayés feutrés en parallaxe, lanternes, pavés qui
défilent), café chaud (fenêtre et store, comptoir, étagères,
lampes suspendues, parquet, tapis), cuisine sauge-crème
(fenêtre du matin, placards, casserole qui fume, carrelage).
Foule visible dans les lieux peuplés (flâneurs au souk,
clients assis + serveur au café, passants en ville, baigneur
à la plage). Récits but → action → conséquence : courir en
travelling à travers le souk (foulée et défilement du sol
synchronisés, poussière aux pieds), décélérer devant l'étal
d'oranges, saluer le marchand qui répond, orange à la main ;
lire assis au café ou en cuisine (chaise, table, tasse qui
fume, page tournée toutes ~2,6 s, scintillement). Audio
**stéréo** pour les nouveaux lieux/actions (souk/course :
pincé + darbuka stylisée + murmure de foule ; café/lecture :
arpège doux + tintement de tasse + page ; cuisine : chaud +
mijotage). Parse toujours en mots entiers, négations par
clause (« pas de course, marche au souk », « elle ne court
pas », « no running, reading in a cafe ») ; « marché » n'est
un lieu qu'en locution (« au marché »), jamais l'action
marche. Logique : véhicule = route (pilote visible), pas de
course/conduite en bibliothèque. Même prompt+seed = doublon
refusé (le hash inclut la version du moteur : une vidéo v6
peut être refabriquée en v7), seed différent = vidéo
différente, cache en quarantaine `pending_qc`, 0 €, rien
publié. Honnête : animation picturale CPU, pas
photoréaliste (Kaggle/Wan ou Flow) ; verdict qualité à
Nabil. Pas déployé VPS/GitHub.
Démo v7 vérifiée : `exports/nouvelles-videos/course-souk-seed280701.mp4`
(7,0 s, 1280×720 24 ips, audio AAC stéréo 48 kHz, QC 5/5,
mouvement 33,45, 1re frame luminosité 132,6, -14,28 LUFS /
TP -2,74 dBTP mesurés, planche `qc-course-souk-seed280701.jpg`
relue : course dans le souk peuplé, arrivée à l'étal, marchand
qui répond, orange en main ; cache `pending_qc`).
