#!/usr/bin/env python3
"""ShadowX — profiter de Gemini au maximum, pour que la prochaine fois
le cache serve au lieu de régénérer.

Principe : un clip Gemini/Flow (L3, quota rare) ne doit jamais être
caché en bloc seulement. Chaque génération est « récoltée » :
  1. plan de session : les jobs L3 en attente sont classés par valeur
     de réutilisation (personnage + voix + décor + style + prop),
     pour dépenser le quota Gemini là où le cache gagne le plus ;
  2. récolte (harvest) : keyframes, piste audio, empreinte, éléments
     de scène, atomes de dialogue, recette prompt->résultat ;
  3. index « prochaine fois » : un prompt futur est comparé aux
     éléments récoltés -> L0 (exact) / L1 (variante même dialogue) /
     L2 (nouvelle blague sur cache, lip-sync mesuré exigé si bouche
     visible) / L3 (vraie génération seulement si le cache ne couvre
     pas) ;
  4. variantes pré-calculées par clip récolté, pour servir sans GPU.

Garde-fous inchangés : récolte en quarantaine pending_qc (jamais
servable avant QC GO), montage != génération, aucun visage inconnu
servi, paid=false, rien publié.
"""
import hashlib
import json
import re
import subprocess
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
HARVEST_STATE = ROOT / "data" / "gemini-harvest.json"
HARVEST_DIR = ROOT / "exports" / "gemini-harvest"
JOBS_PATH = ROOT / "data" / "pipeline-jobs.json"
VERSION = "gemini-max-1"

# Axes de réutilisation : plus un clip en couvre, plus le cache gagne.
AXES = {
    "personnage": ["قردوش", "قردوشة", "qardouch", "singe", "monkey",
                   "femme", "homme", "woman", "man", "pilote", "driver"],
    "voix": ["dit", "dialogue", "parle", "says", "speaks", "voix",
             "darija", "arabe", "arabic"],
    "decor": ["plage", "beach", "ville", "city", "foret", "forest",
              "desert", "montagne", "route", "road", "mer", "sea",
              "rue", "street", "souk", "salon", "cuisine"],
    "action": ["combat", "fight", "danse", "dance", "marche", "walk",
               "conduite", "driving", "salut", "wave", "court", "run"],
    "prop": ["parapluie", "umbrella", "مظلة", "frigo", "voiture",
             "car", "telephone", "phone"],
    "moment": ["coucher du soleil", "sunset", "nuit", "night",
               "aube", "dawn", "pluie", "rain", "مطر"],
}


def _now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _load(path, default):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except Exception:
        return default


def _atomic(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    tmp.replace(path)


def elements_of(prompt):
    """Éléments de scène réutilisables présents dans un prompt."""
    low = (prompt or "").lower()
    found = {}
    for axis, words in AXES.items():
        hits = [w for w in words
                if re.search(r"(?<!\w)" + re.escape(w) + r"(?!\w)", low)
                or w in low and not w.isascii()]
        if hits:
            found[axis] = sorted(set(hits))
    return found


def reuse_score(prompt):
    el = elements_of(prompt)
    return sum(2 if a in ("personnage", "voix") else 1 for a in el), el


def plan_session(quota=5, jobs_path=JOBS_PATH):
    """Classer les jobs L3 en attente : dépenser le quota Gemini
    d'abord sur les clips qui nourrissent le plus le cache."""
    raw = _load(jobs_path, {})
    jobs = raw.get("jobs", raw) if isinstance(raw, dict) else raw
    if isinstance(jobs, dict):
        jobs = list(jobs.values())
    pending = []
    for j in jobs:
        state = j.get("state") or j.get("status") or ""
        if state not in ("awaiting_generation",
                         "blocked_provider_unavailable"):
            continue
        brief = j.get("brief") or {}
        prompt = brief.get("prompt") or j.get("prompt") or ""
        score, el = reuse_score(prompt)
        pending.append({
            "job_id": j.get("id"), "state": state,
            "style": brief.get("style") or j.get("style"),
            "reuse_score": score, "elements": el,
            "axes_couverts": sorted(el),
            "consigne": "générer dans Gemini/Flow (quota gratuit), "
                        "déposer inbox/<job>.mp4, puis harvest : "
                        "le clip nourrira personnage+voix+décor+"
                        "variantes, pas seulement lui-même",
            "paid": False})
    pending.sort(key=lambda x: -x["reuse_score"])
    return {"version": VERSION, "at": _now(), "quota": quota,
            "en_attente": len(pending),
            "session": pending[:quota],
            "reste": pending[quota:],
            "regle": "quota Gemini rare : jamais un clip à usage "
                     "unique si un clip multi-axes attend ; chaque "
                     "clip généré est récolté avant tout service"}


def _ffprobe(path):
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries",
         "format=duration,size:stream=codec_type,width,height",
         "-of", "json", str(path)], capture_output=True, text=True)
    return json.loads(out.stdout or "{}")


