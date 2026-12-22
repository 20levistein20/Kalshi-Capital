#!/usr/bin/env python3
"""CROSSTENOR-606: sizes behind the positive-net same-strike packages, no fit gate (read-only). Usage: python3 research/notes/crosstenor606_positive_frames.py"""
import glob,gzip,json,sys,os
ROOT=os.path.abspath(os.path.join(os.path.dirname(__file__),"..",".."));sys.path.insert(0,ROOT)
from engine.fees import fee as kfee
PAIR={'KXBRENTHIGHM':'KXBRENTMON','KXBRENTLOWM':'KXBRENTMON','KXGOLDHIGHM':'KXGOLDMON','KXNATGASLOWM':'KXNATGASMON','KXNATGASHIGHM':'KXNATGASMON','KXCOPPERLOWM':'KXCOPPERMON'}
out=[]
for f in sorted(glob.glob(os.path.join(ROOT,'data/snaps/*/*.json.gz'))):
    d=json.load(gzip.open(f)); mk=d['markets']
    for p in mk:
        if p['series'] not in PAIR or '31DEC26' not in p['id'] or p.get('yb') is None or p.get('ya') is None: continue
        high=p['series'].endswith('HIGHM'); K=p['strike']['floor'] if high else p['strike']['cap']
        for t in mk:
            if t['series']==PAIR[p['series']] and '26DEC3117' in t['id'] and t.get('yb') is not None and t.get('ya') is not None and abs(t['strike']['floor']/K-1)<=0.0015:
                fe=lambda m,px,q:kfee({},m,px,q)/10
                if high:
                    A=1-((1-p['yb'])+2*t['ya'])-fe(p,1-p['yb'],10)-fe(t,t['ya'],20); B=2-(p['ya']+2*(1-t['yb']))-fe(p,p['ya'],10)-fe(t,1-t['yb'],20)
                    sA=min(p['ybs'] or 0,t['yas'] or 0); sB=min(p['yas'] or 0,t['ybs'] or 0)
                else:
                    A=1-((1-p['yb'])+2*(1-t['yb']))-fe(p,1-p['yb'],10)-fe(t,1-t['yb'],20); B=2-(p['ya']+2*t['ya'])-fe(p,p['ya'],10)-fe(t,t['ya'],20)
                    sA=min(p['ybs'] or 0,t['ybs'] or 0); sB=min(p['yas'] or 0,t['yas'] or 0)
                out.append((d['ts'],p['id'][2:],A,sA,B,sB))
print('rows',len(out))
for lab,i,j in (('A',2,3),('B',4,5)):
    pos=[r for r in out if r[i]>0]
    print(lab,'positive-net frames',len(pos),'by market:',{m:sum(1 for r in pos if r[1]==m) for m in {r[1] for r in pos}})
    for r in sorted(pos,key=lambda r:-r[i])[:6]: print('  ts %.0f %-30s net %+.3f  top-of-book size (min of the two legs) %.1f'%(r[0],r[1],r[i],r[j]))
    print('  of positives, frames with displayed size >=10:',sum(1 for r in pos if r[j]>=10),' >=1c net and size>=10:',sum(1 for r in pos if r[j]>=10 and r[i]>=0.01))
