from engine.broker import Broker
from engine.forecast_trader import ForecastTrader
from engine.model import Market, new_account
from engine.sdk import Context, History
from fund import allocator as A
from fund import risk as R

from kc_helpers import NOW, cfg, mkt


def _ctx(acct, ms, now, fc):
    view = {"markets": [Market(m) for m in ms], "by_id": {m["id"]: Market(m) for m in ms}, "trades": {}, "ext": {}, "settled": {}}
    return Context(now=now, tick=1, bot=acct["bot"], pod="P7", cfg=cfg(), acct=acct, equity=10000.0, view=view,
                   history=History([]), forecast=fc)


def test_forecast_expires_after_6_hours_and_buys_once_per_forecast():
    m = mkt("KXSIMPOL-27JAN30-A", yb=0.30, ya=0.31, close=NOW + 20 * 86400)
    a = new_account("P7-01", "P7", 10000, NOW)
    fc = {"asof": NOW, "forecasts": [{"id": m["id"], "p": 0.55, "conf": 0.9, "expires": NOW + 48 * 3600}]}
    t = ForecastTrader()
    c = _ctx(a, [m], NOW + 60, fc)
    t.on_tick(c)
    assert len(c.orders) == 1 and c.orders[0]["fair"] == 0.55 and c.orders[0]["fair_ts"] == NOW
    c2 = _ctx(a, [m], NOW + 120, fc)
    t.on_tick(c2)
    assert c2.orders == []                                         # once per forecast
    a["pos"][m["id"] + ":Y"] = {"q": 10, "avg": 0.31}
    c3 = _ctx(a, [m], NOW + 6 * 3600 + 1, fc)                      # clamped to asof + 6 h: hold, never add
    t.on_tick(c3)
    assert c3.orders == []
    fresh = {"asof": NOW + 7 * 3600, "forecasts": [{"id": m["id"], "p": 0.20, "conf": 0.9}]}
    c4 = _ctx(a, [m], NOW + 7 * 3600 + 60, fresh)                  # a fresh forecast with no edge exits
    t.on_tick(c4)
    assert c4.orders and c4.orders[0]["side"] == "sell" and c4.orders[0]["tag"] == "edge gone"


def test_forecaster_skips_near_resolution_and_consensus():
    near = mkt("KXSIMPOL-26DEC01-B", yb=0.40, ya=0.41, close=NOW + 3600)
    cons = mkt("KXSIMPOL-27JAN30-C", yb=0.95, ya=0.96, close=NOW + 20 * 86400)
    a = new_account("P7-01", "P7", 10000, NOW)
    fc = {"asof": NOW, "forecasts": [{"id": near["id"], "p": 0.9, "conf": 1}, {"id": cons["id"], "p": 0.5, "conf": 1}]}
    c = _ctx(a, [near, cons], NOW + 10, fc)
    ForecastTrader().on_tick(c)
    assert c.orders == []


def _state(**pods):
    st = {"reserve": 200000.0, "pods": {}}
    for pid, s in pods.items():
        st["pods"][pid] = {"id": pid, "status": "active", "state": s, "born": NOW - 30 * 86400, "flows": 100000.0}
    return st


def _rank(rows):
    return [(pid, {"score": sc, "pnl": pnl, "life_pnl": life, "capital": cap, "age": 30}) for pid, sc, pnl, life, cap in rows]


def test_capital_moves_by_rank_with_clamps():
    st = _state(P1="green", P2="green", P3="green", P4="green")
    rk = _rank([("P1", 3, 5000, 5000, 100000), ("P2", 2, 3000, 3000, 100000), ("P3", 1, 100, 100, 240000),
                ("P4", -1, -2000, -4000, 100000)])
    mv = A.plan_moves(st, rk)
    assert mv["P1"] == 40000 and mv["P2"] == 15000   # winner takes most (owner, 2026-12-19)
    assert mv.get("P3", 0) == 0                      # third place gets nothing now
    assert mv["P4"] == -35000


def test_bottom_cut_only_if_negative_week_and_life_and_probation_gets_nothing():
    st = _state(P1="red", P2="green")
    rk = _rank([("P1", 3, 5000, 5000, 100000), ("P2", -1, -2000, 500, 100000)])
    mv = A.plan_moves(st, rk)
    assert "P1" not in mv and "P2" not in mv


def test_reserve_floor_and_king_shortfall_from_bottom():
    st = _state(P1="green", P2="green", P3="green")
    st["reserve"] = 60000.0                         # only $10k above the floor
    rk = _rank([("P1", 3, 5000, 5000, 100000), ("P2", 1, 1, 1, 100000), ("P3", -1, -10, -10, 100000)])
    mv = A.plan_moves(st, rk)
    assert mv["P1"] == 40000 and mv["P3"] < -35000 + 1e-6 and sum(v for v in mv.values()) <= 10000 + 1e-6


def test_cio_adjust_clamped_to_10_percent():
    st = _state(P1="green", P2="red")
    out = A.cio_adjust(st, {"P1": 0.5, "P2": 0.05}, {"P1": 100000.0, "P2": 50000.0})
    assert out == {"P1": 10000.0}


def test_death_by_ranking_needs_two_bottoms_negative_life_and_21_days():
    st = _state(P1="green", P2="green")
    rk = _rank([("P1", 1, 1, 1, 100000), ("P2", -1, -1, -10, 100000)])
    assert A.death_by_ranking(st, rk) == []
    dead = A.death_by_ranking(st, rk)
    assert dead and dead[0][0] == "P2"
    st2 = _state(P1="green", P2="green")
    rk2 = [(p, dict(i, age=10)) for p, i in rk]
    A.death_by_ranking(st2, rk2)
    assert A.death_by_ranking(st2, rk2) == []


def test_king_only_with_positive_week_and_traders_need_30_fills():
    rk = _rank([("P3", 2, 800, 900, 100000), ("P1", 1, -5, 1, 100000)])
    bots = [{"bot": "P3-02", "pod": "P3", "fills": 31, "pnl": 300, "module": "m"}, {"bot": "P1-01", "pod": "P1", "fills": 29, "pnl": 500}]
    king, traders = A.crown(rk, bots, "2026-W49")
    assert king["pod"] == "P3" and king["champion"] == "P3-02" and [t["bot"] for t in traders] == ["P3-02"]
    king2, _ = A.crown(_rank([("P3", 2, -1, 0, 1)]), [], "w")
    assert king2 is None


def test_ties_never_cost_capital_or_count_toward_death():
    st = _state(P1="green", P2="green")
    rk = _rank([("P1", -1, -5, -5, 100000), ("P2", -1, -5, -5, 100000)])
    assert A.plan_moves(st, rk) == {}
    A.death_by_ranking(st, rk)
    assert A.death_by_ranking(st, rk) == []
