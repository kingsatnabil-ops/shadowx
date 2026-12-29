# ShadowX — raisonnement logique maximum (28 déc. 2026)

Demande de Nabil : « Et raisonnement logique maximum ». Module :
`shadowx_raisonnement.py`. Branché en gate pré-rendu dans
`shadowx_documentaire_autonome.build()` (NO-GO = aucun pixel
fabriqué) et dans la porte unique
`shadowx_defect_solutions.evaluate()` dès qu'un plan déclare
`chapters`, `scene_facts` ou `era`.

## Ce que ShadowX raisonne maintenant

1. **Implications (chaînage avant, 21 règles)** — chaque fait
   déclenche ses exigences, en cascade : véhicule en mouvement →
   pilote → mains sur les commandes ; intérieur → ceinture ;
   bateau à voile → eau + équipage ; feu → fumée + lumière chaude ;
   pluie → nuages + sol mouillé ; neige → vêtements chauds ;
   nuit intérieure éclairée → source de lumière visible ;
   lecture → livre + lumière ; charge lourde → mains occupées +
   posture d'effort ; sous l'eau → respiration ; espace →
   combinaison ; chantier → ouvriers. Les exigences non déclarées
   deviennent des **ajouts de prompt automatiques** ; déclarées
   absentes et bloquantes = refus.
2. **Contradictions bloquantes (13)** — plein jour + étoiles,
   nuit + soleil haut, pluie à l'intérieur, feu sous l'eau, feu
   ouvert / respiration sans casque dans l'espace, « une seule
   personne » + foule, mains occupées + objet en plus, lieu vide
   avec gens, véhicule sans pilote (défaut Vol.14), enfant au
   volant, mort qui parle, invisible avec reflet.
3. **Anachronismes** — époque ancienne déclarée : voiture,
   téléphone, plastique, néon, grue, béton, lunettes de soleil,
   fermeture éclair, montre, ordinateur, avion, moteur,
   électricité, ampoule, asphalte = refus avec correction.
4. **Chaîne causale entre chapitres (14 chaînes)** — effet sans
   cause = refus : bloc posé avant d'être taillé/transporté,
   bloc sur rampe sans rampe construite, récolte avant crue et
   semailles, retour avant départ, atterrissage avant décollage,
   repas servi avant cuisson, pot fini avant argile centrée,
   sommet avant ascension, descente sans sommet.
5. **État du monde suivi** — heure qui recule sans marqueur
   (lendemain/flashback) = refus ; progression qui recule
   (pyramide qui rétrécit, altitude qui baisse avant le sommet)
   = refus ; chapitre sans changement d'état = avertissement
   remplissage/répétition ; récit sans but/action/conséquence =
   avertissement.
6. **Score de cohérence 0–100 + plan de réparation ordonné**
   (corrections bloquantes d'abord).

## Preuves (28 déc. 2026, exécuté en direct)

- `python3 shadowx_raisonnement.py` : ok, bon plan Égypte
  100/100 GO, mauvais plan 0/100 NO-GO avec 5 codes
  (anachronisme, contradiction, effet_sans_cause,
  heure_qui_recule, progression_qui_recule).
- Les 5 sujets documentaire (Égypte, océan, espace, montagne,
  Maroc) : GO 100/100 chacun, déclarations logiques par chapitre
  dans `STORY_DECLARATIONS`.
- Tests `tests/test_shadowx_raisonnement.py` : 8/8.
  `test_shadowx_qc_logique_pro.py` 10/10 et
  `test_shadowx_defect_solutions.py` 10/10 inchangés verts.
- Porte unique prouvée : bon plan GO ; même plan + chapitre
  « bloc posé sans cause » = NO-GO
  `raisonnement_effet_sans_cause`.

## Limites honnêtes

Le raisonnement juge la scène **déclarée** (faits, texte,
chapitres) avant rendu ; il ne voit pas encore les pixels d'un
clip externe — les frames QC relues restent la preuve finale.
Étendre les règles = ajouter une ligne dans `IMPLICATIONS`,
`CONTRADICTIONS` ou `CAUSAL`, jamais contourner le gate.
