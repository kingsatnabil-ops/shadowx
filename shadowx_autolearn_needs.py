#!/usr/bin/env python3
"""ShadowX — auto-apprentissage des besoins + nouveaux modèles (2026-12-27).

Ordre Nabil : « notre cache doit apprendre à réaliser de nouveaux
modèles et ce qu'il a besoin, automatique, auto-apprentissage ».

Boucle fermée, locale, 0 €, rien publié :
1. AUDIT réel du cache : personnages bloqués sans visage GO, candidats
   synthétiques, banque de voix, atomes de mots, styles sans clip GO,
   jobs en attente, demandes sans réponse (misses dédupliqués).
2. BESOINS scorés et priorisés (impact bloquant x demande / coût),
   dédupliqués par empreinte : relancer ne recrée jamais le même besoin.
3. NOUVEAUX MODÈLES proposés automatiquement : personnages originaux
   comblant les rôles absents du cache (métier/lieu/genre non couverts),
   toujours `requires_cache_face`, jamais servis/nommés avant QC GO.
4. JOBS L3 prêts à générer (Gemini/Flow gratuit, paid=false) pour les
   besoins prioritaires, avec grille de répliques « usine à atomes »
   (chaque clip généré récolte pronoms/verbes/négation/objets/lieux,
   pas une blague jetable) et portes QC bloquantes.
5. AUTO-LEARN : le verdict sur un besoin (GO / défaut) met à jour les
   scores ; un défaut devient règle bloquante via shadowx_learn.

Limites honnêtes : ce module décide et prépare, il ne génère aucun
pixel. Nouveau visage/réplique photoréaliste = L3 Gemini/Flow/Wan
gratuit, puis dépôt inbox + ingestion QC. Budget par run borné
(max_jobs) pour ne jamais brûler un quota en boucle.
"""
import argparse, hashlib, json, math, re, sys, unicodedata
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).parent
sys.path.insert(0, str(ROOT))

STATE = ROOT / "data/autolearn-needs.json"
JOURNAL = ROOT / "data/autolearn-events.jsonl"
OUT_DIR = ROOT / "exports/autolearn"

AUTO_QUEUE_MIN_SCORE = 55  # sous ce score: besoin noté, pas de quota brûlé

QC_GATES = [
    "identite: ArcFace cosine >= 0.55, ecart-type < 0.05, >= 20 images "
    "(inconnu = bloque)",
    "lip-sync mesure si bouche visible: offset <= 40 ms, couverture "
    ">= 90 % (sinon NO-GO)",
    "sous-titres arabes = voix mot pour mot, planche relue",
    "doublon refuse: replique/blague deja au cache = NO-GO",
    "nouveaute >= 40/100 vs cache (shadowx_novelty), coeur identique "
    "refuse",
    "jamais servi/nomme avant QC GO; montage != generation (L3 seulement)",
]

# Rôles adultes originaux candidats : le moteur ne propose que ceux dont
# le métier ET le lieu sont absents du cache actuel.
ROLE_POOL = [
    {"id": "salim-pecheur", "name": "سالم", "name_fr": "Salim",
     "genre": "homme", "metier": "pecheur", "lieu": "port-peche",
     "role": "pêcheur du port, rentre à l'aube avec la marée",
     "tenue": "ciré jaune, bonnet bleu, bottes noires",
     "physique": "homme adulte original, barbe grise courte, peau "
                 "bronzée, épaules larges, sourire fatigué"},
    {"id": "khadija-coiffeuse", "name": "خديجة", "name_fr": "Khadija",
     "genre": "femme", "metier": "coiffeuse", "lieu": "salon-coiffure",
     "role": "coiffeuse du quartier, sait tout avant tout le monde",
     "tenue": "blouse rose, foulard à fleurs, ciseaux à la ceinture",
     "physique": "femme adulte originale, visage ovale, yeux marron "
                 "foncé, sourcils fins, silhouette moyenne"},
    {"id": "driss-mecanicien", "name": "إدريس", "name_fr": "Driss",
     "genre": "homme", "metier": "mecanicien", "lieu": "garage",
     "role": "mécanicien, répare tout sauf sa propre moto",
     "tenue": "combinaison bleue tachée, casquette noire, gants",
     "physique": "homme adulte original, crâne rasé, moustache épaisse, "
                 "mains larges, rire facile"},
    {"id": "meryem-fleuriste", "name": "مريم", "name_fr": "Meryem",
     "genre": "femme", "metier": "fleuriste", "lieu": "marche-fleurs",
     "role": "fleuriste du marché, négocie chaque bouquet",
     "tenue": "tablier vert, chapeau de paille, panier de roses",
     "physique": "femme adulte originale, cheveux bouclés attachés, "
                 "taches de rousseur, sourire franc"},
    {"id": "younes-gardien-nuit", "name": "يونس", "name_fr": "Younes",
     "genre": "homme", "metier": "gardien", "lieu": "rue-nuit",
     "role": "gardien de nuit, connaît chaque bruit de la rue",
     "tenue": "veste sombre réfléchissante, lampe torche, thermos",
     "physique": "homme adulte original, visage mince, yeux fatigués, "
                 "barbe de trois jours, silhouette élancée"},
    {"id": "fatna-apicultrice", "name": "فاطنة", "name_fr": "Fatna",
     "genre": "femme", "metier": "apicultrice", "lieu": "rucher",
     "role": "apicultrice, parle à ses abeilles comme à sa famille",
     "tenue": "voile d'apiculteur relevé, combinaison crème, enfumoir",
     "physique": "femme adulte originale, visage rond, yeux noirs, "
                 "joues pleines, silhouette robuste"},
]

