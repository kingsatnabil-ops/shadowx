#!/usr/bin/env python3
"""ShadowX équipe 2 — personnages cache : preuve Kardouch + gardes dures.

Améliorations prouvées (26 déc. 2026, local, 0 €, rien publié) :

1. Registre effectif ancré sur preuve, en LECTURE SEULE. Le registre
   durable dit encore Kardouch `requires_cache_face=true` alors que son
   sketch GO (7,625 s, QC 0/0) est en cache. Ce module ne réécrit pas
   le registre partagé : il vérifie la preuve (rapport GO 0 critique /
   0 majeur + SHA-256 du clip == rapport + sous-titres arabes exacts)
   et n'abaisse `requires_cache_face` à False QUE si tout concorde.
   Hash faux ou QC non GO = Kardouch reste bloqué. Tenue/voix ancrées
   sur le clip réel (tablier vert, pitch 0, rate 1,0) au lieu des
   valeurs arbitraires du profil initial (-3 demi-tons, hue -30°).
2. Garde anti-caption mensongère au rendu : un profil
   `requires_cache_face` (Hajja Fatima, Yassine) est REFUSÉ au rendu
   et en caption, même si `qc_cast` le déclare GO. Une caption ne peut
   nommer qu'un personnage présent, et pour Kardouch seules les
   répliques arabes exactes du clip sont acceptées (voix = sous-titre).
   Le caractère change la livraison (pitch/tempo), jamais les mots :
   les sous-titres sont incrustés et synchrones.
3. Variantes bornées deux fois : bornes absolues existantes
   (shadowx_characters.BOUNDS) ET bornes plus strictes équipe 2,
   clés inconnues / booléens / NaN / inf refusés (une faute de frappe
   ne passe plus en silence). QC variantes : chaque axe (voix,
   caractère, physique) doit différer de façon mesurée, distance
   totale >= 1,0 (distinctness existante).
4. Fiche personnage générée déterministe (hash de graine, stable
   entre versions Python) : nom sans collision avec les 7 du registre
   ni nom protégé, rôle/tenue COHÉRENTS entre fiche et brief (le
   générateur existant re-tirait le rôle dans le brief), paramètres
   dans les bornes, distance >= 1,0 vs même style, statut
   `en_attente_entree_cache`, `requires_cache_face=True`,
   non rendable. Le brief d'entrée cache est structuré avec critères
   QC d'entrée mesurables.

Limite honnête : aucun nouveau visage photoréaliste n'est créé ici.
Un nouveau visage doit entrer UNE fois dans le cache en GO
(génération Gemini pro / Flow sur compte existant), ensuite ses
variantes voix/caractère/physique sont du calcul local à coût 0.
Jugement réalisme final : Nabil.
"""
import copy
import hashlib
import json
import math
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
import shadowx_characters as base_mod  # lecture/réutilisation, jamais modifié

REGISTRY = ROOT / "data" / "characters.json"
# Correction Nabil 26 déc. 2026 : Kardouch = قردوش SINGE hoodie marron.
KARDOUCH_DIR = ROOT / "exports" / "sketch-qardouch-singe"
KARDOUCH_CLIP = KARDOUCH_DIR / "sketch-qardouch-singe-9x16.mp4"
KARDOUCH_RAPPORT = KARDOUCH_DIR / "rapport.json"
# Ancien vendeur jus : personnage distinct renommé, preuve séparée.
VENDEUR_DIR = ROOT / "exports" / "sketchs-cache-only" / "sketch-kardouch"
VENDEUR_CLIP = VENDEUR_DIR / "sketch-kardouch-9x16.mp4"
VENDEUR_RAPPORT = VENDEUR_DIR / "rapport.json"
OUT = ROOT / "exports" / "personnages-equipe2"

# Bornes équipe 2 : plus strictes que BOUNDS, anti-dérive cumulative.
BOUNDS2 = {
    "voice_pitch_semitones": (-3.0, 3.0),
    "voice_rate": (0.92, 1.10),
    "physique_zoom": (1.0, 1.15),
    "physique_hue_deg": (-25.0, 25.0),
    "physique_saturation": (0.85, 1.20),
    "physique_contrast": (0.95, 1.10),
}
VARIANT_KEYS = set(BOUNDS2) | {"id", "traits", "tenue"}
# Seuils mesurés par axe pour déclarer deux variantes distinctes.
AXIS_MIN = {"pitch": 1.5, "rate": 0.06, "hue": 15.0, "zoom": 0.06,
            "distance": 1.0}

