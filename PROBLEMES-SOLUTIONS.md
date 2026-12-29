# ShadowX — Problèmes / Solutions (équipe 7, 2026-12-26)

Local, 0 €, rien publié. Registre machine-lisible : `shadowx_problemes_equipe7.py` (garde `valider()` : aucun problème sans statut/cause/solution ; résolu = preuve test/fichier exigée ; non résolu = prochain pas exact exigé).

**Total : 26 problèmes** — resolu_prouve : 1, mitige : 15, limite_honnete : 5, bloque_externe : 5.

Priorités 1 restantes : P01, P02, P03, P05, P07, P08, P12, P16, P17.

## P01 — Sous-titres arabes faux (tkchab/lmdamma au lieu de التكشيطة/المدمة)

- **Statut** : mitige · priorité 1
- **Cause réelle** : Translittération darija approximative générée sans lexique verrouillé ; le mot affiché ne correspondait pas au mot prononcé (retour Nabil 25 déc.).
- **Solution appliquée** : Règle auto-learn bloquante : mots arabes exacts التكشيطة/المدمة imposés, translittération fautive rejetée par QC avant rendu.
- **Preuve** : data/learned-rules.json (règles bloquantes) ; tests/test_shadowx_learn.py::test_critical_defect_learned_and_reproduction_rejected
- **Prochain pas exact** : Lexique darija verrouillé mot-à-mot (terme parlé -> graphie arabe exacte) + test sur chaque nouveau sketch avant de le déclarer GO ; validation œil de Nabil sur un clip.

## P02 — Voix ≠ sous-titre (texte affiché différent du texte prononcé)

- **Statut** : mitige · priorité 1
- **Cause réelle** : Sous-titres écrits séparément de la voix, sans source unique ni contrôle d'égalité.
- **Solution appliquée** : Source unique : le sous-titre est dérivé du texte exact envoyé à la voix (mot-à-mot) ; QC rejette tout écart déclaré.
- **Preuve** : shadowx_audio_pro.py (sous-titres mot-à-mot) ; tests/test_shadowx_audio_pro.py::test_sous_titres_mot_a_mot_globaux
- **Prochain pas exact** : Transcription automatique du fichier voix final et comparaison caractère par caractère au sous-titre incrusté (absent aujourd'hui : pas d'ASR local prouvé).

## P03 — Caption mensongère : personnage annoncé absent à l'image

- **Statut** : mitige · priorité 1
- **Cause réelle** : Caption rédigée depuis l'intention, pas depuis le contenu réel du clip servi par le cache.
- **Solution appliquée** : QC bloque les plans dont le personnage/visuel annoncé n'a pas de preuve dans le clip (tag humain sans preuve rejeté) ; quarantaine NO-GO jamais servie.
- **Preuve** : tests/test_shadowx_qc_video.py::test_tag_humain_sans_preuve_bloque_hors_action ; PERSONNAGES-CACHE.md
- **Prochain pas exact** : Vérification visuelle frame par frame du personnage nommé avant caption ; aucun GO sans cette preuve.

## P04 — Recomposition : mêmes visages réutilisés d'un sketch à l'autre

- **Statut** : limite_honnete · priorité 2
- **Cause réelle** : Le cache ne contient qu'un petit nombre de visages GO ; recomposer ne crée pas de nouveau visage.
- **Solution appliquée** : Personnages cache modifiables (voix/caractère/physique bornés, sans morphing) et génération de fiches pour varier sans inventer un visage.
- **Preuve** : data/characters.json (7 personnages) ; tests/test_shadowx_characters.py ; PERSONNAGES-CACHE.md
- **Prochain pas exact** : Alimenter le cache en visages GO variés (1 génération Gemini/Flow par nouveau visage, sur crédits existants) ; ne jamais promettre un visage nouveau en cache seul.

## P05 — Veo Lite : synchro voix/image approximative

- **Statut** : mitige · priorité 1
- **Cause réelle** : Modèle Lite : lèvres/gestes non calés sur l'audio ; aucun contrôle de synchro à la génération.
- **Solution appliquée** : Seuil QC bloquant : offset audio/vidéo et impact ≤ 0,04 s, GO seulement si 0 critique et 0 majeur ; clip hors seuil rejeté, pas retouché en silence.
- **Preuve** : shadowx_qc_video.py THRESHOLDS ; tests/test_shadowx_qc_video.py::test_defauts_historiques_rejetes ; CLAUDE-QC-VIDEO.md
- **Prochain pas exact** : Régénérer les clips hors seuil sur Flow (crédits) ou les écarter ; la synchro ne se répare pas en post-production locale.

## P06 — Queue statique en fin de clip

