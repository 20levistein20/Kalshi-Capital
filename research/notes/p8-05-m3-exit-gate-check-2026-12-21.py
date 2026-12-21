#!/usr/bin/env python3
"""Deterministic unit-style check for P8 mutant m3 (OVERREACT-805): exit re-issue, no over-sell, calendar gate.

Run:  python3 research/notes/p8-05-m3-exit-gate-check-2026-12-21.py
Read-only against the engine: it builds the REAL engine.sdk.Context and the REAL engine.broker.Broker (post-only
legality, taker fills at 50% of displayed size, resting-order bookkeeping) around a scripted market, ticks the strategy by
hand, executes its orders through the broker, and asserts. Nothing is written; no data/ is read; no network.
The same scripted worlds are run through m1 (the seated P8-03 file) for contrast. Exit status 1 on any failed assert.
Market ids here are synthetic (no dated tickers).
"""
import importlib
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from engine.broker import Broker                      # noqa: E402
from engine.model import Market, Obj, new_account      # noqa: E402
from engine.perptape import PerpHistory                # noqa: E402
from engine.sdk import Context, History                # noqa: E402

CFG = json.load(open(ROOT / "config" / "fund.json"))
T0 = 1796126820.0                  # an arbitrary epoch second; only differences matter
DT = 1840.0                        # the live slow-tick cadence (30 min 40 s)
M1 = "strategies.p8_flow.p8_ladder_overreaction_fade_m1"
M3 = "strategies.p8_flow.p8_ladder_overreaction_fade_m3"
FAILS = []


def check(cond, msg):
    print(("  PASS  " if cond else "  FAIL  ") + msg)
    if not cond:
        FAILS.append(msg)


class HaltGate:
    """Stands in for the fund gate when the HALT file exists: the broker refuses every order (sells too)."""
    halt = True


def rung(tail, close, yb, ya, ybs=500.0, yas=500.0, series="KXBRENTD", floor=88.0, lv=None):
    m = {"id": "K:%s-CHK-%s" % (series, tail), "title": tail, "event": "K:" + series + "-CHK", "series": series, "close": close,
         "status": "active", "yb": yb, "ya": ya, "ybs": ybs, "yas": yas, "nb": round(1 - ya, 4), "na": round(1 - yb, 4),
         "nbs": yas, "nas": ybs, "last": None, "vol": 1000.0, "vol24": 500.0, "oi": 100.0, "fee": ["k", 1.0, 0],
         "tick": 0.01, "min": 1, "strike": {"type": "greater", "floor": floor, "cap": None}}
    if lv:
        m["lv"] = lv
    return m


def perp(open_=1, ref=0.88):
    return {"bid": ref - 0.0005, "ask": ref + 0.0005, "bs": 100.0, "as": 100.0, "last": ref, "ref": ref, "mark": ref,
            "cs": 0.01, "open": open_}


