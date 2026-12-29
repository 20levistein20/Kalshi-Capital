"""BASISMR-305 step 2: natgas ladder centres by event vs the HH perp ref/mid, per 30-min snapshot frame.
Centre of an event = strike where the YES mid (ybid+yask)/2 crosses 0.5, linear between adjacent two-sided rungs
(spread <= 0.10, mids monotone-fixed), as in research/notes/pyth-perp-basis-2026-12-22.md section 2a. Read-only; data/snaps only.
Output columns: frame, event, close (UTC), n rungs, centre, (centre-ref)/ref in %, (mid-ref)/ref in bps.
Usage (repo root): python3 -I research/notes/basismr_305_ladder_centres.py"""
import glob, gzip, json, datetime as dt
import numpy as np
Z = lambda x: dt.datetime.fromtimestamp(x, dt.UTC).strftime("%m-%d %H:%M")
rows = []
for f in sorted(glob.glob("data/snaps/*/*.json.gz")):
    d = json.load(gzip.open(f))
    if not d.get("ok"): continue
    p = d["perps"].get("P:KXHHGASFUTURE")
    if not p or not p.get("open") or not p.get("ref"): continue
    mid = (p["bid"] + p["ask"]) / 2
    if (p["ask"] - p["bid"]) / mid > 0.0015: continue
    ev = {}
    for m in d["markets"]:
        if m["series"] not in ("KXNATGASD", "KXNATGASW", "KXNATGASMON") or m.get("strike", {}).get("type") != "greater": continue
        yb, ya = m.get("yb"), m.get("ya")
        if yb is None or ya is None or ya - yb > 0.10: continue
        ev.setdefault((m["event"], m["close"]), []).append((m["strike"]["floor"], (yb + ya) / 2))
    for (e, close), r in ev.items():
        r.sort(); k = np.array([a for a, _ in r]); q = np.minimum.accumulate(np.array([b for _, b in r]))
        if len(r) < 4 or not (q[0] > 0.5 >= q[-1]): continue
        i = int(np.where(q > 0.5)[0][-1]); c = k[i] + (q[i] - 0.5) / (q[i] - q[i + 1]) * (k[i + 1] - k[i]) if q[i] > q[i + 1] else k[i]
        hrs = (close - d["ts"]) / 3600
        rows.append((d["ts"], e, close, hrs, len(r), c, p["ref"], mid))
import collections,statistics
by=collections.defaultdict(list)
for ts,e,close,hrs,n,c,ref,mid in rows:
    if hrs<=26: by[dt.datetime.fromtimestamp(ts,dt.UTC).strftime("%m-%d")].append(c-ref*10)
for k in sorted(by): v=by[k]; print(k,len(v),"median gap %.4f"%statistics.median(v),"min %.3f max %.3f"%(min(v),max(v)))
raise SystemExit
for ts, e, close, hrs, n, c, ref, mid in rows:
    print(f"{Z(ts)}  {e:28s} {Z(close)} {hrs:6.1f} {n:2d} {c:7.3f} {ref*10:7.3f} {100*(c/(ref*10)-1):8.2f} {1e4*(mid/ref-1):8.1f}")
json.dump(rows, open("/dev/stdout", "w")) if False else None
