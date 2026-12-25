#!/usr/bin/env python3
"""ShadowX — interface locale 1 clic (stdlib uniquement, aucun paquet à installer).

Lancement (1 commande, depuis la racine shadowx-autonome) :
    python3 ui/shadowx_ui.py
Puis ouvrir http://127.0.0.1:8765/ dans le navigateur.

Ce que fait l'interface, honnêtement :
  - elle cherche dans le cache ShadowX existant via shadowx_manager
    (parse_request + score_templates + risk_flags, lecture seule) ;
  - HIT (score sémantique >= seuil manager, 38/100) avec un clip local réel : elle réutilise ce clip et
    produit un export MP4 au format demandé (recadrage ffmpeg local) ;
  - MISS : elle le dit, montre le modèle le plus proche, et ne produit
    RIEN. Aucune fausse génération IA, aucun GPU, aucun paiement,
    aucune publication.
  - Un clip « générique » de secours n'est jamais servi à la place du
    clip demandé : template trouvé mais clip exact absent = pas d'export.

Personnalisation 1 clic (optionnelle, même bouton) :
  - logo PNG (upload), prix (texte) et/ou photo produit (PNG/JPEG/WebP)
    incrustés par ffmpeg sur le clip du cache, en zones sûres
    (marges proportionnelles au QC shadowx_qc : gauche 60/1080,
    droite 120/1080, haut 120/1920, bas 15 % de la hauteur) ;
  - UNE seule couche de texte ajoutée : le prix. Logo et photo sont des
    images, pas du texte. Un prix sans photo produit ni template produit
    est bloqué (prix synchronisé produit, règle QC) ;
  - fichiers validés : taille plafonnée, signature (magic bytes) et
    décodage réel ffmpeg vérifiés, dimensions bornées ; l'extension et
    le nom fournis ne sont jamais utilisés comme chemin ;
  - droits : upload refusé sans déclaration explicite de l'utilisateur,
    manifeste JSON sidecar à côté de l'export (sha256, dimensions,
    déclaration de droits NON vérifiée, layout, QC). Les fichiers
    uploadés ne sont pas conservés : seuls l'export et le manifeste
    (hashs, pas les images) restent dans ui/exports/ ;
  - limite honnête : le texte déjà incrusté DANS le clip source n'est
    pas détectable ici ; choisir un clip propre pour un rendu commerce.

Mode Boutique PRO v3 (vague 5, en plus du mode cache historique,
qui reste le défaut et inchangé) :
  - métier boutique_ecommerce (seul métier au niveau pro branché ;
    les autres sont affichés désactivés, pas simulés), choix parmi
    les 4 thèmes shadowx_art, marque/prix/URL, 4 photos produit
    optionnelles (sinon photos démo Maison Lina, droits non
    vérifiés, commercial bloqué au manifeste) ;
  - rendu réel shadowx_boutique_v3.render_v3 (1080×1920, FR) dans
    ui/exports/pro-<clé>/, jamais dans exports/metier-boutique-v3/ ;
  - porte de livraison : score QC visuel < 70 ou bloqueur =
    statut qc_blocked_pro, avertissement bloquant affiché, AUCUN
    téléchargement vidéo et aucun label « pro » ; score >= 70 et
    0 bloqueur = pro_hit téléchargeable. Manifeste de droits
    (manifeste-v3.json, contenu inchangé) + rapport QC toujours
    téléchargeables, même quand la livraison est bloquée ;
  - voix : « cache » = voix Edge démo Maison Lina/349 DH (refusée
    si marque/prix/produit diffèrent, sinon incohérente), « muet »
    = musique + SFX sans voix, « edge » = synthèse fraîche qui
    peut échouer en timeout si le service est injoignable (dit,
    jamais remplacée en silence) ;
  - même demande pro = résultat réutilisé (clé de contenu), le
    score QC affiché vient du rapport du rendu d'origine.

Sécurité : écoute sur 127.0.0.1 uniquement (refuse toute autre adresse),
entrées validées (longueur, langue, format en listes blanches), corps de
requête plafonné, téléchargements confinés à ui/exports/, aucun secret,
aucune écriture dans les données existantes (jobs/ledger/index intacts) —
seuls de nouveaux fichiers d'export sont créés dans ui/exports/.
"""
import argparse
import base64
import binascii
import hashlib
import json
import math
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlparse

UI_DIR = Path(__file__).resolve().parent
ROOT = UI_DIR.parent                      # shadowx-autonome/
CACHE = ROOT.parent                       # cache/ (contient clips/)
EXPORTS = UI_DIR / "exports"
sys.path.insert(0, str(ROOT))
import shadowx_manager as manager         # noqa: E402  (module existant, non modifié)

LANGS = ("fr", "ar", "en")
FORMATS = {"9:16": (720, 1280), "16:9": (1280, 720), "1:1": (1080, 1080)}
HIT_THRESHOLD = manager.HIT_THRESHOLD      # score sémantique 0-100, même seuil que le manager
MAX_BODY = 24_000_000                      # local uniquement : logo+photo (cache) ou 4 photos pro, base64 inclus
# --- Mode Boutique PRO v3 (vague 5) ---
PRO_MODE = "boutique-pro-v3"
PRO_THEMES = ("ivoire-prune", "noir-or", "sauge-atelier", "terracotta-sable")
PRO_METIERS = ("boutique_ecommerce",)      # seul métier pro branché
PRO_VOICES = ("cache", "muet", "edge")
QC_PRO_MIN = 70                            # porte de livraison QC visuel
PRO_DEMO = {"brand": "Maison Lina", "product": "Sac en cuir",
            "price": "349 DH", "url": "https://maisonlina.example/sac"}
MAX_TEXT = 500
MAX_LOGO_BYTES = 2 * 1024 * 1024
MAX_PHOTO_BYTES = 4 * 1024 * 1024
PERSO_LAYOUT_VERSION = "perso-v1"
FONT_CANDIDATES = ("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",)
FONT_AR_CANDIDATES = ("/usr/share/fonts/truetype/noto/NotoSansArabic-Bold.ttf",) \
    + FONT_CANDIDATES
_RENDER_LOCK = threading.Lock()
_VALIDATED_CACHE = {}  # (kind, sha256) -> métadonnées d'image déjà décodée OK


class PersoError(ValueError):
    """Personnalisation invalide : refusée avant tout rendu (HTTP 400)."""

MSG = {
    "hit": {
        "fr": "Trouvé dans le cache ShadowX : clip réutilisé, 0 GPU, aucune génération IA.",
        "ar": "وُجد في ذاكرة ShadowX: أُعيد استعمال المقطع، دون GPU ودون توليد بالذكاء الاصطناعي.",
        "en": "Found in the ShadowX cache: clip reused, 0 GPU, no AI generation.",
    },
    "hit_no_clip": {
        "fr": "Modèle trouvé dans le catalogue, mais aucun clip local exact ne lui correspond : "
              "je ne sers pas un clip générique à la place. Génération à prévoir (brief), rien n'est inventé.",
        "ar": "وُجد النموذج في الكتالوج لكن لا يوجد مقطع محلي مطابق تمامًا: لا أقدّم مقطعًا عامًا بديلًا. يلزم توليد لاحق.",
        "en": "Template found in the catalogue, but no exact local clip matches it: "
              "no generic stand-in is served. Generation would be needed; nothing is faked.",
    },
    "miss": {
        "fr": "Aucun modèle du cache ne correspond assez à ta demande : rien n'a été généré ni inventé. "
              "Il faudrait créer un nouveau clip (brief de génération), puis il entrera au cache.",
        "ar": "لا يوجد نموذج في الذاكرة يطابق طلبك بما يكفي: لم يُولَّد شيء ولم يُختلق شيء. يلزم إنشاء مقطع جديد أولًا.",
        "en": "No cached template matches your request well enough: nothing was generated or faked. "
              "A new clip would need to be created first, then it joins the cache.",
    },
    "human_review": {
        "fr": "Demande à risque (marque tierce, allégation santé ou matière précieuse non prouvée) : "
              "revue humaine avant tout rendu. Rien n'a été produit.",
        "ar": "طلب محفوف بالمخاطر: يلزم تحقق بشري قبل أي إنتاج. لم يُنتج شيء.",
        "en": "Risky request (third-party brand, health claim or unproven precious material): "
              "human review before any render. Nothing was produced.",
    },
}


