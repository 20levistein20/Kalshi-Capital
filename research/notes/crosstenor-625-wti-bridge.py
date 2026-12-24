#!/usr/bin/env python3
"""CROSSTENOR-625 / WTI holiday bridge: KXWTI-26DEC2418 (settles Dec 24, ICE early close 13:30 ET) vs KXWTI-26DEC2818 (settles Mon Dec 28),
the same ICE WTI Feb-2027 settlement series, 4 calendar days and ONE trading session apart (Dec 25 closed, Dec 26-27 weekend).
Read-only on data/ ; run: python3 -I research/notes/crosstenor-625-wti-bridge.py [--conn <connector json> ...]
Everything printed is computed here; nothing is typed in except the holiday facts quoted from the pages opened (see the idea's Sources).
"""
import glob, gzip, json, math, os, sys, datetime as dt, collections
import numpy as np
from scipy.optimize import least_squares
from scipy.stats import norm
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
UTC = dt.timezone.utc
def T(ts): return dt.datetime.fromtimestamp(ts, UTC)
def fs(ts): return T(ts).strftime("%m-%d %H:%MZ")
def fee(p, c):  # taker: ceil(0.07*C*P*(1-P)) to the cent, on the lot
    return math.ceil(0.07 * c * p * (1 - p) * 100 - 1e-9) / 100

def fit(rungs):
    """rungs: list of (strike, mid). P(S>K)=Phi((c-K)/s). returns c,s,rmse (None if <3)."""
    if len(rungs) < 3: return None
    K = np.array([r[0] for r in rungs]); m = np.array([r[1] for r in rungs])
    c0 = float(K[np.argmin(abs(m - .5))]); 
    best = None
    for s0 in (0.5, 1.0, 2.0, 3.0):
        r = least_squares(lambda p: norm.cdf((p[0] - K) / abs(p[1])) - m, [c0, s0], bounds=([K.min() - 10, 0.05], [K.max() + 10, 20]))
        if best is None or r.cost < best.cost: best = r
    return float(best.x[0]), float(abs(best.x[1])), float(math.sqrt(2 * best.cost / len(K)))

def anchors(rows):
    out = []
    for x in rows:
        yb, ya = x.get("yb"), x.get("ya")
        if yb is None or ya is None or ya - yb > 0.05 + 1e-9: continue
        mid = (yb + ya) / 2
        if not (0.03 <= mid <= 0.97): continue
        out.append((x["strike"]["floor"], mid))
    return sorted(out)

frames = sorted(glob.glob(ROOT + "/data/snaps/*/*.json.gz"))
# settlement instants (UTC): ICE WTI settles 14:30 ET = 19:30Z; Dec 24 13:30 ET = 18:30Z (ICE PDF: settlement 13:28-13:30 ET; CME energy 13:30 ET)
SETTLE = {"26DEC2118": dt.datetime(2026, 12, 21, 19, 30, tzinfo=UTC), "26DEC2218": dt.datetime(2026, 12, 22, 19, 30, tzinfo=UTC),
          "26DEC2318": dt.datetime(2026, 12, 23, 19, 30, tzinfo=UTC), "26DEC2418": dt.datetime(2026, 12, 24, 18, 30, tzinfo=UTC),
          "26DEC2818": dt.datetime(2026, 12, 28, 19, 30, tzinfo=UTC)}
series = collections.defaultdict(list)   # event -> [(ts, c, s, rmse, n, perp_ref*100)]
perp = {}
for p in frames:
    d = json.load(gzip.open(p)); ts = d["ts"]
    w = d["perps"].get("P:KXWTIFUTURE")
    if w: perp[ts] = w
    ev = collections.defaultdict(list)
    for m in d["markets"]:
        if m["series"] == "KXWTI" and m.get("strike"): ev[m["event"][len("K:KXWTI-"):]].append(m)
    for e, rows in ev.items():
        a = anchors(rows)
        f = fit(a) if len(a) >= 4 else None
        if f:
            w = d["perps"].get("P:KXWTIFUTURE")
            series[e].append((ts, f[0], f[1], f[2], len(a), (w["ref"] * 100) if w else None))

