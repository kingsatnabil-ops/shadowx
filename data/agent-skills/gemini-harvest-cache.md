# Récolter chaque clip Gemini pour le cache

- name: gemini-harvest-cache
- category: technique
- source: muse
- version: 1
- status: active
- updated: 2026-12-28T03:24:12+00:00
- tags: gemini, cache, harvest

Chaque génération Gemini/Flow (quota rare) est récoltée en éléments réutilisables pour que la prochaine fois le cache serve en L1/L2 sans quota.

Quand l'utiliser : avant toute génération Gemini/Flow et dès qu'un clip L3 arrive. Procédure : 1) plan_session classe les jobs en attente par valeur de réutilisation (personnage+voix+décor+action+prop+moment), dépenser le quota d'abord sur les clips multi-axes ; 2) après génération, harvest(clip, prompt, dialogue) extrait keyframes, audio, atomes de dialogue, éléments de scène, variantes L1/L2 pré-calculées, en quarantaine pending_qc ; 3) avant tout nouveau prompt, next_time(prompt) décide L1/L2 cache 0 quota ou L3 justifié. QC : jamais servable avant verdict GO, doublon SHA-256 refusé, bouche visible + nouvelle blague sans lip-sync mesuré = NO-GO, montage étiqueté montage jamais génération. Limites : la récolte ne crée aucun pixel photoréaliste ; nouveau visage reste L3 puis harvest.
