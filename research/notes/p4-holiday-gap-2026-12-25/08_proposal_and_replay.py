"""Task 4: the minimal PROPOSAL diffs (nothing under strategies/ is touched; nothing is applied) and a replay of every ledger frame with the patched classes
(exec'd in memory from the patched source) against the real classes, same memory path, margin 0.75 / 0.93, live and flat book.

P4-06 mutant 'm1' (one change, one condition in on_tick): the freshness guard `ctx.now - curve[0][-1] <= max_bar_age_h` is vacuous because wholesale_curve appends the live ref at
ctx.now; measure it on the newest OPEN, non-stale bar of the engine's own history instead (ctx.perp_hist(..., res='bars', open_only=True)).  The curve itself (what every lookup reads)
is NOT changed, so every frame with the perp open replays identically.
P4-05 mutant 'm3' (optional, one clause): no new entries while the diesel perp is closed (exits untouched)."""
import copy, difflib, pathlib, sys, types
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from h import *

NOTES = ROOT / "research" / "notes"
SRC6 = (ROOT / "strategies/p4_fuel/p4_gas_ladder_drift.py").read_text()
SRC5 = (ROOT / "strategies/p4_fuel/p4_diesel_passthrough_m2.py").read_text()

OLD6 = "        if curve[0] and ctx.now - curve[0][-1] <= p.max_bar_age_h * 3600.0:\n"
NEW6 = ("        fresh = ctx.perp_hist(WHOLESALE, res=\"bars\", open_only=True)       # newest OPEN, non-stale bar; curve[0][-1] is ctx.now whenever a ref is quoted\n"
        "        if curve[0] and fresh and ctx.now - fresh[-1][0] <= p.max_bar_age_h * 3600.0:\n")
assert SRC6.count(OLD6) == 1
P6 = SRC6.replace(OLD6, NEW6, 1)
OLD5 = "usable = anchor is not None and abs(mu - anchor) <= self.p.max_gap and 900 < settle - ctx.now <= span * 86400.0\n"
NEW5 = "usable = anchor is not None and abs(mu - anchor) <= self.p.max_gap and 900 < settle - ctx.now <= span * 86400.0 and ctx.perp(\"KXDIESELFUTURE\").open\n"
assert SRC5.count(OLD5) == 1
P5 = SRC5.replace(OLD5, NEW5, 1)


def write_diff(name, a_rel, b_rel, a, b, head):
    lines = list(difflib.unified_diff(a.splitlines(True), b.splitlines(True), "a/" + a_rel, "b/" + b_rel, n=2))
    (NOTES / name).write_text(head + "".join(lines))
    return "".join(lines)


H6 = ("# PROPOSAL (not applied): P4-06 mutant m1, ONE change = 'the wholesale freshness guard measures the newest OPEN bar'.\n"
      "# Seat path (not mine to run): cp strategies/p4_fuel/p4_gas_ladder_drift.py strategies/p4_fuel/p4_gas_ladder_drift_m1.py; patch -p1 the +/- lines of the single hunk onto the copy;\n"
      "# python3 scripts/admit.py strategies/p4_fuel/p4_gas_ladder_drift_m1.py --parent P4-06 ; then scripts/new_bot.py --parent P4-06 by the PM.  Note: the diff header names the _m1 file.\n")
H5 = ("# PROPOSAL (not applied, low value: P4-05 is paused and slated for retirement after the 12-28 print): P4-05 mutant m3, ONE change = 'no new entries while the diesel perp is closed'.\n"
      "# parent chain P4-02 -> P4-04 -> P4-05 -> m3; same seat path as the P4-06 proposal with --parent P4-05.\n")
