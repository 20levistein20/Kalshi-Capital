"""P5 (Ingrid, 2026-12-26): (1) persistence of the natgas venue-print minus HH-perp basis; (2) the HIGHM window running max re-expressed on the
venue's scale by carrying the basis (bp) between daily prints. Inputs: research/notes/p5-natgas-copper-basis-2026-12-26.json (made by the sibling
script from engine.panel.prints and data/cache/perp_candles.json). The window start comes from the rule text (after 5:20 PM ET Dec 9 = 22:20Z).
CAVEAT stated in the output: the venue settles on Pyth NATGAS 1-minute closes (feed 3265, not stored); the print is one point a day (22:00Z);
the hourly basis between prints is INTERPOLATED, not observed. This is an estimate of where the venue's max sits, not a measurement of it."""
import json, math
import numpy as np
from pathlib import Path
P = json.load(open("research/notes/p5-natgas-copper-basis-2026-12-26.json"))["pairs"]
g = sorted([r for r in P if r["und"] == "NATGAS"], key=lambda r: r["close"])
t = np.array([r["close"] for r in g]); b = np.array([r["bp"] for r in g])
print("== (1) persistence; n=%d daily pairs (first diffs use consecutive prints, gap in days shown)" % len(g))
dt_d = np.diff(t) / 86400
db = np.diff(b)
print("lag-1 autocorrelation of the basis (bp): %.2f" % np.corrcoef(b[:-1], b[1:])[0, 1])
print("sd of level %.0f bp; sd of one-print change %.0f bp (mean step %.1f days)" % (b.std(ddof=1), db.std(ddof=1), dt_d.mean()))
rm0 = math.sqrt(np.mean(b[1:] ** 2)); rmp = math.sqrt(np.mean((b[1:] - b[:-1]) ** 2))
print("one-step-ahead RMSE: basis=0 -> %.0f bp ; basis=last print -> %.0f bp  (persistence %s)" % (rm0, rmp, "better" if rmp < rm0 else "NOT better"))
print("in-window-only (12-10..12-23, the HIGHM window): mean %.0f bp, min %.0f, max %.0f" % tuple([b[t >= 1797027600].mean(), b[t >= 1797027600].min(), b[t >= 1797027600].max()]) if (t >= 1797027600).any() else "")
cj = json.load(open("data/cache/perp_candles.json"))["candles"]["KXHHGASFUTURE"]
cs = 0.1
START = 1797027600 - 0  # placeholder replaced below
import datetime as dtm
START = dtm.datetime(2026, 12, 9, 22, 20, tzinfo=dtm.timezone.utc).timestamp()
rows = [(r[0], r[2] / cs, r[4] / cs) for r in cj if r[0] > START + 3600]   # (end ts, high, close), first full candle after the start
tt = np.array([x[0] for x in rows]); hi = np.array([x[1] for x in rows]); cl = np.array([x[2] for x in rows])
bb = np.interp(tt, t, b)                                                      # carries the first/last print's bp outside the print range
adj_cl = cl * (1 + bb / 1e4); adj_hi = hi * (1 + bb / 1e4)
print("\n== (2) HIGHM window since %s: %d hourly candles" % (dtm.datetime.fromtimestamp(START, dtm.timezone.utc).isoformat(), len(rows)))
print("perp: max hourly close %.3f, max hourly high %.3f" % (cl.max(), hi.max()))
print("venue-scale (basis interpolated between daily prints): max hourly close %.3f, max hourly high %.3f" % (adj_cl.max(), adj_hi.max()))
for K in (3.6, 3.7, 3.8, 3.9, 4.0):
    n_p = int((cl >= K).sum()); n_v = int((adj_cl >= K).sum()); n_vh = int((adj_hi >= K).sum())
    print("  K %.1f: perp hourly closes >= K: %3d | venue-scale closes >= K: %3d | venue-scale highs >= K: %3d" % (K, n_p, n_v, n_vh))
# sensitivity: what basis error would be needed to reach K at the venue-scale max-high
k = int(np.argmax(adj_hi)); print("\nvenue-scale max-high candle ends %s, perp high %.3f, interpolated basis %+.0f bp" % (dtm.datetime.fromtimestamp(tt[k], dtm.timezone.utc).strftime("%m-%d %H:%MZ"), hi[k], bb[k]))
for K in (3.7, 3.8, 3.9):
    need = (K / adj_hi.max() - 1) * 1e4
    print("  K %.1f needs the venue's true max to sit %+.0f bp above that estimate (one-step basis change sd %.0f bp)" % (K, need, db.std(ddof=1)))
