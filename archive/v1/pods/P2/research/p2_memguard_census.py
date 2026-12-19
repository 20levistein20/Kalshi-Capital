#!/usr/bin/env python3
"""P2 memory-delta guard census (LESSONS 12-11 P6-04 rule, P2 shape). Read-only over data/snaps.

The P2 jump/move guards (P2-04 per-rung jump, P2-05 ladder_move, P2-06 cancel_move) compare this tick's mids
with LAST tick's stored mids, and the store is only written for books the bot could evaluate. So on the first
tick a book is seen again after an unevaluable tick the guard is unarmed. This counts, per snap, the in-scope
P2-05 ladders and P2-04 events whose state the bot could NOT store (the reasons below), and for books that
come back, the move vs the last state it DID store (what a carry-forward guard would have compared).
Snaps are 30 min apart (live ticks ~2 min), so this is a lower bound on unarmed ticks, not a replay.

    python3 pods/P2/research/p2_memguard_census.py
"""
import glob, gzip, json, os, sys
from collections import Counter
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
WX = {"KXHIGHAUS", "KXHIGHDEN", "KXHIGHLAX"}          # P2-05 roster scope
TSA = {"KXTSAD", "KXTSAW"}

def snaps():
    for f in sorted(glob.glob(os.path.join(ROOT, "data", "snaps", "*", "*.json.gz"))):
        with gzip.open(f, "rt") as fh:
            d = json.load(fh)
        if d.get("ok", True):
            yield d

def mid(m):
    return ((m.get("yb") or 0.0) + (m.get("ya") if m.get("ya") is not None else 1.0)) / 2.0

c = Counter(); last = {}; seen_gap = {}; moves = []
n = 0
for s in snaps():
    n += 1
    by = {}
    for m in s.get("markets") or []:
        ser = m.get("series") or str(m.get("event") or "").split(":")[-1].split("-")[0]
        if ser in WX or ser in TSA:
            by.setdefault((ser in WX and "wx" or "tsa", m.get("event")), []).append(m)
    for (kind, ev), ms in sorted(by.items(), key=lambda x: str(x[0])):
        c[kind + " books"] += 1
        if kind == "wx":
            bad = len(ms) < 6 or any(m.get("yb") is None and m.get("ya") is None for m in ms)
            why = "lt6" if len(ms) < 6 else ("empty_bucket" if bad else None)
        else:
            two = [m for m in ms if m.get("yb") is not None and m.get("ya") is not None]
            why = None if two else "no_two_sided_rung"
            # rungs missing from the store (one-sided this snap) are unarmed next time they come back
            c["tsa onesided rungs"] += len(ms) - len(two)
        cur = {m["id"]: round(mid(m), 4) for m in ms}
        if why:
            c[kind + " unstored:" + why] += 1
            seen_gap[ev] = True
            continue
        if ev in last:
            prev = last[ev]
            if seen_gap.get(ev):
                common = [k for k in cur if k in prev]
                mv = (sum(abs(cur[k] - prev[k]) for k in common) if kind == "wx"
                      else max([abs(cur[k] - prev[k]) for k in common] or [0]))
                moves.append((kind, ev, round(mv, 3), s["ts"]))
                c[kind + " returns after gap"] += 1
            elif kind == "wx" and len(prev) != len(cur):
                c["wx shape change (len differs)"] += 1
        else:
            c[kind + " first sight"] += 1
        last[ev] = cur
        seen_gap[ev] = False

print(f"snaps {n}")
for k in sorted(c):
    print(f"  {k}: {c[k]}")
big = [x for x in moves if (x[0] == "wx" and x[2] >= 0.08) or (x[0] == "tsa" and x[2] >= 0.04)]
print(f"returns after an unstored snap: {len(moves)}; of which the move vs last stored state >= the bot's pull threshold: {len(big)}")
for x in big[:15]:
    print("  ", x)

# P2-04 per-rung: a rung one-sided in snap t is missing from the store; when it returns two-sided, the live bot
# skips its jump check. Count returns that land in the quoting band (27-73c) and their move vs last two-sided mid.
lastr, gap, ret = {}, {}, []
for s in snaps():
    for m in s.get("markets") or []:
        ser = m.get("series") or str(m.get("event") or "").split(":")[-1].split("-")[0]
        if ser not in TSA:
            continue
        i = m["id"]
        if m.get("yb") is None or m.get("ya") is None:
            if i in lastr:
                gap[i] = True
            continue
        x = (m["yb"] + m["ya"]) / 2.0
        if gap.get(i) and 0.27 <= x <= 0.73:
            ret.append((i, round(abs(x - lastr[i]), 3), s["ts"]))
        lastr[i], gap[i] = x, False
print(f"P2-04 rungs returning two-sided INTO the 27-73c band after a one-sided snap: {len(ret)}; "
      f"move >= 4c vs last two-sided mid: {sum(1 for r in ret if r[1] >= 0.04)}")
for r in sorted(ret, key=lambda r: -r[1])[:10]:
    print("  ", r)
