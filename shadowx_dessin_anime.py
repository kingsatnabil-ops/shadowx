#!/usr/bin/env python3
"""ShadowX — dessin animé original « Milo et Louna » (FR, 9:16).

Personnages 100 % originaux dessinés en code (Pillow) : Milo le petit
hérisson au foulard turquoise, Louna la luciole. Aucun personnage,
asset ou clip tiers. Pipeline ShadowX : storyboard + QC bloquant +
auto-learn (shadowx_content / shadowx_qc / shadowx_learn) AVANT rendu,
voix Edge FR par personnage (shadowx_voice), musique originale
synthétisée (shadowx_audio_pro), SFX du catalogue MIT, loudnorm
-14 LUFS / TP -1,5. Rien n'est publié : export local seulement.
Limite droits : voix Edge = service Microsoft non officiel, usage
commercial bloqué au manifeste (comme le reste de ShadowX).
"""
import json, math, re, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).parent
sys.path.insert(0, str(ROOT))
from shadowx_episode import (CONFIG, EPISODE_FORMS, episode_from_form,
                             make_preview, assert_pre_encode)
OUT = ROOT / "exports" / "dessin-anime-milo-louna-v2"
VOIX_SRC = ROOT / "exports" / "dessin-anime-milo-louna" / "voix"  # voix v1 réutilisées (cache)
VOIX_DIR = VOIX_SRC
W, H, FPS = CONFIG.width, CONFIG.height, CONFIG.fps  # config unique
EPISODE_TITLE, EPISODE_SUBTITLE, PROP_KIND = "Milo et Louna", "La pomme perdue", "pomme"
FONT_B = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
INK = (58, 36, 28)

# ------------------------------------------------------------------ script --
# Dialogues d'abord : répliques courtes, mini-histoire complète
# (perte -> aide -> recherche -> trouvaille -> partage -> fin).
SCENES = [
    {"visual": "Milo court après sa pomme qui roule dans la prairie, Louna vole au-dessus",
     "tags": ["milo", "louna", "pomme", "prairie"], "sfx": "whoosh_fast",
     "caption_ar": "ميلو يركض وراء تفاحته", "layout": "course-prairie", "time_of_day": "jour"},
    {"visual": "La pomme disparaît dans un buisson, Milo est triste, Louna arrive en brillant",
     "tags": ["milo", "louna", "pomme", "buisson"], "sfx": "pop",
     "caption_ar": "اختفت التفاحة في الشجيرة", "layout": "buisson-triste", "time_of_day": "apres-midi"},
    {"visual": "Au crépuscule, Louna éclaire le chemin et Milo la suit",
     "tags": ["milo", "louna", "lumiere", "chemin"], "sfx": "sparkle",
     "caption_ar": "اتبع نوري", "layout": "chemin-lumiere", "time_of_day": "crepuscule"},
    {"visual": "Les feuilles s'écartent, la pomme brille dans le buisson, Milo saute de joie",
     "tags": ["milo", "louna", "pomme", "buisson"], "sfx": "ding",
     "caption_ar": "وجدها ميلو", "layout": "trouvaille-gros-plan", "time_of_day": "nuit"},
    {"visual": "Sur une couverture, Milo partage la pomme en deux avec Louna, cœurs",
     "tags": ["milo", "louna", "pomme", "partage"], "sfx": "pop_hi",
     "caption_ar": "نتقاسم التفاحة", "layout": "pique-nique-aube", "time_of_day": "aube"},
    {"visual": "Coucher de soleil, Milo et Louna saluent, fin claire",
     "tags": ["milo", "louna", "soleil", "fin"], "sfx": "win",
     "caption_ar": "إلى اللقاء", "layout": "salut-soleil", "time_of_day": "coucher-soleil"},
]
# LINES = source unique des dialogues (formulaire 4 champs -> LINES ->
# voix + captions + storyboard en dérivent, aucune copie de texte).
LINES = episode_from_form(EPISODE_FORMS[0])["lines"]
for _s, _lines in zip(SCENES, LINES):
    _s["lines"] = _lines
VOICES = {"milo": ("fr-FR-EloiseNeural", "+8%"),    # voix jeune, vive
          "louna": ("fr-FR-DeniseNeural", "+12%")}  # voix claire, pétillante
NAMES = {"milo": "Milo", "louna": "Louna"}


def ffprobe_dur(p):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries",
                        "format=duration", "-of", "csv=p=0", str(p)],
                       capture_output=True, text=True)
    return float(r.stdout.strip())


def synth_lines(scenes_src=None, voix_dir=None):
    from shadowx_voice import synthesize
    jobs = []
    for i, s in enumerate(scenes_src or SCENES):
        for j, (who, text) in enumerate(s["lines"]):
            jobs.append((i, j, who, text))
    def one(job):
        i, j, who, text = job
        p = (voix_dir or VOIX_SRC) / f"s{i+1}-{j+1}-{who}.mp3"
        p.parent.mkdir(parents=True, exist_ok=True)
        if not p.exists() or p.stat().st_size < 2000:
            voice, rate = VOICES[who]
            synthesize(text, "fr", p, voice=voice, rate=rate)
        return i, j, ffprobe_dur(p), p
    with ThreadPoolExecutor(max_workers=4) as ex:
        res = list(ex.map(one, jobs))
    durs = {(i, j): d for i, j, d, _ in res}
    return durs


def build_timeline(durs, scenes_src=None):
    """Durées de scènes calées sur les voix (jamais de voix coupée)."""
    scenes, t = [], 0.0
    src = scenes_src or SCENES
    for i, s in enumerate(src):
        lines, lt = [], t + (1.15 if i == 0 else 0.3 if i == len(src)-1 else 0.45)
        for j, (who, text) in enumerate(s["lines"]):
            d = durs[(i, j)]
            lines.append({"who": who, "text": text, "start": round(lt, 3),
                          "dur": round(d, 3)})
            lt += d + (0.2 if i == len(src)-1 else 0.35)
        dur = min(6.0, max(4.4, (lt - t) + 0.55))
        if i == len(src) - 1:
            dur = max(dur, 5.2)
        scenes.append({**s, "start": round(t, 3), "dur": round(dur, 3),
                       "lines_timed": lines})
        t += dur
    return scenes, round(t, 3)


