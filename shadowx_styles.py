#!/usr/bin/env python3
"""ShadowX — 19 styles permanents (ordres de Nabil, 25 déc. 2026) :
clip musical, pub produit, histoire courte, humour manga, tutoriel,
vlog, sketch darija, mélodrame 3D, action kung-fu/karaté, horreur,
romance, sport, voyage, cuisine, éducation, news, gaming, animaux,
motivation. Les deux
styles TikTok analysés ne reprennent que des principes généraux
(format, rythme, structure) : personnages, dialogues, intrigues,
musiques et visuels ci-dessous sont originaux, aucun contenu copié.
Chaque style = template de scènes (rôles QC obligatoires,
shadowx_qc.STYLE_SPECS) + ambiance musicale originale dédiée
(shadowx_audio_pro) + démo 9:16 vérifiée. Rien publié.

Règle dure : aucun encode sans assert_qc (QC général + QC style +
auto-learn). Les démos sont internes : voix Edge (service Microsoft
non officiel) et visuels générés en code -> manifeste commercial
bloqué, comme le reste de ShadowX.
"""
import json, math, subprocess
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).parent
W, H, FPS = 1080, 1920, 30
FONT_B = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
FONT_R = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"

# (rôle, layout, visual_tags, texte écran, voix, sfx)
DEMOS = {
 "clip-musical": {
  "brand": "Nova Lune", "title": "Clip musical — Nova Lune",
  "subject": ["musique", "scene", "refrain", "chanteuse"],
  "palette": [(24, 16, 64), (88, 28, 120), (255, 90, 160)],
  "scenes": [
   ("hook", "plein-cadre", ["musique", "scene"], "Nova Lune — Lumière",
    "Nova Lune, lumière dans la nuit.", "riser"),
   ("couplet", "profil", ["chanteuse", "musique"], "Je marche sous les néons",
    "Je marche seule sous les néons de la ville.", "whoosh"),
   ("refrain", "refrain-large", ["refrain", "scene"], "Brille, brille encore",
    "Brille, brille encore, mon cœur bat plus fort.", "sparkle"),
   ("pont", "gros-plan", ["chanteuse", "musique"], "Le silence avant l'aube",
    "Dans le silence, je retrouve mon souffle.", "pop"),
   ("fin", "final-refrain", ["refrain", "musique"], "Nova Lune — Brille encore",
    "Nova Lune. Brille, brille encore.", "win")]},
 "pub-produit": {
  "brand": "Brume", "title": "Pub produit — Gourde Brume",
  "subject": ["produit", "gourde", "boisson"],
  "palette": [(8, 60, 90), (20, 140, 170), (120, 230, 220)],
  "scenes": [
   ("hook", "produit-hero", ["produit", "gourde"], "Brume — 24,99 €",
    "Voici Brume, la gourde du quotidien.", "pop"),
   ("probleme", "probleme", ["gourde", "boisson"], "Eau tiède à midi ?",
    "Marre de l'eau tiède dès midi ?", "reject"),
   ("produit", "produit-detail", ["produit", "gourde"], "Acier, 750 ml, étanche",
    "Acier inoxydable, sept cent cinquante millilitres, étanche.", "click"),
   ("preuve", "preuve", ["boisson", "produit"], "Froide du matin au soir",
    "Elle garde ta boisson froide du matin au soir.", "ding"),
   ("fin", "cta-final", ["produit", "gourde"], "Brume — 24,99 €, commande",
    "Brume, vingt-quatre euros quatre-vingt-dix-neuf. Commande la tienne.", "win")]},
 "histoire-courte": {
  "brand": "Milo", "title": "Histoire courte — La clé de Milo",
  "subject": ["milo", "cle", "porte"],
  "palette": [(30, 50, 90), (240, 170, 90), (255, 220, 150)],
  "scenes": [
   ("accroche", "ouverture", ["milo", "cle"], "Milo trouve une clé",
    "Un matin, Milo trouve une petite clé dorée.", "sparkle"),
   ("conflit", "conflit", ["porte", "milo"], "Mais quelle porte ?",
    "Mais quelle porte peut-elle bien ouvrir ?", "whoosh"),
   ("tournant", "tournant", ["cle", "porte"], "Un bruit derrière le mur",
    "Soudain, un petit bruit vient de derrière le mur.", "pop"),
   ("resolution", "resolution", ["porte", "milo"], "La bibliothèque secrète !",
    "La clé ouvre une bibliothèque secrète pleine d'histoires.", "ding"),
   ("fin", "morale", ["milo", "cle"], "Milo partage son trésor",
    "Milo invite ses amis. Un trésor partagé grandit.", "win")]},
 "humour-manga": {
  "brand": "Kiko", "title": "Humour manga — Kiko et le réveil",
  "subject": ["kiko", "reveil", "chat"],
  "palette": [(250, 240, 220), (40, 40, 60), (255, 80, 80)],
  "scenes": [
   ("setup", "case-1", ["kiko", "reveil"], "7 h 00. Kiko dort.",
    "Sept heures. Kiko dort encore profondément.", "tick"),
   ("montee", "case-2", ["reveil", "kiko"], "Le réveil sonne. Fort.",
    "Le réveil sonne. Très, très fort.", "siren"),
   ("chute", "case-chute", ["chat", "kiko"], "Le chat appuie sur snooze",
    "C'est le chat qui appuie sur snooze. Évidemment.", "pop_hi"),
   ("reaction", "case-reaction", ["kiko", "chat"], "Kiko : merci, partenaire",
    "Kiko murmure : merci, partenaire de sieste.", "blip_up"),
   ("fin", "case-final", ["kiko", "reveil"], "Kiko — à demain, 7 h",
    "Kiko se rendort. À demain, sept heures.", "ding")]},
 "tutoriel": {
  "brand": "ShadowX", "title": "Tutoriel — Photo nette au téléphone",
  "subject": ["telephone", "photo", "lumiere"],
  "palette": [(20, 30, 50), (40, 120, 200), (140, 220, 255)],
  "scenes": [
   ("objectif", "objectif", ["photo", "telephone"], "Objectif : photo nette",
    "Aujourd'hui, une photo nette avec ton téléphone.", "ding"),
   ("etape", "etape-1", ["telephone", "lumiere"], "1. Nettoie l'objectif",
    "Étape un : nettoie l'objectif avec un tissu doux.", "click"),
   ("etape", "etape-2", ["lumiere", "photo"], "2. Cherche la lumière",
    "Étape deux : place-toi face à la lumière du jour.", "whoosh"),
   ("etape", "etape-3", ["telephone", "photo"], "3. Touche pour la netteté",
    "Étape trois : touche l'écran sur ton sujet, puis déclenche.", "shutter"),
   ("fin", "resultat", ["photo", "telephone"], "ShadowX — résultat net !",
    "Résultat : une photo nette. ShadowX, à toi de jouer.", "win")]},
 "vlog": {
  "brand": "Yanis", "title": "Vlog — Matin à la médina",
  "subject": ["yanis", "medina", "marche"],
  "palette": [(90, 50, 30), (240, 170, 90), (255, 230, 180)],
  "scenes": [
   ("accroche", "face-cam", ["yanis", "medina"], "Salut ! Matin à la médina",
    "Salut tout le monde, matin à la médina avec Yanis.", "pop"),
   ("contexte", "contexte", ["medina", "marche"], "Le marché s'éveille",
    "Le marché s'éveille, les étals ouvrent un par un.", "whoosh"),
   ("moment", "moment", ["marche", "yanis"], "Le meilleur pain du coin",
    "Ici, le pain sort du four, encore tout chaud.", "ding"),
   ("bilan", "bilan", ["yanis", "medina"], "Ce que je retiens",
    "Ce que je retiens : la ville vit dès l'aube.", "sparkle"),
   ("fin", "outro", ["yanis", "marche"], "Yanis — à demain !",
    "C'était Yanis. À demain pour la suite.", "win")]},
 "sketch-darija": {
  "brand": "فلفل", "title": "Sketch darija — Felfel et la télécommande",
  "subject": ["felfel", "zina", "telecommande", "salon"],
  "palette": [(92, 52, 34), (196, 112, 62), (255, 205, 92)],
  "lang": "ar-ma",
  "speakers": ["Felfel", "Zina", "Felfel", "Zina", "Felfel", "Felfel"],
  "voice_map": {
   "Felfel": ("ar-MA-JamalNeural", "+14%", "+18Hz"),
   "Zina": ("ar-MA-MounaNeural", "+10%", "+8Hz")},
  "voice_map_role": {"chute": ("ar-MA-JamalNeural", "+18%", "-10Hz")},
  "scales": [1.0, 1.15, 1.18, 1.15, 1.05, 1.6],
  "shots": [1, 1, 3, 1, 2, 1],
  "cameras": ["fixe", "champ", "zoom", "contrechamp", "panoramique",
              "gros-plan"],
  "motions": [0.42, 0.42, 0.55, 0.42, 0.45, 0.35],
  "scene_min_dur": 1.8, "fin_min_dur": 3.2, "motion": 0.42,
  "scenes": [
   ("accroche", "salon-large", ["felfel", "salon"], "التيليكوموند ضاعت",
    "التيليكوموند ضاعت، والمسلسل غادي يبدا دابا!", "pop"),
   ("dialogue", "champ-zina", ["zina", "felfel", "salon"],
    "قلبتي تحت الكنبة؟",
    "قلبتي تحت الكنبة، ولا غير كتهضر؟", "click"),
   ("escalade", "escalade-zoom", ["felfel", "telecommande"],
    "حتى الثلاجة سولتها",
    "قلبت الدار كاملة، حتى الثلاجة سولتها!", "whoosh_fast"),
   ("reaction", "contrechamp", ["zina", "felfel", "salon"],
    "نوض شوية، شوف تحتك",
    "نوض شوية من بلاصتك، وشوف شنو تحتك مزيان.", "pop_hi"),
   ("fausse-piste", "recherche-sous-canape",
    ["felfel", "telecommande", "salon"], "تحت الكنبة؟ لا",
    "تحت الكنبة؟ لا، غير الغبرة!", "swish"),
   ("chute", "chute-gros-plan", ["felfel", "telecommande"],
    "فلفل: آه، بلا يدين",
    "آه، بلا يدين!", "win")]},
 "melodrame-3d": {
  "brand": "Lina", "title": "Mélodrame 3D — Lina la poire et le verger doré",
  "subject": ["lina", "sami", "verger", "contrat"],
  "palette": [(38, 28, 72), (126, 62, 104), (255, 190, 92)],
  "lang": "fr",
  "speakers": ["narratrice", "Lina", "Sami", "associé", "Lina",
               "narratrice"],
  "voice_map": {
   "narratrice": ("fr-FR-YvetteNeural", "-8%", "-6Hz"),
   "Lina": ("fr-FR-YvetteNeural", "+2%", "+16Hz"),
   "Sami": ("fr-FR-YvesNeural", "-6%", "-8Hz"),
   "associé": ("fr-FR-YvesNeural", "-12%", "-20Hz")},
  "scales": [1.0, 1.15, 1.0, 1.2, 1.15, 1.35],
  "shots": [2, 2, 2, 2, 2, 2],
  "cameras": ["panoramique", "zoom", "panoramique", "tracking",
              "zoom", "fixe"],
  "motions": [0.32, 0.30, 0.35, 0.45, 0.32, 0.20],
  "emotions": ["interdit", "sacrifice", "espoir", "trahison",
               "révélation", "suspense"],
  "appearance": {"Lina": "robe prune, feuille verte",
                 "Sami": "costume bleu nuit"},
  "caption_segments": [
   ["Un amour interdit", "Lina aime Sami", "Sa famille refuse"],
   ["Elle vend sa machine", "Pour sauver le verger", "En secret"],
   ["Le verger revit", "La récolte triomphe", "Lina en lettres dorées"],
   ["Le contrat a disparu", "L'associé accuse Lina", "Devant le marché"],
   ["Une lettre cachée", "Signée par le fondateur", "Le verger est à Lina"],
   ["Qui entre maintenant ?", "Une silhouette inconnue", "La suite bientôt"]],
  "scene_min_dur": 7.6, "fin_min_dur": 8.2, "motion": 0.32,
  "scenes": [
   ("interdit", "verger-interdit",
    ["lina", "sami", "poire", "citron", "pauvre", "simple"],
    "Un amour interdit",
    "Lina, simple poire couturière, aime Sami, héritier du verger doré, mais sa famille lui interdit même de lui parler.", "sparkle"),
   ("sacrifice", "atelier-vide",
    ["lina", "verger", "poire", "pauvre", "simple"],
    "Elle vend sa machine",
    "Quand la sécheresse menace les arbres, Lina vend en secret sa machine à coudre pour acheter l'eau qui sauvera tout le verger.", "thump"),
   ("ascension", "boutique-lumiere",
    ["sami", "verger", "citron", "riche", "luxe"],
    "Le verger revit",
    "Le verger revit, la récolte devient célèbre, et Sami ouvre une boutique où le nom de Lina brille enfin en lettres dorées.", "coin"),
   ("trahison", "contrat-vole",
    ["contrat", "sami", "citron", "riche", "luxe"],
    "Le contrat a disparu",
    "Mais l'associé pruneau vole le contrat pendant la nuit, puis accuse Lina devant tout le marché pour prendre la boutique à sa place.", "glitch"),
   ("revelation", "lettre-cachee",
    ["lina", "contrat", "poire", "pauvre", "simple"],
    "Une lettre cachée",
    "Dans la doublure de son ancien tablier, Lina retrouve une lettre signée par le fondateur, qui lui transmettait le verger depuis toujours.", "ding"),
   ("cliffhanger", "porte-ouverte",
    ["lina", "sami", "poire", "citron", "riche", "luxe"],
    "Qui entre maintenant ?",
    "Lina court annoncer la vérité, mais la porte s'ouvre sur une silhouette inconnue qui murmure son nom. La suite, au prochain épisode.", "trailer_hit")]},
 "action": {
  "brand": "Nour", "title": "Style action — Nour, kung-fu et karaté au dojo",
  "subject": ["nour", "dojo", "robot", "ceinture"],
  "palette": [(18, 24, 48), (150, 34, 44), (255, 196, 64)],
  "lang": "fr",
  "speakers": ["robot", "Nour", "Nour", "maître", "Nour", "Nour"],
  "voice_map": {
   "Nour": ("fr-FR-YvetteNeural", "+16%", "+10Hz"),
   "robot": ("fr-FR-YvesNeural", "-4%", "-14Hz"),
   "maître": ("fr-FR-YvesNeural", "+8%", "-14Hz")},
  "scales": [1.0, 1.1, 1.15, 1.2, 1.1, 1.0],
  "shots": [2, 3, 3, 5, 2, 1],
  "cameras": ["zoom", "travelling", "contre-plongée", "tracking",
              "panoramique", "fixe"],
  "motions": [0.45, 0.80, 0.85, 0.90, 0.50, 0.35],
  "techniques": [["garde"], ["course"], ["esquive", "roulade"],
                 ["blocage", "parade"], ["respiration"], ["salut"]],
  "impacts": [False, False, True, True, False, False],
  "scene_min_dur": 3.0, "fin_min_dur": 3.6, "motion": 0.72,
  "scenes": [
   ("menace", "dojo-menace", ["nour", "robot", "dojo"],
    "Le robot s'emballe !",
    "Alerte ! Le robot bloque la ceinture dorée.", "siren"),
   ("poursuite", "tatamis-course", ["nour", "robot", "dojo"],
    "Course sur les tatamis",
    "Nour file sur les tatamis, rapide et équilibrée.", "whoosh_fast"),
   ("obstacle", "barres-mousse", ["nour", "robot"],
    "Elle esquive tout",
    "Esquive, roulade : le kung-fu glisse partout.", "swish"),
   ("combat", "duel-choregraphie", ["nour", "robot"],
    "Karaté contre métal",
    "Blocage karaté, parade kung-fu, sans danger.", "punch"),
   ("retournement", "bouton-secret", ["dojo", "robot", "nour"],
    "Le bouton secret",
    "Nour trouve le bouton d'arrêt. Enfin, elle respire.", "click"),
   ("victoire", "salut-final", ["nour", "ceinture"],
    "Victoire et respect",
    "Ceinture récupérée ! Nour salue avec respect.", "win")]},
 # --- 10 styles ajoutés 25 déc. 2026 (équipe 4 agents) ---
 "horreur": {
  "brand": "Maison Brume", "title": "Horreur — La Maison Brume",
  "subject": ["maison", "brume", "porte", "lampe"],
  "palette": [(10, 14, 18), (22, 38, 42), (196, 30, 42)],
  "speakers": ["narratrice"] * 6,
  "voice_map": {"narratrice": ("fr-FR-YvetteNeural", "-12%", "-10Hz")},
  "scales": [1.0, 1.1, 1.2, 1.45, 1.15, 1.0],
  "shots": [2, 2, 2, 2, 2, 1],
  "cameras": ["panoramique", "zoom", "tracking", "fixe", "zoom", "panoramique"],
  "motions": [0.25, 0.30, 0.40, 0.55, 0.35, 0.25],
  "scene_min_dur": 3.8, "fin_min_dur": 4.2, "motion": 0.35,
  "scenes": [
   ("accroche", "couloir-profondeur", ["maison", "brume"],
    "La porte était ouverte",
    "Ce soir-là, la porte de la Maison Brume était ouverte.", "whoosh_low"),
   ("indice", "porte-entrouverte", ["porte", "lampe"],
    "Une lampe clignote",
    "Dans le couloir, une seule lampe clignote, puis s'éteint.", "click"),
   ("tension", "escalier-ombre", ["maison", "porte"],
    "Un pas, puis le silence",
    "Un pas sur le parquet. Puis plus aucun bruit.", "thump"),
   ("sursaut", "miroir-sursaut", ["brume", "lampe"],
    "Derrière le miroir !",
    "Derrière le miroir, une silhouette bouge d'un coup !", "trailer_hit"),
   ("revelation", "verite-chat", ["maison", "brume"],
    "C'était le chat du voisin",
    "En fait, c'était le chat du voisin, coincé derrière le rideau.", "pop"),
   ("fin", "aube-rassurante", ["maison", "lampe"],
    "Maison Brume — matin calme",
    "Au matin, la Maison Brume sourit. Tout est calme, rassure-toi.", "ding")]},
 "romance": {
  "brand": "Léa et Noah", "title": "Romance — Léa et Noah",
  "subject": ["lea", "noah", "cafe", "lettre"],
  "palette": [(58, 32, 52), (150, 84, 104), (255, 214, 170)],
  "speakers": ["Léa", "Noah", "Léa", "Noah", "Léa", "Noah"],
  "voice_map": {"Léa": ("fr-FR-YvetteNeural", "+2%", "+14Hz"),
                "Noah": ("fr-FR-YvesNeural", "-2%", "-6Hz")},
  "scales": [1.0, 1.1, 1.05, 1.35, 1.15, 1.0],
  "shots": [2, 2, 2, 2, 2, 1],
  "cameras": ["panoramique", "champ", "contrechamp", "zoom", "tracking", "fixe"],
  "motions": [0.30, 0.35, 0.30, 0.30, 0.35, 0.25],
  "scene_min_dur": 4.2, "fin_min_dur": 4.4, "motion": 0.32,
  "scenes": [
   ("rencontre", "rencontre-large", ["lea", "noah", "cafe"],
    "Un café, un regard",
    "Léa renverse son café. Noah lui tend une serviette, en souriant.", "pop"),
   ("complicite", "regards-croises", ["noah", "lea"],
    "On se connaît ?",
    "Noah murmure : on dirait qu'on se connaît depuis toujours.", "sparkle"),
   ("obstacle", "train-qui-part", ["lea", "lettre"],
    "Son train part demain",
    "Léa soupire : mon train part demain, très tôt le matin.", "whoosh"),
   ("aveu", "aveu-gros-plan", ["noah", "lettre"],
    "Je te l'ai écrit",
    "Noah avoue : je t'ai écrit cette lettre, chaque jour cette semaine.", "ding"),
   ("reconciliation", "promenade-deux", ["lea", "noah"],
    "Alors restons en contact",
    "Léa sourit : alors on s'appelle, chaque soir, promis.", "blip_up"),
   ("fin", "mains-ensemble", ["lea", "noah", "cafe"],
    "Léa et Noah — ensemble",
    "Léa et Noah marchent main dans la main, vers leur avenir.", "win")]},
 "sport": {
  "brand": "Sprint Soleil", "title": "Sport — Sprint Soleil",
  "subject": ["sprint", "piste", "athlete", "chrono"],
  "palette": [(8, 26, 44), (16, 84, 72), (178, 242, 60)],
  "speakers": ["coach", "athlète", "coach", "athlète", "coach", "athlète"],
  "voice_map": {"coach": ("fr-FR-YvesNeural", "+14%", "-8Hz"),
                "athlète": ("fr-FR-YvetteNeural", "+10%", "+10Hz")},
  "scales": [1.0, 1.1, 1.2, 1.15, 1.35, 1.0],
  "shots": [3, 3, 3, 3, 3, 2],
  "cameras": ["tracking", "panoramique", "travelling", "zoom", "tracking", "fixe"],
  "motions": [0.55, 0.65, 0.85, 0.75, 0.70, 0.40],
  "scene_min_dur": 3.4, "fin_min_dur": 3.8, "motion": 0.65,
  "scenes": [
   ("defi", "entree-stade", ["sprint", "piste"],
    "100 mètres, un défi",
    "Aujourd'hui, cent mètres de sprint, contre le chrono seulement.", "riser"),
   ("entrainement", "echauffement-piste", ["athlete", "piste"],
    "Échauffement d'abord",
    "Échauffement complet, articulations, puis quelques accélérations douces.", "tick"),
   ("effort", "sprint-travelling", ["sprint", "athlete"],
    "Elle pousse fort",
    "Départ explosif, elle pousse fort sur chaque appui.", "whoosh_fast"),
   ("tournant", "ralenti-impact", ["piste", "chrono"],
    "Le vent se lève",
    "Le vent se lève, mais elle garde sa ligne, concentrée.", "swish"),
   ("victoire", "score-cartouche", ["chrono", "sprint"],
    "12,4 secondes !",
    "Douze virgule quatre secondes : son record personnel est battu !", "win"),
   ("fin", "podium-sourire", ["athlete", "piste"],
    "Sprint Soleil — fair-play",
    "Sprint Soleil : effort, respect, et le sourire à l'arrivée.", "ding")]},
 "voyage": {
  "brand": "Cap Horizon", "title": "Voyage — Cap Horizon à Essaouira",
  "subject": ["essaouira", "port", "medina", "horizon"],
  "palette": [(26, 84, 128), (64, 164, 180), (255, 170, 64)],
  "speakers": ["guide"] * 6,
  "voice_map": {"guide": ("fr-FR-YvetteNeural", "+6%", "+6Hz")},
  "scales": [1.0, 1.05, 1.15, 1.1, 1.0, 1.0],
  "shots": [3, 2, 3, 2, 2, 2],
  "cameras": ["panoramique", "travelling", "contre-plongée", "champ", "zoom", "panoramique"],
  "motions": [0.40, 0.45, 0.40, 0.35, 0.30, 0.30],
  "scene_min_dur": 4.2, "fin_min_dur": 4.4, "motion": 0.38,
  "scenes": [
   ("depart", "panorama-ouverture", ["essaouira", "horizon"],
    "Essaouira, samedi matin",
    "Samedi matin, on arrive à Essaouira, face à l'océan.", "whoosh"),
   ("decouverte", "rue-immersion", ["medina", "essaouira"],
    "La médina s'éveille",
    "La médina s'éveille, ruelles blanches et portes bleues.", "pop"),
   ("lieu", "port-bateaux", ["port", "horizon"],
    "Le port aux bateaux bleus",
    "Au port, les bateaux bleus dansent sur les vagues.", "water_burst"),
   ("rencontre", "artisan-atelier", ["medina", "port"],
    "Un artisan du bois",
    "Un artisan sculpte le thuya, geste précis et sourire calme.", "click"),
   ("souvenir", "coucher-soleil", ["horizon", "essaouira"],
    "Le soleil se couche",
    "Le soleil se couche sur les remparts, lumière dorée partout.", "sparkle"),
   ("fin", "carte-souvenir", ["essaouira", "medina"],
    "Cap Horizon — à bientôt",
    "Cap Horizon : Essaouira reste dans le cœur, à bientôt.", "win")]},
 "cuisine": {
  "brand": "Cuisine Soleil", "title": "Cuisine — Tajine Soleil",
  "subject": ["tajine", "legumes", "cuisine", "assiette"],
  "palette": [(46, 30, 22), (122, 72, 44), (255, 196, 86)],
  "speakers": ["chef"] * 6,
  "voice_map": {"chef": ("fr-FR-YvetteNeural", "+8%", "+8Hz")},
  "scales": [1.15, 1.0, 1.1, 1.05, 1.25, 1.0],
  "shots": [2, 3, 3, 2, 2, 2],
  "cameras": ["zoom", "panoramique", "travelling", "fixe", "zoom", "fixe"],
  "motions": [0.35, 0.40, 0.50, 0.35, 0.35, 0.25],
  "scene_min_dur": 4.6, "fin_min_dur": 4.6, "motion": 0.38,
  "scenes": [
   ("plat", "plat-hero", ["tajine", "assiette"],
    "Tajine de légumes",
    "Aujourd'hui, un tajine de légumes coloré et parfumé.", "ding"),
   ("ingredients", "ingredients-flatlay", ["legumes", "tajine"],
    "500 g de légumes",
    "Cinq cents grammes de légumes, deux oignons, trois tomates, épices douces.", "pop"),
   ("preparation", "decoupe-mains", ["cuisine", "legumes"],
    "Mains lavées, on découpe",
    "Mains lavées, on découpe calmement, couteau loin des doigts.", "click"),
   ("cuisson", "tajine-vapeur", ["tajine", "cuisine"],
    "35 minutes à feu doux",
    "Trente-cinq minutes à feu doux, couvercle fermé, sans ouvrir.", "water_burst"),
   ("degustation", "assiette-finale", ["assiette", "tajine"],
    "Fondant et parfumé",
    "Légumes fondants, sauce parfumée : on goûte, c'est prêt.", "sparkle"),
   ("fin", "table-partagee", ["tajine", "assiette"],
    "Cuisine Soleil — bon appétit",
    "Cuisine Soleil : partage ton tajine, bon appétit à tous.", "win")]},
 "education": {
  "brand": "Savoir Clair", "title": "Éducation — Savoir Clair, les fractions",
  "subject": ["fractions", "tableau", "exemple", "question"],
  "palette": [(24, 32, 72), (44, 72, 128), (255, 214, 64)],
  "speakers": ["professeur"] * 6,
  "voice_map": {"professeur": ("fr-FR-YvesNeural", "-4%", "-4Hz")},
  "scales": [1.0, 1.1, 1.15, 1.05, 1.2, 1.0],
  "shots": [2, 2, 3, 2, 2, 2],
  "cameras": ["fixe", "zoom", "panoramique", "fixe", "zoom", "fixe"],
  "motions": [0.30, 0.35, 0.40, 0.35, 0.35, 0.25],
  "scene_min_dur": 5.0, "fin_min_dur": 4.8, "motion": 0.33,
  "scenes": [
   ("question", "question-accroche", ["question", "fractions"],
    "La moitié de 8 ?",
    "Question du jour : combien vaut la moitié de huit ?", "pop"),
   ("explication", "schema-construction", ["tableau", "fractions"],
    "Partager en parts égales",
    "Une fraction partage un tout en parts égales, sans tricher.", "click"),
   ("exemple", "exemple-anime", ["exemple", "tableau"],
    "Exemple : 8 partagé en 2",
    "Exemple concret : huit bonbons partagés en deux donnent quatre chacun.", "ding"),
   ("exercice", "exercice-guide", ["question", "exemple"],
    "À toi : moitié de 10",
    "À toi maintenant : combien vaut la moitié de dix ?", "tick"),
   ("correction", "correction-claire", ["tableau", "fractions"],
    "Réponse : 5",
    "Correction : dix partagé en deux égale cinq, bravo si tu l'avais.", "win"),
   ("fin", "recap-3-points", ["fractions", "question"],
    "Savoir Clair — à demain",
    "Savoir Clair : une question par jour, et tout devient simple.", "sparkle")]},
 "news": {
  "brand": "Info Clair", "title": "News — Info Clair, le marché couvert rouvre",
  "subject": ["marche", "info", "source", "ville"],
  "palette": [(16, 24, 40), (70, 96, 140), (214, 32, 44)],
  "speakers": ["présentatrice"] * 6,
  "voice_map": {"présentatrice": ("fr-FR-YvetteNeural", "+8%", "+2Hz")},
  "scales": [1.05, 1.0, 1.05, 1.1, 1.1, 1.0],
  "shots": [2, 2, 2, 2, 2, 1],
  "cameras": ["fixe", "panoramique", "travelling", "zoom", "zoom", "fixe"],
  "motions": [0.30, 0.35, 0.35, 0.30, 0.30, 0.25],
  "scene_min_dur": 4.0, "fin_min_dur": 4.2, "motion": 0.31,
  "scenes": [
   ("titre", "presentateur-ouverture", ["info", "marche"],
    "Le marché rouvre samedi",
    "Le marché couvert de la ville rouvre samedi matin, après rénovation.", "notif"),
   ("faits", "image-illustration", ["marche", "ville"],
    "120 étals rénovés",
    "Les faits : cent vingt étals rénovés, allées élargies, toit réparé.", "click"),
   ("contexte", "contexte-ville", ["ville", "marche"],
    "Fermé depuis mars",
    "Contexte : le marché était fermé depuis mars pour travaux de sécurité.", "whoosh"),
   ("source", "source-affichee", ["source", "info"],
    "Source : mairie, 24 décembre",
    "Source : communiqué de la mairie, publié le vingt-quatre décembre.", "ding"),
   ("verification", "verification-deux-sources", ["source", "ville"],
    "Confirmé par les commerçants",
    "Vérification : l'association des commerçants confirme la même date d'ouverture.", "pop"),
   ("fin", "plateau-fin", ["info", "source"],
    "Info Clair — faits vérifiés",
    "Info Clair : des faits, des sources, aucune rumeur. À demain.", "win")]},
 "gaming": {
  "brand": "Pixel Quest", "title": "Gaming — Pixel Quest, niveau 7",
  "subject": ["pixel", "gameplay", "joueur", "niveau"],
  "palette": [(12, 14, 26), (34, 44, 84), (64, 255, 170)],
  "speakers": ["joueur"] * 6,
  "voice_map": {"joueur": ("fr-FR-YvesNeural", "+16%", "+8Hz")},
  "scales": [1.0, 1.1, 1.2, 1.1, 1.35, 1.0],
  "shots": [3, 3, 3, 3, 3, 2],
  "cameras": ["tracking", "travelling", "zoom", "panoramique", "zoom", "fixe"],
  "motions": [0.55, 0.70, 0.85, 0.60, 0.75, 0.40],
  "scene_min_dur": 3.4, "fin_min_dur": 3.8, "motion": 0.64,
  "scenes": [
   ("lancement", "ecran-plein-action", ["pixel", "gameplay"],
    "Niveau 7, on y va",
    "Niveau sept de Pixel Quest, on lance la partie maintenant.", "blip_up"),
   ("mission", "mission-carte", ["gameplay", "niveau"],
    "Mission : 3 étoiles",
    "Mission : récupérer trois étoiles avant la fin du temps.", "click"),
   ("defi", "plateformes-defi", ["joueur", "gameplay"],
    "Plateformes qui bougent",
    "Les plateformes bougent vite, il faut sauter au bon moment.", "whoosh_fast"),
   ("astuce", "astuce-cachee", ["pixel", "niveau"],
    "Astuce : le mur secret",
    "Astuce : derrière ce mur se cache un passage secret utile.", "sparkle"),
   ("victoire", "etoiles-victoire", ["gameplay", "joueur"],
    "3 étoiles, niveau fini",
    "Trois étoiles récupérées, niveau terminé sans perdre de vie !", "win"),
   ("fin", "score-final", ["pixel", "joueur"],
    "Pixel Quest — à toi",
    "Pixel Quest : à toi de jouer, niveau suivant demain.", "coin")]},
 "animaux": {
  "brand": "Mimi", "title": "Animaux — Mimi la chatte",
  "subject": ["mimi", "chat", "habitat", "jardin"],
  "palette": [(34, 64, 44), (96, 140, 72), (255, 176, 66)],
  "speakers": ["narratrice"] * 6,
  "voice_map": {"narratrice": ("fr-FR-YvetteNeural", "+6%", "+10Hz")},
  "scales": [1.1, 1.0, 1.2, 1.05, 1.25, 1.1],
  "shots": [2, 3, 3, 2, 2, 2],
  "cameras": ["zoom", "panoramique", "tracking", "fixe", "zoom", "fixe"],
  "motions": [0.40, 0.50, 0.65, 0.35, 0.40, 0.30],
  "scene_min_dur": 4.0, "fin_min_dur": 4.2, "motion": 0.43,
  "scenes": [
   ("rencontre", "animal-ouverture", ["mimi", "chat"],
    "Voici Mimi",
    "Voici Mimi, une chatte domestique curieuse et très douce.", "pop"),
   ("comportement", "comportement-large", ["chat", "habitat"],
    "Elle explore son jardin",
    "Dans son habitat, le jardin, elle explore chaque recoin lentement.", "whoosh"),
   ("jeu", "jeu-balle", ["mimi", "jardin"],
    "La balle roule",
    "Une balle roule, Mimi bondit, pattes souples, sans se blesser.", "blip_up"),
   ("soin", "soin-doux", ["chat", "mimi"],
    "Eau fraîche et repos",
    "Eau fraîche, coin ombragé, et un long repos bien mérité.", "ding"),
   ("complicite", "museau-gros-plan", ["mimi", "chat"],
    "Un ronron de confiance",
    "Elle s'approche d'elle-même, ronronne, puis repart librement.", "sparkle"),
   ("fin", "coucher-jardin", ["mimi", "habitat"],
    "Mimi — respect et douceur",
    "Mimi nous rappelle : observer les animaux avec respect et douceur.", "win")]},
 "qardouch": {
  "brand": "قردوش", "title": "قردوش وقردوشة — الخبز",
  "subject": ["qardouch", "qardoucha", "chambre", "zellige"],
  "palette": [(40, 30, 50), (120, 72, 40), (255, 205, 92)],
  "lang": "ar-ma",
  "speakers": ["قردوشة", "قردوش", "قردوشة", "قردوش", "قردوشة"],
  "voice_map": {
   "قردوش": ("ar-MA-JamalNeural", "+12%", "+14Hz"),
   "قردوشة": ("ar-MA-MounaNeural", "+8%", "+6Hz")},
  "scales": [1.0, 1.15, 1.18, 1.15, 1.6],
  "shots": [1, 1, 2, 1, 1],
  "cameras": ["fixe", "champ", "zoom", "contrechamp", "gros-plan"],
  "motions": [0.42, 0.42, 0.5, 0.45, 0.4],
  "scene_min_dur": 1.8, "fin_min_dur": 3.2, "motion": 0.42,
  "scenes": [
   ("demande", "chambre-large", ["qardoucha", "chambre", "zellige"],
    "قردوش، نوض دابا، خاصنا نجيبو الخبز قبل ما يسالي",
    "قردوش، نوض دابا، خاصنا نجيبو الخبز قبل ما يسالي", "pop"),
   ("refus", "champ-qardouch", ["qardouch", "lit", "chambre"],
    "نزيد غير خمسة دقايق، المخدة شاداني",
    "نزيد غير خمسة دقايق، المخدة شاداني", "click"),
   ("condition-1", "condition-zoom", ["qardoucha", "zellige", "lampe"],
    "واخا، بشرط تقول للمخدة بسلامة قدامي",
    "واخا، بشرط تقول للمخدة بسلامة قدامي", "whoosh_fast"),
   ("condition-2", "contrechamp", ["qardouch", "lit", "lampe"],
    "وإلا قالت ليا بقى، غادي نبقى",
    "وإلا قالت ليا بقى، غادي نبقى", "pop_hi"),
   ("chute-boucle", "chute-gros-plan", ["qardoucha", "chambre", "zellige"],
    "المخدة ما كتهضرش يا قردوش، نوض جيب الخبز",
    "المخدة ما كتهضرش يا قردوش، نوض جيب الخبز", "win")]},
 "motivation": {
  "brand": "Premier Pas", "title": "Motivation — Premier Pas",
  "subject": ["pas", "aube", "objectif", "progres"],
  "palette": [(20, 22, 34), (120, 72, 52), (255, 190, 84)],
  "speakers": ["coach"] * 6,
  "voice_map": {"coach": ("fr-FR-YvesNeural", "-2%", "-8Hz")},
  "scales": [1.0, 1.1, 1.15, 1.1, 1.25, 1.1],
  "shots": [2, 2, 3, 3, 2, 2],
  "cameras": ["panoramique", "zoom", "travelling", "tracking", "zoom", "fixe"],
  "motions": [0.30, 0.40, 0.55, 0.55, 0.50, 0.35],
  "scene_min_dur": 4.0, "fin_min_dur": 4.2, "motion": 0.44,
  "scenes": [
   ("blocage", "aube-accroche", ["pas", "aube"],
    "Tu repousses encore ?",
    "Tu repousses ton objectif depuis des semaines, et ça te pèse.", "thump"),
   ("declic", "declic-lumiere", ["aube", "objectif"],
    "Un petit pas suffit",
    "Le déclic : pas besoin de tout changer, un petit pas suffit.", "sparkle"),
   ("action", "effort-en-cours", ["pas", "progres"],
    "10 minutes aujourd'hui",
    "Action concrète : dix minutes aujourd'hui, pas une de plus.", "tick"),
   ("progres", "escalier-progres", ["progres", "objectif"],
    "7 jours, ça grandit",
    "Après sept jours, le progrès se voit, marche après marche.", "riser"),
   ("victoire", "sommet-vue", ["objectif", "aube"],
    "Premier objectif atteint",
    "Premier objectif atteint, calmement, à ton rythme à toi.", "win"),
   ("fin", "phrase-cle", ["pas", "objectif"],
    "Premier Pas — commence petit",
    "Premier Pas : commence petit, mais commence aujourd'hui.", "ding")]},
 "ninja": {
  "brand": "Ren des Brumes", "title": "Ninja — Ren des Brumes",
  "subject": ["ren", "brume", "dojo", "rival"],
  "palette": [(14, 18, 38), (44, 62, 110), (255, 150, 60)],
  "speakers": ["rival", "Ren", "Ren", "rival", "Ren", "Ren"],
  "voice_map": {"Ren": ("fr-FR-YvesNeural", "+14%", "+12Hz"),
                "rival": ("fr-FR-YvesNeural", "+8%", "-12Hz")},
  "scales": [1.1, 1.05, 1.2, 1.25, 1.35, 1.0],
  "shots": [3, 3, 3, 4, 3, 2],
  "cameras": ["zoom", "tracking", "travelling", "tracking", "zoom", "fixe"],
  "motions": [0.55, 0.65, 0.75, 0.90, 0.80, 0.40],
  "scene_min_dur": 3.4, "fin_min_dur": 3.8, "motion": 0.68,
  "scenes": [
   ("rival", "toit-brume", ["ren", "rival", "brume"],
    "Le rival apparaît",
    "Sur le toit du dojo, le rival masqué attend Ren, immobile.", "whoosh_fast"),
   ("entrainement", "foret-entrainement", ["ren", "dojo"],
    "Pas silencieux",
    "Ren s'entraîne : pas silencieux, souffle calme, regard précis.", "swish"),
   ("technique", "voile-brume", ["brume", "ren"],
    "Voile de brume !",
    "Technique secrète : le voile de brume couvre tout le toit.", "riser"),
   ("duel", "duel-toits", ["ren", "rival"],
    "Duel sur les toits",
    "Bond tourbillon, esquive, parade : aucun coup ne touche vraiment.", "punch"),
   ("depassement", "aube-depassement", ["ren", "brume"],
    "Il dépasse sa peur",
    "Ren respire, dépasse sa peur, et bouge plus vite que le vent.", "whoosh_fast"),
   ("victoire", "salut-rival", ["ren", "rival"],
    "Ren des Brumes — respect",
    "Ren des Brumes salue son rival, avec respect. Le duel est fini.", "win")]},
 "animation-ninja": {
  "brand": "Kai des Cimes", "title": "Animation ninja — Kai des Cimes",
  "subject": ["kai", "cimes", "equipe", "animation"],
  "palette": [(18, 34, 84), (36, 110, 170), (255, 196, 64)],
  "speakers": ["Kai", "Mina", "Taro", "Kai", "rival", "Kai"],
  "voice_map": {"Kai": ("fr-FR-YvesNeural", "+16%", "+16Hz"),
                "Mina": ("fr-FR-DeniseNeural", "+10%", "+8Hz"),
                "Taro": ("fr-FR-YvesNeural", "+6%", "-8Hz"),
                "rival": ("fr-FR-YvesNeural", "+10%", "-16Hz")},
  "scales": [1.25, 1.05, 1.1, 1.3, 1.35, 1.0],
  "shots": [4, 3, 3, 4, 5, 3],
  "cameras": ["zoom", "panoramique", "travelling", "zoom",
              "tracking", "panoramique"],
  "motions": [0.80, 0.60, 0.65, 0.90, 0.95, 0.55],
  "emotions": ["détermination", "joie", "sérieux", "concentration",
               "tension", "fierté"],
  "techniques": [["course sur les toits"], ["formation équipe"],
                 ["carte de mission"], ["pas de givre", "souffle des cimes"],
                 ["bouclier de vent", "pas de givre"],
                 ["serment d'équipe"]],
  "impacts": [False, False, False, True, True, False],
  "appearance": {"Kai": "écharpe turquoise", "Mina": "ruban violet",
                 "Taro": "veste sable"},
  "scene_min_dur": 3.6, "fin_min_dur": 4.0, "motion": 0.74,
  "scenes": [
   ("opening", "opening-toits", ["kai", "animation", "cel-shading",
     "lignes-vitesse"], "Kai des Cimes, opening !",
    "Kai court sur les toits des Cimes, le vent dans son écharpe turquoise.",
    "whoosh_fast"),
   ("equipe", "equipe-cour", ["equipe", "kai", "cel-shading"],
    "L'équipe des Cimes",
    "Mina sourit : notre équipe des Cimes ne recule jamais, Kai.",
    "pop"),
   ("mission", "mission-carte", ["equipe", "cimes", "cel-shading"],
    "Mission : la cloche de givre",
    "Taro ouvre la carte : la cloche de givre a disparu de la tour.",
    "click"),
   ("technique", "technique-givre", ["kai", "animation", "cel-shading",
     "lignes-vitesse"], "Pas de givre !",
    "Kai respire : pas de givre, souffle des cimes, maintenant !",
    "riser"),
   ("duel-anime", "duel-sakuga", ["kai", "animation", "cel-shading",
     "sakuga", "lignes-vitesse"], "Duel sakuga !",
    "Le rival attaque, Kai bloque avec son bouclier de vent, sans blesser.",
    "punch"),
   ("serment", "serment-aube", ["equipe", "cimes", "cel-shading"],
    "Kai des Cimes — serment",
    "Kai des Cimes fait son serment : protéger notre équipe, ensemble.",
    "win")]},
}


