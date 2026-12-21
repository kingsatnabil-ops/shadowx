# ShadowX grandit après chaque utilisation (21 déc. 2026)

Idée Nabil : « après chaque utilisation le ShadowX grandit ».
Implémenté dans `shadowx_growth.py`, branché sur `shadowx.py`
(`personalize`, `job`, `ingest`) et sur le gestionnaire IA
(`shadowx_manager.py` passe `--template-id` + `--prompt` à chaque rendu).

## Boucle de croissance
1. **Demande/export** : chaque rendu réussi est ingéré automatiquement
   (`--no-grow` pour sauter, jamais par défaut).
2. **Ingestion** : clip copié dans `../clips/var-<parent>-<sha8>.mp4`,
   prompt + métadonnées + variante (marque, titre, prix, prix barré, promo,
   couleur, format, sous-titre, photo, logo) indexés comme nouveau template
   `variant_cache` avec `parent_template`. Téléphone/WhatsApp jamais stockés.
3. **Déduplication SHA-256** : export déjà connu = aucun recopiage,
   `dedup_hits +1`, usages +1, réutilisation **coût GPU 0**.
4. **Index** : `data/index.json` mis à jour atomiquement (templates, clips,
   compteurs, bloc `growth`), `../clips/manifest.json` resynchronisé,
   journal append-only `data/growth-events.jsonl`.
5. **Statistiques** : par template `uses / variants / dedup_hits /
   last_used_at` ; `python3 shadowx.py stats` = compteurs + top templates.
6. **Réutilisation** : la variante devient un modèle cherchable
   (`shadowx.py search`) pour les demandes suivantes, sans régénérer.

## Démo vérifiée le 21 déc. 2026 (compteurs réels)
| Étape | Templates | Clips | Usages | Ingérés uniques | Dédup |
|---|---:|---:|---:|---:|---:|
| Avant | 29 | 30 | 0 | 0 | 0 |
| Utilisation 1 — rendu gestionnaire collier tennis | 30 | 31 | 1 | 1 | 0 |
| Même export rejoué (dédup SHA) | 30 | 31 | 2 | 1 | 1 |
| Utilisation 2 — collier initiale A-Z | **31** | **32** | **3** | **2** | 1 |

Exports démo : `exports/croissance-demo-1-collier.mp4`,
`exports/croissance-demo-2-initiale.mp4` (1080×1920, 6,87 s, ffprobe OK).
Variantes au cache : `clips/var-ecom-27-collier-tennis-eclat-47435a90.mp4`,
`clips/var-ecom-26-bijou-initiale-hook-3faab46c.mp4`.

## Limites honnêtes
- Une variante porte marque/prix incrustés : modèle réutilisable
  (mouvement, prompt, paramètres), réincrustation logo/texte/prix pour un
  autre client — jamais présenter son produit comme celui d'un autre.
- Croissance locale seulement : pas de synchronisation en ligne, pas de
  paiement/publication automatiques, génération miss toujours
  Gemini/Flow solde existant, Wan gratuit ou montage local.
- Le cache grandit en variantes ; la qualité des 5 modèles de base reste
  le levier (avis Build), pas le nombre brut.
