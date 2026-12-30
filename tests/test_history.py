"""engine/history.py: settled ladders, prints and hourly candles from Kalshi's own history, and their readers."""
import gzip
import json
import pathlib
import sys
import time
from urllib.parse import parse_qs, urlparse

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

from kc_helpers import ROOT    # noqa: E402,F401

from engine import history as Hs    # noqa: E402
from engine import panel    # noqa: E402
from engine.http import HttpError    # noqa: E402
from engine.store import read_json    # noqa: E402

H, DAY = 3600.0, 86400.0
T1 = 1797723380.0                       # the engine's first frame: 2026-12-19T23:36:20Z
NOW = T1 + 6 * DAY
BASE = "https://x.test/trade-api/v2"


def cfg(**kw):
    h = {"series": ["KXGOLDD", "KXWTI"], "days": 30}
    h.update(kw)
    return {"universe": {"base": BASE}, "history": h}


def iso(ts):
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(ts))


def first_frame(data, ts=T1):
    d = data / "snaps" / time.strftime("%Y-%m-%d", time.gmtime(ts))
    d.mkdir(parents=True, exist_ok=True)
    with gzip.open(d / "2336.json.gz", "wt", encoding="utf-8") as f:
        json.dump({"ts": ts, "ok": True, "markets": [{"id": "K:KXGOLDD-26DEC21-T3600", "close": ts + DAY}]}, f)


def raw(t, close, result="yes", vol="250.00", value="3611.4", opened=None, **kw):
    r = {"ticker": t, "event_ticker": t.rsplit("-", 1)[0], "series_ticker": t.split("-")[0], "status": "finalized",
         "result": result, "expiration_value": value, "close_time": iso(close), "open_time": iso(opened or close - 30 * H),
         "settlement_ts": iso(close + 600), "volume_fp": vol, "title": "Gold close?", "strike_type": "greater",
         "floor_strike": float(t.rsplit("-T", 1)[1]), "yes_bid_dollars": "0.9900", "yes_ask_dollars": "1.0000"}
    r.update(kw)
    return r


def candle(ts, yb, ya, shape="dollars", vol=5):
    if shape == "dollars":      # the fixed-point spelling
        return {"end_period_ts": int(ts), "yes_bid": {"close_dollars": f"{yb:.4f}", "open_dollars": "0.1000"},
                "yes_ask": {"close_dollars": f"{ya:.4f}"}, "price": {"close_dollars": f"{(yb + ya) / 2:.4f}"},
                "volume_fp": f"{vol:.2f}", "open_interest_fp": "40.00"}
    if shape == "cents":        # the legacy integer-cent spelling
        return {"end_period_ts": int(ts), "yes_bid": {"close": int(round(yb * 100))}, "yes_ask": {"close": int(round(ya * 100))},
                "price": {"close": None}, "volume": vol, "open_interest": 40}
    if shape == "skill":        # the spelling in the vendored skill reference
        return {"ts": int(ts), "yes_bid": {"close": f"{yb:.2f}"}, "yes_ask": {"close": f"{ya:.2f}"},
                "price": {"close": f"{(yb + ya) / 2:.2f}"}, "volume": vol, "open_interest": 40}
    return {"when": int(ts), "bid": yb, "ask": ya}       # something this module has never seen


class Api:
    """A fake public API. `markets` {series: [raw market]}, `candles` {ticker: [candle]}."""

    def __init__(self, markets, candles=None, list_ok=("settled_ts",), batch=True, page=1000, fail=None,
                 cutoff=T1 - 100 * DAY, archive=None, archive_candles=None):
        self.markets, self.candles, self.list_ok, self.batch = markets, candles or {}, set(list_ok), batch
        self.page, self.fail, self.calls = page, dict(fail or {}), []
        self.cutoff, self.archive, self.archive_candles = cutoff, archive or {}, archive_candles or {}

    def _variant(self, path, q):
        if path.endswith("/historical/markets"):
            return "historical"
        if "min_settled_ts" in q:
            return "settled_ts"
        if "min_close_ts" in q:
            return "close_ts"
        return "settled"

    def __call__(self, url, *a, **k):
        for bad in ("/portfolio", "/orders", "/fills", "/login"):
            assert bad not in url
        u = urlparse(url)
        path, q = u.path, {k2: v[0] for k2, v in parse_qs(u.query).items()}
        self.calls.append((path, q))
        for frag, status in list(self.fail.items()):
            if frag in path:
                raise HttpError(url, status, "x")
        if path.endswith("/historical/cutoff"):
            if self.cutoff is None:
                raise HttpError(url, 404, "no such route")
            return {"market_settled_ts": iso(self.cutoff), "trades_created_ts": iso(self.cutoff)}
        if "/historical/markets/" in path:
            t = path.split("/")[-2]
            if t not in self.archive_candles:
                raise HttpError(url, 404, "not found")
            return {"ticker": t, "candlesticks": self.archive_candles[t]}
        if path.endswith("/historical/markets"):
            rows = self.archive.get(q["series_ticker"], [])
            i = int(q.get("cursor") or 0)
            return {"markets": rows[i:i + self.page], "cursor": str(i + self.page) if i + self.page < len(rows) else ""}
        if path.endswith("/markets/candlesticks"):
            if not self.batch:
                raise HttpError(url, 404, "no such route")
            return {"markets": [{"market_ticker": t, "candlesticks": self.candles[t]}
                                for t in q["market_tickers"].split(",") if t in self.candles]}
        if path.endswith("/candlesticks"):
            t = path.split("/")[-2]
            if t not in self.candles:
                raise HttpError(url, 404, "not found")
            return {"ticker": t, "candlesticks": self.candles[t]}
        var = self._variant(path, q)
        if var not in self.list_ok:
            raise HttpError(url, 400, "bad filter")
        rows = self.markets.get(q["series_ticker"], [])
        i = int(q.get("cursor") or 0)
        nxt = i + self.page
        return {"markets": rows[i:nxt], "cursor": str(nxt) if nxt < len(rows) else ""}