_META_KEYS = ("identification", "prompt_status", "source_prouvee",
              "elements_observes", "qc", "droits", "dialogue_status")


def _prompt_inconnu(prompt):
    return not (prompt or "").strip() or \
        (prompt or "").strip().upper().startswith("INCONNU")


def harvest(clip_path, prompt="", dialogue="", source="gemini",
            state_path=HARVEST_STATE, out_dir=HARVEST_DIR,
            extract=True, metadata=None):
    """Récolter un clip Gemini : tout ce qui peut resservir la
    prochaine fois, en quarantaine QC.

    Prompt non établi = prompt "" + prompt_status "inconnu", jamais
    le nom de fichier déguisé en prompt. Un doublon (même SHA) n'est
    pas recréé, mais ses métadonnées prouvées (sidecar
    .identification.json : identification visuelle, source, QC,
    éléments observés) sont fusionnées et persistées ; un verdict
    QC NO-GO force pending_qc/servable=false."""
    p = Path(clip_path)
    if not p.is_file():
        raise FileNotFoundError(f"clip introuvable: {clip_path}")
    sha = hashlib.sha256(p.read_bytes()).hexdigest()
    state = _load(state_path, {"schema": "gemini-harvest-1",
                               "entries": {}})
    entry_id = "harvest-" + sha[:16]
    meta = {k: metadata[k] for k in _META_KEYS
            if isinstance(metadata, dict) and k in metadata}
    if entry_id in state["entries"]:
        entry = state["entries"][entry_id]
        old = entry.get("prompt") or ""
        if not _prompt_inconnu(prompt) and (
                _prompt_inconnu(old)
                or old.startswith("browser-download-")
                or meta.get("prompt_status") == "exact"):
            entry["prompt"] = prompt.strip()
            entry["reuse_score"], entry["elements"] = \
                reuse_score(entry["prompt"])
        elif _prompt_inconnu(prompt) and \
                old.startswith("browser-download-"):
            entry["prompt"] = ""  # le nom de fichier n'est pas un prompt
        entry.update(meta)
        if meta.get("source_prouvee"):
            entry["source"] = meta["source_prouvee"].split(" (")[0]
        if _prompt_inconnu(entry.get("prompt")):
            entry.setdefault("prompt_status", "inconnu")
        if (meta.get("qc") or {}).get("verdict") == "NO-GO":
            entry["status"] = "pending_qc"
            entry["servable"] = False
        _atomic(state_path, state)
        return {"entry": entry, "duplicate": True}
    if _prompt_inconnu(prompt):
        prompt = ""
        meta.setdefault("prompt_status", "inconnu")
    probe = _ffprobe(p)
    dur = float((probe.get("format") or {}).get("duration") or 0)
    score, el = reuse_score(prompt)
    assets = {"keyframes": [], "audio": None}
    if extract and dur > 0:
        d = Path(out_dir) / entry_id
        d.mkdir(parents=True, exist_ok=True)
        for i, t in enumerate([0.2, dur / 2, max(0.2, dur - 0.3)]):
            kf = d / f"keyframe-{i}.jpg"
            r = subprocess.run(
                ["ffmpeg", "-v", "error", "-y", "-ss", str(t),
                 "-i", str(p), "-frames:v", "1", "-q:v", "3", str(kf)],
                capture_output=True)
            if r.returncode == 0 and kf.is_file():
                assets["keyframes"].append(str(kf))
        aud = d / "audio.m4a"
        r = subprocess.run(
            ["ffmpeg", "-v", "error", "-y", "-i", str(p), "-vn",
             "-c:a", "aac", str(aud)], capture_output=True)
        if r.returncode == 0 and aud.is_file():
            assets["audio"] = str(aud)
    atoms = [w for w in re.split(r"\s+", dialogue.strip()) if w]
    entry = {
        "id": entry_id, "path": str(p), "sha256": sha,
        "bytes": p.stat().st_size, "duration_s": round(dur, 3),
        "source": source, "prompt": prompt, "elements": el,
        "reuse_score": score, "assets": assets,
        "dialogue": dialogue, "atomes_dialogue": atoms,
        "status": "pending_qc", "servable": False,
        "paid": False, "published": False, "at": _now(),
        "variantes_prochaine_fois": [
            {"niveau": "L1", "quoi": "même clip, autre cadrage/"
             "format (9:16, punch-in) — étiqueté montage"},
            {"niveau": "L2", "quoi": "nouveau fond/décor sur ce "
             "personnage — étiqueté recomposition"},
            {"niveau": "L2", "quoi": "nouvelle blague avec les "
             "atomes de voix récoltés — NO-GO si bouche visible "
             "sans lip-sync mesuré"},
            {"niveau": "L1", "quoi": "keyframe = portrait de "
             "référence pour le prochain prompt Gemini du même "
             "personnage (identité stable)"}],
        "next": "QC complet (doublon, nouveauté, identité, "
                "lip-sync, droits) puis entrée cache servable "
                "seulement si GO"}
    entry.update(meta)
    if meta.get("source_prouvee"):
        entry["source"] = meta["source_prouvee"].split(" (")[0]
    state["entries"][entry_id] = entry
    _atomic(state_path, state)
    # Nourrir aussi le feed cache v5 (quarantaine) si disponible.
    try:
        import shadowx_v5
        entry["feed"] = shadowx_v5.feed_cache(
            str(p), source=source, title=entry_id)["entry"]["id"]
    except Exception as exc:  # jamais bloquant pour la récolte
        entry["feed_error"] = str(exc)[:120]
    return {"entry": entry, "duplicate": False}


