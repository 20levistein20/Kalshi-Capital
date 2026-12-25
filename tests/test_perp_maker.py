"""Paper perp maker (post-only) orders: engine/perpmaker.py, adapters/perps.py parse_trade/fetch_trades, fetch wiring."""
import tempfile

from engine import perps as P
from engine.adapters import perps as A
from engine.broker import Broker
from engine.http import HttpError
from engine.model import new_account
from fund.sizing import Gate
from kc_helpers import NOW, cfg

TK = "KXWTIFUTURE"
Q = {"id": "P:" + TK, "ticker": TK, "bid": 0.8100, "ask": 0.8104, "bs": 1000.0, "as": 800.0, "last": 0.8102, "ref": 0.8100,
     "mark": 0.8100, "cs": 0.01, "minq": 0.01, "tick": 0.0001, "open": 1, "grp": "CRUDE", "title": "WTI",
     "lv": {"bids": [[0.8100, 1000.0], [0.8099, 500.0]], "asks": [[0.8104, 800.0], [0.8105, 900.0]]}}


def _b(c, quotes=None, prints=None, gate=None, tick=1, now=NOW):
    return Broker(c, now, tick, {}, {}, gate, perps={q["id"]: q for q in (quotes or [Q])},
                  perp_trades={TK: prints} if prints else {})


def _pr(ts, px, n, side, i=None):
    return {"id": i, "ts": ts, "px": px, "n": n, "side": side}


def _bid(acct, c, limit=0.8100, qty=100, **kw):
    b = _b(c)
    o = {"inst": "P:" + TK, "side": "buy", "qty": qty, "limit": limit, "fair": 0.82, "post_only": True}
    o.update(kw)
    b.execute(acct, o)
    return acct["perp_orders"][0] if acct.get("perp_orders") else None


def test_rest_books_no_fill_and_queue_is_the_displayed_size():
    c = cfg()
    a = new_account("B1", "P2", 10000.0, NOW)
    o = _bid(a, c, 0.8100)
    assert o and o["q_ahead"] == 1000.0 and a["cash"] == 10000.0 and not a.get("perp")      # joins behind 1000
    o2 = _bid(new_account("B2", "P2", 10000.0, NOW), c, 0.8101)
    assert o2["q_ahead"] == 0.0                                                             # improves the best bid
    o3 = _bid(new_account("B3", "P2", 10000.0, NOW), c, 0.8090)
    assert o3["q_ahead"] == 500.0                                                           # deeper than seen: last level


def test_post_only_rejects_crossing_closed_and_missing_limit():
    c = cfg()
    a = new_account("B1", "P2", 10000.0, NOW)
    b = _b(c)
    b.execute(a, {"inst": "P:" + TK, "side": "buy", "qty": 10, "limit": 0.8104, "fair": 0.82, "post_only": True})
    assert "cross the ask" in a["last_reject"]
    b.execute(a, {"inst": "P:" + TK, "side": "sell", "qty": 10, "limit": 0.8100, "fair": 0.80, "post_only": True})
    assert "cross the bid" in a["last_reject"]
    b.execute(a, {"inst": "P:" + TK, "side": "buy", "qty": 10, "fair": 0.82, "post_only": True})
    assert "needs a limit" in a["last_reject"]
    _b(c, [dict(Q, open=0)]).execute(a, {"inst": "P:" + TK, "side": "buy", "qty": 10, "limit": 0.80, "fair": 0.82, "post_only": True})
    assert "closed" in a["last_reject"] and not a.get("perp_orders")


def test_no_fill_without_a_print_and_no_fill_for_a_stale_print():
    c = cfg()
    a = new_account("B1", "P2", 10000.0, NOW)
    o = _bid(a, c, 0.8100)
    assert _b(c, tick=2).process_resting(a) == []                                           # no prints at all
    old = _pr(NOW - 5, 0.8000, 5000, "sell")                                                 # before the order rested
    assert _b(c, prints=[old], tick=2).process_resting(a) == [] and a["perp_orders"][0]["qty"] == 100


