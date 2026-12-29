# Personnages / voix / skills — volet C (28 déc. 2026 soir)

Rien publié, 0 €. Aucun visage, aucune voix, aucune réplique inventés.

## Bible + routage (`shadowx_personnages_voix.py`)

Les registres étaient en pièces séparées (personnages cache, faces
synthétiques, banque voix, ميمون) sans vue unique : un agent pouvait
proposer le TTS historique ar-MA sur une bouche parlante, nommer un
personnage bloqué en caption, ou demander une réplique absente de la
banque comme si elle pouvait être fabriquée.

- `bible()` : 17 personnages assemblés des registres existants —
  10 servables, 7 bloqués `requires_cache_face` (hajja-fatima,
  yassine-souk, qardoucha, nour-patissiere, omar-facteur,
  lina-horlogere, maimoun), jamais servis ni nommés en caption.
  قردوش (singe) et كاردوش بائع العصير restent distincts.
- Banque voix : 11 segments Gemini exacts, 6 personnages, hash WAV
  vérifiés. 4 servables sans segment banque (salma-tkchab,
  youssef-djellaba, ren-dojo, kai-cimes) : audio cache d'origine tel
  quel ou génération L3 gratuite — jamais TTS/clone en bouche
  parlante.
- `route_voice()` : réplique exacte ou rôle → segment banque ;
  réplique absente → refus motivé + répliques disponibles + étape
  L3 ; personnage bloqué → refus + brief de déblocage.
- `qc_plan()` bloquant : TTS/clone, pitch/tempo sur segment banque
  (exact = inchangé), sous-titre ≠ texte exact, segment d'un autre
  personnage, bouche étrangère, caption nommant un bloqué, droits
  inconnus = quarantaine → NO-GO.
- `brief_deblocage()` : prompt L3 gratuit reprenant seulement
  tenue/traits/physique déjà écrits + checklist d'entrée cache
  (identité planche, voix mot à mot, droits attestés, -14 LUFS,
  QC 0 critique) avant tout `requires_cache_face=false`.
- Audit écrit dans `data/personnages-voix-bible.json`.
- Tests : `tests/test_shadowx_personnages_voix.py` (14 tests ;
  suite personnages/voix/qardouch 39/39 le 28 déc. au soir).

## Skills ajoutés (registre local 57 → 60 actifs, 0 quarantaine)

Connaissance réécrite et attribuée, aucun code tiers copié :

- `routage-voix-banque-exacte` (voix)
- `deblocage-personnage-requires-cache-face` (personnage)
- `droits-personnage-voix-quarantaine` (qc)

## Pack GitHub prêt, non publié (`shadowx_pack_github.py`)

`exports/github-pack/shadowx-github-pack.tar.gz` + `manifest.json`
(`published: false`) : code, docs, tests, skills, assets MIT/BSD
attribués. Exclus : données locales (sauf agent-skills), exports,
jobs, médias, ui, onboarding, secrets, et 2 tests contenant des
faux secrets de fixture. Scan secrets par motifs sur tout le texte
inclus : 0 motif, sinon pack refusé. Publication = oui explicite
du propriétaire seulement.

## Limites honnêtes

- Identité non mesurée (pas d'ArcFace ici) : dit `non_mesure`.
- Déblocage réel des 7 personnages = génération L3 gratuite + QC
  GO, pas ce module.
- Droits par clip restent à attester clip par clip.
