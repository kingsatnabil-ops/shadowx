#!/usr/bin/env python3
"""ShadowX 2.0 Phase 1 — Memory Core.

Principe (ChatGPT, appliqué 26 déc. 2026) : le cache n'est PAS un stock
de morceaux à remonter. C'est une mémoire de références vérifiées
(identités, voix, décors, dialogues, historique) qui sert à planifier
puis générer de NOUVELLES scènes avec un modèle génératif. Un montage
ou un composite ne doit jamais être présenté comme une génération.

Local, 0 EUR, rien publié. Aucun GPU payant : les jobs Wan sont
préparés pour Kaggle/Colab gratuits, disponibilité non garantie.
"""
import argparse, hashlib, json, sqlite3, subprocess, sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
MEMORY = DATA / "memory"
DB_PATH = DATA / "shadowx.db"
STATUSES = ("verified", "approved", "inferred", "unknown", "rejected")

# Quality Gate /100 (seuils ShadowX 2.0) : tout axe sous seuil = rejet,
# tout défaut critique = rejet quel que soit le total.
QUALITY_THRESHOLDS = {
    "identity": 85,       # visage/tenue = référence cache
    "scene_logic": 90,    # pose assise, échelle, regards, interaction
    "anatomy": 85,        # mains 5 doigts, membres, morphing
    "temporal": 85,       # continuité, pas de flicker/morphing fond
    "dialogue": 100,      # voix = sous-titre exact, rien d'autre dit
    "audio": 90,          # -14 LUFS ±0,5, TP ≤ -1,5, écart A/V ≤ 0,04 s
    "total": 88,
}
CRITICAL_DEFECTS = ("montage_called_generation", "composite_called_generation",
                    "caption_on_absent_character", "wrong_subtitle_terms",
                    "replaced_person_still_present", "protected_character")

SCHEMA = """
CREATE TABLE IF NOT EXISTS entities(
  id TEXT PRIMARY KEY, kind TEXT NOT NULL, name TEXT NOT NULL,
  status TEXT NOT NULL CHECK(status IN
    ('verified','approved','inferred','unknown','rejected')),
  card_path TEXT, created_at TEXT NOT NULL, updated_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS facts(
  id INTEGER PRIMARY KEY, entity_id TEXT NOT NULL REFERENCES entities(id),
  key TEXT NOT NULL, value TEXT NOT NULL,
  status TEXT NOT NULL CHECK(status IN
    ('verified','approved','inferred','unknown','rejected')),
  source TEXT NOT NULL, UNIQUE(entity_id, key));
CREATE TABLE IF NOT EXISTS "references"(
  id INTEGER PRIMARY KEY, entity_id TEXT NOT NULL REFERENCES entities(id),
  kind TEXT NOT NULL, path TEXT NOT NULL, sha256 TEXT NOT NULL,
  source_clip TEXT NOT NULL, at_s REAL, status TEXT NOT NULL CHECK(status IN
    ('verified','approved','inferred','unknown','rejected')),
  UNIQUE(entity_id, kind, sha256));
CREATE TABLE IF NOT EXISTS generation_history(
  id INTEGER PRIMARY KEY, at TEXT NOT NULL, kind TEXT NOT NULL,
  label TEXT NOT NULL, verdict TEXT NOT NULL, detail TEXT NOT NULL,
  published INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS scene_plans(
  id TEXT PRIMARY KEY, at TEXT NOT NULL, title TEXT NOT NULL,
  plan_json TEXT NOT NULL, status TEXT NOT NULL CHECK(status IN
    ('verified','approved','inferred','unknown','rejected')));
CREATE TABLE IF NOT EXISTS quality_evaluations(
  id INTEGER PRIMARY KEY, at TEXT NOT NULL, subject TEXT NOT NULL,
  scores_json TEXT NOT NULL, total REAL NOT NULL, verdict TEXT NOT NULL,
  reasons_json TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS jobs(
  id TEXT PRIMARY KEY, at TEXT NOT NULL, kind TEXT NOT NULL,
  provider TEXT NOT NULL, status TEXT NOT NULL, payload_json TEXT NOT NULL,
  paid INTEGER NOT NULL DEFAULT 0 CHECK(paid=0));
"""

def _now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")

def _sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def connect(db_path=DB_PATH):
    Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(db_path)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys=ON")
    con.executescript(SCHEMA)
    return con