class Rig:
    def __init__(self, module, extra_perps=("KXGOLDPERP", "KXWTIFUTURE")):
        cls = [v for v in vars(importlib.import_module(module)).values()
               if isinstance(v, type) and getattr(v, "POD", None) == "P8" and v.__module__ == module][0]
        self.strat = cls()
        self.acct = new_account("CHK-1", "P8", 100000.0, T0)
        self.frames, self.tape, self.tick_no, self.extra = [], {}, 100, extra_perps
        self.violations = []

    def step(self, now, markets, brent_open=1, halt=False, trades=None):
        self.tick_no += 1
        by_id = {m["id"]: Market(m) for m in markets}
        perps = {"KXBRENTFUTURE": perp(brent_open)}
        for t in self.extra:
            perps[t] = perp(1)
        pv = {"P:" + t: Obj(q) for t, q in perps.items()}
        for t, q in perps.items():
            self.tape.setdefault(t, []).append([round(now), q["bid"], q["ask"], q["last"], q["ref"]])
        view = {"markets": list(by_id.values()), "by_id": by_id, "trades": trades or {}, "ext": {}, "settled": {}, "perps": pv,
                "perp_hist": PerpHistory(self.tape, {}, None), "rules": {}, "ok": True}
        frames = self.frames[-47:] + [(now, {m["id"]: m for m in markets})]
        self.frames.append(frames[-1])
        broker = Broker(CFG, now, self.tick_no, by_id, trades or {}, HaltGate() if halt else None, perps=pv)
        broker.process_resting(self.acct)
        pos0 = {k: v["q"] for k, v in self.acct["pos"].items()}
        rej0 = self.acct["rej"]
        ctx = Context(now=now, tick=self.tick_no, bot="CHK-1", pod="P8", cfg=CFG, acct=self.acct, equity=100000.0, view=view,
                      history=History(frames), limits={})
        self.strat.on_tick(ctx)
        orders = list(ctx.orders)
        surv = {}                                               # resting sells that survive the strategy's own cancels
        for o in self.acct["orders"]:
            if o["side"] == "sell":
                surv[o["inst"]] = surv.get(o["inst"], 0.0) + o["qty"]
        new = {}
        for o in orders:
            if o["side"] == "sell":
                new[o["inst"]] = new.get(o["inst"], 0.0) + o["qty"]
        for tok, n in new.items():                              # the over-sell invariant, checked on every tick of every scenario
            if n + surv.get(tok, 0.0) > pos0.get(tok, 0.0) + 1e-9:
                self.violations.append((self.tick_no, tok, n, surv.get(tok, 0.0), pos0.get(tok, 0.0)))
        for o in orders:
            broker.execute(self.acct, o)
        json.dumps(self.acct["mem"])                            # the strategy's memory must stay JSON-serialisable
        return {"orders": [(o["side"], o["inst"][-3:], o["qty"], o["limit"], "post" if o["post_only"] else "taker", o["tag"])
                           for o in orders],
                "rej": self.acct["rej"] - rej0, "why": self.acct["last_reject"] if self.acct["rej"] > rej0 else None,
                "fills": [(f["side"], f["qty"], f["px"]) for f in broker.fills],
                "pos": {k[-3:]: v["q"] for k, v in self.acct["pos"].items()},
                "rest": [(o["side"], o["inst"][-3:], o["qty"], o["limit"]) for o in self.acct["orders"]],
                "state": json.loads(json.dumps(self.acct["mem"].get("fades", {}))), "broker": broker}

    def pos(self, tail, side="Y", series="KXBRENTD"):
        return self.acct["pos"].get("K:%s-CHK-%s:%s" % (series, tail, side), {}).get("q", 0.0)


CL = T0 + 10 * 3600.0              # a close 10 hours out (inside the 30 h entry window, outside the 40 min stop)


def enter(rig, bid_sz=500.0):
    """Tick 0 prior mid .50, tick 1 mid .40 (a -0.10 unexplained jump): the strategy buys YES, 250 lots (50% of 500 shown)."""
    rig.step(T0, [rung("R", CL, 0.49, 0.51, ybs=bid_sz)])
    return rig.step(T0 + DT, [rung("R", CL, 0.39, 0.41, ybs=bid_sz, yas=500.0)])


def world(q, t, **k):              # quotes for the one rung R at tick time t
    return [rung("R", CL, q[0], q[1], **k)]


def s1_refused_reverted_exit():
    print("\nS1  a refused 'reverted' exit is re-issued next tick (HALT refuses every order at the first exit tick)")
    for name, mod in (("m3", M3), ("m1", M1)):
        r = Rig(mod)
        e = enter(r)
        check(r.pos("R") == 250.0, "%s: entry through the strategy filled 250 YES lots (got %s)" % (name, r.pos("R")))
        t = T0 + 2 * DT
        a = r.step(t, world((0.46, 0.48), t), halt=True)
        b = r.step(t + DT, world((0.46, 0.48), t))
        c = r.step(t + 2 * DT, world((0.46, 0.48), t))
        d = r.step(t + 3 * DT, world((0.46, 0.48), t))
        print("   %s  t2 halt: orders=%s rej=%d (%s)" % (name, a["orders"], a["rej"], a["why"]))
        print("   %s  t3 free: orders=%s resting=%s" % (name, b["orders"], b["rest"]))
        print("   %s  t4     : orders=%s resting=%s fills=%s" % (name, c["orders"], c["rest"], c["fills"]))
        print("   %s  t5     : orders=%s pos=%s" % (name, d["orders"], d["pos"]))
        check(a["rej"] == 1 and a["why"].startswith("HALT") and a["pos"].get("R:Y") == 250.0,
              "%s: the exit at t2 was refused (HALT), position still 250 afterwards" % name)
        check(any(o[0] == "sell" for o in b["orders"]), "%s: a sell is re-issued at t3, the tick after the refusal" % name)
        check(not r.violations, "%s: never sold more than held (violations: %s)" % (name, r.violations))
        if name == "m3":
            check(b["orders"][0][4] == "post" and b["orders"][0][2] == 250 and b["orders"][0][3] == 0.47,
                  "m3: t3 re-issue is a passive sell of the full 250 at 0.47 (bid 0.46 + one tick, legal)")
            check(c["orders"] and c["orders"][0][4] == "taker", "m3: passive exit did not fill, so at t4 (2 ticks after the trigger) it falls to a taker close")
            check(r.pos("R") == 0.0 and "K:KXBRENTD-CHK-R:Y" not in d["state"], "m3: flat after the taker fallback and the trade state is dropped only then")