def test_queue_ahead_is_consumed_first_then_fills_at_the_limit_with_maker_fee():
    c = cfg()
    a = new_account("B1", "P2", 10000.0, NOW)
    _bid(a, c, 0.8100, qty=100)                                                              # 1000 ahead
    # print 1: 1500 contracts hit the bid at 0.8100 -> half counts = 750 < 1000 ahead: only the queue moves
    f = _b(c, prints=[_pr(NOW + 10, 0.8100, 1500, "sell")], tick=2, now=NOW + 60).process_resting(a)
    assert f == [] and abs(a["perp_orders"][0]["q_ahead"] - 250.0) < 1e-9
    # print 2: 1000 more -> 500 counts: 250 clear the queue, 250 left fill our 100 in full
    fills = _b(c, prints=[_pr(NOW + 70, 0.8100, 1000, "sell")], tick=3, now=NOW + 120).process_resting(a)
    assert len(fills) == 1 and fills[0]["maker"] and fills[0]["px"] == 0.81 and abs(fills[0]["qty"] - 100) < 1e-9
    assert abs(fills[0]["fee"] - 100 * 0.81 * 5 / 1e4) < 1e-4                                # maker bps, not taker
    assert abs(a["perp"][TK]["q"] - 100) < 1e-9 and not a["perp_orders"]


def test_print_through_fills_with_unknown_side_but_print_at_level_needs_the_right_side():
    c = cfg()
    a = new_account("B1", "P2", 10000.0, NOW)
    _bid(a, c, 0.8101, qty=50)                                                               # improves the bid: 0 ahead
    at_unknown = _pr(NOW + 10, 0.8101, 400, None)
    at_wrong = _pr(NOW + 11, 0.8101, 400, "buy")
    assert _b(c, prints=[at_unknown, at_wrong], tick=2, now=NOW + 60).process_resting(a) == []
    thr = _pr(NOW + 70, 0.8095, 200, None)                                                   # strictly through
    f = _b(c, prints=[thr], tick=3, now=NOW + 120).process_resting(a)
    assert len(f) == 1 and f[0]["px"] == 0.8101 and abs(f[0]["qty"] - 50) < 1e-9


def test_a_print_is_shared_fund_wide_once_oldest_order_first():
    c = cfg()
    a1, a2 = new_account("B1", "P2", 10000.0, NOW), new_account("B2", "P2", 10000.0, NOW)
    _bid(a1, c, 0.8101, qty=300)
    _bid(a2, c, 0.8101, qty=300)
    b = _b(c, prints=[_pr(NOW + 10, 0.8101, 400, "sell")], tick=2, now=NOW + 60)           # worth 200 in all
    f1, f2 = b.process_resting(a1), b.process_resting(a2)
    assert abs(f1[0]["qty"] - 200) < 1e-9 and f2 == []                                       # the second gets nothing
    assert abs(a1["perp_orders"][0]["qty"] - 100) < 1e-9 and abs(a2["perp_orders"][0]["qty"] - 300) < 1e-9


def test_sell_side_symmetry_short_position_and_funding_book():
    c = cfg()
    a = new_account("B1", "P2", 10000.0, NOW)
    b = _b(c)
    b.execute(a, {"inst": "P:" + TK, "side": "sell", "qty": 100, "limit": 0.8105, "fair": 0.80, "post_only": True})
    o = a["perp_orders"][0]
    assert o["q_ahead"] == 0.0 or o["q_ahead"] == 900.0                                      # at the 0.8105 level: 900
    f = _b(c, prints=[_pr(NOW + 10, 0.8110, 1000, "buy")], tick=2, now=NOW + 60).process_resting(a)
    assert f and abs(a["perp"][TK]["q"] + 100) < 1e-9 and f[0]["side"] == "sell"


