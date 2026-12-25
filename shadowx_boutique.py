#!/usr/bin/env python3
"""ShadowX Boutique v2 (2026-12-25) — corrige les manques relevés par
ChatGPT sur le test boutique « Maison Lina » v1 (4/10) :

- vraie photo produit OBLIGATOIRE : slot vide = QC bloquant, aucune
  carte géométrique ne remplace le produit ;
- vues multiples (>= 3 photos distinctes : face, coloris, porté…) ;
- fiche caractéristiques (>= 3 specs déclarées, jamais inventées) ;
- CTA concret : URL affichée + vrai QR code (segno vendoré, BSD,
  voir vendor/segno/LICENSE) dont le payload = l'URL ;
- infos livraison / paiement / retours / contact obligatoires,
  placeholders interdits ;
- logo + charte (2-3 couleurs) sur toutes les scènes ;
- animation minimale : photos statiques, coupes franches, zoom 0 % ;
- typographie sans blocs noirs : texte prune sur fond crème, aucune
  boîte opaque derrière le texte ;
- fin complète lisible >= 4 s : logo, marque, produit + prix, QR, URL.

Les règles sont bloquantes dans shadowx_qc.qc_commerce et apprises
dans shadowx_learn (défauts ChatGPT -> règles bloquantes commerce).
Droits : photos et voix déclarées au manifeste ; droits photo non
vérifiés = commercial bloqué, démo interne seulement. Aucun paiement,
aucune publication : 100 % local.
"""
import hashlib, json, subprocess, sys, time
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).parent
sys.path.insert(0, str(ROOT / "vendor"))          # segno vendoré (BSD)
from shadowx_pro import cache_key, cache_get, cache_put, file_hash
from shadowx_qc import qc_plan, assert_qc
from shadowx_timeline import manifest_entry, check_manifest

CREAM, PLUM, GOLD, WHITE = (250, 243, 230), (46, 26, 51), (176, 141, 32), (255, 255, 255)
FONT_B = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
FONT_R = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
GRADE = {"id": "warm-unified", "saturation": 1.05, "brightness": 0.0}
MIN_DUR = [3.2, 2.6, 2.6, 2.6, 4.2, 3.0, 4.6, 5.4]   # fin 5,4 s lisible

DEFAULTS = {
    "brand": "Maison Lina", "product": "Sac en cuir", "price": "349 DH",
    "url": "https://maisonlina.example/sac",
    "cta": "Commandez sur maisonlina.example/sac",
    "specs": ["Anse chaîne dorée", "Breloque cerises amovible",
              "Coloris noir ou crème", "Porté main ou épaule"],
    "delivery": "Livraison 24 à 48 h",
    "payment": "Paiement à la livraison",
    "returns": "Retours sous 14 jours",
    "contact": "Commande et contact : maisonlina.example/sac",
    "usage": "demo-interne",
}
VIEWS = ["face-noir", "porte-main", "face-creme", "porte-epaule"]


def _photo_meta(path, view):
    p = Path(path)
    if not p.exists():
        raise ValueError(f"photo produit introuvable: {p}")
    with Image.open(p) as im:
        im.verify()
    with Image.open(p) as im:
        w, h = im.size
    return {"path": str(p), "view": view, "real": True, "width": w,
            "height": h, "sha256": hashlib.sha256(p.read_bytes()).hexdigest()}


def normalize(req):
    req = dict(req or {})
    for k, v in DEFAULTS.items():
        req.setdefault(k, v)
    req.setdefault("vertical", "boutique_ecommerce")
    req.setdefault("lang", "fr")
    photos = req.get("product_photos") or []
    req["product_photos"] = [
        _photo_meta(p["path"] if isinstance(p, dict) else p,
                    (p.get("view") if isinstance(p, dict) else None)
                    or (VIEWS[i] if i < len(VIEWS) else f"vue-{i+1}"))
        for i, p in enumerate(photos)]
    return req


