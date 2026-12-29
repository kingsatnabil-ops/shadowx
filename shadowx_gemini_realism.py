#!/usr/bin/env python3
"""ShadowX — reproduction de la qualité « Gemini réaliste » (25 déc. 2026).

Constat Nabil : la vidéo Gemini compte pro (« Combat Urbain
Nocturne », 16:9, 10 s, héros masqué en tenue noire tactique dans
une ruelle mouillée la nuit, garde/esquive/blocage/contre-attaque,
appuis et transfert de poids crédibles, pluie et reflets néon,
caméra latérale stable, anatomie/continuité sans déformation) est
plus réaliste que les clips Flow/Veo Lite 9:16 jugés « bcp défaut ».

« Normalement on est capable de reproduire ça sur ShadowX » : ce
module encode ce qui faisait la qualité, en pipeline permanent :

1. PROMPTS — compilateur de recette `gemini-realism-v1` : identité
   et tenue verrouillées, chorégraphie datée seconde par seconde,
   physique (appuis, poids, contacts), caméra latérale stable,
   lumière/environnement, anatomie, négatifs anti-morphing, aucun
   texte incrusté. Master 16:9 (format natif du clip Gemini jugé
   réaliste), sujets dans la zone sûre centrale pour recadrage
   9:16 ShadowX ensuite — on ne force plus le générateur en 9:16
   étroit, qui cassait mains/continuité sur Veo Lite.
2. QC — supervision Claude (go/no-go 0 critique / 0 majeur) :
   QC prompt AVANT génération (bloquant), puis QC mesuré du clip
   (shadowx_qc_video) + bloc réalisme frame par frame. Un clip
   NO-GO n'entre jamais au cache servable : quarantaine.
3. CACHE — clé canonique SHA-256 (spec + recette + prompt) :
   hit = clip déjà validé GO, coût génération 0 ; miss = brief
   prêt à coller dans Gemini pro (solde existant, aucun achat),
   puis ingest seulement si GO. Chaque miss validé agrandit le
   cache, comme le reste de ShadowX.

Limite honnête : ShadowX ne génère pas le photoréalisme en local
(le rendu code est vectoriel). ShadowX reproduit la RECETTE, la
sélection et le cache ; la génération photoréaliste reste l'étape
Gemini pro / Flow sur solde existant (navigateur parent). Rien
publié, aucun achat.
"""
import hashlib
import json
import re
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).parent
RECIPE = "gemini-realism-v2-scene-prompt"
CACHE_INDEX = ROOT / "data" / "gemini-realism-cache.json"
CACHE_DIR = ROOT / "exports" / "gemini-realism-cache"
QUARANTINE_DIR = ROOT / "exports" / "gemini-realism-quarantaine"

# Ce qui faisait le réalisme du clip Gemini jugé par Nabil — chaque
# point devient une clause obligatoire du prompt compilé.
REALISM_CLAUSES = {
    "identity_lock": (
        "the exact same original adult hero in every frame: same "
        "face or mask, same hair, same body proportions, same "
        "outfit with identical colors and details, no costume "
        "change, no identity swap"),
    "anatomy": (
        "correct human anatomy throughout: five fingers per hand, "
        "natural wrists, elbows and knees, no extra or missing "
        "limbs, no merged bodies, faces stable with no morphing, "
        "no melting, no flicker"),
    "physics": (
        "credible biomechanics: grounded footwork, visible weight "
        "transfer, hips rotate before strikes, blocks make real "
        "contact, momentum and recoil, cloth and hair follow the "
        "movement with a slight delay"),
    "camera": (
        "one continuous shot, stable lateral tracking camera at "
        "waist height, smooth dolly movement, no shake, no whip "
        "pan, no sudden zoom, subjects stay fully in frame with "
        "headroom, centered in the middle vertical band so a 9:16 "
        "crop keeps both subjects"),
    "lighting": (
        "cinematic photorealistic lighting: motivated practical "
        "light sources, soft shadows, realistic skin texture with "
        "pores and sweat, wet surfaces with true reflections, "
        "shallow depth of field, subtle film grain, no plastic "
        "CGI look, no oversaturation"),
    "continuity": (
        "perfect temporal continuity: same location, same weather, "
        "same props in the same place, no object appears or "
        "disappears, action flows without jump cuts"),
    "no_text": (
        "absolutely no text, no logo, no watermark, no subtitles "
        "burned into the image; branding is added later in editing"),
}

NEGATIVE = (
    "cartoon, anime, CGI game render, plastic skin, morphing face, "
    "extra fingers, fused hands, extra limbs, floating feet, "
    "sliding feet, weightless movement, identity change, costume "
    "change, text, logo, watermark, subtitles, static pose, "
    "frozen ending, shaky camera, jump cut, gore, blood")

