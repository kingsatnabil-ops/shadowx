#!/usr/bin/env python3
"""ShadowX — tout le technique possible, auto-apprentissage cache (2026-12-27).

Ordre Nabil : « dis moi tout » niveau technique + appliquer les priorités.

Catalogue complet des techniques (perception, représentation, génération,
voix, QC, apprentissage, infra, partage) avec statut réel dans ShadowX,
matériel requis, risque licence et score de priorité calculé
(impact x faisabilité / effort, pénalité GPU/payant/licence).

Priorités CPU locales 0 € APPLIQUÉES ici (stdlib seulement) :
1. Bandit UCB1 : apprend quelles variantes (style/hook/durée/personnage)
   marchent, depuis les verdicts, exploration bornée.
2. Embeddings denses par feature-hashing (256 dims, char+word n-grams) :
   recherche cosinus locale sans modèle téléchargé, complète le TF-IDF.
3. Valeur cache : score densité (réutilisations, nouveauté, taille) ->
   garder / compresser / quarantaine, jamais suppression automatique.
4. Active learning : prochain clip à générer = gain d'information maximal
   (besoin x incertitude x couverture manquante), pas au hasard.
5. Calibration QC : prédictions vs verdicts réels -> seuil ajusté,
   jamais relâché sous le plancher de sécurité.
6. Manifeste d'entraînement LoRA/distillation : dataset prêt Kaggle
   depuis le cache GO uniquement, droits vérifiés, aucun poids entraîné ici.

Limites honnêtes : aucun GPU local, aucun nouveau visage/voix fabriqué,
montage != génération, licences non commerciales exclues du commercial.
"""
import argparse, hashlib, json, math, re, unicodedata
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
STATE = DATA / "tech-autolearn.json"
OUT = ROOT / "exports" / "tech-autolearn"

# status: present | partial | missing ; hw: cpu | gpu-free | gpu ; lic: ok | check | blocked
# impact/effort: 1..5
TECHNIQUES = [
 # perception / analyse inverse
 ("transcription-whisper", "perception", "present", "cpu", "ok", 5, 1),
 ("diarisation-locuteurs", "perception", "partial", "cpu", "check", 4, 3),
 ("detection-visages-yunet", "perception", "present", "cpu", "ok", 4, 1),
 ("identite-arcface", "perception", "partial", "gpu-free", "check", 5, 3),
 ("pose-corps-mains", "perception", "missing", "cpu", "ok", 4, 3),
 ("segmentation-sujet-fond", "perception", "partial", "cpu", "check", 4, 3),
 ("profondeur-depth", "perception", "missing", "gpu-free", "check", 3, 3),
 ("flux-optique-mouvement", "perception", "partial", "cpu", "ok", 3, 2),
 ("ocr-texte-ecran", "perception", "partial", "cpu", "ok", 3, 2),
 ("analyse-rythme-musique", "perception", "present", "cpu", "ok", 3, 1),
 # représentation / cache
 ("tfidf-concepts-multilingues", "representation", "present", "cpu", "ok", 4, 1),
 ("embeddings-denses-locaux", "representation", "present", "cpu", "ok", 5, 1),
 ("embeddings-neuronaux-clip", "representation", "missing", "gpu-free", "check", 5, 3),
 ("graphe-connaissances", "representation", "partial", "cpu", "ok", 4, 2),
 ("phash-dedup-visuel", "representation", "present", "cpu", "ok", 4, 1),
 ("scene-code-edtable", "representation", "present", "cpu", "ok", 4, 1),
 ("compression-cache-valeur", "representation", "present", "cpu", "ok", 3, 1),
 ("index-vectoriel-ann", "representation", "missing", "cpu", "ok", 3, 2),
 # génération
 ("recomposition-l1-l2", "generation", "present", "cpu", "ok", 5, 1),
 ("mots-atomes-voix", "generation", "present", "cpu", "ok", 5, 1),
 ("diffusion-cache-l3", "generation", "partial", "gpu-free", "check", 5, 4),
 ("lora-personnage-style", "generation", "partial", "gpu-free", "check", 5, 4),
 ("controlnet-pose-profondeur", "generation", "missing", "gpu-free", "check", 4, 4),
 ("video-wan-kaggle", "generation", "partial", "gpu-free", "ok", 5, 4),
 ("inpainting-fond-objet", "generation", "missing", "gpu-free", "check", 4, 3),
 ("upscale-restauration", "generation", "partial", "cpu", "check", 3, 2),
 ("interpolation-images", "generation", "partial", "cpu", "ok", 2, 2),
 ("3d-gaussian-splatting", "generation", "missing", "gpu", "check", 2, 5),
 # voix
 ("banque-voix-gemini-exacte", "voix", "present", "cpu", "ok", 5, 1),
 ("tts-darija-habibi-mar", "voix", "missing", "gpu-free", "ok", 5, 3),
 ("clonage-voix-consenti", "voix", "missing", "gpu-free", "check", 3, 4),
 ("lip-sync-museta", "voix", "missing", "gpu-free", "check", 5, 4),
 ("lip-sync-mesure-offset", "voix", "present", "cpu", "ok", 5, 1),
 ("separation-voix-musique", "voix", "partial", "cpu", "check", 3, 3),
 # QC
 ("qc-fichier-loudness", "qc", "present", "cpu", "ok", 5, 1),
 ("qc-nouveaute-doublon", "qc", "present", "cpu", "ok", 5, 1),
 ("qc-sous-titres-exacts", "qc", "present", "cpu", "ok", 5, 1),
 ("calibration-qc-verdicts", "qc", "present", "cpu", "ok", 4, 1),
 ("syncnet-lse", "qc", "missing", "gpu-free", "check", 4, 3),
 ("detection-artefacts-ia", "qc", "missing", "gpu-free", "check", 3, 3),
 # apprentissage
 ("regles-bloquantes-apprises", "apprentissage", "present", "cpu", "ok", 5, 1),
 ("besoins-auto-priorises", "apprentissage", "present", "cpu", "ok", 5, 1),
 ("bandit-ucb-variantes", "apprentissage", "present", "cpu", "ok", 5, 1),
 ("active-learning-gain-info", "apprentissage", "present", "cpu", "ok", 5, 1),
 ("distillation-manifeste-lora", "apprentissage", "present", "cpu", "ok", 4, 1),
 ("fine-tune-modele-local", "apprentissage", "missing", "gpu", "check", 3, 5),
 ("rlhf-verdicts-nabil", "apprentissage", "partial", "cpu", "ok", 4, 2),
 ("prediction-besoins-tendances", "apprentissage", "partial", "cpu", "ok", 3, 2),
 ("federated-consentement", "apprentissage", "partial", "cpu", "ok", 3, 3),
 # infra / partage
 ("mcp-api-agents", "infra", "present", "cpu", "ok", 5, 1),
 ("file-jobs-idempotente", "infra", "present", "cpu", "ok", 4, 1),
 ("droits-licences-registre", "infra", "present", "cpu", "ok", 5, 1),
 ("economies-mesurees", "infra", "partial", "cpu", "ok", 3, 1),
 ("marche-licences-contributeurs", "infra", "missing", "cpu", "check", 3, 4),
]

