#!/usr/bin/env python3
"""ShadowX — pipeline pratique, réaliste et durable (25 déc. 2026).

Problème constaté par Nabil : le rendu local ShadowX est vectoriel
(pas réaliste), et les 21 styles n'étaient pas indexés dans le cache
templates (« tkchab merghibi » = no_hit alors que sketch-darija
existe). Solution durable retenue, sans GPU ni achat :

    demande (texte FR/AR/darija ou style)
      -> index des 21 styles (alias, défauts Gemini, cache GO)
      -> cache hit GO = clip servi, coût génération 0
      -> miss = job durable + brief prompt Gemini pro prêt à coller
         (compte/solde existants, génération navigateur parent)
      -> ingest du clip généré : normalisation audio auto si besoin,
         QC mesuré Claude (0 critique / 0 majeur) + preuve réalisme
      -> GO = cache servable pour toujours ; NO-GO = quarantaine
      -> export 9:16 1080x1920 QC mesuré

Durabilité : store JSON atomique + verrou fichier, jobs idempotents
(même demande = même job, jamais de double génération), journal
d'événements append-only, hash SHA-256 vérifié à chaque hit,
un NO-GO n'écrase jamais un GO. Rien publié, aucun achat, aucun
réseau dans ce module.
"""
import fcntl
import hashlib
import json
import os
import re
import subprocess
import sys
import unicodedata
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

PIPELINE_VERSION = "pipeline-v1"
STYLE_INDEX = ROOT / "data" / "style-index.json"
JOBS_STORE = ROOT / "data" / "pipeline-jobs.json"
EVENTS_LOG = ROOT / "data" / "pipeline-events.jsonl"
EXPORT_DIR = ROOT / "exports" / "pipeline"

# Alias de recherche par style : FR, arabe, darija translittérée
# (orthographes réelles de Nabil incluses : tkchab, merghibi...).
STYLE_ALIASES = {
    "clip-musical": ["clip musical", "musique", "chanson", "music video",
                     "كليب", "أغنية"],
    "pub-produit": ["pub produit", "publicité", "pub", "produit",
                    "إعلان", "منتج"],
    "histoire-courte": ["histoire courte", "histoire", "conte",
                        "قصة قصيرة", "قصة"],
    "humour-manga": ["humour manga", "manga humour", "manga drôle",
                     "مانغا مضحكة"],
    "tutoriel": ["tutoriel", "tuto", "comment faire", "شرح", "تعليمي"],
    "vlog": ["vlog", "quotidien", "فلوق"],
    "sketch-darija": ["sketch darija", "sketch marocain", "tkchab",
                      "t9chab", "tkchab merghibi", "sketch merghibi",
                      "merghibi", "maghribi", "darija", "darija marocain",
                      "سكيتش", "مغربي", "دارجة", "سكيتش مغربي"],
    "melodrame-3d": ["mélodrame 3d", "melodrame", "fruits 3d",
                     "دراما ثلاثية"],
    "action": ["action", "combat", "kung fu", "kung-fu", "karaté",
               "karate", "combat épique", "قتال", "أكشن", "كونغ فو"],
    "horreur": ["horreur", "peur", "frisson", "رعب"],
    "romance": ["romance", "amour", "romantique", "حب", "رومانسي"],
    "sport": ["sport", "mma", "football", "رياضة"],
    "voyage": ["voyage", "tourisme", "médina", "medina", "سفر", "سياحة"],
    "cuisine": ["cuisine", "recette", "plat marocain", "طبخ", "وصفة"],
    "education": ["éducation", "education", "apprendre", "école",
                  "تعليم", "مدرسة"],
    "news": ["news", "actualité", "journal", "أخبار", "خبر"],
    "gaming": ["gaming", "jeu vidéo", "jeu video", "gamer", "ألعاب"],
    "animaux": ["animaux", "animal", "chat", "chien", "حيوانات", "قط"],
    "ninja": ["ninja", "نينجا"],
    "animation-ninja": ["animation ninja", "anime ninja", "shonen",
                        "animation shonen", "أنمي نينجا", "انمي"],
    "qardouch": ["qardouch", "kardouch", "قردوش", "قردوشة",
                 "قردوش وقردوشة", "singe darija", "couple singes"],
    "motivation": ["motivation", "motivé", "réussite", "تحفيز"],
}

