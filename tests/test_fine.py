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


# ------------------------------------------------------------------------------ settle offsets (P1 request, 2026-12-29)
WTI_CFG = {"fine": {"settle_offset_s": {"KXWTI": 14400}, "settle_offset_since": {"KXWTI": NOW - 10 * DAY}}}


def wti(t, hours_to_close, **kw):
    return K.mkt(t, close=NOW + hours_to_close * 3600.0, series="KXWTI", event="KXWTI-E1",
                 strike={"type": "greater", "floor": 80.0}, **kw)


def test_offsets_read_only_exact_positive_series_and_ignore_junk():
    assert F.offsets({}) == {} and F.offsets(None) == {}
    got = F.offsets({"fine": {"settle_offset_s": {"KXWTI": 14400, "KXBAD": "x", "KXNEG": -5, "KXHUGE": 9e9, "_doc": 3},
                              "settle_offset_since": {"KXWTI": 123}}})
    assert got == {"KXWTI": (14400.0, 123.0)}
    assert F.offsets({"settle_offset_s": {"KXWTI": 60}}) == {"KXWTI": (60.0, 0.0)}      # the fine conf itself


def test_the_window_counts_to_the_settle_instant_not_the_stated_close():
    c = F.conf(WTI_CFG)
    # close in 6 h = settle in 2 h: inside the 3 h window although its CLOSE is outside it; close in 3.5 h = settle
    # 30 min ago: decided, kept out although its close is inside the window; a series without an offset is unchanged
    rows = F.select(c, [wti("KXWTI-A", 6.0), wti("KXWTI-B", 3.5), rung("N", 60)], NOW)
    assert [r["id"] for r in rows] == ["K:N", "K:KXWTI-A"] or [r["id"] for r in rows] == ["K:KXWTI-A", "K:N"]
    a = next(r for r in rows if r["id"] == "K:KXWTI-A")
    assert a["st"] == NOW + 2 * 3600.0 and a["close"] == NOW + 6 * 3600.0
    assert "st" not in next(r for r in rows if r["id"] == "K:N")           # no offset, no new key: rows stay as they were
    assert F.select(F.conf({}), [wti("KXWTI-A", 6.0)], NOW) == []          # default config: the old behaviour, byte for byte


def test_the_offset_holds_only_from_its_first_close_and_a_record_st_wins():
    c = F.conf(WTI_CFG)
    old = wti("KXWTI-O", 2.0)
    old["close"] = NOW - 11 * DAY + 2 * 3600.0          # a close before `since`: 19:30Z era, no offset
    assert F.settle_of(old, F.offsets(c)) == old["close"]
    assert F.settle_of(wti("KXWTI-N", 6.0), F.offsets(c)) == NOW + 2 * 3600.0
    assert F.settle_of(dict(wti("KXWTI-N", 6.0), st=NOW + 99.0), F.offsets(c)) == NOW + 99.0
    assert F.settle_of({"series": "X"}, {}) is None


def test_stamp_marks_only_offset_series_and_keeps_an_existing_st():
    ms = [wti("KXWTI-A", 6.0), rung("N", 60), dict(wti("KXWTI-B", 6.0), st=5.0)]
    assert F.stamp(F.offsets(WTI_CFG), ms) == 1
    assert ms[0]["st"] == NOW + 2 * 3600.0 and "st" not in ms[1] and ms[2]["st"] == 5.0


def test_next_window_for_an_offset_series_opens_three_hours_before_the_settle():
    c = F.conf(WTI_CFG)
    st = F.step(WTI_CFG, "/nonexistent-never-written", snap(NOW, [wti("KXWTI-A", 10.0)]), NOW, False, {})
    assert st["next_close"] == NOW + 6 * 3600.0 and st["next_window"] == NOW + 3 * 3600.0
    assert F.nearest_close(c, [wti("KXWTI-A", 10.0)], NOW) == NOW + 6 * 3600.0


def test_hours_to_settle_prefers_st_and_hours_left_is_unchanged():
    from engine.model import Market
    m = Market(dict(wti("KXWTI-A", 6.0), st=NOW + 2 * 3600.0))
    assert m.hours_to_settle(NOW) == 2.0 and m.hours_left(NOW) == 6.0
    assert Market(wti("KXWTI-A", 6.0)).hours_to_settle(NOW) == 6.0


def test_cell_collect_keys_the_horizon_on_the_settle_instant():
    import cell
    fr = {"ts": NOW, "ok": True, "markets": [wti("KXWTI-A", 6.0, yb=0.30, ya=0.34), wti("KXWTI-B", 3.5)]}
    wins = {"w": (1.5, 2.5)}
    res = {"K:KXWTI-A": 0.0, "K:KXWTI-B": 0.0}
    off = F.offsets(WTI_CFG)
    got = cell.collect([fr], res, ["KXWTI"], wins, off)["w"]
    assert list(got) == [("KXWTI", "K:KXWTI-E1")] and [r["id"] for r in next(iter(got.values()))["rows"]] == ["K:KXWTI-A"]
    assert cell.collect([fr], res, ["KXWTI"], wins, {})["w"] == {}        # keyed on the stated close (6 h) nothing is there