def resolve_real_clip(template):
    """Clip local RÉEL du template, ou (None, raison).

    Ordre : champ preview de l'index (clips/…), fichier clips/<id>.mp4,
    puis resolve_clip() du manager — mais seulement clip_exact /
    clip_approchant. Le clip_generique du manager est rejeté : servir un
    clip produit pour une demande nature serait trompeur.
    """
    preview = template.get("preview") or ""
    if preview.startswith("clips/"):
        p = (CACHE / preview).resolve()
        if p.is_file() and CACHE.resolve() in p.parents:
            return p, "clip_exact"
    p = CACHE / "clips" / f"{template['id']}.mp4"
    if p.is_file():
        return p, "clip_exact"
    clip, kind = manager.resolve_clip(template)
    if clip is not None and Path(clip).is_file() and kind in ("clip_exact", "clip_approchant"):
        return Path(clip), kind
    return None, "aucun_clip_exact"


def probe(path):
    r = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,width,height",
         "-show_entries", "format=duration,size", "-of", "json", str(path)],
        capture_output=True, text=True, timeout=30)
    if r.returncode:
        return {}
    info = json.loads(r.stdout or "{}")
    video = next((s for s in info.get("streams", []) if s.get("codec_type") == "video"), {})
    fmt = info.get("format", {})
    return {"width": video.get("width"), "height": video.get("height"),
            "duration_s": round(float(fmt.get("duration", 0)), 2),
            "size_bytes": int(fmt.get("size", 0))}


# ---------------------------------------------------------------------------
# Personnalisation logo / prix / photo produit
# ---------------------------------------------------------------------------
_PRICE_RE = re.compile(
    r"^\s*(\d{1,6})(?:[.,](\d{1,2}))?\s*"
    r"(€|EUR|DH|MAD|درهم|\$|USD)?\s*$", re.I)
_CURRENCY = {"eur": "€", "€": "€", "dh": "DH", "mad": "DH",
             "درهم": "درهم", "$": "$", "usd": "$"}


def parse_price(raw):
    """'24,99 €' / '24.99' / '49 DH' -> affichage normalisé, ou PersoError.

    Refuse tout le reste (texte libre, lieu, allégation) : le prix est la
    seule couche de texte ajoutée, il ne doit rien contenir d'autre.
    Sans devise, € par défaut (dit dans le manifeste)."""
    if raw is None or (isinstance(raw, str) and not raw.strip()):
        return None
    if not isinstance(raw, str) or len(raw) > 24:
        raise PersoError("prix invalide : format attendu ex. « 24,99 € » ou « 49 DH »")
    m = _PRICE_RE.match(raw)
    if not m:
        raise PersoError("prix invalide : format attendu ex. « 24,99 € » ou « 49 DH » "
                         "(aucun texte libre autorisé)")
    whole, cents, cur = m.group(1), m.group(2), m.group(3)
    value = int(whole) + (int((cents or "0").ljust(2, "0")) / 100)
    if value <= 0:
        raise PersoError("prix invalide : doit être supérieur à 0")
    symbol = _CURRENCY[(cur or "€").lower()]
    amount = whole.lstrip("0") or "0"
    if cents:
        amount += "," + cents.ljust(2, "0")
    return f"{amount} {symbol}"


def _sniff_image(data):
    """Format réel d'après les magic bytes, jamais l'extension déclarée."""
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if data.startswith(b"\xff\xd8\xff"):
        return "jpeg"
    if len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "webp"
    return None


def _png_has_alpha(data):
    # IHDR: color type à l'offset 25 (4 = gris+alpha, 6 = RGBA) ou chunk tRNS
    return len(data) > 26 and (data[25] in (4, 6) or b"tRNS" in data[:4096])


def validate_upload(raw, kind):
    """Valide un upload {name, data_base64} (ou data-URL). Retourne un dict
    {kind, name, format, width, height, size_bytes, sha256, data, warnings}
    ou lève PersoError. Décodage réel vérifié par ffmpeg sur fichier
    temporaire au nom généré par nous (jamais le nom client)."""
    if raw is None:
        return None
    name, b64 = "", raw
    if isinstance(raw, dict):
        name, b64 = str(raw.get("name") or ""), raw.get("data_base64")
    if not isinstance(b64, str) or not b64:
        raise PersoError(f"{kind} : fichier manquant ou illisible")
    if b64.startswith("data:"):
        b64 = b64.split(",", 1)[-1]
    limit = MAX_LOGO_BYTES if kind == "logo" else MAX_PHOTO_BYTES
    if len(b64) > (limit * 4 // 3 + 1024):
        raise PersoError(f"{kind} : fichier trop grand (max {limit // (1024 * 1024)} Mio)")
    try:
        data = base64.b64decode(b64, validate=True)
    except (binascii.Error, ValueError):
        raise PersoError(f"{kind} : encodage base64 invalide") from None
    if not data or len(data) > limit:
        raise PersoError(f"{kind} : fichier trop grand (max {limit // (1024 * 1024)} Mio)")
    fmt = _sniff_image(data)
    if kind == "logo" and fmt != "png":
        raise PersoError("logo : PNG uniquement (transparence conseillée)")
    if kind == "photo" and fmt not in ("png", "jpeg", "webp"):
        raise PersoError("photo produit : PNG, JPEG ou WebP uniquement")
    sha = hashlib.sha256(data).hexdigest()
    cached = _VALIDATED_CACHE.get((kind, sha))
    if cached:  # même fichier déjà décodé/vérifié dans cette session serveur
        return {**cached, "data": data,
                "name": re.sub(r"[^\w.\- ]+", "_", Path(name).name)[:80]
                or cached["name"]}
    suffix = {"png": ".png", "jpeg": ".jpg", "webp": ".webp"}[fmt]
    tmp = None
    try:
        with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as fh:
            fh.write(data)
            tmp = Path(fh.name)
        # Un seul ffmpeg : décodage réel d'une frame (attrape tronqué/corrompu
        # dont l'en-tête seul passerait) + dimensions lues dans son rapport.
        r = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(tmp),
                            "-frames:v", "1", "-f", "null", "-"],
                           capture_output=True, text=True, timeout=30)
        m = re.search(r"Video:.*?\b(\d{2,5})x(\d{2,5})\b", r.stderr or "")
        if r.returncode or not m:
            raise PersoError(f"{kind} : image corrompue ou illisible "
                             "(décodage impossible)")
        width, height = int(m.group(1)), int(m.group(2))
    finally:
        if tmp is not None:
            tmp.unlink(missing_ok=True)
    lo, hi = (32, 2048) if kind == "logo" else (128, 4096)
    if not (lo <= width <= hi and lo <= height <= hi):
        raise PersoError(f"{kind} : dimensions {width}×{height} hors limites "
                         f"({lo}–{hi} px par côté)")
    ratio = width / height
    if not (0.2 <= ratio <= 5.0):
        raise PersoError(f"{kind} : proportions extrêmes ({width}×{height}) refusées")
    warnings = []
    if kind == "logo" and not _png_has_alpha(data):
        warnings.append("logo PNG sans transparence : fond rectangulaire visible")
    safe_name = re.sub(r"[^\w.\- ]+", "_", Path(name).name)[:80] or f"{kind}{suffix}"
    meta = {"kind": kind, "name": safe_name, "format": fmt, "width": width,
            "height": height, "size_bytes": len(data), "sha256": sha,
            "warnings": warnings}
    if len(_VALIDATED_CACHE) >= 64:
        _VALIDATED_CACHE.clear()
    _VALIDATED_CACHE[(kind, sha)] = meta
    return {**meta, "data": data}


def parse_perso(raw):
    """Normalise le bloc personnalisation du payload (ou None si absent).
    Lève PersoError avant toute recherche/rendu si invalide."""
    if raw is None:
        return None
    if not isinstance(raw, dict):
        raise PersoError("personnalisation : objet attendu")
    price = parse_price(raw.get("price"))
    logo = validate_upload(raw.get("logo"), "logo")
    photo = validate_upload(raw.get("photo"), "photo")
    if price is None and logo is None and photo is None:
        return None
    rights = raw.get("rights_declared") is True
    if (logo or photo) and not rights:
        raise PersoError("droits : coche la déclaration de droits sur le logo "
                         "et/ou la photo pour continuer (manifeste de droits)")
    return {"price": price, "logo": logo, "photo": photo,
            "rights_declared": rights}


