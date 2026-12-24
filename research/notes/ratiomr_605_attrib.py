"""RATIOMR-605 step 2: the one-leg PITCH in numbers (what an OU-true world would pay a one-leg trade) against what the walk-forward in
ratiomr_605_oneleg.py realised.  In-sample (optimistic by construction), aluminium/copper and Brent/WTI and platinum/palladium.
For each pair: AR(1) on consecutive 1-hour steps of x = ln(A/B): b; each leg's next-hour log return regressed on the same lagged deviation
(slopes sA, sB, with sA - sB = b); the leg's share of the reversion; predicted one-leg gross at |z| = 2 over h = 12 hours = share * (1-(1+b)^h) * 2 * sd_eq.
Run from the repo root:  python3 -I research/notes/ratiomr_605_attrib.py   (numpy only; read-only on data/)"""
import json, math, os
import numpy as np
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
cand = json.load(open(os.path.join(ROOT, "data/cache/perp_candles.json")))["candles"]
def hc(t): return {int(r[0]): float(r[4]) for r in cand[t] if r[4] is not None}
def ols(u, y):
    um, ym = u.mean(), y.mean(); suu = ((u-um)**2).sum(); b = ((u-um)*(y-ym)).sum()/suu
    a = ym-b*um; r = y-a-b*u; se = math.sqrt((r**2).sum()/(len(u)-2)/suu); return a, b, b/se, se
for name, ta, tb in [("ALUMINUM/COPPER","KXALUMINUMPERP","KXCOPPERPERP"),("BRENT/WTI","KXBRENTFUTURE","KXWTIFUTURE"),("PLATINUM/PALLADIUM","KXPLATINUMPERP","KXPALLADIUMPERP")]:
    A, B = hc(ta), hc(tb); ks = np.array(sorted(set(A)&set(B)))
    la = np.log([A[k] for k in ks]); lb = np.log([B[k] for k in ks]); x = la-lb
    m = np.diff(ks) == 3600
    dow = ((ks//86400)+3)%7; hr=(ks%86400)//3600
    wk = ((dow==4)&(hr>=22))|(dow==5)|((dow==6)&(hr<23))
    m &= ~wk[:-1] & ~wk[1:]
    u = x[:-1][m]; dx = np.diff(x)[m]; da = np.diff(la)[m]; db = np.diff(lb)[m]
    _,b,t,se = ols(u,dx); _,sa,ta_,_ = ols(u,da); _,sb,tb_,_ = ols(u,db)
    sd_eq = x[~wk].std()
    h = 12
    frac = 1-(1+b)**h if -1<b<0 else float('nan')
    print("%-20s steps %d  b %.4f (t %.2f)  half-life %.1f h | slope A %.4f (t %.2f)  slope B %.4f (t %.2f) | sd of x %.1f bps" % (name, m.sum(), b, t, math.log(2)/-math.log1p(b) if -1<b<0 else float('inf'), sa, ta_, sb, tb_, sd_eq*1e4))
    if -1<b<0:
        shA = -sa/(-b) if b else float('nan'); shB = sb/(-b)    # A falls when x high (sa<0): share of reversion done by A is -sa/(-b)... computed as sa/b
        shA = sa/b; shB = -sb/b
        print("   reversion shares: A %.2f  B %.2f (sum %.2f);  fraction of a deviation closed in %d h: %.2f" % (shA, shB, shA+shB, h, frac))
        for z in (2.0,):
            dev = z*sd_eq*1e4
            print("   in-sample predicted gross at |z| = %.1f (dev %.0f bps): pair %.0f bps, A alone %.0f, B alone %.0f  (zero lag, in-sample, optimistic)" % (z, dev, dev*frac, dev*frac*shA, dev*frac*shB))
