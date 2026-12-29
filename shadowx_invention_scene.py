#!/usr/bin/env python3
"""ShadowX — invention de scènes inconnues (29 déc. 2026).

Problème corrigé : `shadowx_new_video.parse_prompt()` retombe EN SILENCE
sur ville/marche quand le prompt demande un lieu/action qu'il ne connaît
pas (ex. « sous-marin » -> ville). C'est un défaut : la vidéo produite ne
montre pas ce qui a été demandé, sans le dire.

Ce module (nouveau, autonome, stdlib seule, CPU, 0 €) se place AVANT le
moteur et raisonne explicitement :

1. **Détection** FR/EN/AR (lexique + heuristique) : lieux/actions connus
   du moteur local, concepts inconnus catalogués (sous-marin, volcan,
   station spatiale…), entités/actions inconnues, et heuristique
   prépositionnelle (« dans un observatoire », « in a greenhouse »,
   « في … ») pour les lieux hors catalogue.
2. **Invention raisonnée** : un SceneSpec complet (lieu, milieu, entités,
   actions, palette, caméra, règles de logique de scène déduites du
   milieu : sous l'eau -> respiration/bulles/pas de feu, véhicule ->
   pilote visible mains aux commandes, espace -> combinaison/apesanteur,
   lieu peuplé -> gens visibles…).
3. **Décision honnête, jamais de fallback silencieux** :
   `generer_local_pictural` / `router_L3_photorealiste`
   (Gemini/Flow/Kaggle) / `refuser_motive`. Si c'est inconnu, le message
   le DIT et propose la scène inventée ; ville/plage ne sont jamais
   substituées en douce.
4. **Auto-apprentissage** : chaque invention (et chaque refus = leçon)
   est journalisée dans `data/inventions-scenes.jsonl` — hash du prompt
   seulement, JAMAIS le prompt brut. Même concept revu = réutilisation
   du savoir avec variation (jamais la même scène recopiée) ; rejets
   répétés = confiance baissée puis routage L3 au lieu de répéter le
   local rejeté.

CLI :
    python3 shadowx_invention_scene.py analyser "un sous-marin …"
    python3 shadowx_invention_scene.py analyser --json "…"
    python3 shadowx_invention_scene.py inventions
    python3 shadowx_invention_scene.py rejeter sous_marin "trop plat"
    python3 shadowx_invention_scene.py doctor

Exit code `analyser` : 0 si génération/routage, 2 si refus motivé.
Rien n'est généré ni publié ici : ce module décide et spécifie, le
moteur local ou le L3 exécutent ensuite. paid=false.
"""
import argparse
import hashlib
import json
import re
import sys
import unicodedata
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
JOURNAL_DEFAUT = ROOT / "data" / "inventions-scenes.jsonl"
SOURCE_MOTEUR = ROOT / "shadowx_new_video.py"

# ------------------------------------------------------------- connu local
# Copie lecture des déclencheurs de shadowx_new_video.LOCATIONS/ACTIONS
# (importer le moteur tirerait PIL/numpy ; `doctor` vérifie la synchro
# des clés par lecture du fichier source).
LIEUX_CONNUS = {
    "plage": ["plage", "beach", "mer", "sea", "ocean", "sable",
              "شاطئ", "بحر"],
    "ville": ["ville", "city", "rue", "street", "urbain", "مدينة"],
    "foret": ["foret", "forest", "bois", "jungle", "غابة"],
    "desert": ["desert", "dunes", "sahara", "صحراء"],
    "montagne": ["montagne", "mountain", "sommet", "neige", "snow",
                 "جبل"],
    "route": ["route", "voiture", "car", "autoroute", "سيارة"],
    "bibliotheque": ["bibliotheque", "library", "livres", "books",
                     "مكتبة"],
    "souk": ["souk", "bazaar", "bazar", "medina", "etal", "etals",
             "epices", "spices", "market", "marketplace", "au marche",
             "سوق"],
    "cafe": ["cafe", "coffee", "bistrot", "terrasse", "مقهى"],
    "cuisine": ["cuisine", "kitchen", "maison", "house", "home",
                "frigo", "riad", "مطبخ", "منزل"],
}
ACTIONS_CONNUES = {
    "combat": ["combat", "fight", "bagarre", "karate", "boxe",
               "boxing", "mma", "قتال"],
    "danse": ["danse", "dance", "dancing", "رقص"],
    "marche": ["marche", "walk", "walking", "promenade", "مشي"],
    "conduite": ["conduite", "drive", "driving", "volant", "قيادة"],
    "salut": ["salut", "hello", "bonjour", "salue", "wave"],
    "course": ["course", "courir", "court", "sprint", "running",
               "run", "jogging", "جري", "يركض"],
    "lecture": ["lecture", "lire", "lit", "reading", "read", "assis",
                "assise", "sitting", "livre", "book", "يقرأ"],
    "nage": ["nage", "nager", "nageant", "swim", "swimming",
             "plongee", "diving", "snorkeling", "snorkel"],
}
LIEUX_PEUPLES_CONNUS = ("souk", "cafe", "ville", "plage")
PALETTES_CONNUES = {
    "plage": ["#f2d492", "#3fa7c4", "#1d6f8e", "#fff3d6"],
    "ville": ["#8d99ae", "#2b2d42", "#ef8354", "#edf2f4"],
    "foret": ["#2d6a4f", "#40916c", "#b7e4c7", "#081c15"],
    "desert": ["#e9c46a", "#f4a261", "#bc6c25", "#fefae0"],
    "montagne": ["#caf0f8", "#0077b6", "#03045e", "#ffffff"],
    "route": ["#495057", "#212529", "#f8f9fa", "#e63946"],
    "bibliotheque": ["#6f4e37", "#b08968", "#ede0d4", "#1b263b"],
    "souk": ["#c75146", "#e9c46a", "#7f4f24", "#fefae0"],
    "cafe": ["#7f5539", "#ddb892", "#ede0d4", "#582f0e"],
    "cuisine": ["#f1fa8c", "#e07a5f", "#3d405b", "#f4f1de"],
}

# ------------------------------------------------- concepts inventables
# complexite = difficulté picturale locale (0 simple .. 1 très dur) ;
# >= 0.72 -> routage L3 plutôt qu'un local raté.
def _c(declencheurs, lieu, milieu, entites, actions, palette, camera,
       complexite, foule=False, vehicule=False):
    return {"declencheurs": declencheurs, "lieu": lieu,
            "milieu": milieu, "entites": entites, "actions": actions,
            "palette": palette, "camera": camera,
            "complexite": complexite, "foule": foule,
            "vehicule": vehicule}


