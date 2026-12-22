"""CRACK-206 step 3 (out-of-sample check of the mapping): EIA monthly regular retail price (FRED GASREGM, opened 2026-12-22) vs BLS NSA gasoline CPI.
Declared before running: the 2025 pairs (Dec24..May25) were NOT used to build the mapping; claim = |ln err| sd < 0.01 and no pair worse than 0.02.
Run: python3 -I research/notes/crack-206/eia_cpi_map.py"""
import math, statistics as st
EIA={'2024-10':3.137,'2024-11':3.053,'2024-12':3.018,'2025-01':3.076,'2025-02':3.121,'2025-03':3.096,'2025-04':3.171,'2025-05':3.150,'2025-06':3.150,
'2025-07':3.125,'2025-08':3.133,'2025-09':3.166,'2025-10':3.060,'2025-11':3.050,'2025-12':2.894,'2026-01':2.809,'2026-02':2.908,'2026-03':3.638,'2026-04':4.103,
'2026-05':4.479,'2026-06':4.050,'2026-07':3.932,'2026-08':4.058,'2026-09':4.355,'2026-10':4.310,'2026-11':3.820}
NSA={'2023-11':297.598,'2023-12':280.289,'2024-11':273.570,'2024-12':270.667,'2025-01':275.527,'2025-02':279.059,'2025-03':276.558,'2025-04':284.526,'2025-05':282.614,
'2025-11':276.152,'2025-12':261.466,'2026-01':254.887,'2026-02':263.378,'2026-03':328.874,'2026-04':365.392,'2026-05':396.961,'2026-06':358.518,'2026-07':350.846,
'2026-08':359.738,'2026-09':383.182,'2026-10':380.510,'2026-11':337.531}
def nxt(m): y,mo=map(int,m.split('-')); return f'{y+(mo==12)}-{(mo%12)+1:02d}'
rows=[]
for a in sorted(NSA):
    b=nxt(a)
    if b in NSA and a in EIA and b in EIA:
        n=math.log(NSA[b]/NSA[a]); x=math.log(EIA[b]/EIA[a]); rows.append((b,n,x,n-x))
print('month  dlnCPI_NSA  dlnEIA  err')
for r in rows: print(r[0],f'{r[1]:+.4f} {r[2]:+.4f} {r[3]:+.4f}')
for name,sel in (('all',rows),('2025 pairs (out-of-sample, Dec24..May25)',[r for r in rows if r[0]<'2025-06']),('2025-12..2026-11',[r for r in rows if r[0]>='2025-12'])):
    e=[r[3] for r in sel]; print(f'{name}: n={len(e)} mean {st.mean(e):+.4f} sd {st.stdev(e):.4f} max|e| {max(abs(x) for x in e):.4f}')
