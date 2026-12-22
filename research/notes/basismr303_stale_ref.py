"""BASISMR-303 measurement 4: stale-reference episodes (ref unchanged >= 20 min on the 2-min tape while the book is open and tight) and what happens when ref resumes.
Question: when the index is frozen (underlying on its daily break; Kalshi: 'No replacement during the underlying's daily break or weekend') and the perp mid has drifted away,
does the MID come back to the old ref, or does REF jump to the mid?  python3 -I; same valid-row rule as basismr303_gap_tape.py."""
import json, gzip, datetime as dt
import numpy as np
T = json.load(gzip.open("research/notes/basismr303_tape_merged.json.gz")); B = json.load(open("data/meta/perp_bars.json"))
def iso(t): return dt.datetime.fromtimestamp(t, dt.UTC).strftime("%d %H:%M")
nep = 0
for k in sorted(T):
    rows = np.array(T[k], float); ts, bid, ask, last, ref = rows.T
    mid = (bid + ask) / 2; spr = (ask - bid) / ref * 1e4
    bts = np.array([b[0] for b in B[k]]); bop = np.array([b[4] for b in B[k]])
    idx = np.searchsorted(bts, ts, side="right") - 1
    opn = np.where(idx >= 0, bop[np.clip(idx, 0, None)], 0) == 1
    med = np.median(spr[opn & (spr < 60)]); ok = opn & (spr <= max(4 * med, 15))
    i = 0; out = []
    while i < len(ts) - 1:
        j = i
        while j + 1 < len(ts) and ref[j + 1] == ref[i] and ok[j + 1]: j += 1
        if ok[i] and ts[j] - ts[i] >= 1200:
            k2 = j + 1
            while k2 < len(ts) and ts[k2] < ts[j] + 600: k2 += 1     # 10 min after the last stale row
            if k2 < len(ts) and ok[k2] and ref[j+1] != ref[i]:
                g0 = (mid[j] - ref[j]) / ref[j] * 1e4
                dm = (mid[k2] - mid[j]) / ref[j] * 1e4; dr = (ref[k2] - ref[j]) / ref[j] * 1e4
                out.append((iso(ts[i]), iso(ts[j]), (ts[j]-ts[i])/60, g0, dm, dr))
        i = j + 1
    print(f"\n{k}: stale-ref runs >= 20 min followed by a resume inside the tape: {len(out)}")
    for o in out:
        nep += 1
        print(f"  {o[0]} -> {o[1]} ({o[2]:.0f} min)  gap at end {o[3]:+.1f} bps ; 10 min later d(mid) {o[4]:+.1f}  d(ref) {o[5]:+.1f}  gap closed by ref {100*o[5]/o[3] if abs(o[3])>1 else float('nan'):.0f}%")
print("\nepisodes total", nep)
