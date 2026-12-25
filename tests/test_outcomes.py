"""engine/outcomes.py: results for every market the engine has seen, and the settlement print per event."""
import gzip
import json
import pathlib
import sys
from urllib.parse import parse_qs, urlparse

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

from kc_helpers import ROOT    # noqa: E402,F401

from engine import outcomes as O    # noqa: E402
from engine.http import HttpError    # noqa: E402
from engine.store import read_json    # noqa: E402

NOW = 1798180000.0
H = 3600.0
CFG = {"universe": {"base": "https://x.test/trade-api/v2"}, "outcomes": {"max_per_tick": 300}}


def iso(ts):
    import time
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(ts))


def frame(data, ts, markets, name):
    d = data / "snaps" / "2026-12-24"
    d.mkdir(parents=True, exist_ok=True)
    with gzip.open(d / name, "wt", encoding="utf-8") as f:
        json.dump({"ts": ts, "ok": True, "markets": markets}, f)


def m(t, close):
    return {"id": "K:" + t, "close": close, "event": "K:" + t.rsplit("-", 1)[0], "series": t.split("-")[0]}


def raw(t, result="yes", status="finalized", close=None, updated=None, value="3.031", **kw):
    r = {"ticker": t, "event_ticker": t.rsplit("-", 1)[0], "status": status, "result": result,
         "expiration_value": value}
    if close is not None:
        r["close_time"] = iso(close)
    if updated is not None:
        r["updated_time"] = iso(updated)
    r.update(kw)
    return r


class Api:
    """A fake public API: answers GET /markets?tickers= from a dict, records every call."""

    def __init__(self, book, fail=0):
        self.book, self.calls, self.fail = book, [], fail

    def __call__(self, url, *a, **k):
        assert "/portfolio" not in url and "/orders" not in url
        q = parse_qs(urlparse(url).query)
        tickers = q["tickers"][0].split(",")
        self.calls.append(tickers)
        if self.fail:
            self.fail -= 1
            raise HttpError(url, 503, "down")
        return {"markets": [self.book[t] for t in tickers if t in self.book]}


def test_bootstrap_queues_closed_recorded_markets_without_a_result(tmp_path):
    frame(tmp_path, NOW - 30 * H, [m("KXNATGASD-26DEC23-T3.0", NOW - 20 * H), m("KXNATGASD-26DEC23-T3.1", NOW - 20 * H),
                                   m("KXGOLDD-26DEC30-T3600", NOW + 50 * H)], "0100.json.gz")
    settled = {"K:KXNATGASD-26DEC23-T3.1": [1.0, NOW - 19 * H]}
    frame(tmp_path, NOW - 28 * H, [m("KXNATGASD-26DEC23-T3.0", NOW - 20 * H)], "0300.json.gz")
    ids = O.bootstrap(tmp_path, settled, NOW)
    assert ids == {"K:KXNATGASD-26DEC23-T3.0": [NOW - 20 * H, 0.0, 0, NOW - 28 * H],      # not the settled one
                   "K:KXGOLDD-26DEC30-T3600": [NOW + 50 * H, 0.0, 0, NOW - 30 * H]}       # open: asked only if delisted
    c = O.conf({})
    assert O.due(ids, settled, NOW, c) == ["K:KXNATGASD-26DEC23-T3.0", "K:KXGOLDD-26DEC30-T3600"]
    O.track(ids, [m("KXGOLDD-26DEC30-T3600", NOW + 50 * H)], settled, NOW)                # still listed: not asked
    assert O.due(ids, settled, NOW, c) == ["K:KXNATGASD-26DEC23-T3.0"]


def test_step_backfills_results_settle_time_and_print(tmp_path):
    close = NOW - 20 * H
    frame(tmp_path, NOW - 30 * H, [m("KXNATGASD-26DEC23-T3.0", close), m("KXNATGASD-26DEC23-T3.1", close)], "0100.json.gz")
    api = Api({"KXNATGASD-26DEC23-T3.0": raw("KXNATGASD-26DEC23-T3.0", "yes", close=close, updated=close + 4260),
               "KXNATGASD-26DEC23-T3.1": raw("KXNATGASD-26DEC23-T3.1", "no", close=close, updated=close + 4260)})
    settled = {}
    st = O.step(CFG, tmp_path, {"markets": [], "ms": 100}, settled, NOW, api)
    assert st["bootstrap"] == 2 and st["asked"] == 2 and st["resolved"] == 2 and st["pending"] == 0
    assert settled == {"K:KXNATGASD-26DEC23-T3.0": [1.0, close + 4260], "K:KXNATGASD-26DEC23-T3.1": [0.0, close + 4260]}
    vals = read_json(tmp_path / "meta" / "settle_values.json")
    assert vals == {"K:KXNATGASD-26DEC23": {"v": 3.031, "ts": close + 4260, "close": close, "n": 2, "series": "KXNATGASD"}}
    assert st["values"] == 1 and len(api.calls) == 1
    # the queue file now exists: a second step neither re-reads the frames nor asks again
    st2 = O.step(CFG, tmp_path, {"markets": []}, settled, NOW + 120, api)
    assert "bootstrap" not in st2 and st2["asked"] == 0 and len(api.calls) == 1