# Grille de récolte d'atomes : phrases originales génériques couvrant
# pronoms, verbes, négation, questions, objets et lieux du quotidien.
# Un clip qui les dit = des dizaines d'atomes réutilisables.
HARVEST_GRID = [
    "أنا هنا، واش تسمعني؟",
    "أنت ديما كتوصل معطل",
    "هو قال غادي يجي غدا",
    "هي ما بغاتش تبيع اليوم",
    "حنا ما عندناش الوقت",
    "هما ساكنين قريب من السوق",
    "بغيت واحد كبير، بلا سكر",
    "ما بغيتش هادا، بغيت الآخر",
    "عطيني المفتاح، نساه في الدار",
    "فين حطيتي البراد؟",
    "علاش الباب مسدود؟",
    "إمتى غادي تفتح الحانوت؟",
    "شحال ثمن هاد الخبز؟",
    "غادي نرجع من بعد، صبر عليا",
    "ما نقدرش اليوم، عندي الخدمة",
    "واخا، صافي، اتفقنا",
    "لا لا، ماشي هكاك",
    "أحسن حاجة في الحومة كاملة",
    "جرّب بنفسك وشوف",
    "إلا ما جيتيش، غادي نمشي بوحدي",
]


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _load(path, default):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except Exception:
        return default


def _norm(s):
    s = unicodedata.normalize("NFKD", (s or "").lower())
    s = "".join(c for c in s if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]+", " ", s).strip()


def _need_id(kind, key):
    return "need-" + hashlib.sha256(
        f"{kind}:{key}".encode()).hexdigest()[:12]


def audit_cache(root=ROOT):
    """État réel du cache, lu depuis les fichiers (aucun chiffre inventé)."""
    d = Path(root) / "data"
    chars = _load(d / "characters.json", {}).get("characters", [])
    faces = _load(d / "synthetic-faces.json", {}).get("faces", [])
    voice = _load(d / "voice-bank.json", {})
    segments = voice.get("segments", [])
    styles = _load(d / "style-index.json", {}).get("styles", [])
    realism = _load(d / "gemini-realism-cache.json", {}).get("entries", {})
    jobs = _load(d / "pipeline-jobs.json", {}).get("jobs", {})
    if isinstance(jobs, list):
        jobs = {j.get("id", str(i)): j for i, j in enumerate(jobs)}
    misses = []
    mp = d / "misses.jsonl"
    if mp.exists():
        for line in mp.read_text(encoding="utf-8").splitlines():
            if line.strip():
                try:
                    misses.append(json.loads(line))
                except Exception:
                    pass
    try:
        from shadowx_word_atoms import ATOMS
        atoms = len(ATOMS)
    except Exception:
        atoms = 0
    blocked = [c for c in chars if c.get("requires_cache_face")]
    candidates = [f for f in faces
                  if f.get("status") == "candidat"
                  or f.get("requires_cache_face")]
    return {
        "characters": len(chars),
        "characters_servable": len(chars) - len(blocked),
        "blocked_characters": [c["id"] for c in blocked],
        "candidate_faces": [f["id"] for f in candidates],
        "voice_segments": len(segments),
        "voice_characters": sorted({s.get("character") for s in segments
                                    if s.get("character")}),
        "word_atoms": atoms,
        "styles": len(styles),
        "styles_without_go": [s["id"] for s in styles
                              if not s.get("cache_go")],
        "realism_go": sum(1 for e in realism.values()
                          if e.get("verdict") == "GO"),
        "realism_total": len(realism),
        "jobs_awaiting": [j for j, v in jobs.items()
                          if v.get("status") == "awaiting_generation"],
        "misses_total": len(misses),
        # Demande réelle = requêtes uniques : 44x la même requête de test
        # ne vaut pas 44 demandes.
        "misses_unique": sorted({m.get("query", "") for m in misses
                                 if m.get("query")}),
        "known_ids": sorted({c["id"] for c in chars}
                            | {f["id"] for f in faces}),
        "known_text": _norm(" ".join(
            [c.get("id", "") + " " + c.get("tenue", "") for c in chars]
            + [f.get("id", "") + " " + f.get("role", "") + " "
               + " ".join(f.get("lieux", [])) for f in faces])),
    }


