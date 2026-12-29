#!/usr/bin/env python3
"""ShadowX — fournisseurs GPU/génération : catalogue + routage honnête
(28 déc. 2026).

Intègre RAEA, RunPod et Higgsfield comme ROUTES cataloguées, pas comme
capacités acquises :

- RAEA (github.com/shinyobjectz/raea) : moteur Rust+Bevy, licence
  FSL-1.1-ALv2 (source-available, PAS open source OSI), GPU Vulkan
  requis, expérimental. NON installé, NON exécuté, aucun code copié.
  Avant tout usage : audit du code + relecture licence (usage
  commercial/redistribution restreints par la FSL, conversion Apache
  différée) + GPU Vulkan réel. Ici : aucun GPU local détecté.
- RunPod : location GPU payante (tarifs relevés 28 déc. 2026, à
  revérifier avant tout usage : A5000 ~0,27 $/h Secure,
  ~0,16 $/h Community). Aucun compte créé, aucun pod lancé.
  Route REFUSÉE par défaut : il faut un oui dépense explicite de
  Nabil (confirmation + plafond USD) pour qu'elle devienne seulement
  « conditionnelle » dans un plan. Ce module ne lance rien, jamais.
- Higgsfield : payant en temps normal. Route ouverte UNIQUEMENT si
  l'offre « 30 days for $0 » apparaît dans le compte de Nabil et est
  confirmée par lui (non confirmé au 28 déc. 2026). Aucune activation.

Ordre de choix ShadowX (0 € d'abord) :
  1. local CPU (2D/cartoon/montage — montage != génération)
  2. Kaggle gratuit (Wan, quota hebdomadaire, vérif. téléphone faite)
  3. Gemini/Flow gratuit (L3 photoréaliste, quota variable)
  4. RAEA seulement si GPU Vulkan disponible (+ audit + licence)
  5. Higgsfield seulement si « 30 days $0 » confirmé dans le compte
  6. RunPod seulement sur oui dépense explicite de Nabil

Garde-fous : paid=false par défaut partout ; un plan ne recommande
jamais une route payante sans confirmation + plafond couvrant le coût
estimé ; droits inconnus = bloqué ; sortie L3 = quarantaine QC avant
cache. Aucun réseau, aucun compte, aucune dépense, rien publié.
"""
import argparse
import json
import math
import os
import shutil
import sys
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent

# Tarifs RunPod relevés le 2026-12-28 (à revérifier : ils bougent).
RUNPOD_TARIFS_USD_H = {"secure": 0.27, "community": 0.16}
RUNPOD_GPU = "RTX A5000"

