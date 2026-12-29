# ShadowX CacheX complet — 29 déc. 2026

Ordre Nabil : « Il faut ajouter ce que nous manque pour complété
mon idée cachex », après « si on utilise Flow ou Gemini alors
pourquoi utiliser ShadowX ».

**Réponse** : Flow/Gemini fabriquent des pixels. ShadowX décide
avant de calculer, réutilise ce qui existe déjà, vérifie, se
souvient, partage avec consentement et apprend de chaque essai.
Sans CacheX, chaque génération repart de zéro et le quota gratuit
est gaspillé. Avec CacheX, calculé une fois = réutilisé par tous.

## Ce qui manquait, ajouté dans `shadowx_cachex.py`

Les briques existaient séparées (index, récolte Gemini, feed v5,
partage, droits, auto-apprentissage, fournisseurs). Le chaînon
manquant était le **cycle unifié vérifiable** :

1. **Registre unique adressé par contenu** (`data/cachex/`) :
   clips, images, audio, recettes, templates, skills, structures.
   SHA-256 = identité, déduplication, provenance, parents,
   éléments de scène, QC, droits, consentement, révocation.
   Contributeur = pseudonyme hashé, jamais l'identifiant brut.
2. **Synchronisation sans promotion** de l'existant : 140
   templates (recettes, pas des clips), 123 clips index (pending
   sans QC/droits attestés), récoltes Gemini (statut réel), feed
   v5 (15 GO = servables **privés**, droits non attestés donc
   jamais partageables), skills actifs, bibliothèque commune.
