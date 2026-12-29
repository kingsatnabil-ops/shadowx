# ShadowX Métiers PRO — généralisation du niveau boutique v3

25 déc. 2026, vague 4. Preuve que la recette pro boutique (QC visuel
88,5) se généralise hors boutique, sans photo client inventée.

## Résultats mesurés (rendus du 25 déc. 2026)

| Démo | Thème / ambiance | QC visuel | LUFS / TP | Écart A/V | Silence max | QR |
|---|---|---|---|---|---|---|
| Boutique v3 (référence) | ivoire-prune / boutique-luxe | **88,5** pro | -13,94 / -1,46 | 0,007 s | 1,52 s | — |
| Café Sable `exports/metier-pro-cafe/` | terracotta-sable / cafe (bossa) | **90,2** pro | -13,89 / -1,47 | 0,0 s | 0,09 s | 841/841 |
| Salon Doré `exports/metier-pro-salon/` | noir-or / salon (spa) | **92,3** pro | -13,94 / -1,48 | 0,0 s | 0,07 s | 841/841 |

29,4 s, 1080×1920, 8 scènes, mouvement 7/7 scènes hors fin, aucun
bloqueur QC. Avertissements restants : densité de bords marge droite /
bas 15 % (illustrations pleines, aucun texte dans ces zones — vérifié
sur planches regardées, itération 2 après correction menu/specs/body).

## Recette (shadowx_metier_pro.py)

1. **Structure** : mêmes 8 rôles que `shadowx_templates_pro` (hook prix
   ≤3 s → détail → vues split → bénéfice → fiche specs → prix
   monumental → infos cartes → fin CTA QR ≥4 s), durées/motions du
   template pro, layouts distincts par scène et par métier.
2. **Visuels** : illustrations éditoriales PIL originales par métier
   (tasse/latte art/menu/terrasse/zellige ; flacon/pierres/miroir/
   serviettes), panneaux dégradé + rayons + grain en `CardLayer`
   (zoom ≤2,8 %, pan borné), typo serif italique d'accent + sans,
   pills/cartes/specs réutilisés de `shadowx_boutique_v3`.
   **Aucune photo présentée comme réelle** : sans photos client
   vérifiées, l'illustration déclarée remplace la photo ; si le client
   fournit de vraies photos, basculer sur le pipeline photo boutique.
3. **Audio** : `shadowx_audio_pro` ambiance du métier (cafe bossa /
   salon spa), musique originale duckée sidechain, SFX synchronisés
   (sting hook, pop badge prix 0,6 s, whoosh transitions, sparkle prix,
   chime CTA), fit_bpm sur les coupes, loudnorm 2 passes -14 LUFS.
4. **Voix** : Edge FR presets par rôle, **max 3 tentatives** sur la
   1re scène ; échec = fallback honnête musique + captions brûlées
   (`voice_mode="sans-voix"` au rapport). Le 25 déc. : `edge_tts`
   absent de l'environnement (dépendance optionnelle) → les 2 démos
   sont sans voix, limite déclarée. Installer `edge-tts>=7` puis
   relancer suffit, aucun changement de code.
5. **Portes** : `qc_plan` (18 règles auto-learn applicables) +
   `validate_pro` (équivalent commerce : hook prix, motion 1,2-3 %,
   diversité layouts, typo ≥1,3, fin ≥4 s marque+prix+URL, animation
   bornée — sans exiger de photo produit) avant rendu ;
   `assert_qc_visuel` ≥70 après rendu ; mesures LUFS/TP/A-V/silences ;
   QR vérifié module par module ; manifeste droits (commercial
   **bloqué** tant que prix/infos/URL `.example` de démo subsistent).

## Ajouter un métier (immobilier, artisan…)

1. Nouvelle entrée dans `VERTICALS` : thème existant (`shadowx_art`)
   ou nouveau, ambiance `shadowx_audio_pro` (en ajouter une si besoin :
   accords originaux, bpm 90-98), palette, offre/prix/URL `.example`,
   4 specs courtes (≤34 car., sinon tronquées par `spec_row`), 3 infos,
   8 scènes (kind visuel, tags sujet, eyebrow/head/body/pill/text/voice ;
   prix uniquement sur scènes taguées produit/menu — ajouter
   `"produit"` aux tags prix si le métier n'a pas de tag produit).
2. Nouveaux kinds d'illustration dans `_panel` (dégradé + motif +
   sujet central + grain : viser entropie ≥3, fond dominant ≤0,45,
   saturation cohérente entre scènes ; thème sombre : grand panneau
   clair/grain doré pour 1re frame luma >25 et caption band sombre
   si texte crème).
3. Boucle obligatoire : planche regardée → corriger débordements →
   rendu → QC visuel assert ≥70 → audio mesuré → rapport. Ne jamais
   livrer sous 70 ni sans regarder la planche.

Commandes : `python3 shadowx_metier_pro.py cafe|salon|all`
(`--voice sans-voix` pour sauter Edge). Tests :
`tests/test_shadowx_metier_pro.py` (37/37 avec boutique v3, QC visuel,
audio pro, art, ancien métier — lancés en Python direct, pytest absent).
