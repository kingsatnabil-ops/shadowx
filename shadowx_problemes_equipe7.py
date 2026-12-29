#!/usr/bin/env python3
"""Registre machine-lisible des problèmes ShadowX (équipe 7, 2026-12-26).

Local, 0 €, rien publié. Chaque problème DOIT avoir statut, cause réelle,
solution appliquée (ou prochain pas exact) et preuve (test/fichier) quand
il est déclaré résolu. `valider()` rejette toute entrée incomplète :
aucun problème ne peut exister sans statut/cause/solution.

Statuts (fermés) :
- resolu_prouve   : corrigé ET prouvé par un test/fichier cité.
- mitige          : garde/détection en place, cause racine pas éliminée.
- limite_honnete  : impossible par construction (cache seul, droits...).
- bloque_externe  : dépend d'un tiers (quota, crédits, validation user).
"""
from __future__ import annotations

import json
import sys
from collections import Counter

STATUTS = ("resolu_prouve", "mitige", "limite_honnete", "bloque_externe")
CHAMPS = ("id", "titre", "statut", "priorite", "cause", "solution",
          "preuve", "prochain_pas")

# priorite : 1 = top (bloque la qualité perçue par Nabil), 2, 3.
PROBLEMES: tuple[dict, ...] = (
    dict(id="P01", titre="Sous-titres arabes faux (tkchab/lmdamma au lieu de التكشيطة/المدمة)",
         statut="mitige", priorite=1,
         cause="Translittération darija approximative générée sans lexique verrouillé ; le mot affiché ne correspondait pas au mot prononcé (retour Nabil 25 déc.).",
         solution="Règle auto-learn bloquante : mots arabes exacts التكشيطة/المدمة imposés, translittération fautive rejetée par QC avant rendu.",
         preuve="data/learned-rules.json (règles bloquantes) ; tests/test_shadowx_learn.py::test_critical_defect_learned_and_reproduction_rejected",
         prochain_pas="Lexique darija verrouillé mot-à-mot (terme parlé -> graphie arabe exacte) + test sur chaque nouveau sketch avant de le déclarer GO ; validation œil de Nabil sur un clip."),
    dict(id="P02", titre="Voix ≠ sous-titre (texte affiché différent du texte prononcé)",
         statut="mitige", priorite=1,
         cause="Sous-titres écrits séparément de la voix, sans source unique ni contrôle d'égalité.",
         solution="Source unique : le sous-titre est dérivé du texte exact envoyé à la voix (mot-à-mot) ; QC rejette tout écart déclaré.",
         preuve="shadowx_audio_pro.py (sous-titres mot-à-mot) ; tests/test_shadowx_audio_pro.py::test_sous_titres_mot_a_mot_globaux",
         prochain_pas="Transcription automatique du fichier voix final et comparaison caractère par caractère au sous-titre incrusté (absent aujourd'hui : pas d'ASR local prouvé)."),
    dict(id="P03", titre="Caption mensongère : personnage annoncé absent à l'image",
         statut="mitige", priorite=1,
         cause="Caption rédigée depuis l'intention, pas depuis le contenu réel du clip servi par le cache.",
         solution="QC bloque les plans dont le personnage/visuel annoncé n'a pas de preuve dans le clip (tag humain sans preuve rejeté) ; quarantaine NO-GO jamais servie.",
         preuve="tests/test_shadowx_qc_video.py::test_tag_humain_sans_preuve_bloque_hors_action ; PERSONNAGES-CACHE.md",
         prochain_pas="Vérification visuelle frame par frame du personnage nommé avant caption ; aucun GO sans cette preuve."),
    dict(id="P04", titre="Recomposition : mêmes visages réutilisés d'un sketch à l'autre",
         statut="limite_honnete", priorite=2,
         cause="Le cache ne contient qu'un petit nombre de visages GO ; recomposer ne crée pas de nouveau visage.",
         solution="Personnages cache modifiables (voix/caractère/physique bornés, sans morphing) et génération de fiches pour varier sans inventer un visage.",
         preuve="data/characters.json (7 personnages) ; tests/test_shadowx_characters.py ; PERSONNAGES-CACHE.md",
         prochain_pas="Alimenter le cache en visages GO variés (1 génération Gemini/Flow par nouveau visage, sur crédits existants) ; ne jamais promettre un visage nouveau en cache seul."),
    dict(id="P05", titre="Veo Lite : synchro voix/image approximative",
         statut="mitige", priorite=1,
         cause="Modèle Lite : lèvres/gestes non calés sur l'audio ; aucun contrôle de synchro à la génération.",
         solution="Seuil QC bloquant : offset audio/vidéo et impact ≤ 0,04 s, GO seulement si 0 critique et 0 majeur ; clip hors seuil rejeté, pas retouché en silence.",
         preuve="shadowx_qc_video.py THRESHOLDS ; tests/test_shadowx_qc_video.py::test_defauts_historiques_rejetes ; CLAUDE-QC-VIDEO.md",
         prochain_pas="Régénérer les clips hors seuil sur Flow (crédits) ou les écarter ; la synchro ne se répare pas en post-production locale."),
    dict(id="P06", titre="Queue statique en fin de clip",
         statut="mitige", priorite=2,
         cause="Génération qui s'arrête avant la fin demandée ; image figée sur les dernières secondes.",
         solution="Seuil QC bloquant queue statique ≤ 1,2 s + détection de gel inter-frames ; clip rejeté si dépassé.",
         preuve="CLAUDE-QC-VIDEO.md (seuils) ; tests/test_shadowx_qc_video.py::test_defauts_historiques_rejetes",
         prochain_pas="Trim automatique à la dernière frame animée quand la queue est en fin de clip, puis re-QC ; sinon régénération."),
    dict(id="P07", titre="Morphing (visage/objets qui se déforment)",
         statut="mitige", priorite=1,
         cause="Modèle vidéo génératif : identité non stable d'une frame à l'autre, surtout Lite.",
         solution="Morphing classé critique au QC (rejet), bornes dures sans morphing sur les personnages cache.",
         preuve="tests/test_shadowx_qc_video.py::test_morphing_critique ; PERSONNAGES-CACHE.md",
         prochain_pas="Aucune réparation locale fiable : régénérer ou écarter ; ne servir que des clips GO vérifiés frame par frame."),
    dict(id="P08", titre="Réalisme insuffisant (jugement œil de Nabil)",
         statut="limite_honnete", priorite=1,
         cause="QC fichier (mesures) ≠ réalisme humain ; les clips locaux vectoriels/Lite ne trompent pas l'œil.",
         solution="Règle honnête : GO fichier ne prouve pas le réalisme, jugement final à Nabil ; seuls les clips GO du cache réalisme sont servis comme photoréalistes.",
         preuve="GEMINI-REALISME.md ; data/gemini-realism-cache.json (entrées GO + quarantaine)",
         prochain_pas="Faire valider un clip par Nabil avant tout « parfait/sans faute » ; alimenter le cache réalisme en clips GO."),
    dict(id="P09", titre="Audio : loudness / true peak hors cible",
         statut="resolu_prouve", priorite=3,
         cause="Mix sans normalisation mesurée : niveaux variables, crêtes au-dessus du plafond plateforme.",
         solution="Loudnorm 2 passes -14 LUFS / TP -1,5 dBTP / LRA 11 dans le mix pro ; QC mesure loudness et TP et bloque hors cible.",
         preuve="shadowx_audio_pro.py (loudnorm 2 passes) ; tests/test_shadowx_audio_pro.py::test_mix_ducking_loudnorm_silence ; shadowx_qc_video.py seuils TP -1,5",
         prochain_pas="Aucun : revérifier la mesure LUFS/TP sur chaque export livré."),
    dict(id="P10", titre="Export 9:16 en fond flouté (vidéo paysage letterboxée)",
         statut="mitige", priorite=2,
         cause="Source paysage convertie en vertical par fond flouté au lieu d'un vrai cadrage 9:16.",
         solution="Recomposition cache-only en 9:16 natif quand la source le permet ; fond flouté relégué en repli explicite, jamais présenté comme natif.",
         preuve="ANALYSE-RECOMPOSITION.md (recompositions 9:16/1:1 vérifiées) ; exports/analyse-recompose-9x16.mp4",
         prochain_pas="Générer les sources directement en 9:16 (prompt Flow) ; marquer tout export fond-flouté comme tel dans le manifeste."),
    dict(id="P11", titre="Dessin animé basique (pomme flottante, objets sans ancrage)",
         statut="mitige", priorite=2,
         cause="Animation vectorielle locale sans physique ni contact au sol : objets flottants, rendu « très basique » (retour Nabil).",
         solution="QC visuel bloquant (cartes plates, scènes quasi identiques, netteté) + règles apprises ; épisodes dessin animé gardés en local non publiés tant que non validés.",
         preuve="DESSIN-ANIME.md ; tests/test_shadowx_dessin_anime.py ; QC-VISUEL.md",
         prochain_pas="Ancrage au sol + ombre de contact + trajectoires physiques simples dans le moteur, puis validation œil avant publication."),
    dict(id="P12", titre="QC contournable par renommage de fichier",
         statut="mitige", priorite=1,
         cause="Si le QC ne regarde que le nom/extension, renommer un clip NO-GO le fait passer.",
         solution="QC sur le contenu (mesures ffprobe/ffmpeg, sha256 du clip comparé à l'entrée cache) : le renommage ne change ni les mesures ni l'empreinte.",
         preuve="shadowx_cache_recompose.py (digest sha256 vs clip_sha256) ; shadowx_gemini_realism.py (vérification sha256) ; tests/test_shadowx_cache_recompose.py",
         prochain_pas="Test d'attaque dédié : renommer un NO-GO connu et prouver le rejet par empreinte dans la suite de tests."),
    dict(id="P13", titre="Cache : clé de lookup (collisions / mauvais hit)",
         statut="mitige", priorite=2,
         cause="Clé trop lâche = hit sur un clip proche mais faux (mauvais personnage/texte servi).",
         solution="Clé canonique + empreinte sha256 du prompt et du clip ; hit seulement si empreinte conforme, sinon miss/quarantaine.",
         preuve="shadowx_gemini_realism.py prompt_sha256/clip_sha256 ; shadowx_pipeline.py clé pipe- sha256 ; PIPELINE-AUTO.md",
         prochain_pas="Mesurer le taux de hit réel et les faux hits sur 14 jours avant toute promesse de hit production."),
    dict(id="P14", titre="Cache : invalidation (entrée périmée servie)",
         statut="mitige", priorite=2,
         cause="Règle/texte corrigé mais ancienne entrée toujours servie (ex. sous-titre faux déjà en cache).",
         solution="NO-GO en quarantaine jamais servi ; correction = nouvelle entrée, ancienne écartée ; règles apprises appliquées au QC avant rendu.",
         preuve="GENERATION-AUTO.md ; AUTO-LEARN.md ; data/gemini-realism-cache.json",
         prochain_pas="Versionner les entrées par version de règles QC : toute règle nouvelle invalide les GO antérieurs non revérifiés."),
    dict(id="P15", titre="Cache : corruption (fichier/index abîmé)",
         statut="mitige", priorite=2,
         cause="Écriture interrompue ou fichier tronqué : index illisible ou clip corrompu servi tel quel.",
         solution="Fail-closed : règles apprises corrompues rejetées, empreinte sha256 vérifiée avant service, sauvegardes datées de l'index pipeline.",
         preuve="tests/test_shadowx_learn.py::test_load_rules_corrompu_fail_closed ; data/backups/ ; shadowx_cache_recompose.py digest",
         prochain_pas="Écriture atomique (tmp + rename) partout + test de corruption simulée sur index et clip."),
    dict(id="P16", titre="Repli silencieux (fallback qui masque l'échec)",
         statut="mitige", priorite=1,
         cause="Plan Claude : en cas d'échec, le système servait un substitut sans le dire (qualité/texte différents de la demande).",
         solution="Mesure absente = majeur bloquant, inconnu = bloqué/quarantaine, aucun substitut servi sans statut explicite.",
         preuve="tests/test_shadowx_qc_video.py::test_mesure_absente_majeur ; CLAUDE-QC-VIDEO.md (GO = 0 critique, 0 majeur)",
         prochain_pas="Journaliser chaque repli avec raison et l'afficher dans le rapport de rendu ; test : forcer un échec et prouver l'absence de service silencieux."),
    dict(id="P17", titre="Nouveau visage photoréaliste impossible en cache seul",
         statut="limite_honnete", priorite=1,
         cause="Le cache recompose l'existant ; il ne crée pas une identité photoréaliste nouvelle.",
         solution="Assumé et documenté : un nouveau visage doit entrer une fois en GO via Gemini pro/Flow, ensuite seulement le cache le sert.",
         preuve="PERSONNAGES-CACHE.md ; GEMINI-REALISME.md",
         prochain_pas="1 génération Flow par nouveau visage (crédits existants, aucun achat), QC GO, ingestion cache."),
    dict(id="P18", titre="Cinetic : tokens Claude/Codex non inclus",
         statut="limite_honnete", priorite=3,
         cause="Méthode Cinetic extraite en local (MIT) mais les tokens des agents tiers ne font pas partie du pack.",
         solution="Intégration locale sans tokens tiers : tempo/review en QC local, démo motion design QC GO ; aucun token promis ni embarqué.",
         preuve="CINETIC-TEST.md ; THIRD_PARTY.md ; tests/test_shadowx_cinetic.py",
         prochain_pas="Documenter dans le README testeurs que les tokens Claude/Codex restent à la charge de chaque utilisateur."),
    dict(id="P19", titre="Musique tierce : licences par morceau",
         statut="mitige", priorite=2,
         cause="Musique de plateforme tierce : licence non-commerciale ou par morceau, le rendu entier devient non commercial.",
         solution="Manifeste droits par asset : licence NC/inconnue bloque le rendu commercial (règle du mix), musique propre/synthétisée par défaut.",
         preuve="exports/cafe-lumiere/manifest.json (musique-nc bloquée) ; exports/capcut-cleanroom/QC-cleanroom.md ; THIRD_PARTY.md",
         prochain_pas="Bibliothèque musicale 100 % propre (synthèse locale) ; aucun morceau tiers sans licence écrite au manifeste."),
    dict(id="P20", titre="Voix Edge : usage commercial non garanti",
         statut="limite_honnete", priorite=2,
         cause="Edge TTS = service Microsoft non officiel, CGU grises en commercial massif.",
         solution="Manifeste : commercial BLOQUÉ tant que la voix Edge est utilisée ; usage personnel/test seulement, dit explicitement.",
         preuve="exports/cafe-lumiere/QC-cafe-lumiere.md (commercial bloqué, voix Edge) ; exports/all-skills/QC-all-skills.md",
         prochain_pas="Voix de remplacement à licence claire (locale ou service payé sur décision de Nabil) avant toute vente."),
    dict(id="P21", titre="0 utilisateur externe vérifié",
         statut="bloque_externe", priorite=2,
         cause="Partages faits (GitHub/Facebook/groupes) mais aucun testeur externe confirmé à ce jour.",
         solution="Appel testeurs prêt, onboarding et suivi préparés en local ; rien de nouveau publié sans le oui de Nabil.",
         preuve="APPEL-20-TESTEURS.md ; onboarding/SUIVI-TESTEURS.csv ; README-TESTEURS.md",
         prochain_pas="Sur oui de Nabil : relancer l'appel testeurs et compter les retours réels (cible : 1er utilisateur externe vérifié)."),
    dict(id="P22", titre="Grok Build : limite gratuite atteinte",
         statut="bloque_externe", priorite=3,
         cause="Quota gratuit Grok Build épuisé ; upgrade payant proposé, refusé/attente côté Nabil.",
         solution="Contournement gratuit : Antigravity utilisé à la place, aucun paiement.",
         preuve="GROK-BUILD-BRIEF.md ; ANTIGRAVITY-V2.md",
         prochain_pas="Rester sur Antigravity/Flow gratuit ; ne payer Grok que sur ordre explicite de Nabil."),
    dict(id="P23", titre="Gemini : limite vidéo (quota/plan)",
         statut="bloque_externe", priorite=2,
         cause="Génération vidéo Gemini limitée par le plan/quota du compte ; API gratuite = texte seulement.",
         solution="Cache-first : hit GO = coût génération 0 ; miss seulement vers la route gratuite rationnée, jamais d'achat.",
         preuve="GENERATION-AUTO.md ; GEMINI-REALISME.md ; PREUVE-HIT.md",
         prochain_pas="Prioriser les miss à forte valeur quand le quota revient ; mesurer hit/miss réels."),
    dict(id="P24", titre="Flow : crédits insuffisants pour la vague complète",
         statut="bloque_externe", priorite=2,
         cause="Vague clips complète ≈ 200 crédits, soldes quotidiens inférieurs ; achat de crédits interdit par Nabil.",
         solution="Pilotes seulement sur crédits existants, file d'attente jusqu'à réinitialisation, aucun achat.",
         preuve="GENERATION-AUTO.md ; PIPELINE-AUTO.md (jobs en file)",
         prochain_pas="Lancer la vague par lots à chaque réinitialisation de crédits, QC GO clip par clip."),
    dict(id="P25", titre="Hajja / Si Brahim : fichiers non ingérés",
         statut="bloque_externe", priorite=2,
         cause="Fiches personnages créées (Hajja Fatima au registre) mais fichiers sources non ingérés en GO dans le cache ; Si Brahim sans source locale.",
         solution="Fiches prêtes avec bornes dures, requires_cache_face : aucun visage fabriqué, aucune caption mensongère en attendant la source.",
         preuve="data/characters.json (hajja-fatima, requires_cache_face=true) ; PERSONNAGES-CACHE.md",
         prochain_pas="Fournir/générer les clips sources Hajja et Si Brahim, QC GO, puis ingestion cache ; jusque-là statut NO-GO honnête."),
    dict(id="P26", titre="Kardouch : source 720p upscalée",
         statut="mitige", priorite=2,
         cause="Source Kardouch en 720p : upscale vers 1080p/9:16 = netteté inférieure, risque de flou visible.",
         solution="Ingéré QC GO (7,625 s, sous-titres arabes alignés) hors entrées cache réalisme ; pas présenté comme source native HD.",
         preuve="data/characters.json (kardouch) ; PERSONNAGES-CACHE.md ; QC-VISUEL.md (seuil netteté laplacien)",
         prochain_pas="Régénérer Kardouch en 1080p natif sur Flow quand crédits dispo, re-QC, remplacer l'entrée."),
)


