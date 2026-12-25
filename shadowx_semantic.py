#!/usr/bin/env python3
"""ShadowX — recherche sémantique LOCALE légère (2026-12-25).

Remplace le choix purement lexical du manager par des « embeddings »
creux (sparse) 100 % bibliothèque standard, aucun modèle téléchargé,
aucune API, aucun coût :

  - TF-IDF pondéré par champ (keywords > titre/description > tags >
    id/parent > prompt), TF sous-linéaire, IDF sur les 120 templates ;
  - concepts multilingues FR/AR/EN : chaque forme connue (plage / beach /
    شاطئ, crépuscule / dusk / غروب, collier / necklace / قلادة…) projette
    sur un même axe conceptuel -> une requête EN ou AR retrouve un template
    décrit en FR (et inversement) ;
  - n-grammes de caractères (3-4) : fautes de frappe et variantes
    (colier ≈ collier, crepuscul ≈ crépuscule) ;
  - normalisation arabe (alefs, ة/ه, ى/ي, diacritiques, préfixe ال) et
    racinisation légère FR/EN (pluriels, féminin) ;
  - score calibré 0-100 = 0,6·cosinus normalisé + 0,4·couverture de la
    requête (part des unités de contenu retrouvées dans le template) ;
  - REJET HONNÊTE : accepté seulement si score >= seuil ET couverture
    >= 0,5 ET au moins une unité spécifique retrouvée. Une demande hors
    catalogue (ski, fusée, surf pour chiens…) est rejetée plutôt que
    servie par un clip générique trompeur — le manager prépare alors un
    brief de génération, comme avant.

Honnêteté technique : ce n'est pas un modèle neuronal ; la « sémantique »
vient du lexique de concepts ci-dessous + TF-IDF + char n-grams. Un
synonyme absent du lexique et du corpus ne sera pas deviné (rejet ou
score bas, jamais d'invention). Le lexique couvre le catalogue actuel ;
l'ajouter est un simple ajout de ligne dans CONCEPTS.

Index construit en mémoire, mis en cache par empreinte du catalogue
(auto-learn / ingestion -> empreinte différente -> reconstruction).
"""
import hashlib, math, re, unicodedata
from functools import lru_cache
from collections import Counter, defaultdict

# Seuils d'acceptation (calibrés sur bench_semantic.py, 84 requêtes
# étiquetées FR/EN/AR ; voir SEMANTIC.md pour les chiffres et limites).
HIT_THRESHOLD = 38.0      # score 0-100 minimal pour servir un clip
MIN_COVERAGE = 0.5        # part minimale de la requête retrouvée
COS_NORM = 0.50           # cosinus TF-IDF « plein » pour la calibration

STOP = set("""
je tu il elle nous vous ils elles veux veut voudrais cherche cherchons
une un des de du la le les pour mon ma mes ton ta tes son sa ses avec
et en a au aux sur dans par qui que quoi est sont sans plus tres très
video videos clip clips spot spots svp merci bonjour prix marque produit
faire cree crée creer générer generer fond pour ma mon
the a an and or of to in on for with my your our is are at by from
want need looking video clip please price brand product make create
أريد اريد فيديو من فضلك سعر علامة منتج في على إلى الى مع بدون عند
""".split())
# Mots trop génériques pour prouver une pertinence visuelle à eux seuls.
GENERIC = {"produit", "product", "منتج", "studio", "nature", "ambiance",
           "musique", "music", "chanson", "song", "أغنية", "موسيقى",
           "slow", "jam", "rnb", "romantique", "romantic", "luxe", "luxury",
           "cadeau", "gift", "هدية", "promo", "soldes", "vente", "boutique",
           "shop", "commerce", "autre", "cache", "variante", "structure",
           "agent", "prive", "test", "shadowx", "bedroom", "dark", "vol"}

