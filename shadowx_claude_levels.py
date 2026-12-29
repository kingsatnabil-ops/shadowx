#!/usr/bin/env python3
"""ShadowX — plan Claude niveaux L0-L3 (26 déc. 2026).

Corrige les défauts rejetés (« autres visages / autres blagues » 😢) :
étiquetage honnête par niveau dans le manifeste, bouche visible +
nouvelle blague refusée sans lip-sync MESURÉ, voie sûre voix off /
plans réaction, seuils d'identité, inventaire cache, dédup blagues.

Niveaux (le niveau est CALCULÉ depuis les faits, jamais déclaré) :
  L0  cache exact      — hit GO servi tel quel, coût génération 0.
  L1  variante cache   — même dialogue/audio d'origine, cadrages,
                         captions, ordre, grade. Pas une génération.
  L2  nouvelle blague sur cache — dialogue neuf SANS bouche visible
                         qui parle : voix off + plans réaction/dos/
                         objet, OU lip-sync mesuré au seuil.
                         Pas un nouveau visage, pas une génération.
  L3  génération vraie — nouveaux pixels par modèle génératif
                         (Gemini pro/Flow/Wan GPU), identité mesurée
                         au seuil, QC preuve. Seul niveau autorisé à
                         s'appeler génération/régénération/nouveau visage.

Règles bloquantes, mesure absente = refus :
- Manifeste obligatoire : level calculé + label honnête + sources
  (hash) + dialogue_source + mouth_visible + preuves. Un label qui
  dépasse le niveau calculé (« génération » en L0-L2) = NO-GO.
- Bouche visible + dialogue neuf : lip-sync mesuré exigé
  (SyncNet LSE-C >= 6,0 et LSE-D <= 8,0, ou offset <= 40 ms et
  couverture >= 90 %). Sinon NO-GO, avec transformation proposée
  voix off / réaction (make_voiceover_reaction_plan).
- Identité : personnage requires_cache_face = jamais servi/nommé ;
  L3 / nouveau visage : ArcFace cosine >= 0,55, écart-type < 0,05,
  >= 20 images mesurées. Inconnu = bloqué.
- Blagues : empreinte normalisée FR/AR/darija, doublon exact ou
  similarité >= 0,82 avec le registre = NO-GO (dédup).
- Inventaire cache : GO servables / quarantaine jamais servie,
  personnages servables/bloqués, styles, blagues enregistrées.

Ne génère rien, ne publie rien, 0 €.
"""
import hashlib
import json
import re
import unicodedata
from difflib import SequenceMatcher
from pathlib import Path

ROOT = Path(__file__).resolve().parent
JOKES_REGISTRY = ROOT / "data" / "jokes-registry.json"

LEVELS = {
    "L0": "cache exact (hit GO, coût génération 0)",
    "L1": "variante cache (même dialogue d'origine)",
    "L2": "nouvelle blague sur cache (voix off/réaction ou lip-sync mesuré)",
    "L3": "génération vraie (nouveaux pixels, identité mesurée)",
}
GENERATION_WORDS = re.compile(
    r"génér|generat|régénér|regener|nouveau visage|new face|"
    r"nouvelle personne|photoreal.*nouveau", re.I)
NEW_DIALOGUE = {"tts", "tts_new", "new_voice", "voix_neuve",
                "voiceover_new", "voiceover", "voix_off"}
ORIGINAL_DIALOGUE = {"cache_audio", "original", "source_audio", "cache",
                     "gemini_bank", "gemini_voice_bank", "voice_bank"}
LIPSYNC_METHODS = {"syncnet", "musetalk", "latentsync", "wav2lip",
                   "mouth_offset", "frame_mouth_offset"}
LSE_C_MIN, LSE_D_MAX = 6.0, 8.0
OFFSET_MS_MAX, COVERAGE_MIN = 40.0, 0.90
IDENTITY_COSINE_MIN, IDENTITY_STD_MAX, IDENTITY_SAMPLES_MIN = 0.55, 0.05, 20
JOKE_SIMILARITY_MAX = 0.82


