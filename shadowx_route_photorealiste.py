#!/usr/bin/env python3
"""ShadowX — routeur photoréaliste honnête multi-fournisseurs gratuits.

Problème (28 déc. 2026) : une vidéo nature photoréaliste demandée via
Claude/ShadowX est impossible en autonome immédiat sur CPU sans GPU.
Ce module ne fabrique pas de clip et ne promet rien : il classe les
routes gratuites réellement disponibles, avec pour chacune coût (0 €),
délai estimé honnête, qualité attendue, bloqueur exact et commande
suivante. Aucune route n'est étiquetée « clip natif photoréaliste »
si elle ne l'est pas.

Routes classées :
  1. cache L0 (clip réel) / L1 (recomposition) si hit vérifié ;
  2. image locale DreamShaper LCM animée (parallaxe/caméra) —
     étiquetée « image animée », jamais clip natif ;
  3. Kaggle Wan2.2 en batch (package prêt, quota, prompt corrigé
     anti-visage-faux) — bloqué sans jeton Kaggle déposé par Nabil ;
  4. Gemini/Flow : brief prêt à coller + ingest QC au retour —
     bloqué tant que le quota vidéo n'est pas revenu ;
  5. pictural local immédiat (moteur v7) — disponible tout de suite,
     explicitement non photoréaliste.

Aucun achat, aucun navigateur, aucun déploiement, aucun secret lu :
l'existence du jeton Kaggle est testée par présence/taille du fichier
seulement, jamais par lecture du contenu.

Usage :
  python3 shadowx_route_photorealiste.py plan "tortue sous-marine" --duration 10
  python3 shadowx_route_photorealiste.py plan "…" --duration 10 --format 9:16 --json
  python3 shadowx_route_photorealiste.py brief "…" --duration 10 --out exports/route-photorealiste
"""
import argparse
import json
import re
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent
INDEX = ROOT / "data" / "index.json"
IMAGE_TOOL = ROOT / "tools" / "image-locale" / "sd-cli"
KAGGLE_TOKEN_PATHS = (Path.home() / ".kaggle" / "access_token",
                      Path.home() / ".kaggle" / "kaggle.json")

FORMATS = {
    "16:9": {"width": 1280, "height": 720, "image_local": "640x384",
             "kaggle": "832x480", "gemini": "16:9"},
    "9:16": {"width": 720, "height": 1280, "image_local": "384x640",
             "kaggle": "480x832", "gemini": "9:16"},
    "1:1": {"width": 960, "height": 960, "image_local": "512x512",
            "kaggle": "640x640", "gemini": "1:1"},
}

# Faits mesurés (contexte 28 déc. 2026) — base des délais honnêtes.
FAITS = {
    "image_locale_min_par_image": 9,       # DreamShaper LCM 640x384 CPU
    "kaggle_wan_2s_480p_gpu": "2 min 44 s de GPU pour 2 s en 480p "
                              "(prouvé par Instinct, visage faux)",
    "kaggle_quota_semaine_h": 30,
    "gemini_quota": "quota vidéo Gemini Pro atteint jusqu'à 23:00 "
                    "le 28 déc. 2026 (à revérifier dans le compte)",
}

NEGATIVE_BASE = ("cartoon, painting, illustration, CGI render, plastic skin, "
                 "deformed anatomy, extra limbs, distorted face, blurry, "
                 "low quality, watermark, logo, text, subtitles, "
                 "oversaturated, artificial look")
NEGATIVE_HUMAN = ("wrong face, face morphing, identity change, deformed "
                  "hands, extra fingers, uncanny eyes, mismatched age, "
                  "mismatched ethnicity, changing clothes")
NEGATIVE_NO_HUMAN = ("people, person, human, diver, standing man, "
                     "standing woman, hands, feet")

# Traduction FR->EN des sujets nature fréquents (prompt fournisseur en EN).
SUJETS = [
    (("sous-marin", "sous marin", "underwater", "océan", "ocean", "mer",
      "récif", "recif", "corail", "coraux"),
     "underwater"),
    (("tortue", "turtle"), "sea turtle"),
    (("poisson", "poissons", "fish"), "school of tropical fish"),
    (("coraux", "corail", "coral"), "colorful coral reef"),
    (("plage", "beach"), "beach"),
    (("forêt", "foret", "forest"), "forest"),
    (("montagne", "mountain"), "mountain"),
    (("désert", "desert"), "desert"),
    (("neige", "snow", "ski"), "snow"),
    (("ville", "city", "rue"), "city street"),
    (("voiture", "car"), "car"),
    (("chat", "cat"), "cat"),
    (("chien", "dog"), "dog"),
    (("cheval", "horse"), "horse"),
    (("oiseau", "bird"), "bird"),
]
HUMAN_WORDS = ("homme", "femme", "personne", "pilote", "conducteur",
               "conductrice", "plongeur", "plongeuse", "nageur", "enfant",
               "man", "woman", "person", "driver", "diver", "people")
