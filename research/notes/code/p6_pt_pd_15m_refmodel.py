import pickle, math, collections, statistics as st, sys
D=(sys.argv[1] if len(sys.argv)>1 else '/tmp')+'/'  # directory holding rows15.pkl/res15.pkl from p6_pt_pd_15m_dataset.py
rows=pickle.load(open(D+'rows15.pkl','rb')); res=pickle.load(open(D+'res15.pkl','rb'))
Phi=lambda x:0.5*(1+math.erf(x/math.sqrt(2)))
MIN=365*24*60
def fee(p): return math.ceil(0.07*p*(1-p)*100-1e-9)/100
ages=sorted(r['ts']-r['ref_ts'] for r in rows if r['ref_ts'])
print('ref age s: p10 %.1f p50 %.1f p90 %.1f'%(ages[len(ages)//10],ages[len(ages)//2],ages[int(len(ages)*.9)]))
byev=collections.defaultdict(list)
for r in rows:
    if r['floor'] and r['ref'] and res.get(r['id']) is not None: byev[r['ev']].append(r)
for v in byev.values(): v.sort(key=lambda r:r['ts'])
def run(lag, sig, lo, hi, th, label):
    out=[]
    for ev,v in byev.items():
        for k in range(lag,len(v)):
            r=v[k]; rr=v[k-lag]
            left=(r['close']-r['ts'])/60
            if not(lo<=left<hi) or r['yb'] is None or r['ya'] is None: continue
            if lag and r['ts']-rr['ts']>200: continue
            y=res[r['id']][0]
            d=math.log(rr['ref']*1000/r['floor']); p=Phi(d/(sig*math.sqrt(left/MIN)))
            for side,e,px in (('Y',p-r['ya']-fee(r['ya']),r['ya']),('N',(1-p)-(1-r['yb'])-fee(1-r['yb']),1-r['yb'])):
                if e>th:
                    out.append((ev,(y if side=='Y' else 1-y)-px-fee(px),side))
    if out:
        evs={}
        for ev,pnl,s in out: evs.setdefault(ev,[]).append(pnl)
        em=[st.mean(x) for x in evs.values()]
        t=st.mean(em)/(st.stdev(em)/math.sqrt(len(em))) if len(em)>2 else float('nan')
        print(f'{label} lag{lag} sig{sig} left[{lo},{hi}) th{th}: fills {len(out)} events {len(evs)} mean/contract {st.mean(o[1] for o in out):+.4f} event-mean t {t:+.2f}')
    else: print(label,'none')
for lag in (0,1):
  for (lo,hi) in ((3,6),(6,14),(3,14)):
    for th in (0.05,0.10):
        run(lag,0.4,lo,hi,th,'')
