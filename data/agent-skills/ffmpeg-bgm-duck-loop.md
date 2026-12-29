# Musique de fond bouclée et duckée

- name: ffmpeg-bgm-duck-loop
- category: voix
- source: agentic-awesome-skills
- version: 1
- status: active
- updated: 2026-12-28T18:46:24+00:00
- tags: musique, ducking, ffmpeg, aas, ffmpeg-bgm-auto-duck-loop

Boucler une musique courte à la durée de la voix, la baisser sous la parole par sidechain, fondus propres.

Adapté de sickn33/agentic-awesome-skills, skill ffmpeg-bgm-auto-duck-loop (licence MIT dans l'index du 28 déc. 2026), réécrit pour ShadowX : aucun code externe installé ni exécuté, gratuit d'abord, rien publié sans feu vert du propriétaire.
Quand utiliser : voix off sur musique. Procédure : 1) durée exacte de la voix par ffprobe ; 2) boucle musique avec fondu croisé au raccord, jamais de coupure sèche ; 3) sidechain : la voix déclenche la baisse de la musique, attaque courte, relâche douce ; 4) fondu de fin aligné sur la dernière phrase ; 5) mastering -14 LUFS puis remesure. QC : écouter les raccords de boucle et les respirations, musique présente mais jamais par-dessus les mots.