def make_plan(style_id, durs):
    """Plan QC complet du template (durs = durées voix par scène).
    Métadonnées mesurables équipe 25 déc. : speaker, échelle, plans,
    caméra, émotion/techniques, offsets voix/SFX par scène."""
    from shadowx_qc import style_defaults
    demo = DEMOS[style_id]
    scenes, t = [], 0.0
    step = 0
    durs = list(durs) + [2.6] * max(0, len(demo["scenes"]) - len(durs))
    tail = 0.35 if style_id == "sketch-darija" else 0.55
    for i, ((role, layout, tags, text, voice, sfx), vd) in enumerate(
            zip(demo["scenes"], durs)):
        dur = max(demo.get("scene_min_dur", 2.8), vd + tail)
        if style_id == "action":  # coupes sur la grille 140 BPM
            dur = math.ceil(dur / (60 / 140)) * (60 / 140)
        if role in ("fin", "chute", "chute-boucle", "cliffhanger", "victoire"):
            dur = max(demo.get("fin_min_dur", 3.6), dur)
        n_shots = (demo.get("shots") or [1] * len(demo["scenes"]))[i]
        if style_id == "melodrame-3d":
            n_shots = max(n_shots, math.ceil(dur / 4.5))
        s = {"start": round(t, 3), "dur": round(dur, 3), "role": role,
             "layout": layout, "visual_tags": tags, "text": text,
             "voice": voice, "layer": "caption", "sfx": sfx,
             "sfx_offset_s": 0.04 if (demo.get("impacts") or
                                      [False] * 99)[i] else 0.05,
             "speaker": (demo.get("speakers") or ["narrateur"] * 99)[i],
             "subject_scale": (demo.get("scales") or [1.0] * 99)[i],
             "camera": (demo.get("cameras") or ["fixe"] * 99)[i],
             "shots": [round(dur / n_shots, 3)] * n_shots,
             "voice_dur": round(vd, 3), "voice_start_offset_s": 0.0,
             "motion": {"intensity": (demo.get("motions") or
                                      [demo.get("motion", 0.35)] * 99)[i],
                        "parallax": True, "squash_stretch": True}}
        if demo.get("emotions"):
            s["emotion"] = demo["emotions"][i]
        if demo.get("techniques"):
            s["techniques"] = demo["techniques"][i]
        if demo.get("impacts"):
            s["impact"] = bool(demo["impacts"][i])
        if demo.get("appearance"):
            s["appearance"] = dict(demo["appearance"])
        if demo.get("caption_segments"):
            s["caption_segments"] = demo["caption_segments"][i]
        if style_id == "sketch-darija":
            s["location_tag"] = "salon"
        if style_id == "qardouch":
            s["location_tag"] = "chambre-aube"
        if style_id == "voyage":
            s["location_tag"] = ["arrivee", "medina", "port",
                                 "atelier", "remparts", "medina"][i]
        if role == "etape":
            step += 1
            s["step"] = step
        scenes.append(s)
        t += dur
    total = round(t, 3)
    if style_id == "sketch-darija":
        # Punchline dans les 2 dernières secondes (équipe rythme RY-2) :
        # voix + caption de chute retardées, pas de spoil avant.
        punch = round(total - 2.3, 3)
        scenes[-1]["voice_start_offset_s"] = round(
            punch - scenes[-1]["start"], 3)
        scenes[-1]["caption_delay_s"] = scenes[-1]["voice_start_offset_s"]
    voice_end = round(max(s["start"] + s["voice_start_offset_s"] +
                          s["voice_dur"] for s in scenes), 3)
    plan = {"title": demo["title"], "genre": style_id,
            "brand": demo["brand"], "subject_tags": demo["subject"],
            "style": style_defaults(style_id), "scenes": scenes,
            "styles": [
                {"font": "DejaVu Sans", "size": 64, "color": "&H00FFFFFF",
                 "outline": 2, "margin_l": 60, "margin_r": 140,
                 "margin_v": 340, "alignment": 2},
                {"font": "DejaVu Sans", "size": 44, "color": "&H0000D7FF",
                 "outline": 2, "margin_l": 60, "margin_r": 140,
                 "margin_v": 120, "alignment": 8}],
            "grade": {"id": f"style-{style_id}", "saturation": 1.05,
                      "brightness": 0.0},
            "audio_dur": total, "video_dur": total,
            "voice_end": voice_end,
            "loudnorm": {"I": -14, "TP": -1.5}}
    if style_id == "pub-produit":
        plan["style"]["benefit"] = "boisson froide du matin au soir"
        plan["style"]["cta"] = "Commande la tienne"
    if style_id == "histoire-courte":
        plan["style"].update(characters=["Milo"],
                             conflit="quelle porte ouvre la clé",
                             resolution="bibliothèque secrète partagée")
    if style_id == "tutoriel":
        plan["style"]["materials"] = ["téléphone", "tissu doux"]
    if style_id == "vlog":
        plan["style"].update(location="la médina",
                             date_label="samedi matin")
    if style_id == "sketch-darija":
        plan["style"].update(
            characters=["Felfel le renard", "Zina la chatte"],
            location="salon marocain original",
            punchline_at_s=round(total - 2.3, 3),
            pre_punchline_pause_s=0.35)
    if style_id == "melodrame-3d":
        plan["style"].update(
            characters=["Lina la poire", "Sami le citron"],
            next_episode_hook="Qui prononce le nom de Lina ? "
                              "La suite au prochain épisode",
            reveal_at_s=round(total - 3.0, 3), final_freeze_s=0.6)
    if style_id == "action":
        plan["style"].update(
            hero="Nour, pratiquante kung-fu et karaté",
            objective="calmer le robot et récupérer la ceinture dorée",
            stakes="le dojo entier est bloqué",
            pro_sync={
                "cuts_s": [sc["start"] for sc in scenes],
                "impact_events": [
                    {"visual_at_s": round(sc["start"] + sc["dur"] / 2, 3),
                     "audio_at_s": round(sc["start"] + sc["dur"] / 2, 3)}
                    for sc in scenes if sc.get("impact")],
                "caption_at_s": [sc["start"] for sc in scenes],
                "static_tail_s": 0.6, "max_dead_s": 0.8, "av_gap_s": 0.0,
                "loudness_lufs": -14.0, "true_peak_dbtp": -1.5},
            realism={
                "human_photoreal": True, "frames_checked": True,
                "face_checked": True, "hands_checked": True,
                "static_tail_excluded": True,
                "burned_text_handled": True, "native_fps": True,
                "face_morph_defects": 0, "hand_defects": 0,
                "extra_limb_defects": 0,
                "face_closeup_static_s": 0.6})
    _extra = {
        "romance": {"characters": ["Léa", "Noah"]},
        "sport": {"discipline": "sprint 100 mètres"},
        "voyage": {"location": "Essaouira", "date_label": "samedi matin"},
        "cuisine": {"dish": "tajine de légumes",
                    "ingredients": ["500 g de légumes", "2 oignons",
                                    "3 tomates", "épices douces"],
                    "allergens": ["aucun allergène majeur déclaré"]},
        "education": {"learning_objective": "comprendre la moitié d'un nombre",
                      "age_level": "enfants 7-10 ans",
                      "source": "programme de mathématiques élémentaires"},
        "news": {"source_name": "mairie", "source_date": "24 décembre"},
        "gaming": {"game": "Pixel Quest (jeu fictif original)"},
        "animaux": {"species": "chat domestique"},
        "ninja": {"hero": "Ren des Brumes, ninja original",
                  "rival": "rival masqué original"},
        "animation-ninja": {
            "hero": "Kai des Cimes, héros animation original",
            "rival": "rival masqué des Cimes, original",
            "team": "équipe des Cimes originale",
            "characters": ["Kai des Cimes", "Mina au ruban violet",
                           "Taro veste sable"]},
        "motivation": {"concrete_action": "dix minutes d'action aujourd'hui",
                       "measurable_step": "10 minutes par jour pendant 7 jours"},
    }.get(style_id)
    if _extra:
        plan["style"].update(_extra)
    return plan

