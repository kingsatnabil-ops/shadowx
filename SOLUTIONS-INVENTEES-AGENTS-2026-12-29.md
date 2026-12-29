# Solutions inventées par les agents — 29 déc. 2026

Demande Nabil : Claude bloqué sur vidéo nature sous-marine via ShadowX
(moteur local sans lieu sous-marin ni action nage → marche ville/plage),
« demande lui de nous trouver des solutions ou l'invente pour shadowx »,
« et tous les agents aussi nous inventé nous besoins ».

3 agents en parallèle, 0 €, rien publié, rien déployé VPS/GitHub.

## 1. Moteur sous-marin (implémenté, prouvé)
- `shadowx_new_video.py` : lieu `sous-marin` + action `nage`, prioritaires
  sur plage/promo/parapluie, 0 personnage humain, style étiqueté
  `animation-picturale-cpu`.
- Rendu : eau turquoise, rayons de soleil, coraux, 3 bancs de poissons,
  tortue héros 4 nageoires, bulles, particules, audio eau stéréo.
- Démo `exports/nouvelles-videos/nage-sous-marin-seed290701.mp4` :
  7,00 s, 1280×720, QC 5/5, -14,10 LUFS / TP -3,92, planche QC relue.
- Tests `tests/test_shadowx_sous_marin.py` 5/5, non-régression moteur OK.
- Limite : pictural CPU, pas photoréaliste ; plongeur humain non rendu.

## 2. Invention de scènes inconnues (implémenté, prouvé)
- `shadowx_invention_scene.py` : détecte lieu/action inconnus FR/EN/AR
  (31 concepts catalogués + heuristique), invente un SceneSpec raisonnable
  (palette, caméra, règles logique du milieu), décide local pictural /
  L3 photoréaliste / refus motivé. Jamais de fallback silencieux
  ville/plage (`fallback_silencieux: false`).
- Auto-apprentissage : journal hash seul, réutilisation avec variation,
  rejets = leçons, 3 rejets → L3.
- Tests 13/13, exemples réels sous-marin/volcan/station spatiale AR.
- Limite : spécifie et décide, ne rend pas ; non branché en gate
  pré-rendu MCP (prochaine étape).

## 3. Route photoréaliste honnête (implémenté, prouvé)
- `shadowx_route_photorealiste.py` : plan classé cache L0/L1 → image
  locale DreamShaper animée (étiquetée) → Kaggle Wan batch → Gemini/Flow
  brief + ingest QC → pictural local. Coût/délai/qualité/bloqueur exact
  par route, anti-visage-faux (âge/ethnie/vêtements explicites ou bloqué).
- Brief sous-marin prêt : `exports/route-photorealiste/brief-sous-marin.md`
  (prompt EN, négatif, QC frames bloquante).
- Tests 7/7. Limite : planifie, ne génère pas ; photoréaliste gratuit =
  jeton Kaggle de Nabil (voie sécurisée) ou retour quota Gemini.

## Suite recommandée
1. Brancher `shadowx_invention_scene.analyser()` en gate pré-rendu
   (new_video + MCP) : fallback ville/plage impossible en production.
2. Déployer local → VPS sur ordre de Nabil (skills + modules).
3. Jeton Kaggle (geste Nabil) → validation 1 clip Wan sous-marin réel.
