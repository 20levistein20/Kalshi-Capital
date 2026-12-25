#!/usr/bin/env python3
"""coverage_now.py - counts for REPORT_extrema.md (read-only): per scored series, rungs ever framed, rungs in the latest
frame, two-sided in the latest frame, and the rehearsal row strata per horizon (every event's close moved to last frame + 1h)."""
import sys, time
from collections import Counter, defaultdict
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import score_extrema as S

D = S.Data(S.ROOT, time.time())
evs = S.events_in_frames(D)
last = D.frames[-1]
print("frames %d, %s .. %s; latest frame %s" % (len(D.frames), S.iso(D.fts[0]), S.iso(D.fts[-1]), S.iso(last["ts"])))
inlast = defaultdict(list)
for m in last["rows"]:
    inlast[m["event"]].append(m)
print("\n%-17s %-10s %6s %6s %6s %6s  %s" % ("series", "close", "rungs", "in_last", "2-sid", "1-sid", "model"))
tot = Counter()
for e in sorted(evs, key=lambda k: (evs[k]["series"], k)):
    info = evs[e]
    ms = inlast.get(e, [])
    two = sum(1 for m in ms if m.get("yb") is not None and m.get("ya") is not None)
    one = len(ms) - two
    print("%-17s %-10s %6d %6d %6d %6d  %s" % (info["series"], S.iso(info["close"]), len(info["ids"]), len(ms), two, one,
                                             "no_model" if info["series"] in S.NO_MODEL else ("daily-print, unseeded" if S.FAM[info["series"]][2] else "perp " + S.FAM[info["series"]][0])))
    tot["rungs"] += len(info["ids"]); tot["in_last"] += len(ms); tot["two"] += two; tot["one"] += one
print("TOTAL rungs ever framed %(rungs)d, in latest frame %(in_last)d (two-sided %(two)d, one-sided %(one)d)" % tot)

pc = D.fts[-1] + 3600.0
print("\nREHEARSAL strata (closes moved to %s) for the model-mapped events only; rows per stratum, by horizon" % S.iso(pc))
labs = ["headline", "touched", "one_sided", "window_unseeded", "stale_ref", "no_vol", "crossed"]
print("%-6s %6s %s   %s" % ("T-h", "rows", " ".join("%9s" % l[:9] for l in labs), "closed_perp rows / frames found"))
for h in S.PROTOCOL["horizons_h"]:
    c = Counter(); closed = 0; found = 0; n_ev = 0
    for e, info in evs.items():
        if info["series"] not in S.FAM:
            continue
        n_ev += 1
        st, fi, tgt = S.pick_frame(D, pc, h)
        if st != "ok":
            continue
        found += 1
        for r in S.build_rows(D, pc, h, fi, e):
            lab = S.classify(r); c[lab] += 1; closed += "closed_perp" in r["flags"]
    print("T-%-4d %6d %s   %d / %d of %d events" % (h, sum(c.values()), " ".join("%9d" % c[l] for l in labs), closed, found, n_ev))
print("\nHeadline rows by series at the four rehearsal horizons (all four pooled) and distinct underlyings:")
hs = Counter(); und = set()
for h in S.PROTOCOL["horizons_h"]:
    for e, info in evs.items():
        if info["series"] not in S.FAM:
            continue
        st, fi, tgt = S.pick_frame(D, pc, h)
        if st != "ok":
            continue
        for r in S.build_rows(D, pc, h, fi, e):
            if S.classify(r) == "headline":
                hs[info["series"]] += 1; und.add(r["und"])
print(dict(sorted(hs.items())), "underlyings", sorted(und))
