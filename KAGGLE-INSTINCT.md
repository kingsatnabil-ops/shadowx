# ShadowX — pipeline Kaggle T4 (brief Instinct, 26 déc. 2026)

Verdict: génération vidéo impossible en local (4 vCPU, 7,8 Go RAM, aucun
GPU; Wan 5B CPU = heures, swap). Chemin gratuit durable: GPU Kaggle
T4 x2 16 Go, 30 h/sem, sessions 12 h, ~30 Go RAM, 20 Go `/kaggle/working`;
poids+cache dans un **Dataset privé Kaggle** (hors working). Replis: Colab
gratuit (quotas non publiés), ZeroGPU HF (5 min GPU/jour). Local = inventaire,
audio, assemblage ffmpeg, QC preuve. **Aucun lancement GPU sans vérification
téléphone Kaggle par Nabil** (`launch()` refuse par défaut).

## Modèles épinglés (seeds en clair: data/kaggle/seeds.json)
- Keyframe identité: Qwen-Image-Edit-2511, Apache-2.0, GGUF, 16 Go.
- Dialogue: Wan2.2-S2V-14B, Apache-2.0, fp8+block-swap, 16 Go.
- Sans dialogue: Wan2.2-TI2V-5B, Apache-2.0, 720p24, 121 images, offload.
- Mouvement exact: Wan2.2-Animate-14B Mix/Move, fp8 (Q4_K_S dès 8 Go).
- Lip sync post: MuseTalk 1.5, MIT, 4 Go. LatentSync 1.6 exclu (18 Go > T4).
- Voix: Chatterbox Multilingual V3, MIT, FR+AR; arabe TTS = standard,
  dialecte égyptien fidèle = vraie voix enregistrée. Kardouch = fictif.

## Notebooks par étape (data/kaggle/notebooks/, aucun run)
01 keyframe Qwen (3 variantes, garder la meilleure) → 02 voix Chatterbox
(répliques verrouillées) → 03 vidéo Wan (S2V dialogue 480p d'abord / TI2V
sans dialogue / Animate Move) → 04 MuseTalk si pas S2V → 05 QC preuve.
T4: ni bf16 ni fp8 matériel → fp16/GGUF, 2-4× plus lent qu'une 4090.
Save Version à chaque run; sorties `/kaggle/working`.

## Inventaire préparé (data/kaggle/)
20 images Kardouch nettes/diverses + 3 plaques salon extraites des clips GO
(hash SHA-256 + pHash, quarantaine jamais utilisée), fiche-kardouch.json,
script.json (3 plans × 4 s, dialogue verrouillé, 1 action/plan),
inventaire.json. Assemblage local: concat ffmpeg, loudnorm recette
Instinct -16 LUFS (export ShadowX final reste -14 LUFS), carton IA si public.

## QC preuve bloquant (mesure absente = NO-GO)
SyncNet LSE-C ≥ 6,0 et LSE-D ≤ 8,0 par plan parlé; ArcFace cosine ≥ 0,55,
écart-type < 0,05 (20 images/plan); pHash 64 bits vs tout le cache,
Hamming min > 10 (aucune image cache réutilisée); DINOv2 fond ≥ 0,85 +
contrôle humain échelle/ombre; CSV preuve par plan (seed, modèle+hash,
temps GPU, LSE, cosine, pHash, sha256). Test aveugle 5 personnes/10
extraits, 90 % reconnaissent la nouvelle prise.

## Recette d'acceptation
≥3 plans de 4 s, Kardouch assis, même salon/tenue, dialogue audible lèvres
synchronisées, identité tenue, zéro image cache réutilisée, 720p24,
reproductible (notebook+seeds+versions). Plan raté = régénérer autre seed
tout de suite, jamais monter des plans ratés.

## Limites honnêtes
Identité dérive profils/mains/dents (LoRA Wan rank 16, 2-4 h GPU si besoin);
continuité costume/décor (même plaque, même seed, 1 plan/génération);
3-5 s par génération; quota 30 h/sem ≈ 5-8 plans finalisés avec itérations;
pas de broadcast 1080p multi-plans dialogue égyptien fidèle gratuit sur T4.
Licences à revérifier avant diffusion commerciale.
