"""Recorder close frames (engine/recorder.py close_frames), the replay skip, and the recorder-slot gate script."""
import gzip
import json
import pathlib
import sys
from types import SimpleNamespace

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "scripts"))

from kc_helpers import NOW, mkt    # noqa: E402

from engine import recorder as R    # noqa: E402
from engine import replay as RP     # noqa: E402
import recorder_gate as G           # noqa: E402

CLOSE = NOW + 20 * 60


def cfg(**cf):
    c = {"tick": {"slow_minutes": 30, "fast_seconds": 120},
         "recorder": {"levels": 5, "close_frames": dict({"series": ["KXPLATINUMH"], "offsets_min": [20, 10, 5]}, **cf)}}
    return c


def hourly(i=0, close=CLOSE, series="KXPLATINUMH", **kw):
    m = mkt(f"{series}-26DEC2512-T{2000 + i}", yb=0.40, ya=0.43, **kw)
    m["series"], m["close"] = series, close
    return m


def steps(tmp_path):
    d = next((tmp_path / "episodes").iterdir())
    return R.read_episode(d)


def test_frames_fire_once_per_offset_window(tmp_path):
    st, carry, ms = SimpleNamespace(data=tmp_path), {}, [hourly(0), hourly(1)]
    c = cfg()
    assert R.close_frames(st, c, {"ok": True, "markets": ms}, carry, NOW) == 2                  # 20 min out
    assert R.close_frames(st, c, {"ok": True, "markets": ms}, carry, NOW + 30) == 0              # same window, not twice
    assert R.close_frames(st, c, {"ok": True, "markets": ms}, carry, NOW + 120) == 0             # 18 min: between windows
    assert R.close_frames(st, c, {"ok": True, "markets": ms}, carry, NOW + 600) == 2             # 10 min
    assert R.close_frames(st, c, {"ok": True, "markets": ms}, carry, NOW + 900) == 2             # 5 min
    meta, st_, _ = steps(tmp_path)
    assert [s["frame"] for s in st_] == [{m["id"][2:]: o for m in ms} for o in (20, 10, 5)]
    assert all(s["trades"] == [] for s in st_) and set(meta["markets"]) == {m["id"][2:] for m in ms}
    assert st_[0]["books"][ms[0]["id"][2:]]["yes"] == [[0.40, ms[0].get("ybs") or 0.0]]


def test_frames_ignore_other_series_stale_and_far_markets(tmp_path):
    st, c = SimpleNamespace(data=tmp_path), cfg()
    other = hourly(1, series="KXGOLDD")
    stale = dict(hourly(2), stale=True)
    far = hourly(3, close=NOW + 3 * 3600)
    assert R.close_frames(st, c, {"ok": True, "markets": [other, stale, far]}, {}, NOW) == 0
    assert not (tmp_path / "episodes").exists()
    assert R.due_frames({"recorder": {}}, [hourly()], NOW, set()) == []       # no config: nothing


def test_record_step_writes_frames_on_fast_ticks_and_keeps_slow_step_clean(tmp_path):
    st, carry = SimpleNamespace(data=tmp_path), {}
    c = cfg()
    snap = {"ok": True, "markets": [hourly()], "trades": {}}
    assert R.record_step(st, c, snap, {}, carry, NOW, False) is None                   # fast tick: frame only
    _, got, _ = steps(tmp_path)
    assert len(got) == 1 and got[0].get("frame")
    n = R.record_step(st, c, snap, {}, carry, NOW + 1800, True)                         # slow tick: a normal step, no frame key
    assert n and "frame" not in steps(tmp_path)[1][-1]


def test_a_failing_frame_never_costs_the_step(tmp_path, monkeypatch):
    def boom(*a, **k):
        raise RuntimeError("x")
    monkeypatch.setattr(R, "close_frames", boom)
    st = SimpleNamespace(data=tmp_path)
    c = cfg()
    c["universe"] = {"series_by_pod": {}}
    assert R.record_step(st, c, {"ok": True, "markets": [], "trades": {}}, {}, {}, NOW, True) == 0


def test_frame_state_is_pruned_and_json_safe(tmp_path):
    st, carry = SimpleNamespace(data=tmp_path), {"rec_frames": {"OLD|20": NOW - 7200}}
    R.close_frames(st, cfg(), {"ok": True, "markets": [hourly()]}, carry, NOW)
    assert "OLD|20" not in carry["rec_frames"] and json.dumps(carry["rec_frames"])


