"""SPREADMR-211 measurement: do pair spreads gap across CLOSED-market windows (nightly break, Thursday
maintenance, Thanksgiving early close, weekends) and does the gap revert after the reopen?  Hourly candles only.
Run from the repo root:  python3 -I research/notes/spreadmr211.py  (stdlib only, deterministic, read-only on data/).
Candle row = [ts_end, open, high, low, close, volume]; ts is the END of the hour (a 1-hour break shows as a 2-hour step).
All P&L is in bps of ONE leg's notional for a dollar-neutral pair (long A / short B, each leg N), before costs.
Cost wall = 4 fills x 12 bps (paper broker) = 48 bps + about 3 bps of crossed spread = 51 bps (same wall the repo uses)."""
import json, math, datetime as dt, random, statistics as st
C = json.load(open("data/cache/perp_candles.json"))["candles"]
UTC = dt.UTC
def T(x): return dt.datetime.fromtimestamp(x, UTC).strftime("%a %m-%d %H:%MZ")
B = {k: {int(r[0]): r[1:] for r in v} for k, v in C.items()}   # ts -> [o,h,l,c,v]
WALL = 51.0
CS = {"KXWTIFUTURE": .01, "KXBRENTFUTURE": .01}
# pair definitions: value(function of leg prices) and pnl_bps(delta in value, level) -> bps of one leg notional
def lnr(a, b): return lambda pa, pb: math.log(pa / pb)
PAIRS = {
 "Brent-WTI ($/bbl)": ("KXBRENTFUTURE", "KXWTIFUTURE", lambda pa, pb: pa / .01 - pb / .01, "dollar"),
 "gold/silver ln":    ("KXGOLDPERP", "KXSILVERPERP", lnr(0, 0), "ln"),
 "copper/gold ln":    ("KXCOPPERPERP", "KXGOLDPERP", lnr(0, 0), "ln"),
 "copper/alu ln":     ("KXCOPPERPERP", "KXALUMINUMPERP", lnr(0, 0), "ln"),
 "plat/pall ln":      ("KXPLATINUMPERP", "KXPALLADIUMPERP", lnr(0, 0), "ln"),
 "RBOB crack ($/bbl)": ("KXRBOBFUTURE", "KXWTIFUTURE", lambda pa, pb: 42 * pa - pb / .01, "dollar"),
 "diesel crack ($/bbl)": ("KXDIESELFUTURE", "KXWTIFUTURE", lambda pa, pb: 42 * pa - pb / .01, "dollar"),
}
def to_bps(kind, dv, pb_level):
    return dv * 1e4 if kind == "ln" else dv / (pb_level / .01) * 1e4   # dollar spread -> bps of the WTI/Brent leg notional
def val(pair, ts, field):
    a, b, f, kind = PAIRS[pair]
    ra, rb = B[a].get(ts), B[b].get(ts)
    if not ra or not rb: return None
    return f(ra[field], rb[field])
print("=" * 110); print("0. DATA AUDIT")
for k, v in B.items():
    ts = sorted(v); print(f"{k:16s} {len(ts):4d} candles {T(ts[0])} .. {T(ts[-1])}")
# ---- closure episodes defined on the pair's own legs: a step > 3600s common to BOTH legs' candle lists (or a leg-specific step)
def episodes(pair):
    a, b, f, kind = PAIRS[pair]
    common = sorted(set(B[a]) & set(B[b]))
    eps = []
    for i in range(1, len(common)):
        step = common[i] - common[i - 1]
        if step > 3600:
            hrs = step / 3600 - 1                       # closed hours (candle-end convention)
            t_close, t_open = common[i - 1], common[i]
            wd = dt.datetime.fromtimestamp(t_close, UTC).weekday()
            if hrs >= 40: typ = "W"                      # weekend
            elif hrs == 1 and wd < 4 or (hrs == 1 and wd == 4): typ = "N"   # nightly 1-h break (any weekday)
            elif hrs >= 2 and wd == 3 and dt.datetime.fromtimestamp(t_close, UTC).hour < 15: typ = "M"  # Thursday maintenance
            elif hrs >= 2: typ = "H"                     # other >=2h (Thanksgiving 3 closed hours)
            else: typ = "?"
            eps.append((i, typ, hrs, t_close, t_open))
    return common, eps
