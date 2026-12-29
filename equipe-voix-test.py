#!/usr/bin/env python3
"""equipe-voix — test court gratuit Edge (lecture seule sur le moteur).
Usage: PYTHONPATH=/tmp/equipe-voix/pylib:. python3 equipe-voix-test.py
Sorties: exports/equipe-voix/*.mp3 + equipe-voix-resultats.json
Aucune dépense, rien publié. Edge = non officiel, manifeste commercial bloqué.
"""
import asyncio, json, os, subprocess, sys, time
from pathlib import Path
ROOT = Path(__file__).parent
OUT = ROOT / "exports" / "equipe-voix"
OUT.mkdir(parents=True, exist_ok=True)
sys.path.insert(0, str(ROOT))
from shadowx_voice import synthesize  # noqa: E402

CASES = [
    # (id, lang, voice, rate, text)
    ("darija-jamal-base", "ar", "ar-MA-JamalNeural", "+0%",
     "التيليكوموند ضاعت، والمسلسل غادي يبدا دابا!"),
    ("darija-mouna-base", "ar", "ar-MA-MounaNeural", "+0%",
     "قلبتي تحت الكنبة، ولا غير كتهضر بوحدك؟"),
    ("darija-jamal-rapide", "ar", "ar-MA-JamalNeural", "+18%",
     "قلبت الدار كاملة، حتى الثلاجة سولتها عليها!"),
    ("darija-mouna-lent", "ar", "ar-MA-MounaNeural", "-10%",
     "نوض شوية من بلاصتك، وشوف شنو تحتك."),
    ("darija-negation", "ar", "ar-MA-JamalNeural", "+8%",
     "ما بغيتش نمشي دابا، صافي، خليوني نرتاح شوية، راه عييت بزاف!"),
    ("darija-codeswitch", "ar", "ar-MA-MounaNeural", "+8%",
     "واخا، غادي نجيب ليك التيليكوموند من الكوزينة، غير صبر عليا جوج دقايق."),
    ("darija-chiffres", "ar", "ar-MA-JamalNeural", "+0%",
     "عندي جوج خوت وثلاثة ديال القطوط، وكنسكن في الطابق الخامس."),
    ("darija-sur-ar-eg", "ar", "ar-EG-SalmaNeural", "+0%",
     "التيليكوموند ضاعت، والمسلسل غادي يبدا دابا!"),
    ("fr-denise-legacy", "fr", "fr-FR-DeniseNeural", "+0%",
     "Lina court annoncer la vérité, mais la porte s'ouvre sur une silhouette inconnue."),
    ("fr-henri-legacy", "fr", "fr-FR-HenriNeural", "+0%",
     "Qui entre maintenant ? La suite, au prochain épisode."),
    ("fr-yvette", "fr", "fr-FR-YvetteNeural", "-6%",
     "Lina court annoncer la vérité, mais la porte s'ouvre sur une silhouette inconnue."),
    ("fr-yves", "fr", "fr-FR-YvesNeural", "-6%",
     "Qui entre maintenant ? La suite, au prochain épisode."),
    ("fr-yvette-rapide", "fr", "fr-FR-YvetteNeural", "+18%",
     "Au dojo, le robot d'entraînement s'emballe et bloque la ceinture dorée !"),
    ("fr-yves-lent", "fr", "fr-FR-YvesNeural", "-15%",
     "Mais l'associé vole le contrat pendant la nuit, puis accuse Lina devant tout le marché."),
]

def probe(p):
    r = subprocess.run(["ffprobe","-v","error","-show_entries",
        "format=duration,size:stream=codec_name,sample_rate,channels",
        "-of","json",str(p)], capture_output=True, text=True)
    return json.loads(r.stdout) if r.returncode == 0 else {}

async def pitch_case(cid, voice, pitch, text):
    """Pitch: non exposé par shadowx_voice.synthesize -> edge_tts direct."""
    import edge_tts, ssl
    ca = os.environ.get("SSL_CERT_FILE")
    if ca and Path(ca).exists():
        ctx = ssl.create_default_context(cafile=ca)
        for n in ("edge_tts.communicate","edge_tts.network"):
            m = __import__(n, fromlist=["x"]); m.SSL_CTX = ctx; m._SSL_CTX = ctx
    out = OUT / f"{cid}.mp3"
    c = edge_tts.Communicate(text, voice, pitch=pitch,
                             proxy=os.environ.get("HTTPS_PROXY"))
    n = 0
    with open(out, "wb") as f:
        async for ch in c.stream():
            if ch["type"] == "audio":
                f.write(ch["data"]); n += len(ch["data"])
    return out, n

def main():
    results = []
    for cid, lang, voice, rate, text in CASES:
        t0 = time.time()
        try:
            info = synthesize(text, lang, OUT / f"{cid}.mp3", voice=voice, rate=rate)
            pr = probe(OUT / f"{cid}.mp3")
            dur = float(pr.get("format", {}).get("duration", 0))
            toks = len(text.replace("،"," ").replace("!"," ").replace("؟"," ").split())
            results.append(dict(id=cid, voice=voice, rate=rate, ok=True,
                duration_s=round(dur,2), words_boundary=info["words"],
                tokens_texte=toks, mots_par_min=round(toks/dur*60) if dur else None,
                taille_o=int(pr.get("format",{}).get("size",0)),
                latence_s=round(time.time()-t0,2), texte=text))
        except Exception as e:
            results.append(dict(id=cid, voice=voice, rate=rate, ok=False,
                erreur=f"{type(e).__name__}: {e}"[:300], texte=text))
        print(results[-1])
    for cid, voice, pitch, text in [
        ("pitch-jamal-plus30", "ar-MA-JamalNeural", "+30Hz",
         "التيليكوموند ضاعت، والمسلسل غادي يبدا دابا!"),
        ("pitch-jamal-moins30", "ar-MA-JamalNeural", "-30Hz",
         "التيليكوموند ضاعت، والمسلسل غادي يبدا دابا!"),
        ("pitch-yvette-plus20", "fr-FR-YvetteNeural", "+20Hz",
         "Qui entre maintenant ? La suite, au prochain épisode."),
    ]:
        t0 = time.time()
        try:
            out, n = asyncio.run(pitch_case(cid, voice, pitch, text))
            pr = probe(out); dur = float(pr.get("format",{}).get("duration",0))
            results.append(dict(id=cid, voice=voice, pitch=pitch, ok=True,
                duration_s=round(dur,2), taille_o=n,
                latence_s=round(time.time()-t0,2), texte=text))
        except Exception as e:
            results.append(dict(id=cid, voice=voice, pitch=pitch, ok=False,
                erreur=f"{type(e).__name__}: {e}"[:300], texte=text))
        print(results[-1])
    (ROOT / "equipe-voix-resultats.json").write_text(
        json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    print("OK", sum(r["ok"] for r in results), "/", len(results))

if __name__ == "__main__":
    main()
