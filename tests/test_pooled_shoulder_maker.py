"""strategies/p8_flow/p8_daily_shoulder_pool_maker.py: the pooled daily shoulder as a post-only book (Fable run
2027-01-02 12:42Z).

A declared mutant of the taker file with ONE change: the NO is bought by a resting bid one tick inside the best NO
bid. These tests pin the cell it shares with its parent (six series, the settle instant, the band) and what makes
it a maker that cannot hurt itself: it never sends a taker order, it quotes only where the spread has room, it pulls
a bid the tick its rung leaves the cell, and what is resting counts against every cap as if it were filled."""
import json
import pathlib

from engine.model import Market, Obj
from engine.sdk import split_token
from strategies.p8_flow.p8_daily_shoulder_pool import DailyShoulderPool
from strategies.p8_flow.p8_daily_shoulder_pool_maker import DailyShoulderPoolMaker as Maker

ROOT = pathlib.Path(__file__).resolve().parent.parent
NOW = 1_800_000_000.0
SIX = {"KXAAAGASD", "KXBRENTD", "KXDIESELD", "KXGOLDD", "KXSILVERD", "KXWTI"}


def rung(series, day="27JAN05", k="T1", yb=0.14, ya=0.17, h=1.0, kind="greater", **kw):
    ev = f"K:{series}-{day}"
    return Market({"id": f"{ev}-{k}", "event": ev, "series": series, "close": NOW + h * 3600.0, "yb": yb, "ya": ya,
                   "ybs": 400.0, "yas": 400.0, "strike": {"type": kind, "floor": 1.0, "cap": None}, **kw})


class Ctx:
    def __init__(self, markets, positions=None, limits=None, resting=None, maker_fee=0.0):
        self.now, self.markets = NOW, markets
        self.limits = Obj(limits or {})
        self._pos = positions or {}
        self._resting = resting or []
        self.maker_fee = maker_fee
        self.orders, self.cancels, self.logs, self.watched = [], [], [], []

    @property
    def positions(self):
        return {k: Obj(v) for k, v in self._pos.items()}

    @property
    def resting(self):
        return [Obj(o) for o in self._resting]

    def get(self, tok):
        mid = split_token(tok)[0]
        return next((m for m in self.markets if m.id == mid), None)

    def pos(self, tok):
        return (self._pos.get(tok) or {}).get("q", 0.0)

    def cost_per(self, mid, px, maker=False):
        return px + (self.maker_fee if maker else 0.07) * px * (1.0 - px)

    def buy(self, tok, qty, fair, limit=None, post_only=False, ttl=None, tag=""):
        self.orders.append({"tok": tok, "qty": qty, "fair": fair, "limit": limit, "post_only": post_only, "ttl": ttl})

    def sell(self, *a, **kw):                                      # the file sells nothing
        raise AssertionError("the maker must never sell")

    def cancel(self, oid):
        self.cancels.append(oid)

    def watch(self, *mids):
        self.watched.extend(mids)

    def log(self, msg):
        self.logs.append(msg)


def run(markets, params=None, **kw):
    ctx = Ctx(markets, **kw)
    Maker(params).on_tick(ctx)
    return ctx


def at_risk(ctx):
    return sum(o["qty"] * o["limit"] for o in ctx.orders)


def test_the_cell_is_the_parents_and_the_lag_is_the_configs():
    fine = json.loads((ROOT / "config" / "fund.json").read_text(encoding="utf-8"))["fine"]
    assert Maker.PARAMS["settle_lag_s"] == {k: float(v) for k, v in fine["settle_offset_s"].items() if k in SIX}
    assert Maker.PARAMS["settle_lag_since"] == {k: float(v) for k, v in fine["settle_offset_since"].items() if k in SIX}
    assert Maker.GROUPS == DailyShoulderPool.GROUPS and set(Maker.GROUPS) == SIX
    for k in ("h_lo", "max_spread", "mid_lo", "mid_hi", "shrink", "edge_min", "px_cap", "max_rungs",
              "event_cap_usd", "group_cap_usd", "open_cap_usd"):
        assert Maker.PARAMS[k] == DailyShoulderPool.PARAMS[k], k   # one change: how the NO is bought (and when)
    assert Maker.CADENCE == "fast"