def test_the_runner_stamps_st_into_the_recorded_frame(tmp_path):
    from engine.runner import _compact
    ms = [wti("KXWTI-A", 6.0), rung("N", 60)]
    F.stamp(F.offsets(WTI_CFG), ms)
    rows = {m["id"]: m for m in _compact({"ts": NOW, "ok": True, "markets": ms})["markets"]}
    assert rows["K:KXWTI-A"]["st"] == NOW + 2 * 3600.0 and "st" not in rows["K:N"]


# ---------------------------------------------------------------- volume-step rows (markets outside the horizon)
def _far(vol, **kw):
    return dict(K.mkt("KXFAR-1", **kw), vol=vol)


def test_a_market_outside_the_horizon_that_traded_gets_a_row_with_the_book_of_the_tick_before(tmp_path):
    carry = {}
    a = rung("A", 60)
    s0 = F.step({}, tmp_path, snap(NOW, [a, _far(1000.0, last=0.41)]), NOW, False, carry)
    assert s0 == {"rows": 1, "wrote": 1, "events": 1}                    # the first tick remembers, it has no step
    # A (near its close) trades too: it is a near-close row already, never a step row
    t1 = NOW + 120
    s1 = F.step({}, tmp_path, snap(t1, [dict(a, vol=1300.0), _far(1040.0, yb=0.39, ya=0.42, last=0.40)]), t1, False, carry)
    assert s1 == {"rows": 1, "wrote": 1, "events": 1, "steps": 1}
    # unchanged volume, a volume that fell, and a stale quote with a higher volume are not steps
    t2 = NOW + 240
    assert "steps" not in F.step({}, tmp_path, snap(t2, [a, _far(1040.0)]), t2, False, carry)
    t3 = NOW + 360
    assert "steps" not in F.step({}, tmp_path, snap(t3, [a, _far(1030.0)]), t3, False, carry)
    t4 = NOW + 480
    assert "steps" not in F.step({}, tmp_path, snap(t4, [a, dict(_far(2000.0), stale=True)]), t4, False, carry)
    t5 = NOW + 600                                                       # the stale tick did not move the memory
    assert F.step({}, tmp_path, snap(t5, [a, _far(1035.0, last=0.42)]), t5, False, carry)["steps"] == 1

    plain = list(F.frames(tmp_path))                                     # the default reader: near-close rows only
    assert len(plain) == 6 and all([m["id"] for m in fr["markets"]] == ["K:A"] for fr in plain)
    got = {fr["ts"]: fr for fr in F.frames(tmp_path, steps=True)}
    row = got[t1]["markets"][1]
    assert row["id"] == "K:KXFAR-1" and (row["vol"], row["yb"], row["last"]) == (1040.0, 0.39, 0.40) and "title" not in row
    assert row["pv"] == [NOW, 1000.0, 0.40, 0.42, 500, 500, 0.41]        # ts, vol, yb, ya, ybs, yas, last one tick before
    assert got[t5]["markets"][1]["pv"][:2] == [t3, 1030.0]
    assert [len(got[t]["markets"]) for t in (NOW, t2, t3, t4)] == [1, 1, 1, 1]
    assert F.PV_KEYS == ("ts", "vol", "yb", "ya", "ybs", "yas", "last")


def test_step_rows_alone_make_a_frame_the_cap_keeps_the_biggest_and_the_switch_turns_them_off(tmp_path):
    def two(v1, v2):
        return [dict(K.mkt("KXFAR-1"), vol=v1), dict(K.mkt("KXFAR-2"), vol=v2)]
    cfg, carry = {"fine": {"max_steps": 1}}, {}
    assert F.step(cfg, tmp_path, snap(NOW, two(100.0, 100.0)), NOW, False, carry)["wrote"] == 0
    st = F.step(cfg, tmp_path, snap(NOW + 120, two(105.0, 150.0)), NOW + 120, False, carry)
    assert (st["rows"], st["wrote"], st["steps"], st["steps_cut"]) == (0, 1, 1, 1) and "next_close" in st
    assert list(F.frames(tmp_path)) == []                                # nothing near a close: the default sees no frame
    (fr,) = list(F.frames(tmp_path, steps=True))
    assert [m["id"] for m in fr["markets"]] == ["K:KXFAR-2"] and fr["markets"][0]["pv"][1] == 100.0
    assert [m["id"] for f in P.frames(tmp_path, fine=True, steps=True) for m in f["markets"]] == ["K:KXFAR-2"]
    assert list(P.frames(tmp_path, fine=True)) == []

    off, c2 = tmp_path / "off", {}
    for k, v in enumerate((100.0, 150.0, 200.0)):
        s = F.step({"fine": {"steps": False}}, off, snap(NOW + 120 * k, two(v, v)), NOW + 120 * k, False, c2)
        assert s["wrote"] == 0 and "steps" not in s
    assert "fine_prev" not in c2 and not (off / "fine").exists()


