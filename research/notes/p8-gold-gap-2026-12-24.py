#!/usr/bin/env python3
"""P8 gold ladder-centre minus perp-ref gap, same-snapshot basis (2026-12-24). READ-ONLY research script.

Run:  python3 -I research/notes/p8-gold-gap-2026-12-24.py
Reads only data/snaps/*/*.json.gz and data/meta/{settled,perp_tape}.json. No network, no engine/ imports.

Question (desk trader 12-23 23:2xZ, request 1): was "gold ladder 3619.0 vs perp ref 3,627.9 = -8.9" a real
next-day-ladder gap, or an artefact of comparing a 22:53Z ladder snapshot with a perp read taken 26 min later?

Rules fixed BEFORE looking at any result (declared here, not tuned):
  * centre = where the YES mid (yb+ya)/2 crosses 0.50, linear in strike, using only rungs with both a bid and an
    ask, mid in [0.03, 0.97] and spread <= 0.05; at least 5 qualifying rungs; the crossing must be bracketed.
    Strike of a rung is strike.floor (the id suffix); ladder pays YES if settle > floor.
  * perp level = snapshot perp `ref` / cs (the index the perp tracks), AND mid=(bid+ask)/2 / cs; both read from the
    SAME snapshot file as the ladder (same ts). Frames with perp open != 1 or ok false are dropped.
  * gap = centre - ref/cs. Series KXGOLDD (daily) and KXGOLDW (weekly, same close) reported separately.
  * buckets by hours to the event's close: >18, 12-18, 6-12, 2-6, <2.
  * "stale-perp" test: pair the ladder centre of frame j with the perp ref of the NEXT tape row at least 26 min
    later (what the trader did by hand) and show how much of the |gap| that alone creates.
Every number in research/notes/p8-gold-gap-2026-12-24.md is printed by this script.
"""
import bisect
import collections
import datetime as dt
import glob
import gzip
import json
import math
import os
import statistics as st

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
D = lambda *p: os.path.join(ROOT, "data", *p)
Z = lambda x: dt.datetime.fromtimestamp(x, dt.timezone.utc).strftime("%m-%d %H:%M")

SERIES = ("KXGOLDD", "KXGOLDW")
PERP = "KXGOLDPERP"
MID_LO, MID_HI, MAX_SPREAD, MIN_RUNGS = 0.03, 0.97, 0.05, 5
BUCKETS = [("> 18 h", 18, 1e9), ("12-18 h", 12, 18), ("6-12 h", 6, 12), ("2-6 h", 2, 6), ("< 2 h", -1e9, 2)]


def centre(rungs):
    """rungs: list of (floor, yb, ya). Returns (centre, n_used) or (None, n_used)."""
    pts = []
    for fl, yb, ya in rungs:
        if yb is None or ya is None:
            continue
        mid = (yb + ya) / 2
        if ya - yb > MAX_SPREAD + 1e-12 or not (MID_LO <= mid <= MID_HI):
            continue
        pts.append((fl, mid))
    pts.sort()
    if len(pts) < MIN_RUNGS:
        return None, len(pts)
    for (k0, m0), (k1, m1) in zip(pts, pts[1:]):
        if m0 >= 0.5 >= m1 and m0 > m1:
            return k0 + (m0 - 0.5) / (m0 - m1) * (k1 - k0), len(pts)
    return None, len(pts)


def med(a):
    return st.median(a) if a else float("nan")


def f(x, nd=2):
    return "n/a" if x is None or (isinstance(x, float) and math.isnan(x)) else f"{x:.{nd}f}"


files = sorted(glob.glob(D("snaps", "*", "*.json.gz")))
TAPE = json.load(open(D("meta", "perp_tape.json")))[PERP]  # rows [ts, bid, ask, last, ref]
TTS = [r[0] for r in TAPE]
SETTLED = json.load(open(D("meta", "settled.json")))