def storyboard_qc(scenes, total, title=None, objet="pomme"):
    from shadowx_content import make_storyboard, qc_storyboard
    voice_end = max(l["start"] + l["dur"] for s in scenes
                    for l in s["lines_timed"])
    sb_scenes = []
    for s in scenes:
        # une seule réplique affichée à la fois (QC : 1 couche, <=48 car.)
        cap = max((f"{NAMES[l['who']]} : {l['text']}"
                   for l in s["lines_timed"]), key=len)
        if s is scenes[-1]:
            cap = f"{NAMES['milo']} et {NAMES['louna']}\n{s['lines_timed'][-1]['text']}"
        sb_scenes.append({
            "dur": s["dur"], "visual": s["visual"],
            "caption_fr": cap[:90], "caption_ar": s["caption_ar"],
            "sfx": s["sfx"], "visual_tags": s["tags"],
            "text": cap, "layer": "caption",
            "layout": s["layout"], "time_of_day": s["time_of_day"],
            "motion": {"parallax": True, "squash_stretch": True,
                       "intensity": 0.35},
            "safe_box": {"margin_l": 80, "margin_r": 140,
                         "margin_top": 160},
            "voice": " ".join(l["text"] for l in s["lines_timed"])})
    plan = {
        "subject_tags": ["milo", "louna", objet, "buisson", "prairie",
                         "lumiere", "chemin", "partage", "soleil", "fin"],
        "brand": "ShadowX",
        "styles": [{"font": "DejaVu Sans", "size": CONFIG.caption_font_px,
                    "color": "&H00FFFFFF", "outline": 2,
                    "margin_l": 60, "margin_r": 140, "margin_v": CONFIG.caption_bottom_margin_px,
                    "alignment": 2}],
        "grade": {"id": "cartoon-chaud", "saturation": 1.05,
                  "brightness": 0.0},
        "audio_dur": total, "video_dur": total,
        "voice_end": round(voice_end, 3),
        "loudnorm": {"I": int(CONFIG.loudnorm_i), "TP": CONFIG.loudnorm_tp},
        "vertical": "dessin_anime", "niveau": "cartoon-v2",
        "cartoon": {
            "halo_max_alpha": CONFIG.halo_max_alpha, "halo_max_radius_px": 240,
            "halo_cumulative_alpha": CONFIG.halo_cumulative_alpha,
            "caption": {"dark_block": False, "font_px": CONFIG.caption_font_px,
                        "bottom_margin_px": CONFIG.caption_bottom_margin_px,
                        "speaker_dot_overlap": False},
            "time_progression_declared": True,
            "mouth_sync": "word_timings",
            "music_ambiance": CONFIG.music_ambiance,
            "transition_dur": CONFIG.transition_dur, "sfx_per_scene_min": 1,
            "hook": {"title_at_s": 0.0, "title_dur_s": 1.0}},
    }
    sb = make_storyboard(title or "Milo et Louna — dessin animé ShadowX v2",
                         "modern-fr", sb_scenes, plan=plan)
    errs = qc_storyboard(sb)   # inclut qc_plan + auto-learn bloquant
    return sb, errs


# ------------------------------------------------------------------ dessin --
def lerp(a, b, u):
    return a + (b - a) * u


def ease(u):
    return u * u * (3 - 2 * u)


def font(size):
    return ImageFont.truetype(FONT_B, size)


PALETTES = [  # (ciel haut, ciel bas, colline loin, colline près, sol)
    ((135, 206, 250), (220, 245, 255), (140, 210, 140), (95, 185, 105), (80, 170, 90)),
    ((150, 200, 245), (255, 240, 210), (130, 200, 135), (90, 180, 100), (75, 165, 88)),
    ((70, 80, 160), (250, 170, 120), (70, 110, 110), (55, 130, 95), (48, 120, 85)),
    ((90, 100, 180), (255, 190, 140), (80, 125, 115), (60, 140, 100), (52, 128, 90)),
    ((150, 170, 235), (255, 205, 180), (150, 190, 150), (105, 180, 115), (88, 168, 98)),  # aube (progression déclarée)
    ((255, 150, 110), (255, 220, 170), (200, 140, 130), (150, 165, 110), (120, 160, 95)),
]
GROUND = 1440


WINTER_PALETTES = [  # Noël : nuit bleue, neige
    ((45, 60, 130), (170, 190, 235), (120, 150, 200), (90, 130, 180), (235, 242, 252)),
    ((40, 55, 125), (160, 180, 230), (115, 145, 195), (85, 125, 175), (232, 240, 250)),
    ((30, 42, 105), (120, 145, 210), (95, 125, 180), (70, 110, 165), (228, 237, 248)),
    ((28, 40, 100), (115, 140, 205), (90, 120, 175), (66, 105, 160), (226, 235, 247)),
    ((35, 48, 115), (140, 165, 220), (105, 135, 190), (78, 118, 172), (230, 239, 250)),
    ((32, 45, 110), (150, 175, 225), (110, 140, 192), (82, 122, 175), (233, 241, 251)),
]


def is_winter():
    return PROP_KIND.lower() in {"étoile", "etoile"}


def background(idx, t, cam=0.0):
    top, bot, far, near, ground = (WINTER_PALETTES if is_winter()
                                   else PALETTES)[idx]
    img = Image.new("RGB", (W, H))
    d = ImageDraw.Draw(img, "RGBA")
    for y in range(0, H, 4):
        u = y / H
        d.rectangle([0, y, W, y + 4],
                    fill=tuple(int(lerp(top[k], bot[k], u)) for k in range(3)))
    # soleil / lune (Noël : lune + étoiles toute la nuit)
    if idx in (2, 3) or is_winter():
        d.ellipse([790, 150, 950, 310], fill=(255, 246, 200))
        d.ellipse([750, 130, 910, 290], fill=tuple(
            int(lerp(top[k], bot[k], 0.12)) for k in range(3)))
        for i in range(46):  # étoiles qui scintillent
            x = (i * 173) % W; y = 90 + (i * 211) % 620
            r = 3 + 2.5 * (0.5 + 0.5 * math.sin(t * 2.4 + i * 1.7))
            d.ellipse([x - r, y - r, x + r, y + r], fill=(255, 255, 230, 220))
    else:
        sx, sy = (860, 240) if idx < 5 else (540, 560)
        for r, a in ((150, 45), (118, 70)):
            d.ellipse([sx - r, sy - r, sx + r, sy + r], fill=(255, 220, 90, a))
        d.ellipse([sx - 88, sy - 88, sx + 88, sy + 88], fill=(255, 214, 80))
    # nuages qui dérivent
    for i, (cx, cy, s) in enumerate([(240, 260, 1.0), (700, 420, 0.7),
                                     (420, 150, 0.55)]):
        x = (cx + t * (14 + 6 * i)) % (W + 420) - 210
        col = (255, 255, 255, 215) if idx not in (2, 3) else (200, 205, 235, 150)
        for dx, dy, r in ((0, 0, 78), (-72, 16, 56), (74, 14, 60), (0, 26, 66)):
            d.ellipse([x + (dx - r) * s, cy + (dy - r * 0.62) * s,
                       x + (dx + r) * s, cy + (dy + r * 0.62) * s], fill=col)
    # collines + sol
    d.ellipse([-420 - cam * 0.25, 980, 760 - cam * 0.25, 1560], fill=far)
    d.ellipse([380 - cam * 0.55, 1040, 1520 - cam * 0.55, 1620], fill=near)
    d.rectangle([0, GROUND, W, H], fill=ground)
    d.ellipse([-300, GROUND - 130, 1380, GROUND + 190], fill=ground)
    # arbres (Noël : sapins enneigés)
    for tx, ts in ((90 - cam * 0.8, 1.0), (985 - cam * 0.8, 0.85)):
        if is_winter():
            sapin(d, tx, GROUND, 0.62 * ts, t, star=False, garland=False)
            continue
        d.rectangle([tx - 16 * ts, 1080, tx + 16 * ts, GROUND], fill=(120, 80, 50))
        for dx, dy, r in ((0, 0, 120), (-85, 55, 88), (85, 55, 88)):
            d.ellipse([tx + (dx - r) * ts, 960 + (dy - r) * ts,
                       tx + (dx + r) * ts, 960 + (dy + r) * ts],
                      fill=tuple(max(0, c - 25) for c in near))
    if is_winter():  # neige au sol qui scintille, pas de fleurs
        for i in range(40):
            x = (i * 137) % W; y = GROUND + 40 + (i * 89) % 330
            r = 4 + 3 * (0.5 + 0.5 * math.sin(t * 2.6 + i * 1.9))
            d.ellipse([x - r, y - r, x + r, y + r], fill=(255, 255, 255))
        return img
    # fleurs + herbe qui ondule
    for i in range(26):
        x = (i * 149) % W; y = GROUND + 60 + (i * 97) % 300
        sway = 5 * math.sin(t * 2 + i)
        d.line([x, y, x + sway, y - 34], fill=(50, 140, 70), width=5)
        col = [(255, 120, 160), (255, 210, 80), (255, 255, 255),
               (190, 140, 255)][i % 4]
        for a in range(5):
            px = x + sway + 11 * math.cos(a * 1.257)
            py = y - 40 + 11 * math.sin(a * 1.257)
            d.ellipse([px - 9, py - 9, px + 9, py + 9], fill=col)
        d.ellipse([x + sway - 7, y - 47, x + sway + 7, y - 33],
                   fill=(255, 180, 60))
    for i in range(34):  # premier plan parallaxe (brins bas, hors caption)
        x = (i * 97 - cam * 1.6) % (W + 80) - 40
        sway = 7 * math.sin(t * 2.4 + i * 1.3)
        d.line([x, H, x + sway, H - 95 - (i % 5) * 16],
               fill=(42, 125, 62), width=7)
    return img


