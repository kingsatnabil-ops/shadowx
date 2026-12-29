# ShadowX documentaire autonome — nouvelles images, tout seul

Exigence Nabil (28 déc. 2026 soir) : « Moi je veux que shadowx soit
capable de le faire tous seul », « Pas les anciens répété »,
« nouvelle images », « raisonnable ».

## Réglé : ShadowX fabrique seul, sans Gemini
`python3 shadowx_documentaire_autonome.py egypte --seed 280701 --duration 90`

- **Aucun Gemini, aucun navigateur, aucune clé, aucun GPU, 0 €.**
  Chaque chapitre est composé et rendu localement (CPU, PIL+ffmpeg) :
  lieu, personnages, palette, caméra et action propres au chapitre.
  Aucun pixel ne vient du cache ni d'un clip externe.
- **Jamais les anciens répétés, prouvé** : QC nouveauté bloquant par
  empreinte perceptuelle (dHash) entre chapitres — distance minimale
  exigée 12/64, mesurée 22/64 sur la démo seed 280701. Si deux
  chapitres se ressemblent trop : refus, pas de recadrage déguisé.
- Registre anti-doublon : même sujet + seed + durée = refus explicite.
- Seed différent = nouvelles personnes/compositions.
- Sous-titres exacts incrustés + SRT, musique d'ambiance synthétisée
  stéréo, loudnorm mesuré -13,97 LUFS / TP -4,48 sur la démo.

## Démo vérifiée (28 déc. 2026)
`exports/documentaire-autonome/documentaire-egypte-autonome-seed280701.mp4`
— 90,0 s, 1280×720, 24 fps, 8,2 Mo, 6 chapitres de 15 s : aube sur
le Nil (felouque), carrière, traîneau tiré aux cordes, rampe (bloc
qui monte), scribe, village le soir. Planche QC relue :
`exports/documentaire-autonome/qc-egypte-autonome-seed280701.jpg`.
Rendu mesuré ~91 s de calcul pour 90 s de vidéo.

## v2 (28 déc. 2026 soir, volet A) : 5 sujets + vertical 9:16
`python3 shadowx_documentaire_autonome.py maroc --seed 281201 --duration 36 --format vertical`

- **5 sujets, 6 chapitres chacun**, personnages/palettes/musique
  propres : `egypte` (pyramide), `ocean` (surface, récif, tortue,
  épave, abysses, remontée), `espace` (lancement, orbite, station,
  Lune, rover, retour), `montagne` (vallée, camp, glacier, arête,
  sommet, descente), `maroc` (médina, souk, potier, tisserand,
  kasbah, thé sur le toit). Plongeurs, astronautes, cordées et
  artisans sont dessinés par le moteur, jamais repris du cache.
- **Vertical 9:16** (`--format vertical`, 720×1280) : scène entière
  non recadrée (aucune personne coupée), fond flouté plein cadre,
  titre + points de progression en haut, sous-titres grands en bas,
  étiquette « pictural CPU · non photoréaliste » incrustée.
  Paysage 1280×720 inchangé (`--format paysage`, défaut).
- **QC nouveauté bloquant conservé** (dHash ≥ 12/64 entre
  chapitres) : mesuré seed 7 — egypte 20, ocean 19, espace 20,
  montagne 21, maroc 22. Anti-doublon renforcé : le registre stocke
  empreintes de chapitres et de personnages ; personnes déjà
  fabriquées ou chapitre quasi identique (distance ≤ 2) = refus.
- **Voix : aucun TTS local gratuit sur la machine** (vérifié le
  28 déc. : piper/espeak/festival/flite absents ; edge-tts est un
  service en ligne, pas autonome) → narration en sous-titres
  exacts incrustés + SRT + musique synthétisée par sujet,
  loudnorm -14 LUFS. `doctor` rapporte `local_tts: null`.
- Tests : 9/9 (harnais stdlib fournissant tmp_path/monkeypatch,
  pytest absent de la machine), dont QC des 5 sujets et build
  vertical océan.

### Démo v2 vérifiée
`exports/documentaire-autonome/documentaire-maroc-autonome-seed281201-vertical.mp4`
— 36,0 s, 720×1280, 24 fps, H.264 + AAC 48 kHz stéréo, 3,0 Mo,
QC nouveauté min 21/64, loudness mesuré -13,96 LUFS / TP -4,53,
planche QC extraite du MP4 et relue :
`exports/documentaire-autonome/qc-maroc-vertical-seed281201.jpg`.
Rendu 2 min 24 pour 36 s en vertical (flou plein cadre ; optimisé
depuis sur image réduite, ~2,6 s pour 24 frames). Doublon même
seed/format/durée refusé en CLI (exit 1). Rien publié, 0 €.

## Limite honnête
Animation picturale CPU étiquetée, **pas photoréaliste** : aucun
moteur local sans GPU ne produit de vrais humains photoréalistes.
Cette voie autonome règle « nouvelles images tout seul, sans
répétition » ; le photoréaliste autonome reste Wan2.2 sur Kaggle GPU
gratuit dès que Nabil dépose son jeton (voie sécurisée, jamais en
chat), puis même pipeline chapitres/QC nouveauté. Rien publié sans
oui explicite.

## v3 (28 déc. 2026 soir) : voix locale + branchement image locale
`--voix locale` FONCTIONNE (Piper FR siwis, CC-BY 4.0, segment par
chapitre, texte exact des sous-titres, musique baissée, loudnorm) :
démo Égypte 60 s seed 281947, -14,85 LUFS / TP -1,45, QC 20/64.
`--image locale` est codé (1 image nouvelle/chapitre
stable-diffusion.cpp CPU, QC dHash, caméra lente) mais le moteur
n'est PAS installé : compilation du code cloné en attente d'accord
explicite de Nabil + quota disque workspace dépassé. Détail :
`IMAGE-VOIX-LOCALE.md`. Défauts inchangés (pictural, sous-titres).
