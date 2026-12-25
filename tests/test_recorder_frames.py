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
