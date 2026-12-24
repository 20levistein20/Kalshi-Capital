"""RATIOMR-608 side facts (descriptive, read-only): how often each leg's ref price changes between 30-min bars, and the gold/silver weekend rows. python3 -I research/notes/ratiomr_608_refstale.py"""
import json, os, math, datetime as dt
import numpy as np
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
B = json.load(open(os.path.join(ROOT, "data/meta/perp_bars.json")))
C = json.load(open(os.path.join(ROOT, "data/cache/perp_candles.json")))["candles"]
for t in ["KXGOLDPERP", "KXSILVERPERP", "KXCOPPERPERP", "KXALUMINUMPERP", "KXPLATINUMPERP", "KXPALLADIUMPERP"]:
    a = [r for r in B[t] if r[4] == 1 and r[2] is not None]
    ref = np.array([r[2] for r in a]); ch = np.r_[True, np.diff(ref) != 0]
    # longest run of unchanged ref (in bars)
    run = best = 0
    for c in ch[1:]:
        run = 0 if c else run + 1; best = max(best, run)
    print(f"{t:16s} open bars {len(a):3d}  ref changed in {ch.mean():.3f} of bars; longest unchanged ref run {best} bars ({best*0.5:.1f} h)")
# weekends: gold/silver candle steps on weekend labels vs weekday labels
def steps(t):
    a = sorted(C[t]); ts = np.array([r[0] for r in a]); x = np.log([r[4] for r in a]); return ts, x
for t in ("KXGOLDPERP", "KXSILVERPERP"):
    ts, x = steps(t); d = np.diff(x); ok = np.diff(ts) == 3600
    lab = ts[1:]; wk = np.array([(dt.datetime.fromtimestamp(s, dt.UTC).weekday() in (5, 6)) or (dt.datetime.fromtimestamp(s, dt.UTC).weekday() == 4 and dt.datetime.fromtimestamp(s, dt.UTC).hour == 23) for s in lab])
    print(f"{t}: weekend-label 1h steps n {int((ok & wk).sum())} sd {d[ok & wk].std()*1e4:.1f} bps; weekday n {int((ok & ~wk).sum())} sd {d[ok & ~wk].std()*1e4:.1f} bps")
