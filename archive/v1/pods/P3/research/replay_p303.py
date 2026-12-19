"""Replay P3-03 (p3_monotone_arb, "Threshold monotone arb") on the engine's compact snapshots (read-only).

LESSONS.md rule (taker arbs): before keeping a taker arb seat, compute its fee wall and run its own logic over
data/snaps. This calls the bot's OWN ladders() and scan() (EVOLVE-BLOCK code, PARAMS as seated) on every ok
snapshot with a stub ctx, then applies on_tick's sizing/fee test (q = min(qty, 0.5*touch sizes), exact taker fees
via engine.fees at that q; the per-market risk cap is ignored, so this is an UPPER bound on what it would trade).
Snaps carry no nas/nbs: NO-ask size is taken as the YES-bid size and NO-bid size as the YES-ask size (same resting
orders). Snapshot spacing ~30 min vs the bot's fast clock, so this samples ~1 in 6 of its live frames.

Prints, per snapshot: subjects scanned, crosses with gross > 0, and the best net per set; then the distribution
of gross over all subject-frames (how close the ladders come to the wall).
Usage: python3 pods/P3/research/replay_p303.py
"""
import collections, glob, gzip, json, math, sys

sys.path.insert(0, ".")
from types import SimpleNamespace as NS
from engine.fees import fee as kfee
from engine.model import Market
from fund.subjects import subject_key
from strategies.p3_ranges.p3_monotone_arb import ThresholdMonotoneArb

bot = ThresholdMonotoneArb.__new__(ThresholdMonotoneArb)
bot.p = NS(**ThresholdMonotoneArb.PARAMS)
P = bot.p


class Ctx:
    def __init__(self, ts, ms):
        self.now, self.markets = ts, ms

    def subject(self, m):
        return subject_key(m)


frames = 0
subj_frames = 0
gross_all = []
crosses = []
for f in sorted(glob.glob("data/snaps/*/*.json.gz")):
    s = json.load(gzip.open(f))
    if not s.get("ok"):
        continue
    ms = []
    for d in s["markets"]:
        if d.get("series") not in P.series:
            continue
        m = Market(d)
        if m.get("nas") is None:
            m["nas"] = m.get("ybs") or 0.0
        if m.get("nbs") is None:
            m["nbs"] = m.get("yas") or 0.0
        ms.append(m)
    frames += 1
    ctx = Ctx(s["ts"], ms)
    groups = bot.ladders(ctx)
    for key in sorted(groups):
        rows = groups[key]
        if len(rows) < 2:
            continue
        subj_frames += 1
        # closest approach: max over strict of yb(strict) - min ya(looser), same eligibility as scan()
        best_gap, cheapest, i = None, None, 0
        for j in range(len(rows)):
            kj, _, mj = rows[j]
            while i < j and rows[i][0] < kj - 1e-9:
                mi = rows[i][2]
                if mi.get("ya") is not None and P.px_lo <= mi.get("ya") <= P.px_hi and (mi.get("yas") or 0) >= 2:
                    if cheapest is None or mi.get("ya") < cheapest.ya:
                        cheapest = mi
                i += 1
            if cheapest is None or mj.get("yb") is None or mj.get("na") is None or not (P.px_lo <= mj.get("na") <= P.px_hi):
                continue
            if (mj.get("nas") or 0) < 2:
                continue
            g = mj.get("yb") - cheapest.ya
            best_gap = g if best_gap is None else max(best_gap, g)
        if best_gap is not None:
            gross_all.append(round(best_gap, 4))
        best = bot.scan(ctx, rows)
        if best is None:
            continue
        gross, loose, strict = best
        a, nb = loose.ya, strict.na
        q = min(P.qty, math.floor(0.5 * (loose.yas or 0)), math.floor(0.5 * (strict.nas or 0)))
        net = None
        if q >= 1:
            net = (q * gross - kfee({}, loose, a, q, False) - kfee({}, strict, nb, q, False)) / q
        crosses.append((f[-23:-8], key[0], loose.id, a, strict.id, strict.yb, q, round(gross, 4), net))

print(f"frames {frames}  subject-frames with >=2 strikes {subj_frames}")
print(f"crosses with gross > 0 (bid(strict) > ask(loose)): {len(crosses)}")
for c in crosses:
    print("  %s %s  loose %s ya %.2f | strict %s yb %.2f  q %s gross %.3f net/set %s" % (
        c[0], c[1], c[2][2:], c[3], c[4][2:], c[5], c[6], c[7], "n/a" if c[8] is None else "%.4f" % c[8]))
passing = [c for c in crosses if c[8] is not None and c[8] >= P.min_net]
print(f"PASS (net >= min_net {P.min_net}): {len(passing)}")
h = collections.Counter()
for g in gross_all:
    b = "<= -0.05" if g <= -0.05 else ("-0.04..-0.02" if g <= -0.02 else ("-0.01" if g < 0 else ("0" if g == 0 else "> 0")))
    h[b] += 1
print("closest approach per subject-frame, max over pairs of yb(strict) - min ya(looser):")
for b in ("<= -0.05", "-0.04..-0.02", "-0.01", "0", "> 0"):
    print(f"  {b:>14}: {h[b]}")
