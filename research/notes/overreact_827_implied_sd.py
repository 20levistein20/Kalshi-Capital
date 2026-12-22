#!/usr/bin/env python3
"""OVERREACT-827 part 2: ladder-implied sd per sqrt(hour) of the nearest daily event, by frame, vs the perp's realised hourly sd.
Fit: P(YES at K) = Phi((c-K)/s) on 'greater' rungs with mid 0.03-0.97 and spread <= 0.05 (>=5 anchors), least squares on mids.
Read-only on data/snaps and data/cache/perp_candles.json.  Run: python3 -I research/notes/overreact_827_implied_sd.py
"""
import gzip, json, glob, os, math, datetime, statistics as st
import numpy as np
from scipy.optimize import least_squares
from scipy.stats import norm
R = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
U = datetime.timezone.utc
SER = {'KXGOLDD':'KXGOLDPERP','KXSILVERD':'KXSILVERPERP','KXCOPPERD':'KXCOPPERPERP','KXBRENTD':'KXBRENTFUTURE','KXWTI':'KXWTIFUTURE'}
SN = sorted((json.load(gzip.open(f)) for f in glob.glob(f'{R}/data/snaps/*/*.json.gz')), key=lambda s: s['ts'])
def hm(ts): return datetime.datetime.fromtimestamp(ts,U).strftime('%m-%d %H:%MZ')
rows = []
for sn in SN:
    pp = sn['perps']
    for ser, perp in SER.items():
        q = pp.get('P:'+perp)
        if not q or not q.get('open') or not q.get('ref'): continue
        S = q['ref']/q['cs']
        ev = {}
        for m in sn['markets']:
            if m['series']==ser and m['close']>sn['ts']: ev.setdefault(m['event'], []).append(m)
        if not ev: continue
        e = min(ev, key=lambda k: min(x['close'] for x in ev[k]))
        ms = ev[e]; close = min(x['close'] for x in ms)
        tau = (close-sn['ts'])/3600
        K=[];Pm=[]
        for m in ms:
            st_ = m.get('strike') or {}
            if st_.get('type')!='greater' or st_.get('floor') is None or m.get('yb') is None or m.get('ya') is None: continue
            if m['ya']-m['yb']>0.05: continue
            mid=(m['yb']+m['ya'])/2
            if 0.03<=mid<=0.97: K.append(float(st_['floor'])); Pm.append(mid)
        if len(K)<5: continue
        K=np.array(K);Pm=np.array(Pm)
        f=lambda x: norm.cdf((x[0]-K)/abs(x[1]))-Pm
        s0=max(np.std(K)*0.5,1e-6)
        r=least_squares(f,[float(np.median(K)),s0])
        c,s=r.x[0],abs(r.x[1])
        rows.append((sn['ts'],ser,e,tau,S,c,s,len(K),math.sqrt(np.mean(r.fun**2))))
# realised hourly sd (12-20Z weekday hours, ex release days) per perp from candles
C = json.load(open(f'{R}/data/cache/perp_candles.json'))['candles']
def rsd(p, hrs=range(0,24)):
    rr=C[p]; v=[]
    for i in range(1,len(rr)):
        t=datetime.datetime.fromtimestamp(rr[i][0],U)
        if rr[i][0]-rr[i-1][0]==3600 and rr[i][2]>rr[i][3] and t.weekday()<5 and t.hour in hrs and t.strftime('%Y-%m-%d') not in ('2026-12-04','2026-12-10','2026-12-15'):
            v.append(math.log(rr[i][4]/rr[i-1][4]))
    return st.pstdev(v), len(v)
print('realised hourly sd (bp), weekday hours 12-20Z / all hours:')
RS={}
for ser,p in SER.items():
    a=rsd(p,range(12,21)); b=rsd(p); RS[ser]=a[0]; print(f'  {ser:10s} {a[0]*1e4:6.1f} (n={a[1]})  {b[0]*1e4:6.1f} (n={b[1]})')
print('\nimplied sd per sqrt(hour) in bp (s/S/sqrt(tau)) for the nearest daily event, frames 08:00-20:00Z, tau>=2h; ratio to realised 12-20Z hourly sd')
import collections
out=collections.defaultdict(list)
for ts,ser,e,tau,S,c,s,n,rm in rows:
    h=datetime.datetime.fromtimestamp(ts,U)
    if tau>=2 and rm<0.05:
        out[(ser,e)].append((ts,tau,s/S/math.sqrt(tau)*1e4,n,c/S-1))
for (ser,e),l in sorted(out.items()):
    print(ser,e)
    print('   '+'  '.join(f'{hm(t)[6:11]}:{v:5.1f}({v/(RS[ser]*1e4):.2f})' for t,tau,v,n,_ in l if 8<=datetime.datetime.fromtimestamp(t,U).hour<=20))
print('\nper (series, date) median ratio implied/realised over frames 08-20Z, tau>=2h:')
byd=collections.defaultdict(list)
for (ser,e),l in out.items():
    for t,tau,v,n,_ in l:
        if 8<=datetime.datetime.fromtimestamp(t,U).hour<=20: byd[(ser,e)].append(v/(RS[ser]*1e4))
for k,v in sorted(byd.items()): print(k, 'n=%d median %.2f min %.2f max %.2f'%(len(v),st.median(v),min(v),max(v)))
json.dump([[r[0],r[1],r[2],r[3],r[4],r[5],r[6],r[7],r[8]] for r in rows], open(f'{R}/research/notes/overreact_827_fits.json','w'))