def layout_perso(fmt, perso):
    """Boîtes de placement en zones sûres (proportionnel au QC 1080×1920 :
    gauche 60, droite 120, haut 120, bas 15 %). Pur et testable.
    Logo haut-gauche, photo carte bas-gauche, prix bas-droite (seule
    couche texte). Photo et prix ne se chevauchent jamais : la photo
    rétrécit, puis la police, sinon PersoError."""
    w, h = FORMATS[fmt]
    ml = math.ceil(w * 60 / 1080)
    mr = math.ceil(w * 120 / 1080)
    mt = math.ceil(h * 120 / 1920)
    bottom = math.ceil(h * 0.15)
    boxes = {"safe": {"margin_l": ml, "margin_r": mr, "margin_top": mt,
                      "bottom_reserved": bottom, "width": w, "height": h}}
    if perso.get("logo"):
        lg = perso["logo"]
        scale = min((w * 0.34) / lg["width"], (h * 0.10) / lg["height"])
        lw = max(2, int(lg["width"] * scale) // 2 * 2)
        lh = max(2, int(lg["height"] * scale) // 2 * 2)
        boxes["logo"] = {"x": ml, "y": mt, "w": lw, "h": lh}
    price = perso.get("price")
    font = min(64, max(28, round(w * 0.064)))
    price_box = None
    while price:
        pad = round(font * 0.45)
        # Estimation conservatrice (DejaVu Bold ≈ 0,63 em/chiffre) :
        # le bord droit réel est exact via l'expression drawtext.
        est_w = math.ceil(len(price) * font * 0.68) + 2 * pad
        price_box = {"x": w - mr - est_w, "y": h - bottom - (font + 2 * pad),
                     "w": est_w, "h": font + 2 * pad,
                     "font_size": font, "pad": pad}
        if price_box["x"] >= ml or font <= 24:
            break
        font -= 4
    if price_box and price_box["x"] < ml:
        raise PersoError("prix trop long pour la zone sûre de ce format")
    if perso.get("photo"):
        # Carte au plus près des proportions réelles de la photo (recadrage
        # minimal), bornée en largeur et en hauteur de zone sûre.
        ratio = min(1.6, max(0.8, perso["photo"]["width"] / perso["photo"]["height"]))
        max_ph = int(h * (0.42 if w > h else 0.32)) // 2 * 2
        pw = int(w * 0.36) // 2 * 2
        if price_box:  # pas de chevauchement photo / prix
            avail = price_box["x"] - ml - 16
            if pw > avail:
                pw = avail // 2 * 2
            if pw < w * 0.20:
                raise PersoError("photo + prix ne tiennent pas en zone sûre "
                                 "dans ce format : raccourcis le prix")
        ph = int(pw / ratio) // 2 * 2
        if ph > max_ph:
            ph = max_ph
            pw = int(ph * ratio) // 2 * 2
        boxes["photo"] = {"x": ml, "y": h - bottom - ph, "w": pw, "h": ph}
    if price_box:
        boxes["price"] = price_box
    return boxes


def qc_perso(perso, boxes, template):
    """QC bloquant de la couche ajoutée (pas du clip source, réutilisé tel
    quel) : 1 couche texte, zones sûres, prix synchronisé produit."""
    errs = []
    try:
        from shadowx_qc import qc_text_layers
        events = ([{"start": 0, "dur": 1, "layer": "slot",
                    "text": perso["price"]}] if perso.get("price") else [])
        errs += qc_text_layers(events)
    except ImportError:
        pass
    safe = boxes["safe"]
    for kind in ("logo", "photo", "price"):
        b = boxes.get(kind)
        if not b:
            continue
        if b["x"] < safe["margin_l"] or b["x"] + b["w"] > safe["width"] - safe["margin_r"]:
            errs.append(f"{kind}: hors zone sûre horizontale")
        if b["y"] < safe["margin_top"] or \
                b["y"] + b["h"] > safe["height"] - safe["bottom_reserved"]:
            errs.append(f"{kind}: hors zone sûre verticale (bas 15 % réservé)")
    placed = [boxes[k] for k in ("logo", "photo", "price") if k in boxes]
    for i, a in enumerate(placed):
        for b in placed[i + 1:]:
            if a["x"] < b["x"] + b["w"] and b["x"] < a["x"] + a["w"] and \
                    a["y"] < b["y"] + b["h"] and b["y"] < a["y"] + a["h"]:
                errs.append("personnalisation: éléments qui se chevauchent")
    if perso.get("price") and not perso.get("photo"):
        tags = template.get("tags") or {}
        is_product = (template.get("category") == "e-commerce"
                      or tags.get("scene") == "produit-studio"
                      or "prix" in (template.get("overlay_slots") or []))
        if not is_product:
            errs.append("prix: aucun plan produit (ni photo produit, ni template "
                        "produit) — prix non synchronisé, bloqué (règle QC)")
    return errs


def _font_for(price):
    cands = FONT_AR_CANDIDATES if price and "درهم" in price else FONT_CANDIDATES
    for c in cands:
        if Path(c).is_file():
            return c
    raise PersoError("police prix introuvable sur cette machine (DejaVu Sans Bold)")


def make_export_perso(clip, fmt, perso, template):
    """Export personnalisé déterministe + manifeste de droits sidecar.
    Retourne (out, reused, manifest_path, boxes)."""
    w, h = FORMATS[fmt]
    boxes = layout_perso(fmt, perso)
    errs = qc_perso(perso, boxes, template)
    if errs:
        raise PersoError("QC personnalisation bloquant : " + " ; ".join(errs))
    st = clip.stat()
    key_src = "|".join([
        PERSO_LAYOUT_VERSION, str(clip), str(st.st_size), str(int(st.st_mtime)),
        fmt, perso.get("price") or "",
        (perso.get("logo") or {}).get("sha256", ""),
        (perso.get("photo") or {}).get("sha256", "")])
    key = hashlib.sha256(key_src.encode()).hexdigest()[:12]
    name = f"shadowx-perso-{key}-{fmt.replace(':', 'x')}.mp4"
    out = EXPORTS / name
    manifest_path = EXPORTS / (name[:-4] + ".manifest.json")
    warnings = [w_ for a in (perso.get("logo"), perso.get("photo")) if a
                for w_ in a["warnings"]]
    warnings.append("texte déjà incrusté dans le clip source non détectable : "
                    "vérifier visuellement (1 couche ajoutée seulement)")
    if out.is_file() and out.stat().st_size > 0 and manifest_path.is_file():
        return out, True, manifest_path, boxes, warnings
    EXPORTS.mkdir(parents=True, exist_ok=True)
    tmpdir = Path(tempfile.mkdtemp(prefix=".perso-", dir=EXPORTS))
    try:
        inputs = ["-i", str(clip)]
        filt = [f"[0:v]scale={w}:{h}:force_original_aspect_ratio=increase,"
                f"crop={w}:{h},fps=30,setsar=1,format=yuv420p[base]"]
        cur, idx = "base", 1
        if perso.get("logo"):
            p = tmpdir / "logo.png"
            p.write_bytes(perso["logo"]["data"])
            inputs += ["-i", str(p)]
            b = boxes["logo"]
            filt.append(f"[{idx}:v]scale={b['w']}:{b['h']},format=rgba[logo]")
            filt.append(f"[{cur}][logo]overlay={b['x']}:{b['y']}[v{idx}]")
            cur, idx = f"v{idx}", idx + 1
        if perso.get("photo"):
            suffix = {"png": ".png", "jpeg": ".jpg", "webp": ".webp"}[
                perso["photo"]["format"]]
            p = tmpdir / f"photo{suffix}"
            p.write_bytes(perso["photo"]["data"])
            inputs += ["-i", str(p)]
            b = boxes["photo"]
            filt.append(
                f"[{idx}:v]scale={b['w'] - 8}:{b['h'] - 8}:"
                "force_original_aspect_ratio=increase,"
                f"crop={b['w'] - 8}:{b['h'] - 8},"
                f"pad={b['w']}:{b['h']}:4:4:white,format=yuv420p[photo]")
            filt.append(f"[{cur}][photo]overlay={b['x']}:{b['y']}[v{idx}]")
            cur, idx = f"v{idx}", idx + 1
        if perso.get("price"):
            b, safe = boxes["price"], boxes["safe"]
            text = perso["price"].replace("\\", "\\\\").replace(":", "\\:") \
                .replace("'", "\\'").replace("%", "\\%")
            filt.append(
                f"[{cur}]drawtext=fontfile={_font_for(perso['price'])}:"
                f"text='{text}':fontsize={b['font_size']}:fontcolor=white:"
                f"box=1:boxcolor=black@0.55:boxborderw={b['pad']}:"
                f"x=w-{safe['margin_r'] + b['pad']}-text_w:"
                f"y=h-{safe['bottom_reserved'] + b['pad']}-text_h[vout]")
            cur = "vout"
        tmp = EXPORTS / (name + ".tmp.mp4")
        cmd = ["ffmpeg", "-y", "-v", "error", *inputs,
               "-filter_complex", ";".join(filt),
               "-map", f"[{cur}]", "-map", "0:a?",
               "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-x264-params", "subme=1",
               "-c:a", "aac", "-b:a", "128k", "-ar", "48000",
               "-movflags", "+faststart", str(tmp)]
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
        if r.returncode or not tmp.is_file() or tmp.stat().st_size == 0:
            tmp.unlink(missing_ok=True)
            raise RuntimeError(f"ffmpeg personnalisation échec: {(r.stderr or '')[-500:]}")
        tmp.replace(out)
    finally:
        shutil.rmtree(tmpdir, ignore_errors=True)
    manifest = {
        "schema": "shadowx-perso-manifest-v1",
        "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "export": name, "format": fmt,
        "template_id": template.get("id"),
        "template_label": manager.template_label(template),
        "source_clip": clip.name, "gpu_cost": 0, "ai_generation": False,
        "price": perso.get("price"),
        "text_layers_added": 1 if perso.get("price") else 0,
        "layout": boxes,
        "qc": {"errors": [], "rules": [
            "1 seule couche de texte ajoutée (prix)",
            "zones sûres: gauche 60/1080, droite 120/1080, haut 120/1920, bas 15%",
            "prix synchronisé produit (photo ou template produit)",
            "aucun chevauchement logo/photo/prix"]},
        "assets": [
            {"kind": a["kind"], "original_name": a["name"], "format": a["format"],
             "width": a["width"], "height": a["height"],
             "size_bytes": a["size_bytes"], "sha256": a["sha256"],
             "rights": "déclarés par l'utilisateur, non vérifiés par ShadowX",
             "rights_declared": perso["rights_declared"]}
            for a in (perso.get("logo"), perso.get("photo")) if a],
        "warnings": warnings,
        "note": "Fichiers uploadés non conservés (hashs seulement). "
                "Aucune publication, aucun paiement.",
    }
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=1),
                             encoding="utf-8")
    return out, False, manifest_path, boxes, warnings


