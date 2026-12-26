import json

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


# ---- marks: the no-bid haircut is applied once to a stable reference, never compounded ---------------------------
def _nobid(last=None):
    m = mkt("KXSIM-26DEC09-A", yb=0.30, ya=0.42, last=last)
    m["yb"] = m["nb"] = None                                 # nothing resting on either bid: no bid on either side
    return m


def _held(m, side="Y", q=14.0, avg=0.19, mk=0.30, **extra):
    a = new_account("P1-01", "P1", 1000, NOW)
    tok = m["id"] + ":" + side
    a["pos"][tok] = {"q": q, "avg": avg, "mk": mk, **extra}
    return a, tok


def test_no_bid_last_trade_is_haircut_once_not_per_equity_call():
    m = _nobid(last=0.02)
    a, tok = _held(m, mk=0.05)
    b = Broker(cfg(), NOW, 1, book(m))
    e1 = b.equity(a)
    assert abs(a["pos"][tok]["mk"] - 0.018) < 1e-12 and abs(e1 - (a["cash"] + 14 * 0.018)) < 1e-9
    for _ in range(9):                                       # the runner calls equity() >= 4 times a tick
        e = b.equity(a)
    assert abs(a["pos"][tok]["mk"] - 0.018) < 1e-12 and abs(e - e1) < 1e-12
    for tick in range(2, 8):                                 # and a fresh Broker each tick: no drift between ticks
        b = Broker(cfg(), NOW + 120 * tick, tick, book(m))
        for _ in range(4):
            b.equity(a)
        assert abs(a["pos"][tok]["mk"] - 0.018) < 1e-12


def test_no_bid_no_last_is_haircut_once_from_the_prior_mark_then_stable():
    # DECISION: a leg with no bid and no last trade is marked at its prior mark x 0.9, ONCE, then held. The first
    # call keeps what the code always did (RISK.md / broker.py: paper results are a floor, a leg nobody bids for is
    # not worth the price we last saw), so no first-tick mark changes; the only fix is that the 10% no longer
    # compounds. Keeping 0.30 instead would mark an unbid leg at a price no one has quoted, above the old behaviour.
    m = _nobid(last=None)
    a, tok = _held(m, mk=0.30)
    b = Broker(cfg(), NOW, 1, book(m))
    b.equity(a)
    first = a["pos"][tok]["mk"]
    assert abs(first - 0.27) < 1e-12
    for _ in range(10):
        b.equity(a)
    assert a["pos"][tok]["mk"] == first
    b2 = Broker(cfg(), NOW + 120, 2, book(m))                # next tick, same state
    for _ in range(10):
        b2.equity(a)
    assert a["pos"][tok]["mk"] == first
    assert b2.mark(tok, a["pos"][tok]) == first             # mark() itself is pure and idempotent


def test_no_bid_no_last_after_a_bid_haircuts_the_last_bid_once():
    m = _nobid(last=None)
    a, tok = _held(m, mk=0.30)
    quoted = mkt("KXSIM-26DEC09-A", yb=0.40, ya=0.45)
    Broker(cfg(), NOW, 1, book(quoted)).equity(a)            # a bid is seen: the reference is that bid
    assert a["pos"][tok]["mk"] == 0.40 and a["pos"][tok]["mk_ref"] == 0.40
    for t in range(2, 6):
        for _ in range(4):
            Broker(cfg(), NOW + 120 * t, t, book(m)).equity(a)
    assert abs(a["pos"][tok]["mk"] - 0.36) < 1e-12 and a["pos"][tok]["mk_ref"] == 0.40


def test_mark_is_the_bid_when_there_is_one():
    m = mkt("KXSIM-26DEC09-A", yb=0.30, ya=0.42, last=0.35)
    a, tok = _held(m, mk=0.99)
    b = Broker(cfg(), NOW, 1, book(m))
    for _ in range(3):
        b.equity(a)
    assert a["pos"][tok]["mk"] == 0.30 and b.mark(tok, a["pos"][tok]) == 0.30
    aN, tokN = _held(m, side="N", mk=0.99)
    for _ in range(3):
        b.equity(aN)
    assert aN["pos"][tokN]["mk"] == m["nb"] == 0.58          # NO bid is 1 - ya, not haircut


def test_no_side_without_a_bid_uses_one_minus_last_times_point_nine():
    m = _nobid(last=0.20)
    a, tok = _held(m, side="N", q=10.0, avg=0.7, mk=0.75)
    b = Broker(cfg(), NOW, 1, book(m))
    for _ in range(10):
        b.equity(a)
    assert abs(a["pos"][tok]["mk"] - 0.72) < 1e-12           # (1 - 0.20) * 0.9
    assert abs(a["pos"][tok]["mk_ref"] - 0.80) < 1e-12


