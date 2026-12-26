"""Self-test of p3-natgasw-pooled-scorer-2026-12-26.py on SYNTHETIC fixtures only (hand-built frames and outcomes; no data/ is read).

  python3 -I research/notes/p3-natgasw-pooled-scorer-2026-12-26.selftest.py

Every check prints PASS or FAIL; the last line is the count. Exit status 1 if any check fails. Hand-computed expected values are in the comments.
"""
import importlib.util
import io
import math
import pathlib
import sys
from contextlib import redirect_stdout

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

spec = importlib.util.spec_from_file_location("scorer", HERE / "p3-natgasw-pooled-scorer-2026-12-26.py")
S = importlib.util.module_from_spec(spec)
spec.loader.exec_module(S)

import cell as CELL   # noqa: E402  (scripts/cell.py, read-only import: its fee and its collect/events_of are the reference)

N_PASS = N_FAIL = 0


def check(name, ok, detail=""):
    global N_PASS, N_FAIL
    if ok:
        N_PASS += 1
    else:
        N_FAIL += 1
    print(f"{'PASS' if ok else 'FAIL'}  {name}" + (f"   [{detail}]" if detail else ""))


def near(a, b, tol=0.006):
    return a is not None and b is not None and abs(a - b) <= tol


CLOSE = 1_800_000_000.0                      # an arbitrary close ts; fixtures are placed relative to it
H = 3600.0


def mk(id_, ev, yb, ya, series="KXNATGASW", close=CLOSE, ybs=100.0, yas=100.0, mult=1.0, typ="greater"):
    return {"id": id_, "series": series, "event": ev, "close": close, "strike": {"type": typ}, "yb": yb, "ya": ya,
            "ybs": ybs, "yas": yas, "fee": ["k", mult, 0]}


def frame(h_to_close, markets, close=CLOSE):
    return {"ts": close - h_to_close * H, "ok": True, "markets": markets}


# ------------------------------------------------------------------------------------------------ 1. fee arithmetic
print("== fee arithmetic ==")
# 100-lot taker fee = ceil_cent(0.07 * 100 * px * (1-px)) / 100 per contract. Hand values:
hand = [(0.50, 0.0175),    # 0.07*100*.25 = 1.75
        (0.86, 0.0085),    # 0.07*100*.86*.14 = 0.8428 -> 0.85
        (0.89, 0.0069),    # .07*100*.89*.11 = 0.6853 -> 0.69
        (0.81, 0.0108),    # .07*100*.81*.19 = 1.0773 -> 1.08
        (0.85, 0.0090),    # .07*100*.85*.15 = 0.8925 -> 0.90
        (0.90, 0.0063),    # .07*100*.9*.1 = 0.63 -> 0.63
        (0.75, 0.0132),    # .07*100*.75*.25 = 1.3125 -> 1.32
        (0.20, 0.0112),    # .07*100*.2*.8 = 1.12
        (0.10, 0.0063),
        (0.95, 0.0035)]    # .07*100*.95*.05 = .3325 -> .34 -> 0.0034 (see below)
hand[-1] = (0.95, 0.0034)
for px, want in hand:
    got = S.fee_per_contract(px)
    check(f"fee at {px:.2f} = {want:.4f} (hand)", abs(got - want) < 1e-9, f"got {got:.6f}")
prices = [0.01, 0.02, 0.05, 0.07, 0.10, 0.1275, 0.15, 0.2, 0.25, 0.33, 0.5, 0.67, 0.75, 0.8, 0.86, 0.9, 0.95, 0.99]
same = all(S.fee_per_contract(p) == CELL.fee_per_contract(p) for p in prices)
check(f"fee equals scripts/cell.py fee_per_contract on {len(prices)} prices (mult 1)", same)
same2 = all(S.fee_per_contract(p, m) == CELL.fee_per_contract(p, m) for p in prices[:10] for m in (0.5, 2.0))
check("fee equals scripts/cell.py with fee multipliers 0.5 and 2.0", same2)
check("S.LOT equals cell.LOT", S.LOT == CELL.LOT)

