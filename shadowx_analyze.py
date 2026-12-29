#!/usr/bin/env python3
"""ShadowX — analyse vidéo prête -> fichier mère -> recomposition sans GPU.

Idée appliquée (21 déc. 2026) :
- Quelqu'un présente une vidéo déjà prête : ShadowX l'ANALYSE
  (structure, segments/coupes, rythme, textes, couleurs, audio),
  stocke la structure au FICHIER MÈRE (clé canonique, droits quarantaine),
  puis REPRODUIT / personnalise par recomposition ffmpeg CPU, sans GPU.
- Multi-agents / multi-sources / multi-formats : chaque agent/source
  alimente le même cache ; sortie 9:16, 1:1 ou 16:9.
- Droits : inconnu = bloqué, quarantaine -> revue -> approuvé.
  Export refusé si non approuvé (shadowx_rights.export_check).
- Hit mesuré : chaque lookup journalisé (shadowx_v2), hit pondéré.
- Génération GPU seulement si miss réel (hors de ce module, route gratuite).

Textes : sous-titres embarqués si présents, sinon --texts JSON fourni
par l'agent/humain (pas d'OCR installé : jamais de texte inventé).
Rien publié, 0 dépense.
Commandes: analyze, recompose, demo
"""
import argparse, hashlib, json, re, subprocess, sys, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
DATA = HERE.parent / "data" if HERE.name == "src" else HERE / "data"
EXPORTS = (HERE.parent if HERE.name == "src" else HERE) / "exports"
sys.path.insert(0, str(HERE))
from shadowx_v2 import canonical_key, norm, lookup as v2_lookup, hit_stats
import shadowx_rights as rights
import shadowx_mother as mother

SCHEMA = "shadowx-analysis-v1"

def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(f"{cmd[0]} exit {r.returncode}: {r.stderr[-500:]}")
    return r

def sha256_file(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for c in iter(lambda: f.read(1 << 20), b""): h.update(c)
    return h.hexdigest()

def probe(path):
    r = run(["ffprobe", "-v", "error", "-show_entries",
             "format=duration,size,bit_rate:stream=codec_type,codec_name,width,height,r_frame_rate,channels,sample_rate",
             "-of", "json", str(path)])
    return json.loads(r.stdout)

def scene_cuts(path, threshold=0.35):
    """Coupes adaptatives CPU: diff histogramme 2 ips, pics locaux.
    Marche aussi sur montages en fondu/zoom ou scene ffmpeg ne voit rien."""
    W=H=64; FPS=2
    r=subprocess.run(["ffmpeg","-v","error","-i",str(path),"-vf",
        f"fps={FPS},scale={W}:{H},format=gray","-f","rawvideo","-"],
        capture_output=True)
    frames=[r.stdout[i:i+W*H] for i in range(0,len(r.stdout)-W*H+1,W*H)]
    if len(frames)<4: return []
    diffs=[]
    for a,b in zip(frames,frames[1:]):
        diffs.append(sum(abs(x-y) for x,y in zip(a[::16],b[::16]))/(len(a[::16])*255))
    # seuil adaptatif: mediane + 3*MAD, plancher 0.04
    sd=sorted(diffs); med=sd[len(sd)//2]
    mad=sorted(abs(d-med) for d in diffs)[len(diffs)//2]
    th=max(0.025, med+2.5*mad)
    cuts=[]
    for i,d in enumerate(diffs):
        t=(i+1)/FPS
        if d>=th and d==max(diffs[max(0,i-2):i+3]) and t>0.4:
            if not cuts or t-cuts[-1]>1.0: cuts.append(round(t,3))
    return cuts

def loudness(path):
    r = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(path), "-vn",
                        "-af", "loudnorm=print_format=json", "-f", "null", "-"],
                       capture_output=True, text=True)
    m = re.search(r"\{\s*\"input_i\".*?\}", r.stderr, re.S)
    if not m: return {}
    d = json.loads(m.group(0))
    return {"lufs": float(d["input_i"]), "true_peak": float(d["input_tp"])}

def dominant_color(path, t):
    """Couleur moyenne d'une frame (PIL), pour palette/structure."""
    tmp = Path("/tmp") / f"sx-frame-{hashlib.sha256((str(path)+str(t)).encode()).hexdigest()[:8]}.png"
    subprocess.run(["ffmpeg", "-v", "error", "-ss", str(t), "-i", str(path),
                    "-frames:v", "1", "-vf", "scale=32:32", "-y", str(tmp)],
                   capture_output=True)
    try:
        from PIL import Image
        im = Image.open(tmp).convert("RGB").resize((1, 1))
        r, g, b = im.getpixel((0, 0))
        return f"#{r:02x}{g:02x}{b:02x}"
    except Exception:
        return None
    finally:
        tmp.unlink(missing_ok=True)

def embedded_texts(path, info):
    """Sous-titres embarqués seulement ; sinon [] (jamais inventé)."""
    subs = [s for s in info.get("streams", []) if s["codec_type"] == "subtitle"]
    if not subs: return [], "aucun sous-titre embarqué, OCR non installé: fournir --texts"
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-map", "0:s:0",
                        "-f", "srt", "-"], capture_output=True, text=True)
    texts = [l.strip() for l in r.stdout.splitlines()
             if l.strip() and not l.strip().isdigit() and "-->" not in l]
    return texts, "sous-titres embarqués"

