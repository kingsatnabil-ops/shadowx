#!/usr/bin/env python3
"""Banc ShadowX (cibles Grok Build 2026-12-23) : 40 demandes étiquetées,
10 par intention. Mesure : bon bucket, nature/musique demandant marque/prix,
p95 classif+search, Recall@5 / Precision@5 sur l'ensemble pertinent étiqueté
(prédicat sur tags/catégorie/id, indépendant du scoring lexical).
Pertinent = famille servable pour la demande (ex. toute méthode Higgsfield
pour une demande méthode, tout spot produit pour une demande e-commerce) :
avec un seul template exact par demande, Precision@5 serait plafonnée à
0,2 par construction. L'exactitude du top-1 est mesurée séparément.
N'écrit ni job ni miss (record=False)."""
import json, statistics, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import shadowx_manager as mgr

def nature(t): return "nature-" in (t.get("parent_template") or "")
def femme(t): return "vol12-clip" in (t.get("parent_template") or "") or t["id"] == "musique-femme-rouge"
def tag(t, k, v): return (t.get("tags") or {}).get(k) == v

# (demande, intention attendue, prédicat pertinent ou None)
CASES = [
 # --- musique / nature (10) ---
 ("je veux une vidéo plage au crépuscule pour un slow jam, sans personnage", "musique_nature",
  lambda t: nature(t) and tag(t, "moment", "crepuscule")),
 ("clip marina et yachts la nuit pour ma playlist rnb, sans personnage", "musique_nature",
  lambda t: nature(t) and tag(t, "scene", "marina-port")),
 ("ambiance médina lanternes la nuit, musique douce, sans personnage", "musique_nature",
  lambda t: nature(t) and tag(t, "scene", "vieille-ville")),
 ("plage vide à l'aube pour une chanson calme, sans personnage", "musique_nature",
  lambda t: nature(t) and tag(t, "moment", "aube")),
 ("phare au coucher de soleil, fond pour slow jam, sans personnage", "musique_nature",
  lambda t: nature(t) and tag(t, "scene", "phare")),
 ("falaises et vagues au crépuscule, clip musique, sans personnage", "musique_nature",
  lambda t: nature(t) and tag(t, "scene", "falaises")),
 ("terrasse bougies la nuit face à la mer, playlist romantique, sans personnage", "musique_nature",
  lambda t: nature(t) and tag(t, "moment", "nuit")),
 ("femme robe rouge regard caméra pour un clip rnb la nuit", "musique_nature", femme),
 ("palmiers plage crépuscule ambiance sunset sans personnage", "musique_nature",
  lambda t: nature(t) and tag(t, "moment", "crepuscule")),
 ("fontaine place historique lanternes, fond musique, sans personnage", "musique_nature",
  lambda t: nature(t) and tag(t, "scene", "place-historique")),
 # --- e-commerce (10) ---
 ("vidéo pour mon collier tennis, marque Hivernia, prix 24,99 €", "ecommerce",
  lambda t: "collier-tennis" in t["id"] or "collier tennis" in (t.get("title_fr") or "").lower()),
 ("spot bracelet tennis pour ma boutique, marque Hivernia, 24,99 €", "ecommerce",
  lambda t: t.get("category") == "e-commerce" or (t.get("parent_template") or "").startswith(("ecom-", "agent-hivernia"))),
 ("unboxing produit pour ma boutique, marque TestShop, prix 19,99 €", "ecommerce",
  lambda t: t.get("category") == "e-commerce" or (t.get("parent_template") or "").startswith(("ecom-", "agent-hivernia"))),
 ("vidéo parfum vaporisation, marque MaisonTest, prix 49,99 €", "ecommerce",
  lambda t: t.get("category") == "e-commerce" or (t.get("parent_template") or "").startswith(("ecom-", "agent-hivernia"))),
 ("chaussure rotation 360 pour ma boutique, marque RunTest, 89,99 €", "ecommerce",
  lambda t: t.get("category") == "e-commerce" or (t.get("parent_template") or "").startswith(("ecom-", "agent-hivernia"))),
 ("bijou fond noir promo soldes, marque Hivernia, prix 24,99 €", "ecommerce",
  lambda t: t.get("category") == "e-commerce"),
 ("vidéo pour mon collier", "ecommerce", None),  # needs_info attendu, bucket seul
 ("pyjama cocooning pour ma boutique, marque Hivernia, prix 29,99 €", "ecommerce",
  lambda t: t.get("category") == "e-commerce" or (t.get("parent_template") or "").startswith(("ecom-", "agent-hivernia"))),
 ("montre au poignet, marque WatchTest, prix 129,99 €", "ecommerce",
  lambda t: t.get("category") == "e-commerce" or (t.get("parent_template") or "").startswith(("ecom-", "agent-hivernia"))),
 ("sac à main rue chic, marque BagTest, prix 59,99 €", "ecommerce",
  lambda t: t.get("category") == "e-commerce" or (t.get("parent_template") or "").startswith(("ecom-", "agent-hivernia"))),
 # --- enfants (10) ---
 ("histoire Léo et Lila au parc avec un ballon", "enfants",
  lambda t: t.get("category") == "enfant" or "leo-lila" in (t.get("parent_template") or "")),
 ("dessin animé enfant et ballon rouge", "enfants",
  lambda t: t.get("category") == "enfant" or "leo-lila" in (t.get("parent_template") or "")),
 ("comptine pour enfants, Léo et Lila chantent", "enfants",
  lambda t: t.get("category") == "enfant" or "leo-lila" in (t.get("parent_template") or "")),
 ("épisode Léo Lila orchestre pour enfants", "enfants",
  lambda t: t.get("category") == "enfant" or "leo-lila" in (t.get("parent_template") or "")),
 ("vidéo enfant parc ballon histoire douce", "enfants",
  lambda t: t.get("category") == "enfant" or "leo-lila" in (t.get("parent_template") or "")),
 ("short Léo et Lila pour enfants", "enfants",
  lambda t: "leo-lila" in (t.get("parent_template") or "")),
 ("histoire du soir pour enfants avec Lila", "enfants",
  lambda t: t.get("category") == "enfant" or "leo-lila" in (t.get("parent_template") or "")),
 ("dessin animé parc enfants ballon", "enfants",
  lambda t: t.get("category") == "enfant" or "leo-lila" in (t.get("parent_template") or "")),
 ("Léo Lila histoire ballon parc enfants", "enfants",
  lambda t: t.get("category") == "enfant" or "leo-lila" in (t.get("parent_template") or "")),
 ("comptine enfant ballon rouge parc", "enfants",
  lambda t: t.get("category") == "enfant" or "leo-lila" in (t.get("parent_template") or "")),
 # --- méthode (10) ---
 ("méthode plan de scène film avant génération", "methode",
  lambda t: t.get("category") == "methode-prompt"),
 ("prompt vidéo structuré Seedance, méthode", "methode",
  lambda t: t.get("category") == "methode-prompt"),
 ("diagnostic plan raté, méthode film take check", "methode",
  lambda t: t.get("category") == "methode-prompt"),
 ("prompts références images personnage, méthode Higgsfield", "methode",
  lambda t: t.get("category") == "methode-prompt"),
 ("previz vers film, méthode", "methode",
  lambda t: t.get("category") == "methode-prompt"),
 ("design créature prop, méthode sculpt", "methode",
  lambda t: t.get("category") == "methode-prompt"),
 ("skill Higgsfield plan de scène storyboard", "methode",
  lambda t: t.get("category") == "methode-prompt"),
 ("tutoriel méthode prompt scène références", "methode",
  lambda t: t.get("category") == "methode-prompt"),
 ("méthode diagnostic prompt vidéo raté", "methode",
  lambda t: t.get("category") == "methode-prompt"),
 ("étapes méthode previz film références", "methode",
  lambda t: t.get("category") == "methode-prompt"),
]

