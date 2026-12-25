# Analyse REA — CapCut (25 déc. 2026)

Méthode : lecture des CGU/licence matériaux officielles CapCut + recoupement prix/API
déc. 2026. Aucun compte ouvert, aucun paiement, aucun asset téléchargé, aucun code
CapCut lu ou copié. Ceci n'est pas un avis juridique.

## Verdict chiffré
- **Valeur d'inspiration pour ShadowX : 7/10** (UX timeline, templates à slots,
  captions animées, keyframes, speed ramp, auto-reframe).
- **Valeur incrémentale réelle : 5/10** — storyboard/QC, captions FR/AR, SFX,
  thèmes, TTS trilingue mot-à-mot et cache sont déjà intégrés (ContentSkills +
  MoneyPrinterTurbo). CapCut n'apporte aucune brique gratuite extractible telle quelle.
- **Risque si copie d'assets ou API non officielle : 9/10. Risque clean-room : 2/10.**
- **Coût du chemin recommandé : 0 €.**

## Officiel / licence / CGU
- CapCut = ByteDance Pte. Ltd. (hors USA ; USA : TikTok USDS Joint Venture LLC).
- Licence matériaux officielle (maj 22 janv. 2026) :
  https://web-sg.capcut.com/clause/material-license-agreement
  - « Platform Materials » = clips, images, stickers, templates texte, effets
    texte, polices, SFX, effets spéciaux, filtres, canvases, animations.
  - Licence **non exclusive, non transférable, non sous-licensable**, par contenu
    exporté, durée/territoire limités, **édition uniquement sur la plateforme**,
    après export affichage sans modification.
  - **Non-commercial Use Materials** : personnel/non commercial seulement.
  - **Dual Use Materials** (marquées « commercial ») : commercial limité
    (promo e-commerce / médias en ligne / print non revendu / outdoor).
  - **Mix Dual Use + Non-commercial = tout le contenu devient non commercial.**
  - Musique : Sounds = personnel/non commercial ; Commercial Sounds utilisables
    seulement dans CapCut, TikTok et TikTok for Business ; ailleurs, licence
    séparée auprès des ayants droit.
  - Interdits explicites : extraire/distribuer un matériau seul (standalone),
    sous-licencier/revendre, modifier hors plateforme, concurrencer la
    plateforme en redistribuant les matériaux, reverse-engineer les matériaux,
    accès par crawler/robot/canal non autorisé, contourner les protections.
- CGU : interdiction de reverse-engineer/décompiler le service et d'utiliser des
  scripts automatisés pour interagir avec le service. Le contenu de l'utilisateur
  lui appartient ; le « Company Content » (templates/effets/polices/musique/look
  and feel) reste propriété CapCut/licencieurs.
- Conséquence ShadowX : **aucun template, effet, police, sticker, SFX, musique
  ou voix CapCut ne peut être extrait dans le cache ni redistribué aux testeurs**,
  même gratuit ou Pro. Un export fait dans CapCut avec uniquement des matériaux
  Dual Use peut être publié commercialement dans les limites ci-dessus, mais ce
  n'est pas un asset ShadowX réutilisable.

## Gratuit vs payant (US, déc. 2026, varie région/plateforme — Maroc non vérifié)
- Free 0 $ : montage de base, templates/effets gratuits, export sans filigrane
  si aucun asset Pro (sources concordantes ; une source dit filigrane, donc
  vérifier dans le compte avant tout usage).
- Standard ~9,99 $/mois : mobile surtout. Pro 19,99 $/mois ou 179,99 $/an :
  assets premium, 4K, ~1 200 crédits IA/mois, 1 To cloud. Ultra 79 $/mois,
  Team 12,49 $/siège/mois. Essai Pro 7 jours selon régions.
- Effets/templates : grande bibliothèque gratuite + premium Pro (badge couronne).
- Voix TTS : basique incluse, voix premium/IA en Pro/crédits.
- Sous-titres auto : rapports contradictoires (aide CapCut = Pro ; usages
  gratuits limités rapportés) — ne pas compter dessus en gratuit.
- IA lourde (bg removal avancé, tracking, génération Seedance, avatars,
  dubbing) : Pro/crédits.

## API
- **Aucune API publique officielle d'édition/rendu, aucune clé développeur.**
- Seule surface agent officielle rapportée : plugin CapCut pour ChatGPT/Codex
  (brouillon éditable, finition dans CapCut) — pas un endpoint ShadowX.
- Les « CapCutAPI » GitHub (VectCutAPI, pyJianYingDraft…) sont communautaires,
  écrivent des brouillons au format reverse-engineeré, non approuvés ByteDance,
  fragiles aux mises à jour et en tension avec les CGU (RE + scripts automatisés).
  **À ne pas brancher dans ShadowX.**

## Extractible légalement : idées seulement, réimplémentation propre
Déjà présent dans ShadowX : storyboard+QC+approbation, captions SRT/ASS FR/AR,
SFX MIT, 3 thèmes, TTS Edge FR/AR/EN + timings mot-à-mot, cache hit/miss,
loudnorm -14, détection scènes/silences, palette, scan logo, exports 9:16/16:9/1:1,
interface 1 clic.

Briques libres à réimplémenter clean-room (ffmpeg/OpenCV, assets propres/MIT/CC0) :
1. **Timeline JSON ShadowX + keyframes/easing** (position, échelle, opacité,
   rotation) compilée en expressions ffmpeg — format propre, pas le format draft CapCut.
2. **Speed ramp** par courbe de vitesse (setpts/atempo par segments) + marqueurs
   de beats (détection d'onsets locale) pour couper sur le rythme.
3. **Manifeste droits par asset** inspiré du concept Dual Use : chaque clip/SFX/
   police du cache porte `commercial: oui/non`, source, licence, territoire,
   expiration ; le rendu commercial refuse tout asset non commercial (règle du mix).
4. **Auto-reframe** : suivi sujet (YuNet/OpenCV) + crop keyframé lissé + zones
   sûres captions/CTA par plateforme.
5. **Audio pro** : ducking musique sous voix (sidechaincompress), denoise léger
   (afftdn), normalisation déjà présente.
6. **Catalogue transitions/filtres originaux** : xfade (fade/slide/wipe/zoom),
   presets eq/curves/hue/vignette/unsharp — paramètres écrits par nous.
7. **Animations texte originales** : pop, typewriter, karaoke highlight (ASS \k),
   hook dès la 1re seconde — styles propres, aucune police CapCut.
8. **Templates à slots** : variables {hook, prix, logo, produit, CTA} + variantes
   A/B de hooks rendues depuis le cache (personnalisation sans régénération).
9. **Masques** : chromakey/colorkey, alphamerge, formes ; bg removal seulement
   via modèle open source local optionnel (lourd, à tester), jamais via CapCut.

## Recommandation
Extraire 3 briques, dans cet ordre : (1) manifeste droits commercial/non
commercial dans le cache, (2) timeline keyframes + speed ramp + beats,
(3) auto-reframe + ducking + transitions originales. Ne rien copier de CapCut,
ne pas utiliser les API communautaires, ne pas payer Pro.