# priorite = ordre de choix. paid=True : route payante (ou payante hors
# offre confirmée) -> garde-fou dépense obligatoire.
FOURNISSEURS = [
    dict(id="local-cpu", priorite=1, nom="Local CPU (ShadowX)",
         type="local", paid=False, cout="0 €",
         licence="code ShadowX propre", droits="propre",
         statut="actif",
         prerequis="aucun (CPU de cette machine / VPS)",
         usage="2D/cartoon détaillé, montage, QC, cache, recomposition",
         limites="pas de photoréaliste ni nouveau visage/voix ; "
                 "montage/compositing != génération (L0-L2)",
         generation_vraie=False),
    dict(id="kaggle", priorite=2, nom="Kaggle gratuit (Wan 2.2)",
         type="gpu-gratuit", paid=False, cout="0 € (quota)",
         licence="modèle Wan : relire licence des poids avant usage "
                 "commercial", droits="a-verifier-par-modele",
         statut="pret-non-lance",
         prerequis="compte vérifié téléphone (fait 26 déc. 2026), "
                   "quota GPU hebdomadaire, jeton déposé par Nabil "
                   "dans ~/.kaggle/ (jamais en chat)",
         usage="L3 Wan image-to-video gratuit quand le quota le permet",
         limites="quota fini, sessions bornées, qualité 480p constatée "
                 "sur Colab T4 ; aucun run Kaggle prouvé à ce jour",
         generation_vraie=True),
    dict(id="gemini-flow", priorite=3, nom="Gemini / Flow gratuit",
         type="generation-gratuite", paid=False, cout="0 € (quota)",
         licence="CGU Google du compte", droits="cgu-compte",
         statut="actif",
         prerequis="compte Google AI Pro de Nabil, quota du jour",
         usage="L3 photoréaliste, nouveaux visages/voix exactes",
         limites="quota variable/épuisable, génération via l'interface "
                 "de Nabil ; voix exactes de la banque seulement",
         generation_vraie=True),
    dict(id="raea", priorite=4, nom="RAEA (Rust + Bevy)",
         type="moteur-local-gpu", paid=False,
         cout="0 € logiciel, mais GPU Vulkan à fournir",
         licence="FSL-1.1-ALv2 (source-available, pas OSI)",
         droits="restreint-fsl",
         statut="catalogue-seulement-non-installe",
         prerequis="GPU Vulkan réel, toolchain Rust, audit du code "
                   "avant exécution, relecture licence FSL",
         usage="moteur de rendu/jeu expérimental à évaluer si un GPU "
               "Vulkan devient disponible",
         limites="expérimental ; FSL = usage concurrent/commercial et "
                 "redistribution restreints (conversion Apache "
                 "différée) ; aucun GPU local ici ; rien copié ni "
                 "exécuté ; ne fabrique pas de visage photoréaliste "
                 "à lui seul",
         generation_vraie=False,
         repo="github.com/shinyobjectz/raea"),
    dict(id="higgsfield", priorite=5, nom="Higgsfield",
         type="generation-payante-conditionnelle", paid=True,
         cout="payant, sauf offre « 30 days for $0 » confirmée "
              "dans le compte (non confirmé au 2026-12-28)",
         licence="CGU Higgsfield du compte", droits="cgu-compte",
         statut="bloque-non-confirme",
         prerequis="« 30 days for $0 » visible DANS le compte de "
                   "Nabil + confirmation explicite de Nabil + "
                   "vérification crédits/renouvellement",
         usage="génération vidéo hébergée si l'essai $0 est réel",
         limites="sans confirmation $0 : route payante refusée ; "
                 "surveiller la fin d'essai pour ne pas être facturé",
         generation_vraie=True),
    dict(id="runpod", priorite=6, nom="RunPod (location GPU)",
         type="gpu-payant", paid=True,
         cout=f"{RUNPOD_GPU} ~{RUNPOD_TARIFS_USD_H['secure']:.2f} $/h "
              f"Secure, ~{RUNPOD_TARIFS_USD_H['community']:.2f} $/h "
              "Community (relevé 2026-12-28, à revérifier)",
         licence="CGU RunPod + licence des modèles lancés dessus",
         droits="cgu-compte+modele",
         statut="refuse-par-defaut",
         prerequis="oui dépense explicite de Nabil (confirmation + "
                   "plafond USD), compte et paiement par Nabil",
         usage="GPU à la demande (Wan/RAEA/...) si les routes "
               "gratuites sont épuisées et que Nabil dit oui",
         limites="coût à l'heure tant que le pod tourne : arrêter le "
                 "pod dès la fin ; aucun compte créé, rien lancé "
                 "par ce module",
         generation_vraie=True),
]

ORDRE = [f["id"] for f in sorted(FOURNISSEURS, key=lambda f: f["priorite"])]


def catalogue():
    """Catalogue complet, dans l'ordre de choix. Copies défensives."""
    return [dict(f) for f in sorted(FOURNISSEURS,
                                    key=lambda f: f["priorite"])]


def _par_id(fid):
    for f in FOURNISSEURS:
        if f["id"] == fid:
            return f
    raise KeyError(f"fournisseur inconnu: {fid}")


def cout_estime_usd(fid, heures=1.0, runpod_tier="secure"):
    """Coût estimé d'une route. 0 pour les routes gratuites ; RunPod =
    tarif horaire x heures. Higgsfield sans offre $0 : inconnu -> None
    (jamais inventé)."""
    if (not isinstance(heures, (int, float))
            or isinstance(heures, bool)
            or not math.isfinite(heures) or heures <= 0):
        raise ValueError("heures doit être un nombre fini > 0")
    if fid == "runpod":
        if runpod_tier not in RUNPOD_TARIFS_USD_H:
            raise ValueError(f"tier RunPod inconnu: {runpod_tier}")
        return round(RUNPOD_TARIFS_USD_H[runpod_tier] * heures, 4)
    if fid == "higgsfield":
        return None
    _par_id(fid)
    return 0.0


