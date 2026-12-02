import dispatch

from kc_helpers import NOW


def _state(**states):
    return {"born": NOW - 5 * 86400, "pods": {pid: {"status": "active", "state": s, "born": NOW - 86400} for pid, s in states.items()}}


def _plan(now=NOW, **kw):
    base = dict(state=_state(P1="green", P2="green", P3="green"), health={"ts": now}, events=[], sessions=[], kings={},
                registry={"pods": {}}, ideas_open=20)
    base.update(kw)
    return dispatch.plan(now, **base)


def test_emergencies_come_first():
    ev = [{"ts": NOW - 60, "kind": "pod_red", "pod": "P2"}]
    items = _plan(events=ev)
    assert items[0]["kind"] == "emergency" and items[0]["pod"] == "P2"


def test_engine_silent_over_20_minutes_goes_to_engineering():
    items = _plan(health={"ts": NOW - 25 * 60})
    assert items[0]["role"] == "ENGINEERING"


def test_claims_expire_after_40_minutes():
    first = _plan()[0]
    claim = {"ts": NOW, "status": "claimed", "expires": NOW + dispatch.CLAIM_S, "id": first["id"], "role": first["role"], "pod": first["pod"], "kind": first["kind"]}
    assert _plan(sessions=[claim])[0]["id"] != first["id"]
    later = NOW + dispatch.CLAIM_S + 60
    ids = [i["id"] for i in _plan(now=later, sessions=[claim], health={"ts": later})]
    assert any(i.split(":")[0] == first["id"].split(":")[0] for i in ids)


def test_king_gets_more_shifts_and_probation_fewer():
    kings = {"current": {"pod": "P1"}, "ranking": [["P1", {}], ["P2", {}], ["P3", {}]]}
    st = _state(P1="green", P2="green", P3="red")
    # all last worked 3 h ago: King's weight 3 beats ranks 2-3 (2) beats probation (0.5)
    sessions = [{"ts": NOW - 3 * 3600, "status": "done", "role": "PM", "pod": p, "kind": "shift", "id": p} for p in ("P1", "P2", "P3")]
    shifts = [i for i in _plan(state=st, kings=kings, sessions=sessions) if i["kind"] == "shift"]
    assert [i["pod"] for i in shifts] == ["P1", "P2", "P3"]
    assert shifts[0]["subagents"] == 6 and shifts[-1]["subagents"] == 1


def test_every_pm_at_least_every_8_hours():
    kings = {"current": {"pod": "P1"}, "ranking": [["P1", {}]]}
    sessions = [{"ts": NOW - 600, "status": "done", "role": "PM", "pod": "P1", "kind": "shift", "id": "x"},
                {"ts": NOW - 9 * 3600, "status": "done", "role": "PM", "pod": "P2", "kind": "shift", "id": "y"},
                {"ts": NOW - 600, "status": "done", "role": "PM", "pod": "P3", "kind": "shift", "id": "z"}]
    shifts = [i for i in _plan(kings=kings, sessions=sessions) if i["kind"] == "shift"]
    assert shifts[0]["pod"] == "P2" and "overdue" in shifts[0]["why"]


def test_cro_daily_only_queued_when_its_own_task_failed():
    morning = NOW - 12 * 3600 + 3600       # 01:07 UTC
    assert not any(i["kind"] == "cro_daily" for i in _plan(now=morning, health={"ts": morning}))
    evening = NOW + 3 * 3600               # 15:07 UTC
    assert any(i["kind"] == "cro_daily" for i in _plan(now=evening, health={"ts": evening}))
    done = [{"ts": NOW + 3600, "status": "done", "kind": "cro_daily", "id": "c"}]
    assert not any(i["kind"] == "cro_daily" for i in _plan(now=evening, health={"ts": evening}, sessions=done))


def test_black_queues_hire_and_postmortem_until_hired():
    ev = [{"ts": NOW - 60, "kind": "pod_black", "pod": "P2", "gen": 1, "cause": "x"}]
    st = _state(P1="green", P3="green")
    items = _plan(state=st, events=ev, registry={"pods": {"P2": {"gen": 1}}})
    assert {(i["kind"], i["pod"]) for i in items[:2]} == {("hire", "P2"), ("postmortem", "P2")}
    items = _plan(state=st, events=ev, registry={"pods": {"P2": {"gen": 2}}})
    assert not any(i["kind"] == "hire" for i in items)


def test_missed_bells_are_detected_only_after_the_first_bell():
    assert dispatch.missed_bells([], NOW) == []
    first = [{"ts": NOW - 23 * 3600, "status": "claimed", "bell": "A", "id": "x"}]
    assert len(dispatch.missed_bells(first, NOW)) >= 60


def test_no_cio_review_before_a_weekly_close():
    assert not any(i["kind"] == "cio_weekly" for i in _plan(kings={}))
    assert any(i["kind"] == "cio_weekly" for i in _plan(kings={"ranking": [["P1", {}]]}))


def test_stale_forecasts_trigger_a_refresh_ritual_before_regular_shifts():
    items = _plan(stale_forecasts={"P2": 4})
    kinds = [(i["kind"], i["pod"]) for i in items]
    assert ("forecasts", "P2") in kinds
    assert kinds.index(("forecasts", "P2")) < min(k for k, (kind, _) in enumerate(kinds) if kind == "shift")
