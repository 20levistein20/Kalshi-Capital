"""The rules shown on the site must say what the code does (fund/risk.py, fund/referee.py), not the v1 wording."""
import inspect

from engine import sitegen
from fund import referee
from fund import risk as R


def test_rewards_text_matches_the_locked_numbers():
    rules = " | ".join(sitegen._rules()["rewards"])
    assert R.RANK_CHANGES == {1: 0.40, 2: 0.15} and R.BOTTOM_CHANGE == -0.35
    assert "rank 1 +40%" in rules and "rank 2 +15%" in rules and "-35%" in rules
    assert "+25%" not in rules and "+10%" not in rules and "-25%" not in rules
    assert "4x shifts and 8 subagents" in rules and "3x shifts" not in rules and "6 subagents" not in rules
    assert "ranks 2-3: 2x shifts and 4 subagents" in rules and "probation: 0.5x shifts and 1 subagent" in rules
    assert "positive week" in rules
    assert f"{R.MIN_AGE_DAYS_TO_DIE}+ days old" in rules and "20%" in rules


def test_idle_rule_text_says_no_position_and_no_resting_orders():
    bot = " | ".join(sitegen._rules()["bot"])
    assert "no open position and no resting orders" in bot
    doc = referee.__doc__
    assert "no open position" in doc and "no resting orders" in doc
    src = inspect.getsource(referee.daily_exits)                 # the code the text describes
    assert "not holds_position(a)" in src and "not has_resting(a)" in src


def test_referee_idle_requires_no_position_and_no_resting_orders():
    now, day = 1_800_000_000.0, 86400.0
    def acct(**kw):
        a = {"born": now - 10 * day, "last_fill": now - 6 * day, "pos": {}, "orders": []}
        a.update(kw)
        return {"B": a}
    assert [x[1] for x in referee.daily_exits(acct(), now)] == ["idle"]
    assert referee.daily_exits(acct(pos={"K:X:Y": {"q": 1.0}}), now) == []
    assert referee.daily_exits(acct(orders=[{"id": 1}]), now) == []
    f = lambda **kw: {"B": {"born": now - 10 * day, "species": "forecaster", "fc_n": 6, "fc_at_fill": 0, "pos": {}, **kw}}
    assert [x[1] for x in referee.daily_exits(f(), now)] == ["idle"]
    assert referee.daily_exits(f(pos={"K:X:Y": {"q": 1.0}}), now) == []


def test_referee_idle_counts_perp_positions_and_perp_quotes():
    """A bot holding a perp or quoting one is 'holding or quoting', so it is never retired as idle (found 2026-12-26)."""
    now, day = 1_800_000_000.0, 86400.0
    def acct(**kw):
        a = {"born": now - 10 * day, "last_fill": now - 6 * day, "pos": {}, "orders": []}
        a.update(kw)
        return {"B": a}
    perp = {"KXWTIPERP": {"q": 3.0, "avg": 70.0, "real": 0.0, "fee": 0.0, "fund": 0.0, "open": now - 7 * day}}
    assert referee.daily_exits(acct(perp=perp), now) == []                       # open perp: not idle
    assert referee.daily_exits(acct(perp_orders=[{"id": 1, "perp": 1}]), now) == []   # resting perp quote: not idle
    assert referee.daily_exits(acct(perp={"KXWTIPERP": {"q": 0.0}}), now)[0][1] == "idle"   # a flat entry is not a position
    assert [x[1] for x in referee.daily_exits(acct(perp={}, perp_orders=[]), now)] == ["idle"]   # empty books: still idle
    f = lambda **kw: {"B": {"born": now - 10 * day, "species": "forecaster", "fc_n": 6, "fc_at_fill": 0, "pos": {}, **kw}}
    assert referee.daily_exits(f(perp=perp), now) == []
