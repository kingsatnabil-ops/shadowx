#!/usr/bin/env python3
"""ShadowX Brain — cache/base de données + raisonnement + auto-learn.

Ordres Nabil (26 déc. 2026) : « le cache doit avoir la capacité de
générer et modifier avec sa base de données », « avec raisonnement et
tout », « Autolearn ».

Chaîne réelle, locale, 0 €, rien publié :
1. Chaque vidéo analysée (shadowx_reverse) enrichit shadowx.db Memory
   Core : entité recette, faits (personnages/décor/dialogue/style/caméra/
   rythme/palette), références frames, plan de scène, historique.
2. Raisonnement explicable : comprend la demande (mots-clés FR/AR/darija),
   choisit références/faits en base par score, explique le plan pas à pas,
   détecte incohérences bloquantes (personne remplacée encore présente,
   caption d'absent, dialogue sans locuteur, sous-titre tkchab/lmdamma,
   sémantique unknown, droits inconnus, montage appelé génération,
   copie pHash), propose des variantes.
3. Génération/modification depuis la base : job Kaggle Wan/Gemini tracé
   en DB (db_trace_id), jamais de pixels copiés, GPU gratuit non garanti.
4. Auto-learn : chaque rejet/acceptation/défaut journalisé dans
   shadowx_learn -> règle bloquante permanente, jamais même défaut.
Limite honnête : raisonnement = règles + scores explicables, pas un LLM
local ; génération photoréaliste = GPU externe gratuit ou Gemini pro.
"""
import argparse, hashlib, json, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
import shadowx_memory_core as mc
import shadowx_reverse as rv
from shadowx_learn import record_event, load_rules, check_plan_learned

INTENT_KEYWORDS = {
    "kardouch": ["kardouch", "كاردوش"], "famille": ["famille", "égyptien",
    "egyptien", "كنافة", "kunafa"], "salon": ["salon", "canapé", "canape"],
    "remplacer": ["remplace", "remplacer", "à la place", "a la place"],
    "dialogue": ["dialogue", "réplique", "replique", "dit", "parle"],
    "decor": ["décor", "decor", "lieu", "stand", "médina", "medina"],
    "style": ["style", "animation", "cinéma", "cinema", "réaliste"],
    "generer": ["génère", "genere", "générer", "nouvelle vidéo", "crée"],
    "modifier": ["modifie", "modifier", "change", "variante"],
}
BANNED_SUBTITLE = {"tkchab": "التكشيطة", "t9chab": "التكشيطة",
                   "lmdamma": "المدمة", "mdamma": "المدمة"}


def _id(prefix, text):
    return prefix + "-" + hashlib.sha256(
        str(text).encode()).hexdigest()[:12]