def analyse(pair, typ_filter):
    common, eps = episodes(pair)
    a, b, f, kind = PAIRS[pair]
    rows = []
    for (i, typ, hrs, t_close, t_open) in eps:
        if typ not in typ_filter: continue
        if i + 5 >= len(common): continue
        # pre: close of last candle before break; gap: first open after break; then closes 0,1,2,4 candles after reopen
        pre = val(pair, t_close, 3)
        op_a, op_b = B[a][t_open][0], B[b][t_open][0]
        gap = f(op_a, op_b) - pre
        lvl_b = B[b][t_open][0]
        c0 = val(pair, t_open, 3)
        out = {"typ": typ, "hrs": hrs, "close": t_close, "open": t_open, "gap": to_bps(kind, gap, lvl_b),
               "m1": to_bps(kind, c0 - pre, lvl_b)}
        ok = True
        for k in (1, 2, 4):
            j = i + k
            if common[j] - t_open != 3600 * k: ok = False; break      # continuity (no further closure)
            out[f"d{k}"] = to_bps(kind, val(pair, common[j], 3) - c0, lvl_b)
        out["ok"] = ok
        rows.append(out)
    return rows
def tstat(x):
    n = len(x)
    if n < 3: return float("nan")
    s = st.pstdev(x) * math.sqrt(n / (n - 1)) if n > 1 else 0
    return st.mean(x) / (s / math.sqrt(n)) if s > 0 else float("nan")
def boot(x, seed=211, B_=4000):
    r = random.Random(seed); n = len(x)
    if n < 3: return (float("nan"), float("nan"))
    m = sorted(st.mean([r.choice(x) for _ in range(n)]) for _ in range(B_))
    return m[int(.05 * B_)], m[int(.95 * B_)]
def corr(x, y):
    if len(x) < 4: return float("nan")
    mx, my = st.mean(x), st.mean(y); sx = sum((a - mx) ** 2 for a in x); sy = sum((b - my) ** 2 for b in y)
    return sum((a - mx) * (b - my) for a, b in zip(x, y)) / math.sqrt(sx * sy) if sx > 0 and sy > 0 else float("nan")
TYPE_NAMES = {"N": "nightly 1-h break (Mon-Fri 22:00-23:00Z)", "W": "weekend (Fri 22:00Z -> Sun 23:00Z)", "M": "Thursday maintenance 2-3 h", "H": "holiday early close (Thanksgiving 3 closed h)"}
print("=" * 110)
print("1. CLOSURE GAPS AND THE FADE AFTER THE REOPEN (per pair, per closure type)")
print("   gap = first-open after the break minus last close before it; m1 = reopen-hour close minus last close (what you can see at the end of the first reopen hour)")
print("   fade_k = -sign(gap) x (close k hours after the reopen candle minus the reopen candle's close): enter at the END of the first reopen hour, exit k hours later, gross of cost")
summary = {}
for pair in PAIRS:
    for typ in ("N", "W", "M", "H"):
        rows = analyse(pair, typ)
        rows_ok = [r for r in rows if r["ok"]]
        if not rows: continue
        gaps = [r["gap"] for r in rows]
        print(f"\n[{pair}] {TYPE_NAMES[typ]}: n episodes {len(rows)}, with 4 continuous hours after reopen {len(rows_ok)}")
        print(f"   |gap| mean {st.mean(abs(g) for g in gaps):6.1f} bps  sd(gap) {st.pstdev(gaps):6.1f} bps  max|gap| {max(abs(g) for g in gaps):6.1f}   (cost wall {WALL:.0f} bps)")
        if len(rows_ok) >= 3:
            for k in (1, 2, 4):
                fade = [(-1 if r["gap"] > 0 else 1) * r[f"d{k}"] for r in rows_ok]
                fade_m1 = [(-1 if r["m1"] > 0 else 1) * r[f"d{k}"] for r in rows_ok]
                lo, hi = boot(fade)
                print(f"   fade gap k={k}h: mean {st.mean(fade):+7.1f} bps  t {tstat(fade):+5.2f}  boot90 [{lo:+6.1f},{hi:+6.1f}]  corr(gap,d{k}) {corr([r['gap'] for r in rows_ok],[r[f'd{k}'] for r in rows_ok]):+5.2f}   | fade m1: mean {st.mean(fade_m1):+7.1f}")
            big = [r for r in rows_ok if abs(r["gap"]) >= WALL]
            print(f"   episodes with |gap| >= {WALL:.0f} bps (the only ones that could pay the wall): {len(big)} of {len(rows_ok)}")
        summary[(pair, typ)] = (len(rows), len(rows_ok))
