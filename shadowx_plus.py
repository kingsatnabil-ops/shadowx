#!/usr/bin/env python3
"""ShadowX Plus — tout le reste utile (2026-12-27, ordre Nabil).

Complète les 13 verticales (shadowx_verticales.py) et la technique
(shadowx_tech_autolearn.py) sans les dupliquer :

- 37 capacités restantes : accessibilité, distribution, données,
  confiance/sécurité, production, nouveaux domaines, audio/image,
  interactif. Chacune : cache d'abord, QC bloquant propre, bloqueur
  dur quand un fait/consentement doit être vérifié, manques -> jobs
  L3 gratuits (paid=false), rien publié.
- Utilitaires CPU déterministes réellement calculés : déclinaisons
  multi-plateformes, manifeste de provenance chaîné SHA-256 (vérifiable),
  planificateur de quota gratuit, résumé analytics depuis chiffres
  fournis seulement, calendrier éditorial.

Limites honnêtes : planifier/calculer ne génère aucun pixel ni aucune
voix. Nouveau visage/voix = L3 Gemini/Flow/Wan gratuit + QC.
Montage/recomposition = L1/L2 étiqueté, jamais génération.
Santé/finance/juridique : jamais de conseil personnalisé inventé,
source vérifiée datée ou blocage.
"""
import argparse, hashlib, json
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "exports" / "plus"

