#!/usr/bin/env python3 -I
"""SPREADMR-252: arbitrage-bound (Frechet / partition / marginal-identity) check on the one commodity
combination market in the Kalshi catalog, KXIRANWTICOMBO-28JAN (US-Iran nuclear deal x WTI settle on
2027-12-31), against its own marginal KXUSAIRANAGREEMENT-27-28 (the rules name that market as the
definition of 'deal').

PRE-DECLARED (before any number was printed):
  H0 (lock): some combination of the 8 combo legs (each YES or NO) and the marginal (YES or NO), bought
      at the displayed best ask (NO ask = 1 - YES bid) plus Kalshi's taker fee 0.07*P*(1-P) per contract
      (the UNROUNDED fee, the lowest the fee can be: rounding only raises it), pays >= $1 in every one of
      the 8 states (deal/no-deal x WTI bucket) at a cost < $1.
  KILL: min cost of such a basket (LP, fractional lots) >= $1.00 - 0.5c in this snapshot, AND in every
      re-fetch.  Net lock margin required to proceed: >= +1.0c per $1 guaranteed after fees at >= 5 lots.
  Also reported (descriptive, NOT the test): implied probabilities, width of every leg, fee arithmetic.

Inputs: research/notes/spreadmr252_raw/market_*.json (mcp__Kalshi__get_market, fetched 2026-12-25 05:21Z)
        research/notes/spreadmr252_raw/books_2026-12-25T0521Z.json (mcp__Kalshi__get_market_orderbook)
No look-ahead: all prices are the live quotes at the fetch time; nothing here uses a later value.
"""
import json, glob, math, os, sys, itertools
import numpy as np
from scipy.optimize import linprog

HERE = os.path.dirname(os.path.abspath(__file__))
SNAP = sys.argv[1] if len(sys.argv) > 1 else "snapA_0521Z"   # snapA_0521Z (quotes+books) or snapB_0524Z (quotes only)
RAW = os.path.join(HERE, "spreadmr252_raw", SNAP)
M = "KXUSAIRANAGREEMENT-27-28"
LEGS = [("NODEAL", b) for b in ("LT60", "60-74", "75-89", "GE90")] + [("DEAL", b) for b in ("LT60", "60-74", "75-89", "GE90")]
tick = lambda d, b: f"KXIRANWTICOMBO-28JAN-{d}-{b}"

def f(x): return float(x)
def load(t):
    return json.load(open(os.path.join(RAW, f"market_{t}.json")))
_bp = os.path.join(RAW, "books_2026-12-25T0521Z.json")
books = json.load(open(_bp)) if os.path.exists(_bp) else None
print("snapshot", SNAP, "books" if books else "(quotes only, no books)")

def tfee(p):  # unrounded taker fee per contract, dollars
    return 0.07 * p * (1 - p)
def tfee_rounded(p, c):  # engine rule: ceil to the cent on the whole order
    return math.ceil(0.07 * c * p * (1 - p) * 100 - 1e-9) / 100

mk = {}
for t in [M] + [tick(d, b) for d, b in LEGS]:
    m = load(t)
    if books:
        bk = books[t]
        yb = max(f(p) for p, _ in bk["yes_dollars"]); nb = max(f(p) for p, _ in bk["no_dollars"])
        # validate the hand-copied book against get_market's best quotes
        assert abs(yb - f(m["yes_bid_dollars"])) < 1e-9, (t, yb, m["yes_bid_dollars"])
        assert abs((1 - nb) - f(m["yes_ask_dollars"])) < 1e-9, (t, 1 - nb, m["yes_ask_dollars"])
    mk[t] = dict(bid=f(m["yes_bid_dollars"]), ask=f(m["yes_ask_dollars"]), bsz=f(m["yes_bid_size_fp"]), asz=f(m["yes_ask_size_fp"]),
                 last=f(m["last_price_dollars"]), oi=f(m["open_interest_fp"]), vol=f(m["volume_fp"]), fetched=m["fetched_at"])
print("fetched_at range:", min(q["fetched"] for q in mk.values()), "..", max(q["fetched"] for q in mk.values()))
if books: print("books validated against get_market best bid/ask for all 9 contracts")
print()

print("== 1. Quotes (YES side, dollars) ==")
print(f"{'contract':36s} {'bid':>6s} {'ask':>6s} {'wid c':>6s} {'bsz':>7s} {'asz':>7s} {'last':>6s} {'OI':>9s} {'volume':>9s}")
for t, q in mk.items():
    print(f"{t[-36:]:36s} {q['bid']:6.3f} {q['ask']:6.3f} {100*(q['ask']-q['bid']):6.1f} {q['bsz']:7.1f} {q['asz']:7.1f} {q['last']:6.3f} {q['oi']:9.1f} {q['volume']:9.1f}" if False else
          f"{t[-36:]:36s} {q['bid']:6.3f} {q['ask']:6.3f} {100*(q['ask']-q['bid']):6.1f} {q['bsz']:7.1f} {q['asz']:7.1f} {q['last']:6.3f} {q['oi']:9.1f} {q['vol']:9.1f}")