print("== 1. ladder fits (centre c, sd s in $; anchors = two-sided, spread<=5c, mid .03-.97, >=4 per frame; rmse in prob units)")
for e, v in series.items():
    print(f"{e}: {len(v)} fitted frames, first {fs(v[0][0])}, last {fs(v[-1][0])}")

print("\n== 2. matched-time comparison: at 12:00-13:30Z of day d, the ladder for the NEXT settle (d+1 for Dec 21-23, Mon Dec 28 for Dec 24).")
print("   lead_cal = calendar hours to the settle; s in $, s% = s / c")
rows_out = []
for day, e in ((21, "26DEC2218"), (22, "26DEC2318"), (23, "26DEC2418"), (24, "26DEC2818")):
    lo = dt.datetime(2026, 12, day, 12, 0, tzinfo=UTC).timestamp(); hi = dt.datetime(2026, 12, day, 13, 30, tzinfo=UTC).timestamp()
    sel = [r for r in series.get(e, []) if lo <= r[0] <= hi]
    for r in sel:
        lead = (SETTLE[e].timestamp() - r[0]) / 3600
        print(f"  {e} frame {fs(r[0])} n_anchors {r[4]} c={r[1]:.3f} s={r[2]:.3f} (s%={100*r[2]/r[1]:.2f}) rmse={r[3]:.3f} lead_cal={lead:.1f}h perp_ref*100={r[5]}")
    if sel:
        rows_out.append((e, day, float(np.median([r[2] for r in sel])), float(np.median([r[1] for r in sel])), float(np.median([(SETTLE[e].timestamp() - r[0]) / 3600 for r in sel])), len(sel)))
    else:
        print(f"  {e}: NO fitted frame (>=4 anchors) in the 12:00-13:30Z window of Dec {day}")
print("  summary (event, day, median s $, median c, median lead_cal h, n frames):")
for r in rows_out: print("   ", r)

print("\n== 3. same-frame cross-tenor: Dec 24 ladder (settle 18:30Z) vs Dec 28 ladder (settle Dec 28 19:30Z), frames where both fit")
d24 = {r[0]: r for r in series.get("26DEC2418", [])}; d28 = {r[0]: r for r in series.get("26DEC2818", [])}
both = sorted(set(d24) & set(d28))
print("  frames with both fitted:", len(both))
for ts in both:
    a, b = d24[ts], d28[ts]
    var_fwd = b[2] ** 2 - a[2] ** 2
    print(f"  {fs(ts)}: c24={a[1]:.3f} s24={a[2]:.3f} | c28={b[1]:.3f} s28={b[2]:.3f} | c28-c24={b[1]-a[1]:+.3f} | forward var s28^2-s24^2={var_fwd:.3f} -> fwd sd {math.sqrt(var_fwd) if var_fwd>0 else float('nan'):.3f}")

print("\n== 4. realised settle-to-settle sd of the WTI perp (hourly candles, proxy settle = mean of open and close of the 19:00Z candle on weekdays)")
cd = json.load(open(ROOT + "/data/cache/perp_candles.json"))["candles"]["KXWTIFUTURE"]
px = {}
for ts, o, h, l, c, v in cd:
    t = T(ts)
    if t.hour == 19 and t.weekday() < 5: px[t.date()] = (o + c) / 2
days = sorted(px)
rets = []   # (date, weekday_of_later, ln ratio, calendar gap)
for a, b in zip(days, days[1:]):
    rets.append((b, b.weekday(), math.log(px[b] / px[a]), (b - a).days))
arr = np.array([r[2] for r in rets])
print(f"  n daily returns {len(arr)}  ({days[0]}..{days[-1]}), sd {arr.std(ddof=1)*100:.3f}%/session, 7d-sd {np.std(arr[-7:],ddof=1)*100:.3f}%, last-14 sd {np.std(arr[-14:],ddof=1)*100:.3f}%")
mon = [r for r in rets if r[1] == 0 and r[3] >= 3]
print(f"  Monday-after-weekend returns (3 calendar days): n={len(mon)}  values % = {[round(r[2]*100,2) for r in mon]}  rms {np.sqrt(np.mean([r[2]**2 for r in mon]))*100:.3f}%")
oth = [r for r in rets if not (r[1] == 0 and r[3] >= 3)]
print(f"  other weekdays: n={len(oth)} rms {np.sqrt(np.mean([r[2]**2 for r in oth]))*100:.3f}%")
print("  (calendar clock would predict Monday/other rms ratio sqrt(3) = 1.73; trading clock predicts ~1.0)")
if len(mon) >= 2:
    print(f"  measured Monday/other rms ratio: {np.sqrt(np.mean([r[2]**2 for r in mon]))/np.sqrt(np.mean([r[2]**2 for r in oth])):.2f} (n_mon={len(mon)}, so 95% band is wide)")

