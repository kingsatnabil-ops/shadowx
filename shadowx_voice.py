#!/usr/bin/env python3
"""ShadowX — voix off gratuite trilingue + sous-titres mot-à-mot + stock libre.

Briques adaptées de MoneyPrinterTurbo (MIT, Copyright (c) 2024 Harry,
https://github.com/harry0703/MoneyPrinterTurbo) — implémentation propre,
aucun code repris. Voir THIRD_PARTY.md.

1. TTS Edge (edge-tts) FR/AR/EN : service Microsoft non officiel, gratuit,
   CGU grises pour usage commercial massif — à utiliser en connaissance.
2. Sous-titres mot-à-mot depuis les frontières de mots du TTS (SRT + ASS).
3. Recherche stock Pexels/Pixabay : clés API GRATUITES via variables
   d'environnement (PEXELS_API_KEY / PIXABAY_API_KEY), aucun fournisseur
   payant. Sans clé : erreur claire, rien n'est facturé.
"""
from __future__ import annotations

import asyncio
import json
import os
import urllib.parse
import urllib.request
from pathlib import Path

VOICES = {
    "fr": "fr-FR-DeniseNeural",
    "ar": "ar-EG-SalmaNeural",
    # Darija marocaine : Jamal/Mouna ar-MA, jamais Salma ar-EG
    # (équipe voix 25 déc. 2026, accent non marocain mesuré).
    "ar-ma": "ar-MA-JamalNeural",
    "en": "en-US-AriaNeural",
}
# Voix legacy absentes de la liste Edge du 25 déc. 2026 mais encore
# synthétisables : repli automatique journalisé si elles disparaissent.
VOICE_FALLBACKS = {
    "fr-FR-DeniseNeural": "fr-FR-YvetteNeural",
    "fr-FR-HenriNeural": "fr-FR-YvesNeural",
}


def _fmt_srt(seconds: float) -> str:
    ms = int(round(seconds * 1000))
    h, ms = divmod(ms, 3_600_000)
    m, ms = divmod(ms, 60_000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def _fmt_ass(seconds: float) -> str:
    cs = int(round(seconds * 100))
    h, cs = divmod(cs, 360_000)
    m, cs = divmod(cs, 6_000)
    s, cs = divmod(cs, 100)
    return f"{h}:{m:02d}:{s:02d}.{cs:02d}"


def words_to_srt(words: list[dict]) -> str:
    """words: [{text, start, end}] en secondes -> SRT mot-à-mot."""
    out = []
    for i, w in enumerate(words, 1):
        out.append(f"{i}\n{_fmt_srt(w['start'])} --> {_fmt_srt(w['end'])}\n{w['text']}\n")
    return "\n".join(out)


def words_to_ass(words: list[dict], font: str = "Noto Sans Arabic") -> str:
    """ASS avec un événement par mot (affichage mot-à-mot)."""
    head = (
        "[Script Info]\nScriptType: v4.00+\nPlayResX: 1080\nPlayResY: 1920\n\n"
        "[V4+ Styles]\n"
        "Format: Name, Fontname, Fontsize, PrimaryColour, OutlineColour, "
        "BackColour, Bold, Outline, Shadow, Alignment, MarginL, MarginR, MarginV\n"
        f"Style: Word,{font},56,&H00FFFFFF,&H00000000,&H64000000,1,2,0,2,60,140,320\n\n"
        "[Events]\nFormat: Layer, Start, End, Style, Text\n"
    )
    lines = [
        f"Dialogue: 0,{_fmt_ass(w['start'])},{_fmt_ass(w['end'])},Word,{w['text']}"
        for w in words
    ]
    return head + "\n".join(lines) + "\n"


async def _synthesize_async(text: str, voice: str, out_mp3: Path,
                            rate: str = "+0%", pitch: str = "+0Hz") -> list[dict]:
    import edge_tts  # dépendance optionnelle, installée par l'utilisateur

    proxy = os.environ.get("HTTPS_PROXY") or os.environ.get("https_proxy")
    ca = os.environ.get("SSL_CERT_FILE")
    if ca and Path(ca).exists():
        # edge-tts fige un contexte certifi ; derrière un proxy d'entreprise
        # avec CA propre (SSL_CERT_FILE), on le remplace par celui du système.
        import ssl

        import edge_tts.communicate as _ec
        ctx = ssl.create_default_context(cafile=ca)
        _ec._SSL_CTX = ctx                      # anciennes versions
        _ec.SSL_CTX = ctx                       # edge-tts >= 7.3
        try:
            import edge_tts.network as _en
            _en.SSL_CTX = ctx
        except ImportError:
            pass
    communicate = edge_tts.Communicate(text, voice, boundary="WordBoundary",
                                       proxy=proxy, rate=rate, pitch=pitch)
    words: list[dict] = []
    with open(out_mp3, "wb") as f:
        async for chunk in communicate.stream():
            if chunk["type"] == "audio":
                f.write(chunk["data"])
            elif chunk["type"] == "WordBoundary":
                start = chunk["offset"] / 10_000_000
                words.append({
                    "text": chunk["text"],
                    "start": start,
                    "end": start + chunk["duration"] / 10_000_000,
                })
    return words


def synthesize(text: str, lang: str, out_mp3: str | Path,
               voice: str | None = None, rate: str = "+0%",
               pitch: str = "+0Hz") -> dict:
    """Génère voix + timings mot-à-mot. Écrit .mp3, .words.srt, .words.ass.
    pitch exposé (équipe voix) ; repli legacy Denise/Henri -> Yvette/Yves
    automatique et journalisé dans le retour, jamais de démo muette."""
    if lang not in VOICES:
        raise ValueError(f"langue non supportée: {lang} ({sorted(VOICES)})")
    out_mp3 = Path(out_mp3)
    out_mp3.parent.mkdir(parents=True, exist_ok=True)
    wanted = voice or VOICES[lang]
    used, fallback = wanted, None
    try:
        words = asyncio.run(_synthesize_async(text, wanted, out_mp3,
                                              rate, pitch))
        if not words or not out_mp3.exists() or out_mp3.stat().st_size < 1000:
            raise RuntimeError(f"voix {wanted} vide")
    except Exception:
        if wanted not in VOICE_FALLBACKS:
            raise
        used = VOICE_FALLBACKS[wanted]
        fallback = f"{wanted} -> {used}"
        words = asyncio.run(_synthesize_async(text, used, out_mp3,
                                              rate, pitch))
    srt = out_mp3.with_suffix(".words.srt")
    ass = out_mp3.with_suffix(".words.ass")
    srt.write_text(words_to_srt(words), encoding="utf-8")
    ass.write_text(words_to_ass(words), encoding="utf-8")
    return {"mp3": str(out_mp3), "srt": str(srt), "ass": str(ass),
            "voice": used, "voice_fallback": fallback,
            "rate": rate, "pitch": pitch, "words": len(words),
            "duration_s": round(words[-1]["end"], 2) if words else 0.0}


# --- Stock libre (clés gratuites uniquement) -------------------------------

def _get_json(url: str, headers: dict) -> dict:
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read().decode("utf-8"))


