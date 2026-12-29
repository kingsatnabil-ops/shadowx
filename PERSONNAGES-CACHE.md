# Personnages cache modifiables — plan Claude appliqué

25 déc. 2026, ordre Nabil : les personnages du cache doivent pouvoir
être modifiés (voix, caractère, physique) sans problème. Rien publié.

## Défauts corrigés

1. Recomposition cache = mêmes visages/voix, captions seules changeaient.
2. Caption nommant un personnage absent de l'image (Hajja Fatima sur
   le couple tkchab) : sketch renommé honnêtement, garde auto-learn
   `character_identity_mismatch` bloquante (62 règles).
3. Aucun registre ni preuve de modification.

## Système (`shadowx_characters.py`)

- Registre durable `data/characters.json` : 6 personnages originaux
  ancrés sur les clips GO du cache (Salma, Youssef, Hajja Fatima,
  Yassine, Ren, Kai), fingerprint SHA-256 par profil.
- **Voix** : voix ar-MA Jamal/Mouna + pitch ±4 demi-tons + rate
  0,85–1,18, appliqués par calcul local, durée recalée (apad/atrim,
  écart A/V ≤ 0,04 s — défaut desync trouvé et corrigé).
- **Caractère** : traits (drole, calme, sage, fier, bavard, sec,
  chaleureux, malin…) → dialogue darija propre à chaque trait.
- **Physique** : zoom 1,0–1,22, hue ±35°, saturation, contraste,
  tenue décrite ; bornes sûres, au-delà = déformation rejetée.
- **QC cast bloquant** : profils valides, aucun nom protégé, style
  présent dans le cache GO (quarantaine interdite), variantes du même
  clip distinctes (distance voix+physique+caractère ≥ 1,0 mesurée).
- Branché agent `shadowx_characters` (CLI/MCP/API, allow_read) et
  doctor `personnages_cache`.

## Preuves rendues (`exports/personnages-claude/`)

4 variantes depuis cache GO, QC mesuré GO 0 critique / 0 majeur :
Salma -14,08 LUFS, Youssef -14,09, Ren -13,96, Kai -13,89,
1080×1920, coût génération 0. Hajja/Yassine : profils prêts mais
`requires_cache_face` — pas de preuve vidéo tant que leur visage
n'est pas GO dans le cache (jamais de caption mensongère).

## Limite honnête

Le cache ne crée pas de nouveau visage : voix/caractère/physique sont
des variantes paramétriques du personnage déjà calculé GO. Un visage
nouveau entre une fois dans le cache en GO, ensuite variantes à vie
à coût 0. Jugement final : Nabil.

## Rendu sketch complet + génération de personnages (`shadowx_character.py`)
- Variantes sketch 9:16 complètes depuis le cache GO : voix
  pitch -4..+4 / tempo 0,90..1,10 (image+voix même tempo),
  caractère joyeux/fier/comique/sérieux/timide (répliques darija,
  ordre, rythme), physique teinte ±40°, saturation, silhouette
  0,96..1,04, punch-in, miroir. Hors bornes = refus, aucun morphing.
- `generate <graine>` : nouvelle fiche originale déterministe
  (nom/rôle/tenue/caractère/voix/physique, `data/generated-characters.json`)
  rendue depuis le cache GO + brief d'entrée cache du nouveau visage.
- Preuves : 3 variantes couple QC GO 0/0/0 (-14,27/-13,88/-13,79 LUFS,
  hashes distincts, planche relue), 2 personnages générés QC GO
  (Salma couturière timide, Yasmine libraire comique), tests 4/4.
- Bugs corrigés : synchro A/V exacte frames 24 fps + priming AAC
  (écart 0,008 s), silhouette >1 en crop.
