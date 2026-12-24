"""(2a) AAA gas history: re-derive 1/4/7-day change distributions, persistence and persistence+drift errors, with autocorrelation and
effective n flagged. Source: the repo CSV (59 days 10-27..12-24; 12-22..24 equal settled.json). Brackets are 0.5-2c wide, so mids carry +-0.25..1c noise."""
import json, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from common import *
import datetime

pr, diff = load_prints()
days = sorted(pr)
assert len(days) == (days[-1] - days[0]).days + 1, "history not contiguous"
mid = {d: sum(pr[d]) / 2 for d in days}
width = {d: pr[d][1] - pr[d][0] for d in days}
print(f"prints {days[0]}..{days[-1]} n={len(days)} contiguous; csv vs settled.json mismatches {diff}")
print("bracket width (c): " + ", ".join(f"{100*w:.1f}c x{sum(1 for d in days if abs(width[d]-w) < 1e-9)}" for w in sorted(set(round(v, 4) for v in width.values()))))
print("(12-19/12-20 rows are AAA page figures with width 0; early Oct-Nov and 12-10..12-18 rows are the wide ones)")
ser = [mid[d] for d in days]
Dt = lambda d0, d1: [d for d in days if d0 <= d <= d1]

def ch(seq, h):
    return [100 * (seq[i + h] - seq[i]) for i in range(len(seq) - h)]

def neff(x, maxlag):
    """n / (1 + 2 sum_{k=1..L} (1-k/(L+1)) rho_k)  (Bartlett-weighted), floored at 1."""
    rho = [acf(x, k) for k in range(1, maxlag + 1)]
    den = 1 + 2 * sum((1 - (k + 1) / (maxlag + 1)) * r for k, r in enumerate(rho))
    return max(1.0, len(x) / max(den, 1e-9)), rho

def block_sd(x, h):
    """sd of the h-day change using only NON-overlapping windows (n = len//h blocks); starts at the end so the newest block is included."""
    seq = x
    pts = seq[len(seq) - 1::-h][::-1]
    c = [100 * (pts[i + 1] - pts[i]) for i in range(len(pts) - 1)]
    return c

out = {}
for label, d0 in (("11-01..12-24 (54 days)", datetime.date(2026, 11, 1)), ("10-27..12-24 (59 days)", days[0]), ("11-15..12-24 (40 days)", datetime.date(2026, 11, 15))):
    sub = [mid[d] for d in Dt(d0, days[-1])]
    print(f"\n=== window {label}: {len(sub)} days ===")
    d1 = ch(sub, 1)
    print(f"1-day changes n={len(d1)} mean {mean(d1):+.2f}c sd {sd(d1):.2f}c; lag-1 acf {acf(d1,1):+.2f}, lag-2 {acf(d1,2):+.2f}; up days >+0.25c: {sum(v > 0.25 for v in d1)}")
    for h in (3, 4, 7):
        c = ch(sub, h)
        ne, rho = neff(c, h)
        nb = block_sd(sub, h)
        nz = sum(v > 0 for v in c)
        print(f"{h}-day changes n={len(c)} overlapping: mean {mean(c):+.2f}c sd(pop) {sd(c):.2f}c sd(ddof1) {sd(c,1):.2f}c  min {min(c):+.1f} max {max(c):+.1f}  positive {nz}; "
              f"acf of the overlapping series lags 1..{h}: {', '.join('%+.2f' % r for r in rho)}; n_eff~{ne:.1f}; "
              f"non-overlap blocks n={len(nb)} mean {mean(nb):+.2f} sd {sd(nb,1):.2f}")
        out[f"{label}|{h}"] = {"n": len(c), "mean": mean(c), "sd": sd(c), "n_eff": ne}
out_main = out

# --- persistence and persistence+drift forecast errors, h = 4 (12-24 print -> 12-28 print) and h = 7
print("\n=== forecast errors: error = realised(d+h) - forecast(d) from print d (c; mid-to-mid, +-0.25c bracket noise); no look-ahead except the in-sample row ===")
start = datetime.date(2026, 11, 1)
res = {}
for h in (4, 7):
    print(f"\n-- h = {h} days --")
    for name, win in (("persistence (zero drift)", None), ("persistence + trailing 3-day drift", 3), ("persistence + trailing 7-day drift", 7), ("persistence + trailing 14-day drift", 14), ("persistence + expanding drift (since 10-27)", 0)):
        errs, fcs = [], []
        for d in days:
            t = d + datetime.timedelta(h)
            if t not in mid or d < start:
                continue
            if win is None:
                dr = 0.0
            elif win == 0:
                past = [mid[x] for x in days if x <= d]
                if len(past) < 8:
                    continue
                dr = (past[-1] - past[0]) / (len(past) - 1)
            else:
                dd = d - datetime.timedelta(win)
                if dd not in mid:
                    continue
                dr = (mid[d] - mid[dd]) / win
            errs.append(100 * (mid[t] - (mid[d] + h * dr)))
        ne, rho = neff(errs, h)
        print(f"{name:44s} n={len(errs):2d} overlapping, bias {mean(errs):+6.2f}c  sd {sd(errs,1):5.2f}c  RMSE {math.sqrt(mean([e*e for e in errs])):5.2f}c  MAE {mean([abs(e) for e in errs]):5.2f}c  lag-1 acf {acf(errs,1):+.2f}  n_eff~{ne:.1f}")
        res[f"{h}|{name}"] = {"n": len(errs), "bias": mean(errs), "sd": sd(errs, 1), "rmse": math.sqrt(mean([e * e for e in errs])), "n_eff": ne}
    # in-sample: full-window mean 1-day change times h (look-ahead by construction)
    full = [mid[d] for d in days if d >= start]
    dr = (full[-1] - full[0]) / (len(full) - 1)
    errs = [100 * (mid[d + datetime.timedelta(h)] - (mid[d] + h * dr)) for d in days if d >= start and d + datetime.timedelta(h) in mid]
    print(f"{'persistence + in-sample 11-01..12-24 mean drift':44s} n={len(errs):2d} overlapping, drift {100*dr:+.3f}c/day (IN-SAMPLE, look-ahead): bias {mean(errs):+6.2f}c sd {sd(errs,1):5.2f}c")
    res[f"{h}|insample"] = {"drift_c_per_day": 100 * dr, "bias": mean(errs), "sd": sd(errs, 1), "n": len(errs)}

# recent trailing drifts as of 12-24
last = days[-1]
print(f"\n=== drifts as of the last print {last} (mid {mid[last]:.4f}) ===")
drifts = {}
for w in (1, 2, 3, 4, 5, 7, 10, 14, 21, 30, 54):
    dd = last - datetime.timedelta(w)
    if dd in mid:
        drifts[w] = (mid[last] - mid[dd]) / w
        print(f"trailing {w:2d}-day: {100*(mid[last]-mid[dd]):+6.2f}c total, {100*drifts[w]:+.3f}c/day -> 4-day-ahead {mid[last] + 4 * drifts[w]:.4f}")
print("last 10 daily prints (mid, change c):", ", ".join(f"{d.strftime('%m-%d')} {mid[d]:.4f} ({100*(mid[d]-mid[d-datetime.timedelta(1)]):+.2f})" for d in days[-10:]))
json.dump({"main": out_main, "errors": res, "drifts_c_per_day": {k: 100 * v for k, v in drifts.items()}, "last": last.isoformat(), "last_mid": mid[last]},
          open(HERE / "02_history_stats.json", "w"), indent=1)
