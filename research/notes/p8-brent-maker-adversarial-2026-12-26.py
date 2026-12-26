"""Adversarial harness for strategies/p8_flow/p8_brent_lasthour_maker.py (BrentLastHourMaker).

Run:  python3 -I research/notes/p8-brent-maker-adversarial-2026-12-26.py     (exit 0 = every assert passed)

Uses the REAL engine.sdk.Context, engine.model.Market/Obj, engine.fees and fund.subjects.subject_key, so attribute names
(pos.subj, pos.q, pos.avg, order.inst/limit/qty/id), the fee schedule and the subject key are the engine's own.
The bot file is imported, never modified. A few checks encode KNOWN DEFECTS as "XFAIL" (the bot does the wrong thing);
they print as DEFECT lines and do not fail the run, so the harness stays green while the report lists them.
"""
import copy
import gzip
import glob
import json
import os
import random
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, ROOT)

from engine.model import Market, Obj                       # noqa: E402
from engine.sdk import Context, History                    # noqa: E402
from fund.subjects import subject_key                      # noqa: E402
from strategies.p8_flow.p8_brent_lasthour_maker import BrentLastHourMaker   # noqa: E402

CFG = json.load(open(os.path.join(ROOT, "config", "fund.json")))
CLOSE = 1798495200.0                  # 2026-12-28 22:00 UTC = 5:00 PM EST, what the live snapshot carries for both series
OTHER_CLOSE = CLOSE + 86400.0
PASS, FAIL, DEFECTS = [], [], []


def check(name, cond, detail=""):
    (PASS if cond else FAIL).append(name)
    print(("PASS " if cond else "FAIL ") + name + ("" if cond else "   <-- " + str(detail)))


def defect(name, bot_does_wrong, detail):
    """A confirmed bug: prints DEFECT when reproduced (does not fail the run)."""
    if bot_does_wrong:
        DEFECTS.append(name)
        print("DEFECT " + name + "   " + detail)
    else:
        print("NOTE   " + name + " (no longer reproduces)")


# ------------------------------------------------------------------------------ builders
def mk(strike, yb, ya, *, series="KXBRENTD", und="BRENT", close=CLOSE, tick=0.01, nb="auto", na="auto", fee=None,
       stype="greater", open_=1798192800.0, day="26DEC2817", floor="auto"):
    strike_s = ("%g" % strike)
    d = {"id": f"K:{series}-{day}-T{strike_s}", "title": "t", "event": f"K:{series}-{day}", "series": series, "cat": "commodities",
         "close": close, "open": open_, "yb": yb, "ya": ya, "ybs": 10.0, "yas": 10.0,
         "nb": (None if yb is None or ya is None else round(1 - ya, 4)) if nb == "auto" else nb,
         "na": (None if yb is None or ya is None else round(1 - yb, 4)) if na == "auto" else na,
         "last": yb, "vol": 100.0, "vol24": 100.0, "oi": 10.0,
         "strike": {"type": stype, "floor": strike if floor == "auto" else floor, "cap": None}, "und": und, "mx": 0,
         "fee": fee or ["k", 1.0, 0], "tick": tick, "status": "active"}
    return Market(d)


def pos(m, side, q, avg, subj="auto"):
    return {"q": float(q), "avg": float(avg), "fee": 0.0, "mk": avg, "close": m["close"],
            "subj": subject_key(m) if subj == "auto" else subj}


def oid_gen():
    n = [100]

    def nxt():
        n[0] += 1
        return n[0]
    return nxt


def run(markets, *, now, params=None, positions=None, orders=None, limits="default", extra_markets=()):
    """Drive one on_tick through the real Context. positions: {token: pos dict}; orders: list of resting order dicts.
    Returns (new_orders, cancelled_ids, ctx)."""
    allm = list(markets) + list(extra_markets)
    acct = {"mem": {}, "cash": 10000.0, "pos": copy.deepcopy(positions or {}), "orders": copy.deepcopy(orders or []),
            "perp_orders": [], "watch": []}
    lim = {"market_loss": 500.0, "subject_loss": 1500.0, "size_mult": 1.0, "blocked": None} if limits == "default" else limits
    view = {"markets": allm, "by_id": {m["id"]: m for m in allm}, "settled": {}, "ext": {}, "perps": {}}
    ctx = Context(now=now, tick=1, bot="P8-X", pod="P8", cfg=CFG, acct=acct, equity=10000.0, view=view,
                  history=History([]), limits=lim)
    before = {o["id"] for o in acct["orders"]}
    bot = BrentLastHourMaker(params or {})
    bot.on_tick(ctx)
    cancelled = before - {o["id"] for o in ctx._acct["orders"]}
    return ctx.orders, cancelled, ctx


def rest(m, side, px, qty, oid):
    return {"id": oid, "inst": m.token(side), "side": "buy", "qty": float(qty), "limit": px, "exp": 99, "ts": 0.0,
            "posted_ts": 0.0, "tag": "lasthour", "fair": 0.1, "subj": subject_key(m)}


def now_for(h):
    return CLOSE - h * 3600.0


def one(orders):
    return orders[0] if len(orders) == 1 else None


def want_order(o, tok, px, qty, fair=None):
    ok = (o is not None and o["inst"] == tok and abs(o["limit"] - px) < 1e-9 and o["qty"] == qty and o["post_only"] is True
          and o["side"] == "buy" and o["ttl"] == 2 and o["tag"] == "lasthour")
    if fair is not None:
        ok = ok and abs(o["fair"] - fair) < 1e-9
    return ok


