# Cohérence personnage : bible identité verrouillée

- name: coherence-personnage-bible
- category: personnage
- source: muse-lot1-analyse
- version: 1
- status: active
- updated: 2026-12-28T19:04:42+00:00
- tags: personnage, coherence, identite, bible, lot1

Garder le même visage, la même tenue et les mêmes marqueurs d'un plan à l'autre, surtout pour les personnages bloqués sans visage cache propre.

Quand l'utiliser : dès qu'un personnage revient dans plusieurs plans ou clips, avant toute génération L3, et pour débloquer un personnage requires_cache_face (qardoucha, hajja-fatima, yassine-souk) : jamais servi ni nommé en caption avant visage GO propre.
Procédure :
1. Bible identité écrite : âge apparent, morphologie, coiffure, tenue exacte, accessoires, et 3 marqueurs asymétriques stables (grain de beauté côté, cicatrice, boucle d'oreille unique) — ce sont eux qui prouvent l'identité, pas le visage générique.
2. Portrait de référence verrouillé + jeu de références par plan (face, 3/4, profil, plan large) ; le prompt de chaque plan cite la bible mot pour mot, jamais une paraphrase qui dérive.
3. Turnaround de contrôle avant série : générer face/profil/dos, vérifier marqueurs présents et du même côté ; un marqueur qui change de côté = régénérer, pas corriger au montage.
4. Un seul changement à la fois entre variantes (décor OU tenue OU action) pour isoler la cause d'une dérive.
QC bloquante : identité mesurée ArcFace cosine ≥ 0,55, écart-type < 0,05, sur au moins 20 frames ; inconnu ou non mesuré = bloqué. Pour un animal/personnage non humain, ArcFace ne s'applique pas : contrôle visuel frame par frame des marqueurs + verdict humain.
Connaissance réécrite pour ShadowX le 28 déc. 2026 d'après AUTRES-SKILLS-ANALYSE.md (sources types MIT citées là : klakix-ai/ai-video-skills, iamaanahmad/agents-video-editing-skills, catalogue AAS) ; aucun code tiers copié ni exécuté.
