"""scripts/backtest.py replays a seated bot with the params it runs LIVE (ops/requests P5-backtest-overrides, 2026-12-29).

Synthetic: a fake root in tmp_path holds fund/roster.json and pods/<POD>/overrides.json; the class is a tiny stand-in with
BANDS. Nothing under data/ is read."""
import json

import backtest as BT


class Bot:
    BANDS = {"min_edge": [0.03, 0.12], "size_usd": [0.0, 80.0]}
    PARAMS = {"min_edge": 0.06, "size_usd": 40.0}


def fake_root(tmp_path, roster, overrides=None):
    (tmp_path / "fund").mkdir()
    (tmp_path / "fund" / "roster.json").write_text(json.dumps({"bots": roster}))
    for pod, ov in (overrides or {}).items():
        (tmp_path / "pods" / pod).mkdir(parents=True)
        (tmp_path / "pods" / pod / "overrides.json").write_text(json.dumps(ov))
    return tmp_path


SEAT = {"id": "P5-02", "pod": "P5", "module": "strategies.p5_path.x"}


def test_override_is_read_for_a_seated_module(tmp_path):
    root = fake_root(tmp_path, [SEAT], {"P5": {"P5-02": {"params": {"min_edge": 0.075}, "why": "x"}}})
    params, note = BT.seated_params("strategies.p5_path.x", Bot, root)
    assert params == {"min_edge": 0.075}
    assert "seated P5-02" in note and "overrides.json" in note


def test_override_is_clamped_to_bands_and_undeclared_keys_are_ignored(tmp_path):
    root = fake_root(tmp_path, [SEAT], {"P5": {"P5-02": {"params": {"min_edge": 0.5, "nope": 1}}}})
    params, _ = BT.seated_params("strategies.p5_path.x", Bot, root)
    assert params == {"min_edge": 0.12}


def test_roster_params_are_the_base_and_overrides_win(tmp_path):
    seat = dict(SEAT, params={"min_edge": 0.05, "size_usd": 20.0})
    root = fake_root(tmp_path, [seat], {"P5": {"P5-02": {"params": {"min_edge": 0.07}}}})
    params, note = BT.seated_params("strategies.p5_path.x", Bot, root)
    assert params == {"min_edge": 0.07, "size_usd": 20.0}
    assert "roster + overrides.json" in note


def test_unseated_file_runs_defaults(tmp_path):
    root = fake_root(tmp_path, [SEAT], {"P5": {"P5-02": {"params": {"min_edge": 0.075}}}})
    params, note = BT.seated_params("strategies.p5_path.other", Bot, root)
    assert params is None and "not a seated bot" in note


def test_seated_without_params_or_overrides_runs_defaults(tmp_path):
    root = fake_root(tmp_path, [SEAT])
    params, note = BT.seated_params("strategies.p5_path.x", Bot, root)
    assert params is None and "no roster params, no overrides" in note


def test_two_seats_of_one_module_are_not_guessed(tmp_path):
    root = fake_root(tmp_path, [SEAT, dict(SEAT, id="P5-03")], {"P5": {"P5-02": {"params": {"min_edge": 0.075}}}})
    params, note = BT.seated_params("strategies.p5_path.x", Bot, root)
    assert params is None and "P5-02, P5-03" in note


def test_pause_only_override_changes_no_params(tmp_path):
    root = fake_root(tmp_path, [SEAT], {"P5": {"P5-02": {"pause": True}}})
    params, _ = BT.seated_params("strategies.p5_path.x", Bot, root)
    assert params is None


def test_unreadable_roster_falls_back_to_defaults(tmp_path):
    params, note = BT.seated_params("m", Bot, tmp_path)
    assert params is None and "not readable" in note
