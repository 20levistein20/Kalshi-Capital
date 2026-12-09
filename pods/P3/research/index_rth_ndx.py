"""Nasdaq-100 sibling anchors in US cash hours (read-only, no network). P3 researcher, 2026-12-09.

Question: during RTH (14:30-21:00Z), for KXNASDAQ100-26DEC09H1600 (100-pt MECNET brackets + 2 open tails) and the
same-close KXNASDAQ100U-26DEC09H1600 threshold ladder (10-pt "above" rungs), is
  (A) FORWARD anchor: bracket [lo, lo+99.99] = T(>lo-0.01) - T(>lo+99.99); band = [bid(T_lo)-ask(T_hi), ask(T_lo)-bid(T_hi)]
      tighter than the bracket's own book, and
  (B) REVERSE anchor: T(>K-0.01) = sum of brackets with floor >= K (incl. the top "above 27799.99" tail)
      = 1 - sum of brackets with cap < K (incl. the bottom "below 25000" tail);
      band from above = [sum bids, sum asks]; from below = [1 - sum asks, 1 - sum bids]
      tighter than the rung's own book?
  (C) locks (book crossing the other side's band) and whether they survive taker fees ceil(0.07*C*P*(1-P)) per leg.

Every quote below is transcribed from Kalshi connector results (get_event_odds for the bracket event, get_market for
rungs, get_market_orderbook for depth), with the result's fetched_at (UTC). A missing bid is stored as None and
counts as 0 in a sum of bids (you cannot sell that leg, so the implied bid is then only a lower bound); no ask was
missing on any leg used. Sizes are the touch sizes (contracts). vol / vol24 are volume_fp / volume_24h_fp.
Usage: python3 pods/P3/research/index_rth_ndx.py
"""
import math
import statistics

# Ladder structure (verified from rules_primary, see the report): bottom tail "below 25000", 28 brackets
# [F, F+99.99] for F = 25000..27700 step 100 (ticker B{F+50}), top tail "above 27799.99".
BOT, TOP = "BOT", "TOP"
FLOORS = list(range(25000, 27800, 100))

# Bracket quotes per round: floor (or BOT/TOP) -> (yes_bid, yes_ask, bid_size, ask_size, vol, vol24)
# Rungs per round: K (rung "above K-0.01", ticker T{K-0.01}) -> (yes_bid, yes_ask, bid_size, ask_size, vol, vol24)

ROUNDS = {}

# ---- Round 0: 14:28:43Z brackets (get_event_odds), 77 s BEFORE the 14:30Z open; only T26599.99 pulled (14:29:00Z).
ROUNDS["R0"] = {
    "t_brackets": "2026-12-09T14:28:43Z", "t_rungs": "2026-12-09T14:29:00Z", "rth": False,
    "brackets": {
        TOP: (None, 0.02, 0, 566, 0, 0),
        27700: (None, 0.02, 0, 566, 0, 0), 27600: (None, 0.02, 0, 566, 0, 0), 27500: (None, 0.02, 0, 566, 0, 0),
        27400: (None, 0.04, 0, 100000, 150.65, 150.65), 27300: (None, 0.04, 0, 100000.01, 0, 0),
        27200: (0.01, 0.04, 100000, 3.01, 0, 0), 27100: (0.03, 0.06, 100000, 0.01, 0, 0),
        27000: (0.04, 0.07, 100000, 3.00, 0, 0), 26900: (0.06, 0.09, 100000, 3.00, 0, 0),
        26800: (0.07, 0.11, 100000, 1.00, 0, 0), 26700: (0.07, 0.10, 100000, 3.00, 0, 0),
        26600: (0.07, 0.11, 100000, 1.00, 0, 0), 26500: (0.07, 0.10, 100142, 1.00, 0, 0),
        26400: (0.07, 0.11, 100000, 100000, 0, 0), 26300: (0.06, 0.09, 100000, 1.10, 0, 0),
        26200: (0.05, 0.08, 100000, 1.00, 0, 0), 26100: (0.03, 0.07, 100000, 3.00, 0, 0),
        26000: (0.02, 0.06, 100000, 3.01, 0, 0), 25900: (0.02, 0.06, 100000, 100010.01, 0, 0),
        25800: (0.01, 0.04, 100000, 1.00, 0, 0), 25700: (0.01, 0.04, 100000, 100000.01, 0, 0),
        25600: (None, 0.02, 0, 566, 0, 0), 25500: (None, 0.02, 0, 566, 0, 0), 25400: (None, 0.02, 0, 576, 0, 0),
        25300: (None, 0.02, 0, 566, 0, 0), 25200: (None, 0.02, 0, 566, 0, 0), 25100: (None, 0.02, 0, 566, 0, 0),
        25000: (None, 0.02, 0, 566, 842.22, 842.22),
        BOT: (None, 0.02, 0, 566, 8.00, 8.00),
    },
    "rungs": {26600: (0.48, 0.53, 100000, 100000, 0, 0)},
}

