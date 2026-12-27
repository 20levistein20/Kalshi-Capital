#!/usr/bin/env python3
"""spreadmr-r-20261227 FORWARD scorer (pre-registered in SPREADMR-260).  Read-only; recorded frames only
(panel.frames(fine=True): engine frames from 2026-12-19 and the two-minute near-close frames from 2026-12-26).

Run from the repo root:  python3 -I research/notes/spreadmr-r-20261227-forward.py

Unit: one daily close of KXNATGASD, KXBRENTD, KXGOLDD, KXSILVERD, KXCOPPERD.  Frame: the newest recorded frame 55-65 minutes
before the close.  Wing A: buy NO on rungs with YES mid 10-25c at 1 - yes_bid (needs >= MIN_SIZE contracts displayed on the
YES bid); wing B: buy YES on rungs with YES mid 75-90c at the YES ask (needs >= MIN_SIZE on the ask); spread <= 5c;
taker fee ceil(0.07*C*P*(1-P)) on 100 lots; held to settlement; rungs of one event = one bet (their mean), events of one
close day = one day (their mean).  Close days start counting 2026-12-27 (the history ends 2026-12-19, recorded
frames 12-19..12-24 are shown apart as the first, already-seen days).
Verdicts (pre-declared): see SPREADMR-260 'Kill condition'.
"""
import importlib, math, statistics, collections, sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
L = importlib.import_module("spreadmr-r-20261227-lib")

MIN_SIZE = 20
START = "2026-12-27"
SER = ["KXNATGASD", "KXBRENTD", "KXGOLDD", "KXSILVERD", "KXCOPPERD"]
res = L.binary(L.panel.outcomes(L.DATA))
got = L.capture(L.panel.frames(L.DATA, fine=True), SER, {"w": (55 / 60, 65 / 60)}, res)
pr = L.panel.prints(L.DATA)


def net(r, side):
    k, yb, ya, pay, mult = r[:5]
    px, win = (1 - yb, 1 - pay) if side == "no" else (ya, pay)
    return (win - px - L.fee_c(px, mult)) * 100.0


ev, pit = [], []
for (s, e, w), rec in sorted(got.items(), key=lambda kv: kv[1]["close"]):
    day = L.day_of(rec["close"])
    nets = []
    for r in rec["rows"]:
        if (r[2] - r[1]) * 100 > 5 + 1e-9:
            continue
        mid = (r[1] + r[2]) * 50
        if 10 <= mid < 25 and r[5] >= MIN_SIZE:
            nets.append(net(r, "no"))
        elif 75 <= mid < 90 and r[6] >= MIN_SIZE:
            nets.append(net(r, "yes"))
    if nets:
        ev.append((day, s, statistics.fmean(nets), len(nets)))
    f = L.fit(rec["rows"])
    p = pr.get(e)
    if f and p:
        S, _ = L.surv(f, p["v"])
        q = [L.quantile(f, x) for x in (.25, .5, .75)]
        if None not in q and q[2] > q[0]:
            pit.append((day, (1.0 - S - 0.5) ** 2, (p["v"] - q[1]) / ((q[2] - q[0]) / 1.349)))


def pool(rows):
    d = collections.defaultdict(list)
    for r in rows:
        d[r[0]].append(r[2])
    vals = [statistics.fmean(v) for _, v in sorted(d.items())]
    n = len(vals)
    t = None
    if n >= 3 and statistics.stdev(vals) > 0:
        t = statistics.fmean(vals) / (statistics.stdev(vals) / math.sqrt(n))
    return n, (statistics.fmean(vals) if n else None), t, sum(v < 0 for v in vals)


print("already-seen recorded days (before the forward start):")
n, m, t, lost = pool([r for r in ev if r[0] < START])
print(f"   {n} close days, {len(ev) and sum(1 for r in ev if r[0] < START)} events, mean {m if m is None else round(m, 2)}c, t {t if t is None else round(t, 2)}, losing days {lost}")
fw = [r for r in ev if r[0] >= START]
n, m, t, lost = pool(fw)
print(f"forward (close days from {START}): {n} close days of the 30 needed, {len(fw)} events, "
      f"mean {'n/a' if m is None else f'{m:+.2f}c'}, t {'n/a' if t is None else f'{t:.2f}'}, losing days {lost}")
fp = [x for x in pit if x[0] >= START]
vv = statistics.fmean([x[1] for x in fp]) if fp else None
print(f"forward PIT: {len(fp)} events with a usable fit, v = mean((u-.5)^2) {'n/a' if vv is None else f'{vv:.4f}'} (calibrated 0.0833, history 0.0515); "
      f"sd z {'n/a' if len(fp) < 2 else f'{statistics.pstdev([x[2] for x in fp]):.2f}'} (history 0.71)")
if n < 30:
    print(f"NOT YET: {n} of 30 close days" + ("" if len(fp) >= 60 else f"; PIT test needs 60 events, has {len(fp)}"))
else:
    k1_kill = (m <= 2.0) or (t is not None and t < 1.5)
    print("K1 " + ("FIRED (kill)" if k1_kill else "not fired") + f": mean {m:+.2f}c vs +2.0c, t {t:.2f} vs 1.5")
    if len(fp) >= 60:
        print("K2 " + ("FIRED (kill)" if vv >= 0.070 else "not fired") + f": v {vv:.4f} vs 0.070")
    print("CONFIRM only if K1 and K2 not fired AND mean >= +4.0c AND t >= 2.0 (then a seat request, not before)")
