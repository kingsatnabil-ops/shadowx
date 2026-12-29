# Autres skills utiles pour ShadowX — analyse 28 déc. 2026

Base comparée : registre local 32 skills actifs (dont 5 cartoon + 24 AAS
sélectionnés le 28 déc.), registre VPS fusionné 45 actifs rapporté le même
jour. Sources externes relues : catalogue AAS (4 028 skills, sélection déjà
faite), `klakix-ai/ai-video-skills` (10 skills MIT, scripts Python locaux
OpenCV/NumPy/ffmpeg, sans clé API), `iamaanahmad/agents-video-editing-skills`
(26 skills MIT), liste vidéo agents (22 dépôts, licences par dépôt),
packs déjà produits mais non importés : Antigravity 15, Grok Build v2 (8),
Higgsfield film 6 (déjà en skills locaux Muse, pas dans le registre ShadowX).

Principe : un skill = connaissance routée, pas un pixel. N'ajouter que ce
qui comble un manque réel, sans doublon, gratuit d'abord, licence lisible,
aucun code tiers exécuté sans audit. Score = impact ShadowX / effort.

## Lot 1 — à ajouter en premier (12, manques réels)

1. **Cohérence personnage (bible identité)** — portrait verrouillé, marqueurs
   asymétriques, jeu de références par plan, turnaround sans dérive.
   Manque n°1 : qardoucha/hajja-fatima/yassine-souk bloqués, dérive visage
   = défaut déjà vécu. Source type : klakix `ai-character-consistency` (MIT).
2. **Dialogue + voix + alignement lèvres mesuré** — une voix par personnage,
   alignement WSOLA, vérification des répliques par speech-to-text, mots
   exacts = sous-titres exacts. Directement la règle bloquante ShadowX
   (bouche visible sans lip-sync mesuré = NO-GO), aucun skill actuel ne la
   couvre en méthode. klakix `ai-video-dialogue-and-voice` (MIT).
3. **Langage caméra mesuré** — 14 mouvements testés, formulations prompt,
   vitesse caméra mesurée par flux optique (cible ≤1 px/frame médian).
   Complète `blender-camera-cinematography` (3D) pour le L3 Gemini/Flow.
4. **Réalisme anti-CGI** — réalisme par appareil (téléphone balcon, GoPro,
   téléobjectif), mots qui rendent l'image CGI à bannir, couleur naturelle.
   Sert chaque prompt L3 photoréaliste.
5. **Rythme de montage mesuré** — durées de plans mesurées, grille de beats,
   jamais accélérer un clip généré, upscale puis étalonnage, stats de plans.
   Complète `beat-sync-editing` + `short-form-video-retention`.
6. **Miniatures CTR + A/B** — extraction meilleure frame, 3 concepts distincts,
   lisible à 160 px, texte 3-5 mots, honnête vs contenu. Manque total actuel ;
   goulot Bedroom Dark Slow = distribution/CTR, utile Léo & Lila et 3joul.
7. **Formats viraux + diagnostic faible portée** — reveal différé, POV témoin,
   CTA parlé, étiquette IA, diagnostic impressions basses. Même goulot
   distribution ; à adapter sans copier de contenu protégé.
8. **Export plateforme** — presets codec/loudness/dimensions YouTube, Shorts,
   Reels, TikTok, web depuis un master unique. Évite les erreurs d'export
   répétées ; aucun skill actuel.
9. **Recadrage vertical intelligent** — 16:9 → 9:16 avec suivi sujet et zones
   sûres. `shorts-safezone-captions` couvre les sous-titres, pas le recadrage.
10. **Transcription + traduction sous-titres** — Whisper local, SRT/VTT/ASS,
    FR/EN/darija, surlignage mot à mot. `karaoke-captions-silences` suppose
    le texte déjà connu ; la transcription vérifie aussi les voix récoltées.
11. **Design sonore / bruitages** — SFX, ambiances, silences intentionnels,
    niveaux relatifs voix. Manque total ; `ffmpeg-bgm-duck-loop` ne couvre
    que la musique.