# ------------------------------------------------------------------------------------------------ 2. nested rungs = one bet; net arithmetic
print("== nested rungs ==")
E1 = "K:KXNATGASW-FIX1"
rungs = [mk("K:A", E1, 0.11, 0.13), mk("K:B", E1, 0.14, 0.16), mk("K:C", E1, 0.19, 0.21)]   # YES mids 12, 15, 20 (all in band)
fr = [frame(24.0, rungs)]
pk, seen = S.collect(fr, {"KXNATGASW"})
asg, both = S.assign({}, pk)
# NO wins on all three. Hand: A 10.31c, B 13.15c, C 17.92c (px .89/.86/.81, fees .0069/.0085/.0108)
ev = S.score_events(asg, {"K:A": 0.0, "K:B": 0.0, "K:C": 0.0})
check("one event, scored, 3 rungs, 3 lots", len(ev) == 1 and ev[0]["status"] == "scored" and ev[0]["rungs"] == 3)
check("rung nets 10.31 / 13.15 / 17.92 (hand)", near(ev[0]["net_sum"], 10.31 + 13.15 + 17.92, 0.02), f"sum {ev[0]['net_sum']:.3f}")
check("event net per contract = mean of rungs (13.79c), not the sum", near(ev[0]["net"], (10.31 + 13.15 + 17.92) / 3, 0.01), f"{ev[0]['net']:.3f}")
d = S.by_day(ev)
check("nested rungs are ONE close day", len(d) == 1 and d[0]["events"] == 1 and d[0]["rungs"] == 3)
ev2 = S.score_events(asg, {"K:A": 0.0, "K:B": 0.0, "K:C": 1.0})   # C's YES hits: -(0.81+0.0108)*100 = -82.08c
check("a rung that hits makes the event mean (10.31+13.15-82.08)/3 = -19.54c, one losing event", near(S.score_events(asg, {"K:A": 0.0, "K:B": 0.0, "K:C": 1.0})[0]["net"], -19.54, 0.01)
      and S.summarize(S.by_day(ev2))["lost"] == 1)
# two events that close on the same UTC day are ONE day (mean of the two)
E1b = "K:KXNATGASW-FIX1B"
fr_b = [frame(24.0, rungs + [mk("K:D", E1b, 0.14, 0.16)])]
pk_b, _ = S.collect(fr_b, {"KXNATGASW"})
asg_b, _ = S.assign({}, pk_b)
evb = S.score_events(asg_b, {"K:A": 0.0, "K:B": 0.0, "K:C": 0.0, "K:D": 1.0})
db = S.by_day(evb)
check("two events of one close day are one day (mean of event nets)", len(db) == 1 and db[0]["events"] == 2
      and near(db[0]["net"], (13.7933 + (-(0.86 + 0.0085) * 100)) / 2, 0.02), f"{db[0]['net']:.3f}")