# Spec Gemini par défaut par style (sujet/décor originaux, réalistes).
# L'utilisateur peut surcharger subject/environment/outfit/opponent.
STYLE_DEFAULTS = {
    "clip-musical": {"subject": "original adult singer performing "
                     "with emotion", "environment": "intimate stage "
                     "with warm practical lights and soft haze"},
    "pub-produit": {"subject": "adult hand using an unbranded "
                    "everyday product naturally",
                    "environment": "real bright kitchen table, "
                    "morning window light"},
    "histoire-courte": {"subject": "original adult hero discovering "
                        "a small golden key",
                        "environment": "old library street at golden "
                        "hour, real stone and wood"},
    "humour-manga": {"subject": "original manga hero and a mischievous "
                     "cat", "environment": "cozy bedroom at sunrise, "
                     "painted background"},
    "tutoriel": {"subject": "adult presenter demonstrating with "
                 "their hands", "environment": "clean real desk by a "
                 "window, natural light"},
    "vlog": {"subject": "adult creator walking and talking to camera",
             "environment": "Moroccan medina street in the morning, "
             "real market life"},
    "sketch-darija": {"subject": "two original Moroccan adults, a "
                      "funny couple arguing in Moroccan darija",
                      "environment": "warm Moroccan living room with "
                      "zellige tiles and a sofa, evening light"},
    "melodrame-3d": {"subject": "two original 3D animated fruit "
                     "characters in love",
                     "environment": "cinematic orchard at sunset, "
                     "stylized 3D background"},
    "action": {"subject": "original masked adult hero",
               "outfit": "black tactical outfit",
               "opponent": "adult rival in dark street clothes",
               "environment": "wet neon alley at night, light rain"},
    "horreur": {"subject": "adult woman with a flashlight",
                "environment": "dim old corridor, dust in the beam"},
    "romance": {"subject": "two original adults meeting for the "
                "first time", "environment": "cafe terrace at golden "
                "hour, real street behind"},
    "sport": {"subject": "adult athlete in full effort",
              "environment": "modern stadium under floodlights"},
    "voyage": {"subject": "adult traveler discovering the place",
               "environment": "historic Moroccan street, real "
               "architecture and locals"},
    "cuisine": {"subject": "adult cook preparing a Moroccan dish",
                "environment": "real home kitchen, steam and warm "
                "light"},
    "education": {"subject": "adult teacher with a real object in "
                  "hand", "environment": "bright classroom, natural "
                  "window light"},
    "news": {"subject": "adult reporter on location",
             "environment": "real city street, everyday life behind"},
    "gaming": {"subject": "original game hero in a stylized arena",
               "environment": "colorful original game arena, no "
               "existing franchise elements"},
    "animaux": {"subject": "a cat moving naturally",
                "environment": "sunny Moroccan courtyard with plants"},
    "ninja": {"subject": "original ninja hero",
              "outfit": "dark indigo outfit with a scarf",
              "opponent": "original rival ninja",
              "environment": "old town rooftops at dusk"},
    "animation-ninja": {"subject": "original anime ninja hero with a "
                        "purple scarf",
                        "opponent": "original rival in emerald armor",
                        "environment": "bamboo forest at dusk, painted "
                        "background"},
    "qardouch": {"subject": "two original anthropomorphic monkeys, "
                 "قردوشة standing in black hijab and abaya with gold "
                 "embroidery, قردوش in a brown hoodie, funny darija "
                 "dialogue, concrete request, absurd two-step "
                 "condition, clean looping punchline",
                 "environment": "Moroccan bedroom at dawn with zellige "
                 "headboard and warm lamp, or small Moroccan café"},
    "motivation": {"subject": "adult runner at dawn",
                   "environment": "hill path above a waking city, "
                   "sunrise light"},
}


