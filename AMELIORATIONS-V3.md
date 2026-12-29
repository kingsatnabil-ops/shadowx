# ShadowX — améliorations v3 (21 déc. 2026)

Local, gratuit, rien publié. Module : `shadowx_improve.py`, tests : `tests/test_shadowx.py` (11 tests).

## Gains mesurés
- **Analyse** : coupes adaptatives 1 passe 480p avec scores de scène.
  Avant (seuil fixe 0,35 pleine résolution) : 0 coupe sur le spot
  bijoux 20,4 s. Après : coupe à 10,033 s, 2 segments, palettes
  3 couleurs/segment, silences audio, score qualité 87/100.
- **Recomposition** : bug réel corrigé — l'audio du 1er segment +
  `-shortest` tronquait la sortie à 10,4 s ; piste complète +
  loudnorm : 20,4 s, -14,64 LUFS, TP -1,46, aperçu JPG, zones sûres.
- **Hit** : synonymes FR, racinisation, Jaccard, top 3. Hit ≠ servable :
  droits non approuvés = `hit_bloque_droits`, export refusé.
  Ex. « cadeaux bijou bracelet promo » → hit bracelet tennis (0,559),
  bloqué droits quarantaine. Miss propre sur hors-catalogue.
- **Droits** : révocation propagée (partagé mère + bibliothèque
  commune purgés), attribution par export.
- **Fichier mère** : audit pointeurs (76 entrées, 0 manquant au
  21 déc.), classement qualité (usages/réutilisations/droits/partagé),
  aucune suppression automatique.
- **Multi-agents** : stats par agent/session depuis le journal lookups.

## Limites honnêtes
- Détection de coupes sur fondus doux reste approximative (2 segments
  détectés, structure réelle plus fine) ; textes jamais inventés
  (sous-titres embarqués ou fournis, pas d'OCR).
- Hit réel de production toujours à mesurer 10-14 jours ; équivalent
  GPU démontré = 0 sans cette mesure.
- 75/76 entrées mère en quarantaine droits : revue asset par asset
  requise avant export/partage.