# --- Fiches mémoire (source de vérité lisible, synchronisées en DB) ---
CARDS = {
 "kardouch": {
  "id": "kardouch", "kind": "character", "name": "Kardouch",
  "status": "verified",
  "identity": {"origin": "personnage original fictif ShadowX",
    "outfit": "chemise rayée rouge/blanc, tablier vert, casquette beige",
    "role": "vendeur de jus d'orange, drôle et malin",
    "traits": ["drôle", "malin", "chaleureux"]},
  "voice": {"language": "darija marocaine", "tts": "ar-MA-JamalNeural",
    "verified_lines": ["أنا كاردوش، أحسن جوس دورونج في المدينة",
                       "جرّبو، غادي ترجعو!"]},
  "source_clip": "exports/sketchs-cache-only/sketch-kardouch/sketch-kardouch-9x16.mp4",
  "source_report": "exports/sketchs-cache-only/sketch-kardouch/rapport.json",
  "qc": {"verdict": "GO", "loudness_lufs": -14.03},
  "unknowns": ["pose assise jamais vue dans le cache (debout au stand)"],
  "rejected": ["composite debout géant derrière la table (26 déc. 2026)"]},
 "family": {
  "id": "family", "kind": "group", "name": "Famille égyptienne",
  "status": "verified",
  "members": [
    {"id": "mother", "role": "mère, robe maison colorée", "status": "verified"},
    {"id": "grandmother", "role": "grand-mère, foulard clair", "status": "verified"},
    {"id": "son", "role": "fils adolescent, t-shirt", "status": "verified"},
    {"id": "father", "role": "père, chemise à carreaux",
     "status": "verified", "note": "à remplacer par Kardouch dans la scène 2.0"}],
  "voice": {"language": "dialecte égyptien",
    "verified_lines": ["يا جماعة، مين أكل آخر حتة كنافة؟",
                       "أنا يا حبيبي، دي كانت مستنياني",
                       "تتكسف؟ نطلب كنافة تانية!"]},
  "source_clip": "exports/sketch-famille-egyptienne/sketch-famille-egyptienne-9x16.mp4",
  "source_report": "exports/sketch-famille-egyptienne/rapport.json",
  "qc": {"verdict": "GO", "loudness_lufs": -14.02},
  "unknowns": ["noms des membres (jamais dits à l'écran)"],
  "rejected": []},
 "living_room": {
  "id": "living_room", "kind": "location", "name": "Salon au Caire",
  "status": "verified",
  "description": "salon chaleureux le soir, table basse thé et كنافة, "
                 "lumière chaude de lampe, canapé famille",
  "source_clip": "exports/sketch-famille-egyptienne/sketch-famille-egyptienne-9x16.mp4",
  "camera": "fixe hauteur des yeux, cadrage taille-haut, 9:16",
  "unknowns": ["géométrie exacte hors champ"],
  "rejected": ["fond qui morphe (défaut source Kardouch 17,85 s, exclu)"]},
}

HISTORY_SEED = [
 ("ingest", "Kardouch clip GO cache", "GO",
  "segment 10,175-17,80 s isolé, QC 0/0/0, -14,03 LUFS"),
 ("ingest", "Famille égyptienne clip GO cache", "GO",
  "QC 0/0/0, -14,02 LUFS, sous-titres exacts couverture 100%"),
 ("montage", "Famille + Kardouch remontage", "REJECTED",
  "rejet Nabil 26 déc. 2026 : même vidéo, pas régénération"),
 ("composite", "Kardouch segmentation dans salon", "REJECTED",
  "rejet Nabil 26 déc. 2026 : pas logique, génération n'a rien fait"),
]

def extract_references(root=ROOT):
    """Frames de référence depuis les clips GO (jamais de la quarantaine)."""
    refs_dir = MEMORY / "references"
    refs_dir.mkdir(parents=True, exist_ok=True)
    jobs = [("kardouch", CARDS["kardouch"]["source_clip"], [1.0, 3.0, 5.0]),
            ("family", CARDS["family"]["source_clip"], [1.0, 4.0, 7.0]),
            ("living_room", CARDS["living_room"]["source_clip"], [2.0, 5.0])]
    out = []
    for entity, clip, times in jobs:
        src = root / clip
        if not src.exists():
            raise FileNotFoundError(f"clip GO absent: {clip}")
        for t in times:
            dst = refs_dir / f"{entity}-{t:.0f}s.jpg"
            r = subprocess.run(
                ["ffmpeg", "-y", "-v", "error", "-ss", str(t), "-i", str(src),
                 "-frames:v", "1", "-q:v", "3", str(dst)],
                capture_output=True, text=True)
            if r.returncode or not dst.exists() or dst.stat().st_size == 0:
                raise RuntimeError(f"extraction référence échouée {dst}: {r.stderr}")
            out.append({"entity_id": entity, "kind": "frame",
                        "path": str(dst.relative_to(root)),
                        "sha256": _sha(dst), "source_clip": clip, "at_s": t,
                        "status": "verified"})
    return out