def day(ts):
    return time.strftime("%Y-%m-%d", time.gmtime(ts))


def parse_close(m):
    import calendar
    return float(calendar.timegm(time.strptime(m["close_time"], "%Y-%m-%dT%H:%M:%SZ")))


def gold_day(close, strikes=(3600, 3610, 3620), result_above=3611.4):
    return [raw(f"KXGOLDD-{time.strftime('%y%b%d', time.gmtime(close)).upper()}17-T{k}", close,
                "yes" if result_above > k else "no") for k in strikes]


def run(c, data, api, ticks=1, now=NOW, slow=False, snap=None):
    out = None
    for i in range(ticks):
        out = Hs.step(c, data, snap or {"ms": 9000}, now + 120 * i, api, slow)
    return out


def test_discover_files_settled_markets_results_and_prints(tmp_path):
    first_frame(tmp_path)
    close = T1 - 3 * DAY
    rows = gold_day(close) + [raw("KXGOLDD-26DEC2117-T3600", T1 + DAY),            # closed after the first frame
                              raw("KXGOLDD-26NOV0117-T3500", T1 - 40 * DAY),        # older than the window
                              raw("KXGOLDD-26DEC1617-T3630", close, result="", status="active"),   # no result
                              raw("KXGOLDD-26DEC1617-T3640", close, "no", vol="0.00")]             # never traded
    api = Api({"KXGOLDD": rows})
    st = run(cfg(calls_per_tick=4), tmp_path, api)
    assert st["listed"] == 4 and st["markets"] == 4 and st["api"][0] == "settled_ts"
    hm = panel.history_markets(tmp_path)
    assert set(hm) == {f"K:KXGOLDD-26DEC1617-T{k}" for k in (3600, 3610, 3620, 3640)}
    one = hm["K:KXGOLDD-26DEC1617-T3610"]
    assert one["res"] == 1.0 and one["ts"] == close + 600 and one["v"] == 3611.4 and one["vol"] == 250.0
    assert one["m"]["event"] == "K:KXGOLDD-26DEC1617" and one["m"]["close"] == close and one["m"]["und"] == "GOLD"
    assert one["m"]["strike"] == {"type": "greater", "floor": 3610.0, "cap": None}
    assert not {"yb", "ya", "ybs", "status", "vol"} & set(one["m"])                 # the final quote is not a quote
    state = read_json(tmp_path / "meta" / "panel" / "history" / "state.json")
    assert state["t1"] == T1 and "KXGOLDD-26DEC1617-T3640" not in state["todo"]     # untraded: no candles asked
    out = panel.outcomes(tmp_path)
    assert out["K:KXGOLDD-26DEC1617-T3620"] == [0.0, close + 600]
    pr = panel.prints(tmp_path)["K:KXGOLDD-26DEC1617"]
    assert pr["v"] == 3611.4 and pr["n"] == 4 and pr["series"] == "KXGOLDD" and pr["src"] == "history"


def test_recorded_results_and_prints_win_over_history(tmp_path):
    first_frame(tmp_path)
    api = Api({"KXGOLDD": gold_day(T1 - 2 * DAY)})
    run(cfg(), tmp_path, api)
    mid = "K:KXGOLDD-26DEC1717-T3600"
    (tmp_path / "meta" / "settled.json").write_text(json.dumps({mid: [0.0, 5.0]}))
    (tmp_path / "meta" / "settle_values.json").write_text(json.dumps({"K:KXGOLDD-26DEC1717": {"v": 1.0, "n": 9}}))
    assert panel.outcomes(tmp_path)[mid] == [0.0, 5.0]
    assert panel.prints(tmp_path)["K:KXGOLDD-26DEC1717"] == {"v": 1.0, "n": 9}


