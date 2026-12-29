# Principe ShadowX unifié — final (26 déc. 2026)

## En une phrase
ShadowX est un **cache partagé de références vérifiées + une base de
données qui raisonne** : toute vidéo (cache, externe analysée en
inverse, nouvelle demande) enrichit la base ; génération/modification
depuis la base sur GPU gratuit, QC preuve bloquant, chaque défaut =
règle auto-learn permanente. **Calculé une fois, réutilisé par tous,
jamais recopié, jamais monté en douce.**

## Les 8 piliers
1. **Cache partagé références** — clips GO = identité/décor/voix de
   référence ; partage anonymisé avec consentement ; droits stricts,
   inconnu = quarantaine, jamais de pixels copiés republiés.
2. **Analyse inverse** (`shadowx_reverse.py`) — vidéo externe mesurée :
   frames, scènes, caméra, lumière, palette, rythme, audio, dialogue
   vérifié → fiche + prompt **reconstruit**. Latent/seed/prompt
   original irrécupérables : jamais promis, jamais « décryptage ».
3. **Base de données** (`shadowx.db`, Memory Core) — entités, faits
   statués verified/approved/inferred/unknown/rejected, références,
   plans, historique, jobs `paid=0` imposé par la base.
4. **Raisonnement** (`shadowx_brain.py`) — comprend FR/AR/darija,
   choisit faits/références par score explicable, explique le plan,
   bloque les incohérences (remplacé encore présent, caption d'absent,
   dialogue sans locuteur, copie, montage appelé génération).
5. **Auto-learn** (`shadowx_learn.py`, 67 règles) — chaque rejet/défaut
   devient règle bloquante permanente : jamais le même défaut.
6. **Génération GPU gratuit** — Kaggle T4 Wan S2V/TI2V/Animate, Colab,
   Gemini pro solde existant. Local = cerveau/QC (aucun GPU local),
   quota gratuit jamais garanti, aucun achat.
7. **Modification utilisateur** — personnage / décor / dialogue / style
   depuis la base, dialogue verrouillé, sous-titres arabes exacts = voix.
8. **QC preuve + agents** — pHash anti-copie > 10, identité ≥ 0,55,
   logique ≥ 90, dialogue 100 %, mesure absente = NO-GO ; agents
   CLI/MCP/API (`shadowx_brain`), lecture/QC par défaut, rendu opt-in,
   partage jamais via agent, aucun outil de publication.

## Boucle complète
Demande ou vidéo externe → analyse inverse → base enrichie →
raisonnement (choix + plan + incohérences) → variante/génération
tracée `db_trace_id` → GPU gratuit → QC preuve → accepté = nouvelle
référence en base / rejeté = auto-learn + quarantaine → le cache
grandit, le prochain utilisateur profite du calcul déjà fait.

## Invariants bloquants
Montage/composite/copie ≠ génération · analyse inverse ≠ décryptage ·
caption jamais sur absent · personne remplacée absente · sous-titre
arabe exact = voix (التكشيطة / المدمة) · génération tracée ·
droits inconnus = quarantaine · aucun payant indispensable ·
mesure absente = NO-GO.

## État prouvé 26 déc. 2026
2 recettes analysées en base (famille égyptienne, Kardouch), 39 faits,
25 références, 67 règles auto-learn, job Kardouch salon tracé GO_PLAN,
plan incohérent NO-GO appris, doctor GO. Limites : identité assise non
prouvée avant clip GPU QC GO, vérification téléphone Kaggle par Nabil,
raisonnement = règles/scores explicables (pas LLM local).

## Architecture 7 couches (Instinct, 26 déc. 2026)
1 Dépôt/cache immuable SHA-256 · 2 Base SQLite · 3 Analyse inverse
6 passes · 4 Planificateur JSON strict · 5 Exécution Kaggle job
immuable hashé · 6 QC preuve PASS/FAIL · 7 Anti-défauts auto-learn.
Modifications : S2V, décor, personnage, mouvement, style.
5 règles durables R1-R5 dans `shadowx_architecture.py`. Aucun
compte/token/paiement sans Nabil, secrets jamais en chat ni en job.
