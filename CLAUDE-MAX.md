# ShadowX v6 « claude-max » — analyse appliquée au maximum (28 déc. 2026)

Ordre Nabil : « Demande à Claude d'analyser shadowx mtn et
l'amélioré à maximum ». L'analyse critique (règles Claude serveur
du 27 déc. + audit GitHub + défauts Vol.14/plage-combat) est
appliquée localement, testée, 0 €, rien publié. La consultation
Claude navigateur elle-même reste côté parent (sous-agent sans
navigateur) : ce qui est livré ici, ce sont les correctifs.

## Correctifs appliqués
1. **QC pixels réel** (`shadowx_claude_max.py qc`) : frames
   extraites et mesurées (luminosité, ratio noir, saturation,
   netteté laplacienne, mouvement inter-frames, gel, 1re frame
   noire/fondu d'ouverture) + loudness/true-peak mesurés.
   Avant : le QC jugeait des déclarations.
2. **Sweep automatique** : `list_jobs()`/`pipeline_stats()`
   balayent avant lecture ; plus d'`awaiting_generation` éternel
   découvert à la main. Compteur `blocked_provider_unavailable`
   exposé.
3. **Vertical 9:16** (`vertical`) : 1080x1920 fond flouté,
   premier plan élargi centré (sujet entier, bandes réduites),
   audio préservé, pixel_qc vertical ensuite. Étiqueté montage.
4. **Plan vidéo pro** (`plan`) : hook 0 s, plans 3 s (short) /
   renouvellement borné (long), cadrages variés, règles
   pilote/gens/logo par plan, dialogue exact = sous-titres,
   routage honnête L0 cache / local 2D / Kaggle Wan / Flow.
5. **Pack public propre** (`pack`) : manifeste SHA-256
   code+tests+docs (254 fichiers), exclusions explicites
   data/exports/jobs/secrets, README de tête clair avec limites
   honnêtes. Prêt, publication seulement sur oui explicite.
6. **Audit permanent** (`audit`) : compilation 93 modules,
   doublons racine/src, except nus, TODO, motifs de secrets
   (comptes, jamais de valeur), paid=true, jobs par statut,
   modules sans test, routes fournisseur.
7. **Sonde fournisseur honnête** : routes distinguées cache L0 /
   local humain 2D immédiat / Kaggle (jeton présent ? jamais lu)
   / Flow héros / API vidéo. Fini le « aucun rendu » alors que le
   moteur local fabrique déjà.
8. Branché dans `shadowx_v5.py status` (`claude_max`), doctor GO.

## Preuves du 28 déc. 2026
- Audit : 93 modules, 73 fichiers de tests, 0 erreur de
  compilation, 0 motif de secret, 0 paid=true, 0 doublon
  racine/src, jobs {go: 1, blocked: 5}, problems [].
  3 modules sans mention de test : shadowx_analyze,
  shadowx_growth, shadowx_versions_differentes (signalés, pas
  masqués).
- Vertical réel : `exports/claude-max/combat-plage-humain-seed21-9x16.mp4`
  1080x1920, 8,0 s, pixel_qc GO, -14,7 LUFS / TP -1,4,
  planche `qc-vertical.jpg` relue : deux combattants entiers,
  titre lisible, plage peuplée.
- Tests : `tests/test_shadowx_claude_max.py` 5/5 (audit, plan,
  pixel_qc vidéo réelle + vidéo noire rejetée, vertical+pack,
  sweep auto) ; liés : cache_problemes 4/4, claude_rules 5/5,
  qc_logique_pro 10/10, v5 exit 0, doctor 33/33 GO.
- Pack : `exports/claude-max/RELEASE-PACK.json` + `README-TOP.md`.

## Limites honnêtes inchangées
- Humain 2D détaillé étiqueté, jamais photoréaliste ; nouveau
  visage photoréaliste = Kaggle Wan2.2 (jeton à déposer par
  Nabil dans ~/.kaggle/, jamais en chat) ou Flow/Gemini héros.
- pixel_qc mesure l'image, pas la logique de scène : pilote/
  gens/logo restent qc_logique_pro + planche relue.
- « Pro » = verdict de Nabil. Déploiement VPS/GitHub seulement
  sur oui explicite.
