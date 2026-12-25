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


def _row(bid, pnl, settled, n, cap=1000.0):
    return {"id": bid, "pnl": pnl, "cap": cap, "settled_pnl": settled, "settled_pnl_actual": settled, "n_settled": n}


def test_fewer_than_five_settled_leaves_the_prior():
    arm = bandit.arm_reward([_row("B1", 300.0, 300.0, 4)])
    assert (arm["a"], arm["b"]) == (1.0, 1.0)
    assert arm["pnl_per_10k"] == 3000.0 and arm["pnl_per_10k_settled"] is None
    assert "B1" in arm["excluded"] and "unproven" in arm["excluded"]["B1"] and arm["bots"] == ["B1"]


def test_five_or_more_settled_moves_a_b_and_only_eligible_bots_count():
    arm = bandit.arm_reward([_row("B1", 40.0, 40.0, 5), _row("B2", 900.0, 0.0, 1)])
    assert arm["n_eligible"] == 1 and list(arm["excluded"]) == ["B2"]
    assert arm["pnl_per_10k_settled"] == 400.0                   # +4% per $1000 -> saturated reward 1.0
    assert (arm["a"], arm["b"]) == (2.0, 1.0)
    low = bandit.arm_reward([_row("B1", -40.0, -40.0, 6)])
    assert (low["a"], low["b"]) == (1.0, 2.0)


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
