"""RATIOMR-604 step 5: where is the gold/silver z TODAY, using the hourly candles plus the engine's own :00 bars after the candle file's last row,
and how many entry-days did the same rule produce per weekday in the 30-day sample (the expected entry count for the days a bot has left).
Read-only on data/.   Run from the repo root:  python3 -I research/notes/ratiomr_604_now.py"""
import json, math, os, datetime as dt
import numpy as np
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
cand = json.load(open(os.path.join(ROOT, "data/cache/perp_candles.json")))["candles"]
bars = json.load(open(os.path.join(ROOT, "data/meta/perp_bars.json")))
def series(t, scale):
    c = {int(r[0]): float(r[4]) * scale for r in cand[t] if r[4] is not None}
    last = max(c)
    for r in bars[t]:                       # engine bars on the hour, after the last candle (bar label = slot start; use the slot that ENDS at the hour => label + 1800 is the close; keep :00 slots only as a proxy for the hour-end value)
        if r[0] % 3600 == 0 and r[0] > last and r[4] == 1:
            c[int(r[0])] = float(r[1]) * scale
    return c
G, S = series("KXGOLDPERP", 1e3), series("KXSILVERPERP", 10.0)
ks = np.array(sorted(set(G) & set(S)))
x = np.log(np.array([G[k] for k in ks]) / np.array([S[k] for k in ks]))
dow = ((ks // 86400) + 3) % 7; hr = (ks % 86400) // 3600
closed = ((dow == 4) & (hr >= 22)) | (dow == 5) | ((dow == 6) & (hr < 23))
def zat(t, W=240):
    idx = np.where(~closed[: t + 1])[0][-W:]
    w = x[idx]
    return (x[t] - w.mean()) / w.std(), w.std() * 1e4, w.mean()
print("last 12 rows: (UTC, ratio, z)")
for t in range(len(ks) - 12, len(ks)):
    z, sd, mu = zat(t)
    print("  %s  ratio %.2f  z %+.2f  (window sd %.0f bps, window mean ratio %.2f)" % (dt.datetime.fromtimestamp(ks[t], dt.UTC).strftime("%a %m-%d %H:%M"), math.exp(x[t]), z, sd, math.exp(mu)))
# frequency of qualifying entry-days per weekday in the sample
for THR in (1.5, 2.0):
    days = set(); wk = set()
    for t in range(len(ks)):
        if closed[t] or dow[t] > 4:
            continue
        wk.add(int(ks[t] // 86400))
        if hr[t] < 4 or hr[t] > 16: continue
        idx = np.where(~closed[: t + 1])[0][-240:]
        if len(idx) < 120: continue
        z = (x[t] - x[idx].mean()) / x[idx].std()
        if abs(z) >= THR: days.add(int(ks[t] // 86400))
    print("THR %.1f: qualifying entry-days %d of %d weekdays with data (%.2f per weekday)" % (THR, len(days), len(wk), len(days) / len(wk)))
