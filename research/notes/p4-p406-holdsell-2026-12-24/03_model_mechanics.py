"""(2b) Why the P4-06 centre for 12-28 moved so little: the bot's own carry_forward on the LATEST frame, step by step, with RBOB perturbations.
Real bot functions (G.carry_forward, G.wholesale_curve) on the real ctx of the 22:23Z frame; margins 0.75 / 0.93.
Perturbations only change what the replay ctx would have shown; nothing is read from after the frame."""
import json, pathlib, sys, copy
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from common import *
import datetime

frames, fills = C.frames_fills()
i = len(frames) - 1
fr = frames[i]
mem = {}
# warm the memory exactly as the validated harness does, so prints/margin are as live (margin used ~0.7547 at 0.75)
rows = H.run_gas(frames, fills, lambda ts: 0.75)
bot = G.GasLadderDrift({})
ctx = H.Ctx(frames, i, {}, {})
evs = bot.open_events(ctx, {})
dly = sorted((e["close"], ev) for ev, e in evs.items() if e["ser"] == G.DAILY and e["close"] > fr["ts"])
a = evs[dly[0][1]]
anchor_x = G.crossing(a["rows"])["x"]
anchor_day = a["day"]
w = evs[W28]
wx = G.crossing(w["rows"])["x"]
d28 = w["day"]
curve = G.wholesale_curve(ctx)
print(f"frame {T(fr['ts'])}Z  anchor event {dly[0][1]} crossing {anchor_x:.4f} (day {datetime.date.fromordinal(anchor_day)});  W-28 crossing {wx:.4f} (day {datetime.date.fromordinal(d28)})")
print(f"RBOB curve: {len(curve[0])} points, first {T(curve[0][0])} last {T(curve[0][-1])} value {curve[1][-1]:.4f}")
p = bot.p
print(f"params lag_days {p.lag_days} k_up {p.k_up} k_down {p.k_down}; margin used by the bot at 0.75 = {rows[-1]['margin_used']}")
mu_m = {}
for margin in (rows[-1]["margin_used"], 0.9304):
    res = G.carry_forward(anchor_x, anchor_day, d28, curve, p, margin)
    mu_m[margin] = res[0]
    print(f"\n--- carry_forward from the anchor, margin {margin} -> centre {res[0]:.4f} (drift {100*(res[0]-anchor_x):+.2f}c over {d28-anchor_day} days; centre-vs-margin sensitivity {res[1]:.3f}) ---")
    a_ = anchor_x
    print("day        lagged RBOB at (UTC)  RBOB    target=RBOB+m  k      step_c   level")
    for day in range(anchor_day + 1, d28 + 1):
        ts = G.day_ts(day) - p.lag_days * 86400.0
        wv = G.level_at(curve, ts)
        tgt = wv + margin
        k = p.k_up if tgt > a_ else p.k_down
        step = k * (tgt - a_)
        a_ += step
        j = [t for t in curve[0] if t <= ts][-1]
        print(f"{datetime.date.fromordinal(day)} {T(j)}Z        {wv:.4f}  {tgt:.4f}      {k:.3f} {100*step:+.3f}   {a_:.4f}")

m0 = rows[-1]["margin_used"]
base = mu_m[m0]
print(f"\n=== Perturbation 1: undo the RBOB fall of the last 25 h (12-23 17:27Z 2.4828 -> 12-24 18:17Z 2.4181 = -6.47c; bot bars) ===")
def shifted(curve, t_from, t_to, dc):
    ts, vs = curve[0], curve[1]
    return ts, [v + dc if (t_from <= t < t_to) else v for t, v in zip(ts, vs)], curve[2]
t_a = datetime.datetime(2026, 12, 23, 17, 27, tzinfo=UTC).timestamp()
for lbl, dc in (("RBOB fall undone (+6.47c on all points from 12-23 17:27Z)", 0.0647), ("RBOB fall doubled (-6.47c more)", -0.0647), ("RBOB 1 dollar lower from 12-23 17:27Z (scaling check)", -1.0)):
    cv = shifted(curve, t_a, 1e12, dc)
    mu = G.carry_forward(anchor_x, anchor_day, d28, cv, p, m0)[0]
    print(f"{lbl:62s} centre {mu:.4f}  change {100*(mu-base):+.3f}c")
print("=> the 6-day lag means the 12-28 target reads RBOB at 12-22 00:00Z; points after that never enter the 12-28 centre.")
print("Which lagged day enters which event (lag 6.0 d):")
for day in range(anchor_day + 1, anchor_day + 8):
    print(f"   event day {datetime.date.fromordinal(day)} reads RBOB at {T(G.day_ts(day) - p.lag_days*86400)}Z = {G.level_at(curve, G.day_ts(day) - p.lag_days*86400):.4f}")

