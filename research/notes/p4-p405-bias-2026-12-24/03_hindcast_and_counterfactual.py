"""(b) counterfactual margins on the same live frames and (c) one-step scoring on settled prints.  Read-only, no look-ahead:
every forecast for print d uses only bars <= the previous print's origin time and obs of prints <= d-1.
Section A  counterfactual margin_prior on the 116 live frames (the bot run with different margin_prior; min_err=0 hypothetical as in 01).
Section B  one-step hindcast scored on the settled prints, three views:
   B1 the bot as seated (its own bars from 12-19 23:30): model_errors on its live print book (what the bot itself can score: D22, D23).
   B2 same model on the candle-stitched wholesale series (12-10..), PIT margin (prior 1.70 w3 + obs of earlier prints), D13..D23. Warm-up/in-sample caveats printed.
   B3 benchmarks on the same prints: persistence, last-change momentum, and the recorded D-ladder crossing at the last frame before close (D21..D23)."""
import csv, json, sys, math, statistics
sys.path.insert(0, "/home/claude/kalshi-capital/research/notes/p4-live-bot-audit-2026-12-23")
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent)) if False else None
from common import *
from engine.sdk import mean, stdev
OUT = pathlib.Path(__file__).resolve().parent
frames = load_frames()
live = json.load(open(ROOT / "data/accounts/P4-05.json"))
start = next(i for i, f in enumerate(frames) if f["ts"] >= live["born"] - 1)

# ---------------- A: counterfactual margin_prior on the same frames
def run(params):
    bot = DM.DieselPassThroughM2(dict({"min_err": 0}, **params)); mem = {}; res = []
    for i in range(start, len(frames)):
        f = frames[i]
        ctx = Ctx(frames, i, mem, {}, equity=5000.0, cash=5000.0, settled=settled_at(f["ts"]))
        bot.on_tick(ctx)
        bars = ctx.perp_hist("KXDIESELFUTURE", res="bars", und=True)
        ws = {}
        for m in ctx.markets:
            if m.series == "KXDIESELW" and m.close and m.strike and m.strike.get("floor") is not None: ws.setdefault(m.event, []).append(m)
        if not ws or len(bars) < 48 or not mem.get("prints"): continue
        ev = min(ws, key=lambda e: ws[e][0].close); ms = ws[ev]
        wc = bot.ladder_centre([(m.strike["floor"], m) for m in ms]); cen = bot.centre(ctx, mem["prints"], bars, ms[0].close)
        if wc is None or cen is None: continue
        res.append((T(f["ts"]), cen[0], wc, 100 * (cen[0] - wc), bot.retail_margin(mem["prints"])[0]))
    return res

print("A. counterfactual margin_prior (prior_w 3 unchanged) on the same live frames; gap = model centre - W-28 ladder crossing (c)")
print("   settled-print obs on the bot's own series (bot memory): 1.6595 (D21), 1.6560 (D22), 1.6333 (D23); median 1.656, mean 1.6496")
tab = {}
for x in (1.70, 1.656, 1.633, 1.60, 1.55, 1.50, 1.43, 1.30, 1.00):
    r = run({"margin_prior": x}); g = [a[3] for a in r]
    tab[x] = r
    last = r[-1]
    print(f"   margin_prior {x:.3f}: frames {len(g)}  gap mean {mean(g):6.2f}  min {min(g):6.2f}  max {max(g):6.2f}  frames with |gap|<=5.0c: {sum(abs(v) <= 5.0 for v in g):3d}  last frame ({last[0]}) gap {last[3]:.2f}c, learned margin {last[4]:.4f}")
base = tab[1.70]
print("   effect of the prior on the last frame: d(centre)/d(margin_prior) = %.3f per 1.00  (so 1.70 -> 1.656 moves the centre %.2fc)" % ((tab[1.656][-1][1] - tab[1.70][-1][1]) / (1.656 - 1.70), 100 * (tab[1.656][-1][1] - tab[1.70][-1][1])))
print("   margin_prior needed so the gap is <=5.0c on every frame: ", end="")
lo = [x for x in (1.70, 1.656, 1.633, 1.60, 1.55, 1.50, 1.43, 1.30, 1.00) if all(a[3] <= 5.0 for a in tab[x])]
print(lo[0] if lo else "none above 1.00 in the grid", " (observed margins never below 1.60 over spot or 1.63 on the bot's series)")
print("   frames since 12-23 13:41 (min_err satisfied, i.e. live-tradable frames) with gap <= 5.0c, by prior:", {x: sum(1 for a in tab[x] if a[0] >= '12-23 13:41' and a[3] <= 5.0) for x in tab}, "of", sum(1 for a in base if a[0] >= '12-23 13:41'))

