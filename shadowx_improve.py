#!/usr/bin/env python3
"""ShadowX — améliorations v3 (21 déc. 2026), local gratuit, rien publié.

Gains vs v1/v2 :
1. Analyse qualité : détection de coupes ADAPTATIVE en 1 passe 480p avec
   scores de scène (avant : seuil fixe 0,35 pleine résolution = 0 coupe
   trouvée sur un spot fondu de 20 s), fusion segments <0,8 s, palette
   3 couleurs/segment, luminosité, silences audio, score qualité /100.
2. Recomposition qualité : loudnorm -14 LUFS / TP -1,5, overlays en
   zones sûres avec fond, aperçu JPG, vérification sortie (durée,
   loudness) rapportée. Aucun fondu d'ouverture (1re frame pleine).
3. Hit amélioré : lookup fichier mère avec synonymes FR + racinisation
   légère + score Jaccard + top 3 classés ; un hit n'est SERVABLE que
   si droits approuvés, sinon hit_bloque_droits (avant : hit aveugle).
4. Droits : révocation propagée (index mère partagé + bibliothèque
   commune purgés), fichier d'attribution généré par export.
5. Fichier mère : audit pointeurs manquants, classement qualité des
   entrées (usages + droits + partagé), jamais de suppression auto.
6. Multi-agents : registre/stats par agent (lookups, hits, sessions).
Commandes: analyze2, recompose2, lookup2, audit, agents, revoke-propagate, demo
"""
import argparse, json, re, subprocess, sys, time
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
DATA = HERE.parent / "data" if HERE.name == "src" else HERE / "data"
EXPORTS = (HERE.parent if HERE.name == "src" else HERE) / "exports"
sys.path.insert(0, str(HERE))
from shadowx_v2 import norm, canonical_key
import shadowx_analyze as az
import shadowx_mother as mother
import shadowx_rights as rights

# ---------- 1. Analyse qualité ----------
def scene_scores(path, floor=0.015):
    """1 passe 480p : [(temps, score)] des pics de scène."""
    r = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(path), "-filter:v",
                        f"scale=480:-2,select='gt(scene,{floor})',metadata=print",
                        "-f", "null", "-"], capture_output=True, text=True)
    out, t = [], None
    for line in r.stderr.splitlines():
        m = re.search(r"pts_time:([0-9.]+)", line)
        if m: t = float(m.group(1))
        m = re.search(r"lavfi\.scene_score=([0-9.]+)", line)
        if m and t is not None: out.append((round(t, 3), float(m.group(1))))
    return out

def adaptive_cuts(path, dur, min_seg=0.8):
    """Seuil adaptatif : garde les pics >= max(0,03 ; 40% du pic max),
    fusionne les pics proches (garde le plus fort), segments >= min_seg."""
    scores = scene_scores(path)
    if not scores: return [], {"scores": 0, "threshold": None}
    peak = max(s for _, s in scores)
    thr = max(0.03, 0.4 * peak)
    cand = [(t, s) for t, s in scores if s >= thr and min_seg <= t <= dur - min_seg]
    cand.sort(key=lambda x: -x[1])
    kept = []
    for t, s in cand:
        if all(abs(t - k) >= min_seg for k in kept): kept.append(t)
    return sorted(kept), {"scores": len(scores), "peak": round(peak, 4),
                            "threshold": round(thr, 4)}

def merge_short(bounds, min_seg=0.8):
    if not bounds: return []
    if len(bounds) == 1: return [bounds[0], bounds[0]]
    out = [bounds[0]]
    for b in bounds[1:-1]:
        if b - out[-1] >= min_seg: out.append(b)
    out.append(bounds[-1])
    if len(out) > 2 and out[-1] - out[-2] < min_seg: out.pop(-2)
    return out

