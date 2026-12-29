# ShadowX — CacheX

**Calculé une fois, vérifié, réutilisé par tous. Gratuitement.**

ShadowX est un cache vidéo partagé gratuit et un orchestrateur pour agents IA.
Il ne crée pas de puissance GPU et ne prétend pas être un modèle vidéo
photoréaliste. Sa force : décider **avant** de générer, réutiliser ce qui a
déjà été calculé et vérifié, extraire et modifier d'anciens clips, contrôler
qualité, droits et consentement, puis apprendre de chaque génération.
Plus les utilisateurs s'en servent, plus le cache commun grandit, et moins
il faut régénérer les mêmes plans.

## Comment ça marche

1. **Décris ta vidéo** — en français, anglais ou arabe, à ton agent
   (ChatGPT, Claude…) ou en ligne de commande.
2. **CacheX décide avant de calculer** :
   - **L0** réutiliser un clip vérifié du cache ;
   - **L1** adapter une recette connue ;
   - **L2** modifier un ancien clip (extraction d'atomes : segments,
     images clés, son exact, recette) ;
   - **L3** générer de nouvelles images via une route gratuite
     (Gemini/Flow, Wan sur Kaggle), puis ingestion + QC avant cache.
3. **Aucun feu vert sans preuve** — QC défauts visuels et logique,
   droits et consentement obligatoires, inconnu = bloqué.
   Montage et recomposition sont étiquetés comme tels, jamais vendus
   comme une régénération.
4. **Télécharge ton MP4** — formats 16:9, 9:16, 1:1, 4:5.

## Ce qui est inclus

- Moteur local CPU étiqueté honnêtement (motion design / pictural,
  image locale animée) : aucune fausse promesse photoréaliste.
- Documentaire autonome multi-chapitres, narration locale, sous-titres
  exacts, nouvelles images à chaque chapitre.
- Raisonnement logique (un véhicule en mouvement implique un pilote,
  des mains au volant, une ceinture…) et auto-apprentissage à chaque
  génération.
- Bibliothèque de skills pour agents (`data/agent-skills/`), serveur
  MCP/REST pour brancher ChatGPT, Claude et d'autres agents.
- Partage commun anonymisé : consentement + droits + QC obligatoires,
  aucun pixel client, révocation possible. Privé par défaut.

## Démarrage rapide

Prérequis : Python 3, ffmpeg/ffprobe. Dépendance Python : Pillow.

```bash
pip install -r requirements.txt
python3 shadowx.py list
python3 shadowx.py stats
```

## Limites honnêtes

- Le rendu local CPU est stylisé, pas photoréaliste. Le photoréaliste
  passe par les routes gratuites L3 (Gemini/Flow, Kaggle/Wan), puis
  ingestion et QC.
- Aucun GPU n'est fourni ; ShadowX évite les calculs répétés, il ne
  les remplace pas par magie.
- Les droits d'un clip ne sont jamais inventés : sans attestation,
  l'asset reste en quarantaine et n'est pas partageable.

## Licence

Code : MIT (voir `LICENSE`). Les structures de la bibliothèque commune
sont sous licence `shadowx-common-v1`. Attributions tierces :
`THIRD_PARTY.md` quand présent, licences dans `vendor/` et `assets/`.