CONCEPTS = {
    "sous_marin": _c(
        ["sous-marin", "sous marin", "submarine", "bathyscaphe",
         "غواصة"],
        "intérieur et hublots d'un sous-marin en plongée", "sous_eau",
        ["sous-marin", "pilote aux commandes", "poissons", "bulles"],
        ["navigation lente", "observation par le hublot"],
        ["#062a3a", "#0e5a73", "#37b6c9", "#ffd166"],
        "travelling latéral lent, reflets d'eau sur la coque",
        0.55, vehicule=True),
    "volcan": _c(
        ["volcan", "volcano", "lave", "lava", "eruption", "بركان",
         "حمم"],
        "flanc d'un volcan en éruption, coulée de lave", "volcanique",
        ["volcan", "coulée de lave", "panache de fumée",
         "randonneur à distance de sécurité"],
        ["observation", "recul prudent"],
        ["#1a0f0a", "#8c2f0e", "#f4600c", "#ffd23f"],
        "plan large puis recul lent (drone), lave en contrebas",
        0.50),
    "station_spatiale": _c(
        ["station spatiale", "space station", "iss", "orbite",
         "orbit", "محطة فضائية", "محطة الفضاء"],
        "station spatiale en orbite, Terre par le hublot", "spatial",
        ["station spatiale", "astronaute en combinaison", "Terre",
         "étoiles"],
        ["flottement en apesanteur", "observation de la Terre"],
        ["#050914", "#16264d", "#7fb2e5", "#f4f6fb"],
        "orbite lente autour du module, Terre en arrière-plan",
        0.90, vehicule=True),
    "grotte": _c(
        ["grotte", "cave", "caverne", "cavern", "كهف"],
        "grotte de stalactites éclairée à la lampe", "souterrain",
        ["stalactites", "explorateur avec lampe", "chauves-souris"],
        ["exploration prudente"],
        ["#14100c", "#4a3b2a", "#c9a86a", "#ffe8b3"],
        "avancée lente, faisceau de lampe qui révèle les parois",
        0.50),
    "cascade": _c(
        ["cascade", "waterfall", "شلال"],
        "cascade dans une gorge verdoyante", "aquatique_surface",
        ["cascade", "brume d'eau", "roches mouillées", "arc-en-ciel"],
        ["observation", "approche du bassin"],
        ["#0b3d4a", "#2a9d8f", "#a8dadc", "#f1faee"],
        "panoramique vertical suivant la chute d'eau",
        0.45),
    "chateau": _c(
        ["chateau", "castle", "forteresse", "fortress", "قلعة"],
        "château médiéval sur une colline", "historique",
        ["château", "tours", "drapeaux", "chevalier"],
        ["approche à cheval", "garde aux créneaux"],
        ["#3d405b", "#8d99ae", "#e07a5f", "#f4f1de"],
        "plan large en contre-plongée, approche lente",
        0.55),
    "train": _c(
        ["train", "locomotive", "wagon", "gare", "station de train",
         "قطار"],
        "train traversant un paysage, conducteur en cabine",
        "vehicule_terrestre",
        ["train", "conducteur visible en cabine", "passagers",
         "rails"],
        ["voyage", "défilement du paysage"],
        ["#22333b", "#5e503f", "#c6ac8f", "#eae0d5"],
        "travelling parallèle au train, paysage en parallaxe",
        0.60, foule=True, vehicule=True),
    "avion": _c(
        ["avion", "airplane", "plane", "cockpit", "aeroport",
         "airport", "طائرة", "مطار"],
        "avion en vol au-dessus des nuages, pilote en cockpit",
        "aerien",
        ["avion", "pilote aux commandes", "nuages", "hublots"],
        ["vol", "pilotage"],
        ["#0a2540", "#4a90d9", "#cfe8ff", "#ffffff"],
        "plan extérieur sur l'aile puis cockpit, nuages en dessous",
        0.75, vehicule=True),
    "bateau": _c(
        ["bateau", "voilier", "sailboat", "navire", "ship", "port",
         "harbor", "قارب", "سفينة", "ميناء"],
        "voilier sur l'eau, équipage à bord", "aquatique_surface",
        ["voilier", "capitaine à la barre", "voiles", "vagues"],
        ["navigation à la voile"],
        ["#073b4c", "#118ab2", "#ffd166", "#ffffff"],
        "travelling au ras de l'eau, voiles gonflées par le vent",
        0.55, vehicule=True),
    "phare": _c(
        ["phare", "lighthouse", "منارة"],
        "phare sur des rochers battus par les vagues",
        "aquatique_surface",
        ["phare", "faisceau lumineux", "vagues", "gardien"],
        ["balayage du faisceau", "veille"],
        ["#14213d", "#fca311", "#e5e5e5", "#ffffff"],
        "plan large fixe, faisceau qui balaie la nuit",
        0.40),
    "aquarium": _c(
        ["aquarium", "حوض سمك"],
        "grand aquarium, visiteur devant la vitre", "sous_eau_vitre",
        ["raies", "requins", "visiteur", "vitre immense"],
        ["observation", "nage des animaux derrière la vitre"],
        ["#032b3f", "#0e7c9c", "#7fd1e8", "#eafcff"],
        "plan du visiteur en silhouette devant la vitre bleue",
        0.55, foule=True),
    "stade": _c(
        ["stade", "stadium", "match de foot", "football match",
         "ملعب"],
        "stade plein pendant un match", "interieur_public",
        ["joueurs", "ballon", "foule en tribunes", "projecteurs"],
        ["match", "course après le ballon"],
        ["#1b4332", "#2d6a4f", "#ffffff", "#ffd60a"],
        "plan large des tribunes puis suivi du ballon",
        0.70, foule=True),
    "cirque": _c(
        ["cirque", "circus", "chapiteau", "سيرك"],
        "piste de cirque sous chapiteau", "spectacle",
        ["acrobates", "jongleur", "public", "projecteurs"],
        ["acrobaties", "jonglage"],
        ["#590d22", "#c9184a", "#ffb703", "#fff0f3"],
        "plan large de la piste, projecteurs en faisceaux",
        0.70, foule=True),
    "ecole": _c(
        ["ecole", "school", "classe", "classroom", "مدرسة"],
        "salle de classe lumineuse", "interieur_public",
        ["élèves", "enseignante", "tableau", "bureaux"],
        ["leçon", "lever la main"],
        ["#f4f1de", "#e07a5f", "#3d405b", "#81b29a"],
        "plan d'ensemble de la classe, lumière de fenêtre",
        0.50, foule=True),
    "ferme": _c(
        ["ferme", "farm", "grange", "barn", "مزرعة"],
        "ferme avec grange et animaux", "rural",
        ["grange", "vaches", "poules", "fermier"],
        ["nourrir les animaux", "traversée de la cour"],
        ["#606c38", "#dda15e", "#bc6c25", "#fefae0"],
        "plan large doré, animaux au premier plan",
        0.45),
    "zoo": _c(
        ["zoo", "حديقة حيوان"],
        "zoo, enclos d'animaux et visiteurs", "rural",
        ["éléphant", "girafe", "visiteurs", "enclos"],
        ["observation des animaux"],
        ["#386641", "#6a994e", "#f2e8cf", "#bc4749"],
        "plan visiteur puis animal derrière la barrière",
        0.55, foule=True),
    "banquise": _c(
        ["banquise", "iceberg", "pole nord", "north pole", "pingouin",
         "penguin", "ours polaire", "polar bear", "جليد"],
        "banquise et icebergs sous un ciel pâle", "polaire",
        ["icebergs", "pingouins", "eau glacée"],
        ["glisse", "plongeon des pingouins"],
        ["#caf0f8", "#90e0ef", "#0077b6", "#ffffff"],
        "plan large glissant sur la glace, reflets bleus",
        0.50),
    "savane": _c(
        ["savane", "savanna", "safari", "lion", "elephant",
         "girafe", "giraffe", "سافانا"],
        "savane au coucher du soleil, acacias", "tropical_sec",
        ["acacia", "éléphants", "herbes hautes"],
        ["marche des animaux", "observation"],
        ["#bc6c25", "#dda15e", "#606c38", "#fefae0"],
        "plan très large, silhouettes sur ciel orange",
        0.50),
    "pyramide": _c(
        ["pyramide", "pyramid", "egypte", "egypt", "pharaon",
         "هرم", "مصر"],
        "pyramides dans le désert doré", "historique",
        ["pyramides", "sphinx", "chameaux", "sable"],
        ["approche en caravane"],
        ["#e9c46a", "#f4a261", "#9c6644", "#fefae0"],
        "plan large rasant, ombres longues",
        0.45),
    "temple_ruines": _c(
        ["temple", "ruines", "ruins", "معبد", "أطلال"],
        "temple ancien en ruines envahi de végétation", "historique",
        ["colonnes", "lianes", "explorateur", "rayons de lumière"],
        ["exploration"],
        ["#283618", "#606c38", "#dda15e", "#fefae0"],
        "avancée lente entre les colonnes",
        0.55),
    "piscine": _c(
        ["piscine", "pool", "swimming pool", "مسبح"],
        "piscine turquoise, nageurs", "aquatique_surface",
        ["bassin", "nageurs", "transats", "parasols"],
        ["nage", "plongeon"],
        ["#00b4d8", "#90e0ef", "#caf0f8", "#ffffff"],
        "plan au ras de l'eau, éclaboussures en lumière",
        0.45, foule=True),
    "piste_ski": _c(
        ["ski", "skieur", "skier", "piste de ski", "تزلج"],
        "piste de ski enneigée entre sapins", "polaire",
        ["skieur en tenue chaude", "sapins enneigés", "télésiège"],
        ["descente à ski"],
        ["#caf0f8", "#ffffff", "#0077b6", "#e63946"],
        "suivi latéral de la descente, neige projetée",
        0.55),
    "cabane_arbre": _c(
        ["cabane dans l'arbre", "treehouse", "cabane", "كوخ"],
        "cabane perchée dans un grand arbre", "rural",
        ["cabane en bois", "échelle de corde", "enfant"],
        ["montée à l'échelle", "observation depuis la cabane"],
        ["#386641", "#a7c957", "#bc6c25", "#f2e8cf"],
        "contre-plongée vers la cabane, feuilles en premier plan",
        0.45),
    "laboratoire": _c(
        ["laboratoire", "laboratory", "labo", "scientifique",
         "scientist", "مختبر"],
        "laboratoire, scientifique en blouse", "interieur_public",
        ["fioles colorées", "scientifique en blouse", "microscope"],
        ["expérience", "observation au microscope"],
        ["#14213d", "#4361ee", "#4cc9f0", "#f1faee"],
        "plan moyen, fioles en premier plan flou",
        0.55),
    "musee": _c(
        ["musee", "museum", "galerie d'art", "متحف"],
        "musée, visiteur devant une grande œuvre",
        "interieur_public",
        ["grande toile", "visiteur", "colonnes", "spot de lumière"],
        ["observation de l'œuvre"],
        ["#f4f1de", "#3d405b", "#e07a5f", "#81b29a"],
        "plan de dos du visiteur face à l'œuvre éclairée",
        0.45, foule=True),
    "theatre": _c(
        ["theatre", "theater", "scene de theatre", "مسرح"],
        "scène de théâtre, rideau rouge", "spectacle",
        ["acteurs", "rideau rouge", "public", "projecteurs"],
        ["jeu sur scène", "salut final"],
        ["#370617", "#9d0208", "#faa307", "#fff3d6"],
        "plan depuis la salle, scène en pleine lumière",
        0.55, foule=True),
    "hopital": _c(
        ["hopital", "hospital", "medecin", "doctor", "مستشفى"],
        "couloir d'hôpital lumineux", "interieur_public",
        ["médecin en blouse", "brancard", "signalétique sans texte"],
        ["marche rapide", "soin"],
        ["#eaf6f6", "#66d9e8", "#1971c2", "#ffffff"],
        "travelling arrière dans le couloir",
        0.55, foule=True),
    "mine_tunnel": _c(
        ["mine", "tunnel", "galerie souterraine", "منجم", "نفق"],
        "galerie de mine, wagonnets et lampes", "souterrain",
        ["mineur casqué", "wagonnet", "rails", "lampes"],
        ["poussée du wagonnet", "exploration"],
        ["#1c1917", "#57534e", "#f59e0b", "#fef3c7"],
        "avancée dans la galerie, lampes en enfilade",
        0.55, vehicule=True),
    "ile": _c(
        ["ile deserte", "desert island", "ile tropicale",
         "tropical island", "جزيرة"],
        "île tropicale, palmiers et lagon", "tropical",
        ["palmiers", "lagon turquoise", "naufragé", "sable blanc"],
        ["exploration de l'île"],
        ["#06d6a0", "#118ab2", "#ffd166", "#ffffff"],
        "plan large de l'île, lagon au premier plan",
        0.45),
    "canyon": _c(
        ["canyon", "gorge", "وادي"],
        "canyon de roche rouge, rivière au fond", "montagneux",
        ["parois rouges", "rivière", "aigle"],
        ["survol", "observation depuis le bord"],
        ["#9d0208", "#dc2f02", "#faa307", "#fefae0"],
        "plan très large, rivière en contrebas",
        0.45),
    "jardin": _c(
        ["jardin", "garden", "fleurs", "flowers", "حديقة"],
        "jardin fleuri avec fontaine", "rural",
        ["parterres de fleurs", "fontaine", "papillons"],
        ["promenade", "arrosage"],
        ["#386641", "#f72585", "#ffd60a", "#f2e8cf"],
        "avancée lente dans l'allée fleurie",
        0.40),
}

