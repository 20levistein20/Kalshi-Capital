"""Recorder slot reservation (engine/fetch.py plan_recorder): ladder rungs first, vol24 for the rest."""
import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

from kc_helpers import ROOT, NOW, cfg as load_cfg, mkt    # noqa: E402

from engine import fetch as F    # noqa: E402


def rung(series, i, yb=0.40, ya=0.42, vol24=0.0, **kw):
    m = mkt(f"{series}-26DEC30-T{i}", yb=yb, ya=ya, **kw)
    m["vol24"] = vol24
    return m


def conf(**rc):
    c = {"universe": {"series_by_pod": {"P1": ["KXWTI", "KXBRENTD"], "P3": ["KXNATGASD"], "P5": ["KXWTIMAX"],
                                         "P7": ["KXHORMUZWEEKLY", "KXPAGAS"]},
                      "pod_priority": ["P1", "P3", "P5", "P7"]},
         "recorder": {"max_markets": 10, "reserve_series": "auto", "reserve_pods": ["P1", "P3", "P7"],
                      "reserve_exclude_prefixes": ["KXHORMUZ"], "reserve_max": 6}}
    c["recorder"].update(rc)
    return c


def test_reserved_rungs_selected_at_zero_vol24():
    ms = [rung("KXNATGASD", i, vol24=0.0) for i in range(3)] + [rung("OTHER", i, vol24=1000.0 + i) for i in range(10)]
    ids = F.recorder_targets(ms, conf(max_markets=5))
    assert {f"K:KXNATGASD-26DEC30-T{i}" for i in range(3)} <= set(ids[:3])     # reserved first, vol24 0 or not
    assert len(ids) == 5 and all(i.startswith("K:OTHER") for i in ids[3:])    # the remainder by vol24 descending
    assert ids[3:] == ["K:OTHER-26DEC30-T9", "K:OTHER-26DEC30-T8"]


def test_held_markets_come_first_and_are_never_displaced():
    ms = [rung("KXWTI", i) for i in range(5)] + [rung("OTHER", 0, vol24=1e6), rung("OTHER", 1, vol24=0.0)]
    held = ["K:OTHER-26DEC30-T1", "K:KXWTI-26DEC30-T3", "K:GONE-1"]      # a held id missing from the snapshot is ignored
    ids = F.recorder_targets(ms, conf(max_markets=4, reserve_max=4), held)
    assert ids[:2] == ["K:OTHER-26DEC30-T1", "K:KXWTI-26DEC30-T3"]
    assert len(ids) == 4 and len(set(ids)) == 4
    many = [rung("OTHER", i) for i in range(8)]
    ids = F.recorder_targets(many + [rung("KXWTI", 0)], conf(max_markets=3), [m["id"] for m in many])
    assert ids == [m["id"] for m in many]        # more held than slots: all kept, nothing else, nothing displaced


def test_reserve_cap_is_respected_and_shared_round_robin():
    ms = [rung("KXWTI", i, yb=0.30 + 0.02 * i, ya=0.32 + 0.02 * i) for i in range(10)] + \
         [rung("KXBRENTD", i, yb=0.30 + 0.02 * i, ya=0.32 + 0.02 * i) for i in range(10)]
    ids, info = F.plan_recorder(ms, conf(max_markets=50, reserve_max=6))
    assert info["reserved"] == 6 and info["reserve_cap_dropped"] == 14 and len(ids) == 6 + info["rest"]
    res = ids[:6]
    assert sum(i.startswith("K:KXWTI") for i in res) == 3 and sum(i.startswith("K:KXBRENTD") for i in res) == 3
    wti = sorted(i for i in res if i.startswith("K:KXWTI"))
    assert wti == ["K:KXWTI-26DEC30-T7", "K:KXWTI-26DEC30-T8", "K:KXWTI-26DEC30-T9"]   # mids .45 .47 .49: nearest 50c first
    ids2, info2 = F.plan_recorder(ms, conf(max_markets=4, reserve_max=6))              # the total cap binds first
    assert len(ids2) == 4 and info2["reserved"] == 4


