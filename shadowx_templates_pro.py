#!/usr/bin/env python3
"""ShadowX templates PRO boutique FR/AR (2026-12-25).

Réponse au retour utilisateur « très basique » sur la boutique v2
(cartes statiques, même gabarit, hook sans prix). Structure enrichie,
compatible QC commerce (shadowx_qc.qc_commerce) + règles auto-learn
pro (shadowx_learn) + QC visuel frames (shadowx_qc_visuel) :

  1 hook    0-3 s : produit plein cadre + PRIX dès la 1re scène,
            mouvement kenburns franc (zoom 2,8 % <= plafond commerce 3 %)
  2 detail  preuve/détail : gros plan matière/finition (vue détail),
            spec n°1 en texte, pan latéral
  3 vues    vues multiples : autre coloris/porté, gabarit décalé
  4 benefice bénéfice client (pas une spec), porté en situation
  5 fiche   caractéristiques >= 3 specs déclarées, jamais inventées
  6 prix    offre : produit + prix en très grand, rappel garantie/retours
  7 infos   livraison / paiement / retours / contact concrets
  8 fin     CTA complet >= 4 s : logo, marque, produit+prix, QR, URL
            (statique volontaire : QR lisible, exemptée du mouvement)

Chaque scène déclare : layout distinct (diversité mesurable avant rendu),
motion {type, zoom_pct/pan_pct} dans la fenêtre apprise [1,2 % ; 3 %]
(mouvement minimal MAIS contrôlé — les deux retours, « trop d'animation »
ChatGPT et « très basique » utilisateur, se rejoignent), hiérarchie typo
54/84 (ratio 1,56), une seule couche texte, zones sûres 9:16, grade
unique. Le plan porte niveau="pro" : les règles auto-learn pro
s'appliquent et bloquent toute régression avant rendu ; après rendu,
`shadowx_qc_visuel.assert_qc_visuel` bloque la livraison si les pixels
ne tiennent pas la promesse (score >= 70).

FR et AR : mêmes rôles/layouts/mouvements, textes/voix localisés,
police par langue (DejaVu Sans / Noto Sans Arabic). Les specs, prix,
infos et photos viennent de la demande (jamais inventés) ; les défauts
ci-dessous sont ceux de la démo Maison Lina, à remplacer par le client.
"""
import json
from pathlib import Path

ROOT = Path(__file__).parent
GRADE = {"id": "warm-unified", "saturation": 1.05, "brightness": 0.0}
FONTS = {"fr": "DejaVu Sans", "ar": "Noto Sans Arabic"}
# Durées : hook <= 3 s, scènes 2-6 s (QC visuel), fin >= 4 s (commerce).
DURATIONS = [2.8, 3.0, 3.0, 3.2, 4.2, 3.2, 4.6, 5.4]
LAYOUTS = ["hero-plein-cadre", "detail-gros-plan", "vue-decalee",
           "porte-situation", "fiche-liste", "prix-plein-ecran",
           "infos-cartes", "fin-qr-centre"]
MOTIONS = [
    {"type": "kenburns", "zoom_pct": 2.8, "direction": "in"},
    {"type": "pan", "pan_pct": 2.4, "direction": "droite"},
    {"type": "kenburns", "zoom_pct": 2.2, "direction": "out"},
    {"type": "parallax", "pan_pct": 2.0, "direction": "gauche"},
    {"type": "pan", "pan_pct": 1.6, "direction": "bas"},
    {"type": "kenburns", "zoom_pct": 2.6, "direction": "in"},
    {"type": "pan", "pan_pct": 1.4, "direction": "haut"},
    {"type": "statique-qr", "zoom_pct": 0.0, "direction": "aucune"},
]

DEFAULTS = {
    "fr": {"brand": "Maison Lina", "product": "Sac en cuir",
           "price": "349 DH", "url": "https://maisonlina.example/sac",
           "cta": "Commandez sur maisonlina.example/sac",
           "benefit": "Élégant au quotidien, prêt à offrir",
           "specs": ["Anse chaîne dorée", "Breloque cerises amovible",
                     "Coloris noir ou crème", "Porté main ou épaule"],
           "delivery": "Livraison 24 à 48 h",
           "payment": "Paiement à la livraison",
           "returns": "Retours sous 14 jours",
           "contact": "Commande et contact : maisonlina.example/sac",
           "usage": "demo-interne"},
    "ar": {"brand": "متجر لينا", "product": "حقيبة جلدية",
           "price": "349 درهم", "url": "https://maisonlina.example/sac",
           "cta": "اطلبوا على maisonlina.example/sac",
           "benefit": "أناقة يومية، جاهزة للإهداء",
           "specs": ["سلسلة ذهبية", "زينة كرز قابلة للإزالة",
                     "لون أسود أو كريمي", "تحمل باليد أو الكتف"],
           "delivery": "التوصيل خلال 24 إلى 48 ساعة",
           "payment": "الدفع عند الاستلام",
           "returns": "الإرجاع خلال 14 يومًا",
           "contact": "الطلب والتواصل: maisonlina.example/sac",
           "usage": "demo-interne"},
}

