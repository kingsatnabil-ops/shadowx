# ShadowX — interface locale 1 clic

Page simple pour non-technicien : décris ta vidéo, choisis langue
(FR / العربية / EN) et format (9:16, 16:9, 1:1), clique
« Générer / Réutiliser ». ShadowX cherche dans le cache local existant
(`shadowx_manager` : scoring + règles de risque, en lecture seule) :

- **Hit** : le clip réel du cache est réutilisé et exporté en MP4 au format
  demandé (recadrage ffmpeg local), avec aperçu et lien de téléchargement.
  Temps mesuré affiché, 0 GPU, aucune génération IA.
- **Miss** : dit honnêtement, modèle le plus proche montré, **aucun fichier
  produit** — il faudrait d'abord créer un nouveau clip (brief), qui
  entrera ensuite au cache.
- **Demande à risque** (marque tierce, allégation santé, « or massif »…) :
  revue humaine, rien n'est produit.
- Un clip générique de secours n'est jamais servi à la place du clip
  demandé : template trouvé sans clip local exact = pas d'export, dit tel quel.
- **Personnalisation optionnelle, même clic** : logo PNG (≤ 2 Mio), prix
  (ex. `24,99 €`, `49 DH`) et/ou photo produit PNG/JPEG/WebP (≤ 4 Mio).
  Logo en haut-gauche, photo en carte bas-gauche, prix bas-droite = **seule
  couche de texte ajoutée**, le tout en zones sûres (gauche 60/1080,
  droite 120/1080, haut 120/1920, bas 15 % réservé), sans chevauchement.
  Prix sans photo produit ni template produit = **bloqué QC** (prix
  synchronisé produit). Fichiers validés par signature + décodage réel
  ffmpeg (l'extension ne compte pas), dimensions bornées. Upload refusé
  sans déclaration de droits ; un **manifeste de droits JSON** (hashs
  sha256, dimensions, déclaration non vérifiée, layout, QC) est créé à
  côté de l'export et téléchargeable. Les fichiers uploadés ne sont pas
  conservés. Démo reproductible : `python3 ui/demo_perso.py`
  (sorties `ui/exports/demo-perso-2026-12-25/`).

## Lancer (1 commande)

Depuis le dossier `shadowx-autonome/` :

```bash
python3 ui/shadowx_ui.py
```

Puis ouvrir <http://127.0.0.1:8765/> dans le navigateur. `Ctrl+C` pour arrêter.
Option : `--port 9000`. Aucune installation : bibliothèque standard Python
uniquement (Flask n'est pas requis) + `ffmpeg`/`ffprobe` déjà utilisés par ShadowX.

## Sécurité

- Écoute sur `127.0.0.1` uniquement ; toute autre adresse est refusée au démarrage.
- Entrées validées (texte 3–500 caractères, langue et format en listes blanches,
  corps de requête ≤ 9,5 Mio (uploads base64 plafonnés)), téléchargements confinés à `ui/exports/`.
- Aucun secret, aucun paiement, aucune publication, aucun appel réseau sortant.
- Aucune écriture dans les données existantes (index, jobs, ledger intacts) :
  seuls de nouveaux exports sont créés dans `ui/exports/`, de façon déterministe
  (même clip + même format = même fichier réutilisé, 2ᵉ demande quasi instantanée).

## Mode Boutique PRO v3 (vague 5)

Sélecteur de mode en haut de page (défaut = cache ci-dessus, inchangé).
Mode pro : métier boutique e-commerce (seul branché, autres désactivés),
4 thèmes art, marque/produit/prix/URL, voix cache démo / muet / edge,
4 photos optionnelles. Rendu `shadowx_boutique_v3` 1080×1920 dans
`ui/exports/pro-<clé>/`, score QC visuel affiché, **porte de livraison
≥ 70 et 0 bloqueur** sinon `qc_blocked_pro` sans téléchargement vidéo.
Manifeste de droits inchangé + rapport QC toujours téléchargeables.
Même demande = résultat réutilisé (~0,1 s vs ~90 s froid). Détail,
mesures et limites : `../ROBUSTESSE.md`.

## Tests

```bash
python3 ui/test_shadowx_ui.py   # 19 tests dont 4 mode pro
python3 tests/run_all.py        # toutes les suites, stdlib
```

Serveur éphémère sur port libre + vraies requêtes HTTP : page, santé/stats,
hit 9:16 et 16:9 avec export MP4 réel téléchargé, réutilisation d'export,
miss honnête sans fichier, revue humaine, entrées invalides (400),
téléchargement confiné (404), host non local refusé, et personnalisation :
hit réel logo+prix+photo avec manifeste vérifié (hashs) et réutilisation,
rejets 400 (prix+lieu, logo non-PNG, PNG corrompu, droits absents, base64
invalide), prix sans produit bloqué QC, layout en zones sûres (3 formats).

## Limites honnêtes

- Réutilisation seulement : pas de génération IA. La personnalisation
  logo/prix/photo incruste sur le clip du cache ; le texte **déjà incrusté
  dans le clip source** n'est pas détectable (choisir un clip propre pour
  un rendu commerce, sinon double couche visuelle possible). La
  déclaration de droits est enregistrée au manifeste, **non vérifiée**.
  Le QC appliqué ici couvre la couche ajoutée (1 texte, zones sûres, prix
  synchronisé), pas l'audio/grade du clip source réutilisé tel quel.
- Le choix du clip est lexical (règles du manager), pas sémantique : une
  demande formulée autrement peut rater un clip existant (miss) ou choisir
  un modèle approchant — le score et les 3 plus proches sont affichés.
- La langue change l'interface et la réponse, pas de sous-titres incrustés
  dans l'export.
- Export 720×1280 / 1280×720 / 1080×1080, H.264 CRF 20, recadrage centré :
  un sujet hors centre peut être coupé en 16:9/1:1 depuis un clip vertical.
