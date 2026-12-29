#!/usr/bin/env python3
"""ShadowX — solutions appliquées aux défauts récents (26 déc. 2026).

Porte QC unique et bloquante, avant rendu et avant livraison, pour les
7 défauts vus par Nabil : doublon, lip-sync, nouveauté faible, voix,
sous-titres, logique/cast, réalisme. Les règles existaient en morceaux
(variant_qc, claude_levels, voice_bank, modify) sans porte commune, et
la règle auto-learn `gemini_voice_bank_reuse` n'était branchée sur
aucun contrôle. Ici : un seul `evaluate(plan)`, mesure absente = refus,
chaque défaut porte sa solution (route de correction), jamais un
simple constat.

Solutions encodées :
1. DOUBLON — texte normalisé, voice_id ou quasi-doublon (similarité
   >= 0,82 entre répliques du même plan) répétés = NO-GO ; livraison
   finale exige la transcription de l'audio final (chaque réplique
   entendue exactement 1 fois), absente = refus.
2. LIP-SYNC — bouche visible + dialogue neuf sans preuve mesurée
   (SyncNet LSE-C>=6,0/LSE-D<=8,0 ou offset<=40 ms, couverture>=90 %)
   = NO-GO ; bouche non déclarée = refus ; voix banque sur bouche
   étrangère = refus. Route : plan source de la voix, réaction/objet
   sans bouche qui parle, ou génération L3.
3. NOUVEAUTÉ — variante/nouvelle blague revendiquée : score >=50/100,
   >=2 axes, >=2 cadrages, dominant <=80 % ; montage/compositing
   étiquetés génération = NO-GO (niveau L0-L3 calculé).
4. VOIX — voix off cache générique rejetée (« vraiment pas assez
   bien »), TTS et clone interdits en remplacement : voix Gemini
   exacte de la banque sur son plan source, audio cache d'origine,
   ou nouvelle réplique en L3 puis ingest banque. Source non
   déclarée = refus.
5. SOUS-TITRES — sous-titre = voix mot pour mot, arabe si la voix est
   arabe, translittérations interdites (tkchab/lmdamma…), longueur
   tenant dans le cadre (<=48 car., sinon découper la réplique),
   planche relue exigée en livraison finale.
6. LOGIQUE — personnage sans visage GO (`requires_cache_face` /
   bloqué inventaire) jamais servi ni nommé ; un seul dialecte par
   sketch (mélange égyptien/darija non déclaré = refus) ; objet du
   lieu et chute qui boucle sur l'objet ; pas 3 répliques de suite
   du même locuteur dans un duo.
7. RÉALISME — « génération / nouveau visage / photoréaliste » réservés
   L3 avec identité mesurée (ArcFace>=0,55, std<0,05, >=20 images) ;
   grade/fond flouté/scène-code vectorielle étiquetés photoréalistes
   = refus ; « pro/parfait/sans défaut » interdit sans validation
   humaine de Nabil (QC fichier GO != pro).

Ne génère rien, ne publie rien, 0 €.
"""
import re

from shadowx_claude_levels import (compute_level, identity_ok,
                                   joke_similarity, lipsync_measured,
                                   normalize_joke)
from shadowx_variant_qc import evaluate_variant, is_cache_variant

CAPTION_MAX_CHARS = 48
NEAR_DUPLICATE_SIMILARITY = 0.82
FORBIDDEN_TRANSLITERATIONS = ("tkchab", "lmdamma", "takchita",
                              "lmdama", "tkchita")
ALLOWED_VOICE_SOURCES = {"cache_audio", "original", "source_audio",
                         "cache", "gemini_bank", "gemini_voice_bank",
                         "voice_bank", "generative_l3", "l3"}
REJECTED_VOICE_SOURCES = {"tts", "tts_new", "clone", "voice_clone",
                          "voiceover_new", "voiceover", "voix_off",
                          "new_voice", "voix_neuve"}
