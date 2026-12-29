#!/usr/bin/env python3
"""ShadowX — bible personnages + routage voix banque (volet C, 28 déc. 2026).

Problème réel corrigé : les registres existaient en pièces séparées
(`shadowx_characters.BASE`, `data/synthetic-faces.json`,
`shadowx_voice_bank.SEGMENTS`, `NEW_CHARACTER`) sans vue unique ni
routeur. Un agent pouvait donc (a) proposer une voix TTS Edge
(champ historique `voice` ar-MA) sur une bouche parlante, (b) nommer
un personnage `requires_cache_face` en caption, (c) demander une
réplique nouvelle comme si la banque pouvait la fabriquer, ou
(d) servir un asset aux droits inconnus.

Ce module ne fabrique RIEN : aucun visage, aucune voix, aucune
réplique inventés. Il assemble la bible depuis les registres
existants, route chaque demande de parole vers la seule matière
exacte disponible (segment Gemini de la banque, sur son plan source
ou une réaction sans bouche qui parle), et bloque le reste avec la
raison + l'étape suivante honnête (génération L3 gratuite + QC GO).

Règles permanentes appliquées (bloquantes, pas des conseils) :
- voix Gemini exactes seulement pour un personnage qui parle :
  jamais TTS, jamais clone, jamais pitch/tempo sur un segment banque
  (exact = inchangé) ;
- sous-titre = texte exact du segment, caractère pour caractère ;
- personnage `requires_cache_face` : jamais servi, jamais nommé en
  caption, avant son propre clip GO (qardoucha, hajja-fatima,
  yassine-souk et candidats synthétiques) ;
- droits inconnus ou non attestés = quarantaine, jamais servable ;
- segment banque posé seulement sur son plan source ou un plan
  réaction/objet/dos sans bouche qui parle.
"""
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from shadowx_characters import BASE  # noqa: E402
from shadowx_voice_bank import BY_ID, NEW_CHARACTER, SEGMENTS  # noqa: E402
from shadowx_voice_bank import status as _voice_bank_status  # noqa: E402

BIBLE_JSON = ROOT / "data" / "personnages-voix-bible.json"
FACES_JSON = ROOT / "data" / "synthetic-faces.json"

# Droits acceptés comme attestés pour servir. Tout le reste
# (None, "inconnu", "unknown", absent) = quarantaine.
RIGHTS_OK = {"own", "propre", "propre-agent", "gemini_generated_own",
             "licensed", "cc0", "mit", "apache-2.0"}
VISUALS_OK = ("source", "reaction")


def _segments_by_character():
    out = {}
    for seg in SEGMENTS:
        out.setdefault(seg["character"], []).append(seg)
    return out


def _synthetic_faces():
    try:
        data = json.loads(FACES_JSON.read_text(encoding="utf-8"))
        return data.get("faces", [])
    except Exception:
        return []


