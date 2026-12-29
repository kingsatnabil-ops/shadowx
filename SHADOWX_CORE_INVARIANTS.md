# ShadowX 2.0 — Invariants du noyau (26 déc. 2026)

Principe ChatGPT appliqué : **le cache est une mémoire de références,
pas un stock de morceaux à remonter.**

1. **Cache = références.** Identités, voix, décors, dialogues et
   historique vérifiés servent à planifier et générer de nouvelles
   scènes. Ils ne sont jamais recollés en les présentant comme neufs.
2. **Montage ≠ génération. Composite ≠ génération.** Segmentation,
   compositing, re-éclairage et remontage portent leur vrai nom.
   L'étiquette génération exige : modèle génératif nommé, pixels
   nouveaux synthétisés, identité depuis référence cache, pose
   nouvelle, QC logique scène. (Rejets Nabil 26 déc. 2026.)
3. **Statuts obligatoires.** Tout fait mémoire est `verified`,
   `approved`, `inferred`, `unknown` ou `rejected`. Un `unknown`
   ne devient jamais un fait à l'écran ; un `rejected` ne ressort
   jamais comme solution.
4. **Dialogue verrouillé.** Le Scene Planner fixe les répliques
   exactes avant génération. Sous-titres arabes = voix mot pour mot,
   offsets ≤ 0,15 s, couverture ≥ 90 %. التكشيطة / المدمة imposés,
   jamais tkchab/lmdamma en sous-titre.
5. **Logique scène bloquante.** Pose cohérente (assis si la famille
   est assise), même échelle, regards vers les interlocuteurs,
   personne remplacée absente, aucun nom en caption si le personnage
   n'est pas à l'image.
6. **Quality Gate /100.** identity ≥ 85, scene_logic ≥ 90,
   anatomy ≥ 85, temporal ≥ 85, dialogue = 100, audio ≥ 90,
   total ≥ 88. Mesure absente = rejet. Défaut critique = rejet
   quel que soit le total. NO-GO = quarantaine, jamais servi.
7. **Historique complet.** Chaque ingest, montage, composite,
   génération et verdict Quality Gate est journalisé dans
   `generation_history` (SQLite `data/shadowx.db`), rejets inclus.
8. **0 €, rien publié sans ordre.** GPU gratuit Kaggle/Colab
   seulement, disponibilité non garantie et jamais promise.
   Aucun achat de crédits, aucune publication sans le mot de Nabil.
9. **Droits stricts.** Personnages originaux seulement, aucun
   personnage/univers protégé, inconnu = bloqué/quarantaine,
   quarantaine jamais utilisée comme référence.
10. **Honnêteté des limites.** GO fichier ≠ réalisme prouvé ;
    le jugement final reste à Nabil. Une limite dite vaut mieux
    qu'une génération simulée.

Phase 1 (Memory Core) : `shadowx_memory_core.py`,
`data/shadowx.db`, fiches `data/memory/kardouch.json`,
`family.json`, `living_room.json`, références extraites des clips
GO, Scene Planner, Quality Gate, job Wan gratuit préparé.
