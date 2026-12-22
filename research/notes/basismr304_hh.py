"""BASISMR-304 step 5: the real-rule HH carry if held only AROUND the 19:30Z mark (price risk of minutes, not days) - an extension of BASISMR-303 section 'hold H funding days'.
Read-only, python3 -I. Inputs: basismr304_tape_merged.json.gz, data/meta/perp_bars.json. Valid-row rule as basismr303_gap_tape.py. All gap numbers are touch-price proxies (upper bound).
(a) the window ending 12-21 19:30Z re-derived (303: -33.41) and the PARTIAL window since 12-21 19:30Z (not complete: it ends 12-22 19:30Z);
(b) the sd of the mid change over 10-minute holds on valid rows in 11:30-21:00Z on 12-21 (one trading day: n windows is NOT n independent days);
(c) arithmetic: net = |premium| - (2 x 12 bps taker + full spread) per trade, versus the sd, and what the PAPER engine would credit a holder across 19:30Z (nothing: its instants are 05/13/21Z)."""
import json, gzip, os, datetime as dt
import numpy as np
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
T = json.load(gzip.open(os.path.join(ROOT, "research/notes/basismr304_tape_merged.json.gz")))["KXHHGASFUTURE"]
B = json.load(open(os.path.join(ROOT, "data/meta/perp_bars.json")))["KXHHGASFUTURE"]
z = lambda m, d, h, mi=0: dt.datetime(2026, m, d, h, mi, tzinfo=dt.UTC).timestamp()
iso = lambda t: dt.datetime.fromtimestamp(t, dt.UTC).strftime("%m-%d %H:%M")
r = np.array(T, float); ts, bid, ask, last, ref = r.T
mid = (bid + ask) / 2; spr = (ask - bid) / ref * 1e4
bts = np.array([b[0] for b in B]); bop = np.array([b[4] for b in B])
idx = np.searchsorted(bts, ts, side="right") - 1
opn = np.where(idx >= 0, bop[np.clip(idx, 0, None)], 0) == 1
med = np.median(spr[opn & (spr < 60)]); ok = opn & (spr <= max(4 * med, 15))
prem = (np.maximum(0, bid - ref) - np.maximum(0, ref - ask)) / ref * 1e4
print("median open full spread %.2f bps; valid rows %d of %d" % (med, ok.sum(), len(ts)))
E_ = z(12, 21, 19, 30)
m = ok & (ts > E_ - 86400) & (ts <= E_)
print("(a) completed window ending %s: %d valid rows (%.1f h), mean premium %+.2f bps (303: -33.41)" % (iso(E_), m.sum(), m.sum() * 2 / 60, prem[m].mean()))
m2 = ok & (ts > E_) & (ts <= ts[-1])
print("    PARTIAL window %s -> %s: %d valid rows (%.1f h of about 20), mean premium so far %+.2f bps; by 3-h block:" % (iso(E_), iso(ts[-1]), m2.sum(), m2.sum() * 2 / 60, prem[m2].mean()))
for lo in range(0, 24, 3):
    a = z(12, 21, 19, 30) + lo * 3600; mm = ok & (ts > a) & (ts <= a + 3 * 3600)
    if mm.sum() > 10: print("      %s +3h: %3d rows mean premium %+7.2f" % (iso(a), mm.sum(), prem[mm].mean()))
# (b) 10-minute holds, non-overlapping, 12-21 11:30-21:00Z
a0, a1 = z(12, 21, 11, 30), z(12, 21, 21, 0)
ch = []
t = a0
while t + 600 <= a1:
    i = np.searchsorted(ts, t); j = np.searchsorted(ts, t + 600)
    if j < len(ts) and ok[i] and ok[j] and abs(ts[i] - t) < 150 and abs(ts[j] - t - 600) < 150:
        ch.append((mid[j] - mid[i]) / mid[i] * 1e4)
    t += 600
ch = np.array(ch)
print("(b) 10-min mid changes, 12-21 11:30-21:00Z, non-overlapping, valid both ends: n=%d (ONE trading day), mean %+.2f bps, sd %.2f bps" % (len(ch), ch.mean(), ch.std(ddof=1)))
cost = 24 + med
for carry in (33.41, 46.2, 20.0, 10.0):
    print("(c) premium %5.1f bps/day: net per trade (one mark crossed) = %+.1f bps vs 10-min price sd %.1f -> per-trade ratio %+.2f; days to t=2 at that ratio: %.0f" % (carry, carry - cost, ch.std(ddof=1), (carry - cost) / ch.std(ddof=1), (2 / max((carry - cost) / ch.std(ddof=1), 1e-9)) ** 2))
print("    cost = 2 x 12 bps taker + full spread %.1f bps = %.1f bps; break-even premium %.1f bps/day" % (med, cost, cost))
print("    PAPER engine for a holder across 19:30Z only (e.g. 19:25-19:35Z): instants 05/13/21Z are not crossed -> credit 0 bps; the paper ledger cannot show this carry at all.")