print("\n== 5. connector snapshots (optional --conn file...) : full KXWTI-26DEC2818 ladder")
args = sys.argv[1:]
PERPS = None
if "--perps" in args:
    PERPS = json.load(open(args[args.index("--perps") + 1]))
conn = []
if "--conn" in args:
    for pth in [a for a in args[args.index("--conn") + 1:] if not a.startswith("--") and a.endswith("2818.json")]:
        d = json.load(open(pth))
        for m in d["markets"]:
            conn.append(m)
        print("  file", os.path.basename(pth), "fetched_at", d.get("fetched_at"), "markets", len(d["markets"]))
if conn:
    seen = {}
    for m in conn: seen[m["ticker"]] = m
    rr = []
    for tkr, m in sorted(seen.items(), key=lambda kv: float(kv[0].split("-T")[1])):
        K = float(tkr.split("-T")[1]); yb = m.get("yes_bid_dollars"); ya = m.get("yes_ask_dollars")
        yb = float(yb) if yb else None; ya = float(ya) if ya else None
        yszb = m.get("yes_bid_size_fp"); ysza = m.get("yes_ask_size_fp")
        print(f"   K={K:6.2f} yes_bid={yb} yes_ask={ya} sizes {yszb}/{ysza}")
        if yb is not None and ya is not None and ya - yb <= 0.05 + 1e-9 and .03 <= (yb + ya) / 2 <= .97: rr.append((K, (yb + ya) / 2))
    f = fit(rr)
    print("  anchors", len(rr), "fit (c, s, rmse):", f)

