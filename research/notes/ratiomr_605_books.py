"""RATIOMR-605 step 3: executable vs mid basis on the synced tape (24 h of 2-min ticks) and 30-min bars (4.4 days). Read-only.
For each perp: share of ticks with spread > 25 / 100 bps of mid, median spread, median (mid-ref) and median executable gaps,
and how often an executable edge exists: bid above ref (sell above the index) or ask below ref (buy below), net of the 12 bps taker fee on the
entry leg and a 12 bps exit fee (exit assumed at ref, i.e. no exit spread - generous).
Run: python3 -I research/notes/ratiomr_605_books.py"""
import json, os
import numpy as np
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
tape = json.load(open(os.path.join(ROOT, "data/meta/perp_tape.json")))
bars = json.load(open(os.path.join(ROOT, "data/meta/perp_bars.json")))
print("A. 2-min tape (rows [ts,bid,ask,last,ref]); bps of ref")
print("%-16s %5s %7s %7s %7s | %7s %7s %7s | %6s %6s %6s %6s" % ("perp", "rows", "sp_med", "%>25bp", "%>100bp", "mid-ref", "bid-ref", "ask-ref", "sellEdge>24", "buyEdge>24", "maxSell", "maxBuy"))
for t, rows in tape.items():
    if t == "_spread": continue
    a = np.array([[r[0], r[1] or np.nan, r[2] or np.nan, r[3] or np.nan, r[4] or np.nan] for r in rows], float)
    ok = np.isfinite(a[:, 1]) & np.isfinite(a[:, 2]) & np.isfinite(a[:, 4])
    a = a[ok]; bid, ask, ref = a[:, 1], a[:, 2], a[:, 4]
    mid = (bid + ask) / 2
    sp = (ask - bid) / ref * 1e4
    sell = (bid - ref) / ref * 1e4          # >0: can sell above the index
    buy = (ref - ask) / ref * 1e4           # >0: can buy below the index
    print("%-16s %5d %7.1f %6.1f%% %6.1f%% | %7.1f %7.1f %7.1f | %6.1f%% %6.1f%% %6.1f %6.1f" % (
        t, len(a), np.median(sp), 100 * np.mean(sp > 25), 100 * np.mean(sp > 100), np.median((mid - ref) / ref * 1e4),
        np.median(sell), np.median(-buy), 100 * np.mean(sell > 24), 100 * np.mean(buy > 24), sell.max(), buy.max()))
print("\nB. 30-min bars (rows [ts,mid,ref,spread,open]), open bars only; spread in bps of mid")
print("%-16s %5s %7s %7s %7s %7s %9s" % ("perp", "bars", "sp_med", "sp_p90", "%>100bp", "sp_max", "|mid-ref|med"))
for t, rows in bars.items():
    r = [x for x in rows if len(x) > 4 and x[4] == 1 and x[3] is not None and x[1] and x[2]]
    sp = np.array([x[3] / x[1] * 1e4 for x in r]); dev = np.array([abs(x[1] - x[2]) / x[2] * 1e4 for x in r])
    print("%-16s %5d %7.1f %7.1f %6.1f%% %7.0f %9.1f" % (t, len(r), np.median(sp), np.percentile(sp, 90), 100 * np.mean(sp > 100), sp.max(), np.median(dev)))