# famille, label, formats, cache, qc, bloqueur(None si aucun), usage, priorite 1-5
CAPACITES = {
 # --- accessibilité & distribution ---
 "accessibilite": ("distribution", "Accessibilité complète",
   ["9:16", "16:9", "audio"],
   ["sous-titres exacts", "transcription", "chapitres"],
   ["sous-titre = voix mot pour mot", "contraste texte >= 4,5:1", "audiodescription sans fait inventé"],
   None, "audience élargie, conformité plateformes", 5),
 "declinaisons": ("distribution", "1 source -> déclinaisons multi-plateformes",
   ["9:16", "16:9", "1:1", "4:5", "audio"],
   ["master GO", "hooks variés", "miniatures"],
   ["nouveauté mesurée par déclinaison", "aucun cadrage coupant un visage", "étiquette L honnête"],
   None, "Shorts/Reels/TikTok/YouTube depuis un seul tournage", 5),
 "calendrier": ("distribution", "Calendrier éditorial + file de publication",
   ["9:16", "16:9"],
   ["clips GO en réserve", "titres validés"],
   ["rien publié sans ordre", "aucun doublon de blague dans la file", "quota plateforme respecté"],
   None, "régularité sans épuisement des crédits", 4),
 "ab_test": ("distribution", "A/B hooks, titres, miniatures",
   ["9:16", "16:9"],
   ["variantes hook", "miniatures lisibles mobile"],
   ["une seule variable par test", "verdict seulement après impressions suffisantes", "perdant archivé, jamais republié tel quel"],
   None, "CTR appris par le bandit UCB existant", 4),
 "seo": ("distribution", "Titres, descriptions, hashtags sans spam",
   ["texte"],
   ["mots-clés vérifiés", "glossaire darija/FR/EN/AR"],
   ["aucune promesse fausse dans le titre", "pas de bourrage de mots-clés", "langue = langue de la voix"],
   None, "découverte organique", 3),
 "communaute": ("distribution", "Commentaires -> idées + modération",
   ["texte", "9:16"],
   ["questions fréquentes", "idées demandées"],
   ["aucune donnée perso republiée", "spam/abus signalés, jamais répondus en automatique sans ordre", "idée reprise = scénario original"],
   None, "sujets demandés par l'audience réelle", 3),
 # --- données & apprentissage ---
 "analytics": ("donnees", "Analytics -> verdicts d'apprentissage",
   ["rapport"],
   ["impressions/clics/vues fournis", "rétention fournie"],
   ["chiffres fournis seulement, jamais inventés", "échantillon trop petit = verdict suspendu", "corrélation jamais vendue comme cause"],
   None, "priorités du cache basées sur preuves", 5),
 "quota_cout": ("donnees", "Planificateur quota gratuit + économies",
   ["rapport"],
   ["jobs L3 en file", "quotas gratuits connus"],
   ["paid=false toujours", "score faible différé, quota jamais brûlé", "économie = génération évitée mesurée, pas estimée gonflée"],
   None, "chaque crédit gratuit au meilleur usage", 5),
 "localisation": ("donnees", "Localisation devises, dates, culture",
   ["9:16", "16:9", "texte"],
   ["glossaire culturel", "formats date/devise par pays"],
   ["prix converti seulement depuis prix vérifié", "aucun stéréotype", "termes protégés التكشيطة/المدمة"],
   None, "même clip vendable dans 9 pays Hivernia", 3),
 # --- confiance & sécurité ---
 "droits_expiration": ("confiance", "Registre droits + expirations",
   ["rapport"],
   ["licences par actif", "dates d'expiration"],
   ["droit inconnu = bloqué/quarantaine", "actif expiré jamais servi", "musique : licence par morceau"],
   None, "zéro réclamation évitable", 5),
 "securite_pii": ("confiance", "Sécurité : données perso, marques, mineurs",
   ["rapport"],
   ["liste marques sensibles", "consentements"],
   ["aucune plaque/numéro/visage mineur sans consentement", "donnée perso détectée = blocage", "usurpation d'identité refusée"],
   None, "publication sans risque", 5),
 "provenance": ("confiance", "Provenance chaînée SHA-256 (type C2PA maison)",
   ["manifeste"],
   ["historique génération", "verdicts QC"],
   ["chaîne vérifiable, rupture = rejet", "étiquette L0-L3 dans le manifeste", "IA déclarée quand la plateforme l'exige"],
   None, "preuve d'origine pour clients/plateformes", 4),
 "sauvegarde_cache": ("confiance", "Sauvegarde + intégrité du cache",
   ["archive"],
   ["index cache", "hash des actifs GO"],
   ["restauration testée, pas seulement copiée", "quarantaine jamais restaurée comme GO", "versioning sans écrasement"],
   None, "le cache survit à un disque mort", 4),
 "collaboration": ("confiance", "Collaboration : rôles, revue, approbation",
   ["rapport"],
   ["rôles agents/humains", "file de revue"],
   ["approbation propriétaire avant publication", "aucun jeton en chat", "journal qui a approuvé quoi"],
   None, "Claude/ChatGPT/Build/agents sans chaos", 3),
 "marketplace": ("confiance", "Marketplace contributeurs consentis",
   ["9:16", "16:9"],
   ["actifs consentis", "licences contributeurs"],
   ["consentement explicite révocable", "récompense annoncée = récompense tenue", "retrait = actif retiré du service"],
   "consentement_contributeur", "effet réseau : le cache grandit par les autres", 3),
 "api_sdk": ("confiance", "API / SDK / webhooks / outils MCP",
   ["api"],
   ["16 outils MCP existants", "schémas d'outils"],
   ["authentification obligatoire", "rate-limit", "aucune publication via agent sans approbation"],
   "authentification", "entreprises et développeurs", 3),
 # --- production ---
 "presentation_pitch": ("production", "Présentations, pitchs, démos produit",
   ["16:9", "9:16"],
   ["scène-code éditable", "captures vraies"],
   ["chiffre affiché = chiffre vérifié", "démo = produit réel", "durée tenue"],
   None, "vente B2B, investisseurs", 3),
 "support_client": ("production", "Support client vidéo (FAQ)",
   ["9:16", "16:9"],
   ["base FAQ vérifiée", "avatar consenti"],
   ["réponse = FAQ vérifiée mot pour mot", "cas hors FAQ = humain", "aucune promesse commerciale inventée"],
   "base_faq_verifiee", "moins de tickets, réponses 24h/24", 3),
 "recrutement": ("production", "Recrutement + formation interne",
   ["16:9", "9:16"],
   ["processus internes filmés", "quiz"],
   ["aucune discrimination", "salaire/conditions jamais inventés", "données candidats protégées"],
   None, "onboarding rapide", 2),
 "evenementiel": ("production", "Événementiel : mariage, anniversaire, salon",
   ["9:16", "16:9"],
   ["photos/vidéos vraies de l'événement", "musiques libres"],
   ["consentement des personnes filmées", "aucun invité inventé", "date/lieu vérifiés"],
   "consentement_personnes", "prestation locale payante", 3),
 "memoire_familiale": ("production", "Mémoire familiale, hommages",
   ["16:9", "9:16"],
   ["archives famille fournies", "voix consenties"],
   ["consentement famille écrit", "jamais faire dire à un défunt ce qu'il n'a pas dit", "faits de vie vérifiés par la famille"],
   "consentement_famille", "produit émotionnel à forte valeur", 2),
 "restauration_archive": ("production", "Restauration vieilles vidéos/photos",
   ["16:9", "9:16"],
   ["archive source", "avant/après"],
   ["restauration étiquetée, jamais vendue comme original", "aucun visage inventé", "droits archive vérifiés"],
   "droits_archive", "archives familiales et locales", 2),
 # --- audio / image / interactif ---
 "podcast": ("audio_image", "Podcast + livre audio",
   ["audio", "16:9"],
   ["voix banque ou consentie", "chapitres", "transcription"],
   ["loudness -14 LUFS", "texte lu = texte affiché", "droits du texte vérifiés"],
   "droits_texte", "YouTube long, plateformes audio", 3),
 "miniature_affiche": ("audio_image", "Miniatures, affiches, visuels produit",
   ["16:9", "9:16", "1:1"],
   ["frames GO", "identité visuelle"],
   ["texte lisible en miniature mobile", "aucune promesse fausse", "produit identique au réel"],
   None, "CTR des vidéos et pubs", 4),
 "visite_3d_ar": ("audio_image", "Visite 3D / AR (lieux, produits)",
   ["16:9", "9:16", "3d"],
   ["photos vraies multi-angles", "scène-code"],
   ["dimensions réelles seulement", "aucune pièce/objet inventé", "performance mobile mesurée"],
   "mesures_reelles", "immobilier, produit, tourisme", 2),
 "live_stream": ("audio_image", "Live / stream : overlays, rediffusions",
   ["16:9", "9:16"],
   ["overlays scène-code", "clips d'attente GO"],
   ["droits musique live vérifiés", "modération active", "rediffusion = droits revérifiés"],
   "droits_live", "audience en direct, ventes live", 2),
 # --- nouveaux domaines ---
 "ecommerce": ("domaines", "E-commerce général (hors Hivernia)",
   ["9:16", "1:1"],
   ["photos produit vraies", "prix/stock vérifiés"],
   ["produit identique livré", "prix/délai jamais inventés", "avis jamais fabriqués"],
   "produit_prix_verifies", "spots pour boutiques", 4),
 "services_locaux": ("domaines", "Services locaux : artisan, salon, garage",
   ["9:16"],
   ["travaux vrais avant/après", "tarifs vérifiés"],
   ["avant/après réels datés", "tarif affiché = tarif pratiqué", "aucun faux avis"],
   "accord_professionnel", "leads locaux Meknès et au-delà", 3),
 "sante": ("domaines", "Santé : information générale seulement",
   ["9:16", "16:9"],
   ["sources médicales datées", "avatar neutre"],
   ["aucun diagnostic/conseil personnalisé", "source primaire citée", "renvoi vers professionnel"],
   "source_medicale_verifiee", "contenu santé sûr", 2),
 "finance": ("domaines", "Finance : éducation, jamais conseil",
   ["9:16", "16:9"],
   ["données de marché datées", "graphiques scène-code"],
   ["aucune promesse de gain", "aucun conseil achat/vente", "chiffre daté et sourcé"],
   "source_financiere_verifiee", "vlog Or & Bitcoin et éducation", 3),
 "juridique": ("domaines", "Juridique : vulgarisation seulement",
   ["9:16", "16:9"],
   ["textes officiels datés"],
   ["aucun conseil personnalisé", "juridiction précisée", "renvoi vers avocat/notaire"],
   "source_juridique_verifiee", "contenu utile sans risque", 2),
 "voyage": ("domaines", "Voyage, tourisme, lieux",
   ["9:16", "16:9"],
   ["clips lieux GO", "cartes scène-code"],
   ["lieu réel nommé correctement", "prix/horaires vérifiés si affichés", "aucun lieu inventé"],
   None, "tourisme Maroc, clips musicaux", 3),
 "mode_beaute": ("domaines", "Mode, beauté, essayages",
   ["9:16"],
   ["produits vrais", "modèles consentis"],
   ["résultat non retouché trompeur", "produit identique vendu", "consentement modèle"],
   "consentement_modele", "Hivernia et marques beauté", 3),
 "cuisine": ("domaines", "Cuisine, recettes",
   ["9:16", "16:9"],
   ["plats vrais", "étapes filmées"],
   ["recette testée, quantités exactes", "aucun résultat inventé", "allergènes signalés si connus"],
   None, "audience cuisine, restaurants", 3),
 "sport": ("domaines", "Sport, fitness, coaching",
   ["9:16", "16:9"],
   ["gestes filmés vrais", "programmes écrits"],
   ["aucune promesse de résultat", "gestes sûrs, avertissement santé", "résultats clients réels seulement"],
   None, "coachs, salles, contenu sport", 2),
 "animaux": ("domaines", "Animaux de compagnie",
   ["9:16"],
   ["animaux réels filmés"],
   ["bien-être animal d'abord", "aucune mise en scène dangereuse", "conseil véto = source vérifiée"],
   "bien_etre_animal", "audience animaux énorme", 2),
 "agriculture_elevage": ("domaines", "Agriculture, élevage (3joul)",
   ["9:16", "16:9"],
   ["animaux/biens réels filmés", "prix marché datés"],
   ["animal réel, état jamais embelli", "prix daté et sourcé", "CTA abonnement si pas à vendre"],
   "animal_reel_verifie", "3joul Meknes TV et marchés", 4),
}