def s2_horizon_exit():
    print("\nS2a a horizon exit into a thin bid sells 100 lots a tick (50% of 200 shown): m1 drops its state, m3 keeps selling")
    out = {}
    for name, mod in (("m3", M3), ("m1", M1)):
        r = Rig(mod)
        enter(r, bid_sz=200.0)
        held = r.pos("R")
        rows = []
        for i in range(2, 14):
            t = T0 + i * DT
            s = r.step(t, world((0.39, 0.41), t, ybs=200.0))
            rows.append((i, s["orders"][0][4:6] if s["orders"] else None, s["fills"], s["pos"]))
        out[name] = (held, rows, r)
        print("   %s  entry lots %s; per tick (tick, order, fills, position):" % (name, held))
        for row in rows:
            print("        ", row)
    h3, rows3, r3 = out["m3"]
    h1, rows1, r1 = out["m1"]
    check(r3.pos("R") == 0.0, "m3: position flat after the horizon exit worked through the thin bid (%s lots left)" % r3.pos("R"))
    check(r1.pos("R") > 0.0 and not r1.acct["mem"]["fades"], "m1: position still held (%s lots) with NO trade state and no resting exit: the orphan" % r1.pos("R"))
    sold3 = sum(f[1] for row in rows3 for f in row[2] if f[0] == "sell")
    check(sold3 == h3, "m3: sold exactly what it held (%s of %s), never more" % (sold3, h3))
    check(not r3.violations, "m3: over-sell invariant held on every tick (violations: %s)" % r3.violations)
    check(r3.acct["mem"].get("xstat", {}).get("reissue", 0) >= 2, "m3: counted re-issues in memory (xstat %s)" % r3.acct["mem"].get("xstat"))
    print("\nS2b the horizon taker sell is refused (HALT at the horizon tick, lifted next tick): m1 orphans 250 lots, m3 re-issues")
    for name, mod in (("m3", M3), ("m1", M1)):
        r = Rig(mod)
        enter(r)
        rows = []
        for i in range(2, 11):
            t = T0 + i * DT
            s = r.step(t, world((0.39, 0.41), t), halt=(i == 7))
            rows.append((i, s["orders"][0][4:6] if s["orders"] else None, s["rej"], s["fills"], s["pos"]))
        print("   %s  per tick (tick, order, rejects, fills, position):" % name)
        for row in rows[4:]:
            print("        ", row)
        if name == "m3":
            check(rows[6][0] == 8 and rows[6][1] == ("taker", "exit horizon") and rows[6][4] == {} and not r.violations,
                  "m3: tick 8 (the tick after the refusal) re-issues the horizon sell and the position goes flat")
        else:
            check(r.pos("R") == 250.0 and not r.acct["mem"]["fades"], "m1: refused once at the horizon, state dropped, 250 lots sit with no exit forever")


def s3_crossing_refusal_cause():
    print("\nS3  the live reject: a post-only sell priced off the summary bid crosses a better depth bid")
    for name, mod in (("m1", M1), ("m3", M3)):
        r = Rig(mod)
        enter(r)
        t = T0 + 2 * DT
        lv = {"yes": [[0.47, 500.0], [0.46, 500.0]], "no": [[0.52, 500.0]]}      # depth best yes bid 0.47; summary yb 0.46
        s = r.step(t, [rung("R", CL, 0.46, 0.50, lv=lv)])
        print("   %s  orders=%s rej=%d (%s) resting=%s" % (name, s["orders"], s["rej"], s["why"], s["rest"]))
        if name == "m1":
            check(s["rej"] == 1 and "cross the bid" in (s["why"] or ""), "m1: reproduces the desk's reject text ('post_only sell would cross the bid')")
        else:
            check(s["rej"] == 0 and len(s["rest"]) == 1 and s["rest"][0][2] == 250.0 and s["rest"][0][3] == 0.48,
                  "m3: prices off the better of summary and depth bid (0.47 + tick = 0.48), legal, rests")


