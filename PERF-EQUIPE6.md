# ShadowX — Axe 6 performance / cache hit (équipe 6)

Local, 0 €, rien publié. Travail limité à trois fichiers, créés le
2026-12-26 : `shadowx_perf_equipe6.py`, `test_perf_equipe6.py`,
`PERF-EQUIPE6.md`. Aucune donnée cache modifiée, doctor partagé et
autres axes non touchés, aucune intégration dans le manager/pipeline
(décision séparée).

## Mesure d'abord (baseline, avant tout code d'optimisation)

Machine : 4 CPU, Python 3.12.3, catalogue réel 120 templates / 103 clips,
`data/index.json` 234 Kio. Requêtes : les 84 cas étiquetés FR/EN/AR de
`bench_semantic.py` (lus par AST, sans importer le manager).

| Poste | Baseline mesurée |
|---|---|
| `json.loads(index.json)` | médiane 1,63 ms (n=200) |
| Construction `SemanticIndex` | médiane 162 ms (n=5) ; vocab 950, 8 562 features, 46 227 entrées de postings |
| Recherche complète 120 templates | médiane 1,27 ms, p95 2,68 ms (84 requêtes ×3) |
| Recherche fautes de frappe | médiane 1,30 ms |
| Lookup id linéaire (dernier/absent) | médiane 0,005 ms |
| Search historique `shadowx.py` (`json.dumps` ×120/requête) | médiane 7,25 ms |
| Empreinte historique (id+keywords+title_fr) | médiane 0,096 ms |
| Hit fichier pro-cache 7 360 103 octets : stat / copie / SHA-256 | 0,003 / 2,9 / 9,1 ms (médianes) |

Profilage (`cProfile`, 1 680 recherches) : `_typo_candidates` ≈ 42 % du
temps cumulé (balayage du vocabulaire de longueur ±2 à chaque unité de
requête inconnue), puis la boucle couverture unité × template
(885 600 appels `_unit_matched`). C'est là, et seulement là, que
l'optimisation a été portée.

Rappel historique (non re-mesuré ici) : hit lookup+copie+SHA médiane
0,019 s (`bench-proof-results.json`), P@1 sémantique 98,5 % via le
manager complet (`bench-semantic-results.json`), rendu rapide −18,8 %.
Le P@1 **brut** du seul moteur sémantique, mesuré ici sur les mêmes
étiquettes, est de 97,1 % (66/68) avant comme après : l'écart avec
98,5 % vient des ajustements du manager, hors périmètre de cet axe.

## Optimisations implémentées (exactes, pas approximatives)

1. **`FastIndex.search`** — mêmes scores, même ordre, mêmes textes de
   raison que `SemanticIndex.search` :
   - candidats faute de frappe par index inversé char-grammes → mots
     (même seuil 0,45, même ensemble, testé token par token) ;
   - couverture par index inversés stem/concept → documents, additions
     flottantes dans le même ordre par document ;
   - `top_k` : `heapq.nsmallest` sur la même clé totale que le tri
     d'origine (−score **arrondi**, −cosinus arrondi, id), détails
     construits seulement pour le top-k. Un appelant qui filtre/ajuste
     ensuite (manager) doit garder `top_k=None` (aussi accéléré).
   - Piège attrapé par le banc : la raison d'origine formate le score
     **brut** (`35,5 -> "score 35"`), pas l'arrondi à 0,1 — corrigé,
     6 écarts/84 avant correction, 0 après.
