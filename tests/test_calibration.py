"""scripts/calibration.py: fee-net arithmetic, no look-ahead, one observation per bucket, event clustering."""
import gzip
import json
import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "scripts"))
import calibration as cal  # noqa: E402

CLOSE = 1_000_000.0


def mkt(mid, event="E1", yb=0.38, ya=0.40, series="KXTEST", close=CLOSE, **kw):
    return {"id": mid, "event": event, "series": series, "close": close, "yb": yb, "ya": ya,
            "fee": ["k", 1.0, 0], **kw}


def write_data(tmp_path, frames, settled):
    """frames: [(hours before CLOSE, [markets])]."""
    d = tmp_path / "data"
    (d / "meta").mkdir(parents=True)
    (d / "snaps" / "2026-12-21").mkdir(parents=True)
    (d / "meta" / "settled.json").write_text(json.dumps(settled))
    for i, (hours, markets) in enumerate(frames):
        with gzip.open(d / "snaps" / "2026-12-21" / f"{i:04d}.json.gz", "wt") as fh:
            json.dump({"ts": CLOSE - hours * 3600, "ok": True, "markets": markets}, fh)
    return d


def test_fee_net_yes_and_no_taker():
    o = cal.observe(mkt("A", yb=0.38, ya=0.40, na=0.63), 1.0)
    assert cal.fee_per_contract(0.40) == pytest.approx(0.0168)        # ceil(168 cents) on 100
    assert o["yes_net"] == pytest.approx((1 - 0.40 - 0.0168) * 100)
    # fee(0.63) on 100 = ceil(0.07*100*0.63*0.37 = 1.6317) = $1.64
    assert o["no_net"] == pytest.approx((0 - 0.63 - 0.0164) * 100)
    assert o["mid"] == pytest.approx(39.0) and o["spread"] == pytest.approx(2.0)
    assert o["cal"] == pytest.approx(61.0)


def test_missing_na_is_derived_from_yb_and_fee_multiplier_applies():
    m = mkt("A", yb=0.38, ya=0.40, na=None)
    m["fee"] = ["k", 0.5, 0]
    o = cal.observe(m, 0.0)
    # na = 0.62: ceil(0.5*0.07*100*0.62*0.38 = 0.8246) = $0.83;  ya = 0.40: $0.84
    assert o["no_net"] == pytest.approx((1 - 0.62 - 0.0083) * 100)
    assert o["yes_net"] == pytest.approx((0 - 0.40 - 0.0084) * 100)


def test_frames_at_or_after_close_or_settle_are_never_used(tmp_path):
    settle = CLOSE - 3 * 3600                                          # settled early, 3h before close
    frames = [(10.0, [mkt("A")]), (3.0, [mkt("A", yb=0.90, ya=0.92)]), (1.0, [mkt("A", yb=0.95, ya=0.97)]),
              (0.0, [mkt("B")]), (-1.0, [mkt("B")])]
    d = write_data(tmp_path, frames, {"A": [1.0, settle], "B": [1.0, CLOSE + 100]})
    obs, info = cal.build_observations(d)
    assert [(o["id"], o["horizon"], o["ts"]) for o in obs] == [("A", "6-24h", CLOSE - 10 * 3600)]
    assert info["dropped"]["markets_without_pre_close_frame"] == 1


def test_one_observation_per_market_per_horizon_nearest_target(tmp_path):
    frames = [(h, [mkt("A", yb=yb, ya=yb + 0.02)]) for h, yb in
              ((5.5, 0.10), (4.2, 0.20), (2.5, 0.30), (1.9, 0.40), (0.9, 0.50), (0.2, 0.60))]
    obs, _ = cal.build_observations(write_data(tmp_path, frames, {"A": [0.0, CLOSE + 1]}))
    got = {o["horizon"]: o["mid"] for o in obs}
    assert len(obs) == 2
    assert got == {"2-6h": pytest.approx(21.0), "0-2h": pytest.approx(51.0)}