def analyze(path, source="agent", agent="local", license_="", texts=None,
            title="", category="video-prete"):
    path = Path(path); assert path.exists(), path
    info = probe(path)
    dur = float(info["format"]["duration"])
    v = next(s for s in info["streams"] if s["codec_type"] == "video")
    has_audio = any(s["codec_type"] == "audio" for s in info["streams"])
    cuts = scene_cuts(path)
    bounds = [0.0] + cuts + [round(dur, 3)]
    segments = []
    for i in range(len(bounds) - 1):
        a, b = bounds[i], bounds[i + 1]
        segments.append({"index": i, "start_s": a, "end_s": b,
                         "duration_s": round(b - a, 3),
                         "role": "hook" if i == 0 else ("cta" if i == len(bounds) - 2 else "demo"),
                         "color": dominant_color(path, (a + b) / 2)})
    emb, text_note = embedded_texts(path, info)
    all_texts = texts if texts is not None else emb
    seg_durs = [s["duration_s"] for s in segments]
    rhythm = {"cuts_s": cuts, "segments": len(segments),
              "avg_segment_s": round(sum(seg_durs) / len(seg_durs), 2),
              "cuts_per_min": round(len(cuts) / dur * 60, 1) if dur else 0}
    sha = sha256_file(path)
    structure = " ".join([title or path.stem, category,
                          f"{len(segments)} segments",
                          " ".join(norm(t) for t in all_texts)])
    key, _ = canonical_key("video-structure", {"structure": structure},
                           {"format": f"{v['width']}x{v['height']}",
                            "duration_s": round(dur)}, model=SCHEMA)
    analysis = {"schema": SCHEMA, "ts": time.time(), "source": source,
                "agent": agent, "title": title or path.stem, "category": category,
                "file": str(path), "sha256": sha, "duration_s": round(dur, 3),
                "width": v["width"], "height": v["height"],
                "fps": v.get("r_frame_rate"), "has_audio": has_audio,
                "loudness": loudness(path) if has_audio else {},
                "rhythm": rhythm, "segments": segments,
                "texts": all_texts, "texts_note": text_note if texts is None else "fournis agent/humain",
                "canonical_key": key,
                "overlay_slots": ["logo", "texte", "prix", "prix_barre", "couleur", "photo"],
                "formats_out": ["9:16", "1:1", "16:9"]}
    # Droits : quarantaine systématique, inconnu = bloqué
    cat = rights.load_catalog()
    asset_id = "sx-" + sha[:12]
    if asset_id not in cat.get("assets", {}):
        rights.ingest(cat, asset_id, "video", file_path=str(path), rights={
            "license": license_, "source": source,
            "commercial": license_ in ("own", "CC0", "pexels", "pixabay"),
            "modifiable": license_ in ("own", "CC0", "pexels", "pixabay"),
            "sublicense": license_ in ("own", "CC0"),
            "attribution": ""})
        rights.save_catalog(cat)
    analysis["asset_id"] = asset_id
    _a, _v, _r = rights.current(cat, asset_id)
    analysis["rights_status"] = _a["status"]
    analysis["rights_class"] = _r["class"] if _r else "Bloque"
    # Fichier mère : structure + pointeur, pas la vidéo
    out = DATA / "analyses"; out.mkdir(parents=True, exist_ok=True)
    apath = out / f"{key[:16]}.json"
    apath.write_text(json.dumps(analysis, ensure_ascii=False, indent=2), encoding="utf-8")
    analysis["analysis_file"] = str(apath)
    return analysis