def blocked_case(module, kind, decision):
    """kind 'close' or 'reopen'; decision = index of the tick whose jump is the entry signal. Returns (buy emitted?, sell emitted?)."""
    r = Rig(module)
    held = "K:KXBRENTD-CHK-P:Y"
    r.acct["pos"][held] = {"q": 1000.0, "avg": 0.5, "fee": 0.0, "open": T0, "real": 0.0, "mk": 0.5, "mm": None, "subj": "chk",
                           "t": "chk", "close": CL, "bq": 0.0, "fsum": 0.0}
    r.acct["mem"]["fades"] = {held: [r.tick_no - 20, 0.6, 0.5, "Y", 0.5]}        # entered 20 ticks ago: its horizon exit is due every tick
    seq = []
    for i in range(0, decision + 1):
        t = T0 + i * DT
        mid = 0.50 if i < decision else 0.40
        ms = [rung("A", CL, mid - 0.01, mid + 0.01), rung("P", CL, 0.49, 0.51, ybs=20.0, floor=80.0)]
        if kind == "close" and i == 0:
            ms.append(rung("E", T0 + 1200.0, 0.49, 0.51))                        # a rung of the same series that closes 20 min in
        s = r.step(t, ms, brent_open=(0 if (kind == "reopen" and i == 0 and decision > 0) else 1))
        seq.append(s)
    last = seq[-1]
    return any(o[0] == "buy" for o in last["orders"]), any(o[0] == "sell" and o[1] == "P:Y"[-3:] for o in last["orders"]), r


def s4_calendar_gate():
    print("\nS4  calendar gate: entries blocked after a series close and after a perp reopen; held positions still managed")
    print("    (a rung P is held with its horizon exit due on every tick; rung A has a -0.10 unexplained jump at the decision tick;")
    print("     m1 sells P once into its thin bid and drops the state, so its 'exit sell' column is False after the first tick: that is the orphan defect)")
    cases = [("control: no close, perp open", "none", 1), ("series closed 10.7 min ago", "close", 1),
             ("series closed 41 min ago", "close", 2), ("series closed 72 min ago", "close", 3)]
    cases += [("control: perp open throughout", "none", 1), ("perp reopened this tick", "reopen", 1),
              ("perp reopened 1 tick ago", "reopen", 2), ("perp reopened 2 ticks ago", "reopen", 3)]
    expect = {"control: no close, perp open": True, "series closed 10.7 min ago": False, "series closed 41 min ago": False,
              "series closed 72 min ago": True, "control: perp open throughout": True, "perp reopened this tick": False,
              "perp reopened 1 tick ago": False, "perp reopened 2 ticks ago": True}
    for label, kind, dec in cases:
        res = {}
        for name, mod in (("m3", M3), ("m1", M1)):
            buy, sell, r = blocked_case(mod, kind, dec)
            res[name] = (buy, sell)
            if name == "m3" and r.violations:
                check(False, "over-sell in gate case %s: %s" % (label, r.violations))
        print("   %-34s m1: entry=%-5s exit sell=%-5s | m3: entry=%-5s exit sell=%-5s" % (label, res["m1"][0], res["m1"][1], res["m3"][0], res["m3"][1]))
        check(res["m3"][0] == expect[label], "m3 entry at '%s' is %s" % (label, "allowed" if expect[label] else "blocked"))
        check(res["m3"][1], "m3 still issues the exit sell for the held rung at '%s' (the gate never blocks exits)" % label)
        check(res["m1"][0], "m1 (no gate) emits the entry at '%s'" % label)


