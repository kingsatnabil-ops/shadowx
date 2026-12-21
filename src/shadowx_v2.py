#!/usr/bin/env python3
"""ShadowX recadré (Claude/Build/ChatGPT, 21 déc. 2026) — local, gratuit, rien publié.
1) Clé canonique : hash(entrée normalisée+opération+paramètres+version modèle)
   Seuls appels déterministes rejouables servis ; reste = ombre/refus.
2) Hit rate mesuré : journal lookups, hit pondéré temps/coût, seuils arrêt écrits.
3) Ingestion vidéos libres légale : registre droits obligatoire, refus sans licence.
4) Agents transparents : mémoïsation runtime, agent ne dépose pas volontairement.
5) Plan 5 masters propres : voir MASTERS-PROPRES.md
Commandes: key, lookup, hit-stats, ingest-free, agent-call, demo
"""
import argparse, hashlib, json, os, re, tempfile, time, unicodedata
from pathlib import Path
HERE=Path(__file__).resolve().parent; DATA=(HERE.parent if HERE.name=='src' else HERE)/'data'
LOOKUPS=DATA/'lookups.jsonl'; RIGHTS=DATA/'rights-registry.json'; MEMO=DATA/'agent-memo.json'
DEMO_SESSIONS={'s0','s1','agent:agent-demo','demo-analyse','agent:cli-demo'}
MODEL_VERSION="shadowx-v2-2026-12-21"
PURE_OPS={"personalize","preview","search","stats","key"}
def norm(s):
    s=unicodedata.normalize('NFKD',str(s).lower()); s=''.join(c for c in s if not unicodedata.combining(c))
    return re.sub(r'\s+',' ',re.sub(r'[^a-z0-9 ]',' ',s)).strip()
def canonical_key(op,inputs,params=None,model=MODEL_VERSION):
    payload={"op":str(op).strip().lower(),"inputs":{k:norm(v) for k,v in sorted(inputs.items())},
             "params":params or {},"model":model}
    raw=json.dumps(payload,sort_keys=True,ensure_ascii=False).encode()
    return hashlib.sha256(raw).hexdigest(),payload
def classify(op):
    return "pure" if str(op).strip().lower() in PURE_OPS else "nondeterministic_refuse_by_default"
def _env_of(rec):
    """Environnement d'un lookup. Les anciennes lignes sans champ env sont
    classées démo si leur session est une session de démo connue : les
    démos ne doivent jamais gonfler le hit de production."""
    env=str(rec.get("env") or "").strip().lower()
    if env in {"demo","production"}: return env
    sess=str(rec.get("session") or "")
    return "demo" if sess in DEMO_SESSIONS or sess.startswith("demo") else "production"
def lookup(op,query,hit,seconds_saved=0,cost_saved_eur=0,session="local",env="production",lookups_path=None):
    if env not in {"demo","production"}: raise ValueError(f"env invalide: {env}")
    key,_=canonical_key(op,{"q":query})
    served=bool(hit and classify(op)=="pure")
    rec={"ts":time.time(),"op":op,"class":classify(op),"key":key,"hit":bool(hit),
         "seconds_saved":seconds_saved if served else 0,
         "cost_saved_eur":cost_saved_eur if served else 0,
         "session":session,"env":env,"served":served}
    path=Path(lookups_path) if lookups_path else LOOKUPS
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('a',encoding='utf-8') as f: f.write(json.dumps(rec,ensure_ascii=False)+"\n")
    return rec
def _stats_rows(rows,malformed=0):
    n=len(rows); hits=sum(bool(r["hit"]) for r in rows); served=sum(bool(r["served"]) for r in rows)
    sec=sum(r.get("seconds_saved",0) or 0 for r in rows if r.get("served"))
    total=sec+(n-hits)*60
    return {"lookups":n,"malformed_lookups":malformed,"hits":hits,"served":served,
            "hit_rate_pct":round(100*hits/n,1) if n else 0,
            "weighted_hit_pct":round(100*sec/total,1) if total else 0,
            "seconds_saved":sec,"minutes_saved":round(sec/60,1),
            "sessions":len({r.get("session") for r in rows})}