def plan(capacite, brief="", flags=None):
    if capacite not in CAPACITES:
        raise ValueError(f"capacité inconnue: {capacite} (choix: {sorted(CAPACITES)})")
    famille, label, formats, cache, qc, bloqueur, usage, priorite = CAPACITES[capacite]
    flags = flags or {}
    blocked = bool(bloqueur and not flags.get(bloqueur))
    return {
        "capacite": capacite, "famille": famille, "label": label, "brief": brief,
        "formats": formats, "cache_requis": cache,
        "manques": [f"job L3 gratuit si absent du cache: {c}" for c in cache],
        "qc_bloquant": qc + ["doublon refusé", "sous-titres = voix",
                              "montage != génération, étiquette L honnête",
                              "inconnu = bloqué, jamais fait à l'écran"],
        "bloqueur": bloqueur, "bloque": blocked,
        "raison_blocage": f"condition requise: {bloqueur}" if blocked else None,
        "usage": usage, "priorite": priorite,
        "paid": False, "publie": False,
    }

def catalogue():
    return [{"capacite": k, "famille": v[0], "label": v[1], "formats": v[2],
             "bloqueur": v[5], "priorite": v[7]} for k, v in CAPACITES.items()]

def priorites():
    return sorted(catalogue(), key=lambda x: (-x["priorite"], x["capacite"]))

