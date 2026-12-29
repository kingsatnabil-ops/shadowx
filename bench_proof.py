#!/usr/bin/env python3
"""Benchmark de preuve ShadowX — hit cache vs miss local vs recherche.

Mesure, sur CETTE machine, avec time.perf_counter et >=5 répétitions :
  (a) HIT  : lookup d'une clé déterministe dans data/pro-cache/ (shadowx_pro
             .cache_get), copie du fichier prêt à livrer + vérification
             SHA-256 de la copie (identique à la source, sinon échec).
  (b) MISS : variante absente du cache produite localement sans IA :
             ré-encodage ffmpeg du clip démo 9:16 en export 1:1
             (crop centré 1080x1080, libx264 crf18 preset medium, AAC 128k).
             Ce n'est PAS le même fichier de sortie que le hit : le ratio
             hit/miss est indicatif, pas un A/B strict.
  (c) RECHERCHE : chargement de data/index.json, puis parse_request +
             score_templates du manager (record=False, aucun rendu, aucune
             écriture dans l'index) sur 5 requêtes FR, 5 répétitions chacune.
  (d) CLI  : `python3 shadowx.py search ...` en sous-processus (démarrage
             Python inclus), lecture seule.

N'écrit que dans bench-proof-out/<horodatage>/, bench-proof-results.json et
PREUVE-HIT.md (ses propres sorties). Ne modifie aucun module ni donnée
existants, ne supprime rien, aucun réseau, aucune IA externe, 0 dépense.

Usage :  PYTHONDONTWRITEBYTECODE=1 python3 bench_proof.py [--runs 5]
"""
import argparse
import hashlib
import json
import os
import platform
import shutil
import statistics
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import shadowx_manager as mgr  # noqa: E402  (lecture seule : parse/score)
import shadowx_pro as pro  # noqa: E402  (cache_get/file_hash, lecture seule)

HIT_SRC = HERE / "data/pro-cache/31bb8e300cda29912f83076ec4aec798e7726ddb4cea37d2303801b323fcfd8d.mp4"
MISS_SRC = HERE / "exports/demo-shadowx-15s.mp4"
QUERIES = [
    "je veux une vidéo plage au crépuscule pour un slow jam, sans personnage",
    "vidéo pour mon collier tennis, marque Hivernia, prix 24,99 €",
    "histoire Léo et Lila au parc avec un ballon",
    "méthode plan de scène film avant génération",
    "clip marina et yachts la nuit pour ma playlist rnb, sans personnage",
]
MISS_CMD = ["ffmpeg", "-v", "error", "-y", "-i", "{src}",
            "-vf", "crop=1080:1080:(iw-1080)/2:(ih-1080)/2,setsar=1,format=yuv420p",
            "-c:v", "libx264", "-crf", "18", "-preset", "medium", "-r", "30",
            "-c:a", "aac", "-b:a", "128k", "-ar", "48000",
            "-movflags", "+faststart", "{dst}"]


def stats(vals):
    return {"runs_s": [round(v, 4) for v in vals],
            "median_s": round(statistics.median(vals), 4),
            "min_s": round(min(vals), 4), "max_s": round(max(vals), 4),
            "n": len(vals)}


def ffprobe(p):
    out = subprocess.check_output(
        ["ffprobe", "-v", "error", "-show_entries",
         "format=duration,size,bit_rate",
         "-show_entries", "stream=codec_name,width,height,r_frame_rate",
         "-of", "json", str(p)], text=True)
    d = json.loads(out)
    v = next((s for s in d["streams"] if s.get("width")), {})
    a = next((s for s in d["streams"] if s.get("codec_name") == "aac"), {})
    return {"path": str(p.relative_to(HERE)), "bytes": int(d["format"]["size"]),
            "duration_s": round(float(d["format"]["duration"]), 3),
            "bit_rate": int(d["format"]["bit_rate"]),
            "video": f'{v.get("codec_name")} {v.get("width")}x{v.get("height")} '
                     f'@{v.get("r_frame_rate")}',
            "audio": a.get("codec_name", "aucun"),
            "sha256": pro.file_hash(p)}