def search_stock(query: str, orientation: str = "portrait",
                 per_page: int = 5) -> list[dict]:
    """Cherche des vidéos stock libres. Pexels puis Pixabay, clés gratuites
    lues dans l'environnement. Sans clé : ValueError explicite."""
    results: list[dict] = []
    pexels_key = os.environ.get("PEXELS_API_KEY", "").strip()
    pixabay_key = os.environ.get("PIXABAY_API_KEY", "").strip()
    if not pexels_key and not pixabay_key:
        raise ValueError(
            "Aucune clé stock gratuite : définis PEXELS_API_KEY ou "
            "PIXABAY_API_KEY (gratuites sur pexels.com/api / pixabay.com/api). "
            "Aucun fournisseur payant n'est utilisé.")
    if pexels_key:
        q = urllib.parse.urlencode(
            {"query": query, "orientation": orientation, "per_page": per_page})
        data = _get_json(f"https://api.pexels.com/videos/search?{q}",
                         {"Authorization": pexels_key})
        for v in data.get("videos", []):
            files = sorted(v.get("video_files", []),
                           key=lambda f: f.get("width") or 0)
            if files:
                results.append({"source": "pexels", "id": v["id"],
                                "url": files[-1]["link"],
                                "width": files[-1].get("width"),
                                "height": files[-1].get("height"),
                                "license": "Pexels License (libre)"})
    if pixabay_key and len(results) < per_page:
        q = urllib.parse.urlencode(
            {"key": pixabay_key, "q": query, "video_type": "film",
             "per_page": per_page})
        data = _get_json(f"https://pixabay.com/api/videos/?{q}", {})
        for v in data.get("hits", []):
            streams = v.get("videos", {})
            best = streams.get("large") or streams.get("medium") or {}
            if best.get("url"):
                results.append({"source": "pixabay", "id": v["id"],
                                "url": best["url"], "width": best.get("width"),
                                "height": best.get("height"),
                                "license": "Pixabay Content License (libre)"})
    return results[:per_page]


if __name__ == "__main__":
    import argparse
    p = argparse.ArgumentParser(description="ShadowX voix off gratuite")
    p.add_argument("text")
    p.add_argument("--lang", default="fr", choices=sorted(VOICES))
    p.add_argument("--out", default="exports/voix.mp3")
    a = p.parse_args()
    print(json.dumps(synthesize(a.text, a.lang, a.out), ensure_ascii=False))
