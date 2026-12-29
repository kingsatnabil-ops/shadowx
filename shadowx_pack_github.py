#!/usr/bin/env python3
"""ShadowX — pack GitHub propre, prêt mais JAMAIS publié ici.

Construit `exports/github-pack/shadowx-github-pack.tar.gz` +
manifeste JSON (`published: false`) : code, docs, tests et skills
seulement. Exclus : données locales (data/ sauf agent-skills),
exports/jobs/inbox/previews, médias, environnements, secrets,
suivi testeurs, configs d'accès. Scan secrets par motifs sur tout
le contenu texte inclus : un seul motif = pack refusé, rien écrit
dans l'archive. La publication reste un geste séparé, sur oui
explicite du propriétaire.
"""
import hashlib
import json
import re
import sys
import tarfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OUT_DIR = ROOT / "exports" / "github-pack"
ARCHIVE = OUT_DIR / "shadowx-github-pack.tar.gz"
MANIFEST = OUT_DIR / "manifest.json"

TOP_SUFFIXES = {".py", ".md", ".txt", ".json", ".sh", ".bat"}
TOP_NAMES = {"LICENSE", ".gitignore", "requirements.txt"}
INCLUDE_DIRS = {
    "tests": {".py"},
    "data/agent-skills": {".md", ".json"},
    "assets": None,          # SFX MIT + licence (THIRD_PARTY.md)
    "methods": None,         # cinetic MIT + attribution
    "vendor": None,          # segno BSD + licence
    "themes": {".json"},
    "templates-metier": {".json"},
    "web-access": {".md", ".example"},
}
EXCLUDE_NAMES = {".env", ".owner-approval.json"}
# Tests contenant des faux secrets de fixture (ils testent le
# scanner) : exclus du pack public, listés au manifeste.
EXCLUDE_PATHS = {"tests/test_shadowx_auto_tout.py",
                 "tests/test_shadowx_cache_outils.py"}
SECRET_PATTERNS = [
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    re.compile(r"\bsk-[A-Za-z0-9_-]{16,}"),
    re.compile(r"\bghp_[A-Za-z0-9]{16,}"),
    re.compile(r"\bgithub_pat_[A-Za-z0-9_]{16,}"),
    re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    re.compile(r"\bya29\.[A-Za-z0-9_-]{20,}"),
    re.compile(r"(?i)\b(api[_-]?key|access[_-]?token|password|"
               r"mot de passe|secret)\s*[:=]\s*['\"][^'\"]{8,}['\"]"),
    re.compile(r"(?i)\bbearer\s+(?=[A-Za-z0-9._-]*[0-9])"
               r"[A-Za-z0-9._-]{16,}"),  # digit requis: evite le faux positif "Bearer resource_metadata="
    re.compile(r"https?://\S+\.m3u8?\b"),
]
TEXT_SUFFIXES = {".py", ".md", ".txt", ".json", ".sh", ".bat",
                 ".example", ".yml", ".yaml", ".toml", ".cfg"}


def collect(root=ROOT):
    root = Path(root)
    files = []
    for p in sorted(root.iterdir()):
        if p.is_file() and p.name not in EXCLUDE_NAMES and (
                p.suffix in TOP_SUFFIXES or p.name in TOP_NAMES):
            if p.name.endswith(".bak-2026-12-23-tags") or ".bak" in p.name:
                continue
            files.append(p)
    for rel, suffixes in INCLUDE_DIRS.items():
        base = root / rel
        if not base.exists():
            continue
        for p in sorted(base.rglob("*")):
            if not p.is_file() or "__pycache__" in p.parts:
                continue
            if p.name in EXCLUDE_NAMES or p.suffix == ".pyc" \
                    or str(p.relative_to(root)) in EXCLUDE_PATHS:
                continue
            if suffixes is not None and p.suffix not in suffixes \
                    and not p.name.endswith(".example"):
                continue
            files.append(p)
    return files


def scan(files, root=ROOT):
    """Compte les motifs secrets (jamais les valeurs)."""
    hits = []
    for p in files:
        if p.suffix not in TEXT_SUFFIXES and p.name not in TOP_NAMES:
            continue
        try:
            text = p.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        for pat in SECRET_PATTERNS:
            if pat.search(text):
                hits.append(str(p.relative_to(root)))
                break
    return hits


def build(root=ROOT):
    root = Path(root)
    files = collect(root)
    hits = scan(files, root)
    if hits:
        return {"ok": False, "published": False,
                "raison": "motifs secrets détectés, pack refusé",
                "fichiers_a_corriger": hits}
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    entries = []
    with tarfile.open(ARCHIVE, "w:gz") as tar:
        for p in files:
            rel = str(p.relative_to(root))
            data = p.read_bytes()
            entries.append({
                "path": rel, "bytes": len(data),
                "sha256": hashlib.sha256(data).hexdigest()})
            tar.add(p, arcname=f"shadowx/{rel}")
    manifest = {
        "schema": "shadowx-github-pack-1",
        "published": False, "paid": False,
        "archive": str(ARCHIVE.relative_to(root)),
        "archive_sha256": hashlib.sha256(
            ARCHIVE.read_bytes()).hexdigest(),
        "archive_bytes": ARCHIVE.stat().st_size,
        "files": len(entries),
        "skills": sum(1 for e in entries
                      if e["path"].startswith("data/agent-skills/")
                      and e["path"].endswith(".md")),
        "secret_scan_hits": 0,
        "excluded": ["data/ (sauf agent-skills)", "exports/",
                     "jobs/", "inbox/", "previews/", "ui/",
                     "médias", ".venv*", "secrets", "onboarding/",
                     "tests à faux secrets de fixture: "
                     + ", ".join(sorted(EXCLUDE_PATHS))],
        "entries": entries,
        "note": "pack prêt seulement ; publication sur oui "
                "explicite du propriétaire, jamais automatique",
    }
    MANIFEST.write_text(json.dumps(manifest, ensure_ascii=False,
                                   indent=2), encoding="utf-8")
    return {k: manifest[k] for k in (
        "ok", "published", "paid", "archive", "archive_sha256",
        "archive_bytes", "files", "skills", "secret_scan_hits")
        if k in manifest} | {"ok": True}


def main(argv=None):
    result = build()
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