def test_replay_skips_frames_unless_asked(tmp_path):
    d = tmp_path / "ep"
    d.mkdir()
    (d / "metadata.json").write_text(json.dumps({"markets": {"A-1": {"close": NOW + 99999}}}))
    rows = [{"ts": NOW, "books": {"A-1": {"yes": [[0.4, 5]], "no": [[0.55, 5]]}}, "trades": []},
            {"ts": NOW + 60, "books": {"A-1": {"yes": [[0.41, 5]], "no": [[0.55, 5]]}}, "trades": [], "frame": {"A-1": 5}},
            {"ts": NOW + 120, "books": {"A-1": {"yes": [[0.42, 5]], "no": [[0.55, 5]]}}, "trades": []}]
    with gzip.open(d / "steps.jsonl.gz", "wt") as f:
        f.write("\n".join(json.dumps(r) for r in rows) + "\n")
    assert [s["ts"] for s in RP.episode_snapshots(d)[1]] == [NOW, NOW + 120]
    assert [s["ts"] for s in RP.episode_snapshots(d, frames=True)[1]] == [NOW, NOW + 60, NOW + 120]


def test_shipped_config_frames_the_two_metal_hourlies():
    from kc_helpers import cfg as load_cfg
    cf = load_cfg()["recorder"]["close_frames"]
    assert set(cf["series"]) == {"KXPLATINUMH", "KXPALLADIUMH"} and cf["offsets_min"] == [20, 10, 5]


# ---- the raise gate -----------------------------------------------------------------------------------------
def tickrow(i, rs, slow=True):
    r = {"ts": 1000 + i, "slow": slow}
    if rs is not None:
        r["rs"] = rs
    return r


def test_gate_needs_n_consecutive_clean_slow_ticks():
    ok = [tickrow(i, [180, 180, 0, 0, 90000]) for i in range(8)]
    assert G.verdict(ok)[0]
    assert not G.verdict(ok[:7])[0]                                              # too few
    assert not G.verdict(ok[:7] + [tickrow(9, [180, 170, 10, 0, 90000])])[0]     # a deadline skip in the window
    assert not G.verdict(ok[:7] + [tickrow(9, [180, 180, 0, 0, 100000])])[0]     # too slow
    assert not G.verdict(ok[:7] + [tickrow(9, [180, 180, 0, 5, 90000])])[0]      # errors
    assert G.verdict([tickrow(0, [180, 170, 10, 0, 90000])] + ok)[0]             # old failures fall out of the window
    assert G.verdict(ok + [tickrow(20, None, slow=False)])[0]                    # fast ticks / rows without rs are ignored


def test_slow_tick_row_carries_the_recorder_slot_measurements(tmp_path):
    import kc_helpers as K
    from engine.runner import run_tick
    root = K.make_root(tmp_path, [])
    snap = K.snap(K.NOW, [K.mkt("KXSIMPOL-26DEC01-A")])
    snap["stats"] = {"recorder_slots": {"targets": 12, "fetched": 11, "deadline_skipped": 1, "errors": 2}}
    snap["ms"] = 77777
    run_tick(root, tmp_path / "data", now=K.NOW, snapshot=snap, build_site=False, record=False)
    rows = [json.loads(ln) for ln in (tmp_path / "data" / "ticks.jsonl").read_text().splitlines()]
    assert rows[-1]["rs"] == [12, 11, 1, 2, 77777] and rows[-1]["slow"]


# ---- history-frame keep rule (ops/requests/P5-recorder-path-markets.md) ----------------------------------------------
def _fk(series="KXCOPPERHIGHM", days=10, **over):
    c = {"recorder": {"frame_keep_series": [series, "KXWTIMAX"], "frame_keep_days": days}}
    m = {"id": f"K:{series}-26DEC31-T5", "series": series, "status": "active", "yb": 0.18, "ya": 0.28,
         "close": NOW + 5 * 86400, "vol24": 0}
    m.update(over)
    return c, m


def test_frame_keep_rule_keeps_quoted_thin_rungs_near_close():
    c, m = _fk()
    assert R.frame_keeps(c, m, NOW)
    assert R.frame_keeps(c, dict(m, yb=None), NOW)                       # one quote side is enough
    assert R.frame_keeps(c, dict(m, close=NOW + 10 * 86400), NOW)        # boundary inclusive


def test_frame_keep_rule_rejects_the_rest():
    c, m = _fk()
    assert not R.frame_keeps(c, dict(m, yb=None, ya=None), NOW)          # no quote at all
    assert not R.frame_keeps(c, dict(m, close=NOW + 11 * 86400), NOW)    # too far from the close
    assert not R.frame_keeps(c, dict(m, close=NOW - 60), NOW)            # already closed
    assert not R.frame_keeps(c, dict(m, close=None), NOW)
    assert not R.frame_keeps(c, dict(m, status="closed"), NOW)
    assert not R.frame_keeps(c, dict(m, series="KXOTHER"), NOW)          # not a listed series
    assert not R.frame_keeps({"recorder": {}}, m, NOW)                   # no config: old behaviour
    assert not R.frame_keeps(_fk(days=0)[0], m, NOW)