# Actions / entités hors moteur local (détection d'inconnu).
ACTIONS_INCONNUES = {
    "plonger": ["plonger", "plongeon", "dive", "غوص", "يغوص"],
    "voler": ["voler", "vole", "fly", "flying", "يطير", "طيران"],
    "grimper": ["grimper", "grimpe", "climb", "climbing", "تسلق"],
    "skier": ["skier", "skiing"],
    "pagayer": ["pagayer", "ramer", "paddle", "rowing", "تجديف"],
    "pecher": ["pecher", "peche", "fishing", "صيد"],
    "cuisiner": ["cuisiner", "cooking", "طبخ"],
    "chanter": ["chanter", "chante", "sing", "singing", "يغني"],
    "jouer_musique": ["guitare", "guitar", "piano", "violon",
                      "violin", "قيثارة"],
    "peindre": ["peindre", "peint", "painting", "يرسم"],
    "construire": ["construire", "construit", "building", "بناء"],
    "piloter": ["piloter", "pilote", "pilot", "قيادة طائرة"],
    "explorer": ["explorer", "exploration", "explore", "exploring",
                 "استكشاف"],
    "surfer": ["surfer", "surf", "surfing", "ركوب الأمواج"],
    "sauter": ["sauter", "saute", "jump", "jumping", "يقفز"],
    "flotter": ["flotter", "flotte", "float", "floating", "يطفو"],
}
ENTITES_INCONNUES = {
    "dragon": ["dragon", "تنين"],
    "robot": ["robot", "روبوت"],
    "cheval": ["cheval", "horse", "حصان"],
    "chien": ["chien", "dog", "كلب"],
    "chat": ["chat", "cat", "قط"],
    "baleine": ["baleine", "whale", "حوت"],
    "requin": ["requin", "shark", "قرش"],
    "poisson": ["poisson", "fish", "سمكة", "سمك"],
    "oiseau": ["oiseau", "bird", "طائر"],
    "astronaute": ["astronaute", "astronaut", "رائد فضاء"],
    "pirate": ["pirate", "قرصان"],
    "chevalier": ["chevalier", "knight", "فارس"],
    "princesse": ["princesse", "princess", "أميرة"],
    "sorcier": ["sorcier", "wizard", "ساحر"],
    "extraterrestre": ["extraterrestre", "alien", "فضائي"],
    "dinosaure": ["dinosaure", "dinosaur", "ديناصور"],
    "elephant": ["elephant", "فيل"],
    "lion": ["lion", "أسد"],
    "enfant": ["enfant", "child", "kid", "طفل"],
    "femme": ["femme", "woman", "امرأة"],
    "homme": ["homme", "man", "رجل"],
}
FANTASTIQUES = ("dragon", "dinosaure", "extraterrestre", "sorcier",
                "robot")