def build_scenes(req, durations=None):
    durs = durations or MIN_DUR
    url_short = req["url"].replace("https://", "").replace("http://", "")
    spec_txt = "\n".join(req["specs"][:4])
    raw = [
        ("produit", ["produit", "boutique"], req["brand"],
         f"{req['brand']}, le {req['product'].lower()}."),
        ("vues", ["produit", "collection"], "Coloris crème",
         "Aussi en coloris crème."),
        ("vues", ["produit"], "Porté main", "Porté main."),
        ("vues", ["produit"], "Porté épaule", "Ou porté épaule."),
        ("fiche", ["produit"], spec_txt,
         ", ".join(req["specs"][:2]).capitalize() + "."),
        ("prix", ["produit"], f"{req['product']} — {req['price']}",
         f"{req['price']}."),
        ("infos", ["boutique", "vente"],
         f"{req['delivery']}\n{req['payment']}\n{req['returns']}",
         f"{req['delivery']}, {req['payment'].lower()}."),
        ("fin", ["boutique", "produit"],
         f"{req['brand']}\n{req['product']} — {req['price']}\n{url_short}\n"
         f"Scannez le QR pour commander",
         "Scannez le QR code pour commander."),
    ]
    scenes, t = [], 0.0
    for (role, tags, text, voice), dur in zip(raw, durs):
        scenes.append({"role": role, "start": round(t, 2), "dur": round(dur, 2),
                       "visual_tags": tags, "layer": "caption",
                       "text": text, "voice": voice})
        t = round(t + dur, 2)
    return scenes


def build_plan(req, scenes, voice_end=None):
    total = round(sum(s["dur"] for s in scenes), 2)
    return {
        "vertical": "boutique_ecommerce", "usage": req["usage"],
        # Dette explicite (retour user 25 déc. : v2 « très basique ») :
        # ce gabarit statique est legacy, les règles pro auto-learn ne
        # le bloquent pas avant rendu, MAIS la livraison est bloquée par
        # shadowx_qc_visuel (score frames < 70). Voie pro :
        # shadowx_templates_pro.build_storyboard_pro (niveau="pro").
        "niveau": "legacy-v2",
        "subject_tags": ["boutique", "produit", "collection", "vente"],
        "brand": req["brand"], "scenes": scenes,
        "styles": [{"font": "DejaVu Sans", "size": size,
                    "color": "&H00331A2E", "outline": 0, "border_style": 1,
                    "margin_l": 80, "margin_r": 140, "margin_v": 340,
                    "alignment": 2} for size in (54, 72)],
        "grade": dict(GRADE), "audio_dur": total, "video_dur": total,
        "voice_end": round(voice_end if voice_end is not None else total - 0.6, 2),
        "loudnorm": {"I": -14, "TP": -1.5},
        "commerce": {
            "product_photos": req["product_photos"], "specs": req["specs"],
            "url": req["url"], "qr": {"present": True, "payload": req["url"]},
            "cta": req["cta"], "delivery": req["delivery"],
            "payment": req["payment"], "returns": req["returns"],
            "contact": req["contact"],
            "logo": {"present": True, "text": "ML monogramme + " + req["brand"]},
            "brand_colors": ["crème #FAF3E6", "prune #2E1A33", "doré #B08D20"],
            "animation": {"zoom_pct": 0, "transition_dur": 0,
                          "moving_text": False},
            "typography": {"black_blocks": False, "border_style": 1},
        },
    }


def build_storyboard(req, durations=None, voice_end=None):
    req = normalize(req)
    scenes = build_scenes(req, durations)
    plan = build_plan(req, scenes, voice_end)
    errs = qc_plan(plan)      # QC commerce + règles auto-learn bloquantes
    if errs:
        raise ValueError("QC ShadowX bloquant:\n- " + "\n- ".join(errs))
    return {"title": f"{req['brand']} — Boutique v2 photo réelle",
            "vertical": "boutique_ecommerce", "lang": req["lang"],
            "duration_s": plan["video_dur"], "approved": True,
            "scenes": scenes, "plan": plan, "qc_errors": [], "request": req}


def build_manifest(req, voice_provider="edge-tts"):
    assets = [
        manifest_entry(f"photo-produit-{i+1}-{p['view']}", "image",
                       "photo fournie (démo locale)",
                       "droits non vérifiés", None, path=p["path"])
        for i, p in enumerate(req["product_photos"])]
    assets += [
        manifest_entry("logo-charte", "image", "généré PIL ShadowX",
                       "propre ShadowX (code MIT)", True),
        manifest_entry("qr-code", "image", "segno vendoré (BSD)",
                       "BSD, voir vendor/segno/LICENSE", True),
        manifest_entry("lit-musical", "audio", "synthèse ffmpeg ShadowX",
                       "propre ShadowX (code MIT)", True),
        manifest_entry("voix-off", "audio", voice_provider,
                       "propre/licenciée" if voice_provider == "propre"
                       else "service TTS gratuit, CGU à vérifier",
                       True if voice_provider == "propre" else None),
        manifest_entry("texte-marque", "texte", "fourni par la demande",
                       "déclaré par l'utilisateur", True),
    ]
    verdict = check_manifest({"assets": assets}, usage=req["usage"])
    return {"assets": assets, "verdict": verdict}


