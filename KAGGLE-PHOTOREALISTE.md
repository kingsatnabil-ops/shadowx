# ShadowX — voie photoréaliste gratuite Kaggle (prête, 28 déc. 2026)

État mesuré le 28 déc. 2026 au soir : CLI Kaggle 2.2.6 installé
(`.venv-kaggle/`), **aucun jeton présent** (`~/.kaggle/` absent,
existence seulement vérifiée, jamais lu), quota registre plein
(1 800 min), 15 jobs L3 en attente dont **5 éligibles TI2V muet**
et **10 bloqués dialogue/lip-sync** (route Gemini/Flow ou futur
kernel S2V+MuseTalk). Package de validation 1 clip construit et
validé : job `autolearn-d306a5929c2c` (ski, 9:16 ; segment muet
~5 s 480x832, pas le clip final 10 s), estimation 25 min,
`validate` OK, `push` dry-run OK, `push --go` refusé proprement
sans jeton (aucun quota débité, aucun état créé). 0 €, rien publié,
aucun compte créé, aucun run Kaggle prouvé à ce jour.

## Le seul geste restant (Nabil, 1 fois)

Déposer le jeton API Kaggle du compte `nabilkingsat` via la **voie
sécurisée** dans `~/.kaggle/access_token` (ou `kaggle.json`).
Jamais en chat, jamais collé dans un formulaire tiers : ShadowX ne
vérifie que l'existence et la taille > 0 du fichier, il ne le lit
jamais. C'est le seul geste ; tout le reste est automatisé.

## Séquence après dépôt du jeton

```bash
python3 shadowx_generation_worker.py doctor     # kaggle_ok doit passer true
python3 shadowx_generation_worker.py validate   # package 1 clip
python3 shadowx_generation_worker.py push       # dry-run, commande exacte
python3 shadowx_generation_worker.py push --go  # validation 1 clip (25 min est.)
python3 shadowx_generation_worker.py status     # poll : running/complete/error
python3 shadowx_generation_worker.py pull       # download + QC ingest
```

Le premier run est un run de **validation** : il confirme sur T4
réel la découverte du `model_type` Wan 5B dans les
`defaults/*.json` du clone Wan2GP, les flags supportés par
`wgp.py --help`, et la commande headless réelle
`wgp.py --process settings.json --output-dir …`
(`--prompt/--output` n'existent pas dans Wan2GP — bug corrigé le
28 déc.). Tant qu'un clip de validation n'est pas ingéré QC GO,
`push --go` refuse tout batch > 1. Ensuite : `package --batch 8`,
`push --go`, `status`, `pull` (estimation prudente 130 min/batch).

## Garde-fous actifs

- **Dialogue ≠ TI2V** : TI2V-5B est muet (~5 s/segment). Tout job
  exigeant dialogue exact, lip-sync, voix ou sous-titres = voix est
  refusé dans un package TI2V et routé Gemini/Flow (ou S2V à
  implémenter). Aucun clip muet ne sera vendu comme parlant.
- **Quota** : réservé avant push sous verrou, remboursé si le push
  échoue, écritures atomiques. Push idempotent par hash de package :
  pas de double run ni double débit sans `--force` explicite.
- **Ingest QC bloquante** : SHA-256 obligatoire, ffprobe
  (durée 3–65 s, résolution, fps, audio étiqueté), orientation vs
  prompt, frame non noire/plate, nouveauté pHash vs inbox
  (Hamming ≤ 10 = doublon), dialogue = NO-GO. GO → `inbox/` +
  `<job>.qc.json` ; NO-GO → `inbox/quarantine/`. Jamais d'entrée
  cache directe ; identité/logique/pro restent au verdict humain.
- **Kernel** : manifest après chaque job (commit Wan2GP, modèle,
  settings, log, probe, SHA), timeout 50 min/job, partiels jamais
  réutilisés, échec bruyant si GPU/modèle/flags introuvables,
  pip PEP 668 géré.
- **Dépense** : routage `shadowx_fournisseurs_gpu.py` — local CPU,
  Kaggle, Gemini/Flow gratuits d'abord ; RAEA catalogué seulement
  (FSL non-OSI, GPU Vulkan requis, non installé) ; Higgsfield
  bloqué tant que « 30 days for $0 » n'est pas confirmé dans le
  compte ; RunPod refusé sans oui dépense + plafond USD explicites
  (NaN/inf/négatifs refusés aussi).
- **Fallback** : sans jeton/quota, moteur local CPU
  (`fallback "prompt"`, 2D étiqueté, pas photoréaliste) ou cache L0.

## Reprise / erreurs

- `status` phase `error` → `pull` quand même (manifest + log),
  corriger la cause, ne pas re-push en boucle (`--force` seulement
  si le run est perdu).
- Push interrompu après réservation : état `pushing` conservé,
  quota gardé en réserve (conservateur), reprise par `status`.
- `ingest <dossier>` ré-ingère un output déjà téléchargé, sans
  jeton ; reprise idempotente si même SHA déjà en inbox.
- Registre quota corrompu = considéré plein (jamais de quota
  inventé) ; reset hebdomadaire local le lundi (le reset Kaggle
  réel peut différer : le registre est une estimation prudente).

## Limites honnêtes

- Aucun run Kaggle réel prouvé : qualité/durée T4, nom exact du
  modèle 5B dans le clone du jour et temps de téléchargement des
  poids seront mesurés au run de validation, pas avant.
- 480p muet, segments ~5 s : les clips 10 s demandent 2 segments +
  assemblage + QC continuité ; les héros et le dialogue restent
  sur Gemini/Flow.
- Clone Wan2GP non épinglé (commit tracé dans le manifest) :
  épingler après le premier run réussi.
- Tests : `tests/test_shadowx_generation_worker.py` 13/13
  (dont simulation kernel complète avec faux GPU/Wan2GP et ingest
  QC sur MP4 synthétique), `tests/test_fournisseurs_gpu.py` 15/15,
  `tests/test_shadowx_kaggle_pipeline.py` 9/9.