print("=" * 110)
print("2. WEEKEND EPISODES LISTED (every pair) - the only closure with a gap big enough to matter; one line per weekend")
for pair in PAIRS:
    rows = analyse(pair, "W")
    for r in rows:
        print(f"  {pair:22s} closed {T(r['close'])} reopen {T(r['open'])} ({r['hrs']:.0f} closed h) gap {r['gap']:+7.1f} bps  m1 {r['m1']:+7.1f}" + (f"  d1 {r['d1']:+6.1f} d2 {r['d2']:+6.1f} d4 {r['d4']:+6.1f}" if r['ok'] else "  (no 4 continuous h)"))
print("=" * 110)
print("3. THANKSGIVING 2026 (the only holiday in the candles): closure windows seen per leg")
for k in ("KXWTIFUTURE", "KXBRENTFUTURE", "KXCOPPERPERP", "KXGOLDPERP", "KXHHGASFUTURE"):
    ts = sorted(B[k]); out = []
    for i in range(1, len(ts)):
        if ts[i] - ts[i - 1] > 3600 and dt.datetime.fromtimestamp(ts[i - 1], UTC).strftime("%m-%d") in ("11-26", "11-27"):
            out.append(f"{T(ts[i-1])} -> {T(ts[i])} ({(ts[i]-ts[i-1])/3600-1:.0f} closed h)")
    print(f"  {k:15s} " + ("; ".join(out) if out else "no closure on 11-26/11-27"))
print("  volume per hour, WTI, normal Mon-Thu median vs Thu 11-26 (last 6 candles before the 20:00Z close) vs Fri 11-27:")
v = B["KXWTIFUTURE"]
def day_vol(m, d): return [x[4] for t, x in sorted(v.items()) if dt.datetime.fromtimestamp(t, UTC).strftime("%m-%d") == f"{m:02d}-{d:02d}"]
normal = []
for t, x in sorted(v.items()):
    d0 = dt.datetime.fromtimestamp(t, UTC)
    if d0.weekday() < 4 and d0.strftime("%m-%d") not in ("11-26", "11-27") and 14 <= d0.hour <= 20: normal.append(x[4])
th = [x[4] for t, x in sorted(v.items()) if dt.datetime.fromtimestamp(t, UTC).strftime("%m-%d") == "11-26" and 14 <= dt.datetime.fromtimestamp(t, UTC).hour <= 20]
fr = [x[4] for t, x in sorted(v.items()) if dt.datetime.fromtimestamp(t, UTC).strftime("%m-%d") == "11-27" and 14 <= dt.datetime.fromtimestamp(t, UTC).hour <= 20]
print(f"   14-20Z hourly volume: normal-day median {st.median(normal):,.0f} (n {len(normal)}), Thu 11-26 median {st.median(th):,.0f} (n {len(th)}), Fri 11-27 median {st.median(fr):,.0f} (n {len(fr)})")
print("=" * 110)
print("4. 24/7 LEGS: gold/silver ratio hourly behaviour on weekends vs weekdays (both perps trade; COMEX is shut). Hourly ln(G/S) changes, no gaps involved")
g, s = B["KXGOLDPERP"], B["KXSILVERPERP"]; ts = sorted(set(g) & set(s))
wk, wd = [], []
for i in range(1, len(ts)):
    if ts[i] - ts[i - 1] != 3600: continue
    d0 = dt.datetime.fromtimestamp(ts[i], UTC)
    r = math.log(g[ts[i]][3] / s[ts[i]][3]) - math.log(g[ts[i-1]][3] / s[ts[i-1]][3])
    weekend = (d0.weekday() == 5) or (d0.weekday() == 6 and d0.hour < 23) or (d0.weekday() == 4 and d0.hour >= 22)
    (wk if weekend else wd).append((ts[i], r * 1e4))
def ac1(x):
    a = [y for _, y in x]
    return sum(a[i] * a[i - 1] for i in range(1, len(a))) / sum(y * y for y in a)
print(f"   weekday hours n {len(wd)}: sd {st.pstdev([y for _,y in wd]):.1f} bps/h, lag-1 autocorr of hourly changes {ac1(wd):+.3f}")
print(f"   weekend hours n {len(wk)}: sd {st.pstdev([y for _,y in wk]):.1f} bps/h, lag-1 autocorr {ac1(wk):+.3f}  (negative = bounce a pair bot could harvest; |ac| < 0.2 is within noise at this n)")
print("=" * 110)
print("5. DOES A 24/7 LEG LEAD THE CLOSED LEG? copper gap at the weekend reopen vs gold's move while copper was shut (the 'information transfer' version of a closed-market dislocation)")
cu, au = B["KXCOPPERPERP"], B["KXGOLDPERP"]
xs, ys, lab = [], [], []
for (i, typ, hrs, t_close, t_open) in episodes("copper/gold ln")[1]:
    if typ not in ("W", "N", "H") : continue
    if t_close in au and t_open in au and t_open in cu and t_close in cu:
        gold_move = math.log(au[t_open][0] / au[t_close][3]) * 1e4
        cu_gap = math.log(cu[t_open][0] / cu[t_close][3]) * 1e4
        xs.append((typ, gold_move, cu_gap, t_close))
