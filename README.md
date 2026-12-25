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

## Measured results — 2026-12-23

Intent routing, hard clip tags and a miss journal were added after a real
failure: a nature/music request was asked for a brand and price before the
cache was even searched. Search now happens before questions; brand/price
are only required for e-commerce intent.

Measured on the author's local cache (90 templates / 85 clips, private data
not in this repo):

- Routing bench, 40 labelled requests (10 per intent): **40/40 correct bucket**
- Nature/music requests asked for brand/price: **0**
- Classification + search p95: **10.8 ms** (median 9.6 ms)
- Precision@5: **0.839** on 39 labelled queries; hit@5: 39/39
- Cache hit for "beach at sunset for a slow jam, no people": **0.08 s**
- Demo video assembled from cached clips only: 15 s, produced in **70.8 s**
  of local CPU encoding, **0 GPU, 0 generation credits**
- Test suite: **27/27 passing**

The bench also runs on the synthetic example index shipped in
`data/index.json` (no clips, no private data):
`python3 src/bench_shadowx.py`

Honest limits: routing and tags are lexical (no LLM, no embeddings); reuse
only works for what the cache already contains; no external production user
yet — the bench is author-written, not customer traffic.

## v4 — intent routing, hard tags, miss journal (2026-12-23)
- `src/shadowx_manager.py`: intent routing (musique_nature / enfants /
  methode / ecommerce / autre), search before questions, `gaps` report.
- `src/shadowx_tags.py`: hard tags per clip (scene / moment / personnes /
  mood / role_audio); "sans personnage" and requested moment are hard filters.
- `src/bench_shadowx.py`: 40-request labelled bench.
- Misses are journalised (`data/misses.jsonl`, git-ignored): frequent gaps
  become the next templates to generate once, then reuse at GPU cost 0.

## Mise à jour 2026-12-25 — code complet, gratuit, aucune vente

Le code à jour est à la **racine** du dépôt (les copies `src/` des anciens
modules sont synchronisées). Nouveautés depuis le 23 décembre :

- Interface locale 1 clic : `python3 ui/shadowx_ui.py` puis
  http://127.0.0.1:8765/ (personnalisation logo/prix/photo, mode
  Boutique PRO avec porte QC visuel ≥ 70/100, sinon pas de livraison).
- Recherche sémantique locale FR/AR/EN (`shadowx_semantic.py`) :
  précision@1 mesurée 98,5 % sur 84 requêtes étiquetées, rejet honnête
  hors catalogue.
- Rendu plus rapide (`shadowx_render.py`) : miss froid −18,8 % mesuré,
  re-rendu identique ≈ 0,31 s, hit cache 0,005–0,042 s mesuré localement.
- Templates métier FR/AR (`shadowx_metier.py`, `templates-metier/`) :
  café, boutique, immobilier, salon, artisan ; boutique v4
  (`shadowx_boutique_v4.py`, QC visuel 89/100 sur la démo interne).
- QC bloquant + auto-learn (`shadowx_qc.py`, `shadowx_learn.py`,
  `data/learned-rules.json` : 25 règles apprises, privé par défaut).
- Voix Edge FR/AR/EN optionnelle + sous-titres mot à mot
  (`shadowx_voice.py`) ; timeline/keyframes/manifeste droits
  (`shadowx_timeline.py`) ; vrai QR code (segno BSD vendoré).
- Installation : `./install.sh --check` puis `./install.sh`
  (Windows : `install.bat`). Guide : `README-TESTEURS.md`.

Honnêteté : **code seulement** dans ce dépôt — aucun clip, aucune photo
produit, aucune donnée personnelle, aucun secret. Le cache local de
référence (120 templates / 103 clips au 24 décembre 2026) n'est pas
inclus ; un clone démarre avec l'index d'exemple synthétique. Les SFX
WAV ne sont pas inclus (catalogue + licence MIT dans
`assets/sfx-contentskills/`, attributions dans `THIRD_PARTY.md`).
**0 utilisateur externe vérifié au 25 décembre 2026** : premiers
testeurs recherchés, retours via les issues GitHub. Suite complète
`python3 tests/run_all.py` : une partie exige le cache/photos/SFX
locaux (147/164 sur clone propre le 25 décembre 2026) ; la CI GitHub (workflow historique,
`unittest discover`) lance les tests stdlib ; les suites exigeant
Pillow/numpy sont skippées proprement quand ces dépendances
optionnelles sont absentes, et tournent en local quand elles
sont installées.