# ---- Round 1: 14:30:18Z (brackets get_event_odds 14:30:18.86Z; rungs get_market 14:30:18.8-19.2Z). RTH.
ROUNDS["R1"] = {
    "t_brackets": "2026-12-09T14:30:18Z", "t_rungs": "2026-12-09T14:30:18Z", "rth": True,
    "brackets": {
        TOP: (None, 0.02, 0, 566, 0, 0),
        27700: (None, 0.02, 0, 566, 0, 0), 27600: (None, 0.02, 0, 566, 0, 0), 27500: (None, 0.02, 0, 566, 0, 0),
        27400: (None, 0.04, 0, 100000, 150.65, 150.65), 27300: (None, 0.04, 0, 100000.01, 0, 0),
        27200: (0.01, 0.04, 100000, 3.01, 0, 0), 27100: (0.03, 0.06, 100000, 0.01, 0, 0),
        27000: (0.04, 0.07, 100000, 3.00, 0, 0), 26900: (0.06, 0.09, 100000, 3.00, 0, 0),
        26800: (0.07, 0.11, 100000, 1.00, 0, 0), 26700: (0.07, 0.10, 100000, 3.00, 0, 0),
        26600: (0.07, 0.11, 100000, 1.00, 0, 0), 26500: (0.08, 0.10, 100000, 1.00, 0, 0),
        26400: (0.07, 0.11, 100000, 100000, 0, 0), 26300: (0.06, 0.09, 100000, 1.10, 0, 0),
        26200: (0.05, 0.08, 100000, 1.00, 0, 0), 26100: (0.03, 0.07, 100000, 3.00, 0, 0),
        26000: (0.02, 0.06, 100000, 3.01, 0, 0), 25900: (0.02, 0.06, 100000, 100010.01, 0, 0),
        25800: (0.01, 0.04, 100000, 1.00, 0, 0), 25700: (None, 0.04, 0, 100000.01, 0, 0),
        25600: (None, 0.02, 0, 566, 0, 0), 25500: (None, 0.02, 0, 566, 0, 0), 25400: (None, 0.02, 0, 576, 0, 0),
        25300: (None, 0.02, 0, 566, 0, 0), 25200: (None, 0.02, 0, 566, 0, 0), 25100: (None, 0.02, 0, 566, 0, 0),
        25000: (None, 0.02, 0, 566, 842.22, 842.22),
        BOT: (None, 0.02, 0, 566, 8.00, 8.00),
    },
    "rungs": {
        26200: (0.79, 0.84, 100000, 100000, 0, 0), 26300: (0.74, 0.79, 100000, 100000, 0, 0),
        26400: (0.65, 0.70, 100000, 100000, 0, 0), 26500: (0.56, 0.61, 100000, 100000, 17.32, 17.32),
        26600: (0.48, 0.53, 100000, 100000, 0, 0), 26700: (0.38, 0.43, 100000, 100000, 118.00, 118.00),
        26800: (0.28, 0.33, 100000, 100000, 0, 0), 26900: (0.19, 0.24, 100000, 100000, 1.00, 1.00),
        27000: (0.12, 0.17, 100000, 100000, 0, 0), 27100: (0.07, 0.10, 100000, 1.00, 0, 0),
    },
}