def palette(path, t, n=3):
    tmp = Path("/tmp") / f"sx-pal-{abs(hash((str(path), t))) % 10**8}.png"
    subprocess.run(["ffmpeg", "-v", "error", "-ss", str(t), "-i", str(path),
                    "-frames:v", "1", "-vf", "scale=160:-2", "-y", str(tmp)],
                   capture_output=True)
    try:
        from PIL import Image
        im = Image.open(tmp).convert("RGB")
        small = im.resize((40, 40))
        px = list(small.getdata())
        bright = round(sum(sum(p) / 3 for p in px) / len(px) / 255, 3)
        q = im.quantize(colors=n).convert("RGB")
        cols = Counter(q.resize((60, 60)).getdata()).most_common(n)
        return {"palette": ["#%02x%02x%02x" % c for c, _ in cols],
                "brightness": bright}
    except Exception:
        return {"palette": [], "brightness": None}
    finally:
        tmp.unlink(missing_ok=True)

def silences(path):
    r = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(path), "-vn",
                        "-af", "silencedetect=noise=-40dB:d=0.6", "-f", "null", "-"],
                       capture_output=True, text=True)
    starts = [float(x) for x in re.findall(r"silence_start: ([0-9.]+)", r.stderr)]
    ends = [float(x) for x in re.findall(r"silence_end: ([0-9.]+)", r.stderr)]
    return [{"start_s": s, "end_s": e} for s, e in zip(starts, ends)]

def quality_score(a):
    score, notes = 0, []
    if a.get("width", 0) >= 720: score += 25
    else: notes.append("résolution <720p")
    lu = a.get("loudness", {}).get("lufs")
    if lu is not None and -16.5 <= lu <= -13: score += 25
    elif lu is not None: score += 10; notes.append(f"loudness {lu} LUFS hors cible -14")
    else: notes.append("pas d'audio mesuré")
    if a.get("rhythm", {}).get("segments", 0) >= 3: score += 25
    elif a.get("rhythm", {}).get("segments", 0) == 2: score += 12
    else: notes.append("1 seul segment détecté")
    if a.get("texts"): score += 25
    else: notes.append("aucun texte (fournir --texts, jamais inventé)")
    return {"score_100": score, "notes": notes}

def analyze2(path, **kw):
    """Analyse v1 enrichie : coupes adaptatives, palette, silences, qualité."""
    a = az.analyze(path, **kw)
    cuts, diag = adaptive_cuts(path, a["duration_s"])
    bounds = merge_short([0.0] + cuts + [a["duration_s"]])
    segs = []
    for i in range(len(bounds) - 1):
        s, e = bounds[i], bounds[i + 1]
        pal = palette(path, (s + e) / 2)
        segs.append({"index": i, "start_s": s, "end_s": e,
                     "duration_s": round(e - s, 3),
                     "role": "hook" if i == 0 else ("cta" if i == len(bounds) - 2 else "demo"),
                     "color": pal["palette"][0] if pal["palette"] else None,
                     "palette": pal["palette"], "brightness": pal["brightness"]})
    a["segments"] = segs
    a["rhythm"] = {"cuts_s": cuts, "segments": len(segs),
                   "avg_segment_s": round(a["duration_s"] / len(segs), 2),
                   "cuts_per_min": round(len(cuts) / a["duration_s"] * 60, 1),
                   "detection": diag}
    a["silences"] = silences(path) if a["has_audio"] else []
    a["quality"] = quality_score(a)
    a["schema"] = "shadowx-analysis-v2"
    Path(a["analysis_file"]).write_text(
        json.dumps(a, ensure_ascii=False, indent=2), encoding="utf-8")
    return a