KARDOUCH_ANCHORED = {
    "name": "قردوش",
    "cache_style": "sketch-qardouch-singe",
    "genre": "neutre",
    "voice_pitch_semitones": 0.0,
    "voice_rate": 1.0,
    "physique_zoom": 1.0,
    "physique_hue_deg": 0.0,
    "physique_saturation": 1.0,
    "physique_contrast": 1.0,
    "tenue": "singe, hoodie marron",
}
VENDEUR_ANCHORED = {
    "name": "كاردوش بائع العصير",
    "cache_style": "sketch-darija",
    "genre": "homme",
    "voice_pitch_semitones": 0.0,
    "voice_rate": 1.0,
    "physique_zoom": 1.0,
    "physique_hue_deg": 0.0,
    "physique_saturation": 1.0,
    "physique_contrast": 1.0,
    "tenue": "casquette beige, chemise rayee rouge/blanc, tablier vert, "
             "stand jus d'orange",
}


def _sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def verify_evidence(clip, rapport, duration_s, name_ar):
    """Preuve GO vérifiée par hash. Tout écart = non prouvé (bloqué)."""
    clip, rapport = Path(clip), Path(rapport)
    if not clip.exists() or not rapport.exists():
        return {"ok": False, "raison": "clip ou rapport absent"}
    try:
        data = json.loads(rapport.read_text(encoding="utf-8"))
    except (ValueError, OSError) as exc:
        return {"ok": False, "raison": f"rapport illisible: {exc}"}
    qc = data.get("qc_mesure") or {}
    lines = [s.get("texte", "") for s in data.get("sous_titres_arabes_exacts", [])]
    checks = {
        "verdict_ingest_go": data.get("verdict_ingest") == "GO",
        "qc_go": qc.get("verdict") == "GO",
        "qc_zero_critique": qc.get("critical") == 0,
        "qc_zero_majeur": qc.get("major") == 0,
        "hash_clip": _sha256(clip) == data.get("sha256"),
        "duree": abs(float(qc.get("duration_s") or 0) - duration_s) < 0.01,
        "sous_titres_exactes": len(lines) == 3 and all(lines)
        and any(name_ar in line for line in lines),
        "non_publie": data.get("published") is False,
    }
    return {"ok": all(checks.values()), "checks": checks,
            "sha256": data.get("sha256"), "duration_s": qc.get("duration_s"),
            "loudness_lufs": qc.get("loudness_lufs"),
            "exact_lines": lines, "clip": str(clip)}


def verify_kardouch_evidence(clip=KARDOUCH_CLIP, rapport=KARDOUCH_RAPPORT):
    """قردوش singe hoodie marron : preuve clip GO 9,0 s + hash."""
    return verify_evidence(clip, rapport, 9.0, "قردوش")


def verify_vendeur_evidence(clip=VENDEUR_CLIP, rapport=VENDEUR_RAPPORT):
    """Ancien vendeur jus renommé distinct : preuve clip GO 7,625 s."""
    return verify_evidence(clip, rapport, 7.625, "كاردوش")