def ingest_analysis(analysis, db_path=mc.DB_PATH, learn=True):
    """Enrichit shadowx.db avec une analyse inverse. Idempotent par sha."""
    con = mc.connect(db_path)
    eid = "recipe-" + analysis["sha256"][:12]
    now = mc._now()
    name = Path(analysis["video"]).stem
    con.execute(
        "INSERT INTO entities(id,kind,name,status,card_path,created_at,"
        "updated_at) VALUES(?,?,?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET "
        "updated_at=excluded.updated_at",
        (eid, "recipe", name,
         "verified" if "GO" in analysis.get("rights_status", "")
         else "inferred",
         str(Path(analysis.get("out_dir", "")) / "analyse-inverse.json"),
         now, now))
    sem = analysis["semantic"]
    facts = {
        "format": (analysis["format"], "verified"),
        "duration_s": (str(analysis["duration_s"]), "verified"),
        "camera": (analysis["camera"].get("kind", "unknown"), "inferred"),
        "lumiere": (analysis["light_palette"]["lumiere_dominante"],
                    "verified"),
        "palette": (", ".join(analysis["light_palette"]["palette"]),
                    "verified"),
        "rhythm": (json.dumps(analysis["rhythm"], ensure_ascii=False),
                   "verified"),
        "prompt_reconstruit": (analysis["prompt_reconstruit"]["prompt"],
                               "inferred"),
        "rights": (analysis["rights_status"],
                   "verified" if "GO" in analysis["rights_status"]
                   else "unknown"),
    }
    for field in ("personnages", "tenues", "decor", "style", "poses"):
        s = sem.get(field, {})
        facts[field] = (str(s.get("value", "unknown")),
                        s.get("status", "unknown"))
    tr = analysis["audio"].get("transcription", {})
    facts["dialogue"] = (json.dumps(tr.get("lines", []), ensure_ascii=False),
                         tr.get("status", "unknown"))
    for key, (value, status) in facts.items():
        con.execute(
            "INSERT INTO facts(entity_id,key,value,status,source) "
            "VALUES(?,?,?,?,?) ON CONFLICT(entity_id,key) DO UPDATE SET "
            "value=excluded.value,status=excluded.status",
            (eid, key, value, status, "analyse-inverse"))
    frames_dir = Path(analysis["frames"]["dir"])
    refs = 0
    for i, f in enumerate(sorted(frames_dir.glob("f*.jpg"))):
        con.execute(
            "INSERT OR IGNORE INTO \"references\"(entity_id,kind,path,"
            "sha256,source_clip,at_s,status) VALUES(?,?,?,?,?,?,?)",
            (eid, "frame", str(f), mc._sha(f), analysis["video"],
             float(i), "verified"))
        refs += con.execute("SELECT changes()").fetchone()[0]
    plan_id = _id("plan", eid)
    con.execute(
        "INSERT INTO scene_plans(id,at,title,plan_json,status) "
        "VALUES(?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET "
        "plan_json=excluded.plan_json",
        (plan_id, now, f"Recette {name}",
         json.dumps(analysis["fiche_reproduction"], ensure_ascii=False),
         "inferred"))
    con.execute(
        "INSERT INTO generation_history(at,kind,label,verdict,detail,"
        "published) VALUES(?,?,?,?,?,0)",
        (now, "reverse_analysis", name, "recorded",
         f"entité {eid}, {len(facts)} faits, références frames, "
         "prompt reconstruit (pas original)"))
    con.commit(); con.close()
    learned = None
    if learn:
        learned = learn_from_event(
            "feedback", {"defect_code": "cache_not_in_database",
                   "severity": "high", "source": "shadowx_brain",
                   "summary": "cache doit vivre en base shadowx.db, "
                              "génération tracée"})
    return {"entity_id": eid, "facts": len(facts), "references_added": refs,
            "plan_id": plan_id, "db": str(db_path), "learned": learned}


def learn_from_event(kind, payload, **kw):
    """Auto-learn : défaut/rejet/acceptation -> règle bloquante permanente."""
    ev = record_event(kind, payload, **kw)
    return {"event_id": ev["event"]["id"], "rules_total": len(load_rules(
        kw.get("rules_path", __import__("shadowx_learn").RULES)))}


def understand(request):
    low = request.lower()
    intents = [k for k, words in INTENT_KEYWORDS.items()
               if any(w in low for w in words)]
    return {"request": request, "intents": intents,
            "action": ("modifier" if "modifier" in intents or
                       "remplacer" in intents else
                       "générer" if "generer" in intents else "analyser")}


def select_references(request, db_path=mc.DB_PATH, limit=8):
    """Choix références/faits en base par score mots-clés, explicable."""
    words = {w for w in re.findall(r"[\w\u0600-\u06FF]+", request.lower())
             if len(w) > 2}
    con = mc.connect(db_path)
    rows = con.execute(
        "SELECT e.id,e.kind,e.name,f.key,f.value,f.status FROM facts f "
        "JOIN entities e ON e.id=f.entity_id").fetchall()
    scored = []
    for r in rows:
        blob = f"{r['name']} {r['key']} {r['value']}".lower()
        hits = sorted(w for w in words if w in blob)
        score = len(hits) * 2 + (2 if r["status"] == "verified" else 0)
        if hits:
            scored.append({"entity": r["id"], "name": r["name"],
                           "key": r["key"], "value": r["value"][:160],
                           "status": r["status"], "score": score,
                           "why": f"mots {hits} + statut {r['status']}"})
    refs = con.execute(
        "SELECT entity_id,COUNT(*) n FROM \"references\" GROUP BY entity_id"
    ).fetchall()
    con.close()
    scored.sort(key=lambda x: -x["score"])
    return {"facts": scored[:limit],
            "references_by_entity": {r["entity_id"]: r["n"] for r in refs}}


