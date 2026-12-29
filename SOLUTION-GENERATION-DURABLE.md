# ShadowX — solution génération durable (28 déc. 2026)

## Le problème
Pas de GPU local/VPS, pas d'API vidéo gratuite: un job L3 neuf restait
`awaiting_generation` puis bloqué. La seule voie était manuelle
(Gemini/Flow dans un navigateur), donc lente et fragile.

## La solution retenue: Kaggle headless + batch + cache d'abord
1. **Cache L0** immédiat, étiqueté cache (jamais vendu comme neuf).
2. **Kaggle GPU gratuit via API CLI officielle, 100 % headless**:
   `kaggle kernels push` (queue, retour immédiat) → `kaggle kernels
   status` (poll) → `kaggle kernels output` (download). Aucun
   navigateur, aucun clic, automatisable en cron sur le VPS.
   - Compte `nabilkingsat` déjà vérifié téléphone (26 déc. 2026).
   - Quota ~30 h GPU/semaine, T4 x2 16 Go, sessions longues.
   - Modèle Wan2.2 TI2V-5B int8 (Apache-2.0), recette déjà prouvée sur
     Colab T4 gratuit le 15 déc. 2026: clip 5,04 s 832x480 en ~15 min
     poids inclus.
   - **Batch de 8 clips/run** pour amortir le téléchargement des poids:
     estimation prudente 130 min/run, soit ~110 clips/semaine en théorie
     au quota plein (estimation, pas une promesse: files Kaggle et échecs
     réduisent le réel).
3. **Flow/Gemini** réservé aux clips « héros » (qualité max, crédits
   mensuels), en paquet manuel — plus jamais la voie par défaut.
4. **ZeroGPU Hugging Face écarté pour la vidéo**: 5 min GPU/jour en
   gratuit (vérifié nov. 2026), trop petit pour un clip Wan.

## Implémenté: `shadowx_generation_worker.py`
- `doctor` : CLI + fichier jeton présents ? (le jeton n'est jamais lu)
- `plan` : file L3, batch, estimation, quota restant
- `package` : construit le kernel Kaggle (script Wan2GP + jobs.json +
  kernel-metadata.json privé, GPU, slug = titre)
- `push --go` : envoie le run (dry-run sans `--go`), registre quota
- `status` / `pull` : poll, download, vérification SHA-256, dépôt
  `inbox/<job>.mp4` → QC ShadowX existant avant entrée cache
- Registre quota hebdomadaire `data/generation-quota.json`: un batch qui
  dépasse le quota restant estimé est refusé avant push.
- Tests: `tests/test_shadowx_generation_worker.py` 13/13.
- État au 28 déc. 2026 soir (durci, voir KAGGLE-PHOTOREALISTE.md):
  15 jobs L3 en attente, 5 éligibles TI2V muet, 10 bloqués
  dialogue/lip-sync (TI2V muet refusé pour eux); package de
  validation 1 clip construit/validé (25 min estimées), quota
  semaine plein (1 800 min), aucun jeton déposé, aucun run prouvé.
  Headless Wan2GP réel = `wgp.py --process settings.json`
  (`--prompt/--output` n'existent pas).

## Le seul geste restant (Nabil, 1 fois)
Créer le jeton API Kaggle sur kaggle.com → Settings → API → « Create New
Token », et déposer le fichier `kaggle.json` dans `~/.kaggle/` de la
machine (jamais en chat). Installer le CLI `kaggle` est côté assistant.
Ensuite: premier run = validation 1 clip (le kernel découvre le
model_type 5B et les flags réels, échec bruyant sinon), QC ingest
GO, puis batchs de 8 en automatique.

## Limites honnêtes
- Qualité Wan 480p < Flow/Veo: c'est le prix du gratuit automatisé;
  les clips héros restent sur Flow.
- Quota Kaggle = ressource partagée hebdomadaire, pas infinie; le
  registre empêche de le brûler en aveugle.
- Aucun faux MP4, aucune ETA inventée: statut réel du run Kaggle.
- Montage ≠ génération; QC logique/pro et verdict Nabil inchangés.
- Rien publié (GitHub/VPS) sans oui explicite.