def next_time(prompt, state_path=HARVEST_STATE):
    """La prochaine fois : le cache récolté couvre-t-il ce prompt ?
    Décide L0/L1/L2 (cache, 0 quota) ou L3 (Gemini seulement si
    nécessaire), avec la preuve des éléments communs."""
    state = _load(state_path, {"entries": {}})
    want = elements_of(prompt)
    want_flat = {w for ws in want.values() for w in ws}
    best, best_common = None, set()
    for e in state["entries"].values():
        if not e.get("servable"):
            continue  # pending/NO-GO/droits inconnus : jamais L1/L2
        have = {w for src in (e.get("elements") or {},
                              e.get("elements_observes") or {})
                for ws in src.values() for w in ws}
        common = want_flat & have
        if len(common) > len(best_common):
            best, best_common = e, common
    if best and want_flat and best_common == want_flat:
        niveau, quoi = "L1", ("tous les éléments sont déjà récoltés : "
                              "variante cache, 0 quota Gemini")
    elif best and len(best_common) >= 2:
        niveau, quoi = "L2", ("personnage/décor déjà récoltés : "
                              "recomposition ou nouvelle blague sur "
                              "cache ; Gemini seulement pour l'axe "
                              "manquant")
    else:
        niveau, quoi = "L3", ("cache insuffisant : génération Gemini "
                              "justifiée, puis harvest obligatoire "
                              "pour que la fois suivante soit L1/L2")
    return {"prompt": prompt, "elements_demandes": want,
            "niveau": niveau, "decision": quoi,
            "meilleure_recolte": best["id"] if best else None,
            "elements_communs": sorted(best_common),
            "quota_gemini": 0 if niveau in ("L0", "L1", "L2") else 1,
            "paid": False}


def coverage(state_path=HARVEST_STATE):
    state = _load(state_path, {"entries": {}})
    axes = {}
    for e in state["entries"].values():
        # Éléments du prompt exact + éléments OBSERVÉS sur frames
        # (prompt inconnu) : les deux sont récoltés, aucun n'est
        # servable tant que le QC n'est pas GO.
        for src in (e.get("elements") or {},
                    e.get("elements_observes") or {}):
            for axis, words in src.items():
                axes.setdefault(axis, set()).update(words)
    entries = list(state["entries"].values())
    return {"recoltes": len(entries),
            "axes": {k: sorted(v) for k, v in sorted(axes.items())},
            "servables": sum(1 for e in entries if e.get("servable")),
            "pending_qc": sum(1 for e in entries
                              if e.get("status") == "pending_qc"),
            "prompt_inconnu": sum(
                1 for e in entries
                if e.get("prompt_status") == "inconnu"
                or _prompt_inconnu(e.get("prompt"))),
            "note": "couverture = récolté en quarantaine, pas servable"}


