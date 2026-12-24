"""SPREADMR-210 exploration: single-leg perp mid vs reference-index gap, all 11 perps, 30-min snapshot frames.
Read-only on data/snaps. Run: python3 -I research/notes/spreadmr-210-basis-explore.py"""
import gzip, json, os, math, statistics as st
R='data/snaps'
frames=[]
for day in sorted(os.listdir(R)):
    for f in sorted(os.listdir(f'{R}/{day}')):
        d=json.load(gzip.open(f'{R}/{day}/{f}','rt'))
        frames.append((d['ts'],d.get('perps',{})))
frames.sort(key=lambda x:x[0])
print('frames',len(frames))
import datetime
print(datetime.datetime.fromtimestamp(frames[0][0],datetime.UTC),datetime.datetime.fromtimestamp(frames[-1][0],datetime.UTC))
tick=sorted({k for _,p in frames for k in p})
for t in tick:
    rows=[]
    for ts,p in frames:
        r=p.get(t)
        if not r or not r.get('open') or not r.get('ref') or not r.get('bid') or not r.get('ask'): continue
        mid=(r['bid']+r['ask'])/2
        rows.append((ts,(mid-r['ref'])/r['ref']*1e4,(r['ask']-r['bid'])/mid*1e4,r['bs'],r['as']))
    if len(rows)<20: print(t,'n',len(rows)); continue
    g=[x[1] for x in rows]; sp=[x[2] for x in rows]
    m=st.mean(g); sd=st.pstdev(g)
    # lag-1 autocorr over consecutive frames (30 min apart)
    pairs=[(rows[i][1],rows[i+1][1]) for i in range(len(rows)-1) if rows[i+1][0]-rows[i][0]<2400]
    a=[x for x,_ in pairs]; b=[y for _,y in pairs]
    ac=st.correlation(a,b) if len(pairs)>5 else float('nan')
    print(f'{t:16s} n {len(rows):3d} gap mean {m:+6.1f} sd {sd:5.1f} bps  p5/p95 {sorted(g)[len(g)//20]:+.1f}/{sorted(g)[-len(g)//20-1]:+.1f}  spread med {st.median(sp):5.1f}  ac1 {ac:+.2f}  depth bid/ask med {st.median(x[3] for x in rows):.0f}/{st.median(x[4] for x in rows):.0f}')
