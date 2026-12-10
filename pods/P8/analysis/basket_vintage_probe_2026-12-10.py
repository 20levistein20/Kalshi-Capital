"""P8 analysis (PM shift 2026-12-10 ~21:51Z): is a near-close KXBTC NO-basket "overround" a same-instant
fact or a mixed-vintage artifact?

Data: four rounds of Kalshi public orderbooks (connector `get_market_orderbook`, the four calls of a round
issued in parallel, so each round is one instant to within ~1 s) on the four near-money $250 brackets of
KXBTC-26DEC1017 (close 22:00:00Z), 8-9 minutes before close: the window P8-10 fired in on 12-10 00:56Z
and 05:54Z. Best YES bid per leg (0 = empty YES side). Round 1 was fetched between 21:51:15Z and
21:51:31Z (event_odds at :15, round 2 at :31); rounds 2-4 at 21:51:31, :37, :43.

The NO-basket over k legs of a mutually exclusive event costs sum(1 - yes_bid) and pays >= k-1, so its
gross edge is sum(yes_bid) - 1. P8-10 fills every leg from depth `lv`, and the engine fetches `lv` one
GET per ticker in `set` order (engine/runner.py:183-187 builds `watch` as a set; engine/fetch.py:60-62),
~6 req/s effective on a fast tick (health.json: 596 requests in a 95 s fetch, 175 depth books), so legs
of one basket are quoted seconds apart in random order. "mixed" below = the best sum obtainable by
taking each leg from any round, i.e. what a fetch that is 6-20 s wide across legs can show.
Run: python3 pods/P8/analysis/basket_vintage_probe_2026-12-10.py
"""
import itertools
import math

LEGS = ["B46875", "B47125", "B47375", "B47625"]
ROUNDS = {                      # best YES bid per leg
    "r1 ~21:51:2x": [0.00, 0.13, 0.81, 0.04],
    "r2 21:51:31": [0.00, 0.18, 0.76, 0.04],
    "r3 21:51:37": [0.00, 0.25, 0.69, 0.02],
    "r4 21:51:43": [0.00, 0.25, 0.69, 0.01],
}


def taker_fee_pc(p, q=100):
    """Kalshi taker fee per contract at lot q (engine/fees.py formula)."""
    return math.ceil(0.07 * q * p * (1 - p) * 100 - 1e-9) / 100 / q


def basket(yb):
    legs = [y for y in yb if y > 0]                 # a leg with no YES bid has NO ask 1.00: never in a basket
    gross = sum(legs) - 1.0
    fees = sum(taker_fee_pc(1 - y) for y in legs)   # we buy NO at 1 - yes_bid
    return gross, gross - fees, len(legs)


print("same-instant rounds:")
for name, yb in ROUNDS.items():
    g, n, k = basket(yb)
    print(f"  {name:14s} sum YES bid {sum(yb):.2f}  legs {k}  gross {g:+.2f}  net {n:+.3f}")

names = list(ROUNDS)
best = None
for pick in itertools.product(range(len(names)), repeat=len(LEGS)):
    yb = [ROUNDS[names[r]][i] for i, r in enumerate(pick)]
    g, n, k = basket(yb)
    if best is None or n > best[1]:
        best = (g, n, k, [names[r].split()[0] for r in pick])
print(f"mixed vintage best: gross {best[0]:+.2f} net {best[1]:+.3f} legs {best[2]} rounds per leg {best[3]}")

r1, r3 = ROUNDS[names[0]], ROUNDS[names[2]]
print("leg moves r1 -> r3 (~10-20 s):", {LEGS[i]: round(r3[i] - r1[i], 2) for i in range(4)})
