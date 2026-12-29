# QC équipe 1 — garde bloquante voix = sous-titre (26 déc. 2026)

Local, 0 €, aucun réseau, rien publié, aucun paiement.
Fichiers de cet axe uniquement : `shadowx_qc_equipe1.py`,
`tests/test_qc_equipe1.py`, ce document. Aucun fichier partagé modifié
(`shadowx_qc.py`, `shadowx_learn.py`, `shadowx_doctor.py` intacts).

## Le trou comblé (mesuré, pas supposé)

La garde existante `subtitle_arabic_terms` (shadowx_learn) et
`validate_captions` (shadowx_cache_recompose) ne bloquent que
4 formes exactes (`tkchab`, `t9chab`, `lmdamma`, `mdamma`), uniquement
dans le sous-titre, sans aucun timing par segment.

Corpus de preuve (16 défauts de sous-titre, même entrée des deux côtés) :
ancienne garde **2/16 bloqués**, nouvelle garde **16/16 bloqués**,
**0 faux positif** sur 3 captions saines (التكشيطة/المدمة exacts,
« damma » mot français, URL contenant le mot).

Défauts qui passaient avant et sont maintenant bloquants (critique) :
variantes `takchita/tekchitta/tkchita/t9chita/taqchita/tkchabek/
lmdama/mdama/madamma/almdamma` ; fautes arabes `التكشاب/تكشيته/
المدامة/المدمه/لمدامه` ; arabe déjà reshaped (formes de présentation
U+FB50–U+FEFE, double traitement bidi) ; caption mensongère inverse
(sous-titre écrit المدمة, voix ne le dit pas) ; voix sans sous-titre ;
script voix lui-même translittéré (le TTS lirait « tkchab »).

## Gardes mesurées ajoutées (majeur = NO-GO aussi)

Verdict GO seulement si **0 critique ET 0 majeur**. Chaque défaut
porte `measured` + `threshold` ; le rapport porte les métriques
(`max_onset_offset_s`, `min_coverage`, `max_cps`,
`min_token_recall/precision`, `static_tail_s/head_s`).

| Garde | Seuil |
|---|---|
| Offset début sous-titre vs voix | ≤ 0,15 s |
| Sous-titre fini avant la voix | ≤ 0,12 s d'avance |
| Sous-titre qui traîne après la voix | ≤ 0,80 s |
| Couverture de la durée voix | ≥ 90 % |
| Lecture sous-titre | ≤ 20 car./s, ≥ 0,70 s si > 12 car. |
| Voix = sous-titre mot à mot (rappel + précision) | ≥ 0,85 chacun |
| Début sous-titre sur grille beat (si déclarée) | ≤ 0,04 s |
| Superposition de deux sous-titres | ≤ 0,04 s |
| Queue statique (après voix + dernier changement visuel) | ≤ 1,00 s |
| Tête statique avant première voix | ≤ 1,50 s |
| Scène quasi statique mesurée (`motion_ratio`, > 2 s) | ≥ 0,05 |
| Timings voix absents sur un dialogue | majeur (synchro non prouvée) |

Exceptions explicites, jamais silencieuses : `caption_summary: true`
par segment désactive l'égalité mot à mot (résumé assumé) mais **pas**
les gardes de termes ; `require_timings=False` (ou
`plan["qc_equipe1"]={"require_timings": false}`) = mode rapport pour
plans historiques sans timings, les autres gardes restent bloquantes.
URLs retirées avant scan ; diacritiques arabes acceptés sur la forme
exacte (التَّكْشِيطَة passe) ; ال optionnel pour la présence du terme.

## Entrée attendue

Plan compatible `qc_plan`, enrichi par segment : `voice_start/voice_end`
(timings voix mesurés), `caption_start/caption_end` (défaut
`start`/`start+dur`), ou `caption_segments[]` avec les mêmes champs ;
plan : `video_dur`, `voice_end`, `last_visual_change_at`,
`beats`/`beat_grid_s`, `extra_text_events`, `captions` (tous scannés).

```python
from shadowx_qc_equipe1 import qc_equipe1, assert_qc_equipe1
out = qc_equipe1(plan)          # {verdict, critical, major, defects, metrics}
assert_qc_equipe1(plan)         # lève si NO-GO
```
CLI : `python3 shadowx_qc_equipe1.py plan.json` (exit 1 si NO-GO).

## Tests

`python3 tests/run_all.py tests/test_qc_equipe1.py` → **24/24 VERT**
(défaut historique rejeté, variantes, fautes arabes, reshaped, caption
mensongère, offset 0,70 s mesuré rejeté, couverture, CPS, queue
statique 3,8 s rejetée, beat, overlap, faux positifs évités, entrées
invalides sans crash ; cas sain GO : onset max 0,05 s, couverture
min 0,985, CPS max 8,48, rappel/précision 1,0, queue 0,4 s).

## Intégration à faire (par le parent, non faite ici)

1. Brancher dans `qc_plan` (shadowx_qc.py) ou dans le pipeline sketch :
   `errs += [d["message"] for d in qc_equipe1(plan)["defects"]]`,
   en mode strict pour sketch-darija/dialogue, `require_timings=False`
   en rapport pour les styles sans timings voix émis.
2. Faire émettre `voice_start/voice_end` par segment par le rendu/TTS
   (aujourd'hui les plans ne les portent pas partout : sans eux, le
   mode strict bloque à juste titre, synchro non prouvée).
3. Ajouter un check doctor `qc_equipe1` (import + cas sain/défaut)
   dans shadowx_doctor.py — non touché par cet axe.
4. À terme, remplacer les 4 formes de `subtitle_arabic_terms` /
   `BANNED_CAPTION_TERMS` par `check_terms` pour une seule source.

## Limites honnêtes

- QC de **plan/timings déclarés**, pas d'écoute du fichier rendu :
  si les timings déclarés mentent, ce module ne le voit pas. La
  vérification audio réelle (transcription alignée) reste à brancher.
- Égalité mot à mot = tokens normalisés (ال, hamza, ة/ه de comparaison
  seulement) : un synonyme darija différent bloque en mode strict,
  c'est voulu (« voix = sous-titre »), `caption_summary` est la sortie.
- Liste de variantes curée, pas exhaustive de toutes les
  translittérations possibles ; les fautes arabes couvertes sont les
  plausibles de تكشيطة/المدمة, pas un correcteur orthographique général.
- Réalisme visuel : hors périmètre de ce module (motion_ratio seulement
  si mesuré en amont) ; le jugement humain final reste à Nabil.
