# ShadowX Plus — tout le reste utile (2026-12-27)

Ordre Nabil : « Et tout ce que tu peux d'autres ». Complète les
13 verticales (`VERTICALES.md`) et les 54 techniques
(`TECHNIQUE-AUTO-APPRENTISSAGE.md`) sans les dupliquer.
Code : `shadowx_plus.py` · tests : `tests/test_shadowx_plus.py` ·
catalogue généré : `exports/plus/`.

## 37 capacités ajoutées, 6 familles

- **Distribution** : accessibilité (sous-titres exacts, contraste,
  audiodescription), déclinaisons 1 source → 7 plateformes,
  calendrier éditorial (rien publié sans ordre), A/B hooks/titres/
  miniatures, SEO sans spam, commentaires → idées + modération.
- **Données** : analytics → verdicts (chiffres fournis seulement,
  échantillon < 1 000 impressions = verdict suspendu), planificateur
  de quota gratuit (score < 55 différé, paid=false), localisation
  devises/dates/culture pour les 9 pays Hivernia.
- **Confiance** : registre droits + expirations (inconnu = bloqué),
  sécurité PII/marques/mineurs, provenance chaînée SHA-256 type
  C2PA maison avec étiquette L0-L3, sauvegarde/intégrité du cache
  (restauration testée), collaboration rôles/revue/approbation,
  marketplace contributeurs (consentement révocable), API/SDK/
  webhooks/MCP (authentification obligatoire).
- **Production** : présentations/pitchs, support client FAQ vérifiée,
  recrutement/formation interne, événementiel, mémoire familiale
  (jamais faire dire à un défunt ce qu'il n'a pas dit), restauration
  d'archives étiquetée.
- **Audio/image/interactif** : podcast + livre audio, miniatures/
  affiches, visite 3D/AR (mesures réelles), live/stream.
- **Domaines** : e-commerce général, services locaux, santé/finance/
  juridique (information sourcée datée seulement, jamais de conseil
  personnalisé ni de promesse de gain — bloqueurs durs), voyage,
  mode/beauté, cuisine, sport, animaux, agriculture/élevage (3joul :
  animal réel, prix daté, CTA abonnement si pas à vendre).

## Utilitaires réellement calculés (CPU, 0 €)

- `declinaisons(duree)` : durées cibles et coupes par plateforme.
- `provenance_manifest` / `verifier_provenance` : chaîne SHA-256,
  niveau honnête L0-L3 exigé, rupture = rejet.
- `quota_plan(jobs, quota)` : sélection par score sous quota gratuit.
- `analytics_resume(...)` : CTR/rétention depuis chiffres fournis.
- `calendrier(debut, nb, cadence)` : file éditoriale à approuver.
- `priorites()` : les 37 capacités triées par priorité.

## Limites honnêtes

Planifier/calculer ne génère aucun pixel ni aucune voix. Nouveau
visage/voix = L3 Gemini/Flow/Wan gratuit + QC, dépôt inbox,
ingestion, entrée cache seulement si GO. Montage/recomposition =
L1/L2 étiqueté, jamais génération. Rien publié, 0 €.
