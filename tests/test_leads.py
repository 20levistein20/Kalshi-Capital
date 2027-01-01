"""scripts/leads.py: one declared grid by close day, the scan's own bar, the board's arithmetic (close days and the
date), group pools with the weakest leave-one-out reading, the fixed readings, and the hold-out never opened."""
import json
import pathlib
import statistics
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "scripts"))
import cell  # noqa: E402
import leads  # noqa: E402

DAY = 86400.0
CLOSE = 20_000 * DAY + 22 * 3600.0          # a 22:00Z close
NOW = CLOSE + 400 * DAY
WIN = (20.79, -79.21)                       # NO bought at 0.78 (YES bid 0.22), fee $1.21 a 100 lot: won, lost


def ladder(series, n, lost=(), step=1, hours=1.0, yb=0.22, ya=0.24):
    """n events of `series`, one every `step` days, one rung each quoted yb/ya `hours` before its close; the YES
    side wins (the NO buyer loses) on the event numbers in `lost`. Returns (frames, results)."""
    frames, res = [], {}
    for i in range(n):
        close = CLOSE + i * step * DAY
        mid = f"{series}-{i}"
        frames.append({"ts": close - hours * 3600.0, "ok": True, "markets": [
            {"id": mid, "event": f"{series}-E{i}", "series": series, "close": close, "yb": yb, "ya": ya,
             "strike": {"type": "greater"}, "fee": ["k", 1.0, 0]}]})
        res[mid] = 1.0 if i in lost else 0.0
    return frames, res


def find(res, pool, window="1h", band=(10, 25), side="no"):
    got = [c for c in res["cells"] if (c["pool"], c["window"], tuple(c["band"]), c["side"]) == (pool, window, band, side)]
    return got[0] if got else None


def test_cadence_from_the_median_gap():
    d = lambda k: f"2026-09-{k:02d}"  # noqa: E731
    assert leads.cadence([d(1), d(2), d(3), d(6)]) == "DAILY"
    assert leads.cadence([d(4), d(11), d(18), d(25)]) == "WEEKLY"
    assert leads.cadence(["2026-08-31", "2026-09-30", "2026-10-31"]) == "MONTHLY"
    assert leads.cadence([d(1), d(2)]) is None


def test_cadences_from_every_settled_market_not_only_the_quoted_ones():
    hm = {f"W{i}": {"m": {"series": "KXW", "close": CLOSE + 7 * i * DAY}} for i in range(5)}
    hm.update({f"D{i}": {"m": {"series": "KXD", "close": CLOSE + i * DAY}} for i in range(5)})
    hm["X"] = {"m": {"series": "KXX", "close": CLOSE}}                    # one close: no cadence
    assert leads.cadences_from(hm) == {"KXW": "WEEKLY", "KXD": "DAILY"}
    assert leads.cadences_from(None) == {}


def test_need_is_n_times_bar_over_t_squared_with_the_boards_floor():
    assert leads.need(49, 4.98, 3.12) == 20                               # 49 x (3.12 / 4.98)^2 = 19.2: the floor
    assert leads.need(90, 4.54, 3.12) == 43                               # 42.5 rounded up
    assert leads.need(90, 4.54, 3.12, frac=0.5) == 171                    # half the mean: four times the days
    assert leads.need(50, 0.0, 3.12) is None and leads.need(50, -1.0, 3.12) is None and leads.need(50, None, 3.12) is None


def test_scan_bar_is_bonferroni_over_the_counted_cells():
    assert leads.scan_bar(798) == pytest.approx(statistics.NormalDist().inv_cdf(1 - 0.05 / 798))
    assert leads.scan_bar(0) == pytest.approx(statistics.NormalDist().inv_cdf(0.95))