def test_settle_time_never_before_close_never_after_now():
    close = NOW - 2 * H
    assert O.settle_time({"updated_time": iso(close - 600)}, close, NOW) == close            # stale metadata stamp
    assert O.settle_time({"updated_time": iso(NOW + 600)}, close, NOW) == NOW                # clock skew
    assert O.settle_time({"settlement_ts": iso(close + 60), "updated_time": iso(close + 900)}, close, NOW) == close + 60
    assert O.settle_time({}, close, NOW) == NOW                                              # unknown: when we learned it
    assert O.settle_time({"updated_time": iso(close + 5), "close_time": iso(close + 300)}, close, NOW) == close + 300


def test_held_market_entry_is_never_replaced(tmp_path):
    close = NOW - 3 * H
    api = Api({"A-1-T1": raw("A-1-T1", "yes", updated=close + 60)})
    (tmp_path / "meta").mkdir(parents=True)
    (tmp_path / "meta" / "outcomes_pending.json").write_text(json.dumps({"ids": {"K:A-1-T1": [close, 0, 0]}, "last": 0}))
    settled = {"K:A-1-T1": [1.0, NOW - 100]}                 # the broker settled the position from this entry
    st = O.step(CFG, tmp_path, {"markets": []}, settled, NOW, api)
    assert settled == {"K:A-1-T1": [1.0, NOW - 100]} and st["asked"] == 0 and st["pending"] == 0 and api.calls == []


def test_open_and_unresolved_markets_wait_and_back_off(tmp_path):
    close = NOW - 600
    api = Api({"A-1-T1": raw("A-1-T1", "", status="closed"), "A-2-T1": raw("A-2-T1", "", status="active")})
    snap = {"markets": [m("A-1-T1", close), m("A-2-T1", NOW + 5 * H), m("A-3-T1", NOW - 30)]}
    settled = {}
    st = O.step(CFG, tmp_path, snap, settled, NOW, api)
    assert st["added"] == 3 and api.calls == [["A-1-T1"]]      # not the open one, not the one inside the grace
    assert st["resolved"] == 0 and settled == {} and st["pending"] == 3
    O.step(CFG, tmp_path, snap, settled, NOW + 120, api)
    assert all("A-1-T1" not in c for c in api.calls[1:])       # asked 2 minutes ago: wait at least 5
    assert api.calls[1] == ["A-3-T1"]                          # its grace has passed
    n = len(api.calls)
    api.book["A-1-T1"] = raw("A-1-T1", "no", updated=NOW + 200)
    st = O.step(CFG, tmp_path, snap, settled, NOW + 360, api)
    assert settled["K:A-1-T1"] == [0.0, NOW + 200] and st["resolved"] == 1
    assert any("A-1-T1" in c for c in api.calls[n:]) and "K:A-1-T1" not in read_json(tmp_path / "meta" / "outcomes_pending.json")["ids"]


def test_wait_grows_with_age():
    c = O.conf({})
    assert O.wait_s(600, c) == 300 and O.wait_s(6 * H, c) == H and O.wait_s(10 * 86400, c) == 6 * H


def test_failed_call_is_not_a_try(tmp_path):
    close = NOW - 2 * H
    api = Api({"A-1-T1": raw("A-1-T1", "yes", updated=close + 60)}, fail=1)
    snap = {"markets": [m("A-1-T1", close)]}
    settled = {}
    st = O.step(CFG, tmp_path, snap, settled, NOW, api)
    assert st["errors"] == 1 and st["asked"] == 0 and settled == {}
    assert read_json(tmp_path / "meta" / "outcomes_pending.json")["ids"]["K:A-1-T1"] == [close, 0.0, 0, NOW]
    st = O.step(CFG, tmp_path, snap, settled, NOW + 120, api)                    # due again at once
    assert st["resolved"] == 1 and settled["K:A-1-T1"][0] == 1.0


