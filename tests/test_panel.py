"""engine/panel.py: the permanent, lossless panel of quote frames and outcomes, and its readers."""
import gzip
import json
import pathlib
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "scripts"))

from kc_helpers import ROOT    # noqa: E402,F401

from engine import panel as P    # noqa: E402
from engine.store import read_json    # noqa: E402

DAY = 86400.0
D0 = 1798156800.0          # 2026-12-25T00:00:00Z


def day(ts):
    return time.strftime("%Y-%m-%d", time.gmtime(ts))


def mkt(mid, yb=0.38, ya=0.40, close=D0 + 10 * DAY, **kw):
    m = {"id": mid, "title": "t " + mid, "event": "E-" + mid[:1], "series": "KXTEST", "close": close, "yb": yb,
         "ya": ya, "ybs": 10.0, "yas": 20.5, "nb": None if ya is None else round(1 - ya, 2),
         "na": None if yb is None else round(1 - yb, 2), "last": ya, "vol": 5.0,
         "vol24": 5.0, "oi": 1.0, "strike": {"type": "greater", "floor": 3.3, "cap": None}, "fee": ["k", 1.0, 0],
         "status": "active"}
    m.update(kw)
    return {k: v for k, v in m.items() if v is not None}


def perp(ref, **kw):
    return dict({"id": "P:X", "ticker": "X", "bid": ref - 0.01, "ask": ref + 0.01, "ref": ref, "open": 1}, **kw)


def write_frame(data, ts, markets, perps=None, ok=True):
    d = data / "snaps" / day(ts)
    d.mkdir(parents=True, exist_ok=True)
    fr = {"ts": ts, "ok": ok, "markets": markets}
    if perps is not None:
        fr["perps"] = perps
    with gzip.open(d / (time.strftime("%H%M", time.gmtime(ts)) + ".json.gz"), "wt", encoding="utf-8") as f:
        json.dump(fr, f)
    return fr


def sample_day(data, t0):
    """A day with every awkward case: a quote that holds, one that moves, a one-sided quote, a market that
    appears late and one that leaves, a changed close time, a perp that closes, a frame without perps, a bad frame."""
    return [
        write_frame(data, t0 + 600, [mkt("A1"), mkt("B1", yb=None, na=None)], {"P:X": perp(70.0)}),
        write_frame(data, t0 + 2400, [mkt("A1"), mkt("B1", yb=0.10, ya=0.12), mkt("C1")], {"P:X": perp(70.5)}),
        write_frame(data, t0 + 4200, [mkt("A1", vol=9.0, vol24=9.0), mkt("C1", close=D0 + 11 * DAY)]),
        write_frame(data, t0 + 6000, [mkt("A1", yb=0.39, ya=0.41, vol=9.0, vol24=9.0), mkt("B1", new=1)],
                    {"P:X": perp(70.5, open=0, next_open=t0 + 9000)}, ok=False),
    ]


def test_a_day_round_trips_exactly(tmp_path):
    frames = sample_day(tmp_path, D0)
    lines = P.encode_day("2026-12-25", frames)
    assert lines[0]["n"] == 3 and lines[0]["p"] == 1 and lines[0]["ok"] == [True, True, True, False]
    back = P.decode_day(json.loads(json.dumps(lines)))
    assert P.same_frames(frames, back)
    assert "perps" not in back[2] and back[3]["perps"]["P:X"]["open"] == 0
    a = next(x for x in lines if x.get("id") == "A1")
    assert a["g"]["q"] == [[0, 2, [0.38, 0.40, 10.0, 20.5, 0.6, 0.62]], [3, 3, [0.39, 0.41, 10.0, 20.5, 0.59, 0.61]]]
    assert len(a["g"]["r"]) == 1                      # the static fields are written once for the day


def test_same_frames_sees_any_difference(tmp_path):
    frames = sample_day(tmp_path, D0)
    other = json.loads(json.dumps(frames))
    other[1]["markets"][0]["ybs"] = 11.0
    assert not P.same_frames(frames, other) and not P.same_frames(frames, frames[:3])


def test_step_files_finished_days_only_and_once(tmp_path):
    f_old = sample_day(tmp_path, D0 - 2 * DAY)
    sample_day(tmp_path, D0 - DAY)
    sample_day(tmp_path, D0)                                             # today: still being written
    now = D0 + 3600
    s = P.step({"panel": {"max_days_per_tick": 1}}, tmp_path, {}, now)
    assert s["built"] == ["2026-12-23"] and s["missing"] == 1 and s["days"] == 1
    s = P.step({}, tmp_path, {}, now)
    assert s["built"] == ["2026-12-24"] and s["missing"] == 0 and s["days"] == 2
    before = (tmp_path / "meta" / "panel" / "quotes" / "2026-12-23.jsonl.gz").read_bytes()
    assert P.step({}, tmp_path, {}, now)["built"] == []
    assert (tmp_path / "meta" / "panel" / "quotes" / "2026-12-23.jsonl.gz").read_bytes() == before
    assert not (tmp_path / "meta" / "panel" / "quotes" / "2026-12-25.jsonl.gz").exists()
    assert P.same_frames(f_old, P.read_day(tmp_path / "meta" / "panel" / "quotes" / "2026-12-23.jsonl.gz"))