def test_daily_and_weekly_gas_diesel_ladders_are_kept_whole():
    """ops/requests/P4-recorder-daily-gas-frames.md: an untraded wing of a fresh KXAAAGASD / KXDIESELD ladder is in the
    frame, so the usable-rung count of a study equals the live ladder's."""
    cfg_ = json.loads((pathlib.Path(__file__).resolve().parent.parent / "config" / "fund.json").read_text())
    for s in ("KXAAAGASD", "KXAAAGASW", "KXDIESELD", "KXDIESELW", "KXNATGASW", "KXNATGASMON"):
        c, m = _fk(series=s)
        c = {"recorder": cfg_["recorder"]}
        assert R.frame_keeps(c, dict(m, close=NOW + 3600, vol24=0), NOW), s
        assert not R.frame_keeps(c, dict(m, yb=None, ya=None, vol24=0), NOW), s       # still needs a quote side


def test_frame_keep_config_is_wired():
    cfg_ = json.loads((pathlib.Path(__file__).resolve().parent.parent / "config" / "fund.json").read_text())
    rc = cfg_["recorder"]
    assert len(rc["frame_keep_series"]) == len(set(rc["frame_keep_series"])) == 36 and rc["frame_keep_days"] == 10
    series = {s for v in cfg_["universe"]["series_by_pod"].values() for s in v}
    assert set(rc["frame_keep_series"]) <= series                        # every one is fetched by the engine at all


def test_history_frame_keeps_the_dark_path_rung_through_a_real_tick(tmp_path, monkeypatch):
    """End to end: a vol24 == 0 quoted P5 rung and a one-sided one reach data/snaps; an unlisted dark rung and a
    listed rung with no quote at all do not."""
    import kc_helpers as K
    from engine import fetch
    from engine.runner import run_tick
    from engine.store import Store
    dark = K.mkt("KXCOPPERHIGHM-26DEC31-T5P7", yb=0.18, ya=0.28)
    one_side = dict(K.mkt("KXCOPPERLOWM-26DEC31-T5P8", yb=0.03, ya=0.13), yb=None, nb=None)
    noquote = dict(K.mkt("KXWTIMAX-26DEC31-T99", yb=0.01, ya=0.02), yb=None, ya=None, nb=None, na=None)
    unlisted = K.mkt("KXZZZ-26DEC31-T1", yb=0.40, ya=0.42)
    traded = K.mkt("KXWTIMIN-26DEC31-T2", yb=0.40, ya=0.42)
    for m in (dark, one_side, noquote, unlisted):
        m["vol24"] = 0
    ms = [dark, one_side, noquote, unlisted, traded]
    monkeypatch.setattr(fetch, "live_snapshot", lambda *a, **k: dict(K.snap(K.NOW, ms), stats={"n": len(ms)}, ms=1000))
    root = K.make_root(tmp_path, [])
    run_tick(root, tmp_path / "data", now=K.NOW, http=lambda url: {}, build_site=False, record=True)
    frame = next((tmp_path / "data" / "snaps").rglob("*.json.gz"))
    ids = {m["id"] for m in Store.read_snapshot(frame)["markets"]}
    assert ids == {dark["id"], one_side["id"], traded["id"]}


def test_frame_keeps_per_series_horizon():
    """ops/requests/P7-recorder-kxndkoil.md: an annual ladder 62 days out with vol24 == 0 is kept by its own horizon."""
    m = {"id": "K:KXNDKOIL-27FEB26-T421.101", "series": "KXNDKOIL", "status": "active", "yb": 0.03, "ya": 0.04,
         "close": NOW + 62 * 86400, "vol24": 0}
    c = {"recorder": {"frame_keep_series": ["KXWTIMAX"], "frame_keep_days": 10,
                      "frame_keep_days_by_series": {"KXNDKOIL": 120}}}
    assert R.frame_keeps(c, m, NOW)
    assert R.frame_keeps(c, dict(m, close=NOW + 120 * 86400), NOW)            # boundary inclusive
    assert not R.frame_keeps(c, dict(m, close=NOW + 121 * 86400), NOW)
    assert not R.frame_keeps(c, dict(m, yb=None, ya=None), NOW)               # no quote at all
    assert not R.frame_keeps(c, dict(m, status="closed"), NOW)
    assert not R.frame_keeps(c, dict(m, close=NOW - 60), NOW)
    assert not R.frame_keeps(c, dict(m, series="KXOTHER"), NOW)               # not listed
    assert not R.frame_keeps({"recorder": {"frame_keep_series": ["KXNDKOIL"], "frame_keep_days": 10}}, m, NOW)   # old rule: too far
    assert not R.frame_keeps({"recorder": {"frame_keep_days_by_series": {"KXNDKOIL": 0}}}, m, NOW)
    # a series in both lists uses its own horizon
    both = {"recorder": {"frame_keep_series": ["KXNDKOIL"], "frame_keep_days": 10, "frame_keep_days_by_series": {"KXNDKOIL": 120}}}
    assert R.frame_keeps(both, m, NOW)
