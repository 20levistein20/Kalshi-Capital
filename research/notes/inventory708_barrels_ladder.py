#!/usr/bin/env python3
"""INVENTORY-708: KXBARRELS-26 (US oil production, "at least X M bpd") vs the EIA Petroleum Supply
Monthly first print for October 2026 (due 2026-12-31).

Run:  python3 -I research/notes/inventory708_barrels_ladder.py /home/claude/kalshi-capital
Read-only: reads data/snaps (ledger) and prints.  No network, no orders, nothing written.
Every hard-coded number below carries the page or connector read it came from.  Nothing is fitted
to the outcome (it is not known).  Stdlib only.
"""
import glob
import gzip
import json
import math
import sys
from datetime import datetime, timezone

REPO = sys.argv[1] if len(sys.argv) > 1 else "."


def ncdf(z):
    return 0.5 * (1.0 + math.erf(z / math.sqrt(2.0)))


def nppf(p):
    lo, hi = -10.0, 10.0
    for _ in range(200):
        mid = (lo + hi) / 2
        if ncdf(mid) < p:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def fee(px, qty, rate=0.07):
    raw = rate * qty * px * (1 - px)
    return math.ceil(raw * 100 - 1e-9) / 100 if raw > 0 else 0.0


# ---------------------------------------------------------------- 1. the ledger's own frames
print("=" * 78)
print("1. LEDGER: data/snaps frames of KXBARRELS-26 (engine recorder, read only)")
files = sorted(glob.glob(REPO + "/data/snaps/*/*.json.gz"))
rows = {}
for f in files:
    d = json.load(gzip.open(f))
    for m in d["markets"]:
        if m["id"].startswith("K:KXBARRELS-26-"):
            rows.setdefault(m["id"], []).append((d["ts"], m["yb"], m["ya"], m["last"], m["vol24"], m["fee"]))
print("frames in data/snaps: %d  (%s .. %s)" % (
    len(files), files[0].split("snaps/")[1], files[-1].split("snaps/")[1]))
for k in sorted(rows):
    v = rows[k]
    t0 = datetime.fromtimestamp(v[0][0], timezone.utc).strftime("%m-%d %H:%MZ")
    t1 = datetime.fromtimestamp(v[-1][0], timezone.utc).strftime("%m-%d %H:%MZ")
    print("  %-24s frames %3d of %d  first %s bid/ask %.2f/%.2f  last %s bid/ask %.2f/%.2f vol24 %.1f  fee flag %s" % (
        k, len(v), len(files), t0, v[0][1], v[0][2], t1, v[-1][1], v[-1][2], v[-1][4], v[-1][5]))
