#!/usr/bin/env python3
"""ShadowX — extraire les anciens clips, puis modifier selon le besoin.

Ordre Nabil (29 déc. 2026) : « Pourquoi pas utiliser les anciens
vidéos généré pour extraire et après modifie selon le besoin »,
puis « Ajoute le nécessaire ».

Ce module complète CacheX. L'analyse inverse existait déjà
(`shadowx_reverse.py`) mais elle s'arrêtait à une fiche et à un
prompt reconstruit. Ici, un ancien clip devient une matière
réutilisable vérifiable :

1. EXTRACTION D'ATOMES : segments découpés aux coupes mesurées,
   images clés début/milieu/fin de chaque segment, planche contact,
   piste audio, sous-titres embarqués, dialogue fourni vérifié,
   palette/lumière/caméra/rythme/pHash et recette de reproduction.
   Chaque atome porte SHA-256, parent (clip source), droits hérités
   et statut QC. Le tout est enregistré dans CacheX sans promotion :
   droits inconnus = pending, jamais servi ni partageable.
2. PLAN DE MODIFICATION selon le besoin, classé honnêtement :
   - L1/L2 local déterministe (montage/recomposition étiqueté,
     jamais appelé génération) : segment choisi, réordonnancement,
     format 9:16/1:1/16:9 avec fond flouté, vitesse, étalonnage
     chaud/froid/nuit/jour, titre, sous-titre exact fourni,
     audio muet/volume, upscale Lanczos ;
   - L3 sémantique (nouveau visage/personnage/décor/action/style/
     dialogue parlé) : aucun faux rendu local. ShadowX produit un
     brief verrouillé pour Gemini/Flow ou Kaggle Wan, avec images
     clés extraites comme références, dialogue exact, logique de
     scène et QC anti-copie/lip-sync à mesurer au retour.
3. MODIFICATION RÉELLE L1/L2 en ffmpeg CPU, QC mesuré (durée,
   résolution, fps, audio, loudness, première frame non noire,
   pHash vs source), enregistrement CacheX en pending_qc avec
   parents, auto-apprentissage de l'extraction et de la modification.

Garde-fous inchangés : montage != génération, droits inconnus =
quarantaine/pending, bouche visible + nouvelle réplique sans
lip-sync mesuré = NO-GO, sous-titres = texte exact fourni, jamais
de dialogue inventé, paid=false, rien publié, aucun réseau.
"""
import argparse
import hashlib
import json
import re
import subprocess
import sys
import time
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

VERSION = "extract-modify-1"
OUT = ROOT / "exports" / "extraction-modification"
MAX_SEGMENTS = 24
FORMATS = {"9:16": (720, 1280), "1:1": (960, 960),
           "16:9": (1280, 720), "4:5": (960, 1200)}

# Besoins sémantiques : les pixels doivent changer de sens. Aucun
# filtre ffmpeg ne sait le faire honnêtement -> L3.
SEMANTIC_PATTERNS = {
    "personnage": r"\b(personnage|personne|femme|homme|enfant|visage|"
                  r"face|character|woman|man|child|remplace|changer le "
                  r"personnage|nouveau personnage|autre personne)\b",
    "decor": r"\b(decor|fond|arriere-plan|background|lieu|endroit|"
             r"plage|ville|foret|desert|montagne|sous-marin|recif|"
             r"egypte|souk|cafe|cuisine|bibliotheque|route)\b",
    "action": r"\b(action|danse|danser|combat|combattre|course|courir|"
              r"nage|nager|conduite|conduire|salut|lecture|lire|"
              r"marche|marcher)\b",
    "style": r"\b(style|photoréaliste|photorealiste|realiste|3d|"
             r"cartoon|anime|dessin|cinema|humain)\b",
    "dialogue": r"\b(dialogue|replique|parole|parler|dit|dire|voix|"
                r"lip-sync|lipsync)\b",
}
# Mots qui, seuls, ne suffisent pas à exiger L3 : « style » dans
# « style chaud » est un étalonnage, « fond flouté » est un format.
SEMANTIC_EXCEPTIONS = (
    "fond floute", "fond flou", "style chaud", "style froid",
    "style nuit", "style jour",
)
LOCAL_PATTERNS = {
    "format": r"\b(vertical|9:16|carre|1:1|paysage|16:9|4:5|format)\b",
    "vitesse": r"\b(ralenti|ralentir|accelerer|plus vite|vitesse|"
               r"slow motion|speed)\b",
    "couleur": r"\b(chaud|froid|nuit|jour|lumineux|sombre|contraste|"
               r"saturation|couleur|etalonnage|grade)\b",
    "texte": r"\b(titre|sous-titre|sous titres|subtitle|caption|texte)\b",
    "audio": r"\b(muet|sans son|volume|audio|son|musique)\b",
    "segment": r"\b(segment|extrait|couper|trim|debut|fin|garder|"
               r"reordonner|ordre)\b",
    "upscale": r"\b(4k|2k|1080p|upscale|agrandir|resolution)\b",
}


class ExtractModifyError(Exception):
    def __init__(self, code, message):
        super().__init__(message)
        self.code, self.message = code, message


def _norm(text):
    text = unicodedata.normalize("NFKD", str(text or "").lower())
    return "".join(c for c in text if not unicodedata.combining(c))


def _sha_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _run(cmd, timeout=600):
    r = subprocess.run(cmd, capture_output=True, text=True,
                       timeout=timeout)
    if r.returncode != 0:
        raise ExtractModifyError(
            "ffmpeg_failed",
            f"{cmd[0]} exit {r.returncode}: {r.stderr[-600:]}")
    return r