# Concepts multilingues : axe canonique -> formes FR/EN/AR (synonymes).
# Les formes sont normalisées/racinisées comme le reste à l'import.
CONCEPTS = {
 "plage": "plage rivage beach shore شاطئ شاطيء",
 "mer": "mer ocean océan sea البحر بحر محيط",
 "vagues": "vagues vague ecume écume waves wave foam موجات موجة رغوة",
 "crepuscule": "crepuscule crépuscule sunset dusk golden غروب مغرب",
 "aube": "aube aurore dawn sunrise فجر شروق",
 "nuit": "nuit nocturne night ليل ليلا ليلي",
 "soleil": "soleil sun شمس",
 "lanternes": "lanternes lanterne lanterns lantern فوانيس فانوس",
 "bougies": "bougies bougie candles candle شموع شمعة",
 "medina": "medina médina ruelle ruelles alley alleys أزقة زقاق",
 "vieille-ville": "medina médina historique historic oldtown قديمة تاريخية",
 "fontaine": "fontaine fountain نافورة",
 "place": "place square ساحة",
 "phare": "phare lighthouse منارة",
 "marina": "marina port yachts yacht ميناء يخوت مرسى",
 "bateau": "bateau peche pêche boat fishing قارب صيد سفينة",
 "piscine": "piscine pool swimming مسبح",
 "terrasse": "terrasse terrace شرفة",
 "cafe-lieu": "cafe café coffeehouse مقهى",
 "restaurant": "restaurant resto مطعم",
 "pizza": "pizza بيتزا",
 "burger": "burger sandwich برغر",
 "tacos": "tacos mexicain wrap تاكوس مكسيكي",
 "cafe-boisson": "cafe café coffee latte cappuccino espresso قهوة لاتيه",
 "dessert": "dessert gateau gâteau cake حلوى كعكة",
 "chocolat": "chocolat chocolate شوكولاتة",
 "fromage": "fromage mozzarella cheese جبن",
 "plat": "plat nourriture repas dish food طبق طعام",
 "collier": "collier necklace قلادة عقد",
 "bracelet": "bracelet سوار",
 "bijou": "bijou bijoux jewelry jewellery مجوهرات",
 "bague": "bague ring خاتم",
 "parfum": "parfum senteur fragrance perfume عطر",
 "flacon": "flacon bottle زجاجة قارورة",
 "vaporisation": "vaporisation spray رشة رش",
 "montre": "montre watch ساعة",
 "poignet": "poignet wrist معصم",
 "chaussure": "chaussure chaussures baskets sneaker sneakers shoe shoes حذاء أحذية",
 "sac": "sac handbag حقيبة",
 "cosmetique": "cosmetique cosmétique creme crème beaute beauté visage skincare كريم تجميل وجه",
 "hotel": "hotel hôtel فندق",
 "chambre": "chambre room غرفة",
 "fenetre": "fenetre fenêtre window نافذة إطلالة اطلالة",
 "coiffure": "coiffure coiffeur cheveux hair حلاقة شعر صالون",
 "salon": "salon living صالون",
 "cuisine": "cuisine kitchen مطبخ",
 "maison": "maison house home منزل بيت",
 "appartement": "appartement apartment شقة",
 "jardin": "jardin garden حديقة",
 "foret": "foret forêt forest woods غابة",
 "cascade": "cascade waterfall شلال",
 "desert": "desert désert dunes dune صحراء كثبان رملية",
 "oasis": "oasis واحة",
 "lac": "lac lake بحيرة",
 "montagne": "montagne mountain جبل جبال",
 "brume": "brume brumeuse mist fog ضباب",
 "palmiers": "palmiers palmier palmeraie palm نخيل واحة",
 "falaises": "falaises falaise rochers rocher cliffs rocks منحدرات صخور",
 "voiture": "voiture car auto سيارة",
 "route": "route road drive طريق",
 "cotiere": "cotiere côtière cote côte coast coastal ساحلي ساحلية ساحل",
 "neon": "neon néon نيون",
 "pluie": "pluie rain مطر",
 "ville": "ville city مدينة",
 "vinyle": "vinyle vinyl أسطوانة",
 "enfant": "enfant enfants kid kids child children طفل أطفال",
 "ballon": "ballon balloon بالون",
 "parc": "parc park حديقة منتزه",
 "logo": "logo شعار",
 "particules": "particules particles جزيئات",
 "unboxing": "unboxing deballage déballage ouverture colis boite boîte parcel box فتح علبة طرد",
 "mains": "mains main hands hand يدان يد",
 "zoom": "zoom تكبير",
 "rotation": "rotation rotating tourne tournent دوران يدور",
 "femme": "femme woman lady امرأة",
 "robe": "robe dress فستان",
 "rouge": "rouge red أحمر حمراء",
 "regard": "regard gaze نظرة",
 "sans-personnage": "vide empty خالية فارغة",
 "tennis-bijou": "tennis",
 "initiale": "initiale initial حرف",
 "etrennes": "etrennes étrennes",
 "scintillant": "scintillant eclat éclat sparkling لامع لامعة بريق",
 "noir": "noir sombre dark أسود داكن",
 "lumineux": "lumineux lumiere lumière bright light مضيء ضوء",
 "reflets": "reflets reflet reflections انعكاسات انعكاس",
 "methode": "methode méthode method طريقة",
 "prompt": "prompt prompts",
 "scene": "scene scène",
 "creature": "creature créature prop مخلوق",
 "diagnostic": "diagnostic diagnostic",
 "previz": "previz",
 "histoire": "histoire story قصة",
 "chaises-longues": "chaises longues transats",
 "jetee": "jetee jetée pier رصيف",
 "promenade": "promenade walk ممشى",
 "resort": "resort منتجع",
 "sejour": "sejour séjour stay إقامة",
 "facade": "facade façade واجهة",
 "drone": "drone درون",
 "hook": "hook accroche",
 "texte": "texte text نص",
 "paroles": "paroles lyrics كلمات",
 "rapide": "rapide fast سريع",
 "lent": "lent lente slow بطيء",
 "dore": "dore doré doree dorée golden ذهبي ذهبية",
 "fondant": "fondant fondante coulant melting ذائب سائلة",
 "vapeur": "vapeur fumant steam بخار ساخن",
 "assemblage": "assemblage assembly تحضير",
 "travelling": "travelling tracking حركة",
 "macro": "macro قريب",
 "texture": "texture ملمس",
 "chic": "chic أنيق أنيقة",
 "rue": "rue street شارع",
 "mode": "mode fashion موضة",
 "intro": "intro reveal revelation révélation ظهور",
 "entreprise": "entreprise company شركة",
 "immo": "immobilier realestate عقار",
 "location": "location rent إيجار",
 "services": "services خدمة",
 "pub": "pub advertising إعلان",
 "reseaux": "tiktok reel short reseaux réseaux",
 "animé": "anime animé animated رسوم",
 "comptine": "comptine",
 "ballon-rouge": "ballon",
 "heure-bleue": "bleue blue أزرق",
 "matin": "matin morning صباح",
 "soir": "soir evening مساء",
 "coucher": "coucher",
 "bord-eau": "bord",
 "eau": "eau water ماء مياه",
 "sable": "sable sand رمل رمال",
 "ciel": "ciel sky سماء",
 "oasis2": "oasis",
 "arcades": "arcades أقواس",
 "bassins": "bassins أحواض",
 "tropicale": "tropicale tropical استوائي",
 "orange": "orange برتقالي",
 "violet": "violet بنفسجي",
 "rose": "rose وردي",
 "clair": "clair clear صافٍ",
 "calme": "calme quiet هادئ هادئة",
 "douce": "douce doux soft ناعم",
 "musique": "musique music chanson song أغنية موسيقى",
 "cadeau": "cadeau gift هدية",
 "produit": "produit product منتج",
 "studio": "studio استوديو",
 "ambiance": "ambiance mood أجواء",
 "romantique": "romantique romantic رومانسي",
 "luxe": "luxe luxury فاخر فاخرة",
 "boutique": "boutique shop متجر",
 "tasse": "tasse cup كوب فنجان",
 "lait": "lait milk حليب",
 "vue": "vue view إطلالة اطلالة",
 "sport": "sport رياضي رياضية",
 "cocooning": "cocooning douillet confort cozy pyjama pantoufles chaussons",
 "pyjama": "pyjama pajama بيجامة",
 "bottes": "bottes boots حذاء",
 "chaussons": "chaussons pantoufles slippers",
 "ours": "ours bear دب",
 "personnes": "personnage personnages personne personnes people person أشخاص شخص",
}
# Phrases -> concept (avant tokenisation mot à mot, forme normalisée).
PHRASES = [
 ("coucher de soleil", "crepuscule"), ("tombee du jour", "crepuscule"),
 ("tombée du jour", "crepuscule"), ("fin de jour", "crepuscule"),
 ("heure doree", "crepuscule"), ("heure dorée", "crepuscule"),
 ("golden hour", "crepuscule"), ("heure bleue", "heure-bleue"),
 ("sans personnage", "sans-personnage"), ("sans personnages", "sans-personnage"),
 ("sans personne", "sans-personnage"), ("sans femme", "sans-personnage"),
 ("no people", "sans-personnage"), ("بدون أشخاص", "sans-personnage"),
 ("بدون اشخاص", "sans-personnage"), ("old town", "vieille-ville"),
 ("مدينة قديمة", "vieille-ville"), ("place historique", "vieille-ville"),
 ("sac a main", "sac"), ("sac à main", "sac"),
 ("chaises longues", "chaises-longues"), ("bord de mer", "mer"),
 ("bord de l'eau", "mer"), ("face a la mer", "mer"),
 ("أمام البحر", "mer"), ("slow jam", "musique"),
 ("night drive", "route"), ("midnight drive", "route"),
]