# Règles de logique déduites du milieu (raisonnement, pas décoration).
REGLES_MILIEU = {
    "sous_eau": [
        "respiration assurée et visible : équipement de plongée ou "
        "habitacle étanche, bulles qui remontent",
        "aucun feu ouvert sous l'eau",
        "lumière filtrée bleue, mouvements ralentis, particules en "
        "suspension",
        "faune aquatique cohérente avec la profondeur"],
    "sous_eau_vitre": [
        "animaux derrière la vitre, visiteur au sec côté salle",
        "reflets bleus sur le visiteur, aucun contact direct"],
    "spatial": [
        "combinaison et casque si extérieur ; en intérieur, "
        "apesanteur visible (objets flottants, cheveux en l'air)",
        "aucun feu ouvert ni respiration sans casque dehors",
        "Terre/étoiles cohérentes, silence à l'extérieur du module"],
    "volcanique": [
        "fumée et lumière chaude sur la lave, cendres dans l'air",
        "personnages à distance de sécurité, jamais sur la coulée",
        "pas de neige/glace au contact de la lave"],
    "souterrain": [
        "source de lumière visible (lampe, torche) : pas de jour "
        "sans ouverture",
        "parois humides, écho, plafond bas lisible"],
    "aerien": [
        "pilote visible aux commandes si véhicule en vol",
        "nuages sous l'appareil, vent et inclinaison cohérents"],
    "vehicule_terrestre": [
        "conducteur visible aux commandes, mains dessus",
        "passagers assis, défilement du paysage cohérent avec la "
        "vitesse"],
    "aquatique_surface": [
        "eau, vagues et reflets cohérents ; équipage/personnes "
        "visibles si bateau habité",
        "personne dans l'eau = nageur équipé ou baigneur, pas "
        "habillé sec debout sur l'eau"],
    "interieur_public": [
        "lieu peuplé : gens visibles, jamais une salle publique vide",
        "lumière intérieure avec source visible (fenêtres, lampes)"],
    "spectacle": [
        "public visible face à la scène/piste",
        "projecteurs avec source visible, pas de lumière sans cause"],
    "polaire": [
        "vêtements chauds, souffle visible, glace/neige cohérentes",
        "pas de tenue d'été sur la banquise"],
    "historique": [
        "aucun objet moderne (téléphone, voiture, néon) sauf demande "
        "explicite",
        "matériaux d'époque : pierre, bois, tissu"],
    "rural": ["animaux dans leur habitat, clôtures/enclos lisibles",
              "lumière naturelle, saison cohérente"],
    "tropical": ["végétation dense, lumière forte, ombres nettes"],
    "tropical_sec": ["herbes sèches, poussière dorée, acacias"],
    "montagneux": ["relief et profondeur lisibles, air clair",
                   "tenue adaptée à l'altitude"],
    "inconnu": ["un seul lieu lisible, pas de mélange de décors",
                "personnage avec un but visible, action puis "
                "conséquence"],
}
REGLES_UNIVERSELLES = [
    "aucun logo, plaque ou texte de marque lisible",
    "aucun fondu d'ouverture : première image pleine et lumineuse",
    "anatomie/mains/visage sans déformation ; récit but -> action "
    "-> conséquence",
]

_PHOTOREEL = ["photorealiste", "photoréaliste", "photo realiste",
              "realiste", "réaliste", "photorealistic", "realistic",
              "vraie photo", "real photo", "comme un vrai film",
              "واقعي"]
_NEG = (" sans ", " pas de ", " aucun", " no ", " not ", " never ",
        "بدون ", "لا ")


def _norm(s):
    s = unicodedata.normalize("NFKD", (s or "").lower())
    return "".join(c for c in s if not unicodedata.combining(c))


def _hits(p, words):
    """Occurrences en mots entiers, mentions niées exclues (même
    principe que le moteur local : « sans combat » ne compte pas)."""
    out = []
    for w in words:
        w = _norm(w)
        # pluriel FR/EN toléré : baleines, poissons, cars…
        pluriel = r"[sx]?" if re.fullmatch(r"[a-z0-9 \-']+", w) else ""
        # frontières aussi arabes (فضائية != فضائي), mais préfixes
        # ال/و/بال/لل attachés tolérés (المحطة, والحوت)
        for m in re.finditer(
                r"(?<![a-z0-9\u0600-\u06FF])(?:ال|وال|بال|لل|و)?"
                + re.escape(w) + pluriel
                + r"(?![a-z0-9\u0600-\u06FF])", p):
            clause = re.split(r"[,;:.!?\n]",
                              p[max(0, m.start() - 32):m.start()])[-1]
            padded = " " + clause
            # négation seulement si elle vise CE mot (<= 1 mot entre
            # elle et le déclencheur) : « sans casque dans l'espace »
            # nie le casque, pas l'espace.
            nie = False
            for n in _NEG:
                i = padded.rfind(n)
                if i >= 0 and len(padded[i + len(n):].split()) <= 1:
                    nie = True
                    break
            if nie:
                continue
            out.append(m.start())
    return out