def make_export(clip, fmt):
    """Export MP4 au format demandé, déterministe : même clip + même format
    = même fichier réutilisé (2e demande quasi instantanée)."""
    w, h = FORMATS[fmt]
    st = clip.stat()
    key = hashlib.sha256(
        f"{clip}|{st.st_size}|{int(st.st_mtime)}|{fmt}|{w}x{h}".encode()).hexdigest()[:12]
    name = f"shadowx-{key}-{fmt.replace(':', 'x')}.mp4"
    out = EXPORTS / name
    if out.is_file() and out.stat().st_size > 0:
        return out, True
    EXPORTS.mkdir(parents=True, exist_ok=True)
    tmp = EXPORTS / (name + ".tmp.mp4")
    vf = (f"scale={w}:{h}:force_original_aspect_ratio=increase,"
          f"crop={w}:{h},fps=30,setsar=1,format=yuv420p")
    cmd = ["ffmpeg", "-y", "-v", "error", "-i", str(clip),
           "-map", "0:v:0", "-map", "0:a?",
           "-vf", vf, "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-x264-params", "subme=1",
           "-c:a", "aac", "-b:a", "128k", "-ar", "48000",
           "-movflags", "+faststart", str(tmp)]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=180)
    if r.returncode or not tmp.is_file() or tmp.stat().st_size == 0:
        tmp.unlink(missing_ok=True)
        raise RuntimeError(f"ffmpeg échec: {(r.stderr or '')[-500:]}")
    tmp.replace(out)  # atomique : jamais un export à moitié écrit servi
    return out, False


def generate(text, lang, fmt, perso_raw=None):
    """Cœur 1 clic. Retourne un dict JSON-sérialisable (hit/miss/review).
    perso_raw optionnel {price, logo, photo, rights_declared} : validé
    avant tout (PersoError si invalide), appliqué seulement sur hit réel."""
    t0 = time.perf_counter()
    perso = parse_perso(perso_raw)
    # Le manager ne connaît que fr/ar ; l'EN passe par ses règles FR
    # (scoring lexical inchangé), seule la réponse est traduite ici.
    req = manager.parse_request(text, {"format": fmt,
                                       "lang": lang if lang in ("fr", "ar") else "fr"})
    flags = manager.risk_flags(req)
    if flags:
        return {"status": "human_review", "hit": False, "flags": flags,
                "message": MSG["human_review"][lang], "download_url": None,
                "elapsed_s": round(time.perf_counter() - t0, 3)}
    idx = manager.load_index()
    scored = manager.score_templates(req, idx)
    candidates = [{"id": t["id"], "label": manager.template_label(t), "score": s}
                  for s, t in scored[:3]]
    best_score, best = scored[0]
    base = {"score": best_score, "threshold": HIT_THRESHOLD,
            "template_id": best["id"], "template_label": manager.template_label(best),
            "intent": req.get("intent"), "format": fmt, "lang": lang,
            "candidates": candidates, "gpu_cost": 0, "ai_generation": False,
            "personalization_requested": bool(perso)}
    if best_score < HIT_THRESHOLD:
        return {**base, "status": "miss", "hit": False, "download_url": None,
                "message": MSG["miss"][lang],
                "elapsed_s": round(time.perf_counter() - t0, 3)}
    clip, clip_kind = resolve_real_clip(best)
    if clip is None:
        return {**base, "status": "hit_no_clip", "hit": True, "clip_kind": clip_kind,
                "download_url": None, "message": MSG["hit_no_clip"][lang],
                "elapsed_s": round(time.perf_counter() - t0, 3)}
    if not _RENDER_LOCK.acquire(blocking=False):
        return {**base, "status": "busy", "hit": True, "download_url": None,
                "message": "Un export est déjà en cours, réessaie dans quelques secondes.",
                "elapsed_s": round(time.perf_counter() - t0, 3)}
    perso_info = None
    try:
        if perso:
            boxes = layout_perso(fmt, perso)
            qc_errs = qc_perso(perso, boxes, best)
            if qc_errs:
                return {**base, "status": "qc_blocked", "hit": True,
                        "clip_kind": clip_kind, "download_url": None,
                        "qc_errors": qc_errs,
                        "message": "QC bloquant, rien n'a été produit : "
                                   + " ; ".join(qc_errs),
                        "elapsed_s": round(time.perf_counter() - t0, 3)}
            out, reused, manifest_path, boxes, warnings = \
                make_export_perso(clip, fmt, perso, best)
            perso_info = {
                "price": perso.get("price"),
                "logo": bool(perso.get("logo")),
                "photo": bool(perso.get("photo")),
                "text_layers_added": 1 if perso.get("price") else 0,
                "layout": boxes, "qc_errors": [], "warnings": warnings,
                "manifest_url": f"/download/{manifest_path.name}",
            }
        else:
            out, reused = make_export(clip, fmt)
    finally:
        _RENDER_LOCK.release()
    result = {**base, "status": "hit", "hit": True, "clip_kind": clip_kind,
              "source_clip": clip.name, "export_reused": reused,
              "download_url": f"/download/{out.name}", "export": probe(out),
              "message": MSG["hit"][lang],
              "elapsed_s": round(time.perf_counter() - t0, 3)}
    if perso_info:
        result["personalization"] = perso_info
    return result


# ---------------------------------------------------------------------------
# Mode Boutique PRO v3 (vague 5) — rendu shadowx_boutique_v3 + porte QC
# ---------------------------------------------------------------------------
_BRAND_RE = re.compile(r"^[\wÀ-ÿ][\wÀ-ÿ '&.\-]{1,39}$")
_URL_RE = re.compile(r"^https?://[A-Za-z0-9.\-]+(:\d+)?(/[A-Za-z0-9._~%\-/]*)?$")


