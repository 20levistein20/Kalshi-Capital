"""Task 2 (P4-06): can a closed / stale RBOB input create an order or an exit, and does the mid-vs-ref bias (-7.39c from 12-25 00:00Z) reach the model centre?
Everything below calls the bot's own functions (wholesale_curve, carry_forward, survival) on the engine's Context at the newest frame (tick 239);
counterfactual shocks are what-ifs, not data."""
import bisect, copy, datetime, json, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from h import *

frames = load_frames()
N = len(frames) - 1
f6 = fills_of("P4-06")
iday = next(i for i, f in enumerate(frames) if f["ts"] >= DAY1224)
i0 = next(i for i, f in enumerate(frames) if f["ts"] >= ACC6["born"])
base = Rep(G.GasLadderDrift, "P4-06", f6, 1250.0)
for i in range(i0, N):
    base.step(frames, i, params={"margin": margin_at(frames[i]["ts"])})     # memory as of the frame before the newest (as the live bot would hold it)
bot = G.GasLadderDrift({"margin": 0.75})
p = bot.p


def ctx_new(**kw):
    rep = Rep(G.GasLadderDrift, "P4-06", f6, 1250.0)
    rep.mem = copy.deepcopy(base.mem)
    return rep, rep.ctx_at(frames, N, **kw)


rep, ctx = ctx_new()
evs = bot.open_events(ctx, {})
anch_ev = min((e["close"], ev) for ev, e in evs.items() if e["ser"] == G.DAILY)[1]
cx = G.crossing(evs[anch_ev]["rows"])
anchor = {"x": cx["x"], "day": evs[anch_ev]["day"]}
d0 = anchor["day"]
print(f"newest frame tick {frames[N]['tick']} {T(ctx.now)}Z; D-25 anchor (0.5 crossing) {anchor['x']:.4f}; anchor day {datetime.date.fromordinal(d0)}")
q = ctx.perp("KXRBOBFUTURE")
lob = last_open_bar_ts(ctx, "KXRBOBFUTURE")
print(f"RBOB quote: open={q.open} bid={q.bid} ask={q.ask} ref={q.ref} mark={q.mark} last={q.last}; mid={(q.bid+q.ask)/2:.4f} -> mid-ref {100*((q.bid+q.ask)/2-q.ref):+.2f}c; last open (non-stale) bar slot {T(lob)}Z, age {(ctx.now-lob)/3600:.1f} h; ctx.perp_ref_age = {ctx.perp_ref_age('KXRBOBFUTURE')}; quote next_close/next_open/ref_ts = {q.get('next_close')}/{q.get('next_open')}/{q.get('ref_ts')}")

# -------- 1. the freshness guard (on_tick: ctx.now - curve[0][-1] <= max_bar_age_h*3600)
curve = G.wholesale_curve(ctx)
print(f"\n== 1. guard `ctx.now - curve[0][-1] <= {p.max_bar_age_h} h` : curve last point = {T(curve[0][-1])} = ctx.now ({curve[0][-1] == ctx.now}), age {(ctx.now-curve[0][-1])/60:.1f} min; value {curve[1][-1]} = q.ref/cs ({q.ref/(q.cs or 1)}).")
print("   (wholesale_curve appends (ctx.now, live ref) whenever a ref is quoted, so the age is 0 at every tick; the guard cannot fire while a ref is quoted, open or closed.)")
print(f"   Real age of the newest OPEN bar: {(ctx.now-lob)/3600:.2f} h  > {p.max_bar_age_h} h: the guard WOULD have fired on it. Ledger store: open=0 bars of RBOB = {sum(1 for r in BARS_ALL['KXRBOBFUTURE'] if len(r)>4 and r[4]==0)} of {len(BARS_ALL['KXRBOBFUTURE'])}")

# -------- 2. which event days read the frozen part
print("\n== 2. lookups = day - 6 d (00:00Z), value read; 'frozen' = lookup ts at or after the last open bar slot (the curve forward-fills the last value)")
rows = []
for k in range(1, 16):
    d = datetime.date.fromordinal(d0 + k)
    lk = G.day_ts(d.toordinal()) - p.lag_days * 86400.0
    j = bisect.bisect_right(curve[0], lk) - 1
    froz = lk >= lob
    rows.append((d, lk, curve[1][j], froz))
    print(f"   event day {d}  lookup {T(lk)}  value {curve[1][j]:.4f}  point {T(curve[0][j])}  {'FROZEN (closed-perp value)' if froz else 'real'}")
print("   events listed in the newest frame: D-25 (anchor, closes 12-25 04:59Z), W-28, M-31 (monthly: P4-06 ignores). Only W-28 is judged (0 < day - anchor_day <= 10).")
w28 = [e for e in evs.values() if e["ser"] == G.WEEKLY][0]
print(f"   W-28 (day {datetime.date.fromordinal(w28['day'])}) needs days {datetime.date.fromordinal(d0+1)}..{datetime.date.fromordinal(w28['day'])} -> lookups {', '.join(T(G.day_ts(d)-p.lag_days*86400,'%m-%d') for d in range(d0+1, w28['day']+1))}: all before the 12-24 18:00Z last open slot -> frozen lookups: {sum(1 for d in range(d0+1, w28['day']+1) if G.day_ts(d)-p.lag_days*86400>=lob)}")