# ---- v2 : encore plus de Gemini par quota ----
VERSION = "gemini-max-2"
QUOTA_STATE = ROOT / "data" / "gemini-quota.json"
# Catalogue cible : ce que le cache doit finir par couvrir.
TARGET = {
    "personnage": ["قردوش", "قردوشة", "femme", "homme", "pilote"],
    "voix": ["darija", "dialogue"],
    "decor": ["plage", "ville", "souk", "salon", "route", "mer"],
    "action": ["marche", "combat", "danse", "conduite", "salut"],
    "prop": ["parapluie", "frigo", "voiture", "telephone"],
    "moment": ["nuit", "pluie", "coucher du soleil", "aube"],
}
# Répliques darija courtes réutilisables en atomes de voix.
DIALOGUES = ["salam sahbi, labas ?", "ah, hadi hiya l-hayat",
             "shwiya b-shwiya, ghadi twsal", "wallah ma bqit fahm walou",
             "yallah, nkammlou triqna"]


def gaps(state_path=HARVEST_STATE):
    """Axes/valeurs pas encore récoltés : là où le quota doit aller."""
    cov = coverage(state_path)["axes"]
    missing = {a: [v for v in vals if v not in cov.get(a, [])]
               for a, vals in TARGET.items()}
    total = sum(len(v) for v in TARGET.values())
    have = total - sum(len(v) for v in missing.values())
    return {"couverture_pct": round(100 * have / total, 1),
            "manquants": {k: v for k, v in missing.items() if v},
            "regle": "chaque génération Gemini doit couvrir le "
                     "maximum de manquants en un seul clip"}


COMBOS = [
    # (personnage, action, decor, moment, prop, scène cohérente)
    ("قردوشة", "salut", "souk", "aube", "telephone",
     "elle salue les marchands qui ouvrent leurs étals, téléphone à l'oreille"),
    ("femme", "conduite", "route", "coucher du soleil", "voiture",
     "elle conduit, pilote visible, ceinture bouclée, mains au volant, mer au loin"),
    ("قردوش", "danse", "plage", "nuit", "parapluie",
     "il danse joyeusement sur le sable, parapluie fermé comme canne, gens autour"),
    ("homme", "marche", "salon", "nuit", "frigo",
     "il marche jusqu'au frigo, l'ouvre, lumière du frigo sur son visage"),
    ("pilote", "salut", "mer", "aube", "voiture",
     "le pilote salue face à la mer depuis le bord de route, voiture garée derrière"),
    ("قردوش", "combat", "plage", "coucher du soleil", "parapluie",
     "combat chorégraphié non graphique, parapluie comme bouclier, gens qui regardent"),
]


def combo_prompts(quota=5, state_path=HARVEST_STATE):
    """Prompts prêts à coller, scènes COHÉRENTES : UN clip Gemini
    couvre personnage + voix + décor + action + prop + moment,
    classés par axes encore manquants couverts."""
    miss = gaps(state_path)["manquants"]
    scored = []
    for perso, action, decor, moment, prop, scene in COMBOS:
        axes = {"personnage": perso, "voix": "darija",
                "decor": decor, "action": action,
                "prop": prop, "moment": moment}
        gain = sum(1 for a, v in axes.items()
                   if v in miss.get(a, []))
        scored.append((gain, axes, scene))
    scored.sort(key=lambda x: -x[0])
    out = []
    for i, (gain, axes, scene) in enumerate(scored[:quota]):
        dlg = DIALOGUES[i % len(DIALOGUES)]
        prompt = (
            f"{axes['personnage']} : {scene}. Moment "
            f"{axes['moment']}, décor {axes['decor']}. Il/elle dit "
            f"exactement, en darija, bouche synchronisée : "
            f"« {dlg} ». Un seul plan continu, caméra stable, "
            f"logique de scène respectée, aucun logo, aucune "
            f"plaque, aucun texte incrusté, pas de sous-titres.")
        score, el = reuse_score(prompt)
        out.append({"rang": i + 1, "prompt_pret_a_coller": prompt,
                    "dialogue_exact": dlg, "axes_vises": axes,
                    "axes_manquants_couverts": gain,
                    "reuse_score": score,
                    "apres_generation": "déposer inbox/<job>.mp4 "
                    "puis scan-inbox : harvest auto, quarantaine QC",
                    "paid": False})
    return {"version": VERSION, "quota": quota,
            "couverture_avant_pct": gaps(state_path)["couverture_pct"],
            "prompts": out,
            "regle": "ne jamais dépenser un quota Gemini sur un "
                     "clip mono-axe si un combo attend"}