def bible():
    """Bible identité unique, dérivée des registres existants.

    Aucun marqueur inventé : seuls tenue/traits/rôle/physique déjà
    écrits dans les registres sont repris ; ce qui n'est pas mesuré
    est dit `non_mesure`, pas comblé.
    """
    bank = _segments_by_character()
    entries = []
    for p in BASE:
        blocked = bool(p.get("requires_cache_face"))
        segs = bank.get(p["id"], [])
        entries.append({
            "id": p["id"], "name": p["name"], "origine": "cache",
            "cache_style": p["cache_style"], "genre": p["genre"],
            "tenue": p["tenue"], "traits": p["traits"],
            "requires_cache_face": blocked,
            "servable": not blocked,
            "caption_autorisee": not blocked,
            "voix_banque_segments": [s["id"] for s in segs],
            "voix_banque_repliques": [s["text"] for s in segs],
            # Champ historique Edge TTS : jamais pour une bouche
            # parlante ; conservé comme trace, routage interdit.
            "voix_tts_historique": p.get("voice"),
            "voix_tts_bouche_parlante": "interdite",
            "identite_mesuree": "non_mesure",
            "droits": "a_attester_par_clip",
        })
    known = {e["id"] for e in entries}
    for f in _synthetic_faces():
        if f["id"] in known:
            continue
        entries.append({
            "id": f["id"], "name": f.get("name_fr") or f.get("name"),
            "origine": "synthetique_candidat", "role": f.get("role"),
            "tenue": f.get("tenue"), "traits": f.get("caractere", []),
            "physique_ecrit": f.get("physique"),
            "requires_cache_face": True, "servable": False,
            "caption_autorisee": False,
            "voix_banque_segments": [], "voix_banque_repliques": [],
            "voix_tts_bouche_parlante": "interdite",
            "identite_mesuree": "non_mesure",
            "droits": "a_attester_par_clip",
        })
        known.add(f["id"])
    if NEW_CHARACTER["id"] not in known:
        entries.append({
            "id": NEW_CHARACTER["id"], "name": NEW_CHARACTER["name_fr"],
            "origine": "synthetique_candidat",
            "role": NEW_CHARACTER["role"],
            "tenue": NEW_CHARACTER["tenue"],
            "traits": NEW_CHARACTER["caractere"],
            "physique_ecrit": NEW_CHARACTER["physique"],
            "requires_cache_face": True, "servable": False,
            "caption_autorisee": False,
            "voix_banque_segments": [],
            "voix_banque_repliques": [],
            "voix_reference_famille": NEW_CHARACTER["voice_bank_reference"],
            "voix_tts_bouche_parlante": "interdite",
            "identite_mesuree": "non_mesure",
            "droits": "a_attester_par_clip",
        })
    # Personnages présents seulement dans la banque voix (famille
    # égyptienne, zineb) : voix exacte oui, fiche cache absente.
    for cid, segs in sorted(bank.items()):
        if cid not in known:
            entries.append({
                "id": cid, "name": segs[0].get("name_ar", cid),
                "origine": "banque_voix_seule",
                "requires_cache_face": False,
                "servable": True, "caption_autorisee": True,
                "voix_banque_segments": [s["id"] for s in segs],
                "voix_banque_repliques": [s["text"] for s in segs],
                "voix_tts_bouche_parlante": "interdite",
                "identite_mesuree": "non_mesure",
                "droits": "a_attester_par_clip",
                "note": "servable seulement via ses segments banque "
                        "sur leur plan source",
            })
    return entries


def _entry(character_id):
    for e in bible():
        if e["id"] == character_id:
            return e
    return None


def route_voice(character_id, requested_text=None, role=None,
                visual="source"):
    """Route une demande de parole. Ne fabrique jamais de réplique.

    Retourne toujours une décision explicite : segment exact prêt,
    ou refus motivé + étape suivante (L3 gratuit + QC GO).
    """
    e = _entry(character_id)
    if e is None:
        return {"ok": False, "route": "refus",
                "raison": f"personnage inconnu: {character_id}",
                "etape_suivante": "ajouter une fiche bible d'abord, "
                                  "aucun visage/voix inventés"}
    if e["requires_cache_face"]:
        return {"ok": False, "route": "bloque_requires_cache_face",
                "character": character_id,
                "raison": "visage pas encore GO propre : jamais servi "
                          "ni nommé en caption",
                "etape_suivante": "brief_deblocage() puis génération "
                                  "L3 gratuite (Gemini/Flow ou Wan "
                                  "Kaggle) + QC GO avant tout service"}
    if visual not in VISUALS_OK:
        return {"ok": False, "route": "refus",
                "raison": f"visuel {visual!r} refusé : segment banque "
                          "seulement sur son plan source ou réaction/"
                          "objet/dos sans bouche qui parle"}
    segs = [BY_ID[s] for s in e["voix_banque_segments"]]
    if not segs:
        return {"ok": False, "route": "aucune_voix_banque",
                "character": character_id,
                "raison": "aucun segment voix Gemini exact en banque "
                          "pour ce personnage ; TTS/clone interdits "
                          "sur bouche parlante",
                "etape_suivante": "audio d'origine du clip cache GO "
                                  "tel quel, ou génération L3 gratuite "
                                  "de la réplique puis entrée banque "
                                  "après QC GO"}
    if requested_text is not None:
        for s in segs:
            if s["text"] == requested_text:
                return {"ok": True, "route": "segment_banque_exact",
                        "segment_id": s["id"], "caption": s["text"],
                        "visual": visual, "tts": False, "clone": False,
                        "pitch_semitones": 0, "tempo": 1.0}
        return {"ok": False, "route": "replique_absente_banque",
                "character": character_id,
                "raison": "réplique demandée absente de la banque : "
                          "elle ne peut pas être fabriquée (ni TTS, "
                          "ni clone, ni pitch d'une autre réplique)",
                "repliques_disponibles": [s["text"] for s in segs],
                "etape_suivante": "choisir une réplique exacte "
                                  "existante, ou génération L3 "
                                  "gratuite + entrée banque QC GO"}
    if role is not None:
        for s in segs:
            if s.get("role") == role:
                return {"ok": True, "route": "segment_banque_exact",
                        "segment_id": s["id"], "caption": s["text"],
                        "visual": visual, "tts": False, "clone": False,
                        "pitch_semitones": 0, "tempo": 1.0}
        return {"ok": False, "route": "role_absent_banque",
                "character": character_id,
                "roles_disponibles": sorted({s.get("role")
                                             for s in segs}),
                "etape_suivante": "choisir un rôle existant ou L3 "
                                  "gratuit + entrée banque QC GO"}
    s = segs[0]
    return {"ok": True, "route": "segment_banque_exact",
            "segment_id": s["id"], "caption": s["text"],
            "visual": visual, "tts": False, "clone": False,
            "pitch_semitones": 0, "tempo": 1.0,
            "repliques_disponibles": [x["text"] for x in segs]}