def test_cap_per_tick_batches_of_100_and_oldest_first(tmp_path):
    close = NOW - 50 * H
    ms = [m(f"A-1-T{i:04d}", close + i) for i in range(450)]
    api = Api({x["id"][2:]: raw(x["id"][2:], "yes", updated=close + 4000) for x in ms})
    settled = {}
    st = O.step(CFG, tmp_path, {"markets": ms}, settled, NOW, api)
    assert st["asked"] == 300 and [len(c) for c in api.calls] == [100, 100, 100] and st["pending"] == 150
    assert api.calls[0][0] == "A-1-T0000"
    st = O.step(CFG, tmp_path, {"markets": []}, settled, NOW + 120, api)
    assert st["asked"] == 150 and len(settled) == 450 and st["pending"] == 0


def test_deadline_skip_and_starvation_guard(tmp_path):
    close = NOW - 2 * H
    api = Api({"A-1-T1": raw("A-1-T1", "yes", updated=close + 60)})
    (tmp_path / "meta").mkdir(parents=True)
    (tmp_path / "meta" / "outcomes_pending.json").write_text(json.dumps({"ids": {"K:A-1-T1": [close, 0, 0]}, "last": NOW - 600}))
    settled = {}
    st = O.step(CFG, tmp_path, {"markets": [], "ms": 99000}, settled, NOW, api)
    assert st.get("skipped") == "deadline" and st["asked"] == 0 and api.calls == []
    st = O.step(CFG, tmp_path, {"markets": [], "ms": 99000}, settled, NOW + 1300, api)      # 31 min since the last run
    assert st["resolved"] == 1


def test_give_up_and_non_numeric_print(tmp_path):
    api = Api({"A-1-T1": raw("A-1-T1", "yes", value="", updated=NOW - 60)})
    (tmp_path / "meta").mkdir(parents=True)
    (tmp_path / "meta" / "outcomes_pending.json").write_text(json.dumps(
        {"ids": {"K:OLD-1-T1": [NOW - 15 * 86400, NOW - 86400, 40], "K:A-1-T1": [NOW - H, 0, 0]}, "last": 0}))
    settled = {}
    st = O.step(CFG, tmp_path, {"markets": []}, settled, NOW, api)
    assert api.calls == [["A-1-T1"]] and st["pending"] == 0             # the 15-day-old id was dropped unasked
    assert settled == {"K:A-1-T1": [1.0, NOW - 60]}
    assert read_json(tmp_path / "meta" / "settle_values.json") == {}    # no print, the result still stands


def test_scalar_payout_and_conflicting_prints(tmp_path):
    close = NOW - 2 * H
    api = Api({"A-1-T1": raw("A-1-T1", "yes", value="5.47", updated=close + 60),
               "A-1-T2": raw("A-1-T2", "no", value="5.48", updated=close + 60),
               "A-1-T3": raw("A-1-T3", "", status="finalized", value="5.47", updated=close + 60,
                             settlement_value_dollars="0.5000")})
    settled = {}
    O.step(CFG, tmp_path, {"markets": [m("A-1-T1", close), m("A-1-T2", close), m("A-1-T3", close)]}, settled, NOW, api)
    assert settled["K:A-1-T3"][0] == 0.5
    v = read_json(tmp_path / "meta" / "settle_values.json")["K:A-1"]
    assert v["v"] == 5.47 and v["n"] == 3 and v["conflict"] == 1


def test_market_that_left_the_open_universe_before_its_close_is_asked(tmp_path):
    """Touch and barrier markets resolve early: the close in the frame is weeks ahead, the market just disappears."""
    close = NOW + 30 * 86400
    api = Api({"KXGOLDHIT-1-A": raw("KXGOLDHIT-1-A", "yes", updated=NOW + 900, value="3850.2"),
               "KXGOLDHIT-1-B": raw("KXGOLDHIT-1-B", "", status="active")})
    both = [m("KXGOLDHIT-1-A", close), m("KXGOLDHIT-1-B", close)]
    settled = {}
    O.step(CFG, tmp_path, {"markets": both}, settled, NOW, api)
    O.step(CFG, tmp_path, {"markets": both[1:]}, settled, NOW + 1200, api)       # A gone for 20 minutes: not yet
    assert api.calls == []
    st = O.step(CFG, tmp_path, {"markets": both[1:]}, settled, NOW + 2000, api)  # gone for 33 minutes, B still listed
    assert api.calls == [["KXGOLDHIT-1-A"]] and st["resolved"] == 1
    assert settled == {"K:KXGOLDHIT-1-A": [1.0, NOW + 900]}                      # the venue's time, before the nominal close
    # an unquoted market that merely dropped out of the scan is asked, found open, and backs off from when it left
    O.step(CFG, tmp_path, {"markets": []}, settled, NOW + 2000 + 1900, api)
    assert api.calls[-1] == ["KXGOLDHIT-1-B"] and "K:KXGOLDHIT-1-B" not in settled
    n = len(api.calls)
    O.step(CFG, tmp_path, {"markets": []}, settled, NOW + 2000 + 1900 + 200, api)
    assert len(api.calls) == n
    O.step(CFG, tmp_path, {"markets": both[1:]}, settled, NOW + 2000 + 1900 + 400, api)      # it is back: seen again
    assert read_json(tmp_path / "meta" / "outcomes_pending.json")["ids"]["K:KXGOLDHIT-1-B"][3] == NOW + 2000 + 1900 + 400


