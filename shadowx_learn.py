#!/usr/bin/env python3
"""ShadowX auto-learn (2026-12-25).

ShadowX apprend des retours (humain/ChatGPT/testeur), des échecs QC et
des performances, puis transforme les défauts critiques ou répétés en
RÈGLES BLOQUANTES appliquées par le QC avant rendu : un défaut appris
ne doit plus pouvoir ressortir.

Vie privée (règles dures) :
  - LOCAL PAR DÉFAUT : un événement n'est partageable qu'avec
    consentement explicite (`consent_share=True`), révocable.
  - ANONYMISÉ : contributeur = pseudonyme hashé `u-<8 hex>` seulement ;
    e-mails, téléphones, URLs, marques connues et chemins de fichiers
    sont retirés des textes ; tout champ personnel (email, phone, name,
    user_id brut…) est REFUSÉ à l'enregistrement.
  - Aucune donnée perso dans le journal, les règles ni l'export partagé.
    L'export partagé ne contient que des événements consentis, revérifiés
    sans PII avant écriture.

Promotion en règle bloquante :
  - sévérité critical/high (retour ou QC) : 1 occurrence suffit ;
  - sévérité medium/low : 2 occurrences du même défaut ;
  - performance : 3 occurrences (une métrique isolée ne bloque rien).
Les checks sont une liste blanche fermée (aucun code/regex arbitraire
appris depuis un retour) ; les paramètres sont validés et nettoyés.

Fichiers :
  data/learn-events.jsonl   journal anonymisé (local ; champ shareable)
  data/learned-rules.json   règles bloquantes apprises (preuve + source)
"""
import hashlib, json, re
from datetime import datetime, timezone
from pathlib import Path

from shadowx_qc import PRICE_RE, PRODUCT_TAGS, qc_text_layers
from shadowx_share import pseudonym, scrub

ROOT = Path(__file__).parent
EVENTS = ROOT / "data/learn-events.jsonl"
RULES = ROOT / "data/learned-rules.json"
KINDS = {"feedback", "qc", "performance"}
SEVERITIES = {"critical", "high", "medium", "low"}
PERSONAL_FIELDS = {"email", "phone", "whatsapp", "name", "full_name",
                   "user_id", "username", "address", "brand", "logo",
                   "photo", "url", "password", "token", "api_key"}
PII_RE = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+|https?://|www\.|"
                    r"(?:\+?\d[\s.-]?){8,}\d")
# Liste blanche des checks apprenables : nom -> paramètres autorisés.
CHECKS = {
    "max_text_layers": {"max"},
    "forbidden_visual_tag": {"tag", "subject_any"},
    "generic_nature_alone_forbidden": set(),
    "price_requires_product_tag": set(),
    "max_caption_chars": {"max"},
    "max_scene_dur": {"max"},
    "min_end_scene_dur": {"min"},
    "safe_bottom_margin_v_min": {"min"},
    "audio_av_gap_max": {"max"},
    "forbidden_text_pattern": {"pattern"},
    "end_triple_info_forbidden": set(),
    # Commerce (retour ChatGPT test boutique 4/10, 25 déc. 2026) :
    # appliqués uniquement aux plans commerce/boutique.
    "product_photo_required": {"min_views"},
    "commerce_specs_required": {"min_specs"},
    "commerce_cta_qr_required": set(),
    "commerce_info_required": set(),
    "brand_logo_charte_required": set(),
    "max_animation_zoom_pct": {"max"},
    "no_black_text_blocks": set(),
    "end_complete_min_dur": {"min"},
    # Niveau pro / anti-« basique » (retour utilisateur 25 déc. 2026 sur
    # la boutique v2, pourtant QC OK) : plans commerce, sauf marqueur
    # explicite niveau="legacy-v2" (dette visible ; la livraison reste
    # bloquée par le QC visuel sur frames, shadowx_qc_visuel).
    "min_motion_ratio": {"min"},
    "hook_price_first_3s": set(),
    "visual_layout_diversity_min": {"min"},
    "typo_hierarchy_min_ratio": {"min"},
    "qc_visuel_score_min": {"min"},
    # Corrections ChatGPT boutique v3 7,5/10 (25 déc. 2026) : plans
    # niveau="pro-v4", délégués à shadowx_qc.qc_commerce_v4.
    "hook_complete_1s": set(),
    "lively_transitions": set(),
    "large_simple_text": set(),
    "price_not_repeated": set(),
    "cta_scan_alternative": set(),
    "readable_url": set(),
    "prudent_material": set(),
    # Dessin animé Milo & Louna v1 (relecture 25 déc. 2026) :
    "cartoon_halo_soft": set(),
    "cartoon_layout_diversity": set(),
    "cartoon_caption_light": set(),
    "cartoon_lively_pose": set(),
    "cartoon_continuity": set(),
    "cartoon_mouth_word_sync": set(),
    "cartoon_declared_required": set(),
    # 9 styles (25 déc. 2026) : structure par style, permanente.
    "style_clip_musical": set(),
    "style_pub_produit": set(),
    "style_histoire_courte": set(),
    "style_humour_manga": set(),
    "style_tutoriel": set(),
    "style_vlog": set(),
    "style_sketch_darija": set(),
    "style_melodrame_3d": set(),
    "style_action": set(), "action_pro_sync": set(),
    "action_realism": set(),
    # 10 styles ajoutés 25 déc. 2026 (équipe 4 agents).
    "style_horreur": set(), "style_romance": set(),
    "style_sport": set(), "style_voyage": set(),
    "style_cuisine": set(), "style_education": set(),
    "style_news": set(), "style_gaming": set(),
    "style_animaux": set(), "style_motivation": set(),
    "style_ninja": set(), "style_animation_ninja": set(),
    "style_qardouch": set(),
    # Plan Claude traduit vidéo (25 déc. 2026) : seuils mesurés,
    # réalisme humain général, verdict go/no-go 0 critique/0 majeur.
    "video_pro_measured": set(), "video_realism_general": set(),
    # Reproduction qualité Gemini réaliste (25 déc. 2026) : recette
    # prompt + QC go/no-go + cache GO seulement, supervision Claude.
    "gemini_realism_pipeline": set(),
    # Pipeline durable (25 déc. 2026) : tout style réaliste doit être
    # indexé (alias + beats + défauts) sinon demande introuvable
    # (« tkchab merghibi » no_hit) = bloqué.
    "pipeline_style_indexed": set(),
    "automation_durable": set(),
    # Génération qualité tout automatique (25 déc. 2026, ordre
    # Nabil « générer la qualité et tout ») : tout plan réaliste
    # passe par la boucle génération/QC/prompt corrigé, jamais
    # de livraison sans GO mesuré.
    "generation_quality_loop": set(),
    # Personnages cache modifiables (25 dec. 2026, plan Claude +
    # ordre Nabil) : voix/caractere/physique parametriques, cast
    # distinct mesure, jamais caption nommant un absent de l'image.
    "character_cache_modifiable": set(),
    # Sous-titres (25 déc. 2026, correction Nabil « on dit تكشيطة
    # و المدمة », « plus jamais défaut sous-titres ») : termes
    # arabes exacts en arabe dans le sous-titre, jamais de
    # translittération fausse, sous-titre aligné sur la voix.
    "subtitle_arabic_terms": set(),
    # Régénération cache (26 déc. 2026, rejet Nabil du montage
    # famille+Kardouch) : montage != régénération, étiquette
    # régénération refusée sans preuves de nouvelle composition.
    "regen_not_montage": set(),
    "regen_logic": set(),
    # Analyse inverse + base + raisonnement (26 déc. 2026, ordres Nabil) :
    # copie pixels source interdite, incohérences bloquées, génération
    # depuis base toujours tracée, jamais même défaut deux fois.
    "reverse_anti_copy": set(),
    "reasoning_coherence": set(),
    "db_trace_required": set(),
    # Variantes cache rejetées (26 déc. 2026 😢) : lip-sync
    # approximatif TTS sur bouches cache, pas assez nouveau,
    # même cadrage — mesure absente = refus.
    "variant_lipsync_measured": set(),
    "variant_novelty_min": set(),
    "variant_framing_diversity": set(),
    # Plan Claude niveaux L0-L3 (26 déc. 2026) : étiquetage honnête
    # manifeste, bouche visible + nouvelle blague sans lip-sync
    # mesuré refusée, seuils identité, dédup blagues.
    "claude_level_label": set(),
    "claude_lipsync_measured": set(),
    "claude_identity_threshold": set(),
    "joke_dedup": set(),
    # Voix Gemini banque (26 déc. 2026, ordre Nabil « profiter des
    # voix déjà générées par Gemini sur d'autres vidéos ») :
    # réutiliser les voix exactes par personnage, jamais TTS/
    # clone à la place, voix seulement sur son plan source ou
    # réaction sans bouche qui parle.
    "gemini_voice_bank_reuse": set(),
    # Solutions défauts récents (26 déc. 2026) : porte unique
    # doublon/lip-sync/nouveauté/voix/sous-titres/logique/réalisme.
    "defect_solutions_gate": set(),
}
GENERIC_NATURE = {"foret", "forêt", "palmeraie", "jardin", "paysage",
                  "nature", "montagne", "plage", "ciel", "riviere", "rivière"}
