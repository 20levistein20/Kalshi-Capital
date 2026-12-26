"""perps.candles_only (ops/requests/P3-ttf-perp-record.md): a record-only perp gets hourly candles and NOTHING else.
A ticker added to the config is fetched at the next slow tick instead of tomorrow; the replay never offers it."""
import json

from engine import perptape
from engine.perptape import backfill, candle_tickers
from kc_helpers import cfg

T0 = 1798156800
TTF = "KXTTFFUTURE"


def _cfg(only=True):
    c = cfg()
    c["perps"] = dict(c["perps"], tickers={"KXHHGASFUTURE": {"grp": "NATGAS", "und": "NG", "idio": 0.05}},
                      candles_every_s=86400, candle_days=30)
    c["perps"].pop("candles_only", None)         # the real config carries KXTTFFUTURE: start from none
    c["perps"]["candle_archive"] = {"enabled": False}   # these tests are about the cache (the archive: test_perp_candle_archive.py)
    if only:
        c["perps"]["candles_only"] = {TTF: {"grp": "NATGAS", "und": "TTF", "idio": 0.05}}
    return c


class Http:
    """Answers every candlestick GET with one candle; remembers the tickers asked."""
    def __init__(self, fail=()):
        self.asked, self.fail = [], set(fail)

    def __call__(self, url, *a, **k):
        t = url.split("/margin/markets/")[1].split("/")[0]
        self.asked.append(t)
        if t in self.fail:
            raise RuntimeError("boom")
        return {"candlesticks": [{"end_period_ts": T0 + 3600, "price": {"open": "1", "high": "1", "low": "1", "close": "1"},
                                  "volume": "3"}]}


def _read(d):
    return json.loads((d / "cache" / "perp_candles.json").read_text())


def test_candle_tickers_is_tickers_plus_candles_only_without_duplicates():
    c = _cfg()["perps"]
    assert candle_tickers(c) == ["KXHHGASFUTURE", TTF]
    c["candles_only"]["KXHHGASFUTURE"] = {}
    c["candles_only"]["_doc"] = "x"
    assert candle_tickers(c) == ["KXHHGASFUTURE", TTF]
    assert candle_tickers({}) == []


def test_daily_refresh_files_the_record_only_ticker(tmp_path):
    h = Http()
    out = backfill(tmp_path, _cfg(), T0, h)
    assert sorted(h.asked) == sorted(["KXHHGASFUTURE", TTF])
    assert set(out["candles"]) == {"KXHHGASFUTURE", TTF}
    assert _read(tmp_path)["ts"] == T0


def test_a_ticker_added_later_is_fetched_at_the_next_call_and_the_stamp_is_kept(tmp_path):
    backfill(tmp_path, _cfg(only=False), T0, Http())
    h = Http()
    out = backfill(tmp_path, _cfg(), T0 + 1800, h)
    assert h.asked == [TTF]                                  # only the new one, nothing re-fetched
    assert set(out["candles"]) == {"KXHHGASFUTURE", TTF}
    assert _read(tmp_path)["ts"] == T0                       # the daily clock did not move
    h2 = Http()
    backfill(tmp_path, _cfg(), T0 + 3600, h2)
    assert h2.asked == []                                    # and it is not asked again within the day


def test_an_early_failure_is_recorded_and_waits_for_the_daily_refresh(tmp_path):
    backfill(tmp_path, _cfg(only=False), T0, Http())
    h = Http(fail={TTF})
    out = backfill(tmp_path, _cfg(), T0 + 1800, h)
    assert h.asked == [TTF] and TTF in out["err"] and TTF not in out["candles"]
    h2 = Http()
    backfill(tmp_path, _cfg(), T0 + 3600, h2)
    assert h2.asked == []                                    # no hammering every slow tick
    h3 = Http()
    backfill(tmp_path, _cfg(), T0 + 86400 + 1, h3)
    assert TTF in h3.asked                                   # the daily refresh retries it


def test_no_cache_yet_and_inside_the_day_changes_nothing(tmp_path):
    h = Http()
    assert backfill(tmp_path, _cfg(), T0, Http())["ts"] == T0
    assert backfill(tmp_path, _cfg(), T0 + 10, h)["ts"] == T0 and h.asked == []


