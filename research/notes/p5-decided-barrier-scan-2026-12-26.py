#!/usr/bin/env python3
"""P5 quant, 2026-12-26: DECIDED-BARRIER SCAN. Read-only; paper only; no network; touches nothing under data/.

Question. For running-max/min and HIGHM/LOWM rungs whose barrier the perp's OWN record (hourly candles + 2-minute
tape since the window start, parsed from the rule text) has already crossed, what does the venue's book say?
If the venue's settlement source tracked the perp, a decided YES rung should bid ~0.99. The gap between that and the
recorded quote is the feed/source basis per underlying, which bounds what any perp-driven touch model can claim.
This is the same row builder the pre-registered scorer uses (score_extrema.build_rows), imported unchanged.

Method. Every recorded frame (data/snaps via engine.panel), every path-series event in it, the rows the scorer would
classify 'touched' (seed ok, extremum crossed, perp record only). Per row: margin = signed distance of the perp extremum
through the barrier as a fraction of the barrier (positive = crossed), yb/ya of the rung's own frame row, hours to close.
Rows are grouped per rung; the unit of evidence is the EVENT (nested rungs of one event share a path).
Rerun: python3 research/notes/p5-decided-barrier-scan-2026-12-26.py   (about 20 s, deterministic)
"""
import collections
import importlib.util
import json
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))
spec = importlib.util.spec_from_file_location(
    "score_extrema", ROOT / "research/notes/p5-prereg-score-2026-12-31/score_extrema.py")
S = importlib.util.module_from_spec(spec)
spec.loader.exec_module(S)

asof = time.time()
D = S.Data(ROOT, asof)
evs = S.events_in_frames(D)
print("frames", len(D.frames), S.iso(D.fts[0]), "..", S.iso(D.fts[-1]), "events", len(evs))

rows = []
for fi, f in enumerate(D.frames):
    present = collections.OrderedDict()
    for m in f["rows"]:
        present.setdefault(m["event"], None)
    for ev in present:
        info = evs[ev]
        for r in S.build_rows(D, info["close"], 0, fi, ev):
            if r.get("touched") and not r.get("unseeded") and r.get("ext") is not None and r.get("B"):
                B, ext = r["B"], r["ext"]
                r["margin"] = (ext - B) / B if r["kind"] == "hi" else (B - ext) / B
                r["hrs_to_close"] = (r["close"] - r["t"]) / 3600.0
                rows.append(r)
print("touched row-frames", len(rows))

# per rung: first touched frame, latest frame, quotes
per = collections.defaultdict(list)
for r in rows:
    per[r["id"]].append(r)

out = []
for rid, lst in per.items():
    lst.sort(key=lambda r: r["t"])
    last = lst[-1]
    out.append({
        "id": rid, "series": last["series"], "und": last["und"], "event": last["event"], "kind": last["kind"],
        "B": last["B"], "ext": last["ext"], "margin_pct": 100 * last["margin"], "n_frames": len(lst),
        "first_t": S.iso(lst[0]["t"]), "last_t": S.iso(last["t"]), "yb": last["yb"], "ya": last["ya"],
        "ref_age_s": last.get("ref_age_s"), "flags": last["flags"],
        "yb_min": min((x["yb"] for x in lst if x["yb"] is not None), default=None),
        "yb_max": max((x["yb"] for x in lst if x["yb"] is not None), default=None),
    })

print("\n== latest frame per touched rung (margin = how far the perp record is through the barrier) ==")
print("%-34s %-6s %9s %9s %7s %7s %7s %s" % ("rung", "und", "barrier", "perp ext", "margin%", "yes_bid", "yes_ask", "flags"))
for o in sorted(out, key=lambda o: (o["und"], o["id"])):
    print("%-34s %-6s %9.4g %9.4g %7.2f %7s %7s %s" % (o["id"][2:], o["und"], o["B"], o["ext"], o["margin_pct"],
          o["yb"], o["ya"], ",".join(o["flags"])))