# Depth (get_market_orderbook, pulled 14:30:19-14:30:45Z, no fetched_at in the result). YES bids and NO bids,
# best first; YES ask = 1 - NO bid.
DEPTH = {
    "R1 B26550 (~14:30:30Z)": {"yes_bids": [(0.08, 100000), (0.07, 142)],
                               "no_bids": [(0.90, 1), (0.89, 3), (0.87, 100000), (0.71, 1), (0.56, 1), (0.55, 18)]},
    "R1 T26599.99 (~14:30:40Z)": {"yes_bids": [(0.50, 100000), (0.25, 7), (0.21, 357)],
                                  "no_bids": [(0.45, 100000), (0.34, 5), (0.21, 357)]},
    # R3 pulls 14:41:15-14:41:39Z; both NO lists were truncated at 10 levels ("more_available": true), so the
    # best NO bid (= 1 - best YES ask) may be higher than shown.
    "R3 B26850 (~14:41:30Z, NO side truncated)": {"yes_bids": [(0.10, 100000), (0.08, 188), (0.01, 250)],
                                                 "no_bids": [(0.89, 1), (0.86, 200), (0.85, 100000), (0.79, 250)]},
    "R3 T26799.99 (~14:41:35Z, NO side truncated)": {"yes_bids": [(0.44, 100000), (0.43, 25), (0.24, 25)],
                                                    "no_bids": [(0.55, 18), (0.54, 18), (0.53, 17), (0.51, 100000)]},
}

# ---- Round 2: 14:35:55Z (brackets get_event_odds 14:35:55.52Z; rungs get_market 14:35:55.49-55.56Z). RTH.
# The rungs had moved up 9-15c since R1 (NDX rally); the bracket ladder moved 0-2c.
ROUNDS["R2"] = {
    "t_brackets": "2026-12-09T14:35:55Z", "t_rungs": "2026-12-09T14:35:55Z", "rth": True,
    "brackets": {
        TOP: (None, 0.02, 0, 566, 0, 0),
        27700: (None, 0.02, 0, 566, 0, 0), 27600: (None, 0.02, 0, 566, 0, 0), 27500: (None, 0.03, 0, 200, 0, 0),
        27400: (None, 0.04, 0, 100000, 150.65, 150.65), 27300: (0.01, 0.04, 100000, 100000.01, 0, 0),
        27200: (0.03, 0.04, 100000, 3.01, 0, 0), 27100: (0.05, 0.06, 100000, 0.01, 0, 0),
        27000: (0.06, 0.07, 100150, 3.00, 0, 0), 26900: (0.07, 0.09, 100200, 3.00, 0, 0),
        26800: (0.09, 0.11, 100150, 1.00, 0, 0), 26700: (0.09, 0.13, 100000, 75.00, 3.00, 0),
        26600: (0.07, 0.11, 100292, 11.00, 0, 0), 26500: (0.07, 0.10, 100000, 11.00, 0, 0),
        26400: (0.06, 0.09, 100000, 1.00, 0, 0), 26300: (0.04, 0.09, 100010, 100211.10, 0, 0),
        26200: (0.03, 0.07, 100010, 200, 0, 0), 26100: (0.02, 0.06, 100010, 201, 0, 0),
        26000: (0.01, 0.05, 100000, 200, 0, 0), 25900: (None, 0.04, 0, 100200, 0, 0),
        25800: (None, 0.04, 0, 100201, 0, 0), 25700: (None, 0.03, 0, 100200, 0, 0),
        25600: (None, 0.02, 0, 566, 0, 0), 25500: (None, 0.02, 0, 566, 0, 0), 25400: (None, 0.02, 0, 576, 0, 0),
        25300: (None, 0.02, 0, 566, 0, 0), 25200: (None, 0.02, 0, 566, 0, 0), 25100: (None, 0.02, 0, 566, 0, 0),
        25000: (None, 0.02, 0, 566, 842.22, 842.22),
        BOT: (None, 0.02, 0, 566, 8.00, 8.00),
    },
    "rungs": {
        26200: (0.88, 0.90, 100000, 10, 10.00, 0), 26300: (0.84, 0.89, 100000, 100000, 20.00, 0),
        26400: (0.79, 0.84, 100000, 100050, 10.00, 0), 26500: (0.71, 0.75, 100000, 10, 22.32, 22.32),
        26600: (0.62, 0.67, 100000, 100050, 0, 0), 26700: (0.53, 0.58, 100000, 100000, 121.00, 118.00),
        26800: (0.42, 0.47, 100000, 100000, 0, 0), 26900: (0.30, 0.35, 100000, 100000, 1.00, 1.00),
        27000: (0.20, 0.25, 100000, 100000, 0, 0), 27100: (0.12, 0.17, 100000, 100000, 1.00, 0),
    },
}

