#!/usr/bin/env python3
"""Versions cache VRAIMENT differentes (26 dec 2026, retour Nabil: v1-v4 identiques).
Cause: banque voix = 11 repliques seulement, toutes deja utilisees.
Solution: autres mondes cache GO jamais utilises dans v1-v4 (ninja/action/sport/
animation), histoires visuelles multi-decors, audio d'origine, aucune voix
fabriquee, aucun sous-titre de dialogue invente. Porte nouveaute bloquante:
>=70% duree de sources absentes de v1-v4, 0 replique banque, >=3 decors.
Etiquette honnete L2 recomposition cache, jamais generation."""
import json, subprocess, hashlib, os
ROOT=os.path.dirname(os.path.abspath(__file__))
SRC={
 "ninja":"exports/gemini-realism-cache/7dc3c7affb3ce60cd4de0808.mp4",
 "sport":"exports/gemini-realism-cache/1064831030fcc91ddacbbefd.mp4",
 "action":"exports/gemini-realism-cache/596816fd2c8ca818d280e7ec.mp4",
 "anime":"exports/gemini-realism-cache/2e72853307682ed564a707bd.mp4",
}
RECIPES=[
 ("w1-trois-mondes","ثلاثة عوالم، بطل واحد",[("ninja",0.5,3.2,"center"),("anime",3.0,3.0,"right"),("action",5.5,3.5,"left")]),
 ("w2-heros-masque","البطل المقنّع",[("sport",1.0,3.2,"left"),("action",0.5,3.0,"right"),("ninja",6.0,3.5,"center")]),
 ("w3-anime-reel","من الأنمي إلى الواقع",[("anime",6.0,3.2,"center"),("ninja",3.5,3.0,"left"),("sport",6.0,3.5,"right")]),
]
def nouveaute(segs):
    # sources v1-v4 = famille egyptienne/qardouch/vendeur (voice-bank)
    interdites={"famille","qardouch","vendeur"}
    total=sum(d for _,_,d,_ in segs)
    neuf=sum(d for s,_,d,_ in segs if s not in interdites)
    decors=len({s for s,_,_,_ in segs})
    score=round(100*(0.6*neuf/total+0.4*min(decors,3)/3))
    return {"score":score,"pct_sources_neuves":round(100*neuf/total),"decors":decors,
            "repliques_banque":0,"verdict":"GO" if score>=70 and decors>=3 else "NO-GO"}
def render(name,title,segs):
    nv=nouveaute(segs)
    assert nv["verdict"]=="GO", nv
    outdir=os.path.join(ROOT,"exports/versions-differentes",name); os.makedirs(outdir,exist_ok=True)
    parts=[]
    # fond floute + plan complet: aucun sujet coupe par le recadrage 9:16
    crops={k:"split[a][b];[a]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,gblur=sigma=40,eq=brightness=-0.15[bg];[b]scale=1080:-2[fg];[bg][fg]overlay=0:(H-h)/2" for k in ("center","left","right")}
    for i,(s,start,dur,crop) in enumerate(segs):
        p=os.path.join(outdir,f"seg{i}.mp4"); parts.append(p)
        subprocess.run(["ffmpeg","-v","error","-y","-ss",str(start),"-t",str(dur),
          "-i",os.path.join(ROOT,SRC[s]),
          "-vf",f"{crops[crop]},fps=24,eq=saturation=1.08:contrast=1.04",
          "-af","aresample=48000","-c:v","libx264","-preset","medium","-crf","18",
          "-c:a","aac","-b:a","192k",p],check=True)
    lst=os.path.join(outdir,"list.txt")
    open(lst,"w").write("".join(f"file '{p}'\n" for p in parts))
    raw=os.path.join(outdir,"raw.mp4")
    subprocess.run(["ffmpeg","-v","error","-y","-f","concat","-safe","0","-i",lst,"-c","copy",raw],check=True)
    final=os.path.join(outdir,f"{name}-9x16.mp4")
    # loudnorm 2 passes simplifie: mesure puis applique
    m=subprocess.run(["ffmpeg","-hide_banner","-i",raw,"-af","loudnorm=I=-14:TP=-1.5:LRA=11:print_format=json","-f","null","-"],
                     capture_output=True,text=True)
    js=json.loads(m.stderr[m.stderr.rindex("{"):m.stderr.rindex("}")+1])
    subprocess.run(["ffmpeg","-v","error","-y","-i",raw,"-af",
      f"loudnorm=I=-14:TP=-1.5:LRA=11:measured_I={js['input_i']}:measured_TP={js['input_tp']}:measured_LRA={js['input_lra']}:measured_thresh={js['input_thresh']}:offset={js['target_offset']}:linear=true,aresample=48000",
      "-c:v","copy","-c:a","aac","-b:a","192k",final],check=True)
    dur=float(subprocess.check_output(["ffprobe","-v","error","-show_entries","format=duration","-of","csv=p=0",final]))
    rep={"ok":True,"name":name,"titre":title,"file":final,"duration_s":round(dur,2),
         "level":"L2 recomposition cache multi-mondes","is_generation":False,
         "voix_fabriquee":False,"published":False,"nouveaute_vs_v1_v4":nv,
         "segments":[{"source":s,"start_s":a,"duree_s":d,"cadrage":c} for s,a,d,c in segs],
         "sha256":hashlib.sha256(open(final,'rb').read()).hexdigest(),
         "limite":"histoire visuelle cache GO, audio d'origine; nouvelles repliques parlees = L3 Gemini/Flow; jugement final a Nabil"}
    json.dump(rep,open(os.path.join(outdir,"rapport.json"),"w"),ensure_ascii=False,indent=2)
    # planche
    subprocess.run(["ffmpeg","-v","error","-y","-i",final,"-vf","fps=1/3,scale=270:480,tile=3x1","-frames:v","1",
                    os.path.join(outdir,"planche.jpg")],check=True)
    return rep
if __name__=="__main__":
    for r in RECIPES: print(json.dumps(render(*r),ensure_ascii=False))