GENERATION_CLAIM = re.compile(
    r"génér|generat|régénér|regener|nouveau visage|new face|"
    r"nouvelle personne|photoréal|photoreal", re.I)
PRO_CLAIM = re.compile(r"\bpro\b|parfait|sans défaut|sans defaut|"
                       r"0 défaut|0 defaut", re.I)
ARABIC_RE = re.compile(r"[\u0600-\u06FF]")

SOLUTIONS = {
    "doublon": "supprimer la réplique répétée, réécrire la chute, "
               "transcrire l'audio final (chaque réplique x1)",
    "lip_sync": "voix sur son plan source, ou réaction/objet sans "
                "bouche qui parle, ou lip-sync mesuré au seuil, "
                "ou génération L3",
    "nouveaute": "ajouter cadrages variés + structure/cast/décor "
                 "nouveaux jusqu'à >=50/100 et >=2 axes, étiquette "
                 "L0-L3 honnête",
    "voix": "voix Gemini exacte de la banque, ou nouvelle réplique "
            "générée en L3 puis ingérée banque ; jamais TTS/clone/"
            "voix off cache",
    "sous_titres": "sous-titre arabe = voix mot pour mot, <=48 car. "
                   "par réplique, planche relue",
    "logique": "cast servable seulement, un dialecte, objet du lieu, "
               "chute boucle sur l'objet ; visage manquant = L3 "
               "d'abord",
    "realisme": "étiquette L2 honnête, ou L3 identité mesurée ; "
                "« pro » seulement après validation de Nabil",
    "logique_scene": "régénérer le clip (prompt correctif auto, "
                     "gratuit) ou recadrer ; pilote visible, gens "
                     "dans les lieux peuplés, jamais publier le "
                     "défaut ni le défendre comme voulu",
    "montage_pro": "remonter : renouvellement <=65 s, plans "
                   "variés, coupes sur le beat, titres zone sûre, "
                   "1re frame lumineuse, -14 LUFS",
    "qc_visuel_defauts": "revue visuelle structurée plan par plan "
                         "liée à la planche contact (yeux route, "
                         "2 mains volant, ceinture, pas de "
                         "téléphone, pas de lunettes la nuit, "
                         "route carrossable, géométrie propre, "
                         "chronologie cohérente) ; plan fautif "
                         "régénéré gratuitement ou retiré",
}


def _defect(code, check, message):
    return {"code": code, "check": check, "severity": "critical",
            "message": message, "solution": SOLUTIONS[check]}


def _replicas(plan):
    raw = (plan.get("repliques") or plan.get("replicas")
           or plan.get("dialogue") or plan.get("joke_lines") or [])
    out = []
    for r in raw:
        if isinstance(r, dict):
            out.append({
                "texte": r.get("texte") or r.get("text") or "",
                "caption": r.get("caption") or r.get("sous_titre"),
                "voice_id": r.get("voice_id") or r.get("segment_id"),
                "locuteur": r.get("locuteur") or r.get("speaker")
                or r.get("character"),
                "dialecte": r.get("dialecte") or r.get("dialect"),
                "visual": r.get("visual"),
                "mouth_visible": r.get("mouth_visible")})
        else:
            out.append({"texte": str(r), "caption": None,
                        "voice_id": None, "locuteur": None,
                        "dialecte": None, "visual": None,
                        "mouth_visible": None})
    return out