# ---------------- B: one-step hindcast
bot = DM.DieselPassThroughM2({})
mem = {}
for i in range(start, len(frames)):
    c = Ctx(frames, i, mem, {}, equity=5000.0, cash=5000.0, settled=settled_at(frames[i]["ts"])); bot.on_tick(c)
ctx = Ctx(frames, len(frames) - 1, mem, {}, equity=5000.0, cash=5000.0, settled=settled_at(frames[-1]["ts"]))
bars = ctx.perp_hist("KXDIESELFUTURE", res="bars", und=True)
book = mem["prints"]; mg, msd = bot.retail_margin(book)
errs = bot.model_errors(ctx, book, bars, mg)
keys = sorted(book, key=float)
print("\nB1. the bot as seated: one-step hindcast errors (actual - forecast) on its own book, margin used %.4f" % mg)
for (a, b), (e, g) in zip(zip(keys, keys[1:]), errs):
    print(f"   {T(float(b), '%m-%d')}: previous print {book[a][0]:.4f} -> print {book[b][0]:.4f} (change {100*(book[b][0]-book[a][0]):+.2f}c), error {100*e:+.2f}c over {g:.0f} day(s)")
print(f"   n = {len(errs)} (D21 has no earlier print in the bot's book, so it cannot be hindcast by the bot); mean error {100*mean([e for e,_ in errs]):+.2f}c, RMSE {100*math.sqrt(mean([e*e for e,_ in errs])):.2f}c; the bot's own correction term is {100*0.5*mean([e/g for e,g in errs])*3:+.2f}c at 3 days")

# B2 stitched series
cand = [(c[0] + 3600.0, c[4]) for c in CANDLES["KXDIESELFUTURE"] if c[4] is not None]
pb = json.load(open(ROOT / "data/meta/perp_bars.json"))["KXDIESELFUTURE"]
bl = [(b[0], b[1]) for b in pb]; st = [x for x in cand if x[0] < bl[0][0]] + bl
off = json.load(open(ROOT / "data/accounts/P4-05.json"))["mem"]["off"]
pr = {}
for r in csv.DictReader(open(ROOT / "research/notes/p4-aaa-history-2026-12-22/diesel_prints.csv")):
    pr[datetime.datetime.strptime(r["date"], "%Y-%m-%d").replace(tzinfo=UTC).timestamp()] = float(r["mid"])
class C0: pass
c0 = C0(); c0.settled = settled_at(1e12)
for d, (lo_, hi_) in bot.brackets(c0).items(): pr[d] = 0.5 * (lo_ + hi_)
days = sorted(pr)
def tgt(series, t, settle=None):
    return bot.target([x for x in series if x[0] <= t], t, settle if settle is not None else t)
def pit_rows(series, mgfix=None):
    out = []
    for k in range(1, len(days)):
        d, dp = days[k], days[k - 1]
        if T(d, "%m-%d") < "12-13": continue
        t0, t1 = dp + off, d + off
        bk = {}
        for e in days:
            if T(e, "%m-%d") >= "12-12" and e <= dp:       # obs only from prints already published at the forecast origin's day
                tg_e = tgt(series, e + off)
                bk[str(int(e))] = [pr[e], 0.005, pr[e] - tg_e]
        mgp, _ = bot.retail_margin(bk) if bk else (bot.p.margin_prior, 0.08)
        if mgfix is not None: mgp = mgfix
        tg = tgt(series, t0, t1)
        gap = (d - dp) / 86400.0
        f = bot.reach(pr[dp], tg + mgp, gap)
        out.append((T(d, "%m-%d"), pr[dp], pr[d], f, mgp, len(bk)))
    return out