3. **Décision L0-L3 explicable avant tout calcul** (`plan`) :
   hit exact servable = L0, 0 génération ; proche servable =
   L1/L2 étiqueté montage/recomposition ; recette connue =
   génération guidée (la recette n'est pas un clip) ; sinon
   routes gratuites ordonnées avec bloqueur exact (local
   pictural, image+voix locale, Gemini/Flow, Kaggle Wan).
   `force_new` : nouvelles images obligatoires, cache montré en
   alternative, jamais servi à la place — « pas les anciens
   répété ». Raisonnement logique de scène branché dans le plan.
4. **Cycle complet** : génération → `register` → statut calculé
   (servable seulement QC GO + droits OK ; GO sans droits =
   `pending_rights` ; NO-GO = quarantaine) → `reuse` comptée
   (générations et quota évités) → `feedback` humain (NO-GO =
   quarantaine + leçon auto-apprentissage) → le prochain
   utilisateur profite du calcul déjà fait.
5. **Partage commun réel** : consentement + droits + QC GO
   obligatoires, bundle anonymisé structure/recette seulement
   (jamais les pixels ni la marque d'un client), manifeste
   SHA-256, scan anti-fuite, licence `shadowx-common-v1`.
   Import = quarantaine locale (revue QC/droits), un bundle ne
   rend jamais un asset servable tout seul. Révocation par le
   contributeur : réutilisations futures bloquées, exports déjà
   livrés inchangés.
6. **Surfaces** : outil agent/MCP/REST `shadowx_cachex` (19e
   outil, permission par action, consentement strict en écriture,
   partage jamais via agent), passerelle anciens clients
   `shadowx_action: "cachex"` via brain/request, CLI, statut v5.

## Usage

```bash
python3 shadowx_cachex.py sync
python3 shadowx_cachex.py status
python3 shadowx_cachex.py plan "vidéo sous-marine tortue récif" --photoreal
python3 shadowx_cachex.py plan "chantier Égypte ancienne" --force-new
python3 shadowx_cachex.py register clip.mp4 --qc GO --rights owned \
    --rights-basis "généré dans mon compte" --consent-share \
    --contributor <id>
python3 shadowx_cachex.py reuse <asset_id> --user <id>
python3 shadowx_cachex.py feedback <asset_id> negative --defect mains
python3 shadowx_cachex.py export-bundle exports/cachex-bundle.json
python3 shadowx_cachex.py import-bundle exports/cachex-bundle.json
python3 shadowx_cachex.py revoke <asset_id> --user <id>
python3 shadowx_agent.py cachex plan "tortue récif corail"
```

## Limites honnêtes

- CacheX ne fabrique aucun pixel photoréaliste : génération =
  Gemini/Flow (quota du compte), Kaggle Wan (jeton sécurisé de
  Nabil), ou local pictural/image/voix étiqueté.
- Servable privé ≠ partageable : sans droits attestés +
  consentement, rien n'entre dans le commun.
- La recherche est lexicale + synonymes FR/EN/AR + éléments de
  scène, pas un embedding neuronal ; le score est explicable.
- Bibliothèque commune en ligne multi-utilisateurs : pas encore
  de comptes/synchronisation serveur ; le bundle est le format
  d'échange prêt, l'import reste en quarantaine.
- 0 €, rien publié, aucun achat. Tests :
  `tests/test_shadowx_cachex.py`.

## Mesuré le 29 déc. 2026 (local + VPS)

- **Local** : sync idempotent, **437 assets** (140 templates,
  195 clips, 72 skills, 30 structures communes en attente),
  212 recettes réutilisables, 205
  `pending_qc`, 5 quarantaine (récoltes NO-GO), **15 servables
  privés** (feed GO Vol. 14), **0 partageable commun** tant que
  droits + consentement ne sont pas réunis. Clip sous-marin
  pictural et clip Égypte Gemini enregistrés `pending_qc`
  (verdict humain/droits en attente, aucune promotion inventée).
- **VPS déployé** (`/opt/shadowx/app`, sauvegarde
  `/opt/shadowx/backups/pre-cachex-20261229-0050.tgz`) : code +
  docs + tests (311 fichiers), skill `cachex-cycle-complet`
  fusionné **79 → 80 skills actifs**, sync serveur **388
  assets** (220 recettes, 168 pending, 0 servable — le feed VPS
  n'a pas les GO promus locaux, rien inventé), tests CacheX
  **6/6 sur le VPS**, `shadowx-web` actif v1.2.0, santé ok,
  BAM intact 200, 19 outils, plan sous-marin serveur =
  génération guidée L3 routes Gemini/Flow puis Kaggle.
- **Tests locaux** : CacheX 6/6, agent 10/10, feed_skill 8/8,
  web 12/12, cache-outils 6/6, new-video MCP 11/11, v5 6/6,
  doctor **GO 35/35** (parité surfaces + cycle CacheX ajoutés).
- OpenAPI statique régénérée : 20 chemins dont `/v1/cachex`.

- **Portes anciennes fermées (audits agents intégrés)** :
  ingestion `record_use` = `pending_qc` non servable + registre
  CacheX (plus de `variant_cache` cherchable sans QC/droits) ;
  `next_time` Gemini-max ne décide L1/L2 que sur récoltes
  servables ; route photoréaliste : `variant_cache` n'est plus
  un hit ; réutilisation commune re-contrôle droits +
  consentement à chaque usage ; lookup mère : hit seulement si
  droits approuvés non bloqués. Les 30 structures communes
  consenties en attente sont importées `pending_qc`, jamais
  servies tant que les droits ne sont pas approuvés.

## Extraction + modification des anciens clips (29 déc. 2026)

Ordre Nabil : utiliser les anciennes vidéos générées, extraire,
puis modifier selon le besoin. Ajouté dans
`shadowx_extract_modify.py` (détail `EXTRACTION-MODIFICATION.md`) :
atomes segments/images clés/audio/recette enregistrés CacheX sans
promotion, plan L1/L2 local étiqueté montage ou brief L3 si
sémantique, modification ffmpeg réelle QC mesurée, actions agent
`extract` / `plan_modify` / `modify`, décision CacheX
`extract_modify` avant génération.
