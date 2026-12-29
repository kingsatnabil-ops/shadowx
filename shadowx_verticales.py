#!/usr/bin/env python3
"""ShadowX — verticales ajoutées 2026-12-27 (ordre Nabil « ajoute tout ça »).

13 verticales : séries, traduction, Hivernia, musique, enfants, avatar,
films, jeux, éducation, actu, immobilier, voitures, restaurants.

Chaque verticale = modèle de production réutilisant le cache d'abord :
plan de scènes, actifs cache requis, manques -> jobs L3 gratuits,
portes QC bloquantes propres au domaine, droits, monétisation.
Planifier ne génère aucun pixel : nouveau visage/voix = L3 Gemini/Flow/Wan
gratuit + QC ; montage/recomposition étiqueté L1/L2, jamais génération.
"""
import argparse, json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "exports" / "verticales"

# champs: label, formats, scenes[(role, duree_s)], cache, qc, droits, revenu
VERTICALES = {
 "series": dict(label="Séries auto, personnages récurrents",
   formats=["9:16", "16:9"], scenes=[("hook",3),("conflit",8),("retournement",8),("cliffhanger",4)],
   cache=["personnages GO", "décors récurrents", "bible continuité", "voix banque"],
   qc=["continuité personnages/décor", "cliffhanger boucle épisode suivant", "doublon blague refusé"],
   droits="personnages originaux ou droits vérifiés", revenu="abonnés, séries sponsorisées"),
 "traduction": dict(label="Traduction auto toutes plateformes",
   formats=["9:16", "16:9", "1:1"], scenes=[("source",5),("version traduite",5)],
   cache=["sous-titres exacts", "glossaire darija/FR/EN/AR", "voix banque par langue"],
   qc=["sous-titre = voix mot pour mot", "termes protégés التكشيطة/المدمة", "lip-sync mesuré si bouche visible"],
   droits="source propre ou licence", revenu="localisation créateurs/marques"),
 "hivernia": dict(label="Pub produits Hivernia auto",
   formats=["9:16", "1:1"], scenes=[("problème",3),("produit vrai",5),("preuve",5),("CTA doux",2)],
   cache=["photos produit vraies", "prix vérifiés boutique", "fonds cocooning"],
   qc=["produit identique au store", "prix/délai jamais inventés", "aucune promesse fausse"],
   droits="photos boutique propres", revenu="ventes hivernia.com"),
 "musique": dict(label="Clips musicaux",
   formats=["16:9", "9:16"], scenes=[("intro",8),("couplet visuel",20),("refrain visuel",20),("outro",8)],
   cache=["clips nature/ville GO", "rythme analysé", "miniatures"],
   qc=["coupes sur grille rythmique", "aucune marque/logo/plaque lisible", "loudness -14 LUFS"],
   droits="musique propre ou licence par morceau", revenu="YouTube YPP, streams"),
 "enfants": dict(label="Contenu enfants",
   formats=["16:9", "9:16"], scenes=[("question",5),("découverte",15),("répétition douce",10),("au revoir",5)],
   cache=["personnages enfants GO", "décors lumineux", "voix claires"],
   qc=["dialogues d'abord", "aucun geste répété", "mini-histoire complète", "contenu sûr enfants"],
   droits="personnages originaux", revenu="YouTube Kids, licences"),
 "avatar": dict(label="Avatar personnel, voix consentie",
   formats=["9:16", "16:9"], scenes=[("accroche",3),("message",20),("CTA",3)],
   cache=["visage GO consenti", "voix consentie", "fonds neutres"],
   qc=["consentement écrit vérifié", "identité ArcFace >= 0,55", "jamais usurpation tiers"],
   droits="consentement explicite révocable", revenu="présentations, formation, pub"),
 "films": dict(label="Films longs par scènes cache",
   formats=["16:9"], scenes=[("acte1",60),("acte2",120),("acte3",60)],
   cache=["scènes GO", "personnages récurrents", "scène-code éditable"],
   qc=["continuité raccords", "nouveauté par scène", "étiquette L1/L2/L3 honnête"],
   droits="scénario original", revenu="YouTube long, festivals, licences"),
 "jeux": dict(label="Jeux vidéo, scènes réutilisées",
   formats=["16:9", "9:16"], scenes=[("menu",5),("niveau",30),("récompense",5)],
   cache=["décors", "personnages", "effets", "musiques libres"],
   qc=["lisibilité gameplay", "aucun asset tiers sans licence", "performance mesurée"],
   droits="assets originaux ou licence jeu", revenu="jeu gratuit + achats, pubs"),
 "education": dict(label="Éducation, formation, présentations",
   formats=["16:9", "9:16"], scenes=[("objectif",5),("explication",30),("exemple",20),("quiz",10)],
   cache=["schémas scène-code", "avatar enseignant", "sous-titres exacts"],
   qc=["faits vérifiés source citée", "quiz réponse correcte", "accessibilité sous-titres"],
   droits="contenu original ou libre", revenu="cours, formation entreprises"),
 "actu": dict(label="Actualités, sport, météo auto",
   formats=["9:16", "16:9"], scenes=[("titre",3),("faits",20),("contexte",15),("source",3)],
   cache=["fonds neutres", "cartes scène-code", "avatar présentateur"],
   qc=["source primaire citée et datée", "jamais fait inventé", "correction si erreur"],
   droits="faits cités, images libres/propres", revenu="audience, sponsoring"),
 "immobilier": dict(label="Immobilier",
   formats=["9:16", "16:9"], scenes=[("extérieur vrai",5),("pièces vraies",20),("quartier",10),("contact",3)],
   cache=["photos/vidéos vraies du bien", "plans scène-code"],
   qc=["bien réel, aucune pièce inventée", "prix/surface vérifiés", "aucune fausse promesse"],
   droits="mandat vendeur/agence", revenu="leads agences"),
 "voitures": dict(label="Voitures",
   formats=["9:16", "16:9"], scenes=[("extérieur",5),("intérieur",10),("détail",5),("CTA",3)],
   cache=["clips voitures GO sans plaque", "fonds nuit/ville"],
   qc=["aucune marque/logo/plaque lisible si générique", "état/prix vérifiés si vente"],
   droits="véhicule propre ou mandat", revenu="leads garages, clips musicaux"),
 "restaurants": dict(label="Restaurants",
   formats=["9:16"], scenes=[("plat vrai",3),("préparation",8),("dégustation",5),("adresse",2)],
   cache=["photos plats vraies", "menus vérifiés", "fonds chaleureux"],
   qc=["plat identique servi", "prix/horaires vérifiés", "hygiène jamais affirmée sans preuve"],
   droits="accord restaurant", revenu="leads restaurants"),
}