R2 = pit_rows(st)
print("\nB2. same model, candle-stitched wholesale (12-10 start), point-in-time margin (prior 1.70, weight 3, obs of earlier prints only)")
print("   date  prev    actual   forecast  margin  n_obs  error(c)  persistence_err(c)  momentum_err(c)")
mom = None
rows2 = []
for k, (d, pp, a, f, mgp, n) in enumerate(R2):
    prev2 = [x for x in R2 if x[0] < d]
    mo = pp + (pp - prev2[-1][1]) if prev2 else None
    rows2.append((d, 100 * (a - f), 100 * (a - pp), None if mo is None else 100 * (a - mo)))
    print(f"   {d}  {pp:.4f}  {a:.4f}  {f:.4f}  {mgp:.3f}  {n:2d}   {100*(a-f):+6.2f}   {100*(a-pp):+6.2f}   " + ("" if mo is None else f"{100*(a-mo):+6.2f}"))
def sm(lbl, v):
    v = [x for x in v if x is not None]
    print(f"   {lbl:34s} n={len(v)}  mean {mean(v):+.2f}c  MAE {mean([abs(x) for x in v]):.2f}c  RMSE {math.sqrt(mean([x*x for x in v])):.2f}c  same-sign-as-model-over-forecast (error<0): {sum(x<0 for x in v)} of {len(v)}")
sm("model, all 12-13..12-23", [r[1] for r in rows2]); sm("persistence", [r[2] for r in rows2]); sm("momentum", [r[3] for r in rows2])
sub = [r for r in rows2 if r[0] >= "12-20"]
sm("model, 12-20..12-23 (post-warm-up)", [r[1] for r in sub]); sm("persistence same dates", [r[2] for r in sub])
sub = [r for r in rows2 if r[0] >= "12-21"]
sm("model D21,D22,D23 (stitched series)", [r[1] for r in sub]); sm("persistence D21..D23", [r[2] for r in sub])
# model with margin fixed to the stitched series' own implied margin 12-17..12-20 median? (descriptive)
# B3 D-ladder crossing at last frame before close
print("\nB3. the recorded daily ladder's own error: 0.5 crossing at the last frame before each close vs the print")
for evd, label in (("21", "D21"), ("22", "D22"), ("23", "D23")):
    best = None
    for f in frames:
        ms = [m for m in f["markets"] if m.series == "KXDIESELD" and m.event.endswith("26DEC" + evd) and m.close and m.close - f["ts"] > 0]
        if ms:
            c = bot.ladder_centre([(m.strike["floor"], m) for m in ms])
            if c is not None: best = (f["ts"], c, ms[0].close)
    d = datetime.datetime(2026, 12, int(evd), tzinfo=UTC).timestamp()
    if best: print(f"   {label}: last frame {T(best[0])} ({(best[2]-best[0])/60:.0f} min before close) crossing {best[1]:.4f} vs print {pr[d]:.4f}: error {100*(pr[d]-best[1]):+.2f}c")
# fixed-margin sensitivity of the one-step errors (descriptive; in-sample, one falling regime)
print("\nB4. one-step hindcast error (actual - forecast, cents) if the margin were FIXED (no prior, no learning): descriptive, NOT a fit to deploy")
print("   margin | own-series D22,D23 errors (n=2) mean | stitched-series 12-13..12-23 (n=11) mean, MAE | stitched 12-20..12-23 (n=4) mean")
for mfix in (1.80, 1.70, 1.656, 1.60, 1.55, 1.50, 1.43, 1.30):
    e1 = [100 * e for e, _g in bot.model_errors(ctx, book, bars, mfix)]
    r2 = pit_rows(st, mfix); e2 = [100 * (a - f) for _d, _p, a, f, _m, _n in r2]; e3 = [100 * (a - f) for d_, _p, a, f, _m, _n in r2 if d_ >= "12-20"]
    print(f"   {mfix:5.3f} | {mean(e1):+6.2f} ({e1[0]:+.2f},{e1[1]:+.2f}) | {mean(e2):+6.2f}, {mean([abs(x) for x in e2]):.2f} | {mean(e3):+6.2f}")
json.dump({"A": {str(k): v for k, v in tab.items()}, "B1": errs, "B2": R2}, open(OUT / "03_hindcast_and_counterfactual.json", "w"), indent=1)
