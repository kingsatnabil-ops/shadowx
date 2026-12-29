# Cache capable de générer de nouveaux scénarios (26 déc. 2026)

Modules : `shadowx_scenario.py` (moteur scénarios + personnages
complets + visages synthétiques + inventaire manques),
`shadowx_scene_code.py` (scène = code éditable versionné).
Doctor : checks `moteur_scenarios_cache`, `scene_code_versionne`.
Rien publié, 0 €.

## Moteur de scénarios

Génération combinatoire originale darija depuis la base :
personnages (registre + nouveaux synthétiques), décors lisibles,
objets compatibles par lieu, mécaniques originales (condition
absurde, négociation prix, objet témoin, rendez-vous, promesse),
variantes de phrasé anti-répétition. Structure imposée :
demande concrète → refus → condition بشرط → وإلا → chute boucle
sur l'objet. Dédup contre `data/jokes-registry.json` (similarité
≥ 0,82 refusée) et entre scénarios générés. Cohérence logique
bloquante : alternance A/B/A/B/A, objet présent dans le lieu,
personnage dans ses lieux cache, chute en boucle, sous-titre =
voix mot pour mot, translittérations interdites (التكشيطة/المدمة
imposés). QC bloquant : vulgarité, copie des gags de référence,
moquerie religieuse, bouche visible + nouvelle blague sans
lip-sync mesuré (SyncNet LSE-C ≥ 6,0 / LSE-D ≤ 8,0).

Plans honnêtes par scénario : L2 voix off + réaction/dos/objet
si visages GO cache ; L3 prompt Gemini pro + job Kaggle GPU
gratuit (Wan, paid=false) si nouveau visage — GO seulement
après identité ArcFace ≥ 0,55 / std < 0,05 / ≥ 20 images +
lip-sync mesuré + QC preuve. Montage/compositing jamais
étiqueté génération.

5 scénarios prêts : `exports/scenarios-cache/SCENARIOS.md` +
`scenarios.json` (copie `data/scenarios/scenarios.json`),
prompts Gemini et jobs Kaggle inclus. Test vidéo L2 voix off
QC GO : `exports/scenarios-cache/test-voix-off/`
(objet-témoin الصينية, plans objet/réaction du clip GO قردوش
muet source brute sans sous-titres incrustés, sous-titres
arabes exacts = voix).

## Nouveaux personnages complets + visages synthétiques

3 personnages 100 % synthétiques originaux, fiches complètes
(nom, rôle, caractère, voix, tenue, physique, relations, lieux,
scénarios) : نور Nour pâtissière, عمر Omar facteur, لينا Lina
horlogère. Fiches canoniques `data/synthetic-faces.json` :
références requises 5 vues (frontale neutre, trois-quarts x2,
profil, sourire), prompt de génération sans ressemblance à une
personne réelle, anti-ressemblance (similarité autre personne
≤ 0,40 mesurée, absence de mesure = refus). Statut candidat
`requires_cache_face` : jamais servis/nommés avant entrée cache
GO, accordée seulement après QC preuve mesuré
(`admit_face_to_cache`).

## Scène = code éditable versionné (nano-code2video / Qwen-SVG)

Principe gratuit local : la scène est du code éditable versionné
(spec JSON + SVG), pas un fichier figé. Personnages, décors,
caméra, dialogue, timing modifiables par paramètre ; chaque
édition crée une version chaînée par `parent_hash`, jamais
d'écrasement. Rendu SVG/PNG déterministe (même spec = même
hash), 100 % CPU local, sans modèle payant ni cluster.
`qwen_svg_prompt` prépare un modèle Qwen local gratuit (GGUF)
pour améliorer le SVG ; `validate_svg` bloque script,
événements, entités et références externes. Exports par
scénario : `exports/scenarios-cache/scene-code/*.scene.json`,
`*.svg`, `*.png`, `*.qwen-svg-prompt.txt`. Limite : vectoriel
stylisé, pas photoréaliste, jamais présenté comme génération.

## Manques du cache (inventaire)

`inventory_gaps()` : visages GO manquants (قردوشة/Hajja/Yassine
+ 3 nouveaux), lip-sync mesuré, encodeur Qwen Kaggle OOM/BLAS,
voix darija locale durable (Edge TTS non officiel), références
multi-vues ≥ 20 images/personnage, GPU gratuit jamais garanti
(Kaggle 30 h/sem, Gemini limite quotidienne). Routes : L3
Gemini pro après réinitialisation ou Wan Kaggle, 1 clip par
personnage, QC preuve, puis cache GO à vie coût génération 0.
