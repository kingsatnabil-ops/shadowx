# CacheX : cycle complet réutilisation

- name: cachex-cycle-complet
- category: technique
- source: muse
- version: 1
- status: active
- updated: 2026-12-29T00:47:51+00:00
- tags: cachex, cache, reutilisation, qc, droits, consentement

Avant tout calcul, décider L0-L3 via CacheX ; après génération, enregistrer QC+droits+consentement pour que le prochain réutilise sans régénérer.

Quand l'utiliser : avant toute création vidéo ShadowX et après chaque génération/réutilisation.
Procédure : 1) shadowx_cachex action=plan avec la demande exacte (photoreal/force_new si demandé) ; hit servable L0/L1 = réutiliser, 0 génération, puis action=record reuse. 2) Recette connue = génération guidée, la recette n'est pas un clip. 3) Miss = routes gratuites ordonnées du plan, bloqueur exact respecté, jamais de payant. 4) Après génération : action=register avec prompt, éléments, QC verdict mesuré, droits attestés ou unknown, consentement partage explicite seulement. 5) Feedback humain : action=feedback, NO-GO = quarantaine + leçon.
QC bloquant : pending/quarantaine jamais servis ; GO sans droits = pending_rights ; partage commun seulement QC GO + droits OK + consentement ; montage/recomposition étiquetés L1/L2, jamais génération ; force_new = nouvelles images, cache en alternative seulement.
Limites : CacheX ne fabrique aucun pixel photoréaliste ; Gemini/Flow/Kaggle/local selon route ; partage/révocation jamais via agent.

## Exemples
- plan sous-marin avant génération
- register clip Gemini après QC