d6 = write_diff("p4-holiday-gap-2026-12-25-proposal-p406-m1.diff", "strategies/p4_fuel/p4_gas_ladder_drift.py", "strategies/p4_fuel/p4_gas_ladder_drift_m1.py", SRC6, P6, H6)
d5 = write_diff("p4-holiday-gap-2026-12-25-proposal-p405-m3.diff", "strategies/p4_fuel/p4_diesel_passthrough_m2.py", "strategies/p4_fuel/p4_diesel_passthrough_m3.py", SRC5, P5, H5)
print(d6, d5, sep="\n")
(NOTES / "p4-holiday-gap-2026-12-25-p4_gas_ladder_drift_m1.py.txt").write_text(P6)       # the full proposed file as text (for the gate run in a scratch copy)
(NOTES / "p4-holiday-gap-2026-12-25-p4_diesel_passthrough_m3.py.txt").write_text(P5)


def load(src, name):
    m = types.ModuleType(name); m.__file__ = name
    exec(compile(src, name, "exec"), m.__dict__)
    return m
G2, D2 = load(P6, "gas_m1"), load(P5, "diesel_m3")
frames = load_frames()

print("== P4-06 m1 vs real class, every frame from seating (tick 95) to the newest; signature = (gate, per-event gate, anchor, last, orders, exits)")
f6 = fills_of("P4-06")
i0 = next(i for i, f in enumerate(frames) if f["ts"] >= ACC6["born"])
for label, flat in (("live book", False), ("flat book", True)):
    for m_after in (None, 0.93):
        ra, rb = Rep(G.GasLadderDrift, "P4-06", f6, 1250.0), Rep(G2.GasLadderDrift, "P4-06", f6, 1250.0)
        diff = []
        for i in range(i0, len(frames)):
            mg = margin_at(frames[i]["ts"]) if (m_after is None or frames[i]["ts"] < DAY1224) else m_after
            kw = {"positions": {}, "cash": 1250.0} if flat and frames[i]["ts"] >= DAY1224 else {}
            sig = []
            for rep in (ra, rb):
                _b, ctx = rep.step(frames, i, params={"margin": mg}, **kw)
                sig.append((rep.mem["cnt"]["gate"], tuple(sorted(rep.mem["cnt"]["ev"].items())), rep.mem["cnt"]["anchor"], str(rep.mem["last"]),
                            tuple((o["inst"], o["qty"], o["limit"], o["side"]) for o in ctx.orders)))
            if sig[0] != sig[1]:
                diff.append((frames[i]["tick"], T(frames[i]["ts"], "%H:%M"), sig[0][0], sig[1][0], len(sig[0][4]), len(sig[1][4])))
        print(f" {label}, margin {'schedule 0.75/0.93/0.75' if m_after is None else '0.93 from 12-24 00:00'}: ticks {frames[i0]['tick']}..{frames[-1]['tick']} compared {len(frames) - i0}; differing ticks (tick, time, gate real -> m1, n_orders real, n_orders m1): {diff or 'none'}")

print("\n== P4-05 m3 vs real class (un-paused), every frame from seating (tick 54)")
f5 = fills_of("P4-05")
j0 = next(i for i, f in enumerate(frames) if f["ts"] >= ACC5["born"] - 1)
for label, flat in (("live book", False), ("flat book", True)):
    ra, rb = Rep(DM.DieselPassThroughM2, "P4-05", f5, 5000.0), Rep(D2.DieselPassThroughM2, "P4-05", f5, 5000.0)
    diff = []
    for i in range(j0, len(frames)):
        kw = {"positions": {}, "cash": 5000.0} if flat and frames[i]["ts"] >= DAY1224 else {}
        sig = []
        for rep in (ra, rb):
            _b, ctx = rep.step(frames, i, **kw)
            sig.append(tuple((o["inst"], o["qty"], o["limit"], o["side"]) for o in ctx.orders))
        if sig[0] != sig[1]:
            diff.append((frames[i]["tick"], T(frames[i]["ts"], "%H:%M"), len(sig[0]), len(sig[1])))
    print(f" {label}: differing ticks (tick, time, n_orders real, n_orders m3): {diff or 'none'}")