def test_gone_market_is_dropped_after_give_up_days(tmp_path):
    (tmp_path / "meta").mkdir(parents=True)
    (tmp_path / "meta" / "outcomes_pending.json").write_text(json.dumps(
        {"ids": {"K:GONE-1-T1": [NOW + 90 * 86400, NOW - 3600, 50, NOW - 15 * 86400],
                 "K:OPEN-1-T1": [NOW + 90 * 86400, 0, 0, NOW - 60]}, "last": 0}))
    api = Api({})
    st = O.step(CFG, tmp_path, {"markets": []}, {}, NOW, api)
    assert st["pending"] == 1 and api.calls == []
    assert list(read_json(tmp_path / "meta" / "outcomes_pending.json")["ids"]) == ["K:OPEN-1-T1"]


def test_disabled_is_a_no_op(tmp_path):
    api = Api({})
    st = O.step({"universe": CFG["universe"], "outcomes": {"enabled": False}}, tmp_path, {"markets": [m("A-1-T1", NOW - H)]}, {}, NOW, api)
    assert st == {"off": 1} and api.calls == [] and not (tmp_path / "meta").exists()


def _live_tick(tmp_path, monkeypatch, api, now, markets):
    """A real run_tick on the live path (snapshot=None) with the venue fetch replaced by a canned snapshot."""
    import kc_helpers as K
    from engine import fetch
    from engine.runner import run_tick
    monkeypatch.setattr(fetch, "live_snapshot",
                        lambda *a, **k: dict(K.snap(now, markets), stats={"n": len(markets)}, ms=1000))
    root = tmp_path / "root" if (tmp_path / "root").exists() else K.make_root(tmp_path, [])
    return root, run_tick(root, tmp_path / "data", now=now, http=api, build_site=False, record=False)


def test_live_tick_records_outcomes_of_markets_nobody_held(tmp_path, monkeypatch):
    import kc_helpers as K
    t = "KXSIMPOL-26DEC01-A"
    api = Api({t: raw(t, "yes", updated=K.NOW + 300, value="71.25")})
    ms = [K.mkt(t, close=K.NOW + 60)]
    _, s1 = _live_tick(tmp_path, monkeypatch, api, K.NOW, ms)                      # open: queued, not asked
    assert s1["ok"] and api.calls == []
    _, s2 = _live_tick(tmp_path, monkeypatch, api, K.NOW + 600, [])                # closed 9 minutes ago
    data = tmp_path / "data"
    assert s2["ok"] and read_json(data / "meta" / "settled.json") == {"K:" + t: [1.0, K.NOW + 300]}
    assert read_json(data / "meta" / "settle_values.json")["K:KXSIMPOL-26DEC01"]["v"] == 71.25
    assert read_json(data / "health.json")["stats"]["outcomes"]["resolved"] == 1


def test_live_tick_survives_a_broken_step(tmp_path, monkeypatch):
    import kc_helpers as K
    from engine import outcomes

    def boom(*a, **k):
        raise RuntimeError("disk full")
    monkeypatch.setattr(outcomes, "step", boom)
    _, s = _live_tick(tmp_path, monkeypatch, Api({}), K.NOW, [K.mkt("KXSIMPOL-26DEC01-A")])
    assert s["ok"] and not s["errors"]
    assert read_json(tmp_path / "data" / "health.json")["stats"]["outcomes"] == {"err": "RuntimeError: disk full"}


def test_replay_ticks_never_call_the_api(tmp_path):
    import kc_helpers as K
    from engine.runner import run_tick
    root = K.make_root(tmp_path, [])
    run_tick(root, tmp_path / "data", now=K.NOW, snapshot=K.snap(K.NOW, [K.mkt("KXSIMPOL-26DEC01-A")]), build_site=False)
    assert not (tmp_path / "data" / "meta" / "outcomes_pending.json").exists()
