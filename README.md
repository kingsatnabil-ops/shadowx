# ShadowX — CacheX

**Calculé une fois, personnalisé pour toi.**

ShadowX is a free, open cache for product videos. It is not a fake GPU and it does not create raw GPU power. Its strength is shared reuse: when a video structure is generated once, everyone can personalize it with their own product photo, price, logo, text and colors — without regenerating. The more people use it, the larger the common cache grows, and the fewer generations are needed. Shared reuse is how a community can outrun repeated GPU work.

## How it works
1. A request arrives (FR/AR manager included).
2. ShadowX searches the common anonymized cache.
3. Hit: personalize locally with ffmpeg, export MP4, GPU cost 0.
4. Miss: generate once with your own free/existing route, then ingest the result.
5. With explicit consent, the anonymized structure joins the common library for everyone.

## Privacy
Private by default. Shared entries contain no brand, price, logo, photo, email, phone or URL. Contributors are hashed pseudonyms. Sharing requires explicit consent and rights attestation, and can be revoked by the contributor.

## Quick start
```bash
python3 src/shadowx.py list
python3 src/shadowx.py stats
python3 src/shadowx_manager.py ask "video produit, marque MaBoutique, prix 29,99 €"
```

## Contribute a template
See CONTRIBUTING.md. Clean masters only: no baked brand/price/text, rights you can redistribute.

## License
Code: MIT. Common library structures: shadowx-common-v1 (see LICENSE-COMMON.md).

## Recadrage 21 déc. 2026 (Claude / Build / ChatGPT)
Local d'abord, pas de cache public anonyme, GitHub = code pas données, pas de vente.
`src/shadowx_v2.py` : clé canonique, hit rate mesuré pondéré avec seuils d'arrêt,
ingestion vidéos libres avec registre droits obligatoire, agents transparents
(mémoïsation runtime). Plan 5 masters propres : `docs/MASTERS-PROPRES.md`.
Équivalent GPU seulement après mesure : 123 hits/jour ≈ 1× RTX 4090 évitée, jamais possédée.

## Mother index (fichier mère)
`src/shadowx_mother.py` builds one central local index
(`data/mother-index.json` on your machine): canonical keys, templates,
rights, stats and pointers to distributed clips. Clips stay where they
are; the index only points to them by SHA-256. `data/mother-index.shared.json`
is the anonymized shareable index (consented structures only, content-addressed
pointers, no brand/price/photo/path/contact). A cache miss is generated once
with your own free route, then `register-generation` enriches the mother
index so the next identical request is a hit at GPU cost 0.
See `docs/FICHIER-MERE.md`.


## v3 — améliorations
Analyse adaptative, recomposition loudnorm, hit droits-aware, révocation propagée, audit fichier mère, stats multi-agents : voir `docs/AMELIORATIONS-V3.md`. Tests : `python3 -m unittest discover -s tests -v` (CI GitHub Actions incluse, rien publié sans feu vert).
