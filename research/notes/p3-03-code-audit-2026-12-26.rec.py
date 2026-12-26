import sys, collections, datetime, calendar
sys.path.insert(0,'/home/claude/kalshi-capital')
from engine import panel
from engine.fees import fee
D='data'; UTC=datetime.timezone.utc
oc=panel.outcomes(D)
t0=calendar.timegm((2026,12,19,0,0,0))
for fr in panel.frames(D,start=t0,end=t0+86400*8):
    ms=fr['markets']; ms=list(ms.values()) if isinstance(ms,dict) else ms
    byev=collections.defaultdict(list)
    for m in ms:
        if m.get('series')=='KXNATGASD' and m.get('close') and m['close']>fr['ts']:
            byev[m['event']].append(m)
    for ev,rs in byev.items():
        h=(rs[0]['close']-fr['ts'])/3600
        if not (0.6<=h<=1.30): continue
        out=[]
        for m in rs:
            yb,ya=m.get('yb'),m.get('ya')
            if yb is None or ya is None or not (0<yb<ya<1): continue
            if round(ya-yb,4)>0.05+1e-9: continue
            mid=.5*(yb+ya)
            if not (0.10<=mid<0.25): continue
            na=round(1-yb,4); f=fee(None,m,na,100)/100; edge=(1-.55*mid)-na-f
            o=oc.get(m['id']); o=o[0] if isinstance(o,(list,tuple)) else o
            out.append((m['id'].split('-T')[1],round(mid,3),round(ya-yb,2),m.get('ybs'),round(edge,3),'PASS' if edge>=.04 else 'fail',o))
        print(datetime.datetime.fromtimestamp(fr['ts'],UTC).strftime('%m-%d %H:%MZ'),ev[-9:],f'h={h:.2f}','in-window' if h<=1.25 else 'watch-only',out)
