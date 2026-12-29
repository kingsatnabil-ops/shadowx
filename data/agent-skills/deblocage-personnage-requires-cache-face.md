# Débloquer un personnage requires_cache_face

- name: deblocage-personnage-requires-cache-face
- category: personnage
- source: muse-volet-c
- version: 1
- status: active
- updated: 2026-12-28T21:33:52+00:00
- tags: personnage, cache, deblocage, qc

Faire entrer proprement qardoucha, hajja-fatima ou yassine-souk dans le cache GO, sans jamais les servir ni les nommer avant.

Quand l'utiliser : un scénario demande un personnage bloqué requires_cache_face (qardoucha, hajja-fatima, yassine-souk, candidats synthétiques).
Procédure :
1. Refuser le service immédiat et toute caption nommant le personnage sur l'image d'un autre.
2. Générer le brief avec shadowx_personnages_voix.brief_deblocage(id) : seuls tenue, traits et physique déjà écrits dans la bible sont repris, aucun visage inventé dans le texte.
3. Génération L3 gratuite seulement (Gemini/Flow ou Wan Kaggle), 0 euro, dialogue exact écrit avant génération.
4. Entrée cache seulement après checklist complète : identité relue sur planche (animal = contrôle visuel, pas ArcFace), voix transcrite mot à mot, sous-titre = mots réellement dits, droits attestés par écrit, loudnorm -14 LUFS mesuré, QC 0 critique.
QC bloquante : tant que le clip propre n'est pas GO, requires_cache_face reste vrai ; un seul critère manquant = toujours bloqué, pas de demi-déblocage.
Connaissance réécrite pour ShadowX le 28 déc. 2026 (volet C) d'après PERSONNAGES-CACHE.md et QARDOUCH.md ; aucun code tiers copié ni exécuté.
