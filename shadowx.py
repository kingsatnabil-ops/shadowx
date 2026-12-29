#!/usr/bin/env python3
"""ShadowX autonome local — CacheX. Rien publié, 0 dépense par défaut.
Commandes:
  list                         catalogue 29 templates + clips
  search "bijou tennis"        trouve template cache (hit = coût GPU 0)
  personalize --template ecom-27-collier-tennis-eclat --brand Hivernia \
      --title "Collier tennis" --price "24,99 €" --old-price "34,99 €" \
      --photo ../assets/bijoux-etrennes-hivernia/collier-tennis.webp \
      --color "#7C2D4E" --out exports/demo.mp4
  preview exports/demo.mp4     frame JPG de contrôle
  ingest nouveau.mp4 --id mon-template --title "..." --prompt "..."
                               ajoute au cache (dédup SHA-256), réutilisable
  stats                        compteurs croissance + top templates
  job job.json                 exécute un job JSON complet
Croissance : chaque personalize/job/ingest ingère l'export au cache
(clip+prompt+variante, dédup SHA-256, stats) — ShadowX grandit après
chaque utilisation, réutilisation future coût GPU 0. --no-grow pour sauter.
Pipeline miss (pas de hit): Gemini/Flow (solde existant, prompt+photos),
Wan 2.2 Colab gratuit, ou montage local photos réelles. Aucun achat auto.
"""
import argparse, json, subprocess, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import shadowx_growth as growth
import shadowx_share as share
HERE=Path(__file__).resolve().parent; ROOT=HERE.parent if HERE.name=='src' else HERE; CACHE=ROOT if HERE.name=='src' else HERE.parent
INDEX=ROOT/'data/index.json'
CLIPMAP={}  # id template -> fichier clip quand il existe
for p in (CACHE/'clips').glob('*.mp4'):
    CLIPMAP[p.stem]=p

def load(): return json.loads(INDEX.read_text(encoding='utf-8'))
def probe(p):
    r=subprocess.run(['ffprobe','-v','error','-show_entries','stream=codec_type,width,height','-show_entries','format=duration,size','-of','json',str(p)],capture_output=True,text=True)
    if r.returncode: raise SystemExit(f'ffprobe échec {p}: {r.stderr[-500:]}')
    return json.loads(r.stdout)
def find_clip(tid):
    # correspondance souple id catalogue -> nom de fichier
    for stem,p in CLIPMAP.items():
        if tid in stem or stem.split('-apercu')[0].endswith(tid.split('-')[-1]):
            pass
    exact={'ecom-bijoux-etrennes-20s':'ecom-25-bijoux-etrennes-20s',
           'ecom-26-bijou-initiale-hook':'ecom-26-bijou-initiale-hook-apercu-5s',
           'ecom-27-collier-tennis-eclat':'ecom-27-collier-tennis-eclat-apercu-5s',
           'ecom-28-bracelet-tennis-assorti':'ecom-28-bracelet-tennis-assorti-apercu-5s',
           'ecom-29-bijoux-etrennes-cta':'ecom-29-bijoux-etrennes-cta-apercu-5s'}
    if tid in exact: return CACHE/'clips'/(exact[tid]+'.mp4')
    if tid in CLIPMAP: return CLIPMAP[tid]
    raise SystemExit(f'Pas de clip local pour {tid} (prompt prêt: génération Gemini/Wan/local requise)')

def personalize(a):
    src=find_clip(a.template) if not a.input else Path(a.input)
    out=Path(a.out); out.parent.mkdir(parents=True,exist_ok=True)
    # Valeurs explicites même vides : les défauts démo de personalize_demo.py
    # (prix barré 16,90 €, -25%, example.com, sous-titre AR resto) ne doivent
    # jamais fuiter dans un export client.
    cmd=[sys.executable,str(CACHE/'personalize_demo.py'),'--input',str(src),'--output',str(out),
         '--brand',a.brand,'--title',a.title,'--price',a.price,'--color',a.color,
         '--format',a.format,'--safe-bottom','0.92','--phone',a.phone,'--whatsapp',a.whatsapp,
         '--subtitle-fr',a.subtitle,'--subtitle-ar','','--qr-url','',
         '--old-price',a.old_price,'--promo',a.promo]
    if a.photo: cmd+=['--photo',a.photo]
    if a.logo: cmd+=['--logo',a.logo]
    r=subprocess.run(cmd,capture_output=True,text=True)
    print(r.stdout);
    if r.returncode: print(r.stderr[-1500:],file=sys.stderr); raise SystemExit(1)
    preview(out)
    if not getattr(a,'no_grow',False):  # ShadowX grandit après chaque utilisation
        rep=growth.record_use(out,parent_template=getattr(a,'template_id','') or a.template,
            prompt=getattr(a,'prompt',''),title=a.title,source='personalize',
            variant={'brand':a.brand,'title':a.title,'price':a.price,
                     'old_price':a.old_price,'promo':a.promo,'color':a.color,
                     'format':a.format,'subtitle':a.subtitle,
                     'photo':a.photo,'logo':a.logo})
        print(json.dumps({'growth':rep},ensure_ascii=False))
    return out

def preview(mp4):
    mp4=Path(mp4); jpg=HERE/'previews'/(mp4.stem+'.jpg'); jpg.parent.mkdir(exist_ok=True)
    r=subprocess.run(['ffmpeg','-y','-v','error','-ss','1','-i',str(mp4),'-frames:v','1',str(jpg)],capture_output=True,text=True)
    if r.returncode: raise SystemExit(r.stderr[-500:])
    print(json.dumps({'preview':str(jpg),'mp4':str(mp4),'probe':probe(mp4)},ensure_ascii=False))
    return jpg

