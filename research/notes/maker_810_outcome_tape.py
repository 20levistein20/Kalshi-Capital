"""MAKER-810 support: settled-outcome P&L of the recorded trade tape by subject-day (read-only; prints only).
Run from repo root: python3 -I research/notes/maker_810_outcome_tape.py
Taker view: a print {side:'yes'} = taker bought YES at yp; {side:'no'} = taker bought NO at 1-yp.
Maker view = minus taker (maker fee 0 on these series; taker fee not charged to the maker).
Outcomes: ledger settled.json + episodes settlement.json + public get_market results saved in research/notes
(settled_*.json for 12-21, *.connector-rungs.json for 12-22/23, 806 fixture), extended by monotonicity of 'above K'.
"""
import glob, gzip, json, re, math, collections
from datetime import datetime, timezone
N='research/notes/'
out={}
def put(t,v):
    if t in out and out[t]!=v: print('CONFLICT',t,out[t],v)
    out[t]=v
for k,v in json.load(open('data/meta/settled.json')).items(): put(k.split(':',1)[-1],int(round(v[0])))
for f in glob.glob('data/episodes/*/settlement.json'):
    for k,v in json.load(open(f)).items(): put(k,int(round(v)))
for f in glob.glob(N+'p8-settled-rungs-2026-12-22/settled_*.json'):
    for r in json.load(open(f)):
        if r.get('result') in ('yes','no'): put(r['ticker'],1 if r['result']=='yes' else 0)
for ev in json.load(open(N+'p8-aaa-ladder-outcomes-2026-12-21.outcomes.json'))['events'].values():
    for k,v in ev.items(): put(k,int(v))
for f in ('p8-prereg-settle-2026-12-22.connector-rungs.json','p8-prereg-settle-2026-12-23.connector-rungs.json'):
    for ev,d in json.load(open(N+f)).items():
        if isinstance(d,dict):
            for r,v in d.items(): put(ev+'-'+r,int(v))
# strikes and event from snapshots
strike={}; closes={}
for p in sorted(glob.glob('data/snaps/*/*.json.gz')):
    for m in json.load(gzip.open(p))['markets']:
        t=m['id'].split(':',1)[1]
        s=m.get('strike') or {}
        if s.get('floor') is not None and s.get('type')=='greater':
            strike[t]=(m['event'].split(':',1)[1],s['floor'],m['series']); closes[t]=m['close']
ev=collections.defaultdict(dict)
for t,v in out.items():
    if t in strike: ev[strike[t][0]][t]=v
full=dict(out); nder=0
for e,d in ev.items():
    ys=[strike[t][1] for t,v in d.items() if v==1]; ns=[strike[t][1] for t,v in d.items() if v==0]
    hi_y=max(ys) if ys else None; lo_n=min(ns) if ns else None
    if hi_y is not None and lo_n is not None and hi_y>=lo_n: print('NONMONO',e); continue
    for t,(e2,K,s) in strike.items():
        if e2!=e or t in full: continue
        if hi_y is not None and K<=hi_y: full[t]=1; nder+=1
        elif lo_n is not None and K>=lo_n: full[t]=0; nder+=1
print('outcomes direct',len(out),'derived',nder,'events with outcomes',len(ev))
# tape
seen=set(); rows=[]
for p in sorted(glob.glob('data/episodes/*/steps.jsonl.gz')):
    for l in gzip.open(p,'rt'):
        for x in json.loads(l).get('trades') or []:
            key=(x['t'],x['ts'],x['yp'],x['n'],x['side'])
            if key in seen: continue
            seen.add(key)
            if x['t'] in full and x['t'] in strike: rows.append(x)
print('unique prints on settled-outcome rungs',len(rows))
SER={'daily six':{'KXGOLDD','KXSILVERD','KXWTI','KXBRENTD','KXCOPPERD','KXNATGASD'},'AAA/diesel D+W':{'KXAAAGASD','KXAAAGASW','KXDIESELD','KXDIESELW'}}
def bk(p): return '<=10c' if p<=0.10 else ('>=90c' if p>=0.90 else '10-90c')
for name,ss in SER.items():
    print('\n==',name)
    agg=collections.defaultdict(lambda:[0.0,0.0,set(),0])   # contracts, taker pnl$, subject-days, prints
    for x in rows:
        e,K,s=strike[x['t']]
        if s not in ss: continue
        o=full[x['t']]; n=x['n']
        paid = x['yp'] if x['side']=='yes' else 1-x['yp']
        pnl = (o-paid) if x['side']=='yes' else ((1-o)-paid)
        hrs=(closes[x['t']]-x['ts'])/3600
        for key in (('all',),('price',bk(paid)),('series',s),('hrs','<3h' if hrs<3 else ('3-12h' if hrs<12 else '>12h')),('day',e)):
            a=agg[key]; a[0]+=n; a[1]+=pnl*n; a[2].add(e); a[3]+=1
    for key in sorted(agg,key=str):
        c,p,days,np_=agg[key]
        print(f'{str(key):<28} contracts {c:>10.0f} prints {np_:>5} subject-days {len(days):>2}  taker {100*p/c:+7.2f}c/ct (${p:+9.2f})  maker {-100*p/c:+7.2f}c')

if __name__=='__main__' and False: pass
import sys
if len(sys.argv)>1 and sys.argv[1]=='top':
    top=collections.defaultdict(lambda:[0,0.0])
    for x in rows:
        e,K,s=strike[x['t']]
        if s not in SER['AAA/diesel D+W']: continue
        o=full[x['t']]; paid = x['yp'] if x['side']=='yes' else 1-x['yp']
        pnl=(o-paid) if x['side']=='yes' else ((1-o)-paid)
        a=top[(x['t'],x['side'],o)]; a[0]+=x['n']; a[1]+=pnl*x['n']
    for k,v in sorted(top.items(),key=lambda kv:-abs(kv[1][1]))[:14]: print(k,round(v[0]),round(v[1],1))