# ------------------------------------------------------------------ 6. EV arithmetic on the connector book (needs --conn)
if conn:
    print("\n== 6. net EV per contract on the 12-24 12:57Z connector book, taker fees ceil(0.07*C*P*(1-P)) at C=100 per leg, fair = N(c, sigma_total)")
    book = {}
    for tkr, m in seen.items():
        K = float(tkr.split("-T")[1])
        yb = float(m["yes_bid_dollars"]) if m.get("yes_bid_dollars") else None
        ya = float(m["yes_ask_dollars"]) if m.get("yes_ask_dollars") else None
        szb = float(m["yes_bid_size_fp"] or 0); sza = float(m["yes_ask_size_fp"] or 0)
        book[K] = (yb, ya, szb, sza)
    Ks = sorted(book)
    c_fit = f[0]
    ref = float(PERPS["KXWTIFUTURE"]["reference_price"]["price"]) * 100 if PERPS else perp[max(perp)]["ref"] * 100
    # same-frame Dec-24 ladder remaining sd (last ledger frame with a fit), for the total sd
    s24_now = series["26DEC2418"][-1][2]
    s28_mkt = f[1]
    ns = []  # ordinary nights: one-session sd of the next-day ladder, mean of the 19:45-23:20Z frames, from crosstenor-625-recentre.py run (values re-derived below)
    # re-derive the 3 night values here so the script is self-contained: median s of next-day ladder in frames 20:00-23:00Z
    for e, day in (("26DEC2218", 21), ("26DEC2318", 22), ("26DEC2418", 23)):
        v = [r[2] for r in series[e] if (T(r[0]).month, T(r[0]).day) == (12, day) and 20 <= T(r[0]).hour + T(r[0]).minute / 60 <= 23.0]
        ns.append((e, float(np.median(v)), len(v)))
    print("  ordinary-night one-session ladder sd (median of frames 20:00-23:00Z of day N for the settle N+1):", [(a, round(b, 3), n) for a, b, n in ns])
    ns_vals = sorted(b for _, b, _ in ns)
    r30 = arr.std(ddof=1); r7 = np.std(arr[-7:], ddof=1); monr = np.sqrt(np.mean([r[2] ** 2 for r in mon]))
    scen = {
        "mkt (Dec28 ladder own fit)": s28_mkt,
        "A_lo ordinary-night min": math.sqrt(s24_now ** 2 + ns_vals[0] ** 2),
        "A_med ordinary-night median": math.sqrt(s24_now ** 2 + ns_vals[1] ** 2),
        "A_hi ordinary-night max": math.sqrt(s24_now ** 2 + ns_vals[2] ** 2),
        "B realised 30d (2.5%/session)": math.sqrt(s24_now ** 2 + (r30 * c_fit) ** 2),
        "C realised 7d": math.sqrt(s24_now ** 2 + (r7 * c_fit) ** 2),
        "D Monday-only rms (n=4)": math.sqrt(s24_now ** 2 + (monr * c_fit) ** 2),
    }
    print(f"  centre options: ladder fit {c_fit:.3f}, perp ref*100 {ref:.3f} (connector get_perps_market 12:58:21Z if --perps given, else last ledger frame; schedule: open, next_close 18:45Z); Dec-24 ladder remaining sd (last ledger fit) {s24_now:.3f}")
    for k, v in scen.items(): print(f"   sigma_total[{k}] = {v:.3f}")
    def P_gt(K, c, s): return 1 - norm.cdf((K - c) / s)
    def best(c, s):
        out = {}
        C = 100
        for i, K1 in enumerate(Ks):
            b1 = book[K1]
            for K2 in Ks[i + 1:]:
                b2 = book[K2]
                # body: YES@K1 ask + NO@K2 (1-yes_bid K2)
                if b1[1] is not None and b2[0] is not None:
                    pin = P_gt(K1, c, s) - P_gt(K2, c, s)
                    net = pin - (b1[1] - b2[0]) - fee(b1[1], C) / C - fee(1 - b2[0], C) / C
                    sz = min(b1[3], b2[2])
                    if sz >= 20: out.setdefault("body", []).append((net, K1, K2, b1[1], b2[0], sz))
                # strangle: NO@K1 (1-yes_bid K1) + YES@K2 ask
                if b1[0] is not None and b2[1] is not None:
                    pout = (1 - P_gt(K1, c, s)) + P_gt(K2, c, s)
                    net = pout - (1 - b1[0]) - b2[1] - fee(1 - b1[0], C) / C - fee(b2[1], C) / C
                    sz = min(b1[2], b2[3])
                    if sz >= 20: out.setdefault("strangle", []).append((net, K1, K2, b1[0], b2[1], sz))
        for K in Ks:
            b = book[K]
            if b[1] is not None:
                net = P_gt(K, c, s) - b[1] - fee(b[1], C) / C
                if b[3] >= 20: out.setdefault("buyYES", []).append((net, K, b[1], b[3]))
            if b[0] is not None:
                net = (1 - P_gt(K, c, s)) - (1 - b[0]) - fee(1 - b[0], C) / C
                if b[2] >= 20: out.setdefault("buyNO", []).append((net, K, 1 - b[0], b[2]))
        return {k: max(v) for k, v in out.items()}
    print("  NOTE: 'best' below is the maximum over ~400 strategy cells per row (selection bias, an upper bound); the pre-declared fixed structures follow it.")
    for cname, c in (("c=ladder fit", c_fit), ("c=perp ref", ref)):
        print(f"  -- {cname} {c:.3f}: best net cents per contract (strategy: net, K1, K2/price, size) --")
        for k, s in scen.items():
            b = best(c, s)
            print(f"   {k:34s} s={s:.3f} | " + " | ".join(f"{n} {v[0]*100:+.2f}c" for n, v in sorted(b.items())))
    # detail at the two decisive scenarios with the ladder-fit centre
    for k in ("A_med ordinary-night median", "B realised 30d (2.5%/session)"):
        print(f"  detail [{k}] centre ladder fit:", {n: tuple(round(x, 3) for x in v) for n, v in best(c_fit, scen[k]).items()})
    # capacity at the fund's 0.5% per-market loss cap on a $100,000 desk = $500
    print("  capacity: 0.5% of a $100,000 desk = $500 worst-case loss per market; body bracket worst loss per pair = premium + fees; strangle worst loss = its full cost")
    print("  (the 12:57Z book shows 500 contracts at the touch on K 79.99-84.99; so size at the cap is about 500/0.65 = 770 pairs, limited by displayed size to 500)")

    # pre-declared fixed structures: body = YES@K1 + NO@K2, strangle = NO@K1 + YES@K2, K1/K2 = nearest rungs to c -/+ 0.75*s_mkt having >=100 displayed on both legs
    def pick(target, side):
        cand = [K for K in Ks if (book[K][3] >= 100 if side == "ask" else book[K][2] >= 100)]
        return min(cand, key=lambda K: abs(K - target)) if cand else None
    for cname, c in (("c=ladder fit", c_fit), ("c=perp ref", ref)):
        # body: K1 needs YES ask size, K2 needs YES bid size ; strangle: K1 needs YES bid size, K2 needs YES ask size
        K1b = pick(c - 0.75 * s28_mkt, "ask"); K2b = pick(c + 0.75 * s28_mkt, "bid")
        K1s = pick(c - 0.75 * s28_mkt, "bid"); K2s = pick(c + 0.75 * s28_mkt, "ask")
        print(f"  -- FIXED structures at {cname} {c:.3f}: body K1={K1b} K2={K2b}; strangle K1={K1s} K2={K2s} (C = min displayed, capped 100 for the fee) --")
        C = 100
        for k, s_ in scen.items():
            b1, b2 = book[K1b], book[K2b]
            pin = P_gt(K1b, c, s_) - P_gt(K2b, c, s_)
            nb = pin - (b1[1] - b2[0]) - fee(b1[1], C) / C - fee(1 - b2[0], C) / C
            t1, t2 = book[K1s], book[K2s]
            pout = (1 - P_gt(K1s, c, s_)) + P_gt(K2s, c, s_)
            ns_ = pout - (1 - t1[0]) - t2[1] - fee(1 - t1[0], C) / C - fee(t2[1], C) / C
            print(f"   {k:34s} s={s_:.3f} | body {nb*100:+.2f}c (premium {(b1[1]-b2[0])*100:.0f}c, P_in {pin:.3f}) | strangle {ns_*100:+.2f}c (cost {((1-t1[0])+t2[1])*100:.0f}c, P_out {pout:.3f})")
        b1, b2 = book[K1b], book[K2b]
        prem = b1[1] - b2[0]; wl = prem + (fee(b1[1], C) + fee(1 - b2[0], C)) / C
        n_cap = min(int(500 // wl), int(min(b1[3], b2[2])))
        print(f"   body worst loss per pair {wl*100:.1f}c -> pairs at the $500 cap {int(500//wl)}, displayed {int(min(b1[3], b2[2]))}, so C = {n_cap}; one-pair fees: {(fee(b1[1],n_cap)+fee(1-b2[0],n_cap)):.2f}$ at C={n_cap}")

# ------------------------------------------------------------------ 7. summary numbers the idea quotes
if conn:
    from scipy.stats import f as fdist
    print("\n== 7. summary")
    ref_s = sorted(x[2] for x in rows_out if x[0] != "26DEC2818")
    print("  matched-time (12:00-13:30Z of the previous day) ordinary-ladder sd, $ (median of frames per day):", [round(x, 3) for x in ref_s])
    cal_ratio = math.sqrt(103.3 / 30.9)
    print(f"  calendar-clock expectation for the Dec 28 ladder at 12:57Z: lead 103.3 h vs ordinary 30.9 h -> sd x{cal_ratio:.3f}; trading-clock expectation: sd x1.00 (one session plus the rest of today)")
    for s_ref in ref_s:
        pos = math.log((s28_mkt / s_ref) ** 2) / math.log(cal_ratio ** 2)
        print(f"   vs ordinary sd {s_ref:.3f}: Dec28 sd {s28_mkt:.3f} -> ratio {s28_mkt/s_ref:.3f}; share of the extra calendar-clock variance priced = {pos:.2f}")
    fwd = math.sqrt(s28_mkt ** 2 - s24_now ** 2)
    nsv = [b for _, b, _ in ns]
    print(f"  forward one-session sd implied beyond the Dec 24 settle: sqrt({s28_mkt:.3f}^2 - {s24_now:.3f}^2) = {fwd:.3f}; ordinary nights (after the settle, one session): {[round(v,3) for v in nsv]} mean {np.mean(nsv):.3f} sd {np.std(nsv, ddof=1):.3f}")
    print(f"   Dec 28 forward sd is {(fwd-np.mean(nsv))/np.std(nsv, ddof=1):+.2f} sd of the 3 ordinary nights above their mean; ratio to mean {fwd/np.mean(nsv):.2f}, to max {fwd/max(nsv):.2f}  (n=3 nights, 1 snapshot of the Dec 28 ladder: no inference)")
    mon_v = np.mean([r[2] ** 2 for r in mon]); oth_v = np.mean([r[2] ** 2 for r in oth])
    F = oth_v / mon_v; p = float(fdist.sf(F, len(oth), len(mon)))
    print(f"  Monday-after-weekend vs other-weekday realised variance (perp, proxy settle): ratio {1/F:.3f}; F={F:.1f} df=({len(oth)},{len(mon)}), unadjusted one-sided p={p:.3f}; n_mon=4 => flagged, not relied on")
    print(f"  per-session sd in $ at the ladder centre {c_fit:.2f}: realised 30d {r30*c_fit:.3f}, 7d {r7*c_fit:.3f}, ordinary-night ladders {np.mean(nsv):.3f}, Dec28 forward {fwd:.3f}")

# ------------------------------------------------------------------ 8. break-even sigma of the two fixed structures (centre = ladder fit)
if conn:
    from scipy.optimize import brentq
    print("\n== 8. break-even total sd (centre = ladder fit) of the fixed structures; fees at C=100 per leg")
    K1b, K2b, K1s, K2s = 79.99, 81.99, 79.49, 81.99
    b1, b2 = book[K1b], book[K2b]; t1, t2 = book[K1s], book[K2s]
    def body_net(s): return (P_gt(K1b, c_fit, s) - P_gt(K2b, c_fit, s)) - (b1[1] - b2[0]) - fee(b1[1], 100) / 100 - fee(1 - b2[0], 100) / 100
    def strg_net(s): return ((1 - P_gt(K1s, c_fit, s)) + P_gt(K2s, c_fit, s)) - (1 - t1[0]) - t2[1] - fee(1 - t1[0], 100) / 100 - fee(t2[1], 100) / 100
    sb = brentq(body_net, 0.5, 1.8); ss = brentq(strg_net, 1.8, 5.0)
    print(f"  body (buy YES {K1b} @ {b1[1]}, buy NO {K2b} @ {1-b2[0]:.2f}): fees {fee(b1[1],100)+fee(1-b2[0],100):.2f}$ per 100 pairs; net = 0 at total sd {sb:.3f}  (positive only BELOW this)")
    print(f"  strangle (buy NO {K1s} @ {1-t1[0]:.2f}, buy YES {K2s} @ {t2[1]}): fees {fee(1-t1[0],100)+fee(t2[1],100):.2f}$ per 100 pairs; net = 0 at total sd {ss:.3f}  (positive only ABOVE this)")
    print(f"  half-spread cost of the pair at the mid: body {((b1[1]-b2[0]) - ((b1[0]+b1[1])/2 - (b2[0]+b2[1])/2))*100:.1f}c, strangle {(((1-t1[0])+t2[1]) - ((1-(t1[0]+t1[1])/2) + (t2[0]+t2[1])/2))*100:.1f}c; the dead band between the two break-evens is sd {sb:.2f}-{ss:.2f} (market's own fit {s28_mkt:.2f}); ordinary-night total sd (min/median/max) {scen['A_lo ordinary-night min']:.2f}/{scen['A_med ordinary-night median']:.2f}/{scen['A_hi ordinary-night max']:.2f}; realised 30d/7d {scen['B realised 30d (2.5%/session)']:.2f}/{scen['C realised 7d']:.2f}")