def bush(d, x, y, s, shake=0.0, open_u=0.0):
    cols = [(52, 140, 80), (66, 160, 92), (44, 125, 70)]
    blobs = [(-150, 0, 130), (0, -70, 155), (150, 0, 130),
             (-80, 45, 115), (85, 45, 115), (0, 30, 130)]
    for i, (dx, dy, r) in enumerate(blobs):
        spread = open_u * (90 if dx else 0) * (1 if dx > 0 else -1)
        cx = x + (dx + spread) * s + shake * math.sin(i * 2.1)
        cy = y + dy * s
        d.ellipse([cx - r * s, cy - r * s, cx + r * s, cy + r * s],
                  fill=cols[i % 3], outline=(35, 100, 55), width=6)
    for i in range(9):  # baies
        bx = x + ((i * 83) % 300 - 150) * s
        by = y + ((i * 57) % 150 - 80) * s
        d.ellipse([bx - 11, by - 11, bx + 11, by + 11], fill=(235, 80, 110))


def apple(d, x, y, r, rot=0.0, half=0):
    if half:
        d.pieslice([x - r, y - r, x + r, y + r],
                   90 if half < 0 else 270, 270 if half < 0 else 90,
                   fill=(225, 45, 55), outline=INK, width=6)
        d.ellipse([x - r * 0.32, y - r * 0.55, x + r * 0.32, y + r * 0.55],
                  fill=(255, 240, 205))
        d.ellipse([x - 9, y - 16, x + 9, y + 16], fill=(90, 55, 30))
        return
    d.ellipse([x - r, y - r * 0.92, x + r, y + r], fill=(228, 48, 58),
              outline=INK, width=7)
    d.ellipse([x - r * 0.62, y - r * 0.62, x - r * 0.18, y - r * 0.12],
              fill=(255, 150, 150))
    sx = x + math.sin(rot) * r * 0.3
    d.line([x, y - r * 0.85, sx, y - r * 1.35], fill=(110, 70, 35), width=13)
    lx, ly = sx + r * 0.42, y - r * 1.28
    d.ellipse([lx - r * 0.45, ly - r * 0.2, lx + r * 0.45, ly + r * 0.2],
              fill=(70, 185, 90), outline=INK, width=5)


def star(d, x, y, r, rot=0.0):
    pts = []
    for i in range(10):
        a = -math.pi / 2 + rot + i * math.pi / 5
        rr = r if i % 2 == 0 else r * 0.48
        pts.append((x + rr * math.cos(a), y + rr * math.sin(a)))
    d.polygon(pts, fill=(255, 205, 55), outline=(190, 130, 20))
    d.ellipse([x - r * 0.22, y - r * 0.22, x + r * 0.22, y + r * 0.22],
              fill=(255, 240, 170))


def sapin(d, x, ground_y, s, t=0.0, star=False, garland=True):
    """Sapin de Noël : 3 étages, neige, guirlande clignotante, étoile."""
    d.rectangle([x - 26 * s, ground_y - 90 * s, x + 26 * s, ground_y],
                fill=(110, 72, 42), outline=INK, width=5)
    for i, (w, top) in enumerate(((300, -430), (245, -610), (180, -770))):
        yb = ground_y + top * s + 300 * s
        d.polygon([(x - w * s, yb), (x + w * s, yb),
                   (x, ground_y + top * s)],
                  fill=(38, 125, 72) if i % 2 == 0 else (46, 145, 82),
                  outline=(26, 92, 52))
        d.polygon([(x - w * 0.55 * s, yb - 120 * s),
                   (x + w * 0.55 * s, yb - 120 * s),
                   (x, ground_y + top * s)],
                  fill=(240, 246, 252))  # neige sur l'étage
    if garland:
        cols = [(255, 80, 90), (255, 210, 80), (90, 200, 255),
                (255, 140, 220), (140, 255, 170)]
        for i in range(22):
            u = i / 21
            gx = x + math.sin(u * math.pi * 5) * (250 - 150 * u) * s
            gy = ground_y - (170 + 560 * u) * s
            on = 0.5 + 0.5 * math.sin(t * 4 + i * 1.7)
            r = (9 + 6 * on) * s
            d.ellipse([gx - r, gy - r, gx + r, gy + r],
                      fill=cols[i % len(cols)])
    if star:
        globals()["star"](d, x, ground_y - 815 * s, 62 * s)


