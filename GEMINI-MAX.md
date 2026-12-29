# Gemini au maximum — pour que la prochaine fois, le cache serve

- `shadowx_gemini_max.py plan` : jobs L3 en attente classés par valeur
  de réutilisation (personnage/voix/décor/action/prop/moment) — le
  quota Gemini gratuit va d'abord aux clips multi-axes.
- `harvest <clip> <prompt>` : keyframes + audio + atomes de dialogue +
  éléments + variantes L1/L2, quarantaine `pending_qc`, feed cache v5.
- `next "<prompt>"` : L1/L2 = cache, 0 quota ; L3 seulement si le
  cache ne couvre pas, puis harvest obligatoire.
- `coverage` : axes déjà récoltés.
Garde-fous : jamais servable avant QC GO, doublon refusé, lip-sync
mesuré si bouche visible, montage != génération, 0 €, rien publié.

## v2 (28 déc. 2026) — encore plus par quota
- `gaps` : couverture du catalogue cible (19,2 % au départ) et axes manquants.
- `combo` : prompts prêts à coller, scènes cohérentes, classés par axes manquants couverts (jusqu'à 6 axes par clip : personnage+voix darija+décor+action+prop+moment), dialogue exact, logique de scène, aucun logo/texte. Session prête : `exports/gemini-max/session-combo.json`.
- `quota` / `quota_use` : registre du quota gratuit du jour, refus quand épuisé (cache seulement, jamais d'achat sans ordre).
- `scan-inbox` : tout MP4 déposé dans `inbox/` est récolté automatiquement avec le prompt de son job, quarantaine QC.
