# Étalonnage couleur cohérent entre clips

- name: etalonnage-couleur-coherent
- category: montage
- source: muse-lot1-analyse
- version: 1
- status: active
- updated: 2026-12-28T19:04:42+00:00
- tags: couleur, etalonnage, lut, continuite, lot1

Corriger puis harmoniser la couleur de clips de sources différentes : peau naturelle, pas de voile, continuité d'un plan à l'autre.

Quand l'utiliser : montage mêlant clips Gemini/Flow/cache/local, image voilée ou délavée, teintes qui sautent d'un plan à l'autre.
Procédure, dans l'ordre : 1) correction technique par clip (exposition, balance des blancs, noirs/blancs) avant tout look ; 2) harmonisation sur un clip de référence du montage (peau et gris neutres alignés) ; 3) look/LUT léger seulement ensuite, jamais pour masquer un défaut de génération. Travail en RGB pour les mélanges type bloom/screen (en YUV la chroma se corrompt) ; teintes d'ombres légères pour ne pas manger les rouges sombres.
Mesures : luminosité moyenne, saturation et contraste par clip comparés avant/après ; un écart visible entre plans voisins = reprendre l'harmonisation, pas ajouter un effet.
QC : frames côte à côte des plans voisins relues, peau naturelle (ni orange ni grise), première frame lumineuse, aucun voile résiduel présenté comme style.
Connaissance réécrite pour ShadowX le 28 déc. 2026 d'après AUTRES-SKILLS-ANALYSE.md (sources types MIT citées là : klakix-ai/ai-video-skills, iamaanahmad/agents-video-editing-skills, catalogue AAS) ; aucun code tiers copié ni exécuté.
