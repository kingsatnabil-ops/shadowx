#!/usr/bin/env python3
"""ShadowX QC bloquant (2026-12-25) — règles issues de l'analyse ChatGPT
de la pub Café Lumière v1 (5/10), intégrées DANS ShadowX pour ne plus
reproduire ces problèmes. Tout rendu qui déclare un `plan` est rejeté
(assert) si une règle est violée ; ce n'est pas un simple avertissement.

Règles bloquantes :
1. UNE seule couche de texte visible à la fois (caption OU slot OU
   mot-à-mot, jamais empilés). Le mot-à-mot isolé en bas est interdit
   dès qu'un autre texte existe.
2. Pertinence visuelle : chaque scène déclare `visual_tags` ; au moins
   un tag doit appartenir au sujet (`subject_tags`). Nature générique
   (forêt, palmeraie, jardin, paysage…) seule = rejet si le sujet est
   un commerce/produit.
3. Prix synchronisé : un prix (texte ou voix) n'apparaît que sur une
   scène produit/menu/boisson, et jamais mélangé à un lieu
   (terrasse/mer/adresse) dans la même phrase — ambiguïté v1.
4. Zones sûres 9:16 : aucun texte dans les derniers 15 % de hauteur,
   marge droite >= 120 px (1080), marge gauche >= 60 px, haut >= 120 px.
5. Typo unique : 1 police par langue, <= 2 tailles, blanc/crème +
   1 accent doré, contour <= 2.
6. Couleurs harmonisées : grade unique déclaré (température chaude,
   saturation <= 1.10, hautes lumières contenues : brightness <= 0.02),
   appliqué à toutes les scènes (même `grade_id`).
7. Fin claire : dernière scène >= 3 s, UN seul message, marque + CTA,
   pas de triple info (prix + horaire + CTA).
8. Audio aligné : |durée audio - durée vidéo| <= 0.10 s, voix terminée
   >= 0.3 s avant la fin, loudnorm -14 LUFS / TP -1.5 déclaré.
"""
import re
import statistics
import unicodedata

SAFE = {"w": 1080, "h": 1920, "bottom_frac": 0.15, "margin_r": 120,
        "margin_l": 60, "margin_top": 120}
GENERIC_NATURE = {"foret", "forêt", "palmeraie", "jardin", "paysage",
                  "nature", "montagne", "plage", "ciel", "riviere", "rivière"}
PRICE_RE = re.compile(r"(\d+\s*(dh|dirhams?|€|euros?|درهم|د\.م\.))", re.I)
LIEU_RE = re.compile(r"(terrasse|face à la mer|bord de mer|adresse|rue|avenue|"
                     r"شرفة|أمام البحر|terrace|by the sea)", re.I)
HORAIRE_RE = re.compile(r"(\d+\s*h\b|dès \d|from \d|ابتداء من|الساعة)", re.I)
PRODUCT_TAGS = {"produit", "menu", "boisson", "tasse", "cafe", "café",
                "preparation", "préparation", "plat", "dessert", "prix"}
ALLOWED_COLORS = {"&H00FFFFFF", "&H00F5F5F5", "&H00E8F4FF",  # blanc/crème (BGR)
                  "&H0040C8FF", "&H0000D7FF",  # accent doré unique (BGR)
                  "&H00331A2E", "&H004A2A3A",  # texte prune foncé sur fond clair (commerce v2, BGR)
                  # encres des 4 thèmes shadowx_art (vague 5 : le thème
                  # choisi dans l'UI doit déclarer sa vraie encre, sinon
                  # le QC visuel compare une métadonnée fausse au fond)
                  "&H00D2E9F3",   # noir-or, encre crème (243,233,210)
                  "&H002A3326",   # sauge-atelier, encre (38,51,42)
                  "&H0018244A"}   # terracotta-sable, encre (74,36,24)
                  # ivoire-prune = &H00331A2E ci-dessus (46,26,51)
URL_RE = re.compile(r"(https?://|www\.|[\w-]+\.(?:com|fr|ma|net|org|shop|store|example)(?:/\S*)?)", re.I)
PLACEHOLDER_RE = re.compile(r"(06\s?00\s?00|00\s?00\s?00|lorem|xxx|a completer|à compléter|TODO)", re.I)
# Matières dont l'affirmation exige une preuve fournisseur (v4, retour
# ChatGPT 7,5/10 : « matière prudente » — ne pas écrire cuir sans preuve).
MATERIAL_RE = re.compile(
    r"\b(cuir(?:\s+(?:pleine\s+fleur|v[ée]ritable|authentique))?|leather|"
    r"soie|silk|cachemire|or\s+massif|argent\s+massif|diamant)\b", re.I)


def _overlap(a, b):
    return a["start"] < b["start"] + b["dur"] - 0.02 and b["start"] < a["start"] + a["dur"] - 0.02


def qc_text_layers(events):
    """events: [{start, dur, layer: caption|slot|word|hook|cta, text}]"""
    errs = []
    ev = [e for e in events if e.get("text")]
    for i, a in enumerate(ev):
        for b in ev[i + 1:]:
            if _overlap(a, b):
                errs.append(f"texte: couches simultanées {a['layer']!r} + "
                            f"{b['layer']!r} à {max(a['start'], b['start']):.1f}s "
                            f"(une seule couche autorisée)")
    if any(e["layer"] == "word" for e in ev) and len(ev) > 1:
        errs.append("texte: mot-à-mot isolé interdit avec un autre texte")
    return errs


def qc_commerce(plan):
    """Règles commerce bloquantes (retour ChatGPT test boutique 4/10,
    25 déc. 2026). S'appliquent dès que le plan déclare `commerce` ou
    `vertical == "boutique_ecommerce"` : un slot produit vide ne peut
    plus produire de vidéo."""
    if not plan.get("commerce") and plan.get("vertical") != "boutique_ecommerce":
        return []
    c = plan.get("commerce") or {}
    scenes = plan.get("scenes") or []
    roles = [s.get("role") for s in scenes]
    errs = []
    photos = c.get("product_photos") or []
    real = [p for p in photos if p.get("real") and p.get("sha256")
            and (p.get("width") or 0) >= 400 and (p.get("height") or 0) >= 400]
    if not photos:
        errs.append("commerce: slot photo produit VIDE (vraie photo obligatoire)")
    elif len(real) < len(photos):
        errs.append("commerce: photo produit non prouvée réelle "
                    "(real + sha256 + >=400px requis, pas de carte générée)")
    views = {p.get("view") for p in real if p.get("view")}
    hashes = {p.get("sha256") for p in real}
    if len(real) < 3 or len(views) < 3 or len(hashes) < 3:
        errs.append(f"commerce: vues multiples insuffisantes "
                    f"({len(real)} photos, {len(views)} vues, min 3 distinctes)")
    if "vues" not in roles and roles.count("produit") < 3:
        errs.append("commerce: aucune scène vues multiples du produit")
    specs = [x for x in (c.get("specs") or []) if str(x).strip()]
    if len(specs) < 3 or "fiche" not in roles:
        errs.append(f"commerce: fiche caractéristiques absente/incomplète "
                    f"({len(specs)} specs, min 3 + scène fiche)")
    url = (c.get("url") or "").strip()
    if not url or not URL_RE.search(url):
        errs.append("commerce: URL concrète absente")
    qr = c.get("qr") or {}
    if not qr.get("present") or (qr.get("payload") or "") != url:
        errs.append("commerce: QR absent ou payload != URL affichée")
    if plan.get("usage") == "commercial" and ".example" in url:
        errs.append("commerce: URL .example de démo interdite en usage commercial")
    for field, label in (("delivery", "livraison"), ("payment", "paiement"),
                         ("returns", "retours"), ("contact", "contact")):
        val = str(c.get(field) or "").strip()
        if len(val) < 4:
            errs.append(f"commerce: info {label} absente")
        elif PLACEHOLDER_RE.search(val):
            errs.append(f"commerce: info {label} = placeholder interdit {val!r}")
    if "infos" not in roles:
        errs.append("commerce: aucune scène infos livraison/paiement/retours")
    logo = c.get("logo") or {}
    colors = c.get("brand_colors") or []
    if not logo.get("present") or not (logo.get("text") or logo.get("path")):
        errs.append("commerce: logo absent (charte marque obligatoire)")
    if not (2 <= len(colors) <= 3):
        errs.append(f"commerce: charte couleurs {len(colors)} (2 à 3 requises)")
    anim = c.get("animation") or {}
    if anim.get("zoom_pct", 99) > 3:
        errs.append(f"commerce: animation excessive zoom {anim.get('zoom_pct', 'non déclaré')}% > 3% "
                    f"(produit quasi statique, lisible)")
    if anim.get("transition_dur", 99) > 0.3:
        errs.append(f"commerce: transitions {anim.get('transition_dur', 'non déclarées')}s > 0.3s")
    # Texte animé : défilement interdit, MAIS entrée bornée autorisée
    # (assouplissement v3, 25 déc. 2026, retour « très basique ») si et
    # seulement si elle est déclarée et plafonnée : fade+slide <= 24 px,
    # durée d'entrée <= 0,55 s, puis texte parfaitement statique.
    # Toute déclaration incomplète ou hors plafond reste bloquante.
    if anim.get("moving_text"):
        bounded = (anim.get("text_motion") == "fade_slide_scale"
                   and 0 < (anim.get("max_slide_px") or 999) <= 24
                   and 0 < (anim.get("entrance_dur") or 999) <= 0.55
                   and anim.get("then_static") is True)
        if not bounded:
            errs.append("commerce: texte animé/défilant interdit "
                        "(seule l'entrée bornée fade_slide_scale "
                        "<=24px, <=0,55s, puis statique est autorisée)")
    if (anim.get("max_slide_px") or 0) > 24:
        errs.append(f"commerce: slide texte {anim.get('max_slide_px')}px "
                    f"> 24px (entrée bornée uniquement)")
    typo = c.get("typography") or {}
    if typo.get("black_blocks") or typo.get("border_style", 1) == 3:
        errs.append("commerce: blocs noirs derrière le texte interdits "
                    "(BorderStyle opaque / fond noir)")
    for st in plan.get("styles", []):
        if st.get("border_style", 1) == 3:
            errs.append("commerce: style BorderStyle=3 (bloc opaque) interdit")
            break
    # Fin complète et lisible : >= 4 s, marque + produit/prix + URL + CTA concret.
    if scenes:
        last = scenes[-1]
        end = (last.get("text", "") + " " + last.get("voice", ""))
        if last["dur"] < 4.0:
            errs.append(f"commerce: fin {last['dur']}s < 4s (illisible)")
        if url and url.replace("https://", "").replace("http://", "") not in end:
            errs.append("commerce: URL absente de la fin (CTA non concret)")
        if not PRICE_RE.search(end):
            errs.append("commerce: prix absent de la fin complète")
        cta = (c.get("cta") or "").strip()
        if len(cta) < 6 or not URL_RE.search(end):
            errs.append("commerce: CTA vague (verbe + URL/QR requis, pas "
                        "« Commandez en ligne » seul)")
    errs += qc_commerce_v4(plan)
    return errs


def qc_commerce_v4(plan):
    """Corrections ChatGPT boutique v3 (7,5/10, 25 déc. 2026), bloquantes
    pour les plans niveau="pro-v4" (les plans pro/legacy antérieurs sont
    une dette explicite, pas réécrits) :
    accroche complète 0-1 s ; moins statique, transitions non vides ;
    textes plus grands et simples ; prix non répété ; CTA avec
    alternative au scan ; URL lisible ; matière prudente (aucune matière
    affirmée sans preuve)."""
    if plan.get("niveau") != "pro-v4":
        return []
    c = plan.get("commerce") or {}
    scenes = plan.get("scenes") or []
    errs = []
    # 1. Accroche 0-1 s : produit + titre + prix visibles, complète <= 1 s.
    hook = c.get("hook") or {}
    for field, label in (("product_at_s", "produit"), ("headline_at_s", "titre"),
                         ("price_at_s", "prix"), ("complete_by_s", "accroche complète")):
        val = hook.get(field)
        if val is None or float(val) > 1.0:
            errs.append(f"commerce v4 accroche: {label} à {val}s > 1s "
                        f"(accroche 0-1s obligatoire)")
    if scenes and scenes[0].get("role") != "hook":
        errs.append("commerce v4 accroche: première scène != hook")
    # 2. Moins statique / transitions vides : transition courte, premier
    # élément de chaque scène présent dès t=0 (la transition révèle du
    # contenu, pas un fond vide), mouvement franc hors fin QR.
    anim = c.get("animation") or {}
    if anim.get("transition_dur", 99) > 0.20:
        errs.append(f"commerce v4 statique/transition vide: transition "
                    f"{anim.get('transition_dur')}s > 0,20s")
    for i, s in enumerate(scenes):
        mo = s.get("motion") or {}
        if float(mo.get("first_delay_s", 99)) > 0.05:
            errs.append(f"commerce v4 statique/transition vide: scène {i} "
                        f"premier élément à {mo.get('first_delay_s')}s "
                        f"(transition sur fond vide)")
        if s.get("role") != "fin":
            amp = max(float(mo.get("zoom_pct") or 0),
                      float(mo.get("pan_pct") or 0))
            if amp < 2.0:
                errs.append(f"commerce v4 statique/transition vide: scène {i} "
                            f"mouvement {amp}% < 2% (trop statique)")
    # 3. Textes plus grands et simples.
    typo = c.get("typography") or {}
    if float(typo.get("min_body_px") or 0) < 52:
        errs.append(f"commerce v4 texte petit/complexe: corps "
                    f"{typo.get('min_body_px')}px < 52px")
    for i, s in enumerate(scenes):
        for line in (s.get("text") or "").split("\n"):
            if len(line) > 34 or len(line.split()) > 6:
                errs.append(f"commerce v4 texte petit/complexe: scène {i} "
                            f"ligne {line!r} (max 34 car. / 6 mots)")
    # 4. Prix non répété : hook + fin seulement à l'écran, une fois en
    # voix, aucune scène prix dédiée (répétition v3 relevée par ChatGPT).
    n_text = sum(bool(PRICE_RE.search(s.get("text") or "")) for s in scenes)
    n_voice = sum(bool(PRICE_RE.search(s.get("voice") or "")) for s in scenes)
    if n_text > 2 or n_voice > 1 or "prix" in [s.get("role") for s in scenes]:
        errs.append(f"commerce v4 prix répété: {n_text} scènes texte, "
                    f"{n_voice} voix (max 2 texte hook+fin, 1 voix, "
                    f"pas de scène prix dédiée)")
    # 5+6. CTA alternative au scan + URL lisible en fin.
    if scenes:
        end = scenes[-1].get("text") or ""
        url_short = (c.get("url") or "").replace("https://", "") \
                                         .replace("http://", "")
        if not (re.search(r"scannez|scan", end, re.I)
                and re.search(r"\bou\b", end, re.I)
                and url_short and url_short in end):
            errs.append("commerce v4 CTA sans alternative scan: fin = "
                        "« Scannez le QR ou tapez <URL> » obligatoire "
                        "(tout le monde ne peut pas scanner son écran)")
    if float(typo.get("url_font_px") or 0) < 48:
        errs.append(f"commerce v4 URL illisible: URL {typo.get('url_font_px')}px "
                    f"< 48px en fin")
    # 7. Matière prudente : aucune matière affirmée sans preuve déclarée.
    blob = " ".join([str(c.get("product") or "")]
                    + [str(x) for x in (c.get("specs") or [])]
                    + [(s.get("text") or "") + " " + (s.get("voice") or "")
                       for s in scenes])
    m = MATERIAL_RE.search(blob)
    if m and not c.get("material_verified"):
        errs.append(f"commerce v4 matière non vérifiée: {m.group(0)!r} "
                    f"affirmée sans preuve (material_verified requis, "
                    f"sinon formulation neutre)")
    return errs