# Défaut connu -> règle par défaut (paramètres pris dans l'événement).
DEFECT_RULES = {
    "text_overlap": lambda p: {"check": "max_text_layers", "params": {"max": 1}},
    "visual_off_subject": lambda p: {"check": "forbidden_visual_tag", "params": {
        "tag": str(p.get("forbidden_tag") or "foret").lower(),
        "subject_any": [str(t).lower() for t in p.get("subject_tags", [])]}},
    "generic_nature": lambda p: {"check": "generic_nature_alone_forbidden", "params": {}},
    "price_ambiguous": lambda p: {"check": "price_requires_product_tag", "params": {}},
    "caption_too_long": lambda p: {"check": "max_caption_chars",
                                   "params": {"max": int(p.get("max_chars") or 48)}},
    "scene_too_long": lambda p: {"check": "max_scene_dur",
                                 "params": {"max": float(p.get("max_dur") or 4.0)}},
    "end_unclear": lambda p: {"check": "min_end_scene_dur",
                              "params": {"min": float(p.get("min_dur") or 3.0)}},
    "safe_zone": lambda p: {"check": "safe_bottom_margin_v_min",
                            "params": {"min": int(p.get("min_margin_v") or 288)}},
    "audio_misaligned": lambda p: {"check": "audio_av_gap_max",
                                   "params": {"max": float(p.get("max_gap") or 0.10)}},
    "end_triple_info": lambda p: {"check": "end_triple_info_forbidden", "params": {}},
    "no_product_photo": lambda p: {"check": "product_photo_required",
                                   "params": {"min_views": 3}},
    "single_product_view": lambda p: {"check": "product_photo_required",
                                      "params": {"min_views": 3}},
    "no_product_specs": lambda p: {"check": "commerce_specs_required",
                                   "params": {"min_specs": 3}},
    "vague_cta_no_url_qr": lambda p: {"check": "commerce_cta_qr_required", "params": {}},
    "missing_delivery_payment_returns": lambda p: {
        "check": "commerce_info_required", "params": {}},
    "no_logo_brand_charte": lambda p: {"check": "brand_logo_charte_required", "params": {}},
    "too_much_animation": lambda p: {"check": "max_animation_zoom_pct",
                                     "params": {"max": 3.0}},
    "black_text_blocks": lambda p: {"check": "no_black_text_blocks", "params": {}},
    "end_incomplete_unreadable": lambda p: {"check": "end_complete_min_dur",
                                            "params": {"min": 4.0}},
    # Retour utilisateur « très basique » (boutique v2) décomposé en
    # défauts mesurables, comme le retour ChatGPT l'avait été :
    "too_basic_static": lambda p: {"check": "min_motion_ratio",
                                   "params": {"min": 0.5}},
    "weak_hook_no_price": lambda p: {"check": "hook_price_first_3s",
                                     "params": {}},
    "repetitive_layout": lambda p: {"check": "visual_layout_diversity_min",
                                    "params": {"min": 0.5}},
    "flat_typo_hierarchy": lambda p: {"check": "typo_hierarchy_min_ratio",
                                      "params": {"min": 1.3}},
    "basic_visual_quality": lambda p: {"check": "qc_visuel_score_min",
                                       "params": {"min": 70}},
    # Retour ChatGPT v3 7,5/10 décomposé en défauts mesurables :
    "hook_too_slow": lambda p: {"check": "hook_complete_1s", "params": {}},
    "static_empty_transitions": lambda p: {"check": "lively_transitions",
                                           "params": {}},
    "text_too_small_complex": lambda p: {"check": "large_simple_text",
                                         "params": {}},
    "price_repeated": lambda p: {"check": "price_not_repeated", "params": {}},
    "cta_scan_only": lambda p: {"check": "cta_scan_alternative", "params": {}},
    "url_unreadable": lambda p: {"check": "readable_url", "params": {}},
    "unverified_material_claim": lambda p: {"check": "prudent_material",
                                            "params": {}},
    "cartoon_halo_opaque": lambda p: {"check": "cartoon_halo_soft", "params": {}},
    "cartoon_repetitive_layout": lambda p: {"check": "cartoon_layout_diversity", "params": {}},
    "cartoon_caption_dark_block": lambda p: {"check": "cartoon_caption_light", "params": {}},
    "cartoon_static_pose": lambda p: {"check": "cartoon_lively_pose", "params": {}},
    "cartoon_continuity_jump": lambda p: {"check": "cartoon_continuity", "params": {}},
    "cartoon_mouth_unsynced": lambda p: {"check": "cartoon_mouth_word_sync", "params": {}},
    "cartoon_undeclared_evasion": lambda p: {"check": "cartoon_declared_required", "params": {}},
    "cartoon_caption_speaker_overlap": lambda p: {"check": "cartoon_caption_light", "params": {}},
    "style_clip_musical_structure": lambda p: {"check": "style_clip_musical", "params": {}},
    "style_pub_produit_structure": lambda p: {"check": "style_pub_produit", "params": {}},
    "style_histoire_courte_structure": lambda p: {"check": "style_histoire_courte", "params": {}},
    "style_humour_manga_structure": lambda p: {"check": "style_humour_manga", "params": {}},
    "style_tutoriel_structure": lambda p: {"check": "style_tutoriel", "params": {}},
    "style_vlog_structure": lambda p: {"check": "style_vlog", "params": {}},
    "style_sketch_darija_structure": lambda p: {"check": "style_sketch_darija", "params": {}},
    "style_sketch_darija_originality": lambda p: {"check": "style_sketch_darija", "params": {}},
    "style_sketch_darija_safety": lambda p: {"check": "style_sketch_darija", "params": {}},
    "style_sketch_darija_cliffhanger": lambda p: {"check": "style_sketch_darija", "params": {}},
    "style_sketch_darija_gore": lambda p: {"check": "style_sketch_darija", "params": {}},
    "style_sketch_darija_language": lambda p: {"check": "style_sketch_darija", "params": {}},
    "style_melodrame_3d_structure": lambda p: {"check": "style_melodrame_3d", "params": {}},
    "style_melodrame_3d_originality": lambda p: {"check": "style_melodrame_3d", "params": {}},
    "style_melodrame_3d_safety": lambda p: {"check": "style_melodrame_3d", "params": {}},
    "style_melodrame_3d_cliffhanger": lambda p: {"check": "style_melodrame_3d", "params": {}},
    "style_melodrame_3d_gore": lambda p: {"check": "style_melodrame_3d", "params": {}},
    "style_melodrame_3d_language": lambda p: {"check": "style_melodrame_3d", "params": {}},
    "style_action_structure": lambda p: {"check": "style_action", "params": {}},
    "style_action_originality": lambda p: {"check": "style_action", "params": {}},
    "style_action_safety": lambda p: {"check": "style_action", "params": {}},
    "style_action_cliffhanger": lambda p: {"check": "style_action", "params": {}},
    "style_action_gore": lambda p: {"check": "style_action", "params": {}},
    "style_action_language": lambda p: {"check": "style_action", "params": {}},
    "style_action_sync": lambda p: {"check": "action_pro_sync", "params": {}},
    "action_unsynced_static_tail": lambda p: {"check": "action_pro_sync", "params": {}},
    "action_lacks_realism": lambda p: {"check": "action_realism", "params": {}},
    "style_action_realism": lambda p: {"check": "action_realism", "params": {}},
    "video_measured_qc": lambda p: {"check": "video_pro_measured", "params": {}},
    "video_go_no_go": lambda p: {"check": "video_pro_measured", "params": {}},
    "video_realism_general": lambda p: {"check": "video_realism_general", "params": {}},
    "human_lacks_realism": lambda p: {"check": "video_realism_general", "params": {}},
    "gemini_realism_missing": lambda p: {"check": "gemini_realism_pipeline", "params": {}},
    "gemini_realism_pipeline_missing": lambda p: {"check": "gemini_realism_pipeline", "params": {}},
    "style_not_indexed": lambda p: {"check": "pipeline_style_indexed", "params": {}},
    "pipeline_style_not_indexed": lambda p: {"check": "pipeline_style_indexed", "params": {}},
    "automation_not_durable": lambda p: {"check": "automation_durable", "params": {}},
    "generation_not_automatic": lambda p: {"check": "generation_quality_loop", "params": {}},
    "quality_not_generated": lambda p: {"check": "generation_quality_loop", "params": {}},
    "character_not_modifiable": lambda p: {"check": "character_cache_modifiable", "params": {}},
    "character_identity_mismatch": lambda p: {"check": "character_cache_modifiable", "params": {}},
    "same_face_same_voice": lambda p: {"check": "character_cache_modifiable", "params": {}},
    "subtitle_wrong_arabic_term": lambda p: {"check": "subtitle_arabic_terms", "params": {}},
    "subtitle_not_matching_voice": lambda p: {"check": "subtitle_arabic_terms", "params": {}},
    "montage_called_regeneration": lambda p: {"check": "regen_not_montage", "params": {}},
    "same_video_not_regenerated": lambda p: {"check": "regen_not_montage", "params": {}},
    "compositing_called_generation": lambda p: {"check": "regen_not_montage", "params": {}},
    "illogical_regeneration": lambda p: {"check": "regen_logic", "params": {}},
    "copied_source_pixels": lambda p: {"check": "reverse_anti_copy", "params": {}},
    "reverse_called_decryption": lambda p: {"check": "reverse_anti_copy", "params": {}},
    "reasoning_incoherence": lambda p: {"check": "reasoning_coherence", "params": {}},
    "replaced_person_still_present": lambda p: {"check": "reasoning_coherence", "params": {}},
    "generation_untraced": lambda p: {"check": "db_trace_required", "params": {}},
    "cache_not_in_database": lambda p: {"check": "db_trace_required", "params": {}},
    "variant_lipsync_unmeasured": lambda p: {"check": "variant_lipsync_measured", "params": {}},
    "tts_on_cache_mouths": lambda p: {"check": "variant_lipsync_measured", "params": {}},
    "lipsync_approximate": lambda p: {"check": "variant_lipsync_measured", "params": {}},
    "variant_novelty_weak": lambda p: {"check": "variant_novelty_min", "params": {}},
    "not_new_enough": lambda p: {"check": "variant_novelty_min", "params": {}},
    "variant_same_framing": lambda p: {"check": "variant_framing_diversity", "params": {}},
    "same_framing": lambda p: {"check": "variant_framing_diversity", "params": {}},
    "level_label_mismatch": lambda p: {"check": "claude_level_label", "params": {}},
    "generation_label_forbidden": lambda p: {"check": "claude_level_label", "params": {}},
    "new_joke_visible_mouth_no_lipsync": lambda p: {"check": "claude_lipsync_measured", "params": {}},
    "identity_below_threshold": lambda p: {"check": "claude_identity_threshold", "params": {}},
    "character_without_go_face": lambda p: {"check": "claude_identity_threshold", "params": {}},
    "joke_duplicate": lambda p: {"check": "joke_dedup", "params": {}},
    "gemini_voice_not_reused": lambda p: {"check": "gemini_voice_bank_reuse", "params": {}},
    "tts_instead_of_gemini_voice": lambda p: {"check": "gemini_voice_bank_reuse", "params": {}},
    "gemini_voice_on_foreign_mouth": lambda p: {"check": "gemini_voice_bank_reuse", "params": {}},
    "replique_en_double": lambda p: {"check": "defect_solutions_gate", "params": {}},
    "voiceover_cache_rejected": lambda p: {"check": "defect_solutions_gate", "params": {}},
    "subtitle_too_long_frame": lambda p: {"check": "defect_solutions_gate", "params": {}},
    "cast_dialect_logic": lambda p: {"check": "defect_solutions_gate", "params": {}},
    "pro_claim_without_human_validation": lambda p: {"check": "defect_solutions_gate", "params": {}},
}
for _sid in ("horreur", "romance", "sport", "voyage", "cuisine",
             "education", "news", "gaming", "animaux", "motivation",
             "ninja", "animation_ninja", "qardouch"):
    for _suffix in ("structure", "originality", "safety", "cliffhanger",
                    "gore", "language", "claims", "source", "rights",
                    "welfare", "minor"):
        DEFECT_RULES[f"style_{_sid}_{_suffix}"] = (
            lambda p, _c=f"style_{_sid}": {"check": _c, "params": {}})
