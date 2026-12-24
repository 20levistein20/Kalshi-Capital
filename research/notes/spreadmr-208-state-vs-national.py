"""SPREADMR-208 measurement: do the 50 state daily-change books (KXAAAGASCD<ST>) imply a national change that
differs from the national daily ladder (KXAAAGASD) crossing, and by how much, frame by frame?
Read-only on data/snaps; leak-free: each frame uses only that frame's quotes + prints dated before the event day.
Run: python3 -I research/notes/spreadmr-208-state-vs-national.py
"""
import json,gzip,glob,csv,collections,re,statistics as st,datetime
BK={'LD':-2.5,'SD':-1.0,'MC':0.0,'SI':1.0,'LI':2.5}   # bucket representative change, cents (rules: <=-1.5, (-1.5,-.5], (-.5,.5), [.5,1.5), >=1.5)
prints={}
for r in csv.DictReader(open('research/notes/p4-aaa-history-2026-12-24/gas_prints.csv')):
    prints[r['date']]=float(r['mid'])
def mid(m):
    yb,ya=m.get('yb'),m.get('ya')
    if yb is None or ya is None: return None
    return (yb+ya)/2, ya-yb
def crossing(rungs):  # rungs: list (strike, mid) P(>K); linear interp to 0.5
    rungs=sorted(rungs)
    for (k1,p1),(k2,p2) in zip(rungs,rungs[1:]):
        if p1>=0.5>=p2 and p1!=p2: return k1+(k2-k1)*(p1-0.5)/(p1-p2)
    return None
rows=[]  # (event_date, frame_ts, n_states, state_agg, ladder_delta)
files=sorted(glob.glob('data/snaps/*/*.json.gz'))
for f in files:
    x=json.load(gzip.open(f)); ts=x['ts']
    byev=collections.defaultdict(dict); lad=collections.defaultdict(list)
    for m in x['markets']:
        s=m['series']
        if s.startswith('KXAAAGASCD'):
            b=m['id'].split('-')[-1]
            if b in BK:
                r=mid(m)
                if r and r[1]<=0.30: byev[m['event']][b]=r[0]
        elif s=='KXAAAGASD' and m.get('strike'):
            r=mid(m)
            if r and r[1]<=0.05: lad[m['event']].append((m['strike']['floor'],r[0]))
    stt=collections.defaultdict(list)
    for e,bk in byev.items():
        if len(bk)==5:
            tot=sum(bk.values())
            if tot>0:
                d=e.split('-')[-1]; stt[d].append(sum(BK[k]*v for k,v in bk.items())/tot)
    for e,rg in lad.items():
        d=e.split('-')[-1]
        if d not in stt: continue
        c=crossing(rg)
        dt=datetime.date(2026,12,int(d[5:]))
        prev=(dt-datetime.timedelta(days=1)).isoformat()
        if c is None or prev not in prints: continue
        rows.append((dt.isoformat(),ts,len(stt[d]),st.mean(stt[d]),(c-prints[prev])*100))
print('frames used',len(rows))
byday=collections.defaultdict(list)
for r in rows: byday[r[0]].append(r)
print('day  nframes  mean_nstates  state_agg(c) mean  ladder_delta(c) mean   mean(state-ladder)  sd(state-ladder)  realized_delta(c)')
for d,v in sorted(byday.items()):
    prev=(datetime.date.fromisoformat(d)-datetime.timedelta(days=1)).isoformat()
    real=(prints[d]-prints[prev])*100 if d in prints else float('nan')
    diff=[r[3]-r[4] for r in v]
    print(d,len(v),round(st.mean(r[2] for r in v),1),round(st.mean(r[3] for r in v),2),round(st.mean(r[4] for r in v),2),round(st.mean(diff),2),round(st.pstdev(diff),2),round(real,2))
# last frame within 6h before event close (04:59Z of the event day)
print('\nlast frame per day (closest to close):')
for d,v in sorted(byday.items()):
    r=max(v,key=lambda t:t[1]); prev=(datetime.date.fromisoformat(d)-datetime.timedelta(days=1)).isoformat()
    real=(prints[d]-prints[prev])*100 if d in prints else float('nan')
    print(d,datetime.datetime.utcfromtimestamp(r[1]).strftime('%m-%d %H:%MZ'),'states',r[2],'state_agg %.2f ladder %.2f diff %.2f realized %.2f'%(r[3],r[4],r[3]-r[4],real))
import math
xs=[r[3] for r in rows]; ys=[r[4] for r in rows]
mx,my=st.mean(xs),st.mean(ys)
cor=sum((a-mx)*(b-my) for a,b in zip(xs,ys))/math.sqrt(sum((a-mx)**2 for a in xs)*sum((b-my)**2 for b in ys))
print('\nframe-level corr(state_agg, ladder_delta) over all frames (frames are not independent; 4 day clusters): %.3f'%cor)

# --- error vs the realised national change, per event day (frames 3-14 h before the 04:59Z close; day = cluster) ---
print('\nPer-day mean absolute error vs realised national change (cents), frames with >=8 two-sided state books:')
tot=collections.defaultdict(list)
for d,v in sorted(byday.items()):
    prev=(datetime.date.fromisoformat(d)-datetime.timedelta(days=1)).isoformat()
    if d not in prints: continue
    real=(prints[d]-prints[prev])*100
    vv=[r for r in v if r[2]>=8]
    if not vv: print(d,'no frame with >=8 states'); continue
    es=[abs(r[3]-real) for r in vv]; el=[abs(r[4]-real) for r in vv]
    # state series shifted by its own cross-day mean offset is NOT used (would be look-ahead); raw only
    print(d,'n_frames',len(vv),'state_agg MAE %.2f  ladder MAE %.2f  realised %.2f'%(st.mean(es),st.mean(el),real))
    tot['s'].append(st.mean(es)); tot['l'].append(st.mean(el))
print('day-cluster means: state_agg MAE %.2f, ladder MAE %.2f over %d clusters'%(st.mean(tot['s']),st.mean(tot['l']),len(tot['s'])))
sd=[r[3]-r[4] for r in rows if r[2]>=8]
print('state_agg - ladder, frames with >=8 states: n %d mean %.2f sd %.2f (cents)'%(len(sd),st.mean(sd),st.pstdev(sd)))