def _defect(code, check, message):
    return {"code": code, "check": check, "severity": "critical",
            "message": message}


# ---------------------------------------------------------- blagues --
_ARABIC_FOLD = str.maketrans({
    "أ": "ا", "إ": "ا", "آ": "ا", "ة": "ه", "ى": "ي", "ؤ": "و",
    "ئ": "ي", "ـ": "", "ٰ": ""})


def normalize_joke(text):
    """Normalisation FR/AR/darija pour empreinte + similarité."""
    t = unicodedata.normalize("NFKD", str(text or ""))
    t = "".join(c for c in t if not unicodedata.combining(c))
    t = t.translate(_ARABIC_FOLD).lower()
    t = re.sub(r"[^\w\s]", " ", t, flags=re.UNICODE)
    return re.sub(r"\s+", " ", t).strip()


def joke_fingerprint(lines):
    if isinstance(lines, (list, tuple)):
        text = " ".join(str(x) for x in lines)
    else:
        text = str(lines or "")
    return hashlib.sha256(normalize_joke(text).encode()).hexdigest()[:16]


def joke_similarity(a, b):
    na, nb = normalize_joke(a), normalize_joke(b)
    if not na or not nb:
        return 0.0
    if na == nb:
        return 1.0
    ta, tb = set(na.split()), set(nb.split())
    jaccard = len(ta & tb) / max(1, len(ta | tb))
    return max(jaccard, SequenceMatcher(None, na, nb).ratio())


def _seed_jokes():
    """Blagues déjà produites : registre amorcé depuis les exports."""
    seeds = []
    for txt in sorted(ROOT.glob("exports/**/sous-titres-arabes-exacts.txt")):
        lines = [l.strip() for l in
                 txt.read_text(encoding="utf-8").splitlines() if l.strip()]
        if lines:
            seeds.append({"id": txt.parent.name, "lines": lines,
                          "fingerprint": joke_fingerprint(lines),
                          "source": str(txt.relative_to(ROOT))})
    # Déduplication de l'amorce elle-même (même dialogue, exports jumeaux).
    uniq, seen = [], set()
    for s in seeds:
        if s["fingerprint"] not in seen:
            seen.add(s["fingerprint"]); uniq.append(s)
    return uniq


def load_jokes(path=JOKES_REGISTRY):
    p = Path(path)
    if p.exists():
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
            if isinstance(data, dict) and isinstance(data.get("jokes"), list):
                return data["jokes"]
        except (ValueError, OSError):
            pass
    return _seed_jokes()