# Champs autorisés par type d'événement (tout le reste est refusé).
ALLOWED = {
    "feedback": {"defect_code", "severity", "score", "source", "summary",
                 "tags", "forbidden_tag", "subject_tags", "max_chars",
                 "max_dur", "min_dur", "min_margin_v", "max_gap",
                 "proposed_rule", "format", "lang", "theme"},
    "qc": {"defect_code", "severity", "passed", "errors", "source",
           "forbidden_tag", "subject_tags", "format", "lang", "theme",
           "proposed_rule"},
    "performance": {"defect_code", "severity", "source", "format", "lang",
                    "theme", "platform", "views", "impressions", "ctr",
                    "retention", "watch_s", "likes", "shares", "comments",
                    "max_dur", "proposed_rule"},
}


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _atomic(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    tmp.replace(path)


def _clean_rule(rule):
    """Valide une règle proposée : check en liste blanche, params propres."""
    if not isinstance(rule, dict) or rule.get("check") not in CHECKS:
        raise ValueError(f"check appris refusé (liste blanche): {rule!r}")
    check, params = rule["check"], dict(rule.get("params") or {})
    extra = set(params) - CHECKS[check]
    if extra:
        raise ValueError(f"paramètres refusés pour {check}: {sorted(extra)}")
    for k, v in list(params.items()):
        if k in ("max", "min", "min_views", "min_specs"):
            params[k] = float(v)
            if not 0 < params[k] <= 10000:
                raise ValueError(f"paramètre {k} hors bornes: {v}")
        elif k == "tag":
            params[k] = re.sub(r"[^\w\- ]", "", str(v).lower())[:40]
            if not params[k]:
                raise ValueError("tag appris vide")
        elif k == "subject_any":
            params[k] = [re.sub(r"[^\w\- ]", "", str(t).lower())[:40]
                         for t in v][:12]
        elif k == "pattern":
            params[k] = scrub(str(v))[:60].lower()
            if len(params[k]) < 3 or PII_RE.search(params[k]):
                raise ValueError("pattern appris refusé (trop court ou PII)")
    return {"check": check, "params": params}


def rule_for_event(event):
    p = event.get("payload", {})
    if p.get("proposed_rule"):
        return _clean_rule(p["proposed_rule"])
    maker = DEFECT_RULES.get(p.get("defect_code") or "")
    return _clean_rule(maker(p)) if maker else None


def _sanitize(kind, payload, secrets=()):
    if kind not in KINDS:
        raise ValueError(f"type d'événement refusé: {kind}")
    bad = (set(payload) & PERSONAL_FIELDS) | (set(payload) - ALLOWED[kind])
    if bad:
        raise ValueError(f"champs refusés (perso ou inconnus): {sorted(bad)}")
    out = {}
    for k, v in payload.items():
        if k == "summary":
            out[k] = scrub(str(v), secrets)[:500]
        elif k == "errors":
            out[k] = [scrub(str(e), secrets)[:300] for e in v][:20]
        elif k in ("tags", "subject_tags"):
            out[k] = [re.sub(r"[^\w\- ]", "", str(t).lower())[:40] for t in v][:12]
        elif k == "proposed_rule":
            out[k] = _clean_rule(v)
        elif isinstance(v, (int, float)) and not isinstance(v, bool):
            out[k] = v
        elif isinstance(v, bool) or v is None:
            out[k] = v
        else:
            out[k] = scrub(str(v), secrets)[:120]
    if out.get("severity", "medium") not in SEVERITIES:
        raise ValueError(f"sévérité refusée: {out.get('severity')}")
    blob = json.dumps(out, ensure_ascii=False)
    if PII_RE.search(blob):
        raise ValueError("PII détectée après nettoyage, enregistrement refusé")
    return out


def load_events(path=EVENTS):
    if not Path(path).exists():
        return []
    return [json.loads(l) for l in Path(path).read_text(encoding="utf-8").splitlines() if l.strip()]


def record_event(kind, payload, *, consent_share=False, user_id=None,
                 secrets=(), events_path=EVENTS, rules_path=RULES,
                 relearn=True):
    """Journalise un retour/QC/performance anonymisé, puis ré-apprend.
    Privé par défaut : `consent_share=True` est le seul moyen de rendre
    l'événement exportable/partageable (et il reste anonymisé)."""
    clean = _sanitize(kind, dict(payload), secrets)
    event = {
        "id": "learn-" + hashlib.sha256(
            (now() + json.dumps(clean, sort_keys=True, ensure_ascii=False)).encode()
        ).hexdigest()[:12],
        "at": now(), "kind": kind,
        "contributor": pseudonym(user_id) if user_id else "u-local",
        "shareable": bool(consent_share), "revoked_at": None,
        "payload": clean,
    }
    p = Path(events_path)
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("a", encoding="utf-8") as f:
        f.write(json.dumps(event, ensure_ascii=False) + "\n")
    rules = learn(events_path=events_path, rules_path=rules_path) if relearn else []
    return {"event": event, "learned_rules": len(rules)}


def record_qc(errors, *, format="9:16", lang="fr", theme=None,
              consent_share=False, user_id=None, **kw):
    """Journalise un résultat QC ; les codes de défaut sont déduits des
    erreurs (une ligne par défaut distinct, sévérité medium : le QC
    bloque déjà, l'apprentissage renforce après répétition)."""
    if not errors:
        return record_event("qc", {"passed": True, "errors": [], "source": "qc",
                                   "format": format, "lang": lang, "theme": theme},
                            consent_share=consent_share, user_id=user_id, **kw)
    codes = {}
    severities = {}
    import unicodedata
    for e in errors:
        low0 = "".join(c for c in unicodedata.normalize("NFKD", e.lower())
                       if not unicodedata.combining(c))
        m = __import__("re").match(r"(?:appris\[[^]]+\]\s*:\s*)?style "
                                   r"([a-z0-9-]+)[: ]", low0)
        if m:
            sid = m.group(1).replace("-", "_")
            if any(k in low0 for k in ("gore", "securite mesuree", "arme")):
                suffix, sev = "gore", "high"
            elif any(k in low0 for k in ("promesse", "sensationnel",
                                         "gambling", "triche")):
                suffix, sev = "claims", "high"
            elif any(k in low0 for k in ("source", "rumeur", "chiffres")):
                suffix, sev = "source", "high"
            elif any(k in low0 for k in ("bien etre", "maltraitance",
                                         "habitat")):
                suffix, sev = "welfare", "high"
            elif any(k in low0 for k in ("13+", "enfant", "mineur",
                                         "explicite")):
                suffix, sev = "minor", "high"
            elif any(k in low0 for k in ("langue", "humour", "insulte")):
                suffix, sev = "language", "high"
            elif "synchronisation pro" in low0:
                suffix, sev = "sync", "high"
            elif "cliffhanger" in low0:
                suffix, sev = "cliffhanger", "medium"
            elif any(k in low0 for k in ("originalite", "ia declaree")):
                suffix, sev = "originality", "high"
            elif "securite" in low0:
                suffix, sev = "safety", "high"
            else:
                suffix, sev = "structure", "medium"
            code = f"style_{sid}_{suffix}"
            codes[code] = {}
            if sev == "high" or code not in severities:
                severities[code] = sev
            continue
        low = "".join(c for c in unicodedata.normalize("NFKD", e.lower())
                      if not unicodedata.combining(c))
        if "couches simultanees" in low or "mot-a-mot" in low:
            codes["text_overlap"] = {}
        elif "hors sujet" in low:
            codes["visual_off_subject"] = {}
        elif "nature generique" in low:
            codes["generic_nature"] = {}
        elif "prix" in low:
            codes["price_ambiguous"] = {}
        elif "zone sure" in low:
            codes["safe_zone"] = {}
        elif low.startswith("fin:"):
            codes["end_unclear"] = {}
        elif "gemini-realisme" in low or "gemini realisme" in low:
            codes["gemini_realism_missing"] = {}
            severities["gemini_realism_missing"] = "critical"
        elif "qc video pro" in low and "realisme" in low:
            codes["video_realism_general"] = {}
            severities["video_realism_general"] = "high"
        elif "qc video pro" in low:
            codes["video_measured_qc"] = {}
            severities["video_measured_qc"] = "high"
        elif low.startswith("audio:"):
            codes["audio_misaligned"] = {}
    results = []
    for code, extra in (codes or {"qc_other": {}}).items():
        results.append(record_event(
            "qc", {"passed": False, "defect_code": code,
                   "severity": severities.get(code, "medium"),
                   "errors": list(errors), "source": "qc", "format": format,
                   "lang": lang, "theme": theme, **extra},
            consent_share=consent_share, user_id=user_id, **kw))
    return results


def _threshold(event):
    if event["kind"] == "performance":
        return 3
    return 1 if event["payload"].get("severity", "medium") in ("critical", "high") else 2


def learn(events_path=EVENTS, rules_path=RULES):
    """Dérive les règles bloquantes du journal et les persiste."""
    groups = {}
    for ev in load_events(events_path):
        if ev.get("revoked_at"):
            continue
        try:
            rule = rule_for_event(ev)
        except ValueError:
            continue  # règle invalide dans le journal : jamais promue
        if not rule:
            continue
        key = json.dumps(rule, sort_keys=True, ensure_ascii=False)
        g = groups.setdefault(key, {"rule": rule, "events": []})
        g["events"].append(ev)
    rules = []
    for g in groups.values():
        need = min(_threshold(e) for e in g["events"])
        if len(g["events"]) < need:
            continue
        defect = g["events"][0]["payload"].get("defect_code") or g["rule"]["check"]
        rules.append({
            "id": "learned-" + hashlib.sha256(
                json.dumps(g["rule"], sort_keys=True).encode()).hexdigest()[:10],
            "defect_code": defect, **g["rule"], "blocking": True,
            "evidence_count": len(g["events"]),
            "sources": sorted({e["payload"].get("source", e["kind"]) for e in g["events"]}),
            "kinds": sorted({e["kind"] for e in g["events"]}),
            "first_seen": min(e["at"] for e in g["events"]),
            "last_seen": max(e["at"] for e in g["events"]),
        })
    rules.sort(key=lambda r: r["id"])
    _atomic(Path(rules_path), json.dumps(
        {"schema": "shadowx-learned-rules-1", "updated_at": now(), "rules": rules},
        ensure_ascii=False, indent=2))
    return rules


def load_rules(rules_path=RULES):
    p = Path(rules_path)
    if not p.exists():
        return []
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except (ValueError, OSError) as e:
        raise ValueError(
            f"règles apprises illisibles/corrompues {p}: {e} "
            f"(fail-open fermé, équipe QC)") from e
    if not isinstance(data, dict) or not isinstance(data.get("rules"), list):
        raise ValueError(f"règles apprises format invalide {p} "
                         f"(fail-open fermé)")
    return data["rules"]


def check_plan_learned(plan, rules=None, rules_path=RULES):
    """Applique les règles apprises à un plan QC. [] = OK, sinon erreurs
    bloquantes préfixées `appris:` (défaut déjà vu, ne pas reproduire)."""
    if rules is None:
        rules = load_rules(rules_path)
    scenes = plan.get("scenes") or []
    subject = {t.lower() for t in plan.get("subject_tags", [])}
    errs = []
    for r in rules:
        if not r.get("blocking", True):
            continue
        check, prm = r["check"], r.get("params", {})
        tag = f"appris[{r['id']} {r.get('defect_code', check)}]"
        if check == "max_text_layers":
            events = [{"start": s["start"], "dur": s["dur"],
                       "layer": s.get("layer", "caption"), "text": s.get("text", "")}
                      for s in scenes] + plan.get("extra_text_events", [])
            if int(prm.get("max", 1)) <= 1:
                errs += [f"{tag}: {e}" for e in qc_text_layers(events)]
            else:
                ev = [e for e in events if e.get("text")]
                for e in ev:
                    n = sum(1 for o in ev if o["start"] < e["start"] + e["dur"]
                            and e["start"] < o["start"] + o["dur"])
                    if n > prm["max"]:
                        errs.append(f"{tag}: {n} couches de texte > {prm['max']}")
                        break
        elif check == "forbidden_visual_tag":
            want = {t.lower() for t in prm.get("subject_any", [])}
            if want and not (want & subject):
                continue
            for i, s in enumerate(scenes):
                if prm["tag"] in {t.lower() for t in s.get("visual_tags", [])}:
                    errs.append(f"{tag}: scène {i} visuel interdit {prm['tag']!r} "
                                f"(défaut déjà appris)")
        elif check == "generic_nature_alone_forbidden":
            for i, s in enumerate(scenes):
                tags = {t.lower() for t in s.get("visual_tags", [])}
                if tags and tags <= GENERIC_NATURE:
                    errs.append(f"{tag}: scène {i} nature générique seule {sorted(tags)}")
        elif check == "price_requires_product_tag":
            for i, s in enumerate(scenes):
                tags = {t.lower() for t in s.get("visual_tags", [])}
                if (PRICE_RE.search(s.get("text", "") or "") or
                        PRICE_RE.search(s.get("voice", "") or "")) and \
                        not (tags & PRODUCT_TAGS):
                    errs.append(f"{tag}: scène {i} prix sans plan produit/menu")
        elif check == "max_caption_chars":
            for i, s in enumerate(scenes):
                txt = s.get("text") or s.get("caption_fr") or ""
                if len(txt) > prm["max"]:
                    errs.append(f"{tag}: scène {i} texte {len(txt)} car. > {prm['max']}")
        elif check == "max_scene_dur":
            for i, s in enumerate(scenes):
                if s["dur"] > prm["max"]:
                    errs.append(f"{tag}: scène {i} {s['dur']}s > {prm['max']}s (rétention apprise)")
        elif check == "min_end_scene_dur":
            if scenes and scenes[-1]["dur"] < prm["min"]:
                errs.append(f"{tag}: dernière scène {scenes[-1]['dur']}s < {prm['min']}s")
        elif check == "safe_bottom_margin_v_min":
            for st in plan.get("styles", []):
                if st.get("alignment", 2) in (1, 2, 3) and \
                        st.get("margin_v", 0) < prm["min"]:
                    errs.append(f"{tag}: texte bas margin_v {st.get('margin_v')} < {prm['min']}")
        elif check == "audio_av_gap_max":
            ad, vd = plan.get("audio_dur"), plan.get("video_dur")
            if ad is not None and vd is not None and abs(ad - vd) > prm["max"]:
                errs.append(f"{tag}: écart audio/vidéo {abs(ad - vd):.2f}s > {prm['max']}s")
        elif check == "forbidden_text_pattern":
            for i, s in enumerate(scenes):
                if prm["pattern"] in (s.get("text", "") + " " + s.get("voice", "")).lower():
                    errs.append(f"{tag}: scène {i} motif interdit {prm['pattern']!r}")
        elif check in ("product_photo_required", "commerce_specs_required",
                       "commerce_cta_qr_required", "commerce_info_required",
                       "brand_logo_charte_required", "max_animation_zoom_pct",
                       "no_black_text_blocks", "end_complete_min_dur"):
            if not plan.get("commerce") and plan.get("vertical") != "boutique_ecommerce":
                continue
            from shadowx_qc import qc_commerce
            keys = {"product_photo_required": ("slot photo", "vues multiples",
                                              "scène vues"),
                    "commerce_specs_required": ("fiche",),
                    "commerce_cta_qr_required": ("URL concrète", "QR absent",
                                                 "CTA vague", "URL absente"),
                    "commerce_info_required": ("info livraison", "info paiement",
                                               "info retours", "info contact",
                                               "scène infos"),
                    "brand_logo_charte_required": ("logo absent", "charte couleurs"),
                    "max_animation_zoom_pct": ("animation excessive", "transitions",
                                               "texte animé"),
                    "no_black_text_blocks": ("blocs noirs", "BorderStyle"),
                    "end_complete_min_dur": ("fin ", "prix absent de la fin")}[check]
            errs += [f"{tag}: {e}" for e in qc_commerce(plan)
                     if any(k in e for k in keys)]
        elif check in ("hook_complete_1s", "lively_transitions",
                       "large_simple_text", "price_not_repeated",
                       "cta_scan_alternative", "readable_url",
                       "prudent_material"):
            if plan.get("niveau") != "pro-v4":
                continue
            from shadowx_qc import qc_commerce_v4
            keys = {"hook_complete_1s": ("v4 accroche",),
                    "lively_transitions": ("v4 statique/transition vide",),
                    "large_simple_text": ("v4 texte petit/complexe",),
                    "price_not_repeated": ("v4 prix répété",),
                    "cta_scan_alternative": ("v4 CTA sans alternative scan",),
                    "readable_url": ("v4 URL illisible",),
                    "prudent_material": ("v4 matière non vérifiée",)}[check]
            errs += [f"{tag}: {e}" for e in qc_commerce_v4(plan)
                     if any(k in e for k in keys)]
        elif check in ("min_motion_ratio", "hook_price_first_3s",
                       "visual_layout_diversity_min",
                       "typo_hierarchy_min_ratio", "qc_visuel_score_min"):
            # Niveau pro anti-« basique ». Le score QC visuel, quand il
            # est attaché au plan (après rendu), bloque tout plan ; les
            # autres checks visent les plans commerce (défaut = pro,
            # sauf dette explicite niveau="legacy-v2").
            if check == "qc_visuel_score_min":
                score = (plan.get("qc_visuel") or {}).get("score")
                if score is not None and score < prm.get("min", 70):
                    errs.append(f"{tag}: score QC visuel {score}/100 < "
                                f"{prm.get('min', 70)} (niveau basique, "
                                f"livraison bloquée)")
                continue
            if not plan.get("commerce") and \
                    plan.get("vertical") != "boutique_ecommerce":
                continue
            if plan.get("niveau") == "legacy-v2":
                continue
            if check == "min_motion_ratio":
                anim = (plan.get("commerce") or {}).get("animation") or {}
                eligible = [s for s in scenes if s.get("role") != "fin"] \
                    or scenes
                def _moving(s):
                    mo = s.get("motion") or {}
                    zoom = mo.get("zoom_pct", anim.get("zoom_pct", 0)) or 0
                    pan = mo.get("pan_pct", 0) or 0
                    inten = mo.get("intensity", 0) or 0
                    return zoom >= 1.2 or pan >= 1.2 or inten >= 0.15
                ratio = (sum(_moving(s) for s in eligible) / len(eligible)
                         if eligible else 0.0)
                if ratio < prm.get("min", 0.5):
                    errs.append(
                        f"{tag}: mouvement insuffisant {ratio:.0%} des "
                        f"scènes (hors fin) bougent, min "
                        f"{prm.get('min', 0.5):.0%} entre 1,2 % et 3 % "
                        f"— diaporama statique « basique »")
            elif check == "hook_price_first_3s":
                early = [s for s in scenes if s.get("start", 0) < 3.0]
                if not any(PRICE_RE.search((s.get("text", "") or "") + " "
                                           + (s.get("voice", "") or ""))
                           for s in early):
                    errs.append(f"{tag}: hook sans prix produit dans les "
                                f"3 premières secondes")
            elif check == "visual_layout_diversity_min":
                layouts = [s.get("layout") or "non-declare" for s in scenes]
                ratio = len(set(layouts)) / len(layouts) if layouts else 0.0
                if ratio < prm.get("min", 0.5):
                    errs.append(
                        f"{tag}: gabarits répétés, diversité layouts "
                        f"{ratio:.0%} < {prm.get('min', 0.5):.0%} "
                        f"({sorted(set(layouts))})")
            elif check == "typo_hierarchy_min_ratio":
                sizes = [st["size"] for st in plan.get("styles", [])
                         if st.get("size")]
                ratio = max(sizes) / min(sizes) if len(sizes) >= 2 else 1.0
                if ratio < prm.get("min", 1.3):
                    errs.append(
                        f"{tag}: hiérarchie typo plate, ratio tailles "
                        f"{ratio:.2f} < {prm.get('min', 1.3)} "
                        f"(hook/prix doivent dominer)")
        elif check in ("cartoon_halo_soft", "cartoon_layout_diversity",
                       "cartoon_caption_light", "cartoon_lively_pose",
                       "cartoon_continuity", "cartoon_mouth_word_sync",
                       "cartoon_declared_required"):
            from shadowx_qc import qc_cartoon, is_cartoon_plan
            if not is_cartoon_plan(plan):
                continue
            keys = {"cartoon_halo_soft": ("cartoon halo",),
                    "cartoon_layout_diversity": ("cartoon gabarit",),
                    "cartoon_caption_light": ("cartoon caption",),
                    "cartoon_lively_pose": ("cartoon pose",),
                    "cartoon_continuity": ("cartoon continuité",),
                    "cartoon_mouth_word_sync": ("cartoon bouche",),
                    "cartoon_declared_required": ("cartoon non déclaré",)}[check]
            errs += [f"{tag}: {e}" for e in qc_cartoon(plan)
                     if any(k in e for k in keys)]
        elif check in ("style_clip_musical", "style_pub_produit",
                       "style_histoire_courte", "style_humour_manga",
                       "style_tutoriel", "style_vlog",
                       "style_sketch_darija", "style_melodrame_3d",
                       "style_action", "style_horreur", "style_romance",
                       "style_sport", "style_voyage", "style_cuisine",
                       "style_education", "style_news", "style_gaming",
                       "style_animaux", "style_motivation", "style_ninja",
                       "style_animation_ninja", "style_qardouch"):
            from shadowx_qc import qc_style, detect_style
            want = check[len("style_"):].replace("_", "-")
            if detect_style(plan) != want:
                continue
            errs += [f"{tag}: {e}" for e in qc_style(plan)
                     if e.startswith(f"style {want}")]
        elif check == "action_pro_sync":
            from shadowx_qc import qc_style, detect_style
            if detect_style(plan) != "action":
                continue
            errs += [f"{tag}: {e}" for e in qc_style(plan)
                     if "synchronisation pro" in e]
        elif check == "action_realism":
            from shadowx_qc import qc_style, detect_style
            if detect_style(plan) != "action":
                continue
            errs += [f"{tag}: {e}" for e in qc_style(plan)
                     if "réalisme pro" in e]
        elif check in ("video_pro_measured", "video_realism_general"):
            from shadowx_qc import qc_video_pro
            errs += [f"{tag}: {e}" for e in qc_video_pro(plan)]
        elif check == "gemini_realism_pipeline":
            # Déclenché dès qu'un plan vise le photoréalisme humain :
            # spec Gemini-réalisme compilée GO obligatoire avant
            # génération (renommer le style ne contourne pas).
            if plan.get("realism_required") or plan.get("gemini_spec"):
                from shadowx_gemini_realism import qc_prompt
                result = qc_prompt(plan.get("gemini_spec") or {})
                if result["verdict"] != "GO":
                    errs.append(
                        f"{tag}: gemini-réalisme pipeline NO-GO "
                        f"({result['counts']['critical']} critique(s), "
                        f"{result['counts']['major']} majeur(s)) : "
                        + "; ".join(d["message"]
                                    for d in result["defects"]))
        elif check == "pipeline_style_indexed":
            if plan.get("realism_required") or plan.get("gemini_spec") \
                    or plan.get("pipeline_required"):
                from shadowx_pipeline import STYLE_ALIASES, STYLE_DEFAULTS
                from shadowx_gemini_realism import STYLE_BEATS
                sid = ((plan.get("gemini_spec") or {}).get("style")
                       or plan.get("style") or "")
                sid = str(sid).lower().replace("_", "-")
                if sid not in STYLE_ALIASES or sid not in STYLE_DEFAULTS \
                        or sid not in STYLE_BEATS:
                    errs.append(
                        f"{tag}: style {sid or '?'} non indexé pipeline "
                        f"(alias/défauts/beats requis, sinon demande "
                        f"introuvable type tkchab merghibi)")
        elif check == "automation_durable":
            if plan.get("pipeline_required") or plan.get("realism_required"):
                from shadowx_automation import INBOX, OUTBOX
                if not INBOX.exists() or not OUTBOX.exists():
                    errs.append(
                        f"{tag}: automatisation pipeline absente "
                        f"(inbox/outbox requis, run-once idempotent)")
        elif check == "generation_quality_loop":
            if plan.get("realism_required") or plan.get("pipeline_required"):
                try:
                    from shadowx_generate import providers
                    if not any(x["available"] for x in providers()):
                        errs.append(
                            f"{tag}: aucun fournisseur génération "
                            f"réaliste disponible (boucle qualité "
                            f"automatique requise, aucun achat)")
                except Exception:
                    errs.append(
                        f"{tag}: module génération automatique "
                        f"absent (shadowx_generate requis)")
        elif check == "character_cache_modifiable":
            chars = plan.get("characters") or plan.get("cast")
            if chars:
                from shadowx_characters import qc_cast
                profiles = [c for c in chars if isinstance(c, dict)
                            and "cache_style" in c]
                if profiles:
                    qc = qc_cast(profiles)
                    if qc["verdict"] != "GO":
                        errs.append(
                            f"{tag}: cast personnages cache NO-GO "
                            f"({qc['critical']} critique(s), "
                            f"{qc['major']} majeur(s)) : "
                            + "; ".join(d["message"]
                                        for d in qc["defects"]))
                names = {str(c.get("name", "")).lower()
                         for c in chars if isinstance(c, dict)}
                for sc in scenes:
                    cap = str(sc.get("text", "")).lower()
                    for absent in ("hajja fatima", "yassine"):
                        if absent in cap and absent not in names:
                            errs.append(
                                f"{tag}: caption nomme {absent} absent "
                                "du cast/image cache (identite fausse)")
        elif check == "subtitle_arabic_terms":
            # Règle permanente Nabil : تكشيطة / المدمة en arabe exact
            # dans le sous-titre, aligné sur ce qui est dit.
            banned = {"tkchab": "التكشيطة", "t9chab": "التكشيطة",
                      "lmdamma": "المدمة", "mdamma": "المدمة"}
            texts = [(i, str(s.get("text") or s.get("caption") or ""),
                      str(s.get("voice") or ""))
                     for i, s in enumerate(scenes)]
            texts += [(i, str(c), "") for i, c in
                      enumerate(plan.get("captions") or [])]
            for i, cap, voice in texts:
                for wrong, correct in banned.items():
                    if re.search(rf"\b{wrong}\b", cap.lower()):
                        errs.append(
                            f"{tag}: scène {i} sous-titre {wrong!r} "
                            f"interdit, écrire {correct!r} en arabe")
                for term in ("تكشيطة", "المدمة"):
                    if term in voice and cap and term not in cap:
                        errs.append(
                            f"{tag}: scène {i} voix dit {term!r} mais "
                            f"sous-titre ne l'écrit pas (désaligné)")
        elif check == "reverse_anti_copy":
            ph = plan.get("phash_hamming_min")
            if plan.get("label") in ("decryptage", "décryptage", "decryption"):
                errs.append(f"{tag}: analyse inverse appelée décryptage "
                            "interdit (latent/seed irrécupérables)")
            if ph is not None and ph <= 10:
                errs.append(f"{tag}: pHash anti-copie {ph} <= 10, "
                            "pixels source copiés interdits")
        elif check == "reasoning_coherence":
            inc = plan.get("incoherences") or []
            blocking = [i for i in inc if isinstance(i, dict)
                        and i.get("severity") == "blocking"]
            if blocking:
                errs.append(f"{tag}: incohérences raisonnement bloquantes: "
                            + "; ".join(str(i.get("code")) for i in blocking))
            cast = {str(c).lower() for c in plan.get("cast_names") or []}
            replaced = str(plan.get("replaced_person") or "").lower()
            if replaced and replaced in cast:
                errs.append(f"{tag}: personne remplacée {replaced!r} "
                            "toujours présente dans le cast")
        elif check == "db_trace_required":
            if plan.get("from_database") and not plan.get("db_trace_id"):
                errs.append(f"{tag}: génération depuis base sans "
                            "db_trace_id (historique obligatoire)")
        elif check in ("variant_lipsync_measured", "variant_novelty_min",
                       "variant_framing_diversity"):
            from shadowx_variant_qc import evaluate_variant, is_cache_variant
            if is_cache_variant(plan):
                errs += [f"{tag}: {d['message']}"
                         for d in evaluate_variant(plan)["defects"]
                         if d["check"] == check]
        elif check in ("claude_level_label", "claude_lipsync_measured",
                       "claude_identity_threshold", "joke_dedup"):
            from shadowx_claude_levels import evaluate as _eval_levels
            # Ne s'applique qu'aux plans déclarant un niveau/dialogue neuf/
            # génération ; les plans historiques sans ces faits passent.
            if any(k in plan for k in ("claimed_level", "level",
                                       "dialogue_source", "new_joke",
                                       "generative_model", "new_face",
                                       "manifest")):
                errs += [f"{tag}: {d['message']}"
                         for d in _eval_levels(plan)["defects"]
                         if d["check"] == check]
        elif check in ("gemini_voice_bank_reuse",
                       "defect_solutions_gate"):
            # Porte solutions défauts récents : ne vise que les plans
            # sketch déclarant répliques/dialogue/livraison ; les
            # plans historiques scènes passent sans ces faits.
            if any(k in plan for k in ("repliques", "replicas",
                                       "dialogue", "joke_lines",
                                       "dialogue_source",
                                       "final_delivery")):
                from shadowx_defect_solutions import (
                    evaluate as _eval_solutions)
                for d in _eval_solutions(plan)["defects"]:
                    if check == "gemini_voice_bank_reuse" and not (
                            d["check"] == "voix" or d["code"]
                            == "voix_bouche_etrangere"):
                        continue
                    errs.append(f"{tag}: [{d['check']}] "
                                f"{d['message']} -> {d['solution']}")
        elif check in ("regen_not_montage", "regen_logic"):
            from shadowx_regen import classify
            c = classify(plan)
            errs.extend(f"{tag}: {e}" for e in c["errors"])
        elif check == "end_triple_info_forbidden":
            if scenes:
                end = (scenes[-1].get("text", "") + " " + scenes[-1].get("voice", ""))
                if PRICE_RE.search(end) and re.search(r"\d+\s*h\b", end, re.I):
                    errs.append(f"{tag}: fin prix + horaire interdite")
    return errs


def assert_learned(plan, rules=None, rules_path=RULES):
    errs = check_plan_learned(plan, rules=rules, rules_path=rules_path)
    assert not errs, "Auto-learn ShadowX bloquant:\n- " + "\n- ".join(errs)
    return True


def revoke_share(event_id, user_id, events_path=EVENTS, rules_path=RULES):
    """Révoque le consentement de partage d'un événement (contributeur
    seul) et ré-apprend sans lui."""
    events, found = load_events(events_path), False
    for ev in events:
        if ev["id"] == event_id:
            if ev["contributor"] != pseudonym(user_id):
                raise ValueError("seul le contributeur peut révoquer")
            ev["shareable"], ev["revoked_at"], found = False, now(), True
    if not found:
        raise ValueError(f"événement introuvable: {event_id}")
    _atomic(Path(events_path), "".join(
        json.dumps(e, ensure_ascii=False) + "\n" for e in events))
    learn(events_path=events_path, rules_path=rules_path)
    return {"revoked": event_id}


def forget_contributor(user_id, events_path=EVENTS, rules_path=RULES):
    """Efface tous les événements d'un contributeur et ré-apprend."""
    pseudo = pseudonym(user_id)
    events = [e for e in load_events(events_path) if e["contributor"] != pseudo]
    _atomic(Path(events_path), "".join(
        json.dumps(e, ensure_ascii=False) + "\n" for e in events))
    learn(events_path=events_path, rules_path=rules_path)
    return {"forgotten": pseudo, "remaining": len(events)}


def export_shareable(out_path, events_path=EVENTS):
    """Exporte UNIQUEMENT les événements consentis et non révoqués,
    revérifiés sans PII. Sans consentement, rien ne sort."""
    entries = []
    for ev in load_events(events_path):
        if not ev.get("shareable") or ev.get("revoked_at"):
            continue
        entry = {"id": ev["id"], "at": ev["at"], "kind": ev["kind"],
                 "contributor": ev["contributor"], "payload": ev["payload"]}
        if PII_RE.search(json.dumps(entry, ensure_ascii=False)):
            raise ValueError(f"PII dans l'événement {ev['id']}, export refusé")
        entries.append(entry)
    _atomic(Path(out_path), json.dumps(
        {"schema": "shadowx-learn-share-1", "exported_at": now(),
         "consent": "explicit-anonymized", "entries": entries},
        ensure_ascii=False, indent=2))
    return {"exported": len(entries), "out": str(out_path)}


def performance_stats(events_path=EVENTS):
    """Agrège les performances par format/thème/langue (moyennes, n).
    Recommandation non bloquante si rétention faible sur n>=3."""
    groups = {}
    for ev in load_events(events_path):
        if ev["kind"] != "performance" or ev.get("revoked_at"):
            continue
        p = ev["payload"]
        key = (p.get("format"), p.get("theme"), p.get("lang"))
        groups.setdefault(key, []).append(p)
    out = []
    for (fmt, theme, lang), rows in sorted(groups.items(), key=lambda x: str(x[0])):
        def avg(field):
            vals = [r[field] for r in rows if isinstance(r.get(field), (int, float))]
            return round(sum(vals) / len(vals), 4) if vals else None
        rec = None
        if len(rows) >= 3 and (avg("retention") or 1) < 0.40:
            rec = "rétention faible répétée : scènes plus courtes, hook plus tôt"
        out.append({"format": fmt, "theme": theme, "lang": lang, "n": len(rows),
                    "avg_views": avg("views"), "avg_ctr": avg("ctr"),
                    "avg_retention": avg("retention"), "recommendation": rec})
    return out


def stats(events_path=EVENTS, rules_path=RULES):
    events = load_events(events_path)
    return {"events": len(events),
            "by_kind": {k: sum(1 for e in events if e["kind"] == k) for k in sorted(KINDS)},
            "shareable_consented": sum(1 for e in events
                                       if e.get("shareable") and not e.get("revoked_at")),
            "learned_blocking_rules": len(load_rules(rules_path)),
            "performance": performance_stats(events_path)}


if __name__ == "__main__":
    import sys
    cmd = sys.argv[1] if len(sys.argv) > 1 else "stats"
    if cmd == "learn":
        print(json.dumps(learn(), ensure_ascii=False, indent=2))
    elif cmd == "export":
        print(json.dumps(export_shareable(sys.argv[2]), ensure_ascii=False))
    else:
        print(json.dumps(stats(), ensure_ascii=False, indent=2))
