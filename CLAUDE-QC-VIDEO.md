# Plan Claude traduit vidéo — QC réalisme / synchro / seuils

Origine : 25 déc. 2026, Nabil demande à Claude de régler et gérer le
projet ShadowX, l'assistant supervise. Claude a d'abord compris un
jeu d'action solo (plan 8 semaines, seuils FPS/latence). Son plan est
ici traduit dans le domaine réel : la vidéo ShadowX. Rien publié.

## Ce qui est repris de Claude, traduit

| Plan Claude (jeu) | Traduction ShadowX (vidéo) |
|---|---|
| Définitions mesurables avant correction | Seuils uniques dans `shadowx_qc_video.THRESHOLDS` |
| Grille d'audit priorisée (stabilité d'abord) | Synchro/réalisme d'abord, puis temps morts, audio, image |
| Spécification chiffrée (frames, fenêtres) | Offsets ≤ 0,04 s (≈1 frame à 24 fps), queues ≤ 1,2 s |
| QC avec seuils (FPS, latence, crash) | Mesures fichier ffprobe/ffmpeg, loudness, gel, noir, silence |
| Go/no-go : 0 critique, 0 majeur connus | **GO seulement si 0 critique ET 0 majeur** |
| Baseline avant correction | Audit mesuré des pubs + source brute (ci-dessous) |

## Seuils permanents (bloquants)

- Écart audio/vidéo, offset impact visuel/audio : **≤ 0,04 s** (critique)
- Offset caption/grille et coupe/grille BPM : ≤ 0,04 s (majeur)
- Queue statique : **≤ 1,2 s** (critique) ; temps mort, silence ≤ 1,2 s
- Noir d'ouverture : **0 s** (critique, vignette) ; plan noir ≤ 0,5 s
- Loudness **-14 ± 0,5 LUFS**, true peak **≤ -1,5 dBTP**, audio 48 kHz
- Image pro 9:16 : ≥ 1080×1920, fps natif (pas d'interpolation)
- Réalisme humain : contrôle frames/visage/mains prouvé,
  **0 défaut** morphing/mains/membres, gros plan visage statique
  ≤ 1,2 s, queue statique et texte incrusté source exclus
- **Mesure absente = défaut majeur** : une déclaration ne vaut jamais
  mesure. Sans `measured_video`, aucun verdict pro.

## Où c'est branché

- `shadowx_qc_video.py` : seuils, `qc_measured_video`,
  `qc_realism_block`, `verdict`, `measure_video` (ffprobe +
  silencedetect/loudnorm/freezedetect -45 dB/blackdetect), CLI
  `python3 shadowx_qc_video.py <video> [--rapport rapport.json]`
  (exit 1 si NO-GO).
- `shadowx_qc.qc_video_pro` dans `qc_plan` : réalisme **général**
  (tag humain/photoréaliste ou `realism_required`, plus seulement le
  style action — renommer le style ne contourne plus) + mesures.
- Auto-learn : checks `video_pro_measured` / `video_realism_general`,
  codes `video_go_no_go`, `video_measured_qc`,
  `video_realism_general`, `human_lacks_realism` — **56 règles
  bloquantes, 60 événements, 0 partageable** (25 déc. 2026).
- Tests : `tests/test_shadowx_qc_video.py` (10) ; suites qc/styles/
  learn vertes, 40/40 au total le 25 déc. 2026.

## Baseline mesurée le 25 déc. 2026

`exports/qc-video-pro/audit-2026-12-25.json`

- Pub combat épique : **GO fichier** (-14,15 LUFS, TP -1,93,
  écart A/V 0,012 s, queue/gel/silence 0)
- Pub combat réaliste : **GO fichier** (-14,30 LUFS, TP -1,88,
  écart A/V 0,012 s, queue/gel/silence 0)
- Source Veo brute : **NO-GO** (1 critique : queue statique 1,333 s ;
  2 majeurs : -20,36 LUFS, TP -0,33)

## Limite honnête

GO fichier prouve synchro/audio/image, **pas le réalisme humain** :
Nabil a jugé la pub réaliste « bcp défaut » alors qu'elle passe les
seuils fichier. Le morphing, la continuité du héros et le goût ne se
mesurent pas en ffmpeg — d'où le bloc réalisme critique séparé
(contrôle frame par frame visage/mains) et le jugement final de
Nabil. Sa route préférée constatée le 25 déc. : Gemini compte pro,
plus réaliste que Veo Lite à ses yeux.
