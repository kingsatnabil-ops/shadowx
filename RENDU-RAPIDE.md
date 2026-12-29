# ShadowX — Rendu rapide (2026-12-25)

Optimisation du rendu local (miss), sans baisse de qualité visible.
Aucun paiement, aucune publication, aucun push. Mesures reproductibles :
`python3 bench_render.py --runs 5` → `bench-render-results.json` +
`bench-render-out/<horodatage>/` (sorties, frames, planche contact).
Run de référence ci-dessous : 2026-12-25 01:07–01:18 UTC, ffmpeg 9.1,
4 CPU logiques (quota partagé ~1,5 CPU), load début 1,8 / fin 0,4.
Runs entrelacés (ordre tourné), médianes. Temps mur ET temps CPU enfants
(le CPU est moins sensible à la contention d'autres agents).

## Démo mesurée (avant = après, même tâche)

`exports/demo-shadowx-15s.mp4` (1080x1920, 30 fps, 15,07 s) +
storyboard `exports/demo-content-storyboard.json` : captions FR 4 scènes
+ SFX aux coupes + loudnorm -14 LUFS / TP -1,5, sortie 1080x1920.

- **Avant** : filtre `ass` (libass) + amix SFX + loudnorm mono-passe dans
  un seul graphe, libx264 `veryfast` crf 20 (subme=2 par défaut), AAC 192k.
  C'est l'ancien `shadowx_content.render_demo` auquel on ajoute le
  loudnorm -14 exigé (l'ancien code ne normalisait pas, AAC 160k).
- **Après froid** : `shadowx_render.render_captioned`, cache
  segments/audio désactivé (miss complet), workers=2.
- **Après chaud** : cache rempli, re-rendu identique.

## Résultats (médianes)

| Cas | n | Mur | CPU | vs avant |
|---|---|---|---|---|
| Avant (ass, veryfast crf20) | 5 | **24,89 s** [24,25–27,66] | 36,36 s | — |
| Après froid workers=2 | 5 | **20,21 s** [19,75–20,56] | 29,14 s | **mur -18,8 %, CPU -19,9 %** |
| Après froid workers=4 | 5 | 20,42 s | 29,33 s | mur -18,0 % (w2 retenu par défaut) |
| Après chaud (cache segments+audio) | 3 | **0,31 s** | 0,28 s | **-98,8 %** |
| Après, 1 caption changée sur 4 | 1 | **5,67 s** | 7,91 s | **-77,2 %** (3 segments/4 en cache) |
| Export 1:1 crop, avant `medium` crf18 (miss bench_proof) | 3 | 36,67 s | 53,82 s | — |
| Export 1:1 crop, après `veryfast` crf18 subme=1 | 3 | **13,49 s** | 19,51 s | **mur -63,2 %, CPU -63,7 %** |
| Fond flouté pleine résolution (source 1:1) | 2 | 23,21 s | 33,90 s | — |
| Fond flouté proxy /4 | 2 | **16,47 s** | 24,16 s | **mur -29,0 %, CPU -28,7 %** |

Le hit cache final existant (lookup+copie, ~0,01–0,04 s) n'est pas touché ;
le « chaud » ci-dessus est le niveau intermédiaire nouveau : re-rendre une
variante déjà segmentée coûte 0,31 s (concat copie + faststart + hash).

## Qualité vérifiée (sorties du run de référence)

| | Avant | Après |
|---|---|---|
| Format | 1080x1920, 30 fps, 15,10 s | 1080x1920, 30 fps, 15,10 s, 452 frames |
| Loudness mesurée | -13,82 LUFS, TP -1,71 | **-13,82 LUFS, TP -1,71** (identique) |
| SSIM hors bande caption vs source | 0,99360 | 0,99329 (Δ -0,00031, invisible) |
| Taille | 7 403 922 o | 7 548 676 o (+2,0 %) |
| SSIM pleine frame après vs avant | — | 0,9765 (écart = caption : position/wrap PIL vs libass, voir planche) |

Frames t=2/5/9/13 s extraites des deux sorties et comparées visuellement
(`bench-render-out/20261225-010749/planche-contact.jpg`, avant en haut,
après en bas) : image identique à l'œil ; caption après légèrement plus
basse/grande, wrap différent sur la scène 3 (« Captions et effets, sans /
régénérer »), lisibilité égale ou meilleure. Arabe vérifié visuellement
(RTL correct, RAQM). Crop 1:1 : SSIM après vs avant 0,9930, fichier -3,5 %.
Blur proxy : SSIM 0,9953 vs pleine résolution, fichier +4,9 %.

## Leviers appliqués (`shadowx_render.py`, nouveau)

1. **x264 `veryfast` + `subme=1`, crf inchangé** — le poste le plus cher de
   veryfast (subme=2). En mono-passe vidéo seule : CPU 34,8 → 25,2 s
   (-28 %), SSIM hors caption 0,99360 → 0,99334, taille +2 %. On garde
   cabac, trellis, mbtree, bframes (les couper gonfle le fichier, voir rejetés).
2. **Segments par scène en parallèle** (bornes en frames, concat en copie
   de flux), workers = cpu/2 par défaut (`SHADOWX_RENDER_WORKERS` pour forcer).
   Sur cette machine w2 ≈ w4 ; le parallélisme paiera plus sur plus de cœurs.
3. **Cache intermédiaire par segment** (`data/render-cache/segments/`,
   clé = hash source + frames + bandeaux + paramètres) : changer une
   caption ne ré-encode que son segment (5,67 s mesuré).
4. **Audio mezzanine cachée** (`data/render-cache/audio/`) : mix SFX +
   loudnorm -14 encodé une fois, réutilisé par toutes les variantes ;
   mux final en copie de flux + faststart.
5. **Captions pré-rendues en PNG** (bandeau bas, PIL+RAQM, wrap comme
   libass, cachées par contenu) incrustées par `overlay` **en yuv420**
   (bandeau `yuva420p`, `eof_action=repeat`, pas de `-loop`) :
   `format=auto` convertissait toute la frame en RGB (+~20 % CPU mesuré).
   Le strip seul n'est pas plus rapide que libass ; son intérêt est le
   cache par scène et l'overlay limité à la bande.
6. **Pas de ré-encodage inutile** : sans caption à incruster, vidéo copiée
   telle quelle (seul l'audio loudnorm/SFX est refait, depuis le cache).
7. **Fond flouté proxy** (`blur_bg_filter`) : blur sur image /4 puis
   upscale, au lieu de boxblur pleine résolution (-29 % mesuré).
8. **Export bicubic** (`export_filter_fast`) au lieu de lanczos : gain
   temps négligeable mesuré (~0–2 %, dans le bruit), SSIM 0,9945 vs
   lanczos — conservé, sans en faire un argument.

Intégration : `shadowx_content.render_demo` passe par `render_captioned`
(clé de cache final versionnée, loudnorm -14 désormais appliqué) ;
`shadowx_pro.ENCODE` = rapide (ancien `slow` crf16 conservé en
`ENCODE_MASTER`) ; `subme=1` ajouté dans `shadowx_improve`,
`shadowx_analyze`, `ui/shadowx_ui` (×2), `shadowx_metier`.

## Rejetés après mesure (exploration, 1 run chacun sauf mention)

- `superfast` crf18 : 20,3 s mais 17,8 Mo (×2,4) ; `ultrafast` crf16 :
  17,8 s mais 25,4 Mo. Qualité SSIM comparable, taille inacceptable.
- `mbtree=0:rc-lookahead=0` : fichier 7,0 → 11,3 Mo. `trellis=0`,
  `bframes=2:b-adapt=0`, `subme=0` : aucun gain net une fois l'overlay corrigé.
- `aq-mode=0:psy-rd=0:weightp=0` : fichier -34 % mais SSIM hors caption
  0,99207 vs 0,99360 — risque banding ciel, rejeté au nom de la qualité.
- crf19 + subme=1 : SSIM identique à crf20 sur cette source déjà
  compressée, mais +20 % de taille et +8 % CPU. crf20 retenu.
- Overlay `format=auto` + `-loop 1` : +~20 % CPU vs yuv420/eof_repeat.

## Tests

- Nouveaux : `tests/test_shadowx_render.py` (7 tests : paramètres, plan de
  segments en frames, strip wrap/cache/arabe, filtres, rendu synthétique +
  cache segments + 1 caption changée, copie sans caption) — OK, rejoués 2×.
- Non-régression : content, growth2, learn, metier, pro, qc, timeline OK
  (fichiers de tests à fonctions, lancés un par un) ; intégration
  `render_demo` FR (0,38 s chaud) et AR (20,2 s froid) vérifiée, loudness
  -13,82 LUFS les deux.
- `unittest discover` : 40 tests, **1 échec préexistant non lié** :
  `test_tags_durs_filtre_personnes_moment` attend 20 templates nature,
  l'index en contient 36 depuis le 24 déc. (test périmé, hors périmètre).

## Limites honnêtes

- Gain froid principal modeste (-19 %) : l'encodage 1080x1920 reste le
  plancher. Les gros gains sont sur les itérations (chaud 0,31 s,
  1 caption 5,67 s) et les exports `medium`→rapide (-63 %).
- Machine de mesure à quota ~1,5 CPU partagé avec d'autres agents :
  les temps mur absolus varieront ; l'ordre avant/après et les CPU sont stables.
- Cache segments/audio local uniquement, non partagé entre utilisateurs ;
  il grossit sans purge automatique (`data/render-cache/`, ~20 Mo après bench).
- Caption PIL ≠ libass au pixel près (position, wrap, taille) : équivalent
  visuel vérifié, pas identique. Mot-à-mot/ASS animé reste sur l'ancien chemin.
- `personalize_demo.py` (hors `shadowx-autonome/`, utilisé par le manager)
  n'est pas modifié : il garde boxblur pleine résolution + overlay
  `format` par défaut + veryfast subme=2. Appliquer `blur_bg_filter` +
  overlay yuv420 + subme=1 là-bas est le prochain gain probable, non mesuré ici.
- Les scripts `exports/*/build_*.py` (démos ponctuelles) ne sont pas touchés.
