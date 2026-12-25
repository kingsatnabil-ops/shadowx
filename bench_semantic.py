#!/usr/bin/env python3
"""Banc recherche sémantique ShadowX : avant (lexical) vs après (sémantique).

Requêtes étiquetées FR/EN/AR + fautes de frappe + hors-catalogue (rejet
attendu : aucun clip spécifique, un générique serait trompeur).
`accept` = sous-chaînes acceptables dans id+parent du template servi.
Métriques : P@1, hit@5, MRR, précision des acceptés, faux acceptés
(hors-catalogue servis), faux rejetés, latence médiane/p95 (scoring seul,
index chargé ; construction de l'index sémantique mesurée à part).
Le scoreur « avant » est la copie fidèle de l'ancien score_templates
lexical (seuil manager >= 4) pour rester reproductible après intégration.
N'écrit ni job ni miss. Sortie JSON + résumé.
"""
import json, re, statistics, sys, time, unicodedata
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import shadowx_manager as mgr
import shadowx_tags as tags_mod

# (langue, requête, accept|None=rejet attendu)
CASES = [
 # --- FR paraphrases / synonymes ---
 ("fr", "plage au crépuscule sans personnage pour un slow jam", ["nature-01a", "nature-03b", "vol13-nature-01a", "test-plage"]),
 ("fr", "rivage à la tombée du jour, personne, ambiance romantique", ["nature-01", "nature-03", "vol13-nature-01a", "vol13-nature-04a", "nature-09"]),
 ("fr", "phare sur la côte au crépuscule sans personnage", ["nature-05a", "vol13-nature-04b"]),
 ("fr", "médina ruelle lanternes la nuit sans personnage", ["nature-05b", "nature-08a", "vol13-nature-02a"]),
 ("fr", "fontaine place historique lanternes heure bleue", ["nature-10a", "vol13-nature-02b", "vol13-nature-09a"]),
 ("fr", "marina yachts la nuit reflets sur l'eau", ["nature-08b", "nature-02b", "nature-06b"]),
 ("fr", "piscine resort la nuit reflets sans personnage", ["nature-07b"]),
 ("fr", "plage vide à l'aube sans personnage", ["nature-10b", "vol13-nature-10a"]),
 ("fr", "forêt brumeuse rayons du matin", ["vol13-nature-06a", "opus56-nature-foret"]),
 ("fr", "cascade tropicale brume soleil", ["vol13-nature-06b", "opus56-nature-cascade"]),
 ("fr", "désert dunes crépuscule orange", ["vol13-nature-07a"]),
 ("fr", "lac de montagne matin clair", ["vol13-nature-03b", "vol13-nature-10b"]),
 ("fr", "collier tennis éclat cadeau, marque MaBoutique, prix 24,99 €", ["collier-tennis"]),
 ("fr", "bracelet tennis assorti cadeau, marque MaBoutique, prix 24,99 €", ["bracelet-tennis"]),
 ("fr", "senteur dorée flacon vaporisation, marque Test, prix 49,99 €", ["parfum"]),
 ("fr", "baskets qui tournent en studio, marque Test, prix 89,99 €", ["chaussure"]),
 ("fr", "déballage du colis, mains qui révèlent le produit, marque Test, prix 19,99 €", ["unboxing"]),
 ("fr", "gâteau au chocolat fondant dessert", ["dessert-chocolat"]),
 ("fr", "café latte art tasse lait", ["cafe-latte"]),
 ("fr", "pizza fromage fondant qui file", ["pizza"]),
 ("fr", "appartement salon lumineux travelling", ["immo-salon"]),
 ("fr", "coiffeur cheveux avant après salon", ["coiffure"]),
 ("fr", "chambre d'hôtel vue fenêtre séjour", ["chambre-hotel"]),
 ("fr", "enfant ballon rouge dans un parc", ["enfant-ballon"]),
 ("fr", "révélation logo particules intro entreprise", ["logo-reveal"]),
 ("fr", "voiture de luxe route côtière golden hour", ["voiture-route", "vol14", "midnight-drive"]),
 ("fr", "vinyle bougie chambre sombre rnb", ["vinyle"]),
 ("fr", "crème visage macro texture beauté, marque Test, prix 29,99 €", ["cosmetique"]),
 ("fr", "montre au poignet luxe travelling, marque Test, prix 129,99 €", ["montre-poignet"]),
 ("fr", "sac à main rue chic mode, marque Test, prix 59,99 €", ["sac-main"]),
 ("fr", "terrasse restaurant coucher de soleil face à la mer", ["terrasse-coucher", "nature-07a", "nature-02a"]),
 ("fr", "falaises vagues plan large crépuscule", ["nature-09b", "nature-09a"]),
 # --- EN ---
 ("en", "beach at sunset no people slow song", ["nature-01", "nature-03", "vol13-nature-01a", "vol13-nature-04a", "test-plage"]),
 ("en", "old town alley lanterns at night no people", ["nature-05b", "nature-08a", "vol13-nature-02a"]),
 ("en", "lighthouse on the coast at dusk", ["nature-05a", "vol13-nature-04b"]),
 ("en", "sparkling necklace gift studio", ["collier", "bijou-fond-noir"]),
 ("en", "perfume bottle golden spray", ["parfum"]),
 ("en", "sneakers rotating in studio", ["chaussure"]),
 ("en", "coffee latte art cup milk", ["cafe-latte"]),
 ("en", "waterfall mist in the forest", ["vol13-nature-06b", "opus56-nature-cascade", "vol13-nature-06a"]),
 ("en", "desert dunes at sunset orange", ["vol13-nature-07a"]),
 ("en", "luxury car coastal road at dusk", ["voiture-route", "vol14", "midnight-drive"]),
 ("en", "hotel room window view stay", ["chambre-hotel"]),
 ("en", "kid with red balloon in the park", ["enfant-ballon"]),
 ("en", "unboxing parcel hands reveal product", ["unboxing"]),
 ("en", "melting chocolate cake dessert", ["dessert-chocolat"]),
 ("en", "marina yachts at night reflections", ["nature-08b", "nature-02b", "nature-06b"]),
 ("en", "swimming pool resort night reflections", ["nature-07b"]),
 # --- AR ---
 ("ar", "شاطئ عند الغروب بدون أشخاص أغنية هادئة", ["nature-01", "nature-03", "vol13-nature-01a", "vol13-nature-04a"]),
 ("ar", "مدينة قديمة أزقة فوانيس ليلا", ["nature-05b", "nature-08a", "vol13-nature-02a"]),
 ("ar", "منارة على الساحل عند الغروب", ["nature-05a", "vol13-nature-04b"]),
 ("ar", "قلادة لامعة هدية", ["collier", "bijou"]),
 ("ar", "عطر زجاجة رشة ذهبية", ["parfum"]),
 ("ar", "قهوة لاتيه رسم بالحليب", ["cafe-latte"]),
 ("ar", "بيتزا جبن ذائب", ["pizza"]),
 ("ar", "غرفة فندق إطلالة نافذة", ["chambre-hotel"]),
 ("ar", "طفل بالون أحمر حديقة", ["enfant-ballon"]),
 ("ar", "شلال ضباب غابة", ["vol13-nature-06b", "opus56-nature-cascade", "vol13-nature-06a"]),
 ("ar", "صحراء كثبان رملية غروب", ["vol13-nature-07a"]),
 ("ar", "سيارة فاخرة طريق ساحلي", ["voiture-route", "vol14", "midnight-drive"]),
 ("ar", "حذاء رياضي دوران استوديو", ["chaussure"]),
 ("ar", "مطعم شرفة غروب أمام البحر", ["terrasse-coucher", "nature-07a"]),
 ("ar", "سوار لامع هدية", ["bracelet"]),
 ("ar", "مسبح منتجع ليلا انعكاسات", ["nature-07b"]),
 # --- fautes de frappe (char n-grams) ---
 ("fr", "plage crepuscul sans personage slow", ["nature-01a", "nature-03b", "vol13-nature-01a", "test-plage"]),
 ("fr", "colier tenis eclat cadeau marque Test prix 24,99 €", ["collier-tennis"]),
 ("fr", "restorant piza fromage fondan", ["pizza"]),
 ("fr", "voitur luxe route cotiere", ["voiture-route", "vol14", "midnight-drive"]),
 # --- hors catalogue : rejet honnête attendu ---
 ("fr", "vidéo de ski alpin sur glacier en hiver avec téléphérique", None),
 ("fr", "cours de surf pour chiens, marque WoufSurf, prix 59,99 €", None),
 ("fr", "fusée astronaute lune espace décollage", None),
 ("fr", "sous-marin requins plongée profonde", None),
 ("fr", "football stade penalty joueur but", None),
 ("fr", "avion cockpit pilote décollage piste", None),
 ("fr", "chirurgie hôpital médecin opération", None),
 ("fr", "bureau réunion ordinateurs collègues présentation", None),
 ("fr", "chaton mignon jouant avec une pelote de laine", None),
 ("fr", "mariage église mariée bouquet cérémonie", None),
 ("fr", "train gare voyageurs quai départ", None),
 ("fr", "bonhomme de neige luge hiver montagne", None),
 ("en", "rocket astronaut moon landing space", None),
 ("en", "football stadium penalty goal player", None),
 ("ar", "صاروخ رائد فضاء قمر", None),
 ("ar", "كرة قدم ملعب لاعب هدف", None),
]


