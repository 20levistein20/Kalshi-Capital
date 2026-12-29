"""The perps are fetched before the event-contract quotes (engine/fetch.py::live_snapshot).

A bot prices a ladder rung or a 15-minute market FROM a perp `ref` and is filled AT the event quote. If the perps are
fetched after the quotes (as they were until 2026-12-29), the index is newer than the quote and the paper broker pays
the bot for a pairing no live order could make. These tests pin the order and the clocks the tick records."""
import json

from engine import fetch as F

NOW = 1_800_000_000.0


def _conf():
    return {"tick": {"fast_seconds": 120, "slow_minutes": 30},
            "universe": {"series_only": True, "rate_per_s": 8, "series_by_pod": {"P3": ["KXNATGASD"]}},
            "perps": {"tickers": {"KXGOLDPERP": {"grp": "PRECIOUS"}}, "books_always": True},
            "recorder": {}, "fees": {}}


def _stub(monkeypatch, calls, perps_raise=False, clock=None):
    tick = clock or (lambda: None)

    def mark(name, ret):
        def fn(*a, **k):
            calls.append(name)
            tick()
            return ret
        return fn

    def perp_markets(cfg, http):
        calls.append("perp_markets")
        tick()
        if perps_raise:
            raise RuntimeError("perps venue down")
        return {"P:KXGOLDPERP": {"id": "P:KXGOLDPERP", "ticker": "KXGOLDPERP", "ref": 3.6, "bid": 3.59, "ask": 3.61,
                                 "open": 1}}, {"pages": 1}

    m = {"id": "K:KXNATGASD-E1-T1", "series": "KXNATGASD", "event": "KXNATGASD-E1", "yb": 0.4, "ya": 0.42,
         "close": NOW + 3600, "status": "active"}
    monkeypatch.setattr(F.perps_mod, "fetch_markets", perp_markets)
    monkeypatch.setattr(F.perps_mod, "fetch_books", mark("perp_books", ({"P:KXGOLDPERP": {"b": [[3.59, 5]], "a": [[3.61, 5]]}}, 0)))
    monkeypatch.setattr(F.kalshi, "fetch_series_meta", mark("series_meta", {}))
    monkeypatch.setattr(F.kalshi, "fetch_event_flags", mark("event_flags", {}))
    monkeypatch.setattr(F.kalshi, "fetch", mark("scan", {"ok": True, "markets": [m], "resolved": {}, "rules": {},
                                                         "stats": {}, "err": None}))
    monkeypatch.setattr(F.kalshi, "fetch_light", mark("scan", {"ok": True, "markets": [m], "resolved": {}, "rules": {},
                                                               "stats": {}, "err": None}))
    monkeypatch.setattr(F.kalshi, "fetch_orderbooks", mark("depth", ({}, 0)))
    monkeypatch.setattr(F.kalshi, "fetch_trades", lambda cfg, since, http, tickers=None: (calls.append("prints") or [], {"pages": 1}))
    monkeypatch.setattr(F.ext_mod, "fetch", mark("ext", {}))


def test_the_perps_are_fetched_before_any_event_quote(monkeypatch, tmp_path):
    calls = []
    _stub(monkeypatch, calls)
    snap = F.live_snapshot(_conf(), NOW, tmp_path, {}, held=["K:KXNATGASD-E1-T1"], is_slow=True, http=lambda *a, **k: {})
    assert snap["ok"] and snap["perps"]["P:KXGOLDPERP"]["ref"] == 3.6 and snap["perps"]["P:KXGOLDPERP"]["lv"]
    assert calls[:2] == ["perp_markets", "perp_books"]                    # nothing at all comes before the perps
    for later in ("series_meta", "event_flags", "scan", "depth", "prints", "ext"):
        assert later in calls and calls.index(later) > calls.index("perp_books"), later


def test_a_fast_tick_keeps_the_same_order(monkeypatch, tmp_path):
    calls = []
    _stub(monkeypatch, calls)
    carry = {"universe": [{"id": "K:KXNATGASD-E1-T1"}], "full_ts": NOW - 60}
    F.live_snapshot(_conf(), NOW, tmp_path, carry, held=["K:KXNATGASD-E1-T1"], is_slow=False, http=lambda *a, **k: {})
    assert calls[:2] == ["perp_markets", "perp_books"] and calls.index("scan") > 1


def test_the_tick_records_when_each_stage_ended_and_the_perps_end_first(monkeypatch, tmp_path):
    t = [1000.0]

    def clock():
        return t[0]

    def tick():
        t[0] += 3.0                                                       # every stubbed call takes three seconds

    calls = []
    _stub(monkeypatch, calls, clock=tick)
    snap = F.live_snapshot(_conf(), NOW, tmp_path, {}, held=["K:KXNATGASD-E1-T1"], is_slow=True, http=lambda *a, **k: {},
                           clock=clock)
    at = snap["stats"]["at"]
    assert list(at) == ["perps", "scan", "depth", "trades", "end"]
    assert at["perps"] == 6.0                                             # two perp calls and nothing before them
    assert at["perps"] < at["scan"] < at["depth"] <= at["trades"] <= at["end"]
    ph = snap["stats"]["phase_ms"]
    assert len(ph) == 5 and sum(ph) == round(at["end"] * 1000)            # the perps are inside phase 0 now
    assert ph[0] >= 6000
    json.dumps(snap["stats"])


def test_a_perps_fetch_that_fails_never_costs_the_tick(monkeypatch, tmp_path):
    calls = []
    _stub(monkeypatch, calls, perps_raise=True)
    snap = F.live_snapshot(_conf(), NOW, tmp_path, {}, held=["K:KXNATGASD-E1-T1"], is_slow=True, http=lambda *a, **k: {})
    assert snap["ok"] and snap["perps"] == {} and "RuntimeError" in snap["stats"]["perps"]["err"]
    assert [m["id"] for m in snap["markets"]] == ["K:KXNATGASD-E1-T1"]
    assert set(snap["stats"]["at"]) == {"perps", "scan", "depth", "trades", "end"}


def test_no_perps_configured_still_reports_the_clocks(monkeypatch, tmp_path):
    calls = []
    _stub(monkeypatch, calls)
    c = _conf()
    c["perps"] = {}
    snap = F.live_snapshot(c, NOW, tmp_path, {}, held=[], is_slow=True, http=lambda *a, **k: {})
    assert "perp_markets" not in calls and snap["perps"] == {} and snap["stats"]["at"]["perps"] >= 0
