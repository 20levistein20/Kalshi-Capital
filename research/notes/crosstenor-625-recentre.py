#!/usr/bin/env python3
"""CROSSTENOR-625 / does the NEXT-day KXWTI ladder re-centre on the settle that was just printed? (the vol-free same-print test the Dec 24 -> Dec 28 pair will run)
For each ordinary night N (settle 19:30Z), known bracket of the day-N settle = (highest rung with mid>=0.9, lowest rung with mid<=0.1) in the last frame of event N
before its 23:30Z close; the day-(N+1) ladder is fitted in every frame 19:45Z-23:20Z (>=4 anchors). Error e = fitted centre - bracket midpoint (bracket width printed).
Also prints the perp ref*100 in the same frame (the perp is open on ordinary nights) so the ladder centre and the perp can be compared against the known number.
Read-only data/. Run: python3 -I research/notes/crosstenor-625-recentre.py"""
import glob, gzip, json, math, os, datetime as dt, collections, statistics as st
import numpy as np
from scipy.optimize import least_squares
from scipy.stats import norm
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
UTC = dt.timezone.utc
def T(ts): return dt.datetime.fromtimestamp(ts, UTC)
def fit(r):
    K = np.array([x[0] for x in r]); m = np.array([x[1] for x in r]); c0 = float(K[np.argmin(abs(m - .5))]); best = None
    for s0 in (.5, 1., 2., 3.):
        q = least_squares(lambda p: norm.cdf((p[0] - K) / abs(p[1])) - m, [c0, s0], bounds=([K.min() - 10, .05], [K.max() + 10, 20]))
        if best is None or q.cost < best.cost: best = q
    return float(best.x[0]), float(abs(best.x[1]))
def anchors(rows):
    o = []
    for x in rows:
        yb, ya = x.get("yb"), x.get("ya")
        if yb is None or ya is None or ya - yb > .05 + 1e-9: continue
        mid = (yb + ya) / 2
        if .03 <= mid <= .97: o.append((x["strike"]["floor"], mid))
    return sorted(o)
F = []
for p in sorted(glob.glob(ROOT + "/data/snaps/*/*.json.gz")):
    d = json.load(gzip.open(p)); F.append(d)
def ev_rows(d, e): return [m for m in d["markets"] if m["event"] == "K:KXWTI-" + e and m.get("strike")]
pairs = [("26DEC2118", "26DEC2218", 21), ("26DEC2218", "26DEC2318", 22), ("26DEC2318", "26DEC2418", 23)]
allerr = []
for prev, nxt, day in pairs:
    # known bracket from last frame of prev before 23:30Z close
    last = None
    for d in F:
        t = T(d["ts"])
        if (t.month, t.day) == (12, day) and t.hour >= 20 and ev_rows(d, prev): last = d
    if last is None: print(prev, "no post-settle frame"); continue
    mids = {m["strike"]["floor"]: ((m["yb"] + m["ya"]) / 2 if m.get("yb") is not None and m.get("ya") is not None else (m["yb"] if m.get("yb") is not None else m.get("ya"))) for m in ev_rows(last, prev)}
    yes = [k for k, v in mids.items() if v is not None and v >= .9]; no = [k for k, v in mids.items() if v is not None and v <= .1]
    lo, hi = max(yes), min(k for k in no if k > max(yes)) if any(k > max(yes) for k in no) else None
    if hi is None: print(prev, "bracket open-ended", lo); continue
    mid = (lo + hi) / 2
    print(f"\n{prev}: settle bracket from frame {T(last['ts']).strftime('%m-%d %H:%MZ')}: ({lo},{hi}] midpoint {mid:.3f}, width {hi-lo:.2f}  [rung-width limit on 'known' S]")
    errs = []
    for d in F:
        t = T(d["ts"])
        if (t.month, t.day) != (12, day): continue
        hm = t.hour + t.minute / 60
        if not (19.75 <= hm <= 23.34): continue
        a = anchors(ev_rows(d, nxt))
        w = d["perps"].get("P:KXWTIFUTURE")
        pr = w["ref"] * 100 if w else float("nan")
        if len(a) < 4: print(f"  {t.strftime('%H:%MZ')} anchors {len(a)} (<4) perp_ref*100 {pr:.2f}"); continue
        c, s = fit(a); errs.append(c - mid)
        print(f"  {t.strftime('%H:%MZ')} next-day ladder c={c:.3f} s={s:.3f} anchors {len(a)} | c-mid={c-mid:+.3f} | perp_ref*100={pr:.3f} perp-mid={pr-mid:+.3f}")
    if errs:
        print(f"  -> {len(errs)} frames, mean err {np.mean(errs):+.3f}, abs mean {np.mean(np.abs(errs)):.3f}, max abs {np.max(np.abs(errs)):.3f}")
        allerr.append((prev, np.mean(errs), np.mean(np.abs(errs)), len(errs)))
print("\nper-night summary (event, mean error $, mean |error| $, frames):", [(a, round(b, 3), round(c, 3), n) for a, b, c, n in allerr])
print("1 night = 1 independent number; n nights =", len(allerr))