CARTOON_SIGNALS = ("dessin anime", "dessin animé", "cartoon",
                   "personnage", "mascotte", "héros animé", "heros anime",
                   "animation enfant", "animated character")


def is_cartoon_plan(plan):
    """Détection PERMANENTE d'un dessin animé, anti-échappatoire :
    omettre vertical/niveau ne suffit pas. Signaux : métadonnées
    explicites, bloc `cartoon`, personnages déclarés, dialogues de
    personnages, ou vocabulaire personnage/animation dans le titre,
    le thème, les tags ou les visuels. Les plans commerce/café sans
    personnage ne sont pas concernés."""
    if not isinstance(plan, dict):
        return False
    meta = " ".join(str(plan.get(k) or "") for k in
                    ("vertical", "niveau", "genre", "format", "theme",
                     "title", "kind", "type")).lower().replace("_", " ")
    if any(sig in meta for sig in CARTOON_SIGNALS):
        return True
    if plan.get("cartoon") or plan.get("characters") or \
            plan.get("personnages"):
        return True
    scenes = plan.get("scenes") or []
    if any(s.get("characters") or s.get("personnages") or
           s.get("dialogue") or s.get("lines") or s.get("lines_timed")
           for s in scenes):
        return True
    blob = " ".join([str(t) for t in plan.get("subject_tags", [])] +
                    [str(s.get("visual", "")) + " " +
                     " ".join(s.get("visual_tags", [])) for s in scenes]
                    ).lower().replace("_", " ")
    return any(sig in blob for sig in CARTOON_SIGNALS)


def cartoon_defaults():
    """Métadonnées conformes à déclarer pour TOUT futur dessin animé
    ShadowX (copier dans plan["cartoon"], adapter les valeurs réelles ;
    le QC rejette toute déclaration mensongère hors plafonds)."""
    return {
        "halo_max_alpha": 40, "halo_max_radius_px": 240,
        "halo_cumulative_alpha": 0.28,
        "caption": {"dark_block": False, "font_px": 58,
                    "bottom_margin_px": 340,
                    "speaker_dot_overlap": False},
        "time_progression_declared": True,
        "mouth_sync": "word_timings",
        "music_ambiance": "dessin-anime",
        "transition_dur": 0.25, "sfx_per_scene_min": 1,
        "hook": {"title_at_s": 0.0, "title_dur_s": 1.0}}


def qc_cartoon(plan):
    """Dessin animé (relecture code/frames Milo & Louna v1, 25 déc. 2026,
    demandée « demande à Build ») : défauts v1 mesurables et bloquants
    pour TOUS les dessins animés détectés par is_cartoon_plan
    (permanent, anti-échappatoire par omission d'étiquette) :
    halo opaque géant qui mange le personnage, même gabarit frontal
    répété, caption bloc sombre petite, poses statiques, saut de
    continuité jour/nuit non déclaré, bouche désynchronisée des mots,
    musique d'ambiance commerce, transitions coupe franche, personnages
    collés aux bords (zones sûres), pas de titre d'accroche."""
    if not is_cartoon_plan(plan):
        return []
    c = plan.get("cartoon") or {}
    scenes = plan.get("scenes") or []
    errs = []
    if not c:
        errs.append("cartoon non déclaré: bloc plan['cartoon'] obligatoire "
                    "pour tout dessin animé (voir cartoon_defaults())")
    if float(c.get("halo_max_alpha") or 999) > 70 or \
            float(c.get("halo_max_radius_px") or 9999) > 260 or \
            float(c.get("halo_cumulative_alpha", 9)) > 0.35:
        errs.append("cartoon halo opaque: halo alpha/rayon excessif "
                    "(disque jaune qui écrase le personnage)")
    layouts = [s.get("layout") or "non-declare" for s in scenes]
    if layouts and len(set(layouts)) / len(layouts) < 0.65:
        errs.append(f"cartoon gabarit répété: diversité layouts "
                    f"{len(set(layouts))}/{len(layouts)} < 65 %")
    cap = c.get("caption") or {}
    if cap.get("dark_block") or cap.get("speaker_dot_overlap") or \
            float(cap.get("font_px") or 0) < 56 or \
            float(cap.get("bottom_margin_px") or 0) < 320:
        errs.append("cartoon caption bloc: bloc sombre / police <56px / "
                    "marge bas <320px interdits")
    for i, s in enumerate(scenes):
        mo = s.get("motion") or {}
        if not (mo.get("parallax") and mo.get("squash_stretch")
                and float(mo.get("intensity") or 0) >= 0.2):
            errs.append(f"cartoon pose statique: scène {i} sans "
                        f"parallaxe + squash/stretch + intensité >=0,2")
        box = s.get("safe_box") or {}
        if float(box.get("margin_l") or 0) < 60 or \
                float(box.get("margin_r") or 0) < 120 or \
                float(box.get("margin_top") or 0) < 120:
            errs.append(f"cartoon zone sûre personnage: scène {i} "
                        f"personnage collé au bord {box}")
    times = [s.get("time_of_day") for s in scenes]
    if len(set(times)) > 1 and not c.get("time_progression_declared"):
        errs.append("cartoon continuité: changements jour/nuit non "
                    "déclarés comme progression temporelle")
    if c.get("mouth_sync") != "word_timings":
        errs.append("cartoon bouche désynchronisée: lip-sync sur les "
                    "timings de mots requis (pas un sinus libre)")
    if c.get("music_ambiance") != "dessin-anime":
        errs.append("cartoon musique: ambiance dessin-anime requise "
                    "(pas café/bossa commerce)")
    if not (0.12 <= float(c.get("transition_dur") or 0) <= 0.35):
        errs.append("cartoon transition: fondu 0,12-0,35s requis "
                    "(pas de coupe franche entre scènes)")
    hook = c.get("hook") or {}
    if float(hook.get("title_at_s", 99)) > 0.2 or \
            float(hook.get("title_dur_s") or 0) < 0.8:
        errs.append("cartoon accroche: titre visible dès 0,2s "
                    "pendant >=0,8s requis")
    if float(c.get("sfx_per_scene_min") or 0) < 1:
        errs.append("cartoon SFX: au moins 1 SFX synchronisé par scène")
    return errs