def priority(t):
    name, cat, status, hw, lic, impact, effort = t
    score = impact * 20 - effort * 6
    if status == "present": score -= 60
    if status == "partial": score -= 15
    if hw == "gpu-free": score -= 12
    if hw == "gpu": score -= 30
    if lic == "check": score -= 8
    if lic == "blocked": score -= 50
    return max(0, score)

def catalogue():
    rows = [{"technique": t[0], "categorie": t[1], "statut": t[2],
             "materiel": t[3], "licence": t[4], "impact": t[5],
             "effort": t[6], "priorite": priority(t)} for t in TECHNIQUES]
    return sorted(rows, key=lambda r: -r["priorite"])

# --- 1. Bandit UCB1 -------------------------------------------------------
class Bandit:
    """Apprend les variantes qui marchent. Récompense 0..1 (verdict/vue)."""
    def __init__(self, arms=None):
        self.n = Counter(); self.r = defaultdict(float)
        for a in arms or []: self.n[a] += 0
    def update(self, arm, reward):
        if not 0.0 <= reward <= 1.0: raise ValueError("reward 0..1")
        self.n[arm] += 1; self.r[arm] += reward
    def score(self, arm):
        total = sum(self.n.values())
        if self.n[arm] == 0: return float("inf")  # explorer d'abord
        return self.r[arm] / self.n[arm] + math.sqrt(2 * math.log(max(total, 1)) / self.n[arm])
    def choose(self, arms):
        return max(arms, key=self.score)
    def ranking(self):
        return sorted(({"arm": a, "essais": self.n[a],
                        "moyenne": round(self.r[a] / self.n[a], 3) if self.n[a] else None,
                        "ucb": None if self.score(a) == float("inf") else round(self.score(a), 3)}
                       for a in self.n), key=lambda x: -(x["ucb"] if x["ucb"] is not None else 9))

# --- 2. Embeddings denses feature-hashing ---------------------------------
def _norm(s):
    s = unicodedata.normalize("NFKD", str(s).lower())
    return "".join(c for c in s if not unicodedata.combining(c))

