import json

from engine.runner import run_tick

from kc_helpers import NOW, make_root, mkt, snap

DRILL = "strategies._test.drill_bot"


def _bots(n=1, pod="P1", alloc=10000):
    return [{"id": f"{pod}-{i:02d}", "pod": pod, "name": "t", "module": DRILL, "alloc": alloc} for i in range(1, n + 1)]


def _acct(tmp, bid):
    return json.load(open(tmp / "data" / "accounts" / f"{bid}.json"))


def _ms():
    return [mkt(f"KXSIMPOL-26DEC20-{x}", yb=0.40, ya=0.42, close=NOW + 20 * 86400) for x in "ABCD"]


def test_seating_is_funded_from_pod_cash_as_rookie(tmp_path):
    root = make_root(tmp_path, _bots(2))
    run_tick(root, tmp_path / "data", now=NOW, snapshot=snap(NOW, _ms()), build_site=False)
    st = json.load(open(tmp_path / "data" / "fund" / "state.json"))
    assert _acct(tmp_path, "P1-01")["alloc"] == 5000 and _acct(tmp_path, "P1-01")["alloc_req"] == 10000
    assert abs(st["pods"]["P1"]["cash"] - 90000) < 1e-6 and st["reserve"] == 200000
    assert abs(st["aum"] - 1_000_000) < 5.0


def test_rookie_tops_up_after_7_days(tmp_path):
    root = make_root(tmp_path, _bots(1))
    run_tick(root, tmp_path / "data", now=NOW, snapshot=snap(NOW, _ms()), build_site=False)
    run_tick(root, tmp_path / "data", now=NOW + 7 * 86400 + 60, snapshot=snap(NOW + 7 * 86400 + 60, _ms()), build_site=False)
    assert _acct(tmp_path, "P1-01")["alloc"] == 10000


def test_pm_retire_request_applies_next_tick(tmp_path):
    root = make_root(tmp_path, _bots(2))
    run_tick(root, tmp_path / "data", now=NOW, snapshot=snap(NOW, _ms()), build_site=False)
    (root / "ops" / "retire").mkdir(parents=True, exist_ok=True)
    (root / "ops" / "retire" / "P1-02.json").write_text('{"reason": "no edge"}')
    run_tick(root, tmp_path / "data", now=NOW + 1800, snapshot=snap(NOW + 1800, _ms()), build_site=False)
    a = _acct(tmp_path, "P1-02")
    g = json.load(open(tmp_path / "data" / "fund" / "graveyard.json"))
    assert a["status"] == "retired" and not a["pos"] and g["bots"][0]["cause"] == "retired-by-pm"


def test_allocation_change_clamped_once_a_day_and_resets_hwm(tmp_path):
    root = make_root(tmp_path, _bots(1))
    run_tick(root, tmp_path / "data", now=NOW, snapshot=snap(NOW, _ms()), build_site=False)
    a = _acct(tmp_path, "P1-01")
    a["rookie_until"] = None
    json.dump(a, open(tmp_path / "data" / "accounts" / "P1-01.json", "w"))
    (root / "pods" / "P1").mkdir(parents=True)
    (root / "pods" / "P1" / "allocations.json").write_text('{"P1-01": 99000}')
    run_tick(root, tmp_path / "data", now=NOW + 1800, snapshot=snap(NOW + 1800, _ms()), build_site=False)
    a = _acct(tmp_path, "P1-01")
    assert a["alloc"] == 30000 and abs(a["hwm"] - (a["cash"] + sum(p["q"] * p["mk"] for p in a["pos"].values()))) < 1.0
    (root / "pods" / "P1" / "allocations.json").write_text('{"P1-01": 2500}')
    run_tick(root, tmp_path / "data", now=NOW + 3600, snapshot=snap(NOW + 3600, _ms()), build_site=False)
    assert _acct(tmp_path, "P1-01")["alloc"] == 30000                # once a day
    run_tick(root, tmp_path / "data", now=NOW + 1800 + 86400, snapshot=snap(NOW + 1800 + 86400, _ms()), build_site=False)
    assert _acct(tmp_path, "P1-01")["alloc"] == 2500


def test_halt_stops_new_orders_but_marks_and_settles(tmp_path):
    root = make_root(tmp_path, _bots(1), halt=True)
    ms = _ms()
    run_tick(root, tmp_path / "data", now=NOW, snapshot=snap(NOW, ms), build_site=False)
    a = _acct(tmp_path, "P1-01")
    assert a["n_fills"] == 0 and "HALT" in (a["last_reject"] or "")
    h = json.load(open(tmp_path / "data" / "health.json"))
    assert h["halt"] is True


def test_settlement_through_the_runner_uses_result(tmp_path):
    root = make_root(tmp_path, _bots(1))
    ms = _ms()
    run_tick(root, tmp_path / "data", now=NOW, snapshot=snap(NOW, ms), build_site=False)
    a = _acct(tmp_path, "P1-01")
    held = [t[:-2] for t in a["pos"]]
    assert held
    run_tick(root, tmp_path / "data", now=NOW + 1800, snapshot=snap(NOW + 1800, ms[3:], resolved={h: 1.0 for h in held}), build_site=False)
    a = _acct(tmp_path, "P1-01")
    assert not any(t[:-2] in held for t in a["pos"]) and a["n_settled"] == len(held)


def test_weekly_close_writes_report_and_ranks(tmp_path):
    root = make_root(tmp_path, _bots(1))
    t = NOW
    for i in range(12):
        run_tick(root, tmp_path / "data", now=t, snapshot=snap(t, _ms()), build_site=False)
        t += 86400 / 2
    reps = list((tmp_path / "data" / "fund" / "weekly").glob("*.json"))
    assert reps and len(json.load(open(reps[0]))["ranking"]) == 8


def test_bad_strategy_never_stops_the_fund_and_is_retired_after_6_errors(tmp_path):
    bots = [{"id": "P2-01", "pod": "P2", "name": "broken", "module": "strategies._test.nonexistent_module", "alloc": 10000}]
    root = make_root(tmp_path, bots + _bots(1))
    for i in range(7):
        s = run_tick(root, tmp_path / "data", now=NOW + i * 1800, snapshot=snap(NOW + i * 1800, _ms()), build_site=False)
    assert _acct(tmp_path, "P2-01")["status"] == "retired" and _acct(tmp_path, "P1-01")["status"] == "active"


def test_confirmed_compliance_violation_sets_the_pod_black(tmp_path):
    root = make_root(tmp_path, _bots(2))
    run_tick(root, tmp_path / "data", now=NOW, snapshot=snap(NOW, _ms()), build_site=False)
    (root / "ops" / "compliance").mkdir(parents=True)
    (root / "ops" / "compliance" / "case-1.json").write_text('{"pod": "P1", "confirmed": true, "finding": "look-ahead"}')
    s = run_tick(root, tmp_path / "data", now=NOW + 1800, snapshot=snap(NOW + 1800, _ms()), build_site=False)
    st = json.load(open(tmp_path / "data" / "fund" / "state.json"))
    assert st["pods"]["P1"]["status"] == "dead" and "compliance" in st["pods"]["P1"]["cause"]
    assert any(e["kind"] == "pod_black" for e in s["events"])