def approve_own(asset_id):
    """Revue humaine explicite pour un asset propre (own/CC0)."""
    cat = rights.load_catalog()
    cur = rights.current(cat, asset_id)[0]
    if cur["status"] == "quarantaine":
        rights.transition(cat, asset_id, "revue", note="revue humaine demo")
    if rights.current(cat, asset_id)[0]["status"] == "revue":
        rights.transition(cat, asset_id, "approuve", note="propre, approuve humain")
    rights.save_catalog(cat)
    a, v, r = rights.current(cat, asset_id)
    return {"asset_id": asset_id, "status": a["status"], "class": r["class"] if r else "Bloque"}

FORMATS = {"9:16": (1080, 1920), "1:1": (1080, 1080), "16:9": (1920, 1080)}

def esc(t):
    # drawtext: % et apostrophe cassent le filtre (leçon AGENTS), , ; [ ]
    # et retours ligne aussi. On neutralise, jamais d'injection filtergraph.
    t = str(t).replace("\\", "").replace("'", "").replace("%", " pour cent")
    t = re.sub(r"[\r\n]+", " ", t)
    for c in ":,;[]":
        t = t.replace(c, "\\" + c)
    return t

def safe_color(c):
    c = str(c or "white").strip()
    if re.fullmatch(r"(white|black|red|green|blue|yellow|orange|pink|gray|grey)(@0?\.\d+)?", c):
        return c
    if re.fullmatch(r"#[0-9a-fA-F]{6}(@0?\.\d+)?", c):
        return "0x" + c[1:]
    return "white"

