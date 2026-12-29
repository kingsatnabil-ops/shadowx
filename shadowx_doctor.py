#!/usr/bin/env python3
"""ShadowX doctor — santé locale en 1 commande (Antigravity v2, 25 déc. 2026).

Gratuit, 100 % local, aucun réseau, rien publié :
    python3 shadowx_doctor.py          # rapport humain, exit 1 si critique
    python3 shadowx_doctor.py --json   # JSON (agents/CI)

Vérifie ce qui casse en silence chez un nouvel utilisateur ou un agent :
Python, ffmpeg/ffprobe, Pillow, voix Edge (optionnelle), intégrité de
l'index cache, styles, règles auto-learn, cache réalisme GO/quarantaine,
permissions agent sûres par défaut, espace disque, exports inscriptibles.
Un avertissement n'est pas un échec : seuls les critiques font exit 1.
"""
import argparse, importlib.util, json, os, shutil, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
MIN_PYTHON = (3, 10)
MIN_FREE_MB = 500


def _check(name, ok, detail, critical=True):
    return {"name": name, "ok": bool(ok), "critical": critical,
            "detail": str(detail)}


def cache_counts(idx):
    """Vérité unique des compteurs cache (doctor/stats/status/UI).

    `templates` = len(idx["templates"]), `clips` = len(idx["clips"]) :
    les deux listes réelles de data/index.json. Un template n'a pas de
    champ `clip` (ancien bug stats -> clips:0) et son champ `preview`
    est un chemin d'aperçu, PAS un clip (ancien bug doctor -> il
    comptait les previews comme clips). Les previews sont donc
    comptées sous leur propre étiquette, jamais dans `clips`. Les
    champs stockés templates_count/clips_count ne sont pas lus :
    ils peuvent être périmés, les listes font foi.
    """
    if isinstance(idx, list):  # ancien format : liste de templates seule
        templates, clips = idx, []
    elif isinstance(idx, dict):
        templates = idx.get("templates") or []
        clips = idx.get("clips") or []
    else:
        templates, clips = [], []
    if not isinstance(templates, list):
        templates = []
    if not isinstance(clips, list):
        clips = []
    return {
        "templates": len(templates),
        "clips": len(clips),
        "templates_with_preview": sum(
            1 for t in templates
            if isinstance(t, dict) and t.get("preview")),
        "definitions": "templates=len(index.templates), "
                       "clips=len(index.clips), "
                       "templates_with_preview=templates avec champ "
                       "preview (aperçu, pas un clip)",
    }


def _tool_version(binary):
    path = shutil.which(binary)
    if not path:
        return None
    try:
        out = subprocess.run([path, "-version"], capture_output=True,
                             text=True, timeout=10)
        first = (out.stdout or out.stderr).splitlines()
        return first[0].strip() if first else path
    except Exception:
        return path


