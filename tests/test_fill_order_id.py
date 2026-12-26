"""Maker fill rows say which order filled and when it was posted (ops/requests/P8-order-post-time.md, 2026-12-26).

Descriptive only: the fill, fee, position and cash must be exactly what they were without the two fields."""
from engine.broker import Broker
from engine.model import Market, new_account

from kc_helpers import NOW, cfg, mkt


def book(*ms):
    return {m["id"]: Market(m) for m in ms}


def _rest(ybs=100, qty=20):
    m = mkt("KXSIM-26DEC09-A", yb=0.40, ya=0.42, ybs=ybs)
    a = new_account("P8-05", "P8", 10000, NOW)
    Broker(cfg(), NOW, 1, book(m)).execute(a, {"inst": m["id"] + ":Y", "side": "buy", "qty": qty, "limit": 0.40,
                                               "post_only": True, "fair": 0.5})
    return m, a


def test_a_resting_order_remembers_when_it_was_posted():
    m, a = _rest()
    assert a["orders"][0]["posted_ts"] == NOW and a["orders"][0]["id"] == 1


def test_a_maker_fill_row_carries_the_order_id_and_post_time_even_after_a_partial_fill():
    m, a = _rest(ybs=0, qty=20)
    p1 = {m["id"]: [{"ts": NOW + 60, "yp": 0.40, "n": 20, "side": "no"}]}        # 10 counted: a partial fill
    b1 = Broker(cfg(), NOW + 120, 2, book(m), p1)
    f1 = b1.process_resting(a)
    assert f1 and f1[0]["oid"] == 1 and f1[0]["posted_ts"] == NOW and f1[0]["maker"] is True
    assert a["orders"][0]["ts"] == NOW + 60 and a["orders"][0]["posted_ts"] == NOW     # ts moves, posted_ts does not
    p2 = {m["id"]: [{"ts": NOW + 200, "yp": 0.40, "n": 60, "side": "no"}]}
    b2 = Broker(cfg(), NOW + 240, 3, book(m), p2)
    f2 = b2.process_resting(a)
    assert f2 and f2[0]["oid"] == 1 and f2[0]["posted_ts"] == NOW <= f2[0]["ts"]
    assert all(r["posted_ts"] <= r["ts"] for r in b1.fills + b2.fills)


def test_taker_fills_carry_no_order_fields_and_the_context_never_leaks():
    m, a = _rest(ybs=0)
    p = {m["id"]: [{"ts": NOW + 60, "yp": 0.40, "n": 100, "side": "no"}]}
    m2 = mkt("KXSIM-26DEC09-B", ya=0.42, yas=100)
    b = Broker(cfg(), NOW + 120, 2, book(m, m2), p)
    b.process_resting(a)
    assert b._ctx is None
    t = b.execute(a, {"inst": m2["id"] + ":Y", "side": "buy", "qty": 5, "fair": 0.6})
    assert t and "oid" not in t[0] and "posted_ts" not in t[0]


def test_an_old_resting_order_without_posted_ts_is_not_given_an_invented_one():
    m, a = _rest(ybs=0)
    del a["orders"][0]["posted_ts"]                      # an order that was resting before this field existed
    p = {m["id"]: [{"ts": NOW + 60, "yp": 0.40, "n": 100, "side": "no"}]}
    f = Broker(cfg(), NOW + 120, 2, book(m), p).process_resting(a)
    assert f and f[0]["oid"] == 1 and "posted_ts" not in f[0]


def test_the_two_fields_change_nothing_else():
    def run(strip):
        m, a = _rest(ybs=0)
        if strip:
            del a["orders"][0]["posted_ts"]
        p = {m["id"]: [{"ts": NOW + 60, "yp": 0.40, "n": 100, "side": "no"}]}
        f = Broker(cfg(), NOW + 120, 2, book(m), p).process_resting(a)
        return [{k: v for k, v in r.items() if k not in ("oid", "posted_ts")} for r in f], a["cash"], a["pos"], a["n_fills"]
    assert run(False) == run(True)
