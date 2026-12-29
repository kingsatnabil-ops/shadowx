# ShadowX Audio Pro — bande-son pro locale (0 €)

Module : `shadowx_audio_pro.py` (nouveau, aucun module existant modifié).
Musique **100 % originale synthétisée en numpy** : aucun sample, aucune
boucle tierce, aucune mélodie reprise → libre de droits pour ShadowX.
Au manifeste droits, déclarer : `source: synthèse originale ShadowX (numpy)`,
`license: propre ShadowX, libre de droits`, `commercial: true`
(`render_music` retourne déjà ces champs dans `meta`).

## Ambiances (90–105 BPM, 1 accord 7e/9e par mesure)

| Ambiance | BPM | Progression | Caractère |
|---|---|---|---|
| `boutique-luxe` | 98 | Fmaj9–Em7–Dm9–Cmaj9 | lounge premium, arpège doré, basse ronde |
| `cafe` | 92 | Am9–D9–Gmaj9–Cmaj9 | bossa feutrée, shaker, arpège espacé |
| `salon` | 90 | Cmaj9–Am9–Fmaj9–G9 | spa/salon beauté, nappes larges, arpège cristallin |

Chaque rendu : nappe désaccordée stéréo + basse douce syncopée + arpège
pincé swingé (écho croche pointée) + kick feutré/shaker. **Boucle sans
clic** : les queues qui dépassent la fin sont repliées au début (wrap),
couture mesurée ≤ 0,006 d'amplitude. Déterministe à `seed` fixe →
cache-able via `cache_key_audio(ambiance, durée, seed)`.
Extraits d'écoute : `exports/audio-demo/musique-<ambiance>.wav`.

## Mixage pro (`build_soundtrack`)

- **Ducking** : `sidechaincompress threshold=0.02 ratio=6 attack=15ms
  release=350ms` — la musique baisse sous la voix, remonte dans les pauses.
- **Voix** (`VOICE_CHAIN`) : passe-haut 75 Hz, présence +2,2 dB @ 3,2 kHz,
  -1,5 dB @ 180 Hz (boue), de-esser léger (`deesser i=0.35`), compression
  douce (seuil -19 dB, ratio 3, makeup +2 dB), réverbe très légère
  (`aecho 42 ms, decay 0.10`).
- **Musique** : gain de base -9 dB avant ducking (paramétrable).
- **SFX synthétisés** (`synth_sfx`, aucun fichier tiers) : `sting` marque
  (hook dès 0 s + fin), `whoosh` doux 0,22 s avant chaque coupe, `pop`
  badge prix, `chime` CTA, `sparkle`, `tick`. `plan_sfx(scenes, total)`
  les place automatiquement selon `role` (prix/fin/cta). Alternative :
  catalogue MIT existant via `SFX_CATALOG_MAP` (whoosh_low/pop/ding/sparkle).
- **Loudnorm 2 passes** : mesure puis application linéaire
  `I=-14 TP=-1.5 LRA=11` (pas la passe unique de la v2).

## Rythme

- Montage neuf : `snap_cuts(coupes, bpm, subdiv=2)` cale les durées de
  scènes sur la grille croches **avant** rendu vidéo.
- Vidéo déjà rendue : `fit_bpm(coupes)` choisit le tempo 90–105 qui
  aligne au mieux les coupes existantes (démo boutique : 95,5 BPM,
  erreur max 0,11 s, moyenne 0,05 s) — on adapte la musique au montage.
- Hook sonore dès 0 s (sting + musique pleine avant la voix à +0,3 s),
  aucun silence ≥ 2 s (vérifié par `max_silence_gap`), sting de fin.

## Voix

- `EDGE_PRESETS` par langue/rôle : FR base +12 %, hook +18 %, prix +4 %
  (chiffres compris), CTA +8 % ; équivalents AR/EN. À passer en `rate=`
  à `shadowx_voice.synthesize` (le `pitch` exige edge-tts direct).
- `prepare_voice_text` : tirets → virgules (pause courte), « 349 DH » →
  « 349 dirhams », « 24 h » → « 24 heures », point final garanti.
- Sous-titres mot-à-mot globaux : `global_word_subtitles([(words, offset)])`
  réutilise les formateurs de `shadowx_voice` (démo : 35 mots,
  `exports/audio-demo/sous-titres-mot-a-mot.{srt,ass}`).

⚠️ **Limite honnête** : Edge TTS = service Microsoft **non officiel** ;
l'usage commercial reste **bloqué au manifeste** (commercial inconnu,
règle du mix de `shadowx_timeline.check_manifest`) tant qu'une voix
licenciée ne le remplace pas. La musique et les SFX, eux, sont propres.

## Branchement intégrateur v3

```python
from shadowx_audio_pro import build_soundtrack, plan_sfx, fit_bpm

# 1. voix par scène (shadowx_voice.synthesize, rate=EDGE_PRESETS[lang][role])
# 2. bande-son complète en un appel :
rep = build_soundtrack(
    voice_segments=[(mp3, scene["start"] + 0.3) for mp3, scene in ...],
    scenes=scenes,               # dicts avec start + role (prix/fin/cta)
    duration_s=total, out_wav="bande-son.wav",
    ambiance="boutique-luxe",    # ou cafe / salon
    bpm_override=fit_bpm([s["start"] for s in scenes[1:]])["bpm"],
)
# rep: loudness mesurée, max_silence_s, sfx_events, meta musique (manifeste)
# 3. mux : ffmpeg -i video.mp4 -i bande-son.wav -map 0:v -map 1:a
#    -c:v copy -c:a aac -b:a 192k -ar 48000 -movflags +faststart
```

Remplace dans `shadowx_boutique._render_ffmpeg` : le lit `aevalsrc`
220/277/330 Hz à volume fixe 0,14 + `amix` sans ducking + loudnorm
1 passe. Ne pas toucher au reste du rendu v2/v3.

## Démo mesurée (2026-12-25)

`exports/audio-demo/audio-boutique-demo-9x16.mp4` : image v2 copiée telle
quelle (aucun ré-encodage), bande-son refaite, voix v2 réutilisées.

| Mesure | Avant (v2) | Après (audio pro) |
|---|---|---|
| Loudness intégré | -13,7 LUFS | **-13,96 LUFS** |
| True peak | -1,49 dBTP | **-1,47 dBTP** |
| LRA | 21,2 LU | **2,1 LU** |
| Écart A/V | 0,003 s | 0,003 s |
| Silence max | 0 s | 0,99 s (fondu de fin, < 2 s) |
| Musique | sinusoïdes 220 Hz fixes, volume constant | lounge 95,5 BPM duckée, SFX sync |

Rapport complet : `exports/audio-demo/rapport-audio-demo.json`.
Tests : `python3 -m unittest tests.test_shadowx_audio_pro` (9/9).
CLI : `python3 shadowx_audio_pro.py --demo-boutique` ou
`--music boucle.wav --ambiance cafe --duration 30`.