2. **`BoundedLRU`** thread-safe, borné en entrées (512) et octets
   approx. (8 Mio) ; élément surdimensionné jamais stocké.
   `search_cached` : clé canonique incluant l'empreinte catalogue,
   copies défensives (mutation par l'appelant sans pollution, testé).
3. **`canonical_key`** typée : ordre dict/set indifférent, mais
   `1 ≠ "1" ≠ True ≠ 1.0`, NFC, NaN/Inf et types inconnus rejetés
   (jamais de `str()` silencieux). Équivalences assumées : tuple=list,
   −0,0=0,0. Coût : médiane 0,034–0,055 ms contre 0,006–0,009 ms pour
   le `json+sha256` du rendu — à réserver aux clés où la distinction
   de type compte, pas aux chemins chauds déjà sûrs.
4. **`catalog_fingerprint`** complète (tous les champs alimentant
   `template_fields`) : l'empreinte historique ne voyait pas un
   changement de description/prompt/tags → index périmé silencieux
   (démontré par test). Coût médian 1,18–1,23 ms contre 0,095 ms,
   payé à la construction/au rechargement seulement.
5. **`CatalogCache`** : pas de relecture/re-parse/rebuild si
   (inode, mtime_ns, taille) inchangés ; rebuild seulement si
   l'empreinte complète change. `verify_hash=True` disponible.
6. **`lookup(id)` O(1)** (premier gagnant en cas de doublon, comme un scan).

Surcoût mémoire des index inversés : ≈1,3 Mio (borne haute par
`sys.getsizeof` profond, chaînes partagées comptées plusieurs fois).
Surcoût de construction : min 162,9 ms contre 157,4 ms (+3,5 %) en
A/B entrelacé — amorti après une dizaine de recherches top-5.

## Chiffres avant / après (banc intégré, A/B entrelacé)

`python3 shadowx_perf_equipe6.py bench --rounds 5|7` — 3 exécutions le
2026-12-26 au matin, machine partagée avec les autres équipes
(loadavg 1,9–7,2) : les p95 sont pollués par le parallélisme, les
**médianes** ci-dessous sont les plages des 3 runs (n=420 à 588 par poste).

| Poste | Avant (médiane) | Après (médiane) | Gain médian |
|---|---|---|---|
| Recherche complète 120 | 1,47–1,74 ms | 0,94–1,17 ms | ×1,25–1,85 (−20 à −46 %) |
| Recherche top-5 (avant : complet + slice) | 1,52–1,61 ms | 0,54–0,60 ms | ×2,7–2,8 (−62 à −64 %) |
| Recherche top-5, cache hit (requête répétée) | 1,52–1,61 ms | 0,013–0,014 ms | ×115–119 (−99 %) |
| Catalogue synthétique ×10 (1 200 templates), top-5 | 10,7–12,5 ms | 4,4–4,8 ms | ×2,2–2,8 |
| Chargement catalogue (hit) | `json.loads` 1,38–1,49 ms (+ rebuild ~160 ms si refait) | `CatalogCache.get` 0,004 ms | relecture+parse évités |
| Lookup dernier id | 0,005 ms | <0,001 ms | O(n) → O(1), négligeable à 120 |
| Hit fichier 7,36 Mo : stat / copie / SHA-256 | 0,004 / 3,0–10,1 / 10,7–14,4 ms | inchangé (lecture seule) | la copie reste le plancher du hit |

Exactitude, à chaque run : **0 écart / 84 requêtes** pour
top_k ∈ {1, 5, 10, None} (id, score, cosinus, couverture, matched,
missing, accepted, raison), 0 écart top-5 à 1 200 templates,
P@1 brut 97,1 % avant = après.

## Tests

`python3 -m unittest test_perf_equipe6 -v` → **26 tests, OK** (~4,5 s) :
égalité complète synthétique + catalogue réel 84 requêtes, préfixe
exact top-k, `extra_text`, fautes de frappe, arabe/anglais/génériques/
hors-catalogue/vide, clé canonique (collisions, NFC, refus), LRU
(bornes, éviction, surdimensionné, threads), cache requêtes
(mutation, borne), empreinte (trou historique), `CatalogCache`
(hit, rechargement sans rebuild, rebuild, verify_hash) — catalogues
synthétiques en répertoire temporaire, catalogue réel en lecture seule.

## Limites honnêtes

- Gains en valeur absolue modestes à 120 templates (~1 ms/requête) :
  le vrai plancher d'un hit reste la copie du clip (3–10 ms pour
  7,36 Mo) et sa vérification SHA-256 (9–14 ms) si elle est exigée.
  L'intérêt croît avec le catalogue (×10 mesuré) et les requêtes
  répétées (cache hit 0,013 ms).
- `FastIndex` réutilise volontairement les internes de
  `shadowx_semantic` (`query_units`, `_features`, `_vectorize`,
  `_unit_matched`…) : c'est la garantie d'identité des scores, mais un
  couplage — si ces internes changent, les tests d'égalité échouent
  bruyamment au lieu de dériver en silence.
- `CatalogCache` par défaut fait confiance à (inode, mtime_ns, taille) :
  une réécriture même taille avec mtime restauré passerait inaperçue.
  `verify_hash=True` lève ce doute au prix d'une relecture+SHA par accès.
- Le cache de requêtes est par processus et par instance ; la clé
  inclut l'empreinte catalogue, donc pas de résultat périmé via une
  instance reconstruite, mais aucun partage inter-processus.
- Mesures sur machine partagée (équipes en parallèle) : médianes
  stables entre runs, p95 non significatifs ce matin-là. Rejouer le
  banc sur machine calme avant toute promesse chiffrée externe.
- Rien n'est intégré au manager/pipeline/render : brancher
  `FastIndex`/`CatalogCache`/`canonical_key` dans les chemins de
  production est une décision séparée (le manager a besoin du
  classement complet, donc `top_k=None` là-bas).