# Chorégraphies par style : beats datés (le clip Gemini réussissait
# parce que l'action était séquencée, pas « un combat épique » vague).
STYLE_BEATS = {
    "action": [
        (0, 2, "both fighters enter frame and take a guard stance, "
               "circling slowly, eyes locked"),
        (2, 4, "opponent attacks with a straight punch; hero dodges "
               "sideways with a clear weight shift"),
        (4, 6, "hero blocks the follow-up strike forearm to forearm, "
               "real contact, slight recoil for both"),
        (6, 8, "hero counter-attacks with a controlled kick to the "
               "torso; opponent stumbles back two steps"),
        (8, 10, "hero resets to guard, breathing hard, opponent "
                "recovers; end in motion, never a frozen pose")],
    "ninja": [
        (0, 2, "original ninja hero lands silently on a rooftop, "
               "cloak settling, scanning the alley below"),
        (2, 4, "he sprints along the roof edge, tiles and fabric "
               "reacting to each step"),
        (4, 6, "he leaps the gap, body fully extended mid-air, "
               "lands in a deep crouch absorbing the impact"),
        (6, 8, "a rival appears; two fast exchanges of blocks, "
               "hands and forearms making clean contact"),
        (8, 10, "both separate and hold a tense guard, wind moving "
                "their clothes; end in motion")],
    "sport": [
        (0, 2, "athlete warms up with light footwork, focused"),
        (2, 5, "full-speed effort with correct technique and "
               "grounded steps"),
        (5, 8, "peak moment in slight slow motion, effort visible "
               "on the face"),
        (8, 10, "athlete finishes, breathes, smiles at camera; "
                "end in motion")],
    "romance": [
        (0, 3, "two adults notice each other across a cafe terrace, "
               "natural eye contact"),
        (3, 6, "one walks over, small hesitant smile, hands "
               "nervously holding a cup"),
        (6, 8, "they talk, genuine laughter, relaxed body language"),
        (8, 10, "they walk away together side by side; end in "
                "motion")],
    "voyage": [
        (0, 3, "traveler walks into a historic street, looking up "
               "in wonder"),
        (3, 6, "slow lateral tracking past real architecture, "
               "locals living their day"),
        (6, 8, "traveler stops, touches an old stone wall, smiles"),
        (8, 10, "traveler walks on toward golden light; end in "
                "motion")],
    "cuisine": [
        (0, 3, "cook's hands wash and chop fresh ingredients on a "
               "wooden board, knife work clean and safe"),
        (3, 6, "ingredients hit a hot pan, steam rising, cook "
               "tosses the pan with control"),
        (6, 8, "plating with care, sauce drizzled in one motion"),
        (8, 10, "cook presents the dish to camera, steam curling; "
                "end in motion")],
    "vlog": [
        (0, 3, "creator walks toward camera talking naturally, "
               "street life behind"),
        (3, 6, "creator gestures at something interesting off "
               "camera, genuine reaction"),
        (6, 8, "close natural moment, laugh, hair moving in wind"),
        (8, 10, "creator waves and keeps walking; end in motion")],
    "pub-produit": [
        (0, 3, "hand picks up the unbranded product from a real "
               "table, natural grip"),
        (3, 6, "product used in a real gesture, materials and "
               "reflections behaving correctly"),
        (6, 8, "close-up on texture and detail, shallow depth"),
        (8, 10, "product set back down, hand leaves frame; end "
                "in motion")],
    "clip-musical": [
        (0, 3, "singer steps into a shaft of stage light, first "
               "note, breath visible"),
        (3, 6, "performance with natural gestures, band blurred "
               "behind"),
        (6, 8, "chorus peak, hair and clothes moving with energy"),
        (8, 10, "final note held, eyes closed, then a smile; end "
                "in motion")],
    "horreur": [
        (0, 3, "adult walks a dim corridor with a flashlight, "
               "beam sweeping realistically"),
        (3, 6, "a sound off camera; she freezes, breath held, "
               "flashlight trembling slightly"),
        (6, 8, "shadow passes far behind, nothing graphic, "
               "tension only"),
        (8, 10, "she backs toward a lit doorway, safe; end in "
                "motion, reassuring")],
    "motivation": [
        (0, 3, "person ties running shoes at dawn, determined"),
        (3, 6, "first hard steps uphill, effort and sweat real"),
        (6, 8, "rhythm found, breathing steady, sunrise light"),
        (8, 10, "reaches the top, looks at the view, keeps "
                "moving; end in motion")],
    "animaux": [
        (0, 3, "animal in its natural habitat, alert, ears "
               "moving"),
        (3, 6, "animal moves with correct gait and weight, fur "
               "reacting to wind"),
        (6, 8, "close moment: drinking, grooming or playing, "
               "natural behavior"),
        (8, 10, "animal looks toward camera then moves on; end "
                "in motion")],

    "histoire-courte": [
        (0, 3, "hero discovers a small mysterious object and reacts "
               "with genuine surprise"),
        (3, 6, "a clear obstacle blocks the hero; effort and "
               "frustration are readable"),
        (6, 8, "turning point: the hero finds a clever original "
               "solution"),
        (8, 10, "warm resolution, hero shares the discovery; end "
                "in motion")],
    "humour-manga": [
        (0, 3, "original manga hero in a calm everyday situation, "
               "expressive face"),
        (3, 6, "small problem escalates with comic timing and "
               "exaggerated but clean reactions"),
        (6, 8, "visual punchline lands, impact frame, no injury"),
        (8, 10, "hero reacts with a sheepish grin; end in motion")],
    "tutoriel": [
        (0, 3, "presenter shows the goal and the finished result "
               "first"),
        (3, 6, "hands perform step one and two slowly and clearly, "
               "safe gestures"),
        (6, 8, "final step close-up, detail fully readable"),
        (8, 10, "presenter shows the result again and nods; end "
                "in motion")],
    "sketch-darija": [
        (0, 3, "two original Moroccan adults in a warm living room "
               "start a funny everyday argument in Moroccan darija, "
               "natural expressions, clear lip movement"),
        (3, 6, "shot and reverse-shot dialogue escalates, gestures "
               "and comic timing, a lost remote control is searched "
               "everywhere"),
        (6, 8, "false lead: both freeze, then burst out laughing "
               "at the misunderstanding"),
        (8, 10, "punchline in darija, one holds up the remote "
                "found in the obvious place; end in motion, "
                "laughing")],
    "melodrame-3d": [
        (0, 3, "two original 3D animated fruit characters meet, "
               "tender eye contact, cinematic light"),
        (3, 6, "an obstacle separates them; one makes a small "
               "sacrifice, emotion readable"),
        (6, 8, "dramatic reversal, tears and hope in the same beat"),
        (8, 10, "cliffhanger: a door opens off screen, both turn; "
                "end in motion")],
    "education": [
        (0, 3, "teacher poses one clear question to camera with a "
               "real object in hand"),
        (3, 6, "simple visual demonstration, hands and object "
               "fully readable"),
        (6, 8, "the key idea lands with a genuine aha reaction"),
        (8, 10, "teacher recaps in one sentence and smiles; end "
                "in motion")],
    "news": [
        (0, 3, "reporter on location states the verified fact "
               "calmly, real environment behind"),
        (3, 6, "lateral tracking shows the place and people "
               "concerned, no staging"),
        (6, 8, "one short natural quote moment, respectful tone"),
        (8, 10, "reporter closes with what happens next; end in "
                "motion")],
    "gaming": [
        (0, 3, "original game hero spawns in a stylized arena, "
               "controller-level camera"),
        (3, 6, "fast clean gameplay movement, jumps and dodges "
               "readable, no gambling elements"),
        (6, 8, "skill move lands, satisfying visual feedback, "
               "no gore"),
        (8, 10, "hero celebrates briefly and keeps moving; end "
                "in motion")],
    "qardouch": [
        (0, 2, "قردوشة standing in black abaya with gold embroidery "
               "makes a concrete request in Moroccan darija to قردوش "
               "in a brown hoodie, Moroccan room with zellige, "
               "fixed camera, hook immediate"),
        (2, 5, "قردوش refuses playfully, then قردوشة sets an absurd "
               "condition, shot and reverse-shot, clear lip movement"),
        (5, 8, "قردوش adds a second absurd condition, expressions "
               "escalate, comic timing, identity and outfits stable"),
        (8, 10, "clean punchline from قردوشة that loops back to the "
                "request, final framing matches first frame, end in "
                "motion, laughing")],
    "animation-ninja": [
        (0, 2, "original anime ninja hero and rival face off in a "
               "bamboo forest at dusk, wind moving scarves and leaves"),
        (2, 4, "both dash toward each other with speed lines, "
               "cel-shaded motion, dust bursting under their steps"),
        (4, 6, "sakuga exchange: blocks and a glowing original "
               "crystal-energy strike, impact frames, no injury"),
        (6, 8, "close-up reaction shots, expressions readable, "
               "identity and outfit perfectly stable"),
        (8, 10, "both separate, breathing hard, respectful nod; "
                "end in motion, never a frozen pose")],
}
# Recette animation 2D (style animation-ninja, ordre Nabil 25 déc. :
# animation type shonen, personnages/techniques 100 % originaux).
ANIME_CLAUSES = {
    "identity_lock": (
        "the exact same original anime characters in every frame: "
        "same faces, same hairstyles, same outfits with identical "
        "colors, no identity swap, no costume change"),
    "cel_shading": (
        "true 2D cel-shaded anime animation: clean dark line art, "
        "flat color fills, one hard cel shadow tone, painted "
        "background, no 3D render look"),
    "sakuga": (
        "sakuga action animation: speed lines, impact frames, "
        "smear frames on fast strikes, dynamic poses with clear "
        "silhouettes, readable choreography"),
    "anatomy": (
        "correct stylized anatomy: five fingers per hand, no extra "
        "or missing limbs, faces stable with no morphing, no "
        "melting, no flicker"),
    "camera": (
        "stable lateral tracking camera, smooth pans following the "
        "action, no shake, subjects fully in frame with headroom, "
        "centered in the middle vertical band so a 9:16 crop "
        "keeps both subjects"),
    "continuity": (
        "perfect temporal continuity: same location, same light, "
        "same props, no object appears or disappears"),
    "no_text": (
        "absolutely no text, no logo, no watermark, no subtitles "
        "burned into the image; branding is added later in editing"),
    "originality": (
        "fully original characters, outfits, emblems and "
        "techniques invented for this clip; do not copy any "
        "existing anime series, character or universe"),
}
# Styles animation (pas photoréaliste humain) : même exigence
# identité/continuité/0 morphing, preuve QC animation.
ANIMATION_STYLES = {"animation-ninja", "humour-manga",
                    "melodrame-3d", "gaming"}