def test_a_day_that_does_not_decode_back_is_not_kept_and_holds_the_prune(tmp_path, monkeypatch):
    sample_day(tmp_path, D0 - 9 * DAY)
    monkeypatch.setattr(P, "decode_day", lambda lines: [])
    s = P.step({}, tmp_path, {}, D0)
    assert s["failed"] == ["2026-12-16"] and s["missing"] == 1
    assert not list((tmp_path / "meta" / "panel" / "quotes").glob("*"))
    assert not P.safe_to_prune(tmp_path, D0, 7)
    monkeypatch.undo()
    assert P.step({}, tmp_path, {}, D0)["built"] == ["2026-12-16"] and P.safe_to_prune(tmp_path, D0, 7)


def test_safe_to_prune_looks_only_at_days_the_rule_would_delete(tmp_path):
    sample_day(tmp_path, D0 - 3 * DAY)
    assert P.safe_to_prune(tmp_path, D0, 7)              # 3 days old: retention would not delete it yet
    assert not P.safe_to_prune(tmp_path, D0 + 5 * DAY, 7)


def test_outcomes_are_appended_once_a_day_never_twice_and_survive_settled_pruning(tmp_path):
    settled = {"K:A": [1.0, D0 - 40 * DAY], "K:B": [0.0, D0 - 100], "K:C": [None, None]}
    s = P.step({}, tmp_path, settled, D0 + 60)
    assert s["outcomes"] == 2
    base = tmp_path / "meta" / "panel" / "outcomes"
    assert sorted(p.name for p in base.glob("*")) == ["2026-11.jsonl", "2026-12.jsonl"]
    settled["K:D"] = [0.5, D0 + 100]
    assert "outcomes" not in P.step({}, tmp_path, settled, D0 + 7200)            # same UTC day: not yet
    del settled["K:A"]                                                           # settled.json pruned it
    s = P.step({}, tmp_path, settled, D0 + DAY + 60)
    assert s["outcomes"] == 1
    assert read_json(tmp_path / "meta" / "panel" / "state.json")["out"] == {"K:B": 1, "K:D": 1}
    rows = [json.loads(x) for p in sorted(base.glob("*")) for x in p.read_text().splitlines()]
    assert sorted(r["id"] for r in rows) == ["K:A", "K:B", "K:D"]
    (tmp_path / "meta" / "settled.json").write_text(json.dumps({"K:B": [1.0, D0 - 50]}))
    assert P.outcomes(tmp_path) == {"K:A": [1.0, D0 - 40 * DAY], "K:B": [1.0, D0 - 50], "K:D": [0.5, D0 + 100]}


def test_frames_reads_raw_first_and_the_panel_after_the_raw_day_is_gone(tmp_path):
    f1 = sample_day(tmp_path, D0 - 2 * DAY)
    f2 = sample_day(tmp_path, D0 - DAY)
    f3 = sample_day(tmp_path, D0)
    P.step({}, tmp_path, {}, D0 + 3600)
    assert [s for _, s in P.frames(tmp_path, with_source=True)] == ["raw"] * 12
    for p in (tmp_path / "snaps" / "2026-12-23").iterdir():
        p.unlink()
    (tmp_path / "snaps" / "2026-12-23").rmdir()
    got = list(P.frames(tmp_path, with_source=True))
    assert [s for _, s in got] == ["panel"] * 4 + ["raw"] * 8
    assert P.same_frames([f for f, _ in got], f1 + f2 + f3)
    assert [f["ts"] for f in P.frames(tmp_path, start=D0 - DAY + 2400, end=D0 + 600)] == \
        [x["ts"] for x in f2[1:] + f3[:1]]
    c = P.coverage(tmp_path)
    assert c["days"] == 3 and c["panel_only_days"] == 1 and c["first_day"] == "2026-12-23"


def test_disabled_is_a_no_op(tmp_path):
    sample_day(tmp_path, D0 - DAY)
    assert P.step({"panel": {"enabled": False}}, tmp_path, {"K:A": [1.0, D0]}, D0) == {"off": 1}
    assert not (tmp_path / "meta").exists()


