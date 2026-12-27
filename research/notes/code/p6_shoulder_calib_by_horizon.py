#!/usr/bin/env python3
"""Calibration of the 10-25c and 75-90c bands of KXGOLDD/KXSILVERD/KXWTI/KXCOPPERD by horizon, from the JSON written by
`python3 scripts/calibration.py --history --out <dir>` (argv[1] = that dir).  u = -cal(10-25) = upper-wing overpricing,
d = +cal(75-90) = lower-wing overpricing (cal = hit - mid, c, event-level means as the scanner defines them).
S = (u+d)/2 symmetric part, A = (u-d)/2 one-sided part.  Read-only.
Run: python3 -I research/notes/code/p6_shoulder_calib_by_horizon.py <dir>"""
import json, sys
d = json.load(open(sys.argv[1] + "/history.json"))
print("calibration.py --history generated_ts", d["meta"]["generated_ts"], "events", d["meta"]["events"], "m", d["meta"]["m"], "t threshold", round(d["meta"]["threshold"], 2))
cells = {(c["series"], c["horizon"], c["price"]): c for c in d["cells"]}
print("| series | horizon | 10-25c: events, mid, hit, hit-mid (t) | 75-90c: events, mid, hit, hit-mid (t) | u | d | S sym | A one-sided |")
print("|---|---|---|---|---|---|---|---|")
for s in ("KXGOLDD", "KXSILVERD", "KXWTI", "KXCOPPERD"):
    for h in ("0-2h", "2-6h", "6-24h", "24-72h", "72h+"):
        a, b = cells.get((s, h, "10-25")), cells.get((s, h, "75-90"))
        if not a or not b:
            continue
        u, dd = -a["cal_ev"], b["cal_ev"]
        print(f"| {s} | {h} | {a['n_events']}, {a['mid']:.1f}, {100*a['hit']:.1f}%, {a['cal_ev']:+.2f}c ({a['cal_t']:.2f}) | {b['n_events']}, {b['mid']:.1f}, {100*b['hit']:.1f}%, {b['cal_ev']:+.2f}c ({b['cal_t']:.2f}) | {u:+.2f} | {dd:+.2f} | {(u+dd)/2:+.2f} | {(u-dd)/2:+.2f} |")
