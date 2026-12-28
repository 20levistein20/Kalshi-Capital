import calendar,time,collections
from engine import panel
SER=("KXAAAGASD","KXDIESELD")
t0=calendar.timegm((2026,8,20,0,0,0)); t1=calendar.timegm((2026,12,29,0,0,0))
best={}  # event -> (|h-1|, h, rows, close)
def feed():
    try:
        yield from panel.history_frames('data', start=t0, end=t1)
    except Exception as e: print('hist err',e)
    yield from panel.frames('data', start=t0, end=t1)
for fr in feed():
    ts=fr['ts']
    byev=collections.defaultdict(list)
    for m in fr['markets']:
        if m.get('series') in SER and m.get('close') and m['close']>ts: byev[m['event']].append(m)
    for e,rs in byev.items():
        h=(rs[0]['close']-ts)/3600
        if not (0.4<=h<=1.6): continue
        d=abs(h-1.0)
        if e not in best or d<best[e][0]:
            rows=[]
            for m in rs:
                yb,ya=m.get('yb'),m.get('ya')
                if yb is None or ya is None or not (0<yb<ya<1): continue
                if (m.get('strike') or {}).get('type')!='greater': continue
                rows.append((m['strike']['floor'],yb,ya))
            best[e]=(d,h,sorted(rows),rs[0]['close'])
byw=collections.defaultdict(lambda:[0,0,0,[]])
for e,(d,h,rows,close) in sorted(best.items(), key=lambda kv: kv[1][3]):
    w=time.strftime('%G-W%V',time.gmtime(close))
    live=[r for r in rows if 0.02<(r[1]+r[2])/2<0.98]
    inb=[r for r in rows if 0.10<=(r[1]+r[2])/2<=0.25 and r[2]-r[1]<=0.05+1e-9]
    fl=[r[0] for r in rows]; gaps=sorted(set(round(b-a,4) for a,b in zip(fl,fl[1:])))
    x=byw[w]; x[0]+=1; x[1]+=len(live); x[2]+= 1 if inb else 0; x[3]+=gaps[:1]
for w,x in sorted(byw.items()):
    print(w,'events',x[0],'mean live rungs %.1f'%(x[1]/x[0]),'events w/ inband',x[2],'min gap seen',sorted(set(x[3]))[:3])
