"""OVERREACT-837 step 5: break-even width understatement of the 'outside' bracket (buy NO@K1 + YES@K2, adjacent strikes 0.5c apart)
against the repo fee code and the quoted spreads. Centre at the bracket midpoint (best case for the body, worst case for the outside buyer
is a centre at an edge; both shown). python3 -I research/notes/overreact-837-breakeven.py"""
import sys; sys.path.insert(0,'.')
from engine.fees import kalshi_fee
from statistics import NormalDist
N=NormalDist()
def p_in(s,off,w=0.5):   # P(K1 < X <= K2), centre offset 'off' cents from the bracket midpoint, quoted sd s cents
    return N.cdf((w/2-off)/s)-N.cdf((-w/2-off)/s)
for px in (0.3,0.5,0.7):
    print('taker fee 100 lots at %.2f: %.2fc per contract per leg'%(px,kalshi_fee(px,100)))
wall_fee=(kalshi_fee(0.5,100)*2)/100   # two legs near 0.5
for half_spread in (0.01,0.015,0.02):
    wall=wall_fee+2*half_spread
    print('\nhalf-spread %.1fc/leg -> wall = fee %.3f + spread %.3f = %.3f per $1 pair'%(half_spread*100,wall_fee,2*half_spread,wall))
    for sq in (0.3,0.5,0.75):
        for off in (0.0,0.25):
            base=1-p_in(sq,off)
            lo,hi=1.0,6.0
            for _ in range(60):
                m=(lo+hi)/2
                (lo,hi)=(m,hi) if (1-p_in(sq*m,off))-base<wall else (lo,m)
            print('  quoted sd %.2fc, centre %.2fc off bracket mid: priced P(outside) %.3f; true sd must be x%.2f (%.2fc) to break even'%(sq,off,base,hi,sq*hi))
