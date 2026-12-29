# ShadowX v5.0.0 « cache-autonome » — nouvelle version locale (27 déc. 2026)

Préparée localement par l'assistant sur ordre de Nabil (« prépare ça toi
même »), après l'interruption Grok Build par la limite gratuite (version
Build commencée mais non terminée/non vérifiée). **Rien publié, 0 €.**

Point d'entrée unique : `shadowx_v5.py`
```bash
python3 shadowx_v5.py status          # état réel : doctor, QC, catalogues, audit cache
python3 shadowx_v5.py cycle           # auto-apprentissage borné (besoins -> jobs L3 gratuits)
python3 shadowx_v5.py plan voitures "Vol.14"        # verticale/capacité/générique + niveau L
python3 shadowx_v5.py plan avatar --new-face        # bloqueur consentement + L3
python3 shadowx_v5.py feed clip.mp4 --source flow-vol14   # nourrir le cache (quarantaine QC)
python3 shadowx_v5.py release-check   # compilation + doctor + QC + manifeste haché
```

## Tout ce qui a été dit et ajouté, intégré

1. **Cache qui se nourrit** — chaque clip généré (Vol.14 voitures,
   Gemini/Flow, Claude/ChatGPT, agents) est enregistré par `feed`,
   haché SHA-256, dédupliqué, mis en **quarantaine QC**
   (`pending_qc`, jamais servable), et n'entre au cache qu'après
   verdict GO. Calculé une fois, réutilisé par tous, jamais recopié.
2. **Auto-apprentissage automatique** (`shadowx_autolearn_needs.py`) —
   audit réel du cache → besoins scorés/dédupliqués → nouveaux
   modèles proposés (candidats `requires_cache_face`) → jobs L3
   gratuits bornés (budget/run, score ≥ 55, `paid=false`) → verdict
   GO/défaut referme le besoin et apprend une **règle bloquante**.
   Cycle idempotent : relancer ne crée aucun doublon.
3. **Technique** (`shadowx_tech_autolearn.py`) — 54 techniques
   cataloguées/scorées (perception, représentation, génération, voix,
   QC, apprentissage, infra) ; priorités CPU 0 € appliquées : bandit
   UCB1, embeddings denses locaux 256d, valeur cache (jamais
   suppression auto), active learning (prochain clip = gain d'info
   max), calibration QC (plancher 0,50), manifeste LoRA (cache GO +
   droits OK seulement, entraînement Kaggle gratuit).
4. **13 verticales** (`shadowx_verticales.py`) — séries, traduction,
   Hivernia, musique, enfants, avatar, films, jeux, éducation, actu,
   immobilier, voitures, restaurants ; bloqueurs durs par domaine
   (consentement avatar, source primaire actu, bien réel immobilier,
   aucune plaque/marque voitures, produit identique Hivernia…).
5. **37 capacités** (`shadowx_plus.py`) — accessibilité, déclinaisons
   7 plateformes, calendrier, A/B, SEO, analytics (verdict suspendu
   < 1 000 impressions), plan quota gratuit, droits/expirations,
   provenance chaînée SHA-256 type C2PA, sauvegarde cache,
   collaboration, marketplace consentie, API/MCP, podcast, 3D/AR,
   live, e-commerce, santé/finance/juridique (source datée seulement,
   jamais conseil personnalisé ni promesse de gain), voyage, mode,
   cuisine, sport, animaux, agriculture 3joul…
6. **QC sans défaut** — porte défauts (`shadowx_defect_solutions.py` :
   doublon, lip-sync mesuré, nouveauté ≥ 50/100, voix exacte,
   sous-titres = voix, logique, réalisme), nouveauté bloquante,
   auto-learn 77 règles. Étiquettes **L0-L3 calculées depuis les
   faits** dans `label_level()` : nouveau visage/voix/pixels = L3
   même si « cache exact » prétendu ; montage ≠ génération.
7. **Rôles des agents** — Claude/ChatGPT : scénarios/prompts via MCP
   (15 outils) ; Gemini/Flow : clips L3 gratuits ; agents locaux :
   QC/atomisation/audit ; Grok Build : code (limite gratuite, non
   vérifié) ; Nabil : verdict final + feu vert publication/dépense.

## Preuves (27 déc. 2026)

- `tests/test_shadowx_v5.py` : **6/6** (niveaux L, routage/bloqueurs,
  feed quarantaine/dédup, status réel, cycle idempotent,
  release-check GO).
- `release-check` : compilation de tous les modules, doctor GO,
  porte défauts OK, catalogues 54/13/37, manifeste haché
  `exports/v5/RELEASE-MANIFEST.json`, état `data/v5-state.json`.
- Cycle réel : `exports/v5/CYCLE.md` + `cycle.json` (besoins, jobs en
  file, modèles, prochain clip, plan quota).
- Suite complète du projet le 27 déc. 2026 : **615/615 tests, 0 échec**
  (`python3 tests/run_all.py`, exit 0).

## Limites honnêtes

- Aucun GPU local (machine + VPS) : **aucun nouveau visage/voix
  fabriqué ici**. L3 = Gemini/Flow/Wan gratuit, dépôt `inbox/`,
  ingestion QC, atomisation, entrée cache si GO seulement.
- Planifier/calculer ne génère aucun pixel ; L1/L2 = recomposition
  étiquetée, jamais vendue comme génération.
- Licences non commerciales exclues du commercial ; droits inconnus
  = bloqué/quarantaine ; partage seulement avec consentement.
- « Parfait/pro » seulement après validation de Nabil sur le clip
  réel : QC fichier GO ≠ réalisme humain.
- Publication GitHub/Facebook des ajouts postérieurs au 25 déc. :
  seulement sur oui explicite de Nabil.