# ---------- 2. Recomposition qualité ----------
def recompose2(analysis, out, brand="", price="", text="", fmt="9:16"):
    """Recompose v1 + loudnorm -14, zones sûres, aperçu, vérif sortie."""
    cat = rights.load_catalog()
    chk = rights.export_check(cat, [analysis["asset_id"]])
    if not chk["export_allowed"]:
        raise SystemExit(f"EXPORT BLOQUE droits: {chk}")
    w, h = az.FORMATS[fmt]
    src, inputs, fc = analysis["file"], [], []
    for s in analysis["segments"]:
        inputs += ["-ss", str(s["start_s"]), "-t", str(s["duration_s"]), "-i", src]
    n = len(analysis["segments"])
    for i in range(n):
        fc.append(f"[{i}:v]scale={w}:{h}:force_original_aspect_ratio=increase,"
                  f"crop={w}:{h},fps=30,setsar=1[v{i}]")
    fc.append("".join(f"[v{i}]" for i in range(n)) + f"concat=n={n}:v=1:a=0[vc]")
    # Zones sûres Reels/TikTok : haut 12%, bas 20% évités pour le texte
    overlays, y = [], int(h * 0.13)
    for label in [brand, text, price]:
        if label:
            overlays.append(
                f"drawtext=text='{az.esc(label)}':fontsize={max(40, w // 16)}:"
                f"fontcolor=white:box=1:boxcolor=black@0.45:boxborderw=18:"
                f"x=(w-text_w)/2:y={y}")
            y += max(64, w // 11)
    fc.append("[vc]" + (",".join(overlays) if overlays else "null") + "[vout]")
    # Audio : piste COMPLÈTE en entrée supplémentaire (sinon -shortest
    # tronquait à la durée du 1er segment — bug v1/v3 corrigé)
    if analysis["has_audio"]: inputs += ["-i", src]
    cmd = ["ffmpeg", "-v", "error", "-y"] + inputs + [
        "-filter_complex", ";".join(fc), "-map", "[vout]"]
    if analysis["has_audio"]:
        cmd += ["-map", f"{n}:a", "-af", "loudnorm=I=-14:TP=-1.5:LRA=11",
                "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
                "-t", str(analysis["duration_s"])]
    cmd += ["-c:v", "libx264", "-preset", "veryfast", "-crf", "19",
            "-x264-params", "subme=1",  # rendu rapide, voir RENDU-RAPIDE.md
            "-pix_fmt", "yuv420p", str(out)]
    az.run(cmd)
    info = az.probe(out)
    preview = Path(out).with_suffix(".jpg")
    subprocess.run(["ffmpeg", "-v", "error", "-ss", "0.5", "-i", str(out),
                    "-frames:v", "1", "-y", str(preview)], capture_output=True)
    return {"file": str(out), "preview": str(preview),
            "duration_s": float(info["format"]["duration"]),
            "loudness": az.loudness(out) if analysis["has_audio"] else {},
            "attribution": chk.get("credits_generique", []), "gpu_used": 0}

# ---------- 3. Hit amélioré ----------
SYNONYMS = {"bijou": "bijoux", "colliers": "collier", "bracelets": "bracelet",
            "cadeaux": "cadeau", "etrenne": "etrennes", "promo": "promotion",
            "reduction": "promotion", "solde": "promotion", "boutiques": "boutique",
            "videos": "video", "enfants": "enfant", "musiques": "musique",
            "restaurants": "restaurant", "resto": "restaurant"}
STOP = {"le", "la", "les", "de", "des", "du", "un", "une", "pour", "avec", "et", "a"}

def tokens(s):
    out = set()
    for w in norm(s).split():
        w = SYNONYMS.get(w, w)
        if len(w) > 3 and w.endswith("s"): w = w[:-1]
        if w not in STOP and len(w) > 1: out.add(w)
    return out

def lookup2(query, mother_data=None, top=3):
    m = mother_data or mother.load_mother()
    qt = tokens(query)
    ranked = []
    for e in m["entries"]:
        hay = tokens(" ".join([e["title_fr"], e["category"],
                               " ".join(e["keywords"]),
                               " ".join(e["template_ids"])]))
        inter = len(qt & hay)
        if not inter: continue
        jaccard = inter / len(qt | hay) if qt | hay else 0
        coverage = inter / len(qt) if qt else 0
        ranked.append((round(0.6 * coverage + 0.4 * jaccard, 3), coverage, e))
    ranked.sort(key=lambda x: -x[0])
    best = ranked[0] if ranked else None
    hit = bool(best and best[1] >= 0.5)
    servable = bool(hit and best[2]["rights"].get("status") == "approuve"
                    and best[2]["rights"].get("class") != "Bloque")
    return {"query": query, "hit": hit, "servable": servable,
            "hit_bloque_droits": bool(hit and not servable),
            "score": best[0] if best else 0,
            "top": [{"score": s, "coverage": round(c, 2),
                     "title_fr": e["title_fr"], "category": e["category"],
                     "rights": e["rights"], "template_ids": e["template_ids"]}
                    for s, c, e in ranked[:top]],
            "next": ("personnaliser, coût GPU 0" if servable else
                     "hit mais droits à revoir avant export" if hit else
                     "MISS : générer une fois puis register-generation")}

# ---------- 4. Droits : révocation propagée ----------
def revoke_propagate(asset_id, shared_id=""):
    """Révoque l'asset et purge toute trace partagée (mère + commune)."""
    cat = rights.load_catalog()
    a = rights.current(cat, asset_id)[0]
    if not a:
        raise SystemExit(f"REFUS révocation: asset inconnu {asset_id}")
    if a["status"] == "approuve":
        rights.transition(cat, asset_id, "revoque", note="révocation propagée v3")
        rights.save_catalog(cat)
    purged = {"mother_shared": 0, "common": 0}
    m = mother.load_mother()
    for e in m["entries"]:
        if e.get("shared") and (not shared_id or
                                e["shared"].get("shared_id") == shared_id):
            if shared_id: e["shared"] = None; purged["mother_shared"] += 1
    if purged["mother_shared"]:
        m["stats"] = mother.compute_stats(m)
        mother.save_atomic(m, mother.MOTHER)
        mother.share(m)
    cp = DATA / "common-library.json"
    if cp.exists() and shared_id:
        lib = json.loads(cp.read_text(encoding="utf-8"))
        before = len(lib["entries"])
        lib["entries"] = [e for e in lib["entries"]
                          if e.get("shared_id") != shared_id]
        purged["common"] = before - len(lib["entries"])
        lib["entries_count"] = len(lib["entries"])
        cp.write_text(json.dumps(lib, ensure_ascii=False, indent=2),
                      encoding="utf-8")
    return {"asset_id": asset_id, "status": rights.current(cat, asset_id)[0]["status"],
            "purged": purged}

# ---------- 5. Fichier mère : audit + classement ----------
def audit(mother_data=None):
    m = mother_data or mother.load_mother()
    missing, ranked = [], []
    cache = HERE.parent if HERE.name == "src" else HERE.parent
    for e in m["entries"]:
        for p in e["clip_pointers"]:
            uri = p.get("uri", "")
            if uri and not (cache / uri).exists() and not Path(uri).exists():
                missing.append({"template_id": p.get("template_id"), "uri": uri})
        st = e["stats"]
        quality = (st["uses"] * 2 + st["reuses"] * 5 + st["dedup_hits"] * 3
                   + (10 if e["rights"]["status"] == "approuve" else 0)
                   + (5 if e.get("shared") else 0))
        ranked.append({"quality": quality, "title_fr": e["title_fr"],
                       "category": e["category"], "rights": e["rights"]["status"],
                       "uses": st["uses"]})
    ranked.sort(key=lambda x: -x["quality"])
    return {"entries": len(m["entries"]), "missing_pointers": missing,
            "missing_count": len(missing), "top_quality": ranked[:5],
            "note": "audit seul, aucune suppression automatique"}

# ---------- 6. Multi-agents ----------
def agents_stats():
    lp = DATA / "lookups.jsonl"
    rows = [json.loads(l) for l in lp.read_text(encoding="utf-8").splitlines()
            if l.strip()] if lp.exists() else []
    by = {}
    for r in rows:
        env = str(r.get("env") or "").lower()
        if env not in {"demo", "production"}:
            env = "demo" if str(r.get("session")) in {"s0", "s1", "agent:agent-demo", "demo-analyse"} or str(r.get("session", "")).startswith("demo") else "production"
        agent = r["session"].split(":", 1)[1] if r["session"].startswith("agent:") else r["session"]
        d = by.setdefault(agent, {"lookups": 0, "hits": 0, "seconds_saved": 0,
                                  "production": {"lookups": 0, "hits": 0, "seconds_saved": 0},
                                  "demo": {"lookups": 0, "hits": 0, "seconds_saved": 0}})
        # top-level = production seulement ; démos à part, jamais mélangées
        for bucket in (d[env],) + ((d,) if env == "production" else ()):
            bucket["lookups"] += 1; bucket["hits"] += bool(r["hit"])
            bucket["seconds_saved"] += (r.get("seconds_saved", 0) or 0) if r.get("served") else 0
    for d in by.values():
        d["hit_rate_pct"] = round(100 * d["hits"] / d["lookups"], 1) if d["lookups"] else 0
    prod = [r for r in rows if str(r.get("env") or "").lower() == "production"
            or (str(r.get("env") or "").lower() not in {"demo", "production"}
                and str(r.get("session")) not in {"s0", "s1", "agent:agent-demo", "demo-analyse"}
                and not str(r.get("session", "")).startswith("demo"))]
    sessions = {r["session"] for r in prod}
    return {"agents": by, "sessions": len(sessions), "env": "production (démos séparées)",
            "note": "chaque agent alimente le même fichier mère, droits vérifiés"}

def demo():
    src = Path.home() / "workspace/hivernia/videos/bijoux-etrennes-2026-12-21/spot-bijoux-etrennes-20s.mp4"
    texts = ["Un cadeau qui fait plaisir ?", "Collier initiale 24,99 EUR",
             "Collier tennis 24,99 EUR", "Bracelet tennis 24,99 EUR",
             "2 bijoux livraison offerte"]
    t0 = time.time()
    a = analyze2(src, source="agent-hivernia", agent="demo-v3", license_="own",
                 texts=texts, title="bijoux etrennes spot", category="ecom-cadeau")
    print("analyse v2:", json.dumps({"segments": a["rhythm"], "quality": a["quality"],
          "silences": a["silences"],
          "palettes": [s["palette"] for s in a["segments"]]}, ensure_ascii=False))
    print("revue:", az.approve_own(a["asset_id"]))
    EXPORTS.mkdir(exist_ok=True)
    out = recompose2(a, EXPORTS / "analyse-recompose-v3-9x16.mp4",
                     brand="MaBoutique", price="29,99 EUR", text="Pour tes etrennes")
    print("recompose v3:", json.dumps(out, ensure_ascii=False))
    for q in ["bijoux etrennes collier tennis", "cadeaux bijou bracelet promo",
              "voiture electrique occasion"]:
        print("lookup2:", json.dumps(lookup2(q), ensure_ascii=False)[:400])
    print("audit:", json.dumps(audit(), ensure_ascii=False)[:500])
    print("agents:", json.dumps(agents_stats(), ensure_ascii=False)[:400])
    print(f"demo v3 OK en {time.time()-t0:.1f}s, GPU: 0")
    return 0

def main():
    ap = argparse.ArgumentParser(); sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("analyze2"); s.add_argument("video")
    s.add_argument("--license", default=""); s.add_argument("--title", default="")
    s.add_argument("--category", default="video-prete"); s.add_argument("--texts", default="")
    s = sub.add_parser("lookup2"); s.add_argument("query")
    s = sub.add_parser("revoke-propagate"); s.add_argument("asset_id")
    s.add_argument("--shared-id", default="")
    sub.add_parser("audit"); sub.add_parser("agents"); sub.add_parser("demo")
    a = ap.parse_args()
    if a.cmd == "demo": return demo()
    if a.cmd == "analyze2":
        texts = json.loads(a.texts) if a.texts else None
        print(json.dumps(analyze2(a.video, license_=a.license, title=a.title,
                                  category=a.category, texts=texts),
                         ensure_ascii=False, indent=2))
    elif a.cmd == "lookup2": print(json.dumps(lookup2(a.query), ensure_ascii=False, indent=2))
    elif a.cmd == "revoke-propagate":
        print(json.dumps(revoke_propagate(a.asset_id, a.shared_id), ensure_ascii=False))
    elif a.cmd == "audit": print(json.dumps(audit(), ensure_ascii=False, indent=2))
    elif a.cmd == "agents": print(json.dumps(agents_stats(), ensure_ascii=False, indent=2))
    return 0

if __name__ == "__main__":
    sys.exit(main())