for typ in ("W", "N", "H"):
    sel = [(g_, c_) for (ty, g_, c_, _) in xs if ty == typ]
    if not sel: continue
    gx = [a for a, _ in sel]; cy = [b for _, b in sel]
    sxx = sum(a * a for a in gx); beta = sum(a * b for a, b in sel) / sxx if sxx else float("nan")
    resid = [b - beta * a for a, b in sel]
    print(f"   {TYPE_NAMES[typ]}: n {len(sel)}  corr(gold move during closure, copper gap) {corr(gx, cy):+.2f}  beta {beta:+.2f}  sd(copper gap) {st.pstdev(cy):.1f} bps  sd(residual) {st.pstdev(resid):.1f} bps")
    if typ == "W":
        for (ty, g_, c_, tc) in xs:
            if ty == "W": print(f"      weekend closed {T(tc)}: gold move {g_:+7.1f} bps, copper reopen gap {c_:+7.1f} bps")
print("=" * 110)
print("6. EPISODE COUNT vs THE 10-EPISODE RULE (LESSONS batch 3): independent closure episodes with continuous post-reopen data, by pair and type")
for pair in PAIRS:
    print("   %-22s " % pair + "  ".join(f"{t}:{summary.get((pair,t),(0,0))[1]}" for t in ("N", "W", "M", "H")))

