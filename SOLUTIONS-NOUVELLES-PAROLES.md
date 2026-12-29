# ShadowX — nouvelles paroles depuis le cache (26 déc. 2026)

Ordre Nabil : « Trouvé des solutions et améliorer l'idée pour que
ça devienne possible » — les versions cache étaient identiques aux
anciennes.

## Diagnostic
11 répliques entières seulement. Réassembler des répliques entières
= même blague, quel que soit l'ordre. Le cache était utilisé au
mauvais niveau de granularité.

## Solution 1 — APPLIQUÉE aujourd'hui : mots-atomes
Module `shadowx_word_atoms.py`, sorties `exports/paroles-nouvelles/`.

- Chaque réplique découpée en atomes de 1–3 mots : frontières
  alignées par faster-whisper small local (gratuit, hors-ligne),
  recalées au minimum d'énergie ±80 ms. 29 atomes, 6 personnages.
- Atome = vidéo + audio du même instant source : la bouche qui dit
  le mot est celle filmée. Lip-sync exact par construction, voix
  Gemini exacte, aucun TTS, aucun clone, coût génération 0.
- Composer les atomes d'un même personnage = phrases jamais dites.
  Garde-fous codés : phrase déjà dans le cache refusée, phrase
  multi-voix refusée, atome en double refusé.
- Cadrage alterné par atome : les raccords deviennent des jump-cuts
  volontaires style TikTok au lieu de défauts.
- 3 vidéos testées GO fichier (QC 0 défaut, ~-14 LUFS, 1080×1920),
  transcription faster-whisper du fichier final confirmant les
  phrases nouvelles entendues, planches relues (défaut décor salon
  dans p1 trouvé et corrigé avant livraison) :
  1. p1 darija : « دير ليا واحد كبير بلا سكر / جرّبو أحسن جوس
     دورونج في المدينة / واخا أ كاردوش / أحسن جوس دورونج غادي
     ترجعو » (6,9 s)
  2. p2 قردوش : « يا جماعة مين أكل كنافة؟ / أنا قردوش ولسه عايز
     تانية! / قردوش كسب نطلب كنافة تانية! » (6,1 s)
  3. p3 : « يا جماعة آخر حتة كنافة؟ / دي كانت مستنياني أنا يا
     حبيبي / تتكسف؟ نطلب تانية! » (5,8 s)
- Limite : vocabulaire = mots déjà générés. « Frigo » parlé reste
  impossible par cette voie seule.

## Solution 2 — élargir le cache en usine à atomes (grille)
Chaque génération Gemini/Flow future ne doit plus produire une
blague jetable mais une RÉCOLTE d'atomes : faire dire au personnage,
dans un même clip, une grille de phrases courtes couvrant pronoms,
verbes fréquents, négation, questions, objets, lieux, chiffres,
émotions — chaque phrase = 3–6 atomes réutilisables. 1 clip récolte
≈ 60–100 atomes ; 5 clips ≈ vocabulaire darija de sketch complet,
des milliers de phrases composables, toujours voix exacte + bouche
exacte, coût 0 après récolte. Prompt type : le personnage dit
lentement, face caméra, phrases séparées par 0,5 s de silence,
aucun sous-titre incrusté ; ingest = alignement whisper + atomes +
QC, comme la banque actuelle. C'est l'amélioration d'idée centrale :
le cache grandit en vocabulaire, pas en vidéos.

## Solution 3 — mots illimités : voix darija libre + lip-sync GPU
Recherche vérifiée 26 déc. 2026 (sources dans le rapport équipe) :
- Voix : Habibi-TTS checkpoint Specialized MAR (marocain),
  Apache 2.0 pour ce checkpoint précis (jamais le modèle Unified,
  CC-BY-NC), clone zero-shot depuis référence propre consentie,
  CPU local en lot lent ou Kaggle rapide. Non écouté encore :
  banc 5 répliques + écoute A/B Nabil avant toute intégration.
- Lip-sync : MuseTalk 1.5 (MIT, usage commercial annoncé, réserve
  dataset HDTF à confirmer) sur Kaggle T4 gratuit — compte Kaggle
  de Nabil déjà vérifié téléphone le 26 déc. 2026. Wav2Lip exclu
  (interdit commercial), Edge TTS ar-MA exclu du commercial
  (étalon d'écoute interne seulement), XTTS/F5 de base non
  commerciaux.
- Pipeline cible : texte darija → Habibi MAR → MuseTalk sur plan
  cache du personnage → QC bloquant (transcription = texte exact,
  SyncNet) → entrée cache comme nouvel atome/réplique GO. Chaque
  mot nouveau généré une fois devient ensuite réutilisable par la
  solution 1 : les trois solutions se renforcent.

## Étiquette honnête
Mots-atomes = L2 recomposition cache, jamais génération. QC fichier
GO ne prouve pas le naturel des raccords : jugement final à Nabil,
à l'écoute. Rien publié.
