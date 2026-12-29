# ShadowX — Preuve hit cache (benchmark local reproductible)

Généré par `bench_proof.py` le 2026-12-24T23:51:01+00:00 (Africa/Casablanca) /
2026-12-24T23:51:01+00:00 UTC. Chiffres mesurés sur la machine ci-dessous, aucun
chiffre estimé. Relancer le script régénère ce rapport et
`bench-proof-results.json` avec de nouvelles mesures.

## Reproduire

```bash
cd ~/workspace/gpu-video/cache/shadowx-autonome
PYTHONDONTWRITEBYTECODE=1 python3 bench_proof.py --runs 5
```

Sorties de ce run : `bench-proof-out/20261224-235101/` (copies hit + exports miss),
`bench-proof-results.json` (données brutes), ce fichier.
Aucun réseau, aucune IA externe, 0 dépense, aucun module/donnée existant
modifié (lecture seule + sorties propres au benchmark).

## Machine

- Linux-7.0.0-58-generic-x86_64-with-glibc2.39
- CPU logiques : 4 · RAM totale : 7.8 Gio
- Python 3.12.3 · ffmpeg version 9.1 Copyright (c) 2000-2026 the FFmpeg developers
- Cache disque OS **chaud** (fichiers déjà lus avant le run ; aucun vidage
  du cache noyau) : un premier accès à froid serait plus lent, non mesuré ici.
- Index au moment du run : 120 templates /
  103 clips (champs de `data/index.json`,
  120 templates dans la liste).

## Fichiers utilisés (ffprobe)

| Rôle | Fichier | Taille (o) | Durée (s) | Vidéo | Audio | Débit (bit/s) |
|---|---|---|---|---|---|---|
| Source hit (pro-cache) | `data/pro-cache/31bb8e300cda29912f83076ec4aec798e7726ddb4cea37d2303801b323fcfd8d.mp4` | 7360103 | 15.067 | h264 1080x1920 @30/1 | aac | 3908019 |
| Source miss (démo) | `exports/demo-shadowx-15s.mp4` | 13629039 | 15.067 | h264 1080x1920 @30/1 | aac | 7236657 |
| Sortie miss run 1 | `bench-proof-out/20261224-235101/miss-1x1-1.mp4` | 6333720 | 15.1 | h264 1080x1080 @30/1 | aac | 3355613 |

SHA-256 source hit : `6e9ca43c8628b9075cfd8ff5f0e5679ded5d8d31dd609b0cbb56e3f8cf960c85` (chaque copie hit est
revérifiée par hash pendant le benchmark ; échec = arrêt du script).

## Protocole et résultats (5 répétitions, `time.perf_counter`)

### (a) Hit cache — lookup clé déterministe + copie + vérification SHA-256

`shadowx_pro.cache_get(clé, ".mp4")` sur `data/pro-cache/`, copie du fichier
prêt à livrer, hash de la copie comparé à la source.

médiane **0.0191 s** · min 0.0156 s · max 0.0462 s · n=5 · runs [0.0184, 0.0462, 0.0156, 0.0191, 0.0369]

### (b) Miss / personnalisation locale — export 1:1 ffmpeg (sans IA)

Variante absente du cache produite localement :
`ffmpeg -i exports/demo-shadowx-15s.mp4 -vf crop=1080:1080:(iw-1080)/2:(ih-1080)/2,setsar=1,format=yuv420p -c:v libx264 -crf 18 -preset medium -r 30 -c:a aac -b:a 128k -ar 48000 -movflags +faststart <sortie>`

médiane **37.785 s** · min 35.4399 s · max 57.0541 s · n=5 · runs [46.0032, 57.0541, 37.785, 36.0168, 35.4399]

**Ratio médian miss/hit : ×1978.3** — indicatif
seulement : le hit livre un fichier 9:16 déjà prêt, le miss fabrique une
variante 1:1 différente. Ce n'est pas un A/B à sortie identique.

### (c) Recherche dans le cache/index

Chargement de `data/index.json` : médiane **0.0019 s** · min 0.0018 s · max 0.0171 s · n=5 · runs [0.0171, 0.0025, 0.0019, 0.0018, 0.0018]

