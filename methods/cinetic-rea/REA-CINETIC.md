# REA Cinetic v3 — extraction fichiers pour ShadowX (25 déc. 2026)

Source : dépôt GitHub `Leonxlnx/cinetic`, clone superficiel en lecture
seule dans `/tmp/cinetic-rea` (8,2 Mo, tête 19 déc. 2026).
Aucun code exécuté, aucun paiement, aucune publication.

## Licence vérifiée
- `LICENSE` racine : **MIT, Copyright (c) 2026 Leonxlnx** — copie,
  modification, distribution et usage commercial permis, à condition
  de conserver l'avis de copyright + la licence dans les copies.
- `skills/cinetic-studio/LICENSE.txt` et `skills/cinetic/LICENSE.txt`
  présents (chaque skill autonome).
- Exception explicite du README : le catalogue sonore **lie** des
  enregistrements tiers sous leurs propres termes ; le film de
  lancement et ses assets tiers sont séparés du package skill.

## Inventaire utile
### skills/cinetic-studio (v3, le cœur)
- `SKILL.md` : méthode directeur (brief → traitement → mots →
  argument visuel → score → build/test → revue du fichier exporté).
  Défaut 1920×1080 60 fps, durées conseillées 16–22 s feature,
  22–32 s launch ; portrait si demandé. Audio web −15 à −14 LUFS,
  < −1 dBTP : aligné sur le QC ShadowX (−14 ±0,5, TP ≤ −1,5).
- `references/` : launch.md, directing.md, effects.md (8 effets
  compositing), type-and-vfx.md, tools.md, catalog.json (catalogue
  sonore ~1000 lignes : Scott Buckley / Kevin MacLeod CC BY 4.0,
  Kenney / Loyalty Freak / BigSoundBank CC0, domaine public —
  crédits obligatoires selon source, revérifier par morceau).
- `scripts/` (12 outils Python) : fx.py, fx_preview.py, kinetic.py,
  lettering.py, listen.py, motion.py, review.py, rhythm.py,
  sound.py, stage.py, study.py, tempo.py.
- `assets/` : 4 pages HTML locales (listen, pair, review, script).
- `agents/openai.yaml` : métadonnées agent Codex.
### skills/cinetic (v2, Remotion)
- `kit/` : projet Remotion/TypeScript (package.json, src/, starter/,
  public/) — plus lourd, Node + Chromium headless.
- `references/` : ~20 guides (film-grammar, formats, library-*,
  motion/, sound-design, taste, type, worlds…).
### Reste du dépôt
- `docs/` : studio.md (field guide), setup.md, evaluation.md,
  studio-previews.md, brand/, release/.
- `examples/` : jump/ (édition 1 mot), launch/ (edit.json +
  contact.json), loop/ (boucle 4 s).
- `evals/` : tests studio/plugins/delivery/jump + evals.json.
- `plugin.json`, `CHANGELOG.md`, `README.md`.

## Dépendances
- Outils v3 : Python 3.10+ (ici 3.12.3 OK), FFmpeg libx264/ffprobe
  (ici 9.1 OK) ; jeu complet optionnel : numpy, scipy, skia-python,
  uharfbuzz, opencv-python-headless. Linux minimal : libgl1,
  libegl1, libfontconfig1 + police sans locale (Skia).
- Kit v2 Remotion : Node 22+ et Chromium headless (non vérifiés ici,
  non nécessaires si on reste sur v3 / clean-room).
- Agent : Claude Code ou Codex pour piloter la skill telle quelle —
  **tokens/abonnement NON inclus** dans le « gratuit ».

## Réutilisable légalement dans ShadowX (MIT, attribution conservée)
- La méthode et les guides (launch/directing/effects/type/tools) :
  déjà distillés en clean-room dans `shadowx_cinetic.py` +
  `CINETIC-TEST.md` par le test parallèle (démo
  `exports/cinetic-shadowx-demo/shadowx-motion-ad-9x16.mp4`).
- Les 12 scripts Python v3 et les références, copiés tels quels avec
  LICENSE, si Nabil approuve la copie (voir blocage ci-dessous).
- Le catalogue sonore comme **index de pistes à vérifier** (CC BY /
  CC0 selon source), jamais comme musique libre automatique.

## Non réutilisable / limites
- Musique/SFX tiers : licence + crédits par morceau, revérifier les
  termes avant tout usage commercial (Hivernia/ShadowX pub).
- Film de lancement Cinetic et assets tiers : hors package, exclus.
- Tokens Claude Code/Codex : coût séparé, non inclus ; le template
  ShadowX local contourne ce coût (0 token, 0 €).
- Pas de personnages photoréalistes : motion design / typographie
  cinétique / شرح منتج seulement. Le réalisme reste cache GO
  ShadowX + Gemini pro.
- Risques code tiers : scripts non exécutés ici ; avant tout usage,
  revue ligne à ligne + exécution confinée (un contrôle de sécurité
  d'exécution a d'ailleurs bloqué la copie automatique du clone).

## Extraction : état (mise à jour 25 déc. 2026, soir)
- Nabil a approuvé (« Ok ») le plan REA + intégration locale.
- **Copie faite** : `cinetic-studio/` complet (28 fichiers) +
  `LICENSE-Cinetic-MIT.txt` + `ATTRIBUTION.md` dans ce dossier.
- 12 scripts (7 002 lignes) audités ligne à ligne avant exécution :
  `AUDIT-12-SCRIPTS.md`. Aucun shell/réseau/eval.
- Branchés : tempo.py + review.py via `shadowx_cinetic_qc.py`
  (QC complémentaire confiné). Preuve démo : GO, 0 défaut,
  -14,1 LUFS, TP -2,0 dBTP. Rien publié, 0 €.

## Verdict chiffré
**8/10 pour ShadowX, coût 0 €** (méthode + outils MIT, QC aligné,
template local déjà intégré). Points perdus : tokens agent non
inclus pour la skill d'origine (−1), musique tierce à licencier
par morceau (−0,5), scripts tiers à auditer avant exécution (−0,5).

## Prochain pas
Fait le 25 déc. 2026 au soir sur approbation de Nabil. Reste
optionnel, sur ordre seulement : installer cv2/skia/uharfbuzz
(gratuits) pour fx/kinetic/lettering, ou publier la mise à jour
ShadowX sur GitHub (aucun oui de publication donné).
