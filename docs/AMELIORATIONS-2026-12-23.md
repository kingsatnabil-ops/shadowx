# Améliorations 2026-12-23 — routage, tags durs, journal des trous

Bug réel corrigé : le gestionnaire exigeait marque + prix avant tout scoring,
donc une demande nature/musique partait en `needs_info` e-commerce sans
jamais consulter le cache ; de plus les clips nature ingérés n'avaient ni
keywords ni titre descriptif, donc invisibles au scoring.

Correctifs :
1. Routage par intention (musique_nature / enfants / methode / ecommerce /
   autre) ; marque/prix seulement en e-commerce ; chercher avant de questionner.
2. Tags durs par clip (scene / moment / personnes / mood / role_audio) écrits
   dans l'index ; « sans personnage » et moment demandé = filtres durs ;
   ingestion enrichie automatiquement (tags + keywords dérivés).
3. Journal des miss (`data/misses.jsonl`) + rapport `gaps` : les trous
   fréquents deviennent les prochains templates.

Mesures (cache local auteur, 90 templates / 85 clips) : banc 40 demandes
40/40 bon bucket, 0 nature demandant marque/prix, p95 10,8 ms,
Precision@5 0,839, hit cache 0,08 s, vidéo démo 15 s assemblée en 70,8 s
CPU, 0 GPU. Tests 27/27.

Limites : lexical, pas de LLM ni d'embeddings ; réutilisation limitée au
contenu du cache ; aucun utilisateur externe mesuré à ce jour.