def qc_plan(shots):
    """QC bloquante d'un plan parlé. shots: liste de dicts
    {character_id, segment_id?, caption, visual, voice_source?,
     tts?, clone?, pitch_semitones?, tempo?, rights?}.

    GO seulement si 0 critique. Droits inconnus = quarantaine.
    """
    defects = []
    entries = {e["id"]: e for e in bible()}
    blocked_names = [e["name"] for e in entries.values()
                     if e["requires_cache_face"] and e["name"]]
    for i, shot in enumerate(shots):
        def crit(code, msg):
            defects.append({"severity": "critical", "code": code,
                            "shot": i, "message": msg})
        cid = shot.get("character_id")
        e = entries.get(cid)
        if e is None:
            crit("character_unknown", f"personnage inconnu {cid!r}")
            continue
        if e["requires_cache_face"]:
            crit("requires_cache_face",
                 f"{cid} bloqué : jamais servi avant visage GO propre")
        caption = shot.get("caption") or ""
        for name in blocked_names:
            if name and name in caption and e["name"] != name:
                crit("caption_names_blocked",
                     f"caption nomme {name!r} (bloqué) sur le plan "
                     f"de {cid}")
        if shot.get("tts") or shot.get("clone") or \
                shot.get("voice_source") in ("tts", "clone", "edge_tts"):
            crit("tts_clone_interdit",
                 "TTS/clone interdit : voix Gemini exacte seulement")
        if shot.get("pitch_semitones") not in (None, 0, 0.0) or \
                shot.get("tempo") not in (None, 1, 1.0):
            crit("voix_banque_modifiee",
                 "pitch/tempo sur segment banque refusé : exact = "
                 "inchangé")
        rights = shot.get("rights")
        if rights not in RIGHTS_OK:
            crit("droits_inconnus_quarantaine",
                 f"droits {rights!r} non attestés : quarantaine, "
                 "jamais servable")
        seg_id = shot.get("segment_id")
        if seg_id is not None:
            seg = BY_ID.get(seg_id)
            if seg is None:
                crit("segment_inconnu",
                     f"segment {seg_id!r} hors banque")
            else:
                if seg["character"] != cid:
                    crit("segment_autre_personnage",
                         f"segment {seg_id} appartient à "
                         f"{seg['character']}, pas {cid}")
                if caption != seg["text"]:
                    crit("sous_titre_non_exact",
                         "sous-titre != texte exact de la voix")
                if shot.get("visual") not in VISUALS_OK:
                    crit("bouche_etrangere",
                         "segment banque seulement sur plan source "
                         "ou réaction sans bouche qui parle")
    crit_n = sum(1 for d in defects if d["severity"] == "critical")
    return {"verdict": "GO" if crit_n == 0 else "NO-GO",
            "critical": crit_n, "defects": defects,
            "published": False, "paid": False}


