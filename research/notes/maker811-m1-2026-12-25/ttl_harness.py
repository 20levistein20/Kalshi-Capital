"""Deterministic ttl harness: real Broker + real Context + real bot on_tick, synthetic book, no network."""
import json, sys, pathlib, copy
ROOT = pathlib.Path("/home/claude/kalshi-capital"); sys.path.insert(0, str(ROOT))
from engine.broker import Broker
from engine.model import Obj, new_account
from engine.runner import build_view
from engine.sdk import Context, History
from strategies.p8_flow.p8_fastclock_flat_maker import FastClockFlatMaker

CFG = json.load(open(ROOT / "config/fund.json"))
T0 = 1_800_000_000.0; MID = "K:KXGOLDD-26DEC31-T4500"
def mkt(now, yb=0.40):
    return {"id": MID, "title": "x", "event": "KXGOLDD-26DEC31", "series": "KXGOLDD", "close": now + 48*3600,
            "yb": yb, "ya": yb + 0.05, "ybs": 50, "yas": 50, "nb": round(0.95 - yb, 4), "na": round(1 - yb, 4), "nbs": 50, "nas": 50,
            "tick": 0.01, "status": "active", "fee": ["k", 0.07, 0],
            "lv": {"yes": [[yb, 50], [yb - 0.01, 80]], "no": [[round(0.95 - yb, 4), 50], [round(0.94 - yb, 4), 80]]}}

class Sim:
    def __init__(self, ttl):
        self.ttl = ttl; self.acct = new_account("MK", "P8", 10000.0, T0)
        self.n = 0; self.slow_ts = None; self.i = 0; self.log = []; self.fills = []
        self.bot = FastClockFlatMaker(); self.bot.perp_state = lambda c, p: "flat"
        if ttl != 1:  # same bot, ttl swapped by text-patching a copy of the class method via wrapper on ctx.buy
            pass
    def tick(self, prints=None, yb=0.40, err=False, paused=False, view_ok=True):
        now = T0 + 120 * self.i; slow_s = CFG["tick"]["slow_minutes"] * 60
        is_slow = self.slow_ts is None or now - self.slow_ts >= slow_s - 20          # engine/runner.py:158
        tick_no = self.n + (1 if is_slow else 0)                                       # :159
        snap = {"ts": now, "ok": True, "markets": [mkt(now, yb)]}
        view = build_view(snap, {}); view["perps"] = {}; view["perp_hist"] = None; view["rules"] = {}
        tr = {MID: prints or []}
        br = Broker(CFG, now, tick_no, view["by_id"], tr, None, perps={})
        a = self.acct; before = [(o["id"], o["exp"]) for o in a["orders"]]
        f = []
        if view_ok: f = br.process_resting(a)                                           # runner.py:416
        after_pr = [(o["id"], o["exp"], round(o["q_ahead"], 1)) for o in a["orders"]]
        placed = []
        if paused: br.cancel_buys(a)                                                    # runner.py:428
        elif view_ok and (is_slow or True):
            ctx = Context(now=now, tick=tick_no, bot="MK", pod="P8", cfg=CFG, acct=a, equity=10000.0, view=view,
                          history=History([]), limits={"size_mult": 1.0, "blocked": False})
            seen_resting = [o.id for o in ctx.resting]
            if err: pass                                                                # on_tick raises: nothing executed
            else:
                self.bot.on_tick(ctx)
                for o in ctx.orders: o["ttl"] = self.ttl if o.get("ttl") else o.get("ttl")  # ttl override for the what-if
                for o in ctx.orders: br.execute(a, o)
            placed = [(o["id"], o["inst"][-1], o["limit"], o["exp"], o["q_ahead"]) for o in a["orders"] if o["id"] > (max([x[0] for x in before] or [0]))]
        else: seen_resting = None
        self.log.append(dict(i=self.i, slow=is_slow, tick_no=tick_no, before=before, after_pr=after_pr, fills=[(x.get("qty"), x.get("px")) if isinstance(x, dict) else x for x in f],
                             seen=seen_resting if not paused else "paused", placed=placed))
        if is_slow: self.slow_ts = now; 
        self.n = tick_no; self.i += 1
        return self.log[-1]