def main():
    ap=argparse.ArgumentParser(); sub=ap.add_subparsers(dest='cmd',required=True)
    sub.add_parser('list')
    s=sub.add_parser('search'); s.add_argument('q')
    p=sub.add_parser('personalize')
    p.add_argument('--template',default='ecom-27-collier-tennis-eclat'); p.add_argument('--input',default='')
    p.add_argument('--brand',default='Hivernia'); p.add_argument('--title',default='Collier tennis')
    p.add_argument('--price',default='24,99 €'); p.add_argument('--old-price',default='')
    p.add_argument('--promo',default=''); p.add_argument('--color',default='#7C2D4E')
    p.add_argument('--photo',default=''); p.add_argument('--logo',default='')
    p.add_argument('--phone',default=''); p.add_argument('--whatsapp',default='')
    p.add_argument('--subtitle',default='Pour tes étrennes'); p.add_argument('--format',default='9:16')
    p.add_argument('--out',default=str(HERE/'exports/demo-shadowx.mp4'))
    p.add_argument('--template-id',default=''); p.add_argument('--prompt',default='')
    p.add_argument('--no-grow',action='store_true')
    pv=sub.add_parser('preview'); pv.add_argument('mp4')
    ig=sub.add_parser('ingest'); ig.add_argument('mp4'); ig.add_argument('--id',required=False,default='')
    ig.add_argument('--title',default=''); ig.add_argument('--prompt',default='')
    ig.add_argument('--keywords',default=''); ig.add_argument('--description',default='')
    sub.add_parser('stats')
    sh=sub.add_parser('share'); sh.add_argument('template'); sh.add_argument('--user',required=True)
    sh.add_argument('--consent',action='store_true'); sh.add_argument('--rights-attested',action='store_true')
    sh.add_argument('--clean-master',action='store_true')
    lc=sub.add_parser('list-common'); lc.add_argument('q',nargs='?',default='')
    ru=sub.add_parser('reuse-shared'); ru.add_argument('shared_id'); ru.add_argument('--user',required=True)
    ru.add_argument('--brand',required=True); ru.add_argument('--title',default='Produit')
    ru.add_argument('--price',required=True); ru.add_argument('--photo',default='')
    ru.add_argument('--color',default=''); ru.add_argument('--subtitle',default=''); ru.add_argument('--out',default='')
    rv=sub.add_parser('revoke-share'); rv.add_argument('shared_id'); rv.add_argument('--user',required=True)
    sub.add_parser('share-stats')
    j=sub.add_parser('job'); j.add_argument('json')
    a=ap.parse_args(); idx=load()
    if a.cmd=='list':
        print(f"ShadowX {idx['templates_count']} templates, {idx['clips_count']} clips, prix Build 29/79")
        for t in idx['templates']: print(t['id'],'|',t.get('title_fr',''))
    elif a.cmd=='search':
        q=a.q.lower(); hits=[t for t in idx['templates'] if q in json.dumps(t,ensure_ascii=False).lower() or any(w in json.dumps(t,ensure_ascii=False).lower() for w in q.split())]
        print(json.dumps([{'id':t['id'],'title':t.get('title_fr')} for t in hits[:10]],ensure_ascii=False,indent=2))
        print('HIT cache coût GPU 0' if hits else 'MISS: Gemini/Flow, Wan gratuit ou montage local')
    elif a.cmd=='personalize': personalize(a)
    elif a.cmd=='preview': preview(a.mp4)
    elif a.cmd=='stats':
        print(json.dumps(growth.stats(),ensure_ascii=False,indent=2))
    elif a.cmd=='ingest':
        rep=growth.record_use(a.mp4,parent_template=a.id,prompt=a.prompt,
                              title=a.title,source='ingest',
                              keywords=[k.strip() for k in a.keywords.split(',') if k.strip()],
                              description=a.description)
        print(json.dumps({'growth':rep},ensure_ascii=False,indent=2))
    elif a.cmd=='share':
        print(json.dumps(share.share(a.template,a.user,consent=a.consent,
            rights_attested=a.rights_attested,clean_master=a.clean_master),ensure_ascii=False,indent=2))
    elif a.cmd=='list-common':
        print(json.dumps(share.list_common(a.q),ensure_ascii=False,indent=2))
    elif a.cmd=='reuse-shared':
        print(json.dumps(share.reuse(a.shared_id,a.user,brand=a.brand,title=a.title,
            price=a.price,photo=a.photo,color=a.color,subtitle=a.subtitle,
            out=a.out or None),ensure_ascii=False,indent=2))
    elif a.cmd=='revoke-share':
        print(json.dumps(share.revoke(a.shared_id,a.user),ensure_ascii=False,indent=2))
    elif a.cmd=='share-stats':
        print(json.dumps(share.stats(),ensure_ascii=False,indent=2))
    elif a.cmd=='job':
        job=json.loads(Path(a.json).read_text())
        ns=argparse.Namespace(template=job.get('template',''),input=job.get('input',''),brand=job.get('brand',''),
            title=job.get('title',''),price=job.get('price',''),old_price=job.get('old_price',''),promo=job.get('promo',''),
            color=job.get('color','#7C2D4E'),photo=job.get('photo',''),logo=job.get('logo',''),phone=job.get('phone',''),
            whatsapp=job.get('whatsapp',''),subtitle=job.get('subtitle',''),format=job.get('format','9:16'),out=job.get('out',str(HERE/'exports/job.mp4')),
            template_id=job.get('template_id',''),prompt=job.get('prompt',''),no_grow=job.get('no_grow',False))
        personalize(ns)
if __name__=='__main__': main()