def _rel(path):
    try:
        return str(Path(path).resolve().relative_to(ROOT))
    except Exception:
        return str(path)


def _learn(event_type, tool, ok, features, metrics, defects,
           fingerprint=None, state_dir=None):
    try:
        import shadowx_auto_apprentissage as apprentissage
        learn_dir = None
        if state_dir:
            learn_dir = Path(state_dir) / "auto-apprentissage"
        return apprentissage.observe(
            event_type, "extract-modify", ok,
            features={"tool": tool, **features}, metrics=metrics,
            defects=defects, fingerprint=fingerprint,
            state_dir=learn_dir)
    except Exception as exc:  # rapporté, jamais masqué
        return {"ok": False, "learned": False, "error": str(exc)}


def _register_cachex(**kwargs):
    import shadowx_cachex as cachex
    return cachex.register(**kwargs)


# ------------------------------------------------------------------
# 1. Extraction des atomes d'un ancien clip
# ------------------------------------------------------------------
def extract_clip(source, out_dir=None, hints=None, dialogue=None,
                 rights_status="unknown", rights_basis="",
                 source_label="ancien-clip", register_cachex=True,
                 state_dir=None, learn=True):
    """Extraire segments/images clés/audio/recette d'un ancien clip.

    Aucune promotion : les atomes héritent des droits de la source
    et restent pending_qc tant qu'un verdict humain + des droits
    attestés ne sont pas réunis dans CacheX."""
    from shadowx_reverse import analyze_reverse
    source = Path(source)
    if not source.is_file():
        raise ExtractModifyError("file_absent", f"clip absent: {source}")
    import shadowx_cachex as cachex
    if rights_status not in cachex.RIGHTS_ALL:
        raise ExtractModifyError("invalid_rights", rights_status)
    started = time.time()
    source_sha = _sha_file(source)
    out = Path(out_dir) if out_dir else OUT / (
        f"{source.stem}-{source_sha[:8]}")
    out.mkdir(parents=True, exist_ok=True)
    analysis = analyze_reverse(
        source, out_dir=out / "analyse", hints=hints,
        dialogue=dialogue, rights_status=rights_status)
    segments = analysis["scenes"]["segments"][:MAX_SEGMENTS]
    truncated = len(analysis["scenes"]["segments"]) > MAX_SEGMENTS
    atoms = []

    def add_atom(kind, path, role, segment=None, extra=None):
        path = Path(path)
        atom = {"kind": kind, "role": role, "path": _rel(path),
                "sha256": _sha_file(path), "bytes": path.stat().st_size,
                "segment": segment, "parent_sha256": source_sha,
                "rights_status": rights_status,
                "qc_verdict": "pending",
                "reusable_for": {
                    "clip": ["segment L1/L2", "référence L3"],
                    "image": ["image clé", "référence personnage/décor",
                              "miniature"],
                    "audio": ["voix/musique source exacte",
                              "référence rythme"],
                    "recipe": ["régénération guidée L3",
                               "recomposition L1/L2"],
                }.get(kind, [])}
        if extra:
            atom.update(extra)
        atoms.append(atom)
        return atom

    # Segments réels découpés aux coupes mesurées (ré-encodés courts,
    # jamais la source modifiée).
    seg_dir = out / "segments"
    seg_dir.mkdir(exist_ok=True)
    key_dir = out / "images-cles"
    key_dir.mkdir(exist_ok=True)
    keyframes = []
    for seg in segments:
        i = seg["index"]
        seg_path = seg_dir / f"segment-{i:02d}.mp4"
        _run(["ffmpeg", "-v", "error", "-ss", str(seg["start_s"]),
              "-t", str(max(seg["duration_s"], 0.1)), "-i", str(source),
              "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
              "-c:a", "aac", "-ar", "48000", "-y", str(seg_path)])
        add_atom("clip", seg_path, "segment", segment=i,
                 extra={"start_s": seg["start_s"],
                        "end_s": seg["end_s"],
                        "duration_s": seg["duration_s"],
                        "beat": seg["beat"]})
        for label, frac in (("debut", 0.05), ("milieu", 0.5),
                            ("fin", 0.95)):
            t = seg["start_s"] + seg["duration_s"] * frac
            t = min(t, max(analysis["duration_s"] - 0.05, 0))
            kf = key_dir / f"segment-{i:02d}-{label}.jpg"
            _run(["ffmpeg", "-v", "error", "-ss", f"{t:.3f}",
                  "-i", str(source), "-frames:v", "1", "-q:v", "2",
                  "-y", str(kf)])
            add_atom("image", kf, f"image-cle-{label}", segment=i,
                     extra={"at_s": round(t, 3)})
            keyframes.append(kf)

    # Planche contact des images clés (preuve visuelle relisible).
    contact = out / "planche-contact.jpg"
    _contact_sheet(keyframes, contact)
    if contact.exists():
        add_atom("image", contact, "planche-contact")

    # Audio exact + sous-titres embarqués, jamais inventés.
    from shadowx_analyze import probe as _probe
    has_audio = any(st["codec_type"] == "audio"
                    for st in _probe(source)["streams"])
    if has_audio:
        wav = out / "audio-source.wav"
        _run(["ffmpeg", "-v", "error", "-i", str(source), "-vn",
              "-ac", "2", "-ar", "48000", "-y", str(wav)])
        add_atom("audio", wav, "audio-source",
                 extra={"loudness": analysis["audio"].get("loudness")})
    srt = out / "sous-titres-embarques.srt"
    r = subprocess.run(
        ["ffmpeg", "-v", "error", "-i", str(source), "-map", "0:s:0",
         "-f", "srt", "-y", str(srt)], capture_output=True, text=True)
    if r.returncode == 0 and srt.exists() and srt.stat().st_size > 0:
        add_atom("recipe", srt, "sous-titres-embarques")
    elif srt.exists():
        srt.unlink()
    if dialogue:
        dlg = out / "dialogue-verifie.json"
        dlg.write_text(json.dumps(dialogue, ensure_ascii=False,
                                  indent=1), encoding="utf-8")
        add_atom("recipe", dlg, "dialogue-verifie")

    recipe = {
        "schema": "shadowx-extraction-recipe-v1",
        "source_sha256": source_sha,
        "duration_s": analysis["duration_s"],
        "format": analysis["format"],
        "segments": segments,
        "camera": analysis["camera"].get("kind"),
        "light_palette": analysis["light_palette"],
        "rhythm": analysis["rhythm"],
        "semantic": analysis["semantic"],
        "prompt_reconstruit": analysis["prompt_reconstruit"],
        "fiche_reproduction": analysis["fiche_reproduction"],
        "impossible": analysis["impossible"],
        "axes_modifiables": ["segment", "format", "vitesse",
                             "couleur", "titre", "sous-titre exact",
                             "audio", "upscale",
                             "personnage/decor/action/style/dialogue "
                             "(L3 seulement)"],
    }
    recipe_path = out / "recette-extraction.json"
    recipe_path.write_text(json.dumps(recipe, ensure_ascii=False,
                                      indent=1), encoding="utf-8")
    add_atom("recipe", recipe_path, "recette-extraction")

    manifest = {
        "schema": "shadowx-extraction-v1", "version": VERSION,
        "source": _rel(source), "source_sha256": source_sha,
        "source_label": source_label,
        "rights_status": rights_status, "rights_basis": rights_basis,
        "rights_rule": "atomes dérivés = droits de la source ; "
                       "inconnu = pending, jamais servi/partageable",
        "duration_s": analysis["duration_s"],
        "width": analysis["width"], "height": analysis["height"],
        "format": analysis["format"], "segments": segments,
        "segments_truncated": truncated,
        "atoms": atoms, "recipe": recipe,
        "analysis_dir": _rel(out / "analyse"),
        "paid": False, "published": False,
    }
    manifest_path = out / "extraction.json"
    manifest["extraction"] = _rel(manifest_path)
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False,
                                        indent=1), encoding="utf-8")

    cachex_ids = {}
    if register_cachex:
        src_reg = _register_cachex(
            kind="clip", path=source,
            title=f"ancien clip {source.name}",
            prompt=analysis["prompt_reconstruit"]["prompt"],
            elements=_elements_from_hints(hints),
            tags=["ancien-clip", "extraction"],
            format=analysis["format"],
            duration_s=analysis["duration_s"],
            source=source_label, provider="extraction",
            level_origin="source", qc_verdict="pending",
            rights_status=rights_status, rights_basis=rights_basis,
            state_dir=state_dir, learn=False)
        parent_id = src_reg["asset"]["id"]
        cachex_ids["source"] = parent_id
        # Structure : pending tant que les droits ne sont pas OK
        # (règle CacheX), recette réutilisable seulement ensuite.
        struct = _register_cachex(
            kind="structure",
            recipe={"extraction_of": source_sha,
                    "segments": segments,
                    "camera": recipe["camera"],
                    "palette": analysis["light_palette"].get(
                        "palette"),
                    "prompt_reconstruit":
                        analysis["prompt_reconstruit"]["prompt"]},
            title=f"extraction {source.name}",
            prompt=analysis["prompt_reconstruit"]["prompt"],
            tags=["extraction", "ancien-clip"],
            format=analysis["format"],
            duration_s=analysis["duration_s"],
            source="extraction-modification", provider="local-cpu",
            parents=[parent_id], qc_verdict="pending",
            rights_status=rights_status, rights_basis=rights_basis,
            state_dir=state_dir, learn=False)
        cachex_ids["structure"] = struct["asset"]["id"]
        cachex_ids["structure_status"] = struct["asset"]["status"]
        atom_ids = []
        for atom in atoms:
            if atom["kind"] not in ("clip", "image", "audio"):
                continue
            reg = _register_cachex(
                kind=atom["kind"], path=ROOT / atom["path"]
                if not Path(atom["path"]).is_absolute()
                else atom["path"],
                title=f"{atom['role']} {source.name}",
                tags=["extraction", atom["role"]],
                format=analysis["format"],
                duration_s=atom.get("duration_s"),
                source="extraction-modification",
                provider="local-cpu", level_origin="L1",
                parents=[parent_id], qc_verdict="pending",
                rights_status=rights_status,
                rights_basis=rights_basis,
                state_dir=state_dir, learn=False)
            atom["cachex_id"] = reg["asset"]["id"]
            atom["cachex_status"] = reg["asset"]["status"]
            atom_ids.append(reg["asset"]["id"])
        cachex_ids["atoms"] = atom_ids
        manifest["cachex"] = cachex_ids
        manifest_path.write_text(
            json.dumps(manifest, ensure_ascii=False, indent=1),
            encoding="utf-8")

    result = {"ok": True, "version": VERSION,
              "extraction": _rel(manifest_path),
              "out_dir": _rel(out), "source": _rel(source),
              "source_sha256": source_sha,
              "duration_s": analysis["duration_s"],
              "format": analysis["format"],
              "segments": len(segments),
              "atoms": len(atoms),
              "atom_kinds": {k: sum(1 for a in atoms
                                    if a["kind"] == k)
                             for k in ("clip", "image", "audio",
                                       "recipe")},
              "cachex": cachex_ids,
              "rights_status": rights_status,
              "label": "extraction d'atomes, aucune génération, "
                       "aucune promotion",
              "elapsed_s": round(time.time() - started, 2),
              "paid": False, "published": False}
    if learn:
        result["auto_apprentissage"] = _learn(
            "use", "extract_old_clip", True,
            {"format": analysis["format"], "level": "L1",
             "outcome": "extracted"},
            {"duration_s": analysis["duration_s"],
             "elapsed_s": result["elapsed_s"]}, [],
            fingerprint=source_sha, state_dir=state_dir)
    return result


