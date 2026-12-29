# 9 alternatives du Reel — ce qu'on peut vraiment profiter (29 déc. 2026)

Source : Reel Facebook https://www.facebook.com/reel/1373124184780618 (Johan Agentic).
Contraintes Nabil : budget 0 €, aucun GPU local/VPS (4 CPU, ~7,8 Go RAM local, VPS 4 vCPU/8 Go),
projets = ShadowX, Hivernia, Bedroom, documentaires. Aucun code tiers exécuté sans confirmation
explicite sur le code précis. Vérifié par recherche web le 29 déc. 2026, rien installé, rien payé.

## Verdict classé

### 1. Chatterbox (ElevenLabs) — À TESTER, le vrai gain
- MIT (code + poids), Multilingual V3 500M, 23+ langues dont **français et arabe**, clonage
  zero-shot depuis ~5-10 s d'audio propre, filigrane PerTh dans chaque fichier.
- Turbo 350M / Nano 110M = anglais seulement ; Nano CPU ~3x temps réel sur 8 cœurs.
  Pour FR/AR il faut le Multilingual 500M : CPU possible mais lent, GPU recommandé.
- Projet **retiré par Resemble en août 2026** : archive MIT, aucun support ni mise à jour.
- Gain ShadowX : voix off documentaire/pub FR+AR locale bien meilleure que Piper, voix
  cohérente d'un chapitre à l'autre. Limites dures : jamais pour les personnages Gemini
  (voix exactes obligatoires, clone interdit par QC), seulement voix consentie/propre,
  étiquetée synthèse, sous-titres = mots exacts, mention IA à la publication.
- Test préparé (sur oui explicite d'exécution du code) : venv isolé, modèle Multilingual,
  1 phrase FR + 1 phrase AR, mesurer temps/RAM/qualité, comparer Piper. Bloqueur actuel :
  RAM locale quasi pleine au contrôle (342 Mio disponibles) — libérer avant, ou tester sur
  Kaggle GPU gratuit. Ne pas installer sur le VPS de production sans mesure.

### 2. Open Higgsfield (Higgsfield) — concepts oui, installation non
- MIT, studio image/vidéo/audio, 240+ modèles, CLI + MCP, Ads/Shorts studios.
- Mais : modèles hébergés = clé API payante (VideoRouter/OpenRouter/Vercel) ; local = GPU
  propre (Wan2GP CUDA/ROCm, MiniMax H3 ~24 Go VRAM). Sans GPU et budget 0, il ne génère rien.
- Projet très jeune (créé 4 déc. 2026, ~800 étoiles au contrôle, pas 33 000 comme le Reel),
  pas d'authentification : ne jamais exposer sur le VPS.
- À profiter sans installer : idées d'interface (studios Ads/Shorts, routeur de modèles,
  MCP) à reprendre dans ShadowX ; Wan2GP déjà connu (recette Colab/Kaggle).

### 3. Chatwoot (Intercom) — plus tard, si Hivernia vend
- MIT hors dossier enterprise payant. Chat client + inbox unifiée auto-hébergée.
- Gain possible : support Hivernia sur le VPS. Coût réel : stack lourde (Rails, Postgres,
  Redis) sur un VPS 8 Go déjà chargé (BAM + ShadowX), données clientes à protéger,
  maintenance. Pas rentable à 5 commandes ; réévaluer quand le volume le justifie.

### 4. OpenSEO (Semrush) — bloqué par le budget
- Logiciel MIT auto-hébergeable (Docker/Cloudflare) + MCP pour agents, mais **données
  DataForSEO payantes** : ~0,05 $/recherche mot-clé, recharge minimum 50 $ en auto-hébergé,
  hébergé dès 10 $/mois. Seule la partie Search Console est gratuite.
- Contraire au budget 0 €. Ne pas créer de compte payant. Idée à garder : skills SEO pour
  agents, à refaire avec Search Console gratuit si besoin Hivernia.

### 5. Handy (Wispr Flow) — pas pour Nabil
- MIT, dictée offline desktop (Whisper/Parakeet CPU), aucun compte. Mais desktop seulement,
  pas d'app téléphone ; Nabil travaille au téléphone. Le principe (Whisper local) est déjà
  dans nos outils de transcription.

### 6. Cap (Loom) — marginal
- Enregistrement d'écran desktop, AGPL, gratuit personnel, licence commerciale payante,
  partage hébergé payant ou auto-hébergé lourd (MySQL + S3). Utile seulement pour démos
  desktop ShadowX/BAM ; pas prioritaire.

### 7. Plane (Asana) — duplication
- AGPL, cloud gratuit jusqu'à 12 utilisateurs ou auto-hébergé Docker. On a déjà mémoire,
  goals et suivi dans Muse ; un outil de plus = dispersion. Non.

### 8. AppFlowy (Notion) — duplication + piège licence
- Client AGPL gratuit local, mais serveur auto-hébergé actuel = licence commerciale,
  gratuit limité à 1 siège, recommandé 4 vCPU/16 Go RAM (au-dessus du VPS). Non.

### 9. Cal.diy (Calendly) — aucun besoin
- MIT mais README : usage personnel non-production, équipes/workflows retirés.
  Nabil ne vend pas de rendez-vous. Non.

## Plan d'action 0 €
1. Sur oui de Nabil : test Chatterbox isolé (FR + AR) avec mesures, voix consentie seulement.
2. Reprendre les concepts Open Higgsfield (studios, routeur) dans ShadowX, sans l'installer.
3. Chatwoot/OpenSEO : seulement quand Hivernia vend assez pour justifier (et budget revu).
4. Les 5 autres : écartés, ne pas relancer sans nouveau besoin.
