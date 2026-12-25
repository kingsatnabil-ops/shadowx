# ShadowX alimenté par les données agents existantes — 2026-12-21

Oui : les agents peuvent alimenter ShadowX avec leurs productions déjà existantes, en local et gratuitement.

## Fait
- Avant : 35 templates / 36 clips / 7 usages.
- Ingérés : 18 clips propres produits par les agents (6 spots MaBoutique, 2 Shorts Léo & Lila, 6 Shorts Bedroom Dark Slow refaits, 4 segments drama), déduplication SHA-256 contre le cache existant, aucun doublon ajouté.
- Après : 53 templates / 54 clips / 25 usages, réutilisation coût GPU 0.
- Registre de droits : `data/rights-registry.json`, 19 entrées, source `propre-agent`, licence `own`, visibilité privée, consentement de partage = non. Rien ajouté à la bibliothèque commune, rien publié.
- Métadonnées ingérées : structure/rythme/cadrage seulement ; consigne de réincruster produit/texte/prix, ne pas réutiliser marque ni personnes telles quelles.
- Recherche vérifiée : « spot produit hiver », « short musique nuit », « short enfant sons », « bijoux étrennes » renvoient des hits cache.
- Hit rate : toujours l'échantillon de test v2 (5 lookups, 80 % pondéré) — pas un hit réel de production ; mesure 10-14 jours toujours requise.

## Limites
- Clips avec marque/texte/personnages incrustés = structures privées, pas masters propres partageables.
- Droits musique/voix des productions existantes non revérifiés titre par titre : privé seulement tant que non clarifiés.
- Aucune donnée personnelle, aucun secret, aucun contact ingéré.