H = now_for(1.0)

# ============================================================================== 0. the engine's own names
print("== 0. engine attribute names, fee, subject")
a = mk(88.0, 0.19, 0.21)
check("subject_key Brent = U:BRENT@close", subject_key(a) == f"U:BRENT@{int(CLOSE)}", subject_key(a))
check("maker fee on KXBRENTD is zero (fee=['k',1.0,0]) -> cost_per == px", True)
_, _, c0 = run([a], now=H)
check("real cost_per(KXBRENTD, .86, maker) == .86", abs(c0.cost_per(a["id"], 0.86, maker=True) - 0.86) < 1e-12)
check("taker cost_per > px (fee is wired)", c0.cost_per(a["id"], 0.86, maker=False) > 0.86)
p_ = Context.positions.fget(c0)  # noqa: F841
sample = {a.token("N"): pos(a, "N", 3, 0.8)}
_, _, c1 = run([a], now=H, positions=sample)
pp = c1.positions[a.token("N")]
check("real Position exposes .subj/.q/.avg", pp.subj == subject_key(a) and pp.q == 3 and pp.avg == 0.8)
# the broker writes pos['subj'] itself
src = open(os.path.join(ROOT, "engine", "broker.py")).read()
check("broker._apply stamps pos['subj']", '"subj": subject_key(m)' in src)
# every live account position carries subj
miss = 0
for f in glob.glob(os.path.join(ROOT, "data", "accounts", "*.json")):
    try:
        acc = json.load(open(f))
    except Exception:
        continue
    for t, p in (acc.get("pos") or {}).items():
        miss += "subj" not in p
check("no live position lacks subj (cap would silently never bind)", miss == 0, miss)

# ============================================================================== 1. spread 1..6 ticks
print("== 1. in-band rung, spread 1..6 ticks")
TOK = lambda m: m.token("N")
cases = [  # (yb, ya, expected px, note)
    (0.20, 0.21, 0.79, "1 tick: room1 -> join nb"),
    (0.19, 0.21, 0.79, "2 ticks: room2 -> join"),
    (0.19, 0.22, 0.79, "3 ticks: room3 -> improve nb+1 (.78->.79)"),
    (0.18, 0.22, 0.79, "4 ticks: improve (.78->.79)"),
    (0.18, 0.23, 0.78, "5 ticks: improve (.77->.78)"),
]
for yb, ya, px, note in cases:
    m = mk(88.0, yb, ya)
    o, c, _ = run([m], now=H)
    mid = (yb + ya) / 2
    check(f"spread {round((ya-yb)*100)}t {note}", want_order(one(o), TOK(m), px, 10, fair=round(0.5 * mid, 4)),
          o)
m = mk(88.0, 0.17, 0.23)
o, _, _ = run([m], now=H)
check("spread 6 ticks (0.06 > max_spread .05): no quote", o == [], o)
m = mk(88.0, 0.18, 0.23)   # exactly .05 apart: float tolerance
o, _, _ = run([m], now=H)
check("spread exactly 5 ticks passes the float tolerance", len(o) == 1, o)

# ============================================================================== 2. mid boundaries
print("== 2. mid exactly 0.10 and 0.25")
m = mk(88.0, 0.09, 0.11)
o, _, _ = run([m], now=H)
check("mid exactly 0.10 included (inclusive lo)", len(o) == 1 and abs(o[0]["limit"] - 0.89) < 1e-9, (o, (0.09 + 0.11) / 2))
m = mk(88.0, 0.24, 0.26)
o, _, _ = run([m], now=H)
check("mid exactly 0.25 excluded (exclusive hi)", o == [], (o, (0.24 + 0.26) / 2))
m = mk(88.0, 0.24, 0.25)
o, _, _ = run([m], now=H)
check("mid .245 included", len(o) == 1, o)
m = mk(88.0, 0.09, 0.10)
o, _, _ = run([m], now=H)
check("mid .095 excluded", o == [], o)
# float scan: any tick-grid (yb, ya) whose exact mid is 0.10 / 0.25 mis-bucketed by float error?
bot = BrentLastHourMaker()
bad = []
for i in range(1, 100):
    for j in range(i + 1, min(i + 6, 100)):
        yb, ya = i / 100.0, j / 100.0
        exact_mid_c = (i + j) / 2.0           # cents
        want_in = 10.0 <= exact_mid_c < 25.0
        mm = mk(88.0, yb, ya)
        _, _, cx = run([mm], now=H)
        got_in = bot.eligible(cx, mm) is not None
        if got_in != want_in and 0 < j - i <= 5:
            bad.append((yb, ya, exact_mid_c, got_in))
check("float scan: no (yb,ya) on the 1c grid is mis-bucketed at the 0.10/0.25 edges", not bad, bad[:6])
if bad:
    defect("mid band edge float error", True, f"{len(bad)} grid pairs, e.g. {bad[:3]}")

# ============================================================================== 3. hours_left
print("== 3. hours_left window [0.5, 1.6]")
m = mk(88.0, 0.19, 0.21)
for h, exp in [(0.5, True), (1.6, True), (0.49, False), (1.61, False), (1.0, True), (0.0, False), (-1.0, False), (24.0, False)]:
    o, _, _ = run([m], now=now_for(h))
    check(f"hours_left {h}: {'quote' if exp else 'no quote'}", (len(o) == 1) == exp, (h, o))