def _norm(s):
    s = unicodedata.normalize("NFKD", str(s or "").lower())
    s = "".join(c for c in s if not unicodedata.combining(c))
    return re.sub(r"[^0-9a-z\u0600-\u06ff]+", " ", s).strip()


def _now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _atomic_json(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + f".tmp{os.getpid()}")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    os.replace(tmp, path)


@contextmanager
def _locked(store_path):
    """Verrou inter-processus sur le store (durabilité)."""
    lock_path = Path(str(store_path) + ".lock")
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    with open(lock_path, "a+") as fh:
        fcntl.flock(fh, fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(fh, fcntl.LOCK_UN)


def _log_event(event, events_path=EVENTS_LOG):
    events_path = Path(events_path)
    events_path.parent.mkdir(parents=True, exist_ok=True)
    with events_path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps({"at": _now(), **event},
                            ensure_ascii=False) + "\n")


# ---------- index des styles ----------
def build_style_index(index_path=STYLE_INDEX, write=True):
    """Index durable des 21 styles : alias, rôles, défauts Gemini,
    beats, clips GO en cache. Régénéré à chaque appel (source =
    STYLE_SPECS + cache réel), écrit atomiquement."""
    from shadowx_qc import STYLE_SPECS
    from shadowx_gemini_realism import (ANIMATION_STYLES, STYLE_BEATS,
                                        stats as gemini_stats,
                                        _load_index as _gemini_index)
    go_by_style = {}
    for entry in _gemini_index()["entries"].values():
        if entry.get("verdict") == "GO":
            sid = entry["canonical"]["style"]
            go_by_style[sid] = go_by_style.get(sid, 0) + 1
    styles = []
    for sid, spec in STYLE_SPECS.items():
        styles.append({
            "id": sid, "label": spec["label"], "roles": spec["roles"],
            "aliases": STYLE_ALIASES.get(sid, []),
            "kind": ("animation" if sid in ANIMATION_STYLES
                     else "photoreal"),
            "beats": sid in STYLE_BEATS,
            "default_spec": {"style": sid,
                             **STYLE_DEFAULTS.get(sid, {})},
            "cache_go": go_by_style.get(sid, 0),
        })
    index = {"version": PIPELINE_VERSION, "generated_at": _now(),
             "styles_count": len(styles), "styles": styles,
             "gemini_cache": gemini_stats(), "published": False}
    if write:
        _atomic_json(index_path, index)
    return index


def resolve_style(text):
    """Texte libre FR/AR/darija -> style le plus probable + score.
    Alias exact/long d'abord ; jamais de devinette silencieuse :
    score 0 = None, l'appelant demande le style. Une mention
    explicite (« style ShadowX « قردوش » ») prime sur les mots
    génériques du prompt (darija, sketch, peur…)."""
    q = _norm(text)
    if not q:
        return {"style": None, "score": 0, "matched": None}
    best = {"style": None, "score": 0, "matched": None}
    for sid, aliases in STYLE_ALIASES.items():
        for alias in [sid.replace("-", " "), sid] + aliases:
            a = _norm(alias)
            if not a:
                continue
            if q == a:
                score = 100 + len(a)
            elif re.search(rf"(?:^| ){re.escape(a)}(?: |$)", q):
                score = 50 + len(a)
            elif a in q:
                score = 20 + len(a)
            else:
                continue
            # Alias génériques (مغربي, darija…) : jamais devant un
            # personnage/style spécifique (قردوش) — règle Claude.
            if a in ("مغربي", "darija", "maghribi", "merghibi",
                     "sketch", "سكيتش", "دارجة"):
                score = min(score, 30)
            # Style nommé explicitement : « style <alias> » ou
            # « style ShadowX <alias> », alias immédiat (sinon le
            # mot suivant dans la phrase, ex. « cuisine », hérite
            # du bonus). Sans ce bonus, un prompt complet qardouch
            # était résolu sketch-darija à égalité de score
            # (darija=56, قردوشة=56, premier rencontré).
            if re.search(rf"(?:^| )style(?: shadowx)? "
                         rf"{re.escape(a)}(?: |$)", q):
                score += 200
            if score > best["score"]:
                best = {"style": sid, "score": score, "matched": alias}
    return best