rows = []  # one per (frame, series)
nframes = ndrop = 0
for fn in files:
    d = json.load(gzip.open(fn))
    nframes += 1
    p = {x["ticker"]: x for x in d["perps"].values()}.get(PERP)
    if not d.get("ok") or p is None or p.get("open") != 1:
        ndrop += 1
        continue
    cs = p["cs"]
    ref, mid = p["ref"] / cs, (p["bid"] + p["ask"]) / 2 / cs
    ev = collections.defaultdict(list)
    close = {}
    for m in d["markets"]:
        if m["series"] in SERIES and m.get("strike") and m["strike"].get("type") == "greater":
            ev[(m["series"], m["event"])].append((m["strike"]["floor"], m.get("yb"), m.get("ya")))
            close[(m["series"], m["event"])] = m["close"]
    for key, rungs in ev.items():
        c, n = centre(rungs)
        if c is None:
            continue
        h = (close[key] - d["ts"]) / 3600
        if h <= 0:
            continue
        # stale-perp pairing: the tape row at least 26 min after this frame
        # only where the 2-minute tape really covers that instant (it holds ~24 h); never extrapolate to an end row
        i = bisect.bisect_left(TTS, d["ts"] + 26 * 60)
        stale = TAPE[i][4] / cs if i < len(TAPE) and TTS[0] <= d["ts"] and TTS[i] - (d["ts"] + 26 * 60) <= 180 else None
        rows.append(dict(ts=d["ts"], series=key[0], event=key[1], h=h, c=c, n=n, ref=ref, mid=mid, stale=stale))

print(f"snapshot frames {nframes}, dropped (not ok / perp not open) {ndrop}, ladder-frame fits kept {len(rows)}")
print(f"first {Z(files and rows[0]['ts'])}Z last {Z(rows[-1]['ts'])}Z\n")

print("== 1. same-snapshot gap (centre - perp ref/cs), by series and hours to close ==")
print(f"{'series':8s} {'bucket':8s} {'n':>4s} {'median':>8s} {'p25':>8s} {'p75':>8s} {'mean':>8s} {'sd':>7s} {'|gap|>=5':>9s} {'max|gap|':>9s}")
for s in SERIES:
    for name, lo, hi in BUCKETS + [("ALL", -1e9, 1e9)]:
        g = [r["c"] - r["ref"] for r in rows if r["series"] == s and lo <= r["h"] < hi]
        if not g:
            continue
        q = st.quantiles(g, n=4) if len(g) >= 4 else [float("nan")] * 3
        print(f"{s:8s} {name:8s} {len(g):4d} {f(med(g)):>8s} {f(q[0]):>8s} {f(q[2]):>8s} {f(st.mean(g)):>8s} "
              f"{f(st.stdev(g) if len(g) > 2 else float('nan')):>7s} {sum(abs(x) >= 5 for x in g):9d} {f(max(abs(x) for x in g)):>9s}")

print("\n== 2. gap against mid instead of ref (is the ref-vs-mid wedge the story?) KXGOLDD, all buckets ==")
wedge = [r["ref"] - r["mid"] for r in rows if r["series"] == "KXGOLDD"]
g_mid = [r["c"] - r["mid"] for r in rows if r["series"] == "KXGOLDD"]
print(f"ref - mid ($/oz): median {f(med(wedge))} sd {f(st.stdev(wedge))} max|.| {f(max(abs(x) for x in wedge))};  "
      f"centre - mid: median {f(med(g_mid))} sd {f(st.stdev(g_mid))}")

print("\n== 3. the 12-23 evening, frame by frame (KXGOLDD, front event) ==")
print(f"{'frame':12s} {'h2close':>7s} {'centre':>9s} {'ref':>9s} {'gap':>7s} {'stale-ref(+26m)':>16s} {'gap_vs_stale':>12s}")
for r in rows:
    if r["series"] == "KXGOLDD" and "12-23 20:00" <= Z(r["ts"]) <= "12-24 01:30" and r["event"].endswith("13"):
        gs = r["c"] - r["stale"] if r["stale"] else None
        print(f"{Z(r['ts']):12s} {r['h']:7.2f} {r['c']:9.2f} {r['ref']:9.2f} {r['c']-r['ref']:7.2f} "
              f"{f(r['stale']):>16s} {f(gs):>12s}")

