"""Near-close frames (engine/fine.py): what is kept, how a day is filed and pruned, the merged reader, the runner
hook, and the entry-time table of scripts/cell.py."""
import gzip
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import kc_helpers as K  # noqa: E402
from engine import fine as F  # noqa: E402
from engine import panel as P  # noqa: E402

DAY = 86400.0
NOW = K.NOW


def rung(t, mins, now=NOW, **kw):
    return K.mkt(t, close=now + mins * 60.0, series="KXNATGASD", event="KXNATGASD-E1",
                 strike={"type": "greater", "floor": 3.0}, **kw)


def snap(now, markets, perps=None):
    s = {"ts": now, "ok": True, "markets": markets}
    if perps:
        s["perps"] = perps
    return s


def test_select_keeps_active_quoted_markets_inside_the_horizon_nearest_first_without_title():
    c = F.conf({})
    ms = [rung("A", 170), rung("B", 30), rung("C", 181), rung("D", -1), dict(rung("E", 20), status="closed"),
          dict(rung("F", 20), stale=1), dict(rung("G", 20), yb=None, ya=None), dict(rung("H", 60), yb=None),
          dict(rung("I", 40), close=None)]
    rows = F.select(c, ms, NOW)
    assert [r["id"] for r in rows] == ["K:B", "K:H", "K:A"]
    assert all("title" not in r for r in rows) and rows[0]["ybs"] == 500 and rows[0]["strike"]["type"] == "greater"
    assert [r["id"] for r in F.select(dict(c, max_rows=2), ms, NOW)] == ["K:B", "K:H"]          # the cap cuts the far end
    assert F.select(dict(c, exclude_prefixes=["KXNATGAS"]), ms, NOW) == []


def test_step_writes_one_frame_a_tick_none_when_nothing_is_near_and_respects_the_gap(tmp_path):
    carry = {}
    far = snap(NOW, [K.mkt("KXFAR-1")])                                # closes in 5 days
    st0 = F.step({}, tmp_path, far, NOW, False, carry)
    assert (st0["rows"], st0["wrote"]) == (0, 0)
    assert st0["next_close"] == far["markets"][0]["close"]                # says when the window opens (3 h before)
    assert st0["next_window"] == st0["next_close"] - 3 * 3600.0
    assert not (tmp_path / "fine").exists()
    perps = {"P:KXHHGASFUTURE": {"id": "P:KXHHGASFUTURE", "bid": 0.31, "ask": 0.32, "ref": 0.317, "title": "x", "lv": {}}}
    near = snap(NOW, [rung("A", 60), rung("B", 61), K.mkt("KXFAR-1")], perps)
    st = F.step({}, tmp_path, near, NOW, False, carry)
    assert st == {"rows": 2, "wrote": 1, "events": 1}
    assert F.step({}, tmp_path, dict(near, ts=NOW + 30), NOW + 30, False, carry)["wrote"] == 0   # closer than min_gap_s
    assert F.step({}, tmp_path, dict(near, ts=NOW + 120), NOW + 120, False, carry)["wrote"] == 1
    assert F.step({}, tmp_path, dict(near, ok=False), NOW + 240, False, carry)["wrote"] == 0     # a failed snapshot
    assert F.step({"fine": {"enabled": False}}, tmp_path, near, NOW + 360, False, carry) == {"off": 1}
    got = list(F.frames(tmp_path))
    assert [fr["ts"] for fr in got] == [NOW, NOW + 120] and all(fr["fine"] == 1 for fr in got)
    assert {m["id"] for m in got[0]["markets"]} == {"K:A", "K:B"}
    assert got[0]["perps"] == {"P:KXHHGASFUTURE": {"id": "P:KXHHGASFUTURE", "bid": 0.31, "ask": 0.32, "ref": 0.317}}


def test_nearest_close_skips_closed_stale_unquoted_and_inactive_markets_and_is_none_when_empty():
    c = F.conf({})
    assert F.nearest_close(c, [], NOW) is None and F.nearest_close(c, None, NOW) is None
    stale = dict(rung("STALE", 600), stale=True)
    ms = [rung("PAST", -5), stale, dict(rung("OFF", 700), status="closed"),
          dict(rung("NOQ", 800), yb=None, ya=None), rung("NEXT", 900), rung("LATER", 1000)]
    assert F.nearest_close(c, ms, NOW) == NOW + 900 * 60.0
    assert F.nearest_close(dict(c, exclude_prefixes=["KXNATGASD"]), ms, NOW) is None
    # a frame that writes carries no next_close: it is only reported when the horizon is empty
    st = F.step({}, Path("/nonexistent-never-written"), snap(NOW, []), NOW, False, {})
    assert st == {"rows": 0, "wrote": 0}


