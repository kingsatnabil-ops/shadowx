# ShadowX — catalogue de droits (Build, 21 déc. 2026)

Local, gratuit, rien publié. Principe central : **inconnu = bloqué**.

## Modèle
- **Asset** : identifiant + type (video/photo/musique/prompt/script/voix/sous-titres/template/police/code).
- **AssetVersion immuable** : SHA-256, taille, fichier, horodatage. Même hash = déduplication, aucun recopiage.
- **RightsRecord immuable** : licence, commercial/modifiable/sous-licence, snapshot licence, attribution, autorisations personne, classe calculée + raisons.
- **ProvenanceEvent** : journal append-only `data/provenance.jsonl`, jamais réécrit.
- Catalogue : `data/rights-catalog.json`, écriture atomique.

## Statuts
`quarantaine -> revue -> approuve / rejete`, `approuve -> revoque` (terminal).
Revue humaine obligatoire : aucune approbation automatique, approbation d'un
asset Bloqué refusée par le code. Toute nouvelle version repasse en quarantaine.

## Classes
- **Original** : créé en interne / propre / consentement écrit.
- **Vert** : commercial + modifiable + sous-licenciable attestés
  (CC0, CC-BY, MIT/BSD/ISC/Apache-2.0, domaine public ; Pexels/Pixabay/Unsplash/
  Wikimedia seulement avec snapshot licence + sous-licence explicite).
- **Bloqué** : licence absente/inconnue/non reconnue, NC/ND/SA/GPL/AGPL,
  personne reconnaissable sans autorisation, voix clonée/impersonation,
  musique incrustée incertaine, territoire flou, droits insuffisants.

## Export
`export-check` bloque si un élément est révoqué, non approuvé, Bloqué ou
insuffisant pour l'usage ; générique d'attribution automatique sinon.
Code de sortie 1 si bloqué (utilisable en garde avant rendu).

## Sources (Build)
MVP originaux internes d'abord ; ensuite Wikimedia Commons ; musique/vidéo
seulement avec sync + sous-licence écrites ; GitHub en allowlist épinglée
commit, MIT/BSD/ISC/Apache-2.0/CC0 ; jamais rips/scraping/OpenSubtitles/
clonage vocal/import URL libre. Note Build : shadowx.ai déjà associé à une
marque cybersécurité, à clarifier avant communication publique.

## État migré (21 déc. 2026)
19 entrées du registre existant migrées en Original/quarantaine, privé,
partage non consenti. Rien auto-approuvé : revue humaine requise asset par asset.
Les 53 templates du cache sans dossier de droits complet restent donc
non exportables via ce catalogue tant qu'ils n'y sont pas ingérés/revus.

## Commandes
```
python3 shadowx_rights.py demo
python3 shadowx_rights.py migrate
python3 shadowx_rights.py stats
python3 shadowx_rights.py ingest <id> --kind photo --file x.jpg --license cc0 --commercial --modifiable --sublicense --license-snapshot
python3 shadowx_rights.py review <id> && python3 shadowx_rights.py approve <id>
python3 shadowx_rights.py revoke <id> --note "retrait"
python3 shadowx_rights.py export-check <id1> <id2>
```