def test_remainder_follows_vol24_and_dead_series_go_last():
    ms = [rung("A", 0, vol24=5.0), rung("B", 0, vol24=50.0), rung("KXHORMUZWEEKLY", 0, vol24=9999.0),
          rung("KXAAAGASCDTX", 0, vol24=8888.0), rung("C", 0, vol24=500.0)]
    ids = F.recorder_targets(ms, conf(max_markets=10, deprioritise_prefixes=["KXHORMUZ", "KXAAAGASCD"]))
    assert ids == ["K:C-26DEC30-T0", "K:B-26DEC30-T0", "K:A-26DEC30-T0",           # live series by vol24 first,
                   "K:KXHORMUZWEEKLY-26DEC30-T0", "K:KXAAAGASCDTX-26DEC30-T0"]   # dead ones last (by vol24 among them)
    ids = F.recorder_targets(ms, conf(max_markets=3, deprioritise_prefixes=["KXHORMUZ", "KXAAAGASCD"]))
    assert ids == ["K:C-26DEC30-T0", "K:B-26DEC30-T0", "K:A-26DEC30-T0"]
    plain = F.recorder_targets(ms, conf(max_markets=2, reserve_series=None))              # no reservation: pure vol24
    assert plain == ["K:KXHORMUZWEEKLY-26DEC30-T0", "K:KXAAAGASCDTX-26DEC30-T0"]


def test_two_sided_and_non_stale_check_excludes_bad_rungs():
    good = rung("KXWTI", 0)
    one_sided = rung("KXWTI", 1)
    one_sided["ya"] = None
    no_bid = rung("KXWTI", 2)
    no_bid["yb"] = None
    stale = rung("KXWTI", 3)
    stale["stale"] = 1
    closed = rung("KXWTI", 4)
    closed["status"] = "closed"
    wing = rung("KXWTI", 5, yb=0.005, ya=0.01)                    # mid under 3c: not a live rung
    filler = [rung("OTHER", i, vol24=100.0 + i) for i in range(5)]
    ids, info = F.plan_recorder([good, one_sided, no_bid, stale, closed, wing] + filler, conf(max_markets=3))
    assert ids[0] == good["id"] and info["reserved"] == 1 and info["reserve_eligible"] == 1
    assert one_sided["id"] not in ids[:1] and stale["id"] not in ids       # a stale market is never a target
    assert F.ladder_coverage([good, one_sided, no_bid, stale, closed, wing], conf(), ids) == {"KXWTI": [1, 1, 0]}


def test_coverage_counts_seen_recorded_dropped():
    ms = [rung("KXNATGASD", i, yb=0.30 + 0.03 * i, ya=0.32 + 0.03 * i) for i in range(4)] + \
         [rung("KXPAGAS", 0)] + [rung("KXHORMUZWEEKLY", 0), rung("OTHER", 0, vol24=9.0)]
    c = conf(max_markets=3, reserve_max=3, reserve_extra=["KXPAGAS"])
    ids = F.recorder_targets(ms, c)
    assert len(ids) == 3
    cov = F.ladder_coverage(ms, c, ids)
    assert cov == {"KXNATGASD": [4, 2, 2], "KXPAGAS": [1, 1, 0]}              # HORMUZ excluded, OTHER not reserved
    assert all(v[0] == v[1] + v[2] for v in cov.values())


def test_reserved_series_auto_union_and_exclusions():
    s = F.reserved_series(conf())
    assert s == {"KXWTI", "KXBRENTD", "KXNATGASD", "KXPAGAS"}                  # P5 not a reserved pod, HORMUZ excluded
    assert F.reserved_series(conf(reserve_series=["KXWTIMAX"], reserve_extra=["KXPAGAS"])) == {"KXWTIMAX", "KXPAGAS"}
    assert F.reserved_series(conf(reserve_series=None)) == set()


