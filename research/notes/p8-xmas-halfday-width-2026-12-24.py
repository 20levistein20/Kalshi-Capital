#!/usr/bin/env python3
"""P8 quant, 2026-12-24: does the Christmas Eve half-session metals ladder price the short day?

Registered BEFORE the 12-24 18:45Z outcome exists. Reads only the ledger on disk:
  - the newest data/snaps/2026-12-24/*.json.gz frame at or before --frame (default: newest)
  - data/cache/perp_candles.json (hourly, label = candle END time, convention from gold-vol-calibration)
  - data/meta/perp_tape.json (24 h of ~2-min perp quotes: [ts, bid, ask, x, y]; mid = (bid+ask)/2)
For gold, silver and copper (daily D and weekly W events coded 26DEC2413, both close 18:45Z = 1:45 PM EST):
  1. Fit a normal to the two-sided rung mids: z_i = Phi^-1(1 - mid_i) = (K_i - mu)/s  -> OLS of K on z.
     s is the ladder's dollar sd to the 18:45Z instant.
  2. Realised hourly sd of log returns from candles over the 7 days before the frame (weekday, contiguous hours
     only), scaled by sqrt(hours left) and the frame's perp ref (scaled to ladder units) -> s_real_all.
     The same for candles whose end hour lies in 11:00-19:00Z (the hours the ladder still has to run) ->
     s_real_clock.
  3. Today's morning: sd of 2-min tape mid log returns from 00:00Z to the frame, scaled to 1 h, against the same
     00:00-10:00Z hours of prior weekdays from candles (hourly). Ratio < 1 = today is quieter so far.
No order, no edge claimed. The verdict is read later from settlement (z of the settle bracket against mu, s).
"""
import argparse, glob, gzip, json, math, os, statistics as st
from datetime import datetime, timezone
from scipy.stats import norm

ap = argparse.ArgumentParser()
ap.add_argument("--frame", default=None)
a = ap.parse_args()
frames = sorted(glob.glob("data/snaps/2026-12-24/*.json.gz"))
fp = a.frame or frames[-1]
F = json.load(gzip.open(fp))
ms = F["markets"]; ms = list(ms.values()) if isinstance(ms, dict) else ms
pq = F["perps"]; pq = {p["id"].split(":")[-1] if ":" in p["id"] else p["id"]: p for p in (pq.values() if isinstance(pq, dict) else pq)}
T0 = F["ts"]
iso = lambda t: datetime.fromtimestamp(t, timezone.utc).strftime("%m-%d %H:%MZ")
print(f"frame {fp}  ts {iso(T0)}  markets {len(ms)}")
C = json.load(open("data/cache/perp_candles.json"))["candles"]
TAPE = json.load(open("data/meta/perp_tape.json"))

SER = {"gold": ("KXGOLDPERP", ["KXGOLDD", "KXGOLDW"]),
       "silver": ("KXSILVERPERP", ["KXSILVERD", "KXSILVERW"]),
       "copper": ("KXCOPPERPERP", ["KXCOPPERD", "KXCOPPERW"])}

def hourly_rets(rows, t_end, days=7, hours=None):
    rows = [r for r in rows if t_end - days * 86400 <= r[0] <= t_end]
    out = []
    for p, q in zip(rows, rows[1:]):
        if q[0] - p[0] != 3600: continue                       # contiguous hours only (skips breaks, weekends)
        d = datetime.fromtimestamp(q[0], timezone.utc)
        if d.weekday() >= 5: continue
        if hours and d.hour not in hours: continue
        out.append(math.log(q[4] / p[4]))
    return out