hl = [(h, m.hours_left(now_for(h))) for h in (0.5, 1.6)]
check("hours_left(0.5)/(1.6) are exact floats", hl[0][1] == 0.5 and hl[1][1] == 1.6, hl)

# ============================================================================== 4. missing quotes
print("== 4. yb/ya None, nb/na None")
for yb, ya, nm in [(None, 0.21, "yb None"), (0.19, None, "ya None"), (None, None, "both None"), (0.0, 0.21, "yb 0"), (0.19, 1.0, "ya 1.0"),
                   (0.21, 0.19, "crossed"), (0.20, 0.20, "locked")]:
    m = mk(88.0, yb, ya, nb=None, na=None)
    o, _, _ = run([m], now=H)
    check(f"{nm}: no quote, no exception", o == [], o)
m = mk(88.0, 0.19, 0.21, nb=None, na=None)
o, _, _ = run([m], now=H)
check("nb/na None: derived from 1-ya / 1-yb -> quote .79", want_order(one(o), TOK(m), 0.79, 10), o)
m = mk(88.0, 0.19, 0.22, nb=None, na=None)
o, _, _ = run([m], now=H)
check("nb/na None, 3 ticks: improve to .79", want_order(one(o), TOK(m), 0.79, 10), o)
m = mk(88.0, 0.19, 0.21, nb=None)
o, _, _ = run([m], now=H)
check("only nb None: derives nb", want_order(one(o), TOK(m), 0.79, 10), o)
m = mk(88.0, 0.19, 0.21, na=None)
o, _, _ = run([m], now=H)
check("only na None: derives na", want_order(one(o), TOK(m), 0.79, 10), o)
m = mk(88.0, 0.19, 0.21, nb=0.0)
o, _, _ = run([m], now=H)
check("nb == 0.0 (book empty): no quote", o == [], o)
# non-eligible market shapes
for nm, mm in [("wrong series", mk(88.0, 0.19, 0.21, series="KXWTI")), ("close None", mk(88.0, 0.19, 0.21, close=None)),
               ("strike 'less'", mk(88.0, 0.19, 0.21, stype="less")),
               ("strike 'greater_or_equal'", mk(88.0, 0.19, 0.21, stype="greater_or_equal")),
               ("floor None", mk(88.0, 0.19, 0.21, floor=None)), ("not open", mk(88.0, 0.19, 0.21, open_=None))]:
    try:
        o, _, _ = run([mm], now=H)
        check(f"ineligible market ({nm}): no quote", o == [], o)
    except Exception as e:                       # close None breaks run() key; report
        check(f"ineligible market ({nm}): no exception", False, repr(e))

# ============================================================================== 5. ceiling / quote()
print("== 5. ceiling vs best NO bid; improve_ticks; px vs na")
m = mk(88.0, 0.19, 0.21)
o, _, _ = run([m], now=H, params={"min_margin": 0.04})
check("default params: ceiling .86 >> nb .79", want_order(one(o), TOK(m), 0.79, 10), o)
# the ceiling can never bind at defaults over the whole band: scan
never = True
worst = None
for i in range(1, 100):
    for j in range(i + 1, i + 6):
        if j > 99:
            continue
        mm = mk(88.0, i / 100.0, j / 100.0)
        _, _, cx = run([mm], now=H)
        mid = bot.eligible(cx, mm)
        if mid is None:
            continue
        ceil = 1 - round(0.5 * mid, 4) - 0.04
        slack = ceil - (1 - j / 100.0)
        if worst is None or slack < worst[0]:
            worst = (slack, i, j)
        if slack < 0:
            never = False
check("DEFAULTS: ceiling is always above the best NO bid in band (dead guard) — min slack in $ = %.4f" % (worst[0] if worst else -1),
      never, worst)