ANIMATION_CLAUSES = {
    "identity_lock": ANIME_CLAUSES["identity_lock"],
    "animation_quality": (
        "high-quality original animation with clean shapes, "
        "consistent rendering style from first to last frame, "
        "painted or stylized background, no photorealistic humans"),
    "anatomy": ANIME_CLAUSES["anatomy"],
    "camera": ANIME_CLAUSES["camera"],
    "continuity": ANIME_CLAUSES["continuity"],
    "no_text": ANIME_CLAUSES["no_text"],
    "originality": ANIME_CLAUSES["originality"],
}
ANIME_NEGATIVE = (
    "photorealistic, live action, 3D CGI render, plastic skin, "
    "morphing face, extra fingers, fused hands, extra limbs, "
    "identity change, costume change, text, logo, watermark, "
    "subtitles, static pose, frozen ending, shaky camera, "
    "gore, blood, copied character, existing anime series")
DEFAULT_BEATS = [
    (0, 3, "subject enters the scene naturally and begins the "
           "action"),
    (3, 6, "main action unfolds with credible movement and "
           "contact"),
    (6, 8, "peak moment, expression and physics fully readable"),
    (8, 10, "action resolves and continues; end in motion, never "
            "a frozen pose")]

REQUIRED_SPEC = ("style", "subject", "environment")