def detect_incoherences(plan):
    """Incohérences logique/identité/dialogue, bloquantes ou avertissements."""
    out = []
    def add(code, severity, detail):
        out.append({"code": code, "severity": severity, "detail": detail})
    cast = [str(c).lower() for c in plan.get("cast_names") or []]
    replaced = str(plan.get("replaced_person") or "").lower()
    if replaced and replaced in cast:
        add("replaced_person_still_present", "blocking",
            f"{replaced} remplacé mais encore dans le cast")
    for cap in plan.get("captions") or []:
        for name in ("kardouch", "hajja fatima", "yassine"):
            if name in str(cap).lower() and name not in cast:
                add("caption_on_absent_character", "blocking",
                    f"caption nomme {name} absent de l'image")
        for wrong, correct in BANNED_SUBTITLE.items():
            if re.search(rf"\b{wrong}\b", str(cap).lower()):
                add("subtitle_wrong_arabic_term", "blocking",
                    f"sous-titre {wrong!r} interdit, écrire {correct}")
    for line in plan.get("dialogue") or []:
        if not line.get("speaker"):
            add("dialogue_without_speaker", "blocking",
                "réplique sans locuteur : qui parle ?")
        if line.get("speaker", "").lower() not in cast and cast:
            add("speaker_not_in_cast", "blocking",
                f"locuteur {line.get('speaker')} hors cast")
    if plan.get("label") in ("montage", "composite") and \
            plan.get("claimed_generation"):
        add("compositing_called_generation", "blocking",
            "montage/composite présenté comme génération")
    if plan.get("phash_hamming_min") is not None and \
            plan["phash_hamming_min"] <= 10:
        add("copied_source_pixels", "blocking",
            "pHash <= 10 : pixels source copiés")
    if plan.get("semantic_status") == "unknown":
        add("semantic_unknown", "warning",
            "personnages/décor unknown : fiche à fournir avant génération")
    if plan.get("rights_status") in (None, "unknown"):
        add("rights_unknown", "warning",
            "droits inconnus : références seulement, quarantaine")
    if plan.get("seated") and not plan.get("seated_reference"):
        add("seated_pose_unproven", "warning",
            "pose assise jamais vue en référence : keyframe à valider")
    return out


def reason(request, analysis=None, changes=None, plan=None,
           db_path=mc.DB_PATH):
    """Raisonnement complet : comprendre, choisir, expliquer, vérifier,
    proposer variantes. Ne génère rien, prépare le job tracé."""
    u = understand(request)
    sel = select_references(request, db_path)
    plan = dict(plan or {})
    if changes and changes.get("personnage"):
        plan.setdefault("cast_names", [changes["personnage"]])
    inco = detect_incoherences(plan)
    variants = []
    if analysis:
        for label, ch in (
                ("fidèle", {}),
                ("personnage demandé", changes or {}),
                ("style cinéma", {**(changes or {}),
                                  "style": "cinéma photoréaliste, "
                                           "lumière chaude, 24 fps"})):
            job = rv.make_variant(analysis, ch)
            variants.append({"label": label, "changes": ch,
                             "model": job["kaggle"]["model"],
                             "prompt": job["prompt"]})
    steps = [
        f"1. Compris : action={u['action']}, intentions={u['intents']}",
        f"2. Base shadowx.db : {len(sel['facts'])} faits choisis par "
        f"score, références {sel['references_by_entity']}",
        "3. Recette/prompt reconstruits depuis mesures (jamais latent/seed)",
        f"4. Incohérences : {len(inco)} "
        f"({sum(1 for i in inco if i['severity'] == 'blocking')} bloquantes)",
        "5. Variantes proposées, dialogue verrouillé, sous-titres exacts",
        "6. Génération GPU gratuit Kaggle/Gemini tracée en base, "
        "QC anti-copie pHash > 10 + identité/logique/dialogue 100 %",
        "7. Rejet/acceptation -> auto-learn règle permanente",
    ]
    return {"understanding": u, "selected": sel, "plan_steps": steps,
            "incoherences": inco,
            "blocking": [i for i in inco if i["severity"] == "blocking"],
            "variants": variants,
            "verdict": "NO-GO" if any(i["severity"] == "blocking"
                                      for i in inco) else "GO_PLAN"}


