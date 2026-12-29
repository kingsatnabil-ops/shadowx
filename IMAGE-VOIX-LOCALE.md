# ShadowX image + voix locales (28 déc. 2026)

Ordre Nabil : « Oui » à image locale + voix locale, après
« ShadowX soit capable de le faire tous seul », « Pas les anciens
répété », « nouvelles images », « raisonnable ». 0 €, rien publié,
aucun service en ligne, aucun Gemini.

## Ce qui est ajouté
- **Image locale** : stable-diffusion.cpp (MIT) compilé CPU sous
  `tools/image-locale/` + modèle GGUF quantifié local. Le
  documentaire génère **une image nouvelle par chapitre**
  (prompt propre au chapitre, seed propre), QC nouveauté dHash
  bloquant entre chapitres (≥ 12/64), puis caméra lente
  (zoom/panoramique) + titre + sous-titres exacts.
  Étiquette honnête : **image générée locale animée, pas un clip
  vidéo natif** et pas une garantie photoréaliste — qualité jugée
  sur les frames, verdict à Nabil.
- **Voix locale** : Piper CPU (programme séparé) sous
  `tools/voix-locale/`, voix française locale. Un segment par
  chapitre, **texte exact des sous-titres**, calé au début du
  chapitre, musique baissée dessous, loudnorm -14 LUFS.
  Jamais de clonage, jamais la voix d'un personnage cache.
- Module fournisseur : `shadowx_image_voix_locale.py`
  (`doctor` / `voix` / `image`), découverte locale seulement,
  aucun téléchargement, refus explicite si outil absent.
- Documentaire v3 : `--image locale --voix locale` (défauts
  inchangés : pictural + sous-titres/musique).

## Usage
```
python3 shadowx_image_voix_locale.py doctor
python3 shadowx_documentaire_autonome.py egypte --seed 1 --duration 90 --image locale --voix locale
python3 shadowx_documentaire_autonome.py maroc --seed 2 --duration 36 --format vertical --image locale --voix locale
```

## État mesuré le 28 déc. 2026 au soir
- **Voix locale FONCTIONNE** : Piper 1.9.3 (GPL-3.0-or-later,
  programme séparé, venv isolé 278 Mo) + voix
  `fr_FR-siwis-medium` (61 Mo, dataset SIWIS **CC-BY 4.0**,
  commercial avec attribution ; réserve : base hifi_tts_92 du
  fine-tuning non documentée dans la carte). Synthèse mesurée
  ~2-4 s par segment, RAM ~287 Mio, 22 050 Hz mono ré-échantillonné
  48 kHz au mixage. Démo vérifiée :
  `exports/documentaire-autonome/documentaire-egypte-voix-locale-seed281947.mp4`
  — 60,0 s, 1280×720, voix FR par chapitre (texte exact des
  sous-titres), QC nouveauté 20/64, loudness mesuré
  -14,85 LUFS / TP -1,45. Ne pas redistribuer le venv Piper
  embarqué (GPL moteur) sans décision.
- **Image locale BLOQUÉE, pas installée** : stable-diffusion.cpp
  cloné (MIT) sous `tools/image-locale/` (233 Mo, checkout
  incomplet) mais **compilation/exécution du code cloné refusée
  par le contrôle de risque sans accord explicite de Nabil**, et
  **quota disque workspace dépassé** pendant le téléchargement du
  modèle SD1.5 Q4_0 GGUF (1 494 Mio, licence
  `creativeml-openrail-m`, second-state/stable-diffusion-v1-5-GGUF ;
  fichier partiel supprimé). Le branchement documentaire
  `--image locale` est codé et testé (prompts 30 chapitres, QC
  dHash, caméra, refus explicite si moteur absent) ; dès accord
  de Nabil + quota libéré : re-checkout sparse, build CPU -j2,
  modèle, mesure temps/qualité avant toute promesse.

## Limites honnêtes
- CPU 4 cœurs : génération image lente (mesurée, pas estimée) ;
  réserver les steps élevés aux chapitres clés si besoin.
- Le vrai clip photoréaliste natif reste Wan/Kaggle GPU gratuit
  dès le jeton déposé par Nabil (voie sécurisée, jamais en chat).
- Droits : modèle image et voix selon leurs licences lues à
  l'installation ; usage commercial seulement si la licence le
  permet, sinon quarantaine comme le reste du cache.

## Tentative du 28 déc. 2026 au soir (autorisation donnée)
- Nabil a répondu « Ok » à « Autorises stable-diffusion.cpp +
  modèle 1,5 Go ? » puis « Ok » à « J'ajoute tout ? ».
- Malgré cela, le contrôle de risque d'exécution a de nouveau
  bloqué le traitement du code cloné (checkout, compilation,
  exécution interdits sans nouvel accord explicite face à cet
  avertissement précis). Aucun contournement tenté.
- État vérifié ce soir-là : doctor `image_locale.available=false`
  (aucun binaire, `tools/image-locale/models/` vide),
  `voix_locale.available=true` (Piper + siwis) ; clone présent
  233 Mo ; workspace 112 Go, disque 45 Go libres (150 Go) ;
  RAM 7,8 Gio, ~0,6 Gio disponible au moment du contrôle
  (agents parallèles). Aucun fichier supprimé : les gros dossiers
  du workspace sont des projets/vidéos du user, pas des caches
  régénérables évidents. Aucune image générée, aucun modèle
  téléchargé, 0 €, rien publié.