def detect_needs(audit):
    """Besoins priorisés. Score = impact x demande / coût (relatif)."""
    needs = []
    # 1. Visages bloqués : chaque personnage sans visage GO bloque ses
    #    scénarios entiers. قردوشة d'abord (duo principal incomplet).
    order = {"qardoucha": 100, "hajja-fatima": 80, "yassine-souk": 75}
    for cid in audit["blocked_characters"]:
        needs.append({
            "id": _need_id("face", cid), "kind": "face", "key": cid,
            "title": f"Visage GO pour {cid}",
            "why": "personnage bloqué requires_cache_face : aucun "
                   "scénario servable sans visage propre QC GO",
            "score": order.get(cid, 70), "cost": "1 clip L3 gratuit",
            "level": "L3"})
    for cid in audit["candidate_faces"]:
        needs.append({
            "id": _need_id("face", cid), "kind": "face", "key": cid,
            "title": f"Visage GO pour le candidat {cid}",
            "why": "candidat synthétique jamais servi sans visage GO",
            "score": 65, "cost": "1 clip L3 gratuit", "level": "L3"})
    # 2. Voix/atomes : le vocabulaire parlé borne toutes les blagues.
    if audit["voice_segments"] < 30 or audit["word_atoms"] < 100:
        needs.append({
            "id": _need_id("voice_atoms", "grille-recolte"),
            "kind": "voice_atoms", "key": "grille-recolte",
            "title": "Grille de récolte d'atomes (voix darija)",
            "why": f"banque voix = {audit['voice_segments']} répliques / "
                   f"{audit['word_atoms']} atomes : les mots jamais "
                   "générés restent impossibles",
            "score": 90, "cost": "1 clip L3 gratuit par personnage",
            "level": "L3"})
    # 3. Styles sans clip GO, boostés seulement si une demande réelle
    #    (miss unique) les nomme.
    miss_text = _norm(" ".join(audit["misses_unique"]))
    for sid in audit["styles_without_go"]:
        demand = 1 + (2 if _norm(sid) in miss_text else 0)
        needs.append({
            "id": _need_id("style_clip", sid), "kind": "style_clip",
            "key": sid, "title": f"Premier clip GO du style {sid}",
            "why": "style déclaré sans aucun clip cache GO servable",
            "score": round(30 * demand), "cost": "1 clip L3 gratuit",
            "level": "L3"})
    # 4. Demandes sans réponse uniques (jamais le compteur brut).
    for q in audit["misses_unique"]:
        needs.append({
            "id": _need_id("miss", q), "kind": "miss", "key": q,
            "title": f"Demande sans réponse : {q[:70]}",
            "why": "requête réelle sans hit cache (dédupliquée)",
            "score": 55, "cost": "1 clip L3 gratuit", "level": "L3"})
    needs.sort(key=lambda n: (-n["score"], n["id"]))
    return needs


def propose_new_models(audit, limit=3):
    """Nouveaux personnages originaux comblant les rôles absents."""
    known = set(audit["known_ids"])
    text = audit["known_text"]
    out = []
    for role in ROLE_POOL:
        if role["id"] in known:
            continue
        if _norm(role["metier"]) in text or _norm(role["lieu"]) in text:
            continue
        model = dict(role)
        model.update({
            "synthetic": True, "real_person": False,
            "status": "candidat", "requires_cache_face": True,
            "proposed_by": "shadowx_autolearn_needs",
            "cache_entry": "GO seulement après QC preuve mesuré ; "
                           "candidat jamais servi/nommé avant",
            "prompt_generation":
                "Photorealistic vertical 9:16 video, 10 seconds, one "
                f"fixed shot. Original fictional adult character "
                f"{role['name_fr']} ({role['name']}): {role['physique']}, "
                f"wearing {role['tenue']}. Setting: {role['lieu']}. "
                "Identity locked across the whole clip, natural skin, "
                "five fingers, no morphing, no text, no logo, no "
                "watermark, no resemblance to any real person."})
        out.append(model)
        if len(out) >= limit:
            break
    return out


