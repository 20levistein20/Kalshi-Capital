#!/usr/bin/env python3
"""Cross-check of research/notes/p4-aaa-passive-flow-2026-12-30.py: the same eligible set, the same queue-rule fills and the
+~30 min markout re-derived in a separate short loop that shares NO helper with the study script.
Run: python3 research/notes/p4-aaa-passive-flow-2026-12-30-crosscheck.py
Prints: eligible intervals, intervals with a fill (step >= 1), queue-rule fills, queue-rule contracts, then one line per
queue-rule fill (side, joined price, contracts, +~30 min markout vs the fill price).  Expected: 98 91 12 8378."""
import sys,collections
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
from engine import panel
S={'KXAAAGASD','KXDIESELD','KXAAAGASW','KXDIESELW','KXAAAGASM'}
START=1798570800.0; END=1798598766.0
rows=[];recs=collections.defaultdict(list)
for fr in panel.frames(str(ROOT/'data'),start=START,end=END,fine=True,steps=True):
    for m in fr['markets']:
        if m['series'] in S:
            recs[m['id']].append((fr['ts'],m.get('yb'),m.get('ya')))
            if 'pv' in m: rows.append((fr['ts'],m))
elig=0;nfill=0;qct=0;ocnt=0;out=[]
for ts,m in rows:
    pv=m['pv']; step=m['vol']-pv[1]
    yb,ya=pv[2],pv[3]
    if step<=0 or yb is None or ya is None or yb<=0 or ya>=1 or ya<=yb: continue
    yb=round(yb*100);ya=round(ya*100)
    mid=(yb+ya)/2
    if ya-yb>2 or not (15<=mid<=85): continue
    elig+=1
    last=round(m['last']*100)
    if step<1: continue
    if last<=yb: q=pv[4]; side='Y'; px=yb
    elif last>=ya: q=pv[5]; side='N'; px=100-ya
    else: continue
    ocnt+=1
    que=max(0,step-q)
    if que>=1:
        nfill+=1;qct+=que
        # 30-min markout: first record with ts>=ts+1785 (<=ts+3600), two sided
        later=[r for r in recs[m['id']] if ts+1785<=r[0]<=ts+3600 and r[1] and r[2] and r[2]>r[1]]
        mo=None
        if later:
            r=min(later,key=lambda r:r[0]); mid2=(round(r[1]*100)+round(r[2]*100))/2
            mo=(mid2-px) if side=='Y' else ((100-mid2)-px)
        out.append((side,px,round(que),mo))
print(elig,ocnt,nfill,round(qct))
for o in out: print(o)