def _three_days(data):
    """Raw fine frames on three consecutive UTC days ending today; returns the day names."""
    days = []
    for back in (2, 1, 0):
        t0 = NOW - back * DAY
        for k in range(3):
            t = t0 + k * 120
            F.write_frame(data, F.build_frame(F.conf({}), snap(t, [rung("A", 60, now=t, yb=0.10 + 0.01 * k, ya=0.13 + 0.01 * k),
                                                                   rung("B", 60, now=t)]), t))
        days.append(F._day(t0))
    return days


def test_a_finished_day_is_filed_lossless_and_raw_is_pruned_only_after_that(tmp_path):
    days = _three_days(tmp_path)
    before = {d: F._raw_frames(tmp_path, d) for d in days}
    st = F.step({"fine": {"raw_keep_days": 1}}, tmp_path, snap(NOW, []), NOW, True, {})
    assert st["built"] == days[:2] and st["failed"] == [] and st["days"] == 2
    assert st["pruned"] == [days[0]]                                   # older than raw_keep_days and filed
    assert F.raw_days(tmp_path) == days[1:] and F.filed_days(tmp_path) == days[:2]
    back = P.read_day(F.filed_root(tmp_path) / f"{days[0]}.jsonl.gz")
    assert P.same_frames(before[days[0]], back)
    got = list(F.frames(tmp_path))                                     # filed day, raw day, today: one stream in time order
    assert len(got) == 9 and [fr["ts"] for fr in got] == sorted(fr["ts"] for fr in got)
    assert all(fr["fine"] == 1 for fr in got)
    assert [fr["ts"] for fr in F.frames(tmp_path, start=NOW, end=NOW + 120)] == [NOW, NOW + 120]


def test_a_day_that_does_not_decode_back_is_not_filed_and_its_raw_frames_stay(tmp_path, monkeypatch):
    days = _three_days(tmp_path)
    monkeypatch.setattr(P, "read_day", lambda path: [])
    st = F.step({"fine": {"raw_keep_days": 0}}, tmp_path, snap(NOW, []), NOW, True, {})
    assert st["failed"] == days[:2] and st["built"] == [] and st["pruned"] == []
    assert F.raw_days(tmp_path) == days and F.filed_days(tmp_path) == []


def test_fast_ticks_never_file_or_prune(tmp_path):
    days = _three_days(tmp_path)
    st = F.step({"fine": {"raw_keep_days": 0}}, tmp_path, snap(NOW + 600, []), NOW + 600, False, {})
    assert "built" not in st and F.raw_days(tmp_path) == days


def _full_frame(data, ts, markets):
    p = Path(data) / "snaps" / F._day(ts) / (F._hms(ts)[:4] + ".json.gz")
    p.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(p, "wt", encoding="utf-8") as f:
        json.dump({"ts": ts, "ok": True, "markets": markets}, f)


def test_panel_frames_default_is_unchanged_and_fine_merges_in_time_order_full_first(tmp_path):
    _full_frame(tmp_path, NOW, [rung("A", 60), K.mkt("KXFAR-1")])
    _full_frame(tmp_path, NOW + 1800, [rung("A", 30, now=NOW + 1800)])
    for t in (NOW, NOW + 120, NOW + 1920):
        F.write_frame(tmp_path, F.build_frame(F.conf({}), snap(t, [rung("A", 60, now=NOW)]), t))
    plain = list(P.frames(tmp_path))
    assert [fr["ts"] for fr in plain] == [NOW, NOW + 1800] and not any(fr.get("fine") for fr in plain)
    both = list(P.frames(tmp_path, fine=True, with_source=True))
    assert [(fr["ts"], src) for fr, src in both] == [(NOW, "raw"), (NOW, "fine"), (NOW + 120, "fine"), (NOW + 1800, "raw"),
                                                     (NOW + 1920, "fine")]
    assert [fr["ts"] for fr in P.frames(tmp_path, start=NOW + 100, end=NOW + 1800, fine=True)] == [NOW + 120, NOW + 1800]