def test_shipped_config_reserves_the_ladder_desks_and_the_eia_ladders():
    c = load_cfg()
    s = F.reserved_series(c)
    for need in ("KXWTI", "KXBRENTD", "KXGOLDD", "KXSILVERD", "KXNATGASD", "KXNATGASW", "KXCOPPERD", "KXAAAGASD",
                 "KXDIESELD", "KXPAGAS", "KXNDKOIL", "KXMARCELLUSGAS", "KXPLATINUMH", "KXPALLADIUMH"):
        assert need in s, need
    assert not any(x.startswith("KXHORMUZ") for x in s)
    rc = c["recorder"]
    assert rc["reserve_max"] < rc["max_markets"] and rc["max_markets"] <= 200       # the request budget (config _doc)
    assert rc["trade_deadline_s"] < 120 * 0.75


def _live(monkeypatch, tmp_path, markets, c, held=(), clock=None):
    """live_snapshot with the network stubbed out; returns (snapshot, list of tickers whose trades were asked)."""
    asked = []
    monkeypatch.setattr(F.kalshi, "fetch_series_meta", lambda cfg, http: {})
    monkeypatch.setattr(F.kalshi, "fetch_event_flags", lambda cfg, series, http: {})
    monkeypatch.setattr(F.kalshi, "fetch", lambda *a, **k: {"ok": True, "markets": markets, "resolved": {}, "rules": {},
                                                           "stats": {"pages": 3, "truncated": []}, "err": None})
    monkeypatch.setattr(F.kalshi, "fetch_orderbooks", lambda cfg, want, http: ({}, 0))
    monkeypatch.setattr(F.kalshi, "fetch_trades", lambda cfg, since, http, tickers=None: (asked.append(tickers[0]) or [], {"pages": 1}))
    monkeypatch.setattr(F.ext_mod, "fetch", lambda cfg, now, cache, http: {})
    c = json.loads(json.dumps(c))
    c.setdefault("tick", {"fast_seconds": 120})
    c["universe"].update({"series_only": True, "rate_per_s": 8})
    c["perps"] = {}
    kw = {"clock": clock} if clock else {}
    snap = F.live_snapshot(c, NOW, tmp_path, {}, held=held, is_slow=True, http=lambda *a, **k: {}, **kw)
    return snap, asked


def test_live_snapshot_logs_recorder_stats_additively(monkeypatch, tmp_path):
    ms = [rung("KXNATGASD", i, yb=0.30 + 0.03 * i, ya=0.32 + 0.03 * i) for i in range(4)] + \
         [rung("OTHER", i, vol24=10.0 * i) for i in range(1, 6)]
    c = conf(max_markets=4, reserve_max=3)
    snap, asked = _live(monkeypatch, tmp_path, ms, c, held=["K:OTHER-26DEC30-T1"])
    st = snap["stats"]
    assert asked[0] == "OTHER-26DEC30-T1" and len(asked) == 4          # the held market first, then 3 reserved rungs
    assert st["recorder"] == {"KXNATGASD": [4, 3, 1]}
    sl = st["recorder_slots"]
    assert (sl["held"], sl["reserved"], sl["reserve_cap_dropped"], sl["fetched"], sl["deadline_skipped"]) == (1, 3, 1, 4, 0)
    for old in ("depth", "depth_err", "tape", "tape_stats", "perps", "requests", "pages", "truncated"):
        assert old in st                                              # no existing key renamed or removed
    assert set(snap) >= {"ts", "ok", "err", "markets", "resolved", "rules", "trades", "ext", "ext_health", "stats", "perps", "ms"}
    json.dumps(st)                                                    # health.json must stay serialisable


def test_live_snapshot_deadline_skips_only_recorder_targets(monkeypatch, tmp_path):
    ms = [rung("KXNATGASD", i) for i in range(5)] + [rung("HELD", 0)]
    ticks = iter(range(0, 10 ** 6, 40))                              # each clock() call is 40 s later
    c = conf(max_markets=6, reserve_max=5, trade_deadline_s=50)
    snap, asked = _live(monkeypatch, tmp_path, ms, c, held=["K:HELD-26DEC30-T0"], clock=lambda: next(ticks))
    assert asked[0] == "HELD-26DEC30-T0"                              # held targets are never cut by the deadline
    sl = snap["stats"]["recorder_slots"]
    assert sl["targets"] == 6 and sl["fetched"] < 6 and sl["deadline_skipped"] == 6 - sl["fetched"]
    seen, rec, dropped = snap["stats"]["recorder"]["KXNATGASD"]
    assert seen == 5 and rec + dropped == 5 and dropped >= 1          # coverage counts only what was really fetched


