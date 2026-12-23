#!/usr/bin/env python3
"""ShadowX — tags durs des clips + enrichissement keywords (avis Build 2026-12-23).

Chaque template/clip de l'index porte des tags structurés :
  scene      plage / mer / marina-port / vieille-ville / place-historique /
             terrasse-cafe / piscine / phare / falaises / produit-studio /
             restaurant / interieur / parc / methode / autre
  moment     aube / crepuscule / nuit / jour / None (inconnu)
  personnes  0 / 1 / None (inconnu) — filtre dur « sans personnage »
  mood       romantique-calme / joyeux / commercial / neutre
  role_audio fond-musique / voix-off-produit / dialogue-enfants / aucun

Les descriptions des 20 clips nature Vol.12 vivent ici et sont écrites DANS
l'index (description_fr + keywords) par enrich_index(), plus seulement dans
le gestionnaire. L'ingestion (shadowx_growth.record_use) dérive tags et
keywords automatiquement du titre/prompt/parent.
"""
import re, unicodedata

NATURE_LABELS = {
    "01a": "plage au crépuscule rouge, vagues", "01b": "écume de vagues au crépuscule",
    "02a": "terrasse resort la nuit, bougies", "02b": "balustrade et marina floue la nuit",
    "03a": "jetée vide au coucher de soleil", "03b": "palmiers sur la plage au crépuscule",
    "04a": "chaises longues vides, plage la nuit", "04b": "bougies rouges au bord de l'eau",
    "05a": "phare côtier au crépuscule", "05b": "ruelle de vieille ville, lanternes",
    "06a": "promenade du bord de mer la nuit", "06b": "bateau de pêche amarré, reflets du port",
    "07a": "café du bord de mer vide, guirlandes", "07b": "piscine resort la nuit, reflets",
    "08a": "médina vide, lanternes", "08b": "marina et yachts la nuit",
    "09a": "rochers au bord de l'eau au crépuscule", "09b": "falaises et vagues, plan large",
    "10a": "fontaine de place historique, lanternes", "10b": "plage vide à l'aube",
}

STOP = set("je veux une un des de du la le les pour mon ma mes avec et en a au aux "
           "video svp merci bonjour prix marque produit faire cree sans sur dans "
           "vol12 bedroom dark slow clip nature variante cache structure production "
           "agent prive test shadowx".split())

def norm(s):
    s = unicodedata.normalize("NFKD", (s or "").lower())
    return "".join(c for c in s if not unicodedata.combining(c))

def tokens(s):
    return [t for t in re.findall(r"[a-z0-9]+|[\u0600-\u06FF]+", norm(s))
            if len(t) > 2 and t not in STOP]

SCENE_RULES = [
    ("phare", r"\bphare\b"),
    ("piscine", r"\bpiscine\b"),
    ("falaises", r"\b(falaises?|rochers?)\b"),
    ("place-historique", r"\b(place historique|fontaine)\b"),
    ("vieille-ville", r"\b(medina|vieille ville|ruelle|lanternes)\b"),
    ("marina-port", r"\b(marina|port|yachts?|bateau|jetee)\b"),
    ("terrasse-cafe", r"\b(terrasse|cafe|bar de plage|balustrade|guirlandes)\b"),
    ("plage", r"\b(plage|palmiers|chaises longues|ecume)\b"),
    ("mer", r"\b(mer|vagues|bord de l'eau|promenade du bord)\b"),
    ("parc", r"\b(parc|ballon)\b"),
    ("restaurant", r"\b(plat|pizza|burger|tacos|dessert|latte|restaurant)\b"),
    ("interieur", r"\b(salon|cuisine|chambre|hotel|maison|facade|coiffure)\b"),
    ("produit-studio", r"\b(produit|bijou|collier|bracelet|parfum|montre|chaussure|"
                       r"sac|cosmetique|unboxing|zoom|fond propre|fond noir|logo)\b"),
    ("methode", r"\b(methode|higgsfield|previz|seedance|prompt|scene)\b"),
]

