"""P4-05 (diesel M2) per-frame gap decomposition on EVERY recorded live frame since it was seated (born 2026-12-21 02:26Z).
Read-only: drives the REAL bot code (strategies/p4_fuel/p4_diesel_passthrough_m2.py) with the audit harness (research/notes/p4-live-bot-audit-2026-12-23/common.py).
Per frame: the bot's own print book (only prints in settled.json at that tick), margin, D-ladder crossing (bot.ladder_anchor), W-ladder 0.5 crossing
(bot.ladder_centre), the model centre (bot.centre with min_err=0 so the min_err gate does not hide it) and its decomposition; the counterfactual
margin that would have zeroed the gap. No later print is used for an earlier frame.  HYPOTHETICAL: min_err=0 (the live bot has min_err 2)."""
import json, sys, math, statistics
sys.path.insert(0, "/home/claude/kalshi-capital/research/notes/p4-live-bot-audit-2026-12-23")
from common import *
from engine.sdk import mean, stdev
OUT = pathlib.Path(__file__).resolve().parent

frames = load_frames()
live = json.load(open(ROOT / "data/accounts/P4-05.json"))
born = live["born"]
start = next(i for i, f in enumerate(frames) if f["ts"] >= born - 1)
bot = DM.DieselPassThroughM2({"min_err": 0})
p = bot.p
mem = {}

def centre_mg(ctx, book, bars, settle, mg_override=None):
    """Exact copy of bot.centre() returning the decomposition; mg_override replaces the learned margin (both in reach and in the hindcast errors)."""
    key = max(book, key=float); lvl, width, _o = book[key]
    t0 = float(key) + ctx.memory.get("off", 18000.0)
    anc = bot.ladder_anchor(ctx)
    start_src = "last_print"
    if anc is not None and anc[1] > t0 and anc[1] <= settle:
        lvl, t0, width = anc[0], anc[1], 0.005; start_src = "D_ladder"
    if ctx.now - t0 > p.max_age * 86400.0 or settle <= t0:
        return None
    mg, msd = bot.retail_margin(book)
    mg_learned = mg
    if mg_override is not None:
        mg = mg_override
    tg = bot.target(bars, ctx.now, settle)
    if tg is None:
        return None
    days = (settle - t0) / 86400.0
    base = bot.reach(lvl, tg + mg, days)
    errs = bot.model_errors(ctx, book, bars, mg)
    if len(errs) < p.min_err:
        return None
    rmse = math.sqrt(mean([e * e for e, _g in errs]))
    per_day = math.sqrt(mean([e * e / g for e, g in errs]))
    corr = 0.5 * mean([e / g for e, g in errs]) * min(days, 3.0)
    mu = base + corr
    return dict(mu=mu, base=base, corr=corr, lvl=lvl, tg=tg, mg=mg, mg_learned=mg_learned, days=days, n_errs=len(errs), rmse=rmse, start_src=start_src, t0=t0)

def solve_margin(ctx, book, bars, settle, target_mu, lo=0.8, hi=2.6):
    f = lambda m: centre_mg(ctx, book, bars, settle, m)["mu"] - target_mu
    if f(lo) > 0 or f(hi) < 0:
        return None
    for _ in range(60):
        mid = 0.5 * (lo + hi)
        if f(mid) < 0: lo = mid
        else: hi = mid
    return 0.5 * (lo + hi)

rows = []
for i in range(start, len(frames)):
    f = frames[i]
    ctx = Ctx(frames, i, mem, {}, equity=5000.0, cash=5000.0, settled=settled_at(f["ts"]))
    bot.on_tick(ctx)                                  # exact live plumbing: prints/watch/refresh
    bars = ctx.perp_hist("KXDIESELFUTURE", res="bars", und=True)
    book = mem.get("prints", {})
    row = {"i": i, "ts": f["ts"], "t": T(f["ts"]), "n_prints": len(book), "n_bars": len(bars)}
    anc = bot.ladder_anchor(ctx) if book or True else None
    row["D_cross"] = None if anc is None else round(anc[0], 4)
    row["D_close"] = None if anc is None else T(anc[1])
    ws = {}
    for m in ctx.markets:
        if m.series == "KXDIESELW" and m.close and m.strike and m.strike.get("floor") is not None:
            ws.setdefault(m.event, []).append(m)
    if not ws or len(bars) < 48 or not book:
        row["W"] = None; rows.append(row); continue
    ev = min(ws, key=lambda e: ws[e][0].close)       # nearest-closing weekly = W-28 after 12-21 04:59
    ms = ws[ev]; settle = ms[0].close
    wc = bot.ladder_centre([(m.strike["floor"], m) for m in ms])
    row.update({"W_event": ev[-9:], "W_cross": None if wc is None else round(wc, 4), "W_hours": round((settle - ctx.now) / 3600, 1)})
    cd = centre_mg(ctx, book, bars, settle)
    real = bot.centre(ctx, book, bars, settle)        # the bot's own method (min_err=0 variant)
    if cd is None or wc is None:
        row["W"] = None; rows.append(row); continue
    assert real is not None and abs(real[0] - cd["mu"]) < 1e-9, (row["t"], real, cd)   # decomposition == bot's own centre
    row.update({k: (round(v, 5) if isinstance(v, float) else v) for k, v in cd.items()})
    row["gap_c"] = round(100 * (cd["mu"] - wc), 3)
    row["gap_bare_c"] = round(100 * (cd["base"] - wc), 3)
    row["D_minus_W_c"] = None if anc is None else round(100 * (anc[0] - wc), 3)
    row["mu_minus_D_c"] = None if anc is None else round(100 * (cd["mu"] - anc[0]), 3)
    row["m_solve"] = solve_margin(ctx, book, bars, settle, wc)
    row["target_plus_margin"] = round(cd["tg"] + cd["mg"], 4)
    row["prior_share"] = round(p.prior_w / (len(book) + p.prior_w), 3)
    row["W"] = True
    rows.append(row)

