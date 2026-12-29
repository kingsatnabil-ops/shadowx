# Dialogue, voix et lip-sync mesuré

- name: dialogue-voix-lipsync-mesure
- category: voix
- source: muse-lot1-analyse
- version: 1
- status: active
- updated: 2026-12-28T19:04:42+00:00
- tags: dialogue, voix, lipsync, sous-titres, lot1

Une voix exacte par personnage, répliques vérifiées par transcription, et bouche visible seulement si la synchronisation lèvres est mesurée.

Quand l'utiliser : toute scène parlée, toute nouvelle blague sur un clip cache, tout clip où une bouche est visible.
Règles : voix Gemini exactes du personnage seulement — jamais de TTS ni de clonage de voix pour un personnage ; une voix par personnage, stable sur toute la série ; dialogue d'abord, répliques courtes, sous-titres = mots exacts prononcés (arabe en caractères arabes, التكشيطة / المدمة imposés, jamais de translittération en sous-titre).
Procédure :
1. Écrire le dialogue exact avant génération ; le prompt L3 le cite entre guillemets, rien d'ajouté.
2. Après génération, transcrire l'audio (speech-to-text local) et comparer mot à mot au dialogue écrit : écart = clip refusé ou sous-titre corrigé sur les mots réellement dits, jamais l'inverse en silence.
3. Aligner voix et image par segment (une réplique = un segment calé sur son moment visuel) ; ne jamais ralentir/accélérer la voix à l'assemblage pour faire rentrer une scène.
QC bloquante : bouche visible + nouvelle parole sans lip-sync mesuré = NO-GO. Preuve acceptée : SyncNet LSE-C ≥ 6,0 et LSE-D ≤ 8,0, ou offset ≤ 40 ms avec couverture ≥ 90 %. Sans mesure possible : plan dos/profil/objet de réaction, ou voix hors champ assumée.
Connaissance réécrite pour ShadowX le 28 déc. 2026 d'après AUTRES-SKILLS-ANALYSE.md (sources types MIT citées là : klakix-ai/ai-video-skills, iamaanahmad/agents-video-editing-skills, catalogue AAS) ; aucun code tiers copié ni exécuté.
