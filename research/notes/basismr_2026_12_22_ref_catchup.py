"""Candidate for BASISMR-304 (rejected unless it clears): does the perp mid CATCH UP to a ref jump? x = (ref_t/ref_{t-k} - mid_t/mid_{t-k}) in bps over the last k rows
(positive: ref moved up more than mid); y = mid_{t+h}/mid_t - 1 in bps, entry at the touch (cross spread), measured on rows inside the same open stretch.
Tape: 2-min rows [ts,bid,ask,last,ref] merged from the data branch (basismr303_tape_merged.json.gz) + live data/meta/perp_tape.json; valid-row rule as in basismr303_gap_tape.py
(open flag from data/meta/perp_bars.json and spread <= max(4 x median, 15 bps)). Look-ahead: x uses rows <= t, y rows > t. Cost: 12 bps taker per fill + spread, charged both legs.
Usage (repo root): python3 -I research/notes/basismr_2026_12_22_ref_catchup.py"""
import json, gzip
import numpy as np
T = json.load(gzip.open("research/notes/basismr303_tape_merged.json.gz")); live = json.load(open("data/meta/perp_tape.json")); B = json.load(open("data/meta/perp_bars.json"))
print("k=h in rows of ~2 min; n_ev = non-overlapping signals with |x| >= TH; mean_net = mean(sign(x)*y) - (24 + spread) bps; t uses event-level s.e.")
for tk in sorted(T):
    m = {r[0]: r for r in T[tk]}
    for r in live[tk]: m[r[0]] = r
    A = np.array([m[t] for t in sorted(m)], float); ts, bid, ask, last, ref = A.T; mid = (bid + ask) / 2
    bts = np.array([b[0] for b in B[tk]]); bop = np.array([b[4] for b in B[tk]])
    idx = np.searchsorted(bts, ts, side="right") - 1; opn = np.where(idx >= 0, bop[np.clip(idx, 0, None)], 0) == 1
    spr = (ask - bid) / ref * 1e4; med = np.median(spr[opn & (spr < 60)]); ok = opn & (spr <= max(4 * med, 15))
    out = []
    for k in (5, 15):
        h = k; n = len(ts)
        x = np.full(n, np.nan); y = np.full(n, np.nan)
        for i in range(k, n - h):
            if ok[i - k:i + h + 1].all() and ts[i + h] - ts[i - k] <= (2 * k + 2 * h) * 60 * 1.5:
                x[i] = ((ref[i] / ref[i - k]) - (mid[i] / mid[i - k])) * 1e4; y[i] = (mid[i + h] / mid[i] - 1) * 1e4
        v = ~np.isnan(x); xs, ys = x[v], y[v]
        b = np.polyfit(xs, ys, 1)[0] if len(xs) > 10 else float("nan")
        for TH in (15, 30):
            sel = np.where(v & (np.abs(x) >= TH))[0]; keep = []; last_i = -999
            for i in sel:
                if i - last_i >= k + h: keep.append(i); last_i = i
            if keep:
                g = np.sign(x[keep]) * y[keep]; net = g - 24 - spr[keep]
                se = net.std(ddof=1) / np.sqrt(len(net)) if len(net) > 1 else float("nan")
                out.append(f"k=h={k}: slope {b:+.2f} (n {len(xs)}); TH{TH}: n_ev {len(keep)} gross {g.mean():+.1f} net {net.mean():+.1f} (se {se:.1f})")
            else: out.append(f"k=h={k}: slope {b:+.2f} (n {len(xs)}); TH{TH}: n_ev 0")
    print(f"{tk:16s} valid rows {int(ok.sum())}, median spread {med:.1f} bps\n    " + "\n    ".join(out))
