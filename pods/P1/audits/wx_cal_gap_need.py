# P1-06 audit helper (PM P1, 2026-12-09): for every in-window, 3-12c leg in the snapshots, how far the NWS centre
# must sit from the ladder's modal bracket (away from the leg) before P1-06's cal_gap lets it quote.
# Usage: python3 pods/P1/audits/wx_cal_gap_need.py [KXLOWT|KXHIGH]   (feed cities only)
import gzip, json, sys, glob
from collections import defaultdict
sys.path.insert(0,'.')
from strategies.p1_tail.p1_wx_tail_no import WeatherTailNo, _event_day
P = WeatherTailNo.PARAMS
S = WeatherTailNo.__new__(WeatherTailNo)
class PP: pass
S.p = PP(); S.p.__dict__.update(P)
sig = max(P['sigma_min'], P['sigma_f'])
def pY(st, mu): return S.model_yes(st, mu, sig)
def legpos(st):
    t=st.get('type')
    if t=='between': return (st['floor']+st['cap'])/2
    if t in('greater','greater_or_equal'): return st['floor']
    return st['cap']
res=[]; seen=set(); nsnap=0; ladders=set()
for f in sorted(glob.glob('data/snaps/*/*.json.gz')):
    try: d=json.load(gzip.open(f))
    except Exception: continue
    nsnap+=1; now=d['ts']
    by=defaultdict(list)
    for m in d['markets']:
        ser=m.get('series') or ''
        if ser.startswith(('KXHIGH','KXLOW')) and m.get('strike'): by[m['event']].append(m)
    for ev, ms in by.items():
        code, pre = S.city(ms[0]['series'])
        day0=_event_day(ms[0])
        if code is None or day0 is None or S.CITY[code][2] is None: continue
        if len(sys.argv)>1 and not ms[0]["series"].startswith(sys.argv[1]): continue
        off=S.CITY[code][0]; cutoff=day0+off*3600
        if not (cutoff-P['max_lead_h']*3600 <= now < cutoff-P['min_lead_s']): continue
        btw=[m for m in ms if m['strike'].get('type')=='between' and m.get('yb') is not None and m.get('ya') is not None]
        if not btw: continue
        c=max(btw, key=lambda m:(m['yb']+m['ya'])/2); center=legpos(c['strike'])
        for m in ms:
            yb,ya=m.get('yb'),m.get('ya')
            if yb is None or ya is None: continue
            nb=m.get('nb') if m.get('nb') is not None else round(1-ya,4); L=nb
            if (m.get('nbs') or 0)>P['join_max_queue'] and ya-yb>=0.02-1e-9: L=round(nb+0.01,4)
            y=1-L
            if not (P['lo']<=y<=P['hi']): continue
            ladders.add(ev)
            st=m['strike']; x=legpos(st); sgn=1 if x>=center else -1   # move mu away from the leg
            need=None
            for k in range(0,121):
                sh=k*0.1; mu=center - sgn*sh
                v=pY(st,mu)
                if v is not None and v <= yb-P['cal_gap']: need=sh; break
            key=(m['id'])
            res.append((m['id'], f[-20:], round(y,2), yb, round(abs(x-center),1), need))
            seen.add(key)
print('snaps',nsnap,'in-window in-band leg-observations',len(res),'distinct legs',len(seen),'ladders',len(ladders))
import statistics
needs=[r[5] for r in res if r[5] is not None]; nn=sum(1 for r in res if r[5] is None)
print('feasible at <=12F shift:',len(needs),' impossible (yb-2c<=0 or >12F):',nn)
if needs:
    q=sorted(needs); print('required NWS-vs-market disagreement F: min',q[0],'p25',q[len(q)//4],'median',q[len(q)//2],'p75',q[3*len(q)//4],'max',q[-1])
    for t in (1,2,3,4): print(f'  share needing <= {t}F:', round(sum(1 for v in needs if v<=t)/len(res),3))
# per distinct leg minimal need
best={}
for r in res:
    if r[5] is None: continue
    best[r[0]]=min(best.get(r[0],99),r[5])
print('distinct legs, min need over life:', sorted(best.values())[:15])