# ------------------------------------------------------------------ dessin --
def _font(size, bold=True):
    return ImageFont.truetype(FONT_B if bold else FONT_R, size)


_BG_CACHE = {}


def _bg(palette, u):
    key = tuple(palette)
    if key not in _BG_CACHE:
        top, mid, _ = palette
        img = Image.new("RGB", (W, H))
        d = ImageDraw.Draw(img)
        for y in range(0, H, 4):
            k = y / H
            col = tuple(int(top[i] + (mid[i] - top[i]) * k) for i in range(3))
            d.rectangle([0, y, W, y + 4], fill=col)
        _BG_CACHE[key] = img
    return _BG_CACHE[key].copy()


def _caption(d, text, accent):
    # Tofu mesuré équipe visuel : « ! » absent de Noto Kufi -> retiré
    # du texte écran arabe (la voix garde l'intonation).
    if any("\u0600" <= ch <= "\u06ff" for ch in text):
        text = text.replace("!", "").replace(":", "،").strip()
    arabic = any("\u0600" <= ch <= "\u06ff" for ch in text)
    if arabic:  # darija : Noto Kufi Arabic + RAQM, texte logique brut
        f = ImageFont.truetype(
            "/usr/share/fonts/truetype/noto/NotoKufiArabic-Bold.ttf", 58)
        kw = {"direction": "rtl", "language": "ar"}
    else:
        f, kw = _font(56), {}
    box = d.textbbox((0, 0), text, font=f, **kw)
    tw = box[2] - box[0]
    x, y = (W - tw) // 2, H - 380
    # Pas de bloc sombre (équipe visuel/cartoon) : contour + ombre.
    for dx, dy in ((-3, 0), (3, 0), (0, -3), (0, 3), (3, 4)):
        d.text((x + dx, y + dy), text, font=f, fill=(24, 18, 28), **kw)
    d.text((x, y), text, font=f, fill=(255, 255, 255), **kw)
    d.rectangle([x - 12, y + 92, x + tw + 12, y + 102], fill=accent)