# ---- Round 3: 14:41:15Z (brackets get_event_odds 14:41:15.17Z; rungs get_market 14:41:15.16-15.26Z). RTH.
# Window shifted up with the index: T26199.99 dropped, T27199.99 / T27299.99 added.
ROUNDS["R3"] = {
    "t_brackets": "2026-12-09T14:41:15Z", "t_rungs": "2026-12-09T14:41:15Z", "rth": True,
    "brackets": {
        TOP: (None, 0.02, 0, 566, 0, 0),
        27700: (None, 0.02, 0, 566, 0, 0), 27600: (None, 0.02, 0, 566, 0, 0), 27500: (None, 0.03, 0, 200, 0, 0),
        27400: (0.01, 0.04, 100200, 100000, 153.65, 150.65), 27300: (0.02, 0.04, 100000, 0.01, 0, 0),
        27200: (0.03, 0.06, 100000, 1.00, 3.01, 0), 27100: (0.05, 0.08, 100000, 1.00, 0.01, 0),
        27000: (0.07, 0.09, 100000, 1.00, 3.00, 0), 26900: (0.09, 0.12, 100137, 1.00, 3.00, 0),
        26800: (0.10, 0.11, 100000, 1.00, 0, 0), 26700: (0.09, 0.12, 100093, 1.00, 3.00, 0),
        26600: (0.07, 0.11, 100000, 11.00, 0, 0), 26500: (0.07, 0.10, 100000, 1.00, 0, 0),
        26400: (0.05, 0.09, 100000, 100201, 0, 0), 26300: (0.03, 0.08, 100000, 100200.10, 0, 0),
        26200: (0.02, 0.07, 100000, 100200, 0, 0), 26100: (0.02, 0.05, 100010, 68, 0, 0),
        26000: (0.01, 0.05, 100000, 210, 0, 0), 25900: (None, 0.04, 0, 100200, 0, 0),
        25800: (None, 0.04, 0, 100201, 0, 0), 25700: (None, 0.03, 0, 100200, 0, 0),
        25600: (None, 0.02, 0, 566, 0, 0), 25500: (None, 0.02, 0, 566, 0, 0), 25400: (None, 0.02, 0, 566, 0, 0),
        25300: (None, 0.02, 0, 566, 0, 0), 25200: (None, 0.02, 0, 566, 0, 0), 25100: (None, 0.02, 0, 566, 0, 0),
        25000: (None, 0.02, 0, 566, 842.22, 842.22),
        BOT: (None, 0.02, 0, 566, 8.00, 8.00),
    },
    "rungs": {
        26300: (0.86, 0.90, 100000, 10, 20.00, 0), 26400: (0.82, 0.85, 100000, 10, 10.00, 0),
        26500: (0.76, 0.81, 100000, 100009, 49.64, 22.32), 26600: (0.67, 0.72, 100000, 100007, 0, 0),
        26700: (0.58, 0.63, 100000, 100000, 122.00, 118.00), 26800: (0.47, 0.52, 100000, 100000, 49.00, 0),
        26900: (0.35, 0.40, 100000, 100000, 1.00, 1.00), 27000: (0.25, 0.30, 100000, 100011, 0, 0),
        27100: (0.16, 0.21, 100000, 100000, 1.00, 0), 27200: (0.08, 0.13, 100000, 100000, 1.00, 1.00),
        27300: (0.05, 0.09, 100000, 100000, 1.00, 0),
    },
}
# @@ROUNDS_END@@


def fee(p, c=1):
    """Kalshi taker fee in dollars for c contracts at price p: ceil to the cent of 0.07*c*p*(1-p)."""
    return math.ceil(round(0.07 * c * p * (1 - p) * 100, 9)) / 100.0


def hi_of(floor):
    return floor + 99.99


def fwd(rd):
    """Forward anchor rows for every bracket whose two bounding rungs were pulled."""
    B, R = rd["brackets"], rd["rungs"]
    rows = []
    for f in FLOORS:
        if f in R and f + 100 in R and f in B:
            lo, hi = R[f], R[f + 100]
            band = (lo[0] - hi[1], lo[1] - hi[0])
            b = B[f]
            rows.append(dict(f=f, bb=b[0], ba=b[1], bas=b[3], sp=round(b[1] - (b[0] or 0), 4),
                             lo=lo, hi=hi, band=band, w=round(band[1] - band[0], 4),
                             mid=((lo[0] + lo[1]) - (hi[0] + hi[1])) / 2))
    return rows


def legs_above(B, K):
    return [B[TOP]] + [B[f] for f in FLOORS if f >= K]


def legs_below(B, K):
    return [B[BOT]] + [B[f] for f in FLOORS if f + 100 <= K]