# ------------------------------------------------------------------- cartes
def _font(bold, size):
    return ImageFont.truetype(FONT_B if bold else FONT_R, size)


def _center(d, y, text, font, fill=PLUM, w=1080):
    tw = d.textlength(text, font=font)
    d.text(((w - tw) / 2, y), text, font=font, fill=fill)
    return y + font.size + 14


def _logo(d, brand, x=70, y=64, r=52, wordmark=True):
    d.ellipse([x, y, x + 2 * r, y + 2 * r], outline=GOLD, width=5)
    f = _font(True, int(r * 0.82))
    tw = d.textlength("ML", font=f)
    d.text((x + r - tw / 2, y + r - f.size / 2 - 4), "ML", font=f, fill=PLUM)
    if wordmark:
        d.text((x + 2 * r + 26, y + r - 27), brand, font=_font(True, 54), fill=PLUM)


def _photo_card(req, photo_path, caption):
    im = Image.new("RGB", (1080, 1920), CREAM)
    d = ImageDraw.Draw(im)
    _logo(d, req["brand"])
    ph = Image.open(photo_path).convert("RGB")
    ph.thumbnail((900, 900))
    x, y = (1080 - ph.width) // 2, 330
    im.paste(ph, (x, y))
    d.rectangle([x, y, x + ph.width, y + ph.height], outline=GOLD, width=4)
    d.line([(390, 1360), (690, 1360)], fill=GOLD, width=5)
    _center(d, 1410, caption, _font(True, 72))
    return im


def _qr_image(url, px=400):
    import segno
    qr = segno.make(url, error="m", boost_error=False)
    matrix = [list(row) for row in qr.matrix]
    n = len(matrix)
    quiet, cell = 4, px // (n + 8)
    size = cell * (n + 2 * quiet)
    im = Image.new("RGB", (size, size), WHITE)
    d = ImageDraw.Draw(im)
    for r, row in enumerate(matrix):
        for c, v in enumerate(row):
            if v:
                x, y = (c + quiet) * cell, (r + quiet) * cell
                d.rectangle([x, y, x + cell - 1, y + cell - 1], fill=(0, 0, 0))
    return im, {"version": qr.version, "modules": n, "cell_px": cell,
                "quiet_modules": quiet, "payload": url}