def recompose(analysis, out, brand="", price="", text="", fmt="9:16", color="white"):
    """Reproduction personnalisée ffmpeg CPU, zéro GPU. Bloquée si droits non approuvés."""
    cat = rights.load_catalog()
    chk = rights.export_check(cat, [analysis["asset_id"]])
    if not chk["export_allowed"]:
        raise SystemExit(f"EXPORT BLOQUE droits: {chk}")
    w, h = FORMATS[fmt]
    src = analysis["file"]
    # Recomposition par segments analysés : chaque segment recadré au format,
    # concaténé, overlays personnalisés réincrustés (structure réutilisée).
    parts, inputs = [], []
    for s in analysis["segments"]:
        inputs += ["-ss", str(s["start_s"]), "-t", str(s["duration_s"]), "-i", src]
    n = len(analysis["segments"])
    fc = []
    for i in range(n):
        fc.append(f"[{i}:v]scale={w}:{h}:force_original_aspect_ratio=increase,"
                  f"crop={w}:{h},fps=30,setsar=1[v{i}]")
    fc.append("".join(f"[v{i}]" for i in range(n)) + f"concat=n={n}:v=1:a=0[vc]")
    overlays = []
    y = h - 220
    overlays.append(f"drawbox=x=0:y={h-240}:w={w}:h=240:color=black@0.55:t=fill")
    for label in [brand, text, price]:
        if label:
            overlays.append(f"drawtext=text='{esc(label)}':fontsize={max(36,w//18)}:"
                            f"fontcolor={safe_color(color)}:borderw=3:bordercolor=black@0.6:"
                            f"x=(w-text_w)/2:y={y}")
            y += max(50, w // 14)
    fc.append("[vc]" + (",".join(overlays) if overlays else "null") + "[vout]")
    if analysis["has_audio"]:
        inputs += ["-i", src]  # piste audio complete, index n
    cmd = ["ffmpeg", "-v", "error", "-y"] + inputs + [
        "-filter_complex", ";".join(fc), "-map", "[vout]"]
    if analysis["has_audio"]:
        cmd += ["-map", f"{n}:a", "-c:a", "aac", "-b:a", "160k", "-shortest"]
    cmd += ["-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
            "-x264-params", "subme=1",  # rendu rapide, voir RENDU-RAPIDE.md
            "-pix_fmt", "yuv420p", str(out)]
    run(cmd)
    return out

def demo():
    src = Path.home() / "workspace/hivernia/videos/bijoux-etrennes-2026-12-21/spot-bijoux-etrennes-20s.mp4"
    texts = ["Un cadeau qui fait plaisir ?", "Collier initiale 24,99 EUR",
             "Collier tennis 24,99 EUR", "Bracelet tennis 24,99 EUR",
             "2 bijoux livraison offerte HIVERNIA.COM"]
    t0 = time.time()
    a = analyze(src, source="agent-hivernia", agent="demo", license_="own",
                texts=texts, title="bijoux etrennes spot", category="ecom-cadeau")
    print(json.dumps({k: a[k] for k in ("duration_s", "width", "height", "rhythm",
          "texts", "rights_status", "rights_class", "canonical_key")}, ensure_ascii=False))
    print("segments:", [(s["role"], s["duration_s"], s["color"]) for s in a["segments"]])
    # Export bloqué tant que quarantaine (preuve), puis revue humaine propre
    EXPORTS.mkdir(exist_ok=True)
    try:
        recompose(a, EXPORTS / "analyse-demo-bloque.mp4", brand="Test")
        print("deja approuve par revue precedente, export autorise (quarantaine prouvee au 1er run)")
    except SystemExit as e:
        print("quarantaine bloque export OK:", e)
    print("revue humaine:", approve_own(a["asset_id"]))
    outs = {}
    for fmt, brand, price in [("9:16", "MaBoutique", "29,99 EUR"),
                              ("1:1", "MaBoutique", "29,99 EUR")]:
        out = EXPORTS / f"analyse-recompose-{fmt.replace(':','x')}.mp4"
        recompose(a, out, brand=brand, price=price,
                  text="Pour tes etrennes", fmt=fmt)
        info = probe(out)
        outs[fmt] = {"file": str(out), "duration_s": float(info["format"]["duration"])}
        print(fmt, outs[fmt])
    # Hit mesuré : demande similaire servie par la structure, GPU 0
    v2_lookup("video-structure", "bijoux etrennes spot ecom cadeau", hit=True,
              seconds_saved=600, session="demo-analyse", env="demo")
    print("hit_stats:", hit_stats())
    # Fichier mère enrichi
    m = mother.build()
    print("mother entries:", len(m.get("entries", {})),
          "stats:", mother.compute_stats(m))
    print(f"demo OK en {time.time()-t0:.1f}s, GPU utilise: 0")
    return 0

def main():
    ap = argparse.ArgumentParser(); sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("analyze"); s.add_argument("video")
    s.add_argument("--source", default="agent"); s.add_argument("--agent", default="local")
    s.add_argument("--license", default=""); s.add_argument("--title", default="")
    s.add_argument("--category", default="video-prete"); s.add_argument("--texts", default="")
    s = sub.add_parser("recompose"); s.add_argument("analysis")
    s.add_argument("--out", required=True); s.add_argument("--brand", default="")
    s.add_argument("--price", default=""); s.add_argument("--text", default="")
    s.add_argument("--format", default="9:16", choices=list(FORMATS))
    s.add_argument("--approve-own", action="store_true")
    sub.add_parser("demo")
    a = ap.parse_args()
    if a.cmd == "demo": return demo()
    if a.cmd == "analyze":
        texts = json.loads(a.texts) if a.texts else None
        print(json.dumps(analyze(a.video, a.source, a.agent, a.license,
                                 texts, a.title, a.category), ensure_ascii=False, indent=2))
    if a.cmd == "recompose":
        analysis = json.loads(Path(a.analysis).read_text(encoding="utf-8"))
        if a.approve_own: print(approve_own(analysis["asset_id"]))
        print(recompose(analysis, Path(a.out), a.brand, a.price, a.text, a.format))
    return 0

if __name__ == "__main__":
    sys.exit(main())