# Une description humaine anti-visage-faux exige âge + origine/teint +
# vêtements explicites ; sinon le prompt corrigé porte des champs à
# remplir et la route Kaggle/Gemini est marquée incomplète (on
# n'invente ni ethnie ni âge à la place de Nabil).
AGE_RE = re.compile(r"\b\d{1,2}\s*(ans|years? old|yo)\b|adulte|adult|"
                    r"jeune|young|âgé|elderly|senior", re.I)
ORIGIN_WORDS = ("marocain", "moroccan", "maghrébin", "arabe", "arab",
                "africain", "african", "européen", "european", "asiatique",
                "asian", "peau foncée", "dark skin", "peau claire",
                "light skin", "peau mate", "olive skin", "brun", "blond")
CLOTHES_WORDS = ("veste", "manteau", "robe", "costume", "t-shirt", "chemise",
                 "pantalon", "combinaison", "wetsuit", "jacket", "dress",
                 "suit", "shirt", "takchita", "djellaba", "hijab", "casquette")


def _norm(text):
    text = unicodedata.normalize("NFKD", (text or "").lower())
    return "".join(c for c in text if not unicodedata.combining(c))


def detect(prompt):
    """Sujets, présence humaine et complétude de la description humaine."""
    low = " " + _norm(prompt) + " "
    subjects = []
    for words, en in SUJETS:
        if any(_norm(w) in low for w in words) and en not in subjects:
            subjects.append(en)
    human = any(re.search(r"\b" + re.escape(_norm(w)) + r"\b", low)
                for w in HUMAN_WORDS)
    desc = {
        "age": bool(AGE_RE.search(prompt or "")),
        "origine_ou_teint": any(_norm(w) in low for w in ORIGIN_WORDS),
        "vetements": any(_norm(w) in low for w in CLOTHES_WORDS),
    }
    return {"subjects_en": subjects, "human": human,
            "human_description": desc,
            "human_description_complete": all(desc.values()) if human else None}


def build_prompt_en(prompt, duration=10, fmt="16:9"):
    """Prompt photoréaliste EN + négatif, corrigé anti-visage-faux."""
    det = detect(prompt)
    subjects = det["subjects_en"]
    if "underwater" in subjects:
        scene = ("photorealistic underwater nature documentary footage, "
                 "crystal clear turquoise ocean water, sun rays through "
                 "the surface, slow smooth camera drift")
        details = []
        if "sea turtle" in subjects:
            details.append("one green sea turtle swimming gracefully "
                           "in the foreground, detailed shell texture")
        if "school of tropical fish" in subjects:
            details.append("a school of small colorful tropical fish "
                           "swimming around")
        if "colorful coral reef" in subjects:
            details.append("a vibrant coral reef with orange, pink and "
                           "purple corals on the seabed")
        if not details:
            details.append("marine life and coral reef on the seabed")
        body = scene + ", " + ", ".join(details)
    elif subjects:
        body = ("photorealistic documentary footage of "
                + ", ".join(subjects)
                + ", natural light, slow smooth camera movement, "
                  "realistic textures and colors")
    else:
        body = ("photorealistic documentary footage: " + (prompt or "").strip()
                + ", natural light, slow smooth camera movement, "
                  "realistic textures and colors")
    if det["human"]:
        if det["human_description_complete"]:
            body += (", the person exactly as described in the request "
                     "(age, ethnicity and clothing unchanged in every frame)")
        else:
            body += (", one person clearly described before generation: "
                     "[AGE to fill], [ETHNICITY / SKIN TONE to fill], "
                     "[CLOTHING to fill] — same face, same clothes in "
                     "every frame")
        negative = NEGATIVE_BASE + ", " + NEGATIVE_HUMAN
    else:
        body += ", no people at all"
        negative = NEGATIVE_BASE + ", " + NEGATIVE_NO_HUMAN
    body += (f", {duration} seconds, {fmt} aspect ratio, "
             "shot on a professional cinema camera, 24 fps")
    return {"prompt_en": body, "negative_prompt": negative, "detection": det}


