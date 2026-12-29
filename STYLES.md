# ShadowX — 20 styles permanents (25 déc. 2026)

Ordres de Nabil : « Ok ajoute ça » — clip musical, pub produit,
histoire courte, humour manga, tutoriel, vlog ; puis 3 styles TikTok
analysés (sketch darija, mélodrame 3D) + « Et style action » =
kung-fu et karaté. Templates + QC bloquant + auto-learn permanents,
démos vérifiées, rien publié. **Aucun contenu copié** : seuls les
principes généraux (format, rythme, structure) sont repris ;
personnages, dialogues, intrigues, musiques et visuels sont originaux.

## Les 9 premiers styles (`shadowx_styles.py`, `DEMOS` + `make_plan`)
| Style | Structure obligatoire (rôles QC) | Musique originale | Démo |
|---|---|---|---|
| clip-musical | hook → couplet → refrain → pont → fin | pop 124 BPM | Nova Lune |
| pub-produit | hook → probleme → produit → preuve → fin | punchy 112 BPM | Gourde Brume 24,99 € |
| histoire-courte | accroche → conflit → tournant → resolution → fin | narratif 84 BPM | La clé de Milo |
| humour-manga | setup → montee → chute → reaction → fin | cartoon 132 BPM | Kiko et le réveil |
| tutoriel | objectif → etape×3 numérotées → fin | régulier 96 BPM | Photo nette |
| vlog | accroche → contexte → moment → bilan → fin | acoustique 100 BPM | Matin à la médina |
| sketch-darija | accroche → dialogue → escalade → réaction → fausse-piste → chute (14-25 s, plancher réel) | comédie 104 BPM | Felfel le renard et Zina la chatte, télécommande perdue (voix ar-MA Jamal/Mouna) |
| melodrame-3d | interdit → sacrifice → ascension → trahison → révélation → cliffhanger (45-65 s) | mélancolique 76 BPM | Lina la poire et Sami le citron, verger doré |
| action | menace → poursuite+ → obstacle → combat+ → retournement → victoire (18-35 s, 16 plans démo) | percussif 140 BPM | Nour, kung-fu + karaté contre robot d'entraînement au dojo |

Démos : `exports/style-<id>/<id>-demo-<lang>-9x16.mp4` + `planche.jpg`
+ `rapport.json` (1080×1920, voix Edge FR/AR, SFX, loudnorm -14 LUFS).

## Verrou permanent (correctifs équipe 5 agents, 25 déc. 2026)
Rapports : `equipe-visuel-criteres-3styles.md`,
`equipe-rythme-rapport.md`, `equipe-voix-rapport.md`,
`equipe-qc-styles-nouveaux.md` — intégrés par l'agent intégrateur.
- `detect_style(plan)` anti-échappatoire : signature de rôles exacte,
  signaux forts normalisés (accents/tirets) sur titre + texte/voix/tags
  des scènes (`darija`, `kung fu`, `karate`, `telenovela`…), ≥2 signaux
  faibles, **conflit déclaré ≠ détecté = erreur bloquante**. Renommer,
  supprimer le bloc ou déclarer un autre style ne désactive plus le QC.
- QC **mesuré, pas déclaré** : SFX réel par scène, diversité
  layout+tags+échelle sujet (gros plan chute ≥1,35×, cliffhanger
  ≥1,25), mouvement plafonné à 1,0 + médiane/min par style, types
  invalides rejetés sans crash, BPM/transition par style, disclosure
  IA en champ texte. Sketch : langue darija mesurée sur la voix
  (≥70 % lettres arabes ou marqueurs), locuteurs/changements, lieu
  unique tagué, punchline à total−2,3 s, lexique insultes darija.
  Mélodrame : contraste riche/pauvre + espèces tagués, émotions,
  narration ≤40 %, hook cliffhanger avec nom + suite, révélation à
  total−3 s, plans ≤4,5 s, captions segmentées ≤3,5 s. Action :
  kung-fu + karaté **dans les scènes**, ≥3 techniques, lexique gore
  bloquant même si `no_gore`, impacts 2-6 offset SFX ±0,08 s, caméras
  ≥3 distinctes, ≥14 plans, plan combat ≤1,5 s.
- Voix par locuteur (jamais par parité) : Jamal/Mouna ar-MA
  rate+pitch, Yvette/Yves FR par personnage, pitch exposé dans
  `shadowx_voice.synthesize`, repli legacy Denise/Henri → Yvette/Yves
  journalisé. Mix : VOICE_CHAIN + ducking sidechain, musique
  −14/−12/−13 dB, SFX catalogue MIT aux offsets, gains par type.
