"""Smallest guards as in-memory patches of the two strategy sources (nothing under strategies/ is touched; nothing is applied).
Writes guard_proposal.diff (unified diffs against the files as they are today) and replays every ledger frame with the patched classes."""
import copy, difflib, json, types
from h import *

SRC6 = (ROOT / "strategies/p4_fuel/p4_gas_ladder_drift.py").read_text()
SRC5 = (ROOT / "strategies/p4_fuel/p4_diesel_passthrough_m2.py").read_text()

# ---- P4-06: lookups that land in the frozen stretch of a closed perp -> None ('no_bars' for that event only)
P6_HELPER = '''def frozen_after(ctx, max_h=6.0):
    """ts from which the wholesale curve is a flat copy of a closed perp (only once that has lasted more than max_h hours), else None.
    A closed perp keeps a quote, the engine keeps writing flat bars and the live ref is appended at ctx.now, so bar age never shows it."""
    q = ctx.perp(WHOLESALE)
    if not q or q.open:
        return None
    ser = [ctx.perp_hist(WHOLESALE, field=f, res="bars") for f in ("mid", "ref")]
    n = min(len(s) for s in ser)
    k = n - 1
    while k > 0 and all(s[k - 1][1] == s[n - 1][1] for s in ser):
        k -= 1
    t0 = ser[0][k][0]
    return t0 if ctx.now - t0 > max_h * 3600.0 else None


'''
P6 = SRC6.replace("def wholesale_curve(ctx):", P6_HELPER + "def wholesale_curve(ctx):", 1)
P6 = P6.replace("    return [t for t, _v in pts], [v for _t, v in pts], len(bars)\n",
                "    return [t for t, _v in pts], [v for _t, v in pts], len(bars), frozen_after(ctx)\n", 1)
P6 = P6.replace("""        w = level_at(curve, day_ts(day) - p.lag_days * 86400.0)
        if w is None:
            return None
        tgt = w + margin""", """        lk = day_ts(day) - p.lag_days * 86400.0
        if curve[3] is not None and lk > curve[3]:
            return None                       # this day's lagged wholesale is read from the frozen stretch of a closed perp
        w = level_at(curve, lk)
        if w is None:
            return None
        tgt = w + margin""", 1)
assert P6.count("frozen_after(") == 2 and "curve[3] is not None" in P6 and "lk > curve[3]" in P6

# ---- P4-05: no new entries while the diesel perp is closed (exits untouched)
P5 = SRC5.replace("""usable = anchor is not None and abs(mu - anchor) <= self.p.max_gap and 900 < settle - ctx.now <= span * 86400.0""",
                  """usable = anchor is not None and abs(mu - anchor) <= self.p.max_gap and 900 < settle - ctx.now <= span * 86400.0 and ctx.perp("KXDIESELFUTURE").open""", 1)
assert P5 != SRC5

with open("guard_proposal.diff", "w") as fh:
    for name, a, b in (("strategies/p4_fuel/p4_gas_ladder_drift.py", SRC6, P6), ("strategies/p4_fuel/p4_diesel_passthrough_m2.py", SRC5, P5)):
        fh.writelines(difflib.unified_diff(a.splitlines(True), b.splitlines(True), "a/" + name, "b/" + name, n=2))
print(open("guard_proposal.diff").read())


def load(src, name):
    m = types.ModuleType(name)
    m.__file__ = name
    exec(compile(src, name, "exec"), m.__dict__)
    return m


G2, D2 = load(P6, "guarded_gas"), load(P5, "guarded_diesel")
frames = load_frames()
N = len(frames) - 1

