# Export plateforme depuis un master unique

- name: export-plateforme-presets
- category: technique
- source: muse-lot1-analyse
- version: 1
- status: active
- updated: 2026-12-28T19:04:42+00:00
- tags: export, youtube, shorts, reels, tiktok, lot1

Un master propre, puis des presets d'export par plateforme (dimensions, codec, loudness) au lieu de réencoder au hasard.

Quand l'utiliser : chaque livraison vidéo, avant upload, et quand une plateforme recompresse mal un fichier.
Méthode : garder un master unique haute qualité (jamais réencoder un export déjà compressé), puis dériver : YouTube longue 1920x1080 (ou 3840x2160 si source réelle), Shorts/Reels/TikTok 1080x1920 9:16, web 1280x720 léger. H.264 High, yuv420p, 25/30 fps constant (pas de fps variable), AAC 48 kHz, loudnorm -14 LUFS ±1 true peak ≤ -1 dBTP pour les plateformes sociales.
Vérifier avant upload : ffprobe (dimensions, fps, durée, streams), première frame lumineuse sans fondu d'ouverture sur les formats courts, sous-titres incrustés seulement si voulus (sinon piste séparée), nom de fichier explicite avec version et date.
QC : relire le fichier exporté lui-même (pas le projet), écouter début/milieu/fin, contrôler la synchro A/V ; un export non vérifié n'est pas livré. Gros fichiers : voie Drive + upload par le propriétaire si le navigateur refuse la taille.
Connaissance réécrite pour ShadowX le 28 déc. 2026 d'après AUTRES-SKILLS-ANALYSE.md (sources types MIT citées là : klakix-ai/ai-video-skills, iamaanahmad/agents-video-editing-skills, catalogue AAS) ; aucun code tiers copié ni exécuté.