# ------------------------------------------------------------------------------------------------ 3. one source per event, recorded preferred
print("== sources ==")
E2 = "K:KXNATGASW-FIX2"
E3 = "K:KXNATGASW-FIX3"
CLOSE3 = CLOSE + 7 * 86400.0                  # E3 closes a week later: a different close day
hist = [frame(24.0, [mk("K:H1", E2, 0.14, 0.16)]), frame(24.0, [mk("K:H2", E3, 0.14, 0.16, close=CLOSE3)], close=CLOSE3)]
recd = [frame(23.75, [mk("K:H1", E2, 0.19, 0.21, ybs=500.0)])]         # E2 is in BOTH; recorded quote is a worse price (mid 20 vs 15)
hp, _ = S.collect(hist, {"KXNATGASW"})
rp, _ = S.collect(recd, {"KXNATGASW"})
asg, both = S.assign(rp, hp)
res_ = {"K:H1": 0.0, "K:H2": 0.0}
ev = S.score_events(asg, res_)
by = {e["event"]: e for e in ev}
check("event in both sources appears once", len(ev) == 2 and [e["event"] for e in ev].count(E2) == 1)
check("the shared event is taken from RECORDED", by[E2]["source"] == "recorded" and both == [("KXNATGASW", E2)])
check("the candle-only event stays candle", by[E3]["source"] == "candle")
check("shared event scored on the RECORDED quote (px .81, 17.92c), not the candle (13.15c)", near(by[E2]["net"], 17.92, 0.02), f"{by[E2]['net']:.3f}")
check("the pool counts 2 days, not 3", S.summarize(S.by_day(ev))["n"] == 2)
dd = S.by_day(ev)
check("day source labels recorded/candle", {x["source"] for x in dd} == {"recorded", "candle"})
# presence is decided on frames, not on whether the cell fires: recorded frame has the event OUT of band, candle has it IN band -> recorded kept, norung
recd2 = [frame(23.75, [mk("K:H1", E2, 0.49, 0.51)])]
rp2, _ = S.collect(recd2, {"KXNATGASW"})
asg2, _ = S.assign(rp2, hp)
ev_ = [e for e in S.score_events(asg2, res_) if e["event"] == E2][0]
check("source follows frame presence: recorded kept, cell empty -> 'norung', never falls back to the candle", ev_["source"] == "recorded" and ev_["status"] == "norung")

# ------------------------------------------------------------------------------------------------ 4. window and look-ahead
print("== window / look-ahead ==")
E4 = "K:KXNATGASW-FIX4"
frs = [frame(24.6, [mk("K:W1", E4, 0.14, 0.16)]),      # before the window: outside
       frame(24.25, [mk("K:W1", E4, 0.17, 0.19)]),     # inside (older)
       frame(23.75, [mk("K:W1", E4, 0.19, 0.21)]),     # inside (NEWEST in the window): this one
       frame(23.4, [mk("K:W1", E4, 0.01, 0.03)]),      # after the window's end: must NOT be used
       frame(1.0, [mk("K:W1", E4, 0.01, 0.99)])]
pk, _ = S.collect(frs, {"KXNATGASW"})
o = pk[("KXNATGASW", E4)]
check("the newest frame INSIDE the window is the observation (h 23.75)", abs((CLOSE - o["ts"]) / H - 23.75) < 1e-9)
check("a frame after the window's end (h 23.4) is never read", all(abs((CLOSE - o["ts"]) / H - h) > 1e-9 for h in (23.4, 1.0)))
check("window edges 23.5 and 24.5 are inclusive", len(S.collect([frame(23.5, [mk("K:X", "K:E5", 0.14, 0.16)])], {"KXNATGASW"})[0]) == 1
      and len(S.collect([frame(24.5, [mk("K:X", "K:E5", 0.14, 0.16)])], {"KXNATGASW"})[0]) == 1)
check("23.49 h and 24.51 h are outside", len(S.collect([frame(23.49, [mk("K:X", "K:E5", 0.14, 0.16)])], {"KXNATGASW"})[0]) == 0
      and len(S.collect([frame(24.51, [mk("K:X", "K:E5", 0.14, 0.16)])], {"KXNATGASW"})[0]) == 0)
fa = [frame(24.25, [mk("K:R1", "K:E6", 0.14, 0.16), mk("K:R2", "K:E6", 0.14, 0.16)]), frame(23.75, [mk("K:R1", "K:E6", 0.14, 0.16)])]
pk, _ = S.collect(fa, {"KXNATGASW"})
check("only the newest frame's rungs (R1 alone)", [r["id"] for r in pk[("KXNATGASW", "K:E6")]["rows"]] == ["K:R1"])
check("a one-sided or crossed rung is not a rung", len(S.collect([frame(24.0, [mk("K:Q", "K:E7", None, 0.16), mk("K:Q2", "K:E7", 0.16, 0.16), mk("K:Q3", "K:E7", 0.0, 0.16)])], {"KXNATGASW"})[0]) == 0)
check("a non-'greater' strike is not a rung", len(S.collect([frame(24.0, [mk("K:Q", "K:E7", 0.14, 0.16, typ="between")])], {"KXNATGASW"})[0]) == 0)
check("a frame at or after the close is skipped", len(S.collect([frame(-1.0, [mk("K:Q", "K:E7", 0.14, 0.16)])], {"KXNATGASW"})[0]) == 0)