def _norm_text(s):
    return re.sub(r"\s+", " ", str(s or "")).strip().lower()


def effective_custom_prompt(spec):
    """custom_prompt, alias spec.prompt ; conflit = ValueError.

    Sans cet alias, un agent qui met son prompt exact dans
    spec.prompt le perdait silencieusement."""
    spec = spec or {}
    values = {str(spec.get(k) or "").strip()
              for k in ("custom_prompt", "prompt")}
    values.discard("")
    if len(values) > 1:
        raise ValueError("prompt et custom_prompt différents : "
                         "en envoyer un seul")
    return values.pop() if values else ""


_NEGATION = re.compile(
    r"(?:\bno\b|\bnot\b|\bwithout\b|\bnever\b|\bnon\b|"
    r"\baucun(?:e)?\b|\bsans\b|\bpas de\b|\bne pas\b|"
    r"\binterdit\b|\bforbidden\b|بدون|لا يوجد)")


def _mentions(text, terms):
    """(positif, négé) pour des termes, négation locale détectée.

    « no subtitles » / « sans sous-titres » / « aucun combat » ne
    doivent jamais activer la clause correspondante : c'était le
    défaut du prompt scène (recherche par sous-chaîne aveugle)."""
    low = str(text or "").lower()
    positive = negated = False
    for term in terms:
        for m in re.finditer(re.escape(term.lower()), low):
            before = low[max(0, m.start() - 28):m.start()]
            # Négation seulement si elle est proche et dans la même
            # proposition (pas de virgule/point entre les deux).
            tail = re.split(r"[.;,\n]", before)[-1]
            if _NEGATION.search(tail):
                negated = True
            else:
                positive = True
    return positive, negated


def _requested(text, terms):
    positive, _negated = _mentions(text, terms)
    return positive


_SUBTITLE_TERMS = ("sous-titre", "subtitle", "الترجمة", "ترجمة")
_COMBAT_TERMS = ("combat", "fight", "fighting", "bataille",
                 "coup de poing", "punch", "kick", "strike",
                 "arts martiaux", "martial")
_CUT_TERMS = ("jump cut", "champ-contrechamp", "shot reverse",
              "shot/reverse", "montage cut", "hard cut",
              "plusieurs plans", "multiple shots")
_DIALOGUE_TERMS = ("dialogue", "réplique", "replique", "dit :",
                   "dit:", "says:", "speaks", "parle en",
                   "voix de", "«", "“")
_NONHUMAN_TERMS = ("قردوش", "singe", "monkey", "animal", "chat",
                   "chien", "dog", "cat", "cheval", "horse")


def lint_scene_prompt(spec, compiled):
    """Lint bloquant du prompt scène compilé (hors verbatim).

    Attrape les contradictions injectées par le gabarit : clause
    générique contre scénario exact, sous-titres inversés, durée/
    format du custom différents de la spec, plan unique imposé
    alors que des coupes sont demandées."""
    defects = []

    def add(code, msg):
        defects.append({"severity": "critical", "code": code,
                        "message": msg})

    if not compiled:
        return defects
    custom = effective_custom_prompt(spec or {})
    prompt = compiled.get("prompt", "")
    if custom and custom not in prompt:
        add("verbatim_altere",
            "custom_prompt absent ou modifié dans le prompt compilé")
    outside = prompt.replace(custom, " ") if custom else prompt
    low = outside.lower()
    if custom:
        combat = _requested(custom, _COMBAT_TERMS)
        banned = ["keeps both subjects",
                  "exact same original adult hero",
                  "correct human anatomy",
                  "stable lateral tracking",
                  "realistic skin texture", "pores and sweat"]
        if not combat:
            banned += ["hips rotate before strikes",
                       "blocks make real contact",
                       "smear frames on fast strikes"]
        for bad in banned:
            if bad in low:
                add("clause_generique_contradictoire",
                    f"clause générique interdite en custom: {bad}")
        subs = _requested(custom, _SUBTITLE_TERMS)
        if subs and ("no subtitles burned" in low or
                     "subtitles" in compiled.get("negative", "")):
            add("sous_titres_contradictoires",
                "sous-titres demandés mais interdits par le gabarit")
        if not subs and "subtitles explicitly requested" in low:
            add("sous_titres_inventes",
                "sous-titres autorisés alors que non demandés/refusés")
        if _requested(custom, _CUT_TERMS) and \
                "one continuous shot" in low:
            add("plan_unique_contradictoire",
                "plan unique imposé alors que des coupes sont "
                "demandées")
        for m in re.finditer(
                r"(?:durée|duree|duration)\s*(?:de|of|:)?\s*"
                r"(\d+(?:[.,]\d+)?)\s*(?:s|sec|secondes|seconds)\b"
                r"|(\d+(?:[.,]\d+)?)[ -](?:secondes|seconds|sec)\b",
                custom.lower()):
            asked = float((m.group(1) or m.group(2))
                          .replace(",", "."))
            if abs(asked - compiled["duration_s"]) > 0.01:
                add("duree_contradictoire",
                    f"custom demande {asked:g}s, spec "
                    f"{compiled['duration_s']}s")
        for aspect in ("16:9", "9:16", "1:1", "4:3", "21:9"):
            if aspect in custom and aspect != compiled["aspect"]:
                add("format_contradictoire",
                    f"custom demande {aspect}, spec "
                    f"{compiled['aspect']}")
    return defects