def _detect(p, table):
    return [k for k, words in table.items() if _hits(p, words)]


def _langue(prompt, p):
    if re.search(r"[\u0600-\u06FF]", prompt or ""):
        return "ar"
    en = len(_hits(p, ["the", "a", "in", "on", "with", "and", "of",
                       "woman", "man", "walking"]))
    fr = len(_hits(p, ["le", "la", "les", "un", "une", "dans", "avec",
                       "et", "femme", "homme", "sur"]))
    return "en" if en > fr else "fr"


# ------------------------------------------------------- heuristique lieu
_PREP = (r"(?:dans|au|aux|a la|a l'|sur|sous|devant|pres de|"
         r"in|at|on|under|inside|near|في|على|تحت|داخل|أمام)")
_ART = r"(?:un|une|le|la|les|l'|des|du|a|an|the)?\s*"
_STOP = {"matin", "soir", "nuit", "jour", "coucher", "soleil",
         "moment", "video", "scene", "plan", "style", "fond",
         "premier", "camera", "lumiere", "air", "eau", "mer",
         "ciel", "terre", "main", "tete", "dos", "bord", "milieu",
         "centre", "loin", "pres", "haut", "bas", "gauche",
         "droite", "avant", "arriere", "face", "cote"}
_MOTS_CONNUS = set()
for _t in (LIEUX_CONNUS, ACTIONS_CONNUES, ACTIONS_INCONNUES,
           ENTITES_INCONNUES):
    for _ws in _t.values():
        _MOTS_CONNUS.update(_norm(w) for w in _ws)
for _cpt in CONCEPTS.values():
    _MOTS_CONNUS.update(_norm(w) for w in _cpt["declencheurs"])


def _lieu_heuristique(p):
    """« dans un observatoire » -> observatoire, même hors catalogue."""
    for m in re.finditer(_PREP + r"\s+" + _ART +
                         r"([a-z][a-z\-]{2,}(?:\s+[a-z][a-z\-]{2,})?)",
                         p):
        cand = m.group(1).strip()
        mots = cand.split()
        if mots[0] in _STOP or cand in _MOTS_CONNUS:
            continue
        if mots[0] in _MOTS_CONNUS:
            continue
        # garde le nom seul si le 2e mot est un adjectif inconnu utile
        return cand
    return None


def _milieu_devine(p, lieu):
    indices = [
        ("sous_eau", ["sous l'eau", "underwater", "profondeur",
                      "abysses", "تحت الماء"]),
        ("spatial", ["espace", "space", "planete", "lune", "moon",
                     "فضاء", "قمر"]),
        ("souterrain", ["souterrain", "underground", "caverne"]),
        ("tropical", ["tropical", "tropicale", "serre", "jungle",
                      "palmiers"]),
        ("polaire", ["glace", "neige", "polaire", "froid", "ice"]),
        ("volcanique", ["lave", "feu", "braise", "lava"]),
        ("aerien", ["ciel", "nuages", "volant", "sky", "clouds"]),
        ("aquatique_surface", ["lac", "riviere", "fleuve", "lake",
                               "river"]),
        ("historique", ["ancien", "ancienne", "medieval", "ruine"]),
        ("interieur_public", ["salle", "hall", "interieur",
                              "inside"]),
    ]
    for milieu, mots in indices:
        if _hits(p, mots) or (lieu and _hits(_norm(lieu), mots)):
            return milieu
    return "inconnu"


_PALETTES_MILIEU = {
    "sous_eau": ["#062a3a", "#0e5a73", "#37b6c9", "#ffd166"],
    "spatial": ["#050914", "#16264d", "#7fb2e5", "#f4f6fb"],
    "souterrain": ["#14100c", "#4a3b2a", "#c9a86a", "#ffe8b3"],
    "tropical": ["#14532d", "#22c55e", "#facc15", "#fef9c3"],
    "polaire": ["#caf0f8", "#90e0ef", "#0077b6", "#ffffff"],
    "volcanique": ["#1a0f0a", "#8c2f0e", "#f4600c", "#ffd23f"],
    "aerien": ["#0a2540", "#4a90d9", "#cfe8ff", "#ffffff"],
    "aquatique_surface": ["#073b4c", "#118ab2", "#ffd166", "#ffffff"],
    "historique": ["#3d405b", "#8d99ae", "#e07a5f", "#f4f1de"],
    "interieur_public": ["#f4f1de", "#e07a5f", "#3d405b", "#81b29a"],
    "inconnu": ["#334155", "#64748b", "#f59e0b", "#f8fafc"],
}