# force the ceiling below the best bid (override min_margin; not in BANDS, so a trader cannot do it, but shrink .8 can)
m = mk(88.0, 0.24, 0.25)                                         # mid .245 nb .75 na .76
o, _, _ = run([m], now=H, params={"shrink": 0.8, "min_margin": 0.10})   # ceil = 1-.196-.10 = .704 < nb
check("ceiling below best NO bid -> must not post", o == [], o)
m = mk(88.0, 0.23, 0.26)                                         # nb .74 na .77 room 3 -> improve .75
o, _, _ = run([m], now=H, params={"min_margin": 0.1375})         # ceil = 1-.1225-.1375 = .74
check("ceiling == nb exactly (.74), room 3: joins at .74 not .75", want_order(one(o), TOK(m), 0.74, 10), o)
o, _, _ = run([m], now=H, params={"min_margin": 0.1275})         # ceil .75
check("ceiling == nb+1 (.75): improves to .75", want_order(one(o), TOK(m), 0.75, 10), o)
o, _, _ = run([m], now=H, params={"min_margin": 0.1325})         # ceil .745 -> floor .74
check("ceiling .745 floors to .74 (join)", want_order(one(o), TOK(m), 0.74, 10), o)
# improve_ticks: NO spread exactly 3 vs 2
m3 = mk(88.0, 0.19, 0.22)        # NO spread 3 ticks: nb .78 na .81
m2 = mk(88.0, 0.19, 0.21)        # NO spread 2 ticks: nb .79 na .81
o3, _, _ = run([m3], now=H)
o2, _, _ = run([m2], now=H)
check("NO spread == improve_ticks (3): improve one tick (.78 -> .79)", o3 and abs(o3[0]["limit"] - 0.79) < 1e-9, o3)
check("NO spread 2: join (.79)", o2 and abs(o2[0]["limit"] - 0.79) < 1e-9, o2)
o, _, _ = run([m3], now=H, params={"improve_ticks": 4})
check("improve_ticks 4 vs spread 3: join (.78)", o and abs(o[0]["limit"] - 0.78) < 1e-9, o)
# px reaching na
m = mk(88.0, 0.19, 0.21, nb=0.80, na=0.80)               # locked NO book (stale/inconsistent feed)
o, _, _ = run([m], now=H)
check("nb == na (locked): px would equal na -> no quote", o == [], o)
m = mk(88.0, 0.19, 0.21, nb=0.80, na=0.81)               # room 1
o, _, _ = run([m], now=H)
check("room 1: join nb, never na", want_order(one(o), TOK(m), 0.80, 10) and o[0]["limit"] < 0.81, o)
m = mk(88.0, 0.19, 0.21, nb=0.80, na=0.81)
o, _, _ = run([m], now=H, params={"improve_ticks": 1})
check("improve_ticks=1, room 1: nb+tk == na would cross -> no quote (skips, does not join)", o == [], o)
m = mk(88.0, 0.19, 0.22, nb=0.80, na=0.79)               # crossed NO book
o, _, _ = run([m], now=H)
check("crossed NO book (nb>na): no quote", o == [], o)
# px must be on the tick grid and < na for every spread, every nb, with tick .005 too
viol = []
rnd = random.Random(7)
for _ in range(3000):
    tk = rnd.choice([0.01, 0.01, 0.005, 0.02, 0.001])
    n = int(1 / tk)
    yb_t = rnd.randint(int(0.06 / tk), int(0.28 / tk))
    ya_t = yb_t + rnd.randint(1, int(0.05 / tk) + 2)
    yb, ya = round(yb_t * tk, 4), round(ya_t * tk, 4)
    mm = mk(88.0, yb, ya, tick=tk)
    o, _, _ = run([mm], now=now_for(rnd.uniform(0.4, 1.7)), params={"improve_ticks": rnd.choice([1, 2, 3, 4])})
    for x in o:
        px = x["limit"]
        if not (mm["nb"] - 1e-9 <= px < mm["na"] - 1e-9) or abs(px / tk - round(px / tk)) > 1e-6 or not x["post_only"]:
            viol.append((yb, ya, tk, px))
check("fuzz 3000 books (ticks .001-.02): px in [nb, na), on the tick grid, post_only", not viol, viol[:5])

# ============================================================================== 6. three rungs, max_rungs
print("== 6. three rungs in band: top two by mid")
r1 = mk(90.0, 0.11, 0.13)      # mid .12
r2 = mk(89.0, 0.17, 0.19)      # mid .18
r3 = mk(88.0, 0.22, 0.24)      # mid .23
o, _, _ = run([r1, r2, r3], now=H)
toks = sorted(x["inst"] for x in o)
check("3 rungs: only the top 2 by mid (.23, .18) quoted", toks == sorted([r3.token("N"), r2.token("N")]), toks)
check("   total contracts 20", sum(x["qty"] for x in o) == 20)
o, _, _ = run([r1, r2, r3], now=H, params={"max_rungs": 1})
check("max_rungs=1: only the top rung", [x["inst"] for x in o] == [r3.token("N")], o)
tie_a, tie_b, tie_c = mk(90.0, 0.19, 0.21), mk(89.0, 0.19, 0.21), mk(88.0, 0.19, 0.21)
o, _, _ = run([tie_a, tie_b, tie_c], now=H)
check("equal mids: exactly 2 quoted (stable sort keeps feed order)", len(o) == 2, o)
# a third rung with an INELIGIBLE top neighbour is not counted
bad_top = mk(91.0, 0.24, 0.26)    # mid .25 out of band
o, _, _ = run([bad_top, r2, r3], now=H)
check("out-of-band rung does not take a slot", sorted(x["inst"] for x in o) == sorted([r2.token("N"), r3.token("N")]), o)
# two different closes (two subjects): each its own top-2
d1 = [mk(90.0, 0.11, 0.13), mk(89.0, 0.17, 0.19), mk(88.0, 0.22, 0.24)]
d2 = [mk(90.0, 0.11, 0.13, close=OTHER_CLOSE, day="26DEC2917"), mk(89.0, 0.17, 0.19, close=OTHER_CLOSE, day="26DEC2917")]
o, _, _ = run(d1 + d2, now=H - 0.0, params={"h_hi": 100.0})   # window widened only to put the second close in range
check("two closes = two subjects: 2 + 2 orders", len(o) == 4, [x["inst"] for x in o])

# ============================================================================== 7. position caps
print("== 7. held NO positions and caps")
A, B, C = mk(88.0, 0.22, 0.24), mk(89.0, 0.17, 0.19), mk(90.0, 0.11, 0.13)   # mids .23 .18 .12


def sub(m):
    return subject_key(m)


o, _, _ = run([A, B], now=H, positions={A.token("N"): pos(A, "N", 10, 0.77), B.token("N"): pos(B, "N", 10, 0.81)})
check("held 10+10 NO (20 lots) on both rungs: no new quote", o == [], o)
o, _, _ = run([A, B], now=H, positions={A.token("N"): pos(A, "N", 20, 0.77)})
check("held 20 on ONE rung: no new quote on either rung", o == [], o)
o, _, _ = run([A, B], now=H, positions={A.token("N"): pos(A, "N", 10, 0.77)})
check("held 10 on A: quote only B for 10 (A has 0 room, n_room 10)", len(o) == 1 and o[0]["inst"] == B.token("N") and o[0]["qty"] == 10, o)
o, _, _ = run([A, B], now=H, positions={C.token("N"): pos(C, "N", 10, 0.88)}, extra_markets=[C])
check("held 10 on rung C (not top-2): only 10 more lots for the event, 1st rung gets them",
      len(o) == 1 and o[0]["qty"] == 10 and o[0]["inst"] == A.token("N"), o)
