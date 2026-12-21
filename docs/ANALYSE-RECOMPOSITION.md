# ShadowX — analyse vidéo prête -> recomposition sans GPU

Quelqu'un présente une vidéo déjà prête : ShadowX l'analyse
(structure, segments/coupes adaptatives, rythme, textes sous-titres
ou fournis agent/humain — jamais inventés, couleurs, loudness),
stocke la structure au fichier mère (clé canonique, data/analyses/),
droits en quarantaine (inconnu = bloqué, export refusé avant revue),
puis reproduit/personnalise par recomposition ffmpeg CPU : segments
recadrés 9:16 / 1:1 / 16:9, marque/texte/prix réincrustés, GPU 0.
Multi-agents/sources/formats : même cache, hit journalisé et pondéré.
Génération seulement si miss réel, route gratuite rationnée.

Démo vérifiée 21 déc. 2026 : spot bijoux 20,4 s -> coupes 5/10/15 s,
4 segments hook/demo/demo/cta, quarantaine bloque export, revue
humaine propre approuve, recompositions 9:16 et 1:1 de 20,4 s.
Limites : pas d'OCR installé (textes embarqués ou fournis), masters
avec texte incrusté = doublons visuels possibles, hit réel à mesurer
10-14 jours, rien publié.