def generate_from_db(request, analysis, changes=None, plan=None,
                     db_path=mc.DB_PATH, learn=True):
    """Génération/modification depuis la base : raisonne, bloque si
    incohérent, sinon job tracé en DB + historique + auto-learn."""
    r = reason(request, analysis, changes, plan, db_path)
    trace_id = _id("trace", request + analysis["sha256"])
    if r["blocking"]:
        if learn:
            for inc in r["blocking"]:
                code = inc["code"]
                if code in ("replaced_person_still_present",
                            "copied_source_pixels",
                            "compositing_called_generation",
                            "subtitle_wrong_arabic_term"):
                    learn_from_event("feedback", {
                        "defect_code": code, "severity": "high",
                        "source": "shadowx_brain",
                        "summary": inc["detail"]})
        return {"verdict": "NO-GO", "db_trace_id": trace_id,
                "reasoning": r, "job": None,
                "detail": "incohérences bloquantes, rien généré, "
                          "défauts appris en règles permanentes"}
    job = rv.make_variant(analysis, changes or {})
    job.update({"db_trace_id": trace_id, "from_database": True,
                "request": request})
    con = mc.connect(db_path)
    con.execute(
        "INSERT INTO jobs(id,at,kind,provider,status,payload_json,paid) "
        "VALUES(?,?,?,?,?,?,0) ON CONFLICT(id) DO UPDATE SET "
        "status=excluded.status,payload_json=excluded.payload_json",
        (trace_id, mc._now(), "generate_from_db", "wan-kaggle/gemini",
         "prepared_not_launched",
         json.dumps(job, ensure_ascii=False)))
    con.execute(
        "INSERT INTO generation_history(at,kind,label,verdict,detail,"
        "published) VALUES(?,?,?,?,?,0)",
        (mc._now(), "generate_from_db", request[:80], "prepared",
         f"trace {trace_id}, modèle {job['kaggle']['model']}, "
         "aucun GPU lancé sans vérification téléphone Kaggle"))
    con.commit(); con.close()
    # garde auto-learn sur le plan tracé
    errs = check_plan_learned({"from_database": True,
                               "db_trace_id": trace_id,
                               "incoherences": r["incoherences"],
                               "cast_names": (plan or {}).get("cast_names"),
                               "replaced_person":
                                   (plan or {}).get("replaced_person")})
    return {"verdict": "GO_PLAN" if not errs else "NO-GO",
            "db_trace_id": trace_id, "reasoning": r, "job": job,
            "learned_errors": errs}


def record_outcome(verdict, defect_code=None, summary="", **kw):
    """Acceptation/rejet utilisateur ou QC -> auto-learn permanent."""
    if verdict == "rejected" and defect_code:
        return learn_from_event("feedback", {
            "defect_code": defect_code, "severity": "high",
            "source": "shadowx_brain", "summary": summary}, **kw)
    return {"recorded": verdict, "rules_total": len(load_rules())}


def status(db_path=mc.DB_PATH):
    con = mc.connect(db_path)
    counts = {t: con.execute(f"SELECT COUNT(*) FROM \"{t}\"").fetchone()[0]
              for t in ("entities", "facts", "references",
                        "generation_history", "scene_plans", "jobs")}
    recipes = con.execute(
        "SELECT COUNT(*) FROM entities WHERE kind='recipe'").fetchone()[0]
    con.close()
    return {"ok": recipes >= 1, "counts": counts, "recipes": recipes,
            "rules_total": len(load_rules()), "paid": False,
            "published": False}


def main(argv=None):
    ap = argparse.ArgumentParser(description="ShadowX Brain")
    sub = ap.add_subparsers(dest="cmd", required=True)
    i = sub.add_parser("ingest"); i.add_argument("analysis_json")
    g = sub.add_parser("generate"); g.add_argument("request")
    g.add_argument("analysis_json"); g.add_argument("--changes")
    sub.add_parser("status")
    a = ap.parse_args(argv)
    if a.cmd == "status":
        print(json.dumps(status(), ensure_ascii=False, indent=1)); return 0
    analysis = json.loads(Path(a.analysis_json).read_text())
    if a.cmd == "ingest":
        print(json.dumps(ingest_analysis(analysis),
                         ensure_ascii=False, indent=1)); return 0
    changes = json.loads(a.changes) if a.changes else {}
    r = generate_from_db(a.request, analysis, changes)
    print(json.dumps({"verdict": r["verdict"],
                      "db_trace_id": r["db_trace_id"],
                      "steps": r["reasoning"]["plan_steps"],
                      "incoherences": r["reasoning"]["incoherences"]},
                     ensure_ascii=False, indent=1))
    return 0 if r["verdict"] == "GO_PLAN" else 1


if __name__ == "__main__":
    sys.exit(main())