def norm(s):
    s = unicodedata.normalize("NFKD", (s or "").lower())
    return "".join(c for c in s if not unicodedata.combining(c))


def legacy_score_templates(req, idx):
    """Copie fidèle de l'ancien score_templates lexical (avant, 2026-12-24)."""
    qt = set(mgr.tokens(req["text"] + " " + req.get("title", "")))
    cons = tags_mod.constraints_from_query(req["text"])
    scored = []
    for t in idx["templates"]:
        if not tags_mod.compatible(t.get("tags"), cons):
            scored.append((-1, t)); continue
        kw = set(mgr.tokens(" ".join(t.get("keywords", []))))
        title_t = set(mgr.tokens(t.get("title_fr", "") + " " + t.get("title_ar", "") +
                                 " " + t.get("description_fr", "") + " " + mgr.template_label(t)))
        id_t = set(mgr.tokens((t["id"] + " " + (t.get("parent_template") or "")).replace("-", " ")))
        prompt_t = set(mgr.tokens(t.get("prompt_fr", "") + " " + t.get("prompt_canonical", "")))
        score = 3 * len(qt & kw) + 2 * len(qt & title_t) + 2 * len(qt & id_t) + len(qt & prompt_t)
        intent = req.get("intent", "ecommerce")
        parent = t.get("parent_template") or ""
        if intent == "musique_nature" and ("nature" in parent or t.get("category") == "musique"):
            score += 3
        if intent == "enfants" and (t.get("category") == "enfant" or "leo" in t["id"]):
            score += 3
        if intent == "methode" and t.get("category") == "methode-prompt":
            score += 3
        if intent == "ecommerce" and t.get("category") == "e-commerce":
            score += 3
        if tags_mod.scene_match(t.get("tags"), qt): score += 4
        if cons.get("moment") and (t.get("tags") or {}).get("moment") == cons["moment"]:
            score += 3
        role = (t.get("tags") or {}).get("role_audio")
        expected_role = {"musique_nature": "fond-musique", "enfants": "dialogue-enfants",
                         "methode": "aucun", "ecommerce": "voix-off-produit"}.get(intent)
        if expected_role and role and role != expected_role:
            score -= 4
        blob = mgr.norm(t.get("title_fr", "") + " " + t.get("prompt_fr", ""))
        if cons.get("personnes") == 0 and (t.get("tags") or {}).get("personnes") is None \
                and re.search(r"femme|robe rouge|regard direct|chanteuse|silhouette", blob) \
                and "sans personnage" not in blob:
            score = -1
        if req.get("title") and mgr.norm(req["title"]) in mgr.norm(t.get("title_fr", "")):
            score += 6
        if t.get("category") and mgr.norm(t["category"]) in mgr.norm(req["text"]): score += 1
        scored.append((score, t))
    scored.sort(key=lambda x: -x[0])
    return scored