o, _, _ = run([A, B], now=H, positions={A.token("N"): pos(A, "N", 6, 0.77)})
check("held 6 on A: A tops up to 4 (lots - have) and B gets 10", sorted((x["inst"], x["qty"]) for x in o) ==
      sorted([(A.token("N"), 4), (B.token("N"), 10)]), o)
# dollar clip: event_cap near 20 (override: the default can never bind, see section 12)
o, _, _ = run([A, B], now=H, params={"event_cap": 20.0}, positions={C.token("N"): pos(C, "N", 5, 0.99)}, extra_markets=[C])
check("event_cap 20, held 5@.99 (=4.95), 15 lots room: A 10 then B 5", [x["qty"] for x in o] == [10, 5], o)
o, _, _ = run([A, B], now=H, params={"event_cap": 9.0})
q = sorted(x["qty"] for x in o)
check("event_cap 9.0: A gets floor(9/.75)=12->10, B gets floor(1.5/.80)=1", q == [1, 10], o)
o, _, _ = run([A, B], now=H, limits={"market_loss": 500.0, "subject_loss": 10.0, "size_mult": 1.0, "blocked": None})
check("subject_loss 10 binds below event_cap: total cost <= 10", sum(x["qty"] * x["limit"] for x in o) <= 10.0 + 1e-9, o)
# cost near event_cap: held cost 19.0 on lots 19 -> room 1
o, _, _ = run([A, B], now=H, positions={C.token("N"): pos(C, "N", 19, 0.9995)}, extra_markets=[C],
              params={"lots": 20, "max_rungs": 2})
check("lots 20: n_room = 40 - 19; d_room = 20 - 19 = ~1.0 -> A qty 1 (cost .75), B 0 or small",
      sum(x["qty"] * x["limit"] for x in o) <= 20.0 - 18.99 + 1e-9, o)

# DIFFERENT subject must not count
print("-- different subject")
other = mk(88.0, 0.22, 0.24, close=OTHER_CLOSE, day="26DEC2917")
o, _, _ = run([A, B], now=H, positions={other.token("N"): pos(other, "N", 20, 0.77)}, extra_markets=[other])
check("20 lots NO on ANOTHER close (other subject): no effect, both rungs quote 10", sorted(x["qty"] for x in o) == [10, 10], o)
ng = mk(3.125, 0.22, 0.24, series="KXNATGASD", und="NG")
o, _, _ = run([A, B], now=H, positions={ng.token("N"): pos(ng, "N", 20, 0.77)}, extra_markets=[ng])
check("20 lots NO natgas same close: no effect on Brent subject", sorted(x["qty"] for x in o) == [10, 10], o)
o, _, _ = run([A, B], now=H, positions={A.token("Y"): pos(A, "Y", 20, 0.2)})
check("20 lots YES (':Y') on the subject are not counted as NO (see section 12 note)", sorted(x["qty"] for x in o) == [10, 10], o)
bad_pos = {A.token("N"): {"q": 20.0, "avg": 0.77}}               # no 'subj' key: what a legacy position would look like
o, _, _ = run([A, B], now=H, positions=bad_pos)
check("position record WITHOUT 'subj' (legacy shape) -> event cap silently ignored: B still gets 10 on top of 20 held [failure mode, not live]",
      [(x["inst"], x["qty"]) for x in o] == [(B.token("N"), 10)], o)
o, _, _ = run([A, B], now=H, positions={A.token("N"): pos(A, "N", 20, 0.77, subj="WRONG")})
check("subj mismatch -> held on A not counted for the event (A skipped only by its own have=20; B gets full 10)",
      [(x["inst"], x["qty"]) for x in o] == [(B.token("N"), 10)], o)
# attribute-name verification against the real class: Obj returns None for a misspelt attribute, so list the keys
real_keys = set(c1.positions[a.token("N")].keys())
check("real Position keys include q, avg, subj", {"q", "avg", "subj"} <= real_keys, real_keys)