def rev(rd):
    """Reverse anchor rows for every pulled rung K (rung YES iff S >= K, i.e. 'above K-0.01')."""
    B, R = rd["brackets"], rd["rungs"]
    rows = []
    for K in sorted(R):
        up, dn = legs_above(B, K), legs_below(B, K)
        a_b = sum(x[0] or 0 for x in up); a_a = sum(x[1] for x in up)
        d_b = 1 - sum(x[1] for x in dn); d_a = 1 - sum(x[0] or 0 for x in dn)
        r = R[K]
        best = (a_b, a_a, len(up), "above") if len(up) <= len(dn) else (d_b, d_a, len(dn), "below")
        rows.append(dict(K=K, r=r, rsp=round(r[1] - r[0], 4), above=(a_b, a_a, len(up)), below=(d_b, d_a, len(dn)),
                         best=best, wb=round(best[1] - best[0], 4),
                         tight=min(round(a_a - a_b, 4), round(d_a - d_b, 4)),
                         nulls_up=sum(1 for x in up if x[0] is None), nulls_dn=sum(1 for x in dn if x[0] is None)))
    return rows


def locks(rd):
    """Gross and fee-net (1 and 100 contracts) of every crossing between a book and the other anchor's band."""
    out = []
    for r in fwd(rd):
        # bracket bid > band top: sell bracket @bid, buy T_lo @ask, sell T_hi @bid
        if r["bb"] is not None and r["bb"] > r["band"][1] + 1e-9:
            legs = [r["bb"], r["lo"][1], r["hi"][0]]
            out.append(("fwd B%d bid>band" % (r["f"] + 50), r["bb"] - r["band"][1], legs))
        if r["ba"] < r["band"][0] - 1e-9:
            legs = [r["ba"], r["lo"][0], r["hi"][1]]
            out.append(("fwd B%d ask<band" % (r["f"] + 50), r["band"][0] - r["ba"], legs))
    for r in rev(rd):
        B, K = rd["brackets"], r["K"]
        for side, (ib, ia, n) in (("above", r["above"]), ("below", r["below"])):
            legs_src = legs_above(B, K) if side == "above" else legs_below(B, K)
            if r["r"][0] > ia + 1e-9:
                if side == "above":   # sell rung @bid, buy every bracket above @ask
                    legs = [r["r"][0]] + [x[1] for x in legs_src]
                else:                 # sell rung @bid, sell every bracket below @bid (needs bids on all)
                    legs = [r["r"][0]] + [x[0] for x in legs_src]
                out.append(("rev T%.2f bid>%s-ask" % (K - 0.01, side), r["r"][0] - ia, legs))
            if r["r"][1] < ib - 1e-9:
                if side == "above":
                    legs = [r["r"][1]] + [x[0] for x in legs_src]
                else:
                    legs = [r["r"][1]] + [x[1] for x in legs_src]
                out.append(("rev T%.2f ask<%s-bid" % (K - 0.01, side), ib - r["r"][1], legs))
    res = []
    for name, gross, legs in out:
        feasible = all(p is not None and p > 0 for p in legs)
        f1 = sum(fee(p) for p in legs if p)
        f100 = sum(fee(p, 100) for p in legs if p) / 100
        res.append((name, gross, len(legs), feasible, gross - f1, gross - f100))
    return res