# (rôle, visual_tags, texte écran, voix) — slots {brand} {product} {price}
# {benefit} {spec0} {delivery} {payment} {returns} {url_short} {cta}.
# Prix uniquement sur scènes taguées produit (hook, prix, fin) ; aucune
# ligne > 48 caractères ; un seul message par scène.
SCENES = {
    "fr": [
        ("hook", ["produit", "boutique"], "{product} — {price}",
         "{brand} : le {product_lower}, {price}."),
        ("detail", ["produit"], "{spec0}", "Regardez le détail : {spec0_lower}."),
        ("vues", ["produit", "collection"], "Noir ou crème",
         "Deux coloris, noir ou crème."),
        ("benefice", ["produit", "collection"], "{benefit}", "{benefit}."),
        ("fiche", ["produit"], "{specs_text}",
         "{spec0}, {spec1_lower}."),
        ("prix", ["produit"], "{product} — {price}",
         "{price}, {returns_lower}."),
        ("infos", ["boutique", "vente"], "{delivery}\n{payment}\n{returns}",
         "{delivery}, {payment_lower}."),
        ("fin", ["boutique", "produit"],
         "{brand}\n{product} — {price}\n{url_short}\nScannez le QR pour commander",
         "Scannez le QR code pour commander."),
    ],
    "ar": [
        ("hook", ["produit", "boutique"], "{product} — {price}",
         "{brand}: {product}، {price}."),
        ("detail", ["produit"], "{spec0}", "انظروا إلى التفاصيل: {spec0}."),
        ("vues", ["produit", "collection"], "أسود أو كريمي",
         "لونان، أسود أو كريمي."),
        ("benefice", ["produit", "collection"], "{benefit}", "{benefit}."),
        ("fiche", ["produit"], "{specs_text}", "{spec0}، {spec1}."),
        ("prix", ["produit"], "{product} — {price}", "{price}، {returns}."),
        ("infos", ["boutique", "vente"], "{delivery}\n{payment}\n{returns}",
         "{delivery}، {payment}."),
        ("fin", ["boutique", "produit"],
         "{brand}\n{product} — {price}\n{url_short}\nامسحوا الرمز للطلب",
         "امسحوا رمز QR للطلب."),
    ],
}


def normalize(req):
    """Demande -> requête complète (défauts démo par langue, photos réelles
    validées par shadowx_boutique.normalize : slot vide = bloqué au QC)."""
    import shadowx_boutique
    req = dict(req or {})
    lang = req.get("lang", "fr")
    if lang not in ("fr", "ar"):
        raise ValueError(f"langue non supportée: {lang!r} (fr/ar)")
    for k, v in DEFAULTS[lang].items():
        req.setdefault(k, v)
    req["lang"] = lang
    req.setdefault("vertical", "boutique_ecommerce")
    return shadowx_boutique.normalize(req)


def _slots(req):
    specs = req["specs"]
    return {**req,
            "product_lower": req["product"][:1].lower() + req["product"][1:],
            "spec0": specs[0], "spec1": specs[1] if len(specs) > 1 else specs[0],
            "spec0_lower": specs[0][:1].lower() + specs[0][1:],
            "spec1_lower": (specs[1][:1].lower() + specs[1][1:])
                           if len(specs) > 1 else specs[0],
            "specs_text": "\n".join(specs[:4]),
            "returns_lower": req["returns"][:1].lower() + req["returns"][1:],
            "payment_lower": req["payment"][:1].lower() + req["payment"][1:],
            "url_short": req["url"].replace("https://", "").replace("http://", "")}


def build_scenes(req, durations=None):
    slots = _slots(req)
    scenes, t = [], 0.0
    for (role, tags, text, voice), dur, layout, motion in zip(
            SCENES[req["lang"]], durations or DURATIONS, LAYOUTS, MOTIONS):
        scenes.append({
            "role": role, "start": round(t, 2), "dur": round(dur, 2),
            "visual_tags": list(tags), "layer": "caption",
            "text": text.format(**slots), "voice": voice.format(**slots),
            "layout": layout, "motion": dict(motion),
            # hiérarchie : hook/prix/fin en grand, corps en petit
            "text_size": 84 if role in ("hook", "prix", "fin") else 54})
        t = round(t + dur, 2)
    return scenes


