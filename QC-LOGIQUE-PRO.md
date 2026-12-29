# ShadowX — QC logique + montage pro automatique

27 décembre 2026, sur ordre de Nabil (« Réglé tout çà
automatiquement / Pour shadowx ») après le défaut Vol.14 :
voitures sans pilote publiées, montage jugé « pas au point »,
modèle fourni (conduite + gens, renouvellement ~chaque minute).

## Ce qui est automatisé

Module `shadowx_qc_logique_pro.py`, branché dans la porte unique
`shadowx_defect_solutions.evaluate()` : tout plan évalué par
ShadowX passe ces règles, sans étape manuelle. État exposé dans
`shadowx_v5.py status` (`qc_logique_pro`).

### Logique de scène — chaque clip du lot, jamais un échantillon
- Véhicule en mouvement ⇒ pilote visible + mains sur le volant
  (+ ceinture si intérieur visible). Non déclaré = refus.
  Exception seulement si le brief demande explicitement un plan
  vide (`empty_vehicle_ok`).
- Lieu peuplé au brief (plage, nature, mer…) ⇒ gens visibles.
- Logo de marque / plaque lisible ⇒ refus.
- Mains/visage/anatomie déformés ⇒ refus.
- Livraison finale ⇒ frames QC relues pour chaque clip.

### Montage pro — assemblage déclaré
- Renouvellement ≤ 65 s, ≥ 3 plans distincts, plan dominant
  ≤ 40 % (pas de boucle identique longue).
- Transitions propres, coupes calées sur la musique, titres en
  zone sûre.
- Shorts/Reels : aucun fondu d'ouverture, 1re frame lumineuse
  prouvée, loudness -14 LUFS ±1, true peak ≤ -1 dBTP.

### Actions automatiques
Chaque défaut produit une action gratuite : `regenerate_clip`
(prompt correctif prêt, L3 Flow/Gemini, `paid=false`, ingestion
QC avant cache), recadrage, remontage, ou remesure. CLI :
`python3 shadowx_qc_logique_pro.py plan.json` (exit 2 si NO-GO).

## Limites honnêtes
- Le QC juge les preuves déclarées/mesurées du plan (frames
  relues, pilote visible…) : il ne « voit » pas encore les pixels
  tout seul. Mesure absente = refus, donc rien ne passe sans
  preuve — mais la preuve reste à produire (planches QC).
- QC GO ≠ « pro » : le verdict final reste à Nabil.
- Rien généré, rien publié, 0 €. Publication des ajouts locaux
  seulement sur oui explicite.
