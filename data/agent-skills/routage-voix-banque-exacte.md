# Router une parole vers la banque voix exacte

- name: routage-voix-banque-exacte
- category: voix
- source: muse-volet-c
- version: 1
- status: active
- updated: 2026-12-28T21:33:52+00:00
- tags: voix, banque, gemini, routage, lipsync

Choisir le segment voix Gemini exact d'un personnage, ou refuser proprement si la réplique n'existe pas encore en banque.

Quand l'utiliser : toute demande de réplique parlée pour un personnage ShadowX, avant montage ou génération.
Procédure :
1. Appeler shadowx_personnages_voix.route_voice(personnage, texte exact ou rôle) ; ne jamais deviner une réplique.
2. Segment trouvé : le poser seulement sur son plan source ou une réaction/objet/dos sans bouche qui parle ; sous-titre = texte exact du segment, caractère pour caractère.
3. Réplique absente : choisir une réplique exacte disponible listée par le routeur, ou génération L3 gratuite puis entrée banque après QC GO. Jamais de TTS, jamais de clone, jamais de pitch/tempo sur un segment banque (exact = inchangé).
4. Personnage sans segment banque : audio d'origine du clip cache GO tel quel, ou L3 gratuit ; le champ voix TTS historique ne sert jamais sur une bouche parlante.
QC bloquante : qc_plan() doit rendre GO 0 critique ; bouche étrangère, sous-titre non exact, TTS/clone ou voix modifiée = NO-GO.
Connaissance réécrite pour ShadowX le 28 déc. 2026 (volet C) d'après VOIX-GEMINI-BANQUE.md et la règle bouche permanente du 26 déc. ; aucun code tiers copié ni exécuté.