def build_plan(req, scenes, voice_end=None):
    total = round(sum(s["dur"] for s in scenes), 2)
    return {
        "vertical": "boutique_ecommerce", "usage": req["usage"],
        "niveau": "pro", "template_pro": True,
        "subject_tags": ["boutique", "produit", "collection", "vente"],
        "brand": req["brand"], "scenes": scenes,
        # 1 police, 2 tailles hiérarchisées (ratio 1,56), prune sur crème,
        # zones sûres : bas 340 (>15 %), droite 140, gauche 80.
        "styles": [{"font": FONTS[req["lang"]], "size": size,
                    "color": "&H00331A2E", "outline": 0, "border_style": 1,
                    "margin_l": 80, "margin_r": 140, "margin_v": 340,
                    "alignment": 2} for size in (54, 84)],
        "grade": dict(GRADE), "audio_dur": total, "video_dur": total,
        "voice_end": round(voice_end if voice_end is not None
                           else total - 0.6, 2),
        "loudnorm": {"I": -14, "TP": -1.5},
        "commerce": {
            "product_photos": req["product_photos"], "specs": req["specs"],
            "url": req["url"], "qr": {"present": True, "payload": req["url"]},
            "cta": req["cta"], "delivery": req["delivery"],
            "payment": req["payment"], "returns": req["returns"],
            "contact": req["contact"],
            "logo": {"present": True, "text": "ML monogramme + " + req["brand"]},
            "brand_colors": ["crème #FAF3E6", "prune #2E1A33", "doré #B08D20"],
            # fenêtre mouvement apprise : >= 1,2 % (anti-basique) et
            # <= 3 % (anti « trop d'animation », produit lisible)
            # entrée texte bornée v3 (<=24px, <=0,55s, puis statique)
            "animation": {"zoom_pct": 2.8, "transition_dur": 0.30,
                          "moving_text": True,
                          "text_motion": "fade_slide_scale",
                          "max_slide_px": 24, "entrance_dur": 0.55,
                          "then_static": True},
            "typography": {"black_blocks": False, "border_style": 1,
                           "hierarchy_ratio": round(84 / 54, 2)},
        },
    }


def build_storyboard_pro(req, durations=None, voice_end=None):
    """Storyboard pro validé par le QC complet (plan + commerce +
    auto-learn pro). Lève ValueError avec les raisons si bloqué."""
    from shadowx_qc import qc_plan
    req = normalize(req)
    scenes = build_scenes(req, durations)
    plan = build_plan(req, scenes, voice_end)
    errs = qc_plan(plan)
    if errs:
        raise ValueError("QC ShadowX bloquant (template pro):\n- "
                         + "\n- ".join(errs))
    return {"title": f"{req['brand']} — Boutique PRO {req['lang'].upper()}",
            "vertical": "boutique_ecommerce", "lang": req["lang"],
            "niveau": "pro", "duration_s": plan["video_dur"],
            "approved": True, "scenes": scenes, "plan": plan,
            "qc_errors": [], "request": req}


def template_document():
    """Structure sérialisable (templates_pro.json) pour l'intégrateur v3 :
    rôles, durées, layouts, mouvements, textes FR/AR, seuils QC visuel."""
    from shadowx_qc_visuel import SEUILS
    return {
        "id": "boutique-pro-v3", "vertical": "boutique_ecommerce",
        "niveau": "pro", "langues": ["fr", "ar"],
        "structure": ["hook produit+prix 0-3s", "preuve/detail", "vues",
                      "benefice", "fiche specs", "prix/offre", "infos",
                      "fin CTA QR >=4s"],
        "durations_s": DURATIONS, "layouts": LAYOUTS, "motions": MOTIONS,
        "typography": {"sizes": [54, 84], "hierarchy_ratio": round(84 / 54, 2),
                       "fonts": FONTS, "margin_v": 340, "margin_r": 140,
                       "margin_l": 80},
        "grade": GRADE,
        "scenes": {lang: [{"role": r, "visual_tags": tags, "text": text,
                           "voice": voice}
                          for r, tags, text, voice in SCENES[lang]]
                   for lang in ("fr", "ar")},
        "defaults": DEFAULTS,
        "qc_visuel_seuils": SEUILS,
        "regles": [
            "mouvement par scene (hors fin QR) entre 1,2 % et 3 %",
            "layout distinct par scene (diversite >= 0,5)",
            "prix produit dans les 3 premieres secondes",
            "hierarchie typo ratio >= 1,3, une seule couche texte",
            "apres rendu : shadowx_qc_visuel.assert_qc_visuel, score >= 70",
        ],
    }


def write_templates_pro(path=None):
    path = Path(path) if path else ROOT / "templates_pro.json"
    path.write_text(json.dumps(template_document(), ensure_ascii=False,
                               indent=1), encoding="utf-8")
    return path


if __name__ == "__main__":
    print(write_templates_pro())
