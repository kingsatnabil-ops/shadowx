# ShadowX — analyse inverse vidéo (26 déc. 2026)

Demande Nabil : décrypter le calcul d'une vidéo générée ailleurs, la
reproduire ou la modifier selon l'envie de l'utilisateur.

## Impossible, jamais promis
- Latent, seed, poids, prompt original exact : **irrécupérables** depuis
  les pixels. Aucun « décryptage » n'existe.
- Identité/tenue/décor nommés, poses articulaires : `unknown` sans fiche
  fournie (pas de modèle vision/pose local), jamais devinés.
- Transcription sans modèle ASR local : `unknown`, dialogue à fournir.

## Réel, local CPU, 0 €
`shadowx_reverse.py` : frames 1 ips + pHash, scènes/coupes, caméra
(corrélation de phase FFT), palette/lumière/netteté, rythme, audio
(loudness, silences, tempo estimé), sous-titres embarqués, dialogue
vérifié fourni → fiche de reproduction + **prompt reconstruit** (marqué
reconstruction) → variantes **personnage / décor / dialogue / style**
→ job Kaggle Wan S2V-14B/TI2V-5B + brief Gemini, dialogue verrouillé,
sous-titres = dialogue exact incrusté localement.

## QC anti-copie bloquant
pHash Hamming min > 10 vs source (la source elle-même = 0 = NO-GO),
identité cosine ≥ 0,55 (écart-type < 0,05), logique scène ≥ 90,
dialogue exact = 100 %. Mesure absente = NO-GO.
Droits : références seulement, pixels copiés jamais republiés,
inconnu = quarantaine.

## Preuve 26 déc. 2026
- Famille égyptienne cache GO : 9,0 s 9:16, 3 segments, caméra fixe
  probable, lumière chaude, dialogue كنافة vérifié, prompt reconstruit.
- Kardouch cache GO : 7,625 s 9:16, 2 segments, lumière chaude.
- Variante : Kardouch assis à la place du père + dialogue modifié →
  job Wan S2V-14B prêt, aucun GPU lancé (vérification téléphone Kaggle).
Sorties : `exports/analyse-inverse/{famille-egyptienne,kardouch}/`.

## Base de données + raisonnement + auto-learn (26 déc. 2026)
`shadowx_brain.py` branche l'analyse inverse sur `data/shadowx.db` :
chaque vidéo analysée enrichit la base (recette, 14 faits, références
frames, plan, historique). Le raisonnement comprend la demande
(FR/AR/darija), choisit faits/références par score explicable, explique
le plan en 7 étapes, détecte les incohérences bloquantes (personne
remplacée encore présente, caption d'absent, dialogue sans locuteur,
tkchab/lmdamma, copie pHash, montage appelé génération), propose
3 variantes et prépare un job tracé `db_trace_id`. Chaque rejet/défaut
passe par l'auto-learn existant : règle bloquante permanente
(`reverse_anti_copy`, `reasoning_coherence`, `db_trace_required`),
jamais le même défaut. Preuve : 2 recettes, 39 faits, 25 références,
67 règles, génération Kardouch salon GO_PLAN tracée, plan incohérent
NO-GO appris.
