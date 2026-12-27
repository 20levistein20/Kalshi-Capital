#!/usr/bin/env python3
"""P7 INVENTORY-717 first live test: KXERCOTHOUM-01DEC26 (ERCOT Houston Hub, all-hours RT average, December 2026).
Reads data/meta/power_spp.json (engine/powerspp.py recorder) and data/snaps (latest recorded quotes); writes nothing to data/.
Rules (rules.json / P8 note 12-24): simple average of all 15-minute RT SPPs of Dec 1..31 (2,976 intervals, CPT), negatives count,
equality -> No. We hold Dec 3.. so far; the rest is UNKNOWN, so for each rung we print the mean the MISSING intervals must
average to flip it. Run: python3 -I research/notes/code/p7_ercot_dec_mtd_freeze.py [--col HB_HOUSTON]
"""
import glob, gzip, json, math, statistics, sys, time

COL = sys.argv[sys.argv.index("--col") + 1] if "--col" in sys.argv else "HB_HOUSTON"
doc = json.load(open("data/meta/power_spp.json"))
i = doc["cols"].index(COL)
N_TOTAL = 31 * 96
days = {d: [r[i] for r in rows.values() if r[i] is not None] for d, rows in doc["days"].items() if d.startswith("2026-12-")}
n = sum(len(v) for v in days.values()); s = sum(sum(v) for v in days.values())
miss = N_TOTAL - n
print(f"{COL}: {len(days)} Dec days filed {min(days)}..{max(days)}, intervals {n}/{N_TOTAL} (missing {miss} = {miss/N_TOTAL:.1%}), sum {s:.1f}, MTD mean {s/n:.3f}")
full = {d: statistics.fmean(v) for d, v in sorted(days.items()) if len(v) >= 92}
print("complete-day means:", " ".join(f"{d[8:]}:{m:.1f}" for d, m in full.items()))
fm = list(full.values())
print(f"daily mean: mean {statistics.fmean(fm):.2f} sd {statistics.pstdev(fm):.2f} min {min(fm):.2f} max {max(fm):.2f}")
allv = [x for v in days.values() for x in v]
print(f"15-min prices: min {min(allv):.2f} max {max(allv):.2f} p99 {sorted(allv)[int(.99*len(allv))]:.2f}")
# rolling 5-day (480 interval) mean over the filed days, to size what 'the next ~4.8 days' has looked like
seq = [x for d in sorted(days) for x in days[d]]
w = 458
roll = [sum(seq[k:k+w]) / w for k in range(0, len(seq) - w + 1, 24)]
print(f"rolling {w}-interval (4.8 d) means in the filed December: min {min(roll):.2f} max {max(roll):.2f} (n={len(roll)} overlapping windows)")
print("\nRung table: the mean $/MWh the MISSING intervals must average for the month to end ABOVE the strike (YES):")
for K in (20, 30, 35, 40, 50, 65, 100):
    need = (K * N_TOTAL - s) / miss
    print(f"  T{K:<4} needs missing-mean > {need:8.2f}  (observed-day max-window {max(roll):.1f}; ratio need/max {need/max(roll):.2f})")
# latest recorded quotes
f = sorted(glob.glob("data/snaps/*/*.json.gz"))[-1]
print("\nlatest frame", f)
for m in json.load(gzip.open(f))["markets"]:
    if m.get("series") == "KXERCOTHOUM":
        print(" ", m["id"], "yes", m.get("yb"), m.get("ya"), "no", m.get("nb"), m.get("na"), "sizes", m.get("ybs"), m.get("yas"), "vol24", m.get("vol24"), "oi", m.get("oi"))