def bench_hit(outdir, runs):
    key = HIT_SRC.stem  # clé déterministe = nom du fichier en pro-cache
    src_hash = pro.file_hash(HIT_SRC)
    vals = []
    for i in range(runs):
        dst = outdir / f"hit-{i+1}.mp4"
        t0 = time.perf_counter()
        found = pro.cache_get(key, ".mp4")
        assert found is not None and found == HIT_SRC, f"hit introuvable: {found}"
        shutil.copyfile(found, dst)
        ok = pro.file_hash(dst) == src_hash
        vals.append(time.perf_counter() - t0)
        assert ok, "SHA-256 de la copie != source"
    return vals


def bench_miss(outdir, runs):
    vals, outs = [], []
    for i in range(runs):
        dst = outdir / f"miss-1x1-{i+1}.mp4"
        cmd = [c.format(src=str(MISS_SRC), dst=str(dst)) for c in MISS_CMD]
        t0 = time.perf_counter()
        subprocess.run(cmd, check=True, capture_output=True, text=True)
        vals.append(time.perf_counter() - t0)
        outs.append(dst)
    return vals, outs


def bench_search(runs):
    load_vals = []
    for _ in range(runs):
        t0 = time.perf_counter()
        idx = mgr.load_index()
        load_vals.append(time.perf_counter() - t0)
    per_query, all_vals = [], []
    for q in QUERIES:
        vals, top = [], None
        for _ in range(runs):
            t0 = time.perf_counter()
            req = mgr.parse_request(q, {})
            scored = mgr.score_templates(req, idx)
            vals.append(time.perf_counter() - t0)
            top = [(sc, t["id"]) for sc, t in scored[:3]]
        per_query.append({"query": q, "intent": req["intent"],
                          "top3": top, **stats(vals)})
        all_vals += vals
    return idx, load_vals, per_query, all_vals