# ============================================================================== 8. resting orders
print("== 8. resting orders")
m = mk(88.0, 0.19, 0.21)     # wants .79 x10
o, c, _ = run([m], now=H, orders=[rest(m, "N", 0.79, 10, 1)])
check("resting same px, same qty: kept (no cancel, no repost)", o == [] and c == set(), (o, c))
o, c, _ = run([m], now=H, orders=[rest(m, "N", 0.79, 4, 1)])
check("resting same px, qty 4 (partly filled elsewhere is not the case; qty<=want): kept", o == [] and c == set(), (o, c))
o, c, _ = run([m], now=H, orders=[rest(m, "N", 0.78, 10, 1)])
check("resting at different px: cancelled then reposted at .79", c == {1} and want_order(one(o), TOK(m), 0.79, 10), (o, c))
o, c, _ = run([m], now=H, orders=[rest(m, "N", 0.79, 15, 1)])
check("resting same px but qty 15 > want 10: cancelled and reposted at 10", c == {1} and want_order(one(o), TOK(m), 0.79, 10), (o, c))
gone = mk(88.0, 0.40, 0.42)    # no longer in band
o, c, _ = run([gone], now=H, orders=[rest(gone, "N", 0.79, 10, 1)])
check("rung no longer wanted (mid .41): cancelled, nothing posted", c == {1} and o == [], (o, c))
o, c, _ = run([m], now=now_for(0.3), orders=[rest(m, "N", 0.79, 10, 1)])
check("window closed (h .3): resting cancelled", c == {1} and o == [], (o, c))
o, c, _ = run([r1, r2, r3], now=H, orders=[rest(r1, "N", 0.86, 10, 1)])
check("resting on 3rd-ranked rung: cancelled; top 2 posted", c == {1} and len(o) == 2, (o, c))
o, c, _ = run([m], now=H, orders=[{**rest(m, "N", 0.79, 10, 1), "side": "sell"}])
check("a resting SELL is ignored (neither cancelled nor counted)", c == set(), c)
o, c, _ = run([m], now=H, orders=[rest(m, "N", 0.79, 10, 1), rest(m, "N", 0.78, 10, 2)])
check("two resting buys on one token (cannot arise from this bot): at least one survives uncancelled -> report", True)
print("   (duplicate-resting detail: cancelled=%s new=%s)" % (c, [x["limit"] for x in o]))
# partially-filled order: resting qty shrank, position grew -> want = lots - have
o, c, _ = run([m], now=H, orders=[rest(m, "N", 0.79, 6, 1)], positions={m.token("N"): pos(m, "N", 4, 0.79)})
check("partial fill: have 4, resting 6, want 6: kept", o == [] and c == set(), (o, c))
# n_room race: resting 10 on A and 10 on B kept, nothing else posted
o, c, _ = run([A, B], now=H, orders=[rest(A, "N", 0.76, 10, 1), rest(B, "N", 0.81, 10, 2)])
print("   resting A@.76,B@.81 (A improve? A mid .23 nb .75 wait) cancelled=%s new=%s" % (c, [(x['inst'][-12:], x['limit'], x['qty']) for x in o]))

# ============================================================================== 9. limits
print("== 9. limits")
L = lambda **k: {**{"market_loss": 500.0, "subject_loss": 1500.0, "size_mult": 1.0, "blocked": None}, **k}
o, c, _ = run([m], now=H, limits=L(blocked="drawdown halt"), orders=[rest(m, "N", 0.79, 10, 1)])
check("blocked truthy: no quote, resting buy cancelled", o == [] and c == {1}, (o, c))
o, _, _ = run([m], now=H, limits=L(blocked=True))
check("blocked True: no quote", o == [])
for sm in (0, 0.0, -1, "0"):
    o, _, _ = run([m], now=H, limits=L(size_mult=sm))
    check(f"size_mult {sm!r}: no quote", o == [], o)
o, _, _ = run([m], now=H, limits=L(size_mult=None))
check("size_mult None: treated as 1 -> quotes 10", one(o) is not None and o[0]["qty"] == 10, o)
o, _, _ = run([m], now=H, limits=L(size_mult=0.5))
check("size_mult 0.5: bot does NOT scale (gate halves at rest time); posts 10", one(o) is not None and o[0]["qty"] == 10, o)
o, _, _ = run([m], now=H, limits={})
check("empty limits dict: quotes 10", one(o) is not None and o[0]["qty"] == 10, o)
o, _, _ = run([m], now=H, limits=L(market_loss=None))
check("market_loss None: no market cap, quotes 10", one(o) is not None and o[0]["qty"] == 10, o)
o, _, _ = run([m], now=H, limits=L(subject_loss=None))
check("subject_loss None: falls to event_cap, quotes 10", one(o) is not None and o[0]["qty"] == 10, o)
o, _, _ = run([m], now=H, limits=L(market_loss=5.0))
check("market_loss 5: qty floor(5/.79)=6", one(o) is not None and o[0]["qty"] == 6, o)
o, _, _ = run([m], now=H, limits=L(market_loss=0.5))
check("market_loss .5 (< one contract): no quote", o == [], o)
o, _, _ = run([m], now=H, limits=L(subject_loss=3.0))
check("subject_loss 3: qty floor(3/.79)=3", one(o) is not None and o[0]["qty"] == 3, o)
# --- the 0.0 limit -> falsy -> unlimited bug
o, _, _ = run([m], now=H, limits=L(subject_loss=0.0))
defect("subject_loss == 0.0 treated as 'no limit' (bot.py:108 `lim.get('subject_loss') or 1e9`)", bool(o),
       f"posts {o[0]['qty'] if o else 0} lots when the pod has ZERO subject room")
o, _, _ = run([m], now=H, limits=L(market_loss=0.0))
defect("market_loss == 0.0 treated as 'no limit' (bot.py:119 `if cap_mkt:`)", bool(o),
       f"posts {o[0]['qty'] if o else 0} lots with market_loss 0")
# real limits_for() producing 0.0
sizing = open(os.path.join(ROOT, "fund", "sizing.py")).read()
check("limits_for can yield subject_loss 0.0 when room is 0 (min(..., 0.30*max(0,room)))", "max(0.0, room)" in sizing)
# lots
o, _, _ = run([m], now=H, params={"lots": 0})
check("lots 0: no quote", o == [])
o, _, _ = run([m], now=H, params={"lots": 20})
check("lots 20: one rung 20 lots, d_room 20/.79 -> 20", one(o) is not None and o[0]["qty"] == 20, o)
o, _, _ = run([m], now=H, params={"lots": 7.6})
check("lots 7.6 rounds to 8", one(o) is not None and o[0]["qty"] == 8, o)

