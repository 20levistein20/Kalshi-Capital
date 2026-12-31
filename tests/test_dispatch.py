import dispatch
from datetime import datetime, timezone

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
    # all last worked 3 h ago: King's weight 4 beats ranks 2-3 (2) beats probation (0.5)
    sessions = [{"ts": NOW - 3 * 3600, "status": "done", "role": "PM", "pod": p, "kind": "shift", "id": p} for p in ("P1", "P2", "P3")]
    shifts = [i for i in _plan(state=st, kings=kings, sessions=sessions) if i["kind"] == "shift"]
    assert [i["pod"] for i in shifts] == ["P1", "P2", "P3"]
    assert shifts[0]["subagents"] == 3 and shifts[-1]["subagents"] == 0   # owner 2026-12-28: fewer subagents


def test_every_pm_at_least_every_24_hours():
    kings = {"current": {"pod": "P1"}, "ranking": [["P1", {}]]}
    sessions = [{"ts": NOW - 600, "status": "done", "role": "PM", "pod": "P1", "kind": "shift", "id": "x"},
                {"ts": NOW - 25 * 3600, "status": "done", "role": "PM", "pod": "P2", "kind": "shift", "id": "y"},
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
    assert len(dispatch.missed_bells(first, NOW)) >= 20          # two bells, each every two hours


def test_no_cio_review_before_a_weekly_close():
    assert not any(i["kind"] == "cio_weekly" for i in _plan(kings={}))
    assert any(i["kind"] == "cio_weekly" for i in _plan(kings={"ranking": [["P1", {}]]}))


def test_stale_forecasts_trigger_a_refresh_ritual_before_regular_shifts():
    items = _plan(stale_forecasts={"P2": 4})
    kinds = [(i["kind"], i["pod"]) for i in items]
    assert ("forecasts", "P2") in kinds
    assert kinds.index(("forecasts", "P2")) < min(k for k, (kind, _) in enumerate(kinds) if kind == "shift")


# ---- dispatcher v2 (2026-12-25): fresh inputs, one fair stride queue, no loops -------------------------------------
import json
import subprocess

KING8 = {"current": {"pod": "P8"}, "ranking": [["P8", {}], ["P2", {}], ["P4", {}], ["P1", {}], ["P5", {}], ["P3", {}], ["P7", {}], ["P6", {}]]}
PODS8 = {f"P{i}": "green" for i in range(1, 9)}


def _done(kind, role, pod, ago_h, **kw):
    return dict({"ts": NOW - ago_h * 3600, "status": "done", "kind": kind, "role": role, "pod": pod, "id": f"{kind}:{pod}:{ago_h}"}, **kw)


def test_short_king_desk_is_not_reoffered_after_its_own_quant_shift():
    # ops/requests/P8-dispatch-short-desk-loop.md: the +6 h boost x the King's 4x put quant:P8 first for ever
    st = _state(P1="green", P8="green")
    sessions = [_done("quant", "QUANT", "P8", 10 / 60), _done("quant", "QUANT", "P1", 18)]
    items = _plan(state=st, kings={"current": {"pod": "P8"}, "ranking": [["P8", {}]]}, sessions=sessions, seated={"P8": 2, "P1": 1})
    quants = [i["pod"] for i in items if i["kind"] == "quant"]
    assert quants == ["P1"]                                   # P8 just had its shift: not offered at all inside the hour
    later = NOW + 2 * 3600                                    # 2.2 h later it is back, but behind the desk that waited 20 h
    quants = [i["pod"] for i in _plan(now=later, health={"ts": later}, state=st, kings={"current": {"pod": "P8"}, "ranking": [["P8", {}]]},
                                      sessions=sessions, seated={"P8": 2, "P1": 1}) if i["kind"] == "quant"]
    assert quants == ["P1", "P8"]


def test_pm_shifts_and_desk_jobs_share_one_queue():
    # before: every trade/quant job was inserted ahead of every PM shift at the same priority, so `shift` never ran
    sessions = []
    for p in ("P1", "P2", "P3"):
        sessions += [_done("quant", "QUANT", p, 13), _done("trade", "TRADER", p, 9), _done("shift", "PM", p, 90)]
    items = [i for i in _plan(sessions=sessions, seated={"P1": 4, "P2": 4, "P3": 4}) if i["prio"] == 2]
    assert items[0]["kind"] == "shift"                        # 90 h / 24 h is the most overdue job on the floor
    assert {i["kind"] for i in items[:3]} == {"shift"} and {i["kind"] for i in items} == {"shift", "quant", "trade"}


def test_a_done_id_is_never_offered_again_and_rework_is_one_item_per_failed_admission():
    kw = dict(rework={"P2": 1}, rework_keys={"P2": "1797949399"})
    first = _plan(**kw)[0]
    assert first["kind"] == "rework" and first["id"] == "rework:P2:1797949399"
    done = [{"ts": NOW - 60, "status": "done", "kind": "rework", "role": "PM", "pod": "P2", "id": first["id"]}]
    assert not any(i["kind"] == "rework" for i in _plan(sessions=done, **kw))
    again = _plan(sessions=done, rework={"P2": 1}, rework_keys={"P2": "1797990000"})      # a NEW failed admission
    assert again[0]["kind"] == "rework"


def test_rework_ignores_gate_records_whose_file_was_dropped(tmp_path):
    # ops/requests/P7-rework-queue-dropped-files.md: 91 empty `rework:P7` shifts for a file that no longer existed
    gate = tmp_path / "research" / "gate"
    gate.mkdir(parents=True)
    (tmp_path / "strategies").mkdir()
    (tmp_path / "strategies" / "kept.py").write_text("x = 1\n")
    for name, pod in (("kept", "P1"), ("dropped", "P7")):
        (gate / f"{name}.json").write_text(json.dumps({"file": f"strategies/{name}.py", "verdict": "REWORK", "checked": NOW - 3600, "pod": pod}))
    (gate / "old.json").write_text(json.dumps({"file": "strategies/kept.py", "verdict": "REWORK", "checked": NOW - 2 * 86400, "pod": "P3"}))
    rework, keys = dispatch.pending_rework(tmp_path, NOW)
    assert rework == {"P1": 1} and keys == {"P1": str(int(NOW - 3600))}


def test_engineering_requests_are_a_scheduled_stream_not_a_starved_backlog():
    sessions = []
    for p in ("P1", "P2", "P3"):
        sessions += [_done("quant", "QUANT", p, 2), _done("trade", "TRADER", p, 2), _done("shift", "PM", p, 2)]
    items = _plan(sessions=sessions, seated={"P1": 4, "P2": 4, "P3": 4}, requests=25)
    eng = next(i for i in items if i["kind"] == "eng_requests")
    assert eng["prio"] == 2 and eng["role"] == "ENGINEERING"   # never run: overdue, ahead of the not-yet-due desk jobs
    assert items.index(eng) < min(k for k, i in enumerate(items) if i["kind"] in ("quant", "trade", "shift"))
    just = sessions + [{"ts": NOW - 1800, "status": "done", "kind": "eng_requests", "role": "ENGINEERING", "pod": None, "id": "e"}]
    assert not any(i["kind"] == "eng_requests" for i in _plan(sessions=just, seated={"P1": 4}, requests=25))
    later = NOW + 6 * 3600                                    # 6.5 h later with 25 open (>= 10): due again
    eng = next(i for i in _plan(now=later, health={"ts": later}, sessions=just, requests=25) if i["kind"] == "eng_requests")
    assert eng["prio"] == 2
    few = next(i for i in _plan(now=later, health={"ts": later}, sessions=just, requests=3) if i["kind"] == "eng_requests")
    assert few["prio"] == 3                                   # 3 open: every 12 h


def test_defer_hours_parks_a_desk_job_but_is_capped():
    q = _done("quant", "QUANT", "P1", 2, defer_until=NOW + 3 * 3600)
    assert not any(i["kind"] == "quant" and i["pod"] == "P1" for i in _plan(sessions=[q]))
    assert any(i["kind"] == "trade" and i["pod"] == "P1" for i in _plan(sessions=[q], seated={"P1": 2}))     # only that job
    old = _done("quant", "QUANT", "P1", 9, defer_until=NOW + 100 * 3600)     # capped at 8 h from the done: already over
    assert any(i["kind"] == "quant" and i["pod"] == "P1" for i in _plan(sessions=[old]))


def _simulate(hours, bells, seated, requests, sessions):
    served, now, sessions = [], NOW, list(sessions)
    st = {"born": NOW - 5 * 86400, "pods": {p: {"status": "active", "state": "green", "born": NOW - 5 * 86400} for p in PODS8}}
    for k in range(int(hours * bells)):
        now = NOW + k * 3600.0 / bells
        items = dispatch.plan(now, state=st, health={"ts": now}, events=[], sessions=sessions, kings=KING8, registry={"pods": {}},
                              ideas_open=50, requests=requests, seated=seated)
        streams = [i for i in items if i["kind"] in ("quant", "trade", "shift", "eng_requests")]
        if not streams:
            continue
        it = items[0] if items[0]["kind"] != "research_daily" else streams[0]
        rec = {"ts": now, "status": "claimed", "expires": now + dispatch.CLAIM_S, **{f: it[f] for f in ("id", "kind", "role", "pod")}}
        sessions += [rec, dict(rec, ts=now + 900, status="done")]
        served.append((now, it["kind"], it["pod"]))
    return served


def test_a_simulated_day_is_fair_and_has_no_loops():
    # the floor as it was on 2026-12-25: 8 desks, every one short of bots, P8 King, 25 engineering requests, 4 bells an hour
    seated = {"P1": 2, "P2": 2, "P3": 1, "P4": 2, "P5": 2, "P6": 2, "P7": 1, "P8": 2}
    start = [_done(k, r, p, 6) for p in PODS8 for k, r in (("quant", "QUANT"), ("trade", "TRADER"), ("shift", "PM"))]
    served = _simulate(24, 4, seated, 25, start)
    assert len(served) >= 90
    n = {}
    for _, kind, pod in served:
        n[(kind, pod)] = n.get((kind, pod), 0) + 1
    for p in PODS8:                                           # every desk gets every job
        assert all(n.get((k, p), 0) >= 1 for k in ("quant", "trade", "shift")), (p, n)
    desk = {p: sum(v for (k, q), v in n.items() if q == p) for p in PODS8}
    assert desk["P8"] > max(v for p, v in desk.items() if p != "P8")          # the King still gets the most
    assert desk["P8"] <= len(served) / 3                                      # but not two thirds of the floor
    assert n[("eng_requests", None)] >= 4
    last = {}
    for ts, kind, pod in served:                              # no desk job twice inside an hour
        assert ts - last.get((kind, pod), -1e18) >= dispatch.MIN_GAP_H * 3600 - 1, (kind, pod)
        last[(kind, pod)] = ts


def test_merge_sessions_and_done_resolves_this_checkouts_own_claim():
    mine = {"ts": NOW - 900, "status": "claimed", "id": "quant:P1:x", "bell": "A"}
    theirs = {"ts": NOW - 300, "status": "claimed", "id": "trade:P2:x", "bell": "D"}
    merged = dispatch.merge_sessions([mine], [mine, theirs])
    assert merged == [mine, theirs]
    assert dispatch.resolve_claim(merged, None, "quant:P1:x") is mine          # not the newest claim, which is bell D's
    assert dispatch.resolve_claim(merged, "trade:P2:x", "quant:P1:x") is theirs
    closed = merged + [dict(theirs, ts=NOW - 60, status="done")]
    assert dispatch.resolve_claim(closed) is mine                              # newest claim still open
    assert dispatch.resolve_claim([], None, None) is None


def _git(cwd, *args):
    p = subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", "-c", "commit.gpgsign=false", *args], cwd=cwd, capture_output=True, text=True)
    assert p.returncode == 0, (args, p.stderr)
    return p.stdout.strip()


def _two_clones(tmp_path):
    origin, a, b = tmp_path / "origin.git", tmp_path / "a", tmp_path / "b"
    _git(tmp_path, "init", "--quiet", "--bare", "-b", "main", str(origin))
    _git(tmp_path, "clone", "--quiet", str(origin), str(a))
    (a / "ops").mkdir()
    (a / "ops" / "sessions.jsonl").write_text(json.dumps({"ts": NOW - 7200, "status": "claimed", "id": "cio_weekly:-:W52", "kind": "cio_weekly"}) + "\n")
    (a / "NOTES.md").write_text("notes\n")
    _git(a, "add", "-A")
    _git(a, "commit", "--quiet", "-m", "init")
    _git(a, "push", "--quiet", "origin", "HEAD:main")
    _git(tmp_path, "clone", "--quiet", str(origin), str(b))
    for repo in (a, b):
        _git(repo, "config", "user.name", "t")
        _git(repo, "config", "user.email", "t@t")
    return a, b


def test_a_stale_detached_checkout_plans_from_origin_sessions(tmp_path):
    # ops/requests/CIO-dispatch-stale-checkout.md: cio_weekly claimed 7 times, research_daily done 39 times in 6 days
    a, b = _two_clones(tmp_path)
    _git(b, "checkout", "--quiet", "--detach")                 # how a scheduled bell starts: `git pull` fails here
    with open(a / "ops" / "sessions.jsonl", "a") as f:
        f.write(json.dumps({"ts": NOW - 3600, "status": "done", "id": "cio_weekly:-:W52", "kind": "cio_weekly"}) + "\n")
    _git(a, "commit", "--quiet", "-am", "dispatch: done cio_weekly")
    _git(a, "push", "--quiet", "origin", "HEAD:main")
    stale = dispatch.read_sessions(b / "ops" / "sessions.jsonl")
    assert not any(s["status"] == "done" for s in stale)
    out = dispatch.sync_checkout(root=b)
    assert out["note"] is None and out["moved"] and any(s["status"] == "done" for s in out["remote"])
    assert any(s["status"] == "done" for s in dispatch.read_sessions(b / "ops" / "sessions.jsonl"))       # the checkout moved too
    # a dirty checkout cannot be rebased: the plan still reads origin's sessions and says so
    (b / "NOTES.md").write_text("uncommitted shift work\n")
    with open(a / "ops" / "sessions.jsonl", "a") as f:
        f.write(json.dumps({"ts": NOW - 60, "status": "done", "id": "research_daily:-:1", "kind": "research_daily"}) + "\n")
    _git(a, "commit", "--quiet", "-am", "dispatch: done research_daily")
    _git(a, "push", "--quiet", "origin", "HEAD:main")
    out = dispatch.sync_checkout(root=b)
    assert "STALE CHECKOUT" in out["note"] and any(s["id"] == "research_daily:-:1" for s in out["remote"])
    assert (b / "NOTES.md").read_text() == "uncommitted shift work\n"
    merged = dispatch.merge_sessions(dispatch.read_sessions(b / "ops" / "sessions.jsonl"), out["remote"])
    assert sum(1 for s in merged if s["status"] == "done") == 2
    assert dispatch.sync_checkout(root=tmp_path / "nowhere")["remote"] is None      # no repo: degrade, never raise


def test_a_refused_push_never_destroys_uncommitted_shift_work(tmp_path, monkeypatch):
    # `done` runs before the agent's own commit: the old `git reset --hard HEAD~1` after a refused push wiped the tree
    a, b = _two_clones(tmp_path)
    with open(a / "ops" / "sessions.jsonl", "a") as f:        # another bell pushes first, so b's first push is refused
        f.write(json.dumps({"ts": NOW - 30, "status": "claimed", "id": "trade:P2:x", "kind": "trade"}) + "\n")
    _git(a, "commit", "--quiet", "-am", "dispatch: bell D claims trade:P2:x")
    _git(a, "push", "--quiet", "origin", "HEAD:main")
    (b / "NOTES.md").write_text("notes\nthree lines the quant wrote at clock-out\n")
    monkeypatch.setattr(dispatch, "ROOT", b)
    monkeypatch.setattr(dispatch, "SESSIONS", b / "ops" / "sessions.jsonl")
    monkeypatch.setattr(dispatch.time, "sleep", lambda s: None)
    assert dispatch._append_and_push({"ts": NOW, "status": "done", "id": "quant:P1:x", "kind": "quant"}, "dispatch: done quant:P1:x")
    assert "three lines the quant wrote" in (b / "NOTES.md").read_text()
    _git(a, "pull", "--quiet", "--rebase", "origin", "main")
    ids = [(s["id"], s["status"]) for s in dispatch.read_sessions(a / "ops" / "sessions.jsonl")]
    assert ids == [("cio_weekly:-:W52", "claimed"), ("trade:P2:x", "claimed"), ("quant:P1:x", "done")]
    assert _git(a, "show", "--stat", "--format=", "HEAD") .count("|") == 1          # the record's commit carries only sessions.jsonl


def test_parked_requests_are_not_open_until_their_date(tmp_path):
    # a decision/gate request with nothing buildable ("Parked-until:") must not claim an engineering shift every 12 h
    folder = tmp_path / "requests"
    folder.mkdir()
    (folder / ".keep").write_text("")
    (folder / "live.md").write_text("# a real defect\nbody\n")
    (folder / "parked.md").write_text("# decision item\nParked-until: 2027-01-04\nbody\n")
    (folder / "timed.md").write_text("# gate\nParked-until: 2027-01-04T12:30\nbody\n")
    (folder / "late-line.md").write_text("# x\n" + "\n" * 20 + "Parked-until: 2099-01-01\n")      # beyond line 12: ignored
    (folder / "bad.md").write_text("# x\nParked-until: 2027-13-45\n")                           # unparsable: stays open
    before = datetime(2026, 12, 31, 12, 0, tzinfo=timezone.utc).timestamp()
    assert dispatch.open_requests(folder, before) == 3       # live, late-line, bad; parked and timed are not open
    assert dispatch.open_requests(folder, datetime(2027, 1, 4, 0, 0, tzinfo=timezone.utc).timestamp()) == 4   # parked is due
    assert dispatch.open_requests(folder, datetime(2027, 1, 4, 13, 0, tzinfo=timezone.utc).timestamp()) == 5  # timed is due
    assert dispatch.open_requests(tmp_path / "missing", before) == 0
