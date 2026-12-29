# ShadowX — invention de scènes inconnues (29 déc. 2026)

Problème : `shadowx_new_video.parse_prompt()` retombait **en silence**
sur ville/marche quand le prompt demandait un lieu/action inconnu
(ex. « sous-marin » → ville). Vidéo fausse, sans le dire = défaut.

Module : `shadowx_invention_scene.py` (nouveau, stdlib seule, CPU,
0 €, rien généré ni publié — il décide et spécifie, le moteur local
ou le L3 exécutent). Aucun module existant modifié.

## Ce qu'il fait

1. **Détection FR/EN/AR** : lieux/actions connus du moteur (10 lieux,
   8 actions, synchro vérifiée par `doctor` en lecture du source),
   31 concepts inconnus catalogués (sous-marin, volcan, station
   spatiale, grotte, château, train, avion, stade, banquise…),
   16 actions et 21 entités hors moteur, + heuristique
   prépositionnelle hors catalogue (« dans une serre tropicale »).
2. **SceneSpec inventé** : lieu, milieu, entités, actions, palette,
   caméra, complexité picturale, foule requise, interdits, et
   **règles de logique déduites du milieu** — sous l'eau ⇒
   respiration/bulles/pas de feu ; véhicule ⇒ pilote visible mains
   aux commandes ; espace ⇒ combinaison/apesanteur ; volcan ⇒
   fumée, distance de sécurité ; lieu peuplé ⇒ gens visibles ;
   historique ⇒ aucun objet moderne. Universel : aucun
   logo/plaque, pas de fondu d'ouverture, récit but→action→
   conséquence.
3. **Décision honnête, jamais de fallback silencieux** :
   `generer_local_pictural` / `router_L3_photorealiste`
   (Gemini/Flow/Kaggle, complexité ≥ 0,72 ou photoréalisme demandé
   ou concept rejeté 3 fois) / `refuser_motive` (contradictions
   bloquantes : feu sous l'eau, espace sans casque, sous-marin dans
   le désert, poisson conducteur hors d'eau, jour+minuit, véhicule
   sans pilote… ; aucun lieu devinable ; confiance < 0,40 avec
   scène proposée à valider). Si c'est inconnu, le message le dit
   et propose la scène inventée. `fallback_silencieux: false`
   toujours.
4. **Auto-apprentissage** : chaque invention et chaque refus (=
   leçon) va dans `data/inventions-scenes.jsonl` — **hash du
   prompt seulement, jamais le prompt brut**. Même concept revu =
   réutilisation du savoir avec variation (graine/angle/palette,
   jamais un doublon) et confiance +0,04. Rejet (`rejeter`) =
   confiance −0,15 par leçon, routage L3 après 3 rejets : on ne
   répète pas le local rejeté.

## CLI

```bash
python3 shadowx_invention_scene.py analyser "un sous-marin explore les profondeurs"
python3 shadowx_invention_scene.py analyser --json "…"   # pour les agents
python3 shadowx_invention_scene.py analyser --sans-journal "…"  # à blanc
python3 shadowx_invention_scene.py inventions            # résumé du journal
python3 shadowx_invention_scene.py rejeter volcan "trop plat"
python3 shadowx_invention_scene.py doctor
```

Exit `analyser` : 0 génération/routage, 2 refus motivé.
API : `analyser(prompt, journal_path=…, enregistrer=True)`,
`inventions()`, `marquer_rejet(concept, raison)`, `doctor()`.

## Preuves (29 déc. 2026, exécuté en direct)

- Tests `tests/test_shadowx_invention_scene.py` : **13/13** via
  `tests/run_all.py` (sous-marin, volcan, station spatiale→L3,
  prompt connu souk, prompt absurde contradictoire→refus + leçon,
  aucun lieu→refus, heuristique serre, AR + EN, photoréaliste→L3,
  journal/réutilisation sans prompt brut, rejets→confiance↓→L3,
  doctor, SceneSpec complet JSON).
- `doctor` : OK — dont synchro lieux/actions avec le moteur (il a
  détecté en direct l'ajout parallèle de l'action `nage` et forcé
  la mise à jour du module) et anti-fallback sous-marin.
- 3 exemples CLI réels journalisés : sous-marin FR → local
  pictural (confiance 0,85) ; volcan FR → local pictural (0,82) ;
  station spatiale AR → L3 (0,85, puis 0,89 en réutilisation au
  2e passage). Voir `data/inventions-scenes.jsonl` (4 entrées).

## Limites honnêtes

- Le catalogue est fini (31 concepts) : hors catalogue,
  l'heuristique propose un lieu deviné avec confiance basse et
  refuse sous 0,40 plutôt que d'inventer n'importe quoi. Étendre =
  ajouter une entrée dans `CONCEPTS`, jamais contourner.
- Lexique AR/EN partiel (déclencheurs principaux, pas conjugaisons
  complètes) ; pluriels FR/EN tolérés, négations simples.
- Il spécifie la scène, il ne la rend pas : le pictural local doit
  encore savoir dessiner le lieu inventé (ou le L3 le fabriquer),
  et la QC frames reste la preuve finale. Décision GO ≠ vidéo pro.
- Confiance = heuristique calibrée à la main, pas une probabilité
  mesurée sur des rendus.
- Rien déployé (VPS/GitHub), rien publié, 0 €.
