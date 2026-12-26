import sys, json, collections, datetime
sys.path.insert(0,'/home/claude/kalshi-capital')
from engine import panel
from engine.fees import fee
D='data'
oc=panel.outcomes(D)
rows=[]
seen=0
for fr in panel.history_frames(D):
    ms=fr['markets']; ms=list(ms.values()) if isinstance(ms,dict) else ms
    byev=collections.defaultdict(list)
    for m in ms:
        if m.get('series')=='KXNATGASD' and m.get('close') and m['close']>fr['ts']:
            byev[m['event']].append(m)
    for ev,rs in byev.items():
        h=(rs[0]['close']-fr['ts'])/3600
        if not (0.6<=h<=1.25): continue
        for m in rs:
            yb,ya=m.get('yb'),m.get('ya')
            if yb is None or ya is None or not (0<yb<ya<1): continue
            if round(ya-yb,4)>0.05+1e-9: continue
            mid=.5*(yb+ya)
            if not (0.10<=mid<0.25): continue
            na=round(1-yb,4); py=.55*mid
            f=fee(None,m,na,100)/100
            edge=(1-py)-na-f
            o=oc.get(m['id'])
            rows.append((ev,round(h,2),m['id'][-7:],yb,ya,round(mid,3),round(edge,4),edge>=0.04,o if not isinstance(o,(list,tuple)) else o[0]))
print(len(rows),'rungs in band+spread at h in [0.6,1.25]; events',len({r[0] for r in rows}))
print('pass edge_min',sum(r[7] for r in rows))
ev_all={r[0] for r in rows}; ev_pass={r[0] for r in rows if r[7]}
print('events with >=1 band rung',len(ev_all),'events with >=1 passing',len(ev_pass))
fail=[r for r in rows if not r[7]]
print('mid range of failing', min(r[5] for r in fail), max(r[5] for r in fail))
print('mid range passing', min(r[5] for r in rows if r[7]), max(r[5] for r in rows if r[7]))
print('YES outcomes among failing:', [(r[0][-8:],r[2],r[5],r[8]) for r in fail if r[8]==1 or r[8]==1.0])
print('YES outcomes among passing:', [(r[0][-8:],r[2],r[5],r[8]) for r in rows if r[7] and r[8] in (1,1.0)])
print('hs',collections.Counter(r[1] for r in rows))
