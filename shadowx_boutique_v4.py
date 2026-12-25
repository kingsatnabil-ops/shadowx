#!/usr/bin/env python3
"""ShadowX Boutique v4 FR — corrections ChatGPT v3 7,5/10 (25 déc. 2026).

Intégrées DANS ShadowX (QC bloquant niveau="pro-v4" + auto-learn,
7 règles apprises), pas seulement dans cette vidéo :
1. accroche complète 0-1 s (produit + titre + prix) ;
2. moins statique, transitions 0,18 s non vides (premier élément de
   chaque scène dès t=0, mouvement >= 2 % hors fin QR) ;
3. textes plus grands (corps >= 52 px) et simples (<= 34 car./ligne) ;
4. prix non répété : hook + fin à l'écran, une fois en voix, plus de
   scène prix dédiée (7 scènes au lieu de 8) ;
5. CTA avec alternative au scan (« Scannez le QR ou tapez le lien ») ;
6. URL de fin lisible (56 px, sans tracking) ;
7. matière prudente : « Sac signature », aucune matière affirmée sans
   preuve (material_verified=False bloque toute mention cuir/soie/…).

QR .example : démo interne seulement, commercial déjà bloqué au
manifeste (photos droits non vérifiés + voix Edge + URL .example).
0 €, rien publié. Voix : cache Edge v2 ré-rythmé (edge-tts absent de
cet environnement au rendu v4, comme le service injoignable en v3) ;
segments choisis sans mention de matière ni prix répété.
"""
import hashlib, json, subprocess, sys, time
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).parent
sys.path.insert(0, str(ROOT))
import shadowx_art as art
import shadowx_audio_pro as audio_pro
import shadowx_boutique
import shadowx_boutique_v3 as v3
import shadowx_photo as photo
from shadowx_qc import qc_plan
from shadowx_qc_visuel import analyze as qc_visuel_analyze

W, H = art.W, art.H
DEFAULT_PHOTOS = v3.DEFAULT_PHOTOS
DURATIONS_V4 = [2.8, 2.7, 2.7, 2.9, 3.8, 4.2, 5.2]
ROLES_V4 = ["hook", "detail", "vues", "benefice", "fiche", "infos", "fin"]
VOICE_ROLE = {"hook": "hook", "fin": "cta"}

DEFAULTS_V4 = {
    "brand": "Maison Lina", "product": "Sac signature", "price": "349 DH",
    "url": "https://maisonlina.example/sac",
    "cta": "Scannez le QR ou tapez maisonlina.example/sac",
    "specs": ["Anse chaîne dorée", "Breloque cerises amovible",
              "Coloris noir ou crème", "Porté main ou épaule"],
    "delivery": "Livraison 24 à 48 h",
    "payment": "Paiement à la livraison",
    "returns": "Retours sous 14 jours",
    "contact": "Commande et contact : maisonlina.example/sac",
    "usage": "demo-interne", "lang": "fr",
}

# Voix cache Edge v2 : aucun segment ne dit la matière, prix dit 1 fois.
CACHE_VOICE_MAP_V4 = [
    ("hook", [("voix-v2-1-bc0f71cf11.mp3", 0.05, 0.85),
              ("voix-v2-6-559f249fcb.mp3", 0.05, 1.42)],
     "Maison Lina, 349 DH."),
    ("detail", [("voix-v2-5-8de10e949b.mp3", 0.0, 1.10)],
     "Anse chaîne dorée."),
    ("vues", [("voix-v2-2-f7a38dfe00.mp3", 0.05, 1.32)],
     "Aussi en coloris crème."),
    ("benefice", [("voix-v2-3-364f07dc5a.mp3", 0.05, 0.80),
                  ("voix-v2-4-c13f14b2b0.mp3", 0.05, 1.10)],
     "Porté main, ou porté épaule."),
    ("fiche", [("voix-v2-5-8de10e949b.mp3", 0.05, 2.72)],
     "Anse chaîne dorée, breloque cerises amovible."),
    ("infos", [("voix-v2-7-8e37f2df68.mp3", 0.05, 3.22)],
     "Livraison 24 à 48 h, paiement à la livraison."),
    ("fin", [("voix-v2-8-e11f810826.mp3", 0.05, 2.02)],
     "Scannez le QR code pour commander."),
]