# ------------------------------------------------------------------------------------------------ 5. spread filter and band edges
print("== spread filter and band edges ==")


def one(yb, ya, res=0.0, mirror=False, h=24.0):
    pk, _ = S.collect([frame(h, [mk("K:S", "K:ES", yb, ya)])], {"KXNATGASW"})
    asg, _ = S.assign({}, pk)
    ev = S.score_events(asg, {"K:S": res}, mirror=mirror)
    return ev[0]["status"] if ev else "none"


check("spread 5.0c (yb .13 ya .18, mid 15.5) is IN", one(0.13, 0.18) == "scored")
check("spread 5.01c is OUT", one(0.13, 0.1801) == "norung")
check("spread 6c is OUT", one(0.12, 0.18) == "norung")
check("mid 10.0 (yb .09 ya .11) is IN (lower inclusive)", one(0.09, 0.11) == "scored")
check("mid 9.5 is OUT", one(0.09, 0.10) == "norung")
check("mid 24.5 (yb .24 ya .25) is IN", one(0.24, 0.25) == "scored")
check("mid 25.0 (yb .24 ya .26) is OUT (upper exclusive)", one(0.24, 0.26) == "norung")
check("mirror YES: mid 75.0 (yb .74 ya .76) is OUT", one(0.74, 0.76, mirror=True) == "norung")
check("mirror YES: mid 75.5 (yb .75 ya .76) is IN", one(0.75, 0.76, mirror=True) == "scored")
check("mirror YES: mid 90.0 (yb .89 ya .91) is IN (the reflected band is upper-inclusive, as cell.py)", one(0.89, 0.91, mirror=True) == "scored")
check("mirror YES: mid 90.5 is OUT", one(0.90, 0.91, mirror=True) == "norung")
# mirror net arithmetic: YES at ya .86 (mid 85, yb .84): fee .0085; YES result 1 -> (1 - .86 - .0085)*100 = 13.15c
pk, _ = S.collect([frame(24.0, [mk("K:S", "K:ES", 0.84, 0.86)])], {"KXNATGASW"})
asg, _ = S.assign({}, pk)
mv = S.score_events(asg, {"K:S": 1.0}, mirror=True)[0]
check("mirror YES at the ask .86, YES pays: +13.15c; if it fails -86.85c", near(mv["net"], 13.15, 0.01)
      and near(S.score_events(asg, {"K:S": 0.0}, mirror=True)[0]["net"], -86.85, 0.01))
# the cell: NO at 1 - yb; yb .14 ya .16 -> px .86, loses -86.85c when YES pays
pk, _ = S.collect([frame(24.0, [mk("K:S", "K:ES", 0.14, 0.16)])], {"KXNATGASW"})
asg, _ = S.assign({}, pk)
check("cell NO at 1 - yb = .86: +13.15c if NO wins, -86.85c if YES pays", near(S.score_events(asg, {"K:S": 0.0})[0]["net"], 13.15, 0.01)
      and near(S.score_events(asg, {"K:S": 1.0})[0]["net"], -86.85, 0.01))
# pending / non-binary
check("a rung with no result makes the event PENDING (in no statistic)", S.score_events(asg, {})[0]["status"] == "pending"
      and S.summarize(S.by_day(S.score_events(asg, {})))["n"] == 0)
check("a non-binary result (0.5) is dropped by binary() so the event is pending", S.binary({"K:S": [0.5, 1]}) == {} and S.binary({"K:S": [1.0, 5], "K:T": [0.0, 5]}) == {"K:S": 1.0, "K:T": 0.0})