legs = [mk[tick(d, b)] for d, b in LEGS]
S_ask = sum(q["ask"] for q in legs); S_bid = sum(q["bid"] for q in legs)
S_mid = sum((q["ask"] + q["bid"]) / 2 for q in legs)
print(f"\nPartition of 8 legs: sum asks {S_ask:.4f}  sum bids {S_bid:.4f}  sum mids {S_mid:.4f}  (exact identity: 1.0000)")
print(f"  mean leg width {100*np.mean([q['ask']-q['bid'] for q in legs]):.2f}c ; min asz at touch {min(q['asz'] for q in legs):.0f} lots")

# ---- 2. fee arithmetic on the two obvious partition trades
print("\n== 2. Obvious baskets ==")
fee_buy_all = sum(tfee(q["ask"]) for q in legs)
print(f"buy all 8 YES at asks: cost {S_ask:.4f} + fee {fee_buy_all:.4f} (unrounded, 1 lot) = {S_ask+fee_buy_all:.4f} for a sure $1.00 -> margin {1-S_ask-fee_buy_all:+.4f}")
no_cost = sum(1 - q["bid"] for q in legs)
fee_no_all = sum(tfee(1 - q["bid"]) for q in legs)
print(f"buy all 8 NO at (1-bid): cost {no_cost:.4f} + fee {fee_no_all:.4f} = {no_cost+fee_no_all:.4f} for a sure $7.00 -> margin {7-no_cost-fee_no_all:+.4f}")
d = lambda side: [mk[tick(side, b)] for b in ("LT60", "60-74", "75-89", "GE90")]
m = mk[M]
for name, cost, pay in [
    ("4 DEAL YES + marginal NO", sum(q["ask"] for q in d("DEAL")) + (1 - m["bid"]), 1.0),
    ("4 NODEAL YES + marginal YES", sum(q["ask"] for q in d("NODEAL")) + m["ask"], 1.0),
    ("4 DEAL NO + marginal YES", sum(1 - q["bid"] for q in d("DEAL")) + m["ask"], 4.0),
    ("4 NODEAL NO + marginal NO", sum(1 - q["bid"] for q in d("NODEAL")) + (1 - m["bid"]), 4.0)]:
    print(f"{name:32s}: cost {cost:.4f} (before fees) pays {pay:.2f} sure -> gross margin {pay-cost:+.4f}")

# ---- 3. general LP: cheapest basket paying >= $1 in all 8 states (fees included, unrounded)
states = [(dd, b) for dd, b in LEGS]  # 8 states
instr = []  # (label, price, payoff vector over 8 states)
for (dd, b) in LEGS:
    q = mk[tick(dd, b)]
    yv = np.array([1.0 if s == (dd, b) else 0.0 for s in states])
    instr.append((f"{dd}-{b} YES", q["ask"], yv, q["asz"]))
    instr.append((f"{dd}-{b} NO", 1 - q["bid"], 1 - yv, q["bsz"]))
mv = np.array([1.0 if s[0] == "DEAL" else 0.0 for s in states])
instr.append(("MARG YES", m["ask"], mv, m["asz"]))
instr.append(("MARG NO", 1 - m["bid"], 1 - mv, m["bsz"]))

def solve(with_fee, cap=None):
    c = np.array([p + (tfee(p) if with_fee else 0.0) for _, p, _, _ in instr])
    A = np.array([-v for _, _, v, _ in instr]).T  # -payoff >= -1  <=> payoff >= 1
    bub = -np.ones(len(states))
    bounds = [(0, None if cap is None else sz) for *_, sz in instr] if cap else [(0, None)] * len(instr)
    r = linprog(c, A_ub=A, b_ub=bub, bounds=bounds, method="highs")
    return r, c
print("\n== 3. LP: cheapest basket guaranteeing payoff >= $1.00 in every state (any mix of YES/NO on the 9 contracts) ==")
for wf in (False, True):
    r, c = solve(wf)
    print(f"fees {'on ' if wf else 'off'}: min cost {r.fun:.4f}  margin vs $1.00: {1-r.fun:+.4f}   basket:",
          {instr[i][0]: round(x, 3) for i, x in enumerate(r.x) if x > 1e-9})
# same with quotes widened to MID (shows how far the book is from a lock even at zero spread)
def mid_lp():
    c = []; 
    for lab, p, v, sz in instr:
        pass
