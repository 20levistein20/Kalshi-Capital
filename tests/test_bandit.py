"""scripts/bandit.py: the reward counts only settled trades (ops/requests/HoR-bandit-unsettled-reward.md)."""
import json
import sys
import pathlib

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "scripts"))
import bandit  # noqa: E402

MID = "K:KXGOLDD-26DEC2117-T3618"


def fill(bot, inst, side, qty, px, fee=0.0, tag="x", ts=1.0):
    return {"ts": ts, "bot": bot, "inst": inst, "side": side, "qty": qty, "px": px, "fee": fee, "tag": tag}


def held_wrong(bot="B1", mid=MID, tag="ladder"):
    """Bought NO at 0.25 x 100 (fee 1), a code exit sold at 0.49 (fee 1): booked +23."""
    return [fill(bot, mid + ":N", "buy", 100, 0.25, 1.0, "fade"),
            fill(bot, mid + ":N", "sell", 100, 0.49, 1.0, tag)]


def test_code_closed_position_is_remarked_at_the_settled_side():
    f = held_wrong()
    r = bandit.settle_bot(f, {MID: [1.0, 5.0]})                  # YES settled: the held NO was worth 0
    assert r["n_settled"] == 1 and r["n_remarked"] == 1
    assert r["settled_pnl_actual"] == pytest.approx(22.0)         # (0.49-0.25)*100 - 2 fees
    assert r["settled_pnl"] == pytest.approx(-26.0)               # 100*(0-0.25) - 1 buy fee
    r2 = bandit.settle_bot(f, {MID: [0.0, 5.0]})                  # NO settled: the code exit gave up value
    assert r2["settled_pnl"] == pytest.approx(74.0)               # 100*(1-0.25) - 1


def test_code_closed_in_unsettled_market_is_excluded():
    r = bandit.settle_bot(held_wrong(), {})
    assert r["n_settled"] == 0 and r["n_unsettled_closed"] == 1 and r["settled_pnl"] == 0.0


def test_bots_own_exit_keeps_realised_pnl_once_settled_and_open_positions_never_count():
    f = held_wrong(tag="edge gone") + [fill("B1", "K:OPEN:Y", "buy", 10, 0.5, 0.1)]
    r = bandit.settle_bot(f, {MID: [1.0, 5.0], "K:OPEN": [1.0, 5.0]})
    assert r["n_settled"] == 1 and r["n_remarked"] == 0 and r["n_open"] == 1
    assert r["settled_pnl"] == pytest.approx(22.0)


def test_held_to_settlement_uses_booked_pnl_and_perps_are_ignored():
    f = [fill("B1", "K:M1:Y", "buy", 10, 0.4, 0.2), fill("B1", "K:M1:Y", "settle", 10, 1.0, 0.0, "settlement"),
         {"ts": 1, "bot": "B1", "inst": "P:KXWTIFUTURE", "side": "buy", "qty": 5, "px": 0.8, "fee": 0.1, "perp": 1}]
    r = bandit.settle_bot(f, {"K:M1": [1.0, 5.0]})
    assert r["n_settled"] == 1 and r["settled_pnl"] == pytest.approx(5.8) and r["n_perp_fills"] == 1


def test_partial_voluntary_sell_then_code_exit_remarks_only_the_code_lot():
    f = [fill("B1", MID + ":N", "buy", 100, 0.20), fill("B1", MID + ":N", "sell", 40, 0.30, tag="converged"),
         fill("B1", MID + ":N", "sell", 60, 0.50, tag="retired-by-pm")]
    r = bandit.settle_bot(f, {MID: [1.0, 5.0]})
    assert r["settled_pnl"] == pytest.approx(40 * 0.10 + 60 * (0 - 0.20))


def _pos(day, pnl, booked=None):
    return {"tok": "K:X:Y", "status": "settle", "counted": True, "day": day, "pnl_settled": pnl,
            "pnl_booked": pnl if booked is None else booked}


def _row(bid, pnl, settled, n, cap=1000.0, positions=None):
    return {"id": bid, "pnl": pnl, "cap": cap, "settled_pnl": settled, "settled_pnl_actual": settled, "n_settled": n,
            "positions": positions or []}