print("  maker fee flag (3rd element of fee) is 0 on every KXBARRELS row -> a post-only order pays no fee")
spread_rows = [(r[2] - r[1]) for k in rows for r in rows[k]]
print("  quoted spread over all recorded rows: median %.3f max %.3f" % (
    sorted(spread_rows)[len(spread_rows) // 2], max(spread_rows)))

# ---------------------------------------------------------------- 2. live quotes (connector)
print("=" * 78)
print("2. LIVE QUOTES, connector get_market / get_market_orderbook, 2026-12-22T08:10-08:2xZ")
# (strike, yes_bid, yes_ask)  from get_market fetched_at 08:10:18-08:10:24Z and get_event_odds 08:16:42Z
Q = {14.00: (0.86, 0.88), 14.10: (0.41, 0.45), 14.25: (0.07, 0.08), 14.40: (0.02, 0.04)}
# YES bid ladders from get_market_orderbook (price, size), best first
YB = {
    14.10: [(0.41, 15.12), (0.40, 71.17), (0.39, 94.55), (0.38, 300.16), (0.37, 421.48)],
    14.00: [(0.86, 5.00), (0.85, 8.34), (0.84, 10.0), (0.83, 38.06), (0.82, 212.09)],
    14.25: [(0.07, 0.51), (0.06, 120.45), (0.05, 453.06), (0.04, 407.33)],
}
mid = {k: (a + b) / 2 for k, (b, a) in Q.items()}
for k in sorted(Q):
    print("  >= %.2f  YES bid %.2f / ask %.2f  mid %.3f  (NO ask = 1 - YES bid = %.2f)" % (k, Q[k][0], Q[k][1], mid[k], 1 - Q[k][0]))

# ladder-implied normal from the two body rungs, then its prediction for the wings
z14 = nppf(1 - mid[14.00])      # (K - mu)/sd at 14.00
z141 = nppf(1 - mid[14.10])
sd = 0.10 / (z141 - z14)
mu = 14.10 - z141 * sd
print("\n  ladder-implied normal from the 14.00 and 14.10 mids: centre %.4f sd %.4f M bpd" % (mu, sd))
for k in (14.25, 14.40):
    p = 1 - ncdf((k - mu) / sd)
    print("  that normal gives P(>= %.2f) = %.4f; the book mid is %.3f -> wing priced %.1fx the body's own normal"
          % (k, p, mid[k], mid[k] / max(p, 1e-9)))

# ---------------------------------------------------------------- 3. the settlement series, what the pages said
print("=" * 78)
print("3. EVIDENCE ON THE SETTLING NUMBER (EIA PSM, series MCRFPUS2, October 2026 first print)")
psm = [  # (month, first print, source)  M bpd
    ("Jun-26", 13.84, "boereport 2026-09-30 (as shown in the July release)"),
    ("Jul-26", 13.95, "boereport 2026-09-30 (first print); 13.946 as revised in the Aug release"),
    ("Aug-26", 13.965, "boereport 2026-10-30 (first print); 13.971 as revised in the Sep release"),
    ("Sep-26", 13.991, "boereport 2026-11-30 (first print)"),
]
print("  PSM first prints (M bpd): " + ", ".join("%s %.3f" % (m, v) for m, v, _ in psm))
steps = [("Jul", 13.95 - 13.84), ("Aug", 13.965 - 13.946), ("Sep", 13.991 - 13.971)]
print("  first print minus the prior month AS SHOWN IN THAT RELEASE (kb/d): " +
      ", ".join("%s %+.0f" % (m, s * 1000) for m, s in steps))
rev = [("Jul", 13.946 - 13.95), ("Aug", 13.971 - 13.965)]
print("  next-release revision of a first print (kb/d): " + ", ".join("%s %+.0f" % (m, r * 1000) for m, r in rev) +
      "  (n = 2; Oct-25: first print 13.87 on 2025-12-31, shown as 13.995 in the 2026-11-30 story)")
mean_step = sum(s for _, s in steps) / 3
print("  mean step %.0f kb/d, if Oct = Sep + mean step: %.3f" % (mean_step * 1000, 13.991 + mean_step))
need = 14.00 - 13.991
print("  ... needed for >= 14.00: +%.0f kb/d over Sep as printed; for >= 14.10: +%.0f; for >= 14.25: +%.0f" % (
    need * 1000, (14.10 - 13.991) * 1000, (14.25 - 13.991) * 1000))
print("  record month ever printed/revised: 13.995 (Oct-25, boereport 2026-11-30): 14.00 would be a new all-time monthly high")

weekly = [  # week ended, value M bpd, source
    ("2026-08-28", 13.86, "boereport 2026-09-10"),
    ("2026-09-04", 13.95, "boereport 2026-09-10 (+85 kb/d, the week after the Sep-10 STEO)"),
    ("2026-10-23", 13.99, "argus 2026-11-04 (prior week of the Oct-30 print)"),
    ("2026-10-30", 14.00, "argus 2026-11-04 (first time at 14)"),
    ("2026-11-13", 14.032, "boereport 2026-11-25"),
    ("2026-11-20", 14.065, "boereport 2026-11-25"),
    ("2026-12-04", 14.215, "fedprimerate WPSR Dec-11 table (prior-week column)"),
    ("2026-12-11", 14.202, "fedprimerate WPSR Dec-11 table"),
]
print("\n  EIA weekly domestic production estimates I opened (M bpd): " + ", ".join("%s %.3f" % (w, v) for w, v, _ in weekly))
print("  weekly series is NOT the settlement series (Kalshi settlement source = EIA monthly MCRFPUS2).")
print("  newsquawk's 'prev 14,088' for the Dec-11 week conflicts with the WPSR table's 14,215: not used.")
print("  weekly-minus-PSM gaps I can form (pre-re-benchmark weekly vs the PSM first print of that month, kb/d):")
print("    Aug-26: weekly 13.86 (w/e Aug 28) vs PSM 13.965 -> PSM above weekly by %+.0f (the Sep-10 STEO then raised the weekly by 85)" % ((13.965 - 13.86) * 1000))
print("    Oct-25: a 2025-10-29 boereport headline says weekly 'record 13.6'; only the search-result title was seen, the page")
print("            was NOT opened, so it is not used (it would suggest PSM first print 13.87 above weekly by ~270).")
print("    n = 1 usable gap: sign says the weekly under-read once; size and persistence unknown.")
print("  STEO Dec-2026 (eia.gov dec26.pdf Table 4a): 3Q26 13.97, 4Q26 14.05, 2026 13.87.")
print("  oilpriceapi.com (third-party, not EIA) lists STEO monthly history Sep 13.99, Oct 13.83, Nov 14.11;")
dec = 3 * 14.05 - 13.83 - 14.11
print("  implied Dec = 3*14.05 - 13.83 - 14.11 = %.2f -> consistent with the weekly 14.2 level in Dec: internal check passes" % dec)

# ---------------------------------------------------------------- 4. scenarios -> fair P(YES) per rung
print("=" * 78)
print("4. SCENARIO FAIRS for P(Oct-26 first print >= K).  Centres are NOT estimated weights: each is one")
print("   public indicator; sd is a grid because the series of comparable gaps has n <= 3.")
centres = [
    ("A  STEO Dec Oct estimate (13.83)", 13.83),
    ("B  Sep persistence + mean step (13.991+0.050)", 13.991 + mean_step),
    ("C  weekly w/e Oct 30 (14.00), no gap", 14.00),
    ("D  weekly 14.00 + Aug-26 gap +105 (ladder-like)", 14.105),
]
sds = [0.06, 0.10, 0.15]
strikes = [14.00, 14.10, 14.25, 14.40]
print("   centre                                           sd   " + "  ".join("P>=%.2f" % k for k in strikes))
table = {}
for name, c in centres:
    for s in sds:
        ps = [1 - ncdf((k - c) / s) for k in strikes]
        table[(name, s)] = ps
        print("   %-46s %.2f  %s" % (name, s, "  ".join("%6.3f" % p for p in ps)))
print("   book mid                                              " + "  ".join("%6.3f" % mid[k] for k in strikes))

# ---------------------------------------------------------------- 5. edge arithmetic at real quotes
print("=" * 78)
print("5. EDGE OF THE SHORT-YES SIDE (buy NO) AT THE ACTUAL BOOK, taker, series fee quadratic m=1.0")


def fill_no(strike, qty):
    """buy NO by hitting the YES bids; NO price = 1 - YES bid."""
    left, cost, parts = qty, 0.0, []
    for p, sz in YB[strike]:
        take = min(left, math.floor(sz))
        if take <= 0:
            continue
        parts.append((1 - p, take))
        cost += take * (1 - p)
        left -= take
        if left == 0:
            break
    if left:
        return None
    f = sum(fee(px, q) for px, q in parts)
    return cost / qty, f / qty, parts


for strike, qty in ((14.10, 100), (14.00, 100), (14.25, 100)):
    r = fill_no(strike, qty)
    if r is None:
        print("  %.2f: not enough displayed depth for %d" % (strike, qty))
        continue
    px, f, parts = r
    be = px + f
    print("\n  NO on >= %.2f, %d lots: avg price %.4f, fee %.4f/lot (sum of per-level ceil), all-in %.4f -> breakeven P(YES) = %.4f"
          % (strike, qty, px, f, be, 1 - be))
    print("     fills: " + ", ".join("%d@%.2f" % (q, p) for p, q in parts))
    i = strikes.index(strike)
    print("     scenario              sd    P(YES)   EV/lot (NO)")
    for name, c in centres:
        for s in (0.10,):
            p = table[(name, s)][i]
            print("     %-44s %.2f  %.3f   %+.3f" % (name[:44], s, p, (1 - p) - be))
    # equal-weight over the four centres at sd 0.10 and the worst/best over the full grid
    allp = [table[(n, s)][i] for n, _ in centres for s in sds]
    eqp = sum(table[(n, 0.10)][i] for n, _ in centres) / len(centres)
    print("     equal weight of A-D at sd 0.10: P(YES) %.3f -> EV %+.3f/lot (weights are NOT measured)" % (eqp, (1 - eqp) - be))
    print("     over all 12 centre x sd cells: EV range %+.3f .. %+.3f; cells with EV < 0: %d of 12" % (
        (1 - max(allp)) - be, (1 - min(allp)) - be, sum(1 for p in allp if (1 - p) - be < 0)))

print("\n  Rule-reading risk (contract PDF kalshi-public-docs .../contract_terms/BARRELS.pdf was blocked):")
print("   if the weekly estimate counted, 14.00 and 14.10 would already have resolved YES (weekly 14.202-14.215)")
print("   and a NO there loses everything.  Haircut shown for the 14.10 NO at several rule-risk levels h:")
r = fill_no(14.10, 100)
px, f, _ = r
be = px + f
eq = sum(table[(n, 0.10)][1] for n, _ in centres) / len(centres)
for h in (0.0, 0.05, 0.10, 0.20):
    pyes = h + (1 - h) * eq
    print("   rule risk %.2f: P(YES) %.3f -> EV %+.3f/lot" % (h, pyes, (1 - pyes) - be))
pyes_breakeven = 1 - be
print("   breakeven P(YES) at the touch: %.3f.  Rule risk alone that kills the equal-weight edge: h* = %.3f" % (
    pyes_breakeven, (pyes_breakeven - eq) / (1 - eq)))

# maker alternative
print("\n  Post-only NO bid at 0.57 (YES offer at 0.43, inside the 0.41/0.45 spread): fee 0 (maker flag 0).")
print("   breakeven P(YES) 0.430; a fill needs a taker to lift 0.43 YES, i.e. the same weekly-headline buyer.")

# ---------------------------------------------------------------- 6. sizing against the bot ladder
print("=" * 78)
print("6. MARK-TO-BID RISK (LESSONS P8-03: the bot ladder runs on bid marks, not on settlement)")
bid_no_now = 1 - Q[14.10][1] + 0.0   # NO bid = 1 - YES ask
print("  NO bid now = 1 - YES ask 0.45 = %.2f (cost basis ~0.60): mark at once -%.0fc/lot (spread)" % (bid_no_now, (0.60 - bid_no_now) * 100))
for yes_bid, label in ((0.41, "unchanged"), (0.55, "after a weekly print of ~14.25 (YES mid to .55)"), (0.70, "YES to .70")):
    no_bid = 1 - (yes_bid + 0.04)
    print("  YES bid %.2f (%s): NO mark %.2f, vs cost 0.60 = %+.0f%% of cost" % (yes_bid, label, no_bid, (no_bid / 0.60 - 1) * 100))
print("  A -15% bot ladder trips if the NO mark falls to 0.51 (cost 0.60): that is YES ask 0.49 / bid ~0.45.")
print("  So a 100-lot position is $60 at risk and could be code-retired by one weekly headline on 12-23 or 12-30.")

# ---------------------------------------------------------------- 7. pre-registration
print("=" * 78)
print("7. PRE-REGISTERED, written 2026-12-22 before the 2026-12-31 PSM (Oct-26 first print)")
abc = [table[(n, 0.10)] for n, _ in centres[:3]]
mix = [sum(x[i] for x in abc) / 3 for i in range(4)]
pt = (13.83 + (13.991 + mean_step) + 14.00) / 3
print("   point forecast %.3f M bpd (mean of centres A, B, C); 80%% interval 13.83 .. 14.10 (by construction, A to just under D)" % pt)
print("   mixture of A,B,C at sd 0.10: P(>=14.00) %.2f, P(>=14.10) %.2f, P(>=14.25) %.3f (D, the ladder's centre, is left out on purpose)" % (mix[0], mix[1], mix[2]))
print("   comparators scored on the same print: A 13.83, B %.3f, C 14.00, ladder median %.3f (normal centre), Sep persistence 13.991" % (13.991 + mean_step, mu))
print("   scoring: absolute error of each; one observation, n_eff = 1: no verdict on the mechanism.")
