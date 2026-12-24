"""(5) Settlement scenarios for the held YES legs, weighted by the newest W-28 rung mids. Rungs are strictly 'above'."""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from common import *

frames, _ = frames_fills()
p34, p36 = ACC["pos"][R34 + ":Y"], ACC["pos"][R36 + ":Y"]
q34, a34, q36, a36 = p34["q"], p34["avg"], p36["q"], p36["avg"]
fees = p34["fee"] + p36["fee"]
cost = q34 * a34 + q36 * a36
e = ladder(frames[-1], W28)
m = {mk.id: mk for mk in e["ms"]}
b4, k4, b6, k6 = m[R34].yb, m[R34].ya, m[R36].yb, m[R36].ya
print(f"frame {T(frames[-1]['ts'])}: >3.34 bid {b4} ask {k4}; >3.36 bid {b6} ask {k6}; crossing {G.crossing(e['rows'])['x']:.4f}")
print(f"legs: {q34:g} @ {a34} (>3.34), {q36:g} @ {a36} (>3.36); cost ${cost:.2f} + entry fees ${fees:.2f}")
pay = [("print <= 3.34", 0.0), ("3.34 < print <= 3.36", q34), ("print > 3.36", q34 + q36)]
print("\nP&L at settlement (no settlement fee):")
for n, v in pay:
    print(f"  {n:22s} ex-fees {v - cost:+8.2f}   net of entry fees {v - cost - fees:+8.2f}")
for label, x4, x6 in (("mids (>3.36 has no bid: ask/2)", None, None), ("low: bids", b4, b6 or 0.0), ("high: asks", k4, k6)):
    x4 = x4 if x4 is not None else (b4 + k4) / 2
    x6 = x6 if x6 is not None else ((b6 or 0.0) + k6) / 2
    pr = (1 - x4, x4 - x6, x6)
    ev = sum(p * (v - cost - fees) for p, (_n, v) in zip(pr, pay))
    print(f"\n{label}: P = {pr[0]:.3f} / {pr[1]:.3f} / {pr[2]:.3f}; expected P&L under the ladder ${ev:+.2f} net of entry fees")
ctx = H.Ctx(frames, len(frames) - 1, {})
sell = q34 * b4 - ctx.fee(R34, b4, q34)
print(f"\nsell >3.34 now at bid {b4}: proceeds ${sell:.2f} after fee ${ctx.fee(R34, b4, q34):.2f}; >3.36 has {'no bid (cannot be sold)' if not b6 else 'bid %s' % b6}")
print(f"  book P&L if sold now (3.36 leg marked 0): ${sell - cost - fees:+.2f}")
ev_hold = q34 * (b4 + k4) / 2 + q36 * ((b6 or 0) + k6) / 2
print(f"  ladder-mid value of holding both ${ev_hold:.2f} minus sell-now ${sell:.2f} = ${ev_hold - sell:+.2f} (ladder's own numbers: half spread + fee, not edge)")
print(f"\naccount: cash {ACC['cash']:.2f}, realised {ACC['real']:.2f}, fees {ACC['fees']:.2f}")
for n, v in pay:
    print(f"  final equity if {n:22s} ${ACC['cash'] + v:.2f} ({ACC['cash'] + v - 1250:+.2f} on $1,250)")
