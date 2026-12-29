# Problèmes ChatGPT × ShadowX — 29 déc. 2026, corrigés

## Incidents
1. Prompt voiture/plages demandé : ChatGPT a écrit un prompt et
   généré sa propre image, sans appeler ShadowX.
2. « Génère avec ShadowX » : image native ChatGPT à nouveau.
3. Vidéo ShadowX demandée : MP4 local 3 s déclaré « non
   conforme », non joint, bascule Gemini/Flow proposée alors que
   l'utilisateur avait dit ChatGPT + ShadowX seulement.

## Causes racines (côté ShadowX)
- Instructions MCP contradictoires : « PREMIÈRE action =
  shadowx_new_video » mais aussi « consulte shadowx_skills avant
  de créer » et « CacheX plan avant de générer » : détours qui
  remplacent la création.
- Aucune interdiction explicite de l'image native ni de la
  réponse prompt à copier-coller.
- Parseur : « plages » (pluriel) et « supercar » non reconnus ;
  le mot « ShadowX » déclenchait promo et écrasait la scène
  explicite (supercar plage -> ville/salut/nuit).
- Durée par défaut incohérente : generate 3 s, new_video 6 s.

## Correctifs
- INSTRUCTIONS MCP : aucun détour avant création (doctor,
  skills, CacheX, pipeline, brief, prompt) ; vidéo != image,
  image native et prompt de substitution interdits ; pas de
  proposition Gemini/Flow quand ShadowX est demandé ;
  photoréaliste indisponible != échec : le MP4 local étiqueté
  EST la vidéo, download_url toujours donné.
- Parseur : pluriels, supercar/cabriolet/conduire ; promo ne
  s'applique qu'sans scène explicite ; voiture+plage = route
  côtière, conduite, coucher de soleil, titre SHADOWX conservé.
- Durée par défaut 6 s partout (generate aligné sur new_video).
- agent_instruction des résultats : même règle dans la réponse
  de l'outil, pas seulement les instructions du serveur.
- Tests : tests/test_shadowx_chatgpt_problemes.py.

## Limite honnête
ChatGPT reste un modèle : les instructions serveur + descriptions
d'outils + agent_instruction rendent le contournement contraire
aux consignes explicites, mais aucun serveur MCP ne peut forcer
physiquement l'appel. Si ChatGPT contourne encore, le signaler
avec la conversation : ce sera un non-respect, pas un manque
d'instruction. Le photoréaliste reste L3 (Gemini/Flow/Kaggle) ;
le local est étiqueté, jamais vendu photoréaliste.

## Suite 29 déc. soir — paramètres scène/format (test ChatGPT)
Test réel : MP4 6 s généré, mais `location=route` au lieu de
plage, vertical 9:16 demandé et 16:9 livré, PermissionError
doctor signalée.
Causes : aucun champ format dans les outils, moteur figé
1280x720 ; voiture+plage forcée en location=route ; sonde doctor
à nom fixe (collision en appels concurrents).
Correctifs : champ `format` (16:9/9:16/1:1/4:5) dans
shadowx_new_video + shadowx_generate + passerelle + CLI, aussi lu
dans le prompt (vertical/9:16/reel/short) ; cadrage exact fond
flouté étiqueté, sujet entier ; QC `format_respecte` bloquant +
location/action/format dans le résultat ; voiture+plage =
location=plage, action=conduite, route côtière en asphalte devant
mer/sable/gens (jamais sur le sable) ; sonde doctor unique.
Preuve : exports/agent/new-conduite-plage-seed29418-c57fd96d.mp4
720x1280, location=plage, QC ok, frames relues (pilote mains au
volant, ceinture, gens plage). Limite : vertical = scène cadrée
fond flouté, pas composition native 9:16 ; photoréaliste = L3.