class RegistreInvalide(ValueError):
    """Entrée de registre incomplète ou incohérente."""


def valider(problemes=PROBLEMES) -> list[dict]:
    """Garde : rejette tout problème sans statut/cause/solution/preuve.

    - tous les champs présents et non vides ;
    - statut dans la liste fermée, priorité 1..3, id unique ;
    - resolu_prouve exige une preuve citant un test ou un fichier ;
    - mitige/limite_honnete/bloque_externe exigent un prochain pas réel
      (pas « aucun ») : un problème non résolu sans prochain pas est rejeté.
    """
    vus: set[str] = set()
    for p in problemes:
        if not isinstance(p, dict):
            raise RegistreInvalide(f"entrée non-dict : {p!r}")
        for champ in CHAMPS:
            valeur = p.get(champ)
            if valeur is None or (isinstance(valeur, str) and not valeur.strip()):
                raise RegistreInvalide(
                    f"{p.get('id', '?')} : champ « {champ} » manquant/vide")
        if p["id"] in vus:
            raise RegistreInvalide(f"id en double : {p['id']}")
        vus.add(p["id"])
        if p["statut"] not in STATUTS:
            raise RegistreInvalide(f"{p['id']} : statut inconnu {p['statut']!r}")
        if p["priorite"] not in (1, 2, 3):
            raise RegistreInvalide(f"{p['id']} : priorité invalide {p['priorite']!r}")
        if p["statut"] == "resolu_prouve":
            preuve = p["preuve"].lower()
            if "test" not in preuve and "." not in preuve:
                raise RegistreInvalide(
                    f"{p['id']} : résolu sans preuve test/fichier")
        else:
            pas = p["prochain_pas"].strip().lower().rstrip(".")
            if pas in ("aucun", "aucune", "rien", "néant", "neant"):
                raise RegistreInvalide(
                    f"{p['id']} : non résolu sans prochain pas exact")
    return list(problemes)


