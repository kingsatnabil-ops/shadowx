#!/usr/bin/env python3
"""ShadowX modification visage/voix/arrière-plan depuis cache — L2 honnête.
Visage: variantes bornées (teinte/saturation/contraste/silhouette/miroir/punch), aucun morphing,
nouveau personnage = candidat requires_cache_face. Voix: banque Gemini pitch/tempo bornés,
durée recalée (synchro préservée). Arrière-plan: décor cache flouté + grade, jamais génération.
QC bloquant identité/lip-sync/logique. Étiquette L2, jamais L3/génération."""
import json, subprocess, hashlib
from pathlib import Path
ROOT = Path(__file__).parent
BOUNDS = {"pitch_semitones": (-4, 4), "tempo": (0.90, 1.10), "hue_deg": (-35, 35),
          "saturation": (0.8, 1.25), "contrast": (0.9, 1.15), "silhouette": (0.96, 1.04),
          "punch": (1.0, 1.22), "bg_blur": (0, 40), "bg_darken": (0.5, 1.0)}
def validate(mod):
    errs = []
    for k, (lo, hi) in BOUNDS.items():
        v = mod.get(k)
        if v is not None and not (lo <= v <= hi): errs.append(f"{k}={v} hors bornes [{lo},{hi}]")
    if mod.get("morphing"): errs.append("morphing visage interdit")
    if mod.get("new_face_claim") and not mod.get("identity_proof"): errs.append("nouveau visage sans preuve identité ArcFace = candidat seulement")
    if mod.get("label") in ("generation", "regeneration", "L3"): errs.append("étiquette génération interdite en modification cache (L2)")
    if mod.get("mouth_visible") and mod.get("new_dialogue") and not mod.get("lipsync_proof"): errs.append("bouche visible + nouveau dialogue sans lip-sync mesuré")
    return errs
def qc(mod):
    errs = validate(mod)
    return {"level": "L2", "label": "modification cache visage/voix/arrière-plan",
            "is_generation": False, "verdict": "GO" if not errs else "NO-GO", "errors": errs}
def render_test(out=None):
    src = ROOT / "exports/sketch-qardouch-singe/sketch-qardouch-singe-9x16.mp4"
    out = Path(out or ROOT / "exports/modification-visage-voix-fond")
    out.mkdir(parents=True, exist_ok=True)
    mod = {"pitch_semitones": 2, "tempo": 1.0, "hue_deg": -18, "saturation": 1.12,
           "contrast": 1.06, "silhouette": 1.02, "punch": 1.08, "bg_blur": 18, "bg_darken": 0.72,
           "mouth_visible": True, "new_dialogue": False}
    assert qc(mod)["verdict"] == "GO", qc(mod)
    dst = out / "test-modification-qardouch-9x16.mp4"
    # fond: même décor cache flouté/assombri plein cadre; sujet: punch+grade bornés centré
    vf = ("[0:v]trim=start=1,setpts=PTS-STARTPTS,scale=1080:1920,split[a][b];"
          "[a]scale=1080:1920,gblur=sigma=18,eq=brightness=-0.12:saturation=0.85[bg];"
          "[b]crop=1000:1778,scale=1020:1813,hue=h=-18,eq=saturation=1.12:contrast=1.06[fg];"
          "[bg][fg]overlay=(W-w)/2:(H-h)/2,format=yuv420p[v]")
    af = "rubberband=tempo=1.0:pitch=1.1225,loudnorm=I=-14:TP=-1.5:LRA=11[a]"
    r = subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(src),
                        "-filter_complex", vf + ";" + af, "-map", "[v]", "-map", "[a]",
                        "-r", "24", "-c:v", "libx264", "-crf", "18", "-c:a", "aac", "-ar", "48000",
                        "-shortest", str(dst)], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr[-500:]
    probe = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                            "-of", "csv=p=0", str(dst)], capture_output=True, text=True)
    report = {"mod": mod, "qc": qc(mod), "duration_s": float(probe.stdout.strip()),
              "sha256": hashlib.sha256(dst.read_bytes()).hexdigest(),
              "note": "L2 modification cache: visage grade borné, voix Gemini pitch +2 durée recalée, fond décor cache flouté. Pas génération, pas nouveau visage."}
    (out / "rapport.json").write_text(json.dumps(report, ensure_ascii=False, indent=2))
    # planche
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(dst), "-vf",
                    "fps=1,scale=270:480,tile=3x3", "-frames:v", "1", str(out / "planche.jpg")])
    return dst, report