def test_nested_rungs_and_many_bots_on_one_close_day_are_one_observation_and_leave_the_prior():
    """The bug: 5 settled trades made a bot one win, and nested rungs of ONE close are 5 trades."""
    rungs = [_pos("2026-12-21", 60.0) for _ in range(5)]
    arm = bandit.arm_reward([_row("B1", 300.0, 300.0, 5, positions=rungs),
                             _row("B2", 300.0, 300.0, 5, positions=list(rungs))])
    assert (arm["a"], arm["b"]) == (1.0, 1.0)
    assert arm["live"]["close_days"] == 1 and arm["live"]["moved"] is False and arm["pnl_per_10k_settled"] is None
    assert arm["pnl_per_10k"] == 3000.0 and arm["bots"] == ["B1", "B2"]
    assert "unproven" in arm["excluded"]["B1"] and "1 close day" in arm["excluded"]["B1"]
    assert arm["days"]["2026-12-21"]["positions"] == 10 and arm["days"]["2026-12-21"]["bots"] == ["B1", "B2"]


def test_three_close_days_move_the_arm_one_observation_a_day_pooled_over_bots():
    days = ["2026-12-21", "2026-12-22", "2026-12-23"]
    win = [_pos(d, 40.0) for d in days]                           # +$40 a day on $1,000: +400 per $10k, r = 1
    arm = bandit.arm_reward([_row("B1", 120.0, 120.0, 3, positions=win), _row("B2", 0.0, 0.0, 0)])
    assert (arm["a"], arm["b"]) == (4.0, 1.0) and arm["n_eligible"] == 3
    assert arm["pnl_per_10k_settled"] == 400.0 and list(arm["excluded"]) == ["B2"]
    lose = [_pos(d, -40.0) for d in days]
    assert (bandit.arm_reward([_row("B1", -120.0, -120.0, 3, positions=lose)])["a"],
            bandit.arm_reward([_row("B1", -120.0, -120.0, 3, positions=lose)])["b"]) == (1.0, 4.0)
    # two bots on the same three days: still three observations, the day's P&L over both allocations
    both = bandit.arm_reward([_row("B1", 120.0, 120.0, 3, positions=win),
                              _row("B2", -120.0, -120.0, 3, positions=lose)])
    assert (both["a"], both["b"]) == (2.5, 2.5) and both["days"]["2026-12-22"]["per_10k"] == 0.0


def test_live_weight_is_capped_and_booked_pnl_is_shown_next_to_the_remark():
    pos = [_pos(f"2026-11-{d:02d}", 40.0, booked=-10.0) for d in range(1, 31)]      # 30 winning days
    arm = bandit.arm_reward([_row("B1", 1200.0, 1200.0, 30, positions=pos)])
    assert arm["a"] == pytest.approx(1.0 + bandit.LIVE_W_MAX) and arm["b"] == pytest.approx(1.0)
    assert arm["live"]["weight"] == bandit.LIVE_W_MAX
    assert arm["live"]["settled_pnl"] == 1200.0 and arm["live"]["booked_pnl"] == -300.0
    assert arm["days"]["2026-11-01"]["booked"] == -10.0


def _hist(file, days, t, fresh=True, group=None, ran=1.0):
    return {"file": file, "group": group or file, "days": days, "t": t, "net": 0.0, "ran": ran, "fresh": fresh}


def test_history_replays_move_an_arm_one_per_group_and_only_fresh_long_ones():
    hs = [_hist("gold", 69, -2.0), _hist("gold_m1", 47, 3.0, group="gold"),        # the sibling with fewer days: out
          _hist("copper", 17, -4.0), _hist("old", 40, 4.0, fresh=False)]
    arm = bandit.arm_reward([], history=hs)
    assert arm["a"] == pytest.approx(1.0 + 2.0 * 0.25) and arm["b"] == pytest.approx(1.0 + 2.0 * 0.75)
    why = {h["file"]: (h["counted"], h["why"]) for h in arm["history"]["replays"]}
    assert why["gold"] == (True, None) and why["gold_m1"][0] is False and "sibling" in why["gold_m1"][1]
    assert "under 20" in why["copper"][1] and "re-run" in why["old"][1]
    many = bandit.arm_reward([], history=[_hist(f"f{i}", 30, 4.0) for i in range(5)])   # 5 groups: capped at 6
    assert many["a"] == pytest.approx(1.0 + bandit.HIST_W_MAX) and many["b"] == pytest.approx(1.0)


