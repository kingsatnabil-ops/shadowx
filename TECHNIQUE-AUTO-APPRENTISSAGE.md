# ShadowX — tout technique possible, auto-apprentissage cache (2026-12-27)

Ordre Nabil : « quoi d'autres niveau technique / dis moi tout » + priorités appliquées.

## Carte complète (54 techniques, catalogue scoré dans `shadowx_tech_autolearn.py`)
- **Perception** : Whisper, diarisation, visages YuNet, identité ArcFace, pose corps/mains, segmentation sujet/fond, profondeur, flux optique, OCR, rythme musique.
- **Représentation/cache** : TF-IDF concepts FR/AR/EN, embeddings denses locaux, embeddings neuronaux CLIP, graphe de connaissances, pHash dédup, scène-code éditable, valeur/compression cache, index vectoriel ANN.
- **Génération** : recomposition L1/L2, mots-atomes, diffusion L3, LoRA personnage/style, ControlNet pose/profondeur, Wan Kaggle, inpainting, upscale, interpolation, 3D Gaussian Splatting.
- **Voix** : banque Gemini exacte, TTS darija Habibi MAR (Apache), clonage consenti, lip-sync MuseTalk, lip-sync mesuré offset, séparation voix/musique.
- **QC** : fichier/loudness, nouveauté/doublon, sous-titres exacts, calibration verdicts, SyncNet LSE, détection artefacts IA.
- **Apprentissage** : règles bloquantes, besoins priorisés, bandit UCB, active learning, distillation/LoRA manifeste, fine-tune local, RLHF verdicts Nabil, prédiction tendances, fédéré avec consentement.
- **Infra/partage** : MCP/API agents, file jobs idempotente, registre droits/licences, économies mesurées, marché licences contributeurs.

État réel : 24 présentes, 16 partielles, 14 manquantes.

## Priorités CPU 0 € appliquées et testées (7/7)
1. Bandit UCB1 — apprend styles/hooks/durées qui marchent depuis les verdicts.
2. Embeddings denses feature-hashing 256d — recherche cosinus locale, complète TF-IDF.
3. Valeur cache — garder/compresser/revoir/quarantaine, jamais suppression auto.
4. Active learning — prochain clip = gain d'information maximal.
5. Calibration QC — seuil ajusté sur verdicts, plancher sécurité 0,50 jamais franchi.
6. Manifeste LoRA/distillation — cache GO + droits OK seulement, prêt Kaggle.

## Prochaines priorités (score calculé)
TTS darija Habibi MAR [70, GPU gratuit] · pose corps/mains [62, CPU] ·
embeddings CLIP [62, GPU gratuit] · lip-sync MuseTalk [56, GPU gratuit] ·
graphe connaissances [53, CPU] · RLHF verdicts [53, CPU] · Wan Kaggle [49] ·
index ANN [48, CPU] · ArcFace [47] · inpainting/SyncNet [42].

## Limites honnêtes
Aucun GPU local : nouveau visage/voix photoréaliste = L3 Gemini/Flow/Wan
gratuit puis QC. Licences non commerciales exclues du commercial.
Montage/recomposition ≠ génération. Rien publié, 0 €.
Rapport : `exports/tech-autolearn/TECHNIQUE.md` + `rapport.json`.