def hit_stats(env="production",lookups_path=None):
    """Hit de PRODUCTION par défaut ; les démos sont rapportées à part
    (by_env) et n'entrent jamais dans le pondéré production."""
    if env not in {"demo","production","all"}: raise ValueError(f"env invalide: {env}")
    rows, malformed = [], 0
    path=Path(lookups_path) if lookups_path else LOOKUPS
    if path.exists():
        for l in path.read_text(encoding='utf-8').splitlines():
            if not l.strip(): continue
            try:
                r=json.loads(l)
                if not isinstance(r,dict) or "hit" not in r or "served" not in r: raise ValueError
                rows.append(r)
            except Exception: malformed += 1
    by_env={e:_stats_rows([r for r in rows if _env_of(r)==e]) for e in ("production","demo")}
    sel=rows if env=="all" else [r for r in rows if _env_of(r)==env]
    out=_stats_rows(sel,malformed)
    out.update({"env":env,"by_env":by_env,
            "thresholds":{"stop_if":"weighted<15% et <30min/10j (150 lookups,8 sessions,10j,25 hits min)",
                          "continue_if":"weighted>=30%, >=40% inter-session, >=1h/2sem, 0 divergence"},
            "gpu_equivalent":"0 démontré sans hit production mesuré; hits/jour/123 = xRTX4090 évitée (ChatGPT)"})
    return out
ALLOWED_LICENSES={"pexels","pixabay","wikimedia-cc0","cc0","cc-by","own","consentement-ecrit"}
def ingest_free(path,source,license_,url="",consent=False,snapshot=False,sublicense=False):
    lic=norm(license_).replace(' ','-')
    if lic not in ALLOWED_LICENSES: raise SystemExit(f"REFUS licence non autorisée: {license_} (autorisées {sorted(ALLOWED_LICENSES)})")
    if lic=="consentement-ecrit" and not consent: raise SystemExit("REFUS consentement écrit manquant")
    if lic in {"pexels","pixabay","wikimedia-cc0"} and not (snapshot and sublicense):
        raise SystemExit(f"REFUS {lic}: snapshot licence + sous-licence explicite requis (aligné shadowx_rights)")
    p=Path(path)
    if not p.exists(): raise SystemExit(f"fichier absent {p}")
    sha=hashlib.sha256(p.read_bytes()).hexdigest()
    reg=json.loads(RIGHTS.read_text(encoding='utf-8')) if RIGHTS.exists() else []
    if any(isinstance(r,dict) and r.get("sha256")==sha for r in reg): return {"dedup":True,"sha256":sha}
    rec={"file":p.name,"sha256":sha,"source":source,"license":lic,"url":url,"consent":consent,"ts":time.time()}
    reg.append(rec); RIGHTS.write_text(json.dumps(reg,ensure_ascii=False,indent=2),encoding='utf-8')
    return {"ingested":rec,"registry_size":len(reg)}
def _load_memo(memo_path=None):
    path=Path(memo_path) if memo_path else MEMO
    if not path.exists(): return {}
    try:
        d=json.loads(path.read_text(encoding='utf-8'))
        return d if isinstance(d,dict) else {}
    except Exception: return {}
def _save_memo(memo,memo_path=None):
    path=Path(memo_path) if memo_path else MEMO
    path.parent.mkdir(parents=True,exist_ok=True)
    fd,tmp=tempfile.mkstemp(dir=str(path.parent),prefix=".memo-",suffix=".tmp")
    try:
        with os.fdopen(fd,'w',encoding='utf-8') as f:
            f.write(json.dumps(memo,ensure_ascii=False,indent=2,sort_keys=True))
        os.replace(tmp,path)
    except Exception:
        try: os.unlink(tmp)
        except OSError: pass
        raise