def test_list_variant_falls_back_and_is_remembered(tmp_path):
    first_frame(tmp_path)
    api = Api({"KXGOLDD": gold_day(T1 - 2 * DAY), "KXWTI": []}, list_ok=("close_ts",))
    st = run(cfg(calls_per_tick=20), tmp_path, api)
    assert st["api"][0] == "close_ts" and st["markets"] == 3 and st["series_done"] == 2
    lists = [(p, q) for p, q in api.calls if "candlesticks" not in p and "cutoff" not in p]
    # gold: settled_ts 400, settled 400, close_ts ok; wti: close_ts first (remembered), empty = nothing in the window
    assert ["min_settled_ts" in q for _, q in lists[:3]] == [True, False, False]
    assert len(lists) == 4 and lists[3][1]["series_ticker"] == "KXWTI" and "min_close_ts" in lists[3][1]
    probe = read_json(tmp_path / "meta" / "panel" / "history" / "api_probe.json")
    assert probe["list_close_ts"]["n"] == 3 and "close_time" in probe["list_close_ts"]["item_keys"]
    assert probe["list_settled_ts!"]["status"] == 400


def test_paging_resumes_across_ticks_within_the_budget(tmp_path):
    first_frame(tmp_path)
    rows = [m for d in range(2, 8) for m in gold_day(T1 - d * DAY)]
    api = Api({"KXGOLDD": rows}, page=5)
    st = run(cfg(calls_per_tick=3, series=["KXGOLDD"]), tmp_path, api)           # the cutoff, then two pages
    assert st["calls"] == 3 and st["markets"] == 10 and st["series_done"] == 0
    st = run(cfg(calls_per_tick=2, series=["KXGOLDD"]), tmp_path, api, now=NOW + 120)
    assert st["markets"] == 18 and st["series_done"] == 1
    assert len(panel.history_markets(tmp_path)) == 18 and len(api.calls) == 5


def _one_day(tmp_path, shape, batch, **kw):
    first_frame(tmp_path)
    close = T1 - 3 * DAY
    rows = gold_day(close)
    cs = {m["ticker"]: [candle(close - (5 - i) * H, 0.40 + 0.01 * i, 0.44 + 0.01 * i, shape) for i in range(6)]
          for m in rows}
    api = Api({"KXGOLDD": rows}, cs, batch=batch, **kw)
    return close, api, run(cfg(calls_per_tick=20, series=["KXGOLDD"]), tmp_path, api)


def test_batch_candles_become_hourly_frames(tmp_path):
    close, api, st = _one_day(tmp_path, "dollars", True)
    assert st["candled"] == 3 and st["candles"] == 18 and st["todo"] == 0 and st["done"] == 1
    assert st["api"] == ["settled_ts", "batch"]
    assert sum(1 for p, _ in api.calls if "candlesticks" in p) == 1                 # one call for the whole ladder
    frames = list(panel.history_frames(tmp_path))
    assert [f["ts"] for f in frames] == [close - (5 - i) * H for i in range(6)]
    assert all(f["ok"] and f["src"] == "candles" and len(f["markets"]) == 3 and "perps" not in f for f in frames)
    m = next(x for x in frames[2]["markets"] if x["id"] == "K:KXGOLDD-26DEC1617-T3610")
    assert (m["yb"], m["ya"], m["na"], m["nb"]) == (0.42, 0.46, 0.58, 0.54)
    assert m["ybs"] == 0.0 and m["yas"] == 0.0 and m["hist"] == 1                   # no size: a backtest cannot fill
    assert m["vol"] == 15.0 and m["volh"] == 5.0 and m["close"] == close and m["series"] == "KXGOLDD"
    assert [f["ts"] for f in panel.history_frames(tmp_path, start=close - 2 * H, end=close - H)] == [close - 2 * H, close - H]
    # done: a later tick asks nothing
    n = len(api.calls)
    assert run(cfg(series=["KXGOLDD"]), tmp_path, api, now=NOW + 120)["done"] == 1 and len(api.calls) == n
    assert list(panel.frames(tmp_path))[0]["ts"] == T1                              # the recorded stream is untouched
    cov = panel.coverage(tmp_path)
    assert cov["history_markets"] == 3 and cov["history_events"] == 1 and cov["history_candle_days"] == 1


def test_no_batch_endpoint_means_one_market_a_call(tmp_path):
    close, api, st = _one_day(tmp_path, "cents", False)
    assert st["api"] == ["settled_ts", "single"] and st["candled"] == 3 and st["done"] == 1
    singles = [p for p, _ in api.calls if "/series/KXGOLDD/markets/" in p]
    assert len(singles) == 3
    m = list(panel.history_frames(tmp_path))[0]["markets"][0]
    assert (m["yb"], m["ya"]) == (0.40, 0.44)                                       # integer cents read as cents


def test_skill_reference_spelling_parses(tmp_path):
    assert Hs.parse_candle(candle(1000, 0.4, 0.6, "skill")) == [1000, 0.4, 0.6, 0.5, 5.0, 40.0]
    assert Hs.parse_candle({"end_period_ts": 1000, "yes_bid": {"close_dollars": "0.0000"},
                            "yes_ask": {"close_dollars": "1.0000"}})[1:3] == [None, None]     # no quote, not 0 and 1
    assert Hs.parse_candle({"yes_bid": {"close": 40}}) is None                      # no timestamp
    assert Hs._px({"close": 1}, "close") == 0.01 and Hs._px({"close": "1.0000"}, "close") == 1.0