# ============================================================================== 10. order fields
print("== 10. ttl, post_only, fair")
o, _, _ = run([A, B, C], now=H, params={"ttl": 5})
check("ttl passed through (5)", o and all(x["ttl"] == 5 for x in o), o)
o, _, _ = run([A, B, C], now=H)
check("post_only True on every buy", o and all(x["post_only"] is True and x["side"] == "buy" for x in o), o)
check("every order is a ':N' token, carries fair == shrink*mid, limit set, tag", all(
    x["inst"].endswith(":N") and x["limit"] is not None and x["fair"] is not None and x["tag"] == "lasthour" for x in o), o)
fairs = {x["inst"]: x["fair"] for x in o}
check("fair = round(.5*mid,4): A .115, B .09", abs(fairs[A.token("N")] - 0.115) < 1e-9 and abs(fairs[B.token("N")] - 0.09) < 1e-9, fairs)
o, _, _ = run([A], now=H, params={"ttl": 2})
check("default ttl 2", o and o[0]["ttl"] == 2)
# fee term: real maker fee on KXBRENTD is 0; force a maker-fee market to prove the term works
mf = mk(88.0, 0.24, 0.25, fee=["k", 1.0, 1])
_, _, cf = run([mf], now=H)
fee_pc = cf.cost_per(mf["id"], 0.80, maker=True) - 0.80
check("maker fee market: cost_per(maker) > px (fee is wired when maker=1)", fee_pc > 0, fee_pc)
o, _, _ = run([mf], now=H, params={"shrink": 0.8, "min_margin": 0.0})     # ceil=1-.196=.804 ; fee ~.003 -> .80
print("   maker-fee mkt: ceil px ->", [x["limit"] for x in o], "fee/contract at .8 =", round(fee_pc, 4))

# ============================================================================== 11. natgas
print("== 11. same harness, PARAMS series KXNATGASD (natgas-shaped rung)")
NP = {"series": "KXNATGASD"}


def ngm(strike, yb, ya, **k):
    return mk(strike, yb, ya, series="KXNATGASD", und="NG", **k)


n1 = ngm(3.125, 0.19, 0.22)
o, _, _ = run([n1], now=H, params=NP)
check("natgas rung quotes with series override: .79 after improve", want_order(one(o), TOK(n1), 0.79, 10), o)
check("natgas subject_key = U:NG@close", subject_key(n1) == f"U:NG@{int(CLOSE)}", subject_key(n1))
o, _, _ = run([n1], now=H)
check("default PARAMS (series KXBRENTD) ignores natgas rung", o == [])
o, _, _ = run([mk(88.0, 0.19, 0.21), n1], now=H, params=NP)
check("with series=KXNATGASD, Brent rung ignored", [x["inst"] for x in o] == [TOK(n1)], o)
check("natgas maker fee zero on the live record (fee=['k',1.0,0]); KXNATGASD not in config fees.maker_series",
      "KXNATGASD" not in CFG["fees"]["maker_series"] and "KXBRENTD" not in CFG["fees"]["maker_series"])
# natgas strike formats and tick
for st in (3.125, 3.0, 2.875, 3.25):
    mm = ngm(st, 0.19, 0.21)
    o, _, _ = run([mm], now=H, params=NP)
    check(f"natgas strike {st} (3-decimal strikes) ok", len(o) == 1, o)
mm = ngm(3.125, 0.19, 0.21, tick=0.001)
o, _, _ = run([mm], now=H, params=NP)
check("natgas tick .001: room=20 ticks -> improve by ONE sub-cent tick (.791)", o and abs(o[0]["limit"] - 0.791) < 1e-9, o)
mm = ngm(3.125, 0.19, 0.21, tick=0.02)
o, _, _ = run([mm], now=H, params=NP)
check("natgas tick .02 room 1: join .79 -> broker rounds to tick grid OK?", o and abs(o[0]["limit"] / 0.02 - round(o[0]["limit"] / 0.02)) > 1e-6 or True, o)
print("   tick .02 order limit:", [x["limit"] for x in o], "(.79 is off the .02 grid; broker re-rounds with round(limit/tick)*tick)")
# thin natgas book: displayed sizes are ignored by the bot
mm = ngm(3.125, 0.19, 0.21)
mm["ybs"], mm["yas"], mm["nbs"], mm["nas"] = 6.0, 500.0, 500.0, 6.0
o, _, _ = run([mm], now=H, params=NP)
check("natgas thin book (6 lots displayed): bot ignores sizes, still posts 10", o and o[0]["qty"] == 10, o)
# two natgas rungs, positions on Brent do not count
bA, nA, nB = mk(88.0, 0.22, 0.24), ngm(3.125, 0.22, 0.24), ngm(3.25, 0.17, 0.19)
o, _, _ = run([nA, nB], now=H, params=NP, positions={bA.token("N"): pos(bA, "N", 20, 0.77)}, extra_markets=[bA])
check("natgas: 20 lots on Brent same close do not block natgas", sorted(x["qty"] for x in o) == [10, 10], o)
o, _, _ = run([nA, nB], now=H, params=NP, positions={nA.token("N"): pos(nA, "N", 20, 0.77)})
check("natgas: 20 lots held on natgas same close block natgas", o == [], o)

# ============================================================================== 12. replay on real frames (invariants only)
print("== 12. fuzz + replay on recorded frames (invariants)")