def quota_status(quota_jour=5, state_path=QUOTA_STATE):
    st = _load(state_path, {"jour": None, "utilises": 0, "log": []})
    today = datetime.now(timezone.utc).date().isoformat()
    if st.get("jour") != today:
        st = {"jour": today, "utilises": 0, "log": st.get("log", [])[-50:]}
    return {"jour": today, "quota_jour": quota_jour,
            "utilises": st["utilises"],
            "restants": max(0, quota_jour - st["utilises"]),
            "regle": "quota épuisé = cache L0/L1/L2 seulement, "
                     "jamais d'achat de crédits sans ordre"}


def quota_use(note="", quota_jour=5, state_path=QUOTA_STATE):
    """Enregistrer 1 génération Gemini consommée ; refus si épuisé."""
    s = quota_status(quota_jour, state_path)
    if s["restants"] <= 0:
        return {"ok": False, "refus": "quota du jour épuisé",
                **s, "paid": False}
    st = _load(state_path, {"jour": s["jour"], "utilises": 0, "log": []})
    if st.get("jour") != s["jour"]:
        st = {"jour": s["jour"], "utilises": 0, "log": st.get("log", [])}
    st["utilises"] += 1
    st["log"].append({"at": _now(), "note": note[:200]})
    _atomic(state_path, st)
    return {"ok": True, **quota_status(quota_jour, state_path),
            "paid": False}


def scan_inbox(inbox=None, jobs_path=JOBS_PATH,
               state_path=HARVEST_STATE):
    """Récolte automatique : tout MP4 déposé dans inbox/ est
    harvesté avec le prompt de son job, sans étape manuelle."""
    inbox = Path(inbox) if inbox else ROOT / "inbox"
    raw = _load(jobs_path, {})
    jobs = raw.get("jobs", raw) if isinstance(raw, dict) else raw
    if isinstance(jobs, dict):
        jobs = list(jobs.values())
    by_id = {j.get("id"): j for j in jobs if isinstance(j, dict)}
    done = []
    if inbox.is_dir():
        for mp4 in sorted(inbox.glob("*.mp4")):
            job = by_id.get(mp4.stem, {})
            brief = job.get("brief") or {}
            sidecar = mp4.with_suffix(".prompt.txt")
            side_prompt = (sidecar.read_text(encoding="utf-8").strip()
                           if sidecar.is_file() else "")
            ident = mp4.with_suffix(".identification.json")
            metadata = _load(ident, {}) if ident.is_file() else {}
            # Jamais le nom de fichier comme prompt : sans sidecar
            # ni job, le prompt est inconnu (quarantaine).
            r = harvest(mp4, prompt=side_prompt or
                        brief.get("prompt") or
                        job.get("prompt") or "",
                        dialogue=brief.get("dialogue") or "",
                        state_path=state_path,
                        metadata=metadata if isinstance(metadata, dict)
                        else {})
            done.append({"fichier": mp4.name,
                         "job": mp4.stem if mp4.stem in by_id else None,
                         "entry": r["entry"]["id"],
                         "duplicate": r["duplicate"],
                         "status": r["entry"]["status"]})
    return {"inbox": str(inbox), "recoltes": done,
            "couverture": coverage(state_path), "paid": False}


if __name__ == "__main__":
    import sys
    cmd = sys.argv[1] if len(sys.argv) > 1 else "plan"
    if cmd == "plan":
        print(json.dumps(plan_session(), ensure_ascii=False, indent=1))
    elif cmd == "coverage":
        print(json.dumps(coverage(), ensure_ascii=False, indent=1))
    elif cmd == "next":
        print(json.dumps(next_time(" ".join(sys.argv[2:])),
                         ensure_ascii=False, indent=1))
    elif cmd == "gaps":
        print(json.dumps(gaps(), ensure_ascii=False, indent=1))
    elif cmd == "combo":
        print(json.dumps(combo_prompts(), ensure_ascii=False, indent=1))
    elif cmd == "quota":
        print(json.dumps(quota_status(), ensure_ascii=False, indent=1))
    elif cmd == "scan-inbox":
        print(json.dumps(scan_inbox(), ensure_ascii=False, indent=1))
    elif cmd == "harvest":
        print(json.dumps(harvest(sys.argv[2],
                                 prompt=" ".join(sys.argv[3:])),
                         ensure_ascii=False, indent=1))

