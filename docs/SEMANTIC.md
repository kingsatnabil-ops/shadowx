# ShadowX — recherche sémantique locale (2026-12-25)

Remplace le choix **lexical** du manager (recouvrement de mots, seuil ≥ 4)
par une recherche **sémantique locale légère**, 100 % bibliothèque standard
Python : aucun modèle téléchargé, aucune API, aucun paiement, aucun GPU.

## Moteur (`shadowx_semantic.py`)

- **Embeddings creux TF-IDF** pondérés par champ (keywords 3,0 >
  titre/description FR/AR 2,5 > tags scène/moment/mood 2,0 >
  prompt canonique 1,5 > id/parent 1,2 > catégorie 1,0 > prompt complet
  0,12), TF en `poids^0,65`, IDF sur les 120 templates, cosinus via index
  inversé.
- **Concepts multilingues FR/AR/EN** (~110 axes) : plage/beach/شاطئ,
  crépuscule/dusk/غروب, collier/necklace/قلادة, senteur→parfum,
  baskets→chaussure… Une requête EN ou AR retrouve un template décrit en FR.
- **Phrases** : « coucher de soleil », « tombée du jour », « sans
  personnage », « old town », « مدينة قديمة », « sac à main »…
- **Char n-grams 3-4** : fautes de frappe (colier≈collier,
  crepuscul≈crépuscule, restorant/piza/fondan→pizza).
- **Normalisation arabe** (alefs, ة/ه, ى/ي, diacritiques, préfixe ال) et
  racinisation légère FR/EN.
- **Score 0-100** = 0,6·cosinus normalisé + 0,4·**couverture** (part des
  unités de contenu de la requête retrouvées dans le template ; les mots
  génériques — produit, studio, musique, cadeau… — pèsent 0,3).
- **Rejet honnête** : accepté seulement si score ≥ **38** ET couverture
  ≥ 50 % ET au moins une unité spécifique retrouvée. Sinon le manager
  déclare un miss (brief de génération / `no_hit`), jamais un clip
  générique trompeur. Invariant : `score >= 38` ⇔ accepté (un rejeté est
  plafonné à 37, l'ajustement d'intention ne peut pas le faire passer).
- Filtres durs existants conservés (tags personnes/moment, filet lexical
  « sans personnage »), ajustement intention/rôle borné, template
  « méthode » pénalisé hors intention méthode (un prompt n'est pas un clip).
- Marque et prix retirés de la requête sémantique (pas du contenu visuel :
  « unboxing, marque TestShop » ne doit pas être rejeté).
- Index en mémoire, cache par empreinte du catalogue : l'auto-learn /
  l'ingestion change l'empreinte → reconstruction automatique.
- Le job expose `semantic: {score, cosine, coverage, matched, missing,
  accepted, reason}` et les candidats avec couverture.

## Benchmark avant/après (`bench_semantic.py`, résultats `bench-semantic-results.json`)

84 requêtes étiquetées : 68 positives (36 FR paraphrases/synonymes/fautes,
16 EN, 16 AR) + 16 hors catalogue (ski, surf pour chiens, fusée, football,
صاروخ… rejet attendu). « Avant » = copie fidèle de l'ancien scoring lexical
(seuil ≥ 4), mêmes requêtes, même catalogue (120 templates / 103 clips).

| Métrique | Avant (lexical) | Après (sémantique) |
|---|---|---|
| Précision@1 | 76,5 % | **98,5 %** |
| Hit@5 | 82,4 % | **100 %** |
| MRR | 0,787 | **0,993** |
| Précision des acceptés | 85,0 % | **98,5 %** |
| Faux acceptés hors catalogue | 1/16 | **0/16** |
| Faux rejetés (positives) | 9/68 | **0/68** |
| P@1 FR / EN / AR | 97,2 / 56,2 / 50,0 % | **100 / 100 / 93,8 %** |
| Latence médiane / p95 (chaud, min de 5) | 12,3 / 33,0 ms | **4,7 / 8,0 ms** |

Seul échec P@1 restant : « سوار لامع هدية » (bracelet brillant cadeau) →
spot bijoux étrennes (qui contient un segment bracelet) avant le template
bracelet tennis dédié. Étiquette non déplacée pour flatter le score.

Banc historique 40 cas (`bench_shadowx.py`) : bon bucket 40/40 avant et
après, hit@5 pertinent 39/39, servi sans question 39/40, précision@5
0,862 → 0,920 ; recall@5 plafonné 0,832 → 0,696 parce que la liste servie
est filtrée par le seuil honnête (moins de génériques dans le top 5 :
ex. parfum = 1 clip exact au lieu de 5 e-commerce génériques). Latence
médiane 13,2 → ~6-10 ms ; p95 en un seul passage bruité par la
construction froide de l'index sur la 1re requête.

Coût froid : import + construction d'index ~0,7-1,0 s par processus
(mesuré 3×), ensuite ~5-7 ms/requête en moyenne. L'UI serveur et le
manager en processus long amortissent ce coût ; un `ask` CLI unique le paie
une fois (négligeable devant un rendu).

## Tests

- `tests/test_shadowx_semantic.py` : 8 tests (cross-langue EN/AR→FR,
  synonymes, fautes, rejet honnête ×6, invariant score⇔seuil sur tout le
  classement, filtres durs, no_hit manager, cache/reconstruction d'index,
  normalisation arabe) — **8/8 OK**.
- Suite complète : 40 tests, **1 échec préexistant** indépendant de ce
  changement : `test_tags_durs_filtre_personnes_moment` attend 20 clips
  nature, le catalogue en compte 36 depuis l'ingestion Vol.13 (20 Vol.12 +
  16 Vol.13) ; `data/index.json` non modifié par ce travail.

## Limites honnêtes

- Ce n'est **pas un modèle neuronal** : la sémantique = lexique de concepts
  + TF-IDF + char n-grams. Un synonyme absent du lexique et du corpus n'est
  pas deviné (score bas / rejet, jamais d'invention). Étendre = ajouter une
  ligne dans `CONCEPTS`.
- Le seuil 38 / couverture 50 % est calibré **sur ce banc** (84 requêtes
  écrites pour le catalogue actuel) : pas une garantie hors distribution.
  La marge mesurée est large (hors catalogue : scores ≤ 37 plafonnés,
  couverture ≤ 20 % ; positives acceptées ≥ 55 en général), mais un nouveau
  domaine de catalogue mérite de nouvelles requêtes étiquetées.
- La pertinence reste **textuelle** (titre/keywords/tags/prompts de
  l'index), pas visuelle : un template mal étiqueté dans l'index sera mal
  retrouvé. Le QC bloquant pertinence visuelle (`shadowx_qc.py`) reste la
  garde au rendu.
- Intentions EN/AR sans prix : routées « autre » → `cache_hits`/`no_hit`
  honnêtes (pas de marque/prix exigés) ; avec prix en € → e-commerce.
  La détection d'intention elle-même n'a pas été modifiée.
