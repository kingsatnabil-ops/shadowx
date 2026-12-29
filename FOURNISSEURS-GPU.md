# Fournisseurs GPU / génération — routage ShadowX (28 déc. 2026)

Module : `shadowx_fournisseurs_gpu.py` (`catalogue` / `doctor` / `plan`).
Branché dans `shadowx_v5.py status` (clé `fournisseurs_gpu`).
**Catalogue et routage seulement** pour les routes GPU externes :
aucune d'elles n'est installée, aucun compte créé, aucune dépense,
rien publié. `paid=false` par défaut partout. (Le local CPU, lui, a
avancé le 28 déc. au soir : documentaire autonome + voix Piper
fonctionnent, image locale bloquée — voir ligne 1 et
`IMAGE-VOIX-LOCALE.md`. Skill registre : `routage-fournisseurs-gpu`.)

## Ordre de choix (0 € d'abord)

| # | Route | Coût | État honnête |
|---|-------|------|--------------|
| 1 | Local CPU ShadowX | 0 € | Actif : 2D/cartoon, montage, QC, cache, **documentaire autonome anti-répétition (5 sujets, dHash bloquant) et voix locale Piper FR** (`doctor` 28 déc. soir : voix disponible). **Image locale CPU bloquée** : branchement codé/testé, moteur stable-diffusion.cpp non compilé (accord explicite de Nabil + quota disque), `doctor` : image indisponible. Pas de photoréaliste ; montage ≠ génération (L0-L2) ; pictural étiqueté. |
| 2 | Kaggle gratuit (Wan 2.2) | 0 € (quota) | Compte vérifié téléphone (26 déc.), quota hebdomadaire ; **aucun run Kaggle prouvé** à ce jour. Jeton déposé par Nabil dans `~/.kaggle/`, jamais en chat. |
| 3 | Gemini / Flow gratuit | 0 € (quota) | Actif via le compte de Nabil ; L3 photoréaliste, quota variable. |
| 4 | RAEA (Rust + Bevy) | 0 € logiciel, GPU à fournir | **Catalogue seulement, non installé, non exécuté.** Voir ci-dessous. |
| 5 | Higgsfield | Payant, sauf offre confirmée | **Bloqué** tant que « 30 days for $0 » n'est pas visible dans le compte de Nabil et confirmé par lui (non confirmé au 28 déc. 2026). |
| 6 | RunPod (location GPU) | ~0,27 $/h Secure, ~0,16 $/h Community (A5000, relevé 28 déc. 2026, **à revérifier**) | **Refusé par défaut.** Seulement sur oui dépense explicite de Nabil. Aucun compte, aucun pod. |

## RAEA — pourquoi seulement catalogué

- Dépôt : `github.com/shinyobjectz/raea`, moteur Rust + Bevy, expérimental.
- Licence **FSL-1.1-ALv2** : source-available, **pas open source OSI**.
  Usage commercial/concurrent et redistribution restreints, conversion
  Apache différée. Aucun code copié dans ShadowX (règle : droits
  restreints/inconnus = bloqué pour copie).
- **GPU Vulkan requis** : aucun GPU local détecté ici (`doctor` le
  vérifie : pas de `nvidia-smi`, pas de `/dev/dri`, pas de `cargo`).
- Avant tout usage réel : audit du code tiers avant exécution,
  relecture de la licence, GPU Vulkan réel, test isolé, QC.
  RAEA est un moteur de rendu : il ne fabrique pas à lui seul un
  visage photoréaliste ni une voix exacte.

## Garde-fous dépense (RunPod / Higgsfield payant)

Un plan ne recommande jamais une route payante sans **les deux** :

1. `--confirmer-depense` : oui dépense explicite de Nabil ;
2. `--autoriser-depense-usd PLAFOND` couvrant le coût estimé
   (tarif horaire × `--heures`, tier `--runpod-tier secure|community`).

Sans confirmation, sans plafond, ou coût estimé > plafond : route
`bloque`, raison explicite, `paid=false`, code de sortie 2 si aucune
route gratuite ne reste. Coût inconnu (Higgsfield hors offre $0) =
refus, jamais d'estimation inventée.

Même autorisé, le plan reste un plan : compte, paiement et lancement
sont faits par Nabil ; arrêter le pod dès la fin du job (facturé à
l'heure tant qu'il tourne) ; sortie en quarantaine QC avant cache.

## Higgsfield

Route ouverte uniquement si l'offre « 30 days for $0 » apparaît dans
le propre compte de Nabil (pas une pub, pas un article) et qu'il la
confirme : alors `--higgsfield-30d-zero-confirme`, en vérifiant
crédits restants et date de fin d'essai pour ne jamais être facturé.
Sans cette confirmation : bloqué, comme toute route payante.

## Commandes

```bash
python3 shadowx_fournisseurs_gpu.py catalogue
python3 shadowx_fournisseurs_gpu.py doctor
python3 shadowx_fournisseurs_gpu.py plan "clip cartoon 2D"
python3 shadowx_fournisseurs_gpu.py plan "visage photoréaliste" --sans-kaggle
# Refus attendu (exit 2) sans oui dépense :
python3 shadowx_fournisseurs_gpu.py plan "visage photoréaliste" --sans-kaggle --sans-gemini
# Plan RunPod seulement avec oui + plafond explicites de Nabil :
python3 shadowx_fournisseurs_gpu.py plan "visage photoréaliste" --sans-kaggle --sans-gemini \
  --confirmer-depense --autoriser-depense-usd 1 --heures 2 --runpod-tier community
```

Tests : `tests/test_fournisseurs_gpu.py` (15/15, dont refus
NaN/inf/négatifs). Voie Kaggle prête : `KAGGLE-PHOTOREALISTE.md`.