def test_unknown_candle_shape_halts_and_files_nothing(tmp_path):
    close, api, st = _one_day(tmp_path, "weird", False)
    assert "unknown shape" in st["halt"] and st["candled"] == 0 and st["candles"] == 0
    assert panel.history_days(tmp_path) == [] and list(panel.history_frames(tmp_path)) == []
    probe = read_json(tmp_path / "meta" / "panel" / "history" / "api_probe.json")
    assert "when" in probe["candles_unparsed"]["sample"]
    n = len(api.calls)
    st = run(cfg(series=["KXGOLDD"]), tmp_path, api, now=NOW + 120)
    assert len(api.calls) == n and "unknown shape" in st["halt"]                    # halted: no call, nothing lost
    assert len(panel.history_markets(tmp_path)) == 3                                # results and prints still filed
    for cs in api.candles.values():                                                 # the parser is fixed 6 h later
        cs[:] = [candle(close - H, 0.3, 0.4)]
    st = run(cfg(series=["KXGOLDD"], calls_per_tick=20), tmp_path, api, now=NOW + 7 * H)
    assert "halt" not in st and st["candled"] >= 1


def test_slow_tick_busy_tick_rate_limit_and_errors_cost_nothing(tmp_path):
    first_frame(tmp_path)
    api = Api({"KXGOLDD": gold_day(T1 - 2 * DAY)})
    assert run(cfg(), tmp_path, api, slow=True) == {"skip": "slow"} and not api.calls
    assert run(cfg(), tmp_path, api, snap={"ms": 99000})["skip"] == "deadline" and not api.calls
    api.fail = {"/markets": 429}
    st = run(cfg(), tmp_path, api)
    assert st["calls"] == 2 and st["markets"] == 0                                  # the cutoff, then a 429
    assert run(cfg(), tmp_path, api, now=NOW + 120)["skip"] == "cool" and len(api.calls) == 2
    api.fail = {"/markets": 503}                                                    # server trouble: retried in an hour
    st = run(cfg(), tmp_path, api, now=NOW + 700)
    assert st["markets"] == 0 and st["series_done"] == 0
    api.fail = {}
    assert run(cfg(), tmp_path, api, now=NOW + 900)["calls"] == 0                   # both series wait out retry_s
    assert run(cfg(calls_per_tick=20), tmp_path, api, now=NOW + 700 + 3601)["markets"] == 3


def test_no_frames_no_history(tmp_path):
    assert run(cfg(), tmp_path, Api({})) == {"skip": "no frames"}
    assert Hs.step({"universe": {"base": BASE}, "history": {"enabled": False}}, tmp_path, {}, NOW, Api({}), False) == {"off": 1}


def test_weekly_and_daily_markets_merge_in_time_order(tmp_path):
    first_frame(tmp_path)
    d1, d2 = T1 - 5 * DAY, T1 - 3 * DAY
    wk = raw("KXGOLDW-26DEC16-T3600", d2 + 2 * H, opened=d2 - 6 * DAY)
    rows = gold_day(d1, strikes=(3600,)) + gold_day(d2, strikes=(3600,))
    cs = {rows[0]["ticker"]: [candle(d1 - 2 * H, 0.2, 0.3), candle(d1, 0.2, 0.3)],
          rows[1]["ticker"]: [candle(d2 - 2 * H, 0.5, 0.6)],
          wk["ticker"]: [candle(d1 - 2 * H, 0.7, 0.8), candle(d1 - H, 0.7, 0.8), candle(d2 - 2 * H, 0.7, 0.8),
                         candle(d2 + 2 * H, 0.9, 0.95), candle(d2 + 9 * H, 0.9, 0.95)]}        # the last is after its close
    api = Api({"KXGOLDD": rows, "KXGOLDW": [wk]}, cs)
    st = run(cfg(series=["KXGOLDD", "KXGOLDW"], calls_per_tick=20), tmp_path, api)
    assert st["done"] == 1 and st["candles"] == 7
    frames = list(panel.history_frames(tmp_path))
    ts = [f["ts"] for f in frames]
    assert ts == sorted(ts) and len(ts) == len(set(ts)) == 5
    by = {f["ts"]: sorted(m["id"] for m in f["markets"]) for f in frames}
    assert by[d1 - 2 * H] == ["K:KXGOLDD-26DEC1417-T3600", "K:KXGOLDW-26DEC16-T3600"]
    assert by[d2 - 2 * H] == ["K:KXGOLDD-26DEC1617-T3600", "K:KXGOLDW-26DEC16-T3600"]
    assert by[d2 + 2 * H] == ["K:KXGOLDW-26DEC16-T3600"]


def test_a_market_the_batch_skips_is_asked_alone_then_dropped(tmp_path):
    first_frame(tmp_path)
    close = T1 - 3 * DAY
    rows = gold_day(close)
    cs = {m["ticker"]: [candle(close - H, 0.4, 0.5)] for m in rows[:2]}             # the third has no candles anywhere
    api = Api({"KXGOLDD": rows}, cs)
    st = run(cfg(series=["KXGOLDD"], calls_per_tick=20, max_tries=3), tmp_path, api, ticks=4)
    assert st["candle_markets"] == 2 and st["dropped"] == 1 and st["todo"] == 0 and st["done"] == 1
    assert any("/historical/markets/" in p for p, _ in api.calls)                   # the single path tried the archive