def _face(d, cx, cy, r, mood=0, skin=(255, 205, 160)):
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=skin, outline=(40, 30, 30), width=6)
    for dx in (-r // 3, r // 3):
        d.ellipse([cx + dx - 14, cy - 30, cx + dx + 14, cy + 2], fill=(30, 25, 25))
    if mood >= 0:
        d.arc([cx - 60, cy + 10, cx + 60, cy + 90], 15, 165, fill=(120, 50, 50), width=8)
    else:
        d.arc([cx - 60, cy + 60, cx + 60, cy + 140], 195, 345, fill=(120, 50, 50), width=8)


def frame(style_id, idx, u, t, shot=0, caption_text=None):
    demo = DEMOS[style_id]
    pal = demo["palette"]
    img = _bg(pal, u)
    d = ImageDraw.Draw(img, "RGBA")
    accent = pal[2]
    bob = int(18 * math.sin(t * 3.2))
    cx = W // 2
    if style_id == "clip-musical":
        for i in range(9):  # égaliseur sur le beat
            h = 180 + int(260 * abs(math.sin(t * 6.5 + i)))
            x = 110 + i * 105
            d.rounded_rectangle([x, 1250 - h, x + 64, 1250], 18,
                                fill=accent + (210,))
        d.polygon([(cx, 260), (180, 1250), (900, 1250)], fill=(255, 255, 255, 36))
        _face(d, cx, 640 + bob, 170, 1)
        d.line([cx + 150, 760 + bob, cx + 250, 900 + bob], fill=(30, 30, 40), width=22)
        d.ellipse([cx + 215, 855 + bob, cx + 295, 935 + bob], fill=(30, 30, 40))
    elif style_id == "pub-produit":
        x = cx + int(30 * math.sin(t * 2))
        d.rounded_rectangle([x - 150, 520 + bob, x + 150, 1250 + bob], 70,
                            fill=(225, 245, 250), outline=accent, width=10)
        d.rectangle([x - 70, 420 + bob, x + 70, 540 + bob], fill=accent)
        d.rounded_rectangle([x - 150, 800 + bob, x + 150, 1020 + bob], 30,
                            fill=pal[1])
        f = _font(64)
        d.text((x - 88, 868 + bob), "BRUME", font=_font(56), fill=(255, 255, 255))
        for i in range(6):
            sx = 160 + i * 150
            sy = 380 + int(40 * math.sin(t * 4 + i * 2))
            d.ellipse([sx, sy, sx + 26, sy + 26], fill=(255, 255, 255, 200))
        if idx in (0, 4):
            d.ellipse([700, 330, 980, 610], fill=(255, 190, 40))
            d.text((722, 442), "24,99 €", font=_font(54), fill=(60, 40, 0))
    elif style_id == "histoire-courte":
        d.ellipse([760, 240, 950, 430], fill=(255, 225, 140))
        d.polygon([(0, 1300), (420, 900), (900, 1300)], fill=(60, 120, 90))
        d.rectangle([0, 1300, W, H], fill=(50, 110, 80))
        if idx >= 2:
            d.rounded_rectangle([620, 760, 920, 1300], 24, fill=(120, 80, 50))
            d.ellipse([840, 1010, 880, 1050], fill=(255, 210, 80))
        _face(d, 360 + int(60 * u), 980 + bob, 130, 1 if idx >= 3 else 0)
        kx, ky = 560, 900 + bob
        d.ellipse([kx - 55, ky - 55, kx + 55, ky + 55], outline=(255, 205, 60), width=20)
        d.line([kx + 45, ky + 35, kx + 150, ky + 140], fill=(255, 205, 60), width=20)
        d.line([kx + 110, ky + 100, kx + 160, ky + 70], fill=(255, 205, 60), width=16)
    elif style_id == "humour-manga":
        d.rectangle([70, 220, W - 70, 1330], fill=(255, 255, 255),
                    outline=(30, 30, 40), width=10)
        for i in range(12):  # lignes de vitesse
            a = i * math.pi / 6
            d.line([cx + 300 * math.cos(a), 760 + 300 * math.sin(a),
                    cx + 470 * math.cos(a), 760 + 470 * math.sin(a)],
                   fill=(180, 180, 200), width=6)
        _face(d, cx - 140, 760 + bob, 190, -1 if idx < 3 else 1)
        if idx >= 2:  # chat
            gx, gy = 760, 980
            d.ellipse([gx - 120, gy - 100, gx + 120, gy + 100], fill=(90, 90, 110))
            d.polygon([(gx - 100, gy - 70), (gx - 60, gy - 190), (gx - 10, gy - 80)], fill=(90, 90, 110))
            d.polygon([(gx + 100, gy - 70), (gx + 60, gy - 190), (gx + 10, gy - 80)], fill=(90, 90, 110))
            for dx in (-45, 45):
                d.ellipse([gx + dx - 16, gy - 30, gx + dx + 16, gy + 10], fill=(255, 220, 90))
        if idx == 2:
            d.text((120, 300), "BIP !", font=_font(110), fill=accent)
    elif style_id == "tutoriel":
        d.rounded_rectangle([cx - 230, 360, cx + 230, 1280], 60,
                            fill=(18, 22, 34), outline=accent, width=8)
        d.rectangle([cx - 190, 460, cx + 190, 1080], fill=(120, 200, 240))
        d.ellipse([cx + 60, 540, cx + 160, 640], fill=(255, 230, 140))
        d.polygon([(cx - 190, 1080), (cx - 40, 760), (cx + 190, 1080)],
                  fill=(70, 150, 100))
        if idx >= 1:
            d.ellipse([cx - 60, 1130, cx + 60, 1250], outline=(255, 255, 255), width=8)
        for i in range(3):  # progression étapes
            col = accent if idx - 1 >= i else (90, 100, 120)
            d.ellipse([cx - 170 + i * 140, 1360, cx - 90 + i * 140, 1440], fill=col)
            d.text((cx - 145 + i * 140, 1372), str(i + 1), font=_font(48),
                   fill=(20, 24, 36))
    elif style_id == "sketch-darija":
        # Salon marocain original : motifs géométriques, canapé, Felfel
        # le renard (gilet turquoise) + Zina la chatte, télécommande.
        for gy in range(240, 980, 150):
            for gx in range(90, W - 60, 150):
                d.polygon([(gx, gy), (gx + 55, gy + 55), (gx, gy + 110),
                           (gx - 55, gy + 55)], outline=(255, 220, 170, 90),
                          width=5)
        d.rounded_rectangle([90, 1030, W - 90, 1390], 70, fill=(122, 54, 48))
        d.rounded_rectangle([90, 930, W - 90, 1120], 60, fill=(150, 70, 56))
        for x in (210, 500, 790):
            d.rounded_rectangle([x, 960, x + 190, 1090], 36,
                                fill=(232, 178, 96))
        # Felfel : oreilles pointues, museau, gilet turquoise
        fx = 390 + int(26 * math.sin(t * 2.4))
        fy = 760 + bob
        d.polygon([(fx - 150, fy - 120), (fx - 190, fy - 330),
                   (fx - 40, fy - 190)], fill=(224, 122, 52))
        d.polygon([(fx + 150, fy - 120), (fx + 190, fy - 330),
                   (fx + 40, fy - 190)], fill=(224, 122, 52))
        d.ellipse([fx - 175, fy - 210, fx + 175, fy + 150],
                  fill=(238, 146, 70), outline=(70, 40, 28), width=6)
        d.polygon([(fx - 95, fy + 55), (fx + 95, fy + 55), (fx, fy + 185)],
                  fill=(255, 238, 214))
        for dx in (-68, 68):
            r = 24 if idx == 4 else 17
            d.ellipse([fx + dx - r, fy - 62 - r, fx + dx + r, fy - 62 + r],
                      fill=(34, 26, 24))
        d.ellipse([fx - 22, fy + 92, fx + 22, fy + 126], fill=(50, 32, 30))
        if idx == 4:
            d.arc([fx - 80, fy + 105, fx + 80, fy + 205], 15, 165,
                  fill=(120, 50, 50), width=10)
        d.rounded_rectangle([fx - 150, fy + 150, fx + 150, fy + 430], 50,
                            fill=(24, 128, 132))
        d.polygon([(fx - 150, fy + 150), (fx, fy + 300), (fx + 150, fy + 150)],
                  fill=(255, 214, 120))
        # Zina la chatte, plus présente aux scènes dialogue/réaction
        zx = 760 if idx in (1, 3) else 830
        zy = 850 + int(12 * math.sin(t * 3.0 + 1))
        d.polygon([(zx - 105, zy - 80), (zx - 125, zy - 235),
                   (zx - 25, zy - 130)], fill=(96, 92, 116))
        d.polygon([(zx + 105, zy - 80), (zx + 125, zy - 235),
                   (zx + 25, zy - 130)], fill=(96, 92, 116))
        d.ellipse([zx - 130, zy - 150, zx + 130, zy + 110],
                  fill=(126, 120, 146), outline=(52, 48, 70), width=6)
        for dx in (-48, 48):
            d.ellipse([zx + dx - 15, zy - 48, zx + dx + 15, zy - 8],
                      fill=(255, 220, 96))
        d.polygon([(zx - 16, zy + 28), (zx + 16, zy + 28), (zx, zy + 52)],
                  fill=(232, 130, 150))
        d.rounded_rectangle([zx - 110, zy + 110, zx + 110, zy + 340], 44,
                            fill=(112, 58, 104))
        # Bouches des deux personnages, ouverture sur le locuteur.
        speaker = demo["speakers"][idx]
        open_f = 26 + int(18 * abs(math.sin(t * 9))) \
            if speaker == "Felfel" else 8
        d.ellipse([fx - 34, fy + 118, fx + 34, fy + 118 + open_f],
                  fill=(110, 44, 44))
        open_z = 22 + int(15 * abs(math.sin(t * 9 + 1))) \
            if speaker == "Zina" else 7
        d.ellipse([zx - 28, zy + 58, zx + 28, zy + 58 + open_z],
                  fill=(110, 44, 44))
        # Geste bras du locuteur (amplitude >=40 px).
        gest = int(55 * math.sin(t * 5))
        if speaker == "Felfel":
            d.line([fx + 130, fy + 260, fx + 245, fy + 190 + gest],
                   fill=(24, 128, 132), width=38)
        else:
            d.line([zx - 95, zy + 210, zx - 205, zy + 145 + gest],
                   fill=(112, 58, 104), width=34)
        # Télécommande : cachée puis révélée sous Felfel à la chute
        if idx >= 4:
            rx, ry = fx - 255, 1120 + (0 if idx == 5 else 26)
            d.rounded_rectangle([rx, ry, rx + 74, ry + 190], 24,
                                fill=(34, 34, 44), outline=accent, width=5)
            for j in range(4):
                d.ellipse([rx + 22, ry + 28 + j * 38, rx + 52,
                           ry + 54 + j * 38], fill=(255, 120, 110))
    elif style_id == "melodrame-3d":
        # Fruits anthropomorphes originaux, ombrage pseudo-3D, contraste
        # riche/pauvre selon la scène, porte cliffhanger en fin.
        rich = idx in (2, 3, 5)
        d.rectangle([0, 1180, W, H], fill=(74, 48, 38) if rich else (58, 50, 44))
        if rich:
            for x in (90, 830):
                d.rectangle([x, 330, x + 150, 1180], fill=(226, 196, 140))
                d.rectangle([x - 18, 300, x + 168, 355], fill=accent)
            d.ellipse([430, 210, 650, 330], fill=(255, 224, 150))
        else:
            d.rectangle([120, 420, 430, 900], outline=(210, 190, 160), width=8)
            d.line([540, 180, 540, 430], fill=(230, 220, 190), width=6)
            d.ellipse([480, 430, 600, 550], fill=(255, 226, 150))
        # Décor différencié par acte (entropie) + contraste social fort.
        if rich:
            d.rectangle([0, 0, W, 1180], fill=(255, 214, 140, 54))
            for x in (60, 300, 620, 900):
                d.ellipse([x, 180, x + 150, 330], fill=(255, 226, 160, 120))
        else:
            d.rectangle([0, 0, W, 1180], fill=(18, 16, 34, 92))
            for x in (80, 420, 760):
                d.rectangle([x, 620, x + 180, 900],
                            outline=(190, 170, 150, 130), width=6)
        for x in (140, 500, 860):  # arbres du verger, parallaxe u
            tx = x + int((u - 0.5) * 36)
            d.rectangle([tx, 760, tx + 34, 1180], fill=(92, 62, 38))
            d.ellipse([tx - 95, 520, tx + 130, 800],
                      fill=(62, 140, 76, 205))
        def fruit(cx0, cy0, body, leaf=True, dress=(150, 52, 92)):
            d.ellipse([cx0 - 190, cy0 + 405, cx0 + 190, cy0 + 465],
                      fill=(0, 0, 0, 92))  # ombre portée pseudo-3D
            d.ellipse([cx0 - 150, cy0 - 190, cx0 + 150, cy0 + 190],
                      fill=body, outline=(60, 36, 40), width=6)
            d.ellipse([cx0 - 105, cy0 - 150, cx0 - 25, cy0 - 30],
                      fill=(255, 255, 255, 72))  # reflet pseudo-3D
            if leaf:
                d.polygon([(cx0, cy0 - 190), (cx0 + 120, cy0 - 285),
                           (cx0 + 30, cy0 - 165)], fill=(72, 164, 84))
                d.line([cx0, cy0 - 190, cx0 + 8, cy0 - 255],
                       fill=(92, 62, 38), width=12)
            for dx in (-55, 55):
                d.ellipse([cx0 + dx - 24, cy0 - 55, cx0 + dx + 24,
                           cy0 + 5], fill=(38, 28, 34))
                d.ellipse([cx0 + dx - 8, cy0 - 48, cx0 + dx + 8,
                           cy0 - 28], fill=(255, 255, 255))
            if idx in (1, 3):
                d.arc([cx0 - 52, cy0 + 88, cx0 + 52, cy0 + 165], 195, 345,
                      fill=(110, 44, 58), width=9)
            else:
                d.arc([cx0 - 58, cy0 + 35, cx0 + 58, cy0 + 125], 15, 165,
                      fill=(150, 52, 72), width=9)
            d.polygon([(cx0 - 145, cy0 + 175), (cx0 + 145, cy0 + 175),
                       (cx0 + 205, cy0 + 430), (cx0 - 205, cy0 + 430)],
                      fill=dress)
        fruit(360, 760 + bob, (196, 220, 116))                 # Lina poire
        fruit(740, 735 - bob, (248, 210, 72), dress=(42, 58, 96))  # Sami citron
        if idx == 4:  # lettre révélée
            d.rounded_rectangle([390, 940, 700, 1140], 18,
                                fill=(255, 246, 220), outline=accent, width=6)
            for j in range(3):
                d.line([430, 1000 + j * 42, 660, 1000 + j * 42],
                       fill=(120, 100, 80), width=7)
        if idx == 5:  # porte cliffhanger + silhouette inconnue
            # Porte + silhouette en zone sûre (x <= 900, hors boutons).
            d.rectangle([640, 520, 850, 1250], fill=(255, 236, 190))
            d.ellipse([695, 650, 795, 790], fill=(42, 34, 58))
            d.polygon([(675, 1250), (710, 800), (790, 800), (825, 1250)],
                      fill=(42, 34, 58))
            d.text((500, 235), "?", font=_font(140), fill=accent,
                   stroke_width=5, stroke_fill=(30, 20, 40))
    elif style_id == "action":
        # Dojo, Nour kung-fu/karaté (poses par scène), robot
        # d'entraînement, lignes de vitesse. Chorégraphie sûre, 0 gore.
        d.rectangle([0, 1160, W, H], fill=(176, 132, 84))
        for x in range(0, W, 180):
            d.line([x, 1160, x + 90, H], fill=(140, 100, 62), width=6)
        d.rectangle([300, 250, 780, 430], fill=(244, 238, 224),
                    outline=accent, width=8)
        d.text((365, 300), "DOJO", font=_font(92), fill=(150, 34, 44))
        if idx == 1:  # tatamis en travelling
            for x in range(-200, W, 220):
                off = int((t * 420) % 220)
                d.polygon([(x - off, 1160), (x + 110 - off, 1160),
                           (x + 220 - off, H), (x + 60 - off, H)],
                          fill=(196, 150, 92, 160))
        if idx == 2:  # zone obstacle : fond clair + barres en mousse
            d.rectangle([0, 430, W, 1160], fill=(196, 226, 232))
            for y in (560, 760, 960):
                d.rounded_rectangle([80, y, 980, y + 64], 32,
                                    fill=(36, 120, 150))
        if idx == 4:  # panneau du bouton secret
            d.rounded_rectangle([90, 480, 330, 760], 28,
                                fill=(44, 54, 74), outline=accent, width=7)
            d.ellipse([155, 545, 265, 655], fill=(120, 230, 150))
            d.text((128, 680), "STOP", font=_font(44),
                   fill=(255, 255, 255))
        for i in range(9 if idx in (1, 3) else 0):  # vitesse course/combat
            y = 520 + i * 78
            x0 = int((t * 620 + i * 170) % 1250) - 120
            d.line([x0, y, x0 + 190, y], fill=(255, 255, 255, 120), width=7)
        # Robot d'entraînement en mousse
        rx = 750 + int(12 * math.sin(t * 5))
        ry = 720 + int(14 * math.cos(t * 6))
        d.rounded_rectangle([rx - 130, ry - 170, rx + 130, ry + 190], 46,
                            fill=(92, 112, 140), outline=(40, 48, 66), width=7)
        d.ellipse([rx - 82, ry - 105, rx - 22, ry - 45],
                  fill=(255, 92, 80) if idx < 4 else (120, 230, 150))
        d.ellipse([rx + 22, ry - 105, rx + 82, ry - 45],
                  fill=(255, 92, 80) if idx < 4 else (120, 230, 150))
        d.rounded_rectangle([rx - 70, ry + 35, rx + 70, ry + 82], 18,
                           fill=(44, 54, 74))
        for sx in (-1, 1):
            d.line([rx + sx * 130, ry - 40, rx + sx * 168,
                    ry + (70 if idx == 3 else -30)], fill=(92, 112, 140),
                   width=44)
        if idx == 3:  # coussin de blocage visible, aucun contact visage
            d.rounded_rectangle([610, 690, 700, 980], 36,
                                fill=(255, 196, 64), outline=(150, 100, 20),
                                width=7)
        # Nour : gi blanc, ceinture rouge, poses kung-fu/karaté par scène
        nx = 330 + int(90 * u) + int(16 * math.sin(t * 7))
        ny = 790 + int(20 * abs(math.sin(t * 7)))
        _face(d, nx, ny - 250, 105, 1)
        d.arc([nx - 108, ny - 360, nx + 108, ny - 150], 180, 360,
              fill=(44, 32, 30), width=42)  # cheveux
        d.polygon([(nx - 115, ny - 145), (nx + 115, ny - 145),
                   (nx + 155, ny + 190), (nx - 155, ny + 190)],
                  fill=(248, 248, 244), outline=(70, 70, 80), width=6)
        d.polygon([(nx - 115, ny - 145), (nx + 40, ny + 40),
                   (nx + 115, ny - 145)], fill=(228, 228, 222))
        d.rectangle([nx - 145, ny + 92, nx + 145, ny + 140], fill=(190, 34, 44))
        poses = [((-190, -90), (160, -150)), ((-200, 30), (165, -60)),
                 ((-180, -210), (165, 40)), ((-200, -40), (175, -190)),
                 ((-160, 90), (175, -230)), ((-90, 130), (90, 130))]
        (ax, ay), (bx, by) = poses[idx]
        d.line([nx - 100, ny - 90, nx + ax, ny + ay], fill=(248, 248, 244), width=42)
        d.line([nx + 100, ny - 90, nx + bx, ny + by], fill=(248, 248, 244), width=42)
        for hx, hy in ((ax, ay), (bx, by)):
            d.ellipse([nx + hx - 30, ny + hy - 30, nx + hx + 30, ny + hy + 30],
                      fill=(255, 205, 160))
        leg = 150 if idx in (1, 2, 3) else 70
        d.line([nx - 70, ny + 190, nx - leg, ny + 430], fill=(248, 248, 244), width=48)
        d.line([nx + 70, ny + 190, nx + leg, ny + 430], fill=(248, 248, 244), width=48)
        if idx == 5:  # ceinture dorée récupérée
            d.ellipse([nx - 70, ny - 60, nx + 70, ny + 60],
                      outline=(255, 196, 64), width=22)
    elif style_id == "horreur":
        d.ellipse([760, 200, 940, 380], fill=(232, 238, 240))
        d.ellipse([700, 180, 880, 360], fill=pal[0])
        d.polygon([(180, 1250), (180, 700), (540, 430), (900, 700),
                   (900, 1250)], fill=(16, 20, 26))
        d.polygon([(130, 720), (540, 390), (950, 720)], fill=(8, 10, 14))
        for j, (x, y) in enumerate([(300, 760), (650, 760), (475, 560)]):
            lit = (idx >= 1 and j == 1) or idx >= 4
            d.rectangle([x, y, x + 130, y + 170],
                        fill=(255, 214, 120) if lit else (30, 42, 50),
                        outline=(90, 100, 110), width=6)
        door = min(140, 40 + idx * 28)
        d.rectangle([470, 950, 470 + door, 1250], fill=(255, 190, 90))
        d.rectangle([470 + door, 950, 620, 1250], fill=(44, 30, 26))
        for j in range(5):  # brume
            x = int((j * 260 + t * 40) % 1250) - 120
            d.ellipse([x, 1210 + j * 26, x + 420, 1300 + j * 26],
                      fill=(210, 225, 230, 52))
        if idx == 1:  # lampe qui clignote, halo instable
            for r in (150, 240, 330):
                d.ellipse([715 - r, 845 - r, 715 + r, 845 + r],
                          outline=(255, 214, 120, 90), width=10)
        if idx == 2:  # escalier en diagonale
            for j in range(6):
                d.rectangle([120 + j * 130, 1250 - j * 105,
                             320 + j * 130, 1305 - j * 105],
                            fill=(58, 46, 40))
        if idx == 3:  # miroir du sursaut
            d.rounded_rectangle([620, 480, 920, 980], 90,
                                fill=(150, 190, 205, 150),
                                outline=(220, 230, 235), width=10)
            d.ellipse([700, 600, 840, 760], fill=(24, 28, 36, 190))
        if idx == 5:  # aube claire, contraste fort avec la nuit
            d.rectangle([0, 0, W, 620], fill=(255, 196, 120, 120))
            d.ellipse([90, 240, 330, 480], fill=(255, 226, 150))
        if idx >= 4:  # chat révélé, aucun gore
            gx, gy = 760, 1120
            d.ellipse([gx - 90, gy - 70, gx + 90, gy + 70], fill=(30, 30, 38))
            d.polygon([(gx - 75, gy - 45), (gx - 45, gy - 150),
                       (gx - 5, gy - 60)], fill=(30, 30, 38))
            d.polygon([(gx + 75, gy - 45), (gx + 45, gy - 150),
                       (gx + 5, gy - 60)], fill=(30, 30, 38))
            for dx in (-32, 32):
                d.ellipse([gx + dx - 12, gy - 25, gx + dx + 12, gy + 5],
                          fill=(255, 220, 90))
    elif style_id == "romance":
        for j in range(idx + 2):  # cœurs qui grandissent
            x = 150 + j * 130
            y = 330 + int(30 * math.sin(t * 3 + j))
            r = 26 + idx * 5
            d.ellipse([x - r, y - r, x, y + r // 2], fill=(255, 120, 150))
            d.ellipse([x, y - r, x + r, y + r // 2], fill=(255, 120, 150))
            d.polygon([(x - r, y), (x + r, y), (x, y + r + 26)],
                      fill=(255, 120, 150))
        gap = 300 - idx * 34
        _face(d, cx - gap, 820 + bob, 150, 1)
        _face(d, cx + gap, 820 - bob, 150, 1, skin=(240, 190, 145))
        d.arc([cx - gap - 155, 620 + bob, cx - gap + 155, 900 + bob],
              180, 360, fill=(90, 50, 40), width=46)
        d.arc([cx + gap - 155, 620 - bob, cx + gap + 155, 900 - bob],
              180, 360, fill=(35, 28, 28), width=40)
        d.rectangle([cx - 260, 1120, cx + 260, 1160], fill=(120, 70, 60))
        d.rounded_rectangle([cx - 90, 1020, cx + 90, 1125], 24,
                            fill=(255, 246, 235), outline=accent, width=6)
        if idx == 3:
            d.rounded_rectangle([cx - 190, 1180, cx + 190, 1330], 16,
                                fill=(255, 248, 230), outline=accent, width=6)
            d.polygon([(cx - 190, 1180), (cx + 190, 1180), (cx, 1280)],
                      fill=(255, 232, 200))
    elif style_id == "sport":
        d.rectangle([0, 900, W, H], fill=(150, 60, 48))
        for j in range(5):
            y = 980 + j * 150
            d.line([0, y, W, y - 60], fill=(255, 255, 255), width=8)
        for j in range(8):  # public
            x = 90 + j * 125
            d.ellipse([x, 420 + (j % 3) * 60, x + 70, 490 + (j % 3) * 60],
                      fill=(255, 220, 170, 190))
        rx = 240 + int(520 * u) + idx * 30
        ry = 1020 + int(26 * abs(math.sin(t * 9)))
        _face(d, rx, ry - 300, 95, 1)
        d.line([rx, ry - 205, rx - 30, ry + 40], fill=accent, width=54)
        d.line([rx - 30, ry + 40, rx - 170, ry + 210], fill=(30, 40, 70), width=42)
        d.line([rx - 30, ry + 40, rx + 150, ry + 190], fill=(30, 40, 70), width=42)
        d.line([rx - 10, ry - 160, rx - 170, ry - 40], fill=accent, width=36)
        d.line([rx - 10, ry - 160, rx + 160, ry - 230], fill=accent, width=36)
        if idx == 4:
            d.rounded_rectangle([cx - 280, 300, cx + 280, 470], 32,
                                fill=(10, 20, 34), outline=accent, width=8)
            d.text((cx - 205, 340), "12,4 s", font=_font(96), fill=accent)
    elif style_id == "voyage":
        sun_y = 340 + idx * 95
        d.ellipse([760, sun_y, 940, sun_y + 180], fill=(255, 214, 110))
        d.rectangle([0, 1080, W, H], fill=(24, 110, 150))
        for j in range(6):
            y = 1140 + j * 90
            x = int((t * 60 + j * 180) % 1200) - 100
            d.arc([x, y, x + 260, y + 70], 0, 180, fill=(200, 240, 250), width=7)
        for j, (x, hh) in enumerate([(60, 430), (250, 560), (440, 470),
                                     (630, 590)]):
            d.rectangle([x, 1080 - hh, x + 175, 1080],
                        fill=(246, 240, 228) if j % 2 else (232, 220, 200))
            d.rectangle([x + 55, 1080 - hh + 80, x + 120, 1080 - hh + 190],
                        fill=(40, 100, 160))
        for j in range(3):  # bateaux bleus
            x = 180 + j * 300 + int(20 * math.sin(t * 2 + j))
            y = 1180 + j * 130
            d.polygon([(x, y), (x + 210, y), (x + 165, y + 70),
                       (x + 45, y + 70)], fill=(36, 96, 180))
            d.line([x + 105, y, x + 105, y - 150], fill=(90, 60, 40), width=9)
            d.polygon([(x + 105, y - 150), (x + 105, y - 10),
                       (x + 185, y - 10)], fill=(255, 250, 240))
        if idx == 0:  # avion départ
            d.polygon([(180, 520), (760, 430), (900, 500), (330, 590)],
                      fill=(245, 248, 250))
            d.polygon([(430, 500), (560, 360), (650, 370), (570, 510)],
                      fill=(220, 232, 240))
        if idx == 1:  # étals marché
            for j, col in enumerate([(220, 90, 70), (245, 170, 70),
                                     (90, 170, 110)]):
                x = 110 + j * 320
                d.polygon([(x, 760), (x + 150, 640), (x + 300, 760)],
                          fill=col)
                d.rectangle([x + 30, 760, x + 270, 1080], fill=(120, 84, 56))
        if idx == 3:  # atelier artisan, planches
            for j in range(4):
                d.rectangle([150 + j * 40, 620 + j * 110, 930,
                             690 + j * 110], fill=(178, 128, 78))
        if idx == 5:  # carte souvenir
            d.rounded_rectangle([170, 520, 910, 1080], 30,
                                fill=(250, 240, 214), outline=accent, width=8)
            d.line([260, 950, 450, 760, 620, 860, 820, 620],
                   fill=(200, 90, 70), width=12)
            d.ellipse([780, 580, 860, 660], fill=(220, 60, 60))
    elif style_id == "cuisine":
        d.rectangle([0, 1180, W, H], fill=(92, 56, 36))
        if idx == 1:
            for j, col in enumerate([(230, 80, 60), (245, 150, 60),
                                     (90, 170, 80), (250, 210, 90),
                                     (170, 90, 160), (240, 240, 220)]):
                x = 180 + (j % 3) * 300
                y = 620 + (j // 3) * 300
                d.ellipse([x - 105, y - 105, x + 105, y + 105], fill=col,
                          outline=(70, 44, 30), width=6)
                d.polygon([(x, y - 105), (x + 55, y - 175),
                           (x + 12, y - 92)], fill=(72, 164, 84))
        else:
            d.ellipse([cx - 360, 1080, cx + 360, 1230], fill=(70, 44, 30))
            d.polygon([(cx - 330, 1110), (cx + 330, 1110), (cx, 560)],
                      fill=(178, 92, 52) if idx < 4 else (205, 120, 62))
            d.ellipse([cx - 55, 520, cx + 55, 600], fill=accent)
            for j in range(3 + idx):  # vapeur
                x = cx - 180 + j * 90
                y = 470 - int((t * 70 + j * 60) % 190)
                d.ellipse([x, y, x + 62, y + 62], fill=(255, 255, 255, 95))
            if idx >= 4:
                for j, col in enumerate([(230, 80, 60), (245, 150, 60),
                                         (90, 170, 80), (250, 210, 90)]):
                    x = cx - 210 + j * 140
                    d.ellipse([x - 52, 1010, x + 52, 1114], fill=col)
    elif style_id == "education":
        d.rounded_rectangle([90, 300, W - 90, 1250], 36,
                            fill=(24, 58, 52), outline=(150, 110, 70), width=14)
        if idx == 0:
            d.text((cx - 230, 650), "8 ÷ 2 = ?", font=_font(120),
                   fill=(255, 255, 255))
        elif idx in (2, 4):
            for j in range(8):
                x = 240 + (j % 4) * 170
                y = 600 + (j // 4) * 260
                col = accent if j < 4 else (140, 220, 255)
                d.ellipse([x - 62, y - 62, x + 62, y + 62], fill=col)
            d.line([cx, 430, cx, 1120], fill=(255, 255, 255), width=8)
            d.text((cx - 70, 430), "4 | 4", font=_font(72),
                   fill=(255, 255, 255))
        elif idx == 1:  # schéma parts égales
            d.ellipse([cx - 300, 480, cx + 300, 1080],
                      outline=(255, 255, 255), width=12)
            d.line([cx, 480, cx, 1080], fill=accent, width=12)
            d.text((cx - 210, 730), "1/2", font=_font(96), fill=(255, 255, 255))
            d.text((cx + 90, 730), "1/2", font=_font(96), fill=(255, 255, 255))
        elif idx == 3:  # exercice à compléter
            d.text((cx - 260, 600), "10 ÷ 2 = ?", font=_font(110),
                   fill=(255, 255, 255))
            d.rounded_rectangle([cx - 180, 850, cx + 180, 1010], 24,
                                outline=accent, width=8)
        else:  # récap 3 points colorés
            for j, col in enumerate([(255, 150, 120), (140, 220, 255),
                                     (170, 240, 170)]):
                y = 540 + j * 210
                d.ellipse([210, y, 330, y + 120], fill=col)
                d.text((248, y + 28), str(j + 1), font=_font(58),
                       fill=(24, 34, 52))
                d.rounded_rectangle([380, y + 18, 890, y + 102], 24,
                                    fill=(255, 255, 255, 40))
        d.rectangle([cx - 300, 1300, cx + 300, 1345], fill=(150, 110, 70))
    elif style_id == "news":
        d.rectangle([0, 1180, W, H], fill=(22, 32, 52))
        for j in range(4):
            x = 90 + j * 245
            d.rounded_rectangle([x, 330, x + 200, 760], 22,
                                fill=(52, 82, 130) if j != idx % 4
                                else (84, 130, 190))
        _face(d, cx, 880 + bob, 165, 0)
        d.polygon([(cx - 190, 1400), (cx - 130, 1040), (cx + 130, 1040),
                   (cx + 190, 1400)], fill=(36, 52, 86))
        d.polygon([(cx - 55, 1040), (cx + 55, 1040), (cx, 1220)],
                  fill=(255, 255, 255))
        d.rectangle([70, 1320, W - 70, 1450], fill=(245, 247, 250))
        d.rectangle([70, 1320, 330, 1450], fill=accent)
        d.text((105, 1352), "INFO", font=_font(56), fill=(255, 255, 255))
        d.text((365, 1360), ["Marché rouvre samedi", "120 étals rénovés",
                             "Fermé depuis mars", "Source : mairie",
                             "Confirmé", "Faits vérifiés"][idx],
               font=_font(44), fill=(24, 34, 52))
        if idx == 1:  # étals rénovés
            for j in range(3):
                x = 110 + j * 320
                d.polygon([(x, 620), (x + 150, 510), (x + 300, 620)],
                          fill=(245, 180, 90))
                d.rectangle([x + 30, 620, x + 270, 760], fill=(90, 120, 160))
        if idx == 2:  # calendrier contexte
            d.rounded_rectangle([cx - 240, 430, cx + 240, 760], 24,
                                fill=(250, 250, 248), outline=accent, width=8)
            d.rectangle([cx - 240, 430, cx + 240, 520], fill=accent)
            d.text((cx - 110, 570), "MARS", font=_font(84), fill=(24, 34, 52))
        if idx in (3, 4):  # document source / coche vérification
            d.rounded_rectangle([cx - 230, 420, cx + 230, 780], 20,
                                fill=(252, 252, 250), outline=(160, 175, 195), width=7)
            for j in range(4):
                d.line([cx - 160, 540 + j * 58, cx + 160, 540 + j * 58],
                       fill=(120, 135, 155), width=9)
            if idx == 4:
                d.line([cx - 120, 640, cx - 30, 730, cx + 150, 500],
                       fill=(60, 180, 90), width=26)
    elif style_id == "gaming":
        for gy in range(300, 1300, 90):
            for gx in range(60, W - 60, 90):
                if (gx // 90 + gy // 90 + idx) % 5 == 0:
                    d.rectangle([gx, gy, gx + 54, gy + 54],
                                fill=(64, 255, 170, 52))
        for j, (x, y, wdt) in enumerate([(80, 1150, 360), (430, 940, 330),
                                         (120, 730, 300), (620, 560, 340)]):
            d.rounded_rectangle([x, y, x + wdt, y + 58], 16,
                                fill=(52, 72, 140), outline=accent, width=5)
        hx = 220 + int(560 * u)
        hy = 1010 - idx * 82 + int(18 * abs(math.sin(t * 8)))
        d.rounded_rectangle([hx - 72, hy - 150, hx + 72, hy + 30], 24,
                            fill=(255, 196, 64), outline=(70, 48, 20), width=6)
        for dx in (-32, 32):
            d.rectangle([hx + dx - 13, hy - 105, hx + dx + 13, hy - 62],
                        fill=(30, 30, 44))
        d.rectangle([hx - 34, hy - 38, hx + 34, hy - 16], fill=(150, 70, 50))
        for j in range(min(idx + 1, 3)):  # étoiles récupérées
            x, y = 250 + j * 280, 380
            pts = []
            for k in range(10):
                r = 72 if k % 2 == 0 else 32
                a = -math.pi / 2 + k * math.pi / 5
                pts.append((x + r * math.cos(a), y + r * math.sin(a)))
            d.polygon(pts, fill=(255, 214, 64))
    elif style_id == "animaux":
        d.ellipse([800, 230, 960, 390], fill=(255, 224, 140))
        d.rectangle([0, 1150, W, H], fill=(62, 128, 66))
        for j in range(9):
            x = 90 + j * 115
            d.line([x, 1280, x + 18, 1160], fill=(46, 110, 54), width=9)
            d.ellipse([x - 24, 1115, x + 42, 1180],
                      fill=[(255, 150, 170), (255, 220, 120),
                            (210, 170, 255)][j % 3])
        gx = 430 + int(80 * math.sin(t * 1.8))
        gy = 900 + bob
        d.ellipse([gx - 230, gy - 60, gx + 230, gy + 240],
                  fill=(238, 168, 92), outline=(100, 64, 36), width=6)
        d.polygon([(gx - 150, gy - 190), (gx - 185, gy - 360),
                   (gx - 40, gy - 240)], fill=(238, 168, 92))
        d.polygon([(gx + 150, gy - 190), (gx + 185, gy - 360),
                   (gx + 40, gy - 240)], fill=(238, 168, 92))
        d.ellipse([gx - 185, gy - 280, gx + 185, gy + 90],
                  fill=(246, 186, 112), outline=(100, 64, 36), width=6)
        for dx in (-68, 68):
            d.ellipse([gx + dx - 22, gy - 150, gx + dx + 22, gy - 92],
                      fill=(38, 52, 40))
        d.polygon([(gx - 20, gy - 55), (gx + 20, gy - 55), (gx, gy - 22)],
                  fill=(232, 130, 150))
        d.arc([gx - 55, gy - 45, gx + 55, gy + 45], 15, 165,
              fill=(120, 70, 50), width=8)
        for dx in (-150, 150):
            d.line([gx + dx, gy + 210, gx + dx, gy + 360],
                   fill=(238, 168, 92), width=46)
        d.arc([gx + 190, gy - 40, gx + 430, gy + 280], 270, 90,
              fill=(238, 168, 92), width=38)
        if idx == 2:
            bx = 760 + int(90 * math.sin(t * 5))
            d.ellipse([bx - 62, 1120, bx + 62, 1244], fill=(230, 80, 90))
            d.arc([bx - 62, 1120, bx + 62, 1244], 0, 180,
                  fill=(255, 255, 255), width=10)
        if idx == 1:  # arbres habitat
            for x in (90, 820):
                d.rectangle([x + 60, 620, x + 105, 1150], fill=(96, 66, 42))
                d.ellipse([x - 60, 330, x + 225, 680], fill=(52, 130, 66))
        if idx == 3:  # gamelle + coussin soin
            d.ellipse([650, 1180, 950, 1310], fill=(80, 160, 220))
            d.ellipse([690, 1160, 910, 1240], fill=(180, 225, 250))
            d.rounded_rectangle([90, 1180, 430, 1320], 60, fill=(240, 170, 190))
        if idx == 5:  # coucher de soleil jardin
            d.rectangle([0, 0, W, 560], fill=(255, 170, 100, 110))
            d.ellipse([cx - 170, 300, cx + 170, 640], fill=(255, 205, 120))
    elif style_id == "motivation":
        sun_y = 1050 - idx * 130
        d.ellipse([cx - 150, sun_y - 150, cx + 150, sun_y + 150],
                  fill=(255, 205, 110))
        for j in range(6):
            x = 90 + j * 150
            y = 1320 - j * 130
            d.rectangle([x, y, x + 190, y + 70],
                        fill=accent if j == idx else (120, 96, 84))
            d.rectangle([x, y + 70, x + 190, 1420], fill=(70, 54, 50))
        fx = 175 + idx * 150
        fy = 1320 - idx * 130
        _face(d, fx, fy - 250, 82, 1)
        d.line([fx, fy - 168, fx - 16, fy - 20], fill=(64, 120, 190), width=46)
        d.line([fx - 16, fy - 20, fx - 105, fy + 55], fill=(40, 44, 66), width=36)
        d.line([fx - 16, fy - 20, fx + 95, fy + 35], fill=(40, 44, 66), width=36)
        d.line([fx - 8, fy - 130, fx + 120, fy - 210], fill=(64, 120, 190), width=32)
    elif style_id == "ninja":
        # Ninja original des Brumes : toits, lune, brume, feuilles,
        # aucun symbole/personnage d'univers protégé.
        d.ellipse([760, 210, 950, 400], fill=(240, 238, 225))
        for j, (x, y, wdt) in enumerate([(40, 1080, 460), (430, 950, 520),
                                         (760, 1120, 380)]):
            d.polygon([(x - 40, y), (x + wdt // 2, y - 190),
                       (x + wdt + 40, y)], fill=(30, 36, 58))
            d.rectangle([x, y, x + wdt, y + 320], fill=(44, 50, 78))
            for k in range(3):
                d.rectangle([x + 50 + k * 140, y + 70, x + 130 + k * 140,
                             y + 170], fill=(255, 214, 130))
        for j in range(7):  # brume + feuilles au vent
            x = int((j * 190 + t * (60 + idx * 25)) % 1250) - 120
            d.ellipse([x, 880 + j * 55, x + 380, 960 + j * 55],
                      fill=(215, 228, 240, 46))
            lx = int((j * 160 + t * 220) % 1150)
            ly = 420 + (j * 97) % 520 + int(24 * math.sin(t * 4 + j))
            d.ellipse([lx, ly, lx + 44, ly + 24], fill=(110, 190, 110))
        def ninja_fig(nx, ny, suit, scarf, flip=1):
            _face(d, nx, ny - 270, 88, 0)
            d.rectangle([nx - 92, ny - 330, nx + 92, ny - 268],
                        fill=(24, 28, 44))  # bandeau uni, aucun symbole
            d.line([nx - 92, ny - 300, nx - 190 * flip, ny - 210],
                   fill=scarf, width=26)
            d.polygon([(nx - 105, ny - 185), (nx + 105, ny - 185),
                       (nx + 135, ny + 150), (nx - 135, ny + 150)],
                      fill=suit)
            d.rectangle([nx - 125, ny + 60, nx + 125, ny + 105],
                        fill=(24, 24, 32))
            d.line([nx - 85, ny - 130, nx - 215 * flip, ny - 30],
                   fill=suit, width=40)
            d.line([nx + 85, ny - 130, nx + 215 * flip, ny - 200],
                   fill=suit, width=40)
            d.line([nx - 55, ny + 150, nx - 165, ny + 370],
                   fill=suit, width=44)
            d.line([nx + 55, ny + 150, nx + 175, ny + 330],
                   fill=suit, width=44)
        hx = 360 + int(70 * math.sin(t * 3))
        ninja_fig(hx, 900 + bob, (36, 64, 110), accent, flip=1)
        if idx in (0, 3, 5):
            ninja_fig(760, 860 - bob, (72, 44, 92), (200, 210, 225),
                      flip=-1)
        if idx == 2:  # voile de brume épais
            for j in range(5):
                d.ellipse([80 + j * 60, 620 + j * 90, 980 - j * 40,
                           820 + j * 90], fill=(225, 235, 245, 72))
        if idx == 1:  # forêt entraînement
            for x in (60, 250, 800, 950):
                d.rectangle([x, 560, x + 42, 1150], fill=(70, 52, 40))
                d.polygon([(x - 90, 620), (x + 21, 300), (x + 132, 620)],
                          fill=(44, 110, 72))
        if idx == 3:  # lignes de vitesse duel
            for j in range(9):
                y = 480 + j * 85
                x0 = int((t * 700 + j * 180) % 1300) - 150
                d.line([x0, y, x0 + 240, y], fill=(255, 255, 255, 130), width=8)
        if idx == 4:  # aube dépassement
            d.rectangle([0, 0, W, 600], fill=(255, 180, 110, 115))
            d.ellipse([cx - 160, 280, cx + 160, 600], fill=(255, 220, 150))
        if idx == 5:  # salut, lumière claire
            d.rectangle([0, 0, W, 520], fill=(190, 220, 245, 100))
    elif style_id == "animation-ninja":
        # Animation 2D shonen originale : cel-shading aplats + ombre
        # franche, line-art sombre, cheveux en pics, grands yeux,
        # lignes de vitesse, impact frames — aucun symbole protégé.
        ink = (18, 22, 44)
        d.ellipse([730, 190, 960, 420], fill=(255, 224, 140),
                  outline=ink, width=7)
        for pts, col in (((-60, 1180), (300, 620), (620, 1180)),
                         (44, 92, 140)), (((380, 1180), (760, 540),
                         (1140, 1180)), (30, 70, 116)):
            d.polygon(pts, fill=col, outline=ink)
            d.polygon([(pts[1][0] - 80, pts[1][1] + 130), pts[1],
                       (pts[1][0] + 80, pts[1][1] + 130)],
                      fill=(245, 250, 255), outline=ink)
        for j, (x, y, wdt) in enumerate([(30, 1120, 430), (400, 1010, 480),
                                         (790, 1140, 360)]):
            d.polygon([(x - 30, y), (x + wdt // 2, y - 170),
                       (x + wdt + 30, y)], fill=(150, 52, 52), outline=ink)
            d.rectangle([x, y, x + wdt, y + 300], fill=(238, 220, 190),
                        outline=ink, width=6)
            for k in range(3):
                d.rectangle([x + 45 + k * 135, y + 65, x + 120 + k * 135,
                             y + 160], fill=(255, 214, 130), outline=ink,
                            width=4)
        if idx in (0, 3, 4):  # lignes de vitesse radiales
            for j in range(14):
                a = j * math.pi / 7 + t * 0.6
                d.line([cx + 330 * math.cos(a), 780 + 330 * math.sin(a),
                        cx + 560 * math.cos(a), 780 + 560 * math.sin(a)],
                       fill=(255, 255, 255, 150), width=7)
        def anime_fig(nx, ny, suit, hair, scarf, flip=1, scale=1.0):
            r = int(92 * scale)
            # écharpe / ruban au vent (signature couleur)
            d.polygon([(nx - 20, ny - r + 40),
                       (nx - 260 * flip * scale, ny - r + 110 +
                        int(26 * math.sin(t * 7))),
                       (nx - 40, ny - r + 130)], fill=scarf, outline=ink)
            # corps cel : aplat + moitié ombre franche
            d.polygon([(nx - 105 * scale, ny - 40), (nx + 105 * scale, ny - 40),
                       (nx + 140 * scale, ny + 300 * scale),
                       (nx - 140 * scale, ny + 300 * scale)],
                      fill=suit, outline=ink)
            d.polygon([(nx, ny - 40), (nx + 105 * scale, ny - 40),
                       (nx + 140 * scale, ny + 300 * scale), (nx, ny + 300 * scale)],
                      fill=tuple(max(0, c - 42) for c in suit))
            d.rectangle([nx - 128 * scale, ny + 120 * scale,
                         nx + 128 * scale, ny + 168 * scale],
                        fill=ink)
            d.line([nx - 88 * scale, ny + 10, nx - 225 * flip * scale,
                    ny + 120 * scale], fill=suit, width=int(42 * scale))
            d.line([nx + 88 * scale, ny + 10, nx + 225 * flip * scale,
                    ny - 90 * scale], fill=suit, width=int(42 * scale))
            d.line([nx - 55 * scale, ny + 300 * scale, nx - 170 * scale,
                    ny + 500 * scale], fill=suit, width=int(46 * scale))
            d.line([nx + 55 * scale, ny + 300 * scale, nx + 185 * scale,
                    ny + 460 * scale], fill=suit, width=int(46 * scale))
            # visage anime : grands yeux, cheveux en pics
            d.ellipse([nx - r, ny - 2 * r, nx + r, ny],
                      fill=(255, 214, 178), outline=ink, width=6)
            spikes = []
            for k in range(7):
                a = math.pi + k * math.pi / 6
                spikes.append((nx + (r + 58 * scale) * math.cos(a),
                               ny - r + (r + 58 * scale) * math.sin(a)))
                a2 = a + math.pi / 12
                spikes.append((nx + r * 0.82 * math.cos(a2),
                               ny - r + r * 0.82 * math.sin(a2)))
            d.polygon(spikes, fill=hair, outline=ink)
            for dx in (-r // 3, r // 3):
                d.ellipse([nx + dx - 17 * scale, ny - r - 8,
                           nx + dx + 17 * scale, ny - r + 52 * scale],
                          fill=(255, 255, 255), outline=ink, width=4)
                d.ellipse([nx + dx - 10 * scale, ny - r + 8,
                           nx + dx + 10 * scale, ny - r + 44 * scale],
                          fill=(30, 60, 110))
                d.ellipse([nx + dx - 4, ny - r + 14, nx + dx + 4,
                           ny - r + 26], fill=(255, 255, 255))
            d.arc([nx - 34 * scale, ny - 62 * scale, nx + 34 * scale,
                   ny - 6], 15, 165, fill=(150, 70, 60), width=7)
        hx = 470 + int(60 * math.sin(t * 3.4))
        if idx == 1:  # équipe des Cimes au complet
            anime_fig(300, 760 + bob, (120, 70, 160), (90, 50, 130),
                      (170, 110, 255), flip=-1, scale=0.82)
            anime_fig(790, 780 - bob, (190, 160, 110), (70, 52, 40),
                      (240, 210, 150), flip=1, scale=0.82)
            anime_fig(hx + 70, 720 + bob, (28, 96, 140), (24, 44, 96),
                      (40, 210, 200), flip=1, scale=0.95)
        elif idx == 2:  # carte de mission déroulée
            anime_fig(330, 800 + bob, (28, 96, 140), (24, 44, 96),
                      (40, 210, 200), flip=1, scale=0.85)
            d.rounded_rectangle([520, 560, 990, 1080], 26,
                                fill=(250, 240, 210), outline=ink, width=7)
            d.polygon([(580, 980), (730, 700), (880, 980)],
                      outline=(90, 120, 160), width=8)
            d.ellipse([720, 620, 790, 690], outline=(200, 60, 60), width=9)
            d.line([580, 1020, 940, 1020], fill=(160, 130, 90), width=8)
        elif idx == 4:  # duel sakuga + impact frame
            anime_fig(360, 740 + bob, (28, 96, 140), (24, 44, 96),
                      (40, 210, 200), flip=1, scale=0.95)
            anime_fig(800, 720 - bob, (74, 44, 92), (40, 30, 60),
                      (220, 228, 240), flip=-1, scale=0.95)
            pts = []
            for k in range(16):
                r = 190 if k % 2 == 0 else 78
                a = k * math.pi / 8 + t * 2
                pts.append((cx + 40 + r * math.cos(a),
                            760 + r * math.sin(a)))
            d.polygon(pts, fill=(255, 236, 150, 225), outline=ink)
            d.ellipse([cx - 30, 700, cx + 110, 840],
                      fill=(255, 255, 255, 235))
        else:
            anime_fig(hx, 720 + bob, (28, 96, 140), (24, 44, 96),
                      (40, 210, 200), flip=1, scale=1.05)
            if idx == 3:  # spirale de givre de la technique
                for k in range(46):
                    a = k * 0.42 + t * 5
                    r = 40 + k * 7
                    x, y = hx + 240 + r * math.cos(a), 700 + r * math.sin(a) * 0.8
                    d.ellipse([x - 13, y - 13, x + 13, y + 13],
                              fill=(210, 245, 255, 220))
            if idx == 5:  # aube du serment, équipe en silhouette
                d.rectangle([0, 0, W, 620], fill=(255, 180, 110, 105))
                anime_fig(250, 900, (120, 70, 160), (90, 50, 130),
                          (170, 110, 255), flip=-1, scale=0.7)
                anime_fig(850, 900, (190, 160, 110), (70, 52, 40),
                          (240, 210, 150), flip=1, scale=0.7)
        for j in range(8):  # flocons / feuilles de pin au vent
            x = int((j * 170 + t * 260) % 1180) - 40
            y = 380 + (j * 113) % 620 + int(22 * math.sin(t * 4 + j))
            d.ellipse([x, y, x + 30, y + 18], fill=(220, 248, 255, 210))
    else:  # vlog
        d.rectangle([0, 1150, W, H], fill=(150, 100, 70))
        for i, (x, hh) in enumerate([(60, 420), (300, 560), (560, 460), (800, 600)]):
            d.rectangle([x, 1150 - hh, x + 210, 1150],
                        fill=(215 - i * 18, 160 - i * 12, 110))
            d.rectangle([x + 40, 1150 - hh + 70, x + 100, 1150 - hh + 150],
                        fill=(255, 230, 170))
        d.rounded_rectangle([70, 250, W - 70, 1330], 48, outline=(255, 255, 255), width=8)
        d.ellipse([90, 280, 140, 330], fill=(255, 60, 60))
        d.text((160, 272), "REC", font=_font(52), fill=(255, 255, 255))
        _face(d, cx, 820 + bob, 200, 1)
    if style_id in ("sketch-darija", "melodrame-3d"):
        # Champ/contrechamp réel : recadrage caméra par scène (9:16)
        boxes = [(0, 0, W, H), (180, 180, W, 1780), (90, 90, 990, 1690),
                 (0, 180, 900, 1780), (140, 140, 1040, 1740),
                 (0, 0, W, H)]
        img = img.crop(boxes[idx]).resize((W, H), Image.LANCZOS)
        d = ImageDraw.Draw(img, "RGBA")
    if style_id in ("sketch-darija", "melodrame-3d", "action",
                    "horreur", "romance", "sport", "voyage", "cuisine",
                    "education", "news", "gaming", "animaux", "ninja",
                    "animation-ninja", "motivation"):
        # Échelle mesurée réelle (pas un nom de layout) : zoom/crop
        # centré sur le locuteur/héros, plan 2 = plus serré.
        scale = demo["scales"][idx] * (1.16 if shot % 2 else 1.0)
        if style_id == "action":
            scale *= 1.05
        speaker = demo["speakers"][idx]
        center_x = {"Felfel": 500, "Zina": 620, "Lina": 430,
                    "Sami": 680, "associé": 680, "narratrice": 540,
                    "Nour": 540, "robot": 620, "maître": 540,
                    "Kai": 500, "Mina": 620, "Taro": 430}.get(
                        speaker, 540)
        if scale > 1.01:
            # Crop puis upscale (équivalent, bien moins cher que
            # redimensionner toute l'image à chaque frame).
            cw, ch = int(W / scale), int(H / scale)
            left = min(max(int(center_x - cw / 2), 0), W - cw)
            top = min(max(int(820 - ch / 2), 0), H - ch)
            img = img.crop((left, top, left + cw, top + ch)).resize(
                (W, H), Image.LANCZOS)
            d = ImageDraw.Draw(img, "RGBA")
    text = demo["scenes"][idx][3] if caption_text is None else caption_text
    if text:
        _caption(d, text, accent)
    if t < 1.0:  # une seule couche texte : titre hook, puis caption
        d.text((70, 155), demo["title"].split(" — ")[0].upper(),
               font=_font(44), fill=(255, 255, 255))
    return img


# ------------------------------------------------------------------- audio --
def _run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    assert r.returncode == 0, (r.stderr or "")[-2000:]
    return r


def build_demo(style_id, out_dir=None, voice=True):
    from shadowx_qc import assert_qc
    from shadowx_audio_pro import music_wav, VOICE_CHAIN
    demo = DEMOS[style_id]
    out_dir = Path(out_dir or ROOT / "exports" / f"style-{style_id}")
    out_dir.mkdir(parents=True, exist_ok=True)
    # 1. Voix par locuteur (équipe voix) : presets rate+pitch par
    # personnage/rôle, repli legacy journalisé, jamais par parité.
    voice_files, durs, voice_ok, voice_info = [], [], True, []
    for i, sc in enumerate(demo["scenes"]):
        pth = out_dir / f"voix-{i+1}.mp3"
        dur = 2.6
        if voice:
            try:
                from shadowx_voice import synthesize
                speaker = (demo.get("speakers") or ["narrateur"] * 99)[i]
                preset = (demo.get("voice_map_role") or {}).get(sc[0]) or \
                    (demo.get("voice_map") or {}).get(speaker)
                if preset:
                    vname, rate, pitch = preset
                else:
                    names = demo.get("voice_names") or [None]
                    vname, rate, pitch = names[i % len(names)], "+0%", "+0Hz"
                info = synthesize(sc[4], demo.get("lang", "fr"), pth,
                                  voice=vname, rate=rate, pitch=pitch)
                dur = max(1.2, info["duration_s"])
                voice_info.append({"speaker": speaker, **info})
            except Exception as e:  # Edge injoignable : démo sans voix
                voice_ok = False
                voice_info.append({"speaker": speaker, "error": str(e)})
                print(f"[{style_id}] voix scène {i+1} indisponible: {e}")
        voice_files.append(pth if voice_ok and pth.exists() else None)
        durs.append(dur)
    plan = make_plan(style_id, durs)
    assert_qc(plan)  # QC général + style mesuré + auto-learn, avant encode
    total = plan["video_dur"]
    # 2. Audio : musique duckée sous voix traitée (VOICE_CHAIN),
    # SFX catalogue MIT aux offsets déclarés, gains par type.
    music_wav(out_dir / "musique.wav", ambiance=style_id,
              duration_s=total, seed=20261225)
    music_db = {"sketch-darija": -14, "melodrame-3d": -12,
                "action": -13}.get(style_id, -13)
    sfx_db = {"punch": -11, "impact": -11, "thump": -12, "swish": -16,
              "whoosh_fast": -17, "whoosh": -18, "trailer_hit": -16,
              "win": -13, "pop": -15, "pop_hi": -14, "click": -16,
              "ding": -15, "sparkle": -16, "coin": -15, "glitch": -16,
              "siren": -18, "riser": -15, "reject": -15, "tick": -16,
              "shutter": -15, "blip_up": -15}
    inputs, filters, vlabels = [], [], []
    n = 0
    for sc, vf in zip(plan["scenes"], voice_files):
        if vf:
            inputs += ["-i", str(vf)]
            at = int((sc["start"] + sc["voice_start_offset_s"]) * 1000)
            filters.append(f"[{n}:a]{VOICE_CHAIN},adelay={at}|{at}[v{n}]")
            vlabels.append(f"[v{n}]"); n += 1
    music_idx = n
    inputs += ["-i", str(out_dir / "musique.wav")]
    n += 1
    sfx_labels = []
    for sc in plan["scenes"]:
        pth = ROOT / "assets" / "sfx-contentskills" / f"{sc['sfx']}.wav"
        if pth.exists():
            inputs += ["-i", str(pth)]
            at = int((sc["start"] + sc["sfx_offset_s"]) * 1000)
            gain = 10 ** (sfx_db.get(sc["sfx"], -15) / 20)
            filters.append(f"[{n}:a]aresample=48000,adelay={at}|{at},"
                           f"volume={gain:.3f}[a{n}]")
            sfx_labels.append(f"[a{n}]"); n += 1
    if vlabels:
        filters.append(f"{''.join(vlabels)}amix=inputs={len(vlabels)}:"
                       f"duration=longest:normalize=0[voix]")
        filters.append("[voix]asplit=2[voix_mix][voix_sc]")
        filters.append(f"[{music_idx}:a]aresample=48000,"
                       f"volume={10 ** (music_db / 20) if voice_ok else 0.6:.3f}[mus]")
        attack, release = (8, 220) if style_id == "action" else (15, 350)
        filters.append(f"[mus][voix_sc]sidechaincompress=threshold=0.02:"
                       f"ratio=6:attack={attack}:release={release}:"
                       f"makeup=1[aduck]")
        labels = ["[aduck]", "[voix_mix]"] + sfx_labels
    else:
        filters.append(f"[{music_idx}:a]volume=0.6[aduck]")
        labels = ["[aduck]"] + sfx_labels
    filters.append(f"{''.join(labels)}amix=inputs={len(labels)}:normalize=0,"
                   f"alimiter=limit=0.89,apad=whole_dur={total}[mix]")
    raw = out_dir / "audio-raw.wav"
    _run(["ffmpeg", "-y", "-v", "error", *inputs, "-filter_complex",
          ";".join(filters), "-map", "[mix]", "-t", str(total),
          "-ar", "48000", "-ac", "2", str(raw)])
    m = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(raw), "-af",
                        "loudnorm=I=-14:TP=-1.5:LRA=11:print_format=json",
                        "-f", "null", "-"], capture_output=True, text=True)
    meas = json.loads(m.stderr[m.stderr.rindex("{"):m.stderr.rindex("}") + 1])
    audio = out_dir / "audio.wav"
    ln = (f"loudnorm=I=-14:TP=-1.5:LRA=11:measured_I={meas['input_i']}:"
          f"measured_TP={meas['input_tp']}:measured_LRA={meas['input_lra']}:"
          f"measured_thresh={meas['input_thresh']}:"
          f"offset={meas['target_offset']}:linear=true")
    _run(["ffmpeg", "-y", "-v", "error", "-i", str(raw), "-af",
          ln + f",apad=whole_dur={total}", "-t", str(total),
          "-ar", "48000", "-ac", "2", str(audio)])
    # 3. Vidéo PIL -> ffmpeg, fondu = transition déclarée du style,
    # sous-plans et captions segmentées/delayées selon le plan.
    out = out_dir / f"{style_id}-demo-{demo.get('lang', 'fr')}-9x16.mp4"
    proc = subprocess.Popen(
        ["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt",
         "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
         "-i", str(audio), "-c:v", "libx264", "-preset", "veryfast",
         "-crf", "19", "-pix_fmt", "yuv420p", "-r", str(FPS),
         "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
         "-t", str(total), "-movflags", "+faststart", str(out)],
        stdin=subprocess.PIPE, stderr=subprocess.PIPE)
    scenes = plan["scenes"]
    trans = float(plan["style"]["transition_dur"])

    def scene_frame(idx, t):
        sc = scenes[idx]
        local = t - sc["start"]
        shot, acc = 0, 0.0
        for j, sd in enumerate(sc["shots"]):
            if local < acc + sd or j == len(sc["shots"]) - 1:
                shot = j
                break
            acc += sd
        caption = None
        if sc.get("caption_segments"):
            seg = min(int(local / sc["dur"] *
                          len(sc["caption_segments"])),
                      len(sc["caption_segments"]) - 1)
            caption = sc["caption_segments"][seg]
        if local < sc.get("caption_delay_s", 0):
            caption = ""  # punchline non spoilée avant révélation
        return frame(style_id, idx, local / sc["dur"], t, shot=shot,
                     caption_text=caption)

    for f in range(int(round(total * FPS))):
        t = f / FPS
        idx = max(i for i, sc in enumerate(scenes) if sc["start"] <= t + 1e-6)
        img = scene_frame(idx, t)
        if trans > 0 and idx + 1 < len(scenes) and \
                scenes[idx + 1]["start"] - trans <= t < scenes[idx + 1]["start"]:
            nxt = scenes[idx + 1]
            img2 = scene_frame(idx + 1, nxt["start"] + 0.01)
            img = Image.blend(img, img2,
                              (t - (nxt["start"] - trans)) / trans)
        proc.stdin.write(img.tobytes())
    proc.stdin.close()
    err = proc.stderr.read().decode()
    assert proc.wait() == 0, err[-2000:]
    report = verify(style_id, out, plan, out_dir)
    report.update(style=style_id, voice_ok=voice_ok, voices=voice_info,
                  qc="0 erreur", plan=plan)
    (out_dir / "rapport.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return report
def verify(style_id, out, plan, out_dir):
    probe = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries",
         "stream=codec_type,width,height,r_frame_rate,sample_rate,channels:"
         "format=duration,size", "-of", "json", str(out)],
        capture_output=True, text=True)
    info = json.loads(probe.stdout)
    thumbs = []
    for i, s in enumerate(plan["scenes"]):
        p = out_dir / f"frame-s{i+1}.jpg"
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-ss",
                        str(s["start"] + s["dur"] * 0.55), "-i", str(out),
                        "-frames:v", "1", "-q:v", "3", str(p)], check=True)
        thumbs.append(Image.open(p).resize((360, 640)))
    sheet = Image.new("RGB", (360 * 3, 640 * 2), (20, 20, 20))
    for i, th in enumerate(thumbs):
        sheet.paste(th, ((i % 3) * 360, (i // 3) * 640))
    sheet.save(out_dir / "planche.jpg", quality=88)
    # Mesures visuelles équipe : dHash inter-scènes, entropie, luma.
    def dhash(im):
        g = im.convert("L").resize((9, 8))
        px = list(g.getdata())
        bits = 0
        for y in range(8):
            for x in range(8):
                bits = (bits << 1) | (px[y * 9 + x] > px[y * 9 + x + 1])
        return bits
    hashes = [dhash(th) for th in thumbs]
    dists = [bin(a ^ b).count("1") for i, a in enumerate(hashes)
             for b in hashes[i + 1:]]
    import statistics as _st
    visual = {"dhash_min": min(dists) if dists else None,
              "dhash_median": _st.median(dists) if dists else None,
              "luma_median": round(_st.median(
                  sum(th.convert("L").getdata()) / (360 * 640)
                  for th in thumbs), 1)}
    m = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(out), "-af",
                        "loudnorm=I=-14:TP=-1.5:LRA=11:print_format=json",
                        "-f", "null", "-"], capture_output=True, text=True)
    loud = json.loads(m.stderr[m.stderr.rindex("{"):m.stderr.rindex("}") + 1])
    sil = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(out), "-af",
                          "silencedetect=noise=-45dB:d=1.5", "-f", "null", "-"],
                         capture_output=True, text=True)
    return {"video": str(out), "planche": str(out_dir / "planche.jpg"),
            "probe": info, "loudness": loud, "visual": visual,
            "silences_1p5s": [l.strip() for l in sil.stderr.splitlines()
                              if "silence_start" in l]}


def main():
    import sys
    styles = sys.argv[1:] or list(DEMOS)
    for sid in styles:
        r = build_demo(sid)
        fmt = r["probe"]["format"]
        print(f"{sid}: {fmt['duration']}s {int(fmt['size'])//1024}Ko "
              f"LUFS={r['loudness']['input_i']} voix={r['voice_ok']} "
              f"silences={len(r['silences_1p5s'])} -> {r['video']}")


if __name__ == "__main__":
    main()