def test_one_sided_quotes_dropped_and_counted_unsettled_and_non_binary_excluded(tmp_path):
    frames = [(1.0, [mkt("OK"), mkt("ONE", yb=None), mkt("CROSS", yb=0.5, ya=0.5), mkt("OPEN"), mkt("SCALAR")])]
    settled = {"OK": [1.0, CLOSE + 1], "ONE": [1.0, CLOSE + 1], "CROSS": [0.0, CLOSE + 1],
               "SCALAR": [0.5, CLOSE + 1]}
    obs, info = cal.build_observations(write_data(tmp_path, frames, settled))
    assert [o["id"] for o in obs] == ["OK"]
    assert info["dropped"]["one_sided_or_missing_quote"] == 2
    assert info["dropped"]["non_binary_outcomes"] == 1 and info["settled_markets"] == 3


def test_price_bucket_edges():
    assert cal.price_of((0.09 + 0.11) / 2 * 100) == "10-25"
    assert cal.price_of(9.5) == "0-10" and cal.price_of(90.0) == "90-100" and cal.price_of(99.5) == "90-100"


def test_cluster_se_uses_events_not_observations():
    mean, se, t, n, _ = cal.cluster_stats([("E1", 10.0), ("E1", -4.0)])
    assert n == 1 and se is None and t is None and mean == pytest.approx(3.0)
    # E1 mean 3 (3 obs), E2 mean 7: event mean 5, sd = sqrt(8), se = 2
    mean, se, t, n, _ = cal.cluster_stats([("E1", 3.0), ("E1", 2.0), ("E1", 4.0), ("E2", 7.0)])
    assert (n, mean, se, t) == (2, pytest.approx(5.0), pytest.approx(2.0), pytest.approx(2.5))


def test_two_rungs_of_one_event_are_one_cluster(tmp_path):
    frames = [(1.0, [mkt("A"), mkt("B")])]
    res = cal.scan(write_data(tmp_path, frames, {"A": [1.0, CLOSE + 1], "B": [0.0, CLOSE + 1]}))
    total = [c for c in res["cells"] if c["series"] == "ALL" and c["horizon"] == "ALL"][0]
    assert total["n_obs"] == 2 and total["n_events"] == 1 and total["yes_net_se"] is None


def _rows(n_events, win_every=1):
    return [dict(cal.observe(mkt(f"M{i}"), 0.0 if win_every and i % win_every == 0 and win_every > 1 else 1.0),
                 event=f"E{i}") for i in range(n_events)]


def test_verdicts():
    def cell(rows):
        return cal.make_cell("S", "0-2h", "25-50", rows)

    few, good = cell(_rows(9, 10)), cell(_rows(40, 10))
    cal.add_verdicts([few, good], min_events=10)
    assert few["verdict_yes"] == few["verdict_no"] == "insufficient"
    assert good["verdict_yes"] == "candidate" and good["verdict_no"] == "no edge"
    assert not good["yes_no_losing_event"]


def test_identical_outcomes_give_no_t_stat_and_no_candidate():
    c = cal.make_cell("S", "0-2h", "25-50", _rows(12, 0))
    cal.add_verdicts([c], min_events=10)
    assert c["yes_net_t"] is None and c["verdict_yes"] == "no edge" and c["yes_no_losing_event"]


def test_bonferroni_threshold_floor_and_growth():
    assert cal.inv_norm(0.975) == pytest.approx(1.959964, abs=1e-5)
    assert cal.inv_norm(0.001) == pytest.approx(-3.090232, abs=1e-5)
    assert cal.threshold(0) == cal.threshold(1) == 2.0
    assert cal.threshold(10) == pytest.approx(2.807034, abs=1e-5)
    assert 2.0 <= cal.threshold(10) < cal.threshold(100) < cal.threshold(1000)