`parse_request` + `score_templates` du manager (aucun rendu, aucune
écriture), 5 requêtes × 5 répétitions, toutes requêtes confondues :
médiane **0.0123 s** · min 0.0099 s · max 0.0159 s · n=25 · runs [0.0139, 0.0102, 0.0101, 0.0101, 0.0101, 0.0127, 0.0125, 0.0125, 0.0125, 0.0124, 0.0123, 0.0122, 0.0123, 0.0122, 0.0122, 0.0159, 0.0123, 0.0123, 0.0123, 0.0123, 0.0101, 0.0099, 0.0099, 0.0099, 0.0105]

| Requête | Intention | Médiane (s) | Top 3 (score) |
|---|---|---|---|
| je veux une vidéo plage au crépuscule pour un slow jam, sans personnage | musique_nature | 0.0101 | var-test-plage-slowjam-2026-12-23-45571db0 (38), var-bds-vol13-nature-01a-12bb65ce (37), var-bds-vol12-nature-01a-ace0acca (35) |
| vidéo pour mon collier tennis, marque Hivernia, prix 24,99 € | ecommerce | 0.0125 | ecom-27-collier-tennis-eclat (20), var-ecom-27-collier-tennis-eclat-898777c6 (17), var-ecom-27-collier-tennis-eclat-d1dd962e (16) |
| histoire Léo et Lila au parc avec un ballon | enfants | 0.0122 | enfant-ballon (31), var-agent-leo-lila-short-short3-video-v2-6bfb43d0 (19), var-agent-leo-lila-short-short3-orchestre-10-8ad77406 (19) |
| méthode plan de scène film avant génération | methode | 0.0123 | method-higgsfield-film-scene-plan (36), method-higgsfield-film-take-check (22), method-higgsfield-previz-to-film (22) |
| clip marina et yachts la nuit pour ma playlist rnb, sans personnage | musique_nature | 0.0099 | var-bds-vol12-nature-08b-784a359e (37), var-bds-vol12-nature-02b-ab057c52 (32), var-bds-vol12-nature-02a-87f1b2d3 (23) |

### (d) Recherche CLI en sous-processus (démarrage Python inclus)

`python3 shadowx.py search "bijou tennis"` → dernière ligne :
« HIT cache coût GPU 0 »

médiane **0.0802 s** · min 0.0782 s · max 0.0969 s · n=5 · runs [0.0969, 0.0782, 0.0802, 0.081, 0.079]

## Ce que ça prouve

- Sur cette machine, un export déjà en cache local se retrouve, se copie et
  se vérifie (SHA-256) en 0.0191 s
  en médiane, contre 37.785 s pour
  fabriquer localement une variante absente par ré-encodage ffmpeg.
- La recherche lexicale dans l'index (120
  templates) répond en 0.0123 s
  en médiane en processus, et la CLI complète en
  0.0802 s.
- Le protocole est reproductible tel quel par un testeur disposant du
  dossier : une commande, sorties horodatées, données brutes JSON.

## Ce que ça ne prouve PAS

- **Hit local ≠ hit chez un autre utilisateur.** Tout est mesuré sur la
  machine de Nabil, cache déjà rempli. Aucun transfert, aucune
  synchronisation entre utilisateurs n'est mesuré ici.
- **0 utilisateur externe vérifié au 24 déc. 2026** : aucun hit de
  production par un tiers n'est établi par ce benchmark.
- Pas de génération IA mesurée : un vrai miss « nouveau clip » (Flow/Gemini
  ou Wan) prendrait bien plus longtemps et dépend de quotas externes —
  non mesuré ici, volontairement (aucune IA externe dans ce protocole).
- Cache OS chaud, une seule machine, un seul fichier hit et un seul type
  de miss : pas une promesse de latence sur un autre poste, un disque lent
  ou un fichier plus gros. Le temps de copie croît avec la taille du fichier.
- Le hit mesuré est la livraison d'un fichier déjà prêt (lookup + copie +
  hash), pas un rendu de personnalisation (incrustation marque/prix/photo)
  par-dessus un template en cache : ce rendu-là resterait un ré-encodage
  local de l'ordre du miss (b), non mesuré séparément ici.
- La qualité/pertinence du template trouvé n'est pas évaluée ici (voir
  `bench_shadowx.py` pour le routage) ; seul le temps est mesuré.