def main():
    fw_w, fw_sp, rv_w, rv_t, rv_sp, dmid, small_ask = [], [], [], [], [], [], 0
    beat_f = beat_r = n_f = n_r = 0
    for name, rd in ROUNDS.items():
        print("\n=== %s  brackets %s  rungs %s  %s ===" % (name, rd["t_brackets"], rd["t_rungs"],
                                                         "RTH" if rd["rth"] else "pre-open (excluded from medians)"))
        B = rd["brackets"]
        sb = sum(x[0] or 0 for x in B.values()); sa = sum(x[1] for x in B.values())
        print("  ladder: %d legs, sum YES bids %.2f, sum YES asks %.2f" % (len(B), sb, sa))
        print("  (A) forward  bracket      book(ask sz)       T_lo       T_hi     band        width  sib-mid  book<band?")
        for r in fwd(rd):
            tight = r["sp"] < r["w"]
            print("      B%-5d  %s/%.2f (%6.2f) sp %.2f  %.2f/%.2f  %.2f/%.2f  %+.2f..%.2f  %.2f   %.3f   %s" % (
                r["f"] + 50, "%.2f" % r["bb"] if r["bb"] is not None else "--", r["ba"], r["bas"], r["sp"],
                r["lo"][0], r["lo"][1], r["hi"][0], r["hi"][1], r["band"][0], r["band"][1], r["w"], r["mid"],
                "book tighter" if tight else ("ANCHOR tighter" if r["sp"] > r["w"] else "tie")))
            if rd["rth"]:
                fw_w.append(r["w"]); fw_sp.append(r["sp"]); n_f += 1; beat_f += r["sp"] > r["w"]
                dmid.append(((r["bb"] or 0) + r["ba"]) / 2 - r["mid"]); small_ask += r["bas"] < 10
        print("  (B) reverse  rung       book  sp  | above: band (legs, no-bid legs)  | below: band (legs, no-bid legs) | best-fewer-legs width | tightest width | rung<band?")
        for r in rev(rd):
            a, d = r["above"], r["below"]
            print("      T%.2f  %.2f/%.2f %.2f | %.2f..%.2f (%2d,%2d) | %.2f..%.2f (%2d,%2d) | %s %.2f | %.2f | %s" % (
                r["K"] - 0.01, r["r"][0], r["r"][1], r["rsp"], a[0], a[1], a[2], r["nulls_up"], d[0], d[1], d[2],
                r["nulls_dn"], r["best"][3], r["wb"], r["tight"],
                "rung tighter" if r["rsp"] < r["tight"] else "ANCHOR tighter"))
            if rd["rth"]:
                rv_w.append(r["wb"]); rv_t.append(r["tight"]); rv_sp.append(r["rsp"]); n_r += 1
                beat_r += r["tight"] < r["rsp"]
        gf = [max(r["band"][0] - r["ba"], (r["bb"] or 0) - r["band"][1]) for r in fwd(rd)]
        gr = [max(r["above"][0] - r["r"][1], r["r"][0] - r["above"][1], r["below"][0] - r["r"][1], r["r"][0] - r["below"][1])
              for r in rev(rd)]
        print("  closest approach to a cross (gross, >0 = lock): forward %+.2f, reverse %+.2f" % (
            max(gf) if gf else float("nan"), max(gr)))
        L = locks(rd)
        print("  (C) locks: %d" % len(L))
        for name_, gross, nl, feas, n1, n100 in L:
            print("      %s gross %+.2f, %d legs, all legs priced: %s, net of taker fees: %+.2f (1 lot) %+.4f (100 lots)" % (
                name_, gross, nl, feas, n1, n100))
    med = statistics.median
    print("\n=== summary over RTH rounds ===")
    if fw_w:
        print("forward: n=%d  median band width %.3f (min %.2f max %.2f) vs median bracket touch spread %.3f; anchor tighter in %d/%d" % (
            n_f, med(fw_w), min(fw_w), max(fw_w), med(fw_sp), beat_f, n_f))
        print("         bracket touch ask size < 10 lots in %d/%d; bracket mid - sibling mid: median %+.3f, min %+.3f, max %+.3f" % (
            small_ask, n_f, med(dmid), min(dmid), max(dmid)))
    if rv_w:
        print("reverse: n=%d  median band width (fewer-legs side) %.3f, (tighter side) %.3f (min %.2f) vs median rung spread %.3f; anchor tighter in %d/%d" % (
            n_r, med(rv_w), med(rv_t), min(rv_t), med(rv_sp), beat_r, n_r))
    print("\nvolume (vol / vol24) on pulled markets by round:")
    keys = sorted({k for rd in ROUNDS.values() for k in rd["rungs"]})
    for k in keys:
        print("  T%.2f " % (k - 0.01) + "  ".join("%s %s" % (n, "%.2f/%.2f" % rd["rungs"][k][4:6] if k in rd["rungs"] else "--")
                                             for n, rd in ROUNDS.items()))
    for f in [BOT] + FLOORS + [TOP]:
        vals = [rd["brackets"][f][4:6] for rd in ROUNDS.values()]
        if any(v[0] for v in vals):
            print("  %-6s " % (f if isinstance(f, str) else "B%d" % (f + 50)) +
                  "  ".join("%s %.2f/%.2f" % (n, *rd["brackets"][f][4:6]) for n, rd in ROUNDS.items()))
    print("\ndepth snapshots:")
    for k, v in DEPTH.items():
        print("  %s  YES bids %s | YES asks %s" % (k, v["yes_bids"], [(round(1 - p, 2), s) for p, s in v["no_bids"]]))


if __name__ == "__main__":
    main()