def compile_prompt(spec):
    """spec {style, subject, environment, outfit?, opponent?,
    duration_s?=10, aspect?='16:9'} -> prompt Gemini prêt à coller.

    Refuse (ValueError) une spec incomplète : un prompt vague =
    défauts, c'est la leçon des clips Veo rejetés."""
    spec = dict(spec or {})
    missing = [f for f in REQUIRED_SPEC if not _norm_text(spec.get(f))]
    if missing:
        raise ValueError(f"spec incomplète, champs requis: {missing}")
    style = _norm_text(spec["style"]).replace("_", "-")
    duration = int(spec.get("duration_s") or 10)
    aspect = spec.get("aspect") or "16:9"
    custom = effective_custom_prompt(spec)
    if custom:
        # custom_prompt = scénario de l'appelant, mot pour mot.
        # Les beats par défaut du style (télécommande perdue,
        # demande/condition قردوش…) contredisaient la blague
        # personnalisée : supprimés du brief, jamais mélangés.
        timeline = (
            "follow the custom prompt exactly, beat by beat, "
            "in its own order and dialogue; do not add any "
            "default scenario, prop, request or punchline")
    else:
        beats = STYLE_BEATS.get(style, DEFAULT_BEATS)
        # Beats recalés si durée différente de 10 s.
        scale = duration / 10.0
        timeline = "; ".join(
            f"{a * scale:.0f}-{b * scale:.0f}s: {txt}"
            for a, b, txt in beats)
    outfit = (f" wearing {spec['outfit']}" if spec.get("outfit")
              else "")
    opponent = (f" Opposite: {spec['opponent']}."
                if spec.get("opponent") else "")
    anime = style == "animation-ninja"
    animation = style in ANIMATION_STYLES
    clauses = dict(ANIME_CLAUSES if anime else
                   ANIMATION_CLAUSES if animation else REALISM_CLAUSES)
    negative = ANIME_NEGATIVE if animation else NEGATIVE
    # Sans adversaire, « both subjects » est un défaut de scène ;
    # sujet non humain : ni héros adulte, ni peau humaine imposés.
    subject_blob = " ".join(str(spec.get(k) or "") for k in
                            ("subject", "opponent", "custom_prompt",
                             "prompt"))
    nonhuman = _requested(subject_blob, _NONHUMAN_TERMS)
    if not spec.get("opponent") and "camera" in clauses:
        clauses["camera"] = clauses["camera"].replace(
            "keeps both subjects", "keeps the subject")
    if nonhuman and not custom:
        clauses["identity_lock"] = (
            "the exact same subject described above in every "
            "frame: same identity, face, body proportions and "
            "outfit, no identity swap, no costume change")
        clauses["anatomy"] = (
            "correct anatomy for the described subject throughout: "
            "natural limbs and hands or paws as described, no "
            "extra or missing limbs, no merged bodies, faces "
            "stable with no morphing, no melting, no flicker")
        if "lighting" in clauses:
            clauses["lighting"] = (
                "cinematic photorealistic lighting: motivated "
                "practical light sources, soft shadows, true "
                "material texture, shallow depth of field, subtle "
                "film grain, no plastic CGI look")
    flags = {}
    if custom:
        # Prompt scène v2 (28 déc.) : le custom est le SEUL
        # scénario. Toutes les clauses techniques deviennent
        # neutres/conditionnelles — rien n'est ajouté qui puisse
        # contredire nombre, espèce, caméra, dialogue, météo,
        # combat ou sous-titres demandés/refusés.
        combat = _requested(custom, _COMBAT_TERMS)
        subs = _requested(custom, _SUBTITLE_TERMS)
        dialogue = _requested(custom, _DIALOGUE_TERMS)
        cuts = _requested(custom, _CUT_TERMS)
        flags = {"custom_prompt_used": True,
                 "combat_requested": combat,
                 "subtitles_requested": subs,
                 "dialogue_requested": dialogue,
                 "cuts_requested": cuts}
        clauses["identity_lock"] = (
            "the exact same subject or subjects described in the "
            "custom prompt in every frame: same identity, face, "
            "body proportions and outfit, no identity swap, no "
            "costume change, no extra character unless the custom "
            "prompt asks for one")
        clauses["anatomy"] = (
            "correct anatomy for the subject or subjects described "
            "in the custom prompt throughout: natural limbs and "
            "hands or paws as described, no extra or missing limbs, "
            "no merged bodies, faces stable with no morphing, no "
            "melting, no flicker")
        if "physics" in clauses:
            clauses["physics"] = (
                "credible biomechanics for the action described: "
                "grounded footwork, visible weight transfer, hips "
                "rotate before strikes, blocks make real contact, "
                "momentum and recoil, cloth and hair follow with a "
                "slight delay" if combat else
                "credible movement exactly as described in the "
                "custom prompt: natural weight, contacts and "
                "momentum for that action only; add no combat, "
                "chase, dance or other unrequested action")
        if "sakuga" in clauses:
            clauses["sakuga"] = (
                "sakuga action animation: speed lines, impact "
                "frames, smear frames on fast strikes, dynamic "
                "poses with clear silhouettes, readable "
                "choreography" if combat else
                "clean expressive animation timing for the action "
                "described: readable poses and silhouettes, no "
                "unrequested fight, speed lines or impact frames")
        clauses["camera"] = (
            "camera and editing exactly as described in the custom "
            "prompt; otherwise one stable shot following the "
            "action, no shake, no whip pan, no sudden zoom, every "
            "described subject stays fully in frame with headroom")
        if "lighting" in clauses:
            clauses["lighting"] = (
                "lighting and weather exactly as described in the "
                "custom prompt; otherwise natural motivated light, "
                "soft shadows and true material texture, no plastic "
                "CGI look, no oversaturation")
        if "continuity" in clauses:
            clauses["continuity"] = (
                "continuity follows the custom prompt exactly, "
                "including any described change of place, weather, "
                "prop or time; nothing unrequested appears, "
                "disappears or changes identity")
        if subs:
            clauses["no_text"] = (
                "no logo, no watermark and no text other than the "
                "subtitles explicitly requested in the custom "
                "prompt, reproduced word for word, correctly "
                "timed to the spoken line and speaker")
        elif _requested(custom, ("texte incrusté", "text overlay",
                                 "titre incrusté", "title card")):
            clauses["no_text"] = (
                "no logo and no watermark; only the on-screen text "
                "explicitly requested in the custom prompt, "
                "reproduced exactly")
        else:
            clauses["no_text"] = (
                "absolutely no text, no logo, no watermark, no "
                "subtitles burned into the image")
        if dialogue:
            clauses["dialogue"] = (
                "spoken dialogue exactly as written in the custom "
                "prompt, word for word, correct speaker, natural "
                "lip movement synchronized to each line; never "
                "paraphrase, translate or add a line")
        # Logique de scène bloquante (défauts Vol.14) sans inventer
        # de personnages : véhicule conduit = pilote visible ;
        # lieu dit peuplé = gens visibles ; compte exact respecté.
        logic = []
        if _requested(custom, ("conduit", "driving", "au volant",
                               "drives", "conducteur", "pilote")) \
                and not _requested(custom, ("sans pilote",
                                            "no driver",
                                            "voiture garée",
                                            "parked car")):
            logic.append(
                "the driver is clearly visible at the wheel, "
                "seatbelt on, hands on the steering wheel, no "
                "readable logo or license plate")
        if _requested(custom, ("peuplée", "peuplee", "populated",
                               "gens visibles", "people visible",
                               "foule", "crowd")):
            logic.append(
                "the described people are visibly present and "
                "alive in the scene, never an empty location")
        if re.search(r"\b(un seul|une seule|one only|single|"
                     r"seul personnage|only one|one \w+ only|"
                     r"\w+ only)\b",
                     custom.lower()):
            logic.append(
                "exactly the single described subject on screen, "
                "no second character, no crowd")
        if logic:
            clauses["scene_logic"] = "; ".join(logic)
        # Négatifs filtrés : ne jamais interdire ce qui est demandé.
        drop = set()
        if subs:
            drop.add("subtitles")
        if _requested(custom, ("cartoon", "dessin animé")):
            drop.add("cartoon")
        if _requested(custom, ("anime", "animation")):
            drop.update({"anime", "3d cgi render"})
        if cuts:
            drop.add("jump cut")
        if _requested(custom, ("caméra tremblante", "shaky camera",
                               "handheld")):
            drop.add("shaky camera")
        if _requested(custom, ("statue", "figé", "frozen pose",
                               "immobile")):
            drop.update({"static pose", "frozen ending"})
        if _requested(custom, ("texte", "text overlay", "logo")):
            drop.update({"text", "logo"})
        items = [i.strip() for i in negative.split(",")]
        negative = ", ".join(i for i in items
                             if i.lower() not in drop)
        if nonhuman:
            negative = (negative.replace("extra fingers",
                                         "extra digits")
                        .replace("fused hands", "fused limbs"))
    variant = str(spec.get("variant") or "").strip()
    seed = spec.get("seed")
    nonce = str(spec.get("nonce") or "").strip()
    variant_clause = ""
    if variant or seed is not None or nonce:
        bits = []
        if variant:
            bits.append(f"variant {variant}")
        if seed is not None:
            bits.append(f"seed {seed}")
        if nonce:
            bits.append(f"nonce {nonce}")
        variant_clause = (" Generation identity: " + ", ".join(bits)
                          + "; produce this distinct take, not a "
                            "copy of another variant.")
    if custom and _requested(custom, ("photoréaliste",
                                      "photorealistic",
                                      "photo-réaliste")):
        kind = "Photorealistic cinematic video"
    elif custom and _requested(custom, ("anime",)):
        kind = "2D cel-shaded anime animation"
    elif custom and _requested(custom, ("animation",
                                        "dessin animé", "cartoon")):
        kind = "Original high-quality animation"
    else:
        kind = ("2D cel-shaded anime animation" if anime else
                "Original high-quality animation" if animation else
                "Photorealistic cinematic video")
    # Verbatim délimité, aucune ponctuation ajoutée dedans.
    custom_clause = (
        " Custom prompt (verbatim, the only scenario): "
        f"<<<CUSTOM_PROMPT>>>{custom}<<<END_CUSTOM_PROMPT>>>"
        if custom else "")
    placeholder = lambda v: str(v or "").strip().lower().startswith(
        "exactly the")
    subject_part = ("" if custom and placeholder(spec["subject"])
                    else f" Subject: {spec['subject']}{outfit}.")
    env_part = ("" if custom and placeholder(spec["environment"])
                else f" Environment: {spec['environment']}.")
    shot_part = ("" if flags.get("cuts_requested")
                 else ", one continuous shot")
    prompt = (
        f"{kind}, {aspect}, {duration} seconds{shot_part}."
        f"{subject_part}{opponent}{env_part}"
        f"{custom_clause}{variant_clause} "
        f"Action timeline: {timeline}. "
        + " ".join(f"{k.replace('_', ' ').capitalize()}: {v}."
                   for k, v in clauses.items())
        + f" Negative: {negative}.")
    return {
        "recipe": RECIPE, "style": style, "duration_s": duration,
        "aspect": aspect, "prompt": prompt, "negative": negative,
        "timeline": timeline,
        "clauses": sorted(clauses),
        "scene_flags": flags,
        "variant": variant or None, "seed": seed,
        "nonce": nonce or None,
        "generator": "Gemini pro (compte existant, solde existant, "
                     "aucun achat) — génération navigateur parent",
        "post": "ShadowX: QC mesuré + bloc réalisme, recadrage 9:16 "
                "zone centrale, montage synchro BPM, loudnorm "
                "-14 LUFS, captions ajoutées au montage",
    }


