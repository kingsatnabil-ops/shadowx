# Défauts vidéos ShadowX récentes — 26 déc. 2026

| Défaut | Preuve récente | Règle permanente QC |
|---|---|---|
| Doublon réplique | Test modification v1 rejeté par Nabil ; v2 vérifiée whisper 4 répliques ×1 | `validate_no_duplicate_replicas` : texte normalisé ou voix répétés = NO-GO ; transcription finale obligatoire |
| Lip-sync | 3 variantes autres visages : TTS neuf sur bouches cache, rejetées 😢 | Bouche visible + nouveau dialogue sans preuve SyncNet LSE-C ≥6,0 / LSE-D ≤8,0 ou offset ≤40 ms + couverture ≥90 % = NO-GO ; sinon voix sur plan source ou bouche non visible |
| Nouveauté faible | Mêmes plans + voix/captions = 40/100 ; montage/compositing rejetés « même vidéo », « pas logique » | Nouveauté ≥50/100 et ≥2 axes, ≥2 cadrages, dominant ≤80 % ; montage/compositing ≠ génération, étiquette L0-L3 calculée |
| Voix | Voix off cache rejetée « vraiment pas assez bien » ; banque Gemini limitée à 11 répliques / 6 personnages | Voix Gemini exacte sur son plan source seulement ; jamais TTS/clone de remplacement ; nouvelle réplique = L3 Gemini/Wan puis ingest |
| Sous-titres | Ancien défaut التكشيطة/المدمة ; sous-titre long v2 corrigé | Sous-titre arabe = voix mot pour mot, translittérations interdites, RTL entier dans le cadre, planche relue |
| Logique / cast | Blague قردوش finie par vendeur/Zineb faute de visage قردوشة GO ; dialectes égyptien/darija mélangés par banque | Personnage `requires_cache_face` jamais servi/nommé ; cohérence cast/lieu/dialecte/objet bloquante ; chute boucle sur l'objet |
| Réalisme | Grade/teinte/fond flouté L2 ≠ nouveau visage ; scène-code vectorielle ; local sans GPU | « Génération/nouveau visage » réservé L3 identité ArcFace ≥0,55, std <0,05, ≥20 images ; jugement réalisme final à Nabil, QC fichier GO ≠ pro |

Cause racine : le QC fichier (loudness/gel/noir) passait des clips
sans prouver synchro, nouveauté ni logique. Corrigé : mesure absente
= refus, 76 règles auto-learn bloquantes, doctor GO.
Reste ouvert : visage GO قردوشة/Hajja/Yassine, lip-sync mesuré GPU,
voix darija nouvelles — voie L3 Gemini après réinitialisation.