def run_doctor(root=None):
    root = Path(root) if root else ROOT
    checks = []

    v = sys.version_info
    checks.append(_check(
        "python", v >= MIN_PYTHON,
        f"{v.major}.{v.minor}.{v.micro} (minimum "
        f"{MIN_PYTHON[0]}.{MIN_PYTHON[1]})"))

    for binary in ("ffmpeg", "ffprobe"):
        ver = _tool_version(binary)
        checks.append(_check(binary, ver is not None,
                             ver or "absent du PATH — requis pour "
                                    "rendu/QC vidéo"))

    pillow = importlib.util.find_spec("PIL") is not None
    checks.append(_check("pillow", pillow,
                         "installé" if pillow else
                         "absent — pip install Pillow (requirements.txt)"))
    edge = importlib.util.find_spec("edge_tts") is not None
    checks.append(_check("edge_tts_optionnel", True,
                         "installé (voix réseau, opt-in seulement)" if edge
                         else "absent — voix désactivée, le reste marche",
                         critical=False))

    index = root / "data" / "index.json"
    counts = cache_counts(None)
    if index.exists():
        try:
            idx = json.loads(index.read_text(encoding="utf-8"))
            counts = cache_counts(idx)
            checks.append(_check(
                "index_cache", counts["templates"] > 0,
                f"{counts['templates']} templates, "
                f"{counts['clips']} clips (liste index.clips ; "
                f"{counts['templates_with_preview']} templates avec "
                f"preview, preview != clip)"))
        except Exception as e:
            checks.append(_check("index_cache", False,
                                 f"illisible: {type(e).__name__}: {e}"))
    else:
        checks.append(_check("index_cache", True,
                             "absent — nouvelle installation, cache vide",
                             critical=False))

    try:
        sys.path.insert(0, str(root))
        from shadowx_qc import STYLE_SPECS
        checks.append(_check("styles", len(STYLE_SPECS) >= 1,
                             f"{len(STYLE_SPECS)} styles permanents"))
    except Exception as e:
        checks.append(_check("styles", False,
                             f"import impossible: {type(e).__name__}: {e}"))

    try:
        from shadowx_learn import load_rules, load_events
        rules, events = load_rules(), load_events()
        checks.append(_check(
            "auto_learn", len(rules) >= 1,
            f"{len(rules)} règles bloquantes, {len(events)} événements"))
    except Exception as e:
        checks.append(_check("auto_learn", False,
                             f"illisible: {type(e).__name__}: {e}"))

    try:
        from shadowx_gemini_realism import stats as realism_stats
        st = realism_stats()
        checks.append(_check(
            "cache_realisme", True,
            f"{st.get('go_servables', '?')} GO servables, "
            f"{st.get('quarantaine', '?')} quarantaine (jamais servie)",
            critical=False))
    except Exception as e:
        checks.append(_check("cache_realisme", True,
                             f"non mesuré: {type(e).__name__}",
                             critical=False))

    try:
        from shadowx_pipeline import pipeline_stats, resolve_style
        ps = pipeline_stats()
        ok = (ps["styles_indexed"] >= 21
              and ps["styles_with_beats"] == ps["styles_indexed"]
              and resolve_style("tkchab merghibi")["style"]
              == "sketch-darija")
        checks.append(_check(
            "pipeline_realiste", ok,
            f"{ps['styles_indexed']} styles indexés, "
            f"{ps['styles_with_beats']} beats Gemini, jobs "
            f"{ps['jobs']}, tkchab merghibi -> sketch-darija"))
    except Exception as e:
        checks.append(_check("pipeline_realiste", False,
                             f"échec: {type(e).__name__}: {e}"))

    try:
        from shadowx_automation import INBOX, OUTBOX, verify_cache
        INBOX.mkdir(parents=True, exist_ok=True)
        OUTBOX.mkdir(parents=True, exist_ok=True)
        integ = verify_cache()
        checks.append(_check(
            "automatisation", integ["ok"],
            f"inbox/outbox prêts, cache intègre={integ['ok']} "
            f"({integ['entries']} entrées)"))
    except Exception as e:
        checks.append(_check("automatisation", False,
                             f"échec: {type(e).__name__}: {e}"))

    try:
        from shadowx_generate import providers, correct_prompt
        prov = providers()
        ok = (prov[0]["id"] == "gemini-pro" and prov[0]["available"]
              and "frozen" in correct_prompt("x", ["static_tail"]))
        checks.append(_check(
            "generation_auto", ok,
            "fournisseurs " + ", ".join(
                f"{x['id']}={'oui' if x['available'] else 'non'}"
                for x in prov)
            + ", boucle QC/prompt corrigé, aucun achat"))
    except Exception as e:
        checks.append(_check("generation_auto", False,
                             f"échec: {type(e).__name__}: {e}"))

    try:
        from shadowx_cache_recompose import go_clips
        from shadowx_characters import registry
        reg = registry(set(go_clips()))
        checks.append(_check(
            "personnages_cache", reg["qc"]["verdict"] == "GO",
            f"{len(reg['characters'])} personnages modifiables "
            "voix/caractere/physique, cast QC "
            f"{reg['qc']['verdict']}"))
    except Exception as e:
        checks.append(_check("personnages_cache", False,
                             f"echec: {type(e).__name__}: {e}"))

    try:
        from shadowx_qardouch import status as qardouch_status, prompts
        from shadowx_pipeline import resolve_style as _resolve
        st = qardouch_status()
        ok = (st["ok"] and len(prompts()) == 2
              and _resolve("قردوشة")["style"] == "qardouch")
        checks.append(_check(
            "style_qardouch", ok,
            "قردوش/قردوشة: demande concrète, condition absurde "
            "2 temps, chute boucle, sous-titres arabes exacts, "
            "QC vulgarité/copie TikTok bloquant, prompts Gemini "
            "chambre aube + café prêts"
            if ok else f"qardouch incomplet: {st}"))
    except Exception as e:
        checks.append(_check("style_qardouch", False,
                             f"échec: {type(e).__name__}: {e}"))

    try:
        from shadowx_variant_qc import status as variant_status
        st = variant_status()
        checks.append(_check(
            "variante_cache_qc", st["ok"],
            "variante cache bloquante: lip-sync mesuré exigé pour "
            "dialogue TTS/neuf sur bouches cache, nouveauté >=50/100 "
            "et >=2 axes, >=2 cadrages (rejet 26 déc. 2026); "
            f"plan rejeté={st['rejected_verdict']} "
            f"{st['rejected_novelty']['score']}/100, "
            f"plan cache audio varié={st['good_verdict']}"
            if st["ok"] else f"QC variante incohérent: {st}"))
    except Exception as e:
        checks.append(_check("variante_cache_qc", False,
                             f"échec: {type(e).__name__}: {e}"))

    try:
        from shadowx_claude_levels import status as claude_status
        st = claude_status()
        inv = st["inventory"]
        checks.append(_check(
            "claude_niveaux_l0_l3", st["ok"],
            "plan Claude L0-L3: étiquetage manifeste calculé, "
            "bouche visible + nouvelle blague refusée sans lip-sync "
            "mesuré, voix off/réaction GO, identité ArcFace>=0,55, "
            f"dédup blagues; inventaire {inv['cache_go_servables']} GO/"
            f"{inv['cache_quarantaine_jamais_servie']} quarantaine, "
            f"{len(inv['personnages_servables'])} personnages servables/"
            f"{len(inv['personnages_bloques_sans_visage_go'])} bloqués, "
            f"{inv['blagues_enregistrees']} blagues"
            if st["ok"] else f"niveaux Claude incohérents: {st}"))
    except Exception as e:
        checks.append(_check("claude_niveaux_l0_l3", False,
                             f"échec: {type(e).__name__}: {e}"))

    try:
        from shadowx_scenario import status as scenario_status
        st = scenario_status()
        checks.append(_check(
            "moteur_scenarios_cache", st["ok"],
            "cache génère nouveaux scénarios darija (combinatoire "
            "personnages/décors/dialogues/recettes, dédup, cohérence, "
            "plans L2 voix off/L3 prompt, QC copie/vulgarité/bouche "
            "sans lip-sync) + 3 nouveaux personnages synthétiques "
            "complets candidats, entrée cache GO seulement après QC "
            f"preuve; {st['scenarios']} scénarios GO, "
            f"{st['manques']} manques inventoriés"
            if st["ok"] else f"moteur scénarios incohérent: {st}"))
    except Exception as e:
        checks.append(_check("moteur_scenarios_cache", False,
                             f"échec: {type(e).__name__}: {e}"))

    try:
        from shadowx_scene_code import status as scene_code_status
        st = scene_code_status()
        checks.append(_check(
            "scene_code_versionne", st["ok"],
            "nano-code2video/Qwen-SVG gratuit local: scene = code "
            "editable versionne (personnages/decors/camera/dialogue), "
            "rendu SVG/PNG deterministe, SVG malveillant bloque, "
            "sans modele payant ni cluster"
            if st["ok"] else f"scene-code incoherent: {st}"))
    except Exception as e:
        checks.append(_check("scene_code_versionne", False,
                             f"echec: {type(e).__name__}: {e}"))

    try:
        from shadowx_voice_bank import status as voice_bank_status
        st = voice_bank_status()
        checks.append(_check(
            "banque_voix_gemini", st["ok"],
            f"banque voix Gemini exactes: {st['segments']} répliques, "
            f"{len(st['characters'])} personnages, hash WAV vérifiés, "
            "nouveaux scénarios voix banque, voix seulement sur plan "
            "source/réaction, jamais TTS/clone ni bouche étrangère"
            if st["ok"] else f"banque voix incohérente: {st}"))
    except Exception as e:
        checks.append(_check("banque_voix_gemini", False,
                             f"échec: {type(e).__name__}: {e}"))

    try:
        from shadowx_modify import qc as modify_qc, SCRIPT as modify_script
        ok = modify_qc({"pitch_semitones": 2})["verdict"] == "GO" and modify_qc({"morphing": True})["verdict"] == "NO-GO"
        checks.append(_check("modification_visage_voix_fond", ok,
            "modification L2 visage grade borne/voix banque Gemini pitch-tempo/fond decor cache, script darija sous-titres exacts, morphing et etiquette generation bloques"))
    except Exception as e:
        checks.append(_check("modification_visage_voix_fond", False, f"echec: {type(e).__name__}: {e}"))

    try:
        from shadowx_defect_solutions import status as solutions_status
        st = solutions_status()
        checks.append(_check(
            "solutions_defauts_recents", st["ok"],
            "porte unique solutions defauts 26 dec: doublon+transcription "
            "finale, lip-sync mesure, nouveaute >=50, voix Gemini banque "
            "seulement, sous-titres exacts <=48, logique cast/dialecte/"
            "objet, realisme L3/pro validation humaine; plan rejete "
            f"{st['bad_verdict']} {st['bad_checks_failed']}, plan propre "
            f"{st['good_verdict']}"
            if st["ok"] else f"solutions incoherentes: {st}"))
    except Exception as e:
        checks.append(_check("solutions_defauts_recents", False,
                             f"echec: {type(e).__name__}: {e}"))

    try:
        from shadowx_qc_defauts_visuels import status as qcd_status
        st = qcd_status()
        checks.append(_check(
            "qc_defauts_visuels", st["ok"],
            "QC defauts visuels 29 dec: revue structuree plan par "
            "plan liee planche contact, booleen qc_frames_checked "
            "insuffisant, yeux/mains/ceinture/telephone/lunettes "
            "nuit/route/geometrie/chronologie bloquants; Bedroom "
            f"33s {st['bad_verdict']} {len(st['bad_codes'])} codes, "
            f"booleen seul {st['boolean_only_verdict']}, plan "
            f"propre {st['good_verdict']}"
            if st["ok"] else f"QC defauts incoherent: {st}"))
    except Exception as e:
        checks.append(_check("qc_defauts_visuels", False,
                             f"echec: {type(e).__name__}: {e}"))

    try:
        from shadowx_briefs_build import status as briefs_status
        st = briefs_status()
        checks.append(_check(
            "briefs_build_budget_zero", st["ok"],
            f"{st['templates']} templates Build v3, "
            f"cost_usd_max total {st['total_cost_usd_max']}, "
            "paid_allowed=false, route payante = abort_zero_budget"
            if st["ok"] else f"briefs incohérents: {st['errors']}"))
    except Exception as e:
        checks.append(_check("briefs_build_budget_zero", False,
                             f"échec: {type(e).__name__}: {e}"))

    try:
        from shadowx_cinetic import DEFAULT_SPEC, validate_spec
        errors = validate_spec(DEFAULT_SPEC)
        checks.append(_check(
            "motion_ad_template", not errors,
            "template pub/شرح قابل للتعديل, score original, "
            "musique externe sans licence bloquée, "
            "pas de personnages photoréalistes"
            if not errors else f"spec bloquée: {errors}"))
    except Exception as e:
        checks.append(_check("motion_ad_template", False,
                             f"échec: {type(e).__name__}: {e}"))

    try:
        from shadowx_cinetic_qc import extraction_status
        st = extraction_status()
        ok = (st["extracted"] and st["script_count"] == 12
              and st["license_mit"]
              and not st["agent_tokens_included"])
        checks.append(_check(
            "cinetic_extraction", ok,
            f"{st['script_count']} scripts MIT extraits "
            "(methods/cinetic-rea), tempo/review QC complémentaire, "
            "musique tierce bloquée sans licence par morceau, "
            "tokens Claude/Codex non inclus"
            if ok else f"extraction incomplète: {st}"))
    except Exception as e:
        checks.append(_check("cinetic_extraction", False,
                             f"échec: {type(e).__name__}: {e}"))

    try:
        from shadowx_regen import SCENE, classify
        c = classify(SCENE)
        faux = classify({"label": "regeneration", **{k: True for k in
                         ("character_extracted", "new_decor_composite",
                          "relight", "new_camera", "new_dialogue")}})
        ok = c["kind"] == "composite" and not faux["ok"]
        checks.append(_check(
            "regen_cache", ok,
            "compositing/segmentation != génération bloquant, "
            "génération locale NO-GO sans GPU/modèle prouvé"
            if ok else f"classify incohérent: {c} / {faux}"))
    except Exception as e:
        checks.append(_check("regen_cache", False,
                             f"échec: {type(e).__name__}: {e}"))

    try:
        from shadowx_memory_core import status as memory_status
        st = memory_status()
        checks.append(_check(
            "memory_core_2_0", st["ok"],
            f"ShadowX 2.0 Memory Core: db={st.get('counts')} "
            f"cartes={st.get('cards')} cache=références, "
            "montage/composite jamais génération, GPU payant interdit"
            if st["ok"] else f"Memory Core incomplet: {st}"))
    except Exception as e:
        checks.append(_check("memory_core_2_0", False,
                             f"échec: {type(e).__name__}: {e}"))

    try:
        from shadowx_kaggle_pipeline import status as kaggle_status
        st = kaggle_status()
        checks.append(_check(
            "kaggle_instinct", st["ok"],
            f"pipeline Kaggle T4: {st['kardouch_images']} images Kardouch, "
            f"{st['salon_plaques']} plaques salon, "
            f"{len(st['notebooks'])} notebooks, aucun GPU lancé sans "
            "vérification téléphone Nabil"
            if st["ok"] else f"pipeline Kaggle incomplet: {st}"))
    except Exception as e:
        checks.append(_check("kaggle_instinct", False,
                             f"échec: {type(e).__name__}: {e}"))

    try:
        from shadowx_reverse import status as reverse_status
        st = reverse_status()
        checks.append(_check(
            "analyse_inverse", st["ok"] and len(st["analyses"]) >= 2,
            f"analyse inverse: {len(st['analyses'])} analyses, "
            "latent/seed/prompt original irrécupérables documentés, "
            "variantes personnage/decor/dialogue/style, "
            "QC anti-copie pHash > 10"
            if st["ok"] else f"analyse inverse incomplète: {st}"))
    except Exception as e:
        checks.append(_check("analyse_inverse", False,
                             f"échec: {type(e).__name__}: {e}"))

    try:
        from shadowx_brain import status as brain_status
        st = brain_status()
        checks.append(_check(
            "brain_db_raisonnement", st["ok"] and st["recipes"] >= 2,
            f"cache/base shadowx.db: {st['recipes']} recettes, "
            f"{st['counts']}, raisonnement explicable, "
            f"auto-learn {st['rules_total']} règles bloquantes"
            if st["ok"] else f"brain incomplet: {st}"))
    except Exception as e:
        checks.append(_check("brain_db_raisonnement", False,
                             f"échec: {type(e).__name__}: {e}"))

    try:
        from shadowx_principle import status as principle_status
        st = principle_status()
        checks.append(_check(
            "principe_unifie", st["ok"],
            "8 piliers: cache références, analyse inverse, base, "
            "raisonnement, auto-learn, GPU gratuit, modification, "
            "QC/agents — " + str(st["pillars"])
            if st["ok"] else f"piliers incomplets: {st['pillars']}"))
    except Exception as e:
        checks.append(_check("principe_unifie", False,
                             f"échec: {type(e).__name__}: {e}"))

    try:
        from shadowx_architecture import status as arch_status
        st = arch_status()
        checks.append(_check(
            "architecture_7_couches", st["ok"],
            f"7 couches Instinct: cache immuable "
            f"{st['cache']['verified']} références SHA-256, base, "
            "analyse 6 passes, plan JSON strict, job Kaggle immuable, "
            "QC PASS/FAIL, anti-défauts, 5 règles durables"
            if st["ok"] else f"couches incomplètes: {st['layers']}"))
    except Exception as e:
        checks.append(_check("architecture_7_couches", False,
                             f"échec: {type(e).__name__}: {e}"))

    try:
        from shadowx_agent import TOOLS, DISPATCH
        from shadowx_mcp import SCHEMAS, ANNOTATIONS
        from shadowx_api import ROUTES
        names = {t["name"] for t in TOOLS}
        ok = (names == set(DISPATCH) == set(SCHEMAS)
              == set(ANNOTATIONS) == set(ROUTES.values())
              and "shadowx_cachex" in names)
        checks.append(_check(
            "surfaces_agent_parite", ok,
            f"{len(names)} outils agent/MCP/REST en parité, "
            "CacheX inclus" if ok else
            f"désalignement TOOLS={sorted(names)} "
            f"DISPATCH={sorted(DISPATCH)} MCP={sorted(SCHEMAS)} "
            f"REST={sorted(set(ROUTES.values()))}"))
    except Exception as e:
        checks.append(_check("surfaces_agent_parite", False,
                             f"échec: {type(e).__name__}: {e}"))

    try:
        from shadowx_cachex import doctor as cachex_doctor
        st = cachex_doctor()
        checks.append(_check(
            "cachex_cycle", st["ok"],
            f"CacheX {st['status']['assets']} assets, "
            f"{st['status']['servable_private']} servables privés, "
            f"{st['status']['shareable_common']} partageables, "
            f"{st['status']['reusable_recipes']} recettes, "
            "pending/quarantaine jamais servis"
            if st["ok"] else f"CacheX incohérent: {st['checks']}"))
    except Exception as e:
        checks.append(_check("cachex_cycle", False,
                             f"échec: {type(e).__name__}: {e}"))

    try:
        from shadowx_extract_modify import status as em_status
        from shadowx_extract_modify import plan_modification
        st = em_status()
        local = plan_modification("format vertical plus chaud")
        semantic = plan_modification(
            "remplace le personnage par une femme")
        ok = (st["ok"] and local["level"] in ("L1", "L2")
              and semantic["level"] == "L3")
        checks.append(_check(
            "extraction_modification_anciens_clips", ok,
            f"{len(st['extractions'])} extraction(s), atomes "
            "segments/images clés/audio/recette, modification "
            "L1/L2 réelle étiquetée, sémantique = brief L3"
            if ok else f"extraction/modification incohérente: {st}"))
    except Exception as e:
        checks.append(_check(
            "extraction_modification_anciens_clips", False,
            f"échec: {type(e).__name__}: {e}"))

    try:
        from shadowx_agent import load_perms
        perms = load_perms()
        safe = (not perms.get("allow_share")
                and not perms.get("allow_voice_network"))
        checks.append(_check(
            "permissions_agent", safe,
            f"render={perms.get('allow_render')} "
            f"voice_network={perms.get('allow_voice_network')} "
            f"share={perms.get('allow_share')} (partage jamais via agent)"))
    except Exception as e:
        checks.append(_check("permissions_agent", False,
                             f"illisible: {type(e).__name__}: {e}"))

    try:
        free_mb = shutil.disk_usage(root).free // (1024 * 1024)
        checks.append(_check("espace_disque", free_mb >= MIN_FREE_MB,
                             f"{free_mb} Mo libres (minimum "
                             f"{MIN_FREE_MB} Mo)"))
    except Exception as e:
        checks.append(_check("espace_disque", True,
                             f"non mesuré: {type(e).__name__}",
                             critical=False))

    exports = root / "exports"
    try:
        exports.mkdir(parents=True, exist_ok=True)
        # sonde unique par appel : le nom fixe provoquait des
        # PermissionError en appels concurrents (ChatGPT 29 déc.)
        import tempfile
        fd, probe_name = tempfile.mkstemp(
            prefix=".doctor-probe-", dir=str(exports))
        try:
            os.write(fd, b"ok")
        finally:
            os.close(fd)
            os.unlink(probe_name)
        checks.append(_check("exports_inscriptibles", True, str(exports)))
    except Exception as e:
        checks.append(_check("exports_inscriptibles", False,
                             f"{exports}: {type(e).__name__}: {e}"))

    critical_fail = [c for c in checks if c["critical"] and not c["ok"]]
    warnings = [c for c in checks if not c["critical"] and not c["ok"]]
    return {"ok": not critical_fail, "verdict": "GO" if not critical_fail
            else "NO-GO", "cache_counts": counts, "checks": checks,
            "critical_failures": [c["name"] for c in critical_fail],
            "warnings": [c["name"] for c in warnings],
            "local_only": True, "network": False, "cost_eur": 0}


def main(argv=None):
    ap = argparse.ArgumentParser(description="ShadowX doctor (local, 0 €)")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    report = run_doctor()
    if a.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        for c in report["checks"]:
            mark = "OK " if c["ok"] else ("KO " if c["critical"] else "!  ")
            print(f"[{mark}] {c['name']}: {c['detail']}")
        print(f"\nVerdict: {report['verdict']} "
              f"({len(report['critical_failures'])} critique(s), "
              f"{len(report['warnings'])} avertissement(s)) — local, 0 €")
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
