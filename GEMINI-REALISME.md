# Qualité Gemini réaliste reproduite dans ShadowX

Origine : 25 déc. 2026. Nabil juge la vidéo Gemini compte pro
(« Combat Urbain Nocturne », 16:9, 10 s) plus réaliste que les
clips Flow/Veo Lite 9:16 (« bcp défaut »), puis : « Normalement
on est capable de reproduire ça sur ShadowX ». Claude supervise
(go/no-go), l'assistant exécute. Rien publié, aucun achat.

## Ce qui faisait le réalisme Gemini, encodé en recette

`shadowx_gemini_realism.py`, recette `gemini-realism-v1` :

1. **Master 16:9, 10 s, un seul plan** — le format natif du clip
   jugé réaliste. On ne force plus le générateur en 9:16 étroit
   (mains/continuité cassées sur Veo Lite) : sujets dans la bande
   centrale, recadrage 9:16 au montage ShadowX.
2. **Identité verrouillée** : même héros, même tenue, mêmes
   proportions à chaque frame, aucun swap.
3. **Chorégraphie datée** seconde par seconde par style
   (action : garde 0-2 s, esquive 2-4 s, blocage contact réel
   4-6 s, contre 6-8 s, fin en mouvement 8-10 s — jamais de pose
   figée). 12 styles avec beats : action, ninja, sport, romance,
   voyage, cuisine, vlog, pub-produit, clip-musical, horreur,
   motivation, animaux (+ beats par défaut).
4. **Physique** : appuis au sol, transfert de poids, hanches
   avant les frappes, contacts réels, recul, tissu/cheveux en
   retard léger.
5. **Caméra latérale stable** à hauteur de taille, travelling
   doux, aucun shake/zoom brutal, têtes jamais coupées.
6. **Lumière cinéma** : sources motivées, peau réelle (pores,
   sueur), reflets mouillés vrais, faible profondeur, grain
   léger, pas de plastique CGI.
7. **Anatomie + continuité + négatifs** : 5 doigts, aucun membre
   en plus, aucun morphing, aucun objet qui apparaît/disparaît,
   aucun texte/logo incrusté (marque ajoutée au montage).

## Pipeline (prompts → QC → cache)

- `compile_prompt(spec)` / `qc_prompt(spec)` : QC prompt
  **bloquant avant génération** (supervision Claude : GO = 0
  critique / 0 majeur). Spec vague = refus, on ne brûle pas de
  génération sur un prompt qui produira des défauts.
- `lookup(spec)` : clé canonique SHA-256 (spec + recette +
  prompt). **Hit = clip déjà validé GO, coût génération 0.**
  Miss = brief prompt prêt à coller dans Gemini pro (compte et
  solde existants, aucun achat ; génération = navigateur parent).
- `ingest(clip, spec, realism_proof)` : QC mesuré du master
  (`shadowx_qc_video`, seuils Claude) + bloc réalisme frame par
  frame (visage/mains, 0 morphing). **GO → cache servable ;
  NO-GO → quarantaine consignée, jamais servie, et un NO-GO
  n'écrase jamais un GO.** Manifeste reproductible : prompt,
  recette, générateur, modèle, seed si dispo, hash du clip.
- `extract_planche(clip)` : planche 10 frames pour le contrôle
  visage/mains de supervision.
- Agent : outil `shadowx_gemini_realism` (CLI/MCP/API) — prompt
  QC + lookup, ne génère et ne publie rien.
- Auto-learn : check `gemini_realism_pipeline` — **57 règles
  bloquantes, 61 événements, 0 partageable** (25 déc. 2026).
  Tout plan `realism_required` sans spec Gemini-réalisme GO est
  rejeté ; renommer le style ne contourne pas.

## Preuve du 25 déc. 2026

- 12 briefs styles compilés QC **GO 0/0**, tous en miss cache
  (prêts à générer) : `exports/gemini-realism/briefs-styles.json`.
- Clip Veo Lite rejeté par Nabil ingéré en test : **NO-GO
  (11 critiques, 2 majeurs)** → quarantaine, lookup toujours
  miss. Le cache ne sert que du validé.
- Tests : `tests/test_shadowx_gemini_realism.py` 8/8.

## Limite honnête

ShadowX ne génère pas le photoréalisme en local (rendu code =
vectoriel). ShadowX reproduit la **recette**, la **sélection QC**
et le **cache** ; la génération photoréaliste reste l'étape
Gemini pro / Flow sur solde existant. Le premier clip Gemini
validé GO entrera au cache et servira ensuite à coût 0 — c'est
là que ShadowX « reproduit » Gemini pour tous les suivants.
Jugement final du réalisme : Nabil, frame par frame.

## Prompt scène v2 (28 déc. 2026)

Recette `gemini-realism-v2-scene-prompt`. En `custom_prompt`, le
scénario de l'appelant est le seul scénario : verbatim délimité
`<<<CUSTOM_PROMPT>>>…<<<END_CUSTOM_PROMPT>>>`, aucune ponctuation
ajoutée, clauses techniques neutres/conditionnelles. Négations
détectées (« no subtitles », « aucun combat » n'activent rien),
dialogue/sous-titres exacts seulement si demandés, pilote visible
si conduite, gens visibles si lieu peuplé, compte exact respecté,
négatifs filtrés de ce qui est demandé. `lint_scene_prompt`
bloque dans `qc_prompt` : verbatim altéré, clause générique
contradictoire, sous-titres inversés/inventés, plan unique malgré
coupes demandées, durée/format du custom différents de la spec.
Tests : `tests/test_shadowx_scene_prompt.py` (8).
