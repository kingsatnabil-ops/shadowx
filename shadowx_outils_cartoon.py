#!/usr/bin/env python3
"""ShadowX — 16 outils cartoon 2D/2.5D ajoutés le 28 déc. 2026.

Source : Reel Facebook « 2D & 2.5D Cartoon Tools » (Mohsin Muntazir),
vérifié dépôt par dépôt via l'API GitHub le 28 déc. 2026 (existence,
étoiles, licence SPDX, dernier push). Aucun code tiers n'est copié ni
exécuté ici : catalogue de référence + routage honnête. Avant tout
usage réel d'un outil : relire sa licence (inconnu/personnalisée =
bloqué pour copie commerciale, règle ShadowX), auditer le code,
tester en isolé, QC avant cache. Rien n'est publié ni payé.
"""
import json
import sys

# categorie: cartoons (skills agents) | 2d | 2.5d | physics-loop
# droits: libre (MIT/Apache) | copyleft (LGPL) | a-verifier (licence
# absente/personnalisée côté GitHub : GSAP, Zdog, Konva, Remotion,
# free_stick_man — Remotion est payant pour les entreprises).
OUTILS = [
    # --- Cartoons : skills agents stickman ---
    dict(nom="Stickman Director", repo="doorlessai/stickman-video-director",
         categorie="cartoons", licence="MIT", droits="libre",
         etoiles=15178, maj="2026-12-28", lang="Python",
         usage="skill agent : script -> vidéo stickman animée",
         shadowx="référence storyboard stickman ; comparer au moteur "
                 "local shadowx_new_video avant adoption"),
    dict(nom="Explainer Video", repo="i-amraj/free_stick_man_video_skill",
         categorie="cartoons", licence="inconnue", droits="a-verifier",
         etoiles=81, maj="2026-11-10", lang="HTML",
         usage="skill stickman 2D, rig cinématique inverse, props SVG",
         shadowx="idées de rig/props seulement ; licence inconnue = "
                 "aucune copie"),
    dict(nom="Animation Styles", repo="atharv01h/Stickman-Studio",
         categorie="cartoons", licence="MIT", droits="libre",
         etoiles=121, maj="2026-12-22", lang="Python",
         usage="studio hors ligne reels/Shorts stickman explicatifs",
         shadowx="styles d'animation à étudier pour les Shorts"),
    dict(nom="Character Skills", repo="krishnagoswami52/stickman-skill",
         categorie="cartoons", licence="MIT", droits="libre",
         etoiles=208, maj="2026-11-10", lang="Python",
         usage="skill Claude : histoires stickman cinématographiques MP4",
         shadowx="personnages stickman ; voix intégrée à vérifier "
                 "(jamais TTS/clone sur bouche visible, règle ShadowX)"),
    # --- 2D : bibliothèques d'animation web ---
    dict(nom="anime.js", repo="juliangarnier/anime",
         categorie="2d", licence="MIT", droits="libre",
         etoiles=76645, maj="2026-12-16", lang="JavaScript",
         usage="moteur d'animation JS (DOM/SVG/canvas)",
         shadowx="easing/timelines pour scènes code ; rendu vidéo = "
                 "capture frames puis ffmpeg"),
    dict(nom="Two.js", repo="jonobr1/two.js",
         categorie="2d", licence="MIT", droits="libre",
         etoiles=9234, maj="2026-12-27", lang="JavaScript",
         usage="API dessin 2D web (SVG/canvas/WebGL)",
         shadowx="dessin vectoriel de scènes cartoon en code"),
    dict(nom="Konva", repo="konvajs/konva",
         categorie="2d", licence="a-verifier", droits="a-verifier",
         etoiles=15575, maj="2026-12-25", lang="TypeScript",
         usage="canvas HTML5 interactif, éditeurs de design",
         shadowx="éditeur de scène/personnage ; licence à relire "
                 "avant usage"),
    dict(nom="GSAP", repo="greensock/GSAP",
         categorie="2d", licence="personnalisee", droits="a-verifier",
         etoiles=33259, maj="2026-11-04", lang="JavaScript",
         usage="animation JS haute performance, timelines pro",
         shadowx="référence easing/timeline ; licence GreenSock "
                 "spéciale, vérifier usage commercial"),
    # --- 2.5D ---
    dict(nom="Zdog", repo="metafizzy/zdog",
         categorie="2.5d", licence="a-verifier", droits="a-verifier",
         etoiles=10805, maj="2023-07-18", lang="JavaScript",
         usage="moteur pseudo-3D plat et rond (canvas/SVG)",
         shadowx="objets 2.5D mignons ; projet dormant depuis 2023, "
                 "licence à relire"),
    dict(nom="Three.js", repo="mrdoob/three.js",
         categorie="2.5d", licence="MIT", droits="libre",
         etoiles=123206, maj="2026-12-28", lang="JavaScript",
         usage="bibliothèque 3D web complète (WebGL)",
         shadowx="vraie 3D navigateur si GPU dispo ; classé 2.5D "
                 "par le Reel, c'est de la 3D"),
    dict(nom="Lottie", repo="airbnb/lottie-web",
         categorie="2.5d", licence="MIT", droits="libre",
         etoiles=33517, maj="2025-09-01", lang="JavaScript",
         usage="lecture d'animations After Effects (JSON) partout",
         shadowx="icônes/animations vectorielles légères ; assets "
                 "Lottie tiers = droits par asset"),
    dict(nom="Motion Canvas", repo="motion-canvas/motion-canvas",
         categorie="2.5d", licence="MIT", droits="libre",
         etoiles=21777, maj="2026-07-02", lang="TypeScript",
         usage="vidéos explicatives animées en code TS",
         shadowx="explainer/motion design code, proche Remotion"),
    # --- Physics & Loop ---
    dict(nom="Matter.js", repo="liabru/matter-js",
         categorie="physics-loop", licence="MIT", droits="libre",
         etoiles=18878, maj="2026-09-30", lang="JavaScript",
         usage="physique 2D corps rigides (gravité, collisions)",
         shadowx="gags physiques cartoon : chutes, rebonds, piles"),
    dict(nom="p5.js", repo="processing/p5.js",
         categorie="physics-loop", licence="LGPL-2.1", droits="copyleft",
         etoiles=24644, maj="2026-12-28", lang="JavaScript",
         usage="creative coding, dessin/génératif interactif",
         shadowx="prototypes visuels rapides ; LGPL = obligations "
                 "si redistribution du code"),
    dict(nom="Remotion", repo="remotion-dev/remotion",
         categorie="physics-loop", licence="personnalisee",
         droits="a-verifier", etoiles=82092, maj="2026-12-28",
         lang="TypeScript",
         usage="vidéos programmatiques React, rendu MP4",
         shadowx="montage code React ; licence payante entreprises, "
                 "vérifier avant tout usage commercial"),
    dict(nom="HyperFrames", repo="heygen-com/hyperframes",
         categorie="physics-loop", licence="Apache-2.0", droits="libre",
         etoiles=115569, maj="2026-12-28", lang="TypeScript",
         usage="éditeur vidéo IA open source (Claude/Codex)",
         shadowx="montage assisté agent ; vérifier ce qui tourne "
                 "en local vs cloud HeyGen avant usage"),
]