_AR_DIACRITICS = re.compile(r"[ً-ٰٟـ]")


def norm(s):
    s = _AR_DIACRITICS.sub("", s or "")
    s = unicodedata.normalize("NFKD", s.lower())
    s = "".join(c for c in s if not unicodedata.combining(c))
    s = (s.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا")
          .replace("ة", "ه").replace("ى", "ي").replace("ؤ", "و")
          .replace("ئ", "ي"))
    return s


@lru_cache(maxsize=8192)
def stem(tok):
    """Racinisation légère FR/EN/AR (pas un stemmer linguistique complet)."""
    t = tok
    if re.search(r"[؀-ۿ]", t):
        if t.startswith("ال") and len(t) > 4:
            t = t[2:]
        if t.endswith("ا") and len(t) > 3:      # ليلا -> ليل
            t = t[:-1]
        return t
    for suf, rep in (("eaux", "eau"), ("aux", "al"), ("ées", "e"), ("ée", "e"),
                     ("ing", ""), ("ies", "y"), ("es", ""), ("s", "")):
        if t.endswith(suf) and len(t) - len(suf) >= 3:
            t = t[: -len(suf)] + rep
            break
    if t.endswith("e") and len(t) > 5:          # fondante->fondant, dorée->dore
        t = t[:-1]
    if t.endswith("x") and len(t) > 4:
        t = t[:-1]
    return t


