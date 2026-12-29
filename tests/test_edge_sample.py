"""edge_pos / edge_ev / edge_pos_lots: the sample size behind edge_n (lots) in independent bets. Additive: the old
edge_n, edge_sum and real_edge_sum keep their meaning and values (LESSONS 2026-12-29, engineering finding)."""
from engine.broker import Broker
from engine.model import Market, new_account

from kc_helpers import NOW, cfg, mkt


def book(*ms):
    return {m["id"]: Market(m) for m in ms}


def _buy(b, a, m, qty=10, fair=0.6):
    b.execute(a, {"inst": m["id"] + ":Y", "side": "buy", "qty": qty, "fair": fair})


def test_nested_rungs_of_one_event_are_one_event_and_three_positions():
    ms = [mkt(f"KXSIM-26DEC09-T{k}", yb=0.30, ya=0.42) for k in (1, 2, 3)]
    a = new_account("P1-01", "P1", 10000, NOW)
    b = Broker(cfg(), NOW, 1, book(*ms))
    for m in ms:
        _buy(b, a, m)
    b.settle(a, {m["id"]: 1.0 for m in ms})
    assert a["edge_n"] == 30                      # lots, as before
    assert a["edge_pos"] == 3 and a["edge_pos_lots"] == 30
    assert len(set(a["edge_evs"])) == 1           # one close, one bet


def test_two_events_two_counts_and_the_other_side_of_an_event_is_not_a_new_event():
    m1 = mkt("KXSIM-26DEC09-T1", yb=0.30, ya=0.42)
    m2 = mkt("KXSIM-26DEC10-T1", yb=0.30, ya=0.42)
    a = new_account("P1-01", "P1", 10000, NOW)
    b = Broker(cfg(), NOW, 1, book(m1, m2))
    _buy(b, a, m1)
    _buy(b, a, m2)
    b.settle(a, {m1["id"]: 1.0})
    b.settle(a, {m2["id"]: 0.0})
    assert a["edge_pos"] == 2 and len(set(a["edge_evs"])) == 2
    assert a["edge_n"] == 20


def test_event_falls_back_to_the_id_when_the_market_left_the_book():
    m = mkt("KXSIM-26DEC09-T1", yb=0.30, ya=0.42)
    a = new_account("P1-01", "P1", 10000, NOW)
    b = Broker(cfg(), NOW, 1, book(m))
    _buy(b, a, m)
    b2 = Broker(cfg(), NOW + 60, 2, {})           # the market is gone from the universe at settlement
    b2.settle(a, {m["id"]: 1.0})
    assert a["edge_evs"] == ["K:KXSIM-26DEC09"] and a["edge_pos"] == 1


def test_old_edge_fields_are_unchanged_by_the_new_counters():
    m = mkt("KXSIM-26DEC09-A", yb=0.30, ya=0.42)
    a = new_account("P1-01", "P1", 10000, NOW)
    b = Broker(cfg(), NOW, 1, book(m))
    _buy(b, a, m)
    b.settle(a, {m["id"]: 1.0})
    assert a["edge_n"] == 10 and abs(a["edge_sum"] - 10 * (0.6 - 0.42)) < 1e-9
    assert abs(a["real_edge_sum"] - 10 * (1.0 - 0.42)) < 1e-9


def test_a_position_with_no_bought_lots_books_no_sample():
    m = mkt("KXSIM-26DEC09-A", yb=0.30, ya=0.42)
    a = new_account("P1-01", "P1", 10000, NOW)
    a["pos"][m["id"] + ":Y"] = {"q": 5.0, "avg": 0.4}      # no bq: an inherited or transferred position
    Broker(cfg(), NOW, 1, book(m)).settle(a, {m["id"]: 1.0})
    assert "edge_pos" not in a and a.get("edge_n", 0) == 0


def test_evs_list_is_bounded():
    a = new_account("P1-01", "P1", 10**7, NOW)
    ms = [mkt(f"KXSIM-26DEC09-E{i}X-T1", yb=0.30, ya=0.42, event=f"EV{i}") for i in range(430)]
    for m in ms:                                              # seeded, so the broker's size limits do not cap the count
        a["pos"][m["id"] + ":Y"] = {"q": 1.0, "avg": 0.4, "bq": 1.0, "fsum": 0.6}
    Broker(cfg(), NOW, 1, book(*ms)).settle(a, {m["id"]: 1.0 for m in ms})
    assert a["edge_pos"] == 430 and len(a["edge_evs"]) == 400 and a["edge_evs"][-1] == "K:EV429"