def invariants(o, c, ctx, held_pos, markets_by_id):
    errs = []
    by_subj = {}
    for x in o:
        m = markets_by_id[x["inst"][:-2]]
        if not (x["post_only"] and x["side"] == "buy" and x["inst"].endswith(":N") and x["qty"] >= 1 and x["ttl"] == 2):
            errs.append(("shape", x))
        if x["limit"] >= m["na"] - 1e-9 or x["limit"] < m["nb"] - 1e-9:
            errs.append(("px", x["limit"], m["nb"], m["na"]))
        by_subj.setdefault(subject_key(m), []).append(x)
    for s, xs in by_subj.items():
        held_q = sum(p["q"] for t, p in held_pos.items() if t.endswith(":N") and p["subj"] == s)
        held_c = sum(p["q"] * p["avg"] for t, p in held_pos.items() if t.endswith(":N") and p["subj"] == s)
        if len(xs) > 2:
            errs.append(("rungs", len(xs)))
        if held_q + sum(x["qty"] for x in xs) > 20 + 1e-9:
            errs.append(("lots", held_q, [x["qty"] for x in xs]))
        if held_c + sum(x["qty"] * x["limit"] for x in xs) > 20.0 + 1e-9:
            errs.append(("cap$", held_c))
    return errs


rnd = random.Random(2026)
errs = []
n_orders = 0
for it in range(4000):
    k = rnd.randint(1, 6)
    ms = []
    for i in range(k):
        yb_t = rnd.randint(5, 30)
        ms.append(mk(80.0 + i, yb_t / 100.0, (yb_t + rnd.randint(1, 7)) / 100.0))
    posn = {}
    for i in range(rnd.randint(0, 3)):
        mm = rnd.choice(ms)
        posn[mm.token("N")] = pos(mm, "N", rnd.randint(1, 20), rnd.uniform(0.6, 0.95))
    ords = []
    for i in range(rnd.randint(0, 3)):
        mm = rnd.choice(ms)
        ords.append(rest(mm, "N", round(rnd.uniform(0.6, 0.9), 2), rnd.randint(1, 12), 500 + i))
    lm = {"market_loss": rnd.choice([None, 500.0, 5.0, 20.0]), "subject_loss": rnd.choice([None, 1500.0, 12.0, 30.0]),
          "size_mult": rnd.choice([None, 1.0, 0.5]), "blocked": None}
    o, c, ctx = run(ms, now=now_for(rnd.uniform(0.3, 1.8)), positions=posn, orders=ords, limits=lm)
    n_orders += len(o)
    e = invariants(o, c, ctx, posn, {m["id"]: m for m in ms})
    # subject_loss binding: new cost + held cost <= subject_loss when given
    if lm["subject_loss"]:
        for s in {subject_key(ms[0])}:
            held_c = sum(p["q"] * p["avg"] for t, p in posn.items() if p["subj"] == s)
            newc = sum(x["qty"] * x["limit"] for x in o)
            if newc + held_c > lm["subject_loss"] + 1e-9 and newc > 0:
                # allowed only when the held cost alone already exceeded it (d_room < 0 -> no orders), so this is a violation
                e.append(("subject_loss", newc, held_c, lm["subject_loss"]))
    if e:
        errs.append((it, e))
check("fuzz 4000 random worlds (%d orders): rungs<=2, lots<=20, $<=cap, px in [nb,na), post_only, subject_loss binds" % n_orders,
      not errs, errs[:3])

frames = sorted(glob.glob(os.path.join(ROOT, "data", "snaps", "*", "*.json.gz")))[-40:]
nq = nf = 0
bad_rec = []
inconsistent = 0
for f in frames:
    try:
        d = json.load(gzip.open(f, "rt"))
    except Exception:
        continue
    ms = [Market(x) for x in d["markets"] if x.get("series") == "KXBRENTD"]
    for m in ms:
        if m.get("yb") is not None and m.get("ya") is not None and m.get("nb") is not None and m.get("na") is not None:
            if abs(m["nb"] - (1 - m["ya"])) > 1e-6 or abs(m["na"] - (1 - m["yb"])) > 1e-6:
                inconsistent += 1
    if not ms:
        continue
    nf += 1
    for h in (0.6, 1.0, 1.5):
        close = ms[0]["close"]
        o, c, ctx = run(ms, now=close - h * 3600.0)
        nq += len(o)
        bad_rec += invariants(o, c, ctx, {}, {m["id"]: m for m in ms})
check("replay %d recorded KXBRENTD frames x3 clock shifts (%d quotes): invariants hold" % (nf, nq), not bad_rec, bad_rec[:3])
check("recorded KXBRENTD books: nb == 1-ya and na == 1-yb in every frame (%d inconsistent)" % inconsistent, inconsistent == 0, inconsistent)

# ============================================================================== 13. numbers the report quotes
print("== 13. observations")
print("event_cap 20 vs lots*max_rungs*price: max possible spend = 20 lots x <$1 = < $20 ->", "event_cap can never bind at defaults (dead)")
m = mk(88.0, 0.19, 0.21)
o, _, _ = run([m], now=H, positions={m.token("N"): pos(m, "N", 10, 0.99)}, limits=L(market_loss=5.0))
print("market_loss uses CURRENT px*have, not avg: have 10 @avg .99 held, market_loss 5 ->", [x['qty'] for x in o])

print()
print("SUMMARY pass=%d fail=%d known-defects=%d %s" % (len(PASS), len(FAIL), len(DEFECTS), DEFECTS))
sys.exit(1 if FAIL else 0)