def test_calibration_reads_history_only_when_asked(tmp_path):
    sys.path.insert(0, str(ROOT / "scripts"))
    import calibration as C
    first_frame(tmp_path)
    close = T1 - 3 * DAY
    rows = gold_day(close)
    cs = {m["ticker"]: [candle(close - 3 * H, 0.40, 0.44), candle(close - H, 0.45, 0.50)] for m in rows}
    run(cfg(series=["KXGOLDD"], calls_per_tick=20), tmp_path, Api({"KXGOLDD": rows}, cs))
    obs, info = C.build_observations(tmp_path)
    assert obs == [] and info["frames_from_history"] == 0 and info["history"] is False
    obs, info = C.build_observations(tmp_path, history=True)
    assert info["frames_from_history"] == 2 and info["observations_from_history"] == len(obs) > 0
    assert {o["src"] for o in obs} == {"candles"} and {o["event"] for o in obs} == {"K:KXGOLDD-26DEC1617"}
    o = next(x for x in obs if x["id"].endswith("T3600") and abs(x["mid"] - 47.5) < 1e-9)
    assert o["hit"] == 1.0 and o["yes_net"] < 50.0                                  # paid the ask and the fee
    assert "HOURLY" in C.markdown(C.scan(tmp_path, history=True))
    assert "HOURLY" not in C.markdown(C.scan(tmp_path))


def test_runner_calls_history_on_live_fast_ticks_only_and_survives_its_failure(tmp_path, monkeypatch):
    import engine.runner as R
    from kc_helpers import NOW as KNOW, make_root, mkt, snap
    root = make_root(tmp_path, [])
    data = tmp_path / "data"
    ms = [mkt(f"KXSIMPOL-26DEC20-{x}", close=KNOW + 20 * DAY) for x in "AB"]
    calls = []

    def live(cfg_, now, *a, **k):
        s = snap(now, ms)
        s.setdefault("stats", {})
        s["ms"] = 100
        return s

    def hist(cfg_, d, s, now, http, is_slow):
        calls.append((now, is_slow))
        if len(calls) == 2:
            raise RuntimeError("boom")
        return {"calls": 0, "markets": 0}

    import engine.fetch as F
    monkeypatch.setattr(F, "live_snapshot", live)
    monkeypatch.setattr(R.venue_history, "step", hist)
    monkeypatch.setattr(R.outcomes, "step", lambda *a, **k: {})
    R.run_tick(root, data, now=KNOW, http=lambda url, *a, **k: {}, build_site=False, fast="auto")      # slow: skipped
    assert calls == []
    R.run_tick(root, data, now=KNOW + 120, http=lambda url, *a, **k: {}, build_site=False, fast="auto")
    assert calls == [(KNOW + 120, False)]
    assert read_json(data / "health.json")["stats"]["history"] == {"calls": 0, "markets": 0}
    R.run_tick(root, data, now=KNOW + 240, http=lambda url, *a, **k: {}, build_site=False, fast="auto")
    h = read_json(data / "health.json")
    assert h["ok"] and "boom" in h["stats"]["history"]["err"]                       # a fault is a stats line
    R.run_tick(root, data, now=KNOW + 360, snapshot=snap(KNOW + 360, ms), build_site=False, fast="auto")
    assert len(calls) == 2                                                          # replays never reach it


def test_markets_older_than_the_cutoff_come_from_the_archive(tmp_path):
    first_frame(tmp_path)
    new, old = T1 - 3 * DAY, T1 - 20 * DAY
    live, arch = gold_day(new, strikes=(3600,)), gold_day(old, strikes=(3600,)) + gold_day(T1 - 50 * DAY, strikes=(3600,))
    lc = {live[0]["ticker"]: [candle(new - H, 0.40, 0.44)]}
    ac = {arch[0]["ticker"]: [candle(old - H, 0.30, 0.34, "skill")]}                 # the archive's plain spelling
    api = Api({"KXGOLDD": live}, lc, cutoff=T1 - 10 * DAY, archive={"KXGOLDD": arch}, archive_candles=ac)
    st = run(cfg(series=["KXGOLDD"], calls_per_tick=20), tmp_path, api)
    assert st["markets"] == 2 and st["candles"] == 2 and st["done"] == 1 and st["dropped"] == 0
    assert st["cutoff"] == time.strftime("%Y-%m-%d", time.gmtime(T1 - 10 * DAY))
    paths = [p for p, _ in api.calls]
    assert paths[0].endswith("/historical/cutoff") and any(p.endswith("/historical/markets") for p in paths)
    assert not any(arch[0]["ticker"] in p and "/series/" in p for p in paths)       # asked of the archive directly
    frames = list(panel.history_frames(tmp_path))
    assert [(f["ts"], f["markets"][0]["yb"], f["markets"][0]["ya"]) for f in frames] == [(old - H, 0.30, 0.34), (new - H, 0.40, 0.44)]


