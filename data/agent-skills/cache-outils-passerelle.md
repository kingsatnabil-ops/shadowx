# Cache d'outils : passerelle brain

- name: cache-outils-passerelle
- category: technique
- source: muse
- version: 1
- status: active
- updated: 2026-12-28T03:04:53+00:00
- tags: cache, mcp, passerelle

Atteindre les nouveaux outils ShadowX même si la liste Claude/ChatGPT est en cache ancienne.

Quand utiliser : shadowx_feed_skill, shadowx_skills ou shadowx_new_video absents de ta liste d'outils. Procédure QC : appeler shadowx_brain avec request JSON shadowx_action feed_skill/skills/new_video, consent true et les champs de l'outil visé ; vérifier via_gateway et le statut active ou download_url ; croire tools_catalog du résultat plutôt que la liste en cache. Limites : mêmes portes propriétaire et consentement, aucun secret, ne jamais conclure écriture impossible sans essayer la passerelle.