# Marqueurs d'un prompt complet collé dans `text` (cas Claude
# 26 déc. 2026, blague frigo) : sans promotion, le texte exact
# était perdu et le brief retombait sur les défauts du style.
_FULL_PROMPT_MARKERS = (
    "titre:", "dialogue verrouillé", "dialogue verrouille",
    "qc bloquant", "sous-titres", "répliques", "repliques",
    "16:9", "9:16", "1080p", "prompt:", "negative:",
)


def looks_like_full_prompt(text):
    """True si `text` est un prompt complet, pas une demande courte.

    Long (>= 500 caractères) ou structuré (>= 2 marqueurs).
    Une demande courte (« tkchab merghibi ») n'est jamais promue :
    le cache GO historique reste servable."""
    t = str(text or "").strip()
    if len(t) >= 500:
        return True
    low = t.lower()
    return sum(m in low for m in _FULL_PROMPT_MARKERS) >= 2


def effective_prompt(prompt=None, custom_prompt=None, text=None):
    """Résout prompt/custom_prompt/text -> (prompt, source, erreur).

    `custom_prompt` est l'alias public de `prompt` (les agents
    l'utilisent spontanément ; l'ignorer perdait leur prompt).
    Deux valeurs différentes = conflit explicite, jamais un choix
    silencieux. Sans prompt, un `text` qui est un prompt complet
    est promu mot pour mot."""
    values = {}
    for field, value in (("prompt", prompt),
                         ("custom_prompt", custom_prompt)):
        if value is None:
            continue
        if not isinstance(value, str) or not value.strip():
            return None, None, (f"{field}_invalide",
                                f"{field} personnalisé non vide requis")
        if len(value) > 8000:
            return None, None, (f"{field}_trop_long",
                                f"{field} personnalisé > 8000 caractères")
        values[field] = value.strip()
    if len(set(values.values())) > 1:
        return None, None, ("prompt_conflict",
                            "prompt et custom_prompt différents : "
                            "en envoyer un seul")
    if values:
        field = "custom_prompt" if "custom_prompt" in values else "prompt"
        return values[field], field, None
    if looks_like_full_prompt(text):
        return str(text).strip(), "text", None
    return None, None, None


# ---------- jobs durables ----------
def _load_jobs(store_path):
    store_path = Path(store_path)
    if store_path.exists():
        return json.loads(store_path.read_text(encoding="utf-8"))
    return {"version": PIPELINE_VERSION, "jobs": {}}


def _job_id(spec, force_new=False):
    blob = json.dumps({k: (_norm(spec.get(k)) if k != "seed"
                           else spec.get(k)) for k in
                       ("style", "subject", "environment", "outfit",
                        "opponent", "custom_prompt", "variant",
                        "seed", "nonce")},
                      sort_keys=True).encode()
    base = "pipe-" + hashlib.sha256(blob).hexdigest()[:16]
    if force_new and not (spec.get("variant") or
                          spec.get("seed") is not None or
                          spec.get("nonce")):
        # force_new sans identité de variante : job neuf unique.
        return f"{base}-new-{uuid.uuid4().hex[:8]}"
    # variant/seed/nonce = identité déterministe : même triplet =
    # même job (idempotent), triplet différent = job différent.
    return base + ("-new" if force_new else "")


