# Nouveauté bloquante vs anciennes vidéos (26 déc. 2026)

Rejet Nabil : des « versions » présentées comme nouvelles étaient la
même vidéo. `shadowx_variant_qc` juge une variante vs **sa source**,
sur faits déclarés (`new_captions`, `segment_reorder`…) ; rien ne
comparait une candidate à **l'historique complet**. Ce module comble
le trou, **isolé** : aucun branchement pipeline pour l'instant, rien
publié, aucun comportement existant modifié.

## Module

- `shadowx_novelty.py` — `fingerprint(video)`,
  `similarity_axes(a, b)`, `evaluate_novelty(candidate, history)`,
  `assert_novel(...)`, `status()`. Stdlib seule.
- `tests/test_shadowx_novelty.py` — 15 tests.

Empreinte par vidéo (clés FR/EN, `shots[]` ou listes plates ou
`dialogues[]` d'un `rapport.json` cache-versions) : identité de plan
(`plan_id`/`segment_id`, ou `source`+bornes — même source, bornes
différentes = plans différents), réplique (texte entendu normalisé :
casse/ponctuation/accents latins ignorés, arabe conservé), cadrage,
décor, grade, par plan.

## Métrique

Similarité 0..1 par axe, face à l'ancienne **la plus proche**
(un seul doublon suffit, pas de moyenne qui le dilue) :

| Axe | Poids | Mesure |
|---|---|---|
| plans | 0,30 | Dice multi-ensemble des identités de plan |
| répliques | 0,25 | Dice multi-ensemble des textes normalisés |
| ordre | 0,15 | ½ LCS(séquence)/max + ½ Dice des bigrammes adjacents |
| cadrage | 0,12 | Dice par plan |
| décor | 0,10 | Dice par plan |
| grade | 0,08 | Dice par plan |

**Nouveauté = 100 × (1 − similarité pondérée)** vs la plus proche.

## Seuils bloquants (NO-GO si l'un tombe)

1. **Nouveauté < 40/100** vs la plus proche ancienne.
2. **Coeur identique** : plans ≥ 80 % ET répliques ≥ 80 % — refusé
   même réordonné/recadré/regradé (nouveauté brute 43 dans ce cas,
   bloqué quand même : cosmétique sur la même blague).
3. **Même montage** : plans ≥ 80 % ET ordre ≥ 80 % — refusé même
   avec dialogue/voix neufs (le cas rejeté le 26 déc.).
4. **< 2 axes coeur changés** (plans/répliques/ordre, similarité
   ≤ 65 % chacun).
5. **Mesure absente = refus** : axe manquant sur la candidate ou sur
   une ancienne comparée (backfill d'empreinte exigé, pas d'invention).

## Calibration (mesurée, tests)

| Cas | Nouveauté | Verdict |
|---|---|---|
| identique | 0 | NO-GO |
| grade seul changé | 8 | NO-GO |
| dialogue neuf seul, même montage/cadrage | 25 | NO-GO |
| cadrage+décor+grade neufs, même blague/ordre | 30 | NO-GO |
| même blague réordonnée + cosmétique complet | 43,1 | NO-GO (coeur) |
| réassemblage 2/4 segments, ordre/cadrage/grade neufs | ~59 | GO |
| plans+répliques neufs, même décor | 90 | GO |
| 4 recettes cache-versions entre elles (rotation cadrages + grade par recette, même décor supposé) | ≥ 40 toutes paires | GO |

Note calibration : v1 vs v3 des recettes (2/4 segments communs) tombe
à 38,7 si cadrage/décor/grade étaient **aussi** identiques — le seuil
40 force donc au moins un axe visuel réellement différent sur un
réassemblage à moitié repris. Au rendu réel (rotation de cadrages,
grade par recette), les 4 recettes passent.

## Branchement proposé (non fait, décision séparée)

1. `shadowx_cache_versions.render()` : `assert_novel(recette +
   cadrages/grade du rendu, historique des rapports)` avant rendu.
2. `shadowx_cache_recompose.build()` : idem vs sketchs déjà livrés.
3. Historique = `rapport.json` existants enrichis cadrage/décor/grade
   par segment (aujourd'hui absents des rapports : backfill requis,
   sinon refus « non mesuré » — voulu).
4. Doctor : ajouter `status()` de ce module.

Limite honnête : l'empreinte juge le plan déclaré/mesuré (identités,
textes, étiquettes), pas les pixels ; deux plans d'ids différents
mais visuellement identiques ne sont pas détectés ici (dHash existant
dans `shadowx_growth2` pour ce cas, à combiner au branchement).