def init_memory(root=ROOT, db_path=DB_PATH, extract=True):
    MEMORY.mkdir(parents=True, exist_ok=True)
    refs = extract_references(root) if extract else []
    con = connect(db_path)
    now = _now()
    for card in CARDS.values():
        p = MEMORY / f"{card['id']}.json"
        p.write_text(json.dumps(card, ensure_ascii=False, indent=1),
                     encoding="utf-8")
        con.execute(
            "INSERT INTO entities VALUES(?,?,?,?,?,?,?) "
            "ON CONFLICT(id) DO UPDATE SET status=excluded.status,"
            "card_path=excluded.card_path,updated_at=excluded.updated_at",
            (card["id"], card["kind"], card["name"], card["status"],
             str(p.relative_to(root)), now, now))
        facts = [("identity", json.dumps(card.get("identity") or
                                          card.get("members") or
                                          card.get("description"),
                                          ensure_ascii=False),
                  "verified", card.get("source_report","memory_core")),
                 ("source_clip", card["source_clip"], "verified",
                  card.get("source_report","memory_core"))]
        for u in card.get("unknowns", []):
            facts.append((f"unknown:{u[:40]}", u, "unknown", "memory_core"))
        for rj in card.get("rejected", []):
            facts.append((f"rejected:{rj[:40]}", rj, "rejected",
                          "retour Nabil 26 déc. 2026"))
        con.executemany(
            "INSERT INTO facts(entity_id,key,value,status,source) "
            "VALUES(?,?,?,?,?) ON CONFLICT(entity_id,key) DO UPDATE SET "
            "value=excluded.value,status=excluded.status",
            [(card["id"], k, v, s, src) for k, v, s, src in facts])
    con.executemany(
        'INSERT OR IGNORE INTO "references"'
        "(entity_id,kind,path,sha256,source_clip,at_s,status) "
        "VALUES(?,?,?,?,?,?,?)",
        [(r["entity_id"], r["kind"], r["path"], r["sha256"],
          r["source_clip"], r["at_s"], r["status"]) for r in refs])
    if con.execute("SELECT COUNT(*) FROM generation_history").fetchone()[0] == 0:
        con.executemany(
            "INSERT INTO generation_history(at,kind,label,verdict,detail) "
            "VALUES(?,?,?,?,?)",
            [(now, k, l, v, d) for k, l, v, d in HISTORY_SEED])
    con.commit()
    counts = {t: con.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
              for t in ("entities", "facts", '"references"',
                        "generation_history")}
    con.close()
    return {"db": str(db_path), "cards": sorted(CARDS),
            "references": len(refs), "counts": counts}

# --- Scene Planner structuré, dialogue verrouillé ---
LOCKED_DIALOGUE = [
 {"speaker": "mother", "language": "ar-EG",
  "text": "يا جماعة، مين أكل آخر حتة كنافة؟", "at_s": [0.3, 2.8]},
 {"speaker": "kardouch", "language": "ar-MA",
  "text": "أنا كاردوش، جبت ليكم جوس دورونج بلاصتها!", "at_s": [3.1, 6.0]},
 {"speaker": "grandmother", "language": "ar-EG",
  "text": "كاردوش كسب، نطلب كنافة تانية!", "at_s": [6.3, 8.8]}]

