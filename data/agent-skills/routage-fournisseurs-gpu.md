# Routage fournisseurs GPU : RAEA, RunPod, Higgsfield, Kaggle

- name: routage-fournisseurs-gpu
- category: technique
- source: muse
- version: 1
- status: active
- updated: 2026-12-28T21:53:07+00:00
- tags: gpu, routage, raea, runpod, higgsfield, kaggle

Ordre de routage 0 euro d'abord : local CPU, Kaggle gratuit, Gemini/Flow ; RAEA catalogué seulement, Higgsfield bloqué sans offre confirmée, RunPod refusé sans oui dépense + plafond.

Quand utiliser : avant tout choix de moteur de génération, surtout photoréaliste, pour router vers la route gratuite d'abord et ne jamais dépenser sans accord. Procédure : consulter shadowx_fournisseurs_gpu.py catalogue, doctor puis plan ; ordre : 1 local CPU ShadowX (actif, pas photoréaliste, montage différent de génération), 2 Kaggle gratuit Wan 2.2 (compte vérifié téléphone, aucun run prouvé au 28 déc. 2026 ; jeton déposé par Nabil via la voie sécurisée dans le dossier Kaggle de la machine, jamais en chat, existence seulement vérifiée), 3 Gemini/Flow gratuit via le compte de Nabil. Règles QC et garde-fous : RAEA (Rust + Bevy, GPU Vulkan requis) est catalogué seulement, non installé, non exécuté ; licence FSL-1.1-ALv2 source-available, pas open source OSI, aucun code copié ; audit et relecture de licence avant tout usage réel, et il ne fabrique ni visage photoréaliste ni voix exacte à lui seul. Higgsfield : bloqué tant que l'offre 30 days for $0 n'est pas visible dans le propre compte de Nabil et confirmée par lui (non confirmé au 28 déc. 2026) ; coût inconnu = refus. RunPod : refusé par défaut ; seulement avec oui dépense explicite de Nabil ET plafond USD couvrant le coût estimé (tarif horaire fois heures) ; sans l'un des deux, ou coût supérieur au plafond : route bloquée, paid=false. Même autorisé, le plan reste un plan : compte, paiement et lancement par Nabil, pod arrêté dès la fin du job, sortie en quarantaine QC avant cache. Détail : FOURNISSEURS-GPU.md et KAGGLE-PHOTOREALISTE.md.
