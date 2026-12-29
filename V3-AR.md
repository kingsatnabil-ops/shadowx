# ShadowX Boutique v3 AR — vague 3 (25 déc. 2026)

Version arabe de la boutique v3 FR (Maison Lina / متجر لينا, sac
349 درهم, mêmes 4 photos sac_1..4, mêmes infos démo `.example` =
commercial bloqué, démo interne). Module : `shadowx_boutique_v3_ar.py`
(nouveau fichier, code FR intact). Sortie :
`exports/metier-boutique-v3-ar/`
(`metier-boutique_ecommerce-ar-9x16-v3.mp4`, `planche-v3-ar.jpg`,
`storyboard-v3-ar.json`, `manifeste-v3-ar.json`,
`rapport-qc-v3-ar.json`, `sous-titres-captions-v3-ar.srt`).
0 €, rien publié.

## Recette RTL

- **Texte arabe logique brut via PIL + RAQM** (`features.check("raqm")`
  = True vérifié, `direction="rtl"`, `language="ar"`) : lettres liées,
  ordre visuel correct, prix/chiffres gérés par l'algorithme bidi
  (« 349 درهم » lu 349 puis درهم, visuellement درهم à gauche).
  **Jamais arabic_reshaper + bidi avant PIL** (double traitement =
  inversé, leçon 3joul). Coupures de titre uniquement aux frontières
  de mots (ligature préservée entre parties).
- **Polices locales** : Noto Kufi Arabic SemiBold/Bold (titres, prix),
  Noto Naskh Arabic Bold doré pour le mot accentué (équivalent de
  l'italique dorée FR, +8 % optique), Noto Sans Arabic (corps),
  Kufi Medium (eyebrows/pills). **Aucun tracking** sur l'arabe (il
  casse les ligatures) : eyebrows encadrés de filets dorés.
  ⚠️ Glyphes absents constatés en planche-échantillon : « · », « - »
  et « — » = tofu dans Kufi/Sans Arabic → séparateurs en virgule
  arabe « ، » et durées en toutes lettres (« 24 إلى 48 ساعة »).
- **Layouts miroir RTL** des 8 scènes FR : monogramme + wordmark en
  haut à droite, badge prix sceau à gauche dès 0,60 s, textes alignés
  à droite, produit crème à gauche (scène vues), numéro de carte/spec
  à droite, progression qui se remplit depuis la droite (compteur à
  gauche), lettre fantôme arabe (ل س ك أ م د ت) en contre-parallaxe.
  Réutilise `shadowx_art` (thème ivoire-prune), `shadowx_photo`
  (détourage/macro/cartes), `shadowx_audio_pro` (musique boutique-luxe
  fit_bpm, SFX synchronisés, loudnorm 2 passes),
  `shadowx_templates_pro` AR (QC plan + commerce + auto-learn 18 règles
  avant rendu), QR fin 400 px + URL complète.
- **Voix** : Edge AR `ar-EG-SalmaNeural` (presets audio_pro) tentée
  **3 fois au total** (1 sonde + 2 à l'itération 1, timeout 40-45 s) :
  service injoignable, comme côté FR cette nuit. Fallback honnête :
  **musique + SFX + captions brûlées** (+ SRT captions annexe). Les
  voix AR en cache du salon الياسمين ne sont pas réutilisables (autre
  marque, prix 199). Le chemin `--voice auto` re-synthétisera dès que
  le service répond (cache par contenu, durées recalées sur la voix).

## Boucle itérations (rendu → planche regardée → QC → correction)

0. **Planche-échantillon typo** regardée avant rendu : RTL/ligatures/
   prix corrects, mais tofu sur « · »/« - »/« — » → virgules arabes ;
   badge recentré ; accent Naskh +8 %.
1. **Itération 1** (musique+SFX+captions) : QC visuel **89,0 pro**,
   0 bloqueur. Planche + frames pleine résolution regardées : pro,
   mais reflet produit en bavure derrière le titre hook et l'eyebrow
   prix.
2. **Itération 2** (finale) : reflet coupé hook/prix, eyebrow prix
   descendu de 12 px. Planche re-regardée : propre ; première frame
   produit présent (luma moy. 208, pas de fondu noir).

## Résultats mesurés (itération 2)

| Mesure | FR v3 | AR v3 |
|---|---|---|
| QC visuel frames | 88,5 `pro` | **89,0 `pro`, 0 bloqueur** |
| Mouvement / richesse / diversité | 22/22, 13,3/20, 11,1/12 | 22/22, 13,1/20, 12/12 |
| Durée | 30,54 s (voix cache) | 29,4 s, 8 scènes 2,8–5,4 s |
| Loudness | −13,94 LUFS, TP −1,46, LRA 4,4 | **−13,95 LUFS, TP −1,48, LRA 1,9** |
| Écart A/V | 0,007 s | **0,0 s** |
| Silence max | 1,52 s | 0,13 s (musique continue, pas de voix) |
| QR fin | 841/841 modules | **841/841 modules, ratio 1,0** |
| Cache vidéo | hit 0,012 s au re-run | miss→stored 50,9 s |

Avertissements QC restants (non bloquants) : densité de bords en marge
droite (texte RTL au bord de lecture + cadre éditorial ; aucun texte
essentiel coupé, vérifié sur planche) et bas de frame (progression
décorative) — même famille d'avertissements que la FR.

## Tests

Nouveau `tests/test_shadowx_boutique_v3_ar.py` **6/6** (RAQM/polices,
accent doré à gauche = ordre RTL prouvé par pixels, prix/pill sans
tofu, sprites transparents, plan AR QC pro, 8 scènes miroir).
Suites FR relancées vertes : boutique_v3 4/4, art 15/15,
audio_pro 9/9, qc, qc_visuel, boutique, metier, learn.

## Limites honnêtes

- **Pas de voix off** dans le rendu livré (Edge injoignable, 3/3
  tentatives en timeout) : musique + SFX + captions seulement.
  Re-rendre `--voice auto` quand le service répond ; les durées de
  scènes se recaleront sur la voix Salma.
- **Droits photos non vérifiés** (sac_1..4) + **URL/infos `.example`
  de démo** : manifeste `demo-interne` autorisé, **commercial bloqué**
  (4 problèmes photos dans `manifeste-v3-ar.json`).
- Arabe standard (MSA) écrit, pas darija ; prix en chiffres
  occidentaux (usage marocain courant) ; marque « متجر لينا » =
  traduction démo du template AR.
- Le score QC garantit un plancher mesurable, pas le goût : planche
  regardée à chaque itération, jugement final = user.