def prop_draw(d, x, y, r, rot=0.0, half=0):
    """Objet de l'épisode (formulaire) : pomme / graine / ballon / étoile."""
    if PROP_KIND.lower() in {"étoile", "etoile"}:
        star(d, x, y, r, rot=rot)
        return
    if PROP_KIND == "graine":
        d.ellipse([x - r * 0.72, y - r, x + r * 0.72, y + r],
                  fill=(150, 95, 55), outline=INK, width=6)
        d.line([x, y - r * 0.8, x, y - r * 1.45], fill=(70, 160, 80), width=10)
        d.ellipse([x - r * 0.55, y - r * 1.65, x, y - r * 1.25],
                  fill=(90, 200, 110), outline=INK, width=4)
        d.ellipse([x, y - r * 1.65, x + r * 0.55, y - r * 1.25],
                  fill=(70, 185, 90), outline=INK, width=4)
        if half:
            d.ellipse([x - r * 0.3, y - r * 0.45, x + r * 0.3, y + r * 0.45],
                      fill=(255, 240, 205))
        return
    if PROP_KIND == "ballon":
        d.ellipse([x - r * 0.85, y - r, x + r * 0.85, y + r * 0.75],
                  fill=(70, 160, 255), outline=INK, width=6)
        d.ellipse([x - r * 0.5, y - r * 0.7, x - r * 0.12, y - r * 0.2],
                  fill=(190, 225, 255))
        d.polygon([(x - 12, y + r * 0.75), (x + 12, y + r * 0.75),
                   (x, y + r * 0.95)], fill=(50, 120, 220), outline=INK)
        d.line([x, y + r * 0.95, x + 18, y + r * 1.5],
               fill=INK, width=5)
        return
    apple(d, x, y, r, rot=rot, half=half)


def heart(d, x, y, s, col=(255, 105, 150)):
    d.ellipse([x - s, y - s * 0.75, x, y + s * 0.25], fill=col)
    d.ellipse([x, y - s * 0.75, x + s, y + s * 0.25], fill=col)
    d.polygon([(x - s * 0.92, y), (x + s * 0.92, y), (x, y + s * 1.25)],
              fill=col)


def milo(img, x, ground_y, s, t, mood="happy", mouth=0.0, walk=0.0,
         wave=0.0, jump=0.0):
    d = ImageDraw.Draw(img, "RGBA")
    bob = abs(math.sin(walk)) * 22 * s if walk else 4 * math.sin(t * 2.2) * s  # squash/stretch course
    y = ground_y - jump - bob
    # ombre composée (pas un disque noir plein)
    overlay = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(overlay).ellipse(
        [x - 150 * s, ground_y - 26 * s, x + 150 * s, ground_y + 26 * s],
        fill=(0, 0, 0, 55))
    img.alpha_composite(overlay)
    d = ImageDraw.Draw(img, "RGBA")
    # pieds
    for side in (-1, 1):
        lift = max(0, math.sin(walk + (0 if side < 0 else math.pi))) * 34 * s if walk else 0
        fx = x + side * 72 * s + (math.cos(walk + (0 if side < 0 else math.pi)) * 30 * s if walk else 0)
        d.ellipse([fx - 52 * s, y - 34 * s - lift, fx + 58 * s, y + 8 * s - lift],
                  fill=(150, 95, 55), outline=INK, width=6)
    cy = y - 250 * s  # centre corps
    # piquants (triangles autour du dos)
    for i in range(15):
        a = math.pi * (0.62 + 1.05 * i / 14)  # arc arrière/gauche-haut
        bx, by = x + math.cos(a) * 185 * s, cy + math.sin(a) * 205 * s
        tx, ty = x + math.cos(a) * 268 * s, cy + math.sin(a) * 292 * s
        px, py = -math.sin(a) * 42 * s, math.cos(a) * 42 * s
        d.polygon([(bx + px, by + py), (bx - px, by - py), (tx, ty)],
                  fill=(122, 78, 45), outline=INK)
    d.ellipse([x - 205 * s, cy - 225 * s, x + 205 * s, cy + 235 * s],
              fill=(168, 112, 64), outline=INK, width=8)
    # ventre + visage crème
    d.ellipse([x - 105 * s, cy + 30 * s, x + 135 * s, cy + 225 * s],
              fill=(255, 232, 195))
    fx, fy = x + 62 * s, cy - 88 * s
    d.ellipse([fx - 138 * s, fy - 128 * s, fx + 148 * s, fy + 138 * s],
              fill=(255, 236, 205), outline=INK, width=7)
    # oreille
    d.ellipse([fx - 118 * s, fy - 168 * s, fx - 38 * s, fy - 92 * s],
              fill=(168, 112, 64), outline=INK, width=6)
    d.ellipse([fx - 96 * s, fy - 146 * s, fx - 58 * s, fy - 108 * s],
              fill=(255, 180, 175))
    # foulard turquoise + pan qui flotte
    flut = 16 * math.sin(t * 5) * s
    d.polygon([(fx - 128 * s, fy + 108 * s), (fx - 235 * s, fy + 165 * s + flut),
               (fx - 150 * s, fy + 205 * s + flut), (fx - 88 * s, fy + 140 * s)],
              fill=(35, 190, 190), outline=INK)
    d.rounded_rectangle([fx - 140 * s, fy + 92 * s, fx + 140 * s, fy + 152 * s],
                        28 * s, fill=(45, 205, 200), outline=INK, width=6)
    # bras
    arm_swing = math.sin(walk) * 0.5 if walk else 0.12 * math.sin(t * 2.2)
    for side, ang in ((-1, 0.7 + arm_swing), (1, 0.7 - arm_swing)):
        if wave and side > 0:
            ang = -2.35 + 0.45 * math.sin(t * 9)
        sx0, sy0 = x + side * 150 * s, cy + 55 * s
        hx, hy = sx0 + math.sin(ang) * side * 130 * s, sy0 + math.cos(ang) * 130 * s
        if wave and side > 0:
            hx, hy = sx0 + 95 * s, sy0 - 165 * s + 26 * math.sin(t * 9) * s
        d.line([sx0, sy0, hx, hy], fill=(150, 95, 55), width=int(42 * s))
        d.ellipse([hx - 34 * s, hy - 34 * s, hx + 34 * s, hy + 34 * s],
                  fill=(255, 232, 195), outline=INK, width=5)
    # yeux (clignement), museau, bouche
    blink = (t % 3.1) < 0.11
    for ex in (fx - 48 * s, fx + 58 * s):
        if mood == "sad":
            d.arc([ex - 30 * s, fy - 62 * s, ex + 30 * s, fy - 2 * s],
                  200, 340, fill=INK, width=int(9 * s))
        elif blink:
            d.line([ex - 26 * s, fy - 34 * s, ex + 26 * s, fy - 34 * s],
                   fill=INK, width=int(9 * s))
        else:
            d.ellipse([ex - 27 * s, fy - 66 * s, ex + 27 * s, fy - 6 * s],
                      fill=(45, 32, 28))
            d.ellipse([ex - 8 * s, fy - 58 * s, ex + 12 * s, fy - 38 * s],
                      fill=(255, 255, 255))
    if mood == "sad":  # sourcils tombants + larme
        d.line([fx - 82 * s, fy - 92 * s, fx - 22 * s, fy - 72 * s],
               fill=INK, width=int(10 * s))
        d.line([fx + 92 * s, fy - 92 * s, fx + 32 * s, fy - 72 * s],
               fill=INK, width=int(10 * s))
        ty = fy + 6 * s + ((t * 90) % 70) * s
        d.ellipse([fx + 78 * s, ty, fx + 98 * s, ty + 30 * s],
                  fill=(120, 200, 255))
    d.ellipse([fx + 88 * s, fy - 6 * s, fx + 140 * s, fy + 38 * s],
              fill=(70, 45, 40))  # truffe
    d.ellipse([fx - 112 * s, fy + 34 * s, fx - 52 * s, fy + 72 * s],
              fill=(255, 170, 165, 190))  # joue
    mx, my = fx + 52 * s, fy + 62 * s
    if mouth > 0.05:
        mh = (14 + 30 * mouth) * s
        d.ellipse([mx - 34 * s, my - mh / 2, mx + 40 * s, my + mh],
                  fill=(140, 55, 55), outline=INK, width=5)
        d.ellipse([mx - 18 * s, my + mh * 0.35, mx + 24 * s, my + mh * 0.92],
                  fill=(255, 140, 150))
    elif mood == "sad":
        d.arc([mx - 36 * s, my + 6 * s, mx + 40 * s, my + 58 * s],
              200, 340, fill=INK, width=int(9 * s))
    else:
        d.arc([mx - 40 * s, my - 34 * s, mx + 44 * s, my + 34 * s],
              15, 150, fill=INK, width=int(9 * s))


