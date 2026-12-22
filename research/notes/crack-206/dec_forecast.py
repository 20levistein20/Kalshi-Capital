"""CRACK-206 step 2: December 2026 SA gasoline CPI forecast from AAA-to-date + ladder-implied remainder + seasonal ratio, vs the KXUSGASCPI ladder.
Design (declared before computing): mapping error sd = 0.0048 (aaa_cpi_map.out.txt, n=9) ; seasonal Dec/Nov ratio candidates from BLS releases (below);
remaining-day path = ladder crossings (D-22 3.3524, W-28 3.3633, M-31 3.3693; PASSTHROUGH-406 note, snapshot 06:29Z) linearly interpolated.
Run: python3 -I research/notes/crack-206/dec_forecast.py"""
import csv, math, statistics as st, json, datetime as dt
from math import erf, sqrt
R='research/notes/'
rows=[r for r in csv.DictReader(open(R+'p4-aaa-history-2026-12-22/gas_prints.csv'))]
dec={r['date']:float(r['mid']) for r in rows if r['date'].startswith('2026-12')}
nov={r['date']:float(r['mid']) for r in rows if r['date'].startswith('2026-11')}
print('Nov days',len(nov),'mean',round(st.mean(nov.values()),4),' Dec days to date',len(dec),'last',max(dec),'mean',round(st.mean(dec.values()),4))
assert len(nov)==30
# remaining path
def path(d22,d28,d31):
    out={}
    for k in range(22,32):
        if k<=28: out[k]=d22+(d28-d22)*(k-22)/6
        else: out[k]=d28+(d31-d28)*(k-28)/3
    return out
NSA_NOV=337.531; SA_NOV=347.809; f_nov=SA_NOV/NSA_NOV
print('Nov SA/NSA factor',round(f_nov,5))
ratios={'2025 Jan-26 vintage (SA -0.5, NSA -5.3)':0.995/(261.466/276.152),'2025 Feb-26 vintage (SA -0.3)':0.997/(261.466/276.152),
        '2024 (SA +4.4)':1.044/(270.667/273.570),'2023 (SA +0.2)':1.002/(280.289/297.598)}
for k,v in ratios.items(): print(f'seasonal Dec/Nov ratio {k}: {v:.4f}')
base_r=ratios['2025 Feb-26 vintage (SA -0.3)']
def ph(x): return 0.5*(1+erf(x/sqrt(2)))
for name,(a,b,c) in {'ladder path':(3.3524,3.3633,3.3693),'flat at 12-21 print':(3.3403,3.3403,3.3403),'-1c/day for 10d':(3.33,3.27,3.24)}.items():
    p=path(a,b,c); allv=list(dec.values())+list(p.values()); mean=st.mean(allv)
    nsa=NSA_NOV*mean/st.mean(nov.values())*math.exp(-0.0019)  # mean map error -0.0019 NOT applied in headline; shown
    nsa0=NSA_NOV*mean/st.mean(nov.values())
    print(f'\n[{name}] Dec AAA mean {mean:.4f}  ratio to Nov {mean/st.mean(nov.values()):.4f}  NSA {nsa0:.2f}')
    for rn,r in ratios.items():
        print(f'   SA centre with {rn}: {nsa0*f_nov*r:.2f}')
# headline
p=path(3.3524,3.3633,3.3693); mean=st.mean(list(dec.values())+list(p.values()))
nsa0=NSA_NOV*mean/st.mean(nov.values())
for r_sd in (0.004,0.007):
    sd=math.sqrt(0.0048**2+r_sd**2+0.0017**2)
    print(f'\nheadline: seasonal ratio {base_r:.4f} sd {r_sd}; total ln-sd {sd:.4f}')
    c=nsa0*f_nov*base_r
    print(' centre',round(c,2),'sd idx pts',round(c*sd,2))
    for K in range(314,344,2):
        print(f'  P(>{K}) model {1-ph((math.log(K/c))/sd):.3f}')