def parse_pro(payload):
    """Valide le payload mode pro. Lève PersoError (HTTP 400) si invalide,
    avant tout rendu. Photos : 0 (démo) ou exactement 4 vues."""
    if not isinstance(payload, dict):
        raise PersoError("mode pro : objet JSON attendu")
    metier = payload.get("metier", "boutique_ecommerce")
    if metier not in PRO_METIERS:
        raise PersoError(f"métier {metier!r} pas encore au niveau pro "
                         f"(branché : {', '.join(PRO_METIERS)}) — "
                         "rien n'est simulé")
    theme = payload.get("theme", "ivoire-prune")
    if theme not in PRO_THEMES:
        raise PersoError(f"thème invalide (choix : {', '.join(PRO_THEMES)})")
    brand = str(payload.get("brand") or PRO_DEMO["brand"]).strip()
    if not _BRAND_RE.match(brand):
        raise PersoError("marque invalide (2 à 40 caractères, lettres/"
                         "chiffres/espaces/'-&.)")
    product = str(payload.get("product") or PRO_DEMO["product"]).strip()
    if not _BRAND_RE.match(product):
        raise PersoError("produit invalide (2 à 40 caractères)")
    price = parse_price(payload.get("price") or PRO_DEMO["price"])
    url = str(payload.get("url") or PRO_DEMO["url"]).strip()
    if len(url) > 120 or not _URL_RE.match(url):
        raise PersoError("URL invalide (http(s)://domaine/chemin, "
                         "120 caractères max, sans espaces ni paramètres)")
    voice = payload.get("voice", "cache")
    if voice not in PRO_VOICES:
        raise PersoError(f"voix invalide (choix : {', '.join(PRO_VOICES)})")
    if voice == "cache" and (brand, product, price) != (
            PRO_DEMO["brand"], PRO_DEMO["product"], PRO_DEMO["price"]):
        raise PersoError(
            "voix « cache » = voix démo qui dit « Maison Lina, le sac "
            "en cuir, 349 DH » : incohérente avec ta marque/prix/produit. "
            "Choisis « muet » (musique + SFX) ou « edge » (synthèse "
            "fraîche, service parfois injoignable).")
    raw_photos = payload.get("photos") or []
    if not isinstance(raw_photos, list) or len(raw_photos) not in (0, 4):
        raise PersoError("photos produit : 0 (photos démo) ou exactement "
                         "4 vues (face studio, porté, face coloris, porté)")
    photos = [validate_upload(p, "photo") for p in raw_photos]
    rights = payload.get("rights_declared") is True
    if photos and not rights:
        raise PersoError("droits : coche la déclaration de droits sur "
                         "les 4 photos pour continuer (manifeste)")
    return {"metier": metier, "theme": theme, "brand": brand,
            "product": product, "price": price, "url": url,
            "voice": voice, "photos": photos, "rights_declared": rights}


def _pro_result(key, out_dir, reused, elapsed, warnings):
    """Résultat pro depuis les fichiers du rendu (rapport QC + manifeste).
    Porte de livraison : livrable seulement si score >= QC_PRO_MIN ET
    verdict pro ET 0 bloqueur ; sinon aucun téléchargement vidéo."""
    report = json.loads((out_dir / "rapport-qc-v3.json")
                        .read_text(encoding="utf-8"))
    qc = report["qc_visuel"]
    score, blocking = qc["score"], qc.get("blocking") or []
    livrable = bool(qc.get("livrable")) and score >= QC_PRO_MIN \
        and not blocking
    flat_mp4 = EXPORTS / f"shadowx-pro-{key}.mp4"
    flat_manifest = EXPORTS / f"shadowx-pro-{key}.manifest.json"
    flat_qc = EXPORTS / f"shadowx-pro-{key}.qc.json"
    # Manifeste + rapport : copie octet pour octet, contenu inchangé,
    # téléchargeables même si la livraison est bloquée.
    flat_manifest.write_bytes((out_dir / "manifeste-v3.json").read_bytes())
    flat_qc.write_bytes((out_dir / "rapport-qc-v3.json").read_bytes())
    if livrable:
        src = out_dir / "metier-boutique_ecommerce-fr-9x16-v3.mp4"
        if not flat_mp4.is_file() or flat_mp4.stat().st_size != src.stat().st_size:
            shutil.copyfile(src, flat_mp4)
    elif flat_mp4.is_file():
        flat_mp4.unlink()       # jamais de vidéo téléchargeable si bloqué
    manifest = json.loads(flat_manifest.read_text(encoding="utf-8"))
    base = {"mode": PRO_MODE, "metier": "boutique_ecommerce",
            "theme": report.get("theme"), "voice_mode": report.get("voice_mode"),
            "qc_score": score, "qc_min": QC_PRO_MIN,
            "qc_verdict": qc.get("verdict"), "qc_blocking": blocking,
            "qc_warnings": qc.get("warnings") or [],
            "livrable": livrable, "export_reused": reused,
            "manifest_url": f"/download/{flat_manifest.name}",
            "qc_url": f"/download/{flat_qc.name}",
            "manifest_verdict": manifest.get("verdict"),
            "manifest_commercial": manifest.get("verdict_commercial"),
            "warnings": warnings, "gpu_cost": 0, "ai_generation": False,
            "elapsed_s": round(elapsed, 3)}
    if livrable:
        return {**base, "status": "pro_hit", "hit": True,
                "download_url": f"/download/{flat_mp4.name}",
                "export": probe(flat_mp4),
                "message": f"Rendu Boutique PRO v3 livrable : QC visuel "
                           f"{score}/100 (≥ {QC_PRO_MIN}), 0 bloqueur. "
                           "Manifeste de droits à lire avant tout "
                           "usage commercial."}
    return {**base, "status": "qc_blocked_pro", "hit": False,
            "download_url": None,
            "message": f"⛔ LIVRAISON BLOQUÉE : QC visuel {score}/100 "
                       f"(minimum {QC_PRO_MIN})"
                       + (f", bloqueurs : {' ; '.join(blocking)}"
                          if blocking else "")
                       + ". Ce rendu n'est PAS au niveau pro, aucune "
                         "vidéo n'est téléchargeable. Score, bloqueurs, "
                         "manifeste et rapport QC ci-dessous."}


def generate_pro(payload):
    """Rendu Boutique PRO v3 en 1 clic. Même demande = résultat réutilisé
    (clé de contenu, score du rapport d'origine). Ne touche jamais à
    exports/metier-boutique-v3/ (exports UI séparés)."""
    t0 = time.perf_counter()
    pro = parse_pro(payload)
    warnings = []
    if not pro["photos"]:
        warnings.append("photos démo Maison Lina (droits non vérifiés) : "
                        "démo interne, commercial bloqué au manifeste")
    if ".example" in pro["url"]:
        warnings.append("URL .example de démo : QR/CTA non réels, "
                        "commercial bloqué au manifeste")
    if pro["product"] != PRO_DEMO["product"]:
        warnings.append("textes visuels du template v3 orientés sac "
                        "(« Le sac signature », chaîne dorée…) : "
                        "vérifier la cohérence avec ton produit")
    if pro["voice"] == "muet":
        warnings.append("sans voix off : musique + SFX seulement")
    # Le hash du code de rendu fait partie de la clé : un correctif
    # (ex. synchronisation thème/QC vague 5) invalide les anciens
    # résultats au lieu de resservir un blocage périmé.
    code_hash = hashlib.sha256(
        (ROOT / "shadowx_boutique_v3.py").read_bytes()).hexdigest()[:12]
    key_src = json.dumps(
        {k: pro[k] for k in ("metier", "theme", "brand", "product",
                             "price", "url", "voice")},
        sort_keys=True, ensure_ascii=False) + "|" + code_hash + "|" + (
        "|".join(p["sha256"] for p in pro["photos"])
        if pro["photos"] else "demo-photos-v3")
    key = hashlib.sha256(key_src.encode()).hexdigest()[:12]
    out_dir = EXPORTS / f"pro-{key}"
    if (out_dir / "rapport-qc-v3.json").is_file() and \
            (out_dir / "manifeste-v3.json").is_file() and \
            (out_dir / "metier-boutique_ecommerce-fr-9x16-v3.mp4").is_file():
        return _pro_result(key, out_dir, True,
                           time.perf_counter() - t0, warnings)
    if not _RENDER_LOCK.acquire(blocking=False):
        return {"mode": PRO_MODE, "status": "busy", "hit": False,
                "download_url": None,
                "message": "Un export est déjà en cours, réessaie dans "
                           "quelques secondes.",
                "elapsed_s": round(time.perf_counter() - t0, 3)}
    uploads = None
    try:
        EXPORTS.mkdir(parents=True, exist_ok=True)
        out_dir.mkdir(parents=True, exist_ok=True)
        if pro["photos"]:
            uploads = Path(tempfile.mkdtemp(prefix=".pro-up-", dir=EXPORTS))
            photo_paths = []
            for i, p in enumerate(pro["photos"], 1):
                suffix = {"png": ".png", "jpeg": ".jpg",
                          "webp": ".webp"}[p["format"]]
                fp = uploads / f"photo-{i}{suffix}"
                fp.write_bytes(p["data"])
                photo_paths.append(str(fp))
        else:
            photo_paths = None       # photos démo du module v3
        import shadowx_boutique_v3 as v3
        url_short = pro["url"].split("://", 1)[-1]
        req_extra = {"brand": pro["brand"], "product": pro["product"],
                     "price": pro["price"], "url": pro["url"],
                     "cta": f"Commandez sur {url_short}",
                     "contact": f"Commande et contact : {url_short}"}
        try:
            v3.render_v3(out_dir, photos=photo_paths, req_extra=req_extra,
                         voice_mode=pro["voice"], theme_name=pro["theme"])
        except AssertionError:
            # Porte QC : rapport + manifeste déjà écrits par render_v3.
            if (out_dir / "rapport-qc-v3.json").is_file():
                return _pro_result(key, out_dir, False,
                                   time.perf_counter() - t0, warnings)
            raise
        except Exception as exc:
            # Échec honnête (photo QC/détourage, Edge injoignable…) :
            # rien n'est livré, la cause est affichée, pas de fallback.
            return {"mode": PRO_MODE, "status": "pro_failed", "hit": False,
                    "download_url": None, "theme": pro["theme"],
                    "voice_mode": pro["voice"], "warnings": warnings,
                    "message": "Rendu pro impossible, rien n'a été livré : "
                               f"{str(exc)[:400]}",
                    "elapsed_s": round(time.perf_counter() - t0, 3)}
        return _pro_result(key, out_dir, False,
                           time.perf_counter() - t0, warnings)
    finally:
        if uploads is not None:
            shutil.rmtree(uploads, ignore_errors=True)
        _RENDER_LOCK.release()