def request_pipeline(text=None, style=None, subject=None,
                     environment=None, outfit=None, opponent=None,
                     prompt=None, custom_prompt=None, force_new=False,
                     bypass_cache=False, variant=None, seed=None,
                     nonce=None,
                     store_path=JOBS_STORE, events_path=EVENTS_LOG,
                     cache_index_path=None):
    """Demande -> hit cache GO (0 génération) ou job durable
    awaiting_generation avec brief Gemini pro. Idempotent, sauf
    force_new/bypass_cache : cache jamais servi, job L3 neuf unique,
    prompt personnalisé prioritaire dans le brief. `custom_prompt`
    = alias de `prompt` ; un `text` qui est un prompt complet est
    promu mot pour mot en custom_prompt (jamais perdu)."""
    from shadowx_gemini_realism import (cache_key, lookup, qc_prompt,
                                        CACHE_INDEX)
    force_new = force_new is True
    bypass_cache = bypass_cache is True or force_new
    # variant/seed/nonce (Claude) : validés, jamais ignorés.
    for _name, _val in (("variant", variant), ("nonce", nonce)):
        if _val is not None and (not isinstance(_val, str) or
                                 not _val.strip() or len(_val) > 120):
            return {"ok": False, "error": f"{_name}_invalide",
                    "note": f"{_name}: chaîne non vide <=120 requise"}
    if seed is not None and (isinstance(seed, bool) or
                             not isinstance(seed, int)):
        return {"ok": False, "error": "seed_invalide",
                "note": "seed: entier requis"}
    variant = variant.strip() if variant else None
    nonce = nonce.strip() if nonce else None
    prompt, prompt_source, prompt_error = effective_prompt(
        prompt, custom_prompt, text)
    if prompt_error:
        return {"ok": False, "error": prompt_error[0],
                "note": prompt_error[1]}
    resolved = None
    if not style and (text or prompt):
        resolved = resolve_style(text or prompt)
        style = resolved["style"]
    if not style:
        return {"ok": False, "error": "style_introuvable",
                "note": "précise un style (voir index des 21 styles)",
                "resolved": resolved}
    if style not in STYLE_DEFAULTS:
        return {"ok": False, "error": "style_inconnu", "style": style}
    if prompt:
        # Scénario personnalisé : aucun défaut de style injecté
        # (sujet/décor/tenue/adversaire par défaut contredisaient
        # la blague). Seuls les champs explicites de l'appelant
        # s'appliquent ; sinon renvoi neutre au custom_prompt.
        spec = {"style": style,
                "subject": "exactly the characters described "
                           "in the custom prompt",
                "environment": "exactly the location described "
                               "in the custom prompt"}
    else:
        spec = {"style": style, **STYLE_DEFAULTS[style]}
    for key, val in (("subject", subject), ("environment", environment),
                     ("outfit", outfit), ("opponent", opponent)):
        if val:
            spec[key] = val
    if prompt:
        spec["custom_prompt"] = prompt
    if variant:
        spec["variant"] = variant
    if seed is not None:
        spec["seed"] = seed
    if nonce:
        spec["nonce"] = nonce
    qc = qc_prompt(spec)
    if qc["verdict"] != "GO":
        return {"ok": False, "error": "prompt_no_go",
                "defects": qc["defects"]}
    # P1 (28 déc. 2026) : même en force_new, consulter le cache en
    # lecture seule pour retourner une alternative immédiate
    # étiquetée L0 ; le job L3 neuf reste la voie "nouvelle vidéo".
    from shadowx_cache_problemes import (cache_alternative,
                                         provider_probe, DEADLINE_S)
    alternative = None
    if bypass_cache:
        key, _canonical = cache_key(spec, qc["compiled"])
        found = {"hit": False, "key": key, "brief": qc["compiled"],
                 "cache_bypassed": True}
        try:
            alternative = cache_alternative(
                spec, index_path=cache_index_path or CACHE_INDEX)
        except Exception:
            alternative = None
    else:
        found = lookup(spec, index_path=cache_index_path or CACHE_INDEX)
    probe = provider_probe()
    job_id = _job_id(spec, force_new=bypass_cache)
    with _locked(store_path):
        store = _load_jobs(store_path)
        job = store["jobs"].get(job_id)
        if job is None:
            job = {"id": job_id, "spec": spec, "text": text,
                   "resolved": resolved, "created_at": _now(),
                   "attempts": 0, "published": False,
                   "force_new": force_new,
                   "bypass_cache": bypass_cache,
                   "custom_prompt": prompt,
                   "custom_prompt_source": prompt_source,
                   "variant": variant, "seed": seed, "nonce": nonce,
                   "level": "L3" if bypass_cache else None}
            store["jobs"][job_id] = job
        job["updated_at"] = _now()
        if found["hit"]:
            job.update(status="go", cache_key=found["key"],
                       clip=found["entry"]["clip"],
                       cost_generation=0)
        elif job.get("status") != "go":
            job.update(status="awaiting_generation",
                       cache_key=found["key"],
                       brief=found["brief"],
                       cache_alternative=alternative,
                       provider_available=probe["available"],
                       deadline_s=DEADLINE_S,
                       next="générer sur Gemini pro (compte/solde "
                            "existants, aucun achat) avec brief.prompt, "
                            "télécharger, puis ingest_pipeline ; "
                            "aucun rendu automatique, deadline "
                            f"{DEADLINE_S}s puis blocked + fallback")
        _atomic_json(store_path, store)
    _log_event({"job": job_id, "event": "request",
                "status": job["status"], "style": style,
                "force_new": force_new,
                "bypass_cache": bypass_cache,
                "custom_prompt_source": prompt_source}, events_path)
    return {"ok": True, "job": job, "hit": found["hit"],
            "force_new": force_new, "bypass_cache": bypass_cache,
            "cache_bypassed": bypass_cache,
            "custom_prompt_used": bool(prompt),
            "custom_prompt_source": prompt_source,
            "variant": variant, "seed": seed, "nonce": nonce,
            "level": "L3" if bypass_cache else
                     ("L0" if found["hit"] else "L3"),
            "cache_alternative": alternative,
            "provider_available": probe["available"],
            "provider_reason": probe["reason"],
            "deadline_s": DEADLINE_S,
            "cost_generation": 0 if found["hit"] else None}