CATEGORIES = ("cartoons", "2d", "2.5d", "physics-loop")


def catalogue(categorie=None):
    return [o for o in OUTILS
            if categorie is None or o["categorie"] == categorie]


def resume():
    return {
        "outils": len(OUTILS),
        "par_categorie": {c: len(catalogue(c)) for c in CATEGORIES},
        "droits": {d: sum(1 for o in OUTILS if o["droits"] == d)
                   for d in ("libre", "copyleft", "a-verifier")},
        "etoiles_total": sum(o["etoiles"] for o in OUTILS),
        "verifie": "2026-12-28 via API GitHub",
        "code_copie": False, "paid": False, "published": False,
    }


def recommander(besoin):
    """Routage honnête besoin -> outils, droits d'abord."""
    b = (besoin or "").lower()
    regles = [
        (("stickman", "bonhomme", "explainer", "explicatif"),
         ["Stickman Director", "Animation Styles", "Character Skills"]),
        (("physique", "gravité", "gravite", "rebond", "chute"),
         ["Matter.js"]),
        (("3d", "trois dimensions"), ["Three.js", "Zdog"]),
        (("react", "montage code", "programmatique"),
         ["Remotion", "Motion Canvas", "HyperFrames"]),
        (("icône", "icone", "lottie", "after effects"), ["Lottie"]),
        (("easing", "timeline", "animation web"),
         ["anime.js", "GSAP", "Two.js"]),
        (("éditeur", "editeur", "canvas interactif"), ["Konva"]),
        (("génératif", "generatif", "prototype visuel"), ["p5.js"]),
    ]
    noms = []
    for mots, choix in regles:
        if any(m in b for m in mots):
            noms += [n for n in choix if n not in noms]
    if not noms:
        noms = ["Stickman Director", "anime.js", "Matter.js",
                "Motion Canvas"]
    par_nom = {o["nom"]: o for o in OUTILS}
    return [{"nom": n, "repo": par_nom[n]["repo"],
             "droits": par_nom[n]["droits"],
             "note": ("licence à vérifier avant usage"
                      if par_nom[n]["droits"] != "libre"
                      else "licence libre, audit code quand même")}
            for n in noms]


def doctor():
    r = resume()
    ok = (r["outils"] == 16 and all(
        len(catalogue(c)) == 4 for c in CATEGORIES))
    return {"ok": ok, **r}


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "list"
    if cmd == "list":
        cat = sys.argv[2] if len(sys.argv) > 2 else None
        for o in catalogue(cat):
            print(f"[{o['categorie']}] {o['nom']} — {o['repo']} "
                  f"({o['licence']}, {o['etoiles']}★) : {o['usage']}")
    elif cmd == "plan":
        print(json.dumps(recommander(" ".join(sys.argv[2:])),
                         ensure_ascii=False, indent=2))
    else:
        print(json.dumps(doctor(), ensure_ascii=False, indent=2))