def test_prefix_scan_stats_counts_taken_against_the_cap():
    names = {f"KXAAAGASCD{x}": {} for x in ("AK", "AL", "AR", "AZ", "CA")}
    mx = {f"{n}-26DEC31": 0 for n in names}
    u = {"series_by_pod": {"P4": ["KXAAAGASD"]}, "pod_priority": ["P4"], "series_prefixes_by_pod": {"P4": ["KXAAAGASCD"]},
         "max_prefix_series": 3, "events_sweep_max_pages": 150}
    s = F.prefix_scan_stats(u, names, mx)
    assert (s["cap"], s["candidates"], s["taken"], s["dropped_n"]) == (3, 5, 3, 2)
    assert s["dropped"] == ["KXAAAGASCDAZ", "KXAAAGASCDCA"]
    assert F.prefix_scan_stats(dict(u, max_prefix_series=9), names, mx)["dropped_n"] == 0


def test_episode_recorder_uses_the_same_plan(tmp_path):
    """engine/recorder.record_step must record reserved ladder rungs even at vol24 0 (the P8 coverage gap)."""
    from types import SimpleNamespace
    from engine import recorder as R
    ms = [rung("KXNATGASD", i, vol24=0.0) for i in range(3)] + [rung("OTHER", i, vol24=1000.0 + i) for i in range(10)]
    c = conf(max_markets=5)
    c["tick"] = {"slow_minutes": 15, "fast_seconds": 120}
    n = R.record_step(SimpleNamespace(data=tmp_path), c, {"ok": True, "markets": ms, "trades": {}}, {}, {}, NOW, True)
    assert n == 5
    day_dirs = list((tmp_path / "episodes").iterdir())
    assert day_dirs and "KXNATGASD-26DEC30-T0" in json.dumps([p.name for p in day_dirs[0].iterdir()]) + "".join(
        p.read_text() if p.suffix == ".json" else "" for p in day_dirs[0].iterdir())


# ---- parallel trade-print fetch (engine/fetch.py fetch_trade_prints, config recorder.trade_workers) ----------
import threading    # noqa: E402
import time         # noqa: E402


def _targets(n):
    return [f"K:FAKE-26DEC30-T{i}" for i in range(n)]


def _since(ids):
    return {m: NOW - 240 for m in ids}


def _pcfg(workers=6):
    return {"universe": {}, "recorder": {"trade_workers": workers}}


def _tradeprint(tk, ts):
    return {"id": f"{tk}-{ts}", "t": "K:" + tk, "ts": ts, "yp": 0.4, "n": 1, "side": "yes"}


def test_trade_workers_default_and_floor():
    assert F.trade_workers({}) == 6 and F.trade_workers({"recorder": {}}) == 6
    assert F.trade_workers({"recorder": {"trade_workers": 0}}) == 1 and F.trade_workers({"recorder": {"trade_workers": 3}}) == 3
    assert load_cfg()["recorder"]["trade_workers"] == 6
    rc = load_cfg()["recorder"]          # the ceilings stay put until fetch_ms is measured live (config _raise_doc)
    assert (rc["max_markets"], rc["reserve_max"]) == (180, 150) and "deadline_skipped" in rc["_raise_doc"]


def test_parallel_fetch_really_runs_concurrently_and_keeps_input_order(monkeypatch):
    ids = _targets(12)
    barrier = threading.Barrier(4)               # only passes if 4 fetches are in flight at once (serial would time out)
    delays = {t[2:]: 0.05 - 0.004 * i for i, t in enumerate(ids)}      # later markets finish first
    def fake(cfg, since, http, tickers=None):
        tk = tickers[0]
        if tk in [t[2:] for t in ids[:4]]:
            barrier.wait(timeout=5)
        time.sleep(max(0.0, delays[tk]))
        return [_tradeprint(tk, NOW - 10)], {"pages": 1}
    monkeypatch.setattr(F.kalshi, "fetch_trades", fake)
    out = F.fetch_trade_prints(_pcfg(4), ids, len(ids), _since(ids), None, time.time, 0, None)
    assert [r[0][0]["t"] for r in out] == ids                                  # input order, not completion order
    assert all(r[1] == {"pages": 1} for r in out)


