"""CRACK-206 step 4: model probabilities for each KXUSGASCPI rung vs the book at 2026-12-22T13:17Z (event_odds file) and the net EV of taking the favourite.
Model (declared in dec_forecast.py before this run): SA_Dec = NSA_Nov * (DecMean/NovMean) * exp(e_map) * (SA/NSA)_Nov * r
  DecMean = 21 observed AAA days + 10 days from the ladder path with random-walk noise (sd = measured 1-day sd of AAA changes, uncapped growth);
  e_map ~ N(0, sd_map); r in {1.0509,1.0530,1.0552,1.0639} weights {.25,.35,.25,.15} (BLS Dec/Nov SA/NSA ratio, 2025 x2 vintages, 2024, 2023).
Stress: sd_map x2 (0.0110) and r shifted -0.015 (below every observed year).
Run: python3 -I research/notes/crack-206/ladder_edge.py"""
import csv, json, math, random, statistics as st
random.seed(206)
R='research/notes/'
g=[float(r['mid']) for r in csv.DictReader(open(R+'p4-aaa-history-2026-12-22/gas_prints.csv'))]
dif=[b-a for a,b in zip(g,g[1:])]; s1=st.pstdev(dif); print('1-day AAA change sd (51d): %.4f $/gal'%s1)
rows=list(csv.DictReader(open(R+'p4-aaa-history-2026-12-22/gas_prints.csv')))
nov=[float(r['mid']) for r in rows if r['date'].startswith('2026-11')]; dec=[float(r['mid']) for r in rows if r['date'].startswith('2026-12')]
assert len(nov)==30 and len(dec)==21
NSA_NOV, SA_NOV = 337.531, 347.809; F=SA_NOV/NSA_NOV
def path(k,a=3.3524,b=3.3633,c=3.3693): return a+(b-a)*(k-22)/6 if k<=28 else b+(c-b)*(k-28)/3
rs=[1.0509,1.0530,1.0552,1.0639]; ws=[.25,.35,.25,.15]
def sim(sd_map,shift,n=200000):
    out=[]
    for _ in range(n):
        lev=0.0; tot=sum(dec)
        for k in range(22,32):
            lev+=random.gauss(0,s1) if k>22 else random.gauss(0,s1)
            tot+=path(k)+lev
        m=tot/31
        r=random.choices(rs,ws)[0]+shift
        out.append(NSA_NOV*m/st.mean(nov)*math.exp(random.gauss(0,sd_map))*F*r)
    return sorted(out)
S={'base':sim(0.0055,0.0),'stress':sim(0.0110,-0.015)}
for k,v in S.items(): print(k,'median %.2f  p1 %.2f p5 %.2f p95 %.2f p99 %.2f'%(v[len(v)//2],v[len(v)//100],v[len(v)//20],v[-len(v)//20],v[-len(v)//100]))
d=json.load(open(R+'crack-206/kxusgascpi_event_20261222T1330Z.json'))
def fee(C,p): return math.ceil(0.07*C*p*(1-p)*100-1e-9)/100
print('\nrung  yes_bid  yes_ask(size) | P_model base / stress | EV buy YES @ask 1 lot (fee) | EV 100 lots/lot (fee on 100) ')
for m in sorted(d['markets'],key=lambda m:int(m['ticker'].split('-T')[-1])):
    K=int(m['ticker'].split('-T')[-1]); 
    pb=sum(1 for x in S['base'] if x>K)/len(S['base']); ps=sum(1 for x in S['stress'] if x>K)/len(S['stress'])
    a=float(m['yes_ask_dollars']); b=float(m['yes_bid_dollars'] or 0); sz=float(m['yes_ask_size_fp'] or 0)
    ev1=pb-a-fee(1,a); ev1s=ps-a-fee(1,a); ev100=pb-a-fee(100,a)/100
    print(f'{K}  {b:.2f}  {a:.2f}({sz:g}) | {pb:.4f} / {ps:.4f} | base {ev1:+.3f} stress {ev1s:+.3f} | {ev100:+.3f}')
