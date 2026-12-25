"""Perps desk: fills, netting, marks, funding, stress sizing and the runner end to end."""
import json
import tempfile

from engine import perps as P
from engine.adapters import perps as A
from engine.broker import Broker
from engine.model import new_account
from fund.sizing import Gate
from kc_helpers import NOW, cfg, make_root

WTI = {"id": "P:KXWTIFUTURE", "ticker": "KXWTIFUTURE", "bid": 0.8100, "ask": 0.8102, "bs": 1000.0, "as": 1000.0,
       "last": 0.8101, "ref": 0.8100, "mark": 0.8100, "cs": 0.01, "minq": 0.01, "open": 1, "grp": "CRUDE",
       "title": "WTI"}
BRENT = dict(WTI, id="P:KXBRENTFUTURE", ticker="KXBRENTFUTURE", bid=0.8900, ask=0.8902, last=0.8901, ref=0.89, mark=0.89)


def _broker(c, quotes, gate=None):
    return Broker(c, NOW, 1, {}, {}, gate, perps={q["id"]: q for q in quotes})


def test_long_then_close_books_pnl_and_fees():
    c = cfg()
    a = new_account("B1", "P2", 10000.0, NOW)
    b = _broker(c, [WTI])
    f = b.execute(a, {"inst": "P:KXWTIFUTURE", "side": "buy", "qty": 1000, "fair": 0.82})
    assert f and abs(f[0]["px"] - 0.8102) < 1e-9 and abs(f[0]["qty"] - 500) < 1e-9      # 50% of displayed size
    fee1 = 500 * 0.8102 * 12 / 1e4
    assert abs(a["cash"] - (10000 - fee1)) < 1e-6                                     # cash moves only by fees
    eq = b.equity(a)
    assert abs(eq - (10000 - fee1 + 500 * (0.8100 - 0.8102))) < 1e-6                  # long marked at the bid
    assert b.free_cash(a) < 10000 - 500 * 0.8102 + 1e-6                                # 1x collateral locked
    up = dict(WTI, bid=0.8200, ask=0.8202)
    b2 = _broker(c, [up])
    b2.execute(a, {"inst": "P:KXWTIFUTURE", "side": "sell", "qty": 500, "fair": 0.82})
    assert "KXWTIFUTURE" not in a["perp"]
    fee2 = 500 * 0.82 * 12 / 1e4
    assert abs(a["cash"] - (10000 - fee1 - fee2 + 500 * (0.82 - 0.8102))) < 1e-6


def test_short_marks_at_ask_and_flip():
    c = cfg()
    a = new_account("B1", "P2", 10000.0, NOW)
    b = _broker(c, [WTI])
    b.execute(a, {"inst": "P:KXWTIFUTURE", "side": "sell", "qty": 100, "fair": 0.80})
    assert a["perp"]["KXWTIFUTURE"]["q"] == -100
    eq = b.equity(a)
    assert eq < 10000                                                                  # marked at the ask, fee paid
    b.execute(a, {"inst": "P:KXWTIFUTURE", "side": "buy", "qty": 150, "fair": 0.82})
    p = a["perp"]["KXWTIFUTURE"]
    assert abs(p["q"] - 50) < 1e-9 and abs(p["avg"] - 0.8102) < 1e-9


def test_closed_market_and_cash_limits():
    c = cfg()
    a = new_account("B1", "P2", 100.0, NOW)
    b = _broker(c, [dict(WTI, open=0)])
    assert b.execute(a, {"inst": "P:KXWTIFUTURE", "side": "buy", "qty": 10, "fair": 0.82}) == []
    assert "closed" in a["last_reject"]
    b = _broker(c, [WTI])
    b.execute(a, {"inst": "P:KXWTIFUTURE", "side": "buy", "qty": 1000, "fair": 0.82})
    p = a["perp"]["KXWTIFUTURE"]
    assert p["q"] * p["avg"] <= 100.0                                                   # no leverage


def test_stress_worst_loss_hedged_vs_outright():
    c = cfg()
    out = P.worst_loss([("KXWTIFUTURE", 1000, 0.81)], c)
    hedged = P.worst_loss([("KXWTIFUTURE", 1000, 0.81), ("KXBRENTFUTURE", -910, 0.89)], c)
    assert abs(out - 810 * (0.12 + 0.03)) < 1e-6
    assert hedged < 0.5 * out                                                          # the group shock cancels


