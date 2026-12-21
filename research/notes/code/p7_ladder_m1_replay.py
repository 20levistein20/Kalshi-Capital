"""P7 evolve W52: replay P7-01's 11 live fills with the vol-band worst case chosen correctly.
Reads only the ledger (data/fills, data/meta/perp_bars.json) and the engine's own prob helpers.
Back-solves the vol the bot used from its logged base fair, then recomputes lo/base/hi."""
import json, glob, math, re, sys
sys.path.insert(0, ".")
from engine.sdk import prob_above, YEAR_S

bars = json.load(open("data/meta/perp_bars.json"))["KXCOPPERPERP"]   # [ts, mid, ref, basis, spread]

def closed_hours(t0, t1):
    wk = 7 * 86400.0
    mon0 = (math.floor((t0 / 86400.0 + 3) / 7.0) * 7 - 3) * 86400.0
    tot = 0.0
    while mon0 < t1:
        a, b = mon0 + 4 * 86400 + 22 * 3600, mon0 + 6 * 86400 + 23 * 3600
        tot += max(0.0, min(b, t1) - max(a, t0)); mon0 += wk
    return tot / 3600.0

def close_ts(tick):  # KXCOPPERD-26DEC2117 -> 17:00 EST = 22:00 UTC ; KXCOPPERW-26DEC2413 -> 13:45 EST = 18:45 UTC
    import datetime as dt
    m = re.search(r"-(\d\d)([A-Z]{3})(\d\d)(\d\d)", tick)
    yy, mon, dd, hh = int(m.group(1)), m.group(2), int(m.group(3)), int(m.group(4))
    mo = ["JAN","FEB","MAR","APR","MAY","JUN","JUL","AUG","SEP","OCT","NOV","DEC"].index(mon) + 1
    mins = 45 if "COPPERW" in tick else 0
    return dt.datetime(2000 + yy, mo, dd, hh + 5, mins, tzinfo=dt.timezone.utc).timestamp()

rows = []
for f in sorted(glob.glob("data/fills/*.jsonl")):
    for ln in open(f):
        r = json.loads(ln)
        if r["bot"] != "P7-01" or r["side"] != "buy":
            continue
        k = float(re.search(r"-T([\d.]+):Y", r["inst"]).group(1))
        ct = close_ts(r["inst"])
        b = [x for x in bars if x[0] <= r["ts"]][-1]
        s = b[2] or b[1]
        t_eff = max((ct - r["ts"]) / 3600.0 - closed_hours(r["ts"], ct), 0.05) * 3600.0 / YEAR_S
        # back-solve the vol the bot used from its logged base fair
        lo_v, hi_v = 0.02, 3.0
        itm = s > k
        for _ in range(80):
            v = (lo_v + hi_v) / 2
            p = prob_above(s, k, t_eff, v)
            if (p > r["fair"]) == itm: lo_v = v
            else: hi_v = v
        vol = v
        lo, base, hi = [prob_above(s, k, t_eff, vol * x) for x in (0.85, 1.0, 1.15)]
        cost = r["px"] + r["fee"] / r["qty"]
        pw_old, pw_new = lo, min(lo, base, hi)
        rows.append((r["inst"].split(":")[1], r["qty"], r["px"], r["fair"], vol, s, lo, hi, pw_old - cost, pw_new - cost))

print("rung                         qty   px  base  vol   spot   lo(old YES worst)  hi   old_edge  new_edge  taken_by_m1(>=5c)")
n_old = n_new = 0
for r in rows:
    keep = r[9] >= 0.05
    n_old += 1; n_new += keep
    print(f"{r[0]:28s} {r[1]:4d} {r[2]:.2f} {r[3]:.3f} {r[4]:.3f} {r[5]:.3f}  {r[6]:.3f}  {r[7]:.3f}  {r[8]:+.3f}  {r[9]:+.3f}  {'yes' if keep else 'NO'}")
print(f"fills {n_old}; would still pass min_edge 5c under the corrected worst case: {n_new}")