def test_every_order_is_a_post_only_no_bid_one_tick_inside_and_never_a_taker():
    ms = [rung(s, h=5.0 if s == "KXWTI" else 1.0) for s in sorted(SIX)] \
        + [rung("KXNATGASD"), rung("KXCOPPERD"), rung("KXTTFD"), rung("KXGOLDW")]
    ctx = run(ms)
    assert {o["tok"].split(":")[1].split("-")[0] for o in ctx.orders} <= SIX and ctx.orders
    for o in ctx.orders:
        assert o["post_only"] is True and o["tok"].endswith(":N") and o["ttl"] == Maker.PARAMS["ttl"]
        assert o["limit"] == round(1.0 - 0.17 + 0.01, 4)           # the best NO bid (1 - YES ask) plus one tick
        assert o["limit"] < round(1.0 - 0.14, 4)                   # under the NO ask: it cannot cross
        assert 0.0 < o["fair"] < 0.14 and o["qty"] >= 1
        assert (1.0 - o["fair"]) - o["limit"] >= Maker.PARAMS["edge_min"]


def test_no_room_in_the_spread_means_no_quote():
    assert run([rung("KXGOLDD", yb=0.15, ya=0.16)]).orders == []   # one tick wide: only the end of the queue is free
    assert len(run([rung("KXGOLDD", yb=0.15, ya=0.17)]).orders) == 1
    # a half-cent ladder: room is counted in the market's own ticks
    half = run([rung("KXGOLDD", yb=0.15, ya=0.16, tick=0.005)])
    assert [o["limit"] for o in half.orders] == [round(1.0 - 0.16 + 0.005, 4)]


def test_the_window_runs_to_the_settle_instant_and_the_band_is_the_cells():
    assert run([rung("KXGOLDD", h=0.4)]).orders == []              # too close to the print
    assert len(run([rung("KXGOLDD", h=2.0)]).orders) == 1          # the window opens two hours out
    assert run([rung("KXGOLDD", h=2.1)]).orders == []
    assert len(run([rung("KXWTI", h=5.5)]).orders) == 1            # WTI: settle 1.5 h away, stated close 5.5 h
    assert run([rung("KXWTI", h=1.0)]).orders == []                # decided three hours ago
    assert len(run([rung("KXWTI", h=9.0, st=NOW + 3600.0)]).orders) == 1
    assert run([rung("KXGOLDD", yb=0.26, ya=0.29)]).orders == []   # mid 27.5c: above the band
    assert run([rung("KXGOLDD", yb=0.06, ya=0.09)]).orders == []   # mid 7.5c: below it
    assert run([rung("KXGOLDD", yb=0.10, ya=0.17)]).orders == []   # 7c wide: a stale or empty book
    assert run([rung("KXGOLDD", kind="less")]).orders == []
    assert run([rung("KXGOLDD", yb=None)]).orders == []
    assert run([rung("KXGOLDD", ya=None)]).orders == []