_STOP_STEM = {stem(norm(w)) for w in STOP}
_GENERIC_STEM = {stem(norm(w)) for w in GENERIC}
_TOKEN_RE = re.compile(r"[a-z0-9]+|[؀-ۿ]+")


def raw_tokens(text):
    return _TOKEN_RE.findall(norm(text))


def content_tokens(text):
    """Tokens de contenu racinisés (stopwords retirés, ordre conservé)."""
    out = []
    for tok in raw_tokens(text):
        st = stem(tok)
        if len(st) < 3 or st in _STOP_STEM:
            continue
        if re.fullmatch(r"[0-9a-f]{8,}", st):   # hash de variante, bruit
            continue
        out.append(st)
    return out


_PHRASES_NORM = [(norm(p), c) for p, c in PHRASES]


def phrase_concepts(text):
    n = " " + norm(text).replace("'", " ").replace("-", " ") + " "
    return [c for phrase, c in _PHRASES_NORM if " " + phrase + " " in n
            or " " + phrase + "," in n]


# forme racinisée -> concepts (construit une fois)
_FORM2CONCEPTS = defaultdict(set)
for _concept, _forms in CONCEPTS.items():
    for _f in _forms.split():
        _FORM2CONCEPTS[stem(norm(_f))].add(_concept)
    _FORM2CONCEPTS[stem(norm(_concept.replace("-", " ")))].add(_concept)


def concepts_of(stemmed_token):
    return _FORM2CONCEPTS.get(stemmed_token, set())


@lru_cache(maxsize=8192)
def _char_grams(tok):
    if len(tok) < 4:
        return []
    padded = "^" + tok + "$"
    grams = []
    for n in (3, 4):
        grams += [padded[i:i + n] for i in range(len(padded) - n + 1)]
    return tuple(grams)


def _features(tokens, weight):
    """(feature -> poids) : mots, concepts, char n-grams, bigrammes."""
    feats = Counter()
    for tok in tokens:
        feats["w:" + tok] += weight
        for c in concepts_of(tok):
            feats["c:" + c] += weight * 0.95
        grams = _char_grams(tok)
        if grams:
            gw = weight * 0.22 / math.sqrt(len(grams))
            for g in grams:
                feats["g:" + g] += gw
    for a, b in zip(tokens, tokens[1:]):
        feats[f"b:{a}_{b}"] += weight * 0.55
    return feats


