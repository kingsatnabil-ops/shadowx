# Plan Claude — niveaux L0-L3 (26 déc. 2026)

Module : `shadowx_claude_levels.py` · Tests :
`tests/test_shadowx_claude_levels.py` · Doctor : check
`claude_niveaux_l0_l3` · Auto-learn : 4 règles bloquantes
(`claude_level_label`, `claude_lipsync_measured`,
`claude_identity_threshold`, `joke_dedup`).

## Niveaux (calculés depuis les faits, jamais déclarés)

| Niveau | Nature | Label autorisé |
|---|---|---|
| L0 | cache exact, hit GO servi tel quel | cache exact |
| L1 | variante cache, même dialogue/audio d'origine | variante cache |
| L2 | nouvelle blague sur cache : voix off + plans réaction/dos/objet, ou lip-sync mesuré | nouvelle blague sur cache |
| L3 | génération vraie, nouveaux pixels modèle génératif, identité mesurée | génération / nouveau visage |

Un label qui dépasse le niveau calculé = NO-GO. Le manifeste
(`build_manifest`) porte level, label honnête, `is_generation`
(vrai seulement en L3), sources/hash, dialogue_source,
mouth_visible, preuves lip-sync/identité, empreinte blague.

## Défauts corrigés (rejet « autres visages / autres blagues »)

1. **Bouche visible + nouvelle blague sans lip-sync mesuré = refus.**
   Seuil : SyncNet LSE-C ≥ 6,0 et LSE-D ≤ 8,0, ou offset ≤ 40 ms
   et couverture ≥ 90 %. Bouche non déclarée = refus aussi.
2. **Voie sûre L2** : `make_voiceover_reaction_plan` transforme le
   plan refusé en voix off + plans réaction/dos/objet, aucune
   bouche qui parle.
3. **Identité** : personnage `requires_cache_face` jamais servi ni
   nommé ; L3/nouveau visage exige ArcFace cosine ≥ 0,55,
   écart-type < 0,05, ≥ 20 images. Inconnu = bloqué.
4. **Dédup blagues** : registre `data/jokes-registry.json` amorcé
   depuis les sous-titres exports (8 blagues), empreinte normalisée
   FR/AR/darija, doublon exact ou similarité ≥ 0,82 = NO-GO.
5. **Inventaire cache** : `inventory()` — GO servables /
   quarantaine jamais servie, styles GO, personnages
   servables/bloqués, blagues, niveaux disponibles.

## Inventaire au 26 déc. 2026

7 GO servables / 1 quarantaine ; styles GO : action,
animation-ninja, ninja, sketch-darija, sketch-famille-egyptienne,
sketch-qardouch-singe, sport ; personnages servables : salma-tkchab,
youssef-djellaba, kardouch, kardouch-vendeur-jus, ren-dojo,
kai-cimes ; bloqués sans visage GO : hajja-fatima, yassine-souk,
qardoucha ; 8 blagues enregistrées.

Limite honnête : L3 exige un modèle génératif externe (Gemini
pro/Flow/Wan GPU gratuit) — ShadowX local sans GPU ne génère pas
de nouveau visage photoréaliste. Rien publié, 0 €.