def derive_tags(t):
    """Tags durs dérivés lexicalement d'un template (titre/parent/prompt/catégorie)."""
    parent = t.get("parent_template") or ""
    m = re.search(r"nature-(\d{2}[ab])$", parent)
    desc = t.get("description_fr") or (NATURE_LABELS.get(m.group(1), "") if m else "")
    blob = norm(" ".join([t.get("id", ""), parent, t.get("title_fr", ""), desc,
                          t.get("category", "")]))
    # prompt_fr seulement en appoint (générique pour les nature ingérés)
    scene = next((name for name, pat in SCENE_RULES if re.search(pat, blob)), "autre")
    if re.search(r"\baube\b", blob): moment = "aube"
    elif re.search(r"\b(crepuscule|coucher de soleil|sunset)\b", blob): moment = "crepuscule"
    elif re.search(r"\b(nuit|lanternes|bougies|guirlandes)\b", blob): moment = "nuit"
    elif re.search(r"\b(jour|lumineux|lumiere naturelle)\b", blob): moment = "jour"
    else: moment = None
    if m or re.search(r"sans personnage|\bvide\b", blob): personnes = 0
    elif re.search(r"\b(femme|robe rouge|regard direct|chanteuse|enfant|mains|poignet|silhouette)\b", blob):
        personnes = 1
    else: personnes = None
    cat = t.get("category", "")
    if cat in ("musique",) or "nature" in parent or "vol12" in blob or "bedroom" in blob:
        mood, role = "romantique-calme", "fond-musique"
    elif cat == "enfant" or "leo" in blob or "lila" in blob:
        mood, role = "joyeux", "dialogue-enfants"
    elif cat == "methode-prompt":
        mood, role = "neutre", "aucun"
    elif cat in ("e-commerce", "restaurant", "immobilier", "services", "pub", "reseaux"):
        mood, role = "commercial", "voix-off-produit"
    else:
        mood, role = "neutre", "voix-off-produit"
    return {"scene": scene, "moment": moment, "personnes": personnes,
            "mood": mood, "role_audio": role}, desc

def derive_keywords(t, tags, desc):
    kw = list(t.get("keywords") or [])
    extra = tokens(" ".join([t.get("title_fr", ""), desc, tags["scene"],
                             tags["moment"] or "", t.get("category", "")]))
    for w in extra:
        if w not in kw: kw.append(w)
    if tags["personnes"] == 0 and "sans-personnage" not in kw: kw.append("sans-personnage")
    return kw[:24]

def enrich_template(t):
    tags, desc = derive_tags(t)
    t["tags"] = tags
    if desc and not t.get("description_fr"): t["description_fr"] = desc
    t["keywords"] = derive_keywords(t, tags, t.get("description_fr", ""))
    return t

def enrich_index(idx):
    """Écrit tags/description/keywords dans l'index (templates + clips liés)."""
    by_id = {}
    for t in idx.get("templates", []):
        enrich_template(t); by_id[t["id"]] = t
    for c in idx.get("clips", []):
        t = by_id.get(c.get("template_id") or "")
        if t: c["tags"] = t["tags"]
    return idx

SCENE_SYNONYMS = {
    "marina-port": {"marina", "port", "yachts", "bateau", "jetee"},
    "vieille-ville": {"medina", "ruelle", "lanternes", "vieille"},
    "place-historique": {"place", "historique", "fontaine"},
    "terrasse-cafe": {"terrasse", "cafe", "balustrade", "guirlandes"},
    "produit-studio": {"produit", "studio", "fond"},
    "falaises": {"falaises", "rochers"},
    "plage": {"plage", "palmiers"},
    "mer": {"mer", "vagues"},
}

def scene_match(tags, query_tokens):
    if not tags: return False
    words = set(tags.get("scene", "").split("-")) | SCENE_SYNONYMS.get(tags.get("scene"), set())
    return bool(query_tokens & words)

def constraints_from_query(text):
    """Contraintes dures explicites d'une demande : personnes=0, moment."""
    n = norm(text)
    cons = {}
    if re.search(r"sans (personnage|femme|personne|visage)", n): cons["personnes"] = 0
    if re.search(r"\baube\b", n): cons["moment"] = "aube"
    elif re.search(r"\b(crepuscule|coucher de soleil|sunset)\b", n): cons["moment"] = "crepuscule"
    elif re.search(r"\bnuit\b", n): cons["moment"] = "nuit"
    return cons

def compatible(tags, cons):
    """Filtre dur : incompatible seulement si le tag est CONNU et contraire.
    Tag inconnu (None) = pas d'exclusion (on ne devine pas)."""
    if not tags: return True
    if cons.get("personnes") == 0 and tags.get("personnes") == 1: return False
    if cons.get("moment") and tags.get("moment") and tags["moment"] != cons["moment"]:
        return False
    return True