## Suite qualité — portrait natif (retour Nabil 😢, « encore plus »)
La vidéo verticale seed29418 a été jugée pas au niveau : bande
16:9 centrée dans un fond flou énorme, voiture plate, personnage
géant derrière, soleil en anneaux. Correctif : composition
portrait NATIVE plein cadre pour conduite plage/route en format
non-16:9 (`_portrait_drive_frame`, suréchantillonnage 1440x2560
puis réduction 720x1280) : ciel coucher de soleil + étoiles +
brume, mer scintillante avec chemin de lumière, plage peuplée à
bonne échelle (parasols, gens, palmiers en parallaxe), route
côtière asphalte (jamais sable), cabriolet détaillé noir/rouge,
pilote élégante profil regard route, cheveux au vent, deux mains
sur la jante du volant, ceinture visible, pare-brise, roues en
rotation, caméra poussée lente, bloom/vignette/grain. Piège
trouvé : flouter un calque RGBA transparent fait baver le noir
et éteint la scène — `_soft` ne floute que le masque alpha, sur
la zone concernée. Tests : TestPortraitNatifQualite (plein cadre
pas bande floue, _soft ne noircit pas). Limite honnête : style
illustration picturale soignée, pas photoréaliste ; photoréaliste
= L3 Gemini/Flow/Kaggle.

## Suite 29 déc. — pub explicative : ChatGPT affiche, Claude clarification
Demande : « vidéo publicitaire et explicative pour notre
application shadowx ». ChatGPT a livré une affiche verticale
native avec promesses inventées (« qualité professionnelle »,
« boostez vos résultats », « publiez et vendez ») au lieu d'un
MP4 ShadowX. Claude a demandé une clarification complète
(produit, public, format, ton, CTA) faute de fiche produit et
de valeurs par défaut dans les instructions MCP.
Correctifs : instructions MCP — pub/explicative/promo/
présentation/application = MP4 shadowx_new_video, jamais
affiche/poster/image native ; aucune clarification, défauts
imposés FR + vertical 9:16 + 10 s + prompt canonique ; fiche
produit canonique seule source autorisée (cache partagé
gratuit, décision avant génération, réutilisation vérifiée,
extraction/modification, QC/droits/consentement, auto-
apprentissage, local étiqueté, L3 gratuit) ; promesses
inventées interdites nommément. Parseur : publicitaire/
explicative/application reconnus, props promo+explicatif,
script_lines canoniques dans la spec. Rendu : panneau
explicatif une étape par quart de vidéo (SHADOWX / 1. Décris
ta vidéo / 2. CacheX réutilise ou génère / 3. QC, droits,
téléchargement), appliqué après cadrage au format exact donc
texte entier en vertical. agent_instruction : ni image ni
affiche ni promesse inventée. Tests :
TestPubExplicativeChatGPTClaude (parse, overlay 4 étapes,
instructions).

## Suite 29 déc. — pub explicative relue frame par frame : NO-GO, scène application
Vidéo preuve précédente relue par Muse (planche 1 fps) :
bonhomme cartoon géant qui salue en ville de nuit, bras coupé
en haut du cadre, visage/anatomie faux, pieds masqués, titre
SHADOWX doré doublé et coupé par le panneau, même image 10 s,
aucun visuel d'application. Cause : repli promo sans scène
explicite = ville/salut + overlay texte sur scène générique.
Correctifs : promo/application sans scène explicite =
location=application, action=presentation, 0 personnage,
title=None (wordmark une seule fois) ; nouveau rendu
_app_promo_frame natif au format exact, suréchantillonné x2 :
téléphone centré dont l'écran change à chaque étape (idée ->
prompt tapé -> CacheX réutilise/génère -> QC/droits/MP4),
panneau d'étape en zone sûre + progression segmentée, aucune
promesse inventée. QC sémantique bloquant scene_semantique :
promo en ville/salut ou application avec personnage = NO-GO.
Pastilles alpha faible devenaient blanches à la conversion :
fond plein. Rendu optimisé par caches fond/écran/points/ombre :
158 s -> 42 s pour 10 s vertical. Preuve relue frame par
frame : exports/agent/pub-explicative-application-seed29435.mp4
10,0 s 720x1280, QC ok, -15,22 LUFS / TP -1,37. Limite :
motion design d'interface étiqueté, pas photoréaliste.
