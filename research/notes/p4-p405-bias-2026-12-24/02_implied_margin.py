"""What margin over smoothed wholesale diesel do the ACTUAL settled AAA diesel prints imply, using the bot's own target() (EMA, tau 6 d)?
Prints: research/notes/p4-aaa-history-2026-12-22/diesel_prints.csv (through 12-21, finalized `result` brackets) + settled.json (12-22, 12-23) via the bot's brackets().
Wholesale: KXDIESELFUTURE hourly candles (data/cache/perp_candles.json, from 2026-12-10 16:00Z; close stamped t+3600) stitched to the 30-min bars (data/meta/perp_bars.json,
from 12-19 23:30Z) exactly as ctx.perp_hist(res='hourly') does, only values at or before the print time are used (no look-ahead).
CAVEAT: the EMA starts at the first candle (12-10), so early obs carry warm-up bias; sensitivity is printed.  Read-only."""
import csv, json, sys, math, statistics
sys.path.insert(0, "/home/claude/kalshi-capital/research/notes/p4-live-bot-audit-2026-12-23")
from common import *
from engine.sdk import mean, stdev
OUT = pathlib.Path(__file__).resolve().parent
HIST = ROOT / "research/notes/p4-aaa-history-2026-12-22/diesel_prints.csv"

cand = [(c[0] + 3600.0, c[4]) for c in CANDLES["KXDIESELFUTURE"] if c[4] is not None]
pb = json.load(open(ROOT / "data/meta/perp_bars.json"))["KXDIESELFUTURE"]
bars_live = [(b[0], b[1]) for b in pb]
j0 = bars_live[0][0]
stitched = [x for x in cand if x[0] < j0] + bars_live
print("diesel perp series: candles %s -> %s (%d), bars %s -> %s (%d), stitched %d points" % (T(cand[0][0]), T(cand[-1][0]), len(cand), T(bars_live[0][0]), T(bars_live[-1][0]), len(bars_live), len(stitched)))
near = [x for x in cand if abs(x[0] - j0) < 4000]
print("junction: candle closes near the first bar:", [(T(t), v) for t, v in near], " first bar mid", bars_live[0])

bot = DM.DieselPassThroughM2({})
off = 17999.0
# print table
pr = {}
for r in csv.DictReader(open(HIST)):
    d = datetime.datetime.strptime(r["date"], "%Y-%m-%d").replace(tzinfo=UTC).timestamp()
    pr[d] = (float(r["mid"]), "csv")
sett = json.load(open(ROOT / "data/meta/settled.json"))
class C0: pass
c0 = C0(); c0.settled = {k: v[0] for k, v in sett.items()}
for d, (lo, hi) in bot.brackets(c0).items():
    pr[d] = (0.5 * (lo + hi), "settled.json")     # overrides csv where both exist (identical on 12-21)
mem_off = json.load(open(ROOT / "data/accounts/P4-05.json"))["mem"]["off"]
print("bot's own off (close - civil midnight) from live memory:", mem_off)
off = mem_off

def target_at(series, t, tau=6.0):
    b = DM.DieselPassThroughM2({"tau_days": tau})
    return b.target([x for x in series if x[0] <= t], t, t)

def obs_series(series, tau=6.0, dmin="12-12"):
    out = []
    for d in sorted(pr):
        if T(d, "%m-%d") < dmin: continue
        t = d + off
        if not [x for x in series if x[0] <= t]: continue
        tg = target_at(series, t, tau)
        out.append((T(d, "%m-%d"), pr[d][0], tg, pr[d][0] - tg))
    return out

print("\nprint, smoothed wholesale (tau 6), implied margin = print - target:")
S = obs_series(stitched)
for d, pv, tg, o in S: print(f"  {d}  print {pv:.4f}  target {tg:.4f}  margin {o:.4f}")
# warm-up sensitivity: same prints, series that starts later
print("\nwarm-up sensitivity (margin at 12-21..12-23 when the EMA starts at different dates):")
for lab, t_start in (("12-10 16:00 (all candles)", 0), ("12-14 00:00", datetime.datetime(2026, 12, 14, tzinfo=UTC).timestamp()), ("12-17 00:00", datetime.datetime(2026, 12, 17, tzinfo=UTC).timestamp()), ("12-19 23:30 (bot's live start)", j0)):
    ser = [x for x in stitched if x[0] >= t_start]
    o = {d: m for d, _p, _t, m in obs_series(ser, dmin="12-21")}
    print(f"  EMA starts {lab:32s}", {k: round(v, 4) for k, v in o.items()})
# e0 stress: add a fake point 10c above/below the first candle one week earlier -> effect on 12-23 obs
for shift in (-0.10, +0.10):
    ser = [(stitched[0][0] - 7 * 86400.0, stitched[0][1] + shift)] + stitched
    o = {d: m for d, _p, _t, m in obs_series(ser, dmin="12-21")}
    print(f"  EMA e0 {shift:+.2f} a week before 12-10:", {k: round(v, 4) for k, v in o.items()})
# margin summary windows
def summ(lbl, rows):
    v = [x[3] for x in rows]
    if v: print(f"  {lbl:34s} n={len(v):2d} median {statistics.median(v):.4f} mean {mean(v):.4f} sd {stdev(v):.4f} min {min(v):.4f} max {max(v):.4f}")
print("\nimplied-margin summaries (tau 6):")
summ("seated-bot book (12-21..12-23)", [x for x in S if x[0] >= "12-21"])
summ("12-12..12-20 (pre-seating, public)", [x for x in S if x[0] <= "12-20"])
summ("12-17..12-20 (pre-seating, 7+ d warm-up)", [x for x in S if "12-17" <= x[0] <= "12-20"])
summ("12-12..12-23 all", S)
# tau sensitivity of margin dispersion (in-sample description, NOT a fit to deploy)
print("\nmargin dispersion by EMA tau (12-17..12-23, 7 prints; descriptive, in-sample, tiny n):")
for tau in (1.0, 2.0, 3.0, 4.0, 6.0, 8.0):
    o = [x[3] for x in obs_series(stitched, tau, "12-17")]
    print(f"  tau {tau:3.0f}d: margin median {statistics.median(o):.4f} sd {stdev(o):.4f} first {o[0]:.3f} last {o[-1]:.3f} trend/day {((o[-1]-o[0])/(len(o)-1))*100:+.2f}c")
spot = [(T(d, '%m-%d'), pr[d][0], pr[d][0] - [x for x in stitched if x[0] <= d + off][-1][1]) for d in sorted(pr) if T(d, '%m-%d') >= '12-17']
print("margin over SPOT perp mid at the print time (tau->0):", [(a, round(c, 4)) for a, b, c in spot])
json.dump({"S": S, "pr": {T(d, "%m-%d"): v for d, v in pr.items()}}, open(OUT / "02_implied_margin.json", "w"), indent=1)
