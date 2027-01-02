"""scripts/size.py: the two-point bet, the plan rate (the pool's bound or the series' weaker rate), the three stakes
and which binds, the bot-ladder run, every PROBE branch, the book cut, the look parser and the seat line."""
import math
import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import size  # noqa: E402
from fund import risk as R  # noqa: E402

DAY = 86400.0
SPEC = {"series": ["KXA", "KXB"], "band": [10, 25], "side": "no", "h": [0.5, 1.5], "max_spread": 5.0}
POD = {"id": "P9", "capital": 100_000.0, "room": 5_000.0, "size_mult": 1.0}


def ev(i, series="KXA", net=14.0, stake=85.0, book=400.0, per_day=1):
    """Event i; `per_day` events share a close day."""
    close = 20_000 * DAY + (i // per_day) * DAY + 22 * 3600.0
    return {"series": series, "event": f"E{series}{i}", "close": close, "day": size.cell.day_of(close),
            "net": net, "stake": stake, "size": book, "rungs": 1}


def sample(n, lost, series="KXA", **kw):
    """n events, the first `lost` of them spread evenly as losers."""
    step = n // lost if lost else n + 1
    return [ev(i, series, net=(-85.0 if lost and i % step == 0 and i // step < lost else 14.0), **kw) for i in range(n)]


def test_wilson_upper_bounds():
    assert size.wilson_upper(0, 0) == 1.0
    z2 = size.Z90 ** 2
    assert size.wilson_upper(0, 79) == pytest.approx(z2 / (79 + z2))          # no loss seen is not a zero rate
    assert size.wilson_upper(5, 57) == pytest.approx(0.148, abs=0.002)
    assert size.wilson_upper(5, 57) > 5 / 57 and size.wilson_upper(6, 57) > size.wilson_upper(5, 57)
    assert size.wilson_upper(50, 500) < size.wilson_upper(5, 50)              # more events, tighter bound


def test_edge_and_kelly_by_hand():
    assert size.edge(0.10, 15.0, 85.0) == pytest.approx(0.9 * 15 - 0.1 * 85)              # +5.0c
    assert size.kelly(0.10, 15.0, 85.0, 85.0) == pytest.approx(0.9 - 0.1 / (15 / 85))     # lose the stake: p - q / b
    assert size.edge(0.15, 15.0, 85.0) == pytest.approx(0.0)
    assert size.kelly(0.15, 15.0, 85.0, 85.0) == 0.0 and size.kelly(0.30, 15.0, 85.0, 85.0) == 0.0
    # five nested rungs, one pays YES: the event loses a fifth of the stake, and Kelly is p / a - q / b
    assert size.edge(0.03, 2.5, 20.0) == pytest.approx(0.97 * 2.5 - 0.03 * 20.0)
    assert size.kelly(0.03, 2.5, 20.0, 97.5) == pytest.approx(min(1.0, 0.97 / (20 / 97.5) - 0.03 / (2.5 / 97.5)))
    assert size.kelly(0.1, 15.0, 85.0, 0.0) == 0.0 and size.kelly(0.1, 0.0, 85.0, 85.0) == 0.0


def test_ladder_run_is_deterministic_monotone_and_exact_at_the_ends():
    a = size.ladder_thresholds(0.10, 15.0, 85.0, 85.0, [1, 1, 2])
    assert a == size.ladder_thresholds(0.10, 15.0, 85.0, 85.0, [1, 1, 2]) and len(a) == size.PATHS and a == sorted(a)
    probs = [size.halve_prob(r, a) for r in (0.005, 0.02, 0.05, 0.10, 0.5)]
    assert probs == sorted(probs) and probs[0] == 0.0 and probs[-1] > 0.5
    r = size.ladder_ratio(a)
    assert size.halve_prob(r, a) <= size.LADDER_RISK < size.halve_prob(r * 1.5, a)
    # a bet that never loses is never halved; one that always loses is halved when one stake is the line
    never = size.ladder_thresholds(0.0, 15.0, 85.0, 85.0, [1])
    assert all(math.isinf(t) for t in never) and size.ladder_ratio(never) == 1.0
    always = size.ladder_thresholds(1.0, 15.0, 85.0, 85.0, [1])
    assert always[0] == pytest.approx(R.BOT_HALVE / size.LADDER_DAYS)          # 20 losses in a row: 0.5% a stake
    assert size.halve_prob(R.BOT_HALVE / size.LADDER_DAYS, always) == 1.0
    # a loss that costs a fifth of the stake lets the ladder carry five times the stake
    fifth = size.ladder_thresholds(1.0, 15.0, 17.0, 85.0, [1])
    assert fifth[0] == pytest.approx(5 * always[0])
    # a worse loss rate never lets the ladder carry more
    assert size.ladder_ratio(size.ladder_thresholds(0.14, 15.0, 85.0, 85.0, [1])) <= size.ladder_ratio(
        size.ladder_thresholds(0.06, 15.0, 85.0, 85.0, [1]))


def test_events_stake_size_and_filters():
    close = 20_000 * DAY
    rows = [{"id": "a", "yb": 0.14, "ya": 0.16, "pay": 0.0, "mult": 1.0, "ybs": 500.0, "yas": 40.0},
            {"id": "b", "yb": 0.20, "ya": 0.22, "pay": 0.0, "mult": 1.0, "ybs": 100.0, "yas": 40.0},
            {"id": "wide", "yb": 0.10, "ya": 0.20, "pay": 1.0, "mult": 1.0, "ybs": 9.0, "yas": 9.0},
            {"id": "out", "yb": 0.40, "ya": 0.42, "pay": 1.0, "mult": 1.0, "ybs": 9.0, "yas": 9.0}]
    got = size.events({("KXA", "E1"): {"ts": close - 3600, "close": close, "rows": rows}}, (10, 25), "no", 5.0)
    assert len(got) == 1 and got[0]["rungs"] == 2 and got[0]["size"] == 600.0
    fee = size.cell.fee_per_contract
    want = ((0.86 + fee(0.86)) + (0.80 + fee(0.80))) * 100 / 2
    assert got[0]["stake"] == pytest.approx(want) and got[0]["net"] == pytest.approx(100 - want)


def test_parse_look_reads_verdict_and_the_first_table_only():
    text = ("**Hold-out verdict: CONFIRMED out of sample: +8.25 a close day**\n"
            "| series | events | rungs | mean mid | YES hit | net / event | t | losing events | worst event | a | b |\n"
            "|---|---|---|---|---|---|---|---|---|---|---|\n"
            "| KXA | 69 | 78 | 15.7c | 0.06 | +6.42c | 2.04 | 5 | -91.6c | +3.78c | +8.99c |\n"
            "| KXB | 0 | 0 | n/a | n/a | n/a | n/a | 0 | n/a | n/a | n/a |\n"
            "## placebo\n| KXA | 1 | 1 | 15.7c | 0.06 | +1.00c | 2.04 | 1 | -91.6c | +3.78c | +8.99c |\n")
    got = size.parse_look(text)
    assert got["verdict"] == "CONFIRMED"
    assert got["rows"]["KXA"] == {"events": 69, "lost": 5, "net": 6.42}
    assert got["rows"]["KXB"] == {"events": 0, "lost": 0, "net": None}
    assert size.parse_look("**Hold-out verdict: NOT CONFIRMED: +2.25**")["verdict"] == "NOT CONFIRMED"
    assert size.parse_look("")["verdict"] is None


def test_parse_look_on_the_filed_result():
    p = ROOT / "research" / "holdout" / "results" / "HO-FUND-005.md"
    if not p.exists():
        pytest.skip("no filed look")
    got = size.parse_look(p.read_text(encoding="utf-8"))
    assert got["verdict"] == "CONFIRMED"
    assert got["rows"]["KXGOLDD"]["events"] == 36 and got["rows"]["KXGOLDD"]["lost"] == 0
    assert sum(r["events"] for r in got["rows"].values()) == 267 and sum(r["lost"] for r in got["rows"].values()) == 18


def test_a_series_that_has_not_lost_gets_the_pools_bound_and_no_better():
    ins_a, ins_b = sample(60, 0, "KXA"), sample(140, 14, "KXB")
    oos = {"KXA": {"events": 80, "lost": 0, "net": 14.0}, "KXB": {"events": 180, "lost": 14, "net": 6.0}}
    c = size.card(SPEC, ["KXA"], ins_a, oos, "CONFIRMED", [], POD, 10_000.0, pool_ins=ins_a + ins_b)
    u_pool = max(size.wilson_upper(14, 200), size.wilson_upper(14, 260))
    assert c["q_plan"] == pytest.approx(u_pool) and c["weaker"] == "the pool's bound"
    assert c["q_pool"] == 0.0 and c["edge_pool"] == pytest.approx(14.0)        # the optimistic line is printed apart
    assert c["win"] == 14.0 and c["loss"] == 85.0 and c["loss_n"] == 14        # the pool's losses set the loss
    assert c["probe"] is None and 0 < c["edge_plan"] < c["edge_pool"]
    # asking for the good series alone cannot beat asking for the pool
    whole = size.card(SPEC, ["KXA", "KXB"], ins_a + ins_b, oos, "CONFIRMED", [], POD, 10_000.0)
    assert c["q_plan"] <= whole["q_plan"] + 1e-12 and whole["q_plan"] >= u_pool


def test_a_series_worse_than_the_pool_is_planned_at_its_own_weaker_rate():
    ins_a, ins_b = sample(60, 0, "KXA"), sample(50, 10, "KXB")                 # KXB loses 20% in sample
    oos = {"KXA": {"events": 300, "lost": 6, "net": 14.0}, "KXB": {"events": 50, "lost": 2, "net": 6.0}}
    c = size.card(SPEC, ["KXB"], ins_b, oos, "CONFIRMED", [], POD, 10_000.0, pool_ins=ins_a + ins_b)
    assert c["q_plan"] == pytest.approx(0.20) and "in-sample rate" in c["weaker"]
    assert c["probe"] and "break-even" in c["probe"] and c["binds"] == "probe" and c["stake"] == size.PROBE_USD


def test_a_lost_event_costs_what_the_pools_lost_events_cost():
    ins = sample(200, 4)
    for e in ins:
        if e["net"] < 0:
            e["net"] = -20.0                                                   # nested rungs: one of five paid YES
    oos = {"KXA": {"events": 200, "lost": 4, "net": 2.0}}
    # default: a file takes the rungs nearest the money and loses the whole stake
    c = size.card(SPEC, ["KXA"], ins, oos, "CONFIRMED", [], POD, 10_000.0)
    assert c["loss"] == 85.0 and c["loss_measured"] == 20.0 and c["q_even"] == pytest.approx(14.0 / 99.0)
    assert "counted at the whole stake" in size.markdown(dict(c, look="X"))
    # --even-spread: the look's own scoring, for a file that buys every rung of the band
    e = size.card(SPEC, ["KXA"], ins, oos, "CONFIRMED", [], POD, 10_000.0, even_spread=True)
    assert e["loss"] == 20.0 and e["q_even"] == pytest.approx(14.0 / 34.0)
    assert e["edge_plan"] == pytest.approx((1 - e["q_plan"]) * 14.0 - e["q_plan"] * 20.0)
    assert e["edge_plan"] > c["edge_plan"] and e["stakes"]["ladder"] > c["stakes"]["ladder"]
    assert "--even-spread" in size.markdown(dict(e, look="X"))
    none_lost = size.card(SPEC, ["KXA"], sample(200, 0), oos, "CONFIRMED", [], POD, 10_000.0, even_spread=True)
    assert none_lost["loss"] == 85.0 and none_lost["loss_n"] == 0              # no loss seen: the whole stake


def test_probe_when_not_confirmed_or_too_few_events():
    ins = sample(100, 6)
    oos = {"KXA": {"events": 100, "lost": 6, "net": 8.0}}
    for verdict in ("NOT CONFIRMED", "REJECTED", None):
        c = size.card(SPEC, ["KXA"], ins, oos, verdict, [], POD, 10_000.0)
        assert c["binds"] == "probe" and c["stake"] == size.PROBE_USD and "no out-of-sample result" in c["probe"]
    few = size.card(SPEC, ["KXA"], sample(10, 0), oos, "CONFIRMED", [], POD, 10_000.0)
    assert few["binds"] == "probe" and "in-sample events" in few["probe"]
    none = size.card(SPEC, ["KXA"], [], oos, "CONFIRMED", [], POD, 10_000.0)
    assert none["binds"] == "probe" and none["stake"] == size.PROBE_USD
    assert "PROBE ONLY" in size.markdown(dict(none, look="HO-X"))


def test_the_smallest_stake_is_the_card_and_is_named():
    ins = sample(200, 12)
    oos = {"KXA": {"events": 250, "lost": 15, "net": 8.0}}
    small = size.card(SPEC, ["KXA"], ins, oos, "CONFIRMED", [], POD, 1_250.0)
    assert small["probe"] is None and small["binds"] == "ladder"
    assert small["stake"] == math.floor(small["ladder_ratio"] * 1_250.0)
    assert small["p_halve"] <= size.LADDER_RISK
    big = size.card(SPEC, ["KXA"], ins, oos, "CONFIRMED", [], POD, 30_000.0)
    assert big["binds"] == "locked" and big["stake"] == R.MAX_MARKET_LOSS_FRAC * POD["capital"]
    amber = size.card(SPEC, ["KXA"], ins, oos, "CONFIRMED", [], dict(POD, size_mult=0.5), 30_000.0)
    assert amber["stake"] == big["stake"] / 2
    near_line = size.card(SPEC, ["KXA"], ins, oos, "CONFIRMED", [], dict(POD, room=600.0), 30_000.0)
    assert near_line["stake"] == math.floor(R.SUBJECT_ROOM_FRAC * 600.0)       # the room shrinks the subject limit
    two = sample(200, 12, per_day=2)                                           # two events a day are one subject
    assert size.card(SPEC, ["KXA"], two, oos, "CONFIRMED", [], dict(POD, room=600.0), 30_000.0)["stake"] == math.floor(
        R.SUBJECT_ROOM_FRAC * 600.0 / 2)
    # the allocation table: more capital never buys a smaller stake, and a Rookie holds half
    stakes = [r["stake"] for r in small["allocs"] if r["label"].startswith("after")]
    assert stakes == sorted(stakes)
    assert small["allocs"][0]["capital"] == size.ALLOCS[0] * R.ROOKIE_ALLOC_MULT


def test_the_book_caps_the_money_not_the_stake():
    ins = sample(200, 12)
    oos = {"KXA": {"events": 250, "lost": 15, "net": 8.0}}
    rec = [ev(0, book=42.0), ev(1, net=-85.0, book=0.26), ev(2, book=5000.0)]
    c = size.card(SPEC, ["KXA"], ins, oos, "CONFIRMED", rec, POD, 10_000.0, fill_frac=0.5)
    want = math.floor(c["stake"] * 100 / 85.0 + 1e-9)
    assert [r["got"] for r in c["rec_rows"]] == [21, 0, want]                  # half the book; nothing on a thin one
    assert c["money"]["contracts"] == pytest.approx((21 + 0 + want) / 3)
    no_book = size.card(SPEC, ["KXA"], ins, oos, "CONFIRMED", [], POD, 10_000.0)
    assert no_book["money"]["contracts"] == want and no_book["stake"] == c["stake"]
    assert c["money"]["week_pool"] > c["money"]["week_plan"] > 0
    md = size.markdown(dict(c, look="HO-X"))
    assert "1 of 3 events had no contract to take (1 of them lost)" in md and "The card:" in md


def test_the_seat_line_compares_cap_capital_and_bands():
    ins = sample(200, 12)
    oos = {"KXA": {"events": 250, "lost": 15, "net": 8.0}}
    seat = {"bot": "P9-01", "capital": 1_250.0, "alloc_req": 2_500.0, "rookie": True, "cap": 100.0, "band_top": 200.0}
    c = size.card(SPEC, ["KXA"], ins, oos, "CONFIRMED", [], POD, 1_250.0, seat=seat)
    md = size.markdown(dict(c, look="HO-X"))
    assert "P9-01 is seated at $100 an event on $1,250 (Rookie: half of $2,500)" in md
    assert size.halve_prob(100.0 / 1_250.0, c["thr"]) > c["p_halve"]           # over the card: more paths halved
    tight = dict(seat, cap=10.0, band_top=12.0)
    md2 = size.markdown(dict(size.card(SPEC, ["KXA"], ins, oos, "CONFIRMED", [], POD, 1_250.0, seat=tight), look="X"))
    assert "a mutant with wider caps" in md2
    assert size.seat_of("NO-SUCH-BOT") is None


def test_same_inputs_same_card_and_no_hold_out_reader():
    ins = sample(120, 8)
    oos = {"KXA": {"events": 150, "lost": 9, "net": 8.0}}
    a = size.markdown(dict(size.card(SPEC, ["KXA"], ins, oos, "CONFIRMED", [], POD, 5_000.0), look="X"))
    b = size.markdown(dict(size.card(SPEC, ["KXA"], ins, oos, "CONFIRMED", [], POD, 5_000.0), look="X"))
    assert a == b
    src = (ROOT / "scripts" / "size.py").read_text(encoding="utf-8")
    assert "set_holdout" not in src and 'holdout="' not in src and "holdout='" not in src
    assert "BOT_HALVE =" not in src and "MAX_MARKET_LOSS_FRAC =" not in src    # locked values are read, never set


def test_main_refuses_a_look_that_is_not_a_cell_or_a_series_outside_it(capsys):
    if not (ROOT / "research" / "holdout" / "prereg" / "HO-FUND-004.json").exists():
        pytest.skip("no registrations")
    with pytest.raises(SystemExit):
        size.main(["--look", "HO-FUND-004", "--pod", "P3", "--no-write"])
    with pytest.raises(SystemExit):
        size.main(["--look", "HO-FUND-005", "--series", "KXNATGASD", "--pod", "P3", "--no-write"])
    assert "not in the registration" in capsys.readouterr().err