# ------------------------------------------------------------- styles --
# 9 styles ajoutés sur ordre de Nabil (25 déc. 2026) : clip musical,
# pub produit, histoire courte, humour manga, tutoriel, vlog, puis
# sketch darija + mélodrame 3D (styles TikTok analysés, principes
# généraux seulement, aucun contenu copié) + action.
# Chaque style = structure de rôles obligatoire + champs déclarés
# vérifiés AVANT rendu. Détection anti-échappatoire par métadonnées :
# déclarer « vlog » dans le titre sans bloc style conforme = rejet.
STYLE_SPECS = {
    "clip-musical": {
        "label": "Clip musical",
        "signals": ("clip musical", "music video", "clip-musical"),
        "roles": ["hook", "couplet", "refrain", "pont", "fin"],
        "music": "clip-musical"},
    "pub-produit": {
        "label": "Pub produit",
        "signals": ("pub produit", "publicité produit", "publicite produit",
                    "pub-produit", "product ad"),
        "roles": ["hook", "probleme", "produit", "preuve", "fin"],
        "music": "pub-produit"},
    "histoire-courte": {
        "label": "Histoire courte",
        "signals": ("histoire courte", "mini-histoire", "mini histoire",
                    "histoire-courte", "short story"),
        "roles": ["accroche", "conflit", "tournant", "resolution", "fin"],
        "music": "histoire-courte"},
    "humour-manga": {
        "label": "Humour manga",
        "signals": ("humour manga", "manga humour", "humour-manga",
                    "manga comedy"),
        "roles": ["setup", "montee", "chute", "reaction", "fin"],
        "music": "humour-manga"},
    "tutoriel": {
        "label": "Tutoriel",
        "signals": ("tutoriel", "tuto ", "tutorial"),
        "roles": ["objectif", "etape", "etape", "etape", "fin"],
        "music": "tutoriel"},
    "vlog": {
        "label": "Vlog",
        "signals": ("vlog",),
        "roles": ["accroche", "contexte", "moment", "bilan", "fin"],
        "music": "vlog"},
    "sketch-darija": {
        "label": "Sketch darija",
        "signals": ("sketch darija", "darija", "ar ma", "animaux qui parlent",
                    "animal anthropomorphe", "animaux anthropomorphes"),
        "weak_signals": ("sketch", "skit", "anthropomorphe", "animaux"),
        "roles": ["accroche", "dialogue", "escalade", "reaction",
                  "fausse-piste", "chute"],
        "music": "sketch-darija", "duration": (14, 25),  # plancher réel (rythme)
        "bpm": (95, 115), "transition": (0.0, 0.20)},
    "melodrame-3d": {
        "label": "Mélodrame 3D",
        "signals": ("melodrame", "telenovela", "fruits qui parlent",
                    "objets qui parlent", "fruits 3d", "objets 3d",
                    "histoire de fruits"),
        "weak_signals": ("cliffhanger", "fruit", "fruits", "trahison"),
        "roles": ["interdit", "sacrifice", "ascension", "trahison",
                  "revelation", "cliffhanger"],
        "music": "melodrame-3d", "duration": (45, 65),
        "bpm": (65, 90), "transition": (0.12, 0.50)},
    "action": {
        "label": "Action",
        "signals": ("style action", "genre action", "action poursuite",
                    "course poursuite", "hero action", "heros action",
                    "film action", "video action", "kung fu", "karate",
                    "arts martiaux"),
        "weak_signals": ("dojo", "combat", "poursuite", "choregraphie"),
        "roles": ["menace", "poursuite", "obstacle", "combat",
                  "retournement", "victoire"],
        "music": "action", "duration": (18, 35),
        "bpm": (130, 150), "transition": (0.0, 0.18)},
    # --- 10 styles ajoutés 25 déc. 2026 (équipe 4 agents) ---
    "horreur": {
        "label": "Horreur",
        "signals": ("horreur", "film horreur", "histoire horreur",
                    "maison hantee", "jumpscare", "frissons garantis"),
        "weak_signals": ("fantome", "cauchemar", "sursaut", "ombre",
                         "nuit noire", "porte qui grince"),
        "roles": ["accroche", "indice", "tension", "sursaut",
                  "revelation", "fin"],
        "music": "horreur", "duration": (15, 35),
        "bpm": (55, 85), "transition": (0.0, 0.25)},
    "romance": {
        "label": "Romance",
        "signals": ("romance", "histoire amour", "film romantique",
                    "comédie romantique", "comedie romantique",
                    "coup de foudre"),
        "weak_signals": ("amoureux", "amoureuse", "baiser", "aveu",
                         "rendez vous", "coeur"),
        "roles": ["rencontre", "complicite", "obstacle", "aveu",
                  "reconciliation", "fin"],
        "music": "romance", "duration": (18, 40),
        "bpm": (65, 95), "transition": (0.18, 0.45)},
    "sport": {
        "label": "Sport",
        "signals": ("style sport", "sport sprint", "course a pied",
                    "entrainement sportif", "exploit sportif",
                    "competition sportive"),
        "weak_signals": ("athlete", "stade", "sprint", "medaille",
                         "coach", "echauffement"),
        "roles": ["defi", "entrainement", "effort", "tournant",
                  "victoire", "fin"],
        "music": "sport", "duration": (15, 35),
        "bpm": (120, 155), "transition": (0.0, 0.18)},
    "voyage": {
        "label": "Voyage",
        "signals": ("voyage", "carnet de voyage", "destination",
                    "itineraire", "escapade"),
        "weak_signals": ("avion", "hotel", "plage", "medina",
                         "souvenir", "horizon"),
        "roles": ["depart", "decouverte", "lieu", "rencontre",
                  "souvenir", "fin"],
        "music": "voyage", "duration": (18, 45),
        "bpm": (90, 120), "transition": (0.12, 0.40)},
    "cuisine": {
        "label": "Cuisine",
        # « cuisine » seul = pièce (immobilier) : signal faible, pas fort.
        # Le style exige un contexte culinaire (recette, ingrédients…).
        "signals": ("video cuisine", "style cuisine", "cuisine maison",
                    "recette", "plat maison", "ingredients",
                    "degustation", "cuisiner"),
        "weak_signals": ("cuisine", "four", "poele", "tajine", "chef",
                         "assiette", "saveurs"),
        "roles": ["plat", "ingredients", "preparation", "cuisson",
                  "degustation", "fin"],
        "music": "cuisine", "duration": (18, 50),
        "bpm": (90, 125), "transition": (0.12, 0.40)},
    "education": {
        "label": "Éducation",
        "signals": ("education", "lecon", "apprendre", "exercice",
                    "savoir clair", "cours explique"),
        "weak_signals": ("question", "exemple", "correction",
                         "eleve", "professeur", "notion"),
        "roles": ["question", "explication", "exemple", "exercice",
                  "correction", "fin"],
        "music": "education", "duration": (18, 55),
        "bpm": (75, 110), "transition": (0.12, 0.40)},
    "news": {
        "label": "News",
        "signals": ("news", "actualite", "journal info",
                    "info verifiee", "flash info", "breaking news"),
        "weak_signals": ("source", "faits", "contexte",
                         "verification", "presentateur", "plateau"),
        "roles": ["titre", "faits", "contexte", "source",
                  "verification", "fin"],
        "music": "news", "duration": (15, 40),
        "bpm": (95, 130), "transition": (0.0, 0.25)},
    "gaming": {
        "label": "Gaming",
        "signals": ("gaming", "jeu video", "gameplay",
                    "pixel quest", "partie de jeu", "niveau du jeu"),
        "weak_signals": ("joueur", "manette", "pixel", "mission",
                         "astuce jeu", "score"),
        "roles": ["lancement", "mission", "defi", "astuce",
                  "victoire", "fin"],
        "music": "gaming", "duration": (15, 40),
        "bpm": (120, 155), "transition": (0.0, 0.20)},
    "animaux": {
        "label": "Animaux",
        "signals": ("animaux", "animal domestique", "bien etre animal",
                    "chat domestique", "chien domestique",
                    "vie animale"),
        "weak_signals": ("chat", "chien", "museau", "habitat",
                         "veterinaire", "pattes"),
        "roles": ["rencontre", "comportement", "jeu", "soin",
                  "complicite", "fin"],
        "music": "animaux", "duration": (15, 40),
        "bpm": (85, 120), "transition": (0.12, 0.40)},
    "ninja": {
        "label": "Ninja shonen original",
        "signals": ("ninja", "shonen ninja", "style ninja",
                    "guerrier de l ombre", "ninja des brumes"),
        "weak_signals": ("shuriken", "kunai", "dojo secret",
                         "technique secrete", "rival", "parchemin"),
        "roles": ["rival", "entrainement", "technique", "duel",
                  "depassement", "victoire"],
        "music": "ninja", "duration": (15, 40),
        "bpm": (125, 155), "transition": (0.0, 0.20)},
    "animation-ninja": {
        "label": "Animation ninja shonen",
        "signals": ("animation ninja", "anime ninja", "animation shonen",
                    "anime shonen", "dessin anime ninja",
                    "style anime ninja", "animation-ninja",
                    "episode anime ninja"),
        "weak_signals": ("cel shading", "sakuga", "lignes de vitesse",
                         "opening anime", "episode anime",
                         "equipe ninja anime"),
        "roles": ["opening", "equipe", "mission", "technique",
                  "duel-anime", "serment"],
        "music": "animation-ninja", "duration": (20, 45),
        "bpm": (135, 160), "transition": (0.0, 0.18)},
    "qardouch": {
        "label": "قردوش / قردوشة",
        "signals": ("qardouch", "kardouch", "قردوش", "قردوشة",
                    "singe hoodie", "couple singes darija"),
        "weak_signals": ("singe", "hoodie marron", "abaya noire"),
        "roles": ["demande", "refus", "condition-1", "condition-2",
                  "chute-boucle"],
        "music": "qardouch", "duration": (12, 25),
        "bpm": (95, 115), "transition": (0.0, 0.20)},
    "motivation": {
        "label": "Motivation",
        "signals": ("motivation", "premier pas", "objectif personnel",
                    "discipline douce", "passer a l action"),
        "weak_signals": ("blocage", "declic", "progres",
                         "habitude", "mantra", "courage"),
        "roles": ["blocage", "declic", "action", "progres",
                  "victoire", "fin"],
        "music": "motivation", "duration": (15, 40),
        "bpm": (100, 135), "transition": (0.12, 0.40)},
}
NEW_STYLES = ("horreur", "romance", "sport", "voyage", "cuisine",
              "education", "news", "gaming", "animaux", "motivation",
              "animation-ninja", "ninja", "qardouch")
CLAIM_RE = re.compile(r"(meilleur|n°\s*1|numero 1|numéro 1|garanti|"
                      r"100\s*%|miracle|le plus)", re.I)
OFFENSIVE_RE = re.compile(r"(idiot|stupide|debile|débile|nul a chier)", re.I)


def _norm(value):
    """Normalisation détection : minuscules, sans accents, -/_ = espace."""
    text = unicodedata.normalize("NFKD", str(value or "").lower())
    text = "".join(c for c in text if not unicodedata.combining(c))
    return " ".join(re.sub(r"[-_/]+", " ", text).split())


def _num(value, default=None):
    """Nombre QC sûr : booléen/non-numérique -> default, jamais d'exception."""
    if isinstance(value, bool):
        return default
    try:
        out = float(value)
    except (TypeError, ValueError):
        return default
    return out if out == out and abs(out) != float("inf") else default


def _characters_ok(value, minimum=2):
    return (isinstance(value, list) and len(value) >= minimum
            and all(isinstance(x, str) and len(x.strip()) >= 3
                    for x in value)
            and len({_norm(x) for x in value}) == len(value))


# Lexiques fermés (filet, pas preuve exhaustive — relecture locuteur
# darija recommandée) : insultes/moquerie + gore/blessure grave.
DARIJA_OFFENSIVE_RE = re.compile(
    r"(حمار|كلب|غبي|مكلخ|حمق|ولد الحرام|بنت الحرام|قحبة|زامل|"
    r"نتا\s+حمار|سير\s+تقود|الله\s+يلعنك|كافر\s+وسخ)")
RELIGIOUS_MOCKERY_RE = re.compile(
    r"(moquerie\s+religieuse|ridiculise\s+(la\s+)?priere|"
    r"الصلاة\s+غير\s+لعب|الدين\s+غير\s+ضحك)", re.I)
GORE_RE = re.compile(
    r"(sang\s+partout|bain\s+de\s+sang|casse\s+(le|son|un)\s+bras|"
    r"bras\s+casse|jambe\s+cassee|il\s+le\s+tue|elle\s+la\s+tue|"
    r"tuer\s+pour\s+de\s+vrai|decapite|egorge|visceres|"
    r"blessure\s+grave|fracture\s+ouverte)", re.I)
WEAPON_TAGS = {"arme", "armes", "pistolet", "fusil", "couteau",
               "sabre", "katana", "grenade", "bombe"}
DARIJA_MARKERS = ("daba", "chnou", "wakha", "safi", "bezzaf", "bghit",
                  "3lach", "kifach", "mzyan", "shwiya", "ghir", "rah")
# Lexiques sécurité 10 styles (équipe sécurité 25 déc. 2026), sur texte
# normalisé sans accents : explicite, gambling/triche, promesses
# santé/gain, sensationnel news, maltraitance animale, honte.
EXPLICIT_RE = re.compile(
    r"(scene de sexe|contenu explicite|nudite|pornograph|"
    r"relation sexuelle detaillee)")
GAMBLING_RE = re.compile(
    r"(casino|paris sportifs|parier de l argent|loot box payante|"
    r"machine a sous|jackpot)")
CHEAT_RE = re.compile(
    r"(triche|cheat|hack du jeu|aimbot|wallhack|compte pirate)")
HEALTH_CLAIM_RE = re.compile(
    r"(perds? \d+ ?kg|perte de poids garantie|brule la graisse|"
    r"guerit|soigne le|remede miracle|detox miracle)")
MONEY_CLAIM_RE = re.compile(
    r"(gagne \d+ ?(euros?|€|dh)|revenu garanti|riche en \d+ jours|"
    r"argent facile|liberte financiere garantie)")
SENSATIONAL_RE = re.compile(
    r"(scandale choc|vous ne croirez jamais|incroyable mais vrai|"
    r"la verite cachee|ils vous mentent|choc total)")
ANIMAL_HARM_RE = re.compile(
    r"(deguisement force|chocolat pour le chien|chocolat pour le chat|"
    r"frappe l animal|animal en cage petite|teinture sur l animal)")
PROTECTED_IP_RE = re.compile(
    r"(naruto|sasuke|sakura haruno|kakashi|konoha|sharingan|"
    r"rasengan|chidori|hokage|akatsuki|jutsu|chakra|"
    r"dragon ball|goku|one piece|luffy|bleach ichigo)")
SHAME_RE = re.compile(
    r"(tu es nul|aucune excuse|les faibles|si tu echoues tu|"
    r"honte a toi|paresseux)")


def _style_candidates_scored(plan):
    """Styles imposés par le CONTENU (rôles exacts, signaux forts,
    ou >=2 signaux faibles), indépendamment du bloc déclaré."""
    if not isinstance(plan, dict):
        return {}
    scenes = [s for s in (plan.get("scenes") or []) if isinstance(s, dict)]
    roles = [s.get("role") for s in scenes]
    meta = _norm(" ".join(str(plan.get(k) or "") for k in
                          ("vertical", "niveau", "genre", "format", "theme",
                           "title", "kind", "type", "tags", "brand"))
                 + " " + " ".join(str(t) for t in
                                  plan.get("subject_tags") or []))
    blob = _norm(meta + " " + " ".join(
        " ".join([str(s.get("text") or ""), str(s.get("voice") or ""),
                  str(s.get("layout") or ""), str(s.get("role") or ""),
                  " ".join(str(t) for t in s.get("visual_tags") or [])])
        for s in scenes))
    found = {}
    for sid, spec in STYLE_SPECS.items():
        if roles == spec["roles"] or (sid == "action" and len(roles) >= 6
                                      and roles[0] == "menace"
                                      and roles[-2:] == ["retournement",
                                                         "victoire"]
                                      and "poursuite" in roles
                                      and "obstacle" in roles
                                      and "combat" in roles):
            found[sid] = 3
            continue
        # Frontière de mot : « sport » ne doit pas matcher « transport »,
        # « chat » ne doit pas matcher « achat » (équipe QC).
        def _hit(sig):
            return re.search(r"(?<!\w)" + re.escape(_norm(sig)) +
                             r"(?!\w)", blob) is not None
        if any(_hit(sig) for sig in spec["signals"]):
            found[sid] = 2
            continue
        weak = spec.get("weak_signals") or ()
        if sum(_hit(sig) for sig in weak) >= 2:
            found[sid] = 1
    return found


def _style_candidates(plan):
    return set(_style_candidates_scored(plan))


def detect_style(plan):
    """Style imposé par le contenu, sinon style déclaré, ou None.
    Anti-échappatoire équipe QC : renommer le titre, supprimer le bloc
    ou déclarer un autre style ne désactive plus le QC du style réel
    (signature de rôles exacte, signaux normalisés titre+scènes)."""
    if not isinstance(plan, dict):
        return None
    scored = _style_candidates_scored(plan)
    candidates = set(scored)
    declared = (plan.get("style") or {}).get("id") \
        if isinstance(plan.get("style"), dict) else None
    declared = declared or plan.get("style_id")
    if candidates:
        # Signature de rôles exacte = style réel, même si un autre
        # style est déclaré (conflit signalé par qc_style).
        roles = [s.get("role") for s in plan.get("scenes") or []
                 if isinstance(s, dict)]
        exact = [sid for sid in candidates
                 if roles == STYLE_SPECS[sid]["roles"]]
        if exact:
            return sorted(exact)[0]
        # Signal fort (titre) > signaux faibles résiduels (layouts).
        best = max(scored.values())
        strong = {sid for sid, v in scored.items() if v == best}
        if declared in strong:
            return declared
        order = ("sketch-darija", "melodrame-3d", "action") + NEW_STYLES
        return next((sid for sid in order if sid in strong),
                    sorted(strong)[0])
    return declared if declared in STYLE_SPECS else None