# -------- 3. centre sensitivity for W-28 and later days to a level change of the lookups
mem_last = rep.mem["last"]
print("\n== 3. centre vs wholesale level, bot's own carry_forward (margin 0.75 and 0.93; anchor as above)")
def centre(curve_, day, m):
    r = G.carry_forward(anchor["x"], d0, day, curve_, p, m)
    return None if r is None else r
def shifted(curve_, dv, only_after=None):
    return (curve_[0], [v + (dv if (only_after is None or t >= only_after) else 0.0) for t, v in zip(curve_[0], curve_[1])], curve_[2])
BIAS = (q.bid + q.ask) / 2 - q.ref                      # -0.0739 (the 12-25 00:00Z closed-book bid drop)
MEFF = {}
for pm in (0.75, 0.93):
    MEFF[pm] = G.margin_view(rep.mem["prt"], curve, G.GasLadderDrift({"margin": pm}).p)[0]       # effective margin (prior shrunk with the 3 prints), as the bot uses it
for m in (0.75, 0.93):
    m_param = m
    m = MEFF[m_param]
    print(f" margin param {m_param} (effective {m:.4f}):")
    print("   event day   centre(ref)   d(centre) per +1c wholesale    d(centre) if lookups read bar-mid (bias -7.39c) from the close on   d(centre) if ALL lookups were 7.39c lower")
    for d, lk, v, froz in rows[:10]:
        day = d.toordinal()
        c0 = centre(curve, day, m)
        c1 = centre(shifted(curve, 0.01), day, m)
        c2 = centre(shifted(curve, BIAS, only_after=lob), day, m)
        c3 = centre(shifted(curve, BIAS), day, m)
        tag = "(W-28)" if day == w28["day"] else ""
        print(f"   {d} {tag:7s} {c0[0]:.4f}    {100*(c1[0]-c0[0]):+.4f}c     {100*(c2[0]-c0[0]):+.3f}c     {100*(c3[0]-c0[0]):+.3f}c   (sens {c0[1]:.4f})")
need = mem_last["SW-26DEC28"][3]
print(f"  W-28 need = {100*need:.2f}c (min shift to act). Wholesale move in the lookups needed to turn the live +shift into a thesis-flip exit (YES legs held: shift <= -need):")
for m in (0.75, 0.93):
    c0, sens = centre(curve, w28["day"], MEFF[m])
    sh = c0 - G.crossing(w28["rows"])["x"]
    print(f"   margin {m}: shift {100*sh:+.2f}c -> centre must fall {100*(sh+need):.2f}c -> lookups {100*(sh+need)/sens:.1f}c lower (sens {sens:.4f}); the 3 W-28 lookups are 12-20/21/22 history, so no 12-24/25 perp event can move them")

# -------- 4. what-if replays through the engine: RBOB ref/mid +-10% from the close, and the bid drop alone
print("\n== 4. engine replay of the newest frame with what-if inputs (gate / W-28 centre / orders / exits); margin 0.75, live book")
def run(label, **kw):
    r2 = Rep(G.GasLadderDrift, "P4-06", f6, 1250.0)
    r2.mem = copy.deepcopy(base.mem)
    b, c = r2.step(frames, N, params={"margin": 0.75}, **kw)
    last = r2.mem["last"].get("SW-26DEC28")
    print(f"   {label:50s} gate {r2.mem['cnt']['gate']:12s} centre {last[0]:.5f} cross {last[1]:.4f} shift {100*last[2]:+.3f}c need {100*last[3]:.2f}c orders {[o['inst'][-8:] for o in c.orders if o['side']=='buy'] or '-'} exits {[o['inst'][-8:] for o in c.orders if o['side']=='sell'] or '-'}")
    return last[0]
c_base = run("as recorded")
CLOSE_SLOT = int(CLOSE_TS // 1800) * 1800
for fac in (0.90, 0.95, 1.05, 1.10):
    run(f"RBOB x{fac} from 12-24 18:30 (bars, tape, quote)", shock={"KXRBOBFUTURE": (CLOSE_SLOT, fac)})
run("RBOB closed-book bid 7.39c lower from 12-25 00:00 (as is)")
run("RBOB closed-book bid a further 30c lower", bid_drop={"KXRBOBFUTURE": (1798156800.0, 0.30)})
run("RBOB perp reopened: open=1 (quote only)", override={"P:KXRBOBFUTURE": {"open": 1}})
run("RBOB quote removed (ctx.perp None)", override={"P:KXRBOBFUTURE": {}})
