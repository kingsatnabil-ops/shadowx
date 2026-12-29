#!/usr/bin/env python3
"""Équipe visuel — mesures pixels des 3 nouveaux styles (lecture seule
sur shadowx_styles.frame ; sorties préfixées equipe-visuel-*).
Métriques alignées shadowx_qc_visuel : analyse 360x640, MAD/changed
à +0,5 s, entropie, fond uni dominant, saturation, lapvar, luma.
+ géométrie déclarée dans le code (tailles visage/personnage)."""
import json, sys
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).parent
sys.path.insert(0, str(ROOT))
import shadowx_styles as S
from shadowx_qc_visuel import frame_metrics, _motion_pair, SEUILS

STYLES = ["sketch-darija", "melodrame-3d", "action"]
# géométrie lue dans frame() : (visage_larg_px, perso_haut_px, note)
GEO = {
 "sketch-darija": "Felfel tête 350x360 (32% larg, oreilles->y-330 soit ~760px haut total tête+oreilles), corps jusqu'à fy+430 ; Zina tête 260x260 (24%) ; centres x=390/760-830, y tête 760/850 (40-44% H)",
 "melodrame-3d": "fruit 300x380 (28% larg, 20% H), yeux 48px, robe ->cy+430 (perso ~715px=37% H) ; centres x=360/740, cy=760/735 (39% H) ; silhouette cliffhanger x760-1010 (zone droite)",
 "action": "Nour visage r=105 -> 210px (19% larg), perso ny-360..ny+430 = ~790px (41% H), bras écart max 545px ; robot 260x360 centre x~790 ; Nour x=330+90u",
}
out, thumbs = {}, []
for sid in STYLES:
    demo = S.DEMOS[sid]
    scenes = []
    for idx, sc in enumerate(demo["scenes"]):
        a = S.frame(sid, idx, 0.55, 1.0).resize((360, 640))
        b = S.frame(sid, idx, 0.55, 1.5).resize((360, 640))
        m = frame_metrics(np.asarray(a))
        mad, changed = _motion_pair(np.asarray(a), np.asarray(b))
        scenes.append({"role": sc[0], "layout": sc[1],
                       "mad_0p5s": round(mad, 2),
                       "changed_pct": round(changed * 100, 2),
                       "entropy": m["entropy"],
                       "dominant_share": m["dominant_share"],
                       "saturation": m["saturation"],
                       "colorfulness": m["colorfulness"],
                       "lapvar": m["lapvar"], "luma": m["luma_mean"],
                       "dark_frac": m["dark_frac"]})
        thumbs.append((sid, idx, sc[0],
                       S.frame(sid, idx, 0.55, 1.0).resize((270, 480))))
    med = lambda k: round(float(np.median([s[k] for s in scenes])), 3)
    plan = S.make_plan(sid, [2.6] * len(demo["scenes"]))
    out[sid] = {"palette": demo["palette"], "motion_declared": demo.get("motion"),
                "scene_min_dur": demo.get("scene_min_dur"),
                "fin_min_dur": demo.get("fin_min_dur"),
                "plan_total_s_voix2p6": round(sum(s["dur"] for s in plan["scenes"]), 2),
                "plan_durs": [s["dur"] for s in plan["scenes"]],
                "layouts_distincts": f"{len(set(s[1] for s in demo['scenes']))}/{len(demo['scenes'])}",
                "medianes": {k: med(k) for k in ("mad_0p5s", "changed_pct",
                             "entropy", "dominant_share", "saturation",
                             "colorfulness", "lapvar", "luma")},
                "scenes_en_mouvement": f"{sum(s['mad_0p5s']>=SEUILS['motion_mad_min'] or s['changed_pct']>=0.8 for s in scenes)}/{len(scenes)}",
                "geometrie_code": GEO[sid], "scenes": scenes}
# planche 3 lignes (styles) x 6 colonnes
sheet = Image.new("RGB", (270 * 6, 480 * 3 + 90), (18, 18, 24))
d = ImageDraw.Draw(sheet)
f = ImageFont.truetype(S.FONT_B, 26)
for r, sid in enumerate(STYLES):
    d.text((12, r * 510 + 4), sid, font=f, fill=(255, 220, 120))
    for sid2, idx, role, th in thumbs:
        if sid2 == sid:
            sheet.paste(th, (idx * 270, r * 510 + 36))
            d.text((idx * 270 + 8, r * 510 + 40), role, font=f,
                   fill=(255, 255, 255))
sheet.save(ROOT / "equipe-visuel-planche-3styles.jpg", quality=88)
(ROOT / "equipe-visuel-mesures.json").write_text(
    json.dumps(out, ensure_ascii=False, indent=1))
print(json.dumps(out, ensure_ascii=False, indent=1))
