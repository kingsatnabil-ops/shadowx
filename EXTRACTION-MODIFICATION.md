# ShadowX — extraire les anciens clips, modifier selon le besoin

Ordre Nabil (29 déc. 2026) : « Pourquoi pas utiliser les anciens
vidéos généré pour extraire et après modifie selon le besoin »,
puis « Ajoute le nécessaire ».

**Réponse** : oui, c'est maintenant le réflexe CacheX avant toute
génération. Un ancien clip n'est plus seulement regardé ou servi
tel quel : il est décomposé en atomes réutilisables, puis modifié
selon le besoin, au niveau honnête.

## Ce qui manquait, ajouté dans `shadowx_extract_modify.py`

L'analyse inverse (`shadowx_reverse.py`) mesurait et reconstruisait
un prompt, mais ne produisait ni atomes ni modification réelle.
Le chaînon ajouté :

1. **Extraction d'atomes** (`extract_clip`) : segments découpés aux
   coupes mesurées, images clés début/milieu/fin de chaque segment,
   planche contact, piste audio exacte, sous-titres embarqués,
   dialogue fourni vérifié, palette/lumière/caméra/rythme/pHash et
   recette de reproduction. Chaque atome : SHA-256, parent (clip
   source), droits hérités, QC pending. Enregistrement CacheX sans
   promotion : droits inconnus = pending, jamais servi/partageable.
2. **Plan de modification** (`plan_modification`) classé avant
   calcul :
   - **L1/L2 local déterministe** — montage/recomposition étiqueté,
     jamais appelé génération : segment choisi, réordonnancement,
     format 9:16/1:1/16:9/4:5 avec fond flouté (aucun sujet coupé),
     vitesse, étalonnage chaud/froid/nuit/jour/contraste/doux,
     titre et sous-titre exact fourni (taille ajustée au cadre,
     jamais coupé), audio muet/volume, upscale Lanczos ;
   - **L3 sémantique** — nouveau personnage/visage/décor/action/
     style/dialogue parlé : aucun faux rendu local. Brief verrouillé
     Gemini/Flow ou Kaggle Wan, images clés extraites en références,
     dialogue exact, QC anti-copie pHash > 10, identité et lip-sync
     mesuré au retour (bouche visible sans mesure = NO-GO).
3. **Modification réelle** (`modify_clip`) en ffmpeg CPU, QC mesuré
   (durée, résolution, fps, audio, loudness, première frame non
   noire, pHash vs source), enregistrement CacheX `pending_qc`
   avec parents, auto-apprentissage de chaque extraction et
   modification. Servable seulement après verdict humain + droits.

## Surfaces

- CacheX `plan` : une demande « extraire / ancien clip / modifier
  le clip » décide `extract_modify` avant toute génération, avec
  candidats servables et pending en référence seulement.
- Agent/MCP/REST `shadowx_cachex` : actions `extract`,
  `plan_modify` (lecture), `modify` (écriture, `allow_render` +
  `consent=true` strict, chemins confinés à ShadowX, sortie
  `exports/agent/` avec lien signé 24 h côté web). Passerelle
  anciens clients `shadowx_brain` / `shadowx_action:"cachex"`.
- CLI, doctor (contrôle extraction/modification), statut v5.
- Skill agent `extraction-modification-anciens-clips`.

## Usage

```bash
python3 shadowx_extract_modify.py extract exports/.../ancien.mp4 \
    --rights owned --rights-basis "généré dans mon compte"
python3 shadowx_extract_modify.py plan "format vertical plus chaud" \
    --options '{"format":"9:16","grade":"chaud"}'
python3 shadowx_extract_modify.py modify exports/.../ancien.mp4 \
    "format vertical, plus chaud, sous-titre exact" \
    --options '{"format":"9:16","grade":"chaud",
                "subtitle_text":"La tortue avance dans le récif."}' \
    --rights owned --rights-basis "généré dans mon compte"
python3 shadowx_agent.py cachex extract "" --consent \
    --path exports/.../ancien.mp4 --rights owned
python3 shadowx_agent.py cachex modify "format vertical" --consent \
    --path exports/.../ancien.mp4 --rights owned \
    --options '{"format":"9:16"}'
```

## Preuve mesurée le 29 déc. 2026

Ancien clip sous-marin pictural local (7,0 s, 16:9) :

- extraction : 2 segments, 11 atomes (2 clips segments, 7 images
  clés/planche, 1 audio, 1 recette), structure CacheX
  `recipe_ready` (droits propres déclarés), atomes `pending_qc` ;
- modification L2 : vertical 720×1280 fond flouté, étalonnage
  chaud, titre + sous-titre exact dans le cadre (défaut de texte
  coupé vu en QC frames et corrigé par ajustement automatique),
  7,0 s, -14,11 LUFS / TP -3,91, première frame 0,501,
  pHash vs source 27/64, CacheX `pending_qc` ;
- sortie : `exports/agent/modifie-sous-marin-vertical-chaud-v2.mp4`,
  extraction :
  `exports/extraction-modification/nage-sous-marin-seed290701-5e54b2c7/`.
- Étiquette honnête : recomposition picturale L2, pas
  photoréaliste, pas une génération. Verdict qualité à Nabil.
- Tests : `tests/test_shadowx_extract_modify.py` 4/4.

## Limites honnêtes

- Extraire ne crée pas de droits : un clip tiers ou inconnu reste
  pending/quarantaine, références seulement, jamais republié.
- Modifier en local ne change pas le sens des pixels : nouveau
  visage, décor, action ou réplique parlée = L3 gratuit routé,
  puis ingest + QC. Le latent/seed/prompt original d'un modèle
  reste irrécupérable depuis les pixels.
- 0 €, rien publié, aucun achat.

## Déploiement VPS mesuré le 29 déc. 2026

- Sauvegarde préalable `/opt/shadowx/backups/pre-extract-modify-20261229-0057.tgz`.
- Code/docs/tests déployés, skill fusionné sans perte **80 → 81
  actifs**, sync CacheX serveur **388 → 389 assets** (skill ajouté,
  aucune promotion), `shadowx-web` actif **v1.3.0**, santé
  `https://bamplayer.com/shadowx/v1/health` OK, BAM HTTP 200.
- Tests serveur extraction/modification **4/4**, CacheX **6/6**.
  Piège trouvé par les tests VPS : le `split` ffmpeg explicite
  manquait (toléré par ffmpeg local récent, refusé par ffmpeg
  6.1 du VPS) — corrigé et re-testé local + VPS.
- Local : doctor **GO 36/36**, CacheX **451 assets**, 214 recettes,
  15 servables privés, 0 partageable, 13 assets extraction.