- Visuel : échelle réelle par zoom/crop centré locuteur, bouches des
  deux personnages sketch, pas de bloc sombre caption, tofu « ! »
  arabe retiré, titre hook 1 s seulement, ombre portée + contraste
  social mélodrame, silhouette cliffhanger en zone sûre, robot action
  en zone sûre + coussin de blocage, lignes de vitesse course/combat
  seulement. Fondu rendu = transition déclarée du style.
- Storyboard : plafond scène par style (sketch 6 / mélodrame 11 /
  action 6,5 s), captions langue du style.
- `shadowx_qc.qc_style(plan)` branché dans `qc_plan` : séquence de
  rôles, ≥5 scènes, diversité layouts ≥60 %, mouvement ≥0,15,
  hook ≤0,5 s, fondu 0,12–0,35 s, ≥1 SFX/scène, ambiance musicale
  du style, + règles propres : refrain ≤10 s et voix ≤1 s (clip),
  produit ≤1 s, prix 1–2 scènes, superlatif sans preuve interdit
  (pub), conflit+résolution+dialogues ≥0,4 (histoire), ≥4 cases,
  onomatopée, insulte interdite (manga), étapes 1..n, matériel,
  résultat+récap (tutoriel), face caméra, lieu+jour, ≥3 chapitres,
  `sponsored_declared` obligatoire (vlog) ; durée 14-25 s, darija,
  ≥2 animaux anthropomorphes, un seul lieu, dialogues ≥0,7, chute en
  dernière scène, humour respectueux, originalité + IA déclarée
  (sketch) ; durée 45-65 s, fruits/objets, contraste riche/pauvre,
  cliffhanger + annonce de suite, originalité + IA déclarée
  (mélodrame) ; durée 18-35 s, kung-fu + karaté obligatoires,
  chorégraphie sûre sans gore, impacts SFX synchronisés, caméra en
  mouvement, intensité moyenne ≥0,45, scènes ≤6,5 s (action).
- Auto-learn : 9 checks `style_*` bloquants appris sur ordre
  utilisateur (sévérité high) → **41 règles bloquantes, 45
  événements, 0 partageable**. `record_qc` mappe les erreurs style
  en sous-codes (`_language/_gore/_cliffhanger/_safety/_originality`,
  high si sécurité/langue), déduplication QC/appris (tag gardé),
  fail-open fermé : `learned_rules=[]` supprimé, règles corrompues =
  erreur explicite, ImportError non avalée.
- Ambiances : 9 nouvelles dans `shadowx_audio_pro.AMBIANCES`
  (progressions originales, 1 par style, QC impose la bonne).
- Aucun encode sans `assert_qc` (général + style + auto-learn).

## Tests
`tests/test_shadowx_styles.py` : 9 templates conformes, défauts
rejetés QC + appris, échappatoires équipe (renommage, conflit,
signaux titre seul, déclaré≠mesuré, types invalides, contenu scanné
darija/gore/hook générique), durées, frames 1080×1920.
`tests/test_shadowx_voice.py` : pitch + repli legacy.
`tests/test_shadowx_learn.py` : fail-closed + mapping style.

## Limites honnêtes
Démos internes : visuels vectoriels générés en code (pas de photo
produit réelle, pas de chant IA — voix parlée rythmée sur le clip),
voix Edge = service Microsoft non officiel → manifeste commercial
bloqué, comme le reste de ShadowX. Pub démo = produit fictif.
Sketch/mélodrame/action : rendu vectoriel/pseudo-3D généré en code
(pas photoréaliste IA ni vraie 3D) ; le template impose structure,
durée, originalité et IA déclarée quel que soit le moteur de rendu.

## Démos régénérées après correctifs équipe (25 déc. 2026)
| Style | Durée | LUFS / TP | dHash min/médian | Silences ≥1,5 s |
|---|---|---|---|---|
| sketch-darija | 20,40 s | −13,91 / −1,40 | 18 / 28 | 0 |
| melodrame-3d | 48,17 s | −14,01 / −1,48 | 13 / 24 | 0 |
| action | 20,77 s | −14,15 / −1,50 | 11 / 23 | 0 |
Planches relues visuellement, défauts corrigés (tofu, télécommande,
lettre/silhouette, robot/mains, décor obstacle). Suite complète :
198/199, seul échec préexistant hors styles (`test_tags_durs` :
compteur cache 36 ≠ 20 attendu).