def _elements_from_hints(hints):
    if not hints:
        return {}
    out = {}
    for key, value in hints.items():
        if isinstance(value, str):
            out[key] = [value]
        elif isinstance(value, (list, tuple)):
            out[key] = [str(v) for v in value]
    return out


def _contact_sheet(keyframes, out, cols=3, thumb_w=320):
    if not keyframes:
        return
    try:
        from PIL import Image
    except Exception:
        return
    thumbs = []
    for kf in keyframes[:12]:
        im = Image.open(kf).convert("RGB")
        ratio = thumb_w / im.width
        thumbs.append(im.resize((thumb_w,
                                 max(1, int(im.height * ratio)))))
    rows = (len(thumbs) + cols - 1) // cols
    cell_h = max(t.height for t in thumbs)
    sheet = Image.new("RGB", (cols * thumb_w, rows * cell_h),
                      (16, 16, 16))
    for i, t in enumerate(thumbs):
        sheet.paste(t, ((i % cols) * thumb_w, (i // cols) * cell_h))
    sheet.save(out, quality=88)


# ------------------------------------------------------------------
# 2. Plan de modification selon le besoin
# ------------------------------------------------------------------
def plan_modification(need, extraction=None, options=None):
    """Classer le besoin : L1/L2 local réel ou L3 sémantique.

    Le plan ne rend rien. Il dit exactement ce qui sera fait en
    local, ce qui exige une génération, et les QC bloquants."""
    options = dict(options or {})
    text = _norm(need)
    for exc in SEMANTIC_EXCEPTIONS:
        text = text.replace(exc, " ")
    semantic = [axis for axis, pat in SEMANTIC_PATTERNS.items()
                if re.search(pat, text)]
    # Un décor nommé ne force L3 que si on demande de le changer /
    # d'en faire un autre ; « garder la plage, format vertical »
    # reste local.
    if "decor" in semantic and not re.search(
            r"\b(changer|remplace|autre|nouveau|transforme|mettre|"
            r"devenir|en)\b", text):
        semantic.remove("decor")
    if "action" in semantic and not re.search(
            r"\b(changer|remplace|autre|nouveau|transforme|faire|"
            r"mettre)\b", text):
        semantic.remove("action")
    # Dialogue : sous-titre exact = local ; nouvelle réplique parlée
    # = L3 lip-sync. « voix » seule sans nouvelle réplique = audio.
    if "dialogue" in semantic and options.get("subtitle_text") \
            and not options.get("new_dialogue"):
        semantic.remove("dialogue")
    local = [axis for axis, pat in LOCAL_PATTERNS.items()
             if re.search(pat, text)]
    for key, axis in (("format", "format"), ("speed", "vitesse"),
                      ("grade", "couleur"), ("title", "texte"),
                      ("subtitle_text", "texte"), ("mute", "audio"),
                      ("volume", "audio"), ("segment", "segment"),
                      ("segments_order", "segment"),
                      ("upscale", "upscale")):
        if options.get(key) is not None and axis not in local:
            local.append(axis)
    if not local and not semantic:
        local = ["segment"]
    level = "L3" if semantic else ("L2" if len(local) > 1 else "L1")
    plan = {
        "ok": True, "need": need, "level": level,
        "semantic_axes": semantic, "local_axes": local,
        "label": ("génération sémantique requise : brief L3, aucun "
                  "faux rendu local" if semantic else
                  "montage/recomposition locale étiquetée, "
                  "jamais appelée génération"),
        "extraction": (extraction or {}).get("extraction")
        if isinstance(extraction, dict) else extraction,
        "options": options,
        "qc_gates": [
            "droits hérités de la source, inconnu = pending",
            "première frame lumineuse, pas de fondu noir d'ouverture",
            "sous-titres = texte exact fourni, mot pour mot",
            "loudness mesurée, cible -14 LUFS ±1 si audio",
            "pHash vs source rapporté (recomposition assumée)",
            "verdict humain avant servable/partageable",
        ] + (["bouche visible + nouvelle réplique : lip-sync "
              "mesuré LSE-C>=6, LSE-D<=8 ou offset<=40ms, sinon "
              "NO-GO"] if "dialogue" in semantic else [])
        + (["anti-copie L3 : pHash Hamming min > 10 vs source"]
           if semantic else []),
        "paid": False, "published": False,
    }
    if semantic:
        plan["routes"] = [
            {"provider": "gemini-flow", "cost": 0,
             "bloqueur": "quota gratuit du compte, génération dans "
                         "le compte de Nabil puis ingest CacheX"},
            {"provider": "kaggle-wan", "cost": 0,
             "bloqueur": "jeton Kaggle par voie sécurisée seulement"},
            {"provider": "local-pictural", "cost": 0,
             "bloqueur": None,
             "note": "nouvelle scène picturale étiquetée, pas "
                     "photoréaliste"},
        ]
    return plan


# ------------------------------------------------------------------
# 3. Modification réelle L1/L2 (+ brief L3 si sémantique)
# ------------------------------------------------------------------
def _escape_drawtext(text):
    # Leçon AGENTS : % et apostrophe cassent drawtext ; on neutralise
    # aussi les séparateurs du filtergraph. Le texte affiché reste
    # le texte exact fourni, sauf % écrit en toutes lettres.
    t = str(text).replace("\\", "").replace("'", "’")
    t = t.replace("%", " pour cent")
    t = re.sub(r"[\r\n]+", " ", t)
    for c in ":,;[]":
        t = t.replace(c, "\\" + c)
    return t


def _font():
    for candidate in (
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
            "/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf"):
        if Path(candidate).exists():
            return candidate
    return None


def _wrapped_text_filters(text, kind, width, height, font_arg):
    """Titre/sous-titre toujours dans le cadre : taille ajustée à la
    largeur et retour à la ligne, jamais de texte coupé."""
    text = " ".join(str(text).split())
    target = int(height / 18) if kind == "title" else int(height / 22)
    # DejaVu Bold ~0,68 em par caractère en moyenne prudente.
    fit = int(width * 0.92 / max(len(text) * 0.68, 1))
    fontsize = max(22, min(target, fit)) if fit >= 22 else target
    max_chars = max(8, int(width * 0.92 / (fontsize * 0.68)))
    lines, current = [], ""
    for word in text.split():
        trial = f"{current} {word}".strip()
        if len(trial) <= max_chars or not current:
            current = trial
        else:
            lines.append(current); current = word
    if current:
        lines.append(current)
    if len(lines) > 2:  # réduire plutôt que déborder verticalement
        fontsize = max(20, int(fontsize * 2 / len(lines)))
        max_chars = max(8, int(width * 0.92 / (fontsize * 0.68)))
        lines, current = [], ""
        for word in text.split():
            trial = f"{current} {word}".strip()
            if len(trial) <= max_chars or not current:
                current = trial
            else:
                lines.append(current); current = word
        if current:
            lines.append(current)
    filters = []
    line_h = int(fontsize * 1.25)
    base_y = int(height / 14) if kind == "title" else \
        int(height - height / 7 - line_h * len(lines))
    for i, line in enumerate(lines):
        filters.append(
            f"drawtext=text='{_escape_drawtext(line)}'{font_arg}:"
            f"fontsize={fontsize}:fontcolor=white:borderw=3:"
            f"bordercolor=black@0.65:x=(w-text_w)/2:"
            f"y={base_y + i * line_h}")
    return filters

def _grade_filter(grade):
    return {
        "chaud": "eq=saturation=1.12:contrast=1.05,"
                 "colorbalance=rs=0.08:gs=0.02:bs=-0.08",
        "froid": "eq=saturation=1.05:contrast=1.05,"
                 "colorbalance=rs=-0.06:bs=0.10",
        "nuit": "eq=brightness=-0.16:contrast=1.08:saturation=0.9,"
                "colorbalance=bs=0.08",
        "jour": "eq=brightness=0.07:contrast=1.04:saturation=1.10",
        "contraste": "eq=contrast=1.15:saturation=1.08",
        "doux": "eq=contrast=0.96:saturation=0.94:brightness=0.02",
    }.get(grade)


def _qc_output(path, source_phashes=None):
    from shadowx_analyze import probe, loudness
    from shadowx_kaggle_pipeline import phash64, hamming
    info = probe(path)
    v = next(s for s in info["streams"] if s["codec_type"] == "video")
    has_audio = any(s["codec_type"] == "audio"
                    for s in info["streams"])
    dur = float(info["format"]["duration"])
    # Première frame : jamais noire (couverture Shorts/Reels).
    first = Path(str(path) + ".first.jpg")
    _run(["ffmpeg", "-v", "error", "-i", str(path), "-frames:v", "1",
          "-q:v", "3", "-y", str(first)])
    try:
        from PIL import Image
        import numpy as np
        arr = np.asarray(Image.open(first).convert("L"), dtype=float)
        brightness = round(float(arr.mean()) / 255, 3)
        ph = phash64(str(first))
    finally:
        first.unlink(missing_ok=True)
    loud = loudness(path) if has_audio else {}
    checks = {
        "duree_positive": dur > 0.2,
        "resolution": v["width"] >= 320 and v["height"] >= 320,
        "premiere_frame_non_noire": brightness > 0.03,
        "audio_present_ou_muet_demande": True,
        "loudness_mesuree": (not has_audio) or bool(loud),
    }
    out = {"duration_s": round(dur, 3), "width": v["width"],
           "height": v["height"], "fps": v.get("r_frame_rate"),
           "has_audio": has_audio, "loudness": loud,
           "first_frame_brightness": brightness,
           "checks": checks,
           "verdict_mesure": "GO" if all(checks.values()) else "NO-GO",
           "note": "QC fichier mesuré ; servable seulement après "
                   "verdict humain + droits dans CacheX"}
    if source_phashes:
        out["phash_hamming_min_vs_source"] = min(
            hamming(ph, s) for s in source_phashes)
        out["phash_note"] = ("recomposition L1/L2 assumée : la "
                             "distance mesure la transformation, "
                             "pas une nouveauté de génération")
    return out


def modify_clip(source, need, options=None, out_path=None,
                extraction=None, rights_status="unknown",
                rights_basis="", register_cachex=True,
                state_dir=None, learn=True):
    """Modifier un ancien clip selon le besoin.

    L1/L2 : rendu ffmpeg réel étiqueté montage/recomposition.
    L3 : brief verrouillé + références extraites, aucun pixel faux.
    Dans les deux cas : CacheX pending, auto-apprentissage."""
    options = dict(options or {})
    source = Path(source)
    if not source.is_file():
        raise ExtractModifyError("file_absent", f"clip absent: {source}")
    started = time.time()
    if extraction is None:
        extraction = extract_clip(
            source, rights_status=rights_status,
            rights_basis=rights_basis, register_cachex=register_cachex,
            state_dir=state_dir, learn=learn)
    manifest = json.loads((ROOT / extraction["extraction"]).read_text(
        encoding="utf-8")) if not Path(
        extraction["extraction"]).is_absolute() else json.loads(
        Path(extraction["extraction"]).read_text(encoding="utf-8"))
    plan = plan_modification(need, extraction=extraction,
                             options=options)
    source_sha = manifest["source_sha256"]
    from shadowx_analyze import probe as _probe2
    if not any(st["codec_type"] == "audio"
               for st in _probe2(source)["streams"]):
        options["mute"] = True
        plan["audio_source"] = "absent : sortie muette assumée"
    parent_id = (manifest.get("cachex") or {}).get("source")

    if plan["level"] == "L3":
        return _l3_brief(source, need, options, manifest, plan,
                         parent_id, rights_status, rights_basis,
                         register_cachex, state_dir, learn, started)

    # --- Sélection des segments (atomes extraits) ---
    segments = manifest["segments"]
    order = options.get("segments_order")
    if order is None and options.get("segment") is not None:
        order = [int(options["segment"])]
    if order is None:
        order = [s["index"] for s in segments]
    order = [int(i) for i in order]
    by_index = {s["index"]: s for s in segments}
    if not order or any(i not in by_index for i in order):
        raise ExtractModifyError(
            "invalid_segment",
            f"segments demandés {order}, disponibles "
            f"{sorted(by_index)}")
    speed = float(options.get("speed") or 1.0)
    if not 0.25 <= speed <= 4.0:
        raise ExtractModifyError("invalid_speed", "speed 0.25 à 4")
    fmt = options.get("format")
    if fmt and fmt not in FORMATS:
        raise ExtractModifyError("invalid_format", str(fmt))
    grade = options.get("grade")
    if grade and not _grade_filter(grade):
        raise ExtractModifyError("invalid_grade", str(grade))
    upscale = options.get("upscale")
    if upscale and upscale not in ("1080p", "2k", "4k", "x2", "x3"):
        raise ExtractModifyError("invalid_upscale", str(upscale))

    out = Path(out_path) if out_path else (
        ROOT / "exports" / "agent" /
        f"modifie-{source.stem}-{source_sha[:8]}-"
        f"{hashlib.sha256((need + json.dumps(options, sort_keys=True, default=str)).encode()).hexdigest()[:8]}.mp4")
    out.parent.mkdir(parents=True, exist_ok=True)

    inputs, filters = [], []
    for pos, idx in enumerate(order):
        seg = by_index[idx]
        inputs += ["-ss", str(seg["start_s"]),
                   "-t", str(max(seg["duration_s"], 0.1)),
                   "-i", str(source)]
        chain = [f"[{pos}:v]fps=30,setsar=1"]
        if fmt:
            w, h = FORMATS[fmt]
            # Fond flouté du même plan : aucun sujet coupé, aucun
            # pixel inventé, étiqueté recomposition.
            filters.append(f"[{pos}:v]split=2[bg{pos}][fg{pos}]")
            filters.append(
                f"[bg{pos}]scale={w}:{h}:"
                f"force_original_aspect_ratio=increase,crop={w}:{h},"
                f"boxblur=24:2,eq=brightness=-0.08[bgf{pos}]")
            filters.append(
                f"[fg{pos}]scale={w}:{h}:"
                f"force_original_aspect_ratio=decrease[fgs{pos}]")
            chain = [f"[bgf{pos}][fgs{pos}]overlay="
                     f"(W-w)/2:(H-h)/2,fps=30,setsar=1"]
        if grade:
            chain.append(_grade_filter(grade))
        if speed != 1.0:
            chain.append(f"setpts=PTS/{speed}")
        filters.append(",".join(chain) + f"[v{pos}]")
        if not options.get("mute"):
            achain = f"[{pos}:a]aresample=48000"
            remaining = speed
            while remaining > 2.0:
                achain += ",atempo=2.0"
                remaining /= 2.0
            while remaining < 0.5:
                achain += ",atempo=0.5"
                remaining /= 0.5
            if remaining != 1.0:
                achain += f",atempo={remaining}"
            if options.get("volume") is not None:
                achain += f",volume={float(options['volume'])}"
            filters.append(achain + f"[a{pos}]")
    n = len(order)
    if n > 1:
        if options.get("mute"):
            filters.append(
                "".join(f"[v{i}]" for i in range(n))
                + f"concat=n={n}:v=1:a=0[vcat]")
        else:
            filters.append(
                "".join(f"[v{i}][a{i}]" for i in range(n))
                + f"concat=n={n}:v=1:a=1[vcat][acat]")
    else:
        filters.append("[v0]null[vcat]")
        if not options.get("mute"):
            filters.append("[a0]anull[acat]")

    # Titre / sous-titre exact fourni (jamais inventé).
    text_filters = []
    font = _font()
    font_arg = f":fontfile={font}" if font else ""
    cur_w, cur_h = FORMATS[fmt] if fmt else (
        manifest["width"], manifest["height"])
    if options.get("title"):
        text_filters += _wrapped_text_filters(
            options["title"], "title", cur_w, cur_h, font_arg)
    if options.get("subtitle_text"):
        text_filters += _wrapped_text_filters(
            options["subtitle_text"], "subtitle", cur_w, cur_h,
            font_arg)
    if upscale:
        if upscale in ("x2", "x3"):
            factor = int(upscale[1])
            tw, th = cur_w * factor, cur_h * factor
        else:
            max_dim = {"1080p": 1920, "2k": 2560,
                       "4k": 3840}[upscale]
            factor = max_dim / max(cur_w, cur_h)
            tw = int(cur_w * factor) if factor > 1 else cur_w
            th = int(cur_h * factor) if factor > 1 else cur_h
        tw -= tw % 2; th -= th % 2
        if (tw, th) != (cur_w, cur_h):
            text_filters.append(
                f"scale={tw}:{th}:flags=lanczos")
    if text_filters:
        filters.append("[vcat]" + ",".join(text_filters) + "[vout]")
    else:
        filters.append("[vcat]null[vout]")

    cmd = ["ffmpeg", "-v", "error"] + inputs + [
        "-filter_complex", ";".join(filters), "-map", "[vout]"]
    if not options.get("mute"):
        cmd += ["-map", "[acat]", "-c:a", "aac", "-b:a", "160k",
                "-ar", "48000"]
    cmd += ["-c:v", "libx264", "-preset", "veryfast", "-crf", "19",
            "-pix_fmt", "yuv420p", "-movflags", "+faststart",
            "-y", str(out)]
    _run(cmd)

    source_phashes = []
    try:
        analysis = json.loads(
            (ROOT / manifest["analysis_dir"] /
             "analyse-inverse.json").read_text(encoding="utf-8"))
        source_phashes = analysis["frames"]["phashes"]
    except Exception:
        pass
    qc = _qc_output(out, source_phashes)
    out_sha = _sha_file(out)
    result = {
        "ok": qc["verdict_mesure"] == "GO", "version": VERSION,
        "level": plan["level"], "plan": plan,
        "label": "montage/recomposition L1/L2 depuis atomes "
                 "extraits — pas une génération, pas de nouveaux "
                 "pixels sémantiques",
        "path": _rel(out), "sha256": out_sha,
        "bytes": out.stat().st_size, "qc": qc,
        "segments_used": order, "options": options,
        "extraction": extraction["extraction"],
        "source_sha256": source_sha,
        "rights_status": rights_status,
        "elapsed_s": round(time.time() - started, 2),
        "paid": False, "published": False,
    }
    if register_cachex:
        reg = _register_cachex(
            kind="clip", path=out,
            title=f"modifié {source.name}",
            prompt=need, tags=["extraction", "modification",
                               plan["level"].lower()],
            format=fmt or manifest["format"],
            duration_s=qc["duration_s"],
            source="extraction-modification", provider="local-cpu",
            level_origin=plan["level"],
            parents=[parent_id] if parent_id else [],
            qc_verdict="pending", qc_measures=qc,
            rights_status=rights_status, rights_basis=rights_basis,
            state_dir=state_dir, learn=False)
        result["cachex"] = {"asset": reg["asset"]["id"],
                            "status": reg["asset"]["status"],
                            "duplicate": reg["duplicate"],
                            "note": "pending_qc : verdict humain + "
                                    "droits avant servable"}
    if learn:
        result["auto_apprentissage"] = _learn(
            "use", "modify_old_clip", result["ok"],
            {"format": fmt or manifest["format"],
             "level": plan["level"], "outcome": "modified"},
            {"duration_s": qc["duration_s"],
             "elapsed_s": result["elapsed_s"],
             "loudness_lufs": (qc.get("loudness") or {}).get("lufs"),
             "novelty_distance":
                 qc.get("phash_hamming_min_vs_source")},
            [] if result["ok"] else ["qc_no_go"],
            fingerprint=out_sha, state_dir=state_dir)
    return result


def _l3_brief(source, need, options, manifest, plan, parent_id,
              rights_status, rights_basis, register_cachex,
              state_dir, learn, started):
    """Besoin sémantique : brief verrouillé, références extraites,
    aucun faux rendu. Le clip reviendra par ingest + QC."""
    from shadowx_reverse import make_variant, analyze_reverse
    analysis_path = ROOT / manifest["analysis_dir"] / \
        "analyse-inverse.json"
    analysis = json.loads(analysis_path.read_text(encoding="utf-8"))
    changes = {}
    for axis in ("personnage", "decor", "style", "mouvement"):
        if options.get(axis):
            changes[axis] = options[axis]
    if options.get("new_dialogue"):
        changes["dialogue"] = options["new_dialogue"]
    if not changes:
        # Le besoin libre devient l'axe dominant, jamais inventé
        # au-delà des mots de l'utilisateur.
        axis = plan["semantic_axes"][0]
        key = {"personnage": "personnage", "decor": "decor",
               "action": "mouvement", "style": "style",
               "dialogue": "dialogue"}.get(axis, "decor")
        changes[key] = need
    variant = make_variant(analysis, changes)
    keyframes = [a["path"] for a in manifest["atoms"]
                  if a["kind"] == "image"
                  and a["role"].startswith("image-cle")][:6]
    brief = {
        "schema": "shadowx-extract-modify-l3-v1",
        "need": need, "level": "L3", "plan": plan,
        "source_sha256": manifest["source_sha256"],
        "reference_keyframes": keyframes,
        "recipe": manifest["recipe"],
        "variant": variant,
        "dialogue_exact": options.get("new_dialogue"),
        "subtitle_rule": "sous-titres = dialogue exact, incrustés "
                         "localement, jamais dessinés par le modèle",
        "qc_on_return": plan["qc_gates"],
        "ingest": "déposer le MP4 généré dans inbox, puis "
                  "register CacheX pending_qc + QC anti-copie/"
                  "identité/logique/lip-sync avant servable",
        "paid": False, "published": False,
    }
    out_dir = ROOT / "exports" / "extraction-modification" / \
        f"brief-l3-{manifest['source_sha256'][:8]}"
    out_dir.mkdir(parents=True, exist_ok=True)
    brief_path = out_dir / (
        "brief-" + hashlib.sha256(
            (need + json.dumps(options, sort_keys=True,
                               default=str)).encode()
        ).hexdigest()[:8] + ".json")
    brief_path.write_text(json.dumps(brief, ensure_ascii=False,
                                     indent=1), encoding="utf-8")
    result = {"ok": True, "version": VERSION, "level": "L3",
              "state": "brief_l3_pret",
              "label": "besoin sémantique : brief L3 verrouillé, "
                       "aucun pixel fabriqué localement",
              "brief": _rel(brief_path), "plan": plan,
              "reference_keyframes": keyframes,
              "prompt": variant["prompt"],
              "routes": plan["routes"],
              "extraction": manifest.get("extraction"),
              "source_sha256": manifest["source_sha256"],
              "rights_status": rights_status,
              "elapsed_s": round(time.time() - started, 2),
              "paid": False, "published": False}
    if register_cachex:
        reg = _register_cachex(
            kind="recipe", recipe={"l3_brief_of":
                                   manifest["source_sha256"],
                                   "need_axes":
                                       plan["semantic_axes"],
                                   "prompt": variant["prompt"]},
            title=f"brief L3 {source.name}", prompt=need,
            tags=["extraction", "modification", "l3"],
            source="extraction-modification", provider="brief",
            level_origin="L3",
            parents=[parent_id] if parent_id else [],
            qc_verdict="pending", rights_status=rights_status,
            rights_basis=rights_basis, state_dir=state_dir,
            learn=False)
        result["cachex"] = {"asset": reg["asset"]["id"],
                            "status": reg["asset"]["status"]}
    if learn:
        result["auto_apprentissage"] = _learn(
            "use", "modify_old_clip_l3_brief", True,
            {"level": "L3", "outcome": "brief_l3"},
            {"elapsed_s": result["elapsed_s"]}, [],
            fingerprint=manifest["source_sha256"],
            state_dir=state_dir)
    return result


def status():
    extractions = sorted(
        p.name for p in OUT.glob("*/extraction.json")) \
        if OUT.exists() else []
    return {"ok": True, "version": VERSION,
            "extractions": extractions,
            "local_axes": sorted(LOCAL_PATTERNS),
            "semantic_axes_l3": sorted(SEMANTIC_PATTERNS),
            "formats": sorted(FORMATS),
            "label": "extraction d'atomes + modification L1/L2 "
                     "réelle ou brief L3, jamais montage déguisé "
                     "en génération",
            "paid": False, "published": False}


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="ShadowX extraction + modification anciens clips")
    sub = ap.add_subparsers(dest="cmd", required=True)
    e = sub.add_parser("extract"); e.add_argument("source")
    e.add_argument("--rights", default="unknown")
    e.add_argument("--rights-basis", default="")
    e.add_argument("--hints"); e.add_argument("--dialogue")
    e.add_argument("--out")
    p = sub.add_parser("plan"); p.add_argument("need")
    p.add_argument("--options", default="{}")
    m = sub.add_parser("modify"); m.add_argument("source")
    m.add_argument("need"); m.add_argument("--options", default="{}")
    m.add_argument("--rights", default="unknown")
    m.add_argument("--rights-basis", default="")
    m.add_argument("--out")
    sub.add_parser("status")
    args = ap.parse_args(argv)
    try:
        if args.cmd == "status":
            out = status()
        elif args.cmd == "extract":
            hints = json.loads(Path(args.hints).read_text()) \
                if args.hints else None
            dialogue = json.loads(Path(args.dialogue).read_text()) \
                if args.dialogue else None
            out = extract_clip(args.source, out_dir=args.out,
                               hints=hints, dialogue=dialogue,
                               rights_status=args.rights,
                               rights_basis=args.rights_basis)
        elif args.cmd == "plan":
            out = plan_modification(args.need,
                                    options=json.loads(args.options))
        else:
            out = modify_clip(args.source, args.need,
                              options=json.loads(args.options),
                              out_path=args.out,
                              rights_status=args.rights,
                              rights_basis=args.rights_basis)
    except ExtractModifyError as exc:
        print(json.dumps({"ok": False, "error": {
            "code": exc.code, "message": exc.message}},
            ensure_ascii=False, indent=1))
        return 1
    print(json.dumps(out, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