def key_of(t):
    return norm(t["id"] + " " + (t.get("parent_template") or ""))


def relevant(t, accept):
    return bool(accept) and any(a in key_of(t) for a in accept)


def evaluate(name, rank_fn, accept_fn, idx, runs=5):
    rows, lat = [], []
    for lang, query, accept in CASES:
        req = mgr.parse_request(query, {})
        best_lat, ranked, accepted = None, None, None
        for _ in range(runs):
            t0 = time.perf_counter()
            ranked = rank_fn(req, idx)
            accepted = accept_fn(ranked)
            dt = (time.perf_counter() - t0) * 1000
            best_lat = dt if best_lat is None else min(best_lat, dt)
        lat.append(best_lat)
        top = [t for _, t in ranked[:5]]
        rank = next((i + 1 for i, t in enumerate(top) if relevant(t, accept)), None)
        rows.append({"lang": lang, "query": query, "accept": accept,
                     "top1": top[0]["id"] if top else None,
                     "top1_score": ranked[0][0] if ranked else None,
                     "accepted": bool(accepted), "rank": rank,
                     "p1_ok": bool(accept) and relevant(top[0], accept) if top else False,
                     "lat_ms": round(best_lat, 3)})
    pos = [r for r in rows if r["accept"]]
    neg = [r for r in rows if not r["accept"]]
    acc = [r for r in rows if r["accepted"]]
    acc_ok = [r for r in acc if r["accept"] and r["p1_ok"]]
    lat_s = sorted(lat)
    def pct(a, b): return round(100 * a / b, 1) if b else None
    by_lang = {}
    for lang in ("fr", "en", "ar"):
        lp = [r for r in pos if r["lang"] == lang]
        by_lang[lang] = {"n": len(lp), "p1_pct": pct(sum(r["p1_ok"] for r in lp), len(lp)),
                         "hit5_pct": pct(sum(r["rank"] is not None for r in lp), len(lp))}
    return {
        "moteur": name, "requetes": len(rows), "positives": len(pos), "hors_catalogue": len(neg),
        "p1_pct": pct(sum(r["p1_ok"] for r in pos), len(pos)),
        "hit5_pct": pct(sum(r["rank"] is not None for r in pos), len(pos)),
        "mrr": round(statistics.mean(1 / r["rank"] if r["rank"] else 0 for r in pos), 3),
        "precision_accepte_pct": pct(len(acc_ok), len(acc)),
        "faux_acceptes_hors_catalogue": f"{sum(r['accepted'] for r in neg)}/{len(neg)}",
        "faux_rejetes_positives": f"{sum(not r['accepted'] for r in pos)}/{len(pos)}",
        "latence_mediane_ms": round(statistics.median(lat), 2),
        "latence_p95_ms": round(lat_s[min(len(lat_s) - 1, int(0.95 * len(lat_s)))], 2),
        "par_langue": by_lang,
        "echecs_p1": [{"lang": r["lang"], "query": r["query"], "top1": r["top1"],
                       "score": r["top1_score"], "accepted": r["accepted"]}
                      for r in pos if not r["p1_ok"]],
        "faux_acceptes": [{"lang": r["lang"], "query": r["query"], "top1": r["top1"],
                           "score": r["top1_score"]} for r in neg if r["accepted"]],
        "faux_rejetes": [{"lang": r["lang"], "query": r["query"], "top1": r["top1"],
                          "score": r["top1_score"]} for r in pos if not r["accepted"]],
        "_rows": rows,
    }