def list_jobs(store_path=JOBS_STORE):
    # claude-max : balayage automatique avant lecture, plus jamais
    # d'awaiting_generation éternel découvert à la main.
    try:
        from shadowx_cache_problemes import sweep
        sweep(store_path=store_path)
    except Exception:
        pass
    jobs = _load_jobs(store_path)["jobs"]
    return {"jobs": sorted(jobs.values(),
                           key=lambda j: j.get("created_at", "")),
            "counts": {s: sum(j.get("status") == s
                              for j in jobs.values())
                       for s in ("awaiting_generation", "go",
                                 "quarantine",
                                 "blocked_provider_unavailable")}}


def _normalize_audio(src, dst):
    """Gain mesuré -> -14 LUFS / TP <= -1,5, image copiée, durée
    recalée. Le brut Gemini est ~-24 LUFS : correction auto, pas un
    rejet. Deux passes max, vérifiées par mesure réelle (loudnorm
    1 passe seul sous-corrigeait les sources très basses)."""
    from shadowx_qc_video import measure_video
    dst = Path(dst)
    dst.parent.mkdir(parents=True, exist_ok=True)
    current = Path(src)
    for attempt in range(3):
        m = measure_video(current)
        lufs, tp = m.get("loudness_lufs"), m.get("true_peak_dbtp")
        if lufs is None:
            break
        if abs(lufs + 14.0) <= 0.5 and (tp is None or tp <= -1.5):
            if current != dst:
                import shutil
                shutil.copyfile(current, dst)
            return dst
        gain = -14.0 - lufs
        dur = m.get("duration_s") or 10
        tmp = dst.with_name(dst.stem + f".pass{attempt}.mp4")
        if tp is not None and gain > -1.5 - tp:
            # Conflit loudness/true-peak (source basse mais crêtes
            # hautes, ex. tkchab -18,24 LUFS / TP -0,56) : un gain
            # simple plafonné baissait le niveau (-19,26, quarantaine
            # 25 déc. 2026). loudnorm compresse les crêtes et monte
            # le niveau ; TP cible -2,0 pour la marge de mesure.
            af = ("loudnorm=I=-14:TP=-2:LRA=11,"
                  f"aresample=48000,apad,atrim=0:{dur:.3f}")
        else:
            af = (f"volume={gain:.2f}dB,"
                  "alimiter=limit=0.84:level=false,"
                  f"aresample=48000,apad,atrim=0:{dur:.3f}")
        r = subprocess.run(
            ["ffmpeg", "-y", "-v", "error", "-i", str(current),
             "-map", "0:v:0", "-map", "0:a:0", "-c:v", "copy",
             "-af", af,
             "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
             "-movflags", "+faststart", str(tmp)],
            capture_output=True, text=True)
        if r.returncode != 0:
            raise RuntimeError(
                f"normalisation audio échec: {r.stderr[:300]}")
        current = tmp
    if current != dst:
        import shutil
        shutil.copyfile(current, dst)
    return dst