- **Statut** : mitige · priorité 2
- **Cause réelle** : Génération qui s'arrête avant la fin demandée ; image figée sur les dernières secondes.
- **Solution appliquée** : Seuil QC bloquant queue statique ≤ 1,2 s + détection de gel inter-frames ; clip rejeté si dépassé.
- **Preuve** : CLAUDE-QC-VIDEO.md (seuils) ; tests/test_shadowx_qc_video.py::test_defauts_historiques_rejetes
- **Prochain pas exact** : Trim automatique à la dernière frame animée quand la queue est en fin de clip, puis re-QC ; sinon régénération.

## P07 — Morphing (visage/objets qui se déforment)

- **Statut** : mitige · priorité 1
- **Cause réelle** : Modèle vidéo génératif : identité non stable d'une frame à l'autre, surtout Lite.
- **Solution appliquée** : Morphing classé critique au QC (rejet), bornes dures sans morphing sur les personnages cache.
- **Preuve** : tests/test_shadowx_qc_video.py::test_morphing_critique ; PERSONNAGES-CACHE.md
- **Prochain pas exact** : Aucune réparation locale fiable : régénérer ou écarter ; ne servir que des clips GO vérifiés frame par frame.

## P08 — Réalisme insuffisant (jugement œil de Nabil)

- **Statut** : limite_honnete · priorité 1
- **Cause réelle** : QC fichier (mesures) ≠ réalisme humain ; les clips locaux vectoriels/Lite ne trompent pas l'œil.
- **Solution appliquée** : Règle honnête : GO fichier ne prouve pas le réalisme, jugement final à Nabil ; seuls les clips GO du cache réalisme sont servis comme photoréalistes.
- **Preuve** : GEMINI-REALISME.md ; data/gemini-realism-cache.json (entrées GO + quarantaine)
- **Prochain pas exact** : Faire valider un clip par Nabil avant tout « parfait/sans faute » ; alimenter le cache réalisme en clips GO.

## P09 — Audio : loudness / true peak hors cible

- **Statut** : resolu_prouve · priorité 3
- **Cause réelle** : Mix sans normalisation mesurée : niveaux variables, crêtes au-dessus du plafond plateforme.
- **Solution appliquée** : Loudnorm 2 passes -14 LUFS / TP -1,5 dBTP / LRA 11 dans le mix pro ; QC mesure loudness et TP et bloque hors cible.
- **Preuve** : shadowx_audio_pro.py (loudnorm 2 passes) ; tests/test_shadowx_audio_pro.py::test_mix_ducking_loudnorm_silence ; shadowx_qc_video.py seuils TP -1,5
- **Prochain pas exact** : Aucun : revérifier la mesure LUFS/TP sur chaque export livré.

## P10 — Export 9:16 en fond flouté (vidéo paysage letterboxée)

- **Statut** : mitige · priorité 2
- **Cause réelle** : Source paysage convertie en vertical par fond flouté au lieu d'un vrai cadrage 9:16.
- **Solution appliquée** : Recomposition cache-only en 9:16 natif quand la source le permet ; fond flouté relégué en repli explicite, jamais présenté comme natif.
- **Preuve** : ANALYSE-RECOMPOSITION.md (recompositions 9:16/1:1 vérifiées) ; exports/analyse-recompose-9x16.mp4
- **Prochain pas exact** : Générer les sources directement en 9:16 (prompt Flow) ; marquer tout export fond-flouté comme tel dans le manifeste.

## P11 — Dessin animé basique (pomme flottante, objets sans ancrage)

- **Statut** : mitige · priorité 2
- **Cause réelle** : Animation vectorielle locale sans physique ni contact au sol : objets flottants, rendu « très basique » (retour Nabil).
- **Solution appliquée** : QC visuel bloquant (cartes plates, scènes quasi identiques, netteté) + règles apprises ; épisodes dessin animé gardés en local non publiés tant que non validés.
- **Preuve** : DESSIN-ANIME.md ; tests/test_shadowx_dessin_anime.py ; QC-VISUEL.md
- **Prochain pas exact** : Ancrage au sol + ombre de contact + trajectoires physiques simples dans le moteur, puis validation œil avant publication.

## P12 — QC contournable par renommage de fichier