def garde_fou_depense(fid, cout_usd, depense_autorisee_usd=0.0,
                      confirmation_depense=False):
    """Refus par défaut de toute dépense non autorisée explicitement.

    Une route payante n'est autorisée que si Nabil a confirmé ET fixé
    un plafond couvrant le coût estimé. Coût inconnu (None) = refus.
    """
    f = _par_id(fid)
    for label, val in (("coût", cout_usd),
                       ("plafond", depense_autorisee_usd)):
        if val is not None and (not isinstance(val, (int, float))
                                or isinstance(val, bool)
                                or not math.isfinite(val) or val < 0):
            return {"autorise": False, "paid": f["paid"],
                    "raison": f"{label} invalide (négatif/NaN/inf) : refus"}
    if not f["paid"]:
        return {"autorise": True, "paid": False,
                "raison": "route gratuite (0 €/quota)"}
    if cout_usd is None:
        return {"autorise": False, "paid": True,
                "raison": "coût inconnu/non confirmé : refus "
                          "(jamais de dépense à l'aveugle)"}
    if not confirmation_depense:
        return {"autorise": False, "paid": True,
                "raison": "dépense non confirmée explicitement par "
                          "Nabil : refus"}
    if not depense_autorisee_usd or depense_autorisee_usd <= 0:
        return {"autorise": False, "paid": True,
                "raison": "aucun plafond de dépense autorisé : refus"}
    if cout_usd > depense_autorisee_usd:
        return {"autorise": False, "paid": True,
                "raison": f"coût estimé {cout_usd} $ > plafond "
                          f"autorisé {depense_autorisee_usd} $ : refus"}
    return {"autorise": True, "paid": True,
            "raison": f"dépense confirmée, {cout_usd} $ <= plafond "
                      f"{depense_autorisee_usd} $"}


def _norm(texte):
    t = unicodedata.normalize("NFKD", (texte or "").lower())
    return "".join(c for c in t if not unicodedata.combining(c))