def test_window_newer_than_the_cutoff_never_pages_the_archive(tmp_path):
    first_frame(tmp_path)
    api = Api({"KXGOLDD": gold_day(T1 - 2 * DAY)}, archive={"KXGOLDD": gold_day(T1 - 5 * DAY)})
    st = run(cfg(series=["KXGOLDD"], calls_per_tick=20), tmp_path, api)
    assert st["markets"] == 3 and not any(p.endswith("/historical/markets") for p, _ in api.calls)
    # an unknown cutoff (route missing) means the archive is paged as well
    d2 = tmp_path / "b"
    first_frame(d2)
    api = Api({"KXGOLDD": gold_day(T1 - 2 * DAY)}, cutoff=None, archive={"KXGOLDD": gold_day(T1 - 5 * DAY)})
    st = run(cfg(series=["KXGOLDD"], calls_per_tick=20), d2, api)
    assert st["markets"] == 6 and "cutoff" not in st


def test_a_series_added_after_the_history_was_done_is_discovered_and_the_old_ones_are_not_listed_again(tmp_path):
    """2026-12-27: config history.series grew by the monthly high/low and max/min series; a finished state must pick
    the new ones up on the next tick without paging the series it already has."""
    first_frame(tmp_path)
    api = Api({"KXGOLDD": gold_day(T1 - 2 * DAY)})
    st = run(cfg(series=["KXGOLDD"], calls_per_tick=20), tmp_path, api)
    assert st["done"] == 1 and st["markets"] == 3
    n_calls = len(api.calls)
    again = run(cfg(series=["KXGOLDD"], calls_per_tick=20), tmp_path, api, now=NOW + 600)
    assert again["done"] == 1 and len(api.calls) == n_calls                       # nothing to do: no call
    close = T1 - 12 * DAY
    hi = [raw(f"KXWTIHIGHM-26DEC31-T{k}", close, "yes" if k <= 61 else "no", value="61.5", vol="40.00") for k in (59, 61, 63)]
    api2 = Api({"KXGOLDD": gold_day(T1 - 2 * DAY), "KXWTIHIGHM": hi})
    st2 = run(cfg(series=["KXGOLDD", "KXWTIHIGHM"], calls_per_tick=20), tmp_path, api2, now=NOW + 1200)
    assert st2["markets"] == 6 and st2["series_done"] == 2 and st2["done"] == 1
    listed = [q["series_ticker"] for p, q in api2.calls if p.endswith("/markets") and "series_ticker" in q]
    assert set(listed) == {"KXWTIHIGHM"}                                       # KXGOLDD was not paged again
    hm = panel.history_markets(tmp_path)
    assert hm["K:KXWTIHIGHM-26DEC31-T61"]["res"] == 1.0 and hm["K:KXWTIHIGHM-26DEC31-T63"]["res"] == 0.0
    assert panel.prints(tmp_path)["K:KXWTIHIGHM-26DEC31"]["series"] == "KXWTIHIGHM"


def test_every_configured_history_series_is_a_series_of_the_universe():
    """A typo in history.series would page the venue for nothing for ever (and never be 'done' only by luck)."""
    conf = json.loads((ROOT / "config" / "fund.json").read_text())
    known = {s for v in conf["universe"]["series_by_pod"].values() for s in v}
    ser = conf["history"]["series"]
    assert len(ser) == len(set(ser)), "duplicate history series"
    assert not [s for s in ser if s not in known], [s for s in ser if s not in known]


def test_a_count_ladder_of_a_non_commodity_category_is_filed_with_its_integer_print(tmp_path):
    """2026-12-30: the Hormuz transit-count ladders (category 'Politics' at the venue, print = a count of calls) and
    the data-release ladders joined history.series. They must be filed like a price ladder: result, print, candles."""
    first_frame(tmp_path)
    (tmp_path / "cache").mkdir(parents=True, exist_ok=True)
    (tmp_path / "cache" / "kalshi_series.json").write_text(json.dumps(
        {"v": {"KXHORMUZWEEKLY": {"c": "Politics", "f": "quadratic", "m": 1.0}}}))
    close = T1 - 6 * DAY
    wk = [raw(f"KXHORMUZWEEKLY-26DEC13-T{k}", close, "yes" if 26 > k else "no", value="26", vol="900.00",
              title="More than %d transit calls?" % k, opened=close - 9 * DAY) for k in (20, 25, 27, 30)]
    lc = {m["ticker"]: [candle(close - 5 * H, 0.10, 0.13), candle(close - H, 0.02, 0.04)] for m in wk}
    lc[wk[1]["ticker"]] = [candle(close - 5 * H, 0.55, 0.58), candle(close - H, 0.93, 0.95)]
    api = Api({"KXHORMUZWEEKLY": wk}, lc)
    st = run(cfg(series=["KXHORMUZWEEKLY"], calls_per_tick=20), tmp_path, api)
    assert st["markets"] == 4 and st["candle_markets"] == 4 and st["done"] == 1 and st["dropped"] == 0
    pr = panel.prints(tmp_path)["K:KXHORMUZWEEKLY-26DEC13"]
    assert pr["v"] == 26.0 and pr["n"] == 4 and pr["series"] == "KXHORMUZWEEKLY"
    out = panel.outcomes(tmp_path)
    assert out["K:KXHORMUZWEEKLY-26DEC13-T25"][0] == 1.0 and out["K:KXHORMUZWEEKLY-26DEC13-T27"][0] == 0.0
    hm = panel.history_markets(tmp_path)["K:KXHORMUZWEEKLY-26DEC13-T25"]
    assert hm["m"]["strike"] == {"type": "greater", "floor": 25.0, "cap": None} and hm["m"]["series"] == "KXHORMUZWEEKLY"
    quotes = [(f["ts"], m["yb"], m["ya"]) for f in panel.history_frames(tmp_path) for m in f["markets"]
              if m["id"] == "K:KXHORMUZWEEKLY-26DEC13-T25"]
    assert quotes == [(close - 5 * H, 0.55, 0.58), (close - H, 0.93, 0.95)]