def bench_cli(runs):
    vals, last = [], ""
    env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
    for _ in range(runs):
        t0 = time.perf_counter()
        r = subprocess.run([sys.executable, str(HERE / "shadowx.py"),
                            "search", "bijou tennis"],
                           capture_output=True, text=True, env=env, cwd=HERE)
        vals.append(time.perf_counter() - t0)
        assert r.returncode == 0, r.stderr
        last = r.stdout.strip().splitlines()[-1] if r.stdout.strip() else ""
    return vals, last


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", type=int, default=5)
    args = ap.parse_args()
    assert args.runs >= 5, "minimum 5 répétitions"
    for p in (HIT_SRC, MISS_SRC):
        assert p.exists() and p.stat().st_size > 0, f"fichier manquant: {p}"

    now_utc = datetime.now(timezone.utc)
    stamp = now_utc.strftime("%Y%m%d-%H%M%S")
    outdir = HERE / "bench-proof-out" / stamp
    outdir.mkdir(parents=True, exist_ok=False)

    idx, load_vals, per_query, search_vals = bench_search(args.runs)
    hit_vals = bench_hit(outdir, args.runs)
    miss_vals, miss_outs = bench_miss(outdir, args.runs)
    cli_vals, cli_last = bench_cli(args.runs)

    hit, miss = stats(hit_vals), stats(miss_vals)
    ratio = round(miss["median_s"] / hit["median_s"], 1) if hit["median_s"] else None
    mem_gib = None
    try:
        for line in Path("/proc/meminfo").read_text().splitlines():
            if line.startswith("MemTotal:"):
                mem_gib = round(int(line.split()[1]) / 1048576, 1)
    except OSError:
        pass
    ffmpeg_v = subprocess.check_output(["ffmpeg", "-version"], text=True).splitlines()[0]

    res = {
        "date_utc": now_utc.isoformat(timespec="seconds"),
        "date_casablanca": now_utc.astimezone(ZoneInfo("Africa/Casablanca")).isoformat(timespec="seconds"),
        "machine": {"platform": platform.platform(), "cpu_count": os.cpu_count(),
                    "mem_total_gib": mem_gib, "python": platform.python_version(),
                    "ffmpeg": ffmpeg_v},
        "index": {"templates_count": idx.get("templates_count"),
                  "clips_count": idx.get("clips_count"),
                  "templates_len": len(idx.get("templates", []))},
        "files": {"hit_source": ffprobe(HIT_SRC), "miss_source": ffprobe(MISS_SRC),
                  "miss_output_run1": ffprobe(miss_outs[0])},
        "hit_cache_lookup_copy_sha256": hit,
        "miss_ffmpeg_export_1x1": miss,
        "ratio_miss_over_hit_median": ratio,
        "search_index_load": stats(load_vals),
        "search_parse_score_all_queries": stats(search_vals),
        "search_per_query": per_query,
        "cli_search_subprocess": {**stats(cli_vals), "last_line": cli_last},
        "outdir": str(outdir.relative_to(HERE)),
        "runs": args.runs,
    }
    (HERE / "bench-proof-results.json").write_text(
        json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
    (HERE / "PREUVE-HIT.md").write_text(report(res), encoding="utf-8")
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return res


def fmt(s):
    return (f"médiane **{s['median_s']} s** · min {s['min_s']} s · "
            f"max {s['max_s']} s · n={s['n']} · runs {s['runs_s']}")


def report(r):
    f, m = r["files"], r["machine"]
    qrows = "\n".join(
        f"| {q['query']} | {q['intent']} | {q['median_s']} | "
        f"{', '.join(f'{i} ({sc})' for sc, i in q['top3'])} |"
        for q in r["search_per_query"])
    return f"""# ShadowX — Preuve hit cache (benchmark local reproductible)

Généré par `bench_proof.py` le {r['date_casablanca']} (Africa/Casablanca) /
{r['date_utc']} UTC. Chiffres mesurés sur la machine ci-dessous, aucun
chiffre estimé. Relancer le script régénère ce rapport et
`bench-proof-results.json` avec de nouvelles mesures.

## Reproduire

```bash
cd ~/workspace/gpu-video/cache/shadowx-autonome
PYTHONDONTWRITEBYTECODE=1 python3 bench_proof.py --runs {r['runs']}
```

Sorties de ce run : `{r['outdir']}/` (copies hit + exports miss),
`bench-proof-results.json` (données brutes), ce fichier.
Aucun réseau, aucune IA externe, 0 dépense, aucun module/donnée existant
modifié (lecture seule + sorties propres au benchmark).

## Machine

- {m['platform']}
- CPU logiques : {m['cpu_count']} · RAM totale : {m['mem_total_gib']} Gio
- Python {m['python']} · {m['ffmpeg']}
- Cache disque OS **chaud** (fichiers déjà lus avant le run ; aucun vidage
  du cache noyau) : un premier accès à froid serait plus lent, non mesuré ici.
- Index au moment du run : {r['index']['templates_count']} templates /
  {r['index']['clips_count']} clips (champs de `data/index.json`,
  {r['index']['templates_len']} templates dans la liste).

## Fichiers utilisés (ffprobe)

| Rôle | Fichier | Taille (o) | Durée (s) | Vidéo | Audio | Débit (bit/s) |
|---|---|---|---|---|---|---|
| Source hit (pro-cache) | `{f['hit_source']['path']}` | {f['hit_source']['bytes']} | {f['hit_source']['duration_s']} | {f['hit_source']['video']} | {f['hit_source']['audio']} | {f['hit_source']['bit_rate']} |
| Source miss (démo) | `{f['miss_source']['path']}` | {f['miss_source']['bytes']} | {f['miss_source']['duration_s']} | {f['miss_source']['video']} | {f['miss_source']['audio']} | {f['miss_source']['bit_rate']} |
| Sortie miss run 1 | `{f['miss_output_run1']['path']}` | {f['miss_output_run1']['bytes']} | {f['miss_output_run1']['duration_s']} | {f['miss_output_run1']['video']} | {f['miss_output_run1']['audio']} | {f['miss_output_run1']['bit_rate']} |

SHA-256 source hit : `{f['hit_source']['sha256']}` (chaque copie hit est
revérifiée par hash pendant le benchmark ; échec = arrêt du script).

## Protocole et résultats ({r['runs']} répétitions, `time.perf_counter`)

### (a) Hit cache — lookup clé déterministe + copie + vérification SHA-256

`shadowx_pro.cache_get(clé, ".mp4")` sur `data/pro-cache/`, copie du fichier
prêt à livrer, hash de la copie comparé à la source.

{fmt(r['hit_cache_lookup_copy_sha256'])}

### (b) Miss / personnalisation locale — export 1:1 ffmpeg (sans IA)

Variante absente du cache produite localement :
`ffmpeg -i exports/demo-shadowx-15s.mp4 -vf crop=1080:1080:(iw-1080)/2:(ih-1080)/2,setsar=1,format=yuv420p -c:v libx264 -crf 18 -preset medium -r 30 -c:a aac -b:a 128k -ar 48000 -movflags +faststart <sortie>`

{fmt(r['miss_ffmpeg_export_1x1'])}

**Ratio médian miss/hit : ×{r['ratio_miss_over_hit_median']}** — indicatif
seulement : le hit livre un fichier 9:16 déjà prêt, le miss fabrique une
variante 1:1 différente. Ce n'est pas un A/B à sortie identique.

### (c) Recherche dans le cache/index

Chargement de `data/index.json` : {fmt(r['search_index_load'])}

`parse_request` + `score_templates` du manager (aucun rendu, aucune
écriture), 5 requêtes × {r['runs']} répétitions, toutes requêtes confondues :
{fmt(r['search_parse_score_all_queries'])}

| Requête | Intention | Médiane (s) | Top 3 (score) |
|---|---|---|---|
{qrows}

### (d) Recherche CLI en sous-processus (démarrage Python inclus)

`python3 shadowx.py search "bijou tennis"` → dernière ligne :
« {r['cli_search_subprocess']['last_line']} »

{fmt(r['cli_search_subprocess'])}

## Ce que ça prouve

- Sur cette machine, un export déjà en cache local se retrouve, se copie et
  se vérifie (SHA-256) en {r['hit_cache_lookup_copy_sha256']['median_s']} s
  en médiane, contre {r['miss_ffmpeg_export_1x1']['median_s']} s pour
  fabriquer localement une variante absente par ré-encodage ffmpeg.
- La recherche lexicale dans l'index ({r['index']['templates_count']}
  templates) répond en {r['search_parse_score_all_queries']['median_s']} s
  en médiane en processus, et la CLI complète en
  {r['cli_search_subprocess']['median_s']} s.
- Le protocole est reproductible tel quel par un testeur disposant du
  dossier : une commande, sorties horodatées, données brutes JSON.

## Ce que ça ne prouve PAS

- **Hit local ≠ hit chez un autre utilisateur.** Tout est mesuré sur la
  machine de Nabil, cache déjà rempli. Aucun transfert, aucune
  synchronisation entre utilisateurs n'est mesuré ici.
- **0 utilisateur externe vérifié au 24 déc. 2026** : aucun hit de
  production par un tiers n'est établi par ce benchmark.
- Pas de génération IA mesurée : un vrai miss « nouveau clip » (Flow/Gemini
  ou Wan) prendrait bien plus longtemps et dépend de quotas externes —
  non mesuré ici, volontairement (aucune IA externe dans ce protocole).
- Cache OS chaud, une seule machine, un seul fichier hit et un seul type
  de miss : pas une promesse de latence sur un autre poste, un disque lent
  ou un fichier plus gros. Le temps de copie croît avec la taille du fichier.
- Le hit mesuré est la livraison d'un fichier déjà prêt (lookup + copie +
  hash), pas un rendu de personnalisation (incrustation marque/prix/photo)
  par-dessus un template en cache : ce rendu-là resterait un ré-encodage
  local de l'ordre du miss (b), non mesuré séparément ici.
- La qualité/pertinence du template trouvé n'est pas évaluée ici (voir
  `bench_shadowx.py` pour le routage) ; seul le temps est mesuré.
"""


if __name__ == "__main__":
    main()