def test_failing_market_is_isolated_and_counted(monkeypatch, tmp_path):
    ms = [rung("KXNATGASD", i, yb=0.30 + 0.03 * i, ya=0.32 + 0.03 * i) for i in range(6)]
    bad = "KXNATGASD-26DEC30-T2"
    def fake(cfg, since, http, tickers=None):
        if tickers[0] == bad:
            raise RuntimeError("boom")
        return [_tradeprint(tickers[0], NOW - 5)], {"pages": 1}
    c = conf(max_markets=6, reserve_max=6, trade_workers=3)
    monkeypatch.setattr(F.kalshi, "fetch_series_meta", lambda cfg, http: {})
    monkeypatch.setattr(F.kalshi, "fetch_event_flags", lambda cfg, series, http: {})
    monkeypatch.setattr(F.kalshi, "fetch", lambda *a, **k: {"ok": True, "markets": ms, "resolved": {}, "rules": {},
                                                           "stats": {}, "err": None})
    monkeypatch.setattr(F.kalshi, "fetch_orderbooks", lambda cfg, want, http: ({}, 0))
    monkeypatch.setattr(F.kalshi, "fetch_trades", fake)
    monkeypatch.setattr(F.ext_mod, "fetch", lambda cfg, now, cache, http: {})
    c = json.loads(json.dumps(c))
    c["tick"] = {"fast_seconds": 120}
    c["universe"].update({"series_only": True, "rate_per_s": 8})
    c["perps"] = {}
    carry = {}
    snap = F.live_snapshot(c, NOW, tmp_path, carry, held=[], is_slow=True, http=lambda *a, **k: {})
    sl = snap["stats"]["recorder_slots"]
    assert (sl["targets"], sl["fetched"], sl["errors"], sl["deadline_skipped"], sl["workers"]) == (6, 6, 1, 0, 3)
    assert snap["stats"]["tape_stats"]["errors"] == 1 and snap["stats"]["tape_stats"]["markets"] == 6
    assert sorted(snap["trades"]) == sorted("K:" + m["id"][2:] for m in ms if m["id"][2:] != bad)   # the other five kept
    assert "K:" + bad not in snap["trades"] and "K:" + bad not in carry["tape_ts"]   # failed market retried from its old since
    assert len(carry["tape_ts"]) == 5
    json.dumps(snap["stats"])


def test_exception_result_shape_and_http_error_counted_as_error(monkeypatch):
    ids = _targets(4)
    def fake(cfg, since, http, tickers=None):
        if tickers[0].endswith("T1"):
            raise ValueError("bad json")
        if tickers[0].endswith("T3"):
            return [], {"pages": 0, "err": "HTTP 429"}       # fetch_trades' own HttpError path
        return [], {"pages": 1}
    monkeypatch.setattr(F.kalshi, "fetch_trades", fake)
    out = F.fetch_trade_prints(_pcfg(2), ids, 4, _since(ids), None, time.time, 0, None)
    assert [bool(r[1].get("err")) for r in out] == [False, True, False, True]
    assert out[1][0] == [] and out[1][1]["err"].startswith("ValueError")


def test_deadline_stops_new_fetches_and_counts_skipped_in_order(monkeypatch):
    ids = _targets(10)
    started = []
    lock = threading.Lock()
    def fake(cfg, since, http, tickers=None):
        with lock:
            started.append(tickers[0])
        return [], {"pages": 1}
    ticks = {"n": 0}
    def clock():
        with lock:
            ticks["n"] += 1
            return 10.0 * ticks["n"]                        # the k-th clock() call reads 10*k seconds
    monkeypatch.setattr(F.kalshi, "fetch_trades", fake)
    # t0 = 0, deadline 35: the recorder-only checks read 10, 20, 30 (inside) then 40, 50, ... (past) in call order
    out = F.fetch_trade_prints(_pcfg(1), ids, 2, _since(ids), None, clock, 0, 35)   # 1 worker: call order == index order
    skipped = [r is None for r in out]
    assert skipped == [False, False, False, False, False, True, True, True, True, True]    # 2 held + 3 inside the window
    assert len(started) == 5 and set(started) == {t[2:] for t in ids[:5]}                 # skipped ones were never requested
    # held targets (index < n_must) are fetched even when the clock is already far past the deadline
    out = F.fetch_trade_prints(_pcfg(4), ids, 3, _since(ids), None, lambda: 1e9, 0, 1)
    assert [r is None for r in out] == [False] * 3 + [True] * 7