def qc_prompt(spec, compiled=None):
    """QC prompt avant génération (supervision Claude) : défauts
    critical/major, verdict GO = 0/0. Bloquant : on ne brûle pas
    de génération sur un prompt qui produira des défauts."""
    from shadowx_qc_video import verdict
    defects = []

    def add(sev, code, msg):
        defects.append({"severity": sev, "code": code,
                        "message": msg})

    spec = spec if isinstance(spec, dict) else {}
    for field in REQUIRED_SPEC:
        if not _norm_text(spec.get(field)):
            add("critical", f"spec_{field}_absent",
                f"{field} absent : prompt vague interdit")
    if compiled is None:
        try:
            compiled = compile_prompt(spec)
        except ValueError as e:
            compiled = None
            if "custom_prompt" in str(e):
                add("critical", "prompt_conflict", str(e))
    if compiled:
        p = compiled["prompt"].lower()
        _clauses = (ANIME_CLAUSES if compiled["style"] ==
                    "animation-ninja" else
                    ANIMATION_CLAUSES if compiled["style"] in
                    ANIMATION_STYLES else REALISM_CLAUSES)
        for clause in _clauses:
            if clause.replace("_", " ") not in p:
                add("critical", f"clause_{clause}_absente",
                    f"clause réalisme {clause} absente du prompt")
        for word in ("timeline", "negative"):
            if word not in p:
                add("major", f"prompt_sans_{word.replace(' ', '_')}",
                    f"prompt sans « {word} »")
        if compiled["aspect"] not in ("16:9", "9:16"):
            add("major", "aspect_inconnu",
                f"aspect {compiled['aspect']} hors recette")
        if not 5 <= compiled["duration_s"] <= 15:
            add("major", "duree_hors_recette",
                "durée hors 5-15 s (recette Gemini 10 s)")
        defects += lint_scene_prompt(spec, compiled)
    return {**verdict(defects), "compiled": compiled}