def test_nothing_else_sees_the_record_only_ticker():
    """The live quote fetch, the books, the tape and the stress sizing all read perps.tickers, which candles_only is not."""
    from engine.adapters import perps as ap
    seen = []

    def http(url, *a, **k):
        seen.append(url)
        return {"markets": [{"ticker": TTF, "price": "0.7"}, {"ticker": "KXHHGASFUTURE", "price": "3.1"}]}
    out, _st = ap.fetch_markets(_cfg(), http)
    assert TTF not in " ".join(out) and "P:" + TTF not in out


def _bt():
    import importlib.util
    import pathlib
    spec = importlib.util.spec_from_file_location("bt", pathlib.Path(__file__).resolve().parent.parent / "scripts" / "backtest.py")
    bt = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(bt)
    return bt


def test_replay_offers_no_step_for_the_record_only_ticker_but_seeds_its_candles(tmp_path):
    rows = lambda px: [[T0 + 3600 * i, px, px, px, px, 1.0] for i in range(1, 80)]
    (tmp_path / "cache").mkdir()
    (tmp_path / "meta").mkdir()
    (tmp_path / "cache" / "perp_candles.json").write_text(json.dumps(
        {"ts": T0, "candles": {"KXHHGASFUTURE": rows(3.1), TTF: rows(0.7)}}))
    (tmp_path / "meta" / "perp_bars.json").write_text("{}")
    res = _bt().candle_replay(tmp_path, 30, _cfg(), warmup_days=1.0)
    snaps, info = res[0], res[1]
    assert snaps, "the replay must have steps"
    assert {k for s in snaps for k in (s.get("perps") or {})} == {"P:KXHHGASFUTURE"}
    seed = info["seed"] if "seed" in info else res[2]
    cand = seed["candles"]["candles"]
    assert TTF in cand and cand[TTF], "record-only candles stay readable as history"
    assert all(r[0] <= seed["candles"]["seeded_for"] for r in cand[TTF])          # no look-ahead


def test_one_failed_ticker_keeps_its_yesterday_copy_on_the_daily_refresh(tmp_path):
    backfill(tmp_path, _cfg(), T0, Http())
    out = backfill(tmp_path, _cfg(), T0 + 86401, Http(fail={TTF}))
    assert TTF in out["err"] and out["candles"][TTF], "the stale copy beats an empty history"
    assert out["candles"]["KXHHGASFUTURE"]


def test_the_early_write_keeps_the_existing_rows(tmp_path):
    first = backfill(tmp_path, _cfg(only=False), T0, Http())
    out = backfill(tmp_path, _cfg(), T0 + 60, Http())
    assert out["candles"]["KXHHGASFUTURE"] == first["candles"]["KXHHGASFUTURE"]


def test_und_uses_the_record_only_contract_size():
    from engine.sdk import Context
    h = perptape.PerpHistory({}, {}, {"candles": {TTF: [[T0 + 3600, 0.6, 0.7, 0.5, 0.6958, 1.0]]}}, now=T0 + 7200, cs={TTF: 0.01})
    ctx = Context(now=T0 + 7200, tick=1, bot="B", pod="P3", cfg=cfg(), acct={"mem": {}}, equity=10000.0,
                  view={"markets": [], "by_id": {}, "perps": {}, "perp_hist": h}, history=None)
    assert ctx.perp_hist(TTF, "mid", "hourly") == [(T0 + 3600, 0.6958)]
    assert abs(ctx.perp_hist(TTF, "mid", "hourly", und=True)[0][1] - 69.58) < 1e-9      # EUR/MWh, not 100x off
    h0 = perptape.PerpHistory({}, {}, {"candles": {TTF: [[T0 + 3600, 0.6, 0.7, 0.5, 0.6958, 1.0]]}}, now=T0 + 7200)
    assert h0.cs == {}


def test_runner_passes_the_record_only_contract_size():
    import inspect
    from engine import runner
    src = inspect.getsource(runner)
    assert 'candles_only' in src and "cs={k: v[\"cs\"]" in src


def test_the_shipped_config_records_ttf_candles_only():
    c = cfg()["perps"]
    assert c["candles_only"][TTF]["cs"] == 0.01
    assert TTF in c["candles_only"] and TTF not in c["tickers"]
    assert c["candles_only"][TTF]["grp"] in c["group_shock"]
