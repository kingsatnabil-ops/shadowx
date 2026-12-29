# ShadowX — QC défauts visuels visibles/logiques (29 déc. 2026)

## Le défaut

`exports/bedroom-humain/bedroom-humain-version-33s.mp4` a été
présentée avec un QC « pilotes visibles, mains au volant, aucun
défaut ». Nabil 😢 : « Même ça à bcp défaut », « Visible et
logique ». Relecture frame par frame : yeux fermés, regard caméra,
une main sur la portière, pas de ceinture, téléphone en main,
voiture sur piste cyclable puis plage puis foule, conducteur
non identifiable, lunettes de soleil la nuit, doigts fusionnés,
rétroviseurs/pare-brise déformés, chronologie nuit→jour→nuit,
même angle répété, titre sur un seul plan, fin quasi noire.
Détail : `exports/bedroom-humain/DEFAUTS-VISIBLES-LOGIQUE.md`.

**Cause racine** : `qc_frames_checked=True`, un booléen, suffisait.
Le système ne voyait rien et croyait la case cochée.

## Le correctif — `shadowx_qc_defauts_visuels.py`

Deux couches, branchées dans la porte unique
`shadowx_defect_solutions.evaluate()` (section 10) et dans le
doctor (`qc_defauts_visuels`) :

1. **Mesures pixels automatiques** (`evaluate_video`) : 1re et
   dernière frame noires, fondu au noir de fin, plan quasi noir,
   flou (variance laplacienne), plans quasi identiques (dHash).
   Sur la vidéo Bedroom réelle : `fin_quasi_noire` mesuré.
2. **Revue sémantique structurée bloquante** : yeux/mains/
   ceinture/téléphone/lunettes/route/géométrie ne sont pas
   détectables de façon fiable en CPU sans modèle de vision —
   le module ne prétend pas les voir (`semantic_vision: false`).
   Il rend le GO impossible sans revue frame par frame, plan par
   plan, liée à la planche contact horodatée (SHA-256,
   `contact_sheet()`) et à des timestamps couvrant chaque plan.
   Champ absent = NO-GO, jamais supposé bon. Booléen seul =
   `revue_visuelle_absente`.

Codes bloquants : `yeux_fermes_conduite`, `regard_hors_route`,
`mains_hors_volant`, `sans_ceinture`, `telephone_en_main`,
`route_illogique` (piste cyclable/plage/foule/sans route),
`lunettes_soleil_nuit`, `conducteur_non_identifiable`,
`geometrie_vehicule_deformee`, `doigts_fusionnes`,
`visage_deforme`, `contexte_gens_illogique`,
`chronologie_incoherente` (temps qui recule sans transition
déclarée), `angle_repete_sans_histoire`, `pas_de_fil_conducteur`,
`titre_incoherent`, `revue_visuelle_incomplete`,
`plan_sans_frame_relue`, + codes pixels.

Déclenchement : livraison finale + clips humain/véhicule/musique,
ou dès qu'une `visual_review` est fournie.

## Preuves (29 déc. 2026)

- `python3 shadowx_qc_defauts_visuels.py` : Bedroom NO-GO,
  15 codes ; booléen seul NO-GO ; plan propre GO.
- Vidéo réelle + revue réelle liée à la planche
  `exports/bedroom-humain/qc-planche-horodatee.jpg` :
  NO-GO, 35 défauts, 16 codes dont `fin_quasi_noire` mesuré
  pixels. Rapport : `exports/bedroom-humain/QC-DEFAUTS-AUTO.json`,
  revue : `exports/bedroom-humain/revue-visuelle.json`.
- Sans revue : NO-GO aussi.
- Tests : `tests/test_shadowx_qc_defauts_visuels.py`.

## Limites honnêtes

- Le système ne « voit » toujours pas les yeux/les mains tout
  seul : il force une revue structurée rattachée aux frames et
  bloque tout ce qui n'est pas prouvé plan par plan. Une revue
  mensongère reste possible — mais elle laisse une trace signée
  (relecteur + SHA planche + timestamps), contrairement au
  booléen anonyme.
- Vrai œil automatique = modèle de vision (Kaggle GPU gratuit
  ou Gemini) en amont pour remplir la revue ; la porte, elle,
  est en place.
- QC GO ≠ pro : verdict final à Nabil.