# --- utilitaires calculés ---
PLATEFORMES = {  # ratio, durée max utile (s), note
 "shorts": ("9:16", 60), "reels": ("9:16", 90), "tiktok": ("9:16", 180),
 "youtube": ("16:9", 3600), "facebook": ("4:5", 240), "carre": ("1:1", 60),
 "podcast": ("audio", 3600),
}

def declinaisons(duree_source_s, plateformes=None):
    if duree_source_s <= 0:
        raise ValueError("durée source positive requise")
    noms = plateformes or list(PLATEFORMES)
    out = []
    for n in noms:
        if n not in PLATEFORMES:
            raise ValueError(f"plateforme inconnue: {n}")
        ratio, dmax = PLATEFORMES[n]
        out.append({"plateforme": n, "ratio": ratio,
                    "duree_cible_s": min(duree_source_s, dmax),
                    "coupe_requise": duree_source_s > dmax,
                    "nouveaute_requise": "hook/cadrage/ordre différents, mesure avant service",
                    "publie": False})
    return out

def provenance_manifest(items):
    """items: [{id, niveau L0-L3, verdict}] -> chaîne SHA-256 vérifiable."""
    prev, entries = "0" * 64, []
    for it in items:
        if it.get("niveau") not in ("L0", "L1", "L2", "L3"):
            raise ValueError(f"niveau honnête requis L0-L3: {it}")
        payload = json.dumps({"prev": prev, **it}, sort_keys=True, ensure_ascii=False)
        h = hashlib.sha256(payload.encode()).hexdigest()
        entries.append({**it, "prev": prev, "hash": h}); prev = h
    return {"entries": entries, "head": prev, "ia_declaree": True}