def qc_checklist(prompt):
    """Contrôles frame par frame au retour (ingest), bloquants."""
    det = detect(prompt)
    checks = []
    if "underwater" in det["subjects_en"]:
        if "sea turtle" in det["subjects_en"]:
            checks.append("tortue présente et reconnaissable sur au "
                          "moins 80 % des frames échantillonnées")
        if "school of tropical fish" in det["subjects_en"]:
            checks.append("poissons présents, nage cohérente, aucun "
                          "poisson figé ou déformé")
        if "colorful coral reef" in det["subjects_en"]:
            checks.append("coraux présents au sol, couleurs naturelles, "
                          "pas de masse orange floue")
        checks.append("aucun humain, aucun plongeur, surtout pas un "
                      "humain debout sous l'eau")
        checks.append("eau et lumière sous-marines crédibles (pas de "
                      "ciel, pas de surface terrestre)")
    else:
        for s in det["subjects_en"] or ["sujet demandé"]:
            checks.append(f"sujet présent et reconnaissable : {s}")
    if det["human"]:
        checks.append("même visage sur toutes les frames (âge, ethnie, "
                      "vêtements conformes à la description explicite)")
        checks.append("mains et anatomie correctes, aucun doigt en trop")
        checks.append("logique pro : pilote si véhicule en mouvement, "
                      "ceinture, regard cohérent")
    checks += [
        "aucun logo, aucun texte, aucun filigrane, aucun sous-titre incrusté",
        "pas de frame noire/plate, pas de doublon du cache (pHash)",
        "durée, résolution et orientation conformes à la demande (ffprobe)",
        "verdict humain final avant toute entrée cache (quarantaine QC)",
    ]
    return checks