def main():
    idx = mgr.load_index()
    avant = evaluate("lexical (avant, seuil >=4)", legacy_score_templates,
                     lambda ranked: bool(ranked) and ranked[0][0] >= 4, idx)
    out = {"templates": len(idx["templates"]), "clips": len(idx.get("clips", [])),
           "avant": {k: v for k, v in avant.items() if k != "_rows"}}
    try:
        import shadowx_semantic as sem
    except ImportError:
        out["apres"] = None
        print(json.dumps(out, ensure_ascii=False, indent=2))
        return
    t0 = time.perf_counter()
    sem.get_index(idx)  # construction (cache mémoire ensuite)
    build_ms = (time.perf_counter() - t0) * 1000
    def rank_new(req, idx):
        return [(d["score"], d["template"]) for d in mgr.score_templates_detailed(req, idx)]
    def accept_new(ranked):
        return bool(ranked) and ranked[0][0] >= mgr.HIT_THRESHOLD
    apres = evaluate("sémantique local (après)", rank_new, accept_new, idx)
    out["apres"] = {k: v for k, v in apres.items() if k != "_rows"}
    out["apres"]["index_build_ms"] = round(build_ms, 1)
    out["apres"]["seuil_hit"] = mgr.HIT_THRESHOLD
    Path(__file__).with_name("bench-semantic-results.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(out, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