def _live_tick(tmp_path, monkeypatch, now, markets, fast=None, carry=None):
    from engine import fetch
    from engine.runner import run_tick
    monkeypatch.setattr(fetch, "live_snapshot",
                        lambda *a, **k: dict(K.snap(now, markets), stats={"n": len(markets)}, ms=1000))
    root = tmp_path / "root" if (tmp_path / "root").exists() else K.make_root(tmp_path, [])
    return run_tick(root, tmp_path / "data", now=now, http=lambda url, *a, **k: {}, build_site=False, record=True, fast=fast,
                    carry=carry if carry is not None else {})


def test_runner_writes_a_fine_frame_on_live_slow_and_fast_ticks_and_never_on_a_replay(tmp_path, monkeypatch):
    from engine import outcomes
    from engine import history
    from engine.runner import run_tick
    monkeypatch.setattr(outcomes, "step", lambda *a, **k: {})
    monkeypatch.setattr(history, "step", lambda *a, **k: {})
    data, carry = tmp_path / "data", {}
    _live_tick(tmp_path, monkeypatch, NOW, [rung("A", 90)], fast="auto", carry=carry)                    # slow
    _live_tick(tmp_path, monkeypatch, NOW + 120, [rung("A", 88, now=NOW + 120)], fast="auto", carry=carry)   # fast
    got = list(F.frames(data))
    assert [fr["ts"] for fr in got] == [NOW, NOW + 120]
    health = json.loads((data / "health.json").read_text())
    assert health["slow"] is False and health["stats"]["fine"]["wrote"] == 1 and health["stats"]["fine"]["rows"] == 1
    run_tick(tmp_path / "root", data, now=NOW + 240, snapshot=K.snap(NOW + 240, [rung("A", 86, now=NOW + 240)]),
             build_site=False, fast="auto")                                                              # a replay
    assert len(list(F.frames(data))) == 2


def test_runner_survives_a_fault_in_the_fine_step(tmp_path, monkeypatch):
    from engine import outcomes
    from engine import runner as R
    monkeypatch.setattr(outcomes, "step", lambda *a, **k: {})

    def boom(*a, **k):
        raise RuntimeError("disk full")
    monkeypatch.setattr(R.fine, "step", boom)
    s = _live_tick(tmp_path, monkeypatch, NOW, [rung("A", 90)])
    assert s["ok"]
    health = json.loads((tmp_path / "data" / "health.json").read_text())
    assert "disk full" in health["stats"]["fine"]["err"]


def test_cell_entry_time_table_reads_the_fine_frames(tmp_path):
    import cell
    close = NOW + 2 * 3600.0
    # a rung that sits in the 10-25c band 60 minutes out and has left it 30 minutes out; it settles NO
    for mins, yb, ya, size in ((61, 0.14, 0.16, 500), (59, 0.15, 0.17, 40), (31, 0.05, 0.07, 6)):
        t = close - mins * 60.0
        m = K.mkt("KXNATGASD-X-T3", close=close, series="KXNATGASD", event="KXNATGASD-X", yb=yb, ya=ya, ybs=size, yas=size,
                  strike={"type": "greater", "floor": 3.0})
        F.write_frame(tmp_path, F.build_frame(F.conf({}), snap(t, [m]), t))
    rows = cell.entry_times(tmp_path, {"K:KXNATGASD-X-T3": 0.0}, ["KXNATGASD"], (10.0, 25.0), "no", 5.0)
    by = {r["minutes"]: r for r in rows}
    assert [r["minutes"] for r in rows] == list(cell.ENTRY_MARKS)
    assert by[60]["n"] == 1 and by[60]["rungs"] == 1 and by[60]["size_median"] == 40      # the newest frame near the mark
    assert by[60]["mean"] > 0 and abs(by[60]["mid"] - 16.0) < 1e-6
    assert by[30]["n"] == 0 and by[30]["mean"] is None                                    # out of the band by then
    assert by[120]["n"] == 0
    md = cell.markdown({**_empty_res(), "entry_times": rows})
    assert "Entry time on recorded books" in md and "| 60 | 1 |" in md


def _empty_res():
    import cell
    z = cell.pooled([])
    return {"series": ["KXNATGASD"], "placebo": [], "band": [10.0, 25.0], "side": "no", "window": [0.5, 1.5], "max_spread": 5.0,
            "tried": 1, "per_series": [], "placebo_rows": [], "pool": z, "verdict": cell.verdict(z), "horizons": [],
            "mirror_main": z, "recorded": dict(z, rungs=0, size_median=None, size_p10=None, list=[])}