# ------------------------------------------------------------------------------------------------ 6. agreement with scripts/cell.py on the same synthetic fixture
print("== agreement with scripts/cell.py (synthetic fixture) ==")
fx = []
res_fx = {}
import random as _r
rng = _r.Random(7)
for k in range(6):
    close = CLOSE + k * 7 * 86400.0
    ev_id = f"K:KXNATGASW-FX{k}"
    rows = []
    for j in range(8):
        yb = round(rng.uniform(0.05, 0.40), 2)
        ya = round(yb + rng.choice([0.01, 0.02, 0.03, 0.05, 0.07]), 2)
        rows.append(mk(f"K:FX{k}-{j}", ev_id, yb, ya, close=close))
        res_fx[f"K:FX{k}-{j}"] = float(rng.random() < 0.18)
    fx.append(frame(24.0, rows, close=close))
    fx.append(frame(26.0, rows, close=close))
ours_pk, _ = S.collect(fx, {"KXNATGASW"})
ours_asg, _ = S.assign({}, ours_pk)
ours = S.score_events(ours_asg, res_fx)
theirs_pk = CELL.collect(fx, res_fx, ["KXNATGASW"], {"main": (23.5, 24.5)})["main"]
theirs = CELL.events_of(theirs_pk, (10.0, 25.0), "no", 5.0)
sc = [e for e in ours if e["status"] == "scored"]
check("same events scored as cell.py", [e["event"] for e in sc] == [e["event"] for e in theirs], f"{len(sc)} vs {len(theirs)}")
check("same event net (mean of rungs) as cell.py on every event", all(abs(a["net"] - b["net"]) < 1e-9 for a, b in zip(sc, theirs)))
check("same rung counts as cell.py", [e["rungs"] for e in sc] == [e["rungs"] for e in theirs])
mt = CELL.events_of(theirs_pk, (10.0, 25.0), "no", 5.0, mirror=True)
ms = [e for e in S.score_events(ours_asg, res_fx, mirror=True) if e["status"] == "scored"]
check("same MIRROR event nets as cell.py", [e["event"] for e in ms] == [e["event"] for e in mt] and all(abs(a["net"] - b["net"]) < 1e-9 for a, b in zip(ms, mt)))
cp = CELL.pooled(theirs)
op = S.summarize(S.by_day(sc))
check("same pooled mean and losing-day count as cell.py pooled()", abs(cp["mean"] - op["mean"]) < 1e-9 and cp["lost"] == op["lost"] and cp["n"] == op["n"])

# ------------------------------------------------------------------------------------------------ 7. Clopper-Pearson and the decision rule
print("== Clopper-Pearson and the decision rule ==")
check("CP95 upper, k=0, n=20 = 1 - 0.05^(1/20) = 0.13911", near(S.cp_upper(0, 20), 1 - 0.05 ** (1 / 20), 1e-6), f"{S.cp_upper(0, 20):.5f}")
check("CP95 upper, k=0, n=19 = 1 - 0.05^(1/19) = 0.14606", near(S.cp_upper(0, 19), 1 - 0.05 ** (1 / 19), 1e-6))
check("CP95 upper, k=1, n=20 = 0.2169 (textbook 0.2168)", abs(S.cp_upper(1, 20) - 0.2168) < 0.001, f"{S.cp_upper(1, 20):.4f}")
check("CP95 upper, k=n is 1; n=0 is None", S.cp_upper(5, 5) == 1.0 and S.cp_upper(0, 0) is None)


def mkdays(vals, cost=85.0, source="candle"):
    return [{"day": f"d{i}", "net": v, "events": 1, "rungs": 1, "costs": [cost], "source": source} for i, v in enumerate(vals)]