def test_history_covers_the_count_data_release_and_month_end_ladders():
    """On 2026-12-30 the series with no Kalshi history on file traded 32.5% of the venue's commodity contracts and had
    0 to 2 settled events each on the ledger. Every weekly or monthly ladder a desk owns that settles on a count, a
    data release or a month-end print is in history.series, and the daily and weekly price ladders stay in it."""
    ser = set(json.loads((ROOT / "config" / "fund.json").read_text())["history"]["series"])
    need = {"KXHORMUZWEEKLY", "KXHORMUZPEAK", "KXMAXSHIPSHORMUZ", "KXEIACRUDEW", "KXSPRLVL", "KXOILRIGS",
            "KXGOLDMON", "KXSILVERMON", "KXCOPPERMON", "KXBRENTMON", "KXNATGASMON", "KXTTFMON", "KXDIESELMON",
            "KXTTFD", "KXTTFW", "KXUSGASCPI", "KXEIAGASINVM"}
    assert not need - ser, sorted(need - ser)
    assert {"KXWTI", "KXBRENTD", "KXNATGASD", "KXGOLDD", "KXAAAGASD", "KXAAAGASW", "KXAAAGASM", "KXWTIW"} <= ser


def test_a_longer_window_reopens_the_archive_and_files_only_what_is_older(tmp_path):
    """2026-12-30: every daily and weekly series' first filed market sat on the edge of the 120-day window, so the
    venue holds more. Raising `history.days` on a finished state must page the archive again, file the markets that
    closed in [t1 - days, old start), queue their candles, and neither repeat a market nor read the live listing
    again when the archive boundary is inside the old window."""
    first_frame(tmp_path)
    new, old, older, oldest = T1 - 3 * DAY, T1 - 20 * DAY, T1 - 45 * DAY, T1 - 80 * DAY
    live = gold_day(new, strikes=(3600,))
    arch = [m for d in (old, older, oldest) for m in gold_day(d, strikes=(3600, 3610))]      # newest first
    ac = {m["ticker"]: [candle(parse_close(m) - H, 0.30, 0.34, "skill")] for m in arch}
    lc = {live[0]["ticker"]: [candle(new - H, 0.40, 0.44)]}
    api = Api({"KXGOLDD": live}, lc, cutoff=T1 - 10 * DAY, archive={"KXGOLDD": arch}, archive_candles=ac, page=2)
    st = run(cfg(series=["KXGOLDD"], calls_per_tick=30), tmp_path, api)
    assert st["done"] == 1 and st["markets"] == 3 and st["from"] == day(T1 - 30 * DAY)
    n_calls = len(api.calls)
    assert run(cfg(series=["KXGOLDD"], calls_per_tick=30), tmp_path, api, now=NOW + 600)["done"] == 1
    assert len(api.calls) == n_calls                                              # same window: no call
    wide = cfg(series=["KXGOLDD"], calls_per_tick=30, days=60)
    st2 = run(wide, tmp_path, api, now=NOW + 1200)
    assert st2["listed"] == 2 and st2["markets"] == 5 and st2["done"] == 1 and st2["from"] == day(T1 - 60 * DAY)
    later = api.calls[n_calls:]
    assert not any(p.endswith("/markets") and "/historical" not in p for p, _ in later)    # the live listing is not re-read
    assert not any(p.endswith("/historical/cutoff") for p, _ in later)
    hm = panel.history_markets(tmp_path)
    assert len(hm) == 5 and not any("26SEP" in k for k in hm)                     # 80 days back is still outside
    lines = (tmp_path / "meta" / "panel" / "history" / "markets.jsonl").read_text().splitlines()
    assert len(lines) == 5 and len({json.loads(x)["id"] for x in lines}) == 5     # nothing filed twice
    frames = list(panel.history_frames(tmp_path))
    assert frames[0]["ts"] == older - H and len(frames) == 3                       # the new days have their quotes
    state = read_json(tmp_path / "meta" / "panel" / "history" / "state.json")
    assert state["t0"] == T1 - 60 * DAY and len(state["grown"]) == 1 and state["series"]["KXGOLDD"]["hist"]["n0"] == 2
    n_calls = len(api.calls)
    assert run(wide, tmp_path, api, now=NOW + 1800)["done"] == 1 and len(api.calls) == n_calls
    # a shorter window never un-files or re-lists anything
    short = run(cfg(series=["KXGOLDD"], calls_per_tick=30, days=10), tmp_path, api, now=NOW + 2400)
    assert short["done"] == 1 and short["markets"] == 5 and len(api.calls) == n_calls
    assert read_json(tmp_path / "meta" / "panel" / "history" / "state.json")["t0"] == T1 - 60 * DAY