def embed(text, dims=256):
    v = [0.0] * dims
    toks = re.findall(r"[a-z0-9\u0600-\u06ff]+", _norm(text))
    feats = toks + [a + "_" + b for a, b in zip(toks, toks[1:])]
    for tok in toks:
        feats += [tok[i:i+3] for i in range(max(0, len(tok) - 2))]
    for f in feats:
        h = int(hashlib.sha256(f.encode()).hexdigest()[:8], 16)
        v[h % dims] += 1.0 if (h >> 31) == 0 else -1.0
    n = math.sqrt(sum(x * x for x in v)) or 1.0
    return [x / n for x in v]

def cosine(a, b):
    return sum(x * y for x, y in zip(a, b))

def search(query, docs, k=5):
    q = embed(query)
    scored = sorted(((cosine(q, embed(d)), d) for d in docs), reverse=True)
    return [{"score": round(s, 3), "doc": d} for s, d in scored[:k]]

# --- 3. Valeur cache --------------------------------------------------------
def cache_value(item):
    """item: reuse, size_mb, novelty 0..100, rights_ok bool."""
    if not item.get("rights_ok", True):
        return {"decision": "quarantaine", "score": 0}
    density = (item.get("reuse", 0) * 10 + item.get("novelty", 0)) / max(item.get("size_mb", 1), 0.1)
    score = round(min(100.0, density), 1)
    decision = "garder" if score >= 20 else ("compresser" if score >= 5 else "revoir")
    return {"decision": decision, "score": score}  # jamais supprimer auto

# --- 4. Active learning -----------------------------------------------------
def next_generation(needs):
    """needs: score, uncertainty 0..1, coverage_gap 0..1. Gain d'info max."""
    def gain(n):
        return n.get("score", 0) * (0.5 + n.get("uncertainty", 0.5)) * (0.5 + n.get("coverage_gap", 0.5))
    ranked = sorted(needs, key=gain, reverse=True)
    return [{"key": n.get("key"), "gain_info": round(gain(n), 1)} for n in ranked]

# --- 5. Calibration QC ------------------------------------------------------
def calibrate(pairs, floor=0.50, base=0.70):
    """pairs: (score_predit 0..1, verdict_ok bool). Seuil >= floor toujours."""
    if not pairs: return {"seuil": base, "n": 0, "precision": None}
    best, best_f1 = base, -1
    for i in range(40, 96, 5):
        th = i / 100
        tp = sum(1 for s, ok in pairs if s >= th and ok)
        fp = sum(1 for s, ok in pairs if s >= th and not ok)
        fn = sum(1 for s, ok in pairs if s < th and ok)
        f1 = 2 * tp / max(2 * tp + fp + fn, 1)
        if f1 > best_f1: best, best_f1 = th, f1
    seuil = max(floor, best)
    tp = sum(1 for s, ok in pairs if s >= seuil and ok)
    fp = sum(1 for s, ok in pairs if s >= seuil and not ok)
    return {"seuil": seuil, "n": len(pairs),
            "precision": round(tp / max(tp + fp, 1), 3), "f1": round(best_f1, 3)}

# --- 6. Manifeste LoRA / distillation --------------------------------------
def lora_manifest(items):
    """items GO + droits ok seulement. Aucun entraînement ici."""
    kept = [i for i in items if i.get("qc") == "GO" and i.get("rights_ok")]
    return {"schema": "shadowx-lora-manifest-1", "count": len(kept),
            "excluded": len(items) - len(kept),
            "items": [{"id": i.get("id"), "caption": i.get("caption", ""),
                       "character": i.get("character")} for i in kept],
            "note": "entrainement GPU gratuit Kaggle seulement, licence verifiee par modele"}

def report():
    cat = catalogue()
    by_status = Counter(r["statut"] for r in cat)
    todo = [r for r in cat if r["statut"] != "present"][:12]
    return {"techniques": len(cat), "par_statut": dict(by_status),
            "prochaines_priorites": todo, "catalogue": cat}

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("cmd", choices=["report", "search"])
    ap.add_argument("query", nargs="?", default="")
    a = ap.parse_args()
    if a.cmd == "search":
        docs = [r["technique"] for r in catalogue()]
        print(json.dumps(search(a.query, docs), ensure_ascii=False, indent=1)); return
    r = report(); OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "rapport.json").write_text(json.dumps(r, ensure_ascii=False, indent=1))
    lines = ["# ShadowX — tout technique, priorités (2026-12-27)", "",
             f"{r['techniques']} techniques, statuts {r['par_statut']}", "",
             "## Prochaines priorités"]
    lines += [f"- {x['technique']} [{x['statut']}/{x['materiel']}/licence {x['licence']}] priorité {x['priorite']}"
              for x in r["prochaines_priorites"]]
    (OUT / "TECHNIQUE.md").write_text("\n".join(lines) + "\n")
    print(json.dumps({k: r[k] for k in ("techniques", "par_statut", "prochaines_priorites")},
                     ensure_ascii=False, indent=1))

if __name__ == "__main__":
    main()
