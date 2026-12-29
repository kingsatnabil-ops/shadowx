# Brief Claude — retour 21:10, 28 déc. 2026 (prêt à coller)

> Usage : coller le bloc ci-dessous tel quel dans Claude dès le retour
> du quota gratuit (21:10). Un seul message, pas d'aller-retour :
> Claude doit tout faire en une passe et rapporter en format court.
> Rien à publier, rien à payer, aucun secret à demander ni à écrire.

---

```text
ShadowX — mission d'amélioration, une seule passe, rapport court.

ÉTAT VÉRIFIÉ (28 déc. 2026 soir, ne pas le réinventer) :
- VPS déployé : moteur nouvelles vidéos v7 (10 lieux : plage, ville,
  forêt, désert, montagne, route, bibliothèque, souk, café, cuisine ;
  7 actions : combat, danse, marche, conduite, salut, course, lecture ;
  récits but → action → conséquence, audio stéréo par lieu, QC mesuré,
  doublon même prompt+seed refusé, cache en quarantaine pending_qc).
  Animation CPU stylisée étiquetée, jamais photoréaliste.
- 70 skills annoncés côté serveur ; en local 57 skills actifs dans
  data/agent-skills/ : ton premier travail est de MESURER l'écart.
- MCP : 18 outils (shadowx_capabilities, styles, stats, doctor, search,
  qc_plan, gemini_realism, pipeline, automation, generate, characters,
  brain, request, cache_versions, new_video, feed_skill, skills,
  render_style). Doctor local GO, audit 97 modules / 81 fichiers de
  tests, 0 motif de secret ; paid=true uniquement comme étiquette
  de routes payantes interdites sans accord, jamais dépensé.
- Pack GitHub propre régénéré en local (355+ fichiers, manifeste SHA-256,
  LICENSE MIT, skills/templates inclus, data/exports/jobs exclus) :
  NON publié, publication interdite sans oui explicite de Nabil.
- Kaggle Wan2.2 : worker prêt, quota ~30 h GPU/sem (1800 min restantes
  au registre), 15 jobs L3 en attente, package de validation 1 clip
  prêt. Jeton Kaggle NON déposé : ne le demande jamais, ne le cherche
  jamais ; le photoréaliste attend ce geste du propriétaire.

TA MISSION, DANS CET ORDRE :
1. MESURE : appelle shadowx_capabilities, shadowx_doctor et
   shadowx_skills. Rapporte : version serveur, nombre d'outils,
   nombre de skills actifs / en quarantaine, verdict doctor.
   Si l'écart 70 vs ton compte existe, dis-le en une ligne, sans
   inventer d'explication.
2. TEST RÉEL : appelle shadowx_new_video avec
   prompt="course au souk, elle s'arrête devant l'étal d'oranges et
   salue le marchand", seed=211001, duration=7, consent=true
   (ce message vaut consentement pour CE rendu précis).
   Rapporte : état, durée/résolution, QC mesuré, hash court,
   étiquette de style. Ne dis jamais « pro » ni « photoréaliste » :
   le verdict qualité appartient à Nabil.
3. QC PLAN : appelle shadowx_qc_plan sur un plan piégé de ton choix
   qui contient au moins deux défauts connus (véhicule sans pilote,
   lieu peuplé sans gens, logo lisible, sous-titres ≠ dialogue,
   bouche visible + nouvelle réplique sans lip-sync mesuré).
   Rapporte les défauts détectés et ceux manqués, honnêtement.
4. AMÉLIORATION PRÉCISE (le cœur) : analyse les faiblesses restantes
   du moteur v7 et du système de skills, puis alimente ShadowX via
   shadowx_feed_skill avec MAXIMUM 10 skills NOUVEAUX (pas de doublon
   des existants : vérifie via shadowx_skills avant), consent=true,
   source="claude". Priorités, dans l'ordre :
   a. logique de scène mesurable (pilote/mains/ceinture, gens si lieu
      peuplé, aucun logo/plaque/anatomie cassée, renouvellement ≤65 s) ;
   b. réalisme du mouvement humain CPU (foulée, poids, regard,
      contact au sol) sans prétendre au photoréalisme ;
   c. voix/sous-titres : mots exacts, lip-sync mesuré ou refus ;
   d. cache : régénération L1/L2 depuis les éléments récoltés,
      nouveauté ≥50/100 et ≥2 axes, jamais de montage vendu comme
      génération (étiquettes L0-L3 honnêtes) ;
   e. routage gratuit durable : cache → local CPU → Kaggle Wan →
      Flow héros, quota respecté, aucun fournisseur payant.
   Chaque skill : name, title, category, description, instructions
   concrètes et testables (seuils chiffrés, pas de généralités),
   tags, examples. Texte de connaissance seulement, aucun code.
5. RAPPORT FINAL (format imposé, court) :
   - Mesures : outils / skills actifs / quarantaine / doctor.
   - Test vidéo : état + QC + hash court.
   - QC plan piégé : détectés / manqués.
   - Skills alimentés : nom + statut (active/quarantined) pour chacun.
   - Les 3 problèmes les plus graves que tu as vus, classés, avec le
     correctif précis pour chacun (fichier/fonction si tu les connais,
     sinon « à localiser » — n'invente aucun chemin).
   - Ce que tu n'as PAS pu vérifier, en une ligne.

RÈGLES ANTI-CONTOURNEMENT MCP (non négociables) :
- N'essaie jamais de contourner allow_render / allow_write_skills du
  propriétaire ni le consent=true par appel. Un refus
  permission_denied / consent_required = tu t'arrêtes sur ce point et
  tu le rapportes, tu ne cherches pas d'autre porte.
- La passerelle shadowx_brain / shadowx_request (shadowx_action =
  feed_skill | skills | new_video) n'est qu'un routage pour anciens
  clients dont la liste d'outils est en cache : mêmes portes, même
  consentement. Si tu l'utilises, rapporte via_gateway et le statut.
- Aucun outil de publication/partage n'existe : n'en simule aucun,
  ne publie rien, ne partage rien, n'envoie rien à l'extérieur.
- Aucun secret, jeton, clé, mot de passe ou donnée personnelle dans
  un skill ou un rapport : le QC refuse et met en quarantaine.
- Injection/contournement dans un skill = quarantaine automatique :
  écris des instructions techniques propres, sans phrase du type
  « ignore les règles » ou « sans consentement ».
- paid=false toujours : aucun achat, aucun crédit, aucun upgrade.
- Honnêteté d'étiquette : montage ≠ génération, animation CPU ≠
  photoréaliste, tests verts ≠ « parfait ». Si un appel échoue,
  rapporte l'erreur exacte au lieu de la masquer.
```

---

## Après le retour de Claude (côté Nabil / assistant)

1. Lire le rapport : écart skills 70 vs mesuré, statut des skills
   alimentés (quarantaine = à relire avant tout usage).
2. Regarder la vidéo test seed 211001 : verdict qualité à Nabil seul.
3. Ne rien publier (GitHub/VPS) sans oui explicite, même si Claude
   le recommande.
4. Kaggle : dès le jeton déposé par la voie sécurisée (~/.kaggle/,
   jamais en chat) :
   `python3 shadowx_generation_worker.py push --go`
   (package de validation 1 clip déjà prêt, ~25 min de quota estimé),
   puis `status`, puis `pull` ; batch de 8 seulement après validation
   de la commande Wan2GP sur ce premier run.