def assert_prompt_qc(spec):
    result = qc_prompt(spec)
    assert result["verdict"] == "GO", (
        "QC prompt Gemini-réalisme bloquant:\n- " + "\n- ".join(
            d["message"] for d in result["defects"]))
    return result["compiled"]


def cache_key(spec, compiled=None):
    """Clé canonique : même spec + même recette = même clip."""
    compiled = compiled or compile_prompt(spec)
    canonical = {
        "recipe": RECIPE,
        "style": compiled["style"],
        "subject": _norm_text(spec.get("subject")),
        "environment": _norm_text(spec.get("environment")),
        "outfit": _norm_text(spec.get("outfit")),
        "opponent": _norm_text(spec.get("opponent")),
        "custom_prompt": _norm_text(effective_custom_prompt(spec)),
        "variant": _norm_text(spec.get("variant")),
        "seed": spec.get("seed"),
        "nonce": _norm_text(spec.get("nonce")),
        "duration_s": compiled["duration_s"],
        "aspect": compiled["aspect"],
        "prompt_sha256": hashlib.sha256(
            _norm_text(compiled["prompt"]).encode()).hexdigest(),
    }
    blob = json.dumps(canonical, sort_keys=True,
                      ensure_ascii=False).encode()
    return hashlib.sha256(blob).hexdigest()[:24], canonical


def _load_index(path=CACHE_INDEX):
    path = Path(path)
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    return {"recipe": RECIPE, "entries": {}}