def test_deadline_with_threads_never_starts_a_target_after_the_cutoff(monkeypatch):
    ids = _targets(30)
    t = {"v": 0.0}
    lock = threading.Lock()
    started = []
    def fake(cfg, since, http, tickers=None):
        with lock:
            started.append(tickers[0])
            t["v"] += 1.0                                   # each started fetch advances the fake clock one second
        time.sleep(0.002)
        return [], {"pages": 1}
    def clock():
        with lock:
            return t["v"]
    monkeypatch.setattr(F.kalshi, "fetch_trades", fake)
    out = F.fetch_trade_prints(_pcfg(5), ids, 0, _since(ids), None, clock, 0, 10)
    n_done = sum(r is not None for r in out)
    assert len(started) == n_done and n_done < 30            # skipped = never requested
    assert 10 <= n_done <= 10 + 5 + 1                        # the cutoff plus at most the workers already past the check


def test_worker_bound_is_respected(monkeypatch):
    for workers in (1, 3):
        live, peak, lock = [0], [0], threading.Lock()
        def fake(cfg, since, http, tickers=None):
            with lock:
                live[0] += 1
                peak[0] = max(peak[0], live[0])
            time.sleep(0.01)
            with lock:
                live[0] -= 1
            return [], {"pages": 1}
        monkeypatch.setattr(F.kalshi, "fetch_trades", fake)
        ids = _targets(20)
        out = F.fetch_trade_prints(_pcfg(workers), ids, 20, _since(ids), None, time.time, 0, None)
        assert all(r is not None for r in out)
        assert peak[0] <= workers
        if workers > 1:
            assert peak[0] > 1                               # and it did run in parallel


# ---- slow-tick diagnostics: where the seconds go and what the errors are (Engineering 2026-12-25 bell B) -------------
def test_err_kind_classes_http_status_and_exception_names():
    assert F.err_kind("429 https://api.elections.kalshi.com/trade-api/v2/markets/trades Too Many Requests") == "429"
    assert F.err_kind("0 https://x/y TimeoutError('timed out')") == "0"           # network / timeout (engine.http: status 0)
    assert F.err_kind("-1 https://x/y bad json Expecting value") == "-1"
    assert F.err_kind("RuntimeError: boom") == "RuntimeError"
    assert F.err_kind("") == "other" and F.err_kind(None) == "other"


def test_get_summary_is_count_median_p90_max():
    assert F._get_summary([]) == [] and F._get_summary(None) == []
    assert F._get_summary([0.4]) == [1, 0.4, 0.4, 0.4]
    s = F._get_summary([0.1 * i for i in range(1, 11)])                            # 0.1 .. 1.0
    assert s[0] == 10 and s[3] == 1.0 and s[1] <= s[2] <= s[3]


def test_timings_list_is_filled_and_does_not_change_the_result(monkeypatch):
    ids = _targets(5)
    def fake(cfg, since, http, tickers=None):
        if tickers[0].endswith("T2"):
            raise ValueError("x")
        return [], {"pages": 1}
    monkeypatch.setattr(F.kalshi, "fetch_trades", fake)
    gets = []
    a = F.fetch_trade_prints(_pcfg(3), ids, 5, _since(ids), None, time.time, 0, None, timings=gets)
    b = F.fetch_trade_prints(_pcfg(3), ids, 5, _since(ids), None, time.time, 0, None)
    assert a == b and len(gets) == 5 and all(g >= 0 for g in gets)                 # an exception still records its time
    gets = []
    F.fetch_trade_prints(_pcfg(2), ids, 0, _since(ids), None, lambda: 1e9, 0, 1, timings=gets)
    assert gets == []                                                              # a target cut by the deadline is not timed