# ---- the callers -----------------------------------------------------------------------------------------
def test_calibration_keeps_its_sample_after_raw_frames_and_settled_are_pruned(tmp_path):
    import calibration as cal
    close = D0 - DAY + 20000
    for h, yb in ((4.0, 0.80), (1.0, 0.90)):
        write_frame(tmp_path, close - h * 3600, [mkt("K:A", yb=yb, ya=yb + 0.02, close=close),
                                                 mkt("K:B", yb=0.10, ya=0.12, close=close)])
    (tmp_path / "meta").mkdir()
    settled = {"K:A": [1.0, close + 60], "K:B": [0.0, close + 60]}
    (tmp_path / "meta" / "settled.json").write_text(json.dumps(settled))
    obs0, info0 = cal.build_observations(tmp_path)
    assert len(obs0) == 4 and info0["frames_from_panel"] == 0
    P.step({}, tmp_path, settled, D0 + 60)
    for p in (tmp_path / "snaps" / day(close)).iterdir():
        p.unlink()
    (tmp_path / "snaps" / day(close)).rmdir()
    (tmp_path / "meta" / "settled.json").write_text("{}")
    obs1, info1 = cal.build_observations(tmp_path)
    assert obs1 == obs0 and info1["frames_from_panel"] == 2 and info1["settled_markets"] == 2


def test_snaps_backtests_read_the_panel_and_reveal_results_only_when_public(tmp_path):
    import backtest
    close = D0 - DAY + 20000
    write_frame(tmp_path, close - 3600, [mkt("K:A", close=close)])
    write_frame(tmp_path, close + 3600, [])
    settled = {"K:A": [1.0, close + 60]}
    P.step({}, tmp_path, settled, D0 + 60)
    for p in (tmp_path / "snaps" / day(close)).iterdir():
        p.unlink()
    (tmp_path / "snaps" / day(close)).rmdir()
    snaps = backtest.ledger_snaps(tmp_path, 30)
    assert [s["resolved"] for s in snaps] == [{}, {"K:A": 1.0}]
    assert snaps[0]["markets"][0]["nas"] == 10.0                      # NO-side sizes still derived


# ---- the runner ------------------------------------------------------------------------------------------
def _live_tick(tmp_path, monkeypatch, now, markets):
    import kc_helpers as K
    from engine import fetch
    from engine.runner import run_tick
    monkeypatch.setattr(fetch, "live_snapshot",
                        lambda *a, **k: dict(K.snap(now, markets), stats={"n": len(markets)}, ms=1000))
    root = tmp_path / "root" if (tmp_path / "root").exists() else K.make_root(tmp_path, [])
    return run_tick(root, tmp_path / "data", now=now, http=lambda url: {}, build_site=False, record=True)


def test_live_tick_files_the_day_before_the_retention_rule_deletes_it(tmp_path, monkeypatch):
    import kc_helpers as K
    data = tmp_path / "data"
    old = sample_day(data, K.NOW - 20 * DAY)                       # far past the retention window
    s = _live_tick(tmp_path, monkeypatch, K.NOW, [K.mkt("KXSIMPOL-26DEC01-A")])
    assert s["ok"]
    st = read_json(data / "health.json")["stats"]["panel"]
    assert st["built"] == [day(K.NOW - 20 * DAY)] and st["missing"] == 0 and "prune_held" not in st
    assert not (data / "snaps" / day(K.NOW - 20 * DAY)).exists()   # pruned, and still readable
    assert P.same_frames(old, list(P.frames(data, end=K.NOW - 19 * DAY)))


def test_live_tick_keeps_raw_frames_when_the_panel_fails(tmp_path, monkeypatch):
    import kc_helpers as K
    data = tmp_path / "data"
    sample_day(data, K.NOW - 20 * DAY)

    def boom(*a, **k):
        raise RuntimeError("disk full")
    monkeypatch.setattr(P, "step", boom)
    s = _live_tick(tmp_path, monkeypatch, K.NOW, [K.mkt("KXSIMPOL-26DEC01-A")])
    assert s["ok"] and not s["errors"]
    assert read_json(data / "health.json")["stats"]["panel"] == {"err": "RuntimeError: disk full", "prune_held": 1}
    assert (data / "snaps" / day(K.NOW - 20 * DAY)).exists()


def test_replays_prune_as_before_and_never_write_the_panel(tmp_path):
    import kc_helpers as K
    from engine.runner import run_tick
    data = tmp_path / "data"
    sample_day(data, K.NOW - 20 * DAY)
    root = K.make_root(tmp_path, [])
    run_tick(root, data, now=K.NOW, snapshot=K.snap(K.NOW, [K.mkt("KXSIMPOL-26DEC01-A")]), build_site=False)
    assert not (data / "snaps" / day(K.NOW - 20 * DAY)).exists() and not (data / "meta" / "panel").exists()