def test_one_series_cell_by_close_day_with_the_boards_days_and_date():
    frames, res = ladder("KXA", 30, lost=(5, 20))
    out = leads.scan(frames, res, ["KXA"], NOW, 3.12, owners={"KXA": ["P3"]})
    c = find(out, "KXA")
    mean = (28 * WIN[0] + 2 * WIN[1]) / 30
    assert c["n"] == 30 and c["events"] == 30 and c["lost"] == 2 and c["desk"] == ["P3"]
    assert c["mean"] == pytest.approx(mean) and c["worst"] == pytest.approx(WIN[1])
    assert c["per_week"] == pytest.approx(7.0)                           # 30 close days on a span of 30 days
    assert c["need"] == leads.need(30, c["t"], 3.12) and c["need_half"] == leads.need(30, c["t"], 3.12, 0.5)
    assert c["by"] == cell.day_of(NOW + c["need"] * DAY) and c["by_half"] == cell.day_of(NOW + c["need_half"] * DAY)
    # the grid is counted, not chosen: two cells have 20+ close days (this one and its YES side), the bar is theirs
    assert out["m"] == 2 and out["bar"] == pytest.approx(leads.scan_bar(2))
    assert out["tried"] == len(leads.WINDOWS) * len(leads.BANDS) * 2 * 1
    assert c["t"] == pytest.approx(3.05, abs=0.01) and c["t"] >= out["bar"]
    assert c["reading"] == leads.SURVIVES
    yes = find(out, "KXA", side="yes")
    assert yes["mean"] < 0 and yes["reading"] == leads.LOSES and yes["need"] is None and yes["by"] is None
    assert out["cells"][0] is c                                           # what survives is ranked first


def test_forty_losing_close_days_are_a_measured_null_and_both_sides_pair_up():
    frames, res = ladder("KXA", 45, lost=range(0, 45, 3))                 # NO at 0.78 wins 2 in 3: loses money
    out = leads.scan(frames, res, ["KXA"], NOW, 3.12)
    no, yes = find(out, "KXA"), find(out, "KXA", side="yes")
    assert no["mean"] < 0 and no["reading"] == leads.NULL
    assert yes["mean"] > 0 and yes["reading"] != leads.NULL
    assert leads.both_lose(out["cells"]) == []
    yes["reading"] = leads.NULL
    assert leads.both_lose(out["cells"]) == [(no, yes)]


def test_a_cell_under_the_floor_is_not_counted():
    frames, res = ladder("KXA", 19, lost=(3,))
    out = leads.scan(frames, res, ["KXA"], NOW, 3.12)
    assert out["m"] == 0 and out["cells"] == []


def test_group_pool_and_its_weakest_leave_one_out_reading():
    fa, ra = ladder("KXA", 40, lost=(7, 30))                              # the strong member
    fb, rb = ladder("KXB", 40, lost=range(0, 40, 7))                      # 6 lost of 40: the weak member
    fc, rc = ladder("KXC", 40, lost=(2, 11, 25, 33))
    out = leads.scan(fa + fb + fc, {**ra, **rb, **rc}, ["KXA", "KXB", "KXC"], NOW, 3.12)
    assert out["groups"]["DAILY"] == ["KXA", "KXB", "KXC"] and out["groups"]["ALL"] == ["KXA", "KXB", "KXC"]
    g = find(out, "DAILY")
    assert g["kind"] == "group" and g["n"] == 40 and g["events"] == 120 and g["desk"] == []
    assert g["reading"] in (leads.SURVIVES, leads.LEAD)
    w = g["without"]
    assert w["drop"] == "KXA" and w["n"] == 40 and w["t"] < g["t"]       # without its strongest series
    events = [e for e in cell.events_of(cell.collect(fb + fc, {**rb, **rc}, ["KXB", "KXC"], {"w": (0.5, 1.5)})["w"],
                                        (10, 25), "no", 5.0)]
    assert w["mean"] == pytest.approx(cell.pooled(events)["mean"])
    assert find(out, "KXA")["without"] is None                            # a series row has no leave-one-out
    assert leads.leave_one_out([e for e in events if e["series"] == "KXB"][:5]) is None