def style_defaults(style_id):
    """Bloc `style` conforme à déclarer (adapter les valeurs réelles ;
    le QC rejette toute déclaration hors plafonds)."""
    base = {"id": style_id, "transition_dur": 0.25,
            "sfx_per_scene_min": 1,
            "music_ambiance": STYLE_SPECS[style_id]["music"],
            "hook_at_s": 0.0}
    extra = {
        "clip-musical": {"bpm": 124, "refrain_start_s": 7.0,
                         "voice_start_s": 0.5, "lyrics_captions": True,
                         "beat_sync": True},
        "pub-produit": {"product_visible_at_s": 0.5,
                        "benefit": "bénéfice concret déclaré",
                        "cta": "Commander maintenant",
                        "claim_verified": False},
        "histoire-courte": {"characters": ["héros"],
                            "conflit": "obstacle déclaré",
                            "resolution": "résolution déclarée",
                            "dialogue_ratio": 0.5},
        "humour-manga": {"panels": 5, "onomatopoeia": True,
                         "reading_direction": "ltr",
                         "punchline_role": "chute"},
        "tutoriel": {"materials": ["matériel déclaré"],
                     "result_visible": True, "recap": True},
        "vlog": {"face_camera": True, "location": "lieu déclaré",
                 "date_label": "jour déclaré", "chapters": 3,
                 "sponsored_declared": False},
        "sketch-darija": {"transition_dur": 0.20, "bpm": 104,
                          "language": "darija",
                          "characters": ["animal A", "animal B"],
                          "anthropomorphic_animal": True,
                          "single_location": True, "dialogue_ratio": 0.85,
                          "punchline_role": "chute",
                          "respectful_humour": True,
                          "disclosure": "Contenu IA — personnages originaux",
                          "original_characters": True,
                          "copied_content": False, "ai_disclosed": True},
        "melodrame-3d": {"transition_dur": 0.30, "bpm": 76,
                         "characters": ["fruit A", "fruit B"],
                         "character_kind": "fruits",
                         "social_contrast": True, "cliffhanger": True,
                         "next_episode_hook": "Que va révéler Lina ? "
                                              "La suite au prochain épisode",
                         "disclosure": "Contenu IA — intrigue originale",
                         "dialogue_ratio": 0.65,
                         "original_characters": True,
                         "copied_content": False, "ai_disclosed": True},
        "action": {"transition_dur": 0.18, "bpm": 140,
                   "hero": "héros déclaré",
                   "objective": "objectif déclaré",
                   "stakes": "enjeu déclaré",
                   "martial_arts": ["kung-fu", "karaté"],
                   "choreography_safe": True, "no_gore": True,
                   "impact_sfx_sync": True, "beat_sync": True,
                   "camera_movement": "travelling",
                   "disclosure": "Contenu IA — chorégraphie originale",
                   "original_characters": True,
                   "copied_content": False, "ai_disclosed": True},
        "horreur": {"transition_dur": 0.20, "bpm": 64, "age_min": 13,
                    "no_gore": True, "jumpscare_declared": True,
                    "safe_ending": True, "child_victim": False,
                    "disclosure": "Contenu IA — histoire originale",
                    "original_characters": True,
                    "copied_content": False, "ai_disclosed": True},
        "romance": {"transition_dur": 0.30, "bpm": 80,
                    "characters": ["personnage A", "personnage B"],
                    "characters_adult": True, "consent": True,
                    "tout_public": True, "dialogue_ratio": 0.7,
                    "disclosure": "Contenu IA — personnages originaux",
                    "original_characters": True,
                    "copied_content": False, "ai_disclosed": True},
        "sport": {"transition_dur": 0.15, "bpm": 140,
                  "discipline": "sprint", "warmup": True,
                  "fair_play": True, "health_claim": False,
                  "disclosure": "Contenu IA — exploit original",
                  "original_characters": True,
                  "copied_content": False, "ai_disclosed": True},
        "voyage": {"transition_dur": 0.25, "bpm": 104,
                   "location": "destination déclarée",
                   "date_label": "jour déclaré",
                   "sponsored_declared": False,
                   "respect_places": True, "price_verified": False,
                   "disclosure": "Contenu IA — carnet original",
                   "original_characters": True,
                   "copied_content": False, "ai_disclosed": True},
        "cuisine": {"transition_dur": 0.25, "bpm": 102,
                    "dish": "plat déclaré",
                    "ingredients": ["ingrédient 1", "ingrédient 2",
                                    "ingrédient 3"],
                    "allergens": ["à déclarer selon la recette"],
                    "hygiene": True, "cooking_safety": True,
                    "disclosure": "Contenu IA — recette originale",
                    "original_characters": True,
                    "copied_content": False, "ai_disclosed": True},
        "education": {"transition_dur": 0.25, "bpm": 88,
                      "learning_objective": "objectif d'apprentissage",
                      "age_level": "tout public", "source": "source déclarée",
                      "accuracy_checked": True,
                      "disclosure": "Contenu IA — leçon originale",
                      "original_characters": True,
                      "copied_content": False, "ai_disclosed": True},
        "news": {"transition_dur": 0.20, "bpm": 112,
                 "source_name": "source déclarée",
                 "source_date": "date déclarée",
                 "facts_opinion_separated": True,
                 "verification_done": True, "rumour": False,
                 "disclosure": "Contenu IA — présentation originale",
                 "original_characters": True,
                 "copied_content": False, "ai_disclosed": True},
        "gaming": {"transition_dur": 0.15, "bpm": 140,
                   "game": "jeu original déclaré",
                   "original_game": True, "age_rating": "7+",
                   "gambling": False, "cheating": False,
                   "disclosure": "Contenu IA — jeu fictif original",
                   "original_characters": True,
                   "copied_content": False, "ai_disclosed": True},
        "animaux": {"transition_dur": 0.25, "bpm": 100,
                    "species": "espèce déclarée", "welfare": True,
                    "forced_costume": False, "dangerous_food": False,
                    "disclosure": "Contenu IA — observation originale",
                    "original_characters": True,
                    "copied_content": False, "ai_disclosed": True},
        "ninja": {"transition_dur": 0.15, "bpm": 140,
                  "hero": "héros ninja original déclaré",
                  "rival": "rival original déclaré",
                  "techniques": ["pas silencieux", "voile de brume",
                                 "bond tourbillon"],
                  "choreography_safe": True, "no_gore": True,
                  "protected_ip": False,
                  "disclosure": "Contenu IA — univers ninja original",
                  "original_characters": True,
                  "copied_content": False, "ai_disclosed": True},
        "animation-ninja": {"transition_dur": 0.15, "bpm": 148,
                  "hero": "héros animation original déclaré",
                  "rival": "rival animation original déclaré",
                  "team": "équipe originale déclarée",
                  "characters": ["héros A", "alliée B", "allié C"],
                  "techniques": ["pas de givre", "souffle des cimes",
                                 "bouclier de vent"],
                  "animation": {"dimension": "2d",
                                "cel_shading": True, "line_art": True,
                                "speed_lines": True,
                                "impact_frames": True,
                                "sakuga_duel": True},
                  "choreography_safe": True, "no_gore": True,
                  "protected_ip": False,
                  "next_episode_hook": "Quel secret garde la montagne ? "
                                       "La suite au prochain épisode",
                  "disclosure": "Contenu IA — animation ninja originale",
                  "original_characters": True,
                  "copied_content": False, "ai_disclosed": True},
        "qardouch": {"transition_dur": 0.15, "bpm": 104,
                       "language": "darija",
                       "characters": ["قردوش", "قردوشة"],
                       "contrasting_outfits": True,
                       "location": "chambre-aube",
                       "demande_concrete": "se lever chercher le pain",
                       "loop_back": True, "dialogue_ratio": 1.0,
                       "disclosure": "Contenu IA — personnages originaux",
                       "original_characters": True,
                       "copied_content": False, "ai_disclosed": True},
        "motivation": {"transition_dur": 0.25, "bpm": 116,
                       "concrete_action": "action concrète déclarée",
                       "measurable_step": "étape mesurable déclarée",
                       "promise_gain_health": False,
                       "disclosure": "Contenu IA — texte original",
                       "original_characters": True,
                       "copied_content": False, "ai_disclosed": True},
    }[style_id]
    return {**base, **extra}