def louna(img, x, y, s, t, mouth=0.0, wave=0.0, glow=1.0):
    d = ImageDraw.Draw(img, "RGBA")
    bob = 14 * math.sin(t * 3.1) * s
    y += bob
    # halo lumineux pulsant
    pulse = 0.85 + 0.15 * math.sin(t * 4)
    overlay = Image.new("RGBA", img.size, (0, 0, 0, 0))
    od = ImageDraw.Draw(overlay)
    for r, a in ((240, 4), (205, 7), (175, 11), (150, 17), (128, 26)):
        rr = r * s * pulse * glow  # halo doux composé, cumul <=0,35
        od.ellipse([x - rr, y - rr, x + rr, y + rr],
                   fill=(255, 235, 140, int(a * glow)))
    img.alpha_composite(overlay)
    d = ImageDraw.Draw(img, "RGBA")
    # ailes qui battent
    flap = math.sin(t * 26) * 0.55
    for side in (-1, 1):
        wing = Image.new("RGBA", (340, 240), (0, 0, 0, 0))
        wd = ImageDraw.Draw(wing)
        wd.ellipse([20, 30, 320, 210], fill=(205, 240, 255, 165),
                   outline=(140, 200, 235, 220), width=6)
        wd.line([40, 120, 300, 80], fill=(140, 200, 235, 160), width=5)
        wing = wing.resize((int(340 * s), int(240 * s)))
        wing = wing.rotate(side * (28 + 26 * flap), expand=True,
                           resample=Image.BICUBIC)
        if side < 0:
            wing = wing.transpose(Image.FLIP_LEFT_RIGHT)
        img.alpha_composite(wing, (int(x + side * 40 * s - wing.width / 2
                                        + side * 95 * s),
                                   int(y - 150 * s - wing.height / 2)))
    d = ImageDraw.Draw(img, "RGBA")
    # jambes pendantes + chaussures
    for side in (-1, 1):
        swing = 12 * math.sin(t * 3.1 + side) * s
        d.line([x + side * 42 * s, y + 168 * s,
                x + side * 56 * s + swing, y + 248 * s],
               fill=(255, 214, 150), width=int(30 * s))
        d.ellipse([x + side * 56 * s + swing - 36 * s, y + 238 * s,
                   x + side * 56 * s + swing + 44 * s, y + 282 * s],
                  fill=(150, 95, 220), outline=INK, width=5)
    # robe violette + ventre lumineux
    d.polygon([(x - 88 * s, y - 30 * s), (x + 88 * s, y - 30 * s),
               (x + 138 * s, y + 185 * s), (x - 138 * s, y + 185 * s)],
              fill=(155, 105, 225), outline=INK)
    d.ellipse([x - 62 * s, y + 55 * s, x + 62 * s, y + 185 * s],
              fill=(255, 238, 150), outline=(230, 190, 70), width=6)
    # bras
    for side in (-1, 1):
        sx0, sy0 = x + side * 82 * s, y + 8 * s
        if wave and side > 0:
            hx, hy = sx0 + 105 * s, sy0 - 150 * s + 24 * math.sin(t * 9) * s
        else:
            hx = sx0 + side * 92 * s
            hy = sy0 + 78 * s + 12 * math.sin(t * 3.1 + side) * s
        d.line([sx0, sy0, hx, hy], fill=(255, 214, 150), width=int(32 * s))
        d.ellipse([hx - 27 * s, hy - 27 * s, hx + 27 * s, hy + 27 * s],
                  fill=(255, 226, 180), outline=INK, width=5)
    # tête
    hy0 = y - 128 * s
    d.ellipse([x - 118 * s, hy0 - 118 * s, x + 118 * s, hy0 + 118 * s],
              fill=(255, 226, 180), outline=INK, width=7)
    # cheveux + antennes à boules lumineuses
    d.pieslice([x - 122 * s, hy0 - 132 * s, x + 122 * s, hy0 + 60 * s],
               180, 360, fill=(120, 75, 160))
    for side in (-1, 1):
        ax, ay = x + side * 88 * s, hy0 - 205 * s + 8 * math.sin(t * 4 + side) * s
        d.line([x + side * 42 * s, hy0 - 108 * s, ax, ay],
               fill=INK, width=int(9 * s))
        for r, a in ((44, 70), (27, 255)):
            d.ellipse([ax - r * s, ay - r * s, ax + r * s, ay + r * s],
                      fill=(255, 240, 150, a))
    blink = (t % 2.7) < 0.11
    for ex in (x - 46 * s, x + 46 * s):
        if blink:
            d.line([ex - 24 * s, hy0 - 6 * s, ex + 24 * s, hy0 - 6 * s],
                   fill=INK, width=int(9 * s))
        else:
            d.ellipse([ex - 26 * s, hy0 - 42 * s, ex + 26 * s, hy0 + 22 * s],
                      fill=(45, 32, 28))
            d.ellipse([ex - 7 * s, hy0 - 34 * s, ex + 13 * s, hy0 - 14 * s],
                      fill=(255, 255, 255))
            d.line([ex + (18 if ex > x else -18) * s, hy0 - 40 * s,
                    ex + (34 if ex > x else -34) * s, hy0 - 56 * s],
                   fill=INK, width=int(7 * s))
    for cx in (x - 82 * s, x + 82 * s):
        d.ellipse([cx - 28 * s, hy0 + 30 * s, cx + 28 * s, hy0 + 64 * s],
                  fill=(255, 170, 175, 200))
    my = hy0 + 52 * s
    if mouth > 0.05:
        mh = (12 + 28 * mouth) * s
        d.ellipse([x - 30 * s, my - mh / 2, x + 30 * s, my + mh],
                  fill=(140, 55, 55), outline=INK, width=5)
        d.ellipse([x - 16 * s, my + mh * 0.35, x + 16 * s, my + mh * 0.9],
                  fill=(255, 140, 150))
    else:
        d.arc([x - 36 * s, my - 30 * s, x + 36 * s, my + 30 * s],
              15, 165, fill=INK, width=int(9 * s))