def main():
    idx = mgr.load_index()
    rows, lat = [], []
    for text, expected, pred in CASES:
        t0 = time.perf_counter()
        req = mgr.parse_request(text, {})
        scored = mgr.score_templates(req, idx)
        lat.append((time.perf_counter() - t0) * 1000)
        job = mgr.handle(req, do_render=False, record=False)
        top5 = [t for sc, t in scored if sc >= mgr.HIT_THRESHOLD][:5]
        row = {"demande": text, "attendu": expected, "intent": job["intent"],
               "bucket_ok": job["intent"] == expected, "status": job["status"],
               "top5": [t["id"] for t in top5]}
        if pred:
            relevant = [t for t in idx["templates"] if pred(t)]
            got = sum(1 for t in top5 if pred(t))
            row["pertinents_total"] = len(relevant)
            row["pertinents_top5"] = got
            row["recall5_plafonne"] = got / min(5, len(relevant)) if relevant else None
            row["precision5"] = got / len(top5) if top5 else 0.0
        rows.append(row)
    lat_sorted = sorted(lat)
    p95 = lat_sorted[min(len(lat_sorted) - 1, int(0.95 * len(lat_sorted)))]
    nature_rows = [r for r in rows if r["attendu"] == "musique_nature"]
    labelled = [r for r in rows if "recall5_plafonne" in r]
    summary = {
        "demandes": len(rows),
        "bon_bucket": f"{sum(r['bucket_ok'] for r in rows)}/{len(rows)}",
        "bon_bucket_pct": round(100 * sum(r['bucket_ok'] for r in rows) / len(rows), 1),
        "nature_demandant_marque_prix": sum(1 for r in nature_rows if r["status"] == "needs_info"),
        "p95_classif_search_ms": round(p95, 2),
        "latence_mediane_ms": round(statistics.median(lat), 2),
        "requetes_etiquetees": len(labelled),
        "recall5_plafonne_moyen": round(statistics.mean(r["recall5_plafonne"] for r in labelled), 3),
        "precision5_moyenne": round(statistics.mean(r["precision5"] for r in labelled), 3),
        "hit5_au_moins_1_pertinent": f"{sum(1 for r in labelled if r['pertinents_top5'] >= 1)}/{len(labelled)}",
        "servi_sans_question": f"{sum(1 for r in rows if r['status'] in ('cache_hits', 'queued', 'preview_ready'))}/{len(rows)}",
        "cibles_build": {"bon_bucket_pct": ">=90", "nature_marque_prix": 0,
                         "p95_ms": "<100", "recall5": 1.0, "precision5": ">=0.6"},
        "echecs_bucket": [r["demande"] for r in rows if not r["bucket_ok"]],
        "recall_incomplet": [{"demande": r["demande"], "top5": r["top5"],
                              "pertinents": f"{r['pertinents_top5']}/{r['pertinents_total']}"}
                             for r in labelled if r["recall5_plafonne"] < 1],
    }
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return summary

if __name__ == "__main__":
    main()