def plan_scene(title="Famille égyptienne + Kardouch assis"):
    """Plan structuré : la génération reçoit des contraintes, pas un vœu."""
    plan = {
     "id": "scene-famille-kardouch-2.0", "title": title,
     "status": "approved", "format": {"aspect": "9:16", "duration_s": 10,
                                      "fps": 24, "width": 1080, "height": 1920},
     "location": "living_room",
     "cast": [
       {"entity": "mother", "position": "canapé gauche, assise",
        "eyeline": "vers Kardouch"},
       {"entity": "kardouch", "position": "canapé centre, ASSIS à hauteur "
        "famille, remplace le père (père absent)", "eyeline": "vers la mère "
        "puis grand-mère", "outfit_locked": CARDS["kardouch"]["identity"]["outfit"]},
       {"entity": "grandmother", "position": "canapé droite, assise",
        "eyeline": "vers Kardouch"},
       {"entity": "son", "position": "fauteuil côté, assis, rit à la fin",
        "eyeline": "vers Kardouch"}],
     "dialogue_locked": LOCKED_DIALOGUE,
     "dialogue_rule": "exactement ces 3 répliques, rien d'autre; "
                      "sous-titres arabes = voix mot pour mot",
     "camera": "fixe hauteur des yeux, taille-haut, aucun zoom brutal",
     "invariants": ["père absent", "Kardouch assis même échelle que famille",
                    "regards vers interlocuteurs", "mains 5 doigts",
                    "aucun texte incrusté", "aucun logo",
                    "continuité visages/tenues", "fin rire famille 1 s"],
     "references": ["data/memory/references/kardouch-*.jpg",
                    "data/memory/references/family-*.jpg",
                    "data/memory/references/living_room-*.jpg"],
     "generation": {"kind": "model_generation_only",
                    "montage_allowed": False, "composite_allowed": False,
                    "providers_free": ["wan-kaggle", "wan-colab"],
                    "paid_gpu": False},
     "quality_gate": QUALITY_THRESHOLDS}
    con = connect()
    con.execute("INSERT INTO scene_plans VALUES(?,?,?,?,?) "
                "ON CONFLICT(id) DO UPDATE SET plan_json=excluded.plan_json,"
                "status=excluded.status",
                (plan["id"], _now(), title,
                 json.dumps(plan, ensure_ascii=False), plan["status"]))
    con.commit(); con.close()
    return plan

def wan_prompt(plan):
    lines = " / ".join(f"{d['speaker']}: «{d['text']}»"
                        for d in plan["dialogue_locked"])
    return ("Photorealistic vertical 9:16 video, 10 seconds, one stable shot, "
      "warm Cairo living room at night, low table with tea and kunafa. "
      "Egyptian family seated on sofa: mother in colorful house dress left, "
      "Kardouch seated center at same height/scale as family (Moroccan man, "
      "red-white striped shirt, green apron, beige cap, big smile) replacing "
      "the father who is absent, grandmother in light scarf right, teenage "
      "son in t-shirt side chair. Everyone seated, eyelines toward each "
      "other, real skin, correct hands 5 fingers, no morphing, identity and "
      "outfits locked to reference images. Dialogue exactly, nothing else: "
      + lines + ". End: whole family laughs 1 second. "
      "No subtitles, no on-screen text, no logo, no watermark.")

def prepare_wan_job(plan=None, provider="wan-kaggle"):
    """Job prêt pour GPU gratuit Kaggle/Colab. Rien lancé, rien payé."""
    plan = plan or plan_scene()
    if provider not in ("wan-kaggle", "wan-colab"):
        raise ValueError("provider gratuit seulement: wan-kaggle|wan-colab")
    payload = {"plan_id": plan["id"], "provider": provider, "paid": False,
      "model": "Wan2.2 TI2V-5B int8 (recette prouvée Colab T4 15 déc. 2026)",
      "known_limits": "832x480, ~15 min/clip sur T4, image sombre possible, "
                      "identité Kardouch assis non prouvée, quota gratuit "
                      "Kaggle/Colab non garanti (vérification téléphone "
                      "Kaggle en attente au 26 déc. 2026)",
      "prompt": wan_prompt(plan),
      "negative": "standing giant, wrong scale, father present, extra people, "
                  "morphing face, extra fingers, text, logo, watermark, "
                  "subtitles burned in",
      "references": plan["references"],
      "dialogue_locked": plan["dialogue_locked"],
      "post": "ingest ShadowX: transcription contre-vérifiée, sous-titres "
              "arabes exacts voix=sous-titre, export 1080x1920 -14 LUFS, "
              "Quality Gate /100, NO-GO = quarantaine"}
    job_dir = MEMORY / "jobs"; job_dir.mkdir(parents=True, exist_ok=True)
    job = {"id": f"job-{plan['id']}-{provider}", "kind": "wan_generation",
           "provider": provider, "status": "prepared_not_launched",
           "payload": payload}
    (job_dir / f"{job['id']}.json").write_text(
        json.dumps(job, ensure_ascii=False, indent=1), encoding="utf-8")
    (job_dir / f"{job['id']}.py").write_text(
        '# Job Wan gratuit Kaggle/Colab — à lancer MANUELLEMENT par Nabil/\n'
        '# assistant dans le notebook, aucun GPU payant, rien publié.\n'
        '# Recette: Wan2GP headless, int8, profil Low RAM, sdpa, fp16,\n'
        '# 832x480, 121 frames, 30 steps, guidance 5, flow_shift 5.\n'
        f'PROMPT = {payload["prompt"]!r}\n'
        f'NEGATIVE = {payload["negative"]!r}\n'
        f'REFERENCES = {payload["references"]!r}\n'
        'print("Prêt: uploader les références, générer, télécharger le clip,")\n'
        'print("puis ingest ShadowX + Quality Gate. Ne rien publier.")\n',
        encoding="utf-8")
    con = connect()
    con.execute("INSERT INTO jobs VALUES(?,?,?,?,?,?,0) "
                "ON CONFLICT(id) DO UPDATE SET status=excluded.status,"
                "payload_json=excluded.payload_json",
                (job["id"], _now(), job["kind"], provider, job["status"],
                 json.dumps(payload, ensure_ascii=False)))
    con.commit(); con.close()
    return job