- Reste prêt dès levée du blocage : re-checkout sparse, build
  CPU -j2, modèle SD1.5 Q4_0 GGUF (~1,5 Go), image test Égypte,
  mesure temps/RAM/qualité, doctor `available:true`, documentaire
  court `--image locale --voix locale`, QC dHash.

## Installation réelle du 28 déc. 2026 au soir (confirmation explicite)
- Nabil a confirmé face à l'avertissement précis (« Confirme
  compiler code cloné ? » → « Ok », 22:05 UTC).
- stable-diffusion.cpp compilé CPU : commit `400a530`
  (master-1352), ggml `1b15aef`, CMake Release, `-j2`,
  WebP/WebM/OpenSSL désactivés, PCH désactivé. Build ~18,5 min
  sur cette machine partagée. Binaire conservé :
  `tools/image-locale/sd-cli` (48 Mo) + licence MIT à côté.
  Arbre source/build supprimés après compilation pour le quota
  (re-clonable au commit ci-dessus).
- Modèle téléchargé : `second-state/stable-diffusion-v1-5-GGUF`,
  fichier `stable-diffusion-v1-5-pruned-emaonly-Q4_0.gguf`,
  1 566 768 416 octets, licence `creativeml-openrail-m`,
  sous `tools/image-locale/models/`.
- Quota home plein : libérés uniquement des régénérables —
  cache pip http (1,1 Go), assets/docs du clone, arbre source
  après build, sorties bench ShadowX (125 Mo). Aucun projet
  utilisateur supprimé. Le quota reste très tendu : surveiller
  avant tout gros téléchargement.
- Doctor vérifié : `image_locale.available=true`,
  `voix_locale.available=true`, 0 €, rien publié.
- Image test Égypte générée localement, sans Gemini :
  `exports/image-locale-test/egypte-test-seed280701.png`,
  512×512, 20 steps, seed 280701, **1 046 s (~17,4 min)**
  mesurées. QC visuel honnête : **qualité faible** — désert
  orange, deux masses ovales, une silhouette minuscule,
  pyramide partielle ; pas d'ouvriers, pas de traîneau, pas de
  Nil ni palmiers. SD1.5 Q4_0 sur CPU partagé = preuve
  d'autonomie, pas qualité documentaire. Ne pas présenter
  comme photoréaliste ni pro ; verdict à Nabil.
- Conséquence pratique : un documentaire 6 chapitres en
  `--image locale` à 640×360/20 steps prendrait de l'ordre de
  1 h+ de calcul et resterait faible visuellement. Réduire
  steps/taille accélère mais dégrade encore. Le photoréaliste
  raisonnable reste Gemini/Flow ou Wan/Kaggle GPU gratuit ;
  l'image locale est un secours autonome étiqueté.

## Amélioration image locale (28 déc. 2026, « Réglé ça »)
- Retour Nabil sur l'image test faible (masses oranges, aucun
  ouvrier) : causes = modèle de base SD1.5 Q4_0 + sampler
  euler_a par défaut + prompt trop chargé + 640x360 non natif.
- Correctifs codés dans `shadowx_image_voix_locale.py` :
  preset pro SD1.5 = DPM++ 2M + Karras, 28 steps, CFG 7.5 ;
  prompt renforcé automatiquement (highly detailed, sharp
  focus, natural light, documentary photography) ; négatif fort
  (worst quality, bad anatomy, cartoon, orange blobs…) ;
  format 640x384 (multiple de 64). Documentaire branché dessus
  (steps = preset modèle par défaut).
- Preset LCM prêt : si le modèle installé contient « lcm »,
  sampler lcm, 8 steps, CFG 2.0 (modèle distillé, sinon brûlé).
- Cible modèle : DreamShaper 8 LCM officiel Lykon
  (`Lykon/dreamshaper-8-lcm`, DreamShaper8_LCM.safetensors
  2 133 804 992 octets, SHA-256
  a4f3e1526c5dc4fcbe342f5c410d83ae202c7a415fcefcbb92e0f93fcd0a87c3,
  licence creativeml-openrail-m) converti en GGUF par sd-cli :
  meilleur fine-tune + 8 steps au lieu de 28.
- Résultat mesuré 28-29 déc. 2026 : v2 réglages pro sur ancien
  modèle = pyramides nettes ciel bleu mais aucun ouvrier, 24 min
  10 s (640x384, 28 steps). Modèle remplacé par DreamShaper 8
  LCM officiel Lykon (SHA-256 vérifié ci-dessus, ancien SD1.5
  Q4_0 supprimé car régénérable + quota plein ; cache npm
  régénérable libéré, aucun projet utilisateur touché).
  fp16 brut = échec allocation workspace ; `--type q8_0` +
  `--vae-tiling` codés dans generate_image pour .safetensors.
  v3 LCM 8 steps CFG 2, même prompt/seed : ouvriers visibles
  tirant un traîneau, pyramides, ciel bleu, 9 min 03 s mesurées
  (640x384). Image : exports/image-locale-test/
  egypte-v3-dreamshaper-lcm-seed280701.png. Limite honnête :
  personnages petits/stylisés, pas de palmiers, bloc discret —
  nettement mieux que les masses oranges, pas photoréaliste pro,
  verdict à Nabil. Documentaire 6 chapitres ~55 min de calcul
  image au lieu de ~2 h 30.