_MISSING=object()
def agent_call(agent,op,query,result=_MISSING,params=None,env="production",
               memo_path=None,lookups_path=None,seconds_saved=60):
    """Mémoïsation transparente RÉELLE : le résultat d'un appel pur est
    stocké adressé par clé canonique (data/agent-memo.json, privé local).
    1er appel avec result=... (ou callable sans argument) : miss, calcul
    par l'appelant, résultat stocké. Appel identique suivant : hit, le
    résultat stocké est servi sans recalcul. Sans result sur un miss :
    needs_compute=True, rien n'est inventé ni journalisé comme hit."""
    key,_=canonical_key(op,{"q":query},params=params)
    if classify(op)!="pure":
        lookup(op,query,False,session=f"agent:{agent}",env=env,lookups_path=lookups_path)
        return {"agent":agent,"transparent":True,"hit":False,"served_from_cache":False,
                "refused":"nondeterministic_refuse_by_default","key":key[:16]}
    memo=_load_memo(memo_path)
    entry=memo.get(key)
    if entry is not None:
        entry["hits"]=int(entry.get("hits",0))+1; entry["last_hit_at"]=time.time()
        memo[key]=entry; _save_memo(memo,memo_path)
        lookup(op,query,True,seconds_saved=seconds_saved,session=f"agent:{agent}",
               env=env,lookups_path=lookups_path)
        return {"agent":agent,"transparent":True,"hit":True,"served_from_cache":True,
                "result":entry["result"],"key":key[:16],"memo_hits":entry["hits"]}
    if result is _MISSING:
        lookup(op,query,False,session=f"agent:{agent}",env=env,lookups_path=lookups_path)
        return {"agent":agent,"transparent":True,"hit":False,"served_from_cache":False,
                "needs_compute":True,"key":key[:16],
                "note":"miss : fournir result=... au prochain appel pour mémoïser"}
    value=result() if callable(result) else result
    json.dumps(value)  # résultat doit être sérialisable, sinon erreur claire
    memo[key]={"result":value,"op":str(op).strip().lower(),"query_norm":norm(query),
               "params":params or {},"model":MODEL_VERSION,"stored_at":time.time(),
               "stored_by_agent":str(agent),"hits":0,"last_hit_at":None}
    _save_memo(memo,memo_path)
    lookup(op,query,False,session=f"agent:{agent}",env=env,lookups_path=lookups_path)
    return {"agent":agent,"transparent":True,"hit":False,"served_from_cache":False,
            "stored":True,"result":value,"key":key[:16]}
def demo():
    print(json.dumps({"key":canonical_key("personalize",{"q":"Collier Tennis 24,99€"})[0][:16],
      "same_key_accent":canonical_key("personalize",{"q":"collier tennis 24 99"})[0]==canonical_key("personalize",{"q":"Collier Tennis 24,99€"})[0]},ensure_ascii=False))
    for i,(q,h) in enumerate([("collier tennis",True),("collier initiale",True),("nouveau produit inconnu",False),("bracelet tennis",True)]):
        lookup("personalize",q,h,seconds_saved=60,session=f"s{i%2}",env="demo")
    print(json.dumps(agent_call("agent-demo","personalize","collier tennis",result={"template":"collier-tennis"},env="demo"),ensure_ascii=False))
    print(json.dumps(agent_call("agent-demo","personalize","collier tennis",env="demo"),ensure_ascii=False))
    print(json.dumps(hit_stats(),ensure_ascii=False,indent=2))
if __name__=="__main__":
    ap=argparse.ArgumentParser(); sub=ap.add_subparsers(dest="cmd",required=True)
    for c in ["key","lookup","agent-call"]:
        s=sub.add_parser(c); s.add_argument("op"); s.add_argument("query"); s.add_argument("--env",default="production",choices=["production","demo"])
        if c=="lookup": s.add_argument("--hit",action="store_true")
        if c=="agent-call": s.add_argument("--result-json",default=None,help="résultat JSON à mémoïser sur miss")
    hs=sub.add_parser("hit-stats"); hs.add_argument("--env",default="production",choices=["production","demo","all"]); sub.add_parser("demo")
    s=sub.add_parser("ingest-free"); s.add_argument("path"); s.add_argument("--source",required=True); s.add_argument("--license",required=True); s.add_argument("--url",default=""); s.add_argument("--consent",action="store_true"); s.add_argument("--snapshot",action="store_true"); s.add_argument("--sublicense",action="store_true")
    a=ap.parse_args()
    if a.cmd=="key": print(canonical_key(a.op,{"q":a.query})[0])
    elif a.cmd=="lookup": print(json.dumps(lookup(a.op,a.query,a.hit,60,env=a.env),ensure_ascii=False))
    elif a.cmd=="agent-call":
        kw={} if a.result_json is None else {"result":json.loads(a.result_json)}
        print(json.dumps(agent_call("cli",a.op,a.query,env=a.env,**kw),ensure_ascii=False))
    elif a.cmd=="hit-stats": print(json.dumps(hit_stats(a.env),ensure_ascii=False,indent=2))
    elif a.cmd=="ingest-free": print(json.dumps(ingest_free(a.path,a.source,a.license,a.url,a.consent,a.snapshot,a.sublicense),ensure_ascii=False))
    elif a.cmd=="demo": demo()