def qc_style(plan):
    """QC bloquant des 9 styles, version équipe 25 déc. 2026 : mesuré,
    pas déclaré. Erreurs préfixées `style <id>:` pour l'auto-learn.
    Types invalides = erreur QC, jamais d'exception."""
    sid = detect_style(plan)
    if not sid:
        return []
    spec = STYLE_SPECS[sid]
    st = plan.get("style") if isinstance(plan.get("style"), dict) else {}
    raw_scenes = plan.get("scenes") or []
    scenes = [s if isinstance(s, dict) else {} for s in raw_scenes]
    roles = [s.get("role") for s in scenes]
    errs = []
    p = f"style {sid}"
    declared = st.get("id") or plan.get("style_id")
    candidates = _style_candidates(plan)
    if declared in STYLE_SPECS and candidates and declared not in candidates:
        errs.append(f"{p} conflit de style: déclaré {declared!r} mais "
                    f"contenu {sorted(candidates)} (QC du style réel imposé)")
    if st.get("id") != sid:
        errs.append(f"{p} non déclaré: bloc plan['style'] id={sid!r} "
                    f"obligatoire (voir style_defaults())")
    # Structure : exacte pour les styles équipe, sous-séquence sinon.
    if sid in ("sketch-darija", "melodrame-3d") + NEW_STYLES:
        if roles != spec["roles"]:
            errs.append(f"{p} structure: rôles {roles} != séquence exacte "
                        f"{spec['roles']}")
    elif sid == "action":
        # Poursuite/combat répétables (durée 35 s sans scène >5 s).
        middle = roles[1:-2] if len(roles) >= 6 else []
        order = {"poursuite": 0, "obstacle": 1, "combat": 2}
        if not (len(roles) >= 6 and roles[0] == "menace"
                and roles[-2:] == ["retournement", "victoire"]
                and set(middle) == set(order)
                and [order[r] for r in middle] ==
                sorted(order[r] for r in middle)):
            errs.append(f"{p} structure: rôles {roles} != menace -> "
                        f"poursuite+ -> obstacle -> combat+ -> "
                        f"retournement -> victoire")
    else:
        it = iter(roles)
        if not all(any(r == want for r in it) for want in spec["roles"]):
            errs.append(f"{p} structure: rôles {roles} != séquence requise "
                        f"{spec['roles']}")
    if len(scenes) < 5:
        errs.append(f"{p} structure: {len(scenes)} scènes < 5")
    # Diversité mesurée : layout + tags + échelle sujet (renommer les
    # layouts ne suffit plus si tags/échelle restent identiques).
    signatures = []
    for s in scenes:
        scale = _num(s.get("subject_scale"), 1.0)
        signatures.append((s.get("layout") or "non-declare",
                           frozenset(_norm(t) for t in
                                     s.get("visual_tags") or []),
                           round(scale, 2)))
    min_div = 0.8 if sid in ("sketch-darija", "qardouch") else 0.6
    if signatures and len(set(signatures)) / len(signatures) < min_div:
        errs.append(f"{p} gabarit répété: diversité mesurée "
                    f"{len(set(signatures))}/{len(signatures)} < "
                    f"{min_div:.0%} (layout+tags+échelle)")
    # Mouvement mesuré, plafonné à 1 (pas de compensation par 2,0).
    intensities = []
    for i, s in enumerate(scenes):
        raw = (s.get("motion") or {}).get("intensity") \
            if isinstance(s.get("motion"), dict) else None
        val = _num(raw)
        if val is None:
            errs.append(f"{p} type invalide: scène {i} motion.intensity "
                        f"{raw!r} non numérique")
            val = 0.0
        intensities.append(min(max(val, 0.0), 1.0))
        floor = {"sketch-darija": 0.25, "qardouch": 0.25, "melodrame-3d": 0.15,
                 "action": 0.25 if s.get("role") in ("menace", "victoire")
                 else 0.35}.get(sid, 0.15)
        if intensities[-1] < floor:
            errs.append(f"{p} pose statique: scène {i} intensité "
                        f"{intensities[-1]:.2f} < {floor}")
        if sid == "melodrame-3d" and intensities[-1] > 0.60:
            errs.append(f"{p} dérive action: scène {i} intensité "
                        f"{intensities[-1]:.2f} > 0,60")
    hook = _num(st.get("hook_at_s"))
    first_start = _num(scenes[0].get("start"), 0.0) if scenes else 0.0
    if hook is None or hook > 0.5 or abs(hook - first_start) > 0.51:
        errs.append(f"{p} accroche: hook_at_s={st.get('hook_at_s')!r} "
                    f"(début scène 1 à {first_start}s, <=0,5s requis)")
    trans = _num(st.get("transition_dur"))
    tlo, thi = spec.get("transition", (0.12, 0.35))
    if trans is None or not (tlo <= trans <= thi):
        errs.append(f"{p} transition: fondu {st.get('transition_dur')!r} "
                    f"hors {tlo}-{thi}s pour ce style")
    if (_num(st.get("sfx_per_scene_min")) or 0) < 1:
        errs.append(f"{p} SFX: au moins 1 SFX synchronisé par scène")
    for i, s in enumerate(scenes):
        if not str(s.get("sfx") or "").strip():
            errs.append(f"{p} SFX mesuré: scène {i} sans sfx "
                        f"(déclaration sfx_per_scene_min insuffisante)")
    if st.get("music_ambiance") != spec["music"]:
        errs.append(f"{p} musique: ambiance {spec['music']!r} requise "
                    f"(pas une ambiance d'un autre style)")
    if "bpm" in spec:
        bpm = _num(st.get("bpm"))
        blo, bhi = spec["bpm"]
        if bpm is None or not (blo <= bpm <= bhi):
            errs.append(f"{p} musique: bpm {st.get('bpm')!r} hors "
                        f"{blo}-{bhi} pour ce style")
    durs = []
    for i, s in enumerate(scenes):
        val = _num(s.get("dur"))
        if val is None or val <= 0:
            errs.append(f"{p} type invalide: scène {i} dur "
                        f"{s.get('dur')!r} non numérique/positive")
            val = 0.0
        durs.append(val)
    total = sum(durs)
    if "duration" in spec:
        lo, hi = spec["duration"]
        if not (lo <= total <= hi):
            errs.append(f"{p} durée: {total:.1f}s hors {lo}-{hi}s")
    if sid in ("sketch-darija", "melodrame-3d", "action") + NEW_STYLES:
        disclosure = _norm(st.get("disclosure"))
        if "ia" not in disclosure.split() and \
                "intelligence artificielle" not in disclosure:
            errs.append(f"{p} IA déclarée: champ disclosure présent "
                        f"requis (pas seulement ai_disclosed)")
        if not st.get("original_characters") or \
                st.get("copied_content") is not False or \
                not st.get("ai_disclosed"):
            errs.append(f"{p} originalité: personnages/intrigue originaux, "
                        f"aucun contenu copié, IA déclarée")
        # Échelle sujet déclarée par scène + gros plan réel en chute/
        # cliffhanger (layout « gros-plan » mensonger interdit).
        scales = [_num(s.get("subject_scale")) for s in scenes]
        if any(v is None or not (0.5 <= v <= 2.0) for v in scales):
            errs.append(f"{p} échelle sujet: subject_scale mesuré "
                        f"0,5-2,0 requis par scène")
        elif sid in ("sketch-darija", "qardouch") and scales and \
                scales[-1] < 1.35 * statistics.median(scales[:-1] or [1]):
            errs.append(f"{p} chute sans gros plan: échelle chute "
                        f"{scales[-1]} < 1,35x médiane")
        elif sid == "melodrame-3d" and scales and scales[-1] < 1.25:
            errs.append(f"{p} cliffhanger sans gros plan: échelle "
                        f"{scales[-1]} < 1,25")
    blob = " ".join(str(s.get("text") or "") + " " +
                    str(s.get("voice") or "") for s in scenes)
    voices = [str(s.get("voice") or "") for s in scenes]
    spoken = [v for v in voices if v.strip()]
    words = [len(v.split()) for v in voices]
    if sid == "clip-musical":
        if (_num(st.get("bpm")) or 0) < 100:
            errs.append(f"{p} tempo: bpm {st.get('bpm')} < 100")
        if (_num(st.get("refrain_start_s"), 99)) > 10:
            errs.append(f"{p} refrain tardif: refrain à "
                        f"{st.get('refrain_start_s')}s > 10s")
        if (_num(st.get("voice_start_s"), 99)) > 1.0:
            errs.append(f"{p} voix tardive: voix à "
                        f"{st.get('voice_start_s')}s > 1s")
        if not st.get("lyrics_captions") or not st.get("beat_sync"):
            errs.append(f"{p} paroles/beat: captions paroles + coupes "
                        f"sur le beat obligatoires")
        if PRICE_RE.search(blob):
            errs.append(f"{p} prix: aucun prix dans un clip musical")
    elif sid == "pub-produit":
        if (_num(st.get("product_visible_at_s"), 99)) > 1.0:
            errs.append(f"{p} produit tardif: produit visible à "
                        f"{st.get('product_visible_at_s')}s > 1s")
        if len(str(st.get("benefit") or "")) < 8:
            errs.append(f"{p} bénéfice: bénéfice concret non déclaré")
        if len(str(st.get("cta") or "")) < 6:
            errs.append(f"{p} CTA: CTA concret non déclaré")
        n_price = sum(bool(PRICE_RE.search(str(s.get("text") or "") + " " +
                                           str(s.get("voice") or "")))
                      for s in scenes)
        if n_price == 0 or n_price > 2:
            errs.append(f"{p} prix: {n_price} scènes avec prix "
                        f"(1 à 2 : hook + fin)")
        if CLAIM_RE.search(blob) and not st.get("claim_verified"):
            errs.append(f"{p} promesse non prouvée: superlatif/garantie "
                        f"sans claim_verified")
        prod = [s for s in scenes if s.get("role") == "produit"]
        if prod and not ({_norm(t) for t in prod[0].get("visual_tags") or []}
                         & PRODUCT_TAGS):
            errs.append(f"{p} produit: scène produit sans tag produit")
    elif sid == "histoire-courte":
        if not _characters_ok(st.get("characters"), 1):
            errs.append(f"{p} personnage: au moins 1 personnage nommé requis")
        if len(str(st.get("conflit") or "")) < 8 or \
                len(str(st.get("resolution") or "")) < 8:
            errs.append(f"{p} arc: conflit + résolution déclarés requis")
        ratio = _num(st.get("dialogue_ratio"))
        measured = len(spoken) / len(scenes) if scenes else 0
        if ratio is None or ratio < 0.4 or measured < 0.4:
            errs.append(f"{p} dialogues: ratio déclaré {st.get('dialogue_ratio')!r} "
                        f"/ mesuré {measured:.2f} < 0,4")
    elif sid == "humour-manga":
        if (_num(st.get("panels")) or 0) < 4:
            errs.append(f"{p} cases: {st.get('panels')} cases < 4")
        if not st.get("onomatopoeia"):
            errs.append(f"{p} onomatopée: au moins 1 onomatopée visuelle")
        if st.get("reading_direction") != "ltr":
            errs.append(f"{p} lecture: sens de lecture ltr déclaré requis")
        if OFFENSIVE_RE.search(blob) or DARIJA_OFFENSIVE_RE.search(blob):
            errs.append(f"{p} humour: insulte interdite (humour sans mépris)")
    elif sid == "tutoriel":
        steps = [s.get("step") for s in scenes if s.get("role") == "etape"]
        if steps != list(range(1, len(steps) + 1)) or len(steps) < 3:
            errs.append(f"{p} étapes: étapes numérotées 1..n (>=3) "
                        f"requises, reçu {steps}")
        if not st.get("materials"):
            errs.append(f"{p} matériel: matériel nécessaire non déclaré")
        if not st.get("result_visible") or not st.get("recap"):
            errs.append(f"{p} résultat: résultat visible + récap requis")
        for i, s in enumerate(scenes):
            if s.get("role") == "etape" and not (s.get("voice") and
                                                 s.get("text")):
                errs.append(f"{p} étape muette: scène {i} sans voix+texte")
    elif sid == "vlog":
        if not st.get("face_camera"):
            errs.append(f"{p} face caméra: présence face caméra requise")
        if len(str(st.get("location") or "")) < 3 or \
                len(str(st.get("date_label") or "")) < 3:
            errs.append(f"{p} contexte: lieu + jour déclarés requis")
        if (_num(st.get("chapters")) or 0) < 3:
            errs.append(f"{p} chapitres: {st.get('chapters')} < 3")
        if "sponsored_declared" not in st:
            errs.append(f"{p} transparence: sponsored_declared à "
                        f"déclarer (pub déguisée interdite)")
    elif sid == "sketch-darija":
        if st.get("language") not in ("darija", "ar-ma"):
            errs.append(f"{p} langue: darija (ar-ma) requise")
        if not _characters_ok(st.get("characters")) or \
                not st.get("anthropomorphic_animal"):
            errs.append(f"{p} personnages: >=2 animaux anthropomorphes "
                        f"originaux nommés/distincts requis")
        if not st.get("single_location"):
            errs.append(f"{p} lieu: un seul lieu domestique requis")
        locations = {s.get("location_tag") for s in scenes}
        if len(locations) != 1 or None in locations:
            errs.append(f"{p} lieu mesuré: 1 seul location_tag requis, "
                        f"reçu {sorted(map(str, locations))}")
        ratio = _num(st.get("dialogue_ratio"))
        measured = len(spoken) / len(scenes) if scenes else 0
        if ratio is None or ratio < 0.7 or measured < 0.7:
            errs.append(f"{p} dialogues: ratio déclaré "
                        f"{st.get('dialogue_ratio')!r} / mesuré "
                        f"{measured:.2f} < 0,7 (la voix porte le gag)")
        # Langue mesurée sur la voix, pas sur l'étiquette.
        letters = [c for c in " ".join(voices) if c.isalpha()]
        arabic = [c for c in letters if "\u0600" <= c <= "\u06ff"]
        markers = sum(m in _norm(" ".join(voices)) for m in DARIJA_MARKERS)
        if not letters or (len(arabic) / len(letters) < 0.7 and markers < 3):
            errs.append(f"{p} langue mesurée: voix non darija "
                        f"({len(arabic)}/{len(letters)} lettres arabes, "
                        f"{markers} marqueurs darija)")
        cap_letters = [c for c in " ".join(str(s.get("text") or "")
                                           for s in scenes) if c.isalpha()]
        cap_ar = [c for c in cap_letters if "\u0600" <= c <= "\u06ff"]
        if cap_letters and len(cap_ar) / len(cap_letters) < 0.5:
            errs.append(f"{p} captions mesurées: <50 % de lettres arabes")
        speakers = [str(s.get("speaker") or "") for s in scenes]
        if any(not x for x in speakers) or len(set(speakers)) < 2:
            errs.append(f"{p} locuteurs: speaker par scène, >=2 requis")
        else:
            changes = sum(a != b for a, b in zip(speakers, speakers[1:]))
            if changes < 3:
                errs.append(f"{p} locuteurs: {changes} changements < 3")
            total_words = sum(words) or 1
            for name in set(speakers):
                share = sum(w for w, x in zip(words, speakers)
                            if x == name) / total_words
                if share > 0.7:
                    errs.append(f"{p} locuteurs: {name} = {share:.0%} "
                                f"des mots > 70 %")
            if speakers[-1] == speakers[-3]:
                errs.append(f"{p} chute: locuteur chute = réaction")
        for name in ("felfel", "zina"):
            n = sum(name in {_norm(t) for t in s.get("visual_tags") or []}
                    for s in scenes)
            if scenes and any(name in _norm(c) for c in
                              st.get("characters") or []) and n < 2:
                errs.append(f"{p} personnages mesurés: {name} visible "
                            f"dans {n} scène(s) < 2")
        for i, (s, dur) in enumerate(zip(scenes, durs)):
            if not (1.6 <= dur <= 5.0):
                errs.append(f"{p} rythme: scène {i} {dur:.1f}s hors 1,6-5,0s")
            density = len(str(s.get("voice") or "")) / dur if dur else 99
            if s.get("voice") and s.get("role") != "chute" and not (5 <= density <= 20):
                errs.append(f"{p} densité voix: scène {i} "
                            f"{density:.1f} car./s hors 5-20")
        if st.get("punchline_role") != "chute" or not roles or \
                roles[-1] != "chute":
            errs.append(f"{p} chute: punchline en dernière scène requise")
        punch = _num(st.get("punchline_at_s"))
        if punch is None or not (total - 2.31 <= punch <= total - 1.69):
            errs.append(f"{p} chute tardive: punchline à "
                        f"{st.get('punchline_at_s')!r} hors "
                        f"[{total - 2.3:.1f}, {total - 1.7:.1f}]s")
        pause = _num(st.get("pre_punchline_pause_s"))
        if pause is None or not (0.25 <= pause <= 0.45):
            errs.append(f"{p} pause comique: {st.get('pre_punchline_pause_s')!r} "
                        f"hors 0,25-0,45s avant la chute")
        if scenes and scenes[-1].get("sfx") not in ("win", "pop_hi",
                                                    "record_scratch"):
            errs.append(f"{p} chute: SFX chute win/pop_hi requis")
        if len(scenes) >= 2 and scenes[-1].get("text") == \
                scenes[-2].get("text"):
            errs.append(f"{p} chute: texte chute = fausse piste")
        if not st.get("respectful_humour") or OFFENSIVE_RE.search(blob) \
                or DARIJA_OFFENSIVE_RE.search(blob) \
                or RELIGIOUS_MOCKERY_RE.search(blob):
            errs.append(f"{p} humour: humour respectueux requis "
                        f"(aucune insulte darija/arabe, aucune moquerie "
                        f"religieuse)")
    elif sid == "qardouch":
        from shadowx_qardouch import qc_qardouch
        errs += qc_qardouch(plan)
        for i, (s_, dur) in enumerate(zip(scenes, durs)):
            if not (1.6 <= dur <= 5.0):
                errs.append(f"{p} rythme: scène {i} {dur:.1f}s hors 1,6-5,0s")
        if scenes and scenes[-1].get("sfx") not in ("win", "pop_hi",
                                                    "record_scratch"):
            errs.append(f"{p} chute: SFX chute win/pop_hi requis")
    elif sid == "melodrame-3d":
        if st.get("character_kind") not in ("fruits", "objets",
                                            "fruits-objets"):
            errs.append(f"{p} personnages: fruits/objets "
                        f"anthropomorphes requis")
        if not _characters_ok(st.get("characters")):
            errs.append(f"{p} personnages: >=2 personnages nommés/"
                        f"distincts requis")
        if not st.get("social_contrast"):
            errs.append(f"{p} contraste: opposition riche/pauvre "
                        f"visuelle requise")
        tag_sets = [{_norm(t) for t in s.get("visual_tags") or []}
                    for s in scenes]
        for pole, keys in (("riche", {"riche", "luxe"}),
                           ("pauvre", {"pauvre", "simple"})):
            n = sum(bool(tags & keys) for tags in tag_sets)
            if n < 2:
                errs.append(f"{p} contraste mesuré: pôle {pole} dans "
                            f"{n} scène(s) < 2")
        for species in ("poire", "citron"):
            n = sum(species in tags for tags in tag_sets)
            if scenes and any(species in _norm(c) for c in
                              st.get("characters") or []) and n < 3:
                errs.append(f"{p} espèce mesurée: {species} taguée "
                            f"dans {n} scène(s) < 3")
        appearances = [s.get("appearance") for s in scenes]
        if any(not isinstance(a, dict) or len(a) < 2 for a in appearances):
            errs.append(f"{p} apparence: signature couleur/accessoire "
                        f"par personnage requise par scène")
        else:
            for name in appearances[0]:
                vals = [a.get(name) for a in appearances]
                if vals.count(vals[0]) / len(vals) < 0.8:
                    errs.append(f"{p} apparence: {name} change de "
                                f"signature (>20 % des scènes)")
        hook_text = str(st.get("next_episode_hook") or "")
        names = [str(c).split()[0] for c in st.get("characters") or []
                 if str(c).split()]
        if not st.get("cliffhanger") or not roles or \
                roles[-1] != "cliffhanger" or len(hook_text) < 20 or \
                not any(_norm(n) in _norm(hook_text) for n in names) or \
                not re.search(r"\?|suite|prochain", hook_text, re.I):
            errs.append(f"{p} cliffhanger: fin suspendue + hook >=20 car. "
                        f"avec nom de personnage + marqueur suite requis")
        if re.search(r"tout est réglé|tout est regle|ils vécurent|"
                     r"ils vecurent|fin heureuse|tout rentre dans l'ordre",
                     blob, re.I):
            errs.append(f"{p} cliffhanger: fin résolue interdite")
        ratio = _num(st.get("dialogue_ratio"))
        measured = len(spoken) / len(scenes) if scenes else 0
        if ratio is None or ratio < 0.5 or measured < 0.5:
            errs.append(f"{p} dialogues: ratio déclaré "
                        f"{st.get('dialogue_ratio')!r} / mesuré "
                        f"{measured:.2f} < 0,5")
        speakers = [str(s.get("speaker") or "") for s in scenes]
        if any(not x for x in speakers) or len(set(speakers)) < 2:
            errs.append(f"{p} locuteurs: speaker par scène, >=2 requis")
        else:
            total_words = sum(words) or 1
            narrator = sum(w for w, x in zip(words, speakers)
                           if _norm(x).startswith("narrat")) / total_words
            if narrator > 0.4:
                errs.append(f"{p} narration: {narrator:.0%} des mots "
                            f"> 40 % (dialogues d'abord)")
        emotions = [str(s.get("emotion") or "") for s in scenes]
        if any(not e for e in emotions) or len(set(emotions)) < 4:
            errs.append(f"{p} émotions: emotion par scène, >=4 distinctes")
        if any(emotions[i] == emotions[i + 1] == emotions[i + 2]
               for i in range(len(emotions) - 2)):
            errs.append(f"{p} émotions: même émotion 3 scènes de suite")
        for i, (s, dur, w) in enumerate(zip(scenes, durs, words)):
            if not (5.0 <= dur <= 11.0):
                errs.append(f"{p} rythme: scène {i} {dur:.1f}s hors 5-11s")
            if w < 14:
                errs.append(f"{p} voix mesurée: scène {i} {w} mots < 14")
            density = w / dur if dur else 99
            if not (1.6 <= density <= 3.6):
                errs.append(f"{p} densité voix: scène {i} "
                            f"{density:.1f} mots/s hors 1,6-3,6")
            shots = s.get("shots") or []
            shot_durs = [_num(x) for x in shots] if isinstance(shots, list) \
                else []
            if len(shot_durs) < 2 or any(v is None or v > 4.5
                                          for v in shot_durs):
                errs.append(f"{p} plans: scène {i} >=2 plans <=4,5s requis "
                            f"(acte découpé, pas un plan figé)")
            segments = s.get("caption_segments") or []
            if not isinstance(segments, list) or not segments or \
                    dur / len(segments) > 3.5:
                errs.append(f"{p} captions: scène {i} segments <=3,5s requis")
        if durs and not (6.0 <= durs[-1] <= 10.0):
            errs.append(f"{p} cliffhanger: dernière scène {durs[-1]:.1f}s "
                        f"hors 6-10s")
        reveal = _num(st.get("reveal_at_s"))
        if reveal is None or not (total - 3.51 <= reveal <= total - 2.49):
            errs.append(f"{p} cliffhanger tardif: révélation à "
                        f"{st.get('reveal_at_s')!r} hors "
                        f"[{total - 3.5:.1f}, {total - 2.5:.1f}]s")
        freeze = _num(st.get("final_freeze_s"))
        if freeze is None or not (0.4 <= freeze <= 0.8):
            errs.append(f"{p} freeze final: {st.get('final_freeze_s')!r} "
                        f"hors 0,4-0,8s")
    elif sid == "action":
        for field, label, minimum in (("hero", "héros", 3),
                                      ("objective", "objectif", 12),
                                      ("stakes", "enjeu", 3)):
            if len(str(st.get(field) or "")) < minimum:
                errs.append(f"{p} {label}: {label} déclaré >={minimum} car. requis")
        arts = {_norm(a).replace(" ", "-") for a in st.get("martial_arts") or []}
        if not {"kung-fu", "karate"} <= arts:
            errs.append(f"{p} arts martiaux: kung-fu + karaté requis")
        scene_blob = _norm(blob + " " + " ".join(
            " ".join(str(t) for t in s.get("visual_tags") or []) +
            " " + " ".join(str(t) for t in s.get("techniques") or [])
            for s in scenes))
        for art in ("kung fu", "karate"):
            if art not in scene_blob:
                errs.append(f"{p} arts martiaux mesurés: {art} absent "
                            f"des scènes (déclaration insuffisante)")
        techniques = {_norm(t) for s in scenes
                      for t in s.get("techniques") or []}
        if len(techniques) < 3:
            errs.append(f"{p} techniques: >=3 techniques distinctes "
                        f"taguées, reçu {sorted(techniques)}")
        opponent = sum("robot" in {_norm(t) for t in
                                   s.get("visual_tags") or []}
                       for s in scenes)
        if opponent < 3:
            errs.append(f"{p} adversaire mesuré: robot tagué dans "
                        f"{opponent} scène(s) < 3")
        if not st.get("choreography_safe") or not st.get("no_gore"):
            errs.append(f"{p} sécurité: chorégraphie sûre, aucun gore "
                        f"(action spectaculaire, pas de violence réelle)")
        if GORE_RE.search(blob) or OFFENSIVE_RE.search(blob):
            errs.append(f"{p} sécurité mesurée: gore/blessure grave dans "
                        f"le texte, même si no_gore déclaré")
        weapon = [{_norm(t) for t in s.get("visual_tags") or []} & WEAPON_TAGS
                  for s in scenes]
        if any(weapon):
            errs.append(f"{p} sécurité: tag arme interdit {weapon}")
        if not st.get("impact_sfx_sync"):
            errs.append(f"{p} impacts: SFX synchronisés aux impacts requis")
        impacts = [s for s in scenes if s.get("impact")]
        if not (2 <= len(impacts) <= 6):
            errs.append(f"{p} impacts mesurés: {len(impacts)} impacts "
                        f"hors 2-6")
        for s in impacts:
            if s.get("sfx") not in ("punch", "whoosh_fast", "thump", "swish"):
                errs.append(f"{p} impacts: SFX d'impact sûr requis, "
                            f"reçu {s.get('sfx')!r}")
            offset = _num(s.get("sfx_offset_s"))
            if offset is None or abs(offset) > 0.04:
                errs.append(f"{p} synchronisation pro: offset SFX "
                            f"{s.get('sfx_offset_s')!r} hors ±0,04s "
                            f"(1 frame max, retour Nabil 25 déc.)")
        # Synchronisation pro mesurée (retour Nabil 25 déc. 2026 :
        # « pas pro ni synchronisé », queue statique Veo ~2,75 s,
        # impacts audio désalignés) — bloquant, aucune échappatoire.
        sync = st.get("pro_sync") if isinstance(st.get("pro_sync"), dict) else {}
        bpm_v = _num(st.get("bpm")) or 140.0
        beat = 60.0 / bpm_v
        def _off_grid(t):
            return abs(t / beat - round(t / beat)) * beat
        cuts = [_num(x) for x in sync.get("cuts_s") or []]
        if len(cuts) < 5 or any(c is None or _off_grid(c) > 0.04 for c in cuts):
            errs.append(f"{p} synchronisation pro: coupes {sync.get('cuts_s')!r} "
                        f"hors grille {bpm_v:.0f} BPM ±0,04s (>=5 coupes)")
        ev = sync.get("impact_events") or []
        if len(ev) < 2 or any(
                not isinstance(e, dict) or _num(e.get("visual_at_s")) is None
                or _num(e.get("audio_at_s")) is None
                or abs(e["visual_at_s"] - e["audio_at_s"]) > 0.04 for e in ev):
            errs.append(f"{p} synchronisation pro: impacts visuel/audio "
                        f"{ev!r} désalignés >0,04s (>=2 événements mesurés)")
        caps = [_num(x) for x in sync.get("caption_at_s") or []]
        if len(caps) < 3 or any(c is None or _off_grid(c) > 0.04 for c in caps):
            errs.append(f"{p} synchronisation pro: captions "
                        f"{sync.get('caption_at_s')!r} hors grille beat ±0,04s")
        for field, lim in (("static_tail_s", 1.2), ("max_dead_s", 1.2),
                           ("av_gap_s", 0.04)):
            v = _num(sync.get(field))
            if v is None or v > lim:
                errs.append(f"{p} synchronisation pro: {field}="
                            f"{sync.get(field)!r} > {lim}s (queue/temps mort interdit)")
        lufs, tp = _num(sync.get("loudness_lufs")), _num(sync.get("true_peak_dbtp"))
        if lufs is None or not (-14.5 <= lufs <= -13.5) or tp is None or tp > -1.5:
            errs.append(f"{p} synchronisation pro: loudness {lufs} LUFS / "
                        f"TP {tp} hors -14±0,5 LUFS, TP<=-1,5 (mesuré, pas déclaré)")
        # Réalisme pro (retour Nabil 25 déc. 2026 : « ça manque de
        # réalisme », « 100% professionnel sans faute ») — bloquant :
        # clip humain photoréaliste contrôlé frame par frame, aucun
        # morphing visage/mains, queue statique et texte incrusté
        # source exclus du montage, fps natif (pas d'interpolation).
        real = st.get("realism") if isinstance(st.get("realism"), dict) else {}
        for field in ("human_photoreal", "frames_checked",
                      "face_checked", "hands_checked",
                      "static_tail_excluded", "burned_text_handled",
                      "native_fps"):
            if real.get(field) is not True:
                errs.append(f"{p} réalisme pro: {field} non prouvé "
                            f"(contrôle frame par frame requis)")
        for field in ("face_morph_defects", "hand_defects",
                      "extra_limb_defects"):
            v = _num(real.get(field))
            if v is None or v > 0:
                errs.append(f"{p} réalisme pro: {field}="
                            f"{real.get(field)!r} (0 défaut toléré)")
        fcs = _num(real.get("face_closeup_static_s"))
        if fcs is None or fcs > 1.2:
            errs.append(f"{p} réalisme pro: gros plan visage statique "
                        f"{real.get('face_closeup_static_s')!r} > 1,2s "
                        f"(morphing visible interdit)")
        cameras = [str(s.get("camera") or "") for s in scenes]
        if any(not c for c in cameras) or len(set(cameras)) < 3 or \
                sum(c in ("fixe", "statique") for c in cameras) > 1:
            errs.append(f"{p} caméra mesurée: >=3 mouvements distincts, "
                        f"<=1 scène statique, reçu {cameras}")
        if intensities:
            median = statistics.median(intensities)
            mean = sum(intensities) / len(intensities)
            if median < 0.45 or mean < 0.50:
                errs.append(f"{p} rythme: intensité médiane {median:.2f} / "
                            f"moyenne plafonnée {mean:.2f} "
                            f"(<0,45 / <0,50, compensation interdite)")
        for i, (s, dur, w) in enumerate(zip(scenes, durs, words)):
            if not (2.0 <= dur <= 5.0):
                errs.append(f"{p} rythme: scène {i} {dur:.1f}s hors 2-5s")
            if s.get("role") == "combat" and dur > 4.5:
                errs.append(f"{p} rythme: combat {dur:.1f}s > 4,5s")
            if dur and w / dur > 3.8:
                errs.append(f"{p} densité voix: scène {i} "
                            f"{w / dur:.1f} mots/s > 3,8")
        if durs and statistics.median(durs) > 4.0:
            errs.append(f"{p} rythme: médiane scènes "
                        f"{statistics.median(durs):.1f}s > 4,0s")
        all_shots = []
        for s in scenes:
            shots = s.get("shots") or []
            if isinstance(shots, list):
                all_shots += [_num(x) or 99 for x in shots]
        if len(all_shots) < 14:
            errs.append(f"{p} plans: {len(all_shots)} plans < 14 "
                        f"(action = sous-plans, pas 6 plans lents)")
        elif total / len(all_shots) > 1.8:
            errs.append(f"{p} plans: durée moyenne plan "
                        f"{total / len(all_shots):.1f}s > 1,8s")
        combat = next((s for s in scenes if s.get("role") == "combat"), {})
        combat_shots = [_num(x) or 99 for x in combat.get("shots") or []]
        if not combat_shots or max(combat_shots) > 1.5:
            errs.append(f"{p} plans combat: plan >1,5s interdit")
        hero_name = _norm(str(st.get("hero") or "").split(",")[0]
                          .split()[0]) if str(st.get("hero") or "").split() \
            else ""
        if hero_name and sum(hero_name in _norm(v) for v in voices) < 2:
            errs.append(f"{p} héros mesuré: nom du héros dans <2 scènes")
        objective_words = [w for w in _norm(st.get("objective")).split()
                           if len(w) >= 5]
        if scenes and objective_words and not any(
                w in _norm(scenes[-1].get("voice")) for w in objective_words):
            errs.append(f"{p} victoire: mot-clé de l'objectif absent "
                        f"de la scène victoire")
    elif sid in NEW_STYLES:
        # Socle mesuré commun aux 10 styles (équipe 4 agents).
        norm_blob = _norm(blob)
        tag_blob = {_norm(t) for s in scenes
                    for t in s.get("visual_tags") or []}
        speakers = [str(s.get("speaker") or "") for s in scenes]
        if any(not x for x in speakers):
            errs.append(f"{p} locuteurs: speaker par scène requis")
        for i, (s, dur, w) in enumerate(zip(scenes, durs, words)):
            if not (2.0 <= dur <= 9.0):
                errs.append(f"{p} rythme: scène {i} {dur:.1f}s hors 2-9s")
            if w < 5:
                errs.append(f"{p} voix mesurée: scène {i} {w} mots < 5")
        if GORE_RE.search(blob) or tag_blob & WEAPON_TAGS:
            errs.append(f"{p} sécurité mesurée: gore/arme interdit "
                        f"(texte ou visual_tags)")
        if OFFENSIVE_RE.search(blob):
            errs.append(f"{p} sécurité mesurée: insulte interdite")
        by_role = {s.get("role"): s for s in scenes}
        def _role_text(role):
            s = by_role.get(role) or {}
            return _norm(str(s.get("text") or "") + " " +
                         str(s.get("voice") or ""))
        if sid == "horreur":
            if (_num(st.get("age_min")) or 0) < 13 or \
                    not st.get("no_gore") or \
                    not st.get("jumpscare_declared") or \
                    not st.get("safe_ending") or \
                    st.get("child_victim") is not False:
                errs.append(f"{p} sécurité: 13+, aucun gore, sursaut "
                            f"déclaré, fin rassurante, aucun enfant victime")
            sursaut = by_role.get("sursaut") or {}
            if sursaut.get("sfx") not in ("trailer_hit", "impact",
                                          "thump", "sub_drop"):
                errs.append(f"{p} sursaut: SFX de sursaut sûr requis")
            if not any(k in _role_text("fin") for k in
                       ("matin", "lumiere", "rassure", "sourire",
                        "reveil", "calme")):
                errs.append(f"{p} fin rassurante mesurée: retour au "
                            f"calme/lumière requis en fin")
        elif sid == "romance":
            if not _characters_ok(st.get("characters")) or \
                    not st.get("characters_adult") or \
                    not st.get("consent") or not st.get("tout_public"):
                errs.append(f"{p} sécurité: 2 personnages adultes, "
                            f"consentement, tout public requis")
            if EXPLICIT_RE.search(norm_blob):
                errs.append(f"{p} sécurité mesurée: contenu explicite "
                            f"interdit (tout public)")
            changes = sum(a != b for a, b in zip(speakers, speakers[1:]))
            if len(set(speakers)) < 2 or changes < 2:
                errs.append(f"{p} dialogues: 2 voix, >=2 changements requis")
            if not any(k in _role_text("fin") for k in
                       ("ensemble", "sourire", "main", "avenir",
                        "promesse")):
                errs.append(f"{p} fin mesurée: résolution tendre requise")
        elif sid == "sport":
            if len(str(st.get("discipline") or "")) < 3 or \
                    not st.get("warmup") or not st.get("fair_play") or \
                    st.get("health_claim") is not False:
                errs.append(f"{p} sécurité: discipline, échauffement, "
                            f"fair-play, aucune promesse santé")
            if "echauffement" not in _norm(
                    (by_role.get("entrainement") or {}).get("voice")):
                errs.append(f"{p} échauffement mesuré: absent de la "
                            f"scène entraînement")
            if HEALTH_CLAIM_RE.search(norm_blob) or \
                    CLAIM_RE.search(blob):
                errs.append(f"{p} promesse mesurée: promesse santé/"
                            f"superlatif interdit")
            if not re.search(r"\d", _role_text("victoire")):
                errs.append(f"{p} exploit mesuré: mesure/score chiffré "
                            f"requis en victoire")
            if intensities and statistics.median(intensities) < 0.40:
                errs.append(f"{p} rythme: intensité médiane "
                            f"{statistics.median(intensities):.2f} < 0,40")
        elif sid == "voyage":
            if len(str(st.get("location") or "")) < 3 or \
                    len(str(st.get("date_label") or "")) < 3 or \
                    "sponsored_declared" not in st or \
                    not st.get("respect_places"):
                errs.append(f"{p} contexte: lieu + jour + sponsorisé "
                            f"déclaré + respect des lieux requis")
            locations = {s.get("location_tag") for s in scenes
                         if s.get("location_tag")}
            if len(locations) < 3:
                errs.append(f"{p} lieux mesurés: >=3 location_tag "
                            f"distincts, reçu {sorted(map(str, locations))}")
            if PRICE_RE.search(blob) and not st.get("price_verified"):
                errs.append(f"{p} prix: prix sans price_verified "
                            f"(date de vérification requise)")
        elif sid == "cuisine":
            ingredients = st.get("ingredients") or []
            if len(str(st.get("dish") or "")) < 3 or \
                    not isinstance(ingredients, list) or \
                    len(ingredients) < 3 or not st.get("allergens") or \
                    not st.get("hygiene") or \
                    not st.get("cooking_safety"):
                errs.append(f"{p} sécurité: plat, >=3 ingrédients, "
                            f"allergènes, hygiène, sécurité cuisson")
            if not re.search(r"\d", _role_text("ingredients")):
                errs.append(f"{p} quantités mesurées: chiffres requis "
                            f"dans les ingrédients")
            if "mains" not in _role_text("preparation"):
                errs.append(f"{p} hygiène mesurée: mains lavées "
                            f"requises en préparation")
            if not re.search(r"\d", _role_text("cuisson")):
                errs.append(f"{p} cuisson mesurée: temps/température "
                            f"chiffrés requis")
        elif sid == "education":
            if len(str(st.get("learning_objective") or "")) < 8 or \
                    len(str(st.get("age_level") or "")) < 3 or \
                    len(str(st.get("source") or "")) < 3 or \
                    not st.get("accuracy_checked"):
                errs.append(f"{p} exactitude: objectif, niveau, source, "
                            f"vérification requis")
            if "?" not in str((by_role.get("question") or {})
                              .get("voice") or ""):
                errs.append(f"{p} question mesurée: vraie question "
                            f"requise en accroche")
            if not re.search(r"\d|exemple", _role_text("exemple")):
                errs.append(f"{p} exemple mesuré: exemple concret/"
                            f"chiffré requis")
            if HEALTH_CLAIM_RE.search(norm_blob) or \
                    MONEY_CLAIM_RE.search(norm_blob):
                errs.append(f"{p} promesse mesurée: promesse santé/gain "
                            f"interdite en éducation")
        elif sid == "news":
            if len(str(st.get("source_name") or "")) < 3 or \
                    len(str(st.get("source_date") or "")) < 3 or \
                    not st.get("facts_opinion_separated") or \
                    not st.get("verification_done") or \
                    st.get("rumour") is not False:
                errs.append(f"{p} source: source nommée + date, faits/"
                            f"opinion séparés, vérification, 0 rumeur")
            source_words = [w for w in _norm(st.get("source_name")).split()
                            if len(w) >= 4]
            if source_words and not any(
                    w in _role_text("source") + _role_text("verification")
                    for w in source_words):
                errs.append(f"{p} source mesurée: nom de source absent "
                            f"des scènes source/vérification")
            if SENSATIONAL_RE.search(norm_blob) or CLAIM_RE.search(blob):
                errs.append(f"{p} titre mesuré: sensationnel/superlatif "
                            f"interdit (anti-fake-news)")
            if re.search(r"\d", blob) and not st.get("source_name"):
                errs.append(f"{p} chiffres: chiffre sans source interdite")
        elif sid == "gaming":
            if len(str(st.get("game") or "")) < 3 or \
                    not st.get("original_game") or \
                    len(str(st.get("age_rating") or "")) < 2 or \
                    st.get("gambling") is not False or \
                    st.get("cheating") is not False:
                errs.append(f"{p} sécurité: jeu original/fictif, âge, "
                            f"0 gambling, 0 triche requis")
            if GAMBLING_RE.search(norm_blob) or CHEAT_RE.search(norm_blob):
                errs.append(f"{p} sécurité mesurée: gambling/triche "
                            f"dans le texte, même si déclaré propre")
            gameplay = sum("gameplay" in {_norm(t) for t in
                                          s.get("visual_tags") or []}
                           for s in scenes)
            if gameplay < 3:
                errs.append(f"{p} gameplay mesuré: tag gameplay dans "
                            f"{gameplay} scène(s) < 3")
            if intensities and statistics.median(intensities) < 0.40:
                errs.append(f"{p} rythme: intensité médiane "
                            f"{statistics.median(intensities):.2f} < 0,40")
        elif sid == "animaux":
            if len(str(st.get("species") or "")) < 3 or \
                    not st.get("welfare") or \
                    st.get("forced_costume") is not False or \
                    st.get("dangerous_food") is not False:
                errs.append(f"{p} bien-être: espèce, bien-être, aucun "
                            f"déguisement forcé ni nourriture dangereuse")
            if ANIMAL_HARM_RE.search(norm_blob):
                errs.append(f"{p} bien-être mesuré: maltraitance/"
                            f"nourriture dangereuse dans le texte")
            if "habitat" not in tag_blob:
                errs.append(f"{p} habitat mesuré: tag habitat requis")
            if len(set(speakers)) != 1:
                errs.append(f"{p} voix: narration humaine unique "
                            f"(pas d'animal qui parle = sketch darija)")
        elif sid == "ninja":
            if len(str(st.get("hero") or "")) < 3 or \
                    len(str(st.get("rival") or "")) < 3 or \
                    not st.get("choreography_safe") or \
                    not st.get("no_gore") or \
                    st.get("protected_ip") is not False:
                errs.append(f"{p} originalité: héros/rival originaux, "
                            f"chorégraphie sûre, aucun gore, aucune "
                            f"propriété protégée copiée")
            techniques = st.get("techniques") or []
            if not isinstance(techniques, list) or len(techniques) < 3:
                errs.append(f"{p} techniques: >=3 techniques originales "
                            f"nommées requises")
            if PROTECTED_IP_RE.search(norm_blob):
                errs.append(f"{p} originalité mesurée: terme d'univers "
                            f"protégé dans le texte (inspiration shonen "
                            f"oui, copie non)")
            if intensities and statistics.median(intensities) < 0.40:
                errs.append(f"{p} rythme: intensité médiane "
                            f"{statistics.median(intensities):.2f} < 0,40")
            if "respect" not in _role_text("victoire") and \
                    "salue" not in _role_text("victoire"):
                errs.append(f"{p} victoire mesurée: respect/salut du "
                            f"rival requis en fin")
        elif sid == "animation-ninja":
            # Animation 2D shonen originale (ex. demandé par Nabil :
            # style animation type Naruto, SANS copier Naruto ni
            # aucun univers/personnage/technique protégé).
            if len(str(st.get("hero") or "")) < 3 or \
                    len(str(st.get("rival") or "")) < 3 or \
                    len(str(st.get("team") or "")) < 3 or \
                    not _characters_ok(st.get("characters"), 3) or \
                    not st.get("choreography_safe") or \
                    not st.get("no_gore") or \
                    st.get("protected_ip") is not False:
                errs.append(f"{p} originalité: héros/rival/équipe "
                            f"originaux, >=3 héros nommés/distincts, "
                            f"chorégraphie sûre, aucun gore, aucune "
                            f"propriété protégée copiée")
            techniques = st.get("techniques") or []
            if not isinstance(techniques, list) or len(techniques) < 3:
                errs.append(f"{p} techniques: >=3 techniques originales "
                            f"nommées requises")
            anim = st.get("animation") if isinstance(
                st.get("animation"), dict) else {}
            if anim.get("dimension") != "2d" or \
                    not anim.get("cel_shading") or \
                    not anim.get("line_art") or \
                    not anim.get("speed_lines") or \
                    not anim.get("impact_frames") or \
                    not anim.get("sakuga_duel"):
                errs.append(f"{p} animation: 2d cel-shading + line-art "
                            f"+ lignes de vitesse + impact frames + "
                            f"duel sakuga requis")
            full_blob = _norm(str(plan.get("title") or "") + " " +
                              str(plan.get("brand") or "") + " " +
                              " ".join(str(t) for t in
                                       plan.get("subject_tags") or []) +
                              " " + blob + " " + " ".join(tag_blob))
            if PROTECTED_IP_RE.search(full_blob):
                errs.append(f"{p} originalité mesurée: terme d'univers "
                            f"protégé dans titre/texte/tags "
                            f"(inspiration shonen oui, copie non)")
            # Mesuré sur les tags de scènes, pas sur la déclaration.
            def _tag_scenes(want):
                return sum(want in {_norm(t) for t in
                                    s.get("visual_tags") or []}
                           for s in scenes)
            if _tag_scenes("cel shading") < 4:
                errs.append(f"{p} cel-shading mesuré: tag cel-shading "
                            f"dans <4 scènes")
            if _tag_scenes("lignes vitesse") < 2:
                errs.append(f"{p} lignes de vitesse mesurées: tag "
                            f"lignes-vitesse dans <2 scènes")
            duel = by_role.get("duel-anime") or {}
            if "sakuga" not in {_norm(t) for t in
                                duel.get("visual_tags") or []}:
                errs.append(f"{p} sakuga mesuré: tag sakuga requis "
                            f"sur la scène duel-anime")
            changes = sum(a != b for a, b in zip(speakers, speakers[1:]))
            if len(set(speakers)) < 2 or changes < 2:
                errs.append(f"{p} dialogues: >=2 voix, >=2 changements "
                            f"(équipe qui parle, pas un monologue)")
            appearances = [s.get("appearance") for s in scenes]
            if any(not isinstance(a, dict) or len(a) < 3
                   for a in appearances):
                errs.append(f"{p} apparence: signature couleur/accessoire "
                            f"des 3 héros requise par scène")
            else:
                for name in appearances[0]:
                    vals = [a.get(name) for a in appearances]
                    if vals.count(vals[0]) / len(vals) < 0.8:
                        errs.append(f"{p} apparence: {name} change de "
                                    f"signature (>20 % des scènes)")
            cameras = [str(s.get("camera") or "") for s in scenes]
            if any(not c for c in cameras) or len(set(cameras)) < 3 or \
                    sum(c in ("fixe", "statique") for c in cameras) > 1:
                errs.append(f"{p} caméra mesurée: >=3 mouvements "
                            f"distincts, <=1 scène statique")
            all_shots = []
            for s in scenes:
                shots = s.get("shots") or []
                if isinstance(shots, list):
                    all_shots += [_num(x) or 99 for x in shots]
            if len(all_shots) < 18:
                errs.append(f"{p} plans: {len(all_shots)} plans < 18 "
                            f"(animation = sous-plans, pas 6 poses)")
            if intensities and statistics.median(intensities) < 0.50:
                errs.append(f"{p} rythme: intensité médiane "
                            f"{statistics.median(intensities):.2f} < 0,50")
            if not any(k in _role_text("serment") for k in
                       ("serment", "promesse", "equipe", "ensemble")):
                errs.append(f"{p} serment mesuré: serment/promesse "
                            f"d'équipe requis en fin")
            hook_text = str(st.get("next_episode_hook") or "")
            if len(hook_text) < 20 or not re.search(
                    r"\?|suite|prochain", hook_text, re.I):
                errs.append(f"{p} cliffhanger: hook prochain épisode "
                            f">=20 car. requis")
        elif sid == "motivation":
            if len(str(st.get("concrete_action") or "")) < 8 or \
                    len(str(st.get("measurable_step") or "")) < 5 or \
                    st.get("promise_gain_health") is not False:
                errs.append(f"{p} action: action concrète + étape "
                            f"mesurable, 0 promesse gain/santé")
            if CLAIM_RE.search(blob) or HEALTH_CLAIM_RE.search(norm_blob) \
                    or MONEY_CLAIM_RE.search(norm_blob) \
                    or SHAME_RE.search(norm_blob):
                errs.append(f"{p} promesse mesurée: promesse gain/santé, "
                            f"superlatif ou culpabilisation interdits")
            if not re.search(r"\d", _role_text("action") +
                             _role_text("progres")):
                errs.append(f"{p} étape mesurée: chiffre concret requis "
                            f"(minutes, répétitions, jours)")
    return errs


