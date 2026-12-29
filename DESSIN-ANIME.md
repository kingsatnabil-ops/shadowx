# ShadowX — dessin animé : règles permanentes (25 déc. 2026)

Ordre de Nabil : les problèmes du dessin animé Milo & Louna v1 ne
doivent plus exister sur ShadowX, pour **tous les futurs dessins
animés**, pas seulement la v2.

## Verrou permanent (QC + auto-learn)
- `shadowx_qc.is_cartoon_plan(plan)` détecte un dessin animé par
  métadonnées, bloc `cartoon`, personnages/dialogues déclarés, ou
  vocabulaire personnage/animation (titre, thème, tags, visuels).
  **Omettre `vertical`/`niveau`/`cartoon` ne permet pas d'échapper.**
- `shadowx_qc.qc_cartoon(plan)` bloque avant rendu : bloc `cartoon`
  obligatoire (`cartoon_defaults()` = modèle conforme), halo doux
  (alpha ≤ 40, rayon ≤ 240 px, **cumul des couches ≤ 0,35**),
  diversité des gabarits ≥ 65 %, caption claire ≥ 56 px, marge bas
  ≥ 320 px, pastille personnage sans chevauchement du texte, poses
  vivantes (parallaxe + squash/stretch + intensité ≥ 0,2 par scène),
  zones sûres personnages, continuité jour/nuit déclarée, lip-sync
  sur les timings de mots, musique `dessin-anime`, fondu
  0,12–0,35 s, titre d'accroche dès 0,2 s, ≥ 1 SFX/scène.
- `shadowx_content.qc_storyboard` : un storyboard dessin animé
  **sans plan QC est rejeté**.
- Auto-learn : 7 checks `cartoon_*` bloquants appris des défauts v1
  (+ échappatoire et chevauchement caption), appliqués par
  `check_plan_learned` à tout plan détecté cartoon. État :
  32 règles bloquantes au total, 36 événements, 0 partageable.
- Les plans commerce/café sans personnage ne sont pas concernés
  (testé : pas de faux positif).

## Tests de régression
`tests/test_shadowx_dessin_anime.py` :
- plan Milo & Louna v2 réel : QC + auto-learn OK ;
- reproduction des défauts v1 : rejetée (QC et `appris[...]`) ;
- lip-sync : bouche fermée entre les mots, ouverte pendant ;
- **permanent** : autre dessin animé (robot + chat) conforme OK,
  même plan avec défauts v1 rejeté, suppression du bloc `cartoon`
  rejetée, storyboard sans plan rejeté, plan café non concerné.

## Référence v2
`shadowx_dessin_anime.py` → `exports/dessin-anime-milo-louna-v2/`
(1080×1920, voix v1 réutilisées en cache, musique originale
`dessin-anime`, loudnorm -14 LUFS). Limite droits inchangée :
voix Edge = service Microsoft non officiel, commercial bloqué au
manifeste. Rien publié.

## Socle général Build (permanent)
- `shadowx_episode.py` : **config unique** `CONFIG` (graine
  déterministe 20261225, format, loudnorm, caption, halo, musique,
  preview), **WorldState** par scène (personnages, objet et son état
  present→perdu→cherche→trouve→partage, moment, lieu ; continuité
  vérifiée, objet téléporté/temps qui recule/saut de position =
  rejet), **formulaire 4 champs** exactement (`titre`,
  `personnages`, `objet`, `morale`), **LINES source unique**
  générées du formulaire (voix/captions/storyboard en dérivent,
  aucune copie de réplique dans le code de rendu).
- **Preview 6 images** avant encode (1/scène + planche, dimensions
  config, variance, hash) et **porte pré-encode unique**
  `assert_pre_encode` : plan QC + auto-learn + WorldState + preview
  verte, sinon aucun encode ne démarre.
- **3 épisodes verts avant suite** : pomme / graine / ballon produits
  par la même porte (`exports/3-episodes-verts.json`) ;
  `three_episodes_green` bloque la suite si un épisode est rouge.
- Tests : `tests/test_shadowx_episode.py` (config/graine, LINES
  source unique, formulaire, WorldState, preview+porte, 3 verts).
