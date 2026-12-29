# ShadowX « ajoute tout » — récapitulatif du 28 déc. 2026 au soir

Photo prise le 2026-12-28 à 21:53 UTC, côté registre/catalogue/pack
local. **0 € dépensé, rien publié sur GitHub, aucun achat, aucun
déploiement VPS dans ce pas** (des agents parallèles modifiaient le
code documentaire/image/auto-apprentissage au même moment : déployer
ou reconstruire le pack alors aurait figé un état incohérent).

## Chiffres mesurés (relus dans les registres, pas estimés)

- **Skills locaux** (`data/agent-skills/index.json`) : **66 au total,
  66 actifs, 0 en quarantaine**. Avant ce pas : 61 (60 actifs,
  1 quarantaine). Sources : agentic-awesome-skills 24, muse-lot2 13,
  muse-lot1-analyse 12, muse 14, muse-volet-c 3. Catégories :
  technique 25, montage 9, voix 7, qc 6, distribution 6, scénario 5,
  style 4, personnage 2, prompt 2.
- **Cache** (`data/index.json`, revérifié) : **140 templates,
  123 clips, 140 previews**. Statuts templates : variant_cache 93,
  prompt_pret_a_generer 24, method_template 18,
  mp4_reel_extrait_exemple 4, mp4_reel_exemple_personnalise 1.
  Aucun clip servable tant que droits/QC ne sont pas attestés
  (inconnu = bloqué, quarantaine).
- **Auto-apprentissage** (`data/auto-apprentissage.json`, 21:53 UTC,
  évolue à chaque génération) : 68 événements, 66 générations,
  2 usages, 58 succès, 0 échec enregistré, 16 recettes, 5 leçons,
  66 empreintes, `paid=false`, `published=false`.
- **Tests présents** : 86 fichiers `tests/test_*.py`, 762 fonctions
  de test comptées. Résultats connus rapportés dans les docs du soir
  (non relancés ici, code en cours de modification par les agents
  parallèles) : documentaire autonome 9/9, raisonnement 8/8,
  QC logique pro 10/10, defect solutions 10/10, fournisseurs GPU
  15/15, generation worker Kaggle 13/13.
- **Pack GitHub local** (`exports/github-pack/`, construit 21:38 UTC) :
  469 fichiers, 2 694 842 octets, 60 skills, scan secrets 0,
  `published=false`, `paid=false`. **Périmé** par rapport au registre
  actuel (66 skills) et au code du soir : à reconstruire une fois le
  code stabilisé, avant toute publication (qui reste soumise au oui
  explicite de Nabil).

## Fonctionne