def test_gate_trims_outright_but_allows_hedge():
    c = cfg()
    a = new_account("B1", "P2", 30000.0, NOW)
    pods = {"P2": {"capital": 100000.0, "room": 5000.0, "size_mult": 1.0, "open": True}}
    g = Gate(c, NOW, {"B1": a}, pods, 1_000_000.0)
    big = dict(WTI, bs=1e6, **{"as": 1e6})
    bb = dict(BRENT, bs=1e6, **{"as": 1e6})
    b = _broker(c, [big, bb], g)
    b.execute(a, {"inst": "P:KXWTIFUTURE", "side": "buy", "qty": 20000, "fair": 0.82})
    q = a["perp"]["KXWTIFUTURE"]["q"]
    # subject limit min(1.5% x 100k, 0.3 x 5000) = 1500 at 15% stress -> notional <= 10k; market idio 500 at 3% -> 16.7k
    assert 0 < q * 0.8102 <= 10000 + 1
    b.execute(a, {"inst": "P:KXBRENTFUTURE", "side": "sell", "qty": q * 0.81 / 0.89, "fair": 0.88})
    assert a["perp"].get("KXBRENTFUTURE", {}).get("q", 0) < 0                          # the hedge goes through


def test_funding_charged_at_instants_against_rich_longs():
    c = cfg()
    a = new_account("B1", "P2", 10000.0, NOW)
    a["perp"] = {"KXWTIFUTURE": {"q": 1000.0, "avg": 0.81, "real": 0.0, "fee": 0.0, "fund": 0.0, "open": NOW, "grp": "CRUDE"}}
    rich = dict(WTI, bid=0.8150, ask=0.8152, ref=0.8100)
    t0 = 1796126400.0 - 60          # 2026-12-01 11:59 UTC; 16:00 is the next instant
    paid = P.apply_funding(a, {"P:KXWTIFUTURE": rich}, c, t0, t0 + 5 * 3600)
    assert paid and paid[0][1] > 0 and a["cash"] < 10000
    assert P.apply_funding(a, {"P:KXWTIFUTURE": rich}, c, t0 + 5 * 3600, t0 + 5 * 3600 + 60) == []


def test_adapter_normalise_and_book():
    raw = {"ticker": "KXWTIFUTURE", "title": "WTI Crude Oil", "asset_class": "Energy", "bid": "0.7985", "ask": "0.8125",
           "bid_size_fp": "10.01", "ask_size_fp": "196.92", "price": "0.8116", "contract_size": "0.010000",
           "reference_price": {"price": "0.8111", "ts_ms": 1797631199950}, "settlement_mark_price": {"price": "0.8111"},
           "schedule": {"is_open": False, "next_open_ts": 1797807600}, "tick_size": "0.0001", "minimum_quantity": "0.01",
           "status": "active"}
    n = A.normalise(raw, {"grp": "CRUDE", "und": "WTI"})
    assert n["id"] == "P:KXWTIFUTURE" and n["open"] == 0 and abs(n["ref"] - 0.8111) < 1e-9 and n["cs"] == 0.01
    assert A.normalise(dict(raw, ask="922337203685477.5807"), {})["ask"] is None
    bk = A.parse_book({"orderbook": {"bids": [["0.80", "5"], ["0.81", "2"]], "asks": [{"price": "0.82", "quantity": "3"}]}})
    assert bk["bids"][0] == [0.81, 2.0] and bk["asks"][0] == [0.82, 3.0]


def test_runner_end_to_end_in_the_sim_world():
    from engine.runner import run_tick
    from engine.sim import SimWorld
    with tempfile.TemporaryDirectory() as tmp:
        root = make_root(tmp, [{"id": "P2-01", "pod": "P2", "name": "demo", "module": "strategies._test.perp_demo",
                                "alloc": 10000}])
        data = root.parent / "data"
        w = SimWorld(seed=5, step_s=1800)
        for _ in range(120):
            s = w.step()
            out = run_tick(root, data, now=w.now, snapshot=s, build_site=False, record=False)
            assert not out["errors"], out["errors"]
        acct = json.load(open(data / "accounts" / "P2-01.json"))
        fills = [json.loads(l) for p in sorted((data / "fills").glob("*.jsonl")) for l in open(p)]
        assert any(f.get("perp") for f in fills)
        assert (data / "meta" / "perp_bars.json").exists()
        assert acct["status"] == "active"


def test_trader_overrides_clamp_to_bands_and_pause():
    from engine.runner import apply_overrides

    class S:
        BANDS = {"z_in": [1.0, 3.0]}
    out = apply_overrides(S, {"z_in": 2.0, "n": 24}, {"params": {"z_in": 9.0, "n": 1}})
    assert out == {"z_in": 3.0, "n": 24}                     # clamped; undeclared keys untouchable
    from engine.runner import run_tick
    from engine.sim import SimWorld
    with tempfile.TemporaryDirectory() as tmp:
        root = make_root(tmp, [{"id": "P2-01", "pod": "P2", "name": "demo", "module": "strategies._test.perp_demo", "alloc": 10000}])
        (root / "pods" / "P2").mkdir(parents=True)
        (root / "pods" / "P2" / "overrides.json").write_text(json.dumps({"P2-01": {"pause": True}}))
        data = root.parent / "data"
        w = SimWorld(seed=5, step_s=1800)
        for _ in range(60):
            run_tick(root, data, now=w.now + 1800, snapshot=w.step(), build_site=False, record=False)
        acct = json.load(open(data / "accounts" / "P2-01.json"))
        assert acct["n_fills"] == 0 and acct.get("paused") is True


