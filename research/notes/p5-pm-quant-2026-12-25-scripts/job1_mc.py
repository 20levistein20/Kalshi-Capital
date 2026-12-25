"""Illustrative state probabilities for the package under a driftless-price GBM from the perp ref, with a settle-vs-Pyth basis.
A = Pyth 1-min close >= 90 at some minute in (now, Dec 31 24:00 ET) (touch recorded; discrete-monitoring shift applied);
B = ICE Feb-27 settlement at Dec 31 14:30 ET  > 90, modelled as Pyth(14:30) + b, b ~ N(0, s^2).
Package (YES WHEN + NO DIRY) pays [A] + [not B]. Hourly steps with Brownian-bridge crossing; NOT a pricing claim (basis s is a pure sensitivity)."""
import numpy as np, json, sys
sys.path.insert(0, __file__.rsplit("/", 1)[0])
import common as c
cd = json.load(open(c.ROOT + "/data/cache/perp_candles.json"))["candles"]["KXWTIFUTURE"]
hi = max(x[2] for x in cd if x[0] >= 1797285600 + 3600)  # period end > 12-14 22:00Z (17:00 ET)
print("max perp hourly high since 12-14 22:00Z (candle period end after window start): %.4f (units of 0.01 -> $%.2f)" % (hi, hi * 100))
S0 = 80.54; B = 90.0
T_days = (1798745400 - 1798187400) / 86400  # now ~ 12-25 08:30Z -> Dec 31 19:30Z
T = T_days / 365
rng = np.random.default_rng(20261225)
N = 400000
nsteps = int(T_days * 24)
dt = T / nsteps
shift = np.exp(0.5826 * 0.31 * np.sqrt(1 / (365 * 24 * 60)))
Bm = B / shift
print("T_days %.2f steps %d" % (T_days, nsteps))
for vol in (0.31, 0.36):
    x = np.full(N, np.log(S0)); touched = np.zeros(N, bool); lb = np.log(Bm)
    for i in range(nsteps):
        z = rng.standard_normal(N)
        xn = x + (-0.5 * vol**2) * dt + vol * np.sqrt(dt) * z
        # bridge crossing prob (zero-drift bridge in log space; drift term negligible within a step)
        a, b = lb - x, lb - xn
        pc = np.where((a > 0) & (b > 0), np.exp(-2 * a * b / (vol**2 * dt)), 1.0)
        touched |= (rng.random(N) < pc)
        x = xn
    ST = np.exp(x)
    for s in (0.0, 0.1, 0.3, 0.6):
        ice = ST + s * rng.standard_normal(N)
        Bst = ice > 90.0
        # a close at the 14:30 minute that is >= 90 is itself a touch
        A = touched | (ST >= Bm)
        pay = A.astype(int) + (~Bst).astype(int)
        print("vol %.2f basis sd $%.1f: P(A) %.4f P(B) %.4f | P(A,B) %.4f P(A,notB) %.4f P(notA,notB) %.4f P(notA,B)=loss state %.5f | pkg payoff mean %.4f  (=1+P(A)-P(B))" % (
            vol, s, A.mean(), Bst.mean(), (A & Bst).mean(), (A & ~Bst).mean(), (~A & ~Bst).mean(), (~A & Bst).mean(), pay.mean()))