def test_settle_bot_files_each_counted_position_under_its_settle_day():
    f = held_wrong() + [fill("B1", "K:M2:Y", "buy", 10, 0.4), fill("B1", "K:M2:Y", "settle", 10, 1.0, 0.0, "settlement", ts=1798000000.0)]
    r = bandit.settle_bot(f, {MID: [1.0, 1797900000.0]})
    d = {p["tok"]: p["day"] for p in r["positions"]}
    assert d[MID + ":N"] == "2026-12-22" and d["K:M2:Y"] == "2026-12-23"       # no result row: the settle fill's day


def test_history_evidence_maps_files_to_families(tmp_path):
    bt, st = tmp_path / "research" / "backtests", tmp_path / "strategies"
    bt.mkdir(parents=True)
    st.mkdir()
    (st / "lone.py").write_text('"""Tests OVERREACT-812 on candles."""\n')

    def rec(stem, n, t, fresh=True, file=""):
        h = {"by_event": {"days": {"n": n, "t": t, "net": 1.0}}}
        if fresh:
            h["cull_rule"] = {"off_in_replay": True}
        (bt / f"{stem}.json").write_text(json.dumps({"file": file, "ran": 5.0, "modes": {"history": h}}))

    rec("p6_gold_ladder_fair", 69, -2.14)
    rec("p6_gold_ladder_fair_m1", 47, -1.19, fresh=False)
    rec("lone", 30, 1.0, file="strategies/lone.py")
    rec("nobody", 30, 1.0)                                         # no seat, no parent, no idea in a source: skipped
    (bt / "nohist.json").write_text(json.dumps({"modes": {"sim": {}}}))
    ev = bandit.history_evidence(tmp_path, [{"id": "P6-01", "idea": "LADDERFAIR-601", "module": "strategies.p6_metals.p6_gold_ladder_fair"}])
    assert sorted(ev) == ["ladderfair", "overreact"]
    lf = {h["file"]: h for h in ev["ladderfair"]}
    assert lf["p6_gold_ladder_fair"]["fresh"] and lf["p6_gold_ladder_fair"]["days"] == 69
    assert lf["p6_gold_ladder_fair_m1"]["group"] == "p6_gold_ladder_fair" and not lf["p6_gold_ladder_fair_m1"]["fresh"]
    assert ev["overreact"][0]["file"] == "lone"


def test_family_of_parsing(tmp_path):
    ideas = tmp_path / "research" / "ideas"
    ideas.mkdir(parents=True)
    (ideas / "ZZ-001.md").write_text("---\nid: ZZ-001\nfamily: Overreact  # note\n---\nbody\n")
    assert bandit.family_of("ZZ-001", tmp_path) == "overreact"
    assert bandit.family_of("SPREADMR-207", tmp_path) == "spreadmr"   # no file: prefix of the id
    assert bandit.family_of(None, tmp_path) is None


def test_update_end_to_end_on_synthetic_ledger(tmp_path):
    root, data = tmp_path / "root", tmp_path / "data"
    for d in (root / "research" / "ideas", data / "accounts", data / "fills", data / "meta", data / "fund"):
        d.mkdir(parents=True)
    (root / "research" / "ideas" / "OVERREACT-1.md").write_text("---\nfamily: overreact\n---\n")
    (root / "research" / "bandit.json").write_text(json.dumps({"arms": {"overreact": {"a": 3.0, "b": 1.0}}}))
    acct = {"bot": "B1", "cash": 0.0, "start": 1000.0, "flows": -22.0, "alloc": 1000.0, "pos": {}}
    (data / "accounts" / "B1.json").write_text(json.dumps(acct))
    (data / "fund" / "graveyard.json").write_text(json.dumps({"bots": [{"id": "B1", "pnl": 22.0}]}))
    (data / "meta" / "settled.json").write_text(json.dumps({MID: [1.0, 5.0]}))
    (data / "fills" / "2026-12-21.jsonl").write_text("\n".join(json.dumps(x) for x in held_wrong()) + "\n")
    arms = bandit.update(data=data, root=root, bots=[{"id": "B1", "idea": "OVERREACT-1"}])
    o = arms["overreact"]
    assert (o["a"], o["b"]) == (1.0, 1.0) and o["pnl_per_10k"] == 220.0
    assert o["detail"]["B1"]["settled_pnl"] == pytest.approx(-26.0) and "B1" in o["excluded"]
    assert json.loads((root / "research" / "bandit.json").read_text())["arms"]["overreact"]["excluded"]
