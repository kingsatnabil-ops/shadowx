# Image locale CPU : nouvelle image par chapitre, étiquette honnête

- name: image-locale-cpu
- category: technique
- source: muse
- version: 1
- status: active
- updated: 2026-12-28T21:53:07+00:00
- tags: image, locale, cpu, stable-diffusion, bloque, dhash

Branchement stable-diffusion.cpp CPU codé et testé (1 image nouvelle par chapitre, QC dHash), mais moteur non installé : bloqué tant que l'accord et le quota disque manquent.

Quand utiliser : quand chaque chapitre doit recevoir une image générée localement, nouvelle, sans service en ligne ni GPU. Procédure prévue : shadowx_image_voix_locale.py doctor pour vérifier le moteur, puis documentaire avec --image locale : prompt propre au chapitre, seed propre, image générée par stable-diffusion.cpp (MIT) en CPU sous tools/image-locale, puis caméra lente (zoom, panoramique), titre et sous-titres exacts. Règles QC : nouveauté dHash bloquante entre chapitres, distance minimale 12/64 ; étiquette honnête obligatoire : image générée locale animée, pas un clip vidéo natif, aucune garantie photoréaliste, qualité jugée sur les frames relues. État mesuré le 28 déc. 2026 au soir : BLOQUÉ, pas installé. Le dépôt est cloné (checkout incomplet) mais non compilé ni exécuté : compilation du code cloné en attente d'accord explicite de Nabil, et quota disque workspace dépassé pendant le téléchargement du modèle SD1.5 Q4_0 GGUF (licence creativeml-openrail-m, fichier partiel supprimé). Le branchement est codé et testé (prompts des 30 chapitres, QC dHash, caméra, refus explicite si moteur absent). Dès accord + quota libéré : re-checkout sparse, build CPU, modèle à licence lue, mesure temps et qualité avant toute promesse. En attendant, repli pictural CPU étiqueté ou Kaggle pour le photoréaliste.