print("=" * 110)
print("7. PLACEBO: the same fade on ordinary OPEN-market hours (no closure). If a pair reverts big hourly moves anywhere, the closure adds nothing.")
print("   rule: at the close of hour h, if |hourly move| >= P80 of that pair's |hourly moves|, fade it; exit k hours later (gross, bps of one leg). n counts overlapping hours; t uses day-clustered means.")
for pair in PAIRS:
    a, b, f, kind = PAIRS[pair]
    common = sorted(set(B[a]) & set(B[b]))
    mv = {}
    for i in range(1, len(common)):
        if common[i] - common[i - 1] == 3600:
            mv[common[i]] = to_bps(kind, val(pair, common[i], 3) - val(pair, common[i - 1], 3), B[b][common[i]][3])
    thr = sorted(abs(x) for x in mv.values())[int(.8 * len(mv))]
    for k in (1, 2, 4):
        byday = {}
        for t0, m in mv.items():
            if abs(m) < thr: continue
            t1 = t0 + 3600 * k
            if t1 not in B[a] or t1 not in B[b]: continue
            if any((t0 + 3600 * j) not in mv for j in range(1, k + 1)): continue
            d = to_bps(kind, val(pair, t1, 3) - val(pair, t0, 3), B[b][t0][3])
            byday.setdefault(t0 // 86400, []).append((-1 if m > 0 else 1) * d)
        days = [st.mean(v) for v in byday.values()]
        nobs = sum(len(v) for v in byday.values())
        if len(days) >= 5:
            print(f"   {pair:22s} k={k}h  thr {thr:6.1f} bps  n hours {nobs:4d}  day-clusters {len(days):3d}  mean fade {st.mean([x for v in byday.values() for x in v]):+7.1f} bps  day-cluster t {tstat(days):+5.2f}")
print("=" * 110)
print("8. PLAT/PALL AND THE OTHER 'M' (Thursday) EPISODES LISTED, to see what they are")
for pair in ("plat/pall ln", "Brent-WTI ($/bbl)", "copper/gold ln"):
    for r in analyse(pair, "M"):
        print(f"   {pair:20s} closed {T(r['close'])} -> reopen {T(r['open'])} ({r['hrs']:.0f} closed h) gap {r['gap']:+7.1f} m1 {r['m1']:+7.1f}" + (f" d1 {r['d1']:+6.1f} d2 {r['d2']:+6.1f} d4 {r['d4']:+6.1f}" if r['ok'] else ""))
print("=" * 110)
print("9. WHAT THE NIGHTLY BRENT-WTI 'GAP' IS: open-print noise or real? compare gap (first open vs last close) with m1 (close vs close) over the 16 nights")
rows = analyse("Brent-WTI ($/bbl)", "N")
print(f"   sd(gap) {st.pstdev([r['gap'] for r in rows]):.1f} bps vs sd(m1) {st.pstdev([r['m1'] for r in rows]):.1f} bps; median |gap| {st.median(abs(r['gap']) for r in rows):.1f}, median |m1| {st.median(abs(r['m1']) for r in rows):.1f}")
for r in rows: print(f"   {T(r['close'])}: gap {r['gap']:+7.1f}  m1 {r['m1']:+7.1f}  d1 {r['d1']:+6.1f}")
print("=" * 110)
print("10. PERMUTATION TEST for the one striking cell (plat/pall, Thursday maintenance reopen, fade of m1, exit 4 h later; n = 4)")
pair = "plat/pall ln"; a, b, f, kind = PAIRS[pair]
common = sorted(set(B[a]) & set(B[b])); mv = {}
for i in range(1, len(common)):
    if common[i] - common[i - 1] == 3600:
        mv[common[i]] = to_bps(kind, val(pair, common[i], 3) - val(pair, common[i - 1], 3), B[b][common[i]][3])
obs = [(-1 if r["m1"] > 0 else 1) * r["d4"] for r in analyse(pair, "M") if r["ok"]]
obs_min = min(abs(r["m1"]) for r in analyse(pair, "M") if r["ok"])
pool = []
for t0, m in mv.items():
    if abs(m) < obs_min: continue
    t1 = t0 + 4 * 3600
    if t1 in B[a] and t1 in B[b] and all((t0 + 3600 * j) in mv for j in range(1, 5)):
        pool.append((-1 if m > 0 else 1) * to_bps(kind, val(pair, t1, 3) - val(pair, t0, 3), B[b][t0][3]))
r = random.Random(211); N = 20000; ge = 0; ge_all = 0
for _ in range(N):
    s = r.sample(pool, 4); mm = st.mean(s)
    ge += mm >= st.mean(obs); ge_all += (mm >= st.mean(obs)) and min(s) > 0
print(f"   observed per-episode fades {[round(x,1) for x in obs]} mean {st.mean(obs):+.1f}; pool of ordinary open hours with |m1| >= {obs_min:.1f} bps and 4 continuous forward hours: {len(pool)} (mean fade {st.mean(pool):+.1f}, sd {st.pstdev(pool):.1f})")
print(f"   P(mean of 4 random pool draws >= observed) = {ge/N:.4f}  (20,000 draws, seed 211); with all four positive: {ge_all/N:.4f}")
ncell = sum(1 for (p_, t_), (n_, nok) in summary.items() if nok >= 3) * 3
print(f"   cells examined in section 1 with >= 3 episodes: {ncell} (pair x closure type x horizon); Bonferroni-adjusted p for the best cell = min(1, {ncell} x p)")
print("=" * 110)
print("11. TIME-OF-DAY CONTROL for the Thursday plat/pall cell: the same 08Z -> 11Z move and 11Z -> 15Z fade on every non-Thursday weekday (no closure in between)")
pt, pdm = B["KXPLATINUMPERP"], B["KXPALLADIUMPERP"]
def lr(ts): return math.log(pt[ts][3] / pdm[ts][3]) * 1e4 if ts in pt and ts in pdm else None
rowsT, rowsO = [], []
d00 = int(dt.datetime(2026, 11, 24, tzinfo=UTC).timestamp())
for dd in range(0, 31):
    t00 = d00 + dd * 86400; d0 = dt.datetime.fromtimestamp(t00, UTC)
    if d0.weekday() >= 5: continue
    vals = [lr(t00 + h * 3600) for h in (8, 9, 10, 11, 12, 13, 14, 15)]
    if vals[0] is None or vals[3] is None or vals[7] is None: continue
    if any(v is None for v in vals[4:]): continue          # need continuous 11..15
    m = vals[3] - vals[0]; d4 = vals[7] - vals[3]
    (rowsT if d0.weekday() == 3 else rowsO).append((d0.strftime("%a %m-%d"), m, d4, (-1 if m > 0 else 1) * d4))
for nm, rr in (("Thursdays (closed 08-10Z)", rowsT), ("other weekdays (open 08-11Z)", rowsO)):
    fades = [x[3] for x in rr]
    big = [x[3] for x in rr if abs(x[1]) >= 45]
    print(f"   {nm}: n {len(rr)}  mean |m(08->11)| {st.mean(abs(x[1]) for x in rr):.1f} bps  mean fade of m {st.mean(fades):+.1f} (t {tstat(fades):+.2f})  | with |m|>=45: n {len(big)} mean {st.mean(big) if big else float('nan'):+.1f}")
for x in rowsT: print(f"      {x[0]}: m {x[1]:+7.1f} d4 {x[2]:+7.1f} fade {x[3]:+7.1f}")