def effective_registry(registry_path=REGISTRY, clip=KARDOUCH_CLIP,
                       rapport=KARDOUCH_RAPPORT):
    """Registre + overlay Kardouch prouvé. N'écrit RIEN sur disque."""
    data = json.loads(Path(registry_path).read_text(encoding="utf-8"))
    chars = copy.deepcopy(data["characters"])
    evidence = verify_kardouch_evidence(clip, rapport)
    vendeur_evidence = verify_vendeur_evidence()
    overlays = {"kardouch": (evidence, KARDOUCH_ANCHORED),
                "kardouch-vendeur-jus": (vendeur_evidence, VENDEUR_ANCHORED)}
    for p in chars:
        if p["id"] not in overlays:
            continue
        ev, anchored = overlays[p["id"]]
        if not ev["ok"]:
            p["requires_cache_face"] = True  # preuve absente/fausse = bloque
            continue
        p.update(anchored)
        p["requires_cache_face"] = False
        p["voice"] = base_mod.VOICES[p["genre"]]
        p["dialogue"] = next((l for l in ev["exact_lines"]
                              if anchored["name"].split()[0] in l),
                             ev["exact_lines"][0])
        p["exact_lines"] = ev["exact_lines"]
        p["cache_clip"] = ev["clip"]
        p["cache_clip_sha256"] = ev["sha256"]
        p["fingerprint"] = hashlib.sha256(json.dumps(
            {k: p[k] for k in sorted(p) if k != "fingerprint"},
            sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:16]
    return {"characters": chars, "kardouch_evidence": evidence,
            "vendeur_evidence": vendeur_evidence,
            "principe": "lecture seule, overlay seulement si preuve GO+hash"}


def _check_number(key, value):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{key}={value!r} non numerique refuse")
    if not math.isfinite(value):
        raise ValueError(f"{key}={value} non fini refuse")
    lo, hi = BOUNDS2[key]
    if not lo <= value <= hi:
        raise ValueError(f"{key}={value} hors bornes equipe2 [{lo},{hi}] "
                         "(morphing/derive refuse)")


def make_variant(profile, **changes):
    """Variante voix/caractère/physique bornée, ou refus explicite."""
    unknown = set(changes) - VARIANT_KEYS
    if unknown:
        raise ValueError(f"cles inconnues refusees (faute de frappe ?): "
                         f"{sorted(unknown)}")
    for key in BOUNDS2:
        if key in changes:
            _check_number(key, changes[key])
    if "traits" in changes:
        traits = changes["traits"]
        if (not isinstance(traits, list) or not 1 <= len(traits) <= 2
                or any(t not in base_mod.TRAITS for t in traits)
                or len(set(traits)) != len(traits)):
            raise ValueError(f"traits invalides: {traits!r}")
    p = {**copy.deepcopy(profile), **changes}
    # validate() existant : bornes absolues, traits, nom protege, genre.
    defects = base_mod.validate(p)
    if defects:
        raise ValueError(json.dumps(defects, ensure_ascii=False))
    p["voice"] = base_mod.VOICES[p["genre"]]
    # Mots verrouilles si le clip porte des sous-titres exactes :
    # le caractere change la livraison, jamais la replique.
    if not p.get("exact_lines"):
        p["dialogue"] = base_mod.DIALOGUES[p["traits"][0]]
    p["fingerprint"] = hashlib.sha256(json.dumps(
        {k: p[k] for k in sorted(p) if k != "fingerprint"},
        sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:16]
    return p


def axis_deltas(a, b):
    return {
        "pitch": round(abs(a["voice_pitch_semitones"]
                           - b["voice_pitch_semitones"]), 3),
        "rate": round(abs(a["voice_rate"] - b["voice_rate"]), 3),
        "hue": round(abs(a["physique_hue_deg"] - b["physique_hue_deg"]), 3),
        "zoom": round(abs(a["physique_zoom"] - b["physique_zoom"]), 3),
        "caractere": a["traits"][0] != b["traits"][0],
        "distance": base_mod.distinctness(a, b),
    }


def qc_variants(profiles):
    """GO seulement si chaque paire differe sur voix+caractere+physique."""
    defects = []
    for i in range(len(profiles)):
        for j in range(i + 1, len(profiles)):
            a, b = profiles[i], profiles[j]
            d = axis_deltas(a, b)
            pair = f"{a['id']}~{b['id']}"
            if d["pitch"] < AXIS_MIN["pitch"] and d["rate"] < AXIS_MIN["rate"]:
                defects.append({"severity": "major", "code": "voice_not_distinct",
                                "message": f"{pair} voix {d} sous seuils"})
            if not d["caractere"]:
                defects.append({"severity": "major",
                                "code": "character_not_distinct",
                                "message": f"{pair} meme trait dominant"})
            if d["hue"] < AXIS_MIN["hue"] and d["zoom"] < AXIS_MIN["zoom"]:
                defects.append({"severity": "major",
                                "code": "physique_not_distinct",
                                "message": f"{pair} physique {d} sous seuils"})
            if d["distance"] < AXIS_MIN["distance"]:
                defects.append({"severity": "major", "code": "not_distinct",
                                "message": f"{pair} distance {d['distance']} < 1.0"})
    crit = sum(1 for x in defects if x["severity"] == "critical")
    maj = sum(1 for x in defects if x["severity"] == "major")
    return {"verdict": "GO" if crit == 0 and maj == 0 else "NO-GO",
            "critical": crit, "major": maj, "defects": defects}


def assert_renderable(profile, caption="", present_ids=None,
                      registry_chars=None):
    """Garde dure avant tout rendu/caption. Refus = ValueError."""
    if profile.get("requires_cache_face"):
        raise ValueError(
            f"{profile['id']}: requires_cache_face=true, visage absent du "
            "cache GO — rendu et caption refuses (jamais de caption "
            "mensongere sur un autre visage)")
    defects = base_mod.validate(profile)
    if defects:
        raise ValueError(json.dumps(defects, ensure_ascii=False))
    present = set(present_ids or {profile["id"]})
    if caption:
        for other in (registry_chars or []):
            if other["name"].lower() in caption.lower() \
                    and other["id"] not in present:
                raise ValueError(
                    f"caption nomme {other['name']} absent de l'image: "
                    "refusee")
        exact = profile.get("exact_lines")
        if exact and caption not in exact:
            raise ValueError(
                "caption hors repliques arabes exactes du clip refusee "
                "(voix = sous-titre, aucun mot invente)")
    return True


def kardouch_variants(chars=None):
    """Base ancree + 2 variantes distinctes sur les 3 axes, QC cast."""
    chars = chars or effective_registry()["characters"]
    base = next(p for p in chars if p["id"] == "kardouch")
    assert_renderable(base, registry_chars=chars)
    grave = make_variant(
        base, id="kardouch-malin-grave", traits=["malin", "calme"],
        voice_pitch_semitones=-2.0, voice_rate=0.96,
        physique_zoom=1.08, physique_hue_deg=-18.0,
        physique_saturation=1.12, physique_contrast=1.05)
    vif = make_variant(
        base, id="kardouch-drole-vif", traits=["bavard", "drole"],
        voice_pitch_semitones=2.0, voice_rate=1.06,
        physique_zoom=1.0, physique_hue_deg=20.0,
        physique_saturation=0.90, physique_contrast=0.98)
    profiles = [base, grave, vif]
    return {"base": base, "variants": [grave, vif],
            "qc_cast": base_mod.qc_cast(profiles),
            "qc_variants": qc_variants(profiles),
            "deltas": {f"{a['id']}~{b['id']}": axis_deltas(a, b)
                       for i, a in enumerate(profiles)
                       for b in profiles[i + 1:]}}


# --- Fiche personnage generee deterministe (sans visage, sans rendu) ----
# (nom, genre) : genre toujours coherent avec le prenom.
FIRST = [("Nour", "femme"), ("Omar", "homme"), ("Lina", "femme"),
         ("Reda", "homme"), ("Meryem", "femme"), ("Sofiane", "homme"),
         ("Imane", "femme"), ("Adil", "homme"), ("Hicham", "homme"),
         ("Karim", "homme"), ("Yasmine", "femme"), ("Zineb", "femme"),
         ("Tarik", "homme"), ("Sanaa", "femme")]
# Roles neutres (activite), coherents quel que soit le genre.
ROLES = ["vente de fleurs au souk", "mecanique du quartier",
         "enseignement de musique", "peche a Essaouira",
         "patisserie a Meknes", "guidage de medina", "oud au cafe",
         "couture de caftans", "petit taxi", "librairie a Rabat"]
OUTFITS = {"femme": ["takchita vert emeraude",
                     "caftan bordeaux a ceinture mdamma",
                     "abaya sable et foulard colore",
                     "djellaba bleu nuit brodee"],
           "homme": ["djellaba bleu nuit brodee",
                     "djellaba beige a capuche",
                     "gandoura blanche brodee",
                     "chemise rayee et tablier de travail"]}


def _pick(seed, salt, pool):
    digest = hashlib.sha256(f"shadowx-equipe2:{seed}:{salt}".encode()).digest()
    return pool[int.from_bytes(digest[:4], "big") % len(pool)]


def _pick_num(seed, salt, choices):
    return _pick(seed, salt, choices)


def generate_fiche(seed, chars=None):
    """Nouvelle fiche originale deterministe, brief d'entree cache.

    Aucun rendu, aucun visage invente : requires_cache_face=True,
    rendable seulement apres entree GO du visage dans le cache.
    """
    if isinstance(seed, bool) or not isinstance(seed, int) \
            or not 0 <= seed <= 999_999:
        raise ValueError(f"graine invalide: {seed!r} (entier 0..999999)")
    chars = chars or effective_registry()["characters"]
    existing = {p["name"].lower() for p in chars}
    name, genre = _pick(seed, "name", FIRST)
    tries = 0
    while name.lower() in existing or any(
            prot in name.lower() for prot in base_mod.PROTECTED):
        tries += 1
        name, genre = _pick(seed, f"name{tries}", FIRST)
        if tries > 50:
            raise ValueError("aucun nom libre trouve")
    role = _pick(seed, "role", ROLES)
    outfit = _pick(seed, "outfit", OUTFITS[genre])
    trait = _pick(seed, "trait", sorted(base_mod.TRAITS))
    fiche = {
        "id": f"gen-equipe2-{seed}", "name": name, "role": role,
        "tenue": outfit, "genre": genre, "cache_style": "sketch-darija",
        "traits": [trait],
        "voice_pitch_semitones": float(_pick_num(
            seed, "pitch", [-3, -2, -1, 1, 2, 3])),
        "voice_rate": _pick_num(seed, "rate", [0.94, 0.97, 1.0, 1.03, 1.06]),
        "physique_zoom": _pick_num(seed, "zoom", [1.0, 1.05, 1.10]),
        "physique_hue_deg": float(_pick_num(
            seed, "hue", [-25, -15, 15, 25])),
        "physique_saturation": _pick_num(seed, "sat", [0.9, 1.0, 1.1]),
        "physique_contrast": _pick_num(seed, "contrast", [0.98, 1.0, 1.05]),
        "requires_cache_face": True,
        "statut": "en_attente_entree_cache",
        "renderable": False,
        "cout_generation_actuel": 0,
    }
    fiche["voice"] = base_mod.VOICES[genre]
    fiche["dialogue_brief"] = base_mod.DIALOGUES[trait]
    # Distance mesuree vs personnages du meme style deja au registre.
    same = [p for p in chars if p["cache_style"] == fiche["cache_style"]]
    fiche["distance_min_registre"] = min(
        (base_mod.distinctness(fiche, p) for p in same), default=None)
    fiche["brief_entree_cache"] = {
        "prompt": (f"Personnage original {name}, {role}, tenue {outfit}, "
                   "photoréaliste, décor marocain, dialogue darija exact : "
                   f"« {fiche['dialogue_brief']} », identité verrouillée, "
                   "aucun texte incrusté sauf sous-titres arabes exacts "
                   "de la réplique."),
        "negatif": ("aucun personnage protégé, aucun morphing visage/fond, "
                    "aucune main déformée, aucun logo, aucun mot inventé"),
        "qc_entree": {
            "format": "1080x1920, 24 fps, h264+aac 48 kHz",
            "loudness_lufs": "-14 ±0,5, true peak <= -1,5 dBTP",
            "av_gap_max_s": 0.04,
            "verdict_requis": "GO 0 critique / 0 majeur (shadowx_qc_video)",
            "sous_titres": "arabes exacts = parole, relus sur planche",
            "provenance": "sha256 du clip consigné avant entrée cache",
        },
        "apres_entree_go": ("requires_cache_face=false, variantes "
                            "voix/caractère/physique bornées à coût 0"),
    }
    fiche["fingerprint"] = hashlib.sha256(json.dumps(
        fiche, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:16]
    return fiche


def render_kardouch_variant(profile, out_dir=OUT):
    """Rendu local depuis le clip GO de Kardouch, QC mesure GO seulement.

    Meme tempo image+voix (sous-titres incrustes restent synchrones),
    pitch rubberband (mots inchanges), zoom ancre bas (sous-titres
    jamais coupes), hue/saturation bornes. Aucun reseau, cout 0.
    """
    assert_renderable(profile)
    clip = Path(profile["cache_clip"])
    if _sha256(clip) != profile["cache_clip_sha256"]:
        raise ValueError("hash clip Kardouch != preuve: rendu refuse")
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    tempo = profile["voice_rate"]
    pitch = 2 ** (profile["voice_pitch_semitones"] / 12.0)
    total = round(7.625 / tempo * 24) / 24
    z = profile["physique_zoom"]
    w, h = int(1080 * z) // 2 * 2, int(1920 * z) // 2 * 2
    raw = out_dir / f"{profile['id']}-raw.mp4"
    final = out_dir / f"{profile['id']}-9x16.mp4"
    subprocess.run(
        ["ffmpeg", "-y", "-v", "error", "-i", str(clip),
         "-filter_complex",
         f"[0:v]setpts=PTS/{tempo},scale={w}:{h},"
         f"crop=1080:1920:(iw-1080)/2:ih-1920,"
         f"hue=h={profile['physique_hue_deg']}:"
         f"s={profile['physique_saturation']},"
         f"eq=contrast={profile['physique_contrast']},"
         f"fps=24,format=yuv420p,trim=0:{total:.3f},"
         f"setpts=PTS-STARTPTS[v];"
         f"[0:a]rubberband=tempo={tempo:.4f}:pitch={pitch:.4f},"
         f"aresample=48000,atrim=0:{total:.3f},asetpts=PTS-STARTPTS,"
         f"apad=whole_dur={total:.3f}[a]",
         "-map", "[v]", "-map", "[a]", "-c:v", "libx264",
         "-preset", "veryfast", "-crf", "18", "-c:a", "aac",
         "-b:a", "192k", "-ar", "48000", "-ac", "2", str(raw)],
        check=True)
    probe = subprocess.run(
        ["ffmpeg", "-i", str(raw), "-af",
         "loudnorm=I=-14:TP=-2:LRA=11:print_format=json", "-f", "null", "-"],
        capture_output=True, text=True)
    stats, _ = json.JSONDecoder().raw_decode(
        probe.stderr[probe.stderr.rindex("{"):])
    loud = ("loudnorm=I=-14:TP=-2:LRA=11:linear=true"
            f":measured_I={stats['input_i']}:measured_TP={stats['input_tp']}"
            f":measured_LRA={stats['input_lra']}"
            f":measured_thresh={stats['input_thresh']}"
            f":offset={stats['target_offset']}")
    subprocess.run(
        ["ffmpeg", "-y", "-v", "error", "-i", str(raw), "-c:v", "copy",
         "-af", loud + f",atrim=0:{total - 1/24:.4f},"
         f"apad=whole_dur={total - 1/24:.4f}",
         "-t", f"{total:.4f}", "-c:a", "aac", "-b:a", "192k",
         "-ar", "48000", "-ac", "2", str(final)], check=True)
    raw.unlink()
    from shadowx_qc_video import measure_video, qc_measured_video, verdict
    measured = measure_video(str(final))
    defects = qc_measured_video(measured)
    verd = verdict(defects)
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(final),
                    "-vf", "fps=1,scale=270:480,tile=4x2",
                    "-frames:v", "1",
                    str(out_dir / f"{profile['id']}-planche.jpg")],
                   check=True)
    result = {"id": profile["id"], "file": str(final),
              "planche": str(out_dir / f"{profile['id']}-planche.jpg"),
              "params": {k: profile[k] for k in
                         ("traits", "voice_pitch_semitones", "voice_rate",
                          "physique_zoom", "physique_hue_deg",
                          "physique_saturation", "physique_contrast")},
              "sha256": _sha256(final), "verdict": verd["verdict"],
              "critical": verd["counts"]["critical"],
              "major": verd["counts"]["major"],
              "defects": defects, "measured": measured,
              "cout_generation": 0, "published": False}
    if verd["verdict"] != "GO":
        raise SystemExit(f"variante NO-GO refusee: {defects}")
    return result


def summary(render=False):
    reg = effective_registry()
    chars = reg["characters"]
    kv = kardouch_variants(chars)
    blocked = [p["id"] for p in chars if p.get("requires_cache_face")]
    out = {
        "registre_personnages": len(chars),
        "kardouch_preuve_ok": reg["kardouch_evidence"]["ok"],
        "kardouch_checks": reg["kardouch_evidence"]["checks"],
        "kardouch_requires_cache_face": next(
            p.get("requires_cache_face", False) for p in chars
            if p["id"] == "kardouch"),
        "bloques_sans_visage_cache": blocked,
        "qc_cast": kv["qc_cast"], "qc_variants": kv["qc_variants"],
        "deltas": kv["deltas"],
        "fiche_generee_exemple": generate_fiche(7, chars),
        "cout_generation": 0, "published": False,
    }
    if render:
        out["rendus"] = [render_kardouch_variant(p) for p in kv["variants"]]
        OUT.mkdir(parents=True, exist_ok=True)
        (OUT / "rapport.json").write_text(
            json.dumps(out, ensure_ascii=False, indent=2, default=str),
            encoding="utf-8")
    return out


if __name__ == "__main__":
    argv = sys.argv[1:]
    if argv[:1] == ["generate"] and len(argv) == 2:
        print(json.dumps(generate_fiche(int(argv[1])),
                         ensure_ascii=False, indent=2))
    else:
        print(json.dumps(summary(render=argv[:1] == ["render"]),
                         ensure_ascii=False, indent=2, default=str))
