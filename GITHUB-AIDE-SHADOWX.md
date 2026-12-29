# GitHub — aide ShadowX (recherche 28 déc. 2026)

Objectif : ShadowX autonome, nouvelles images/personnes à chaque chapitre, jamais les anciens répétés, 0 €, sans Gemini. Machine : ~4 CPU, ~7,8 Go RAM, aucun GPU ; VPS idem sans GPU.

## Verdict

Aucun modèle vidéo photoréaliste ne tourne raisonnablement en CPU pur sur cette machine. En revanche, **générer de nouvelles images photoréalistes en CPU est possible** (quantifié, lent), puis les animer par parallaxe/caméra/RIFE dans le pipeline documentaire autonome existant. Le vrai clip photoréaliste autonome reste Kaggle GPU gratuit (Wan) dès le jeton déposé.

## Priorité 1 — nouvelles images CPU (le chaînon manquant)

### leejet/stable-diffusion.cpp — MIT
- https://github.com/leejet/stable-diffusion.cpp
- Inférence diffusion pure C/C++ (ggml, comme llama.cpp), backends CPU AVX/AVX2/AVX512, CUDA, Vulkan, Metal ; formats safetensors/GGUF, quantification 4/5/8 bits.
- Modèles image : SD1.x/2.x, SDXL, SD3, FLUX.1/2, Qwen-Image, Z-Image ; support Wan annoncé aussi (vidéo, à tester en très basse résolution/frames, CPU = très lent).
- Mémoire : SD1.5 512×512 fp16 ~2,3 Go, ~1,8 Go avec Flash Attention — tient dans 7,8 Go RAM.
- Usage ShadowX : 1 image nouvelle par chapitre (prompt chapitre + seed), QC nouveauté dHash existant, puis animation caméra/parallaxe + narration/sous-titres du module documentaire autonome. Étiquette honnête : image générée locale animée, pas clip vidéo natif.
- Modèles à licence propre : FLUX.1 schnell (Apache-2.0, 1-4 steps, 12B = lourd CPU), Z-Image Turbo (Apache-2.0, 6B, 8 steps), Qwen-Image (Apache-2.0), SDXL base (OpenRAIL++-M, commercial avec restrictions d'usage), SD1.5 (OpenRAIL-M). Éviter FLUX dev (non-commercial), SDXL Turbo/SD3.5 (Stability Community, inscription + plafond 1 M$).
- Test à faire avant promesse : SD1.5 ou SDXL quantifié q8/q4, 768×432, mesurer minutes/image sur 4 CPU ; si >10 min/image, réserver aux chapitres clés ou Kaggle.

## Priorité 2 — voix française locale

> État 28 déc. 2026 au soir : **Piper installé et fonctionnel**
> (voix FR siwis CC-BY 4.0, démo vérifiée) ; Kokoro ci-dessous
> reste catalogue, non installé. Détail : `IMAGE-VOIX-LOCALE.md`.

### hexgrad/kokoro (Kokoro-82M) — Apache-2.0
- 82M paramètres, CPU, français inclus (8 langues, 54 voix), plus naturel que Piper, ~1-2 Go, plus rapide que temps réel sur 4 cœurs.
- Usage : narration documentaire autonome sans service externe ; pas de clonage (conforme règle voix exactes/clone refusé pour personnages cache ; narration documentaire = voix synthétique étiquetée).

### OHF-Voice/piper1-gpl (Piper) — GPL-3.0 moteur, licence par voix
- Très rapide CPU 1-2 cœurs, 30+ langues dont arabe ; vérifier MODEL_CARD de chaque voix avant commercial. Appeler en programme séparé (GPL), ne pas importer dans code fermé.

Écartés voix : XTTS-v2/F5-TTS/Silero = poids non-commerciaux.

## Priorité 3 — montage/QC CPU déjà faisables

- **Breakthrough/PySceneDetect** — BSD-3, v0.7.4 (5 déc. 2026) : détection coupes, export EDL/FCPXML/OpenTimelineIO. Usage : QC anti-répétition par plans, découpage récoltes, timeline éditable. https://github.com/Breakthrough/PySceneDetect
- **OpenTimelineIO** — Apache-2.0 : timeline interopérable (DaVinci/Premiere), manifestes de montage versionnables.
- **Motion Canvas / Revideo** — MIT : animation vectorielle synchronisée voix off, rendu headless (Revideo). Déjà catalogués dans les 16 outils cartoon ; Revideo = variante headless à ajouter au routage.
- **Manim Community** — MIT : schémas/cartes/diagrammes documentaires (Python), pas personnages.
- **HyperFrames** — Apache-2.0 : HTML/CSS → vidéo, déjà catalogué.
- **MoneyPrinterTurbo** — MIT, très actif : pipeline sujet→script→footage stock→voix→sous-titres. À ne pas adopter tel quel (stock = pas nouvelles images, droits médias séparés, musique fournie douteuse) ; s'inspirer seulement de l'orchestration CLI/API/batch et du re-rendu partiel par scène. https://github.com/harry0703/MoneyPrinterTurbo

## Priorité 4 — dès GPU gratuit (Kaggle/Colab), déjà routés

- **Wan-Video/Wan2.2 / Wan2.1** — Apache-2.0 : TI2V-5B (720p, offload), 1.3B plus léger (8 Go VRAM classe). Voie Kaggle déjà préparée.
- **deepbeepmeep/WanGP** — licence communautaire propre (pas OSI ; gratuit local, vente des sorties avec crédit, service payant interdit sans licence) : Wan/LTX/Hunyuan/Flux dès 4-6 Go VRAM, offload RAM. Utile sur Kaggle T4, lire LICENSE.txt avant tout usage service. https://github.com/deepbeepmeep/WanGP
- **Lightricks/LTX-Video** — Apache-2.0 (0.9.x legacy) : rapide, 8 Go VRAM classe ; LTX-2.x = licence communautaire séparée, vérifier.
- **zai-org/CogVideo (CogVideoX-2B)** — Apache-2.0 : diffusers INT8 dès ~3,6 Go VRAM, prompts anglais.
- **SkyworkAI/SkyReels-V2** — licence communautaire Skywork (pas Apache malgré certains articles) : Diffusion Forcing, clips longs 30-60 s, 1.3B 540p ~14,7 Go VRAM pic. Intéressant documentaire long sur Kaggle T4 x2 si licence lue et acceptée. https://github.com/SkyworkAI/SkyReels-V2
- **guoyww/AnimateDiff** — Apache-2.0 code/module, repo dormant depuis juil. 2024, intégrations ComfyUI actives : anime checkpoint SD1.5 + LoRA personnage, 8 Go VRAM classe, 16 frames fenêtre. Utile cohérence personnage stylisé, pas photoréaliste documentaire.
- **MuseTalk (TMElyralab)** — MIT, lip-sync commercial autorisé, ~4 Go VRAM fp16 : dès GPU, pour bouches parlantes mesurées. LatentSync = Apache code mais poids OpenRAIL++ restreints, 8-18 Go. Wav2Lip = non-commercial, refusé.
- **RIFE / Real-ESRGAN** — MIT / BSD-3 modèles : interpolation et upscale, mais wrappers pratiques (Video2X, REAL-Video-Enhancer) AGPL-3.0 et exigent Vulkan GPU ; en CPU pur = trop lent, garder pour Kaggle. Rappel leçon locale : RIFE demi-résolution = voile, interdit production.

## Priorité 5 — 3D procédurale (plus tard)

- **DLR-RM/BlenderProc** — GPL-3.0 : scènes Blender procédurales photoréalistes par Python (objets, lumières, caméras). Rendu Cycles CPU = lent ; Eevee basse résolution possible pour décors Égypte réutilisables (pyramide, rampe, felouque) avec personnages simples. Assets 3D = droits à prouver par modèle. https://github.com/DLR-RM/BlenderProc

## Écartés / bloqués

- Modèles vidéo CPU directs (Wan/LTX/CogVideo en CPU pur) : techniquement lançables via offload/quantification dans certains cas, mais heures par clip sur 4 CPU/7,8 Go = pas raisonnable, ne pas promettre.
- FLUX dev, XTTS-v2, F5-TTS, Wav2Lip, Demucs poids : licences non-commerciales/restreintes.
- Remotion : gratuit ≤3 personnes seulement, déjà catalogué avec réserve.
- Import massif de skills/repos tiers : refusé, sélection réécrite attribuée seulement (règle en vigueur).

## Plan d'intégration proposé (0 €) — état le 28 déc. 2026 au soir

1. Compiler stable-diffusion.cpp CPU, tester SD1.5/SDXL quantifié 768×432 : temps/image, RAM, qualité humaine Égypte, QC dHash anti-répétition. **Tenté, bloqué** : dépôt cloné sous `tools/image-locale/` mais non compilé ni exécuté (compilation du code cloné en attente d'accord explicite de Nabil + quota disque workspace dépassé, modèle partiel supprimé) ; `doctor` : image locale indisponible. Détail : `IMAGE-VOIX-LOCALE.md`.
2. Brancher comme fournisseur `image_locale_cpu` dans le documentaire autonome : image nouvelle/chapitre → caméra → narration → sous-titres exacts → QC. **Branchement codé et testé** (`--image locale`, refus explicite si moteur absent), en attente du moteur du point 1. **Narration réglée autrement que prévu : Piper FR installé et fonctionnel** (pas Kokoro) — voix `fr_FR-siwis-medium` CC-BY 4.0, programme séparé GPL, démo Égypte 60 s vérifiée ; voir `IMAGE-VOIX-LOCALE.md`. Kokoro reste une piste catalogue, non installé.
3. Ajouter PySceneDetect + OpenTimelineIO au QC/montage (plans, timeline). **Catalogué seulement, non installé** au 28 déc. au soir.
4. Kaggle dès jeton : WanGP/Wan2.2 TI2V-5B clips natifs, MuseTalk si dialogue, RIFE pleine résolution seulement. **Voie prête, aucun run prouvé** : jeton à déposer par Nabil via la voie sécurisée, jamais en chat ; voir `KAGGLE-PHOTOREALISTE.md`.
5. Rien publié, aucun code tiers copié sans licence lue ; attribution dans THIRD_PARTY.md à l'intégration. **Tenu** : attributions Piper/stable-diffusion.cpp/RAEA inscrites, pack GitHub local non publié.
