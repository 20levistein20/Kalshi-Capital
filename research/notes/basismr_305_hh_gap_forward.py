"""BASISMR-305 step 3: does the HH perp's mid-minus-ref gap LEVEL (not its deviation from a trailing mean) predict the forward
mid / ref move, at horizons 1 h .. 24 h, and what would "long when gap <= -X, exit h hours later" net after costs and real-rule funding?
Tape: research/notes/basismr_305_tape_merged.json.gz (2-min rows [ts,bid,ask,last,ref], 12-19 23:36Z..12-23 14:46Z) + open flag from data/meta/perp_bars.json
+ spread <= max(4 x median, 15 bps) (same valid-row rule as basismr303_gap_tape.py). x uses rows <= t; y uses rows > t, same open stretch.
Entry at the ask (cross spread), exit at the bid h later; fees 12 bps per fill. Funding NOT included in 'net' (shown separately as the mean real-rule
premium over open rows of the day containing the holding window, an upper bound: touch not impact).
Inference: day-cluster (UTC day) means; there are only 4 UTC days, 2 partial: no confidence interval is claimed.
Usage (repo root): python3 -I research/notes/basismr_305_hh_gap_forward.py"""
import json, gzip, datetime as dt
import numpy as np
T = json.load(gzip.open("research/notes/basismr_305_tape_merged.json.gz", "rt")); B = json.load(open("data/meta/perp_bars.json"))
tk = "KXHHGASFUTURE"
A = np.array(T[tk], float); ts, bid, ask, last, ref = A.T; mid = (bid + ask) / 2
bts = np.array([b[0] for b in B[tk]]); bop = np.array([b[4] for b in B[tk]])
idx = np.searchsorted(bts, ts, side="right") - 1
opn = np.where(idx >= 0, bop[np.clip(idx, 0, None)], 0) == 1
spr = (ask - bid) / mid * 1e4
ok = opn & (spr <= max(4 * np.median(spr[opn]), 15)) & (ref > 0) & (bid > 0)
gap = (mid / ref - 1) * 1e4
print(f"rows {len(ts)}, valid {ok.sum()} ({ok.sum()*2/60:.1f} h), median spread {np.median(spr[ok]):.1f} bps")
day = np.array([dt.datetime.fromtimestamp(t, dt.UTC).strftime("%m-%d") for t in ts])
# stretch id: break where consecutive valid rows are > 10 min apart
vi = np.where(ok)[0]; st = np.zeros(len(ts), int); s = 0
for a, b in zip(vi[:-1], vi[1:]):
    if ts[b] - ts[a] > 600: s += 1
    st[b] = s
st[vi[0]] = 0
print("daily mean gap (bps) over valid rows:", {d: round(float(gap[ok & (day == d)].mean()), 1) for d in sorted(set(day[ok]))})
def fwd(h_rows):
    out = []
    for i in vi:
        j = i + h_rows
        if j < len(ts) and ok[j] and st[j] == st[i] and ts[j] - ts[i] <= h_rows * 130:
            out.append((i, j))
    return out
print("\nA. level regression: y = fwd mid return (bps), z = fwd ref return (bps), x = gap level at t (bps)")
print("h_hours  n   slope_mid [day-cluster slopes]  slope_ref   corr(x,y)")
for hh in (1, 2, 4, 8, 24):
    pr = fwd(int(hh * 30))
    if len(pr) < 30: print(hh, "n", len(pr)); continue
    i = np.array([p[0] for p in pr]); j = np.array([p[1] for p in pr])
    x = gap[i]; y = (mid[j] / mid[i] - 1) * 1e4; z = (ref[j] / ref[i] - 1) * 1e4
    sl = lambda x, y: np.polyfit(x, y, 1)[0] if x.std() > 0 else float("nan")
    per = {d: round(sl(x[day[i] == d], y[day[i] == d]), 2) for d in sorted(set(day[i])) if (day[i] == d).sum() >= 30}
    print(f"{hh:5d} {len(pr):5d}   {sl(x,y):+.3f} {per}   {sl(x,z):+.3f}   {np.corrcoef(x,y)[0,1]:+.2f}")
print("\nB. threshold rule: long at the ask when gap <= -X bps, exit at the bid h hours later (non-overlapping: next entry only after exit)")
print("X     h    n_trades  mean gross (mid->mid) bps   mean net of 24 bps fees + 2 half-spreads   win%   by day: n/net")
for X in (30, 50, 70):
    for hh in (2, 8, 24):
        hr = int(hh * 30); trades = []; nxt = -1
        for i in vi:
            if i < nxt or gap[i] > -X: continue
            j = i + hr
            if j < len(ts) and ok[j] and st[j] == st[i] and ts[j] - ts[i] <= hr * 130:
                gross = (mid[j] / mid[i] - 1) * 1e4; net = (bid[j] / ask[i] - 1) * 1e4 - 24
                trades.append((day[i], gross, net)); nxt = j
        if not trades: print(f"{X:3d} {hh:4d}   0"); continue
        g = np.array([t[1] for t in trades]); n = np.array([t[2] for t in trades])
        bd = {d: (sum(1 for t in trades if t[0] == d), round(float(np.mean([t[2] for t in trades if t[0] == d])), 1)) for d in sorted({t[0] for t in trades})}
        print(f"{X:3d} {hh:4d} {len(trades):6d}   {g.mean():+8.1f}   {n.mean():+8.1f}   {100*(n>0).mean():5.0f}   {bd}")
print("\nC. what the carry side would add: real-rule premium proxy per UTC day = mean over valid rows of [max(0,bid-ref)-max(0,ref-ask)]/ref (bps; touch, so an upper bound on |premium|)")
for d in sorted(set(day[ok])):
    m = ok & (day == d); p = (np.maximum(0, bid - ref) - np.maximum(0, ref - ask)) / ref * 1e4
    print(d, f"valid hours {m.sum()*2/60:5.1f}  premium {p[m].mean():+7.1f} bps/day (equal-weight over this UTC day's open rows; not the 19:30Z window)")