print("\n== 4. what a 26-minute stale perp pairing alone does to the gap (KXGOLDD, all frames) ==")
sg = [r["c"] - r["stale"] for r in rows if r["series"] == "KXGOLDD" and r["stale"]]
ag = [r["c"] - r["ref"] for r in rows if r["series"] == "KXGOLDD" and r["stale"]]
dd = [r["stale"] - r["ref"] for r in rows if r["series"] == "KXGOLDD" and r["stale"]]
print(f"tape covers {Z(TTS[0])}Z-{Z(TTS[-1])}Z; ")
print(f"n {len(sg)}; same-snapshot gap sd {f(st.stdev(ag))}, stale-paired gap sd {f(st.stdev(sg))}; "
      f"perp move over 26 min: sd {f(st.stdev(dd))}, share of |move| >= 5: {sum(abs(x) >= 5 for x in dd) / len(dd):.3f}, "
      f"share of same-snapshot |gap| >= 5: {sum(abs(x) >= 5 for x in ag) / len(ag):.3f}, "
      f"stale-paired |gap| >= 5: {sum(abs(x) >= 5 for x in sg) / len(sg):.3f}")

print("\n== 5. hindsight: settled gold days, last fit >= 1.5 h before close vs the settle bracket ==")
# bracket from settled.json: payout 1 at floor K means settle > K; payout 0 means settle <= K
byev = collections.defaultdict(dict)
for mid_, (pay, _) in SETTLED.items():
    if mid_.startswith("K:KXGOLDD-") and "-T" in mid_:
        byev["K:" + mid_[2:].rsplit("-", 1)[0]][float(mid_.rsplit("-T", 1)[1])] = pay
# plus the public-connector rung results the desk's own registered runs stored (ledger settled.json lags)
for fn in sorted(glob.glob(os.path.join(ROOT, "research", "notes", "p8-prereg-settle-2026-12-2?.connector-rungs.json"))):
    for evk, g in json.load(open(fn)).items():
        if evk.startswith("KXGOLDD-") and isinstance(g, dict):
            for k, pay in g.items():
                byev["K:" + evk][float(k.lstrip("T"))] = float(pay)
print("  (gold brackets from ledger settled.json + the connector overlays stored by the 12-22 and 12-23 runs)")
for ev, g in sorted(byev.items()):
    lo = max([k for k, p in g.items() if p == 1.0], default=None)
    hi = min([k for k, p in g.items() if p == 0.0], default=None)
    cand = [r for r in rows if r["event"] == ev and r["series"] == "KXGOLDD" and r["h"] >= 1.5]
    if not cand:
        print(f"  {ev}: bracket ({lo}, {hi}] no fit >= 1.5 h before close")
        continue
    r = min(cand, key=lambda r: r["h"])
    inside = lambda x: (lo is None or x > lo) and (hi is None or x <= hi)
    print(f"  {ev}: settle in ({lo}, {hi}]; fit {r['h']:.2f} h out: centre {r['c']:.1f} ({'inside' if inside(r['c']) else 'OUTSIDE'}), "
          f"ref {r['ref']:.1f} ({'inside' if inside(r['ref']) else 'OUTSIDE'}), gap {r['c']-r['ref']:+.1f}")

print("\n== 6. largest weekly-ladder gaps (is KXGOLDW's wider gap thin rungs?) ==")
w = sorted((r for r in rows if r["series"] == "KXGOLDW"), key=lambda r: -abs(r["c"] - r["ref"]))[:6]
for r in w:
    print(f"  {Z(r['ts'])}Z h2close {r['h']:.1f} centre {r['c']:.1f} ref {r['ref']:.1f} gap {r['c']-r['ref']:+.1f} rungs {r['n']}")
dw = {(r['ts']): r for r in rows if r['series'] == 'KXGOLDD' and r['event'][-2:] == r['event'][-2:]}
pairs = [(r['c'] - [q for q in rows if q['ts'] == r['ts'] and q['series'] == 'KXGOLDD' and q['event'][-8:] == r['event'][-8:]][0]['c'])
         for r in rows if r['series'] == 'KXGOLDW' and any(q['ts'] == r['ts'] and q['series'] == 'KXGOLDD' and q['event'][-8:] == r['event'][-8:] for q in rows)]
print(f"  weekly centre minus daily centre, same close and same frame: n {len(pairs)} median {f(med(pairs))} sd {f(st.stdev(pairs)) if len(pairs) > 2 else 'n/a'}")