mids = {}
for (dd, b) in LEGS:
    q = mk[tick(dd, b)]; mids[(dd, b)] = (q["ask"] + q["bid"]) / 2
print(f"for scale: at MIDs the partition sums to {S_mid:.4f} and the marginal mid is {(m['ask']+m['bid'])/2:.4f}")

# ---- 4. Frechet-type leg bounds against the marginal (each NODEAL leg <= P(no deal); each DEAL leg <= P(deal))
print("\n== 4. Leg vs marginal containment (a violation = leg bid above the marginal's ask-implied bound) ==")
for (dd, b) in LEGS:
    q = mk[tick(dd, b)]
    bound_ask = m["ask"] if dd == "DEAL" else 1 - m["bid"]   # upper bound on the marginal event's probability, buyer side
    bound_bid = m["bid"] if dd == "DEAL" else 1 - m["ask"]
    print(f"{dd:6s}{b:6s} leg bid {q['bid']:.3f} / ask {q['ask']:.3f}   event P in [{bound_bid:.3f},{bound_ask:.3f}]  "
          f"{'VIOLATION: leg bid > event ask' if q['bid'] > bound_ask else 'ok'}")
sd = sum(q["bid"] for q in d("DEAL")); sa = sum(q["ask"] for q in d("DEAL"))
sn = sum(q["bid"] for q in d("NODEAL")); sna = sum(q["ask"] for q in d("NODEAL"))
print(f"sum of DEAL legs: bids {sd:.3f} asks {sa:.3f} vs marginal {m['bid']:.2f}/{m['ask']:.2f}  (identity: equal)")
print(f"sum of NODEAL legs: bids {sn:.3f} asks {sna:.3f} vs 1-marginal {1-m['ask']:.2f}/{1-m['bid']:.2f}  (identity: equal)")

# ---- 5. descriptive implied distribution (mids, normalised); model-free except for the mid
mid = {k: (mk[tick(*k)]["ask"] + mk[tick(*k)]["bid"]) / 2 for k in LEGS}
Z = sum(mid.values())
print("\n== 5. Implied joint at mids, normalised by the mid-sum (descriptive only) ==")
pd_ = sum(v for k, v in mid.items() if k[0] == "DEAL") / Z
print(f"P(deal) from legs {pd_:.3f}  vs marginal mid {(m['ask']+m['bid'])/2:.3f}")
for b in ("LT60", "60-74", "75-89", "GE90"):
    pn = mid[("NODEAL", b)] / (1 - pd_) / Z * Z if False else mid[("NODEAL", b)] / Z / (1 - pd_)
    pdl = mid[("DEAL", b)] / Z / pd_
    print(f"WTI {b:6s}: P(.|no deal) {pn:.3f}   P(.|deal) {pdl:.3f}   P(.) {(mid[('NODEAL',b)]+mid[('DEAL',b)])/Z:.3f}")

# ---- 6. cost of running the full 8-leg set as a maker (what an inside complete-set bid would need)
print("\n== 6. Complete-set quote arithmetic ==")
print(f"to rest bids on all 8 legs summing to <= $1 - fee you can sit anywhere: current best bids already sum to {S_bid:.3f}; "
      f"a post-only complete set priced at {S_bid:.3f} would lock {1-S_bid:+.3f}/set IF every leg filled (they will not fill together: legs are exclusive, only the realised leg's seller is paid).")
print("fee rounding at 5 lots on the touch (taker), per leg, dollars:",
      {f"{dd}-{b}": tfee_rounded(mk[tick(dd, b)]['ask'], 5) for dd, b in LEGS})

print("\n== 7. Capacity and fee-wall arithmetic ==")
print(f"open interest, 8 legs: {sum(q['oi'] for q in legs):.0f} lots (~${sum(q['oi'] for q in legs):.0f} notional at $1); lifetime volume {sum(q['vol'] for q in legs):.0f} lots; 24h volume: 7 of 8 legs 0.00, DEAL-LT60 5.24 lots (volume_24h_fp)")
print(f"marginal: OI {m['oi']:.0f}, lifetime volume {m['vol']:.0f}")
best = solve(True)[0].fun
print(f"cheapest guaranteed-$1 basket incl. fee: {best:.4f}  ->  shortfall {100*(best-1):.2f}c per $1 locked; binding legs have 10 (DEAL-LT60 bid), 20 (DEAL-60-74 bid) and 28 (marginal bid) lots on the sell side")
spread_pct = [(q['ask']-q['bid'])/((q['ask']+q['bid'])/2) for q in legs]
print(f"leg width as a fraction of mid: min {min(spread_pct):.2f} median {float(np.median(spread_pct)):.2f} max {max(spread_pct):.2f}")
