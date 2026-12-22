#!/usr/bin/env python3
"""CROSSTENOR-606: who trades the touch books and at what price vs the ladder-implied reflection fair?
From data/snaps frames only (read-only): when a touch market's cumulative `vol` rises between consecutive frames, take the frame's `last`
price as the print, classify it (>= mid: taker bought YES; < mid: taker sold YES) and compare to the same-frame reflection fair built by
crosstenor606_reflection_scan.py. Frames carry only the LAST print per 30 min, so counts are a floor on trades, and it is one print per frame.
Usage: python3 research/notes/crosstenor606_touch_prints.py"""
import glob, gzip, json, math, os, sys, statistics as st
from collections import defaultdict
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "research", "notes"))
import crosstenor606_reflection_scan as S

prev = {}
rows = defaultdict(list)
vol_tot = defaultdict(float)
for fp in sorted(glob.glob(os.path.join(ROOT, "data/snaps/*/*.json.gz"))):
    d = json.load(gzip.open(fp))
    mk = d["markets"]
    for p in mk:
        if p["series"] not in S.PATH2U or "31DEC26" not in p["id"] or not p.get("strike"):
            continue
        v = p.get("vol") or 0.0
        pv = prev.get(p["id"])
        prev[p["id"]] = v
        if pv is None or v <= pv + 1e-9 or not S.two(p) or p.get("last") is None:
            continue
        und, tser = S.PATH2U[p["series"]]
        high = p["series"].endswith("HIGHM")
        K = p["strike"]["floor"] if high else p["strike"]["cap"]
        rungs = [(t["strike"]["floor"], S.mid(t)) for t in mk if t["series"] == tser and "26DEC3117" in t["id"] and S.two(t) and t.get("strike")
                 and t["strike"]["type"] == "greater" and t["ya"] - t["yb"] <= 0.10 + 1e-9 and 0.04 <= S.mid(t) <= 0.96]
        fit = S.fit_ladder(rungs, K)
        mid = S.mid(p)
        side = "buy" if p["last"] >= mid else "sell"
        fair = S.fair_touch(fit[0], fit[1], K, high) if fit else None
        rows[p["id"]].append((v - pv, p["last"], mid, side, fair))
        vol_tot[p["id"]] += v - pv
print("%-34s %5s %9s %5s %5s %9s %9s" % ("market", "n_up", "d_vol", "buys", "sells", "last-fair", "last-mid"))
allbuy = []
for k, v in sorted(rows.items()):
    lf = [r[1] - r[4] for r in v if r[4] is not None]
    print("%-34s %5d %9.1f %5d %5d %9s %9.3f" % (k[2:], len(v), sum(r[0] for r in v), sum(1 for r in v if r[3] == "buy"), sum(1 for r in v if r[3] == "sell"),
                                       ("%+.3f" % st.mean(lf)) if lf else "n/a", st.mean(r[1] - r[2] for r in v)))
    allbuy += [(r[1] - r[4], r[3]) for r in v if r[4] is not None]
b = [x for x, s in allbuy if s == "buy"]; s_ = [x for x, s in allbuy if s == "sell"]
print("prints with a fit: buys %d mean last-fair %+.3f | sells %d mean last-fair %+.3f" % (len(b), st.mean(b) if b else float('nan'), len(s_), st.mean(s_) if s_ else float('nan')))
print("total new volume (contracts, all 31DEC26 touch markets across 111 frames):", round(sum(vol_tot.values()), 1))