def evaluate(plan, blocked_characters=None):
    """Verdict GO seulement si les 7 défauts sont exclus par preuve."""
    if not isinstance(plan, dict):
        return {"verdict": "NO-GO", "level": None, "defects": [
            _defect("plan_invalide", "logique", "plan absent/invalide")]}
    defects = []
    reps = _replicas(plan)
    level = compute_level(plan)
    src = str(plan.get("dialogue_source") or "").lower()
    final = bool(plan.get("final_delivery") or plan.get("livraison"))

    # 1. Doublon ------------------------------------------------------
    seen_text, seen_voice = {}, {}
    for i, r in enumerate(reps):
        norm = normalize_joke(r["texte"])
        if reps and not norm:
            defects.append(_defect(
                "replique_vide", "doublon", f"réplique {i} vide"))
        elif norm in seen_text:
            defects.append(_defect(
                "replique_en_double", "doublon",
                f"réplique en double positions {seen_text[norm]} et "
                f"{i} : {r['texte']!r}"))
        else:
            seen_text[norm] = i
        if r["voice_id"]:
            if r["voice_id"] in seen_voice:
                defects.append(_defect(
                    "voix_en_double", "doublon",
                    f"voix {r['voice_id']} répétée positions "
                    f"{seen_voice[r['voice_id']]} et {i}"))
            else:
                seen_voice[r["voice_id"]] = i
    for i in range(len(reps)):
        for j in range(i + 1, len(reps)):
            a, b = reps[i]["texte"], reps[j]["texte"]
            if a and b and normalize_joke(a) != normalize_joke(b) \
                    and joke_similarity(a, b) >= NEAR_DUPLICATE_SIMILARITY:
                defects.append(_defect(
                    "replique_quasi_double", "doublon",
                    f"répliques {i}/{j} quasi identiques "
                    f"(similarité {joke_similarity(a, b):.2f})"))
    if final:
        transcript = plan.get("transcript") or plan.get("transcription")
        if not transcript:
            defects.append(_defect(
                "transcription_finale_absente", "doublon",
                "livraison finale sans transcription de l'audio "
                "final : doublon non exclu, refusé"))
        else:
            heard = [normalize_joke(t) for t in transcript]
            for r in reps:
                if heard.count(normalize_joke(r["texte"])) != 1:
                    defects.append(_defect(
                        "transcription_doublon", "doublon",
                        f"transcription finale : {r['texte']!r} "
                        "entendue != 1 fois"))

    # 2. Lip-sync -----------------------------------------------------
    new_dialogue = src in REJECTED_VOICE_SOURCES or bool(
        plan.get("new_joke"))
    mouth = plan.get("mouth_visible")
    if reps and new_dialogue and mouth is None \
            and not plan.get("voiceover_no_mouth"):
        defects.append(_defect(
            "bouche_non_declaree", "lip_sync",
            "dialogue neuf : bouche visible non déclarée, mesure "
            "absente = refus"))
    elif reps and new_dialogue and mouth \
            and not lipsync_measured(plan):
        defects.append(_defect(
            "lipsync_non_mesure", "lip_sync",
            "bouche visible + dialogue neuf sans lip-sync mesuré "
            "(SyncNet/offset au seuil) refusé"))
    for i, r in enumerate(reps):
        if r["visual"] not in (None, "source", "reaction"):
            defects.append(_defect(
                "voix_bouche_etrangere", "lip_sync",
                f"réplique {i} : voix sur visuel {r['visual']!r} "
                "refusée (plan source ou réaction seulement)"))

    # 3. Nouveauté ----------------------------------------------------
    if is_cache_variant(plan) or plan.get("claim_new"):
        variant = evaluate_variant(plan)
        for d in variant["defects"]:
            check = ("lip_sync" if "lipsync" in d["check"]
                     else "nouveaute")
            defects.append(_defect(d["code"], check, d["message"]))
    label = str(plan.get("label") or plan.get("nature") or "")
    if level != "L3" and GENERATION_CLAIM.search(label):
        defects.append(_defect(
            "montage_etiquete_generation", "nouveaute",
            f"label {label!r} interdit en {level} : montage/"
            "modification cache != génération"))

    # 4. Voix ---------------------------------------------------------
    if reps and src in REJECTED_VOICE_SOURCES:
        defects.append(_defect(
            "voix_rejetee", "voix",
            f"voix {src!r} refusée : voix off cache/TTS/clone déjà "
            "rejetés, voix Gemini banque ou L3 seulement"))
    elif reps and src not in ALLOWED_VOICE_SOURCES:
        defects.append(_defect(
            "voix_source_non_declaree", "voix",
            "source de voix non déclarée/non reconnue "
            f"({src or 'absente'}) : mesure absente = refus"))

    # 5. Sous-titres --------------------------------------------------
    for i, r in enumerate(reps):
        caption = r["caption"] if r["caption"] is not None \
            else plan.get("captions", [None] * len(reps))[i] \
            if isinstance(plan.get("captions"), list) \
            and i < len(plan["captions"]) else r["texte"]
        if caption != r["texte"]:
            defects.append(_defect(
                "sous_titre_different_voix", "sous_titres",
                f"réplique {i} : sous-titre {caption!r} != voix "
                f"{r['texte']!r} (mot pour mot exigé)"))
        if ARABIC_RE.search(r["texte"]) \
                and not ARABIC_RE.search(caption or ""):
            defects.append(_defect(
                "sous_titre_non_arabe", "sous_titres",
                f"réplique {i} : voix arabe, sous-titre non arabe"))
        low = (caption or "").lower()
        for bad in FORBIDDEN_TRANSLITERATIONS:
            if bad in low:
                defects.append(_defect(
                    "translitteration_interdite", "sous_titres",
                    f"réplique {i} : {bad!r} interdit en sous-titre "
                    "(التكشيطة/المدمة imposés)"))
        if len(caption or "") > CAPTION_MAX_CHARS:
            defects.append(_defect(
                "sous_titre_trop_long", "sous_titres",
                f"réplique {i} : sous-titre {len(caption)} car. > "
                f"{CAPTION_MAX_CHARS}, hors cadre — découper"))
    if final and reps and not plan.get("planche_relue"):
        defects.append(_defect(
            "planche_non_relue", "sous_titres",
            "livraison finale sans planche relue (RTL entier, "
            "visages propres) refusée"))

    # 6. Logique / cast ----------------------------------------------
    if blocked_characters is None:
        try:
            from shadowx_claude_levels import inventory
            blocked_characters = inventory()[
                "personnages_bloques_sans_visage_go"]
        except Exception:
            blocked_characters = []
    blocked = {str(c).lower() for c in blocked_characters}
    cast = [str(c) for c in (plan.get("cast") or plan.get("cast_names")
                             or [])]
    cast += [r["locuteur"] for r in reps if r["locuteur"]]
    for name in cast:
        if str(name).lower() in blocked \
                or plan.get("requires_cache_face"):
            defects.append(_defect(
                "personnage_sans_visage_go", "logique",
                f"{name} sans visage GO cache : jamais servi/nommé, "
                "générer son clip L3 d'abord"))
            break
    dialectes = {r["dialecte"] for r in reps if r["dialecte"]}
    if plan.get("dialecte"):
        dialectes.add(plan["dialecte"])
    if len(dialectes) > 1 and not plan.get("dialecte_mix_declare"):
        defects.append(_defect(
            "dialectes_melanges", "logique",
            f"dialectes mélangés {sorted(dialectes)} non déclarés "
            "dans un même sketch"))
    objet = plan.get("objet") or plan.get("object")
    lieu_objets = plan.get("lieu_objets") or plan.get("place_objects")
    if objet and lieu_objets and objet not in lieu_objets:
        defects.append(_defect(
            "objet_hors_lieu", "logique",
            f"objet {objet!r} absent du lieu {lieu_objets}"))
    if objet and reps and normalize_joke(objet) not in \
            normalize_joke(reps[-1]["texte"]):
        defects.append(_defect(
            "chute_sans_objet", "logique",
            f"chute ne boucle pas sur l'objet {objet!r}"))
    speakers = [r["locuteur"] for r in reps if r["locuteur"]]
    if len(set(speakers)) >= 2:
        for i in range(len(speakers) - 2):
            if speakers[i] == speakers[i + 1] == speakers[i + 2]:
                defects.append(_defect(
                    "monologue_duo", "logique",
                    f"{speakers[i]} parle 3 fois de suite dans un "
                    "duo : alternance cassée"))
                break

    # 7. Réalisme -----------------------------------------------------
    if (level == "L3" or plan.get("new_face")) \
            and not identity_ok(plan):
        defects.append(_defect(
            "identite_non_prouvee", "realisme",
            "génération/nouveau visage sans identité mesurée "
            "(ArcFace>=0,55, std<0,05, >=20 images) refusé"))
    if plan.get("vectoriel") or plan.get("scene_code"):
        if GENERATION_CLAIM.search(label) \
                or plan.get("claim_photoreal"):
            defects.append(_defect(
                "vectoriel_etiquete_photoreel", "realisme",
                "scène-code vectorielle étiquetée photoréaliste/"
                "génération refusée"))
    if PRO_CLAIM.search(label) and not plan.get("human_validation"):
        defects.append(_defect(
            "pro_sans_validation_humaine", "realisme",
            "« pro/parfait/sans défaut » sans validation de Nabil "
            "refusé : QC fichier GO != pro"))

    # 8. Logique de scène + montage pro (automatique, 27 déc.) ---
    # Pilote visible, gens plage/nature/mer, logo/plaque, anatomie,
    # renouvellement, coupes beat, Shorts 1re frame, loudness.
    try:
        import shadowx_qc_logique_pro as logique_pro
        for d in logique_pro.evaluate(plan)["defects"]:
            defects.append(_defect(d["code"], d["check"],
                                   d["message"]))
    except Exception as exc:  # porte QC cassée = refus, jamais GO
        defects.append(_defect(
            "qc_logique_pro_indisponible", "logique_scene",
            f"QC logique/pro indisponible ({exc}) : refusé"))

    # 9. Raisonnement logique maximum (28 déc.) : implications,
    # contradictions, anachronismes, chaîne causale entre
    # chapitres, heure/progression monotones. Seulement si le
    # plan déclare des chapitres ou une scène structurée.
    chapters = plan.get("chapters") or plan.get("chapitres")
    if chapters or plan.get("scene_facts") or plan.get("era"):
        try:
            import shadowx_raisonnement as raisonnement
            if chapters:
                logic = raisonnement.evaluate_story(
                    chapters, era=plan.get("era"))
            else:
                logic = raisonnement.evaluate_scene(
                    {"facts": plan.get("scene_facts") or [],
                     "absent": plan.get("absent") or [],
                     "scene": _brief(plan) if "_brief" in globals()
                     else plan.get("brief", ""),
                     "props": plan.get("props") or []},
                    era=plan.get("era"))
            for d in logic["defects"]:
                defects.append(_defect(
                    f"raisonnement_{d['code']}", "logique_scene",
                    f"{d.get('chapter', 'scène')} : {d['message']}"
                    f" -> {d['fix']}"))
        except Exception as exc:
            defects.append(_defect(
                "raisonnement_indisponible", "logique_scene",
                f"raisonnement logique indisponible ({exc}) : "
                "refusé"))

    # 10. QC défauts visuels visibles/logiques (29 déc.) : le
    # booléen qc_frames_checked ne suffit plus. Livraison finale
    # humain/véhicule/musique => revue structurée plan par plan
    # liée à la planche contact ; yeux fermés, regard hors route,
    # une main, sans ceinture, téléphone, lunettes la nuit,
    # route illogique, géométrie déformée, chronologie
    # incohérente = NO-GO (défaut Bedroom humain 33 s).
    try:
        import shadowx_qc_defauts_visuels as qc_defauts
        for d in qc_defauts.evaluate_plan(plan)["defects"]:
            defects.append(_defect(d["code"], d["check"],
                                   d["message"]))
    except Exception as exc:
        defects.append(_defect(
            "qc_defauts_visuels_indisponible", "qc_visuel_defauts",
            f"QC défauts visuels indisponible ({exc}) : refusé"))

    return {"verdict": "GO" if not defects else "NO-GO",
            "level": level, "defects": defects,
            "checks_failed": sorted({d["check"] for d in defects}),
            "counts": {"critical": len(defects), "major": 0,
                       "minor": 0}}