# ---------------------------------------------------------- contradictions
def _contradictions(p, concepts, lieux_connus):
    """Contradictions bloquantes : on refuse motivé plutôt que de
    fabriquer une scène impossible ou de la remplacer en silence.
    Ce qui est réparable (équipement manquant non nié) devient une
    règle de scène, pas un refus."""
    out = []

    def add(code, detail):
        out.append({"code": code, "detail": detail, "bloquant": True})

    sous_eau = ("sous_marin" in concepts or "aquarium" in concepts
                or bool(_hits(p, ["sous l'eau", "underwater",
                                  "تحت الماء"])))
    espace = ("station_spatiale" in concepts
              or bool(_hits(p, ["espace", "space", "فضاء"])))
    feu = bool(_hits(p, ["feu", "fire", "flamme", "flame", "نار"]))
    if feu and sous_eau:
        add("feu_sous_eau", "feu ouvert sous l'eau : physiquement "
            "impossible sans enceinte étanche déclarée")
    if espace and _hits(p, ["sans casque", "sans combinaison",
                            "sans equipement", "no helmet",
                            "no suit", "بدون خوذة"]):
        add("espace_sans_protection",
            "respirer/sortir dans l'espace sans casque ni "
            "combinaison : impossible")
    if sous_eau and _hits(p, ["sans equipement", "sans masque",
                              "respire sous l'eau",
                              "breathing underwater",
                              "يتنفس تحت الماء"]):
        add("respiration_sous_eau_sans_equipement",
            "humain respirant sous l'eau sans équipement : "
            "impossible (ajouter masque/bouteille ou habitacle)")
    if _hits(p, ["plein jour", "midday", "soleil haut"]) and \
            _hits(p, ["minuit", "midnight", "etoiles visibles",
                      "stars visible", "منتصف الليل"]):
        add("jour_et_minuit", "plein jour et minuit/étoiles "
            "visibles dans la même scène")
    if "sous_marin" in concepts and "desert" in lieux_connus:
        add("vehicule_aquatique_hors_eau",
            "sous-marin naviguant dans un désert sec : pas d'eau, "
            "pas de navigation")
    if "bateau" in concepts and "desert" in lieux_connus and \
            not _hits(p, ["oasis", "lac", "riviere"]):
        add("bateau_dans_desert",
            "bateau naviguant dans le désert sans eau déclarée")
    poisson = bool(_hits(p, ["poisson", "fish", "سمكة"]))
    if poisson and _hits(p, ["conduit", "conduire", "pilote",
                             "drives", "driving", "marche sur",
                             "walks on"]) and not _hits(
            p, ["aquarium", "bulle", "bubble", "dessin anime",
                "cartoon", "fantaisie", "fantasy"]):
        add("poisson_hors_eau_actif",
            "poisson qui conduit/marche hors de l'eau sans bulle, "
            "aquarium ni fantaisie déclarée : il ne respire pas")
    if _hits(p, ["neige", "snow", "glace", "ice"]) and \
            "volcan" in concepts and _hits(p, ["lave", "lava",
                                               "eruption"]):
        add("neige_sur_lave", "neige/glace au contact d'une coulée "
            "de lave en éruption dans la même scène")
    if _hits(p, ["pluie", "rain", "neige", "snow"]) and _hits(
            p, ["a l'interieur", "inside", "dans la maison",
                "dans la cuisine", "dans la bibliotheque",
                "indoors"]):
        add("meteo_interieur", "pluie/neige à l'intérieur sans "
            "ouverture ni cause déclarée")
    if _hits(p, ["sans pilote", "sans conducteur", "sans chauffeur",
                 "no driver", "driverless", "toute seule sans",
                 "بدون سائق"]) and _hits(
            p, ["voiture", "car", "avion", "plane", "train",
                "sous-marin", "bateau", "سيارة", "طائرة"]):
        add("vehicule_sans_pilote",
            "véhicule en mouvement sans pilote visible : défaut "
            "Vol.14, interdit chez ShadowX")
    if _hits(p, ["mort", "dead", "décédé"]) and _hits(
            p, ["parle", "speaks", "discute", "chante"]):
        add("mort_qui_parle", "personnage mort qui parle sans "
            "fantôme/souvenir déclaré")
    if _hits(p, ["invisible"]) and _hits(
            p, ["reflet", "reflection", "ombre visible"]):
        add("invisible_avec_reflet",
            "personnage invisible avec reflet/ombre visible")
    return out


# -------------------------------------------------------------- journal
def _lire_journal(journal_path):
    path = Path(journal_path)
    if not path.exists():
        return []
    lignes = []
    for ligne in path.read_text(encoding="utf-8").splitlines():
        ligne = ligne.strip()
        if not ligne:
            continue
        try:
            lignes.append(json.loads(ligne))
        except json.JSONDecodeError:
            continue  # ligne corrompue ignorée, doctor le signale
    return lignes


def _ecrire_journal(journal_path, entree):
    path = Path(journal_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(entree, ensure_ascii=False) + "\n")


def marquer_rejet(concept, raison, journal_path=JOURNAL_DEFAUT):
    """Leçon d'apprentissage : un concept rejeté (par Nabil/QC) ne
    sera pas reproposé tel quel — confiance baissée, puis L3."""
    entree = {"ts": datetime.now(timezone.utc).isoformat(),
              "type": "lecon_rejet", "concept": concept,
              "raison": str(raison)[:200]}
    _ecrire_journal(journal_path, entree)
    return entree


def inventions(journal_path=JOURNAL_DEFAUT):
    """Résumé du journal : concepts inventés, décisions, leçons."""
    lignes = _lire_journal(journal_path)
    par_concept, decisions, lecons = {}, {}, []
    for e in lignes:
        decisions[e.get("decision", "?")] = \
            decisions.get(e.get("decision", "?"), 0) + 1
        for c in e.get("concepts") or ([e["concept"]]
                                       if e.get("concept") else []):
            d = par_concept.setdefault(
                c, {"occurrences": 0, "rejets": 0, "lieu": None})
            if e.get("type") == "lecon_rejet":
                d["rejets"] += 1
                lecons.append({"concept": c,
                               "raison": e.get("raison")})
            else:
                d["occurrences"] += 1
                d["lieu"] = e.get("lieu") or d["lieu"]
    return {"journal": str(journal_path), "entrees": len(lignes),
            "concepts": par_concept, "decisions": decisions,
            "lecons": lecons,
            "note": "hash de prompt seulement, jamais le prompt brut"}