# --- Quality Gate /100 ---
def quality_gate(scores, defects=(), subject="clip", record=True):
    reasons = []
    for d in defects:
        if d in CRITICAL_DEFECTS:
            reasons.append(f"défaut critique: {d}")
    total_axes = [k for k in QUALITY_THRESHOLDS if k != "total"]
    for axis in total_axes:
        if axis not in scores:
            reasons.append(f"axe non mesuré: {axis} (mesure absente = rejet)")
        elif scores[axis] < QUALITY_THRESHOLDS[axis]:
            reasons.append(f"{axis} {scores[axis]}/100 < seuil "
                           f"{QUALITY_THRESHOLDS[axis]}")
    measured = [scores[a] for a in total_axes if a in scores]
    total = round(sum(measured) / len(total_axes), 1) if measured else 0.0
    if total < QUALITY_THRESHOLDS["total"]:
        reasons.append(f"total {total}/100 < seuil {QUALITY_THRESHOLDS['total']}")
    verdict = "GO" if not reasons else "NO-GO"
    result = {"subject": subject, "scores": scores, "total": total,
              "thresholds": QUALITY_THRESHOLDS, "verdict": verdict,
              "reasons": reasons}
    if record and DB_PATH.exists():
        con = connect()
        con.execute("INSERT INTO quality_evaluations"
                    "(at,subject,scores_json,total,verdict,reasons_json) "
                    "VALUES(?,?,?,?,?,?)",
                    (_now(), subject, json.dumps(scores), total, verdict,
                     json.dumps(reasons, ensure_ascii=False)))
        con.execute("INSERT INTO generation_history"
                    "(at,kind,label,verdict,detail) VALUES(?,?,?,?,?)",
                    (_now(), "quality_gate", subject, verdict,
                     f"total {total}/100; " + ("; ".join(reasons) or "seuils OK")))
        con.commit(); con.close()
    return result

def status():
    if not DB_PATH.exists():
        return {"ok": False, "detail": "shadowx.db absent, lancer init"}
    con = connect()
    counts = {t: con.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
              for t in ("entities", "facts", '"references"',
                        "generation_history", "scene_plans",
                        "quality_evaluations", "jobs")}
    by_status = dict(con.execute(
        "SELECT status,COUNT(*) FROM facts GROUP BY status").fetchall())
    con.close()
    cards = sorted(p.name for p in MEMORY.glob("*.json"))
    ok = (counts["entities"] >= 3 and counts['"references"'] >= 8
          and {"kardouch.json", "family.json", "living_room.json"} <= set(cards))
    return {"ok": ok, "db": str(DB_PATH), "counts": counts,
            "facts_by_status": by_status, "cards": cards,
            "thresholds": QUALITY_THRESHOLDS, "paid_gpu": False,
            "published": False}

def main(argv=None):
    ap = argparse.ArgumentParser(description="ShadowX 2.0 Memory Core")
    ap.add_argument("cmd", choices=["init", "plan", "job", "gate", "status"])
    ap.add_argument("--provider", default="wan-kaggle")
    ap.add_argument("--scores", help="JSON scores /100 pour gate")
    a = ap.parse_args(argv)
    if a.cmd == "init":
        out = init_memory()
    elif a.cmd == "plan":
        out = plan_scene()
    elif a.cmd == "job":
        out = prepare_wan_job(provider=a.provider)
    elif a.cmd == "gate":
        out = quality_gate(json.loads(a.scores or "{}"))
    else:
        out = status()
    print(json.dumps(out, ensure_ascii=False, indent=1))
    return 0 if out.get("ok", out.get("verdict") != "NO-GO") else 1

if __name__ == "__main__":
    sys.exit(main())