def test_expiry_cancel_buys_and_liquidate_clear_orders_but_reduce_only_survives_cancel_buys():
    c = cfg()
    a = new_account("B1", "P2", 10000.0, NOW)
    _bid(a, c, 0.8100)
    assert _b(c, tick=1 + c["execution"]["max_order_ttl_ticks"]).process_resting(a) == [] and not a["perp_orders"]
    a = new_account("B1", "P2", 10000.0, NOW)
    _bid(a, c, 0.8100)
    b = _b(c)
    b.cancel_buys(a)
    assert not a["perp_orders"]
    _bid(a, c, 0.8100)
    b.liquidate(a)
    assert not a["perp_orders"]
    a["perp"] = {TK: {"q": 100.0, "avg": 0.81, "real": 0.0, "fee": 0.0, "fund": 0.0, "open": NOW, "grp": "CRUDE", "mk": 0.81}}
    b.execute(a, {"inst": "P:" + TK, "side": "sell", "qty": 100, "limit": 0.8110, "fair": 0.80, "post_only": True, "reduce_only": True})
    b.cancel_buys(a)
    assert len(a["perp_orders"]) == 1                                                        # closing quotes stay


def test_fill_rechecks_the_stress_gate_and_cash():
    c = cfg()
    a = new_account("B1", "P2", 50.0, NOW)                                                   # $50: room for ~61 contracts at 1x
    _bid(a, c, 0.8100, qty=100)
    f = _b(c, prints=[_pr(NOW + 10, 0.8000, 100000, "sell")], tick=2, now=NOW + 60).process_resting(a)
    assert f and f[0]["qty"] * 0.81 <= 50.0 and f[0]["qty"] < 100                            # cash trims the fill
    pods = {"P2": {"capital": 100000.0, "room": 5000.0, "size_mult": 1.0, "open": True}}
    a2 = new_account("B2", "P2", 100000.0, NOW)
    g = Gate(c, NOW, {"B2": a2}, pods, 1_000_000.0, halt=False)
    _bid(a2, c, 0.8100, qty=200000)
    f2 = _b(c, prints=[_pr(NOW + 10, 0.8000, 1e9, "sell")], gate=g, tick=2, now=NOW + 60).process_resting(a2)
    assert f2 and 0 < f2[0]["qty"] * 0.81 <= 10000 + 1                                       # the gate caps the increase


def test_halt_rejects_new_maker_orders():
    c = cfg()
    a = new_account("B1", "P2", 10000.0, NOW)
    g = Gate(c, NOW, {"B1": a}, {"P2": {"capital": 1e5, "room": 5000.0, "size_mult": 1.0, "open": True}}, 1e6, halt=True)
    b = _b(c, gate=g)
    b.execute(a, {"inst": "P:" + TK, "side": "buy", "qty": 10, "limit": 0.80, "fair": 0.82, "post_only": True})
    assert "HALT" in a["last_reject"] and not a.get("perp_orders")


# ----------------------------------------------------------------------------------- adapter
def test_parse_trade_tolerates_shapes_and_fetch_pages_and_isolates_errors():
    p = A.parse_trade({"trade_id": "t1", "ticker": TK, "price": "0.8101", "count": "12.5", "taker_side": "sell",
                       "created_time": "2026-12-25T07:00:00Z"})
    assert p and p["side"] == "sell" and abs(p["px"] - 0.8101) < 1e-9 and p["n"] == 12.5 and p["id"] == "t1"
    q = A.parse_trade({"price_dollars": "0.81", "quantity": 3, "ts_ms": 1797000000000})
    assert q and q["side"] is None and abs(q["ts"] - 1797000000.0) < 1e-6
    assert A.parse_trade({"price": "0", "count": 1, "ts": 5}) is None and A.parse_trade({"price": "0.8", "count": 0, "ts": 5}) is None
    assert A.parse_trade({"ticker": "OTHER", "price": "0.8", "count": 1, "ts": 5}, TK) is None
    c = cfg()
    pages = [{"trades": [{"ticker": TK, "price": "0.81", "count": 1, "ts": 1000 + i} for i in (3, 1)], "cursor": "c2"},
             {"trades": [{"ticker": TK, "price": "0.82", "count": 2, "ts": 1002}], "cursor": ""}]
    calls = []

    def http(url, **kw):
        calls.append(url)
        return pages[len(calls) - 1]
    prs, st = A.fetch_trades(c, TK, 500, http)
    assert [x["ts"] for x in prs] == [1001, 1002, 1003] and st["pages"] == 2 and "/margin/trades" in calls[0]

    def boom(url, **kw):
        raise HttpError(500, "x")
    prs, st = A.fetch_trades(c, TK, 500, boom)
    assert prs == [] and "err" in st