# event-level summary per underlying: deepest-margin two-sided rung per event
print("\n== per event: the touched rung with the largest margin (the most decided) ==")
byev = collections.defaultdict(list)
for o in out:
    byev[o["event"]].append(o)
summ = []
for ev, lst in sorted(byev.items()):
    best = max(lst, key=lambda o: o["margin_pct"])
    two = [o for o in lst if o["yb"] is not None]
    deep = max(two, key=lambda o: o["margin_pct"]) if two else None
    print("%-30s und %-6s touched rungs %2d  max margin %6.2f%% (bid %s ask %s)  deepest quoted: %s" % (
        ev[2:], best["und"], len(lst), best["margin_pct"], best["yb"], best["ya"],
        ("%s margin %.2f%% bid %s ask %s" % (deep["id"][2:], deep["margin_pct"], deep["yb"], deep["ya"])) if deep else "none quoted"))
    summ.append({"event": ev, "und": best["und"], "n": len(lst), "best": best, "deep": deep})

# the decisive table: margin buckets x quoted yes bid
print("\n== margin bucket x YES bid of the rung in its latest touched frame (quoted rungs only) ==")
buckets = [(0, 0.25), (0.25, 1), (1, 3), (3, 10), (10, 1e9)]
tab = collections.defaultdict(lambda: collections.defaultdict(list))
for o in out:
    if o["yb"] is None:
        continue
    for lo, hi in buckets:
        if lo <= o["margin_pct"] < hi:
            tab[o["und"]][(lo, hi)].append(o)
for und in sorted(tab):
    for b in buckets:
        l = tab[und].get(b, [])
        if not l:
            continue
        bids = sorted(x["yb"] for x in l)
        print("%-7s margin %-9s rungs %2d events %2d  yes_bid min %.2f median %.2f max %.2f   n_bid>=0.95: %d" % (
            und, "%g-%g%%" % b, len(l), len({x["event"] for x in l}), bids[0], bids[len(bids) // 2], bids[-1],
            sum(1 for v in bids if v >= 0.95)))


# the informative test: a SELLER of YES below 0.95 on a rung the perp record calls decided (margin >= 0.5%).
# A bid says little here (a stale resting bid with no ask is normal on a decided rung); an ask below 0.95 is
# someone declining to sell a sure YES, i.e. the venue source has NOT crossed.
print("\n== disagreement: perp record through the barrier by >= 0.5% but a YES ASK below 0.95 was on the book ==")
dis = collections.defaultdict(list)
for r in rows:
    if r["margin"] >= 0.005 and r["ya"] is not None and r["ya"] < 0.95:
        dis[(r["und"], r["id"])].append(r)
dev = collections.defaultdict(set)
for (und, rid), lst in sorted(dis.items()):
    lst.sort(key=lambda r: r["t"])
    a = [x["ya"] for x in lst]
    print("%-7s %-34s frames %3d  first %s last %s  margin %.2f%%..%.2f%%  ask min %.2f max %.2f" % (
        und, rid[2:], len(lst), S.iso(lst[0]["t"]), S.iso(lst[-1]["t"]), 100 * min(x["margin"] for x in lst),
        100 * max(x["margin"] for x in lst), min(a), max(a)))
    dev[und].add(lst[0]["event"])
print("underlyings with a disagreement:", {k: len(v) for k, v in dev.items()} or "none")
tot = collections.Counter()
agree = collections.Counter()
for r in rows:
    if r["margin"] >= 0.005 and r["ya"] is not None:
        tot[r["und"]] += 1
        if r["ya"] >= 0.95:
            agree[r["und"]] += 1
print("frames with a YES ask on a margin>=0.5% touched rung, by underlying (ask>=0.95 / all):",
      {k: "%d/%d" % (agree[k], tot[k]) for k in sorted(tot)})

json.dump({"asof": asof, "rungs": out}, open(HERE / "p5-decided-barrier-scan-2026-12-26.json", "w"), indent=1, default=str)
print("\nwrote p5-decided-barrier-scan-2026-12-26.json")