def make_job(need, audit):
    """Job L3 prêt : prompt verbatim + grille atomes + portes QC."""
    grid = "\n".join(f"{i+1}. «{p}»"
                     for i, p in enumerate(HARVEST_GRID))
    if need["kind"] in ("face", "voice_atoms"):
        subject = need["key"]
        prompt = (
            f"Clip vertical 9:16, 10 s, plan fixe, personnage original "
            f"« {subject} » face caméra, identité verrouillée, bouche "
            "visible, lumière naturelle, aucun texte incrusté, aucun "
            "logo, aucune ressemblance avec une personne réelle.\n"
            "Il/elle dit EXACTEMENT ces répliques darija, dans l'ordre, "
            "une par respiration (grille de récolte d'atomes ShadowX) :\n"
            + grid +
            "\nSous-titres arabes intégrés = voix mot pour mot.")
    elif need["kind"] == "style_clip":
        prompt = (
            f"Premier clip du style « {need['key']} » : vertical 9:16, "
            "10 s, sujet original adulte, aucun texte, aucun logo, "
            "aucune marque, aucune plaque lisible, qualité pro, "
            "mouvement caméra stable.")
    else:
        prompt = (f"Répondre à la demande sans hit cache : "
                  f"« {need['key']} » — clip vertical 9:16, 10 s, "
                  "sujet original, aucun texte/logo/marque.")
    return {
        "job_id": "autolearn-" + need["id"].split("-", 1)[1],
        "need_id": need["id"], "kind": need["kind"], "key": need["key"],
        "level": "L3", "status": "awaiting_generation",
        "provider": "gemini-pro/flow (gratuit)", "paid": False,
        "published": False, "prompt": prompt,
        "harvest_grid": HARVEST_GRID if need["kind"] in
        ("face", "voice_atoms") else [],
        "inbox": f"inbox/autolearn-{need['id'].split('-', 1)[1]}.mp4",
        "qc_gates": QC_GATES,
        "after_generation": "déposer le MP4 dans inbox/, ingestion QC, "
                            "atomisation des répliques, entrée cache "
                            "seulement si GO",
    }


def _atomic(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2),
                   encoding="utf-8")
    tmp.replace(path)