def caption(img, text, pop=1.0, speaker=None):
    d = ImageDraw.Draw(img, "RGBA")
    lines = text.split("\n")
    size = int(58 * (0.92 + 0.08 * pop))
    f = font(size)
    while size > 40 and max(d.textlength(l, font=f) for l in lines) > W - 320:
        size -= 4; f = font(size)
    widths = [d.textlength(l, font=f) for l in lines]
    w = min(W - 200, max(widths) + 140)
    h = 78 * len(lines) + 44
    x0, y1 = (W - 60 - w) / 2 + 30, H - 340 + 78
    d.rounded_rectangle([x0, y1 - h, x0 + w, y1], 42,
                        fill=(255, 250, 235, 242), outline=(120, 75, 160), width=5)
    if speaker:  # pastille couleur, à gauche SANS toucher le texte
        col = (45, 190, 190) if speaker == "milo" else (155, 105, 225)
        d.ellipse([x0 + 20, y1 - h + 32, x0 + 50, y1 - h + 62], fill=col,
                  outline=INK, width=4)
    for i, l in enumerate(lines):
        d.text(((W - widths[i]) / 2 + (26 if speaker else 0), y1 - h + 26 + i * 78), l,
               font=f, fill=(58, 36, 74))


_WORDS = {}
def word_spans(si, li, who):
    key = (si, li, who)
    if key not in _WORDS:
        p = VOIX_DIR / f"s{si+1}-{li+1}-{who}.words.srt"
        spans = []
        if p.exists():
            for m in re.finditer(r"(\d+):(\d+):(\d+),(\d+) --> "
                                 r"(\d+):(\d+):(\d+),(\d+)",
                                 p.read_text(encoding="utf-8")):
                g = [int(x) for x in m.groups()]
                spans.append((g[0]*3600+g[1]*60+g[2]+g[3]/1000,
                              g[4]*3600+g[5]*60+g[6]+g[7]/1000))
        _WORDS[key] = spans
    return _WORDS[key]


def speaking(scenes, t):
    """Lip-sync sur les timings de mots Edge (bouche fermée entre mots)."""
    for si, s in enumerate(scenes):
        for li, l in enumerate(s["lines_timed"]):
            if l["start"] <= t <= l["start"] + l["dur"]:
                rel = t - l["start"]
                for a, b in word_spans(si, li, l["who"]):
                    if a <= rel <= b:
                        u = (rel - a) / max(0.01, b - a)
                        return l["who"], 0.35 + 0.65 * math.sin(math.pi * u)
                return l["who"], 0.0
    return None, 0.0


def frame(idx, s, t, scenes):
    u = (t - s["start"]) / s["dur"]
    cam = (u - 0.5) * (260 if idx in (0, 2) else 90)  # parallaxe caméra
    img = background(idx, t, cam=cam).convert("RGBA")
    d = ImageDraw.Draw(img, "RGBA")
    who, mouth = speaking(scenes, t)
    mm = mouth if who == "milo" else 0.0
    lm = mouth if who == "louna" else 0.0
    if idx == 0:
        ax = lerp(430, 800, ease(min(1, u * 1.15)))
        ay = GROUND - 70 - abs(math.sin(u * 14)) * 90
        prop_draw(d, ax, ay, 72, rot=u * 9)
        if is_winter():
            sapin(d, 905, GROUND + 10, 0.95, t, star=False)
        else:
            bush(d, 905, GROUND - 60, 0.95)
        milo(img, lerp(310, 520, ease(u)), GROUND + 30, 0.92, t,
             mouth=mm, walk=t * 9)
        louna(img, 250, 560 + 30 * math.sin(t * 2), 0.72, t, mouth=lm)  # gabarit v2: haut-gauche
    elif idx == 1:
        if is_winter():
            sapin(d, 820, GROUND + 10, 1.0, t, star=False)
            prop_draw(d, 660, GROUND - 30, 58)  # étoile tombée dans la neige
        else:
            bush(d, 800, GROUND - 60, 1.05, shake=7 * (1 - u))
            prop_draw(d, 800, GROUND - 120, 62)
            bush(d, 800, GROUND - 30, 0.8, shake=5 * (1 - u))
        milo(img, 360, GROUND + 30, 0.95, t, mood="sad" if u < 0.55 else "happy",
             mouth=mm)
        lx = lerp(980, 720, ease(min(1, max(0, (u - 0.28) / 0.38))))
        louna(img, lx, 760, 0.8, t, mouth=lm, glow=1.15)
    elif idx == 2:
        if is_winter():
            sapin(d, 940, GROUND + 10, 0.85, t, star=False)
        else:
            bush(d, 930, GROUND - 40, 0.9)
        lx = lerp(430, 760, ease(u))  # Louna ouvre le chemin devant
        louna(img, lx, 800, 0.82, t, mouth=lm, glow=1.35)
        milo(img, lerp(310, 500, ease(u)), GROUND + 30, 0.92, t,
             mouth=mm, walk=t * 8)
        for i in range(12):  # lucioles compagnes
            fx = (i * 211 + t * 36 * (1 + i % 3)) % W
            fy = 780 + (i * 131) % 480 + 26 * math.sin(t * 2 + i)
            r = 6 + 4 * math.sin(t * 3 + i * 2)
            d.ellipse([fx - r, fy - r, fx + r, fy + r], fill=(255, 240, 150, 210))
    elif idx == 3:
        open_u = ease(min(1, max(0, (u - 0.15) / 0.45)))
        if is_winter():
            sapin(d, 800, GROUND + 10, 1.05, t, star=False)
        else:
            bush(d, 740, GROUND - 70, 1.1, open_u=open_u)
        ay = GROUND - 190 - 26 * math.sin(t * 3)
        prop_draw(d, 740, ay, 80)
        if open_u > 0.6:  # étincelles de trouvaille
            for i in range(8):
                a = i * 0.785 + t * 1.5
                sx, sy = 740 + 150 * math.cos(a), ay + 150 * math.sin(a)
                d.line([sx - 16, sy, sx + 16, sy], fill=(255, 230, 120), width=7)
                d.line([sx, sy - 16, sx, sy + 16], fill=(255, 230, 120), width=7)
        jump = abs(math.sin(min(1, max(0, (u - 0.45) / 0.5)) * math.pi * 3)) * 95 \
            if u > 0.45 else 0
        milo(img, 360, GROUND + 70, 1.08, t, mouth=mm, jump=jump)  # gros plan trouvaille
        louna(img, 790, 620, 0.78, t, mouth=lm, glow=1.2)
    elif idx == 4:
        # couverture pique-nique
        milo(img, 320, GROUND + 40, 0.95, t, mouth=mm)
        louna(img, 750, 940, 0.85, t, mouth=lm)
        d.polygon([(150, GROUND - 80), (930, GROUND - 80),
                   (1010, GROUND + 90), (70, GROUND + 90)],
                  fill=(240, 110, 130), outline=INK)
        for i in range(6):
            d.line([150 + i * 156, GROUND - 80, 70 + i * 188, GROUND + 90],
                   fill=(255, 235, 235), width=14)
        d.ellipse([420, GROUND - 62, 690, GROUND + 28],
                  fill=(255, 252, 245), outline=INK, width=6)  # assiette visible
        if is_winter():  # cadeau de Noël + étoile prête à poser
            d.rounded_rectangle([470, GROUND - 95, 650, GROUND + 5], 18,
                                fill=(200, 45, 65), outline=INK, width=6)
            d.rectangle([545, GROUND - 95, 575, GROUND + 5], fill=(255, 210, 80))
            d.rounded_rectangle([455, GROUND - 125, 665, GROUND - 88], 14,
                                fill=(225, 65, 85), outline=INK, width=6)
            prop_draw(d, 560, GROUND - 185, 54)
        else:
            prop_draw(d, 520, GROUND - 18, 52, half=-1)
            prop_draw(d, 600, GROUND - 18, 52, half=1)
        for i in range(5):
            hx = 420 + i * 70 + 18 * math.sin(t * 2 + i)
            hy = 760 - ((t * 55 + i * 90) % 260)
            heart(d, hx, hy, 24 + 5 * math.sin(t * 3 + i))
    else:
        if is_winter():  # sapin illuminé, étoile au sommet
            sapin(d, 560, GROUND + 20, 1.12, t, star=True)
        milo(img, 330, GROUND + 40, 1.02, t, mouth=mm, wave=1)
        louna(img, 790, 820, 0.88, t, mouth=lm, wave=1, glow=1.1)
        if not is_winter():
            prop_draw(d, 560, GROUND - 40, 58)
        for i in range(6):
            hx = 300 + i * 95 + 16 * math.sin(t * 2 + i * 1.3)
            hy = 520 - ((t * 45 + i * 80) % 240)
            heart(d, hx, hy, 22)
    if is_winter():  # chute de neige déterministe
        ds = ImageDraw.Draw(img, "RGBA")
        for i in range(90):
            fx = (i * 173 + 26 * math.sin(t * 1.4 + i)) % W
            fy = (i * 211 + t * (55 + (i % 5) * 16)) % H
            r = 3 + (i % 4) * 1.6
            ds.ellipse([fx - r, fy - r, fx + r, fy + r],
                       fill=(255, 255, 255, 215))
    if idx == 0 and t < 1.05:  # titre accroche, seule couche texte
        d2 = ImageDraw.Draw(img, "RGBA")
        pop = ease(min(1, t / 0.35))
        f1 = font(int(92 * (0.9 + 0.1 * pop)))
        txt = EPISODE_TITLE
        tw = d2.textlength(txt, font=f1)
        d2.rounded_rectangle([(W-tw)/2-46, 200, (W+tw)/2+46, 385], 48,
                             fill=(255, 250, 235, 238),
                             outline=(120, 75, 160), width=6)
        d2.text(((W-tw)/2, 222), txt, font=f1, fill=(58, 36, 74))
        sub = EPISODE_SUBTITLE
        f2 = font(46); sw = d2.textlength(sub, font=f2)
        d2.text(((W-sw)/2, 322), sub, font=f2, fill=(190, 90, 60))
    cap, cap_who, cap_age = None, None, 9.0
    for s2 in scenes:
        for l in s2["lines_timed"]:
            if l["start"] - 0.15 <= t <= l["start"] + l["dur"] + 0.25:
                cap = f"{NAMES[l['who']]} : {l['text']}"
                cap_who, cap_age = l["who"], t - l["start"] + 0.15
    if idx == len(scenes) - 1 and u > 0.62:
        cap = (f"{NAMES['milo']} et {NAMES['louna']}\n"
               f"{scenes[-1]['lines_timed'][-1]['text']}")
    if cap and not (idx == 0 and t < 1.05):
        caption(img, cap, pop=ease(min(1, cap_age / 0.22)), speaker=cap_who)
    return img.convert("RGB")


