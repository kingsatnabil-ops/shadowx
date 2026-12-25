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


def qc_plan(plan, learned_rules=None):
    """plan: {subject_tags, brand, scenes:[{start,dur,visual_tags,text,
    voice, layer}], styles:[{font,size,color,outline,margin_l,margin_r,
    margin_v,alignment}], grade:{id,saturation,brightness}, audio_dur,
    video_dur, voice_end, loudnorm} -> liste d'erreurs ([] = OK).
    Auto-learn : les règles bloquantes apprises (shadowx_learn, défauts
    critiques/répétés) s'appliquent par défaut ; `learned_rules=[]`
    les désactive explicitement, une liste les remplace (tests)."""
    errs = []
    scenes = plan.get("scenes") or []
    if not scenes:
        return ["plan: aucune scène"]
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

    # 10. auto-learn : défauts déjà appris = bloquants, pas d'oubli
    try:
        from shadowx_learn import check_plan_learned
        errs += check_plan_learned(plan, rules=learned_rules)
    except ImportError:
        pass
    return errs


def assert_qc(plan):
    errs = qc_plan(plan)
    assert not errs, "QC ShadowX bloquant:\n- " + "\n- ".join(errs)
    return True
