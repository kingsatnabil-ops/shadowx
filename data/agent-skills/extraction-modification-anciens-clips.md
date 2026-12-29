# Extraire les anciens clips puis modifier selon le besoin

- name: extraction-modification-anciens-clips
- category: technique
- source: muse
- version: 1
- status: active
- updated: 2026-12-29T00:57:25+00:00
- tags: cachex, extraction, modification, anciens-clips, l1-l2-l3

Avant de générer, décomposer un ancien clip en atomes réutilisables puis modifier au niveau honnête L1/L2 local ou brief L3 sémantique, avec droits hérités et QC mesuré.

Quand l'utiliser : dès qu'un ancien clip généré peut servir au besoin, avant toute nouvelle génération Gemini/Flow/Kaggle. Procédure : 1) shadowx_cachex action=plan pour la décision extract_modify et les candidats ; 2) action=extract avec path confiné, consent=true, rights_status/rights_basis honnêtes pour obtenir segments, images clés, audio, recette et atomes CacheX pending ; 3) action=plan_modify pour classer le besoin ; 4) action=modify avec need et options exactes. Règles QC : L1/L2 local seulement pour segment, ordre, format fond flouté, vitesse, étalonnage, titre/sous-titre exact fourni, audio, upscale, toujours étiqueté montage/recomposition, jamais génération ; nouveau personnage, visage, décor, action, style photoréaliste ou réplique parlée = brief L3 avec images clés en références, aucun faux rendu local ; droits hérités de la source, inconnu = pending jamais servi ni partageable ; sous-titres mot pour mot ; première frame non noire ; loudness et pHash vs source mesurés ; bouche visible plus nouvelle réplique sans lip-sync mesuré = NO-GO ; verdict humain avant servable. Limites : extraire ne crée pas de droits et ne récupère ni latent ni seed ni prompt original.

## Exemples
- extraire l'ancien clip tortue puis format vertical chaud sous-titre exact