def normalize_v4(req=None):
    req = {**DEFAULTS_V4, **(req or {})}
    req.setdefault("product_photos", DEFAULT_PHOTOS)
    return shadowx_boutique.normalize(req)


def build_storyboard_v4(req=None, durations=None, voice_end=None):
    """Storyboard 7 scènes niveau pro-v4, validé QC complet (plan +
    commerce v4 + auto-learn). Lève ValueError si bloqué."""
    req = normalize_v4(req)
    durations = list(durations or DURATIONS_V4)
    url_short = req["url"].replace("https://", "").replace("http://", "")
    raw = [
        ("hook", ["produit", "boutique"], "hero-accroche-1s",
         f"{req['product']} — {req['price']}",
         f"{req['brand']}, {req['price']}.",
         {"type": "kenburns", "zoom_pct": 3.0, "direction": "in"}),
        ("detail", ["produit"], "detail-gros-plan",
         "Chaîne dorée", "Anse chaîne dorée.",
         {"type": "pan", "pan_pct": 2.8, "direction": "droite"}),
        ("vues", ["produit", "collection"], "vue-decalee",
         "Noir ou crème", "Aussi en coloris crème.",
         {"type": "kenburns", "zoom_pct": 2.6, "direction": "out"}),
        ("benefice", ["produit", "collection"], "porte-situation",
         "Main ou épaule", "Porté main, ou porté épaule.",
         {"type": "parallax", "pan_pct": 2.6, "direction": "gauche"}),
        ("fiche", ["produit"], "fiche-liste",
         "\n".join(req["specs"][:4]),
         "Anse chaîne dorée, breloque cerises amovible.",
         {"type": "pan", "pan_pct": 2.4, "direction": "bas"}),
        ("infos", ["boutique", "vente"], "infos-cartes",
         f"{req['delivery']}\n{req['payment']}\n{req['returns']}",
         f"{req['delivery']}, {req['payment'].lower()}.",
         {"type": "pan", "pan_pct": 2.2, "direction": "haut"}),
        ("fin", ["boutique", "produit"], "fin-qr-centre",
         f"{req['brand']}\n{req['product']} — {req['price']}\n"
         f"Scannez le QR\nou tapez le lien\n{url_short}",
         "Scannez le QR code pour commander.",
         {"type": "statique-qr", "zoom_pct": 0.0, "direction": "aucune"}),
    ]
    scenes, t = [], 0.0
    for (role, tags, layout, text, voice, motion), dur in zip(raw, durations):
        scenes.append({
            "role": role, "start": round(t, 2), "dur": round(dur, 2),
            "visual_tags": tags, "layer": "caption", "text": text,
            "voice": voice, "layout": layout,
            "motion": {**motion, "first_delay_s": 0.0},
            "text_size": 96 if role in ("hook", "fin") else 62})
        t = round(t + dur, 2)
    total = round(sum(durations), 2)
    plan = {
        "vertical": "boutique_ecommerce", "usage": req["usage"],
        "niveau": "pro-v4", "template_pro": True,
        "subject_tags": ["boutique", "produit", "collection", "vente"],
        "brand": req["brand"], "scenes": scenes,
        "styles": [{"font": "DejaVu Sans", "size": size,
                    "color": "&H00331A2E", "outline": 0, "border_style": 1,
                    "margin_l": 80, "margin_r": 140, "margin_v": 340,
                    "alignment": 2} for size in (62, 96)],
        "grade": {"id": "warm-unified", "saturation": 1.05,
                  "brightness": 0.0},
        "audio_dur": total, "video_dur": total,
        "voice_end": round(voice_end if voice_end is not None
                           else total - 0.6, 2),
        "loudnorm": {"I": -14, "TP": -1.5},
        "commerce": {
            "product": req["product"], "material_verified": False,
            "product_photos": req["product_photos"], "specs": req["specs"],
            "url": req["url"], "qr": {"present": True, "payload": req["url"]},
            "cta": req["cta"], "delivery": req["delivery"],
            "payment": req["payment"], "returns": req["returns"],
            "contact": req["contact"],
            "logo": {"present": True,
                     "text": "ML monogramme + " + req["brand"]},
            "brand_colors": ["crème #FAF3E6", "prune #2E1A33",
                             "doré #B08D20"],
            "hook": {"product_at_s": 0.0, "headline_at_s": 0.05,
                     "price_at_s": 0.35, "complete_by_s": 0.75},
            "animation": {"zoom_pct": 3.0, "transition_dur": 0.18,
                          "moving_text": True,
                          "text_motion": "fade_slide_scale",
                          "max_slide_px": 24, "entrance_dur": 0.55,
                          "then_static": True},
            "typography": {"black_blocks": False, "border_style": 1,
                           "hierarchy_ratio": round(96 / 62, 2),
                           "min_body_px": 52, "url_font_px": 56},
        },
    }
    errs = qc_plan(plan)
    if errs:
        raise ValueError("QC ShadowX bloquant (boutique v4):\n- "
                         + "\n- ".join(errs))
    return {"title": f"{req['brand']} — Boutique v4 FR",
            "vertical": "boutique_ecommerce", "lang": "fr",
            "niveau": "pro-v4", "duration_s": total, "approved": True,
            "scenes": scenes, "plan": plan, "qc_errors": [],
            "request": req}