W = 14.0
cell20 = S.summarize(mkdays([W] * 20))
mir_ok = S.summarize(mkdays([0.0, -3.0] * 6))              # 12 mirror days, mean -1.5c: not as positive
check("20 winning days: q* = 14/(14+85) = 0.1414 (Lbar from the entry cost, flagged)", near(cell20["breakeven"], 14 / 99, 1e-9) and cell20["lbar_assumed"])
v20 = S.decide(cell20, mir_ok, 50)
check("20 days, no loser, bound .1391 < q* .1414, mirror flat: SUPPORTS", (not v20["refused"]) and v20["line"].startswith("Verdict: SUPPORTS a capped Rookie probe") and all(v20["checks"].values()), v20["line"][:70])
cell19 = S.summarize(mkdays([W] * 19))
v19 = S.decide(cell19, mir_ok, 50)
check("19 days, no loser: refuses a verdict ('not evidence yet: 19 close days, 20 needed')", v19["line"] == "Verdict: not evidence yet: 19 close days, 20 needed")
# a losing day flips the bound: 19 wins at +14 and one day at -80 -> k=1: U .2169 > q* = 14/(14+80) = .1489
cell20l = S.summarize(mkdays([W] * 19 + [-80.0]))
v20l = S.decide(cell20l, mir_ok, 50)
check("one losing day (-80c) in 20: bound .2169 > q* .1489 -> does NOT support, failed C (and B? mean +9.7c passes B)",
      v20l["line"].startswith("Verdict: does NOT support a capped Rookie probe: failed C:") and v20l["checks"]["B"] and not v20l["checks"]["C"], v20l["line"][:100])
check("with a loser the break-even uses the OBSERVED loss (Lbar 80, not assumed)", near(cell20l["lbar"], 80.0, 1e-9) and not cell20l["lbar_assumed"])
# a pool with a loser can still pass if the loss is small relative to wins and n is large: 38 wins at +14, 2 losses of -10 -> k=2, n=40
cell40 = S.summarize(mkdays([W] * 38 + [-10.0] * 2))
v40 = S.decide(cell40, mir_ok, 50)
check("40 days, 2 small losers (-10c): U(2,40)=0.153 < q* = 14/24 = .583 and mean +12.8c: SUPPORTS", v40["line"].startswith("Verdict: SUPPORTS"), f"U {cell40['upper']:.3f} q* {cell40['breakeven']:.3f}")
# B: mean not above +3c
cell_b = S.summarize(mkdays([3.0] * 20))
check("mean exactly +3.00c fails B (above, not at)", not S.decide(cell_b, mir_ok, 50)["checks"]["B"])
cell_b2 = S.summarize(mkdays([3.01] * 20))
check("mean +3.01c passes B", S.decide(cell_b2, mir_ok, 50)["checks"]["B"])
# D: mirror as positive as the cell, or unreadable
mir_pos = S.summarize(mkdays([10.0] * 12))                 # mirror +10c vs cell +14c: >= half -> a width error
vD = S.decide(cell20, mir_pos, 50)
check("a mirror as positive as the cell (10 >= 7) fails D: 'does NOT support ... failed D'", vD["line"].startswith("Verdict: does NOT support a capped Rookie probe: failed D:"), vD["line"][:110])
mir_small = S.summarize(mkdays([-5.0] * 9))                # negative but only 9 days: unreadable
vD2 = S.decide(cell20, mir_small, 50)
check("a mirror with 9 days is unreadable and fails D", (not vD2["checks"]["D"]) and "unreadable" in vD2["line"])
mir_edge = S.summarize(mkdays([7.0] * 12))                 # exactly half of 14: 'below half' -> fails
check("a mirror at exactly half the cell's mean fails D (must be BELOW half)", not S.decide(cell20, mir_edge, 50)["checks"]["D"])
# no winning day
cell_loss = S.summarize(mkdays([-5.0] * 20))
check("no winning day: C fails, B fails; the line names them", S.decide(cell_loss, mir_ok, 50)["line"].startswith("Verdict: does NOT support a capped Rookie probe: failed BCD")
      or S.decide(cell_loss, mir_ok, 50)["line"].startswith("Verdict: does NOT support a capped Rookie probe: failed BC"))