BLOCKERS = {  # conditions bloquantes avant production
 "avatar": "consentement",
 "actu": "source_verifiee",
 "immobilier": "bien_reel_verifie",
 "voitures": "vehicule_verifie",
 "restaurants": "accord_restaurant",
 "hivernia": "produit_prix_verifies",
 "musique": "droits_musique",
 "enfants": "securite_enfants",
}

def plan(vertical, brief="", flags=None):
    if vertical not in VERTICALES:
        raise ValueError(f"verticale inconnue: {vertical} (choix: {sorted(VERTICALES)})")
    v = VERTICALES[vertical]; flags = flags or {}
    blocker = BLOCKERS.get(vertical)
    blocked = bool(blocker and not flags.get(blocker))
    scenes = [{"role": r, "duree_s": d, "source": "cache d'abord, L3 si manque"}
              for r, d in v["scenes"]]
    return {
        "verticale": vertical, "label": v["label"], "brief": brief,
        "formats": v["formats"], "scenes": scenes,
        "duree_totale_s": sum(d for _, d in v["scenes"]),
        "cache_requis": v["cache"],
        "manques": [f"job L3 gratuit si absent du cache: {c}" for c in v["cache"]],
        "qc_bloquant": v["qc"] + ["doublon refusé", "sous-titres = voix",
                                  "montage != génération, étiquette L honnête"],
        "droits": v["droits"], "revenu": v["revenu"],
        "bloque": blocked,
        "raison_blocage": f"condition requise: {blocker}" if blocked else None,
        "paid": False, "publie": False,
    }

def catalogue():
    return [{"verticale": k, "label": v["label"], "formats": v["formats"],
             "duree_s": sum(d for _, d in v["scenes"]),
             "bloqueur": BLOCKERS.get(k)} for k, v in VERTICALES.items()]

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["catalogue", "plan"])
    ap.add_argument("verticale", nargs="?", default="")
    ap.add_argument("brief", nargs="?", default="")
    a = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    if a.cmd == "catalogue":
        data = catalogue()
        (OUT / "catalogue.json").write_text(json.dumps(data, ensure_ascii=False, indent=1))
        lines = ["# ShadowX — verticales (2026-12-27)", ""]
        lines += [f"- **{x['verticale']}** : {x['label']} · {','.join(x['formats'])} · {x['duree_s']} s"
                  + (f" · bloqueur: {x['bloqueur']}" if x["bloqueur"] else "") for x in data]
        (OUT / "VERTICALES.md").write_text("\n".join(lines) + "\n")
        print(json.dumps(data, ensure_ascii=False, indent=1)); return
    p = plan(a.verticale, a.brief)
    (OUT / f"plan-{a.verticale}.json").write_text(json.dumps(p, ensure_ascii=False, indent=1))
    print(json.dumps(p, ensure_ascii=False, indent=1))

if __name__ == "__main__":
    main()
