#!/usr/bin/env python3
"""barrier-r-20261224: who trades the far path rungs, and at what price vs the reflection fair? (prints inferred from frame-to-frame volume)
Imports the rows built by barrier-r-20261224-longshot-floor.py (same fit, same filters, untouched rungs only) and the cumulative `vol` field.
Run: python3 -I research/notes/barrier-r-20261224-prints.py"""
import glob, gzip, json, math, os, statistics, collections, runpy, io, contextlib
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
with contextlib.redirect_stdout(io.StringIO()):
    g = runpy.run_path(os.path.join(HERE, "barrier-r-20261224-longshot-floor.py"))
rows = g["rows"]; fee = g["fee"]
vol = {}   # (ts, id) -> (vol, last)
ts_list = []
for fp in sorted(glob.glob(os.path.join(ROOT, "data/snaps/*/*.json.gz"))):
    d = json.load(gzip.open(fp)); ts_list.append(d["ts"])
    for m in d["markets"]:
        vol[(d["ts"], m["id"])] = (m.get("vol"), m.get("last"), m.get("yb"), m.get("ya"))
prev = {ts_list[i]: ts_list[i - 1] for i in range(1, len(ts_list))}
def bucket(z): return "<1.5" if z < 1.5 else "1.5-2.0" if z < 2 else "2.0-2.5" if z < 2.5 else ">=2.5"
out = collections.defaultdict(list)
for r in rows:
    p = prev.get(r["ts"]);
    if p is None: continue
    a = vol.get((r["ts"], r["id"])); b = vol.get((p, r["id"]))
    if not a or not b or a[0] is None or b[0] is None or a[1] is None: continue
    dv = a[0] - b[0]
    if dv <= 0: continue
    price = a[1]
    side = "ask" if b[3] is not None and price >= b[3] - 0.005 else "bid" if b[2] is not None and price <= b[2] + 0.005 else "mid"
    out[bucket(r["z"])].append((r["id"], dv, price, r["fair"], side, r["u"], r["ev"], r["up"]))
print("print census: frame-to-frame volume increases on untouched path rungs (last price after the increase; one row = a frame interval, not a trade)")
print("%-8s %5s %6s %9s %9s %9s %8s %8s %8s" % ("z", "ints", "rungs", "contracts", "px(vw)", "fair(vw)", "at-ask", "at-bid", "mid"))
for b in ["<1.5", "1.5-2.0", "2.0-2.5", ">=2.5"]:
    v = out.get(b, [])
    if not v: print("%-8s 0" % b); continue
    tv = sum(x[1] for x in v); px = sum(x[1] * x[2] for x in v) / tv; fr = sum(x[1] * x[3] for x in v) / tv
    sd = collections.Counter(); [sd.__setitem__(x[4], sd[x[4]] + x[1]) for x in v]
    print("%-8s %5d %6d %9.0f %9.3f %9.3f %7.0f%% %7.0f%% %7.0f%%" % (b, len(v), len({x[0] for x in v}), tv, px, fr, 100 * sd["ask"] / tv, 100 * sd["bid"] / tv, 100 * sd["mid"] / tv))
print("\nper rung with prints (z>=1.5): contracts, volume-weighted print price vs fair, maker-SELL-YES edge per contract = px - fair - maker fee (0.0175 schedule, C=100)")
byr = collections.defaultdict(list)
for b in ["1.5-2.0", "2.0-2.5", ">=2.5"]:
    for x in out.get(b, []): byr[x[0]].append(x)
mf = lambda p: math.ceil(0.0175 * 100 * p * (1 - p) - 1e-12) / 100
for k, v in sorted(byr.items()):
    tv = sum(x[1] for x in v); px = sum(x[1] * x[2] for x in v) / tv; fr = sum(x[1] * x[3] for x in v) / tv
    print("  %-46s ints %3d contracts %8.0f px %.3f fair %.3f  sellYES edge %+.3f (taker-buyer side paid fee on top)" % (k[2:], len(v), tv, px, fr, px - fr - mf(px)))
print("\\ndistinct clusters among z>=1.5 print rungs: %d" % len({(x[5], x[6], x[7]) for b in ["1.5-2.0", "2.0-2.5", ">=2.5"] for x in out.get(b, [])}))