def ingest_pipeline(job_id, clip_path, realism_proof,
                    store_path=JOBS_STORE, events_path=EVENTS_LOG,
                    cache_index_path=None, cache_dir=None,
                    quarantine_dir=None, work_dir=EXPORT_DIR):
    """Clip généré -> normalisation audio auto -> QC mesuré +
    preuve réalisme -> GO cache servable / NO-GO quarantaine."""
    from shadowx_gemini_realism import (CACHE_DIR, CACHE_INDEX,
                                        QUARANTINE_DIR, extract_planche,
                                        ingest, qc_master_clip)
    with _locked(store_path):
        store = _load_jobs(store_path)
        job = store["jobs"].get(job_id)
    if job is None:
        return {"ok": False, "error": "job_introuvable", "job": job_id}
    if job.get("status") == "go":
        return {"ok": True, "job": job, "note": "déjà GO, idempotent"}
    clip_path = Path(clip_path)
    if not clip_path.exists():
        return {"ok": False, "error": "clip_absent", "clip": str(clip_path)}
    spec = job["spec"]
    raw_qc = qc_master_clip(clip_path, realism_proof,
                            style=spec["style"])
    audio_codes = {"loudness", "true_peak", "sample_rate",
                   "av_desync", "silence"}
    defects = {d["code"] for d in raw_qc["defects"]}
    source, normalized = clip_path, False
    if defects and defects <= audio_codes:
        source = _normalize_audio(
            clip_path, Path(work_dir) / job_id / "normalized.mp4")
        normalized = True
    entry = ingest(source, spec, realism_proof,
                   index_path=cache_index_path or CACHE_INDEX,
                   cache_dir=cache_dir or CACHE_DIR,
                   quarantine_dir=quarantine_dir or QUARANTINE_DIR)
    planche = None
    try:
        planche = str(extract_planche(
            source, Path(work_dir) / job_id / "planche.jpg"))
    except Exception:
        planche = None
    with _locked(store_path):
        store = _load_jobs(store_path)
        job = store["jobs"][job_id]
        job["attempts"] = job.get("attempts", 0) + 1
        job["updated_at"] = _now()
        job["audio_normalized"] = normalized
        job["planche"] = planche
        job["qc"] = {"verdict": entry["verdict"],
                     "counts": entry["counts"],
                     "defects": entry["defects"],
                     "measured": entry["measured"]}
        if entry["verdict"] == "GO":
            job.update(status="go", clip=entry["clip"],
                       cost_generation_next=0,
                       next="export_9x16 ou servir depuis le cache")
        else:
            job.update(status="quarantine", clip=entry["clip"],
                       next="régénérer (nouvelle prise Gemini) puis "
                            "ré-ingest ; quarantaine jamais servie")
        _atomic_json(store_path, store)
    _log_event({"job": job_id, "event": "ingest",
                "status": job["status"], "normalized": normalized},
               events_path)
    build_style_index()
    return {"ok": entry["verdict"] == "GO", "job": job}