def s5_pull_resting_entries():
    print("\nS5  resting entry orders are pulled while a perp is closed or about to close; exits are not")
    r = Rig(M3)
    day = 86400.0
    base = T0 - (T0 % day) + day          # a UTC midnight
    r.step(base + 21 * 3600.0 + 1800.0, [rung("A", base + 3 * day, 0.49, 0.51)], brent_open=1)     # 21:30 open
    r.step(base + 22 * 3600.0 + 120.0, [rung("A", base + 3 * day, 0.49, 0.51)], brent_open=0)      # 22:02 closed: learns a close ~21:30
    r.step(base + 23 * 3600.0 + 1800.0, [rung("A", base + 3 * day, 0.49, 0.51)], brent_open=1)     # 23:30 reopened
    print("   learned close times of day (s): %s" % r.acct["mem"]["cal"]["perp"]["KXBRENTFUTURE"]["closes"])
    buy_o = {"id": 901, "inst": "K:KXBRENTD-CHK-A:Y", "side": "buy", "qty": 40.0, "limit": 0.45, "exp": 10 ** 9, "ts": base, "tag": "x", "q_ahead": 0.0}
    sell_o = {"id": 902, "inst": "K:KXBRENTD-CHK-A:N", "side": "sell", "qty": 10.0, "limit": 0.60, "exp": 10 ** 9, "ts": base, "tag": "x", "q_ahead": 0.0}
    r.acct["orders"] = [dict(buy_o), dict(sell_o)]
    r.acct["pos"]["K:KXBRENTD-CHK-A:N"] = {"q": 10.0, "avg": 0.5, "fee": 0.0, "open": base, "real": 0.0, "mk": 0.5, "mm": None,
                                          "subj": "chk", "t": "chk", "close": base + 3 * day, "bq": 0.0, "fsum": 0.0}
    r.step(base + day + 19 * 3600.0, [rung("A", base + 3 * day, 0.49, 0.51)], brent_open=1)         # next day 19:00, 2.5 h before
    check([o["id"] for o in r.acct["orders"]] == [901, 902], "perp open, learned close 2.5 h away: resting buy kept (ids %s)" % [o["id"] for o in r.acct["orders"]])
    r.step(base + day + 21 * 3600.0, [rung("A", base + 3 * day, 0.49, 0.51)], brent_open=1)        # 21:00, 30 min before 21:30
    ids = [o["id"] for o in r.acct["orders"]]
    check(ids == [902], "perp open, learned close 30 min away: resting buy pulled, resting sell kept (ids %s)" % ids)
    r.acct["orders"] = [dict(buy_o), dict(sell_o)]
    r.step(base + day + 22 * 3600.0 + 600.0, [rung("A", base + 3 * day, 0.49, 0.51)], brent_open=0)  # closed now
    ids = [o["id"] for o in r.acct["orders"]]
    check(ids == [902], "perp closed: resting buy pulled, resting sell kept (ids %s)" % ids)
    print("   xstat: %s" % r.acct["mem"].get("xstat"))


def s6_state_lifecycle():
    print("\nS6  trade state survives a closed market and an orphaned position; it ends only when the position is flat")
    r = Rig(M3)
    enter(r)
    tok = "K:KXBRENTD-CHK-R:Y"
    s = r.step(T0 + 2 * DT, [])                                   # the rung is no longer listed (closed, awaiting settlement)
    check(tok in s["state"] and r.pos("R") == 250.0, "closed market, 250 lots held: trade state kept (m1 would drop it)")
    r.step(T0 + 3 * DT, world((0.39, 0.41), 0))
    r.acct["pos"][tok]["q"] = 0.0
    del r.acct["pos"][tok]                                        # settlement removes the position
    s = r.step(T0 + 4 * DT, world((0.39, 0.41), 0))
    check(tok not in s["state"], "position gone (settled): trade state dropped")
    r2 = Rig(M3)
    orphan = "K:KXBRENTD-CHK-R:Y"
    r2.acct["pos"][orphan] = {"q": 100.0, "avg": 0.5, "fee": 0.0, "open": T0, "real": 0.0, "mk": 0.5, "mm": None, "subj": "chk", "t": "chk",
                              "close": CL, "bq": 0.0, "fsum": 0.0}
    sold_at = None
    for i in range(0, 10):
        t = T0 + i * DT
        s = r2.step(t, world((0.49, 0.51), t))
        if i == 0:
            check(orphan in s["state"], "a held position with no state is adopted on the first tick (xstat %s)" % r2.acct["mem"].get("xstat"))
        if any(o[0] == "sell" for o in s["orders"]) and sold_at is None:
            sold_at = i
    check(sold_at == 6 and r2.pos("R") == 0.0, "adopted position exits at its restarted horizon (6 ticks later; sold at tick %s, flat=%s)" % (sold_at, r2.pos("R") == 0.0))


def main():
    s1_refused_reverted_exit()
    s2_horizon_exit()
    s3_crossing_refusal_cause()
    s4_calendar_gate()
    s5_pull_resting_entries()
    s6_state_lifecycle()
    print("\n%s: %d failed assert(s)" % ("FAIL" if FAILS else "ALL PASS", len(FAILS)))
    for f in FAILS:
        print("  - " + f)
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
