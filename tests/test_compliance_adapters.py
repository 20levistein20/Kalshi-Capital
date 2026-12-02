import json

from engine import http as H
from engine.adapters import kalshi as K
from engine.replay import episode_snapshots
from fund import compliance as C

from kc_helpers import NOW, ROOT


def test_policy_rejects_io_imports_clock_dunders_and_hardcoded_tickers():
    bad = {
        "import os\n": "import os",
        "x = open('f')\n": "open",
        "from datetime import datetime\ndef f():\n    return datetime.now()\n": "ctx.now",
        "def f(ctx):\n    return ctx._acct\n": "private",
        "T = 'KXBTCD-26DEC0217-T95000'\n": "hard-coded",
        "def f(c):\n    return type(c)\n": "type",
    }
    for src, frag in bad.items():
        errs = C.policy(src)
        assert errs and any(frag in e for e in errs), (src, errs)
    assert C.policy("import math\nfrom engine.sdk import Strategy\nSERIES = ('KXBTCD', 'KXHIGHNY')\n") == []


def test_similarity_catches_a_renamed_copy_but_not_a_different_bot():
    a = (ROOT / "strategies" / "_test" / "longshot_demo.py").read_text()
    renamed = a.replace("LongshotDemo", "TotallyNew").replace("lo", "low_px")
    assert C.similarity(a, renamed) > 0.9
    b = (ROOT / "engine" / "forecast_trader.py").read_text()
    assert C.similarity(a, b) < 0.9


def test_evolve_blocks_required():
    assert C.evolve_blocks("x = 1\n")
    assert C.evolve_blocks("# EVOLVE-BLOCK-START\nx = 1\n# EVOLVE-BLOCK-END\n") == []


def test_kalshi_normalise_fixed_point_and_strike():
    fx = json.load(open(ROOT / "tests" / "kalshi_fixture.json"))
    raw = fx["page1"]["markets"][0]
    m = K.normalise(raw, {}, NOW)
    assert m["id"] == "K:KXBTCD-26DEC0217-T95000" and m["yb"] == 0.42 and m["ya"] == 0.44 and m["und"] == "BTC"
    assert m["nb"] == 0.56 and m["na"] == 0.58 and m["ybs"] == 310.0


def test_orderbook_fixed_point_and_legacy_shapes():
    fp = K.parse_orderbook({"orderbook_fp": {"yes_dollars": [["0.1500", "100.00"], ["0.1600", "20.00"]], "no_dollars": [["0.8000", "5.00"]]}})
    assert fp["yes"][0] == [0.16, 20.0] and fp["no"] == [[0.8, 5.0]]
    legacy = K.parse_orderbook({"orderbook": {"yes": [[15, 100], [16, 20]], "no": None}})
    assert legacy["yes"][0] == [0.16, 20.0] and legacy["no"] == []


def test_trade_prints_prefer_taker_outcome_side():
    p = K.parse_trade({"trade_id": "t1", "ticker": "KXA-1", "yes_price_dollars": "0.4100", "count_fp": "12.00",
                       "taker_outcome_side": "no", "taker_side": "yes", "created_time": "2026-12-01T12:00:00Z"})
    assert p["side"] == "no" and p["yp"] == 0.41 and p["n"] == 12.0 and p["t"] == "K:KXA-1"


def test_http_refuses_account_and_order_paths():
    try:
        H.http_json("https://api.elections.kalshi.com/trade-api/v2/portfolio/orders")
    except H.HttpError as e:
        assert e.status == -2
    else:
        raise AssertionError("order path must be refused")


def test_replay_never_reveals_settlement_before_close():
    ep = sorted((ROOT / "episodes" / "pmb").glob("*/steps.jsonl.gz"))[0].parent
    meta, snaps = episode_snapshots(ep, every=20)
    closes = {"K:" + t: (v or {}).get("close") for t, v in meta["markets"].items()}
    for s in snaps[:-1]:
        for mid in s["resolved"]:
            assert closes.get(mid) is not None and closes[mid] <= s["ts"]
    last = snaps[-1]
    assert not any(m["id"] in last["resolved"] for m in last["markets"])


def test_prefix_series_is_fair_and_prefers_open_series():
    from engine.adapters.kalshi import prefix_series
    meta = {f"KXEARNINGSMENTION{i:03d}": {} for i in range(300)}
    meta.update({f"KXOSCAR{c}": {} for c in "ABCDEFGHIJ"})
    meta.update({"KXHIGHINFLATION": {}, "KXGGNOM": {}, "KXGGDEAD": {}})
    u = {"pod_priority": ["P1", "P2", "P7"], "series_by_pod": {"P7": ["KXOSCARA"]}, "max_prefix_series": 20,
         "events_sweep_max_pages": 80,
         "series_prefixes_by_pod": {"P1": ["KXEARNINGSMENTION"], "P2": ["KXEARNINGSMENTION"], "P7": ["KXOSCAR", "KXGG"]}}
    mx = {f"KXEARNINGSMENTION{i:03d}-26DEC": 0 for i in range(0, 300, 2)}
    mx.update({f"KXOSCAR{c}-27": 1 for c in "ABCDE"}, **{"KXGGNOM-27": 0})
    out = prefix_series(u, meta, mx, taken={"KXOSCARA"})
    assert len(out) == 20 and len(set(out)) == 20
    assert "KXOSCARA" not in out and "KXGGDEAD" not in out             # taken / no open event (sweep complete)
    assert {"KXOSCARB", "KXOSCARC", "KXOSCARD", "KXOSCARE", "KXGGNOM"} <= set(out)   # small prefixes not starved
    assert all(s in {e.split("-")[0] for e in mx} for s in out)
    # a truncated sweep lets unseen series fill the spare budget
    big = {f"X{i}-1": 0 for i in range(16000)}
    big.update(mx)
    u["max_prefix_series"] = 400
    out2 = prefix_series(u, meta, big)
    assert "KXGGDEAD" in out2 and "KXEARNINGSMENTION001" in out2
