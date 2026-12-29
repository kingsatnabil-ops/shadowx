# Mastering voix -14 LUFS deux passes

- name: ffmpeg-lufs-mastering
- category: voix
- source: agentic-awesome-skills
- version: 1
- status: active
- updated: 2026-12-28T18:46:24+00:00
- tags: ffmpeg, lufs, voix, aas, ffmpeg-lufs-voiceover-mastering

Normaliser voix et musique à -14 LUFS / true peak maîtrisé avec loudnorm deux passes et vérification mesurée.

Adapté de sickn33/agentic-awesome-skills, skill ffmpeg-lufs-voiceover-mastering (licence MIT dans l'index du 28 déc. 2026), réécrit pour ShadowX : aucun code externe installé ni exécuté, gratuit d'abord, rien publié sans feu vert du propriétaire.
Quand utiliser : tout export avec voix. Procédure : 1) sonder entrées ffprobe ; 2) passe de mesure loudnorm sans couper les logs de mesure ; 3) passe d'application avec les valeurs mesurées, cible -14 LUFS, TP au plus -1 dBTP, LRA 11 ; 4) AAC 48 kHz stéréo ; 5) remesurer le fichier final et rapporter LUFS/TP réels. QC : voix dominante et intelligible, aucun écrêtage, durée inchangée. Règles : ne jamais ralentir la voix pour rattraper une durée.
