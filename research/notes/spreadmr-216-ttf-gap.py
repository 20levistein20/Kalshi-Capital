"""SPREADMR-216 - the one commodity perp pair the fund has never measured: Henry Hub vs Dutch TTF.

Run (repo root):  python3 -I research/notes/spreadmr-216-ttf-gap.py  > research/notes/spreadmr-216-ttf-gap.out.txt
Reads only data/ (read only).  Stdlib only, deterministic (the one simulation uses random.Random(216)).

DECLARED BEFORE ANYTHING IS PRINTED
-----------------------------------
Premise to prove or kill (A, data gap): the ledger cannot test any HH-TTF relative-value rule today,
  because KXTTFFUTURE (Kalshi "Dutch TTF Natural Gas 1M Future", listed 2026-12-16 per the connector) is in none of
  data/meta/perp_tape.json, data/meta/perp_bars.json, data/cache/perp_candles.json or any of the snaps frames' `perps`,
  and the TTF ladder rows in the snaps are too sparse to rebuild a TTF level path.
  Pass (premise holds) = 0 of N snaps frames hold a TTF perp AND 0 of the three stores hold it AND the median number of
  two-sided KXTTF* rungs per (event, frame) is < 3.
Hypothesis H1 (the single frozen, falsifiable cell; NOT runnable until TTF perp candles exist):
  x(d) = ln(TTF perp P(15:00Z) / P(06:00Z)) on weekday d  (the European session, Endex open to its settle),
  y(d) = ln(HH   perp P(21:00Z) / P(15:00Z)) on the same weekday (the US session).
  P(T) = close of the hourly candle that starts at T-1h.  Claim: corr(x, y) > 0, i.e. HH is slow to follow the
  global-gas information that TTF prices first.  Trade rule if the premise passes: when |x(d)| >= 1.0 trailing sd of x
  (20 prior weekdays), take ONE HH perp leg in sign(x) at 15:00Z and close at 21:00Z (single leg; no TTF leg).
  Cells: 1 primary (H1) + 1 placebo (x lagged one weekday, x(d-1)).  No other cell is looked at, so no multiplicity
  correction is needed beyond reporting the placebo.  Independent unit: the weekday (one x, y pair per day).
  PASS (frozen, on recorded data only): n >= 40 weekday clusters, slope t >= 2.0 (one-sided p about 0.026), AND trade-rule
  mean net > 0 with a day-bootstrap 90% lower bound > 0, AND placebo |t| < 2.  Otherwise H1 is KILLED.
Cost wall (typed from connector reads 2026-12-24 05:34:29Z, `get_perps_market_orderbook`): HH bid 0.3198 / ask 0.3199;
  TTF bid 0.7138 / ask 0.7144; paper broker taker 12 bps per fill (config/fund.json perps.fees.taker_bps).
What today's run may print: the data-gap proof, HH's own 6 h return sd on the declared window (the only input the
  power arithmetic needs from real data), the wall, the correlation H1 must reach to pay the wall, the number of weekdays
  that takes, and a synthetic (labelled) power check of the frozen rule.  It prints NO TTF-related edge because none exists.
"""
import gzip, json, glob, math, random, datetime as dt
from collections import defaultdict

D = "data"
UTC = dt.timezone.utc

# ---------- A. data gap -------------------------------------------------------------------------------
tape = json.load(open(f"{D}/meta/perp_tape.json"))
bars = json.load(open(f"{D}/meta/perp_bars.json"))
cand = json.load(open(f"{D}/cache/perp_candles.json"))["candles"]
print("A. DATA GAP")
print("  perp_tape tickers   :", sorted(k for k in tape if not k.startswith("_")))
print("  perp_bars tickers   :", sorted(bars))
print("  perp_candles tickers:", sorted(cand))
in_stores = [n for n, s in (("tape", tape), ("bars", bars), ("candles", cand)) if any("TTF" in k for k in s)]
frames = sorted(glob.glob(f"{D}/snaps/*/*.json.gz"))
n_perp_ttf = 0
rungs = defaultdict(int)          # (event, frame) -> two-sided rungs
ev_frames = defaultdict(int)
for f in frames:
    d = json.load(gzip.open(f))
    if any("TTF" in k for k in d.get("perps", {})):
        n_perp_ttf += 1
    per = defaultdict(int)
    for m in d["markets"]:
        if m["series"].startswith("KXTTF"):
            per[m["event"]] += 0
            if m.get("yb") is not None and m.get("ya") is not None:
                per[m["event"]] += 1
    for ev, c in per.items():
        rungs[(ev, f)] = c
        ev_frames[ev] += 1