# ------------------------------------------------------------------ audio ---
def build_audio(scenes, total, out_dir=None, voix_dir=None):
    from shadowx_audio_pro import music_wav
    out_dir = out_dir or OUT
    music_wav(out_dir / "musique.wav", ambiance=CONFIG.music_ambiance,
              duration_s=total, seed=CONFIG.seed, bpm_override=CONFIG.music_bpm)
    inputs, filters = [], []
    # voix
    n = 0
    for s in scenes:
        for j, l in enumerate(s["lines_timed"]):
            p = (voix_dir or VOIX_SRC) / f"s{scenes.index(s)+1}-{j+1}-{l['who']}.mp3"
            inputs += ["-i", str(p)]
            filters.append(f"[{n}:a]aresample=48000,adelay="
                           f"{int(l['start']*1000)}|{int(l['start']*1000)},"
                           f"volume=1.25[v{n}]")
            n += 1
    voice_labels = "".join(f"[v{i}]" for i in range(n))
    filters.append(f"{voice_labels}amix=inputs={n}:normalize=0[voice]")
    inputs += ["-i", str(out_dir / "musique.wav")]
    filters.append(f"[{n}:a]volume=0.26[music]"); n += 1  # voix devant
    # SFX catalogue MIT aux coupes + événements
    sfx_events = []
    for i, s in enumerate(scenes):
        sfx_events.append((s["sfx"], max(0.0, s["start"] + 0.05), 0.5))
    sfx_events += [("pop", scenes[3]["start"] + 1.4, 0.55),
                   ("sparkle", scenes[4]["start"] + 1.2, 0.45),
                   ("whoosh", scenes[0]["start"] + 0.9, 0.4),
                   ("ding", scenes[3]["start"] + 2.6, 0.4),
                   ("win", scenes[5]["start"] + 0.4, 0.45)]
    labels = []
    for name, at, vol in sfx_events:
        p = ROOT / "assets" / "sfx-contentskills" / f"{name}.wav"
        inputs += ["-i", str(p)]
        filters.append(f"[{n}:a]aresample=48000,adelay={int(at*1000)}|"
                       f"{int(at*1000)},volume={vol}[x{n}]")
        labels.append(f"[x{n}]"); n += 1
    filters.append(f"[voice][music]{''.join(labels)}"
                   f"amix=inputs={2+len(labels)}:normalize=0,"
                   f"alimiter=limit=0.89,apad=whole_dur={total}[mix]")
    raw = out_dir / "audio-raw.wav"
    cmd = ["ffmpeg", "-y", "-v", "error", *inputs,
           "-filter_complex", ";".join(filters), "-map", "[mix]",
           "-t", str(total), "-ar", "48000", "-ac", "2", str(raw)]
    r = subprocess.run(cmd, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr[-2000:]
    # loudnorm 2 passes -14 LUFS / TP -1,5
    m = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(raw), "-af",
                        "loudnorm=I=-14:TP=-1.5:LRA=11:print_format=json",
                        "-f", "null", "-"], capture_output=True, text=True)
    js = m.stderr[m.stderr.rindex("{"):m.stderr.rindex("}") + 1]
    meas = json.loads(js)
    final = out_dir / "audio.wav"
    ln = (f"loudnorm=I=-14:TP=-1.5:LRA=11:measured_I={meas['input_i']}:"
          f"measured_TP={meas['input_tp']}:measured_LRA={meas['input_lra']}:"
          f"measured_thresh={meas['input_thresh']}:"
          f"offset={meas['target_offset']}:linear=true")
    r = subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(raw),
                        "-af", ln + f",apad=whole_dur={total}",
                        "-t", str(total), "-ar", "48000", "-ac", "2",
                        str(final)], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr[-2000:]
    return final, meas


