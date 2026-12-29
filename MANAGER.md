# ShadowX — IA gestionnaire (21 déc. 2026)

**Idée de Nabil : une IA à la place des templates manuels, qui gère les
demandes et tout.** Le client ne choisit plus un template : il écrit sa
demande en français ou en arabe, le gestionnaire fait le reste.

## Ce que fait le gestionnaire (`shadowx_manager.py`)
1. **Comprend** : langue FR/AR détectée, prix et prix barré extraits du texte,
   marque, format (9:16 défaut, 1:1, 16:9), plan.
2. **Demande ce qui manque** : marque/prix/produit absents → réponse FR/AR
   ciblée, job en `needs_info`, aucun rendu.
3. **Choisit dans le cache** : recherche sémantique locale
   (`shadowx_semantic.py`, TF-IDF + concepts FR/AR/EN + char n-grams,
   voir `SEMANTIC.md`) sur les 120 templates. Hit (score ≥ 38/100 et
   couverture ≥ 50 %, sinon rejet honnête) =
   coût GPU 0. Miss = brief de génération écrit dans `jobs/`, routes
   Gemini/Flow solde existant / Wan gratuit / montage local, **rien généré
   ni payé sans feu vert**, puis `ingest` fait entrer le clip au cache.
4. **Personnalise sans régénérer** : photo produit réelle, prix, prix barré
   (seulement si fourni), accroche, logo/monogramme, couleur marque.
5. **Aperçu + export** : MP4 vérifié ffprobe, aperçu JPG à 3 s, réponse
   client FR/AR, job `preview_ready`.
6. **File de jobs** : `jobs/queue.jsonl` + un JSON par job + `ledger.json`
   (quotas par marque et plan).
7. **Règles prix Build** : aperçu 0 €/1, Campagne 29 € HT/8, Catalogue
   79 € HT/mois/40, Multi-marques 149 € HT/mois/120. Quota dépassé →
   proposition de montée en gamme, **aucun paiement automatique**.
8. **Garde-fous** : marque tierce (contrefaçon), allégation santé,
   « or massif/diamant » non prouvé → `human_review`, aucun rendu.
   Livraison seulement après `approve <job_id>` (humain). **Aucune
   publication automatique, jamais.**

## Commandes vérifiées le 21 déc. 2026
```bash
python3 shadowx_manager.py demo
python3 shadowx_manager.py ask "je veux une vidéo pour mon collier tennis, marque Hivernia, prix 24,99 €" \
  --title "Collier tennis" --plan campagne \
  --photo ../assets/bijoux-etrennes-hivernia/collier-tennis.webp --subtitle "Pour tes étrennes"
python3 shadowx_manager.py queue
python3 shadowx_manager.py approve <job_id>
```

## Démo prouvée (demande → MP4)
- FR hit : « collier tennis… marque Hivernia, 24,99 € » → template
  `ecom-27-collier-tennis-eclat` (score 23), export
  `exports/manager-8c7985dc.mp4` 1080×1920, 6,87 s, H.264 + AAC, 886 Ko,
  aperçu `previews/manager-8c7985dc.jpg` contrôlé visuellement.
- Approbation humaine → `delivered`, sans publication.
- AR sans marque/prix → réponse arabe demandant les infos, aucun rendu.
- Hors catalogue (surf pour chiens) → miss, brief de génération écrit.
- « Cartier or massif » → revue humaine, aucun rendu.
- Bug réel trouvé et corrigé : les valeurs démo par défaut du moteur
  (prix barré 16,90 €, −25 %, example.com, sous-titre resto AR) fuyaient
  dans les exports ; `shadowx.py` passe désormais des valeurs explicites
  même vides. Re-rendu vérifié propre.

## Limites honnêtes
- **Pas un LLM branché** : gestionnaire local déterministe (règles + scoring).
  Un LLM (Muse) peut le piloter avec des demandes structurées (`ask --json`) ;
  seul, il ne comprend que ses règles et demande le reste.
- **Pas en ligne** : pas de compte client, pas de paiement, pas d'envoi
  automatique des réponses (elles sont générées, l'envoi reste humain/validé).
- **Masters pas encore propres** : les clips bijoux ont marque/prix/texte
  incrustés, d'où des doublons visuels quand on réincruste par-dessus
  (visible sur l'aperçu démo). Pour vendre à d'autres boutiques, il faut des
  masters sans texte (zones logo/prix/texte libres) — c'est le chantier n°1.
- 24 templates initiaux = aperçus graphiques étiquetés, pas vidéos IA réelles.
- Détourage photo, droits musique/stock, voix off : non automatisés.
- Quotas comptés en local par marque+plan, sans période mensuelle réelle
  ni anti-abus (e-mails jetables) : à durcir avant vente en ligne.