for name, (perp, sers) in SER.items():
    ref = pq.get(perp, {}).get("ref")
    print(f"\n== {name}  perp {perp} ref {ref}")
    rows = C[perp]
    for s in sers:
        ev = f"K:{s}-26DEC2413"
        rungs = [m for m in ms if m.get("event") == ev]
        if not rungs: print(f"  {ev}: not in frame"); continue
        close = rungs[0]["close"]; hrs = (close - T0) / 3600
        pts = []
        for m in rungs:
            yb, ya = m.get("yb"), m.get("ya")
            if yb is None or ya is None or yb <= 0 or ya >= 1: continue
            mid = (yb + ya) / 2
            if not 0.03 <= mid <= 0.97: continue
            K = float(m["id"].rsplit("-", 1)[1][1:])
            pts.append((K, mid, ya - yb))
        if len(pts) < 3: print(f"  {ev}: {len(pts)} two-sided mid-zone rungs, no fit"); continue
        def fit(P):
            z = [norm.ppf(1 - p) for _, p, _ in P]; K = [k for k, _, _ in P]
            zb, kb = st.mean(z), st.mean(K)
            s = sum((zi - zb) * (ki - kb) for zi, ki in zip(z, K)) / sum((zi - zb) ** 2 for zi in z)
            return kb - s * zb, s, z, K
        mu, s, z, K = fit(pts)
        kb = st.mean(K)
        core = [x for x in pts if 0.10 <= x[1] <= 0.90]
        s_core = fit(core)[1] if len(core) >= 3 else float("nan")
        resid = [ki - (mu + s * zi) for zi, ki in zip(z, K)]
        scale = 10 ** round(math.log10(kb / ref))
        S = ref * scale
        r_all = hourly_rets(rows, T0); r_clk = hourly_rets(rows, T0, hours=set(range(11, 20)))
        lb = {d: S * st.pstdev(hourly_rets(rows, T0, days=d, hours=set(range(11, 20)))) * math.sqrt(hrs) for d in (7, 14, 28)}
        sd_all, sd_clk = st.pstdev(r_all), st.pstdev(r_clk)
        sr_all, sr_clk = S * sd_all * math.sqrt(hrs), S * sd_clk * math.sqrt(hrs)
        print(f"  {ev}: close {iso(close)}  {hrs:.2f} h left  rungs fit {len(pts)}  mean spread {st.mean(x[2] for x in pts)*100:.1f}c")
        print(f"     ladder mu {mu:.4f}  s {s:.4f}  (perp ref x{scale:g} = {S:.4f}, mu - perp {mu - S:+.4f}; max |fit resid| {max(map(abs, resid)):.4f})")
        print(f"     realised 7d all-hours: hourly sd {sd_all*1e4:.1f} bp (n {len(r_all)}) -> s_real {sr_all:.4f}  ratio s/s_real {s/sr_all:.2f}")
        print(f"     realised 7d 11-19Z   : hourly sd {sd_clk*1e4:.1f} bp (n {len(r_clk)}) -> s_real {sr_clk:.4f}  ratio s/s_real {s/sr_clk:.2f}")
        print(f"     core fit (mid 0.10-0.90, {len(core)} rungs) s {s_core:.4f}; ratio s_core/s_real(11-19Z) by lookback 7/14/28 d: "
              + " / ".join(f"{s_core/lb[d]:.2f}" for d in (7, 14, 28)) + "   (full-fit s: " + " / ".join(f"{s/lb[d]:.2f}" for d in (7, 14, 28)) + ")")
    # today's morning vs prior weekday mornings
    day0 = T0 - (T0 % 86400)
    # spread filter (review fix): copper quoted ~205 bp wide 08:01-09:59Z and silver ~119 bp; a frozen wide mid is not a price
    tp = [(r[0], (r[1] + r[2]) / 2) for r in TAPE.get(perp, []) if day0 <= r[0] <= T0 and r[1] and r[2]
          and (r[2] - r[1]) / ((r[1] + r[2]) / 2) < 0.0020]
    tr = [math.log(q[1] / p[1]) for p, q in zip(tp, tp[1:]) if 0 < q[0] - p[0] <= 300]
    dts = [q[0] - p[0] for p, q in zip(tp, tp[1:]) if 0 < q[0] - p[0] <= 300]
    if tr:
        per_h = st.pstdev(tr) * math.sqrt(3600 / st.mean(dts))
        # hourly path of the tape (mids at the top of each hour) for a like-for-like hourly comparison
        hp = {}
        for t, mid in tp: hp.setdefault(int(t // 3600), mid)
        hk = sorted(hp); th = [math.log(hp[b] / hp[a]) for a, b in zip(hk, hk[1:]) if b - a == 1]
        prior = hourly_rets(rows, day0, days=7, hours=set(range(1, 11)))
        print(f"  morning 00:00Z-{iso(T0)[-6:]}: tape 2-min sd scaled to 1 h {per_h*1e4:.1f} bp (n {len(tr)}); "
              f"top-of-hour tape sd {st.pstdev(th)*1e4 if len(th)>1 else float('nan'):.1f} bp (n {len(th)}); "
              f"prior 7d weekday 01-10Z candle sd {st.pstdev(prior)*1e4:.1f} bp (n {len(prior)})")
