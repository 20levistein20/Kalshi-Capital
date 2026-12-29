import pickle, math, collections, statistics as st, sys
D=(sys.argv[1] if len(sys.argv)>1 else '/tmp')+'/'
rows=pickle.load(open(D+'rows15.pkl','rb')); res=pickle.load(open(D+'res15.pkl','rb'))
Phi=lambda x:0.5*(1+math.erf(x/math.sqrt(2)))
MIN=365*24*60
def model(r,sig):
    left=(r['close']-r['ts'])/60
    if left<=0.05: return None
    d=math.log(r['ref']*1000/r['floor'])
    return Phi(d/(sig*math.sqrt(left/MIN)))
def fee(p): return math.ceil(0.07*p*(1-p)*100-1e-9)/100
byev=collections.defaultdict(list)
for r in rows:
    if r['floor'] and r['ref'] and res.get(r['id']) is not None: byev[r['ev']].append(r)
print(len(byev))
for sigs in (0.3,0.4,0.5,0.6,0.8):
  bm=bq=0;n=0
  for ev,v in byev.items():
    for r in v:
        if r['yb'] is None or r['ya'] is None: continue
        left=(r['close']-r['ts'])/60
        if left<3: continue
        y=res[r['id']][0]
        p=model(r,sigs); q=(r['yb']+r['ya'])/2
        bm+=(p-y)**2; bq+=(q-y)**2; n+=1
  print(sigs,n,'brier model',round(bm/n,4),'market',round(bq/n,4))
# edge-binned: sig 0.5
sig=0.5
for lo_left,hi_left in ((3,14),(5,14),(3,6)):
  print('left',lo_left,hi_left)
  cells=collections.defaultdict(list)
  for ev,v in byev.items():
    for r in v:
        left=(r['close']-r['ts'])/60
        if not(lo_left<=left<hi_left) or r['yb'] is None or r['ya'] is None: continue
        y=res[r['id']][0]; p=model(r,sig)
        # buy yes at ya if p-ya big; buy no at 1-yb
        eyes=p-r['ya']-fee(r['ya']); eno=(1-p)-(1-r['yb'])-fee(1-r['yb'])
        for side,e,px in (('Y',eyes,r['ya']),('N',eno,1-r['yb'])):
            for th in (0.0,0.05,0.10,0.15):
                if e>th:
                    pnl=(y if side=='Y' else 1-y)-px-fee(px)
                    cells[(side,th)].append((ev,pnl,e))
  for k in sorted(cells):
    L=cells[k]; evs=set(e for e,_,_ in L)
    print(k,'n',len(L),'events',len(evs),'mean pnl/contract',round(st.mean(x[1] for x in L),4),'mean model edge',round(st.mean(x[2] for x in L),4))