print("== replay of every frame: baseline class vs guarded class (same memory path, live book, margin schedule for P4-06)")
f6 = fills_of("P4-06")
i0 = next(i for i, f in enumerate(frames) if f["ts"] >= ACC6["born"])
ra, rb = Rep(G.GasLadderDrift, "P4-06", f6, 1250.0), Rep(G2.GasLadderDrift, "P4-06", f6, 1250.0)
diff6 = []
for i in range(i0, len(frames)):
    sig = []
    for rep in (ra, rb):
        _b, ctx = rep.step(frames, i, params={"margin": margin_at(frames[i]["ts"])})
        sig.append((rep.mem["cnt"]["gate"], rep.mem["cnt"]["ev"], rep.mem["cnt"]["anchor"], rep.mem["last"], [(o["inst"], o["qty"], o["limit"], o["side"]) for o in ctx.orders]))
    if sig[0] != sig[1]:
        diff6.append(frames[i]["tick"])
print(f"P4-06: ticks {frames[i0]['tick']}..{frames[-1]['tick']} compared: {len(frames) - i0}; ticks where gate/ev/anchor/last/orders differ: {diff6 or 'none'}; counters equal at the end: {ra.mem['fn'] == rb.mem['fn'] and ra.mem['efn'] == rb.mem['efn']}")

f5 = fills_of("P4-05")
j0 = next(i for i, f in enumerate(frames) if f["ts"] >= ACC5["born"] - 1)
for label, book in (("live book", True), ("empty book", False)):
    ra5, rb5 = Rep(DM.DieselPassThroughM2, "P4-05", f5, 5000.0), Rep(D2.DieselPassThroughM2, "P4-05", f5, 5000.0)
    ev5, closed_ticks = [], 0
    for i in range(j0, len(frames)):
        kw = {} if book else {"positions": {}, "cash": 5000.0}
        sig = []
        for rep in (ra5, rb5):
            _b, ctx = rep.step(frames, i, **kw)
            sig.append([(o["inst"], o["qty"], o["limit"], o["side"]) for o in ctx.orders])
        closed_ticks += not frames[i]["perps"]["P:KXDIESELFUTURE"].get("open")
        if sig[0] != sig[1]:
            ev5.append((frames[i]["tick"], len(sig[0]), len(sig[1])))
    print(f"P4-05 {label}: ticks {frames[j0]['tick']}..233 compared ({closed_ticks} with the diesel perp closed); ticks where orders differ (tick, n_baseline, n_guarded): {ev5 or 'none'}")

print("\n== is the P4-06 guard live at tick 233? and when? (freeze 12-24 18:30 bar; max_h 6)")
rep = Rep(G2.GasLadderDrift, "P4-06", f6, 1250.0)
ctx = rep.ctx_at(frames, N, positions={}, cash=1250.0)
print(f" tick 233 ({T(ctx.now)}): frozen_after = {G2.frozen_after(ctx)} (closed {(ctx.now - 1798137989) / 3600:.1f} h < 6 h -> inactive, so ticks 226..233 are identical to baseline)")
bot = G2.GasLadderDrift({"margin": 0.75})
d0 = datetime.date(2026, 12, 25).toordinal()
for adv_h in (3.0, 6.0, 30.0, 54.0):
    ctx2 = rep.ctx_at(frames, N, positions={}, cash=1250.0)
    ctx2.now = ctx.now + adv_h * 3600
    fa = G2.frozen_after(ctx2)
    curve = G2.wholesale_curve(ctx2)
    row = []
    for d1 in ("2026-12-28", "2026-12-30", "2026-12-31", "2027-01-04"):
        r = G2.carry_forward(3.3481, d0, datetime.date.fromisoformat(d1).toordinal(), curve, bot.p, 0.75)
        row.append((d1[5:], None if r is None else round(r[0], 4)))
    print(f" clock +{adv_h:4.1f} h ({T(ctx2.now)}): frozen_after={None if fa is None else T(fa)}; carry_forward centre by event day (None => 'no_bars' for that event): {row}")
print(" (the tape-free helper reads the 30-day bar store, so a 48-h weekend closure is seen in full; ledger precedent: 46 flat closed bars 12-19 23:30..12-20 22:30)")