PAGE = r"""<!DOCTYPE html>
<html lang="fr" dir="ltr">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>ShadowX — vidéo en 1 clic (cache local)</title>
<style>
  body{font-family:system-ui,sans-serif;margin:0;background:#14101c;color:#f2eef8}
  main{max-width:720px;margin:0 auto;padding:24px 16px 48px}
  h1{font-size:28px;margin:8px 0 4px} .sub{color:#b9aed6;margin:0 0 16px}
  .card{background:#1f1830;border:1px solid #352a52;border-radius:14px;padding:18px}
  label{display:block;font-weight:600;margin:14px 0 6px}
  textarea,select,input[type=text],input[type=file]{width:100%;box-sizing:border-box;
    padding:12px;border-radius:10px;
    border:1px solid #4a3a73;background:#120d1f;color:#fff;font-size:16px}
  fieldset{border:1px solid #352a52;border-radius:12px;margin-top:18px;padding:6px 14px 14px}
  legend{font-weight:700;padding:0 6px}
  .check{display:flex;gap:10px;align-items:flex-start;font-weight:400;font-size:14px}
  .check input{margin-top:3px;width:20px;height:20px;flex:none}
  img.thumb{display:none;max-height:72px;max-width:100%;margin-top:8px;border-radius:8px;
    background:repeating-conic-gradient(#2a2145 0% 25%,#1a1429 0% 50%) 0 0/16px 16px}
  .row{display:flex;gap:12px}.row>div{flex:1}
  button#go{width:100%;margin-top:20px;padding:16px;font-size:19px;font-weight:700;
    border:0;border-radius:12px;background:#7c2d4e;color:#fff;cursor:pointer}
  button#go:disabled{opacity:.55;cursor:wait}
  .chip{display:inline-block;margin:6px 6px 0 0;padding:6px 10px;border:1px solid #4a3a73;
    border-radius:999px;background:none;color:#d9d0f2;cursor:pointer;font-size:14px}
  #result{display:none;margin-top:18px}
  .badge{display:inline-block;padding:4px 12px;border-radius:999px;font-weight:700}
  .hit{background:#14532d}.miss{background:#7f1d1d}.warn{background:#713f12}
  video{width:100%;max-height:480px;background:#000;border-radius:10px;margin-top:12px}
  a.dl{display:inline-block;margin-top:12px;padding:12px 18px;background:#14532d;
    color:#fff;border-radius:10px;text-decoration:none;font-weight:700}
  .muted{color:#b9aed6;font-size:14px} ul{margin:8px 0;padding-inline-start:20px}
  .honest{border-inline-start:4px solid #7c2d4e;padding:8px 12px;background:#1a1429;
    border-radius:8px;font-size:14px;color:#d9d0f2}
</style>
</head>
<body>
<main>
  <h1>ShadowX</h1>
  <p class="sub" id="t-sub"></p>
  <p class="honest" id="t-honest"></p>
  <div class="card">
    <label for="mode">Mode</label>
    <select id="mode">
      <option value="cache">Cache 1 clic — réutiliser un clip existant</option>
      <option value="boutique-pro-v3">Boutique PRO v3 — rendu pro 1080×1920 (FR, QC ≥ 70)</option>
    </select>
    <div id="cache-block">
    <label for="text" id="t-label"></label>
    <textarea id="text" rows="3" maxlength="500"></textarea>
    <div id="examples"></div>
    <div class="row">
      <div><label for="lang" id="t-lang"></label>
        <select id="lang">
          <option value="fr">Français</option>
          <option value="ar">العربية</option>
          <option value="en">English</option>
        </select></div>
      <div><label for="format" id="t-format"></label>
        <select id="format">
          <option value="9:16">9:16 — vertical (Reels/TikTok)</option>
          <option value="16:9">16:9 — horizontal (YouTube)</option>
          <option value="1:1">1:1 — carré (post)</option>
        </select></div>
    </div>
    <fieldset>
      <legend id="t-perso"></legend>
      <p class="muted" id="t-perso-note"></p>
      <div class="row">
        <div><label for="price" id="t-price"></label>
          <input type="text" id="price" maxlength="24" inputmode="decimal"
                 placeholder="24,99 €"></div>
        <div><label for="logo" id="t-logo"></label>
          <input type="file" id="logo" accept="image/png">
          <img class="thumb" id="logo-thumb" alt=""></div>
      </div>
      <label for="photo" id="t-photo"></label>
      <input type="file" id="photo" accept="image/png,image/jpeg,image/webp">
      <img class="thumb" id="photo-thumb" alt="">
      <label class="check" for="rights">
        <input type="checkbox" id="rights"><span id="t-rights"></span></label>
    </fieldset>
    </div>
    <fieldset id="pro-block" style="display:none">
      <legend>Boutique PRO v3 (FR, 9:16)</legend>
      <p class="muted">Rendu réel local (art + photo + audio pro), porte de
      livraison QC visuel ≥ 70/100 : en dessous, livraison bloquée et
      affichée comme telle, pas de faux « pro ». Manifeste de droits
      toujours téléchargeable. Sans photos : démo Maison Lina, droits
      non vérifiés, commercial bloqué.</p>
      <div class="row">
        <div><label for="pro-metier">Métier</label>
          <select id="pro-metier">
            <option value="boutique_ecommerce">Boutique e-commerce</option>
            <option value="cafe_restaurant" disabled>Café / restaurant — pas encore niveau pro</option>
            <option value="salon_beaute" disabled>Salon de beauté — pas encore niveau pro</option>
            <option value="immobilier" disabled>Immobilier — pas encore niveau pro</option>
            <option value="artisan" disabled>Artisan — pas encore niveau pro</option>
          </select></div>
        <div><label for="pro-theme">Thème</label>
          <select id="pro-theme">
            <option value="ivoire-prune">Ivoire-prune (démo v3)</option>
            <option value="noir-or">Noir-or (luxe sombre)</option>
            <option value="sauge-atelier">Sauge-atelier (naturel)</option>
            <option value="terracotta-sable">Terracotta-sable (cuir/artisanat)</option>
          </select></div>
      </div>
      <div class="row">
        <div><label for="pro-brand">Marque</label>
          <input type="text" id="pro-brand" maxlength="40" value="Maison Lina"></div>
        <div><label for="pro-product">Produit</label>
          <input type="text" id="pro-product" maxlength="40" value="Sac en cuir"></div>
      </div>
      <div class="row">
        <div><label for="pro-price">Prix</label>
          <input type="text" id="pro-price" maxlength="24" value="349 DH"></div>
        <div><label for="pro-voice">Voix</label>
          <select id="pro-voice">
            <option value="cache">Cache démo (dit Maison Lina, 349 DH)</option>
            <option value="muet">Sans voix (musique + SFX)</option>
            <option value="edge">Edge fraîche (peut timeouter)</option>
          </select></div>
      </div>
      <label for="pro-url">URL commande (QR de fin)</label>
      <input type="text" id="pro-url" maxlength="120"
             value="https://maisonlina.example/sac">
      <label>4 photos produit (optionnel : face studio, porté, face coloris, porté)</label>
      <input type="file" id="pro-photo-1" accept="image/png,image/jpeg,image/webp">
      <input type="file" id="pro-photo-2" accept="image/png,image/jpeg,image/webp">
      <input type="file" id="pro-photo-3" accept="image/png,image/jpeg,image/webp">
      <input type="file" id="pro-photo-4" accept="image/png,image/jpeg,image/webp">
      <label class="check" for="pro-rights">
        <input type="checkbox" id="pro-rights"><span>Je détiens les droits / la licence sur ces 4 photos (déclaration au manifeste, non vérifiée).</span></label>
    </fieldset>
    <button id="go"></button>
    <p class="muted" id="stats"></p>
  </div>
  <div class="card" id="result">
    <span class="badge" id="badge"></span>
    <p id="message"></p>
    <p id="qc-line" style="display:none;font-weight:700"></p>
    <p class="muted" id="meta"></p>
    <ul id="candidates"></ul>
    <video id="preview" controls playsinline style="display:none"></video>
    <br><a class="dl" id="download" href="#" download style="display:none"></a>
    <a class="dl" id="manifest" href="#" download style="display:none"></a>
    <a class="dl" id="qc-report" href="#" download style="display:none"></a>
    <p class="muted" id="perso-meta"></p>
  </div>
</main>
<script>
const I18N = {
 fr:{sub:"Ta vidéo en 1 clic, réutilisée depuis le cache local — 0 GPU, 0 €.",
  honest:"Honnête : ShadowX réutilise un clip déjà en cache, il ne génère pas de nouvelle vidéo IA. Si rien ne correspond, il le dit et ne produit rien.",
  label:"Décris ta vidéo", ph:"Ex. : vidéo collier tennis bijoux cadeau étrennes",
  lang:"Langue", format:"Format", go:"Générer / Réutiliser", busy:"Recherche dans le cache…",
  dl:"Télécharger la vidéo (MP4)", hit:"✅ Trouvé dans le cache", miss:"❌ Pas dans le cache",
  warn:"⚠️ À vérifier", seconds:"s", score:"score", closest:"Modèles les plus proches :",
  perso:"Personnalisation (optionnel, même clic)",
  persoNote:"Logo en haut, photo produit en carte, prix = seule couche de texte, en zones sûres. Un prix sans photo ni template produit est bloqué (QC). Les fichiers ne sont pas conservés, seul un manifeste de droits (hashs) est créé.",
  price:"Prix (ex. 24,99 €)", logo:"Logo PNG (max 2 Mio)", photo:"Photo produit PNG/JPEG/WebP (max 4 Mio)",
  rights:"Je détiens les droits / la licence sur ce logo et cette photo (déclaration inscrite au manifeste, non vérifiée).",
  manifest:"Manifeste de droits (JSON)", persoApplied:"Personnalisation appliquée",
  examples:["vidéo collier tennis bijoux cadeau étrennes",
            "plage coucher de soleil nature musique slow",
            "restaurant plat fumant pizza"]},
 ar:{sub:"فيديوك بنقرة واحدة، يُعاد استعماله من الذاكرة المحلية — دون GPU ودون تكلفة.",
  honest:"بصراحة: يعيد ShadowX استعمال مقطع موجود في الذاكرة، ولا يولّد فيديو جديدًا بالذكاء الاصطناعي. إن لم يوجد مطابق، يقول ذلك ولا ينتج شيئًا.",
  label:"صِف الفيديو الذي تريده", ph:"مثال: شاطئ غروب طبيعة موسيقى",
  lang:"اللغة", format:"الصيغة", go:"إنشاء / إعادة استعمال", busy:"جارٍ البحث في الذاكرة…",
  dl:"تحميل الفيديو (MP4)", hit:"✅ وُجد في الذاكرة", miss:"❌ غير موجود في الذاكرة",
  warn:"⚠️ يلزم تحقق", seconds:"ث", score:"النتيجة", closest:"أقرب النماذج:",
  perso:"التخصيص (اختياري، بنفس النقرة)",
  persoNote:"الشعار في الأعلى، صورة المنتج كبطاقة، السعر هو طبقة النص الوحيدة، داخل المناطق الآمنة. سعر بلا صورة منتج ولا نموذج منتج يُحظر (مراقبة جودة). لا تُحفظ الملفات، يُنشأ فقط بيان حقوق (بصمات).",
  price:"السعر (مثال 49 درهم)", logo:"شعار PNG (حتى 2 ميغابايت)", photo:"صورة المنتج PNG/JPEG/WebP (حتى 4 ميغابايت)",
  rights:"أملك الحقوق / الترخيص لهذا الشعار وهذه الصورة (تصريح يُسجَّل في البيان، غير مُتحقق منه).",
  manifest:"بيان الحقوق (JSON)", persoApplied:"طُبّق التخصيص",
  examples:["شاطئ غروب طبيعة موسيقى","مطعم طبق ساخن بيتزا","منتج تكبير بوتيك بيع"]},
 en:{sub:"Your video in 1 click, reused from the local cache — 0 GPU, €0.",
  honest:"Honest: ShadowX reuses a clip already in cache; it does not generate a new AI video. If nothing matches, it says so and produces nothing.",
  label:"Describe your video", ph:"E.g.: tennis necklace jewellery gift video",
  lang:"Language", format:"Format", go:"Generate / Reuse", busy:"Searching the cache…",
  dl:"Download the video (MP4)", hit:"✅ Found in cache", miss:"❌ Not in cache",
  warn:"⚠️ Needs review", seconds:"s", score:"score", closest:"Closest templates:",
  perso:"Personalization (optional, same click)",
  persoNote:"Logo top, product photo as a card, price = the only text layer, inside safe zones. A price with no product photo and no product template is blocked (QC). Files are not kept; only a rights manifest (hashes) is created.",
  price:"Price (e.g. 24,99 €)", logo:"Logo PNG (max 2 MiB)", photo:"Product photo PNG/JPEG/WebP (max 4 MiB)",
  rights:"I hold the rights / licence for this logo and photo (declaration recorded in the manifest, not verified).",
  manifest:"Rights manifest (JSON)", persoApplied:"Personalization applied",
  examples:["tennis necklace jewellery gift","beach sunset nature slow music",
            "restaurant steaming dish pizza"]}
};
const $ = id => document.getElementById(id);
function applyLang(){
  const lang = $("lang").value, t = I18N[lang];
  document.documentElement.lang = lang;
  document.documentElement.dir = (lang === "ar") ? "rtl" : "ltr";
  $("t-sub").textContent = t.sub; $("t-honest").textContent = t.honest;
  $("t-label").textContent = t.label; $("text").placeholder = t.ph;
  $("t-lang").textContent = t.lang; $("t-format").textContent = t.format;
  $("t-perso").textContent = t.perso; $("t-perso-note").textContent = t.persoNote;
  $("t-price").textContent = t.price; $("t-logo").textContent = t.logo;
  $("t-photo").textContent = t.photo; $("t-rights").textContent = t.rights;
  $("go").textContent = t.go;
  $("examples").replaceChildren(...t.examples.map(ex => {
    const b = document.createElement("button");
    b.className = "chip"; b.type = "button"; b.textContent = ex;
    b.onclick = () => { $("text").value = ex; };
    return b;
  }));
}
$("lang").addEventListener("change", applyLang);
applyLang();
for (const id of ["logo", "photo"]) {
  $(id).addEventListener("change", () => {
    const f = $(id).files[0], img = $(id + "-thumb");
    if (f) { img.src = URL.createObjectURL(f); img.style.display = "block"; }
    else { img.removeAttribute("src"); img.style.display = "none"; }
  });
}
function readFile(id) {
  const f = $(id).files[0];
  if (!f) return Promise.resolve(null);
  return new Promise((resolve, reject) => {
    const r = new FileReader();
    r.onload = () => resolve({name: f.name, data_base64: r.result});
    r.onerror = () => reject(new Error(id));
    r.readAsDataURL(f);
  });
}
fetch("/api/stats").then(r => r.json()).then(s => {
  $("stats").textContent = `Cache : ${s.templates} templates · ${s.clips} clips · 100 % local`;
}).catch(() => {});
$("mode").addEventListener("change", () => {
  const pro = $("mode").value === "boutique-pro-v3";
  $("pro-block").style.display = pro ? "block" : "none";
  $("cache-block").style.display = pro ? "none" : "block";
});
$("go").addEventListener("click", async () => {
  const lang = $("lang").value, t = I18N[lang], btn = $("go");
  const pro = $("mode").value === "boutique-pro-v3";
  btn.disabled = true;
  btn.textContent = pro ? "Rendu pro en cours (peut prendre ~1 min)…" : t.busy;
  try {
    let payload;
    if (pro) {
      const photos = (await Promise.all(
        [1,2,3,4].map(i => readFile("pro-photo-" + i)))).filter(Boolean);
      payload = {mode:"boutique-pro-v3", metier:$("pro-metier").value,
        theme:$("pro-theme").value, brand:$("pro-brand").value,
        product:$("pro-product").value, price:$("pro-price").value,
        url:$("pro-url").value, voice:$("pro-voice").value, photos,
        rights_declared:$("pro-rights").checked};
    } else {
      const [logo, photo] = await Promise.all([readFile("logo"), readFile("photo")]);
      payload = {text:$("text").value, lang, format:$("format").value,
        price:$("price").value || null, logo, photo,
        rights_declared:$("rights").checked};
    }
    const r = await fetch("/api/generate", {method:"POST",
      headers:{"Content-Type":"application/json"},
      body: JSON.stringify(payload)});
    const d = await r.json();
    $("result").style.display = "block";
    const badge = $("badge");
    badge.textContent = d.status === "hit" ? t.hit
      : d.status === "pro_hit" ? "✅ Boutique PRO v3 — livrable"
      : d.status === "qc_blocked_pro" ? "⛔ Livraison bloquée (QC < 70)"
      : d.status === "miss" ? t.miss : t.warn;
    badge.className = "badge " + ((d.status === "hit" || d.status === "pro_hit") ? "hit"
      : (d.status === "miss" || d.status === "qc_blocked_pro") ? "miss" : "warn");
    $("message").textContent = d.message || d.error || "";
    const qcLine = $("qc-line");
    if (d.qc_score !== undefined) {
      qcLine.style.display = "block";
      qcLine.textContent = `Score QC visuel : ${d.qc_score}/100 ` +
        `(minimum ${d.qc_min}, verdict ${d.qc_verdict})` +
        (d.theme ? ` · thème ${d.theme}` : "") +
        (d.voice_mode ? ` · voix ${d.voice_mode}` : "") +
        (d.export_reused ? " · résultat réutilisé (cache)" : "");
      qcLine.style.color = d.livrable ? "#4ade80" : "#f87171";
    } else { qcLine.style.display = "none"; }
    $("meta").textContent =
      (d.template_label ? d.template_label + " · " : "") +
      (d.score !== undefined ? t.score + " " + d.score + "/" + d.threshold + " · " : "") +
      (d.elapsed_s !== undefined ? d.elapsed_s + " " + t.seconds : "") +
      (d.export ? ` · ${d.export.width}×${d.export.height} · ${d.export.duration_s}s` : "");
    $("candidates").replaceChildren(...(d.candidates || []).map(c => {
      const li = document.createElement("li");
      li.textContent = `${c.label} (${t.score} ${c.score})`;
      return li;
    }));
    const has = Boolean(d.download_url);
    $("preview").style.display = has ? "block" : "none";
    $("download").style.display = has ? "inline-block" : "none";
    if (has) { $("preview").src = d.download_url;
               $("download").href = d.download_url; $("download").textContent = t.dl; }
    const p = d.personalization;
    const manifestUrl = p ? p.manifest_url : d.manifest_url;
    $("manifest").style.display = manifestUrl ? "inline-block" : "none";
    if (manifestUrl) { $("manifest").href = manifestUrl;
             $("manifest").textContent = t.manifest; }
    $("qc-report").style.display = d.qc_url ? "inline-block" : "none";
    if (d.qc_url) { $("qc-report").href = d.qc_url;
                    $("qc-report").textContent = "Rapport QC (JSON)"; }
    $("perso-meta").textContent = p
      ? `${t.persoApplied} : ${[p.logo && "logo", p.photo && "photo",
          p.price].filter(Boolean).join(" · ")} · QC OK`
      : [d.qc_errors ? d.qc_errors.join(" ; ") : "",
         d.qc_blocking && d.qc_blocking.length
           ? "Bloqueurs : " + d.qc_blocking.join(" ; ") : "",
         (d.warnings || []).join(" · ")].filter(Boolean).join(" — ");
  } catch (e) {
    $("result").style.display = "block";
    $("message").textContent = "Erreur réseau locale : " + e;
  } finally { btn.disabled = false; btn.textContent = I18N[$("lang").value].go; }
});
</script>
</body>
</html>
"""


