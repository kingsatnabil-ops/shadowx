# ShadowX — routeur photoréaliste honnête (29 déc. 2026)

Module : `shadowx_route_photorealiste.py` (nouveau, aucun module
existant modifié). Tests : `tests/test_shadowx_route_photorealiste.py`.

## Le problème, dit franchement

Une vidéo nature photoréaliste (ex. sous-marine) demandée via
Claude/ShadowX est **impossible en autonome immédiat** : ShadowX
tourne sur CPU sans GPU, 0 €. Aucun agent ne doit inventer une
solution : ce routeur classe les routes gratuites réelles, avec
délai honnête, qualité attendue et bloqueur exact pour chacune.

## Les 5 routes (toutes 0 €)

| # | Route | Délai honnête | Qualité | Bloqueur exact |
|---|-------|---------------|---------|----------------|
| 1 | Cache L0 (clip réel) / L1 (recomposition) si hit | immédiat | déjà en cache | aucun hit servable le plus souvent (un template « prompt prêt » n'est pas un clip) |
| 2 | Image locale DreamShaper LCM animée (parallaxe/caméra) | ~9 min/image 640×384 CPU + animation | **image animée stylisée, pas un clip natif** ; les sujets ne bougent pas d'eux-mêmes | aucun si l'outil local est installé |
| 3 | Kaggle Wan2.2 TI2V-5B en batch | ~2 min 44 s de GPU par 2 s en 480p (mesuré par Instinct), segments ~5 s muets, quota 30 h/sem., 1er run = validation | photoréaliste 480p possible ; **visage faux si description humaine non explicite** | **jeton Kaggle absent** : Nabil le dépose via la voie sécurisée dans `~/.kaggle/access_token`, jamais en chat |
| 4 | Gemini/Flow, brief prêt à coller + ingest QC | dès le retour du quota, ~1–3 min/clip | meilleur photoréalisme gratuit (720p, mouvement natif) | **quota vidéo Gemini Pro atteint jusqu'à 23:00 le 28 déc. 2026** (à revérifier) ; génération par Nabil dans son compte |
| 5 | Pictural local immédiat (moteur v7) | immédiat | pictural assumé, **explicitement non photoréaliste** | aucun |

## Anti-visage-faux (route 3 et 4)

Le test Kaggle d'Instinct a produit un visage faux. Correctif
intégré au prompt corrigé : si un humain est demandé, âge +
ethnie/teint + vêtements doivent être explicites ; sinon le prompt
porte des champs `[AGE to fill]`, `[ETHNICITY / SKIN TONE to fill]`,
`[CLOTHING to fill]`, la route est marquée bloquée-incomplète, et le
négatif inclut `wrong face, face morphing, identity change…`.
Le routeur n'invente ni âge ni ethnie à la place de Nabil.
Sans humain demandé : négatif `people, diver, standing man…`.

## Usage

```bash
python3 shadowx_route_photorealiste.py plan "vidéo nature photoréaliste sous-marine, tortue, poissons, coraux" --duration 10
python3 shadowx_route_photorealiste.py plan "…" --duration 10 --format 9:16 --json
python3 shadowx_route_photorealiste.py brief "…" --duration 10 --out exports/route-photorealiste
```

Brief sous-marin généré : `exports/route-photorealiste/brief-sous-marin.json`
et `.md` (prompt EN photoréaliste, négatif, QC frames : tortue /
poissons / coraux présents, pas d'humain debout, pas de logo/texte,
quarantaine + verdict humain avant entrée cache).

## Limites

- Le routeur **planifie**, il ne génère aucun clip photoréaliste.
- Le hit cache exige un statut servable (`mp4_reel_*` = L0,
  `variant_cache` = L1) et ≥ 2 mots-clés communs ; sinon `no_hit`.
- L'existence du jeton Kaggle est testée par présence/taille du
  fichier seulement, jamais par lecture du contenu.
- Délais Kaggle extrapolés de la mesure Instinct (2 s = 2 min 44 s
  GPU) : estimation, pas une promesse ; file d'attente en plus.
- Aucun achat, aucun navigateur, aucun déploiement.
