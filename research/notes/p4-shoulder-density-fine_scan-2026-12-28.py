import calendar,time,collections,json
from engine import panel
t0=calendar.timegm((2026,12,26,0,0,0)); t1=calendar.timegm((2026,12,29,0,0,0))
SER=("KXAAAGASD","KXDIESELD")
ev=collections.defaultdict(list)   # event -> [(ts, fine, h, rows, nrungs)]
for fr in panel.frames('data', start=t0, end=t1, fine=True):
    ts=fr['ts']; fine=bool(fr.get('fine'))
    byev=collections.defaultdict(list)
    for m in fr['markets']:
        if m.get('series') in SER and m.get('close') and m['close']>ts: byev[m['event']].append(m)
    for e,rs in byev.items():
        h=(rs[0]['close']-ts)/3600
        if h>2.0: continue
        rows=[]
        for m in rs:
            yb,ya=m.get('yb'),m.get('ya')
            if yb is None or ya is None or not (0<yb<ya<1): continue
            if (m.get('strike') or {}).get('type')!='greater': continue
            mid=(yb+ya)/2
            rows.append((m['strike']['floor'],yb,ya,round(mid,3),m.get('ybs')))
        inb=[r for r in rows if round(r[2]-r[1],4)<=0.05+1e-9 and 0.10<=r[3]<=0.25]
        ev[e].append((ts,fine,round(h,2),inb,len(rows),rows))
out={}
for e,L in sorted(ev.items()):
    L.sort()
    win=[x for x in L if 0.5<=x[2]<=1.25]
    fr_all=len(win); fr_in=[x for x in win if x[3]]
    slow=[x for x in win if not x[1]]; slow_in=[x for x in slow if x[3]]
    print(e, 'frames in win',fr_all,'(slow',len(slow),') with inband',len(fr_in),'(slow',len(slow_in),')',
          'first inband h',[ (x[2],[(r[0],r[3],r[4]) for r in x[3]]) for x in fr_in[:2]])
    if not fr_in and win:
        # show nearest-to-band rung mids at mid window
        x=win[len(win)//2]; print('   mid-window rungs (floor,mid):',sorted([(r[0],r[3]) for r in x[5] if 0.02<r[3]<0.98],key=lambda r:r[0])[:14])
print('---- by horizon bucket: frames, frames with inband rung, events with any inband')
import math
b=collections.defaultdict(lambda:[0,0,set()])
for e,L in ev.items():
    for ts,fine,h,inb,n,rows in L:
        k=min(int(h*4)/4,1.75)
        b[k][0]+=1
        if inb: b[k][1]+=1; b[k][2].add(e)
for k in sorted(b): print(f'h {k:.2f}-{k+.25:.2f}: frames {b[k][0]:4d} inband frames {b[k][1]:3d} events {len(b[k][2])}')
print('---- all in-band hits')
for e,L in ev.items():
    for ts,fine,h,inb,n,rows in L:
        if inb: print(e,time.strftime('%m-%d %H:%M',time.gmtime(ts)),h,[(r[0],r[1],r[2],r[4]) for r in inb])
print('---- D-28 gas rung trace (floor,yb,ya,ybs) every ~5th frame')
for e in ('K:KXAAAGASD-26DEC28','K:KXAAAGASD-26DEC27','K:KXDIESELD-26DEC28'):
    L=sorted(ev[e])
    for x in L[::4]:
        print(e[-14:],time.strftime('%H:%M',time.gmtime(x[0])),x[2],[(r[0],r[1],r[2],round(r[4] or 0)) for r in x[5] if 0.01<r[3]<0.99])