def template_fields(t):
    """Champs texte pondérés d'un template (source = index, rien d'inventé)."""
    tags = t.get("tags") or {}
    kw = []
    for k in t.get("keywords", []):
        # "scene=plage" -> plage ; "voiture luxe" -> deux tokens
        kw.append(k.split("=", 1)[-1] if "=" in k else k)
    return [
        (" ".join(kw), 3.0),
        (t.get("title_fr", ""), 2.5),
        (t.get("title_ar", ""), 2.5),
        (t.get("description_fr", ""), 2.5),
        (" ".join(str(tags.get(k) or "").replace("-", " ")
                  for k in ("scene", "moment", "mood")), 2.0),
        ((t["id"] + " " + (t.get("parent_template") or "")).replace("-", " "), 1.2),
        (t.get("category", "").replace("-", " "), 1.0),
        (t.get("prompt_canonical", ""), 1.5),
        (t.get("prompt_fr", ""), 0.12),
        (t.get("prompt_ar", ""), 0.12),
    ]


class SemanticIndex:
    """Embeddings creux TF-IDF des templates + recherche par cosinus."""

    def __init__(self, templates):
        self.templates = list(templates)
        self.doc_feats = []
        self.doc_stems = []
        self.doc_concepts = []
        df = Counter()
        for t in self.templates:
            feats = Counter()
            stems = set()
            for text, weight in template_fields(t):
                toks = content_tokens(text)
                stems.update(toks)
                feats.update(_features(toks, weight))
                if weight >= 1.0:
                    for c in phrase_concepts(text):
                        feats["c:" + c] += weight * 0.95
            self.doc_feats.append(feats)
            self.doc_stems.append(stems)
            self.doc_concepts.append(
                {f[2:] for f in feats if f.startswith("c:")})
            df.update(feats.keys())
        n = len(self.templates) or 1
        self.idf = {f: math.log((n + 1) / (d + 1)) + 1.0
                    for f, d in df.items()}
        self.vectors = [self._vectorize(f) for f in self.doc_feats]
        self.vocab = set()
        for s in self.doc_stems:
            self.vocab.update(s)
        # index inversé feature -> [(doc, valeur)] pour le cosinus creux
        self.postings = defaultdict(list)
        for i, vec in enumerate(self.vectors):
            for f, v in vec.items():
                self.postings[f].append((i, v))
        # vocabulaire par longueur + grammes précalculés (fautes de frappe)
        self._vocab_by_len = defaultdict(list)
        for w in self.vocab:
            if len(w) >= 4:
                self._vocab_by_len[len(w)].append((w, set(_char_grams(w))))

    def _vectorize(self, feats):
        vec = {}
        for f, w in feats.items():
            vec[f] = (w ** 0.65) * self.idf.get(f, 1.0)
        norm_ = math.sqrt(sum(v * v for v in vec.values())) or 1.0
        return {f: v / norm_ for f, v in vec.items()}

    def query_units(self, text):
        """Unités de contenu de la requête : (token, concepts, générique?).
        Les mots d'une phrase reconnue (« tombée du jour ») ne comptent
        pas en plus de la phrase elle-même (double comptage)."""
        units, seen = [], set()
        phrase_toks = set()
        n = " " + norm(text).replace("'", " ").replace("-", " ") + " "
        for phrase, _c in _PHRASES_NORM:
            if " " + phrase + " " in n or " " + phrase + "," in n:
                phrase_toks.update(content_tokens(phrase))
        for tok in content_tokens(text):
            if tok in phrase_toks:
                continue
            if tok in seen:
                continue
            seen.add(tok)
            units.append({"token": tok, "concepts": concepts_of(tok),
                          "generic": tok in _GENERIC_STEM})
        for c in phrase_concepts(text):
            key = "phrase:" + c
            if key not in seen:
                seen.add(key)
                units.append({"token": key, "concepts": {c},
                              "generic": c in ("musique",)})
        return units

    def _typo_candidates(self, tok):
        """Mots du vocabulaire proches (char n-grams) : fautes de frappe.
        Calculé une fois par unité de requête, pas par document."""
        if len(tok) < 4 or tok.startswith("phrase:") or tok in self.vocab:
            return set()
        grams = set(_char_grams(tok))
        out = set()
        for ln in range(len(tok) - 2, len(tok) + 3):
            for other, og in self._vocab_by_len.get(ln, ()):
                if len(grams & og) / min(len(grams), len(og)) >= 0.45:
                    out.add(other)
        return out

    def _unit_matched(self, unit, doc_idx):
        if unit["token"] in self.doc_stems[doc_idx]:
            return True
        if unit["concepts"] & self.doc_concepts[doc_idx]:
            return True
        return bool(unit.get("typo") and
                    unit["typo"] & self.doc_stems[doc_idx])

    def search(self, text, extra_text=""):
        """Classement complet : [{template, score, cosine, coverage,
        matched, missing, accepted, reason}] trié par score décroissant."""
        query = (text or "") + " " + (extra_text or "")
        units = self.query_units(query)
        for u in units:
            u["typo"] = self._typo_candidates(u["token"])
        qfeats = _features(content_tokens(query), 1.0)
        for c in phrase_concepts(query):
            qfeats["c:" + c] += 0.95
        qvec = self._vectorize(qfeats)
        total_w = sum(0.3 if u["generic"] else 1.0 for u in units) or 1.0
        cosines = [0.0] * len(self.templates)
        for f, qv in qvec.items():
            for i, dv in self.postings.get(f, ()):
                cosines[i] += qv * dv
        results = []
        for i, t in enumerate(self.templates):
            cosine = cosines[i]
            matched, missing, matched_w, specific = [], [], 0.0, False
            for u in units:
                if self._unit_matched(u, i):
                    matched.append(u["token"])
                    matched_w += 0.3 if u["generic"] else 1.0
                    if not u["generic"]:
                        specific = True
                else:
                    missing.append(u["token"])
            coverage = matched_w / total_w if units else 0.0
            score = 100.0 * (0.6 * min(1.0, cosine / COS_NORM)
                             + 0.4 * coverage)
            accepted = bool(units) and score >= HIT_THRESHOLD \
                and coverage >= MIN_COVERAGE and specific
            if accepted:
                reason = "pertinence suffisante"
            elif not units:
                reason = "requête sans unité de contenu"
            elif not specific:
                reason = "seuls des mots génériques correspondent"
            elif coverage < MIN_COVERAGE:
                reason = (f"couverture {coverage:.0%} < {MIN_COVERAGE:.0%} "
                          f"(manque : {', '.join(missing[:4])})")
            else:
                reason = f"score {score:.0f} < seuil {HIT_THRESHOLD:.0f}"
            results.append({"template": t, "score": round(score, 1),
                            "cosine": round(cosine, 3),
                            "coverage": round(coverage, 3),
                            "matched": matched, "missing": missing,
                            "accepted": accepted, "reason": reason})
        results.sort(key=lambda r: (-r["score"], -r["cosine"],
                                    r["template"]["id"]))
        return results