def run_once(root=ROOT, max_jobs=5, state_path=None, out_dir=None):
    """Un cycle complet. Idempotent : aucun job/besoin en double."""
    root = Path(root)
    state_path = Path(state_path) if state_path else \
        root / "data/autolearn-needs.json"
    out_dir = Path(out_dir) if out_dir else root / "exports/autolearn"
    audit = audit_cache(root)
    needs = detect_needs(audit)
    models = propose_new_models(audit)
    state = _load(state_path, {"schema": "shadowx-autolearn-needs-1",
                                "needs": {}, "jobs": {}, "models": {}})
    new_jobs = []
    for need in needs:
        prev = state["needs"].get(need["id"], {})
        state["needs"][need["id"]] = {
            **need, "status": prev.get("status", "open"),
            "first_seen": prev.get("first_seen", now()),
            "last_seen": now(),
            "outcomes": prev.get("outcomes", [])}
    for model in models:
        state["models"].setdefault(model["id"],
                                   {**model, "proposed_at": now()})
    open_needs = [n for n in needs
                  if state["needs"][n["id"]]["status"] == "open"
                  and n["score"] >= AUTO_QUEUE_MIN_SCORE]
    for need in open_needs:
        if len(new_jobs) >= max_jobs:
            break
        job = make_job(need, audit)
        if job["job_id"] in state["jobs"]:
            continue  # déjà en file : jamais de doublon, jamais de boucle
        state["jobs"][job["job_id"]] = {**job, "created_at": now()}
        new_jobs.append(job)
    state["updated_at"] = now()
    state["audit"] = {k: v for k, v in audit.items()
                      if k not in ("known_text",)}
    _atomic(state_path, state)
    out_dir.mkdir(parents=True, exist_ok=True)
    queue = [j for j in state["jobs"].values()
             if j["status"] == "awaiting_generation"]
    queue.sort(key=lambda j: j["job_id"])
    _atomic(out_dir / "queue.json",
            {"generated_at": now(), "paid": False, "jobs": queue})
    lines = ["# ShadowX — besoins auto-appris + nouveaux modèles",
             f"\nCycle du {now()} · 0 € · rien publié · "
             f"budget {max_jobs} jobs/run\n",
             "## Audit cache",
             f"- Personnages : {audit['characters']} "
             f"({audit['characters_servable']} servables, bloqués : "
             f"{', '.join(audit['blocked_characters']) or 'aucun'})",
             f"- Candidats sans visage : "
             f"{', '.join(audit['candidate_faces']) or 'aucun'}",
             f"- Voix : {audit['voice_segments']} répliques, "
             f"{audit['word_atoms']} atomes",
             f"- Styles : {audit['styles']} "
             f"({len(audit['styles_without_go'])} sans clip GO)",
             f"- Réalisme GO : {audit['realism_go']}/"
             f"{audit['realism_total']} · jobs en attente : "
             f"{len(audit['jobs_awaiting'])} · demandes uniques sans "
             f"réponse : {len(audit['misses_unique'])}",
             "\n## Besoins priorisés"]
    for n in needs[:15]:
        st = state["needs"][n["id"]]["status"]
        lines.append(f"- [{n['score']}] {n['title']} ({st}) — {n['why']}")
    lines.append("\n## Nouveaux modèles proposés (candidats, jamais "
                 "servis avant QC GO)")
    for m in state["models"].values():
        lines.append(f"- {m['name_fr']} ({m['name']}) — {m['role']}")
    lines.append("\n## Jobs L3 en file (gratuit, paid=false)")
    for j in queue:
        lines.append(f"- {j['job_id']} · {j['kind']} · {j['key']} · "
                     f"{j['provider']} · dépôt {j['inbox']}")
    lines.append("\nLimite honnête : la boucle décide et prépare ; le "
                 "nouveau visage/la nouvelle réplique restent L3 "
                 "Gemini/Flow gratuit + ingestion QC. Aucun pixel "
                 "généré localement.")
    (out_dir / "BESOINS.md").write_text("\n".join(lines) + "\n",
                                        encoding="utf-8")
    journal = root / "data/autolearn-events.jsonl"
    journal.parent.mkdir(parents=True, exist_ok=True)
    with journal.open("a", encoding="utf-8") as f:
        f.write(json.dumps({"at": now(), "needs": len(needs),
                            "new_jobs": [j["job_id"] for j in new_jobs],
                            "models": list(state["models"])},
                           ensure_ascii=False) + "\n")
    return {"audit": audit, "needs": needs, "models": models,
            "new_jobs": new_jobs, "queue": queue,
            "state_path": str(state_path),
            "report": str(out_dir / "BESOINS.md")}


def record_outcome(need_id, verdict, defect_code=None, root=ROOT,
                   state_path=None, learn=False):
    """Verdict GO/défaut : ferme ou rouvre le besoin, apprend la règle."""
    root = Path(root)
    state_path = Path(state_path) if state_path else \
        root / "data/autolearn-needs.json"
    state = _load(state_path, None)
    if not state or need_id not in state.get("needs", {}):
        raise ValueError(f"besoin inconnu: {need_id}")
    need = state["needs"][need_id]
    need["outcomes"].append({"at": now(), "verdict": verdict,
                             "defect_code": defect_code})
    need["status"] = "done" if verdict.upper() == "GO" else "open"
    for job in state["jobs"].values():
        if job["need_id"] == need_id:
            job["status"] = "done" if verdict.upper() == "GO" \
                else "awaiting_generation"
    _atomic(state_path, state)
    learned = None
    if defect_code and learn:
        from shadowx_learn import record_event
        learned = record_event(
            "feedback", {"defect_code": defect_code,
                         "severity": "critical", "source": "autolearn",
                         "summary": f"défaut sur besoin {need['kind']}"})
    return {"need": need, "learned": bool(learned)}


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="ShadowX auto-apprentissage besoins/modèles (0 €)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("audit")
    r = sub.add_parser("run")
    r.add_argument("--max-jobs", type=int, default=5)
    o = sub.add_parser("outcome")
    o.add_argument("need_id")
    o.add_argument("verdict", choices=["GO", "NO-GO"])
    o.add_argument("--defect", default=None)
    o.add_argument("--learn", action="store_true")
    args = ap.parse_args(argv)
    if args.cmd == "audit":
        print(json.dumps(audit_cache(), ensure_ascii=False, indent=2))
    elif args.cmd == "run":
        res = run_once(max_jobs=args.max_jobs)
        print(f"besoins={len(res['needs'])} "
              f"nouveaux_jobs={len(res['new_jobs'])} "
              f"file={len(res['queue'])} modeles="
              f"{len(res['models'])} rapport={res['report']}")
        for n in res["needs"][:8]:
            print(f"  [{n['score']}] {n['title']}")
    else:
        print(record_outcome(args.need_id, args.verdict, args.defect,
                             learn=args.learn)["need"]["status"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