def brief_deblocage(character_id):
    """Brief L3 gratuit pour débloquer un personnage, sans inventer
    de visage : seuls tenue/traits/physique déjà écrits sont repris.
    """
    e = _entry(character_id)
    if e is None:
        return {"ok": False, "raison": f"personnage inconnu "
                                       f"{character_id}"}
    if not e["requires_cache_face"]:
        return {"ok": False, "character": character_id,
                "raison": "déjà servable, pas de déblocage requis"}
    desc = e.get("physique_ecrit") or e.get("tenue") or ""
    return {
        "ok": True, "character": character_id, "name": e["name"],
        "published": False, "paid": False,
        "prompt": (
            "Photorealistic vertical 9:16 video, 10 seconds, one "
            f"fixed shot. Original fictional character {e['name']}: "
            f"{desc}. Traits: {', '.join(e.get('traits') or [])}. "
            "Identity locked across the whole clip, natural skin, "
            "five fingers, no morphing, no burned-in text, no logo, "
            "no watermark, no resemblance to any real person, no "
            "protected character. Exact dialogue written in the "
            "brief, spoken once, nothing added."),
        "checklist_entree_cache": [
            "clip généré L3 gratuit seulement (Gemini/Flow ou Wan "
            "Kaggle), 0 €",
            "identité : marqueurs tenue/physique présents et du même "
            "côté sur planche relue ; animal = contrôle visuel, pas "
            "ArcFace",
            "voix : réplique exacte transcrite mot à mot, sous-titre "
            "= mots réellement dits, jamais TTS/clone ajouté",
            "droits attestés par écrit (source, licence, prompt) "
            "sinon quarantaine",
            "loudnorm -14 LUFS / TP -2 mesuré, QC 0 critique",
            "seulement après GO : requires_cache_face=false, entrée "
            "banque voix du segment exact",
        ],
    }


def audit(write=False):
    entries = bible()
    bank = _voice_bank_status()
    blocked = [e["id"] for e in entries if e["requires_cache_face"]]
    servable = [e["id"] for e in entries if e["servable"]]
    sans_banque = [e["id"] for e in entries
                   if e["servable"] and not e["voix_banque_segments"]]
    data = {
        "schema": "shadowx-personnages-voix-1",
        "personnages_total": len(entries),
        "servables": servable,
        "bloques_requires_cache_face": blocked,
        "servables_sans_voix_banque": sans_banque,
        "banque_voix": bank,
        "regles": [
            "voix Gemini exactes seulement, jamais TTS/clone/pitch "
            "sur bouche parlante",
            "sous-titre = texte exact du segment",
            "requires_cache_face jamais servi ni nommé en caption",
            "droits inconnus = quarantaine",
        ],
        "bible": entries,
        "published": False, "paid": False,
    }
    data["fingerprint"] = hashlib.sha256(json.dumps(
        {k: data[k] for k in sorted(data) if k != "fingerprint"},
        sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:16]
    if write:
        BIBLE_JSON.parent.mkdir(parents=True, exist_ok=True)
        BIBLE_JSON.write_text(json.dumps(data, ensure_ascii=False,
                                         indent=2), encoding="utf-8")
    return data


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    cmd = argv[0] if argv else "audit"
    if cmd == "audit":
        out = audit(write=True)
        print(json.dumps({k: out[k] for k in (
            "personnages_total", "servables",
            "bloques_requires_cache_face",
            "servables_sans_voix_banque", "banque_voix",
            "fingerprint", "published", "paid")},
            ensure_ascii=False, indent=2))
        return 0 if out["banque_voix"]["ok"] else 1
    if cmd == "route" and len(argv) >= 2:
        print(json.dumps(route_voice(argv[1],
                                     requested_text=argv[2]
                                     if len(argv) > 2 else None),
                         ensure_ascii=False, indent=2))
        return 0
    if cmd == "brief" and len(argv) >= 2:
        print(json.dumps(brief_deblocage(argv[1]),
                         ensure_ascii=False, indent=2))
        return 0
    print("usage: audit | route <personnage> [texte exact] | "
          "brief <personnage>")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
