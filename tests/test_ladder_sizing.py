from fund import ladder as L
from fund import risk as R
from fund.sizing import Gate
from engine.model import new_account

from kc_helpers import NOW, cfg, mkt

DAY = 86400.0


def pod(eq=100000.0):
    return {"hwm": eq, "wd": 0.0, "state": "green", "reds": [], "probation_until": 0.0}


def test_amber_at_2_5_and_recovers():
    p = pod()
    assert L.pod_step(p, 97600, NOW) == []
    assert L.pod_step(p, 97500, NOW) == ["amber"] and L.size_mult(p) == 0.5
    assert L.pod_step(p, 98000, NOW) == ["green"] and L.size_mult(p) == 1.0


def test_red_at_5_starts_probation():
    p = pod()
    assert L.pod_step(p, 95000, NOW) == ["red"]
    assert p["state"] == "red" and p["probation_until"] == NOW + 14 * DAY


def test_black_line_stays_at_original_hwm_after_red_cut():
    p = pod()
    L.pod_step(p, 95000, NOW)
    # half the capital goes back: equity 47,500, recorded as withdrawn -> still 5% loss, not 52.5%
    p["wd"] += 47500
    assert L.pod_step(p, 47500, NOW + 60) == []
    assert abs(L.loss_frac(p, 47500) - 0.05) < 1e-9
    # another 2.5% of the ORIGINAL 100k (2,500) is the Black line
    assert L.pod_step(p, 45100, NOW + 120) == []
    assert L.pod_step(p, 45000, NOW + 180) == ["black"] and p["state"] == "dead"


def test_room_uses_red_line_then_black_line():
    p = pod()
    assert abs(L.room(p, 98000) - 3000) < 1e-6          # 5,000 to Red, 2,000 lost
    L.pod_step(p, 95000, NOW)
    assert abs(L.room(p, 95000) - 2500) < 1e-6          # now measured to Black


def test_probation_ends_and_resets_hwm():
    p = pod()
    L.pod_step(p, 95000, NOW)
    p["wd"] = 47500.0
    assert L.pod_step(p, 47600, NOW + 14 * DAY + 1) == ["probation_end"]
    assert p["state"] == "green" and p["hwm"] == 47600 and p["wd"] == 0.0


def test_second_red_within_30_days_is_black():
    p = pod()
    L.pod_step(p, 95000, NOW)
    p["wd"] = 47500.0
    L.pod_step(p, 47600, NOW + 14 * DAY + 1)             # probation over, hwm 47,600
    assert L.pod_step(p, 47600 * 0.95, NOW + 20 * DAY) == ["black"]


def test_bot_ladder_halve_then_retire():
    a = new_account("P1-01", "P1", 10000, NOW)
    assert L.bot_step(a, 9100, NOW) is None
    assert L.bot_step(a, 9000, NOW) == "halve" and a["frozen_until"] == NOW + 24 * 3600 and a["pm_decide"]
    assert L.bot_step(a, 8900, NOW) is None             # halves once
    assert L.bot_step(a, 8500, NOW) == "retire"


def _gate(accts, capital=100000.0, room=5000.0, size_mult=1.0, aum=1e6, halt=False):
    return Gate(cfg(), NOW, accts, {"P1": {"capital": capital, "room": room, "size_mult": size_mult, "open": True}}, aum, halt)


def test_per_market_limit_half_percent():
    a = new_account("P1-01", "P1", 10000, NOW)
    m = mkt("KXSIM-26DEC09-A", ya=0.50)
    q, why = _gate({"P1-01": a}).max_buy(a, m, "Y", 0.50, 5000)
    cost = q * 0.5 + __import__("engine.fees", fromlist=["fee"]).fee(cfg(), m, 0.5, q)
    nxt = (q + 1) * 0.5 + __import__("engine.fees", fromlist=["fee"]).fee(cfg(), m, 0.5, q + 1)
    assert q > 0 and cost <= 500 + 1e-9 and nxt > 500


def test_subject_limit_shrinks_near_the_line():
    a = new_account("P1-01", "P1", 10000, NOW)
    m = mkt("KXSIM-26DEC09-A", ya=0.50)
    far, _ = _gate({"P1-01": a}, room=5000).max_buy(a, m, "Y", 0.50, 5000)
    near, _ = _gate({"P1-01": a}, room=500).max_buy(a, m, "Y", 0.50, 5000)   # 0.30 * 500 = $150
    assert near < far and near * 0.5 <= 150


def test_fund_wide_subject_cap():
    a = new_account("P1-01", "P1", 1e6, NOW)
    m = mkt("KXSIM-26DEC09-A", ya=0.50)
    q, _ = Gate(cfg(), NOW, {"P1-01": a}, {"P1": {"capital": 1e7, "room": 1e7, "size_mult": 1.0}}, 10000.0).max_buy(a, m, "Y", 0.5, 10000)
    assert q * 0.5 <= 300 + 1e-6                       # 3% of a $10k AUM


def test_amber_half_size():
    a = new_account("P1-01", "P1", 10000, NOW)
    m = mkt("KXSIM-26DEC09-A", ya=0.10)
    q, _ = _gate({"P1-01": a}, size_mult=0.5).max_buy(a, m, "Y", 0.10, 100)
    assert q == 50


def test_halt_frozen_and_owed_block_everything():
    a = new_account("P1-01", "P1", 10000, NOW)
    m = mkt("KXSIM-26DEC09-A")
    assert _gate({"P1-01": a}, halt=True).max_buy(a, m, "Y", 0.4, 10)[0] == 0
    a["frozen_until"] = NOW + 10
    assert _gate({"P1-01": a}).max_buy(a, m, "Y", 0.4, 10)[0] == 0
    a["frozen_until"] = 0
    a["owed"] = 100.0
    assert "owes" in _gate({"P1-01": a}).max_buy(a, m, "Y", 0.4, 10)[1]


def test_no_averaging_down_without_fresh_fair():
    a = new_account("P1-01", "P1", 10000, NOW)
    m = mkt("KXSIM-26DEC09-A")
    from fund.subjects import subject_key
    s = subject_key(m)
    a["subj"] = {s: {"fair": 0.6, "fair_ts": NOW - 100, "adv_ts": NOW - 50}}
    q, why = _gate({"P1-01": a}).max_buy(a, m, "Y", 0.4, 10)
    assert q == 0 and "averaging down" in why
    a["subj"][s]["fair_ts"] = NOW
    assert _gate({"P1-01": a}).max_buy(a, m, "Y", 0.4, 10)[0] == 10
