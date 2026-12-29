#!/usr/bin/env python3
"""ShadowX — principe unifié final (26 déc. 2026, ordre Nabil :
« rassemble tout le principe de l'idée et règle tout ça »).

LE PRINCIPE EN UNE PHRASE
ShadowX est un cache partagé de RÉFÉRENCES vérifiées + une base de
données qui raisonne : toute vidéo (cache, externe analysée en inverse,
ou nouvelle demande) enrichit la base ; la génération/modification se
fait depuis la base sur GPU gratuit, contrôlée par QC preuve, et chaque
défaut devient une règle auto-learn permanente. Calculé une fois,
réutilisé par tous, jamais recopié, jamais monté en douce.

LES 8 PILIERS (chacun prouvé par un module + tests)
1. Cache partagé références — clips GO = références identité/décor/voix,
   partage anonymisé avec consentement, droits stricts (inconnu=bloqué).
2. Analyse inverse — vidéo externe mesurée (frames/scènes/caméra/
   lumière/rythme/audio), prompt RECONSTRUIT ; latent/seed/prompt
   original irrécupérables, jamais promis.
3. Base de données — shadowx.db Memory Core : entités, faits statués,
   références, plans, historique, jobs payés interdits (CHECK paid=0).
4. Raisonnement — comprend FR/AR/darija, choisit en base par score
   explicable, explique le plan, bloque les incohérences.
5. Auto-learn — chaque rejet/défaut = règle bloquante permanente,
   jamais le même défaut (montage≠génération, sous-titres arabes
   exacts, anti-copie, cohérence, trace base…).
6. Génération GPU gratuit — Kaggle T4 Wan S2V/TI2V/Animate, Colab,
   Gemini pro solde existant ; local = cerveau/QC, aucun GPU local,
   quota gratuit jamais garanti, aucun achat.
7. Modification utilisateur — personnage/décor/dialogue/style depuis
   la base, dialogue verrouillé, sous-titres = voix exacte.
8. QC preuve + agents — pHash anti-copie >10, identité, logique,
   dialogue 100 %, mesure absente = NO-GO ; accès agents CLI/MCP/API
   lecture/QC par défaut, rendu opt-in, partage jamais via agent.

INVARIANTS (bloquants, voir SHADOWX_CORE_INVARIANTS.md + auto-learn)
- Montage/composite/copie ≠ génération. Analyse inverse ≠ décryptage.
- Caption ne nomme jamais un absent. Personne remplacée absente.
- Sous-titre arabe exact = voix (التكشيطة / المدمة). Dialogue verrouillé.
- Toute génération depuis la base est tracée (db_trace_id, historique).
- Droits inconnus = quarantaine. Aucun modèle payant indispensable.
"""
import json, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

PILLARS = [
    ("cache_partage_references", "shadowx_gemini_realism + shadowx_share"),
    ("analyse_inverse", "shadowx_reverse"),
    ("base_donnees", "shadowx_memory_core (shadowx.db)"),
    ("raisonnement", "shadowx_brain"),
    ("auto_learn", "shadowx_learn"),
    ("generation_gpu_gratuit", "shadowx_kaggle_pipeline + Gemini pro"),
    ("modification_utilisateur", "shadowx_reverse.make_variant + brain"),
    ("qc_preuve_agents", "shadowx_qc_video + shadowx_agent/MCP/API"),
]
INVARIANTS = [
    "montage/composite/copie != génération",
    "analyse inverse != décryptage (latent/seed irrécupérables)",
    "caption jamais sur absent, personne remplacée absente du cast",
    "sous-titre arabe exact = voix, dialogue verrouillé avant génération",
    "génération depuis base toujours tracée (db_trace_id)",
    "droits inconnus = quarantaine, références seulement",
    "aucun GPU payant, quota gratuit jamais garanti",
    "mesure absente = NO-GO, jamais GO fabriqué",
]


def status():
    import shadowx_brain as brain
    import shadowx_reverse as reverse
    from shadowx_learn import load_rules
    from shadowx_kaggle_pipeline import status as kaggle_status
    from shadowx_agent import TOOLS
    b, r, k = brain.status(), reverse.status(), kaggle_status()
    pillars = {
        "cache_partage_references": b["counts"]["references"] >= 1,
        "analyse_inverse": len(r["analyses"]) >= 2,
        "base_donnees": b["recipes"] >= 2,
        "raisonnement": b["ok"],
        "auto_learn": len(load_rules()) >= 67,
        "generation_gpu_gratuit": bool(k["ok"]),
        "modification_utilisateur": set(r["axes_modifiables"]) ==
            {"personnage", "decor", "dialogue", "style", "mouvement"},
        "qc_preuve_agents": any(t["name"] == "shadowx_brain"
                                for t in TOOLS),
    }
    return {"ok": all(pillars.values()), "pillars": pillars,
            "pillar_modules": dict(PILLARS), "invariants": INVARIANTS,
            "brain": b, "reverse_analyses": r["analyses"],
            "rules_total": len(load_rules()), "paid": False,
            "published": False}


if __name__ == "__main__":
    print(json.dumps(status(), ensure_ascii=False, indent=1))
    sys.exit(0 if status()["ok"] else 1)
