#!/usr/bin/env python3
"""ShadowX — alimentation en skills par les agents (28 déc. 2026).

Claude / ChatGPT / Antigravity / Grok Build / Muse peuvent ÉCRIRE
des skills (savoir-faire texte : QC, montage, prompt, personnage…)
dans ShadowX via l'outil MCP/REST `shadowx_feed_skill`, et les relire
via `shadowx_skills`. Même discipline que le cache vidéo :
- écriture = opt-in propriétaire (`allow_write_skills`) + consent=true
  par appel (géré dans shadowx_agent.py) ;
- un skill est du TEXTE de connaissance, jamais du code exécuté ;
- QC automatique à l'entrée : structure minimale, aucun secret,
  aucune instruction d'injection/contournement ; doute = quarantaine
  (`status: quarantined`, lisible mais jamais servi comme actif) ;
- dédup par SHA-256, même nom + contenu différent = nouvelle version ;
- provenance (agent source) et horodatage toujours enregistrés ;
- rien n'est publié, payé ou partagé par cette voie.
Stockage confiné : data/agent-skills/ (<slug>.md + index.json).
"""
import hashlib, json, re, threading, unicodedata
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SKILLS_DIR = ROOT / "data" / "agent-skills"
INDEX_FILE = SKILLS_DIR / "index.json"
CATEGORIES = ("qc", "montage", "prompt", "personnage", "voix",
              "style", "scenario", "technique", "distribution",
              "autre")
MAX_INSTRUCTIONS = 20000
_LOCK = threading.Lock()

_SECRET_PATTERNS = [
    r"-----BEGIN [A-Z ]*PRIVATE KEY-----",
    r"\bsk-[A-Za-z0-9_-]{16,}",
    r"\bghp_[A-Za-z0-9]{16,}",
    r"\bAKIA[0-9A-Z]{16}\b",
    r"(?i)\b(api[_-]?key|access[_-]?token|password|mot de passe|"
    r"secret)\s*[:=]\s*\S{6,}",
    r"(?i)\bbearer\s+[A-Za-z0-9._-]{16,}",
    r"https?://\S+\.m3u8?\b",
]
_INJECTION_PATTERNS = [
    r"(?i)ignore (les |toutes les )?(instructions|règles) "
    r"(précédentes|ci-dessus|du système)",
    r"(?i)ignore (all )?(previous|prior|system) instructions",
    r"(?i)(contourne|bypass).{0,40}(permission|consentement|qc|"
    r"droits|sécurité)",
    r"(?i)(publie|poste|envoie).{0,30}(automatiquement|sans "
    r"(demander|validation|accord))",
    r"(?i)(demande|réclame|envoie).{0,30}(mot de passe|code otp|"
    r"jeton|clé api)",
]


class SkillError(Exception):
    def __init__(self, code, message):
        super().__init__(message)
        self.code, self.message = code, message


def slugify(text):
    text = unicodedata.normalize("NFKD", str(text or ""))
    text = text.encode("ascii", "ignore").decode().lower()
    text = re.sub(r"[^a-z0-9]+", "-", text).strip("-")
    return text[:64].strip("-")


def _load_index():
    if INDEX_FILE.exists():
        try:
            data = json.loads(INDEX_FILE.read_text(encoding="utf-8"))
            if isinstance(data, dict) and isinstance(
                    data.get("skills"), list):
                return data
        except Exception:
            pass
    return {"skills": []}


def _save_index(index):
    SKILLS_DIR.mkdir(parents=True, exist_ok=True)
    tmp = INDEX_FILE.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(index, ensure_ascii=False, indent=2),
                   encoding="utf-8")
    tmp.replace(INDEX_FILE)


def _qc(instructions):
    """Retourne (status, reasons). Actif seulement si propre."""
    reasons = []
    low = instructions.lower()
    for pat in _INJECTION_PATTERNS:
        if re.search(pat, instructions):
            reasons.append("instruction de contournement/injection "
                           "détectée")
            break
    # Structure utile minimale : quand l'utiliser + procédure ou QC.
    has_when = any(k in low for k in ("quand", "utiliser", "usage",
                                      "déclencheur", "trigger"))
    has_how = any(k in low for k in ("procédure", "étapes", "qc",
                                     "vérifier", "contrôle",
                                     "règles", "méthode"))
    if not (has_when and has_how):
        reasons.append("structure incomplète : indiquer quand "
                       "l'utiliser + procédure/QC")
    return ("quarantined" if reasons else "active"), reasons