def test_a_longer_window_with_an_unknown_or_older_archive_boundary_reads_the_live_listing_too(tmp_path):
    first_frame(tmp_path)
    rows = gold_day(T1 - 3 * DAY, strikes=(3600,)) + gold_day(T1 - 45 * DAY, strikes=(3600,))
    api = Api({"KXGOLDD": rows}, cutoff=None)                                     # no archive route at all
    st = run(cfg(series=["KXGOLDD"], calls_per_tick=30), tmp_path, api)
    assert st["done"] == 1 and st["markets"] == 1
    st2 = run(cfg(series=["KXGOLDD"], calls_per_tick=30, days=60), tmp_path, api, now=NOW + 600)
    assert st2["markets"] == 2 and st2["done"] == 1 and st2["listed"] == 1
    # the boundary older than the old window: the live listing held the whole old window and holds part of the new
    d2 = tmp_path / "b"
    first_frame(d2)
    live = gold_day(T1 - 3 * DAY, strikes=(3600,)) + gold_day(T1 - 40 * DAY, strikes=(3600,))
    arch = gold_day(T1 - 55 * DAY, strikes=(3600,))
    api = Api({"KXGOLDD": live}, cutoff=T1 - 50 * DAY, archive={"KXGOLDD": arch})
    assert run(cfg(series=["KXGOLDD"], calls_per_tick=30), d2, api)["markets"] == 1
    st3 = run(cfg(series=["KXGOLDD"], calls_per_tick=30, days=60), d2, api, now=NOW + 600)
    assert st3["markets"] == 3 and st3["done"] == 1


def test_a_longer_window_survives_a_skipped_tick_and_an_archive_listed_oldest_first(tmp_path):
    first_frame(tmp_path)
    days = (T1 - 80 * DAY, T1 - 45 * DAY, T1 - 20 * DAY)                           # oldest first, one page each
    arch = [m for d in days for m in gold_day(d, strikes=(3600, 3610))]
    api = Api({"KXGOLDD": []}, cutoff=T1 - 10 * DAY, archive={"KXGOLDD": arch}, page=2)
    assert run(cfg(series=["KXGOLDD"], calls_per_tick=30), tmp_path, api)["markets"] == 2
    wide = cfg(series=["KXGOLDD"], calls_per_tick=30, days=60)
    busy = run(wide, tmp_path, api, now=NOW + 600, snap={"ms": 10 ** 6})           # a tick past its deadline
    assert busy["skip"] == "deadline" and busy["from"] == day(T1 - 60 * DAY)
    assert read_json(tmp_path / "meta" / "panel" / "history" / "state.json")["t0"] == T1 - 60 * DAY
    st = run(wide, tmp_path, api, now=NOW + 720)
    assert st["markets"] == 4 and st["done"] == 1                                  # the first, wholly older page did not stop it


def test_the_configured_history_window_is_a_year():
    c = json.loads((ROOT / "config" / "fund.json").read_text())
    assert c["history"]["days"] == 365


def test_a_full_markets_file_stops_the_listing_but_not_the_candles(tmp_path):
    """markets.jsonl is one file on the data branch (the host refuses a file over 100 MB): past `max_file_mb` no
    more markets are listed, the candles of those already listed are still fetched, and the state ends done."""
    first_frame(tmp_path)
    arch = [m for d in (T1 - 20 * DAY, T1 - 45 * DAY) for m in gold_day(d, strikes=(3600,))]
    ac = {m["ticker"]: [candle(parse_close(m) - H, 0.30, 0.34, "skill")] for m in arch}
    down = Api({"KXGOLDD": []}, cutoff=T1 - 10 * DAY, archive={"KXGOLDD": arch}, fail={"/candlesticks": 500})
    one = run(cfg(series=["KXGOLDD"], calls_per_tick=30), tmp_path, down)         # listed, its candles not served yet
    assert one["markets"] == 1 and one["todo"] == 1 and "done" not in one
    api = Api({"KXGOLDD": []}, cutoff=T1 - 10 * DAY, archive={"KXGOLDD": arch}, archive_candles=ac)
    wide = cfg(series=["KXGOLDD"], calls_per_tick=30, days=60, max_file_mb=0.0001)
    st = run(wide, tmp_path, api, now=NOW + 600)
    assert st["full"] == 1 and st["listed"] == 0 and st["markets"] == 1 and st["candled"] == 1 and st["done"] == 1
    n_calls = len(api.calls)
    again = run(wide, tmp_path, api, now=NOW + 1200)
    assert again == {"done": 1, "full": 1, "markets": 1, "candle_markets": 1, "todo": 0, "dropped": 0,
                     "from": day(T1 - 60 * DAY)} and len(api.calls) == n_calls
    st2 = run(cfg(series=["KXGOLDD"], calls_per_tick=30, days=60), tmp_path, api, now=NOW + 1800)   # room again
    assert st2["markets"] == 2 and st2["done"] == 1 and "full" not in st2
