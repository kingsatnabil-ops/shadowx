# Solutions défauts ShadowX récents — appliquées 26 déc. 2026

Porte unique bloquante : `shadowx_defect_solutions.evaluate(plan)`
(`assert_go` avant rendu/livraison), branchée auto-learn
(`defect_solutions_gate`, 77 règles bloquantes) et doctor
(`solutions_defauts_recents`). Mesure absente = refus. Chaque défaut
renvoie sa route de correction, pas seulement un constat.

| Défaut | Solution appliquée (bloquante) | Route de correction |
|---|---|---|
| Doublon | texte normalisé / voice_id / quasi-doublon ≥0,82 répétés = NO-GO ; livraison finale exige transcription audio final, chaque réplique entendue exactement 1 fois | supprimer/réécrire, transcrire |
| Lip-sync | bouche visible + dialogue neuf sans SyncNet LSE-C≥6,0/LSE-D≤8,0 ou offset≤40 ms + couverture≥90 % = NO-GO ; bouche non déclarée refusée ; voix sur bouche étrangère refusée | plan source de la voix, réaction/objet, mesure, ou L3 |
| Nouveauté | variante/nouvelle blague : ≥50/100, ≥2 axes, ≥2 cadrages, dominant ≤80 % ; montage étiqueté génération = NO-GO | cadrages + structure/cast/décor, étiquette L0-L3 |
| Voix | voix off cache / TTS / clone refusés ; source non déclarée refusée ; `gemini_bank` reconnu comme dialogue d'origine (plan source) dans variant_qc + claude_levels | voix Gemini banque exacte, ou L3 puis ingest |
| Sous-titres | = voix mot pour mot, arabe si voix arabe, translittérations interdites, ≤48 car., planche relue en livraison finale | découper la réplique, relire la planche |
| Logique | cast sans visage GO jamais servi/nommé ; dialectes mélangés non déclarés refusés ; objet du lieu ; chute boucle sur l'objet ; pas de monologue x3 en duo | cast servable, un dialecte, visage manquant = L3 d'abord |
| Réalisme | génération/nouveau visage = L3 + identité ArcFace≥0,55/std<0,05/≥20 images ; vectoriel étiqueté photoréal refusé ; « pro/parfait » sans validation Nabil refusé | étiquette honnête ou L3 mesuré |

Correctif annexe : la règle auto-learn `gemini_voice_bank_reuse`
existait sans branche d'application dans `check_plan_learned` —
branchée sur la porte (voix + bouche étrangère).

Reste ouvert (pas solvable en local sans GPU) : visage GO
قردوشة/Hajja/Yassine, lip-sync GPU mesuré, nouvelles répliques
darija — voie L3 Gemini après réinitialisation, puis ingest
cache/banque après QC preuve. Jugement réalisme final : Nabil.