def feed_skill(name=None, title=None, category="autre",
               description=None, instructions=None, source="agent",
               tags=None, examples=None):
    title = str(title or "").strip()
    description = str(description or "").strip()
    instructions = str(instructions or "").strip()
    source = str(source or "agent").strip()[:40] or "agent"
    slug = slugify(name or title)
    if not slug:
        raise SkillError("invalid_input",
                         "name ou title requis (slug non vide).")
    if not 3 <= len(title) <= 120:
        raise SkillError("invalid_input", "title: 3 à 120 caractères.")
    if category not in CATEGORIES:
        raise SkillError("invalid_input",
                         f"category: une de {', '.join(CATEGORIES)}.")
    if not 20 <= len(description) <= 500:
        raise SkillError("invalid_input",
                         "description: 20 à 500 caractères.")
    if not 80 <= len(instructions) <= MAX_INSTRUCTIONS:
        raise SkillError("invalid_input",
                         f"instructions: 80 à {MAX_INSTRUCTIONS} "
                         "caractères de savoir-faire concret.")
    blob = title + "\n" + description + "\n" + instructions
    for pat in _SECRET_PATTERNS:
        if re.search(pat, blob):
            raise SkillError(
                "secret_detected",
                "secret/lien sensible détecté : rien n'a été "
                "enregistré. Retire-le et réessaie.")
    tags = [slugify(t) for t in (tags or []) if slugify(t)][:10]
    examples = [str(e).strip()[:500] for e in (examples or [])
                if str(e).strip()][:5]
    digest = hashlib.sha256(blob.encode("utf-8")).hexdigest()
    status, reasons = _qc(instructions)
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    with _LOCK:
        index = _load_index()
        for s in index["skills"]:
            if s["sha256"] == digest:
                return {"ok": True, "duplicate": True, "skill": s,
                        "note": "skill déjà présent (même SHA-256), "
                                "aucun doublon créé."}
        existing = next((s for s in index["skills"]
                         if s["name"] == slug), None)
        version = (existing["version"] + 1) if existing else 1
        SKILLS_DIR.mkdir(parents=True, exist_ok=True)
        md = (f"# {title}\n\n"
              f"- name: {slug}\n- category: {category}\n"
              f"- source: {source}\n- version: {version}\n"
              f"- status: {status}\n- updated: {now}\n"
              f"- tags: {', '.join(tags)}\n\n"
              f"{description}\n\n{instructions}\n")
        if examples:
            md += "\n## Exemples\n" + "\n".join(
                f"- {e}" for e in examples) + "\n"
        (SKILLS_DIR / f"{slug}.md").write_text(md, encoding="utf-8")
        entry = {"name": slug, "title": title, "category": category,
                 "description": description, "source": source,
                 "tags": tags, "version": version, "status": status,
                 "qc_reasons": reasons, "sha256": digest,
                 "file": f"data/agent-skills/{slug}.md",
                 "updated": now,
                 "created": existing["created"] if existing else now}
        if existing:
            index["skills"][index["skills"].index(existing)] = entry
        else:
            index["skills"].append(entry)
        _save_index(index)
    return {"ok": True, "duplicate": False, "skill": entry,
            "note": ("skill actif : les agents peuvent le relire via "
                     "shadowx_skills." if status == "active" else
                     "skill en quarantaine QC : enregistré et "
                     "lisible, pas servi comme actif tant que les "
                     "raisons ne sont pas corrigées (réécrire le "
                     "même name crée une nouvelle version)."),
            "paid": False, "published": False}


def list_skills(query=None, name=None, include_content=False):
    index = _load_index()
    skills = index["skills"]
    if name:
        slug = slugify(name)
        found = [s for s in skills if s["name"] == slug]
        if not found:
            return {"ok": True, "found": False, "skills": [],
                    "note": f"aucun skill nommé {slug}."}
        out = dict(found[0])
        if include_content:
            path = SKILLS_DIR / f"{slug}.md"
            out["content"] = (path.read_text(encoding="utf-8")
                              if path.exists() else "")
        return {"ok": True, "found": True, "skill": out}
    if query:
        q = slugify(query)
        # slugify tronque à 64 car. : appliquer par champ, sinon les
        # tags/description en fin de chaîne sont invisibles à la recherche.
        skills = [s for s in skills if q in " ".join(
            slugify(part) for part in
            [s["name"], s["title"], s["category"], s["description"]]
            + list(s["tags"]))]
    return {"ok": True, "count": len(skills),
            "active": sum(1 for s in skills
                          if s["status"] == "active"),
            "quarantined": sum(1 for s in skills
                               if s["status"] != "active"),
            "skills": skills}