class Handler(BaseHTTPRequestHandler):
    server_version = "ShadowX-UI/1.0"

    def log_message(self, fmt, *args):  # journal court, sans données client
        sys.stderr.write("%s %s\n" % (self.command, urlparse(self.path).path))

    def _send(self, code, body, ctype="application/json; charset=utf-8", extra=None):
        data = body if isinstance(body, bytes) else body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cache-Control", "no-store")
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(data)

    def _json(self, code, obj):
        self._send(code, json.dumps(obj, ensure_ascii=False))

    def do_GET(self):
        path = urlparse(self.path).path
        if path == "/":
            self._send(200, PAGE, "text/html; charset=utf-8")
        elif path == "/favicon.ico":
            self._send(204, b"")
        elif path == "/api/health":
            self._json(200, {"ok": True, "service": "shadowx-ui", "local_only": True})
        elif path == "/api/stats":
            idx = manager.load_index()
            self._json(200, {"templates": idx.get("templates_count", len(idx["templates"])),
                             "clips": idx.get("clips_count"),
                             "templates_indexed": len(idx["templates"]),
                             "pro": {"mode": PRO_MODE,
                                     "metiers": list(PRO_METIERS),
                                     "themes": list(PRO_THEMES),
                                     "voices": list(PRO_VOICES),
                                     "qc_min": QC_PRO_MIN}})
        elif path.startswith("/download/"):
            name = unquote(path[len("/download/"):])
            if not re.fullmatch(
                    r"shadowx-(perso-)?[0-9a-f]{12}-(9x16|16x9|1x1)"
                    r"(\.mp4|\.manifest\.json)"
                    r"|shadowx-pro-[0-9a-f]{12}"
                    r"(\.mp4|\.manifest\.json|\.qc\.json)", name):
                self._json(404, {"error": "fichier inconnu"}); return
            f = (EXPORTS / name).resolve()
            if not f.is_file() or EXPORTS.resolve() not in f.parents:
                self._json(404, {"error": "fichier inconnu"}); return
            ctype = "application/json" if name.endswith(".json") else "video/mp4"
            self._send(200, f.read_bytes(), ctype,
                       {"Content-Disposition": f'attachment; filename="{name}"'})
        else:
            self._json(404, {"error": "route inconnue"})

    def do_POST(self):
        if urlparse(self.path).path != "/api/generate":
            self._json(404, {"error": "route inconnue"}); return
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            length = 0
        if length <= 0 or length > MAX_BODY:
            self._json(413, {"error": "corps de requête invalide ou trop grand"}); return
        try:
            payload = json.loads(self.rfile.read(length).decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            self._json(400, {"error": "JSON invalide"}); return
        if not isinstance(payload, dict):
            self._json(400, {"error": "objet JSON attendu"}); return
        mode = payload.get("mode", "cache")
        if mode == PRO_MODE:
            try:
                result = generate_pro(payload)
            except PersoError as exc:
                self._json(400, {"error": str(exc)}); return
            except Exception as exc:  # jamais de stack trace au client
                self._json(500, {"error": f"échec local pro : {exc}"}); return
            self._json(429 if result["status"] == "busy" else 200, result)
            return
        if mode != "cache":
            self._json(400, {"error": f"mode invalide (cache, {PRO_MODE})"})
            return
        text = payload.get("text")
        lang = payload.get("lang", "fr")
        fmt = payload.get("format", "9:16")
        if not isinstance(text, str) or not (3 <= len(text.strip()) <= MAX_TEXT):
            self._json(400, {"error": f"texte requis (3 à {MAX_TEXT} caractères)"}); return
        if lang not in LANGS:
            self._json(400, {"error": "langue invalide (fr, ar, en)"}); return
        if fmt not in FORMATS:
            self._json(400, {"error": "format invalide (9:16, 16:9, 1:1)"}); return
        perso_raw = None
        if any(k in payload for k in ("price", "logo", "photo", "rights_declared")):
            perso_raw = {"price": payload.get("price"),
                         "logo": payload.get("logo"),
                         "photo": payload.get("photo"),
                         "rights_declared": payload.get("rights_declared")}
        try:
            result = generate(text.strip(), lang, fmt, perso_raw)
        except PersoError as exc:
            self._json(400, {"error": str(exc)}); return
        except Exception as exc:  # jamais de stack trace au client
            self._json(500, {"error": f"échec local : {exc}"}); return
        self._json(429 if result["status"] == "busy" else 200, result)


def make_server(host="127.0.0.1", port=8765):
    if host not in ("127.0.0.1", "localhost", "::1"):
        raise SystemExit(f"Refusé : ShadowX UI est locale uniquement (host={host!r}). "
                         "Utilise 127.0.0.1.")
    return ThreadingHTTPServer((host, port), Handler)


def main():
    ap = argparse.ArgumentParser(description="ShadowX UI locale 1 clic (stdlib, 0 €)")
    ap.add_argument("--host", default="127.0.0.1", help="localhost uniquement")
    ap.add_argument("--port", type=int, default=8765)
    args = ap.parse_args()
    server = make_server(args.host, args.port)
    print(f"ShadowX UI : http://127.0.0.1:{args.port}/  (Ctrl+C pour arrêter)",
          flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nArrêt.")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