def save_jokes(jokes, path=JOKES_REGISTRY):
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(
        {"schema": "shadowx-jokes-1", "jokes": jokes},
        ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(p)
    return p


def check_joke(lines, jokes=None):
    """NO-GO si doublon exact ou trop proche d'une blague connue."""
    jokes = load_jokes() if jokes is None else jokes
    fp = joke_fingerprint(lines)
    text = " ".join(lines) if isinstance(lines, (list, tuple)) else str(lines)
    worst, worst_id = 0.0, None
    for j in jokes:
        if j.get("fingerprint") == fp:
            return {"ok": False, "fingerprint": fp, "similarity": 1.0,
                    "duplicate_of": j.get("id"),
                    "message": f"blague déjà produite ({j.get('id')}), "
                               "doublon exact refusé"}
        sim = joke_similarity(text, " ".join(j.get("lines") or []))
        if sim > worst:
            worst, worst_id = sim, j.get("id")
    ok = worst < JOKE_SIMILARITY_MAX
    return {"ok": ok, "fingerprint": fp, "similarity": round(worst, 3),
            "duplicate_of": None if ok else worst_id,
            "message": "" if ok else
            f"blague trop proche de {worst_id} "
            f"(similarité {worst:.2f} >= {JOKE_SIMILARITY_MAX}), refusée"}


def register_joke(joke_id, lines, source="plan", path=JOKES_REGISTRY):
    jokes = load_jokes(path)
    verdict = check_joke(lines, jokes)
    if not verdict["ok"]:
        raise ValueError(verdict["message"])
    jokes.append({"id": joke_id, "lines": list(lines),
                  "fingerprint": verdict["fingerprint"], "source": source})
    save_jokes(jokes, path)
    return jokes[-1]


# -------------------------------------------------------- inventaire --
def inventory(root=None):
    root = Path(root) if root else ROOT
    cache_file = root / "data" / "gemini-realism-cache.json"
    entries = {}
    if cache_file.exists():
        try:
            entries = json.loads(
                cache_file.read_text(encoding="utf-8")).get("entries", {})
        except (ValueError, OSError):
            entries = {}
    go = {k: v for k, v in entries.items() if v.get("verdict") == "GO"}
    quarantine = {k: v for k, v in entries.items()
                  if v.get("verdict") != "GO"}
    styles_go = sorted({(v.get("canonical") or {}).get("style")
                        for v in go.values()} - {None})
    chars_file = root / "data" / "characters.json"
    characters = []
    if chars_file.exists():
        try:
            characters = json.loads(
                chars_file.read_text(encoding="utf-8")).get("characters", [])
        except (ValueError, OSError):
            characters = []
    servable = [c["id"] for c in characters
                if not c.get("requires_cache_face")]
    blocked = [c["id"] for c in characters if c.get("requires_cache_face")]
    jokes = load_jokes(root / "data" / "jokes-registry.json")
    return {
        "cache_go_servables": len(go),
        "cache_quarantaine_jamais_servie": len(quarantine),
        "styles_go": styles_go,
        "personnages_servables": servable,
        "personnages_bloques_sans_visage_go": blocked,
        "blagues_enregistrees": len(jokes),
        "niveaux_disponibles": {
            "L0": len(go) > 0, "L1": len(go) > 0,
            "L2": len(go) > 0,
            "L3": "modèle génératif externe requis (Gemini pro/Flow/"
                  "Wan GPU gratuit), jamais local sans GPU"},
    }


# ------------------------------------------------------------ niveaux --
def lipsync_measured(plan):
    lip = plan.get("lip_sync") or {}
    if not lip.get("measured"):
        return False
    if str(lip.get("method") or "").lower() not in LIPSYNC_METHODS:
        return False
    lse_c, lse_d = lip.get("lse_c"), lip.get("lse_d")
    if lse_c is not None and lse_d is not None:
        return float(lse_c) >= LSE_C_MIN and float(lse_d) <= LSE_D_MAX
    offset, coverage = lip.get("offset_ms"), lip.get("coverage")
    return (offset is not None and coverage is not None
            and abs(float(offset)) <= OFFSET_MS_MAX
            and float(coverage) >= COVERAGE_MIN)


def identity_ok(plan):
    ident = plan.get("identity") or {}
    cos, std, n = (ident.get("arcface_cosine"), ident.get("std"),
                   ident.get("samples"))
    return (cos is not None and std is not None and n is not None
            and float(cos) >= IDENTITY_COSINE_MIN
            and float(std) < IDENTITY_STD_MAX
            and int(n) >= IDENTITY_SAMPLES_MIN)


def compute_level(plan):
    """Niveau calculé depuis les faits. Jamais depuis le label."""
    if plan.get("generative_model") and plan.get("new_pixels"):
        return "L3"
    src = str(plan.get("dialogue_source") or "").lower()
    if src in NEW_DIALOGUE or plan.get("new_joke"):
        return "L2"
    if plan.get("cache_variant") or plan.get("segment_reorder") \
            or plan.get("new_captions") or plan.get("new_grade") \
            or plan.get("shots"):
        return "L1"
    return "L0"


def honest_label(level):
    return {"L0": "cache exact", "L1": "variante cache",
            "L2": "nouvelle blague sur cache (voix off/réaction)",
            "L3": "génération"}[level]


def build_manifest(plan, level=None):
    level = level or compute_level(plan)
    return {
        "schema": "shadowx-manifest-claude-1",
        "level": level,
        "level_label": LEVELS[level],
        "label": honest_label(level),
        "is_generation": level == "L3",
        "source_style": plan.get("source_style"),
        "source_hashes": plan.get("source_hashes") or [],
        "dialogue_source": plan.get("dialogue_source"),
        "mouth_visible": plan.get("mouth_visible"),
        "voiceover": bool(plan.get("voiceover")
                          or plan.get("voiceover_no_mouth")),
        "lip_sync_measured": lipsync_measured(plan),
        "identity_measured": identity_ok(plan),
        "joke_fingerprint": joke_fingerprint(plan.get("dialogue") or [])
        if plan.get("dialogue") else None,
        "generative_model": plan.get("generative_model"),
    }


def make_voiceover_reaction_plan(plan):
    """Voie sûre L2 : voix off, aucun plan bouche qui parle.

    Transforme un plan refusé (nouvelle blague sur bouche visible)
    en plan voix off + réactions : les plans deviennent réaction /
    dos / objet, mouth_visible=False, dialogue en voix off.
    """
    shots = plan.get("shots") or [{"scale": "large", "dur": 3.0},
                                  {"scale": "reaction", "dur": 3.0},
                                  {"scale": "objet", "dur": 3.0}]
    kinds = ["reaction", "dos", "objet", "reaction"]
    new_shots = []
    for i, s in enumerate(shots):
        s = dict(s)
        s["kind"] = kinds[i % len(kinds)]
        s["mouth_visible"] = False
        new_shots.append(s)
    out = dict(plan)
    out.update({"mouth_visible": False, "voiceover": True,
                "voiceover_no_mouth": True,
                "dialogue_source": "voiceover_new",
                "shots": new_shots, "new_joke": True})
    out.pop("lip_sync", None)
    return out


def evaluate(plan, jokes=None):
    """QC Claude L0-L3 bloquant. Verdict GO seulement si 0 défaut."""
    if not isinstance(plan, dict):
        return {"verdict": "NO-GO", "level": None,
                "defects": [_defect("plan_invalide", "claude_level_label",
                                    "plan absent/invalide, refusé")]}
    level = compute_level(plan)
    defects = []
    claimed = str(plan.get("claimed_level") or plan.get("level") or "")
    if claimed and claimed.upper() != level:
        defects.append(_defect(
            "level_label_mismatch", "claude_level_label",
            f"niveau déclaré {claimed} != niveau calculé {level} "
            f"({LEVELS[level]}), étiquetage refusé"))
    label = str(plan.get("label") or plan.get("nature") or "")
    if level != "L3" and GENERATION_WORDS.search(label):
        defects.append(_defect(
            "generation_label_forbidden", "claude_level_label",
            f"label {label!r} interdit en {level} : génération/"
            "nouveau visage réservés L3 mesuré"))
    manifest = plan.get("manifest")
    if manifest is not None:
        if manifest.get("level") != level:
            defects.append(_defect(
                "manifest_level_mismatch", "claude_level_label",
                "manifeste: level != niveau calculé, refusé"))
        if level != "L3" and manifest.get("is_generation"):
            defects.append(_defect(
                "manifest_generation_false", "claude_level_label",
                "manifeste: is_generation=true hors L3, refusé"))
    src = str(plan.get("dialogue_source") or "").lower()
    new_dialogue = src in NEW_DIALOGUE or bool(plan.get("new_joke"))
    mouth = plan.get("mouth_visible")
    voiceover = bool(plan.get("voiceover")
                     or plan.get("voiceover_no_mouth"))
    if new_dialogue and mouth is None and not voiceover:
        defects.append(_defect(
            "mouth_visibility_undeclared", "claude_lipsync_measured",
            "nouvelle blague: bouche visible non déclarée, "
            "mesure absente = refus (déclarer voix off/réaction "
            "ou prouver lip-sync)"))
    elif new_dialogue and mouth and not voiceover \
            and not lipsync_measured(plan):
        defects.append(_defect(
            "new_joke_visible_mouth_no_lipsync",
            "claude_lipsync_measured",
            "nouvelle blague sur bouche visible sans lip-sync "
            f"mesuré (SyncNet LSE-C>={LSE_C_MIN}/LSE-D<={LSE_D_MAX} "
            f"ou offset<={OFFSET_MS_MAX:.0f}ms couverture"
            f">={COVERAGE_MIN:.0%}) refusée — voie sûre: voix off "
            "+ plans réaction"))
    if plan.get("requires_cache_face") or plan.get("character_blocked"):
        defects.append(_defect(
            "character_without_go_face", "claude_identity_threshold",
            "personnage sans visage GO cache: jamais servi/nommé"))
    if level == "L3" or plan.get("new_face"):
        if not identity_ok(plan):
            defects.append(_defect(
                "identity_below_threshold", "claude_identity_threshold",
                "identité non prouvée au seuil (ArcFace cosine"
                f">={IDENTITY_COSINE_MIN}, écart-type"
                f"<{IDENTITY_STD_MAX}, >={IDENTITY_SAMPLES_MIN} "
                "images), génération/nouveau visage refusé"))
    dialogue = plan.get("dialogue") or plan.get("joke_lines")
    joke = None
    if dialogue and new_dialogue:
        joke = check_joke(dialogue, jokes)
        if not joke["ok"]:
            defects.append(_defect(
                "joke_duplicate", "joke_dedup", joke["message"]))
    return {"verdict": "GO" if not defects else "NO-GO",
            "level": level, "level_label": LEVELS[level],
            "manifest": build_manifest(plan, level),
            "joke": joke, "defects": defects,
            "counts": {"critical": len(defects), "major": 0, "minor": 0}}


def status():
    inv = inventory()
    rejected = evaluate({
        "kind": "cache_variant", "source_style": "sketch-darija",
        "dialogue_source": "tts_new", "mouth_visible": True,
        "label": "nouveau visage généré",
        "dialogue": ["blague jamais dite xyzzy"]})
    safe = evaluate(make_voiceover_reaction_plan({
        "source_style": "sketch-darija",
        "dialogue": ["blague jamais dite xyzzy"]}))
    l3_no_proof = evaluate({
        "generative_model": "wan", "new_pixels": True,
        "label": "génération"})
    checks = {d["check"] for d in rejected["defects"]}
    return {"ok": rejected["verdict"] == "NO-GO"
            and safe["verdict"] == "GO" and safe["level"] == "L2"
            and l3_no_proof["verdict"] == "NO-GO"
            and inv["cache_go_servables"] >= 1,
            "inventory": inv,
            "rejected_level": rejected["level"],
            "rejected_checks": sorted(checks),
            "voiceover_reaction_level": safe["level"],
            "voiceover_reaction_verdict": safe["verdict"],
            "l3_without_identity": l3_no_proof["verdict"],
            "thresholds": {
                "lse_c_min": LSE_C_MIN, "lse_d_max": LSE_D_MAX,
                "offset_ms_max": OFFSET_MS_MAX,
                "identity_cosine_min": IDENTITY_COSINE_MIN,
                "identity_std_max": IDENTITY_STD_MAX,
                "identity_samples_min": IDENTITY_SAMPLES_MIN,
                "joke_similarity_max": JOKE_SIMILARITY_MAX}}


if __name__ == "__main__":
    print(json.dumps(status(), ensure_ascii=False, indent=1))