def test_live_snapshot_reports_phase_ms_error_kinds_and_get_seconds(monkeypatch, tmp_path):
    ms = [rung("KXNATGASD", i, yb=0.30 + 0.03 * i, ya=0.32 + 0.03 * i) for i in range(6)]
    def fake(cfg, since, http, tickers=None):
        if tickers[0].endswith(("T1", "T4")):
            return [], {"pages": 0, "err": "429 https://x/markets/trades Too Many Requests"}
        if tickers[0].endswith("T2"):
            return [], {"pages": 0, "err": "0 https://x/markets/trades TimeoutError('timed out')"}
        return [], {"pages": 1}
    monkeypatch.setattr(F.kalshi, "fetch_trades", fake)
    monkeypatch.setattr(F.kalshi, "fetch_series_meta", lambda cfg, http: {})
    monkeypatch.setattr(F.kalshi, "fetch_event_flags", lambda cfg, series, http: {})
    monkeypatch.setattr(F.kalshi, "fetch", lambda *a, **k: {"ok": True, "markets": ms, "resolved": {}, "rules": {},
                                                           "stats": {}, "err": None})
    monkeypatch.setattr(F.kalshi, "fetch_orderbooks", lambda cfg, want, http: ({}, 0))
    monkeypatch.setattr(F.ext_mod, "fetch", lambda cfg, now, cache, http: {})
    c = json.loads(json.dumps(conf(max_markets=6, reserve_max=6, trade_workers=2)))
    c["tick"] = {"fast_seconds": 120}
    c["universe"].update({"series_only": True, "rate_per_s": 8})
    c["perps"] = {}
    snap = F.live_snapshot(c, NOW, tmp_path, {}, held=[], is_slow=True, http=lambda *a, **k: {})
    st = snap["stats"]
    sl = st["recorder_slots"]
    assert sl["errors"] == 3 and sl["err_kinds"] == {"429": 2, "0": 1}
    assert sl["get_s"][0] == 6 and sl["get_s"][3] >= sl["get_s"][1] >= 0
    ph = st["phase_ms"]
    assert len(ph) == 5 and all(isinstance(x, int) and x >= 0 for x in ph)       # caches, scan, depth, trades, rest
    assert sum(ph) <= snap["ms"] + 5                                              # phases never exceed the tick's own ms
    pr = st["phase_req"]
    assert len(pr) == 5 and all(isinstance(x, int) and x >= 0 for x in pr)        # HTTP attempts per phase, same order
    json.dumps(st)


def test_slow_tick_row_carries_phases_error_kinds_and_get_seconds(tmp_path):
    import kc_helpers as K
    from engine.runner import run_tick
    root = K.make_root(tmp_path, [])
    snap = K.snap(K.NOW, [K.mkt("KXSIMPOL-26DEC01-A")])
    snap["stats"] = {"recorder_slots": {"targets": 12, "fetched": 11, "deadline_skipped": 1, "errors": 3,
                                        "err_kinds": {"429": 2, "0": 1}, "get_s": [12, 1.2, 4.0, 9.5]},
                     "phase_ms": [200, 30000, 800, 55000, 1200], "phase_req": [1, 150, 4, 180, 12]}
    snap["ms"] = 87200
    run_tick(root, tmp_path / "data", now=K.NOW, snapshot=snap, build_site=False, record=False)
    row = [json.loads(ln) for ln in (tmp_path / "data" / "ticks.jsonl").read_text().splitlines()][-1]
    assert row["rs"] == [12, 11, 1, 3, 87200]                                     # the gate's row is unchanged
    assert row["ph"] == [200, 30000, 800, 55000, 1200] and row["ek"] == {"429": 2, "0": 1} and row["gs"] == [12, 1.2, 4.0, 9.5]
    assert row["pr"] == [1, 150, 4, 180, 12]                                      # requests per phase: pr / ph = req/s