# -------------------------------------------------------------- analyse
def analyser(prompt, journal_path=JOURNAL_DEFAUT, enregistrer=True):
    """Analyse un prompt et décide, sans jamais substituer un lieu.

    Retourne un dict JSON-sérialisable (voir INVENTION-SCENES.md).
    `enregistrer=False` = analyse à blanc (tests, doctor).
    """
    prompt = (prompt or "").strip()
    p = _norm(prompt)
    prompt_hash = hashlib.sha256(p.encode("utf-8")).hexdigest()
    langue = _langue(prompt, p)

    lieux_connus = _detect(p, LIEUX_CONNUS)
    actions_connues = _detect(p, ACTIONS_CONNUES)
    concepts = _detect(p, {k: v["declencheurs"]
                           for k, v in CONCEPTS.items()})
    # un concept catalogué prime sur un lieu connu périphérique
    # (« sous-marin dans la mer » : le lieu est le sous-marin, pas la
    # plage) ; le lieu connu reste signalé comme contexte.
    actions_inconnues = _detect(p, ACTIONS_INCONNUES)
    entites = _detect(p, ENTITES_INCONNUES)
    lieu_heur = None if (concepts or lieux_connus) \
        else _lieu_heuristique(p)
    photoreel = bool(_hits(p, _PHOTOREEL))
    contradictions = _contradictions(p, concepts, lieux_connus)

    # --- apprentissage : réutilisation + leçons passées
    # (lecture toujours ; `enregistrer=False` ne bloque que l'écriture)
    historique = _lire_journal(journal_path)
    concept_principal = concepts[0] if concepts else (
        "heuristique:" + lieu_heur if lieu_heur else None)
    occurrences = sum(1 for e in historique
                      if concept_principal and
                      concept_principal in (e.get("concepts") or []))
    rejets = sum(1 for e in historique
                 if e.get("type") == "lecon_rejet" and
                 e.get("concept") == concept_principal)
    reutilise = occurrences > 0

    # --- construction du SceneSpec
    invention = bool(concepts or lieu_heur or actions_inconnues
                     or (entites and not lieux_connus))
    regles, interdits = [], []
    if concepts:
        c = CONCEPTS[concepts[0]]
        lieu, milieu = c["lieu"], c["milieu"]
        entites_scene = list(dict.fromkeys(c["entites"] + entites))
        actions_scene = list(dict.fromkeys(
            c["actions"] + actions_inconnues + actions_connues))
        palette, camera = c["palette"], c["camera"]
        complexite, foule = c["complexite"], c["foule"]
        if c["vehicule"]:
            regles.append("véhicule en mouvement : pilote/conducteur "
                          "visible, mains aux commandes")
        if foule:
            regles.append("lieu peuplé : gens visibles dans le cadre")
        confiance = 0.82
    elif lieu_heur:
        milieu = _milieu_devine(p, lieu_heur)
        lieu = lieu_heur
        entites_scene = entites or ["personnage principal"]
        actions_scene = actions_inconnues or actions_connues \
            or ["action à préciser par le récit"]
        palette = _PALETTES_MILIEU.get(milieu,
                                       _PALETTES_MILIEU["inconnu"])
        camera = "plan d'ensemble lent qui révèle le lieu inventé, " \
                 "puis plan moyen sur le personnage"
        complexite, foule = 0.55, milieu == "interieur_public"
        confiance = 0.48 if milieu != "inconnu" else 0.36
    elif lieux_connus:
        lieu = lieux_connus[0]
        milieu = "connu"
        entites_scene = entites or ["personnage principal"]
        actions_scene = actions_connues or actions_inconnues \
            or ["marche"]
        palette = PALETTES_CONNUES.get(lieu,
                                       _PALETTES_MILIEU["inconnu"])
        camera = "caméra du moteur local pour ce lieu connu"
        complexite = 0.30
        foule = lieu in LIEUX_PEUPLES_CONNUS
        confiance = 0.95
    else:
        lieu, milieu = None, "inconnu"
        entites_scene = entites
        actions_scene = actions_inconnues or actions_connues
        palette, camera = _PALETTES_MILIEU["inconnu"], None
        complexite, foule = 0.5, False
        confiance = 0.20

    if any(e in FANTASTIQUES for e in entites):
        complexite = min(1.0, complexite + 0.12)
        regles.append("entité fantastique : anatomie cohérente et "
                      "constante sur toute la scène, pas de mutation")
    if actions_inconnues and concepts:
        confiance += 0.03
    if reutilise:
        confiance += 0.04  # concept déjà inventé et journalisé
    confiance -= min(0.30, 0.15 * rejets)
    confiance -= 0.25 * len(contradictions)
    confiance = round(max(0.05, min(0.98, confiance)), 2)

    regles = list(dict.fromkeys(
        regles + REGLES_MILIEU.get(milieu, []) + REGLES_UNIVERSELLES))
    if milieu == "sous_eau":
        interdits += ["feu ouvert", "personnage sec/habillé normal "
                      "hors habitacle", "ciel/plage en arrière-plan"]
    if milieu == "spatial":
        interdits += ["feu ouvert", "respiration sans casque dehors",
                      "gravité terrestre visible"]
    if concepts or lieu_heur:
        interdits.append("remplacer ce lieu par ville/plage "
                         "(fallback silencieux interdit)")

    # variation : réutiliser le savoir, jamais recopier la scène
    graine = int(prompt_hash[:8], 16)
    variation = {"graine": graine % 100000,
                 "angle_camera_deg": (graine % 50) - 25,
                 "rotation_palette": graine % len(palette),
                 "note": "même concept, scène variée (angle/palette/"
                         "graine) — jamais un doublon"}

    # --- décision
    if contradictions:
        decision = "refuser_motive"
        raison = ("contradiction(s) bloquante(s) : " + "; ".join(
            c["detail"] for c in contradictions))
    elif lieu is None:
        decision = "refuser_motive"
        raison = ("aucun lieu reconnu ni devinable dans le prompt ; "
                  "je ne substitue pas ville/plage en silence — "
                  "préciser le lieu (ex. souk, sous-marin, volcan…)")
    elif confiance < 0.40:
        decision = "refuser_motive"
        raison = (f"lieu deviné « {lieu} » avec confiance trop "
                  f"faible ({confiance}) : scène proposée ci-dessous "
                  "à valider avant génération")
    elif photoreel:
        decision = "router_L3_photorealiste"
        raison = ("photoréalisme demandé : le local pictural ne sait "
                  "pas le faire, routage L3 honnête")
    elif complexite >= 0.72:
        decision = "router_L3_photorealiste"
        raison = (f"scène inventée trop complexe pour le pictural "
                  f"local (complexité {complexite}) : routage L3 "
                  "plutôt qu'un rendu raté")
    elif rejets >= 3:
        decision = "router_L3_photorealiste"
        raison = (f"concept rejeté {rejets} fois en local : "
                  "apprentissage appliqué, on ne répète pas le local, "
                  "routage L3")
    else:
        decision = "generer_local_pictural"
        raison = ("lieu connu du moteur" if not invention else
                  "scène inconnue inventée et spécifiée, faisable "
                  "en pictural local")

    if invention and decision != "refuser_motive":
        message = (f"Lieu/action inconnu du moteur local "
                   f"({', '.join(concepts or [lieu])}) : je ne "
                   f"remplace pas par ville/plage. Scène inventée : "
                   f"{lieu}. Décision : {decision}.")
    elif decision == "refuser_motive":
        message = f"Refus motivé, aucun fallback silencieux. {raison}"
    else:
        message = (f"Prompt dans le périmètre connu du moteur "
                   f"({lieu}) : aucune invention nécessaire.")

    prompt_generation = None
    if lieu and decision != "refuser_motive":
        prompt_generation = (
            f"Scène : {lieu}. Entités : {', '.join(entites_scene)}. "
            f"Actions : {', '.join(actions_scene)}. "
            f"Caméra : {camera}. Palette : {', '.join(palette)}. "
            f"Règles : {' ; '.join(regles[:6])}. "
            f"Interdits : {', '.join(interdits) or 'aucun'}. "
            "Style humain, montage professionnel, aucun logo/plaque, "
            "première image pleine et lumineuse.")

    resultat = {
        "ok": decision != "refuser_motive",
        "decision": decision,
        "raison": raison,
        "message": message,
        "confiance": confiance,
        "langue": langue,
        "invention": invention,
        "fallback_silencieux": False,
        "connus": {"lieux": lieux_connus,
                   "actions": actions_connues},
        "inconnus": {"concepts": concepts,
                     "lieu_heuristique": lieu_heur,
                     "actions": actions_inconnues,
                     "entites": entites},
        "scene": {
            "lieu": lieu, "milieu": milieu,
            "entites": entites_scene, "actions": actions_scene,
            "palette": palette, "camera": camera,
            "complexite_picturale": complexite,
            "foule_requise": foule,
            "regles_logique": regles, "interdits": interdits,
            "variation": variation,
        },
        "contradictions": contradictions,
        "routage": {
            "voie": decision,
            "fournisseurs_L3": (["Gemini/Flow", "Kaggle Wan"]
                                if decision.startswith("router")
                                else []),
            "paid": False,
        },
        "prompt_generation": prompt_generation,
        "apprentissage": {
            "prompt_hash": prompt_hash,
            "concept": concept_principal,
            "reutilise": reutilise,
            "occurrences_precedentes": occurrences,
            "rejets_precedents": rejets,
            "enregistre": False,
            "journal": str(journal_path),
        },
    }

    # --- journal : inventions et refus (leçons), jamais le prompt brut
    if enregistrer and (invention or decision == "refuser_motive"):
        entree = {
            "ts": datetime.now(timezone.utc).isoformat(),
            "type": ("lecon_rejet" if decision == "refuser_motive"
                     else "invention"),
            "prompt_hash": prompt_hash,
            "langue": langue,
            "concepts": [concept_principal] if concept_principal
                        else [],
            "lieu": lieu, "milieu": milieu,
            "decision": decision, "confiance": confiance,
            "reutilise": reutilise,
            "raison": raison[:200] if decision == "refuser_motive"
                      else None,
            "contradictions": [c["code"] for c in contradictions],
        }
        _ecrire_journal(journal_path, entree)
        resultat["apprentissage"]["enregistre"] = True
    return resultat