def render(scenes, total, audio, out_path=None):
    out = out_path or OUT / "milo-et-louna-dessin-anime-fr-9x16-v2.mp4"
    cmd = ["ffmpeg", "-y", "-v", "error",
           "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
           "-r", str(FPS), "-i", "-", "-i", str(audio),
           "-c:v", "libx264", "-preset", "veryfast", "-crf", "19",
           "-pix_fmt", "yuv420p", "-r", str(FPS),
           "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
           "-t", str(total), "-movflags", "+faststart", str(out)]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE,
                            stderr=subprocess.PIPE)
    nframes = int(round(total * FPS))
    for f in range(nframes):
        t = f / FPS
        idx = max(i for i, s in enumerate(scenes) if s["start"] <= t + 1e-6)
        img = frame(idx, scenes[idx], t, scenes)
        # fondu enchaîné 0,25s aux coupes (pas de coupe franche)
        if idx + 1 < len(scenes):
            nxt = scenes[idx + 1]["start"]
            if nxt - CONFIG.transition_dur <= t < nxt:
                img2 = frame(idx + 1, scenes[idx + 1], nxt + 0.001, scenes)
                img = Image.blend(img, img2, ease((t - (nxt - CONFIG.transition_dur)) / CONFIG.transition_dur))
        proc.stdin.write(img.tobytes())
    proc.stdin.close()
    err = proc.stderr.read().decode()
    assert proc.wait() == 0, err[-2000:]
    return out


def verify(out, scenes, total, out_dir=None):
    probe = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries",
         "stream=codec_type,width,height,r_frame_rate,sample_rate,channels:"
         "format=duration,size", "-of", "json", str(out)],
        capture_output=True, text=True)
    info = json.loads(probe.stdout)
    # planche frames (1 par scène, milieu)
    thumbs = []
    for i, s in enumerate(scenes):
        p = (out_dir or OUT) / f"frame-s{i+1}.jpg"
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-ss",
                        str(s["start"] + s["dur"] * 0.55), "-i", str(out),
                        "-frames:v", "1", "-q:v", "3", str(p)], check=True)
        thumbs.append(Image.open(p).resize((360, 640)))
    sheet = Image.new("RGB", (360 * 3, 640 * 2), (20, 20, 20))
    for i, th in enumerate(thumbs):
        sheet.paste(th, ((i % 3) * 360, (i // 3) * 640))
    sheet.save((out_dir or OUT) / "planche.jpg", quality=88)
    # loudness + silences
    m = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(out), "-af",
                        "loudnorm=I=-14:TP=-1.5:LRA=11:print_format=json",
                        "-f", "null", "-"], capture_output=True, text=True)
    loud = json.loads(m.stderr[m.stderr.rindex("{"):m.stderr.rindex("}") + 1])
    sil = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(out), "-af",
                          "silencedetect=noise=-45dB:d=1.5", "-f", "null", "-"],
                         capture_output=True, text=True)
    silences = [l.strip() for l in sil.stderr.splitlines()
                if "silence_" in l]
    return info, loud, silences


def build_episode(form, out_dir, voix_dir=None, encode=True):
    """Pipeline permanent : formulaire 4 champs -> LINES -> voix ->
    timeline -> storyboard QC -> preview 6 images -> porte pré-encode
    (QC + auto-learn + WorldState + preview) -> seulement alors encode."""
    global EPISODE_TITLE, EPISODE_SUBTITLE, PROP_KIND, VOIX_DIR, _WORDS
    ep = episode_from_form(form)
    out_dir = Path(out_dir); out_dir.mkdir(parents=True, exist_ok=True)
    voix_dir = Path(voix_dir) if voix_dir else out_dir / "voix"
    voix_dir.mkdir(parents=True, exist_ok=True)
    EPISODE_TITLE = form["personnages"].replace(",", " et ")
    EPISODE_SUBTITLE = form["titre"].split("—")[-1].strip()
    PROP_KIND = form["objet"].strip()
    VOIX_DIR = voix_dir; _WORDS = {}
    t0 = time.time()
    scenes_src = SCENES if form is EPISODE_FORMS[0] else ep["scenes"]
    durs = synth_lines(scenes_src, voix_dir)
    scenes, total = build_timeline(durs, scenes_src)
    sb, errs = storyboard_qc(scenes, total, title=form["titre"] +
                             " — dessin animé ShadowX",
                             objet=form["objet"].strip())
    (out_dir / "storyboard.json").write_text(
        json.dumps(sb, ensure_ascii=False, indent=1), encoding="utf-8")
    print("storyboard QC + auto-learn:", errs or "OK (0 erreur)")
    assert not errs, errs
    preview = make_preview(frame, scenes, out_dir / "preview")
    plan = dict(sb["plan"]); plan["scenes"] = sb["scenes"]
    assert_pre_encode(plan, ep["world"], preview)  # AVANT tout encode
    print("preview 6 images + WorldState + porte pré-encode: OK")
    report = {"titre": form["titre"], "formulaire": form,
              "seed": CONFIG.seed, "duree_s": total,
              "world": [w.to_dict() for w in ep["world"]],
              "preview": preview, "qc_pre_encode": "OK",
              "publie": False}
    if not encode:
        report["encode"] = False
        (out_dir / "rapport.json").write_text(
            json.dumps(report, ensure_ascii=False, indent=1),
            encoding="utf-8")
        return report
    audio, meas = build_audio(scenes, total, out_dir, voix_dir)
    slug = re.sub(r"[^a-z0-9]+", "-", __import__("unicodedata").normalize("NFKD", form["objet"].lower()).encode("ascii", "ignore").decode()).strip("-")
    out = render(scenes, total, audio,
                 out_dir / f"milo-et-louna-{slug}-fr-9x16.mp4")
    info, loud, silences = verify(out, scenes, total, out_dir)
    report.update({"fichier": str(out), "encode": True,
                   "scenes": [{"start": s["start"], "dur": s["dur"],
                               "visual": s["visual"],
                               "lines": s["lines_timed"]}
                              for s in scenes],
                   "probe": info, "loudnorm_mesure": loud,
                   "silences_1s5": silences,
                   "rendu_s": round(time.time() - t0, 1)})
    (out_dir / "rapport.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({"fichier": str(out), "duree_s": total,
                      "loudnorm": loud["input_i"],
                      "silences_1s5": silences,
                      "rendu_s": report["rendu_s"]}, ensure_ascii=False))
    return report


def main():
    build_episode(EPISODE_FORMS[0], OUT, voix_dir=VOIX_SRC)


if __name__ == "__main__":
    main()
