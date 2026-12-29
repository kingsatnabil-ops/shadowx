# Variantes cache — QC bloquant (rejet Nabil 26 déc. 2026 😢)

Les 3 variantes « autres visages / autres blagues »
(`exports/autres-visages-blagues/`) ont été rejetées : **lip-sync
approximatif** (voix TTS neuve sur des bouches cache qui disaient
autre chose), **pas assez nouveau**, **même cadrage**. Elles avaient
passé le QC fichier (loudness/gel/noir) : ce QC ne prouve ni la
synchro bouche, ni la nouveauté. Corrigé en permanent, pas seulement
sur ces clips.

## Règles bloquantes (`shadowx_variant_qc.py`)

Mesure absente = refus, renommer le plan ne contourne pas.

1. **Lip-sync mesuré** (`variant_lipsync_measured`) — tout dialogue
   nouveau (TTS/voix neuve) sur une bouche visible du cache exige une
   preuve : SyncNet LSE-C ≥ 6,0 et LSE-D ≤ 8,0, ou offset
   bouche/voix ≤ 40 ms avec couverture ≥ 90 %. « Approximatif »,
   méthode inconnue ou chiffres insuffisants = refusé.
   Exemptions déclarées seulement : audio d'origine du cache (la
   bouche dit exactement ce dialogue), bouche non visible / voix off
   sans gros plan bouche.
2. **Nouveauté mesurée** (`variant_novelty_min`) — score ≥ 50/100 ET
   ≥ 2 axes : dialogue nouveau overlap ≤ 50 % (30), cadrages variés
   (25), structure réordonnée/multi-source (20) ou coupes (15),
   cast/décor nouveau (15), captions/grade (10). Voix TTS + captions
   sur le même plan = 40/100 : refusé. Overlap dialogue non mesuré
   ou > 50 % présenté comme autre blague : refusé.
3. **Cadrage varié** (`variant_framing_diversity`) — ≥ 2 cadrages
   distincts mesurés (échelle/crop), cadrage dominant ≤ 80 % de la
   durée. Cadrage non déclaré = refusé.

## Branchement pipeline

- `shadowx_cache_recompose.build()` : porte `assert_variant_go()`
  avant tout rendu, plan dérivé du montage réel ; 3 cadrages en
  rotation (large centre / punch gauche / punch droite) + grade léger
  par segment — plus jamais le même cadrage du début à la fin.
  L'audio reste le dialogue d'origine du cache.
- Auto-learn : 3 règles bloquantes apprises du rejet
  (`tts_on_cache_mouths`, `variant_novelty_weak`,
  `variant_same_framing`) — 71 règles au total, appliquées par
  `check_plan_learned` à tout plan variante, même renommé.
- Doctor : check `variante_cache_qc` (plan rejeté reproduit = NO-GO
  40/100 sur les 3 règles, plan cache audio varié = GO).

## Ce que ça change pour « autres visages / autres blagues »

Une autre blague sur un visage cache n'est livrable que si le
lip-sync est prouvé mesuré (MuseTalk/SyncNet sur GPU, ou bouche non
visible), avec cadrages variés et nouveauté ≥ 50/100. Sinon ShadowX
refuse et la voie honnête reste : nouveau clip généré (Gemini/GPU)
ingéré QC GO dans le cache, puis variantes audio d'origine.