def resume(problemes=PROBLEMES) -> dict:
    valider(problemes)
    par_statut = Counter(p["statut"] for p in problemes)
    return {
        "total": len(problemes),
        "par_statut": {s: par_statut.get(s, 0) for s in STATUTS},
        "priorite_1_restantes": [p["id"] for p in problemes
                                 if p["priorite"] == 1
                                 and p["statut"] != "resolu_prouve"],
    }


def rendre_markdown(problemes=PROBLEMES) -> str:
    r = resume(problemes)
    lignes = [
        "# ShadowX — Problèmes / Solutions (équipe 7, 2026-12-26)",
        "",
        "Local, 0 €, rien publié. Registre machine-lisible : "
        "`shadowx_problemes_equipe7.py` (garde `valider()` : aucun problème "
        "sans statut/cause/solution ; résolu = preuve test/fichier exigée ; "
        "non résolu = prochain pas exact exigé).",
        "",
        f"**Total : {r['total']} problèmes** — "
        + ", ".join(f"{s} : {n}" for s, n in r["par_statut"].items()) + ".",
        "",
        "Priorités 1 restantes : " + ", ".join(r["priorite_1_restantes"]) + ".",
        "",
    ]
    for p in problemes:
        lignes += [
            f"## {p['id']} — {p['titre']}",
            "",
            f"- **Statut** : {p['statut']} · priorité {p['priorite']}",
            f"- **Cause réelle** : {p['cause']}",
            f"- **Solution appliquée** : {p['solution']}",
            f"- **Preuve** : {p['preuve']}",
            f"- **Prochain pas exact** : {p['prochain_pas']}",
            "",
        ]
    return "\n".join(lignes)


if __name__ == "__main__":
    if "--md" in sys.argv:
        print(rendre_markdown())
    else:
        print(json.dumps(resume(), ensure_ascii=False, indent=2))