w = [r for r in rows if r.get("W")]
g = [r["gap_c"] for r in w]
print(f"frames since seating: {len(rows)}  ({rows[0]['t']} -> {rows[-1]['t']});  frames with a model centre and a W crossing: {len(w)} ({w[0]['t']} -> {w[-1]['t']})")
print(f"first print available at {next(r['t'] for r in rows if r['n_prints']>=1)}; frames before it have NO model centre: {sum(1 for r in rows if r['n_prints']==0)}")
print("\n(a) gap = model centre - W-28 ladder crossing, cents")
print(f"  model centre ABOVE the W ladder on {sum(x>0 for x in g)} of {len(g)} frames")
print(f"  mean {mean(g):.2f}  median {statistics.median(g):.2f}  min {min(g):.2f} ({[r['t'] for r in w if r['gap_c']==min(g)][0]})  max {max(g):.2f} ({[r['t'] for r in w if r['gap_c']==max(g)][0]})  sd {stdev(g):.2f}")
tt = [(r["ts"] - w[0]["ts"]) / 86400.0 for r in w]
mt, mg_ = mean(tt), mean(g)
slope = sum((a - mt) * (b - mg_) for a, b in zip(tt, g)) / sum((a - mt) ** 2 for a in tt)
print(f"  OLS trend of the gap: {slope:+.2f} c/day (frames overlap, so descriptive only)")
byday = {}
for r in w: byday.setdefault(r["t"][:5], []).append(r)
print("  by UTC day: day, n, mean gap, mean model centre, mean W crossing, mean D crossing")
for d, rs in byday.items():
    print(f"    {d}  n={len(rs):2d}  gap {mean([x['gap_c'] for x in rs]):6.2f}  mu {mean([x['mu'] for x in rs]):.4f}  W {mean([x['W_cross'] for x in rs]):.4f}  D {mean([x['D_cross'] for x in rs if x['D_cross'] is not None] or [float('nan')]):.4f} (D crossing missing on {sum(x['D_cross'] is None for x in rs)} frames)")
wd = [r for r in w if r['D_cross'] is not None]
print("  decomposition on the %d frames with a D crossing (means): mu - D_cross = %.2fc ; D_cross - W_cross = %.2fc ; gap = %.2fc" % (len(wd), mean([r['mu_minus_D_c'] for r in wd]), mean([r['D_minus_W_c'] for r in wd]), mean([r['gap_c'] for r in wd])))
print("  hindcast-correction term (c) mean %.2f, min %.2f, max %.2f; start from D ladder on %d of %d frames" % (mean([100*r['corr'] for r in w]), min(100*r['corr'] for r in w), max(100*r['corr'] for r in w), sum(r['start_src']=='D_ladder' for r in w), len(w)))
print("\n(b) margin: learned (prior 1.70, prior_w 3) vs margin that would zero the gap on each frame")
for n in sorted({r['n_prints'] for r in w}):
    rs = [r for r in w if r['n_prints'] == n]
    ms_ = [r['m_solve'] for r in rs if r['m_solve'] is not None]
    print(f"  n_prints={n}: frames {len(rs)}, learned margin {mean([r['mg_learned'] for r in rs]):.4f} (prior weight {rs[0]['prior_share']:.2f}), margin needed to zero the gap: " + (f"mean {mean(ms_):.3f} min {min(ms_):.3f} max {max(ms_):.3f}" if ms_ else "none in [0.8,2.6]") + f"  ({len(ms_)} solvable)")
print("  last frame:", {k: w[-1].get(k) for k in ("t", "mu", "base", "corr", "lvl", "tg", "mg_learned", "days", "n_errs", "D_cross", "W_cross", "gap_c", "m_solve", "target_plus_margin")})
print("  live book prints (bot memory):", {k: [round(v[0], 4), round(v[2], 4)] for k, v in mem["prints"].items()})
json.dump({"rows": rows, "prints": mem["prints"]}, open(OUT / "01_gap_frames.json", "w"), indent=1, default=str)
with open(OUT / "01_gap_frames.csv", "w") as fh:
    cols = ["t", "n_prints", "n_errs", "D_cross", "W_cross", "mu", "base", "corr", "lvl", "tg", "mg_learned", "days", "gap_c", "gap_bare_c", "mu_minus_D_c", "D_minus_W_c", "m_solve"]
    fh.write(",".join(cols) + "\n")
    for r in w: fh.write(",".join("" if r.get(c) is None else str(r.get(c)) for c in cols) + "\n")