def show(l): print(f"  i={l['i']:2d} slow={int(l['slow'])} tick_no={l['tick_no']} resting_in={l['before']} -> after process_resting={l['after_pr']} fills={len(l['fills'])} ctx.resting seen by on_tick={l['seen']} placed(id,tok,limit,exp,q_ahead)={l['placed']}")

print("=== (a)(b)(c) ttl=1, 17 ticks, no prints; fast tick every 120 s, slow when >=1780 s since last slow")
s = Sim(1)
for _ in range(17): show(s.tick())
print("\n=== (c) _queue_ahead direct, book yes bids .40x50 .39x80, no bids .55x50 .54x80")
b = Broker(CFG, T0, 1, build_view({"ts": T0, "ok": True, "markets": [mkt(T0)]}, {})["by_id"], {}, None)
m = b.book[MID]
for px in (0.41, 0.40, 0.39, 0.38): print(f"  YES buy @ {px}: q_ahead={b._queue_ahead(m,'Y','buy',px)}")
print(f"  NO  buy @ 0.56: {b._queue_ahead(m,'N','buy',0.56)}  @0.55: {b._queue_ahead(m,'N','buy',0.55)}")
print("  re-post after the best bid moves (yb .40->.41, someone else at .41): bot wants .42, reprices; q_ahead of new:")
s = Sim(1)
for _ in range(5): s.tick()
l = s.tick(yb=0.41); show(l)

def scenario_print(ttl):
    s = Sim(ttl)
    for _ in range(14): s.tick()                  # i=0..13 ; order posted i=4
    s.tick()                                     # i=14 last fast tick before boundary (t=1680)
    # YES-buy order at .41 is hit by a taker buying NO at yp<=.41: print ts between i=14 (t=T0+1680) and i=15 (T0+1800)
    pr = [{"ts": T0 + 1740, "yp": 0.41, "n": 100, "side": "no"}]
    l = s.tick(prints=pr)                        # i=15: the slow tick
    show(l)
    return s
print("\n=== (d) print at T0+1740 (between fast tick i=14 at +1680 and slow tick i=15 at +1800), ttl=1")
s1 = scenario_print(1); print("  position after:", {k: v["q"] for k, v in s1.acct["pos"].items()}, "orders:", [(o['id'], o['exp']) for o in s1.acct['orders']])
print("=== same print, ttl=2")
s2 = scenario_print(2); print("  position after:", {k: v["q"] for k, v in s2.acct["pos"].items()}, "orders:", [(o['id'], o['exp']) for o in s2.acct['orders']])
print("=== control: same print arriving at a fast tick (i=9 at +1080, print +1000) with ttl=1")
s = Sim(1)
for _ in range(9): s.tick()
l = s.tick(prints=[{"ts": T0 + 1000, "yp": 0.41, "n": 100, "side": "no"}]); show(l)
print("  position after:", {k: v["q"] for k, v in s.acct["pos"].items()})

print("\n=== (e) stale-order lifetime: on_tick raises from i=6 on (order posted i=4), view ok; ttl=1 vs 2")
for ttl in (1, 2):
    s = Sim(ttl)
    for _ in range(6): s.tick()
    life = None
    for k in range(6, 6 + 40):
        l = s.tick(err=True)
        if not s.acct["orders"]:
            life = (k, (k - 4) * 2); break
    print(f"  ttl={ttl}: orders gone at tick i={life[0]} -> stale lifetime {life[1]} min after posting at i=4")
print("=== paused bot: cancel_buys on the first paused tick (runner.py:428-429), either ttl")
s = Sim(2)
for _ in range(6): s.tick()
print("  resting before pause:", len(s.acct["orders"])); s.tick(paused=True); print("  resting after 1 paused tick:", len(s.acct["orders"]))