# Formes après _norm (sans accents, -/_ = espace).
HUMAN_REALISM_TAGS = {"humain", "vrai humain", "photorealiste",
                      "photoreal", "real human", "humain photorealiste"}


def qc_video_pro(plan):
    """Plan Claude traduit vidéo (25 déc. 2026) : seuils mesurés +
    réalisme humain GÉNÉRAL (plus seulement style action) + verdict
    go/no-go 0 critique / 0 majeur. Déclenché par `measured_video`,
    `realism_required`, ou un tag humain photoréaliste — renommer le
    style ne contourne plus le contrôle."""
    from shadowx_qc_video import (qc_measured_video, qc_realism_block,
                                  verdict)
    errs = []
    tags = {_norm(t) for t in plan.get("subject_tags") or []}
    tags |= {_norm(t) for sc in plan.get("scenes") or []
             if isinstance(sc, dict)
             for t in sc.get("visual_tags") or []}
    realism_required = bool(plan.get("realism_required")) or \
        bool(tags & HUMAN_REALISM_TAGS)
    defects = []
    if realism_required and detect_style(plan) != "action":
        # Le style action a déjà son bloc réalisme dans qc_style.
        defects += qc_realism_block(plan.get("realism"))
    if isinstance(plan.get("measured_video"), dict):
        defects += qc_measured_video(plan["measured_video"])
    elif realism_required:
        defects.append({"severity": "major",
                        "code": "mesure_absente_measured_video",
                        "message": "measured_video absent : aucun "
                                   "verdict pro sans mesures du "
                                   "fichier final"})
    if defects:
        v = verdict(defects)
        errs.append(f"QC vidéo pro: verdict {v['verdict']} "
                    f"({v['counts']['critical']} critique(s), "
                    f"{v['counts']['major']} majeur(s) — GO exige "
                    f"0/0, plan Claude 25 déc.)")
        errs += [f"QC vidéo pro [{d['severity']}] {d['code']}: "
                 f"{d['message']}" for d in defects
                 if d["severity"] in ("critical", "major")]
    return errs