def test_market_missing_from_the_fetch_carries_the_mark_and_keeps_the_reference():
    m = _nobid(last=0.02)
    a, tok = _held(m, mk=0.05)
    Broker(cfg(), NOW, 1, book(m)).equity(a)
    gone = Broker(cfg(), NOW + 120, 2, {})                   # fetch did not return the market
    for _ in range(10):
        gone.equity(a)
    assert abs(a["pos"][tok]["mk"] - 0.018) < 1e-12 and abs(a["pos"][tok]["mk_ref"] - 0.02) < 1e-12
    for _ in range(10):                                      # it comes back: still one haircut
        Broker(cfg(), NOW + 240, 3, book(_nobid(last=None))).equity(a)
    assert abs(a["pos"][tok]["mk"] - 0.018) < 1e-12


def test_old_persisted_positions_without_mk_ref_still_load_and_mark():
    # positions saved before mk_ref existed carry only q/avg/mk (and a very old one maybe not even mk)
    m = _nobid(last=None)
    a, tok = _held(m, mk=0.30)
    assert "mk_ref" not in a["pos"][tok]
    a = json.loads(json.dumps(a))                            # accounts are plain JSON on disk
    b = Broker(cfg(), NOW, 1, book(m))
    for _ in range(10):
        b.equity(a)
    assert abs(a["pos"][tok]["mk"] - 0.27) < 1e-12 and a["pos"][tok]["mk_ref"] == 0.30
    nomk = new_account("P1-02", "P1", 1000, NOW)
    nomk["pos"][tok] = {"q": 5.0, "avg": 0.20}
    for _ in range(10):
        b.equity(nomk)
    assert abs(nomk["pos"][tok]["mk"] - 0.18) < 1e-12
    assert abs(b.mark(tok, {"q": 1.0, "avg": 0.5}) - 0.45) < 1e-12     # mark() on a bare position never raises


def test_a_maker_fill_cannot_spend_perp_collateral():
    """The resting-buy fill check used acct["cash"], so collateral locked by an open perp could be spent (found 2026-12-26)."""
    m, a = _rest(qty=20, ybs=0)
    prints = {m["id"]: [{"ts": NOW + 60, "yp": 0.40, "n": 400, "side": "no"}]}
    a2 = json.loads(json.dumps(a))
    # no perp: the whole order fills, as before
    Broker(cfg(), NOW + 120, 2, book(m), prints).process_resting(a)
    assert a["pos"][m["id"] + ":Y"]["q"] == 20
    # a perp locks all but $5 of the $10,000 (1 contract at 9,995): 20 lots (~$8.1) are not affordable, 12 are
    a2["perp"] = {"KXWTIPERP": {"q": 1.0, "avg": 9995.0, "real": 0.0, "fee": 0.0, "fund": 0.0, "open": NOW}}
    Broker(cfg(), NOW + 120, 2, book(m), prints).process_resting(a2)
    q = (a2["pos"].get(m["id"] + ":Y") or {}).get("q", 0)
    assert 0 < q < 20 and q * 0.40 + 0.18 <= 5.0 + 1e-6 and a2["cash"] >= 9995.0 - 1e-6


# ---- execution.closed_haircut: the CRO/owner's switch for closed-but-unresolved legs (inert unless set)
def _closed_nobid(last, closed):
    m = _nobid(last=last)
    m["close"] = NOW - 60 if closed else NOW + 3600
    return m


def _cfg_ch(v):
    c = cfg()
    c["execution"] = dict(c["execution"], closed_haircut=v)
    return c


def test_closed_haircut_absent_is_byte_identical_to_the_old_mark():
    for closed in (False, True):
        a, tok = _held(_closed_nobid(0.99, closed), mk=0.9)
        for _ in range(3):
            Broker(cfg(), NOW, 1, book(_closed_nobid(0.99, closed))).equity(a)
        assert abs(a["pos"][tok]["mk"] - 0.891) < 1e-12 and a["pos"][tok]["mk_ref"] == 0.99
    assert "closed_haircut" not in cfg()["execution"]


def test_closed_haircut_one_marks_a_closed_leg_at_the_last_trade_only_after_close():
    a, tok = _held(_closed_nobid(0.99, True), mk=0.9)
    for _ in range(3):
        Broker(_cfg_ch(1.0), NOW, 1, book(_closed_nobid(0.99, True))).equity(a)
    assert a["pos"][tok]["mk"] == 0.99
    a2, tok2 = _held(_closed_nobid(0.99, False), mk=0.9)          # still open for trading: the haircut stays
    Broker(_cfg_ch(1.0), NOW, 1, book(_closed_nobid(0.99, False))).equity(a2)
    assert abs(a2["pos"][tok2]["mk"] - 0.891) < 1e-12


def test_closed_haircut_applies_to_no_side_and_to_the_carried_reference():
    a, tok = _held(_closed_nobid(0.20, True), side="N", q=10.0, avg=0.7, mk=0.75)
    Broker(_cfg_ch(1.0), NOW, 1, book(_closed_nobid(0.20, True))).equity(a)
    assert abs(a["pos"][tok]["mk"] - 0.80) < 1e-12
    b, tokb = _held(_closed_nobid(None, True), mk=0.30)           # no last: the carried reference, factor 0.95
    Broker(_cfg_ch(0.95), NOW, 1, book(_closed_nobid(None, True))).equity(b)
    assert abs(b["pos"][tokb]["mk"] - 0.285) < 1e-12