def test_series_prefix_and_written_outputs(tmp_path, capsys):
    frames = [(1.0, [mkt("A", series="KXGOLD"), mkt("B", series="KXWTI")])]
    d = write_data(tmp_path, frames, {"A": [1.0, CLOSE + 1], "B": [1.0, CLOSE + 1]})
    out = tmp_path / "out"
    assert cal.main(["--data", str(d), "--out", str(out), "--series", "KXG"]) == 0
    res = json.loads((out / "latest.json").read_text())
    assert {c["series"] for c in res["cells"]} == {"ALL", "KXGOLD"} and res["meta"]["observations"] == 1
    assert "ONE bet" in (out / "latest.md").read_text()
    capsys.readouterr()


@pytest.mark.parametrize("settled", [{}, None])
def test_empty_or_missing_settled_exits_cleanly(tmp_path, capsys, settled):
    d = write_data(tmp_path, [(1.0, [mkt("A")])], {})
    if settled is None:
        (d / "meta" / "settled.json").unlink()
    out = tmp_path / "out"
    assert cal.main(["--data", str(d), "--out", str(out)]) == 0
    assert "no settled markets" in capsys.readouterr().out
    res = json.loads((out / "latest.json").read_text())
    assert res["cells"] == [] and res["meta"]["observations"] == 0
    assert "nothing to report" in (out / "latest.md").read_text()


def test_no_losing_event_is_unproven_never_candidate():
    # 12 events, all won, bought at different asks: a huge t-stat and not one loss
    rows = [dict(cal.observe(mkt(f"M{i}", yb=0.88 + 0.005 * (i % 4), ya=0.90 + 0.005 * (i % 4)), 1.0), event=f"E{i}")
            for i in range(12)]
    c = cal.make_cell("S", "0-2h", "75-90", rows)
    _, z = cal.add_verdicts([c], min_events=10)
    assert c["yes_net_t"] > z and c["yes_no_losing_event"] and c["verdict_yes"] == "unproven"


def test_two_sided_frame_preferred_over_a_nearer_one_sided_frame(tmp_path):
    # bucket 0-2h, target 1 h: the frame at 1.0 h has no ask, the frame at 1.6 h is two-sided
    frames = [(1.6, [mkt("A", yb=0.90, ya=0.93)]), (1.0, [mkt("A", yb=0.97, ya=None)]),
              (1.0, [mkt("B", yb=None, ya=0.02)])]
    obs, info = cal.build_observations(write_data(tmp_path, frames, {"A": [1.0, CLOSE + 1], "B": [0.0, CLOSE + 1]}))
    assert [(o["id"], round(o["mid"], 1)) for o in obs] == [("A", 91.5)]
    assert info["dropped"]["one_sided_or_missing_quote"] == 1          # B: no two-sided frame in the bucket


def test_low_outcome_coverage_means_selected_sample_and_no_candidate(tmp_path):
    # 40 events with a real YES edge, but 60 more closed recorded markets have no outcome: coverage 40%
    ms = [mkt(f"M{i}", event=f"E{i}") for i in range(40)] + [mkt(f"U{i}", event=f"X{i}") for i in range(60)]
    settled = {f"M{i}": [0.0 if i % 10 == 0 else 1.0, CLOSE + 1] for i in range(40)}
    frames = [(1.0, ms), (-1.0, [mkt("LATER", close=CLOSE + 9e6)])]          # a later frame: the markets have closed
    res = cal.scan(write_data(tmp_path, frames, settled))
    assert res["meta"]["outcome_coverage"] == pytest.approx(0.4) and res["meta"]["selected_sample"]
    assert not [c for c in res["cells"] if "candidate" in (c["verdict_yes"], c["verdict_no"])]
    assert [c for c in res["cells"] if c["verdict_yes"] == "unproven"]
    # with every closed market labelled the same cell is a candidate
    full = dict(settled, **{f"U{i}": [0.0 if i % 10 == 0 else 1.0, CLOSE + 1] for i in range(60)})
    res = cal.scan(write_data(tmp_path / "b", frames, full))
    assert res["meta"]["outcome_coverage"] == 1.0 and not res["meta"]["selected_sample"]
    assert [c for c in res["cells"] if c["verdict_yes"] == "candidate"]