def make_cards(req, out_dir):
    photos = [p["path"] for p in req["product_photos"]]
    cards = []
    # 1 produit face, 2-4 vues multiples (photos réelles distinctes)
    cards.append(_photo_card(req, photos[0], req["brand"]))
    cards.append(_photo_card(req, photos[2], "Coloris crème"))
    cards.append(_photo_card(req, photos[1], "Porté main"))
    cards.append(_photo_card(req, photos[3], "Porté épaule"))
    # 5 fiche caractéristiques
    im = Image.new("RGB", (1080, 1920), CREAM); d = ImageDraw.Draw(im)
    _logo(d, req["brand"])
    ph = Image.open(photos[0]).convert("RGB"); ph.thumbnail((600, 600))
    im.paste(ph, ((1080 - ph.width) // 2, 210))
    d.rectangle([(1080 - ph.width) // 2, 210, (1080 + ph.width) // 2,
                 210 + ph.height], outline=GOLD, width=4)
    _center(d, 880, "Caractéristiques", _font(True, 72))
    y = 1020
    for spec in req["specs"][:4]:
        d.ellipse([120, y + 22, 146, y + 48], fill=GOLD)
        d.text((180, y), spec, font=_font(False, 54), fill=PLUM)
        y += 104
    cards.append(im)
    # 6 prix sur photo produit
    cards.append(_photo_card(req, photos[2],
                             f"{req['product']} — {req['price']}"))
    # 7 infos livraison / paiement / retours / contact
    im = Image.new("RGB", (1080, 1920), CREAM); d = ImageDraw.Draw(im)
    _logo(d, req["brand"])
    _center(d, 300, "Livraison & retours", _font(True, 72))
    y = 520
    for line in (req["delivery"], req["payment"], req["returns"],
                 "Contact via le site"):
        d.rounded_rectangle([90, y, 990, y + 150], 28, fill=WHITE,
                            outline=GOLD, width=3)
        d.text((140, y + 42), "✓", font=_font(True, 54), fill=GOLD)
        d.text((220, y + 42), line, font=_font(False, 54), fill=PLUM)
        y += 200
    _center(d, y + 30, req["url"].replace("https://", ""), _font(True, 54))
    cards.append(im)
    # 8 fin complète : logo, marque, produit+prix, QR, URL, CTA
    im = Image.new("RGB", (1080, 1920), CREAM); d = ImageDraw.Draw(im)
    _logo(d, req["brand"], x=438, y=150, r=102, wordmark=False)
    _center(d, 410, req["brand"], _font(True, 72))
    _center(d, 520, f"{req['product']} — {req['price']}", _font(False, 54))
    qr_im, qr_meta = _qr_image(req["url"], 420)
    im.paste(qr_im, ((1080 - qr_im.width) // 2, 660))
    _center(d, 660 + qr_im.height + 40,
            req["url"].replace("https://", ""), _font(True, 54))
    _center(d, 660 + qr_im.height + 150,
            "Scannez le QR pour commander", _font(False, 54))
    cards.append(im)
    paths = []
    for i, card in enumerate(cards):
        p = Path(out_dir) / f"carte-v2-{i+1}.jpg"
        card.save(p, quality=92)
        paths.append(p)
    return paths, qr_meta


# -------------------------------------------------------------------- rendu
def _probe_dur(p):
    return float(subprocess.check_output(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "csv=p=0", str(p)]))


def _default_voice(text, lang, path):
    from shadowx_voice import synthesize
    for attempt in range(3):
        try:
            return synthesize(text, lang, path, rate="+15%")["duration_s"]
        except Exception:
            Path(path).unlink(missing_ok=True)
            if attempt == 2:
                raise
            time.sleep(5)


def render(req, out_dir, voice_fn=None, size=(1080, 1920), min_dur=None):
    req = normalize(req)
    out_dir = Path(out_dir); out_dir.mkdir(parents=True, exist_ok=True)
    t0, steps = time.time(), {}
    voice_fn = voice_fn or _default_voice
    voice_provider = "propre" if voice_fn is not _default_voice else "edge-tts"

    t = time.time()
    sb = build_storyboard(req, durations=min_dur)   # slot vide = bloqué ici
    steps["storyboard_qc_s"] = round(time.time() - t, 3)
    manifest = build_manifest(req, voice_provider)
    if not manifest["verdict"]["allowed"]:
        raise ValueError("Manifeste droits bloquant: "
                         + "; ".join(manifest["verdict"]["problems"]))

    t = time.time(); voices, vdurs = [], []
    for i, s in enumerate(sb["scenes"]):
        h = hashlib.sha256(f"{req['lang']}|+15%|{s['voice']}".encode()).hexdigest()[:10]
        mp3 = out_dir / f"voix-v2-{i+1}-{h}.mp3"
        if not (mp3.exists() and mp3.stat().st_size > 1000):
            voice_fn(s["voice"], req["lang"], mp3)
        vdurs.append(_probe_dur(mp3)); voices.append(mp3)
    steps["voix_s"] = round(time.time() - t, 3)

    base = min_dur or MIN_DUR
    durs = [round(max(base[i], vdurs[i] + 0.9), 2) for i in range(8)]
    scenes = build_scenes(req, durs)
    total = round(sum(durs), 2)
    voice_end = round(scenes[-1]["start"] + 0.3 + vdurs[-1], 2)
    plan = build_plan(req, scenes, voice_end)
    assert_qc(plan)
    sb = {**sb, "scenes": scenes, "plan": plan, "duration_s": total}

    out = out_dir / "metier-boutique_ecommerce-fr-9x16-v2.mp4"
    key = cache_key("boutique-v2",
                    hashlib.sha256(json.dumps(
                        {k: v for k, v in req.items() if k != "product_photos"},
                        sort_keys=True, ensure_ascii=False).encode()).hexdigest(),
                    {"plan": plan, "size": size,
                     "photos": [p["sha256"] for p in req["product_photos"]],
                     "voices": [file_hash(v) for v in voices]})
    t = time.time()
    hit = cache_get(key, ".mp4")
    qr_meta = None
    if hit:
        out.write_bytes(hit.read_bytes())
        cache = {"status": "hit", "key": key[:12],
                 "time_s": round(time.time() - t, 3)}
    else:
        qr_meta = _render_ffmpeg(req, scenes, voices, total, out_dir, out, size)
        cache_put(key, ".mp4", out)
        cache = {"status": "miss->stored", "key": key[:12],
                 "time_s": round(time.time() - t, 2)}
    steps["rendu_ou_hit_s"] = cache["time_s"]
    if qr_meta is None:      # hit : QR déjà dans la vidéo, métadonnées recalculées
        _, qr_meta = _qr_image(req["url"], 420)

    report = {"request": req, "storyboard": sb, "manifest": manifest,
              "cache": cache, "steps": steps, "total_s": total,
              "voice_end": voice_end, "out": str(out), "qr": qr_meta,
              "wall_s": round(time.time() - t0, 2)}
    report["verification"] = verify_video(out, out_dir, scenes, total, req)
    (out_dir / "storyboard-v2.json").write_text(
        json.dumps(sb, ensure_ascii=False, indent=1), encoding="utf-8")
    (out_dir / "manifeste-v2.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")
    (out_dir / "rapport-v2.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    return report


def _render_ffmpeg(req, scenes, voices, total, out_dir, out, size):
    cards, qr_meta = make_cards(req, out_dir)
    if size != (1080, 1920):
        for p in cards:
            Image.open(p).resize(size).save(p, quality=92)
    bed = out_dir / "lit-musical.wav"
    if not bed.exists():
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i",
                        "aevalsrc=0.10*sin(2*PI*220*t)+0.07*sin(2*PI*277*t)"
                        "+0.05*sin(2*PI*330*t):s=48000:d=60",
                        "-af", "lowpass=f=900,volume=0.5", str(bed)], check=True)
    inputs, filt = [], []
    for p in cards:                       # statique : aucun zoompan
        inputs += ["-loop", "1", "-i", str(p)]
    for i, s in enumerate(scenes):
        filt.append(f"[{i}:v]trim=0:{s['dur']},setpts=PTS-STARTPTS,fps=30,"
                    f"eq=saturation=1.05:brightness=0.0:contrast=1.02[v{i}]")
    filt.append("".join(f"[v{i}]" for i in range(8)) +
                "concat=n=8:v=1:a=0[vout]")          # coupes franches
    n = 8
    inputs += ["-i", str(bed)]; bed_idx = n; n += 1
    vlabels = []
    for s, v in zip(scenes, voices):
        inputs += ["-i", str(v)]
        d = int((s["start"] + 0.3) * 1000)
        filt.append(f"[{n}:a]aresample=48000,adelay={d}|{d}[vv{n}]")
        vlabels.append(f"[vv{n}]"); n += 1
    filt.append("".join(vlabels) +
                f"amix=inputs=8:duration=longest:normalize=0[voix]")
    filt.append(f"[{bed_idx}:a]atrim=0:{total},asetpts=PTS-STARTPTS,"
                f"volume=0.14,aresample=48000,pan=stereo|c0=c0|c1=c0[mus]")
    filt.append(f"[mus][voix]amix=inputs=2:duration=longest:normalize=0,"
                f"apad=whole_dur={total},atrim=0:{total},"
                f"loudnorm=I=-14:TP=-1.5:LRA=11,aresample=48000[aout]")
    subprocess.run(["ffmpeg", "-v", "error", "-y", *inputs,
                    "-filter_complex", ";".join(filt),
                    "-map", "[vout]", "-map", "[aout]", "-t", str(total),
                    "-r", "30", "-c:v", "libx264", "-crf", "19",
                    "-preset", "veryfast", "-x264-params", "subme=1",
                    "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k",
                    "-ar", "48000", "-movflags", "+faststart", str(out)],
                   check=True)
    return qr_meta


def verify_video(out, out_dir, scenes, total, req):
    probe = json.loads(subprocess.check_output(
        ["ffprobe", "-v", "error", "-show_entries",
         "stream=codec_type,width,height,duration,sample_rate",
         "-of", "json", str(out)]))["streams"]
    vid = [s for s in probe if s["codec_type"] == "video"][0]
    aud = [s for s in probe if s["codec_type"] == "audio"][0]
    vd, ad = float(vid["duration"]), float(aud["duration"])
    loud = subprocess.run(["ffmpeg", "-i", str(out), "-af",
        "loudnorm=I=-14:TP=-1.5:LRA=11:print_format=json", "-f", "null", "-"],
        capture_output=True, text=True).stderr
    lj = json.loads(loud[loud.rindex("{"):loud.rindex("}") + 1])
    sil = subprocess.run(["ffmpeg", "-i", str(out), "-af",
        "silencedetect=noise=-50dB:d=2", "-f", "null", "-"],
        capture_output=True, text=True).stderr
    frames = []
    for i, s in enumerate(scenes):
        tt = s["start"] + s["dur"] / 2
        p = Path(out_dir) / f"frame-v2-{i+1}-{s['role']}.jpg"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", str(tt),
                        "-i", str(out), "-frames:v", "1", str(p)], check=True)
        im = Image.open(p).convert("L")
        frames.append({"scene": i + 1, "role": s["role"], "t": round(tt, 2),
                       "path": str(p),
                       "mean_luma": round(sum(im.getdata()) /
                                          (im.width * im.height), 1)})
    # Planche contact 8 scènes pour contrôle visuel d'un coup d'œil.
    sheet = Image.new("RGB", (4 * 270, 2 * 480), WHITE)
    for i, f in enumerate(frames):
        thumb = Image.open(f["path"]).convert("RGB").resize((270, 480))
        sheet.paste(thumb, ((i % 4) * 270, (i // 4) * 480))
    sheet_path = Path(out_dir) / "planche-v2.jpg"
    sheet.save(sheet_path, quality=90)
    # QR : échantillonnage des modules de la frame fin vs matrice segno.
    qr_ok = _verify_qr_pixels(frames[-1]["path"], req["url"], vid["width"])
    ver = {"width": vid["width"], "height": vid["height"],
           "video_dur": vd, "audio_dur": ad,
           "ecart_av_s": round(abs(vd - ad), 3),
           "loudness_LUFS": float(lj["input_i"]), "TP": float(lj["input_tp"]),
           "silence_2s": "silence_start" in sil, "frames": frames,
           "planche": str(sheet_path), "qr_modules_ok": qr_ok,
           "size": Path(out).stat().st_size}
    assert ver["ecart_av_s"] <= 0.10, ver
    assert -16.5 <= ver["loudness_LUFS"] <= -12.0, ver
    assert not ver["silence_2s"], ver
    assert all(f["mean_luma"] > 60 for f in frames), frames  # fond crème, pas noir
    return ver


def _verify_qr_pixels(frame_path, url, width):
    """Compare les centres de modules QR de la frame fin à la matrice
    segno régénérée (le QR affiché encode bien l'URL déclarée)."""
    if width != 1080:
        return None
    import segno
    qr = segno.make(url, error="m", boost_error=False)
    matrix = [list(r) for r in qr.matrix]
    n, quiet, cell = len(matrix), 4, 420 // (len(matrix) + 8)
    size = cell * (n + 2 * quiet)
    x0, y0 = (1080 - size) // 2, 660
    im = Image.open(frame_path).convert("L")
    ok = total = 0
    for r, row in enumerate(matrix):
        for c, v in enumerate(row):
            x = x0 + (c + quiet) * cell + cell // 2
            y = y0 + (r + quiet) * cell + cell // 2
            dark = im.getpixel((x, y)) < 128
            ok += (dark == bool(v)); total += 1
    return {"modules": total, "match": ok, "ratio": round(ok / total, 4)}


def run_e2e(req, out_dir, voice_fn=None, size=(1080, 1920), min_dur=None):
    first = render(req, out_dir, voice_fn, size, min_dur)
    second = render(req, out_dir, voice_fn, size, min_dur)
    assert second["cache"]["status"] == "hit", second["cache"]
    report = {"first": first, "second_cache": second["cache"],
              "second_wall_s": second["wall_s"]}
    (Path(out_dir) / "rapport-e2e-v2.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    return report
