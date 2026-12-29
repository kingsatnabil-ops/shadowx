# Problèmes ShadowX cache — réglés un par un (28 déc. 2026)

Déclencheur : job ChatGPT plage/combat `force_new` resté
`awaiting_generation` sans MP4 ni explication.

| # | Problème | Correctif | Preuve |
|---|----------|-----------|--------|
| P1 | `force_new` contournait le cache en aveugle | Double voie : lookup lecture seule toujours fait, `cache_alternative` L0 retournée, job L3 en parallèle (`shadowx_pipeline.py`) | tests pipeline 6/6 |
| P2 | `awaiting_generation` éternel, aucun fournisseur | Sonde fournisseur + deadline 900 s ; `sweep()` -> `blocked_provider_unavailable` motivé + fallback, jamais faux MP4/ETA | 5 jobs locaux périmés bloqués, 2e sweep 0 nouveau |
| P3 | Statut opaque pour ChatGPT/agents | `job_status()` : âge, fournisseur, `eta_s=null`+raison, `next_action`, fallback | test dédié |
| P4 | Feed `pending_qc` coincé, chemins relatifs faux | Chemins réparés 15/15, SHA-256 + ffprobe vérifiés, promotion avec preuve QC Vol.14 GO 15/20 | 15 servables, 0 quarantaine |
| P5 | Jobs doublons accumulés | `sweep()` détecte 4 doublons de spec, rapportés sans suppression aveugle | rapport sweep |

Code : `shadowx_cache_problemes.py` (`sweep` / `feed` / `status`),
tests `tests/test_shadowx_cache_problemes.py` 4/4, pipeline 6/6,
règles Claude 5/5.

Limites honnêtes : aucun GPU/clé API vidéo => nouveau visage/clip
L3 reste génération manuelle gratuite Gemini/Flow + ingest ; le
correctif supprime l'attente silencieuse, il ne fabrique pas de
pixels. Déploiement VPS et publication GitHub : seulement sur oui
explicite de Nabil (le job plage/combat vit sur le VPS).