_CACHE = {}


def fingerprint(templates):
    h = hashlib.sha1()
    for t in templates:
        h.update((t.get("id", "") + "|" + ",".join(t.get("keywords", []))
                  + "|" + (t.get("title_fr") or "")).encode("utf-8"))
    return h.hexdigest()


def get_index(idx):
    """Index sémantique en cache mémoire, reconstruit si le catalogue change."""
    templates = idx["templates"] if isinstance(idx, dict) else idx
    fp = fingerprint(templates)
    if fp not in _CACHE:
        _CACHE.clear()
        _CACHE[fp] = SemanticIndex(templates)
    return _CACHE[fp]


def search(idx, text, extra_text=""):
    return get_index(idx).search(text, extra_text)


if __name__ == "__main__":
    import json, sys
    from pathlib import Path
    idx = json.loads((Path(__file__).parent / "data/index.json")
                     .read_text(encoding="utf-8"))
    query = " ".join(sys.argv[1:]) or "plage au crépuscule sans personnage"
    for r in search(idx, query)[:5]:
        print(f"{r['score']:5.1f} cos={r['cosine']:.3f} couv={r['coverage']:.0%} "
              f"{'ACCEPTÉ' if r['accepted'] else 'rejeté '} "
              f"{r['template']['id']} — {r['reason']}")
