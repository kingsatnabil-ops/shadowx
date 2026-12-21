# ShadowX — fichier mère (index central)

**Où se rassemble le cache ?** Dans un seul fichier mère local :
`data/mother-index.json`. C'est lui qui accroît la puissance : chaque
génération, chaque utilisation et chaque index partagé synchronisé
l'enrichit, donc la demande suivante a plus de chances d'être un
**hit** (réutilisation, coût GPU 0) au lieu d'un **miss** (génération).

## Architecture

- **Fichier mère** `data/mother-index.json` : clés canoniques
  (hash structure + format + durée + version), templates, droits
  (Original/Vert/Bloqué, quarantaine, inconnu = bloqué), statistiques
  (usages, réutilisations, dédup, hit rate), pointeurs clips.
- **Clips distribués** : les vidéos ne sont pas dans l'index. Chaque
  entrée garde des pointeurs `{node pseudonyme, uri locale, sha256,
  bytes, durée}`. Demain, d'autres nœuds ajoutent leurs pointeurs au
  même index : la puissance partagée grandit sans centraliser les fichiers.
- **Index partagé anonymisé** `data/mother-index.shared.json` :
  uniquement les structures déjà consenties (bibliothèque commune),
  pointeurs adressés par contenu (SHA-256 seul), aucune marque, prix,
  photo, chemin, e-mail, téléphone ni URL. Scan anti-fuite intégré,
  refus d'export si fuite. Tout le monde peut le synchroniser et
  profiter des essais des autres.
- **Miss → génération → enrichissement** : demande absente = générer
  une fois par la route gratuite existante (Gemini/Flow solde existant,
  Wan gratuit, montage local), puis `register-generation` ingère le
  clip au fichier mère (dédup SHA-256, droits en quarantaine, partage
  seulement avec consentement explicite). La demande identique
  suivante devient un hit.

## État vérifié (21 déc. 2026)

- 76 entrées canoniques, 78 templates rattachés, 54 pointeurs clips
  (149 Mo pointés, SHA-256 revérifiés fichier par fichier).
- 30 entrées partageables anonymisées, 8 pointeurs par contenu.
- Droits : 19 Original, 57 Bloqué/quarantaine (inconnu = bloqué tant
  que la revue asset par asset n'est pas faite) — rien auto-approuvé.
- Hit rate affiché = échantillon test de 5 lookups, pas un hit réel ;
  équivalent GPU démontré = 0 sans mesure réelle (123 hits/jour
  ≈ 1× RTX 4090 évitée, jamais possédée).

## Commandes

```bash
python3 shadowx_mother.py build
python3 shadowx_mother.py lookup "bijoux etrennes collier tennis"
python3 shadowx_mother.py register-generation "ma demande" clip-genere.mp4 --license own
python3 shadowx_mother.py share
python3 shadowx_mother.py verify --hash-clips
python3 shadowx_mother.py demo   # miss -> génération -> hit, temporaire
```

Rien publié, 0 dépense. Publication GitHub seulement sur feu vert.
