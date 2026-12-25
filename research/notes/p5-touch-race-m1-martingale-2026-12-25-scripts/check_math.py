import os, sys, math, importlib
sys.path.insert(0, os.environ.get('P5M1_REPO', '/home/claude/kalshi-capital'))
P = importlib.import_module('strategies.p5_path.p5_touch_race')
M = importlib.import_module('strategies.p5_path.p5_touch_race_m1')
par, mut = P.TouchRace(), M.TouchRaceM1()
print("1) reduces to martingale closed form when deadline term negligible (T=1y, vol .17)")
for S,L,U in [(3656.5,3500,3850),(3640,3500,3850),(3675,3500,3850),(3500*1.05,3500,3850),(80,73,81),(0.9,0.8,1.0)]:
    pm = (U-S)/(U-L)     # P(lower first) martingale
    # YES = lower first means A=L
    m = mut.race(S,L,U,1.0,0.17); p = par.race(S,L,U,1.0,0.17)
    pu = mut.race(S,U,L,1.0,0.17)
    print(f"  S={S} L={L} U={U}: martingale {pm:.6f} mutant {m:.6f} parent {p:.6f} mutant_upper {pu:.6f} (1-pm {1-pm:.6f}) diff mut-parent {m-p:+.4f}")
print("2) nu=0 recovers parent exactly:")
import random
random.seed(1)
mx=0
for _ in range(2000):
    w=random.uniform(.02,.5); x=random.uniform(.05,.95)*w; tau=random.uniform(1e-4,2)
    mx=max(mx,abs(M.TouchRaceM1.exit_up(x,w,tau,0.0)-P.TouchRace.exit_up(x,w,tau)))
print("  max |diff| over 2000 random draws:", mx)
print("3) up+dn<=1 and monotone in tau (random):")
bad=0
for _ in range(2000):
    w=random.uniform(.02,.5); x=random.uniform(.05,.95)*w; tau=random.uniform(1e-4,2)
    a=M.TouchRaceM1.exit_up(x,w,tau,-.5)+M.TouchRaceM1.exit_up(w-x,w,tau,.5)
    b=M.TouchRaceM1.exit_up(x,w,tau*1.5,-.5)
    c=M.TouchRaceM1.exit_up(x,w,tau,-.5)
    if a>1+1e-6 or b<c-1e-6: bad+=1
print("  violations:",bad)