- **Statut** : mitige · priorité 1
- **Cause réelle** : Si le QC ne regarde que le nom/extension, renommer un clip NO-GO le fait passer.
- **Solution appliquée** : QC sur le contenu (mesures ffprobe/ffmpeg, sha256 du clip comparé à l'entrée cache) : le renommage ne change ni les mesures ni l'empreinte.
- **Preuve** : shadowx_cache_recompose.py (digest sha256 vs clip_sha256) ; shadowx_gemini_realism.py (vérification sha256) ; tests/test_shadowx_cache_recompose.py
- **Prochain pas exact** : Test d'attaque dédié : renommer un NO-GO connu et prouver le rejet par empreinte dans la suite de tests.

## P13 — Cache : clé de lookup (collisions / mauvais hit)

- **Statut** : mitige · priorité 2
- **Cause réelle** : Clé trop lâche = hit sur un clip proche mais faux (mauvais personnage/texte servi).
- **Solution appliquée** : Clé canonique + empreinte sha256 du prompt et du clip ; hit seulement si empreinte conforme, sinon miss/quarantaine.
- **Preuve** : shadowx_gemini_realism.py prompt_sha256/clip_sha256 ; shadowx_pipeline.py clé pipe- sha256 ; PIPELINE-AUTO.md
- **Prochain pas exact** : Mesurer le taux de hit réel et les faux hits sur 14 jours avant toute promesse de hit production.

## P14 — Cache : invalidation (entrée périmée servie)

- **Statut** : mitige · priorité 2
- **Cause réelle** : Règle/texte corrigé mais ancienne entrée toujours servie (ex. sous-titre faux déjà en cache).
- **Solution appliquée** : NO-GO en quarantaine jamais servi ; correction = nouvelle entrée, ancienne écartée ; règles apprises appliquées au QC avant rendu.
- **Preuve** : GENERATION-AUTO.md ; AUTO-LEARN.md ; data/gemini-realism-cache.json
- **Prochain pas exact** : Versionner les entrées par version de règles QC : toute règle nouvelle invalide les GO antérieurs non revérifiés.

## P15 — Cache : corruption (fichier/index abîmé)

- **Statut** : mitige · priorité 2
- **Cause réelle** : Écriture interrompue ou fichier tronqué : index illisible ou clip corrompu servi tel quel.
- **Solution appliquée** : Fail-closed : règles apprises corrompues rejetées, empreinte sha256 vérifiée avant service, sauvegardes datées de l'index pipeline.
- **Preuve** : tests/test_shadowx_learn.py::test_load_rules_corrompu_fail_closed ; data/backups/ ; shadowx_cache_recompose.py digest
- **Prochain pas exact** : Écriture atomique (tmp + rename) partout + test de corruption simulée sur index et clip.

## P16 — Repli silencieux (fallback qui masque l'échec)

- **Statut** : mitige · priorité 1
- **Cause réelle** : Plan Claude : en cas d'échec, le système servait un substitut sans le dire (qualité/texte différents de la demande).
- **Solution appliquée** : Mesure absente = majeur bloquant, inconnu = bloqué/quarantaine, aucun substitut servi sans statut explicite.
- **Preuve** : tests/test_shadowx_qc_video.py::test_mesure_absente_majeur ; CLAUDE-QC-VIDEO.md (GO = 0 critique, 0 majeur)
- **Prochain pas exact** : Journaliser chaque repli avec raison et l'afficher dans le rapport de rendu ; test : forcer un échec et prouver l'absence de service silencieux.

## P17 — Nouveau visage photoréaliste impossible en cache seul

- **Statut** : limite_honnete · priorité 1
- **Cause réelle** : Le cache recompose l'existant ; il ne crée pas une identité photoréaliste nouvelle.
- **Solution appliquée** : Assumé et documenté : un nouveau visage doit entrer une fois en GO via Gemini pro/Flow, ensuite seulement le cache le sert.
- **Preuve** : PERSONNAGES-CACHE.md ; GEMINI-REALISME.md
- **Prochain pas exact** : 1 génération Flow par nouveau visage (crédits existants, aucun achat), QC GO, ingestion cache.

## P18 — Cinetic : tokens Claude/Codex non inclus

- **Statut** : limite_honnete · priorité 3
- **Cause réelle** : Méthode Cinetic extraite en local (MIT) mais les tokens des agents tiers ne font pas partie du pack.
- **Solution appliquée** : Intégration locale sans tokens tiers : tempo/review en QC local, démo motion design QC GO ; aucun token promis ni embarqué.
- **Preuve** : CINETIC-TEST.md ; THIRD_PARTY.md ; tests/test_shadowx_cinetic.py
- **Prochain pas exact** : Documenter dans le README testeurs que les tokens Claude/Codex restent à la charge de chaque utilisateur.

## P19 — Musique tierce : licences par morceau

- **Statut** : mitige · priorité 2
- **Cause réelle** : Musique de plateforme tierce : licence non-commerciale ou par morceau, le rendu entier devient non commercial.
- **Solution appliquée** : Manifeste droits par asset : licence NC/inconnue bloque le rendu commercial (règle du mix), musique propre/synthétisée par défaut.
- **Preuve** : exports/cafe-lumiere/manifest.json (musique-nc bloquée) ; exports/capcut-cleanroom/QC-cleanroom.md ; THIRD_PARTY.md
- **Prochain pas exact** : Bibliothèque musicale 100 % propre (synthèse locale) ; aucun morceau tiers sans licence écrite au manifeste.

## P20 — Voix Edge : usage commercial non garanti

- **Statut** : limite_honnete · priorité 2
- **Cause réelle** : Edge TTS = service Microsoft non officiel, CGU grises en commercial massif.
- **Solution appliquée** : Manifeste : commercial BLOQUÉ tant que la voix Edge est utilisée ; usage personnel/test seulement, dit explicitement.
- **Preuve** : exports/cafe-lumiere/QC-cafe-lumiere.md (commercial bloqué, voix Edge) ; exports/all-skills/QC-all-skills.md
- **Prochain pas exact** : Voix de remplacement à licence claire (locale ou service payé sur décision de Nabil) avant toute vente.

## P21 — 0 utilisateur externe vérifié

- **Statut** : bloque_externe · priorité 2
- **Cause réelle** : Partages faits (GitHub/Facebook/groupes) mais aucun testeur externe confirmé à ce jour.
- **Solution appliquée** : Appel testeurs prêt, onboarding et suivi préparés en local ; rien de nouveau publié sans le oui de Nabil.
- **Preuve** : APPEL-20-TESTEURS.md ; onboarding/SUIVI-TESTEURS.csv ; README-TESTEURS.md
- **Prochain pas exact** : Sur oui de Nabil : relancer l'appel testeurs et compter les retours réels (cible : 1er utilisateur externe vérifié).

## P22 — Grok Build : limite gratuite atteinte

- **Statut** : bloque_externe · priorité 3
- **Cause réelle** : Quota gratuit Grok Build épuisé ; upgrade payant proposé, refusé/attente côté Nabil.
- **Solution appliquée** : Contournement gratuit : Antigravity utilisé à la place, aucun paiement.
- **Preuve** : GROK-BUILD-BRIEF.md ; ANTIGRAVITY-V2.md
- **Prochain pas exact** : Rester sur Antigravity/Flow gratuit ; ne payer Grok que sur ordre explicite de Nabil.

## P23 — Gemini : limite vidéo (quota/plan)

- **Statut** : bloque_externe · priorité 2
- **Cause réelle** : Génération vidéo Gemini limitée par le plan/quota du compte ; API gratuite = texte seulement.
- **Solution appliquée** : Cache-first : hit GO = coût génération 0 ; miss seulement vers la route gratuite rationnée, jamais d'achat.
- **Preuve** : GENERATION-AUTO.md ; GEMINI-REALISME.md ; PREUVE-HIT.md
- **Prochain pas exact** : Prioriser les miss à forte valeur quand le quota revient ; mesurer hit/miss réels.

## P24 — Flow : crédits insuffisants pour la vague complète

- **Statut** : bloque_externe · priorité 2
- **Cause réelle** : Vague clips complète ≈ 200 crédits, soldes quotidiens inférieurs ; achat de crédits interdit par Nabil.
- **Solution appliquée** : Pilotes seulement sur crédits existants, file d'attente jusqu'à réinitialisation, aucun achat.
- **Preuve** : GENERATION-AUTO.md ; PIPELINE-AUTO.md (jobs en file)
- **Prochain pas exact** : Lancer la vague par lots à chaque réinitialisation de crédits, QC GO clip par clip.

## P25 — Hajja / Si Brahim : fichiers non ingérés

- **Statut** : bloque_externe · priorité 2
- **Cause réelle** : Fiches personnages créées (Hajja Fatima au registre) mais fichiers sources non ingérés en GO dans le cache ; Si Brahim sans source locale.
- **Solution appliquée** : Fiches prêtes avec bornes dures, requires_cache_face : aucun visage fabriqué, aucune caption mensongère en attendant la source.
- **Preuve** : data/characters.json (hajja-fatima, requires_cache_face=true) ; PERSONNAGES-CACHE.md
- **Prochain pas exact** : Fournir/générer les clips sources Hajja et Si Brahim, QC GO, puis ingestion cache ; jusque-là statut NO-GO honnête.

## P26 — Kardouch : source 720p upscalée

- **Statut** : mitige · priorité 2
- **Cause réelle** : Source Kardouch en 720p : upscale vers 1080p/9:16 = netteté inférieure, risque de flou visible.
- **Solution appliquée** : Ingéré QC GO (7,625 s, sous-titres arabes alignés) hors entrées cache réalisme ; pas présenté comme source native HD.
- **Preuve** : data/characters.json (kardouch) ; PERSONNAGES-CACHE.md ; QC-VISUEL.md (seuil netteté laplacien)
- **Prochain pas exact** : Régénérer Kardouch en 1080p natif sur Flow quand crédits dispo, re-QC, remplacer l'entrée.