def test_dispatch_desk_jobs_quant_first_then_trader():
    import dispatch as D
    st = {"pods": {p: {"status": "active", "state": "green", "born": NOW - 86400} for p in ("P1", "P2")}}
    items = D.plan(NOW, state=st, health={"ts": NOW}, events=[], sessions=[], kings={}, registry={}, seated={"P1": 4})
    kinds = {(i["kind"], i["pod"]) for i in items}
    assert ("quant", "P2") in kinds and ("trade", "P2") not in kinds      # no bots yet: nothing to trade
    assert ("trade", "P1") in kinds
    q2 = next(i for i in items if i["kind"] == "quant" and i["pod"] == "P2")
    assert q2["role"] == "QUANT" and "QUANT.md" in D.role_file(q2)


def test_relaunch_archives_the_ledger_once_and_skips_v1_bots():
    from engine.runner import run_tick
    from engine.sim import SimWorld
    with tempfile.TemporaryDirectory() as tmp:
        root = make_root(tmp, [{"id": "P2-01", "pod": "P2", "name": "demo", "module": "strategies._test.perp_demo", "alloc": 10000}])
        data = root.parent / "data"
        w = SimWorld(seed=9, step_s=1800)
        for _ in range(3):
            run_tick(root, data, now=w.now + 1800, snapshot=w.step(), build_site=False, record=False)
        old_aum = json.load(open(data / "fund" / "state.json"))["aum"]
        ros = {"bots": [{"id": "P2-01", "pod": "P2", "name": "old", "module": "strategies.gone.module", "v1": True}]}
        json.dump(ros, open(root / "fund" / "roster.json", "w"))
        json.dump({"id": "v2-test", "archive_as": "v1"}, open(root / "ops" / "RELAUNCH.json", "w"))
        out = run_tick(root, data, now=w.now + 1800, snapshot=w.step(), build_site=False, record=False)
        assert not out["errors"]
        assert (data / "archive" / "v1" / "fund" / "state.json").exists()
        assert json.load(open(data / "archive" / "v1" / "fund" / "state.json"))["aum"] == old_aum
        st = json.load(open(data / "fund" / "state.json"))
        assert abs(st["aum"] - 1_000_000.0) < 1e-6 and out["bots"] == 0
        run_tick(root, data, now=w.now + 3600, snapshot=w.step(), build_site=False, record=False)
        assert not (data / "archive" / "v2-test").exists()                 # once only


def test_estimated_funding_is_zero_on_a_closed_book():
    """Request ENG-perp-funding-rule item 1: a closed perp keeps a frozen template book; no premium is read off it."""
    c = cfg()
    a = new_account("B1", "P1", 10000.0, NOW)
    a["perp"] = {"KXWTIFUTURE": {"q": 1000.0, "avg": 0.81, "real": 0.0, "fee": 0.0, "fund": 0.0, "open": NOW, "grp": "CRUDE"}}
    wide_closed = dict(WTI, bid=0.7000, ask=0.9000, ref=0.7800, open=0)       # +-200 bps-style frozen wide book
    t0 = 1796126400.0 - 60
    assert P.funding_rate(wide_closed, c["perps"]) == 0.0
    assert P.apply_funding(a, {"P:KXWTIFUTURE": wide_closed}, c, t0, t0 + 5 * 3600) == []
    assert a["cash"] == 10000.0 and a.get("funding", 0.0) == 0.0
    missing_flag = {k: v for k, v in wide_closed.items() if k != "open"}
    assert P.funding_rate(missing_flag, c["perps"]) == 0.0                  # no flag counts as closed
    # the same book open does charge, so the guard is the only difference
    assert P.funding_rate(dict(wide_closed, open=1), c["perps"]) > 0


def test_published_funding_rate_is_honoured_even_when_closed():
    q = dict(WTI, open=0, fr=0.0003)
    assert P.funding_rate(q, cfg()["perps"]) == 0.0003


def test_estimated_funding_can_favour_the_holder_when_the_perp_trades_below_its_index():
    c = cfg()
    a = new_account("B1", "P1", 10000.0, NOW)
    a["perp"] = {"KXWTIFUTURE": {"q": 1000.0, "avg": 0.81, "real": 0.0, "fee": 0.0, "fund": 0.0, "open": NOW, "grp": "CRUDE"}}
    cheap = dict(WTI, bid=0.8040, ask=0.8042, ref=0.8100, open=1)
    t0 = 1796126400.0 - 60
    paid = P.apply_funding(a, {"P:KXWTIFUTURE": cheap}, c, t0, t0 + 5 * 3600)
    assert paid and paid[0][1] < 0 and a["cash"] > 10000                     # documented: sign follows the premium


def test_tier0_maker_fee_is_5_bps_and_taker_12():
    c = cfg()
    assert P.fee(c, 10000.0, maker=True) == 5.0
    assert P.fee(c, 10000.0) == 12.0
    assert P.fee({}, 10000.0, maker=True) == 5.0                              # code default matches the schedule
