from engine.broker import Broker
from engine.model import Market, new_account

from kc_helpers import NOW, cfg, mkt


def book(*ms):
    return {m["id"]: Market(m) for m in ms}


def test_taker_fills_at_most_half_displayed():
    m = mkt("KXSIM-26DEC09-A", ya=0.42, yas=100)
    a = new_account("P1-01", "P1", 10000, NOW)
    b = Broker(cfg(), NOW, 1, book(m))
    fills = b.execute(a, {"inst": m["id"] + ":Y", "side": "buy", "qty": 500, "fair": 0.6})
    assert sum(f["qty"] for f in fills) == 50 and fills[0]["px"] == 0.42
    assert fills[0]["fee"] == 0.86 and abs(fills[0]["edge"] - 0.18) < 1e-9     # ceil(0.07*50*.42*.58=0.8526)


def test_every_buy_needs_fair():
    m = mkt("KXSIM-26DEC09-A")
    a = new_account("P1-01", "P1", 10000, NOW)
    Broker(cfg(), NOW, 1, book(m)).execute(a, {"inst": m["id"] + ":Y", "side": "buy", "qty": 5})
    assert a["n_fills"] == 0 and "fair" in a["last_reject"]


def test_post_only_rejected_if_it_would_cross():
    m = mkt("KXSIM-26DEC09-A", yb=0.40, ya=0.42)
    a = new_account("P1-01", "P1", 10000, NOW)
    Broker(cfg(), NOW, 1, book(m)).execute(a, {"inst": m["id"] + ":Y", "side": "buy", "qty": 5, "limit": 0.42, "post_only": True, "fair": 0.5})
    assert not a["orders"] and "cross" in a["last_reject"]


def _rest(qty=20, limit=0.40, ybs=100):
    m = mkt("KXSIM-26DEC09-A", yb=0.40, ya=0.42, ybs=ybs)
    a = new_account("P1-01", "P1", 10000, NOW)
    Broker(cfg(), NOW, 1, book(m)).execute(a, {"inst": m["id"] + ":Y", "side": "buy", "qty": qty, "limit": limit, "post_only": True, "fair": 0.5})
    return m, a


def test_maker_needs_prints_and_queue_ahead_goes_first():
    m, a = _rest()
    assert a["orders"][0]["q_ahead"] == 100
    Broker(cfg(), NOW + 120, 2, book(m), {}).process_resting(a)
    assert a["n_fills"] == 0                                # no print, no fill
    prints = {m["id"]: [{"ts": NOW + 60, "yp": 0.40, "n": 180, "side": "no"}]}     # 90 counted: all queue
    Broker(cfg(), NOW + 120, 2, book(m), prints).process_resting(a)
    assert a["n_fills"] == 0 and a["orders"][0]["q_ahead"] == 10
    prints = {m["id"]: [{"ts": NOW + 200, "yp": 0.40, "n": 60, "side": "no"}]}      # 30 counted: 10 queue, 20 us
    Broker(cfg(), NOW + 240, 3, book(m), prints).process_resting(a)
    assert a["n_fills"] == 1 and a["pos"][m["id"] + ":Y"]["q"] == 20 and not a["orders"]


def test_print_through_the_level_fills_and_wrong_side_does_not():
    m, a = _rest(ybs=1000)
    wrong = {m["id"]: [{"ts": NOW + 60, "yp": 0.39, "n": 100, "side": "yes"}]}     # taker BOUGHT yes: not our bid
    Broker(cfg(), NOW + 120, 2, book(m), wrong).process_resting(a)
    assert a["n_fills"] == 0
    through = {m["id"]: [{"ts": NOW + 130, "yp": 0.39, "n": 100, "side": "no"}]}
    Broker(cfg(), NOW + 180, 3, book(m), through).process_resting(a)
    assert a["pos"][m["id"] + ":Y"]["q"] == 20


def test_marks_at_bid_and_settles_on_result():
    m = mkt("KXSIM-26DEC09-A", yb=0.30, ya=0.42)
    a = new_account("P1-01", "P1", 10000, NOW)
    b = Broker(cfg(), NOW, 1, book(m))
    b.execute(a, {"inst": m["id"] + ":Y", "side": "buy", "qty": 10, "fair": 0.6})
    eq = b.equity(a)
    assert abs(eq - (10000 - 10 * 0.42 - 0.18 + 10 * 0.30)) < 1e-6
    b.settle(a, {m["id"]: 1.0})
    assert not a["pos"] and abs(a["cash"] - (10000 - 4.2 - 0.18 + 10)) < 1e-6
    assert a["brier"] and a["edge_n"] == 10


def test_displayed_size_is_shared_by_every_bot_in_a_tick():
    m = mkt("KXSIM-26DEC09-A", ya=0.42, yas=100)
    a, b = new_account("P1-01", "P1", 10000, NOW), new_account("P2-01", "P2", 10000, NOW)
    br = Broker(cfg(), NOW, 1, book(m))
    br.execute(a, {"inst": m["id"] + ":Y", "side": "buy", "qty": 500, "fair": 0.6})
    br.execute(b, {"inst": m["id"] + ":Y", "side": "buy", "qty": 500, "fair": 0.6})
    assert a["pos"][m["id"] + ":Y"]["q"] == 50 and m["id"] + ":Y" not in b["pos"]


def test_a_print_fills_the_funds_resting_orders_once_in_time_priority():
    m = mkt("KXSIM-26DEC09-A", yb=0.40, ya=0.42, ybs=0)
    a, b = new_account("P1-01", "P1", 10000, NOW), new_account("P2-01", "P2", 10000, NOW)
    br0 = Broker(cfg(), NOW, 1, book(m))
    br0.execute(a, {"inst": m["id"] + ":Y", "side": "buy", "qty": 30, "limit": 0.40, "post_only": True, "fair": 0.5})
    br1 = Broker(cfg(), NOW + 10, 1, book(m))
    br1.execute(b, {"inst": m["id"] + ":Y", "side": "buy", "qty": 30, "limit": 0.40, "post_only": True, "fair": 0.5})
    prints = {m["id"]: [{"ts": NOW + 60, "yp": 0.40, "n": 80, "side": "no"}]}     # 40 counted
    br = Broker(cfg(), NOW + 120, 2, book(m), prints)
    br.process_resting(a)
    br.process_resting(b)
    qa = a["pos"][m["id"] + ":Y"]["q"]
    qb = (b["pos"].get(m["id"] + ":Y") or {}).get("q", 0)
    assert qa == 30 and qb == 10


def test_queue_ahead_tolerates_missing_sizes():
    m = mkt("KXSIM-26DEC09-A", yb=0.40, ya=0.42)
    m["ybs"] = None
    a = new_account("P1-01", "P1", 10000, NOW)
    Broker(cfg(), NOW, 1, book(m)).execute(a, {"inst": m["id"] + ":Y", "side": "buy", "qty": 5, "limit": 0.38, "post_only": True, "fair": 0.5})
    assert a["orders"] and a["orders"][0]["q_ahead"] == 0.0