def export_9x16(job_id, store_path=JOBS_STORE, work_dir=EXPORT_DIR):
    """Master GO -> export 1080x1920 fond flouté (sujets entiers),
    QC mesuré final. Refuse tout job non GO."""
    from shadowx_qc_video import audit_file
    store = _load_jobs(store_path)
    job = store["jobs"].get(job_id)
    if job is None or job.get("status") != "go":
        return {"ok": False, "error": "job_non_go", "job": job_id}
    src = ROOT / job["clip"] if not Path(job["clip"]).is_absolute() \
        else Path(job["clip"])
    out = Path(work_dir) / job_id / "export-9x16.mp4"
    out.parent.mkdir(parents=True, exist_ok=True)
    # Source déjà 9:16 (ex. tkchab 720x1280) : scale direct, le fond
    # flouté diluait le mouvement (freeze 1,875 s NO-GO) et le
    # ré-encodage AAC décalait la loudness (-14,07 -> -14,56).
    # Audio déjà normalisé à l'ingest : copie, jamais ré-encodé.
    from shadowx_qc_video import measure_video
    m = measure_video(src)
    w, h = m.get("width") or 0, m.get("height") or 0
    if h and abs(w / h - 9 / 16) < 0.02:
        vf = "[0:v]scale=1080:1920:flags=lanczos,format=yuv420p[v]"
    else:
        vf = ("[0:v]split[a][b];"
              "[a]scale=1080:1920:force_original_aspect_ratio=increase,"
              "crop=1080:1920,gblur=sigma=40[bg];"
              "[b]scale=1080:-2[fg];"
              "[bg][fg]overlay=(W-w)/2:(H-h)/2,format=yuv420p[v]")
    r = subprocess.run(
        ["ffmpeg", "-y", "-v", "error", "-i", str(src),
         "-filter_complex", vf, "-map", "[v]", "-map", "0:a:0",
         "-c:v", "libx264", "-preset", "medium", "-crf", "18",
         "-r", "24", "-c:a", "copy",
         "-movflags", "+faststart", str(out)],
        capture_output=True, text=True)
    if r.returncode != 0:
        return {"ok": False, "error": "export_echec",
                "detail": r.stderr[:300]}
    audit = audit_file(out)
    with _locked(store_path):
        store = _load_jobs(store_path)
        store["jobs"][job_id]["export_9x16"] = {
            "path": str(out), "verdict": audit["verdict"],
            "counts": audit["counts"], "measured": audit["measured"]}
        _atomic_json(store_path, store)
    return {"ok": audit["verdict"] == "GO", "export": str(out),
            "audit": audit}


def pipeline_stats(store_path=JOBS_STORE):
    from shadowx_gemini_realism import stats as gemini_stats
    index = build_style_index()
    return {"version": PIPELINE_VERSION,
            "styles_indexed": index["styles_count"],
            "styles_with_beats": sum(s["beats"] for s in index["styles"]),
            "gemini_cache": gemini_stats(),
            "jobs": list_jobs(store_path)["counts"],
            "published": False}


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv:
        print(__doc__)
        return 2
    cmd, rest = argv[0], argv[1:]
    opts, pos = {}, []
    i = 0
    while i < len(rest):
        if rest[i].startswith("--") and i + 1 < len(rest):
            opts[rest[i][2:]] = rest[i + 1]
            i += 2
        else:
            pos.append(rest[i])
            i += 1
    if cmd == "index":
        out = build_style_index()
        out = {"styles_count": out["styles_count"],
               "gemini_cache": out["gemini_cache"],
               "index": str(STYLE_INDEX)}
    elif cmd == "resolve":
        out = resolve_style(" ".join(pos))
    elif cmd == "request":
        out = request_pipeline(
            text=" ".join(pos) or None, style=opts.get("style"),
            subject=opts.get("subject"),
            environment=opts.get("environment"),
            outfit=opts.get("outfit"), opponent=opts.get("opponent"),
            prompt=opts.get("prompt"),
            force_new=opts.get("force-new") in ("1", "true", "yes"),
            bypass_cache=opts.get("bypass-cache") in
            ("1", "true", "yes"))
    elif cmd == "jobs":
        out = list_jobs()
    elif cmd == "ingest":
        proof = json.loads(Path(opts["proof"]).read_text(
            encoding="utf-8"))
        out = ingest_pipeline(pos[0], pos[1], proof)
    elif cmd == "export":
        out = export_9x16(pos[0])
    elif cmd == "stats":
        out = pipeline_stats()
    else:
        print(f"commande inconnue: {cmd}", file=sys.stderr)
        return 2
    print(json.dumps(out, ensure_ascii=False, indent=1, default=str))
    return 0 if out.get("ok", True) else 1


if __name__ == "__main__":
    raise SystemExit(main())
