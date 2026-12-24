"""STORAGE-315: break-even daily sd of EIA HH spot for buying NO on KXNGASMAX-26DEC31-P4.00 at the 12-24 07:34Z quote (YES bid 0.06),
S0 = 2.70 (FRED DHHNGSP 2026-12-22, EXT), 6 remaining EIA dates, BGK-shifted reflection as in storage_315_spot_anchor.py; and the Jan-2026 episode's step sizes (EXT: EIA Natural Gas Weekly Update, spot 2.95 / 3.13 / 3.98 / 4.98 on Jan 15, 16, 20, 21 2026)."""
import math
phi=lambda x:0.5*(1+math.erf(x/math.sqrt(2)))
def p(S0,sd,N,B=4.005): return min(1,2*(1-phi(math.log(B*math.exp(0.5826*sd)/S0)/(sd*math.sqrt(N)))))
lo,hi=0.01,1.0
for _ in range(60):
    m=(lo+hi)/2
    if p(2.70,m,6)<0.056: lo=m
    else: hi=m
print('EV of NO at 0.94 = (1-P) - 0.94 - 0.004 fee; break-even P = 0.056')
print('break-even sd_d %.4f (annualised %.2f) -> P %.4f; move needed ln(4.005/2.70) = %.4f'%(lo,lo*math.sqrt(252),p(2.70,lo,6),math.log(4.005/2.70)))
for sd in (0.0341,0.0763,0.0962,0.1183,0.1927):
    P=p(2.70,sd,6); print('  sd_d %.4f  P(YES) %.4f  EV of NO %+.2fc/contract'%(sd,P,(1-P-0.94-0.004)*100))
r=[math.log(3.13/2.95),math.log(3.98/3.13),math.log(4.98/3.98)]
print('Jan-2026 steps (Jan15->16, 16->20, 20->21):',[round(x,4) for x in r],'rms %.4f'%math.sqrt(sum(x*x for x in r)/3),' total ln(4.98/2.95)=%.4f in 3 steps'%math.log(4.98/2.95))
