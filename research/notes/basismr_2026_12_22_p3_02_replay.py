"""BASISMR-302 kill-condition reachability: replay p3_hh_basis_mr's entry/exit logic (read from strategies/p3_natgas/p3_hh_basis_mr.py,
HDD tilt ignored = size 1.0) on the engine's own 30-min bars (data/meta/perp_bars.json: [ts, mid, ref, spread, open]) with the merged 2-min
tape for bid/ask. Ticks at each bar timestamp (the live bot ticks every ~30 min, exact phase unknown). Costs: 12 bps taker per fill, cross the book,
funding as the PAPER engine charges it (instants 05/13/21Z, first tape row after, rate (mid-ref)/ref, 1bp deadband, longs pay positive).
Variants: window = ALL bars as the live bot sees them vs OPEN bars only; params = original (z_in 1.5, margin 8) vs current override (2.2, 20).
Usage (repo root): python3 -I research/notes/basismr_2026_12_22_p3_02_replay.py
Look-ahead: z at bar t uses bars <= t only (hist includes the current bar as the live bot does)."""
import json, gzip, datetime as dt
import numpy as np
K = "KXHHGASFUTURE"
T = np.array(json.load(gzip.open("research/notes/basismr_2026_12_22_hh_tape.json.gz")), float); ts, bid, ask, last, ref = T.T
B = json.load(open("data/meta/perp_bars.json"))[K]
iso = lambda t: dt.datetime.fromtimestamp(t, dt.UTC).strftime("%m-%d %H:%M")
bts = np.array([b[0] for b in B]); bmid = np.array([b[1] for b in B]); bref = np.array([b[2] for b in B]); bop = np.array([b[4] for b in B]) == 1
basis = (bmid - bref) / bref
print(f"bars {len(B)} {iso(bts[0])} -> {iso(bts[-1])}; open bars {bop.sum()}")
def row_at(t):
    j = np.searchsorted(ts, t); return min(j, len(ts) - 1)
def paper_fund(q, t0, t1):
    tot = 0.0; d0 = int(t0 // 86400) - 1
    for d in range(d0, int(t1 // 86400) + 2):
        for h in (5, 13, 21):
            t = d * 86400 + h * 3600
            if t0 < t <= t1:
                j = row_at(t)
                if ts[j] - t > 900: continue
                r = (bid[j] + ask[j]) / 2 / ref[j] - 1
                r = 0.0 if abs(r) <= 1e-4 else max(-.02, min(.02, r)); tot += q * ref[j] * r
    return tot   # >0 position pays
def run(z_in, margin, mode, n=96, min_bars=24, z_out=.4, z_stop=4., max_hold=36., fund_bps=2., notional=2500., label=""):
    trades = []; pos = None; n_sig = 0
    for i in range(len(B)):
        t = bts[i]
        if not bop[i]: continue
        h = basis[: i + 1] if mode == "all" else basis[: i + 1][bop[: i + 1]]
        h = h[-n:]
        if len(h) < min_bars: continue
        c, sd = h.mean(), h.std(ddof=1)
        if sd <= 0: continue
        j = row_at(t)
        if ts[j] - t > 900: continue
        b_now = (bid[j] + ask[j]) / 2 / ref[j] - 1; z = (b_now - c) / sd
        wd = (int(t // 86400) + 3) % 7; hr = (t % 86400) / 3600
        late_fri = (wd == 4 and hr >= 19.5) or wd >= 5
        if pos:
            side = pos["side"]; zs = z * side
            why = "weekend" if late_fri else "converged" if zs >= -z_out else "stop" if zs <= -z_stop else "time" if (t - pos["t"]) / 3600 > max_hold else None
            if why:
                px = bid[j] if side > 0 else ask[j]; qty = pos["q"]
                gross = side * (px - pos["px"]) * qty; fees = 0.0012 * qty * (px + pos["px"]); fund = paper_fund(side * qty, pos["t"], t)
                trades.append(dict(t_in=pos["t"], t_out=t, side=side, hold=(t - pos["t"]) / 3600, gross=gross, fees=fees, fund=fund, net=gross - fees - fund, why=why, z_in=pos["z"], dev=pos["dev"], notional=qty * pos["px"]))
                pos = None
            continue
        if late_fri or (wd == 4 and hr >= 16) or abs(z) < z_in: continue
        n_sig += 1
        dev = abs(b_now - c) * 1e4; cost = 24 + (ask[j] - bid[j]) / ((ask[j] + bid[j]) / 2) * 1e4
        side = -1 if z > 0 else 1
        fr = (b_now) * 1e4  # the live quote carries no 'fr' (q.fr None) -> fund_cost = fund_bps
        if dev < cost + fund_bps + margin: continue
        px = ask[j] if side > 0 else bid[j]; pos = dict(t=t, side=side, px=px, q=notional / px, z=z, dev=dev)
    if pos:
        trades.append(dict(t_in=pos["t"], t_out=None, side=pos["side"], open=True, z_in=pos["z"], dev=pos["dev"]))
    print(f"\n[{label}] window={mode} z_in={z_in} margin={margin}: z-signals passing |z| {n_sig}, round trips closed {sum(1 for x in trades if x.get('t_out'))}, open at end {sum(1 for x in trades if not x.get('t_out'))}")
    for x in trades:
        if x.get("t_out"):
            print(f"   {iso(x['t_in'])} -> {iso(x['t_out'])} {'long' if x['side']>0 else 'short'} z {x['z_in']:+.1f} dev {x['dev']:.0f}bp hold {x['hold']:.1f}h {x['why']:9s} gross {x['gross']:+.2f} fees {-x['fees']:.2f} fund {-x['fund']:+.2f} net {x['net']:+.2f}")
        else:
            print(f"   {iso(x['t_in'])} OPEN {'long' if x['side']>0 else 'short'} z {x['z_in']:+.1f} dev {x['dev']:.0f}bp")
    return trades
res = {}
for mode in ("all", "open"):
    for z_in, mg in ((1.5, 8.), (2.2, 20.)):
        res[(mode, z_in)] = run(z_in, mg, mode, label=f"{mode}/{z_in}")
span_open_h = bop.sum() * 0.5
print(f"\nopen-book hours in the bar store: {span_open_h:.1f} h = {span_open_h/24:.2f} trading-days over {(bts[-1]-bts[0])/86400:.2f} calendar days")
print("\n== reachability of 'after 40 round trips'")
for k, tr in res.items():
    n = sum(1 for x in tr if x.get("t_out")); 
    if n: print(f"  {k}: {n} closed trips in {span_open_h:.0f} open hours -> 40 trips would take {40/n*(bts[-1]-bts[0])/86400:.0f} calendar days at this rate")
    else: print(f"  {k}: 0 closed trips in the sample")
