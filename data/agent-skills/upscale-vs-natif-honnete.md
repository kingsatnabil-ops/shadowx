# Upscale interpolé contre détail natif : étiquetage honnête

- name: upscale-vs-natif-honnete
- category: qc
- source: muse-upscale
- version: 1
- status: active
- updated: 2026-12-29T00:12:34+00:00
- tags: upscale, qc, honnete

Ne jamais présenter un upscale Lanczos comme du 4K natif ; le vrai détail exige un GPU gratuit type Kaggle.

Quand utiliser : toute sortie agrandie, tout titre 4K, toute promesse résolution. Procédure QC : mesurer taille source et cible, facteur, netteté avant/après ; écrire upscale interpolé pas détail natif dans le rapport. Règles : détail natif = Real-ESRGAN ou génération GPU sur Kaggle gratuit, wrappers AGPL et Vulkan donc jamais en CPU local promis. Vérifier : si facteur supérieur à 2, prévenir douceur visible, verdict qualité à Nabil.
