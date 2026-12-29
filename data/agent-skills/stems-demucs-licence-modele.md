# Séparation de stems : licence modèle d'abord

- name: stems-demucs-licence-modele
- category: voix
- source: muse-lot2
- version: 1
- status: active
- updated: 2026-12-28T19:11:18+00:00
- tags: stems, demucs, audio, licence, lot2

Séparer voix et instrumental pour remontage, avec blocage tant que la licence des poids du modèle n'autorise pas l'usage visé.

Quand l'utiliser : remontage Bedroom (voix contre instrumental), nettoyage d'une voix récoltée, ou rééquilibrage d'un mix dont on ne possède pas les pistes.
Vérification licence faite le 28 déc. 2026 : le code Demucs est MIT, mais le mainteneur déclare que les poids pré-entraînés ne sont pas couverts par cette licence et sont fournis à des fins scientifiques seulement. Donc : usage commercial ou monétisé des poids Demucs = BLOQUÉ tant qu'une autorisation écrite ou des poids à licence prouvée ne sont pas obtenus. Un réhébergement tiers étiqueté MIT ne vaut pas preuve.
Procédure quand la licence est prouvée pour l'usage visé :
1. Partir d'un master dont les droits sont prouvés ; séparer en stems, garder le fichier source intact.
2. Écouter chaque stem seul : artefacts, voix fantôme dans l'instrumental, aigus métalliques ; noter les passages fautifs.
3. Remonter, puis remasteriser (voir ffmpeg-lufs-mastering) ; comparer en A/B aveugle avec l'original au même niveau.
QC : jamais présenter un stem séparé comme une piste studio d'origine ; si la licence du modèle ou du morceau est inconnue, le résultat reste en quarantaine droits et ne part dans aucune vidéo monétisée. Alternatives libres de droits : stems fournis par l'artiste, musique générée dont on détient les pistes, séparateur aux poids à licence commerciale prouvée. Règles ShadowX : montage différent de génération (étiqueter L0-L3), droits inconnus = bloqué, voix Gemini exactes seulement, jamais de clonage de voix ni de TTS de personnage.
Connaissance réécrite pour ShadowX le 28 déc. 2026 d'après AUTRES-SKILLS-ANALYSE.md lot 2 (sources types MIT citées là : klakix-ai/ai-video-skills, iamaanahmad/agents-video-editing-skills, packs Antigravity/Grok Build v2 filtrés) ; aucun code tiers copié ni exécuté, 0 euro, rien publié.