def plan(besoin="", photorealiste=False, nouveau_visage=False,
         gpu_local=False, kaggle_dispo=True, gemini_dispo=True,
         higgsfield_30d_zero_confirme=False,
         depense_autorisee_usd=0.0, confirmation_depense=False,
         heures=1.0, runpod_tier="secure"):
    """Route un besoin vers le premier fournisseur utilisable, dans
    l'ordre 0 € d'abord. Ne lance rien : plan seulement.

    etat par route : eligible | conditionnel | bloque (+ raison).
    recommande = première route non bloquée dans l'ordre de choix,
    sinon None avec le refus explicite.
    """
    if "photoreal" in _norm(besoin):
        photorealiste = True
    l3 = bool(photorealiste or nouveau_visage)
    routes = []

    def ajouter(fid, etat, raison, cout=None):
        f = _par_id(fid)
        routes.append({
            "id": fid, "priorite": f["priorite"], "nom": f["nom"],
            "etat": etat, "raison": raison, "paid": f["paid"],
            "cout_estime_usd": cout,
            "generation_vraie": f["generation_vraie"],
        })

    # 1. Local CPU
    if l3:
        ajouter("local-cpu", "bloque",
                "photoréaliste/nouveau visage : le CPU local ne "
                "fabrique pas de L3 (montage != génération)", 0.0)
    else:
        ajouter("local-cpu", "eligible",
                "2D/cartoon/montage/QC en local, 0 €", 0.0)
    # 2. Kaggle gratuit
    if not l3:
        ajouter("kaggle", "bloque",
                "inutile : le local CPU suffit pour ce besoin", 0.0)
    elif kaggle_dispo:
        ajouter("kaggle", "conditionnel",
                "gratuit si quota GPU dispo (à vérifier au moment "
                "du run, aucun run prouvé)", 0.0)
    else:
        ajouter("kaggle", "bloque",
                "Kaggle indisponible : jeton non déposé (voie "
                "sécurisée, jamais en chat) ou quota épuisé", 0.0)
    # 3. Gemini/Flow gratuit
    if not l3:
        ajouter("gemini-flow", "bloque",
                "inutile : le local CPU suffit pour ce besoin", 0.0)
    elif gemini_dispo:
        ajouter("gemini-flow", "eligible",
                "L3 gratuit via le compte de Nabil, quota du jour", 0.0)
    else:
        ajouter("gemini-flow", "bloque",
                "quota Gemini/Flow épuisé ou indisponible", 0.0)
    # 4. RAEA si GPU Vulkan dispo
    if not gpu_local:
        ajouter("raea", "bloque",
                "aucun GPU Vulkan disponible (requis par RAEA) ; "
                "non installé, licence FSL non-OSI", 0.0)
    else:
        ajouter("raea", "conditionnel",
                "GPU dispo, mais expérimental : audit du code + "
                "relecture licence FSL-1.1-ALv2 avant toute "
                "exécution ; rendu, pas génération photoréaliste", 0.0)
    # 5. Higgsfield seulement si 30 days $0 confirmé
    if higgsfield_30d_zero_confirme:
        ajouter("higgsfield", "conditionnel",
                "« 30 days for $0 » confirmé dans le compte : "
                "vérifier crédits et date de fin avant usage, "
                "ne jamais dépasser l'offre", 0.0)
    else:
        ajouter("higgsfield", "bloque",
                "« 30 days for $0 » non confirmé dans le compte : "
                "route payante refusée", None)
    # 6. RunPod seulement sur oui dépense explicite
    cout_rp = cout_estime_usd("runpod", heures, runpod_tier)
    gf = garde_fou_depense("runpod", cout_rp, depense_autorisee_usd,
                           confirmation_depense)
    if gf["autorise"]:
        ajouter("runpod", "conditionnel",
                gf["raison"] + " ; compte/paiement/lancement par "
                "Nabil, pod à arrêter dès la fin", cout_rp)
    else:
        ajouter("runpod", "bloque", gf["raison"], cout_rp)

    # Première route non bloquée dans l'ordre de choix (Kaggle
    # conditionnel passe avant Gemini : l'ordre est l'ordre).
    recommande = next((r for r in routes if r["etat"] != "bloque"),
                      None)

    refus = None
    if recommande is None:
        refus = ("aucune route utilisable sans dépense : attendre un "
                 "quota gratuit (Kaggle/Gemini), confirmer l'offre "
                 "Higgsfield $0 dans le compte, ou oui dépense "
                 "explicite de Nabil pour RunPod "
                 f"(~{cout_rp} $ pour {heures} h {runpod_tier})")
    paid = bool(recommande and recommande["paid"]
                and (recommande["cout_estime_usd"] or 0) > 0)
    return {
        "besoin": besoin, "l3_requis": l3,
        "ordre_choix": list(ORDRE),
        "routes": routes,
        "recommande": recommande["id"] if recommande else None,
        "etat_recommande": recommande["etat"] if recommande else None,
        "refus": refus,
        "paid": paid,
        "cout_estime_usd": (recommande["cout_estime_usd"]
                            if recommande else 0.0),
        "execution": "aucune — plan seulement, rien lancé, "
                     "aucun compte créé, aucune dépense",
        "apres_generation": "quarantaine QC (doublon, nouveauté, "
                            "lip-sync, droits, identité) avant cache",
        "publie": False,
    }


def resume():
    cat = catalogue()
    return {
        "fournisseurs": len(cat),
        "ordre_choix": list(ORDRE),
        "gratuits": [f["id"] for f in cat if not f["paid"]],
        "payants_ou_conditionnels": [f["id"] for f in cat if f["paid"]],
        "runpod_tarifs_usd_h": dict(RUNPOD_TARIFS_USD_H),
        "raea": "catalogue seulement, non installé, FSL-1.1-ALv2 "
                "non-OSI, GPU Vulkan requis",
        "higgsfield": "bloqué tant que « 30 days for $0 » non "
                      "confirmé dans le compte",
        "paid_par_defaut": False,
    }


