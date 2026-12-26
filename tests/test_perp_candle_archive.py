"""The perp candle archive (engine/perptape.py, 2026-12-26): cache/perp_candles.json is replaced daily with the last
30 days, so it never grew and a day of perp history was lost every day. Every candle fetched is now also filed for
good under meta/panel/perp_candles/, and a few GETs per slow tick walk each ticker backwards."""
import json
from urllib.parse import parse_qs, urlparse

from engine import panel, perptape
from engine.perptape import archive_candles, archived_candles, backfill, deep_backfill
from kc_helpers import cfg

H, DAY = 3600, 86400
T0 = 1798156800                    # a whole hour
HH, TTF = "KXHHGASFUTURE", "KXTTFFUTURE"


def _cfg(days=130, calls=2, chunk=30, enabled=True):
    c = cfg()
    c["perps"] = dict(c["perps"], tickers={HH: {"grp": "NATGAS", "und": "NG", "idio": 0.05}},
                      candles_only={TTF: {"grp": "NATGAS", "und": "TTF", "idio": 0.05}}, candles_every_s=86400, candle_days=30,
                      candle_archive={"enabled": enabled, "days": days, "chunk_days": chunk, "calls": calls})
    return c


class Venue:
    """A venue that holds one hourly candle per hour from `first[ticker]` on and answers a window with what it has."""
    def __init__(self, first, fail=(), px=1.0):
        self.first, self.fail, self.px, self.asked = first, set(fail), px, []

    def __call__(self, url, *a, **k):
        t = url.split("/margin/markets/")[1].split("/")[0]
        q = parse_qs(urlparse(url).query)
        s, e = int(q["start_ts"][0]), int(q["end_ts"][0])
        self.asked.append((t, s, e))
        if t in self.fail:
            raise RuntimeError("boom")
        lo = max(self.first[t], -(-s // H) * H)
        return {"candlesticks": [{"end_period_ts": ts, "price": {"open": self.px, "high": self.px, "low": self.px, "close": self.px},
                                  "volume": "3"} for ts in range(lo, e + 1, H)]}


def _state(d):
    return json.loads((d / "meta" / "panel" / "perp_candles" / "_state.json").read_text())


def _cache(d):
    return json.loads((d / "cache" / "perp_candles.json").read_text())


def test_archive_is_a_union_by_ts_and_a_fetched_row_wins(tmp_path):
    assert archive_candles(tmp_path, {HH: [[T0, 1, 1, 1, 1.0, 5], [T0 + H, 1, 1, 1, 1.1, 5], [None, 1, 1, 1, 1, 1], [T0 + 2 * H, 1, 1, 1, None, 0]],
                                      "_doc": "x", TTF: "nonsense"}) == {HH: 2}
    assert [r[0] for r in archived_candles(tmp_path, HH)] == [T0, T0 + H]
    p = tmp_path / "meta" / "panel" / "perp_candles" / f"{HH}.json"
    mt = p.stat().st_mtime_ns
    assert archive_candles(tmp_path, {HH: [[T0, 1, 1, 1, 1.0, 5]]}) == {} and p.stat().st_mtime_ns == mt     # unchanged: not rewritten
    assert archive_candles(tmp_path, {HH: [[T0 + H, 1, 1, 1, 1.2, 9], [T0 - H, 1, 1, 1, 0.9, 1]]}) == {HH: 2}
    rows = archived_candles(tmp_path, HH)
    assert [r[0] for r in rows] == [T0 - H, T0, T0 + H] and rows[-1][4] == 1.2 and rows[-1][5] == 9
    p.write_text("not json")
    assert archived_candles(tmp_path, HH) == []                                                       # unreadable: empty, not raised


def test_the_daily_refresh_files_what_it_fetched_and_the_cache_is_what_it_was(tmp_path):
    v = Venue({HH: T0 - 200 * DAY, TTF: T0 - 3 * DAY})
    on = backfill(tmp_path / "on", _cfg(), T0, v)
    off = backfill(tmp_path / "off", _cfg(enabled=False), T0, Venue(v.first))
    assert on == off and _cache(tmp_path / "on") == _cache(tmp_path / "off")
    assert not (tmp_path / "off" / "meta").exists()
    assert archived_candles(tmp_path / "on", HH) == [r[:6] for r in on["candles"][HH]]
    assert len(archived_candles(tmp_path / "on", TTF)) == 3 * 24 + 1                                   # a record-only ticker too
    assert len(v.asked) == 2                                                                          # the refresh itself; no deep GET with it


def test_the_cache_rolls_and_the_archive_does_not(tmp_path):
    v = Venue({HH: T0 - 200 * DAY, TTF: T0 - 3 * DAY})
    c = _cfg(calls=0)
    backfill(tmp_path, c, T0, v)
    first = _cache(tmp_path)["candles"][HH][0][0]
    out = backfill(tmp_path, c, T0 + 2 * DAY + 1, v)                           # two days later: the window moved
    assert out["candles"][HH][0][0] >= first + 2 * DAY - H                     # the cache lost its two oldest days
    rows = panel.perp_candles(tmp_path)[HH]
    assert rows[0][0] == first and rows[-1][0] == out["candles"][HH][-1][0]    # the archive kept them
    ts = [r[0] for r in rows]
    assert ts == sorted(set(ts)) and len(ts) == 32 * 24 + 1                    # one row an hour, none twice
    cov = panel.perp_candle_coverage(tmp_path)[HH]
    assert cov["n"] == len(ts) and cov["first"] == first and cov["archived"] == len(ts)


def test_the_first_slow_tick_after_deploy_files_the_cache_without_a_refresh(tmp_path):
    (tmp_path / "cache").mkdir()
    rows = [[T0 - i * H, 1, 1, 1, 1.0, 2] for i in range(48, 0, -1)]
    (tmp_path / "cache" / "perp_candles.json").write_text(json.dumps({"ts": T0, "candles": {HH: rows, TTF: rows[-2:]}, "err": {}}))
    v = Venue({HH: T0 - 10 * DAY, TTF: T0})
    out = backfill(tmp_path, _cfg(calls=0), T0 + 1800, v)                      # inside the day: the cache is not refreshed
    assert out["ts"] == T0 and out["candles"][HH] == rows
    assert archived_candles(tmp_path, HH) == rows
    assert v.asked == []                                                       # calls 0: no GET of any kind
    assert _state(tmp_path)["last"]["filed"] == 50


def test_the_walk_back_takes_a_few_gets_a_tick_and_stops_at_the_floor(tmp_path):
    v = Venue({HH: T0 - 400 * DAY, TTF: T0 - 3 * DAY})
    c = _cfg(days=100, calls=2)
    backfill(tmp_path, c, T0, v)                                               # daily refresh: 30 days of HH, 3 of TTF
    del v.asked[:]
    backfill(tmp_path, c, T0 + 1800, v)                                        # slow tick 1: two deep GETs
    assert [a[0] for a in v.asked] == [HH, TTF]
    lo0 = T0 - 30 * DAY
    assert v.asked[0][1:] == (lo0 - 30 * DAY, lo0 - 1)                          # the 30 days before the oldest filed candle
    st = _state(tmp_path)
    assert st["deep"][TTF] == {"done": True, "tries": 0, "lo": st["deep"][TTF]["lo"], "why": "empty"}   # listed 3 days ago: nothing older
    assert st["deep"][HH]["done"] is False and st["deep"][HH]["lo"] == lo0 - 30 * DAY
    for i in range(2, 6):
        backfill(tmp_path, c, T0 + 1800 * i, v)
    st = _state(tmp_path)
    assert st["deep"][HH]["done"] and st["deep"][HH]["why"] == "reached"
    rows = panel.perp_candles(tmp_path)[HH]
    floor = T0 + 1800 * 3 - 100 * DAY
    assert floor <= rows[0][0] <= floor + 2 * H and len({r[0] for r in rows}) == len(rows)
    assert all(b[0] - a[0] == H for a, b in zip(rows, rows[1:]))               # no hole between the chunks
    n = len(v.asked)
    backfill(tmp_path, c, T0 + 1800 * 9, v)
    assert len(v.asked) == n                                                   # all done: no GET at all
    assert _cache(tmp_path)["candles"][HH][0][0] == lo0                        # the cache was never touched by the walk


def test_a_venue_that_refuses_old_windows_costs_five_gets_a_ticker_and_never_a_tick(tmp_path):
    good = Venue({HH: T0 - 400 * DAY, TTF: T0 - 400 * DAY})
    c = _cfg(calls=5)
    backfill(tmp_path, c, T0, good)
    bad = Venue(good.first, fail={HH, TTF})
    cache = _cache(tmp_path)
    for i in range(1, 9):
        assert backfill(tmp_path, c, T0 + 1800 * i, bad) == cache               # the return value and the cache never change
    st = _state(tmp_path)["deep"]
    assert all(st[t]["done"] and st[t]["why"] == "error" and st[t]["tries"] == 5 and "boom" in st[t]["err"] for t in (HH, TTF))
    assert len(bad.asked) == 10


def test_deep_backfill_ignores_rows_outside_the_window_it_asked_for(tmp_path):
    archive_candles(tmp_path, {HH: [[T0, 1, 1, 1, 1.0, 1]]})

    def http(url, *a, **k):                                                    # a venue that ignores the window
        return {"candlesticks": [{"end_period_ts": ts, "price": {"close": "2", "open": "2", "high": "2", "low": "2"}}
                                 for ts in (T0 - 500 * DAY, T0 - H, T0, T0 + H)]}
    state = {}
    st = deep_backfill(tmp_path, _cfg(), T0 + 60, http, state)
    assert [r[0] for r in archived_candles(tmp_path, HH)] == [T0 - H, T0] and archived_candles(tmp_path, HH)[1][4] == 1.0
    assert st["added"] == 1 and st["calls"] == 1 and state["deep"][HH]["lo"] == T0 - H


def test_disabled_writes_nothing_and_asks_nothing(tmp_path):
    v = Venue({HH: T0 - 400 * DAY, TTF: T0 - 400 * DAY})
    c = _cfg(enabled=False)
    backfill(tmp_path, c, T0, v)
    n = len(v.asked)
    backfill(tmp_path, c, T0 + 1800, v)
    assert len(v.asked) == n and not (tmp_path / "meta").exists() and panel.perp_candles(tmp_path)[HH]


def test_the_shipped_config_archives_past_the_ladder_history():
    c = cfg()
    ac = perptape.candle_archive_conf(c)
    assert ac["enabled"] and ac["days"] >= c["history"]["days"] and 1 <= ac["calls"] <= 4 and ac["chunk_days"] <= c["perps"]["candle_days"]