print("\n=== Perturbation 2: the bot's own parameters moved inside its BANDS (lag 4..7 d; k_down; margin) ===")
print("lag_days  centre   change_c vs lag 6.0")
for lag in (7.0, 6.0, 5.0, 4.0, 3.0, 2.0, 0.0):
    pp = copy.copy(p); pp.lag_days = lag
    mu = G.carry_forward(anchor_x, anchor_day, d28, curve, pp, m0)[0]
    print(f"{lag:5.1f}     {mu:.4f}  {100*(mu-base):+.2f}")
print("(lag 4.0 is the lower edge of the BANDS; 2.0, 3.0 and 0.0 are outside the band and shown only as a bound on what 'no lag' would do)")
print("k_down  centre   change_c        (k_down band is not published; 0.022 is the bot's; others are counterfactuals)")
for kd in (0.022, 0.04, 0.08, 0.15, 0.30, 1.0):
    pp = copy.copy(p); pp.k_down = kd
    mu = G.carry_forward(anchor_x, anchor_day, d28, curve, pp, m0)[0]
    print(f"{kd:6.3f}  {mu:.4f}  {100*(mu-base):+.2f}")
print("\nlag_days 4.0 AND k_down 0.08 together (both counterfactual): ", end="")
pp = copy.copy(p); pp.lag_days = 4.0; pp.k_down = 0.08
print(f"{G.carry_forward(anchor_x, anchor_day, d28, curve, pp, m0)[0]:.4f}")

print("\n=== Equilibrium gap: where the model thinks retail 'should' be, and how fast it closes it ===")
for lag in (6.0, 4.0):
    wv = G.level_at(curve, G.day_ts(d28) - lag * 86400)
    print(f"RBOB at 12-28 minus {lag:.0f} d = {wv:.4f}; target {wv+m0:.4f} (margin {m0}); last print 3.3525 is {100*(3.3525-wv-m0):+.1f}c above target; k_down x gap = {100*p.k_down*(3.3525-wv-m0):+.2f}c/day pull")
print(f"model drift anchor->12-28 = {100*(base-anchor_x):+.2f}c over {d28-anchor_day} days = {100*(base-anchor_x)/(d28-anchor_day):+.3f}c/day;  ladder slope (W-28 - anchor)/days = {100*(wx-anchor_x)/(d28-anchor_day):+.3f}c/day")

print("\n=== Empirical lag check (descriptive, n tiny): AAA daily change vs RBOB 24 h change L days earlier (RBOB = hourly candle closes + bars at 00:00Z) ===")
pr, _ = load_prints()
mid = {d: sum(v) / 2 for d, v in pr.items()}
cv_t, cv_v = curve[0], curve[1]
def rb(d, lag):
    return G.level_at(curve, datetime.datetime(d.year, d.month, d.day, tzinfo=UTC).timestamp() - lag * 86400)
first = datetime.datetime.fromtimestamp(cv_t[0], UTC).date()
print(f"RBOB curve starts {first}; AAA changes use dates with both RBOB(d-L-1) and RBOB(d-L) on file")
for lag in range(0, 11):
    x, y = [], []
    for d in sorted(mid):
        dm = d - datetime.timedelta(1)
        if dm not in mid:
            continue
        a0, a1 = rb(dm, lag), rb(d, lag)
        t0 = datetime.datetime(dm.year, dm.month, dm.day, tzinfo=UTC).timestamp() - lag * 86400
        if a0 is None or a1 is None or t0 < cv_t[0] or d > datetime.date(2026, 12, 24):
            continue
        x.append(100 * (a1 - a0)); y.append(100 * (mid[d] - mid[dm]))
    n = len(x)
    if n < 6:
        continue
    mx, my = mean(x), mean(y)
    sxx = sum((v - mx) ** 2 for v in x); syy = sum((v - my) ** 2 for v in y)
    sxy = sum((a - mx) * (b - my) for a, b in zip(x, y))
    r = sxy / math.sqrt(sxx * syy)
    print(f"lag {lag:2d} d: n={n:2d} corr {r:+.2f}  OLS slope (AAA c per RBOB c) {sxy/sxx:+.3f}")
print("n shrinks from 13 to 6 as the lag grows (RBOB file starts 12-10); one falling stretch, few independent points: no lag is distinguished from another; this does NOT estimate the lag.")
json.dump({"anchor_x": anchor_x, "anchor_day": anchor_day, "w28_x": wx, "centre_075": mu_m[m0], "centre_093": mu_m[0.9304], "margin_075": m0},
          open(HERE / "03_model_mechanics.json", "w"), indent=1)