## Synchronisation pro action (retour Nabil 25 déc. 2026)
Combat Veo jugé « pas pro ni synchronisé » : queue statique ~2,75 s,
audio -20,36 LUFS, impacts désalignés. Règle permanente bloquante
`action_pro_sync` (QC + auto-learn, 53 règles) : coupes et captions sur
grille BPM ±0,04 s, impacts visuel/audio ±0,04 s mesurés, queue statique
et temps mort ≤1,2 s, écart A/V ≤0,04 s, loudness -14±0,5 LUFS et
TP ≤-1,5 dBTP mesurés. Pub corrigée : `exports/combat-epique-pro/`
(14,58 s, 140 BPM, 11 impacts, offset audio max mesuré 0,024 s,
-14,15 LUFS / TP -1,93, rien publié).

## 11 styles ajoutés ensuite (25 déc. 2026, équipe 4 agents)
Ordres de Nabil : horreur, romance, sport, voyage, cuisine,
éducation, news, gaming, animaux, motivation, puis ninja inspiré
shonen **sans copier Naruto ni aucun personnage/univers protégé**
(Ren des Brumes, original). Rapports équipe :
`equipe2-visuel-10styles.md`, `equipe2-rythme-voix-10styles.md`,
`equipe2-qc-10styles.md`, `equipe2-securite-10styles.md`.
Templates 6 scènes rôles exacts + ambiance originale + démo vérifiée
par style (`exports/style-<id>/`), QC mesuré anti-échappatoire
(signature rôles, signaux forts frontière de mot, conflit déclaré),
sécurité bloquante : horreur 13+ sans gore fin rassurante, romance
adultes/consentement/tout public, sport échauffement/fair-play sans
promesse santé, voyage lieu/jour/sponsorisé/prix vérifiés, cuisine
quantités/hygiène/allergènes/cuisson chiffrée, éducation
objectif/niveau/source, news source nommée+datée anti-sensationnel,
gaming jeu original sans gambling/triche, animaux bien-être/habitat
narration humaine unique, motivation action mesurable sans promesse
gain/santé ni culpabilisation, ninja techniques originales +
lexique propriétés protégées bloquant. Auto-learn : 11 checks
`style_*` ajoutés → **52 règles bloquantes après ces 11 styles (53 règles / 57 événements au dernier contrôle, événement action ajouté ensuite),
0 partageable**. Démos 21,3–30,0 s, -14,0 à -14,1 LUFS, 0 silence
≥1,5 s, voix Edge FR, dHash min 9–17 / médiane 17–25, planches
relues (`exports/planche-11-styles.jpg`).

## Combat épique humain pro (exemple Nabil)
Montage épique depuis le clip humain pro existant (Flow/Veo 8 s) :
`exports/action-epique-humain/combat-epique-humain-9x16.mp4`
(9,15 s, 1080×1920, -13,78 LUFS, 0 silence). Combat duo réel =
génération Flow/Veo via navigateur parent, prompts + QC prêts dans
`exports/action-epique-humain/BRIEF-COMBAT-EPIQUE.md`.

## Style animation ninja shonen (25 déc. 2026, ordre Nabil)
« Ajouté style animation ex naruto » → style `animation-ninja`
(21e style), animation 2D shonen **100 % originale** (Kai des
Cimes, Mina, Taro ; techniques pas de givre / souffle des cimes /
bouclier de vent) — inspiration de genre seulement, aucun
personnage, univers, symbole ni technique protégé (lexique
bloquant titre/texte/tags). Rôles exacts opening → equipe →
mission → technique → duel-anime → serment, ambiance opening
148 BPM originale, QC mesuré : cel-shading tagué ≥4 scènes,
lignes de vitesse ≥2, sakuga sur le duel, signatures
d'apparence des 3 héros stables, ≥18 plans, ≥2 voix,
intensité médiane ≥0,50, hook prochain épisode. Auto-learn
`style_animation_ninja` amorcé sur ordre → **58 règles
bloquantes, 62 événements, 0 partageable**. Démo vectorielle
`exports/style-animation-ninja/` : 21,60 s, 1080×1920,
-14,08 LUFS / TP -1,58, dHash min 10 / médiane 28, 0 silence
≥1,5 s, planche relue ; voix Edge indisponible dans cet
environnement (`edge_tts` absent, voix=False consigné).
Recette Gemini animation dans `shadowx_gemini_realism.py`
(clauses cel-shading/sakuga/line-art, négatifs anti-copie) :
clip Gemini pro 10 s 1280×720 ingéré **GO 0/0** après
normalisation audio seule (-14,08 LUFS, TP -1,93, écart A/V 0),
cache 5 entrées / 4 GO servables / 1 quarantaine, lookup hit
coût génération 0. Rien publié.