- **Registre skills alimenté sans doublon** via le mécanisme existant
  `shadowx_skills.feed_skill` (QC structure/secrets/injection,
  dédup SHA-256) : 5 nouveaux skills actifs v1 —
  `documentaire-autonome-anti-repetition`, `voix-locale-piper`,
  `image-locale-cpu` (étiquette honnête : bloqué, voir ci-dessous),
  `auto-apprentissage-chaque-generation`, `routage-fournisseurs-gpu`
  — et `raisonnement-logique-maximum` corrigé en **v2 active**
  (il était en quarantaine QC pour structure incomplète : les
  instructions ne disaient pas quand l'utiliser).
- **Documentaire autonome CPU** : 5 sujets (Égypte, océan, espace,
  montagne, Maroc), 6 chapitres chacun, paysage 1280×720 et vertical
  720×1280, QC nouveauté dHash bloquant (≥ 12/64 ; mesuré 19–22),
  registre anti-doublon, sous-titres exacts + SRT, loudnorm ≈ -14
  LUFS. Étiquette honnête : pictural CPU, non photoréaliste.
  Détail : `DOCUMENTAIRE-AUTONOME.md`.
- **Raisonnement logique maximum** : gate pré-rendu bloquant
  (21 implications en cascade, 13 contradictions, anachronismes,
  14 chaînes causales, score 0–100 + plan de réparation) ; les
  5 sujets documentaire passent GO 100/100. Détail :
  `RAISONNEMENT-LOGIQUE.md`.
- **Voix locale Piper** : `doctor` du 28 déc. au soir =
  voix disponible (Piper CPU programme séparé, voix FR siwis
  CC-BY 4.0), démo Égypte 60 s vérifiée (-14,85 LUFS / TP -1,45,
  QC nouveauté 20/64). Jamais de clonage. Détail :
  `IMAGE-VOIX-LOCALE.md`.
- **Auto-apprentissage chaque génération** : registre actif
  (chiffres ci-dessus), recettes/empreintes/leçons relus avant
  génération pour refuser les doublons.
- **Routage fournisseurs** : `shadowx_fournisseurs_gpu.py`
  catalogue/doctor/plan, gratuit d'abord, `paid=false` par défaut.
  Détail : `FOURNISSEURS-GPU.md` (corrigé ce soir : ligne local CPU
  à jour documentaire + Piper + image bloquée).

## Prêt (en attente d'un geste ou d'une stabilisation)

- **Voie Kaggle photoréaliste** : CLI installé, package de validation
  1 clip construit/validé, 15 jobs L3 en attente (5 éligibles TI2V
  muet, 10 bloqués dialogue/lip-sync routés Gemini/Flow), quota
  registre plein (1 800 min). Reste : jeton déposé par Nabil via la
  voie sécurisée, jamais en chat. Aucun run Kaggle prouvé.
  Détail : `KAGGLE-PHOTOREALISTE.md`.
- **Pack GitHub** : construit et scanné (0 secret), non publié,
  à reconstruire après stabilisation du code (66 skills + docs du
  soir), publication seulement sur oui explicite de Nabil.
- **Déploiement VPS** : volontairement pas fait dans ce pas
  (code en modification parallèle) ; à faire une fois, proprement,
  quand les agents documentaire/image/auto-apprentissage ont fini.

## Catalogué seulement (rien installé, rien exécuté)

- **RAEA** (Rust + Bevy) : GPU Vulkan requis, licence FSL-1.1-ALv2
  source-available **non-OSI**, aucun code copié ; audit + relecture
  licence avant tout usage réel.
- **Pistes GitHub** (`GITHUB-AIDE-SHADOWX.md`, corrigé ce soir :
  état réel du plan d'intégration) : Kokoro (voix, remplacé en
  pratique par Piper), PySceneDetect, OpenTimelineIO, Manim,
  BlenderProc, WanGP/LTX/CogVideo/SkyReels/MuseTalk dès GPU gratuit,
  RIFE pleine résolution seulement. Licences restreintes écartées :
  FLUX dev, XTTS-v2, F5-TTS, Wav2Lip, Demucs poids.
- **16 outils cartoon + 24 skills AAS sélectionnés réécrits** :
  déjà au registre/catalogue, aucun import massif.

## Bloqué (raison explicite, pas de promesse)

- **Image locale CPU** : branchement `--image locale` codé et testé
  (1 image nouvelle/chapitre, QC dHash, refus explicite si moteur
  absent), mais moteur stable-diffusion.cpp **non compilé ni
  exécuté** : compilation du code cloné en attente d'accord explicite
  de Nabil + quota disque workspace dépassé (modèle partiel
  supprimé). `doctor` : image indisponible. Étiquette honnête :
  image générée locale animée, pas un clip natif, pas de garantie
  photoréaliste.
- **Higgsfield** : bloqué tant que « 30 days for $0 » n'est pas
  visible dans le propre compte de Nabil et confirmé par lui
  (non confirmé au 28 déc. 2026).
- **RunPod** : refusé par défaut ; seulement avec oui dépense
  explicite de Nabil **et** plafond USD couvrant le coût estimé.
  Aucun compte, aucun pod.
- **Kaggle** : bloqué sur le jeton sécurisé de Nabil (voir Prêt) ;
  aucun run prouvé, dialogue/lip-sync jamais vendu en TI2V muet.
- **Clips cache servables : 0** tant que droits/QC non attestés ;
  récoltes Gemini en quarantaine QC (droits non attestés).
- **Photoréaliste autonome local** : aucun moteur CPU raisonnable
  sur cette machine ; la voie reste Kaggle GPU gratuit (jeton) ou
  Gemini/Flow via le compte de Nabil.
