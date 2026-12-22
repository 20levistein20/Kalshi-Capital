"""CRACK-206 step 1: does the AAA monthly mean explain the month-over-month change in the NSA CPI gasoline index?
Reads only research/notes files (AAA prints) and the CPI NSA values typed from BLS releases (sources in the idea file).
Daily AAA = linear interpolation between dated prints (documented gaps). READ-ONLY. Run: python3 -I research/notes/crack-206/aaa_cpi_map.py
"""
import json, csv, math, datetime as dt, statistics as st
R='research/notes/'
fx=json.load(open(R+'passthrough-406-fixture-2026-12-22.json'))
pts={}
for r in fx['aaa']: pts[r['date']]=r['value']          # page prints (4 dp)
for row in csv.DictReader(open(R+'p4-aaa-history-2026-12-22/gas_prints.csv')):
    if row['date'] not in pts or row['source']=='connector': pts.setdefault(row['date'], float(row['mid']))
D=lambda s: dt.date.fromisoformat(s)
ds=sorted(pts); 
def daily(d):
    d0=d.isoformat()
    if d0 in pts: return pts[d0]
    lo=[x for x in ds if x<d0]; hi=[x for x in ds if x>d0]
    if not lo or not hi: return None
    a,b=D(lo[-1]),D(hi[0]); wa=(D(hi[0])-d).days/(b-a).days
    return pts[lo[-1]]*wa+pts[hi[0]]*(1-wa)
def mmean(y,m,last=None):
    n=(dt.date(y+(m==12),(m%12)+1,1)-dt.date(y,m,1)).days
    v=[];miss=0;gap=0
    for k in range(1,(last or n)+1):
        x=daily(dt.date(y,m,k))
        if x is None: miss+=1
        else: v.append(x)
    own=sum(1 for k in range(1,(last or n)+1) if dt.date(y,m,k).isoformat() in pts)
    return (st.mean(v) if v else None), len(v), miss, own
NSA={(2025,11):276.152,(2025,12):261.466,(2026,1):254.887,(2026,2):263.378,(2026,3):328.874,(2026,4):365.392,(2026,5):396.961,
     (2026,6):358.518,(2026,7):350.846,(2026,8):359.738,(2026,9):383.182,(2026,10):380.510,(2026,11):337.531}
SA={(2026,7):332.215,(2026,8):345.169,(2026,9):376.558,(2026,10):380.468,(2026,11):347.809}
mm={}
print('month  AAA_mean  n_days  own_prints')
for k in [(2025,11),(2025,12),(2026,1),(2026,2),(2026,3),(2026,4),(2026,5),(2026,6),(2026,7),(2026,8),(2026,9),(2026,10),(2026,11)]:
    m,n,miss,own=mmean(*k); mm[k]=m; print(k, None if m is None else round(m,4), n, 'own',own)
print('\nmonth  ln(NSA ratio)  ln(AAA mean ratio)  err(CPI-AAA)')
errs=[]
ks=sorted(NSA)
for a,b in zip(ks,ks[1:]):
    if mm.get(a) and mm.get(b) and (b[0]*12+b[1])-(a[0]*12+a[1])==1:
        n=math.log(NSA[b]/NSA[a]); x=math.log(mm[b]/mm[a]); errs.append((b,n,x,n-x)); print(b, f'{n:+.4f} {x:+.4f} {n-x:+.4f}')
use=[e for e in errs if e[0]>=(2026,3)]   # Feb..Nov coverage (Jan missing), 2025-11/12 sparse => excluded from stats
e=[u[3] for u in use]
print('\nn',len(e),'mean err',round(st.mean(e),4),'sd',round(st.stdev(e),4),'rms',round(math.sqrt(sum(x*x for x in e)/len(e)),4))
# regression slope
x=[u[2] for u in use]; y=[u[1] for u in use]; mx,my=st.mean(x),st.mean(y)
b=sum((a-mx)*(c-my) for a,c in zip(x,y))/sum((a-mx)**2 for a in x); print('slope CPI on AAA',round(b,3),'intercept',round(my-b*mx,4))
json.dump({'errs':[[str(a[0]),a[1],a[2],a[3]] for a in errs]},open('research/notes/crack-206/aaa_cpi_map.json','w'))