def doctor():
    """État réel local (lecture seule, aucun réseau, aucun secret lu :
    présence de fichiers/variables seulement, jamais leurs valeurs)."""
    cat = catalogue()
    plan_defaut = plan("clip cartoon 2D")
    plan_l3_sans_gratuit = plan("visage photoréaliste",
                                kaggle_dispo=False, gemini_dispo=False)
    checks = {
        "catalogue_6_routes": len(cat) == 6,
        "ordre_0euro_dabord": ORDRE == ["local-cpu", "kaggle",
                                        "gemini-flow", "raea",
                                        "higgsfield", "runpod"],
        "runpod_payant_refuse_par_defaut":
            plan_l3_sans_gratuit["recommande"] is None
            and plan_l3_sans_gratuit["paid"] is False,
        "higgsfield_bloque_sans_confirmation":
            _par_id("higgsfield")["statut"] == "bloque-non-confirme",
        "raea_non_installe_fsl":
            _par_id("raea")["statut"].startswith("catalogue-seulement")
            and "FSL" in _par_id("raea")["licence"],
        "plan_defaut_local_paid_false":
            plan_defaut["recommande"] == "local-cpu"
            and plan_defaut["paid"] is False,
    }
    env = {
        "nvidia_smi": shutil.which("nvidia-smi") is not None,
        "vulkaninfo": shutil.which("vulkaninfo") is not None,
        "cargo_rust": shutil.which("cargo") is not None,
        "dev_dri": Path("/dev/dri").exists(),
        # Existence seulement : le jeton n'est jamais lu.
        "kaggle_config_presente": any(
            (Path.home() / ".kaggle" / n).is_file()
            and (Path.home() / ".kaggle" / n).stat().st_size > 0
            for n in ("kaggle.json", "access_token")),
        # Présence seulement : la valeur n'est jamais lue/affichée.
        "runpod_api_key_presente": "RUNPOD_API_KEY" in os.environ,
    }
    return {
        "ok": all(checks.values()),
        **resume(),
        "checks": checks,
        "environnement_local": env,
        "gpu_local_detecte": bool(env["nvidia_smi"] or env["dev_dri"]),
        "limite": "catalogue/routage seulement : RAEA non installé, "
                  "aucun compte RunPod/Higgsfield, aucune dépense, "
                  "rien publié ; tarifs RunPod à revérifier",
        "paid": False, "publie": False,
    }


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="ShadowX fournisseurs GPU — catalogue/routage, "
                    "0 € par défaut, rien n'est lancé")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("catalogue")
    sub.add_parser("doctor")
    p = sub.add_parser("plan")
    p.add_argument("besoin", nargs="?", default="")
    p.add_argument("--photorealiste", action="store_true")
    p.add_argument("--nouveau-visage", action="store_true")
    p.add_argument("--gpu-local", action="store_true",
                   help="un GPU Vulkan est réellement disponible")
    p.add_argument("--sans-kaggle", action="store_true")
    p.add_argument("--sans-gemini", action="store_true")
    p.add_argument("--higgsfield-30d-zero-confirme",
                   action="store_true",
                   help="seulement si « 30 days for $0 » est visible "
                        "dans le compte de Nabil")
    p.add_argument("--autoriser-depense-usd", type=float, default=0.0,
                   help="plafond USD explicite de Nabil (défaut 0)")
    p.add_argument("--confirmer-depense", action="store_true",
                   help="oui dépense explicite de Nabil")
    p.add_argument("--heures", type=float, default=1.0)
    p.add_argument("--runpod-tier", choices=sorted(RUNPOD_TARIFS_USD_H),
                   default="secure")
    a = ap.parse_args(argv)
    if a.cmd == "catalogue":
        data, code = catalogue(), 0
    elif a.cmd == "doctor":
        data = doctor()
        code = 0 if data["ok"] else 1
    else:
        data = plan(a.besoin, photorealiste=a.photorealiste,
                    nouveau_visage=a.nouveau_visage,
                    gpu_local=a.gpu_local,
                    kaggle_dispo=not a.sans_kaggle,
                    gemini_dispo=not a.sans_gemini,
                    higgsfield_30d_zero_confirme=
                    a.higgsfield_30d_zero_confirme,
                    depense_autorisee_usd=a.autoriser_depense_usd,
                    confirmation_depense=a.confirmer_depense,
                    heures=a.heures, runpod_tier=a.runpod_tier)
        code = 0 if data["recommande"] else 2
    print(json.dumps(data, ensure_ascii=False, indent=1))
    return code


if __name__ == "__main__":
    sys.exit(main())