def _save_index(index, path=CACHE_INDEX):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(index, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    tmp.replace(path)


def lookup(spec, index_path=CACHE_INDEX):
    """Hit seulement si clip GO présent et fichier intact (hash)."""
    compiled = assert_prompt_qc(spec)
    key, canonical = cache_key(spec, compiled)
    entry = _load_index(index_path)["entries"].get(key)
    if entry and entry.get("verdict") == "GO":
        clip = ROOT / entry["clip"] if not Path(
            entry["clip"]).is_absolute() else Path(entry["clip"])
        if clip.exists() and hashlib.sha256(
                clip.read_bytes()).hexdigest() == \
                entry.get("clip_sha256"):
            return {"hit": True, "key": key, "entry": entry,
                    "cost_generation": 0}
    return {"hit": False, "key": key, "canonical": canonical,
            "brief": compiled,
            "next": "miss: générer sur Gemini pro (solde existant) "
                    "avec ce prompt, puis ingest — rien payé"}


ANIME_PROOF_FIELDS = ("anime_2d_cel", "frames_checked",
                      "face_checked", "hands_checked",
                      "identity_lock_checked", "burned_text_absent",
                      "native_fps", "original_characters")


def qc_animation_block(proof):
    """Bloc animation 2D : contrôle planche/frames, 0 défaut."""
    from shadowx_qc_video import _defect, _num
    proof = proof if isinstance(proof, dict) else {}
    defects = []
    for field in ANIME_PROOF_FIELDS:
        if proof.get(field) is not True:
            defects.append(_defect(
                "critical", f"animation_{field}",
                f"animation pro: {field} non prouvé "
                f"(contrôle frames requis)"))
    for field in ("face_morph_defects", "hand_defects",
                  "extra_limb_defects"):
        v = _num(proof.get(field))
        if v is None or v > 0:
            defects.append(_defect(
                "critical", f"animation_{field}",
                f"animation pro: {field}={proof.get(field)!r} "
                f"(0 défaut toléré)"))
    fcs = _num(proof.get("face_closeup_static_s"))
    if fcs is None or fcs > 1.2:
        defects.append(_defect(
            "critical", "animation_face_closeup_static",
            f"animation pro: gros plan visage statique "
            f"{proof.get('face_closeup_static_s')!r} > 1,2s"))
    return defects


def qc_master_clip(path, realism_proof, style=None):
    """QC du master généré (16:9 accepté) : mesures réelles +
    bloc réalisme. La résolution finale 1080×1920 reste exigée à
    l'export 9:16 (shadowx_qc_video), pas sur le master."""
    from shadowx_qc_video import (measure_video, qc_measured_video,
                                  qc_realism_block, verdict)
    measured = measure_video(path)
    defects = [d for d in qc_measured_video(measured)
               if d["code"] != "resolution"]
    w, h = measured.get("width") or 0, measured.get("height") or 0
    if min(w, h) < 720 or max(w, h) < 1280:
        defects.append({"severity": "major", "code": "resolution",
                        "message": f"master {w}×{h} sous 720p"})
    if style in ANIMATION_STYLES:
        defects += qc_animation_block(realism_proof)
    else:
        defects += qc_realism_block(realism_proof)
    return {"measured": measured, **verdict(defects)}


def extract_planche(path, out, frames=10):
    """Planche frames pour contrôle visage/mains (supervision)."""
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    probe = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries",
         "format=duration", "-of", "csv=p=0", str(path)],
        capture_output=True, text=True)
    dur = float(probe.stdout.strip() or 10)
    fps = max(frames / dur, 0.1)
    r = subprocess.run(
        ["ffmpeg", "-y", "-v", "error", "-i", str(path),
         "-vf", f"fps={fps:.3f},scale=320:-1,tile=5x2",
         "-frames:v", "1", str(out)],
        capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(f"planche échec: {r.stderr[:300]}")
    return out


def ingest(path, spec, realism_proof, index_path=CACHE_INDEX,
           cache_dir=CACHE_DIR, quarantine_dir=QUARANTINE_DIR,
           generator="gemini-pro", model=None, seed=None):
    """Ingest après génération : GO -> cache servable ; NO-GO ->
    quarantaine consignée, jamais servie. Manifeste reproductible
    (prompt, recette, générateur, modèle, seed si dispo)."""
    compiled = assert_prompt_qc(spec)
    key, canonical = cache_key(spec, compiled)
    qc = qc_master_clip(path, realism_proof,
                        style=compiled["style"])
    dest_dir = Path(cache_dir if qc["verdict"] == "GO"
                    else quarantine_dir)
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest = dest_dir / f"{key}.mp4"
    shutil.copyfile(path, dest)
    try:
        rel = str(dest.relative_to(ROOT))
    except ValueError:
        rel = str(dest)
    entry = {
        "key": key, "verdict": qc["verdict"], "counts": qc["counts"],
        "defects": qc["defects"], "measured": qc["measured"],
        "clip": rel,
        "clip_sha256": hashlib.sha256(
            dest.read_bytes()).hexdigest(),
        "canonical": canonical, "prompt": compiled["prompt"],
        "generator": generator, "model": model, "seed": seed,
        "realism_proof": realism_proof,
        "ingested_at": datetime.now(timezone.utc).isoformat(
            timespec="seconds"),
        "published": False,
    }
    index = _load_index(index_path)
    # Un GO remplace une quarantaine ; un NO-GO n'écrase jamais un GO.
    old = index["entries"].get(key)
    if not (old and old.get("verdict") == "GO"
            and qc["verdict"] != "GO"):
        index["entries"][key] = entry
        _save_index(index, index_path)
    return entry


def stats(index_path=CACHE_INDEX):
    entries = _load_index(index_path)["entries"]
    return {
        "recipe": RECIPE, "entries": len(entries),
        "go_servables": sum(e.get("verdict") == "GO"
                            for e in entries.values()),
        "quarantaine": sum(e.get("verdict") != "GO"
                           for e in entries.values()),
        "styles": sorted({e["canonical"]["style"]
                          for e in entries.values()}),
    }


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv:
        print(__doc__)
        return 2
    cmd, rest = argv[0], argv[1:]
    opts = {}
    i = 0
    while i < len(rest):
        if rest[i].startswith("--") and i + 1 < len(rest):
            opts[rest[i][2:]] = rest[i + 1]
            i += 2
        else:
            i += 1
    if cmd in ("prompt", "lookup"):
        spec = {k: opts[k] for k in
                ("style", "subject", "environment", "outfit",
                 "opponent", "aspect") if k in opts}
        if "duration" in opts:
            spec["duration_s"] = int(opts["duration"])
        result = (qc_prompt(spec) if cmd == "prompt"
                  else lookup(spec))
        print(json.dumps(result, ensure_ascii=False, indent=1))
        return 0 if result.get("verdict", "GO") == "GO" else 1
    if cmd == "stats":
        print(json.dumps(stats(), ensure_ascii=False, indent=1))
        return 0
    print(f"commande inconnue: {cmd}", file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
