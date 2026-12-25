#!/usr/bin/env python3
"""Démo personnalisation ShadowX UI : logo + prix + photo produit, 1 clic.

Assets 100 % synthétiques créés ici (PIL, démo uniquement — l'UI elle-même
reste stdlib + ffmpeg), envoyés par vraie requête HTTP au serveur local
éphémère, comme le ferait le navigateur. Sorties dans
ui/exports/demo-perso-2026-12-25/ : assets, MP4, manifeste de droits,
frame de contrôle, resultats.json (temps mesurés 1er rendu / réutilisation).

Lancement : python3 ui/demo_perso.py
Aucun paiement, aucune publication, aucun push.
"""
import base64
import json
import shutil
import subprocess
import sys
import threading
import time
import urllib.request
from pathlib import Path

UI_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(UI_DIR))
import shadowx_ui  # noqa: E402

OUT = UI_DIR / "exports" / "demo-perso-2026-12-25"


def make_assets():
    from PIL import Image, ImageDraw, ImageFont
    OUT.mkdir(parents=True, exist_ok=True)
    bold = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
    # Logo PNG transparent 720×240 : pastille dorée + nom boutique démo.
    logo = Image.new("RGBA", (720, 240), (0, 0, 0, 0))
    d = ImageDraw.Draw(logo)
    d.rounded_rectangle([4, 44, 716, 196], radius=36, fill=(20, 16, 28, 205))
    d.ellipse([36, 72, 132, 168], fill=(255, 215, 0, 255))
    d.text((156, 84), "MA BOUTIQUE", font=ImageFont.truetype(bold, 62),
           fill=(255, 255, 255, 255))
    logo_path = OUT / "logo-demo.png"
    logo.save(logo_path)
    # Photo produit synthétique 900×900 : flacon stylisé, aucun texte.
    photo = Image.new("RGB", (900, 900), (42, 33, 69))
    d = ImageDraw.Draw(photo)
    for y in range(900):
        d.line([(0, y), (900, y)], fill=(42 + y // 12, 33, 69 + y // 18))
    d.rounded_rectangle([330, 300, 570, 760], radius=48, fill=(255, 215, 0))
    d.rounded_rectangle([395, 190, 505, 310], radius=24, fill=(20, 16, 28))
    d.ellipse([380, 430, 520, 570], fill=(124, 45, 78))
    photo_path = OUT / "photo-produit-demo.png"
    photo.save(photo_path)
    return logo_path, photo_path


def upload(path):
    return {"name": path.name,
            "data_base64": base64.b64encode(path.read_bytes()).decode()}


def post(port, payload):
    req = urllib.request.Request(
        f"http://127.0.0.1:{port}/api/generate",
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"}, method="POST")
    t0 = time.perf_counter()
    with urllib.request.urlopen(req, timeout=300) as r:
        return json.loads(r.read()), round(time.perf_counter() - t0, 3)


def main():
    logo_path, photo_path = make_assets()
    server = shadowx_ui.make_server("127.0.0.1", 0)
    port = server.server_address[1]
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        payload = {"text": "plage coucher de soleil nature musique slow",
                   "lang": "fr", "format": "9:16", "price": "18,99 €",
                   "logo": upload(logo_path), "photo": upload(photo_path),
                   "rights_declared": True}
        first, t_first = post(port, payload)
        assert first["status"] == "hit", first
        second, t_second = post(port, payload)
        assert second["export_reused"], second
        # Référence sans personnalisation, même clip/format (déjà en cache
        # d'export ou rendu une fois) : mesure honnête du surcoût perso.
        plain, t_plain = post(port, {"text": payload["text"], "lang": "fr",
                                     "format": "9:16"})
    finally:
        server.shutdown()
        server.server_close()
    src = UI_DIR / "exports" / Path(first["download_url"]).name
    demo_mp4 = OUT / "demo-perso.mp4"
    shutil.copyfile(src, demo_mp4)
    manifest_src = UI_DIR / "exports" / Path(
        first["personalization"]["manifest_url"]).name
    shutil.copyfile(manifest_src, OUT / "demo-perso.manifest.json")
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-ss", "3", "-i",
                    str(demo_mp4), "-frames:v", "1", "-vf", "scale=360:640",
                    str(OUT / "frame-controle.jpg")], check=True, timeout=60)
    results = {
        "demo": "logo PNG + prix 18,99 € + photo produit, assets synthétiques",
        "template_id": first["template_id"], "source_clip": first["source_clip"],
        "export": first["export"], "personalization": first["personalization"],
        "temps_http_s": {"perso_premier_rendu": t_first,
                         "perso_premier_reutilise": first.get("export_reused"),
                         "perso_reutilisation": t_second,
                         "sans_perso_reference": t_plain,
                         "sans_perso_reutilise": plain.get("export_reused")},
        "fichiers": [str(p.relative_to(UI_DIR.parent)) for p in sorted(OUT.iterdir())],
    }
    (OUT / "resultats.json").write_text(
        json.dumps(results, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(results["temps_http_s"], ensure_ascii=False))
    print("démo :", demo_mp4)


if __name__ == "__main__":
    main()