def verifier_provenance(manifest):
    prev = "0" * 64
    for e in manifest["entries"]:
        payload = json.dumps({"prev": prev, **{k: v for k, v in e.items()
                             if k not in ("prev", "hash")}},
                             sort_keys=True, ensure_ascii=False)
        if e["prev"] != prev or hashlib.sha256(payload.encode()).hexdigest() != e["hash"]:
            return False
        prev = e["hash"]
    return prev == manifest["head"]

def quota_plan(jobs, quota):
    """jobs: [{id, score, cout}] -> sélection gloutonne par score, paid=false."""
    if quota < 0:
        raise ValueError("quota négatif")
    restant, choisis, differes = quota, [], []
    for j in sorted(jobs, key=lambda x: -x["score"]):
        if j["cout"] <= restant and j["score"] >= 55:
            choisis.append(j["id"]); restant -= j["cout"]
        else:
            differes.append(j["id"])
    return {"choisis": choisis, "differes": differes, "quota_restant": restant,
            "paid": False}

def analytics_resume(impressions, clics, vues, duree_moy_s, duree_video_s):
    if min(impressions, clics, vues, duree_moy_s, duree_video_s) < 0 or duree_video_s == 0:
        raise ValueError("chiffres fournis invalides")
    ctr = round(100 * clics / impressions, 2) if impressions else None
    retention = round(100 * duree_moy_s / duree_video_s, 1)
    if impressions < 1000:
        verdict = "échantillon trop petit, verdict suspendu (distribution d'abord)"
    elif ctr is not None and ctr >= 5 and retention >= 40:
        verdict = "hook et rétention bons : nourrir le cache dans ce style"
    elif ctr is not None and ctr < 2:
        verdict = "hook/miniature faibles : A/B avant de régénérer"
    elif retention < 25:
        verdict = "rétention faible : rythme/scènes à retravailler"
    else:
        verdict = "correct : continuer, mesurer encore"
    return {"ctr_pct": ctr, "retention_pct": retention, "vues": vues,
            "verdict": verdict, "chiffres_inventes": False}

def calendrier(debut_iso, nb, cadence_jours=1):
    if nb <= 0 or cadence_jours <= 0:
        raise ValueError("nb et cadence positifs requis")
    d0 = date.fromisoformat(debut_iso)
    return [{"date": (d0 + timedelta(days=i * cadence_jours)).isoformat(),
             "statut": "à approuver, rien publié"} for i in range(nb)]

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["catalogue", "plan", "priorites"])
    ap.add_argument("capacite", nargs="?", default="")
    ap.add_argument("brief", nargs="?", default="")
    a = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    if a.cmd in ("catalogue", "priorites"):
        data = priorites() if a.cmd == "priorites" else catalogue()
        (OUT / "catalogue.json").write_text(json.dumps(data, ensure_ascii=False, indent=1))
        lines = ["# ShadowX Plus — tout le reste utile (2026-12-27)", ""]
        lines += [f"- **{x['capacite']}** [{x['famille']}] {x['label']} · prio {x['priorite']}"
                  + (f" · bloqueur: {x['bloqueur']}" if x["bloqueur"] else "") for x in data]
        (OUT / "PLUS.md").write_text("\n".join(lines) + "\n")
        print(json.dumps(data, ensure_ascii=False, indent=1)); return
    p = plan(a.capacite, a.brief)
    (OUT / f"plan-{a.capacite}.json").write_text(json.dumps(p, ensure_ascii=False, indent=1))
    print(json.dumps(p, ensure_ascii=False, indent=1))

if __name__ == "__main__":
    main()