# ------------------------------------------------------------------ visuel
def spec_row_v4(theme, num, text, w=872, h=118):
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    fn = art.font("display_med", 54)
    d.text((0, 20), num, font=fn, fill=(*theme["accent"], 255))
    d.line([(124, h - 6), (w, h - 6)], fill=(*theme["ink"], 60), width=1)
    im.alpha_composite(art.text_sprite(text, "sans_med", 54,
                                       (*theme["ink"], 255)), (146, 24))
    return im


def info_card_v4(theme, num, title, sub, w=872, h=210):
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([2, 2, w - 3, h - 3], 36,
                        fill=(*theme["soft"], 246),
                        outline=(*theme["accent"], 170), width=2)
    d.ellipse([44, h // 2 - 56, 156, h // 2 + 56],
              outline=(*theme["accent"], 255), width=3)
    fn = art.font("display_med", 60)
    tw = d.textlength(num, font=fn)
    d.text((100 - tw / 2, h // 2 - 42), num, font=fn,
           fill=(*theme["accent"], 255))
    im.alpha_composite(art.text_sprite(title, "sans_semi", 56,
                                       (*theme["ink"], 255)), (206, 36))
    im.alpha_composite(art.text_sprite(sub, "sans", 46,
                                       (*theme["ink_soft"], 255)), (206, 116))
    return im


def build_scenes_v4(req, durations, prep, theme_name="ivoire-prune"):
    """7 scènes : premier élément dès t=0 partout (transitions non
    vides), corps >= 52 px, prix hook + fin seulement."""
    th = art.get_theme(theme_name)
    brand, price, url = req["brand"], req["price"], req["url"]
    url_short = url.replace("https://", "").replace("http://", "")
    specs = req["specs"]
    initials = "".join(w[0] for w in brand.split()[:2]).upper()
    cut_noir, cut_creme = prep["cutouts"][0], prep["cutouts"][2]
    prep_im = prep["prepared"]
    eyebrow, body = art._eyebrow, art._body
    scenes = []

    def scene(i, ghost, transition):
        s = art.Scene(durations[i], th, ghost=ghost, transition=transition)
        s.index, s.total = i, len(durations)
        return s

    # 1 — ACCROCHE 0-1 s : produit + titre + badge prix complets à 0,75 s
    s = scene(0, "M", "wipe")
    s.photos.append(v3.SpriteLayer(v3.arch_backdrop(th, 760, 880),
                                   W // 2, 300, delay=0.0))
    s.add(art.monogram_sprite(th, initials, 46, brand), 100, 100,
          delay=0.0, dur=0.3)
    s.add(eyebrow(th, "Nouvelle collection", 38), W // 2, 232,
          anchor="topcenter", delay=0.0, dur=0.35)
    s.photos.append(v3.ProductLayer(cut_noir, W // 2, 330, 700, delay=0.0,
                                    zoom_pct=3.0, pan_px=14,
                                    reveal_dur=0.25))
    s.add(art.price_badge_sprite(th, price, r=132), 806, 1018,
          anchor="center", delay=0.35, dur=0.40, scale_from=0.6,
          easing="out_back", dy=0)
    s.add(art.headline_sprite([("Le sac ", False), ("signature", True)],
                              116, th["ink"], th["accent"]),
          W // 2, 1172, anchor="topcenter", delay=0.05)
    s.add(art.hairline_sprite(180, th["accent"], 3), W // 2 - 90, 1380,
          delay=0.45, dur=0.4, draw_on=True, dy=0)
    s.add(body(th, "Chaîne dorée, breloque cerises", 54, soft=True),
          W // 2, 1420, anchor="topcenter", delay=0.55)
    scenes.append(s)

    # 2 — DETAIL macro
    s = scene(1, "D", "curtain")
    _w, _h = prep_im[0].size
    macro_src = prep_im[0].crop((int(_w * 0.38), int(_h * 0.18),
                                 _w, int(_h * 0.96)))
    macro = photo.cover_crop(macro_src, 880, 940, focus=(0.62, 0.55))
    s.photos.append(v3.CardLayer(photo.rounded_card(macro, 880, 940),
                                 100, 196, delay=0.0, zoom_pct=2.8,
                                 pan=(16, 0)))
    s.add(eyebrow(th, "Le détail", 38), 104, 116, delay=0.0)
    s.add(art.headline_sprite([("Chaîne ", False), ("dorée", True)],
                              112, th["ink"], th["accent"]),
          100, 1196, delay=0.15)
    s.add(body(th, "Breloque cerises amovible.", 56, align="left",
               soft=True), 104, 1372, delay=0.35)
    s.add(v3.pill_sprite(th, specs[0], 38), 104, 1484, delay=0.5)
    scenes.append(s)

    # 3 — VUES coloris (sans prix répété)
    s = scene(2, "C", "arch_morph")
    s.photos.append(v3.SpriteLayer(v3.arch_backdrop(th, 620, 820),
                                   700, 210, delay=0.0))
    s.photos.append(v3.ProductLayer(cut_creme, 700, 330, 620, delay=0.0,
                                    zoom_pct=2.6, pan_px=12))
    s.add(eyebrow(th, "Coloris", 38), 104, 300, delay=0.0)
    s.add(art.headline_sprite([("Crème", False)], 120, th["ink"],
                              th["accent"]), 96, 362, delay=0.1)
    s.add(art.headline_sprite([("ivoire", True)], 120, th["ink"],
                              th["accent"]), 96, 494, delay=0.2)
    s.add(art.hairline_sprite(120, th["accent"], 3), 104, 676,
          delay=0.35, dur=0.4, draw_on=True, dy=0)
    s.add(body(th, "Deux coloris.", 54, align="left", soft=True),
          104, 724, delay=0.45)
    circ = photo.cover_crop(prep_im[0], 300, 300, focus=(0.5, 0.55))
    circ_rgba = circ.convert("RGBA")
    circ_rgba.putalpha(art.shape_mask(300, 300, "circle"))
    s.photos.append(v3.CardLayer(circ_rgba, 104, 1010, delay=0.45,
                                 zoom_pct=2.4))
    s.add(eyebrow(th, "Aussi en noir", 36), 452, 1076, delay=0.6)
    s.add(body(th, "Même chaîne dorée.", 52, align="left", soft=True),
          452, 1140, delay=0.7)
    s.add(v3.pill_sprite(th, "Noir ou crème", 40, dark=True),
          W // 2, 1420, anchor="topcenter", delay=0.65)
    scenes.append(s)

    # 4 — BENEFICE porté
    s = scene(3, "P", "wipe")
    s.add(eyebrow(th, "Deux façons de le porter", 38), W // 2, 128,
          anchor="topcenter", delay=0.0)
    main = photo.cover_crop(prep_im[1], 540, 660, focus=(0.5, 0.45))
    epaule = photo.cover_crop(prep_im[3], 540, 660, focus=(0.55, 0.5))
    s.photos.append(v3.CardLayer(photo.rounded_card(main, 540, 660),
                                 92, 232, delay=0.0, zoom_pct=2.6,
                                 pan=(-12, 8)))
    s.photos.append(v3.CardLayer(photo.rounded_card(epaule, 540, 660),
                                 452, 560, delay=0.18, zoom_pct=2.6,
                                 pan=(12, -8)))
    s.add(v3.pill_sprite(th, "Main", 36), 120, 916, delay=0.45)
    s.add(v3.pill_sprite(th, "Épaule", 36), 480, 1244, delay=0.6)
    s.add(art.headline_sprite([("Porté ", False), ("partout", True)],
                              108, th["ink"], th["accent"]),
          W // 2, 1330, anchor="topcenter", delay=0.55)
    s.add(body(th, "Main le jour, épaule le soir.", 54, soft=True),
          W // 2, 1500, anchor="topcenter", delay=0.7)
    scenes.append(s)

    # 5 — FICHE specs en cascade rapide
    s = scene(4, "F", "curtain")
    band = photo.cover_crop(prep_im[0], 880, 430, focus=(0.62, 0.55))
    s.photos.append(v3.CardLayer(photo.rounded_card(band, 880, 430),
                                 100, 208, delay=0.0, zoom_pct=2.4,
                                 pan=(0, 14)))
    s.add(eyebrow(th, "Fiche produit", 38), 104, 116, delay=0.0)
    s.add(art.headline_sprite([("Caracté", False), ("ristiques", True)],
                              88, th["ink"], th["accent"]),
          100, 742, delay=0.2)
    for i, spec in enumerate(specs[:4]):
        s.add(spec_row_v4(th, f"0{i+1}", spec), 104, 872 + i * 136,
              delay=0.35 + i * 0.14, dy=14)
    scenes.append(s)

    # 6 — INFOS livraison / paiement / retours (cartes plus grandes)
    s = scene(5, "I", "wipe")
    s.add(eyebrow(th, "Commande simple", 38), W // 2, 146,
          anchor="topcenter", delay=0.0)
    s.add(art.headline_sprite([("Livraison ", False), ("& retours", True)],
                              100, th["ink"], th["accent"]),
          W // 2, 208, anchor="topcenter", delay=0.12)
    cards = [("01", req["delivery"], "Expédié avec suivi"),
             ("02", req["payment"], "Payez à la réception"),
             ("03", req["returns"], "Échange sans frais")]
    for i, (num, title, sub) in enumerate(cards):
        s.add(info_card_v4(th, num, title, sub), 104, 420 + i * 268,
              delay=0.25 + i * 0.18, dy=20)
    circ2 = photo.cover_crop(prep_im[2], 220, 220, focus=(0.5, 0.55))
    c2 = circ2.convert("RGBA")
    c2.putalpha(art.shape_mask(220, 220, "circle"))
    s.photos.append(v3.CardLayer(c2, W // 2 - 110, 1268, delay=0.8,
                                 zoom_pct=2.2))
    scenes.append(s)

    # 7 — FIN : QR + alternative scan + URL 56 px lisible
    s = scene(6, "M", "fade")
    s.photos.append(v3.SpriteLayer(v3.arch_backdrop(th, 700, 1240),
                                   W // 2, 150, delay=0.0))
    s.add(art.monogram_sprite(th, initials, 88), W // 2, 220,
          anchor="topcenter", delay=0.0, scale_from=0.9, dy=0)
    s.add(art.headline_sprite([(brand, False)], 116, th["ink"],
                              th["accent"]),
          W // 2, 452, anchor="topcenter", delay=0.1)
    s.add(body(th, f"{req['product']} — {price}", 56, soft=True),
          W // 2, 622, anchor="topcenter", delay=0.25)
    s.add(art._qr_sprite(url, 420), W // 2, 712, anchor="topcenter",
          delay=0.4, scale_from=0.94, dy=0)
    s.add(body(th, "Scannez le QR\nou tapez le lien", 56),
          W // 2, 1212, anchor="topcenter", delay=0.6)
    s.add(art.text_sprite(url_short, "sans_med", 56, (*th["ink"], 255)),
          W // 2, 1388, anchor="topcenter", delay=0.75)
    scenes.append(s)
    return scenes


# -------------------------------------------------------------------- voix
def synth_voices_cache_v4(out_dir):
    """Voix v4 depuis le cache Edge v2, ré-rythmées aux presets."""
    from shadowx_voice import words_to_srt, words_to_ass
    voices, words_all = [], []
    for i, (role, parts, text) in enumerate(CACHE_VOICE_MAP_V4):
        preset = audio_pro.EDGE_PRESETS["fr"][VOICE_ROLE.get(role, "base")]
        factor = (1 + int(preset["rate"].rstrip("%")) / 100.0) / 1.15
        out_mp3 = Path(out_dir) / f"voix-v4-{i+1}-cache.mp3"
        inputs, filt, words, offset = [], [], [], 0.0
        for j, (fname, a, b) in enumerate(parts):
            src = v3.V2_DIR / fname
            if not src.exists():
                raise FileNotFoundError(f"voix cache absente: {src}")
            inputs += ["-i", str(src)]
            filt.append(f"[{j}:a]atrim={a}:{b},asetpts=PTS-STARTPTS,"
                        f"atempo={factor:.4f},aresample=48000[p{j}]")
            for w in v3._parse_words_srt(src.with_suffix(".words.srt")):
                if a - 0.01 <= w["start"] < b - 0.05:
                    words.append({
                        "text": w["text"],
                        "start": round(offset + (w["start"] - a) / factor, 3),
                        "end": round(offset + (min(w["end"], b) - a) / factor, 3)})
            offset += (b - a) / factor + (0.12 if j < len(parts) - 1 else 0)
            if j < len(parts) - 1:
                filt.append(f"anullsrc=r=48000:cl=mono,atrim=0:0.12[s{j}]")
        labels = []
        for j in range(len(parts)):
            labels.append(f"[p{j}]")
            if j < len(parts) - 1:
                labels.append(f"[s{j}]")
        filt.append("".join(labels) + f"concat=n={len(labels)}:v=0:a=1[out]")
        subprocess.run(["ffmpeg", "-v", "error", "-y", *inputs,
                        "-filter_complex", ";".join(filt), "-map", "[out]",
                        "-codec:a", "libmp3lame", "-b:a", "128k",
                        str(out_mp3)], check=True)
        out_mp3.with_suffix(".words.srt").write_text(
            words_to_srt(words), encoding="utf-8")
        out_mp3.with_suffix(".words.ass").write_text(
            words_to_ass(words), encoding="utf-8")
        voices.append({"path": str(out_mp3), "role": role,
                       "rate": preset["rate"], "text": text,
                       "dur_s": round(v3._probe_dur(out_mp3), 2),
                       "cache_hit": True, "words": len(words),
                       "source": "cache Edge v2 ré-rythmé (atempo "
                                 f"{factor:.3f}), segments sans matière "
                                 "ni prix répété"})
        words_all.append(words)
    return voices, words_all


def _verify_qr_v4(video, url, t):
    sys.path.insert(0, str(ROOT / "vendor"))
    import segno
    frame = Path(video).with_name(".frame-fin-qr-v4.jpg")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", str(t),
                    "-i", str(video), "-frames:v", "1", str(frame)],
                   check=True)
    qr = segno.make(url, error="m", boost_error=False)
    m = [list(r) for r in qr.matrix]
    n, quiet = len(m), 4
    cell = 420 // (n + 2 * quiet)
    size = cell * (n + 2 * quiet)
    x0, y0 = 540 - (size + 36) // 2 + 18, 712 + 18
    im = Image.open(frame).convert("L")
    ok = sum((im.getpixel((x0 + (c + quiet) * cell + cell // 2,
                           y0 + (r + quiet) * cell + cell // 2)) < 128)
             == bool(v) for r, row in enumerate(m) for c, v in enumerate(row))
    frame.unlink(missing_ok=True)
    return {"modules": n * n, "match": ok, "ratio": round(ok / (n * n), 4),
            "payload": url}


def render_v4(out_dir, photos=None, req_extra=None, iteration=1,
              theme_name="ivoire-prune"):
    art.get_theme(theme_name)
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    req_in = {"product_photos": photos or DEFAULT_PHOTOS,
              **(req_extra or {})}
    sb0 = build_storyboard_v4(req_in)
    req = sb0["request"]
    voices, words_all = synth_voices_cache_v4(out_dir)
    durations = [round(max(DURATIONS_V4[i], voices[i]["dur_s"] + 0.65), 2)
                 for i in range(7)]
    durations[-1] = max(durations[-1], 5.2)
    total = round(sum(durations), 2)
    voice_end = round(total - durations[-1] + 0.3 + voices[-1]["dur_s"], 2)
    sb = build_storyboard_v4(req, durations=durations, voice_end=voice_end)
    for s_, v_ in zip(sb["scenes"], voices):
        s_["voice"] = v_["text"]
    for s_, v_ in zip(sb["plan"]["scenes"], voices):
        s_["voice"] = v_["text"]
    errs = qc_plan(sb["plan"])
    if errs:
        raise ValueError("QC bloquant v4 après voix:\n- " + "\n- ".join(errs))
    prep = v3._prep_photos([p["path"] for p in req["product_photos"]])
    from shadowx_pro import cache_key, cache_get, cache_put, file_hash
    key = cache_key("boutique-v4-video",
                    hashlib.sha256(json.dumps(
                        {"req": {k: v for k, v in req.items()
                                 if k != "product_photos"},
                         "durations": durations, "iteration": iteration,
                         "theme": theme_name,
                         "code": file_hash(__file__)},
                        sort_keys=True, ensure_ascii=False).encode()
                    ).hexdigest(),
                    {"photos": [p["sha256"] for p in req["product_photos"]]})
    silent = out_dir / "video-v4-muette.mp4"
    t = time.time()
    hit = cache_get(key, ".mp4")
    if hit:
        silent.write_bytes(hit.read_bytes())
        cache_video = {"status": "hit", "key": key[:12],
                       "time_s": round(time.time() - t, 3)}
    else:
        scenes = build_scenes_v4(req, durations, prep, theme_name)
        art.render_video(scenes, silent, fps=30, audio=None,
                         text_motion="fade_slide_scale",
                         transition_dur=0.18, crf=18)
        cache_put(key, ".mp4", silent)
        cache_video = {"status": "miss->stored", "key": key[:12],
                       "time_s": round(time.time() - t, 2)}
    starts = [s["start"] for s in sb["scenes"]]
    fit = audio_pro.fit_bpm(starts[1:])
    sfx = audio_pro.plan_sfx(sb["scenes"], total)
    sfx.append({"t": starts[0] + 0.35, "sfx": "pop", "gain_db": -11,
                "role": "badge-prix"})
    sfx.sort(key=lambda e: e["t"])
    wav = out_dir / "bande-son-v4.wav"
    segments = [(voices[i]["path"], starts[i] + 0.3) for i in range(7)]
    audio_rep = audio_pro.build_soundtrack(
        segments, sb["scenes"], total, wav, ambiance="boutique-luxe",
        sfx_events=sfx, bpm_override=fit["bpm"])
    out = out_dir / "metier-boutique_ecommerce-fr-9x16-v4.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(silent),
                    "-i", str(wav), "-map", "0:v", "-map", "1:a",
                    "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
                    "-ar", "48000", "-t", f"{total:.2f}",
                    "-movflags", "+faststart", str(out)], check=True)
    srt, ass = audio_pro.global_word_subtitles(
        [(words_all[i], starts[i] + 0.3) for i in range(7)])
    (out_dir / "sous-titres-mot-a-mot-v4.srt").write_text(srt, encoding="utf-8")
    (out_dir / "sous-titres-mot-a-mot-v4.ass").write_text(ass, encoding="utf-8")
    times = [round(s["start"] + s["dur"] * 0.62, 2) for s in sb["scenes"]]
    art.contact_sheet(out, out_dir / "planche-v4.jpg", times, cols=4)
    # frames accroche : 0,1 s (produit présent) et 0,9 s (accroche complète)
    for label, tt in (("accroche-0s1", 0.1), ("accroche-0s9", 0.9)):
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", str(tt),
                        "-i", str(out), "-frames:v", "1",
                        str(out_dir / f"frame-{label}.jpg")], check=True)
    probe = audio_pro.probe_durations(out)
    loud = audio_pro.measure_loudness(out)
    silence = audio_pro.max_silence_gap(out)
    qc = qc_visuel_analyze(out, sb)
    qr_check = _verify_qr_v4(out, req["url"], total - 1.0)
    manifest = v3.build_manifest_v3(req, audio_rep.get("music") or {})
    from shadowx_learn import load_rules
    report = {
        "iteration": iteration, "voice_mode": "cache",
        "theme": theme_name, "livrable": bool(qc["livrable"]),
        "out": str(out), "total_s": total, "durations": durations,
        "voices": voices, "voice_end": voice_end,
        "corrections_v3_7_5": {
            "accroche_complete_by_s": 0.75, "transition_dur_s": 0.18,
            "min_body_px": 52, "url_font_px": 56,
            "prix_scenes_texte": 2, "prix_voix": 1,
            "cta": req["cta"], "produit": req["product"],
            "material_verified": False},
        "learned_blocking_rules": len(load_rules()),
        "photo_qc": {"ok": prep["qc"]["ok"],
                     "warnings": prep["qc"]["warnings"],
                     "p95_spread_before": prep["qc"]["p95_spread_before"],
                     "p95_spread_after": prep["p95_spread_after"]},
        "cache_video": cache_video,
        "audio": {"loudness": loud, "probe": probe,
                  "max_silence_s": silence, "tempo_fit": fit,
                  "sfx_events": sfx, "ducking": audio_rep["ducking"],
                  "music": audio_rep.get("music")},
        "qc_visuel": qc, "qr_modules": qr_check,
        "manifest_verdict": manifest["verdict"],
        "manifest_commercial": manifest["verdict_commercial"],
        "wall_s": round(time.time() - t0, 2),
    }
    (out_dir / "storyboard-v4.json").write_text(
        json.dumps(sb, ensure_ascii=False, indent=1), encoding="utf-8")
    (out_dir / "manifeste-v4.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")
    (out_dir / "rapport-qc-v4.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=1, default=str),
        encoding="utf-8")
    if not qc["livrable"]:
        raise AssertionError(
            f"QC visuel ShadowX bloquant v4 (score {qc['score']}/100, "
            f"verdict {qc['verdict']}):\n- " + "\n- ".join(qc["blocking"]))
    return report


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(description="ShadowX boutique v4 FR")
    ap.add_argument("--out", default=str(ROOT / "exports/metier-boutique-v4"))
    ap.add_argument("--iteration", type=int, default=1)
    ap.add_argument("--theme", default="ivoire-prune",
                    choices=sorted(art.THEMES))
    a = ap.parse_args()
    rep = render_v4(a.out, iteration=a.iteration, theme_name=a.theme)
    print(json.dumps({"out": rep["out"], "total_s": rep["total_s"],
                      "qc_score": rep["qc_visuel"]["score"],
                      "qc_verdict": rep["qc_visuel"]["verdict"],
                      "blocking": rep["qc_visuel"]["blocking"],
                      "loudness": rep["audio"]["loudness"],
                      "probe": rep["audio"]["probe"],
                      "max_silence_s": rep["audio"]["max_silence_s"],
                      "qr": rep["qr_modules"], "cache": rep["cache_video"],
                      "wall_s": rep["wall_s"]},
                     ensure_ascii=False, indent=1))