# ---------------------------------------------------------------- doctor
def _cles_source():
    """Clés LOCATIONS/ACTIONS lues dans le moteur (lecture seule)."""
    try:
        texte = SOURCE_MOTEUR.read_text(encoding="utf-8")
    except OSError:
        return None, None
    def cles(nom):
        m = re.search(nom + r"\s*=\s*\{(.*?)\n\}", texte, re.S)
        return set(re.findall(r'"(\w+)":\s*\[', m.group(1))) \
            if m else set()
    return cles("LOCATIONS"), cles("ACTIONS")


def doctor(journal_path=JOURNAL_DEFAUT):
    checks = []
    lieux_src, actions_src = _cles_source()
    checks.append({
        "nom": "synchro_lieux_moteur",
        "ok": lieux_src == set(LIEUX_CONNUS),
        "detail": f"moteur={sorted(lieux_src or [])} "
                  f"module={sorted(LIEUX_CONNUS)}"})
    checks.append({
        "nom": "synchro_actions_moteur",
        "ok": actions_src == set(ACTIONS_CONNUES),
        "detail": f"moteur={sorted(actions_src or [])} "
                  f"module={sorted(ACTIONS_CONNUES)}"})
    # anti-fallback : le cas historique sous-marin
    r = analyser("un sous-marin explore les profondeurs",
                 journal_path=journal_path, enregistrer=False)
    checks.append({
        "nom": "anti_fallback_sous_marin",
        "ok": r["invention"] and "sous-marin" in r["scene"]["lieu"]
              and r["scene"]["lieu"] not in ("ville", "plage")
              and not r["fallback_silencieux"],
        "detail": f"lieu={r['scene']['lieu']} "
                  f"decision={r['decision']}"})
    r2 = analyser("une femme marche au souk le matin",
                  journal_path=journal_path, enregistrer=False)
    checks.append({
        "nom": "prompt_connu_sans_invention",
        "ok": not r2["invention"]
              and r2["decision"] == "generer_local_pictural",
        "detail": f"lieu={r2['scene']['lieu']}"})
    r3 = analyser("un feu ouvert brûle sous l'eau dans un "
                  "sous-marin", journal_path=journal_path,
                  enregistrer=False)
    checks.append({
        "nom": "contradiction_refusee",
        "ok": r3["decision"] == "refuser_motive",
        "detail": r3["raison"][:120]})
    # journal lisible / lignes valides
    path = Path(journal_path)
    corrompues = 0
    if path.exists():
        for ligne in path.read_text(encoding="utf-8").splitlines():
            if ligne.strip():
                try:
                    json.loads(ligne)
                except json.JSONDecodeError:
                    corrompues += 1
    checks.append({
        "nom": "journal_lisible",
        "ok": corrompues == 0,
        "detail": f"{path} existe={path.exists()} "
                  f"lignes_corrompues={corrompues}"})
    checks.append({
        "nom": "catalogue_concepts",
        "ok": len(CONCEPTS) >= 25,
        "detail": f"{len(CONCEPTS)} concepts inventables, "
                  f"{len(ACTIONS_INCONNUES)} actions et "
                  f"{len(ENTITES_INCONNUES)} entités hors moteur"})
    return {"ok": all(c["ok"] for c in checks), "checks": checks,
            "paid": False, "publie": False}


# ------------------------------------------------------------------- CLI
def _afficher_humain(r):
    s = r["scene"]
    print(r["message"])
    print(f"Décision : {r['decision']} (confiance {r['confiance']}, "
          f"langue {r['langue']}, invention={r['invention']}, "
          f"fallback_silencieux={r['fallback_silencieux']})")
    print(f"Raison   : {r['raison']}")
    print(f"Lieu     : {s['lieu']} (milieu {s['milieu']}, "
          f"complexité {s['complexite_picturale']}, "
          f"foule={s['foule_requise']})")
    print(f"Entités  : {', '.join(s['entites'])}")
    print(f"Actions  : {', '.join(s['actions'])}")
    print(f"Palette  : {', '.join(s['palette'])}")
    print(f"Caméra   : {s['camera']}")
    print("Règles   :")
    for regle in s["regles_logique"]:
        print(f"  - {regle}")
    if s["interdits"]:
        print(f"Interdits: {', '.join(s['interdits'])}")
    a = r["apprentissage"]
    print(f"Appris   : concept={a['concept']} "
          f"réutilisé={a['reutilise']} "
          f"(occurrences avant={a['occurrences_precedentes']}, "
          f"rejets avant={a['rejets_precedents']}, "
          f"enregistré={a['enregistre']}, "
          f"hash={a['prompt_hash'][:12]}…)")


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="ShadowX — invention de scènes inconnues, "
                    "jamais de fallback silencieux ville/plage")
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("analyser", help="analyser un prompt")
    a.add_argument("prompt")
    a.add_argument("--json", action="store_true")
    a.add_argument("--sans-journal", action="store_true",
                   help="analyse à blanc, rien n'est appris")
    sub.add_parser("inventions", help="résumé du journal")
    rj = sub.add_parser("rejeter", help="leçon : concept rejeté")
    rj.add_argument("concept")
    rj.add_argument("raison")
    sub.add_parser("doctor", help="auto-contrôles")
    args = ap.parse_args(argv)

    if args.cmd == "analyser":
        r = analyser(args.prompt,
                     enregistrer=not args.sans_journal)
        if args.json:
            print(json.dumps(r, ensure_ascii=False, indent=2))
        else:
            _afficher_humain(r)
        return 2 if r["decision"] == "refuser_motive" else 0
    if args.cmd == "inventions":
        print(json.dumps(inventions(), ensure_ascii=False, indent=2))
        return 0
    if args.cmd == "rejeter":
        print(json.dumps(marquer_rejet(args.concept, args.raison),
                         ensure_ascii=False))
        return 0
    if args.cmd == "doctor":
        d = doctor()
        for c in d["checks"]:
            print(f"{'OK ' if c['ok'] else 'KO '} {c['nom']}: "
                  f"{c['detail']}")
        print("doctor:", "OK" if d["ok"] else "PROBLÈMES")
        return 0 if d["ok"] else 1
    return 1


if __name__ == "__main__":
    sys.exit(main())