def cache_lookup(prompt, fmt="16:9", index_path=INDEX):
    """Hit cache honnête : L0 = clip réel, L1 = variante recomposable.

    Un template « prompt prêt à générer » ou « méthode » n'est PAS un
    hit : rien de servable. Seuil : au moins 2 mots-clés du prompt
    présents dans keywords/tags/titre, ou le sujet principal exact.
    """
    try:
        data = json.loads(Path(index_path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    stop = {"une", "des", "avec", "dans", "pour", "sur", "video", "vidéo",
            "photorealiste", "photoréaliste", "nature", "clip", "the", "and"}
    words = {w for w in re.findall(r"[a-zà-ÿ]{3,}", _norm(prompt))
             if w not in stop}
    if not words:
        return None
    best = None
    for t in data.get("templates", []):
        hay = _norm(" ".join(str(t.get(k, "")) for k in
                             ("title_fr", "prompt_fr", "category"))
                    + " " + " ".join(t.get("keywords") or [])
                    + " " + " ".join(t.get("tags") or []))
        score = sum(1 for w in words if w in hay)
        if score >= 2 and (best is None or score > best["score"]):
            best = {"template_id": t.get("id"), "title_fr": t.get("title_fr"),
                    "status": t.get("status"), "format": t.get("format"),
                    "score": score}
    if not best:
        return None
    if best["status"] in ("mp4_reel_extrait_exemple",
                          "mp4_reel_exemple_personnalise"):
        best["level"] = "L0"
    elif best["status"] == "variant_cache":
        return None  # variante sans QC/droits attestés : pas servable
    else:
        return None  # prompt/méthode seulement : rien de servable
    return best


def etat_fournisseurs():
    """État réel, sans lire aucun secret (existence/taille seulement)."""
    token = any(p.is_file() and p.stat().st_size > 0
                for p in KAGGLE_TOKEN_PATHS)
    return {
        "image_locale_installee": IMAGE_TOOL.is_file(),
        "jeton_kaggle_present": token,
        "gemini_quota": FAITS["gemini_quota"],
    }


def plan(prompt, duration=10, fmt="16:9", cache_hit="auto", etat=None):
    """Plan exécutable classé des 5 routes gratuites."""
    if fmt not in FORMATS:
        raise ValueError(f"format inconnu {fmt!r} (choix : "
                         + ", ".join(FORMATS) + ")")
    if not (1 <= int(duration) <= 65):
        raise ValueError("durée hors bornes 1–65 s")
    duration = int(duration)
    etat = etat if etat is not None else etat_fournisseurs()
    hit = cache_lookup(prompt, fmt) if cache_hit == "auto" else cache_hit
    built = build_prompt_en(prompt, duration, fmt)
    det = built["detection"]
    human_incomplet = det["human"] and not det["human_description_complete"]
    segments = max(1, round(duration / 5))  # Wan TI2V ~5 s/segment muet
    gpu_min = round(segments * 5 / 2 * 2.73)  # 2 s = 2 min 44 s GPU mesurés

    routes = []
    routes.append({
        "rank": 1, "id": "cache",
        "label": "Cache " + (hit["level"] if hit else "L0/L1"),
        "status": "available" if hit else "no_hit",
        "cost_eur": 0,
        "delay": "immédiat (secondes)" if hit else "—",
        "quality": ("clip réel déjà en cache" if hit and hit["level"] == "L0"
                    else "recomposition d'une variante cache (L1)"
                    if hit else "—"),
        "blocker": None if hit else
                   "aucun hit servable dans le cache pour ce prompt "
                   "(les templates prompt/méthode ne sont pas des clips)",
        "next_command": (f"servir le template {hit['template_id']} "
                         f"({hit['title_fr']})" if hit else
                         "passer à la route 2, 3 ou 4"),
        "hit": hit,
    })
    routes.append({
        "rank": 2, "id": "image_locale_animee",
        "label": "Image locale DreamShaper LCM animée (parallaxe/caméra)",
        "status": "available" if etat["image_locale_installee"] else "blocked",
        "cost_eur": 0,
        "delay": f"~{FAITS['image_locale_min_par_image']} min par image "
                 f"{FORMATS[fmt]['image_local']} sur CPU + animation "
                 "quelques minutes",
        "quality": "image stylisée animée, PAS un clip natif "
                   "photoréaliste ; mouvement = caméra seulement, "
                   "les sujets ne nagent/bougent pas d'eux-mêmes",
        "blocker": None if etat["image_locale_installee"] else
                   "outil image locale absent (tools/image-locale/sd-cli)",
        "next_command": "python3 shadowx_image_voix_locale.py image "
                        f"\"{built['prompt_en']}\" --out /tmp/route.png",
        "honest_label": "image animée locale",
    })
    kaggle_blocker = None
    if not etat["jeton_kaggle_present"]:
        kaggle_blocker = ("jeton Kaggle absent : Nabil doit déposer le "
                          "jeton du compte nabilkingsat via la voie "
                          "sécurisée dans ~/.kaggle/access_token "
                          "(jamais en chat) — seul geste restant")
    if human_incomplet:
        kaggle_blocker = ((kaggle_blocker + " ; ") if kaggle_blocker else "") + \
            ("description humaine incomplète (âge/ethnie/vêtements "
             "explicites exigés, sinon visage faux comme le test Instinct)")
    routes.append({
        "rank": 3, "id": "kaggle_wan",
        "label": "Kaggle Wan2.2 TI2V-5B en batch (GPU gratuit)",
        "status": "blocked" if kaggle_blocker else "available",
        "cost_eur": 0,
        "delay": f"batch : ~{gpu_min} min de GPU estimées pour "
                 f"{segments} segment(s) de ~5 s en "
                 f"{FORMATS[fmt]['kaggle']} (base mesurée : "
                 f"{FAITS['kaggle_wan_2s_480p_gpu']}) + file d'attente "
                 f"Kaggle ; quota gratuit {FAITS['kaggle_quota_semaine_h']} "
                 "h/semaine, premier run = validation 1 clip",
        "quality": "photoréaliste 480p possible, muet, segments ~5 s "
                   "à assembler ; visage faux si la description "
                   "humaine n'est pas explicite",
        "blocker": kaggle_blocker,
        "next_command": "python3 shadowx_generation_worker.py doctor && "
                        "python3 shadowx_generation_worker.py validate && "
                        "python3 shadowx_generation_worker.py push --go",
        "prompt_en": built["prompt_en"],
        "negative_prompt": built["negative_prompt"],
    })
    routes.append({
        "rank": 4, "id": "gemini_flow",
        "label": "Gemini/Flow (brief prêt à coller + ingest QC au retour)",
        "status": "blocked_quota",
        "cost_eur": 0,
        "delay": "dès le retour du quota : génération ~1–3 min/clip "
                 "dans Gemini/Flow, puis ingest QC local",
        "quality": "meilleur photoréalisme gratuit disponible "
                   "(720p, mouvement natif des sujets)",
        "blocker": FAITS["gemini_quota"] + " ; génération par Nabil "
                   "dans son compte, ShadowX ne peut pas la lancer "
                   "en autonome",
        "next_command": "coller le brief (prompt_en + négatif) dans "
                        "Gemini/Flow, télécharger le MP4, puis ingest "
                        "QC ShadowX (quarantaine, checklist frames)",
        "prompt_en": built["prompt_en"],
        "negative_prompt": built["negative_prompt"],
    })
    routes.append({
        "rank": 5, "id": "pictural_local",
        "label": "Pictural local immédiat (moteur v7 cinéma pictural)",
        "status": "available",
        "cost_eur": 0,
        "delay": "immédiat (secondes à quelques minutes, CPU local)",
        "quality": "pictural/stylisé assumé, explicitement NON "
                   "photoréaliste ; utile en attendant une route 3/4",
        "blocker": None,
        "next_command": "python3 shadowx_new_video.py \""
                        + (prompt or "").strip() + "\" (ou outil MCP "
                        "shadowx_new_video)",
        "honest_label": "pictural local, pas photoréaliste",
    })

    recommandation = next(
        (r["id"] for r in routes if r["status"] == "available"
         and r["id"] in ("cache", "kaggle_wan")), None)
    if recommandation is None:
        recommandation = ("image_locale_animee ou pictural_local tout de "
                          "suite, et débloquer kaggle_wan (jeton) ou "
                          "attendre le quota gemini_flow pour du vrai "
                          "photoréaliste")
    return {
        "prompt": prompt, "duration_s": duration, "format": fmt,
        "resolution_cible": f"{FORMATS[fmt]['width']}x{FORMATS[fmt]['height']}",
        "prompt_en": built["prompt_en"],
        "negative_prompt": built["negative_prompt"],
        "detection": det,
        "qc_checklist": qc_checklist(prompt),
        "etat_fournisseurs": etat,
        "routes": routes,
        "recommandation": recommandation,
        "verite": "Aucune route ne donne un clip photoréaliste natif "
                  "en autonome immédiat sur CPU sans GPU : les routes "
                  "2 et 5 sont des substituts étiquetés, les routes "
                  "3 et 4 sont le vrai photoréaliste gratuit mais "
                  "bloquées par jeton/quota.",
    }


def brief_markdown(p):
    lines = [
        "# Brief route photoréaliste ShadowX", "",
        f"- Demande : {p['prompt']}",
        f"- Durée : {p['duration_s']} s — format {p['format']} "
        f"({p['resolution_cible']})",
        f"- Vérité : {p['verite']}", "",
        "## Prompt EN photoréaliste (à coller Gemini/Flow ou Kaggle)", "",
        "```", p["prompt_en"], "```", "",
        "## Prompt négatif", "", "```", p["negative_prompt"], "```", "",
        "## QC frames au retour (bloquant, quarantaine)", "",
    ]
    lines += [f"- [ ] {c}" for c in p["qc_checklist"]]
    lines += ["", "## Routes classées (toutes 0 €)", ""]
    for r in p["routes"]:
        lines += [
            f"### {r['rank']}. {r['label']} — {r['status']}",
            f"- Délai honnête : {r['delay']}",
            f"- Qualité attendue : {r['quality']}",
            f"- Bloqueur exact : {r['blocker'] or 'aucun'}",
            f"- Commande suivante : `{r['next_command']}`", "",
        ]
    lines += [f"**Recommandation : {p['recommandation']}**", ""]
    return "\n".join(lines)


def write_brief(p, out_dir):
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    slug = "brief-sous-marin" if "underwater" in \
        p["detection"]["subjects_en"] else "brief-route-photorealiste"
    json_path = out / f"{slug}.json"
    md_path = out / f"{slug}.md"
    json_path.write_text(json.dumps(p, ensure_ascii=False, indent=2),
                         encoding="utf-8")
    md_path.write_text(brief_markdown(p), encoding="utf-8")
    return json_path, md_path


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("plan", "brief"):
        sp = sub.add_parser(name)
        sp.add_argument("prompt")
        sp.add_argument("--duration", type=int, default=10)
        sp.add_argument("--format", default="16:9", choices=list(FORMATS))
        sp.add_argument("--json", action="store_true")
        if name == "brief":
            sp.add_argument("--out", default=str(
                ROOT / "exports" / "route-photorealiste"))
    args = ap.parse_args(argv)
    p = plan(args.prompt, args.duration, args.format)
    if args.cmd == "brief":
        j, m = write_brief(p, args.out)
        print(f"brief écrit : {j}\nbrief écrit : {m}")
    if args.json:
        print(json.dumps(p, ensure_ascii=False, indent=2))
    else:
        print(brief_markdown(p))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