def test_a_declared_cadence_beats_the_inferred_one():
    fa, ra = ladder("KXA", 30, lost=(5, 20), step=9)                      # quoted every 9 days: looks monthly
    fb, rb = ladder("KXB", 30, lost=(4, 21), step=9)
    out = leads.scan(fa + fb, {**ra, **rb}, ["KXA", "KXB"], NOW, 3.12)
    assert out["groups"].get("MONTHLY") == ["KXA", "KXB"] and "WEEKLY" not in out["groups"]
    out = leads.scan(fa + fb, {**ra, **rb}, ["KXA", "KXB"], NOW, 3.12, cadences={"KXA": "WEEKLY", "KXB": "WEEKLY"})
    assert out["groups"].get("WEEKLY") == ["KXA", "KXB"] and "MONTHLY" not in out["groups"]


def test_every_reading_branch():
    base = {"n": 40, "mean": 5.0, "t": 4.5, "lost": 3, "worst": -80.0, "h1": 4.0, "h2": 6.0, "events": 40}
    assert leads.reading(base, 3.84) == leads.SURVIVES
    assert leads.reading(base, 4.6) == leads.LEAD
    assert leads.reading(dict(base, lost=0), 3.84) == leads.UNPROVEN
    assert leads.reading(dict(base, h2=-1.0), 3.84) == leads.ONE_HALF
    assert leads.reading(dict(base, t=1.2), 3.84) == leads.LUCK
    assert leads.reading(dict(base, mean=-2.0, t=-1.0), 3.84) == leads.NULL
    assert leads.reading(dict(base, n=39, mean=-2.0, t=-1.0), 3.84) == leads.LOSES


def test_markdown_names_the_next_command_with_the_count_tried_and_prints_the_map():
    fa, ra = ladder("KXA", 40, lost=(7, 30))
    fb, rb = ladder("KXB", 40, lost=(2, 11, 25, 33))
    out = leads.scan(fa + fb, {**ra, **rb}, ["KXA", "KXB"], NOW, 3.12, owners={"KXA": ["P3"]})
    md = leads.markdown(out, NOW)
    assert f"python3 scripts/cell.py --series KXA --band 10-25 --side no --h 0.5-1.5 --tried {out['m']}" in md
    assert f"--series KXA,KXB --band 10-25 --side no --h 0.5-1.5 --tried {out['m']}" in md
    assert "not evidence" in md and "the hold-out is not opened" in md
    assert "**DAILY** (cents a contract by close day" in md and "| 10-25c | " in md
    assert f"**{out['m']} with 20+ close days counted**" in md


def test_main_reads_in_sample_only_and_writes_both_files(tmp_path, monkeypatch):
    frames, res = ladder("KXNATGASD", 30, lost=(5, 20))
    calls = []

    def spy(name, value):
        def f(data, *a, **kw):
            calls.append((name, a, kw))
            return value
        return f

    monkeypatch.setattr(leads.panel, "history_frames", spy("frames", frames))
    monkeypatch.setattr(leads.panel, "outcomes", spy("outcomes", {k: [v, 1] for k, v in res.items()}))
    monkeypatch.setattr(leads.panel, "history_markets", spy("markets", {}))
    monkeypatch.setattr(leads.panel, "set_holdout", lambda *a, **kw: pytest.fail("the hold-out was opened"))
    assert leads.main(["--data", str(tmp_path), "--out", str(tmp_path / "leads")]) == 0
    assert sorted(n for n, _, _ in calls) == ["frames", "markets", "outcomes"]
    assert all(a == () and kw == {} for _, a, kw in calls)                # no holdout=, no window: the default readers
    md = (tmp_path / "leads" / "latest.md").read_text()
    js = json.loads((tmp_path / "leads" / "latest.json").read_text())
    assert "KXNATGASD" in md and js["m"] == 2 and js["tried"] > 0
    rows = js["cells"] + js["rest"]
    assert len(rows) == 2 and js["cells"][0]["pool"] == "KXNATGASD" and js["cells"][0]["reading"] == leads.SURVIVES
    calls.clear()
    assert leads.main(["--data", str(tmp_path), "--out", str(tmp_path / "none"), "--no-write"]) == 0
    assert not (tmp_path / "none").exists()


def test_the_source_never_names_a_hold_out_mode():
    src = (pathlib.Path(leads.__file__)).read_text()
    assert "holdout=" not in src and "set_holdout" not in src and "panel/history" not in src