def test_fetch_perp_prints_only_for_resting_perps_dedupes_and_survives_errors():
    from engine import fetch as F
    c = cfg()
    perps = {"P:" + TK: Q, "P:KXBRENTFUTURE": dict(Q, id="P:KXBRENTFUTURE", ticker="KXBRENTFUTURE")}
    calls = []

    def http(url, **kw):
        calls.append(url)
        return {"trades": [{"trade_id": "a", "ticker": TK, "price": "0.81", "count": 10, "taker_side": "sell", "ts": NOW + 5},
                           {"trade_id": "b", "ticker": TK, "price": "0.81", "count": 4, "taker_side": "buy", "ts": NOW + 6}]}
    carry, ps = {"perp_seen_ids": ["a"]}, {}
    out = F.fetch_perp_prints(c, perps, [TK], carry, NOW + 60, http, ps)
    assert len(calls) == 1 and TK in calls[0] and "BRENT" not in calls[0]                    # only the perp with an order
    assert [p["id"] for p in out[TK]] == ["b"] and ps["trades"]["prints"] == 1               # 'a' was already seen
    assert abs(carry["perp_tape_ts"][TK] - (NOW + 5)) < 1e-6                                  # cursor = newest print - 1 s
    assert F.fetch_perp_prints(c, perps, [], carry, NOW + 60, http, {}) == {} and len(calls) == 1   # no orders: no GET
    assert F.fetch_perp_prints(c, {}, [TK], carry, NOW + 60, http, {}) == {}                 # no quotes: no GET

    def boom(url, **kw):
        raise HttpError(500, "x")
    ps2 = {}
    assert F.fetch_perp_prints(c, perps, [TK], {}, NOW + 60, boom, ps2) == {} and ps2["trades"]["errors"] == 1


def test_runner_end_to_end_bot_rests_then_a_public_print_fills_it():
    import json
    from engine.runner import run_tick
    from engine.sim import SimWorld
    from kc_helpers import make_root
    with tempfile.TemporaryDirectory() as tmp:
        root = make_root(tmp, [{"id": "P2-01", "pod": "P2", "name": "demo", "module": "strategies._test.perp_maker_demo", "alloc": 10000}])
        data = root.parent / "data"
        w = SimWorld(seed=5, step_s=1800)
        w.now = 1796126820.0 + 3 * 86400
        for _ in range(40):
            s = w.step()
            q = s["perps"].get("P:" + TK) or {}
            if q.get("open") and q.get("bid"):
                break
        else:
            raise AssertionError("no open WTI perp in the sim")
        out = run_tick(root, data, now=w.now, snapshot=s, build_site=False, record=False)
        assert not out["errors"], out["errors"]
        acct = json.load(open(data / "accounts" / "P2-01.json"))
        assert len(acct["perp_orders"]) == 1 and not acct.get("perp") and acct["cash"] == acct["start"]   # rests, no fill
        lim = acct["perp_orders"][0]["limit"]
        s2 = w.step()
        s2["perp_trades"] = {}                                                                          # no print: still resting
        run_tick(root, data, now=w.now, snapshot=s2, build_site=False, record=False)
        assert len(json.load(open(data / "accounts" / "P2-01.json"))["perp_orders"]) == 1
        s3 = w.step()
        s3["perps"]["P:" + TK] = dict(s3["perps"]["P:" + TK], open=1)
        s3["perp_trades"] = {TK: [_pr(w.now - 5, lim - 0.0005, 5000, "sell", i="x1")]}                   # sells through the bid
        out = run_tick(root, data, now=w.now, snapshot=s3, build_site=False, record=False)
        assert not out["errors"], out["errors"]
        acct = json.load(open(data / "accounts" / "P2-01.json"))
        fills = [json.loads(l) for p in sorted((data / "fills").glob("*.jsonl")) for l in open(p)]
        mk = [f for f in fills if f.get("perp") and f.get("maker")]
        assert mk and mk[0]["px"] == lim and mk[0]["side"] == "buy"
        assert abs(acct["perp"][TK]["q"] - sum(f["qty"] for f in mk)) < 1e-6