12. **Étalonnage couleur** — correction, LUT, peau naturelle, cohérence entre
    clips d'un même montage (défaut voile/couleurs déjà vécu). Manque total.

## Lot 2 — utiles ensuite (10)

13. **Prévisualisation 3D grey-box** — blockout caméra avant L3 (voiture +
    pilote, intérieur), contact-sheet de contrôle. Utile logique de scène ;
    chevauche Higgsfield previz local, à fusionner plutôt que doubler.
14. **Compositing écran téléphone** — tracking sub-pixel, occlusion doigts.
    Utile pubs Hivernia/BAM ; usage ponctuel.
15. **Séparation de stems (Demucs)** — voix/instrumental pour remontage
    Bedroom et nettoyage voix. Vérifier licence modèle avant usage commercial.
16. **Recherche YouTube outliers** — sujets/formats qui surperforment dans une
    niche, métadonnées. Distribution ; données publiques seulement, pas de
    promesse d'algorithme.
17. **Diagnostic courbe de rétention** — lire une courbe, localiser la chute,
    corriger le plan fautif. Boucle auto-apprentissage réelle.
18. **Démos produit enregistrées (Playwright)** — démo BAM/Hivernia/ShadowX
    scriptée, curseur propre. Avertissement sécurité signalé sur la source :
    audit avant tout usage.
19. **Vidéo produit UGC e-commerce** — preuve produit, avant/après, CTA doux.
    `ad-creative-video-variants` couvre les variantes, pas la structure UGC.
20. **Accessibilité** — sous-titres sourds, audiodescription, contraste texte.
    Plus qualité/plateformes, effort faible.
21. **Ops ShadowX (pack Antigravity non importé)** — sauvegarde/DR, droits et
    retrait/RGPD, observabilité/alertes, déploiement VPS/CI. À importer
    filtré (4-5 sur 15), pas en bloc.
22. **Contrats d'interface agents (Grok Build v2)** — handoffs formalisés,
    journal de session, checkpoints, politique retry/fallback/abort.
    Fiabilise le travail multi-agents ; générique, à réécrire ShadowX.

## Déjà couverts — ne pas ré-ajouter (doublons)

- Planification/shot list, principes d'animation, direction artistique
  motion, beat-sync, LUFS, ducking musique, safe zones, première frame,
  revue QC, cutout alpha, styles Blender, rétention short-form, licences
  média, budget GPU, analyse inverse RAEA, routage 16 outils cartoon :
  déjà actifs (24 AAS + 5 cartoon + skills Muse).
- `video-qa`, `ffmpeg-essentials`, `captions` génériques, `moviepy`,
  `remotion-programmatic` : recouvrent l'existant ou licence à vérifier
  (Remotion payant entreprises) — connaissance seulement si un manque précis
  apparaît.
- Higgsfield film (6) : déjà skills locaux Muse ; les republier dans le
  registre ShadowX seulement sur ordre explicite (règle en vigueur).

## Écartés / bloqués

- Services hébergés payants (Kling/Seedance via API payante, lip-sync SaaS,
  storyboard IA payant, TTS cloud) : contraires au gratuit d'abord ; les
  méthodes prompt associées restent récupérables en connaissance.
- Clonage de voix : refusé par les règles ShadowX (voix Gemini exactes
  seulement) ; TTS local uniquement pour narration hors personnage, étiquetée.
- Sourcing de footage par téléchargement : seulement assets autorisés/licence
  prouvée, sinon quarantaine droits (inconnu = bloqué).
- Import massif des ~4 028 skills AAS : contexte saturé, doublons, texte
  tiers non vérifié. Sélection ciblée seulement, comme le lot des 24.

## Recommandation

Ajouter le lot 1 (12 skills) en connaissance réécrite avec attribution,
scan secrets/injection, enregistrement `feed_skill`, puis déploiement VPS
pour que Claude/ChatGPT les voient. Lot 2 ensuite selon usage réel.
Aucun ajout fait pendant cette analyse ; aucun code externe installé,
0 €, rien publié.
