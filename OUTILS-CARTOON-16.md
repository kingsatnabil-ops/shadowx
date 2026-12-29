# ShadowX — 16 outils cartoon 2D/2.5D (28 déc. 2026)

Ajoutés sur ordre de Nabil après le Reel Facebook de Mohsin Muntazir
« 2D & 2.5D Cartoon Tools ». Chaque dépôt vérifié via l'API GitHub le
28 déc. 2026 (existence, étoiles, licence, dernier push) — le Reel
annonçait 577 246 étoiles cumulées, le total mesuré est dans
`python3 shadowx_outils_cartoon.py doctor`.

## Catalogue (module `shadowx_outils_cartoon.py`)

- **Cartoons (skills agents)** : Stickman Director (MIT, 15 178★),
  Explainer Video (licence inconnue, 81★), Animation Styles
  (MIT, 121★), Character Skills (MIT, 208★).
- **2D** : anime.js (MIT), Two.js (MIT), Konva (licence à vérifier),
  GSAP (licence personnalisée GreenSock).
- **2.5D** : Zdog (dormant depuis 2023, licence à vérifier),
  Three.js (MIT — vraie 3D, pas 2.5D), Lottie (MIT),
  Motion Canvas (MIT).
- **Physics & Loop** : Matter.js (MIT), p5.js (LGPL-2.1),
  Remotion (licence personnalisée, payant entreprises),
  HyperFrames (Apache-2.0).

## Règles d'usage ShadowX

1. Catalogue de référence : aucun code tiers copié ni exécuté à
   l'ajout. Avant usage réel : relire licence, auditer, tester isolé.
2. Droits : `libre` (MIT/Apache) utilisable après audit ;
   `copyleft` (p5.js LGPL) obligations si redistribution ;
   `a-verifier` (Explainer Video, Konva, GSAP, Zdog, Remotion) =
   bloqué pour copie commerciale tant que la licence n'est pas lue
   et compatible — inconnu = bloqué, comme le reste de ShadowX.
3. Le moteur local `shadowx_new_video` reste la voie par défaut
   (0 €, CPU, QC mesuré) ; ces outils sont des options à tester
   un par un, jamais branchés en aveugle.
4. Routage : `python3 shadowx_outils_cartoon.py plan "stickman
   explainer"` / `plan "physique rebond"` / `list 2.5d`.
5. Branché dans `shadowx_v5.py status` (`outils_cartoon`) et en
   skills agents (5 skills `cartoon-*`, source muse).
6. Rien publié, rien payé. Déploiement VPS/GitHub sur feu vert.