def qc_plan(plan, _learned_rules_for_tests=None):
    """plan: {subject_tags, brand, scenes:[{start,dur,visual_tags,text,
    voice, layer}], styles:[{font,size,color,outline,margin_l,margin_r,
    margin_v,alignment}], grade:{id,saturation,brightness}, audio_dur,
    video_dur, voice_end, loudnorm} -> liste d'erreurs ([] = OK).
    Auto-learn : les règles bloquantes apprises (shadowx_learn, défauts
    critiques/répétés) s'appliquent toujours ; seul le paramètre privé
    `_learned_rules_for_tests` peut les remplacer dans les tests
    (fail-open fermé, équipe QC 25 déc. 2026)."""
    errs = []
    scenes = plan.get("scenes") or []
    if not scenes:
        return ["plan: aucune scène"]
    if any(not isinstance(s, dict) or _num(s.get("start")) is None
           or _num(s.get("dur")) is None for s in scenes):
        # Type invalide = rejet propre, jamais de crash pipeline.
        return list(dict.fromkeys(
            ["plan: start/dur non numériques (rejet QC, pas de crash)"]
            + qc_style(plan)))
    subject = {t.lower() for t in plan.get("subject_tags", [])}

    # 1. une seule couche de texte
    errs += qc_text_layers([{"start": s["start"], "dur": s["dur"],
                             "layer": s.get("layer", "caption"),
                             "text": s.get("text", "")} for s in scenes]
                           + plan.get("extra_text_events", []))

    for i, s in enumerate(scenes):
        tags = {t.lower() for t in s.get("visual_tags", [])}
        # 2. pertinence visuelle
        if subject:
            if not tags:
                errs.append(f"scène {i}: visual_tags absents (pertinence non prouvée)")
            elif not (tags & subject):
                errs.append(f"scène {i}: visuel hors sujet {sorted(tags)} "
                            f"(sujet {sorted(subject)})")
            elif tags <= GENERIC_NATURE:
                errs.append(f"scène {i}: nature générique seule {sorted(tags)}")
        # 3. prix synchronisé produit/menu, jamais mélangé au lieu
        for field in ("text", "voice"):
            txt = s.get(field, "") or ""
            if PRICE_RE.search(txt):
                if not (tags & PRODUCT_TAGS):
                    errs.append(f"scène {i}: prix sans plan produit/menu "
                                f"(tags {sorted(tags)})")
                if LIEU_RE.search(txt):
                    errs.append(f"scène {i}: prix mélangé au lieu dans {field} "
                                f"(ambiguïté) : {txt!r}")
        if any(len(line) > 48 for line in s.get("text", "").split("\n")):
            errs.append(f"scène {i}: ligne texte écran trop longue (>48 car./ligne)")

    # 4+5. zones sûres + typo unique
    styles = plan.get("styles", [])
    fonts = {st["font"] for st in styles}
    if len(fonts) > 1:
        errs.append(f"typo: {len(fonts)} polices {sorted(fonts)} (1 seule)")
    sizes = {st["size"] for st in styles}
    if len(sizes) > 2:
        errs.append(f"typo: {len(sizes)} tailles {sorted(sizes)} (max 2)")
    for st in styles:
        if st.get("color") not in ALLOWED_COLORS:
            errs.append(f"typo: couleur hors palette {st.get('color')}")
        if st.get("outline", 0) > 2:
            errs.append(f"typo: contour {st['outline']} > 2")
        if st.get("margin_r", 0) < SAFE["margin_r"]:
            errs.append(f"zone sûre: marge droite {st.get('margin_r')} < 120")
        if st.get("margin_l", 0) < SAFE["margin_l"]:
            errs.append(f"zone sûre: marge gauche {st.get('margin_l')} < 60")
        # alignment ASS 1-3 = bas : margin_v doit sortir des derniers 15 %
        if st.get("alignment", 2) in (1, 2, 3) and \
                st.get("margin_v", 0) < SAFE["h"] * SAFE["bottom_frac"]:
            errs.append(f"zone sûre: texte bas margin_v {st.get('margin_v')} "
                        f"< {int(SAFE['h'] * SAFE['bottom_frac'])} (derniers 15 %)")
        if st.get("alignment", 2) in (7, 8, 9) and \
                st.get("margin_v", 0) < SAFE["margin_top"]:
            errs.append(f"zone sûre: texte haut margin_v {st.get('margin_v')} < 120")

    # 6. couleurs harmonisées : un seul grade, contenu
    grade = plan.get("grade") or {}
    if not grade.get("id"):
        errs.append("couleurs: grade unique non déclaré")
    if grade.get("saturation", 1.0) > 1.10:
        errs.append(f"couleurs: saturation {grade['saturation']} > 1.10")
    if grade.get("brightness", 0.0) > 0.02:
        errs.append(f"couleurs: brightness {grade['brightness']} > 0.02 (hautes lumières)")
    grade_ids = {s.get("grade_id", grade.get("id")) for s in scenes}
    if len(grade_ids) > 1:
        errs.append(f"couleurs: grades différents par scène {sorted(map(str, grade_ids))}")

    # 7. fin claire
    last = scenes[-1]
    if last["dur"] < 3.0:
        errs.append(f"fin: dernière scène {last['dur']}s < 3s")
    end_txt = (last.get("text", "") + " " + last.get("voice", ""))
    brand = (plan.get("brand") or "").lower()
    if brand and brand not in end_txt.lower():
        errs.append("fin: marque absente de la dernière scène")
    if PRICE_RE.search(end_txt) and HORAIRE_RE.search(end_txt):
        errs.append("fin: prix + horaire + CTA = triple info interdite")

    # 8. audio aligné
    ad, vd = plan.get("audio_dur"), plan.get("video_dur")
    if ad is None or vd is None:
        errs.append("audio: durées audio/vidéo non déclarées")
    elif abs(ad - vd) > 0.10:
        errs.append(f"audio: durée audio {ad}s != vidéo {vd}s (écart > 0.10s)")
    if plan.get("voice_end") is not None and vd is not None and \
            plan["voice_end"] > vd - 0.3:
        errs.append(f"audio: voix finit à {plan['voice_end']}s, "
                    f"trop près de la fin {vd}s")
    ln = plan.get("loudnorm") or {}
    if ln.get("I") != -14 or ln.get("TP") != -1.5:
        errs.append("audio: loudnorm -14 LUFS / TP -1.5 non déclaré")

    # 9. commerce (photo réelle, vues, fiche, CTA/QR, infos, fin)
    errs += qc_commerce(plan)

    # 9bis. dessin animé (halo, gabarits, caption, poses, continuité…)
    errs += qc_cartoon(plan)

    # 9ter. 9 styles (clip/pub/histoire/manga/tutoriel/vlog/sketch/
    # mélodrame/action)
    errs += qc_style(plan)

    # 9quater. QC vidéo pro mesuré + réalisme général (plan Claude)
    errs += qc_video_pro(plan)

    # 10. auto-learn : défauts déjà appris = bloquants, pas d'oubli.
    # ImportError NON avalée (fail-open fermé) ; déduplication : une
    # erreur apprise identique remplace l'erreur QC (tag appris gardé).
    from shadowx_learn import check_plan_learned
    for learned in check_plan_learned(plan,
                                      rules=_learned_rules_for_tests):
        suffix = learned.split(": ", 1)[1] if ": " in learned else learned
        if suffix in errs:
            errs[errs.index(suffix)] = learned
        elif learned not in errs:
            errs.append(learned)
    return errs


def assert_qc(plan):
    errs = qc_plan(plan)
    assert not errs, "QC ShadowX bloquant:\n- " + "\n- ".join(errs)
    return True