def assert_go(plan, **kw):
    result = evaluate(plan, **kw)
    if result["verdict"] != "GO":
        raise SystemExit(
            "plan refusé (solutions défauts ShadowX):\n- "
            + "\n- ".join(f"[{d['check']}] {d['message']} -> "
                          f"{d['solution']}"
                          for d in result["defects"]))
    return result


def _good_plan():
    return {
        "kind": "cache_variant", "source_style": "sketch-qardouch-singe",
        "dialogue_source": "gemini_bank", "mouth_visible": True,
        "segment_reorder": True, "new_captions": True,
        "dialogue_overlap_ratio": 0.1, "dialecte": "darija",
        "objet": "العصير", "lieu_objets": ["العصير", "الكنافة"],
        "final_delivery": True, "planche_relue": True,
        "label": "variante cache voix banque Gemini",
        "shots": [{"scale": "large", "crop": "centre", "dur": 3.0},
                  {"scale": "punch", "crop": "gauche", "dur": 3.0},
                  {"scale": "punch", "crop": "droite", "dur": 3.0}],
        "repliques": [
            {"locuteur": "الأم", "voice_id": "mere-konafa",
             "visual": "source",
             "texte": "يا جماعة، مين أكل آخر حتة كنافة؟"},
            {"locuteur": "قردوش", "voice_id": "qardouch-akaltaha",
             "visual": "source",
             "texte": "أنا قردوش، أكلتها ولسه عايز تانية!"},
            {"locuteur": "زينب", "voice_id": "zineb-asir",
             "visual": "source",
             "texte": "واخا، دير ليا العصير كبير بلا سكر"}],
        "transcript": ["يا جماعة، مين أكل آخر حتة كنافة؟",
                       "أنا قردوش، أكلتها ولسه عايز تانية!",
                       "واخا، دير ليا العصير كبير بلا سكر"]}


