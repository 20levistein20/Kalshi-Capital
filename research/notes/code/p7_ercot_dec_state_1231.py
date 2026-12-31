"""P7 ERCOT December 2026 state at the 12-31 PM shift. Read-only; stdlib + engine.powerspp. Run: python3 -I research/notes/code/p7_ercot_dec_state_1231.py
For each hub and strike K: the mean the still-missing intervals must average for the month to finish ABOVE K
(need = (K*2976 - sum)/missing), beside the mean of the SAME interval labels on the previous 7 filed days (descriptive, NOT a forecast
and not part of the frozen rule), and the share of those 7 daily slices whose mean exceeds the need."""
import json, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
d = json.load(open(ROOT / "data/meta/power_spp.json"))
cols = d["cols"]; days = d["days"]
N = 2976
def labels():
    out = []
    for h in range(0, 24):
        for q in (15, 30, 45, 60):
            out.append("%02d%02d" % (h + (1 if q == 60 else 0), 0 if q == 60 else q))
    out[-1] = "2400"
    return out
ALL = labels()
STR = {"HB_HOUSTON": (10, 15, 20, 25, 30, 35, 40, 100), "HB_NORTH": (15, 20, 25, 30, 35), "HB_WEST": (15, 20, 25, 30, 40)}
dec = {k: v for k, v in days.items() if k.startswith("2026-12")}
print("days filed:", len(dec), "last day", max(dec), "rows", {k: len(v) for k, v in sorted(dec.items())[-3:]})
for hub, ks in STR.items():
    i = cols.index(hub)
    s = 0.0; n = 0; have = set()
    for day, rows in dec.items():
        for lab, vals in rows.items():
            s += vals[i]; n += 1; have.add((day, lab))
    miss = [(day, lab) for day in sorted(dec) + ["2026-12-31"] for lab in ALL if (day, lab) not in have]
    miss = sorted(set(miss))
    m = len(miss)
    prev = [d_ for d_ in sorted(dec) if d_ < "2026-12-31"][-7:]
    print(f"\n{hub}: n {n} of {N} (missing {N-n}; label slots missing {m}), sum {s:.2f}, MTD {s/n:.4f}")
    # slice of previous 7 days on the missing labels (only labels that exist on those days)
    slice_means = []
    for pd in prev:
        v = [dec[pd][lab][i] for _, lab in miss if lab in dec[pd]]
        if v: slice_means.append(sum(v) / len(v))
    base = sum(slice_means) / len(slice_means) if slice_means else float("nan")
    print(f"  same-label mean of previous {len(slice_means)} filed days: {base:.2f} (daily slices {[round(x,1) for x in slice_means]})")
    for K in ks:
        need = (K * N - s) / (N - n)
        beat = sum(1 for x in slice_means if x > need)
        verdict = "YES locked-ish (need < -50)" if need < -50 else ("NO locked-ish (need > 300)" if need > 300 else "open")
        print(f"  T{K:<4} need rest-mean > {need:8.2f}  slices above need {beat}/{len(slice_means)}  {verdict}")
