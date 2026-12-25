# ShadowX Art — direction artistique + motion pro (2026-12-25)

Module : `shadowx_art.py` (nouveau, aucun fichier existant modifié).
Démo : `exports/art-demo/art-boutique-demo-9x16.mp4` (20,2 s, 1080×1920,
30 fps, lit musical existant, −14,11 LUFS mesuré) + planche
`exports/art-demo/planche-art-demo.jpg`. Tests : `tests/test_shadowx_art.py`
(15 tests). 0 €, rien publié, aucun asset tiers (PIL + ffmpeg, polices
locales Noto, QR segno vendoré BSD).

## Pourquoi la v2 faisait « basique » et ce qui change

| v2 | shadowx_art |
|---|---|
| DejaVu Sans Bold partout, 2 tailles | Serif display (Noto Serif Display Light/Medium + italique d'accent doré) + sans capitales espacées (tracking 6–10) + corps Light ; échelle `TYPE` 5 niveaux (168/118/84/46/34 px) |
| Fond crème plat | Dégradé vertical + halo radial + grain statique léger + grande lettre filigrane en contre-parallaxe |
| Photo carrée centrée, cadre doré 4 px | Arche (haut arrondi), split éditorial, duo chevauchant, détail recadré, vignette circulaire ; ombre douce, cadre fin décalé +20 px, étalonnage chaud unifié |
| Logo ML + nom en haut, identique partout | Monogramme double anneau auto-dimensionné, wordmark espacé, label vertical latéral, numéro de scène, filet de progression 01/06 |
| Texte statique, coupes franches | Entrées en cascade (fade + slide ≤ 24 px + scale, easings out_cubic/out_back), filets qui se dessinent, badge prix sceau en pop, Ken Burns ≤ 3 %, parallaxe fond/filigrane/photo |
| — | Transitions 0,30 s : `wipe` diagonal flouté, `curtain` (rideau + filets dorés), `arch_morph` (arche qui s'ouvre), `fade` |

## Thèmes (`THEMES`, `get_theme(nom)`)

- `ivoire-prune` — évolution Maison Lina (crème/prune/doré), arche.
- `noir-or` — luxe sombre bijoux/soirée, arche.
- `sauge-atelier` — artisanat/beauté naturelle, coins doux.
- `terracotta-sable` — cuir/mode/artisanat marocain, arche.

Chaque thème : `bg_top/bg_bottom, ink, ink_soft, accent, soft, ghost,
on_accent, shape, dark`. Contraste encre/fond testé (Δ luminance > 90).

## Règles typo / composition

- Jamais de bloc noir/opaque : sprites texte RGBA transparents (testé).
- Zones sûres 9:16 (`SAFE`) : marges 72 px, haut 150, **bas 340 réservé**
  (légende TikTok/Reels), rail droit 150. Contenu essentiel entre
  y=104 et y≈1560 ; progression à y=1800 (décorative, hors zone critique).
- Hiérarchie : eyebrow espacé → titre serif (1 mot en italique doré) →
  filet → corps Light. Prix en serif monumental (150–196 px) ou sceau.
- Arabe : rôles `arabic`/`arabic_med` (Noto Kufi Arabic locale) prévus
  dans `FONT_FILES` ; shaping RTL non géré par ce module (passer par
  RAQM/`layout_engine` côté intégrateur si texte arabe incrusté).

## Motion borné et QC commerce (point d'attention intégrateur)

Plafonnés dans le code, pas seulement déclarés : zoom Ken Burns ≤ 3 %
(`ken_burns` plafonne même si on demande plus), transitions ≤ 0,30 s,
slide texte ≤ 24 px, entrées ≤ 0,55 s puis **texte parfaitement
statique** (aucun défilement).

✅ Assouplissement v3 fait (25 déc. 2026, intégrateur vague 2) :
`shadowx_qc.qc_commerce` autorise `moving_text=True` si et seulement si
l'entrée bornée est déclarée et plafonnée (`text_motion=
"fade_slide_scale"`, `max_slide_px` ≤ 24, `entrance_dur` ≤ 0,55,
`then_static=True`, émis par `qc_animation_block`) ; défilement,
hors-plafond ou non-déclaré restent bloqués (test
`test_entree_texte_bornee_v3`). Voir V3.md.

## Brancher dans le rendu boutique v3

```python
from shadowx_art import (build_boutique_demo, render_video,
                         qc_animation_block, get_theme, Scene,
                         headline_sprite, price_badge_sprite, monogram_sprite)

scenes = build_boutique_demo(
    photos=[p["path"] for p in req["product_photos"]],  # 4 vues réelles
    theme_name="ivoire-prune", brand=req["brand"],
    product=req["product"], price=req["price"], url=req["url"],
    specs=tuple(req["specs"]))
# plan QC : remplacer le bloc animation de build_plan par
plan["commerce"]["animation"] = qc_animation_block(text_motion="fade")
render_video(scenes, out, fps=30, audio=bed_wav, text_motion="fade")
```

Paramètres exacts démo : 6 scènes 3,6/3,2/3,4/3,6/3,0/3,4 s = 20,2 s ;
transitions wipe/curtain/arch_morph/wipe/fade (0,30 s, prises sur la fin
de la scène sortante) ; CRF 18 veryfast ; audio loudnorm I=−14 TP=−1,5.
CLI : `python3 shadowx_art.py --theme noir-or --photos a.jpg,b.jpg,c.jpg,d.jpg
--audio lit.wav --out exports/art-demo/x.mp4 [--text-motion fade]`.

Pour la v3 complète (voix + 8 scènes QC) : réutiliser `Scene/PhotoLayer/
Layer` scène par scène en gardant les durées voix de `shadowx_boutique`
et la fin ≥ 4 s ; `build_boutique_demo` est le storyboard de référence
visuelle, pas un remplacement du pipeline voix/QC/manifeste.

## Limites honnêtes

- Rendu PIL frame par frame : ~80 s pour 20,2 s sur ce CPU partagé
  (606 frames) — plus lent que les cartes statiques v2 ; cache segment
  (`shadowx_render`) à brancher si volume.
- Photos 800×800 d'origine : nettes en arche 620 px, le détail recadré
  (scène 4) est le maximum sans flou visible ; photos ≥ 1200 px
  recommandées pour split/détail.
- Fond photo blanc d'origine conservé (pas de détourage) : l'arche +
  ombre le rendent éditorial, un vrai détourage produit irait plus loin.
- Pas de voix dans la démo (lit musical seul) ; synchro voix = v3.