def _bad_plan():
    """Reproduction cumulée des défauts rejetés le 26 déc. 2026."""
    return {
        "kind": "cache_variant", "source_style": "sketch-darija",
        "dialogue_source": "tts_new", "mouth_visible": True,
        "label": "nouveau visage généré parfait sans défaut",
        "dialogue_overlap_ratio": 0.1, "new_captions": True,
        "final_delivery": True,
        "cast": ["qardoucha"],
        "shots": [{"scale": "large", "crop": "centre", "dur": 9.0}],
        "repliques": [
            {"locuteur": "قردوش", "voice_id": "v1", "dialecte": "darija",
             "texte": "أنا قردوش، أكلتها ولسه عايز تانية!",
             "caption": "tkchab"},
            {"locuteur": "قردوش", "voice_id": "v1",
             "dialecte": "egyptien",
             "texte": "أنا قردوش، أكلتها ولسه عايز تانية!"},
            {"locuteur": "قردوش", "voice_id": "v2",
             "dialecte": "egyptien",
             "texte": "أنا قردوش، أكلتها ولسه عايز تانية!"}]}


def status():
    good = evaluate(_good_plan(), blocked_characters=["qardoucha"])
    bad = evaluate(_bad_plan(), blocked_characters=["qardoucha"])
    expected = {"doublon", "lip_sync", "nouveaute", "voix",
                "sous_titres", "logique", "realisme"}
    return {"ok": good["verdict"] == "GO"
            and bad["verdict"] == "NO-GO"
            and expected <= set(bad["checks_failed"]),
            "good_verdict": good["verdict"],
            "bad_verdict": bad["verdict"],
            "bad_checks_failed": bad["checks_failed"],
            "solutions": SOLUTIONS}


if __name__ == "__main__":
    import json
    print(json.dumps(status(), ensure_ascii=False, indent=1))
