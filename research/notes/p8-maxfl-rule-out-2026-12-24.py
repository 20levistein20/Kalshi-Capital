#!/usr/bin/env python3
"""P8 MAXFL rule-out (2026-12-24). stdlib only; run: python3 -I research/notes/p8-maxfl-rule-out-2026-12-24.py
Reads data/snaps (read-only). AAA numbers below are typed in from pages opened 2026-12-24 (see the .md note for URLs).
"""
import glob, gzip, json, math, os

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))

# ---- inputs typed from pages I opened (not computed) -------------------------------------------------
FL_NOW = 3.2798            # gasprices.aaa.com/state-gas-price-averages/ "Price as of 12/23/26" (stored copy 2026-12-23 12:01 UTC)
FL_WEEK_UP = 4.342 - 3.948  # newsroom.acg.aaa.com ...rise-40-cents-set-new-4-year-high (2026-05-03 table: current - week ago)
FL_2WK_UP = 4.427 - 3.948   # same page week-ago 3.948 (4/26) -> 2026-05-10 page current 4.427 (gas-prices-ease-after-hitting-four-year-high)
FL_YTD_HIGH = 4.52          # newsroom.acg.aaa.com/aaa-florida-gas-prices-drop-to-8-month-low (2026-11-15) "2026 high"
DAYS = 8                    # 12/23 observation -> 12/31 (close 14:55Z); AAA posts one value a day
LIVE_BOOK_470 = {"yes_bid": (0.01, 1.15), "yes_ask": (0.04, 481.0)}  # connector get_market/orderbook 2026-12-24 06:51Z


def phi(x):
    return 0.5 * (1 + math.erf(x / math.sqrt(2)))


def p_touch(gap, sigma_week, days=DAYS):
    """P(max of driftless Gaussian walk over `days` >= gap) by the reflection principle."""
    s = sigma_week * math.sqrt(days / 7.0)
    return 2 * (1 - phi(gap / s))


def fee(c, p):
    """Kalshi taker fee, dollars on the whole order: ceil(0.07*C*P*(1-P)) to the cent."""
    return math.ceil(round(0.07 * c * p * (1 - p) * 100, 9)) / 100


def newest(day):
    return sorted(glob.glob(os.path.join(ROOT, "data/snaps", day, "*.json.gz")))[-1]


def maxfl(path):
    d = json.load(gzip.open(path))
    return [m for m in d["markets"] if "MAXFL" in m["id"]]


if __name__ == "__main__":
    f = newest("2026-12-24")
    print("newest frame:", os.path.relpath(f, ROOT))
    for m in maxfl(f):
        print(m["id"], "yb", m.get("yb"), "ya", m.get("ya"), "nb", m.get("nb"), "na", m.get("na"),
              "ybs", m.get("ybs"), "yas", m.get("yas"), "vol24", m.get("vol24"), "oi", m.get("oi"), "fee", m.get("fee"))
    print("\nrung history (first/last frame of each day): id yb/ya")
    for day in ["2026-12-19", "2026-12-20", "2026-12-21", "2026-12-22", "2026-12-23", "2026-12-24"]:
        fr = sorted(glob.glob(os.path.join(ROOT, "data/snaps", day, "*.json.gz")))
        for tag, p in (("first", fr[0]), ("last", fr[-1])):
            print(day, tag, os.path.basename(p), [(m["id"].split("-")[-1], m.get("yb"), m.get("ya")) for m in maxfl(p)])

    print("\n--- gap ---")
    for k in (4.70, 4.90):
        g = k - FL_NOW
        print(f"strike {k:.2f}: gap {g:.4f} = {100*g/FL_NOW:.1f}% of {FL_NOW}; record 1wk rise {FL_WEEK_UP:.3f} -> {g/FL_WEEK_UP:.2f}x; record 2wk rise {FL_2WK_UP:.3f} -> {g/FL_2WK_UP:.2f}x")
    print(f"YTD high {FL_YTD_HIGH} < 4.70 by {4.70-FL_YTD_HIGH:.2f}")

    gap = 4.70 - FL_NOW
    print("\n--- touch probability, rung 4.70, driftless, %d days; sigma_week is the assumption ---" % DAYS)
    for sw in (0.05, 0.10, 0.20, FL_WEEK_UP, 0.60):
        print(f"sigma_week {sw:.3f}: P(touch) = {p_touch(gap, sw):.5f}")
    lo, hi = 0.01, 5.0
    for _ in range(80):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if p_touch(gap, mid) < 0.04 else (lo, mid)
    print(f"sigma_week needed for P(touch)=4c: {lo:.3f} ({lo/FL_WEEK_UP:.2f}x the record week)")

    P = p_touch(gap, FL_WEEK_UP)   # deliberately generous: the single largest documented week as 1 sigma
    print(f"\nmodel P(touch 4.70) = {P:.5f} (record week as 1-sigma)")
    for label, side, price, lots in (("buy NO @0.99 (hit YES bid 0.01)", "no", 0.99, LIVE_BOOK_470["yes_bid"][1]),
                                     ("buy YES @0.04 (lift ask)", "yes", 0.04, LIVE_BOOK_470["yes_ask"][1])):
        win = (1 - P) if side == "no" else P
        for c in (1, 100, lots):
            ev = win - price
            fe = fee(c, price)
            print(f"{label}: C={c:g} gross/ct {ev:+.5f} fee_total ${fe:.2f} net/ct {ev - fe/c:+.5f} net_total ${c*ev - fe:+.4f}")
    mk = (1 - P) - 0.97
    print(f"maker NO bid @0.97 (YES offer 0.03), fee 0: gross {mk:+.4f}/ct IF filled (fill untestable from snaps)")
