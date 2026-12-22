"""SPREADMR-206 step 1: is the Brent-WTI spread implied by the two DAILY crude ladders (KXBRENTD, KXWTI) blind to the perp spread's
deviation from its mean?  Read-only on data/.  Run from repo root:  python3 -I research/notes/spreadmr_206_ladder_blind.py
Per 30-min frame in data/snaps: ladder-implied median (strike where YES mid crosses 0.5, linear between adjacent rungs) of the nearest-to-close
KXBRENTD and KXWTI event; perp mid from data/meta/perp_bars.json at the same 30-min slot (price / 0.01 = $/bbl).
"""
import glob, gzip, json, os, math, datetime as dt
import numpy as np
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
bars = json.load(open(os.path.join(ROOT, "data/meta/perp_bars.json")))
BM = {t: {int(r[0]): r for r in bars[t]} for t in ("KXBRENTFUTURE", "KXWTIFUTURE")}
F = lambda ts: dt.datetime.fromtimestamp(int(ts), dt.UTC).strftime("%m-%d %H:%M")

def implied_median(rungs):
    rungs = sorted(rungs)
    for (k1, p1), (k2, p2) in zip(rungs[:-1], rungs[1:]):
        if p1 >= 0.5 >= p2 and p1 > p2:
            return k1 + (k2 - k1) * (p1 - 0.5) / (p1 - p2), k2 - k1
    return None

SER = {"KXBRENTD": "B", "KXWTI": "W"}
rows = {}
for f in sorted(glob.glob(os.path.join(ROOT, "data/snaps/*/*.json.gz"))):
    d = json.load(gzip.open(f, "rt")); ts = d["ts"]
    if not d.get("ok"): continue
    ev = {}
    for m in d["markets"]:
        if m["series"] in SER and m.get("status") == "active" and m.get("strike") and m["strike"].get("type") == "greater":
            if m.get("yb") is None or m.get("ya") is None or m["close"] <= ts: continue
            ev.setdefault((m["series"], m["close"]), []).append((m["strike"]["floor"], (m["yb"] + m["ya"]) / 2, m["ya"] - m["yb"], m["yb"], m["ya"]))
    best = {}
    for (s, c), rg in ev.items():
        if s not in best or c < best[s][0]: best[s] = (c, rg)
    out = {}
    for s, (c, rg) in best.items():
        # WTI daily pays on the 19:30Z print but closes 4 h later: skip frames after the print
        settle = c - 4 * 3600 if s == "KXWTI" else c
        if ts >= settle: continue
        im = implied_median([(k, p) for k, p, *_ in rg])
        if im is None or len(rg) < 4: continue
        out[s] = dict(L=im[0], gap=im[1], h=(settle - ts) / 3600.0, n=len(rg), close=c)
    if len(out) == 2: rows[ts] = out

recs = []
for ts in sorted(rows):
    slot = int(ts // 1800) * 1800
    b, w = BM["KXBRENTFUTURE"].get(slot), BM["KXWTIFUTURE"].get(slot)
    if not b or not w or not b[4] or not w[4]: continue    # open-book only
    pb, pw = b[1] / 0.01, w[1] / 0.01
    o = rows[ts]
    recs.append((ts, o["KXBRENTD"]["L"], pb, o["KXWTI"]["L"], pw, o["KXBRENTD"]["h"], o["KXWTI"]["h"]))
A = np.array(recs)
print("frames with both implied medians and both perps open-book: %d, distinct Brent events %d, WTI events %d" % (
    len(A), len({rows[r[0]]['KXBRENTD']['close'] for r in recs}), len({rows[r[0]]['KXWTI']['close'] for r in recs})))
bB = A[:, 1] - A[:, 2]; bW = A[:, 3] - A[:, 4]
sp_perp = A[:, 2] - A[:, 4]; sp_lad = A[:, 1] - A[:, 3]; bS = sp_lad - sp_perp
print("Brent ladder-median minus perp mid ($/bbl): mean %.3f sd %.3f | WTI: mean %.3f sd %.3f" % (bB.mean(), bB.std(ddof=1), bW.mean(), bW.std(ddof=1)))
print("spread basis (ladder spread - perp spread): mean %.3f sd %.3f $/bbl  (n %d)" % (bS.mean(), bS.std(ddof=1), len(bS)))
# persistence within an event: demean by (Brent event, WTI event) group
g = {}
for r, s in zip(recs, bS):
    g.setdefault((rows[r[0]]['KXBRENTD']['close'], rows[r[0]]['KXWTI']['close']), []).append(s)
print("spread basis by event pair (n, mean, sd):")
for k, v in g.items(): print("  %s | %s  n=%3d mean %+.3f sd %.3f" % (F(k[0]), F(k[1]), len(v), np.mean(v), np.std(v, ddof=1) if len(v) > 1 else float('nan')))
# does the ladder spread basis shade toward the mean?  the perp spread's deviation from the trailing mean of this table's own events
dev = sp_perp - sp_perp.mean()
print("corr(spread basis, perp spread deviation from sample mean) = %.3f   (a spread-aware ladder would give a NEGATIVE number)" % np.corrcoef(bS, dev)[0, 1])
within = np.concatenate([np.array(v) - np.mean(v) for v in g.values()])
devw = np.concatenate([sp_perp[[i for i, r in enumerate(recs) if (rows[r[0]]['KXBRENTD']['close'], rows[r[0]]['KXWTI']['close']) == k]] for k in g])
devw = np.concatenate([ (lambda ix: sp_perp[ix]-sp_perp[ix].mean())([i for i, r in enumerate(recs) if (rows[r[0]]['KXBRENTD']['close'], rows[r[0]]['KXWTI']['close']) == k]) for k in g])
print("within-event corr(spread basis, perp spread dev) = %.3f (n %d)" % (np.corrcoef(within, devw)[0, 1], len(within)))
print("perp spread over frames: mean %.2f sd %.2f; ladder-implied spread mean %.2f sd %.2f" % (sp_perp.mean(), sp_perp.std(ddof=1), sp_lad.mean(), sp_lad.std(ddof=1)))
print("hours to Brent close at frames: min %.1f max %.1f ; to WTI settle: min %.1f max %.1f" % (A[:,5].min(), A[:,5].max(), A[:,6].min(), A[:,6].max()))
