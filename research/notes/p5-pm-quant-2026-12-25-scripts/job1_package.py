"""Job 1: YES(KXWHENWTIHIT-90 <deadline>) + NO(KXWTIDIRY-26DEC31H1430-T90) package, every frame, taker, displayed depth.
Worst-case payoff floor: 1.00 per package IF the two settle on matching paths (touch is recorded whenever the terminal is above 90),
0.00 if they can disagree. Net = floor*k - sum(cost + fee) for the best k <= min(depth). All fees ceil-to-cent per leg."""
import sys, csv, json, collections
sys.path.insert(0, __file__.rsplit("/", 1)[0])
import common as c
fr = c.frames()
DIRY = "K:KXWTIDIRY-26DEC31H1430-T90"
rows = []
nframes = len(fr)
cnt = collections.Counter()
for fi, d in enumerate(fr):
    mk = {m["id"]: m for m in d["markets"]}
    dm = mk.get(DIRY)
    for dl in ("01JAN270000", "01FEB270000", "01MAR270000", "01APR270000"):
        wid = "K:KXWHENWTIHIT-90-14DEC261700-" + dl
        wm = mk.get(wid)
        if wm is None or dm is None:
            cnt[(dl, "missing")] += 1; continue
        cnt[(dl, "both_present")] += 1
        two = all(x.get(k) is not None for x in (wm, dm) for k in ("yb", "ya"))
        r = dict(fi=fi, ts=int(d["ts"]), t=c.iso(d["ts"]), dl=dl, ya_w=wm.get("ya"), yb_w=wm.get("yb"), yas_w=wm.get("yas"),
                 ya_d=dm.get("ya"), yb_d=dm.get("yb"), ybs_d=dm.get("ybs"), two_sided=two, gross_cost=None, depth=0,
                 best_k=0, net_total=None, net_per=None, net1=None)
        if wm.get("ya") is not None and dm.get("yb") is not None:
            ya, na = wm["ya"], round(1 - dm["yb"], 4)
            r["gross_cost"] = round(ya + na, 4)
            depth = int(min(wm.get("yas") or 0, dm.get("ybs") or 0))
            r["depth"] = depth
            # 1 lot
            r["net1"] = round(1 - ya - na - c.fee_lot(ya, 1) - c.fee_lot(na, 1), 4)
            best = (0, None)
            for k in range(1, depth + 1):
                n = k * (1 - ya - na) - c.fee_lot(ya, k) - c.fee_lot(na, k)
                if best[1] is None or n > best[1]:
                    best = (k, n)
            if depth > 0:
                r["best_k"], r["net_total"] = best[0], round(best[1], 4)
                r["net_per"] = round(best[1] / best[0], 4)
        rows.append(r)
with open("job1_package_rows.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)

print("frames", nframes, "first", c.iso(fr[0]["ts"]), "last", c.iso(fr[-1]["ts"]))
for dl in ("01JAN270000", "01FEB270000", "01MAR270000", "01APR270000"):
    R = [r for r in rows if r["dl"] == dl]
    both = len(R)
    two = [r for r in R if r["two_sided"]]
    need = [r for r in R if r["gross_cost"] is not None]
    gross_lt1 = [r for r in need if r["gross_cost"] < 1]
    netpos1 = [r for r in need if r["net1"] is not None and r["net1"] > 0]
    netpos = [r for r in need if r["net_total"] is not None and r["net_total"] > 0]
    print(f"\n== WHEN {dl} vs DIRY T90: frames with both markets recorded {both}; both books two-sided (yb & ya on both) {len(two)}; frames with the two needed sides (WHEN ask, DIRY bid) {len(need)}")
    if need:
        gc = sorted(r["gross_cost"] for r in need)
        print("   gross cost ya_w+na_d: min %.2f median %.2f max %.2f" % (gc[0], gc[len(gc)//2], gc[-1]))
    print("   gross cost < 1.00 (all frames with needed sides): %d ; of those two-sided: %d" % (len(gross_lt1), sum(r["two_sided"] for r in gross_lt1)))
    print("   two-sided frames with net>0 at 1 lot (floor 1): %d ; at best size <= depth: %d" % (sum(1 for r in two if r["net1"] is not None and r["net1"] > 0), sum(1 for r in two if r["net_total"] is not None and r["net_total"] > 0)))
    print("   ANY frame (needed sides only) net>0 at 1 lot: %d ; at best size: %d ; floor-0 (sources may differ) positive: 0 by construction" % (len(netpos1), len(netpos)))
    if netpos:
        print("   frames, lots, net$ (best size) for each positive frame:")
        for r in netpos:
            print("     %s ya_w %.2f yb_d %.2f (na %.2f) gross %.2f depth %d best_k %d net$ %.2f (%.1fc/pkg) two_sided=%s" % (r["t"], r["ya_w"], r["yb_d"], 1 - r["yb_d"], r["gross_cost"], r["depth"], r["best_k"], r["net_total"], 100 * r["net_per"], r["two_sided"]))
        print("   lots clearing (sum best_k over positive frames, overlapping resting liquidity, not additive): %d ; max single-frame lots %d ; max $ %.2f" % (sum(r["best_k"] for r in netpos), max(r["best_k"] for r in netpos), max(r["net_total"] for r in netpos)))
    # closest approach
    if need:
        b = max(need, key=lambda r: (r["net_per"] if r["net_per"] is not None else -9))
        print("   best net/pkg frame: %s ya_w %s yb_d %s gross %.2f net1 %s best_k %s net_total %s" % (b["t"], b["ya_w"], b["yb_d"], b["gross_cost"], b["net1"], b["best_k"], b["net_total"]))