def test_a_day_with_step_rows_is_filed_lossless_and_old_entries_leave_the_memory(tmp_path):
    t = NOW - 3 * DAY
    carry = {}
    F.step({}, tmp_path, snap(t, [rung("A", 60, now=t), _far(1000.0)]), t, False, carry)
    F.step({}, tmp_path, snap(t + 120, [rung("A", 60, now=t), _far(1010.0, last=None)]), t + 120, False, carry)
    raw = list(F.frames(tmp_path, steps=True))
    assert F.file_day(tmp_path, F._day(t)) == 2
    import shutil
    shutil.rmtree(F.raw_root(tmp_path))
    filed = list(F.frames(tmp_path, steps=True))
    assert P.same_frames(raw, filed)
    assert filed[1]["markets"][-1]["pv"] == [t, 1000.0, 0.40, 0.42, 500, 500, None]
    assert [[m["id"] for m in fr["markets"]] for fr in F.frames(tmp_path)] == [["K:A"], ["K:A"]]
    # a market that left the universe is forgotten after steps_keep_s
    F.step({}, tmp_path, snap(t + 3 * 3600, [rung("A", 60, now=t + 3 * 3600)]), t + 3 * 3600, False, carry)
    assert set(carry["fine_prev"]) == {"K:A"}


def test_the_live_runner_carries_the_memory_from_tick_to_tick_and_reports_the_step_rows(tmp_path, monkeypatch):
    from engine import outcomes
    from engine import history
    monkeypatch.setattr(outcomes, "step", lambda *a, **k: {})
    monkeypatch.setattr(history, "step", lambda *a, **k: {})
    data, carry = tmp_path / "data", {}
    _live_tick(tmp_path, monkeypatch, NOW, [rung("A", 90), _far(1000.0)], fast="auto", carry=carry)             # slow
    assert "steps" not in json.loads((data / "health.json").read_text())["stats"]["fine"]
    _live_tick(tmp_path, monkeypatch, NOW + 120, [rung("A", 88, now=NOW + 120), _far(1025.0, last=0.40)], fast="auto",
               carry=carry)                                                                                    # fast
    health = json.loads((data / "health.json").read_text())
    assert health["ok"] and not health["errors"] and health["stats"]["fine"] == {"rows": 1, "wrote": 1, "events": 1, "steps": 1}
    last = list(F.frames(data, steps=True))[-1]
    assert [m["id"] for m in last["markets"]] == ["K:A", "K:KXFAR-1"] and last["markets"][1]["pv"][:2] == [NOW, 1000.0]
    assert all("pv" not in m for fr in F.frames(data) for m in fr["markets"])
    # a new loop process starts with an empty carry: its first tick has no memory, so no step row and no fault
    _live_tick(tmp_path, monkeypatch, NOW + 240, [rung("A", 86, now=NOW + 240), _far(1090.0)], fast="auto", carry={})
    assert "steps" not in json.loads((data / "health.json").read_text())["stats"]["fine"]


def test_the_memory_is_handed_to_the_next_loop_process_and_a_bad_or_old_file_is_an_empty_memory(tmp_path):
    carry = {}
    F.step({}, tmp_path, snap(NOW, [rung("A", 60), _far(1000.0, last=0.41)]), NOW, False, carry)
    assert F.save_memory({}, tmp_path, carry) == 2 and (tmp_path / "cache" / "fine_prev.json.gz").exists()
    assert F.save_memory({}, tmp_path, {}) == 0 and F.save_memory({"fine": {"steps": False}}, tmp_path, carry) == 0
    fresh = {}                                                           # the next process: an empty carry
    st = F.step({}, tmp_path, snap(NOW + 130, [rung("A", 60), _far(1012.0, last=0.40)]), NOW + 130, False, fresh)
    assert st["steps"] == 1
    row = list(F.frames(tmp_path, steps=True))[-1]["markets"][-1]
    assert row["pv"] == [NOW, 1000.0, 0.40, 0.42, 500, 500, 0.41]
    # too old (steps_keep_s), from the future, misshapen, unreadable: all an empty memory, never a fault
    assert F.load_memory(F.conf({}), tmp_path, NOW + 3 * 3600) == {}
    assert F.load_memory(F.conf({}), tmp_path, NOW - 3600) == {}
    with gzip.open(tmp_path / "cache" / "fine_prev.json.gz", "wt") as f:
        json.dump({"K:X": [NOW, "n/a", 0.4, 0.42, 1, 1, 0.4], "K:Y": [NOW, 5.0], "K:Z": "x", "K:OK": [NOW, 5.0, None, None, None, None, None]}, f)
    assert set(F.load_memory(F.conf({}), tmp_path, NOW + 60)) == {"K:OK"}
    (tmp_path / "cache" / "fine_prev.json.gz").write_bytes(b"not gzip")
    assert F.load_memory(F.conf({}), tmp_path, NOW) == {}
    assert "steps" not in F.step({}, tmp_path, snap(NOW + 400, [rung("A", 60), _far(1500.0)]), NOW + 400, False, {})