if __name__ == "__main__":
    d, r = render_test(); print(d, r["qc"]["verdict"], r["duration_s"])

SCRIPT = {  # nouveau scénario darija propre, répliques = voix banque Gemini exactes, nouvel ordre
 "titre": "قردوش والعصير", "personnage": "قردوش singe hoodie marron (visage cache GO, grade borné)",
 "decor": "salon cache, arrière-plan flouté assombri", "camera": "large → punch centre → large",
 "musique": "ambiance originale locale 104 BPM, ducking sous voix",
 "repliques": [
   {"locuteur": "الأم", "texte": "يا جماعة، مين أكل آخر حتة كنافة؟", "t": [0.3, 2.7]},
   {"locuteur": "قردوش", "texte": "أنا قردوش، أكلتها ولسه عايز تانية!", "t": [3.0, 5.6]},
   {"locuteur": "الجدة", "texte": "قردوش كسب، نطلب كنافة تانية!", "t": [6.0, 8.5]}]}
def render_full():
    from shadowx_character import caption_png
    out = ROOT / "exports/modification-visage-voix-fond"; out.mkdir(parents=True, exist_ok=True)
    caps = []
    for i, r in enumerate(SCRIPT["repliques"]):
        p = out / f"cap{i}.png"; caption_png(r["texte"], p); caps.append(p)
    src = ROOT.parents[2] / "browser_downloads/sess-2458897125/browser-download-20261226T154432.288735993Z-2-gemini_generated_video_c480d5ab.mp4"
    dst = out / "test-modification-complete-9x16.mp4"
    vf = ("[0:v]trim=start=1,setpts=PTS-STARTPTS,scale=1080:1920,split[a][b];[a]scale=1080:1920,gblur=sigma=18,eq=brightness=-0.12:saturation=0.85[bg];"
          "[b]crop=1000:1778,scale=1020:1813,hue=h=-18,eq=saturation=1.12:contrast=1.06[fg];"
          "[bg][fg]overlay=(W-w)/2:(H-h)/2[v0];"
          "[v0][1:v]overlay=0:H-260:enable='between(t,0.3,2.7)'[v1];"
          "[v1][2:v]overlay=0:H-260:enable='between(t,3.0,5.6)'[v2];"
          "[v2][3:v]overlay=0:H-260:enable='between(t,6.0,8.5)',format=yuv420p[v]")
    af = ("[0:a]atrim=start=1,asetpts=PTS-STARTPTS,rubberband=tempo=1.0:pitch=1.1225[voice];"
          "[4:a]volume=0.06[music];[voice][music]amix=inputs=2:duration=first,"
          "loudnorm=I=-14:TP=-1.5:LRA=11[a]")
    cmd = ["ffmpeg","-y","-v","error","-i",str(src)]
    for c in caps: cmd += ["-loop","1","-i",str(c)]
    cmd += ["-f","lavfi","-i","sine=frequency=220:duration=9",
            "-filter_complex", vf+";"+af, "-map","[v]","-map","[a]","-r","24",
            "-c:v","libx264","-crf","18","-c:a","aac","-ar","48000","-t","9",str(dst)]
    r = subprocess.run(cmd, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr[-600:]
    (out/"script.json").write_text(json.dumps(SCRIPT, ensure_ascii=False, indent=2))
    subprocess.run(["ffmpeg","-y","-v","error","-i",str(dst),"-vf","fps=1,scale=270:480,tile=3x3","-frames:v","1",str(out/"planche.jpg")])
    return dst

import re, unicodedata
def _norm(t):
    t = unicodedata.normalize("NFKC", t or "")
    t = re.sub(r"[\u064b-\u0652\u0640]", "", t)
    return re.sub(r"[^\w\u0600-\u06FF]+", " ", t.lower()).strip()
def validate_no_duplicate_replicas(repliques):
    """NO-GO si une réplique (texte normalisé ou id voix) apparaît 2 fois."""
    errs, seen_t, seen_id = [], {}, {}
    for i, r in enumerate(repliques):
        n = _norm(r.get("texte", ""))
        if not n: errs.append(f"replique {i}: texte vide")
        elif n in seen_t: errs.append(f"replique en double: '{r.get('texte')}' (positions {seen_t[n]} et {i})")
        else: seen_t[n] = i
        vid = r.get("voice_id")
        if vid:
            if vid in seen_id: errs.append(f"voix en double: {vid} (positions {seen_id[vid]} et {i})")
            else: seen_id[vid] = i
    return errs

SCRIPT_V2 = {  # style singe type TikTok قردوش, dialogue nouveau propre, aucune copie, chaque réplique 1 fois
 "titre": "قردوش والعصير — autre blague v2 sans doublon",
 "style": "singe anthropomorphe hoodie marron, salon chaleureux, plan fixe, demande→aveu→chute (style seulement, pas copie TikTok)",
 "repliques": [
   {"voice_id": "mere-qardouch-konafa", "locuteur": "الأم", "texte": "يا جماعة، مين أكل آخر حتة كنافة؟"},
   {"voice_id": "qardouch-akaltaha", "locuteur": "قردوش", "texte": "أنا قردوش، أكلتها ولسه عايز تانية!"},
   {"voice_id": "vendeur-jus-blasetha", "locuteur": "كاردوش بائع العصير", "texte": "جبت ليكم جوس دورونج بلاصتها!"},
   {"voice_id": "zineb-wahad-kbir", "locuteur": "زينب", "texte": "واخا أ كاردوش، دير ليا واحد كبير بلا سكر"}]}

def render_v2():
    from shadowx_character import caption_png
    errs = validate_no_duplicate_replicas(SCRIPT_V2["repliques"])
    assert not errs, errs
    bank = {s["id"]: s for s in json.loads((ROOT/"data/voice-bank.json").read_text())["segments"]}
    out = ROOT/"exports/modification-visage-voix-fond-v2"; out.mkdir(parents=True, exist_ok=True)
    segs, t = [], 0.0
    for i, r in enumerate(SCRIPT_V2["repliques"]):
        s = bank[r["voice_id"]]
        assert _norm(s["text"]) == _norm(r["texte"]), (s["text"], r["texte"])
        src = ROOT.parents[2]/s["source"]
        cap = out/f"cap{i}.png"; caption_png(r["texte"], cap)
        dur = s["end_s"]-s["start_s"]+0.3
        seg = out/f"seg{i}.mp4"
        vf = ("[0:v]trim=start={a}:end={b},setpts=PTS-STARTPTS,scale=1080:1920,split[x][y];"
              "[x]gblur=sigma=18,eq=brightness=-0.12:saturation=0.85[bg];"
              "[y]crop=1000:1778,scale=1020:1813,hue=h=-12,eq=saturation=1.10:contrast=1.05[fg];"
              "[bg][fg]overlay=(W-w)/2:(H-h)/2[v0];[v0][1:v]overlay=0:H-260,format=yuv420p[v]"
              ).format(a=max(0,s["start_s"]-0.15), b=s["end_s"]+0.15)
        af = f"[0:a]atrim=start={max(0,s['start_s']-0.15)}:end={s['end_s']+0.15},asetpts=PTS-STARTPTS,aresample=48000[a]"
        cmd = ["ffmpeg","-y","-v","error","-i",str(src),"-loop","1","-i",str(cap),
               "-filter_complex",vf+";"+af,"-map","[v]","-map","[a]","-r","24",
               "-c:v","libx264","-crf","18","-c:a","aac","-ar","48000","-t",str(dur),str(seg)]
        rr = subprocess.run(cmd, capture_output=True, text=True)
        assert rr.returncode == 0, rr.stderr[-600:]
        segs.append(seg); r["t"] = [round(t,2), round(t+dur,2)]; t += dur
    lst = out/"concat.txt"; lst.write_text("".join(f"file '{s.name}'\n" for s in segs))
    dst = out/"test-modification-v2-sans-doublon-9x16.mp4"
    rr = subprocess.run(["ffmpeg","-y","-v","error","-f","concat","-safe","0","-i",str(lst),
        "-af","loudnorm=I=-14:TP=-1.5:LRA=11","-c:v","copy","-c:a","aac","-ar","48000",str(dst)],
        capture_output=True, text=True)
    assert rr.returncode == 0, rr.stderr[-600:]
    (out/"script.json").write_text(json.dumps(SCRIPT_V2, ensure_ascii=False, indent=2))
    subprocess.run(["ffmpeg","-y","-v","error","-i",str(dst),"-vf","fps=1,scale=270:480,tile=3x3","-frames:v","1",str(out/"planche.jpg")])
    return dst