def test_resting_bids_count_against_the_event_group_and_open_caps():
    p = Maker.PARAMS
    one = run([rung("KXBRENTD", k=f"T{i}", yb=0.11 + 0.03 * i, ya=0.14 + 0.03 * i) for i in range(3)])
    assert len(one.orders) == 2 and at_risk(one) <= p["event_cap_usd"] + 1e-6
    assert all(o["qty"] * o["limit"] <= p["event_cap_usd"] / p["max_rungs"] + 1e-6 for o in one.orders)
    crude = run([rung("KXBRENTD"), rung("KXWTI", h=5.0)])
    assert len(crude.orders) == 2 and at_risk(crude) <= p["group_cap_usd"] + 1e-6
    allsix = run([rung(s, k=k, h=5.0 if s == "KXWTI" else 1.0) for s in sorted(SIX) for k in ("T1", "T2")])
    assert at_risk(allsix) <= min(p["open_cap_usd"], 3 * p["group_cap_usd"]) + 1e-6
    assert at_risk(run([rung("KXGOLDD")], limits={"size_mult": 4.0})) <= p["event_cap_usd"] / 2 + 1e-6
    assert at_risk(run([rung("KXGOLDD")], limits={"size_mult": 0.5})) <= p["event_cap_usd"] / 4 + 1e-6
    assert at_risk(run([rung("KXGOLDD")], limits={"market_loss": 20.0})) <= 20.0 + 1e-6
    assert at_risk(run([rung("KXGOLDD")], limits={"subject_loss": 30.0})) <= 30.0 + 1e-6
    assert [o["qty"] for o in run([rung("KXGOLDD")], params={"max_lots": 7}).orders] == [7]
    # a maker fee, where one is charged, is part of what is at risk and comes out of the edge
    fee = run([rung("KXGOLDD")], maker_fee=0.07)
    assert fee.orders and fee.orders[0]["qty"] <= run([rung("KXGOLDD")]).orders[0]["qty"]


def test_a_held_rung_is_topped_up_only_to_its_share_and_counts_against_the_caps():
    m = rung("KXSILVERD")
    share = Maker.PARAMS["event_cap_usd"] / Maker.PARAMS["max_rungs"]
    full = {m.token("N"): {"q": 90.0, "avg": 0.84, "mm": {"event": m.event}}}
    assert run([m], positions=full).orders == []                   # 90 x 0.84 = 75.6: the rung's share is spent
    part = {m.token("N"): {"q": 40.0, "avg": 0.84, "mm": {"event": m.event}}}
    top = run([m], positions=part)
    assert len(top.orders) == 1 and (40 + top.orders[0]["qty"]) * 0.84 <= share + 1e-6
    gone = {"K:KXGOLDD-27JAN05-T9:N": {"q": 250.0, "avg": 0.85}}   # gold held to the group cap blocks silver
    assert run([m], positions=gone).orders == []


def test_a_right_bid_keeps_its_place_and_a_wrong_one_is_pulled():
    m = rung("KXGOLDD")
    first = run([m]).orders[0]
    mine = {"id": 7, "inst": first["tok"], "side": "buy", "limit": first["limit"], "qty": first["qty"]}
    same = run([m], resting=[mine])
    assert same.orders == [] and same.cancels == []                # nothing moved: the queue position is kept
    moved = run([rung("KXGOLDD", yb=0.15, ya=0.18)], resting=[mine])
    assert moved.cancels == [7] and [o["limit"] for o in moved.orders] == [round(1.0 - 0.18 + 0.01, 4)]
    for gone in (rung("KXGOLDD", yb=0.27, ya=0.30),                # the rung left the band: the move is against the bid
                 rung("KXGOLDD", yb=0.10, ya=0.20),                # the book went wide
                 rung("KXGOLDD", yb=0.16, ya=0.17),                # no room left: somebody else is best
                 rung("KXGOLDD", h=0.3)):                          # the window is over
        out = run([gone], resting=[mine])
        assert out.cancels == [7] and out.orders == []
    assert run([], resting=[mine]).cancels == [7]                  # the market is gone from the view
    blocked = run([m], resting=[mine], limits={"blocked": "halt"})
    assert blocked.cancels == [7] and blocked.orders == []
    assert run([m], resting=[mine], limits={"size_mult": 0.0}).cancels == [7]
    sell = {"id": 9, "inst": first["tok"], "side": "sell", "limit": 0.99, "qty": 1}
    assert run([], resting=[sell]).cancels == []                   # it only ever manages its own buys
