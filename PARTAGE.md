# ShadowX — chaque utilisateur profite des essais des autres (21 déc. 2026)

Idée Nabil : « l'utilisateur peut profiter aussi des essais des autres ».
Bibliothèque commune CacheX : un template/variante créé par A devient
réutilisable par B, C, D… sans régénérer (**coût GPU 0**), et ShadowX
grandit pour tout le monde à chaque utilisation consentie.

## Règles (implémentées dans `shadowx_share.py`)
1. **Privé par défaut** : rien n'entre dans la bibliothèque commune sans
   consentement explicite du créateur (`--consent`). Testé : partage sans
   consentement = refusé.
2. **Droits** : attestation obligatoire (`--rights-attested`) — le créateur
   détient les droits photo/musique/stock ou une licence autorisant la
   réutilisation dans ShadowX. Sans attestation = refusé.
3. **Anonymisé** : la vue commune (`data/common-library.json`) ne contient
   ni marque, ni prix, ni photo, ni logo, ni téléphone/e-mail/URL.
   Contributeur = pseudonyme hashé `u-<8 hex>`, jamais l'identifiant brut.
   Un contrôle anti-fuite refuse le partage si un champ privé subsiste
   (bug réel corrigé le 21 déc. : marque présente dans un prompt de base,
   nettoyage durci, bibliothèque régénérée, 0 fuite revérifiée).
4. **Structure, pas produit** : une variante porte marque/prix incrustés
   dans le MP4, donc on partage la structure (template parent, prompt
   nettoyé, format, couleur, emplacements logo/texte/prix) ; le
   réutilisateur réincruste SA marque, SON prix, SA photo sur le master
   parent. Jamais le produit d'un client présenté comme celui d'un autre.
   Seul un master propre (`--clean-master`) partage aussi son clip.
5. **Licence `shadowx-common-v1`** : réutilisation dans ShadowX pour ses
   propres vidéos commerciales ; revente/redistribution du template brut
   interdite ; révocation par le contributeur à tout moment
   (`revoke-share`, lui seul — testé : révocation par un autre = refusée),
   valable pour les réutilisations futures, exports déjà livrés inchangés.
6. **Export du réutilisateur privé par défaut** : il entre au cache
   (croissance) mais n'est partagé que s'il consent à son tour. La boucle
   grandit donc uniquement avec des consentements en chaîne.

## Fichiers
- `data/common-library.json` — bibliothèque commune anonymisée (partageable)
- `data/share-consents.json` — registre privé local (hashs, consentements,
  révocations), jamais exposé
- `data/share-events.jsonl` — journal anonymisé (pseudonymes seulement)
- Stats : entrées communes, contributeurs, réutilisations, générations
  économisées, top partagés (`python3 shadowx.py share-stats`)

## État au 21 déc. 2026
- 29 templates de base ShadowX semés en structure anonymisée
  (variantes clients exclues : privées par défaut).
- **Démo A→B vérifiée** : A crée une variante collier tennis
  (`exports/partage-demo-a.mp4`), la partage avec consentement +
  attestation droits → entrée commune `structure_only`, contributeur
  `u-a49b905f` ; B la réutilise avec sa propre marque/prix/photo →
  `exports/partage-demo-b.mp4`, 1080×1920, 6,87 s, ffprobe OK,
  **coût GPU 0**, aucune génération.
- Compteurs après démo : **30 entrées communes, 2 contributeurs,
  1 réutilisation, 1 génération économisée**. Grep de contrôle sur la
  bibliothèque commune + journal : aucune marque, aucun prix, aucun
  identifiant utilisateur.

## Commandes
```bash
python3 shadowx.py share <template_id> --user <id> --consent --rights-attested
python3 shadowx.py list-common "bijou tennis"
python3 shadowx.py reuse-shared <shared_id> --user <id> --brand "Ma Boutique" \
    --title "Collier tennis" --price "34,99 €" --photo ma-photo.webp
python3 shadowx.py revoke-share <shared_id> --user <id>
python3 shadowx.py share-stats
```

## Limites honnêtes
- Local seulement : pas de comptes en ligne, pas de synchronisation
  multi-utilisateurs réelle, pas de paiement. La bibliothèque commune est
  un fichier anonymisé prêt à publier le jour du lancement, après revue
  des droits musique/stock des templates de base.
- La qualité partagée = celle des masters : chantier n°1 avant vente =
  masters propres sans texte incrusté (avis Build).
- L'attestation de droits est déclarative en local ; en ligne, il faudra
  CGU + modération + retrait sur signalement.