# --tried gate
r49 = S.decide(cell20, mir_ok, 49)
rnone = S.decide(cell20, mir_ok, None)
check("--tried 49 refuses: no verdict line, a REFUSED message", r49["refused"] and r49["line"] is None and r49["why"].startswith("VERDICT REFUSED"))
check("no --tried refuses", rnone["refused"] and rnone["line"] is None)
check("--tried 50 allows a verdict", not S.decide(cell20, mir_ok, 50)["refused"] and not S.decide(cell20, mir_ok, 80)["refused"])
check("LOOKS_SPENT is 50", S.LOOKS_SPENT == 50)

# ------------------------------------------------------------------------------------------------ 8. bootstrap, empty sources, rendering
print("== bootstrap, empty sources, rendering ==")
b1 = S.boot_mean([1.0, 2.0, 3.0, 10.0])
b2 = S.boot_mean([1.0, 2.0, 3.0, 10.0])
check("bootstrap is reproducible (fixed seed)", b1 == b2 and b1 is not None)
check("bootstrap of a constant pool has zero SE", S.boot_mean([5.0] * 6)[0] == 0.0 and S.boot_mean([5.0] * 6)[1] == 5.0)
check("bootstrap percentiles bracket the mean", b1[1] <= 4.0 <= b1[2])
check("bootstrap of under 2 days is None", S.boot_mean([3.0]) is None and S.boot_mean([]) is None)
buf = io.StringIO()
try:
    res = S.study([], [], {}, hist_listed={})
    with redirect_stdout(buf):
        for line in S.render(res, 50):
            print(line)
    ok = True
except Exception as e:                     # noqa: BLE001
    ok, buf = False, io.StringIO(f"{type(e).__name__}: {e}")
check("both sources EMPTY: runs without error", ok, buf.getvalue()[:80] if not ok else "")
txt = buf.getvalue()
check("both sources empty: prints the looks declaration and 'not evidence yet: 0 close days'", "LOOKS ALREADY SPENT ON THIS CELL: 50" in txt and "not evidence yet: 0 close days, 20 needed" in txt)
# one source empty
res_c = S.study(hist, [], res_, hist_listed={})
res_r = S.study([], recd, res_, hist_listed={})
check("candle-only and recorded-only studies run; counts 2 and 1", res_c["cell"]["n"] == 2 and res_r["cell"]["n"] == 1, f"{res_c['cell']['n']} {res_r['cell']['n']}")
buf2 = io.StringIO()
with redirect_stdout(buf2):
    for line in S.render(S.study(hist, recd, res_, hist_listed={}), None):
        print(line)
t2 = buf2.getvalue()
check("render without --tried prints REFUSED and no 'Verdict:' line", "VERDICT REFUSED" in t2 and "\n  Verdict:" not in t2)
buf3 = io.StringIO()
with redirect_stdout(buf3):
    for line in S.render(S.study(hist, recd, res_, hist_listed={}), 49):
        print(line)
check("render with --tried 49 refuses too", "VERDICT REFUSED" in buf3.getvalue() and "\n  Verdict:" not in buf3.getvalue())
# placebo series kept apart from the cell
E8 = "K:KXWTIW-FIX8"
pl_hist = [frame(24.0, [mk("K:PW", E8, 0.14, 0.16, series="KXWTIW"), mk("K:P2", "K:KXNATGASW-FIX9", 0.14, 0.16)])]
rs = S.study(pl_hist, [], {"K:PW": 1.0, "K:P2": 0.0}, hist_listed={})
check("placebo is scored apart and never enters the cell's pool", rs["cell"]["n"] == 1 and rs["placebo"]["KXWTIW"]["pool"]["n"] == 1 and rs["placebo"]["KXWTIW"]["pool"]["lost"] == 1 and rs["cell"]["lost"] == 0)

print(f"\nSELFTEST: {N_PASS} PASS, {N_FAIL} FAIL, {N_PASS + N_FAIL} checks")
sys.exit(1 if N_FAIL else 0)