print(f"  snaps frames scanned: {len(frames)}  first {frames[0][11:]}  last {frames[-1][11:]}")
print(f"  frames whose `perps` holds a TTF perp: {n_perp_ttf}   stores holding TTF: {in_stores or 'none'}")
cnt = sorted(rungs.values())
med = cnt[len(cnt) // 2] if cnt else 0
print(f"  KXTTF* (event, frame) cells: {len(cnt)}; median two-sided rungs per cell: {med}; max {max(cnt) if cnt else 0}; "
      f"cells with >= 3 two-sided rungs: {sum(1 for c in cnt if c >= 3)}")
print("  events seen:", {ev: n for ev, n in sorted(ev_frames.items())})
premise = (n_perp_ttf == 0 and not in_stores and med < 3)
print("  PREMISE A (ledger cannot test any HH-TTF rule today):", "HOLDS" if premise else "FAILS")

# ---------- B. HH's own return sd on the declared y window ---------------------------------------------
hh = {int(r[0]): float(r[4]) for r in cand["KXHHGASFUTURE"]}          # hour-start ts -> close
def P(sym_closes, day, hour):
    t = int(dt.datetime(day.year, day.month, day.day, hour, tzinfo=UTC).timestamp()) - 3600
    return sym_closes.get(t)
days = sorted({dt.datetime.fromtimestamp(t, UTC).date() for t in hh})
ys = []
for d0 in days:
    if d0.weekday() >= 5:
        continue
    a, b = P(hh, d0, 15), P(hh, d0, 21)
    if a and b and a > 0 and b > 0:
        ys.append(math.log(b / a) * 1e4)
n = len(ys)
mu = sum(ys) / n
sd_y = math.sqrt(sum((v - mu) ** 2 for v in ys) / (n - 1))
print("\nB. HH perp 15Z->21Z log return on weekdays (bps), hourly candles in data/cache/perp_candles.json")
print(f"  weekdays with both closes: {n}   mean {mu:+.1f}   sd {sd_y:.1f}   max |y| {max(abs(v) for v in ys):.0f}")
print("  (a weekday here may include a thin or holiday session; 12-24 is a partial day and is excluded only if its closes are missing)")

# ---------- C. wall and what H1 must reach --------------------------------------------------------------
hh_bid, hh_ask, ttf_bid, ttf_ask, taker = 0.3198, 0.3199, 0.7138, 0.7144, 12.0
hh_sp = (hh_ask - hh_bid) / ((hh_ask + hh_bid) / 2) * 1e4
ttf_sp = (ttf_ask - ttf_bid) / ((ttf_ask + ttf_bid) / 2) * 1e4
one_leg = 2 * taker + hh_sp                      # enter + exit on HH, full spread crossed once round trip
pair_gross = 2 * taker + (hh_sp + ttf_sp) / 2    # per gross notional, equal dollar legs (SPREADMR-207 convention)
print("\nC. COST WALL (bps)")
print(f"  full spreads: HH {hh_sp:.1f}  TTF {ttf_sp:.1f};  one HH leg round trip {one_leg:.1f};  two-leg pair per gross notional {pair_gross:.1f} (= {2*pair_gross:.1f} of one leg)")
print("  depth at the touch (connector, 05:34Z): TTF ask 15,467.64 contracts x 0.7144 = $%.0f; TTF bid 44,601.42 x 0.7138 = $%.0f; TTF OI notional $17,402; 24 h notional $191,986"
      % (15467.64 * 0.7144, 44601.42 * 0.7138))
EZ = 1.5251   # E[z | z > 1] for a standard normal
r_star = one_leg / (sd_y * EZ)
print(f"  signal needs: E[y*sign(x) | |x| >= 1 sd] > wall.  With r = corr(x,y): E = r * sd_y * {EZ:.4f}  =>  r* = {one_leg:.1f} / ({sd_y:.1f} x {EZ:.4f}) = {r_star:.3f}")
def t_of(r, n):
    return r * math.sqrt(n - 2) / math.sqrt(1 - r * r)
n_need = None
for nn in range(5, 2000):
    if t_of(r_star, nn) >= 2.0:
        n_need = nn
        break
print(f"  weekdays n such that a TRUE r = r* shows slope t >= 2: {n_need}  (and half that power only at the median)")
for r in (0.10, 0.20, 0.30, r_star):
    nn = next(k for k in range(5, 5000) if t_of(r, k) >= 2.0)
    print(f"    true r {r:.3f}: weekdays for t >= 2 = {nn}")

# ---------- D. calendar: when can n = 40 weekdays exist --------------------------------------------------
def weekdays_from(start, rec_ok, closed):
    out, d0 = [], start
    while len(out) < 420:
        if d0.weekday() < 5 and d0 not in closed:
            out.append(d0)
        d0 += dt.timedelta(days=1)
    return out
closed = {dt.date(2026, 12, 25), dt.date(2027, 1, 1), dt.date(2027, 1, 18), dt.date(2027, 2, 15)}
cal = weekdays_from(dt.date(2026, 12, 16), None, closed)
print("\nD. CALENDAR (assumes the engine starts recording TTF by 2026-12-28 and its once-a-day candle backfill reaches the 2026-12-16 listing;")
print("   closures assumed: 12-25, 01-01, 01-18, 02-15; 12-24 counted as a day)")
for k in (20, 40, 60, n_need or 60):
    print(f"  weekday #{k}: {cal[k-1].isoformat()}")

# ---------- E. synthetic power check of the frozen pass rule (labelled; NOT evidence) --------------------
def frozen_rule(xs, ys_, cost, rnd):
    n_ = len(xs)
    mx, my = sum(xs) / n_, sum(ys_) / n_
    sxx = sum((a - mx) ** 2 for a in xs); sxy = sum((a - mx) * (b - my) for a, b in zip(xs, ys_))
    b1 = sxy / sxx; res = [b - my - b1 * (a - mx) for a, b in zip(xs, ys_)]
    se = math.sqrt(sum(e * e for e in res) / (n_ - 2) / sxx)
    t = b1 / se
    # trade rule: |x| >= 1 trailing sd (prior 20 days)
    pnl = []
    for i in range(20, n_):
        w = xs[i - 20:i]; m = sum(w) / 20; s = math.sqrt(sum((v - m) ** 2 for v in w) / 19)
        if abs(xs[i]) >= s:
            pnl.append((1 if xs[i] > 0 else -1) * ys_[i] - cost)
    if len(pnl) < 5:
        return t, False
    means = []
    for _ in range(300):
        smp = [pnl[rnd.randrange(len(pnl))] for _ in pnl]; means.append(sum(smp) / len(smp))
    means.sort()
    return t, (t >= 2.0 and means[int(0.10 * 300)] > 0)
print("\nE. SYNTHETIC power of the frozen pass rule (Gaussian x, y with sd_y = HH's measured sd, true corr r; 300 sims each; NOT data)")
rnd = random.Random(216)
for n_days in (40, 60, 90):
    row = []
    for r in (0.0, 0.15, 0.30, 0.45):
        ok = 0
        for _ in range(300):
            xs = [rnd.gauss(0, 1) for _ in range(n_days)]
            ysim = [sd_y * (r * x + math.sqrt(1 - r * r) * rnd.gauss(0, 1)) for x in xs]
            ok += frozen_rule(xs, ysim, one_leg, rnd)[1]
        row.append(f"r={r:.2f}: {ok/300:.2f}")
    print(f"  n={n_days:>3} weekdays  pass rate  " + "  ".join(row))
print("  (r = 0 row is the false-positive rate of the frozen rule; the r = 0.15 to 0.30 rows are what it can and cannot see)")
