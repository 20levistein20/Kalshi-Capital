#!/usr/bin/env python3
"""P8 quant 2026-12-24 (bell B): first multi-rung read of the 12-28 WTI ladder (KXWTI-26DEC2818) vs the perp ref.
READ-ONLY on data/snaps frames (no network, no clock). The connector read at 18:28:47Z is hard-copied below
from get_market / get_market_orderbook / get_perps_market (public tools) and labelled as such.
Method (the m5/m6 one): probit-OLS of strike on z=Phi^-1(P(above)), P = YES mid, rungs with 0.05<P<0.95 and spread<=0.06;
centre = mean(K) - slope*mean(z) ; basis = centre - perp ref*100.  Run: python3 -I <this file>
"""
import gzip, json, glob, os, sys
from statistics import NormalDist
sys.dont_write_bytecode = True
N = NormalDist()
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

def fit(pts):
    z = [N.inv_cdf(p) for _, p in pts]; K = [k for k, _ in pts]
    n = len(z); mz = sum(z)/n; mk = sum(K)/n
    s = sum((a-mz)*(b-mk) for a, b in zip(z, K)) / sum((a-mz)**2 for a in z)
    return mk - s*mz, abs(s)

print("frames (data/snaps/2026-12-24), newest 14")
for p in sorted(glob.glob(os.path.join(ROOT, 'data/snaps/2026-12-24/*.json.gz')))[-14:]:
    b = json.load(gzip.open(p))
    ref = b['perps']['P:KXWTIFUTURE']['ref'] * 100
    rows = sorted((m['strike']['floor'], m.get('yb'), m.get('ya')) for m in b['markets'] if 'KXWTI-26DEC2818' in m['id'])
    q = [(K, (yb+ya)/2) for K, yb, ya in rows if yb is not None and ya is not None and ya-yb <= 0.06 and 0.05 < (yb+ya)/2 < 0.95]
    line = f"{os.path.basename(p)[:4]}Z ref {ref:7.3f} rungs {len(rows)} quoted {len(q)}"
    if len(q) >= 3:
        mu, s = fit(q); line += f"  centre {mu:7.3f} sd {s:.3f} basis {mu-ref:+.3f}"
    print(line)

# Connector reads, 2026-12-24T18:28:47Z (public get_market / get_market_orderbook / get_perps_market). Best YES bid = max
# yes level, best NO bid = max no level -> YES ask = 1 - best NO bid.
conn = {79.99: (0.71, 1-0.25), 81.49: (0.34, 1-0.62), 81.99: (0.22, 1-0.74)}
q = [(K, (b+a)/2) for K, (b, a) in conn.items()]
mu, s = fit(q); ref = 80.81
print(f"\nconnector 18:28:47Z  rungs {q}\n  centre {mu:.3f} sd {s:.3f}  perp ref 80.81 (reference_price 0.8081)  basis {mu-ref:+.3f}")
# crude standard error: +-2c on each rung mid moves the centre by about +-2c / local density
dens = 0.37/1.5
print(f"  rough SE of centre from 2c rung noise: {0.02/dens:.2f} (density {dens:.3f}/$)")
print("Predictions registered earlier: m4 zero basis -> 0.00 ; m5/H_CM roll model on 12-28 -> +0.19..+0.23")
