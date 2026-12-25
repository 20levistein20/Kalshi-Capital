"""P4 quant 2026-12-25: is the KXAAAGASMINM-26DEC31 3.30 rung (YES 0.20/0.27 at 06:01Z) consistent with the
empirical distribution of AAA daily gas changes?  MEASUREMENT ONLY, no edge claimed.
Inputs: research/notes/p4-aaa-history-2026-12-24/gas_prints.csv (mid of the bracket), last print 12-24 (3.3525, settled.json D-24 bracket).
Method: bootstrap 6 daily changes (prints 12-25..12-30; the event closes 12-31 04:59Z), raw and demeaned, count min<=3.30 (running min incl. the start)."""
import csv, random, statistics as st
rows=[(r['date'],float(r['mid'])) for r in csv.DictReader(open('research/notes/p4-aaa-history-2026-12-24/gas_prints.csv'))]
rows.sort()
# only consecutive-day changes
ch=[];ch_recent=[]
for (d0,p0),(d1,p1) in zip(rows,rows[1:]):
    from datetime import date
    if (date.fromisoformat(d1)-date.fromisoformat(d0)).days==1:
        ch.append(p1-p0)
        if d1>='2026-11-24': ch_recent.append(p1-p0)
print('n changes',len(ch),'mean c',round(100*st.mean(ch),3),'sd c',round(100*st.pstdev(ch),3))
print('last 30d n',len(ch_recent),'mean c',round(100*st.mean(ch_recent),3),'sd c',round(100*st.pstdev(ch_recent),3))
random.seed(1)
S0=3.3525; K=3.30; H=6; N=200000
def sim(pool,demean):
    m=st.mean(pool) if demean else 0
    pool=[x-m for x in pool]; hit=0; hit_end=0
    for _ in range(N):
        s=S0; mn=s
        for _ in range(H):
            s+=random.choice(pool); mn=min(mn,s)
        hit+= mn<=K+1e-9
    return hit/N
for name,pool in (('all',ch),('last30',ch_recent)):
    for dm in (False,True):
        print(name,'demeaned' if dm else 'raw',round(sim(pool,dm),3))
print('market YES bid/ask 0.20/0.27 (snap 2026-12-25T06:01Z); W-28 >3.34 bid .35 ask .36 implies crossing about 3.338')
# market-implied drift case: W-28 crossing 3.338 from S0 3.3525 over 4 days = -0.36c/day; sd per day 1.08c (last 30d)
random.seed(2)
for mu,sd in ((-0.0036,0.0108),(-0.0036,0.0123),(-0.0050,0.0108),(-0.0020,0.0108)):
    hit=0
    for _ in range(N):
        s=S0; mn=s
        for _ in range(H):
            s+=random.gauss(mu,sd); mn=min(mn,s)
        hit+= mn<=K+1e-9
    print('gauss drift %.2fc/day sd %.2fc/day -> P(min<=3.30) %.3f'%(mu*100,sd*100,hit/N))
