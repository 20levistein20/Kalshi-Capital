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


# ------------------------------------------------------------------ evidence becomes work (Fable run 2026-12-31 19Z)
SBP = {"P1": ["KXBRENTD", "KXBRENTW"], "P2": ["KXAAAGASD"], "P3": ["KXNATGASD", "KXNATGASW"], "P4": ["KXAAAGASD"]}


def _reg(rid, pod, series, tool="cell"):
    return {"id": rid, "pod": pod, "tool": tool, "args": {"series": series}, "kill": "..."}


def _look(rid, pod, verdict, partial=False):
    return {"id": rid, "pod": pod, "verdict": verdict, "partial": partial}


def _ev(**kw):
    base = {"complete": False, "regs": [_reg("HO-FUND-001", "FUND", ["KXNATGASD"]), _reg("HO-FUND-002", "FUND", ["KXBRENTW", "KXNATGASW"]),
                                         _reg("HO-P1-001", "P1", ["KXBRENTD"]), _reg("HO-P9-001", "P9", ["KXX"])],
            "looks": [], "board": [], "series_by_pod": SBP}
    base.update(kw)
    return base


LIVE = {"P1", "P2", "P3"}


def test_no_look_job_until_the_backfill_is_complete_then_one_per_owner():
    assert dispatch.evidence_jobs(NOW, _ev(), LIVE) == []
    jobs = dispatch.evidence_jobs(NOW, _ev(complete=True), LIVE)
    assert [(j["kind"], j["role"], j["pod"]) for j in jobs] == [("look", "RESEARCH", None), ("look", "QUANT", "P1")]
    assert "HO-FUND-001, HO-FUND-002" in jobs[0]["why"] and "HO-P1-001" in jobs[1]["why"]
    assert "HO-P9-001" not in " ".join(j["why"] for j in jobs)            # a dead desk's registration is nobody's job
    assert "--partial" in jobs[0]["why"] and "3.02" in jobs[0]["why"]
    assert [j["key"] for j in jobs] == ["HO-FUND-001+HO-FUND-002", "HO-P1-001"]
    # an ID that has been looked at leaves the list; when all of an owner's are made the job is gone
    ev = _ev(complete=True, looks=[_look("HO-FUND-001", "FUND", "NOT CONFIRMED: +0.10 a close day"), _look("HO-P1-001", "P1", "TOO FEW DAYS: 3")])
    jobs = dispatch.evidence_jobs(NOW, ev, LIVE)
    assert [(j["kind"], j["pod"]) for j in jobs] == [("look", None)] and "HO-FUND-001" not in jobs[0]["why"]


def test_backfill_complete_follows_the_vaults_rule():
    h = lambda **st: {"stats": {"history": st}}                         # noqa: E731
    assert dispatch.backfill_complete(h(todo=0, series_done=55, series=55))
    assert not dispatch.backfill_complete(h(todo=12791, series_done=55, series=55))
    assert not dispatch.backfill_complete(h(todo=0, series_done=54, series=55))
    assert not dispatch.backfill_complete(h(todo=0, series_done=55, series=55, halt="size cap"))
    assert not dispatch.backfill_complete({"stats": {}}) and not dispatch.backfill_complete(None)


def test_a_look_job_sits_ahead_of_the_streams_and_is_offered_once_per_set_of_unmade_looks():
    jobs = dispatch.evidence_jobs(NOW, _ev(complete=True), LIVE)
    items = _plan(evidence=jobs)
    looks = [i for i in items if i["kind"] == "look"]
    assert len(looks) == 2 and all(i["prio"] == 1 for i in looks)
    first_stream = min(n for n, i in enumerate(items) if i["prio"] >= 2)
    assert max(n for n, i in enumerate(items) if i["kind"] == "look") < first_stream
    done = [{"ts": NOW, "status": "done", "id": i["id"], "kind": "look", "role": i["role"], "pod": i["pod"]} for i in looks]
    assert not [i for i in _plan(evidence=jobs, sessions=done) if i["kind"] == "look"]          # closed: not again
    tomorrow = NOW + 86400
    again = dispatch.evidence_jobs(tomorrow, _ev(complete=True), LIVE)       # looks left unspent on purpose: no bell a day
    assert not [i for i in _plan(now=tomorrow, health={"ts": tomorrow}, evidence=again, sessions=done) if i["kind"] == "look"]
    # one of the fund's two was made: the set changed, so the one left is offered; a new registration is a new job too
    ev = _ev(complete=True, looks=[_look("HO-FUND-001", "FUND", "NOT CONFIRMED: x")])
    ev["regs"].append(_reg("HO-P1-002", "P1", ["KXBRENTW"]))
    left = [i["id"] for i in _plan(evidence=dispatch.evidence_jobs(NOW, ev, LIVE), sessions=done) if i["kind"] == "look"]
    assert left == ["look:-:HO-FUND-002", "look:P1:HO-P1-001+HO-P1-002"]
    assert not [i for i in _plan(evidence=None) if i["kind"] in ("look", "verdict")]           # old callers: nothing new


def test_a_confirmed_fund_look_is_work_for_every_desk_that_holds_a_series():
    ev = _ev(complete=True, looks=[_look("HO-FUND-002", "FUND", "CONFIRMED out of sample: +14.00 a close day, t 3.40 on 30 hold-out close days")])
    v = [j for j in dispatch.evidence_jobs(NOW, ev, LIVE) if j["kind"] == "verdict"]
    # (2027-01-01 18:45Z: a pooled CONFIRMED look that is work for two or more desks is also ONE unit for the CIO, who
    # says which desk takes which series; the plan offers it ahead of the desks')
    assert [(j["role"], j["pod"], j["key"]) for j in v] == [("PM", "P1", "HO-FUND-002:CONFIRMED"), ("PM", "P3", "HO-FUND-002:CONFIRMED"),
                                                            ("CIO", None, "HO-FUND-002:CONFIRMED")]
    assert "seat" in v[0]["why"] and "results/HO-FUND-002.md" in v[0]["why"]
    items = _plan(evidence=v)
    assert [i["id"] for i in items if i["kind"] == "verdict"] == ["verdict:-:HO-FUND-002:CONFIRMED", "verdict:P1:HO-FUND-002:CONFIRMED",
                                                                  "verdict:P3:HO-FUND-002:CONFIRMED"]
    done = [{"ts": NOW, "status": "done", "id": "verdict:P1:HO-FUND-002:CONFIRMED", "kind": "verdict", "role": "PM", "pod": "P1"}]
    assert [i["pod"] for i in _plan(evidence=v, sessions=done) if i["kind"] == "verdict"] == [None, "P3"]      # once, for good
    # a fund look whose series no live desk holds goes to the CIO
    ev = _ev(regs=[_reg("HO-FUND-009", "FUND", ["KXNOBODY"])], looks=[_look("HO-FUND-009", "FUND", "CONFIRMED out of sample: x")])
    v = dispatch.evidence_jobs(NOW, ev, LIVE)
    assert [(j["role"], j["pod"]) for j in v] == [("CIO", None)] and "name the desk" in v[0]["why"]
    assert [i["id"] for i in _plan(evidence=v) if i["role"] == "CIO"] == ["verdict:-:HO-FUND-009:CONFIRMED"]


def test_only_decisive_looks_make_a_job():
    def kinds(verdict, partial=False, pod="P1", rid="HO-P1-001"):
        ev = _ev(looks=[_look(rid, pod, verdict, partial)])
        return [(j["kind"], j["pod"], j["key"]) for j in dispatch.evidence_jobs(NOW, ev, LIVE)]
    assert kinds("REJECTED: -1.20 a close day over 40 hold-out close days") == [("verdict", "P1", "HO-P1-001:REJECTED")]
    assert kinds("NOT CONFIRMED: no losing day in 30 (a short-tail book ...)") == []
    assert kinds("NOT CONFIRMED: +0.40 a close day, t 1.10 on 40 hold-out close days") == []
    assert kinds("TOO FEW DAYS: 4 close days in the hold-out, 20 needed (the look is spent)") == []
    assert kinds("CONFIRMED out of sample: +1.00", partial=True) == []          # a look on a moving window is no evidence
    assert kinds("something new") == [] and kinds(None) == []
    assert kinds("CONFIRMED out of sample: +1.00", pod="P9", rid="HO-P9-001") == []     # the desk is gone


def test_board_rows_become_pm_jobs_once_per_class():
    def row(verdict, state="open", pod="P3", rid="FW-P3-001"):
        return {"id": rid, "pod": pod, "file": "strategies/p3_natgas/x.py", "state": state, "verdict": verdict,
                "settings": {"series": ["KXNATGASD"]}, "unit": "day", "units": {"n": 21}}
    def keys(*rows):
        return [(j["role"], j["pod"], j["key"]) for j in dispatch.evidence_jobs(NOW, _ev(board=list(rows)), LIVE)]
    assert keys(row("CONFIRMED FORWARD: +2.10 a day, t 3.40 on 21 forward days against the bar 3.12")) == [("PM", "P3", "FW-P3-001:CONFIRMED FORWARD")]
    assert keys(row("LOSING FORWARD: -3.00 a day, t -2.40 on 11 days: close it and write the null")) == [("PM", "P3", "FW-P3-001:LOSING FORWARD")]
    assert keys(row("REJECTED FORWARD: -0.10 a day over 22 forward days")) == [("PM", "P3", "FW-P3-001:REJECTED FORWARD")]
    for quiet in ("TOO FEW DAYS: 3 of 20 forward days", "NOT CONFIRMED: +0.50 a day, t 1.00", "NO CLOSED BET since registration",
                  "VOID (file changed since registration): the record ended"):
        assert keys(row(quiet)) == []
    assert keys(row("LOSING FORWARD: x", state="closed")) == []                    # a closed row is finished business
    assert keys(row("LOSING FORWARD: x", pod="P9")) == []
    # a FUND row is work for every desk that holds its series
    assert keys(row("CONFIRMED FORWARD: x", pod="FUND", rid="FW-FUND-001")) == [("PM", "P3", "FW-FUND-001:CONFIRMED FORWARD")]
    j = dispatch.evidence_jobs(NOW, _ev(board=[row("LOSING FORWARD: -3.00 a day")]), LIVE)[0]
    assert "forward.py close" in j["why"]
    # the class change is a new job; the old class's done id does not block it
    done = [{"ts": NOW, "status": "done", "id": "verdict:P3:FW-P3-001:LOSING FORWARD", "kind": "verdict", "role": "PM", "pod": "P3"}]
    assert not [i for i in _plan(evidence=[j], sessions=done) if i["kind"] == "verdict"]
    j2 = dispatch.evidence_jobs(NOW, _ev(board=[row("REJECTED FORWARD: -0.1")]), LIVE)
    assert [i["id"] for i in _plan(evidence=j2, sessions=done) if i["kind"] == "verdict"] == ["verdict:P3:FW-P3-001:REJECTED FORWARD"]


def test_evidence_for_a_pod_that_is_not_live_is_dropped_by_the_plan():
    j = [{"kind": "verdict", "role": "PM", "pod": "P7", "key": "FW-P7-001:LOSING FORWARD", "why": "x"}]
    assert not [i for i in _plan(evidence=j) if i["kind"] == "verdict"]


def test_desk_evidence_lines_say_what_the_vault_and_the_board_hold():
    board = [{"id": "FW-P3-001", "pod": "P3", "file": "strategies/p3_natgas/a.py", "state": "open", "verdict": "TOO FEW DAYS: 3 of 20", "unit": "day", "units": {"n": 3}},
             {"id": "FW-P3-000", "pod": "P3", "file": "b.py", "state": "closed", "verdict": "LOSING FORWARD: x"},
             {"id": "FW-P1-001", "pod": "P1", "file": "c.py", "state": "open", "verdict": "NO CLOSED BET since registration"}]
    ev = _ev(board=board, looks=[_look("HO-FUND-001", "FUND", "CONFIRMED out of sample: +10.00")])
    lines = dispatch.desk_evidence_lines("P3", ev)
    assert lines[0] == "  hold-out HO-FUND-001 (FUND): CONFIRMED out of sample"
    assert lines[1] == "  hold-out HO-FUND-002 (FUND): registered, waits for the backfill"
    assert lines[2] == "  board FW-P3-001 a.py: TOO FEW DAYS (3 days)"
    assert lines[-1].startswith("  board: 1 of 6 open for P3") and "forward.py register" in lines[-1]
    assert not any("HO-P1-001" in ln or "FW-P1" in ln or "FW-P3-000" in ln for ln in lines)
    assert "can be made now" in dispatch.desk_evidence_lines("P1", _ev(complete=True))[0]
    assert dispatch.desk_evidence_lines("P2", None) == ["  board: 0 of 6 open for P2: a gated file you do not seat goes on it this shift (scripts/forward.py register)"]


def test_read_evidence_tolerates_missing_and_broken_files(tmp_path):
    ev = dispatch.read_evidence(tmp_path, None)                                      # nothing there at all
    assert ev == {"complete": False, "regs": [], "looks": [], "board": [], "series_by_pod": {}, "leads": {}, "results": {}}
    assert dispatch.evidence_jobs(NOW, ev, LIVE) == []
    pre = tmp_path / "research" / "holdout" / "prereg"
    pre.mkdir(parents=True)
    (pre / "HO-P1-001.json").write_text('{"id": "HO-P1-001", "pod": "P1", "args": {"series": ["KXBRENTD"]}}')
    (pre / "HO-P1-002.json").write_text("{not json")
    (pre / "HO-P1-003.json").write_text('{"pod": "P1"}')                             # no id
    (tmp_path / "research" / "holdout" / "LOOKS.jsonl").write_text('garbage\n{"id": "HO-P1-001", "pod": "P1", "verdict": "REJECTED: -1"}\n[1]\n')
    (tmp_path / "research" / "forward").mkdir()
    (tmp_path / "research" / "forward" / "board.json").write_text('{"rows": [{"id": "FW-P1-001", "pod": "P1", "state": "open", "verdict": "LOSING FORWARD: x"}, 7]}')
    (tmp_path / "config").mkdir()
    (tmp_path / "config" / "fund.json").write_text('{"universe": {"series_by_pod": {"P1": ["KXBRENTD"]}}}')
    ev = dispatch.read_evidence(tmp_path, {"stats": {"history": {"todo": 0, "series_done": 2, "series": 2}}})
    assert ev["complete"] and [r["id"] for r in ev["regs"]] == ["HO-P1-001"] and len(ev["looks"]) == 1 and len(ev["board"]) == 1
    keys = sorted(j["key"] for j in dispatch.evidence_jobs(NOW, ev, LIVE))
    assert keys == ["FW-P1-001:LOSING FORWARD", "HO-P1-001:REJECTED"]                 # looked at: no look job, two verdicts
    (tmp_path / "research" / "forward" / "board.json").write_text("[]")
    assert dispatch.read_evidence(tmp_path, None)["board"] == []


def test_the_repos_own_registrations_become_look_jobs_when_the_backfill_ends():
    """On the real tree: seven registrations today, none looked at; nothing is offered until `todo` is 0."""
    ev = dispatch.read_evidence(dispatch.ROOT, {"stats": {"history": {"todo": 5, "series_done": 55, "series": 55}}})
    assert not [j for j in dispatch.evidence_jobs(NOW, ev, {f"P{n}" for n in range(1, 9)}) if j["kind"] == "look"]
    ev = dispatch.read_evidence(dispatch.ROOT, {"stats": {"history": {"todo": 0, "series_done": 55, "series": 55}}})
    looked = {lk.get("id") for lk in ev["looks"]}
    want = sorted({("FUND" if r["pod"] == "FUND" else r["pod"]) for r in ev["regs"] if r["id"] not in looked})
    jobs = [j for j in dispatch.evidence_jobs(NOW, ev, {f"P{n}" for n in range(1, 9)}) if j["kind"] == "look"]
    assert sorted((j["pod"] or "FUND") for j in jobs) == want
    for j in jobs:
        assert j["role"] == ("QUANT" if j["pod"] else "RESEARCH")


def test_a_fund_look_on_a_desks_own_file_is_that_desks_job_alone():
    reg = {"id": "HO-FUND-004", "pod": "FUND", "tool": "backtest",
           "args": {"file": "strategies/p3_natgas/p3_natgas_shoulder_sell_m1.py", "series": ["KXAAAGASD"]}}
    ev = _ev(regs=[reg], looks=[_look("HO-FUND-004", "FUND", "CONFIRMED out of sample: +1.40 a close day")])
    assert [(j["role"], j["pod"]) for j in dispatch.evidence_jobs(NOW, ev, LIVE)] == [("PM", "P3")]      # not P2 and P4, which hold the series
    reg["args"]["file"] = "strategies/p9_gone/x.py"                                                       # the file's desk is dead: by series
    assert [j["pod"] for j in dispatch.evidence_jobs(NOW, ev, LIVE)] == ["P2"]
    reg["args"]["file"] = "strategies/p3_natgas/p3_natgas_shoulder_sell_m1.py"
    assert any("HO-FUND-004" in ln for ln in dispatch.desk_evidence_lines("P3", ev))                       # and in the desk's lines
    assert not any("HO-FUND-004" in ln for ln in dispatch.desk_evidence_lines("P2", ev))
    row = {"id": "FW-FUND-002", "pod": "FUND", "file": "strategies/p1_crude/a.py", "state": "open", "verdict": "LOSING FORWARD: x",
           "settings": {"series": ["KXNATGASD"]}}
    assert [j["pod"] for j in dispatch.evidence_jobs(NOW, _ev(board=[row]), LIVE)] == ["P1"]


def _lead(pool, reading="SURVIVES THE SCAN", kind="series", **kw):
    base = {"pool": pool, "kind": kind, "window": "1h", "band": [10, 25], "side": "no", "n": 49, "events": 49, "mean": 10.85,
            "t": 4.98, "lost": 2, "reading": reading, "by": "2027-02-17", "by_half": "2027-07-05"}
    base.update(kw)
    return base


def test_desk_lead_lines_are_the_desks_own_series_in_table_order_with_what_is_on_file():
    tab = {"m": 798, "cells": [_lead("KXNATGASD"), _lead("DAILY", kind="group"), _lead("KXBRENTD", "LEAD UNDER THE SCAN'S BAR", t=2.5),
                               _lead("KXNATGASW", "UNPROVEN (no losing day)"), _lead("KXX"), {"pool": "KXNATGASD", "kind": "series"}]}
    board = [{"id": "FW-P3-001", "pod": "P3", "state": "open", "settings": {"series": ["KXNATGASD"]}},
             {"id": "FW-P3-009", "pod": "P3", "state": "closed", "settings": {"series": ["KXNATGASD"]}}]
    ev = _ev(leads=tab, board=board)
    p3 = dispatch.desk_lead_lines("P3", ev)
    assert len(p3) == 1 and p3[0].startswith("  lead KXNATGASD NO at YES 10-25c, 1h before the settle: +10.85c a close day, t 4.98, "
                                             "2 losing of 49 days in sample (SURVIVES THE SCAN); the board could read it by 2027-02-17 "
                                             "(at half the mean 2027-07-05)")
    assert p3[0].endswith("[records already on this series, check none is this cell: FW-P3-001, HO-FUND-001]")      # the closed row is not named
    p1 = dispatch.desk_lead_lines("P1", ev)
    assert len(p1) == 1 and "KXBRENTD" in p1[0] and "t 2.50" in p1[0] and p1[0].endswith("[records already on this series, check none is this cell: HO-P1-001]")
    assert dispatch.desk_lead_lines("P2", ev) == []                      # no row on its series: no line
    assert dispatch.desk_lead_lines("P3", _ev()) == [] and dispatch.desk_lead_lines("P3", None) == []
    assert dispatch.desk_lead_lines("P3", _ev(leads="broken")) == [] and dispatch.desk_lead_lines("P3", _ev(leads={"cells": "x"})) == []
    many = {"cells": [_lead("KXNATGASD", window=f"{h}h") for h in (1, 2, 3, 6, 12)]}
    assert len(dispatch.desk_lead_lines("P3", _ev(leads=many))) == 3     # at most three a job


def test_read_evidence_carries_the_lead_table_and_survives_its_absence(tmp_path):
    assert dispatch.read_evidence(tmp_path)["leads"] == {}
    (tmp_path / "research" / "leads").mkdir(parents=True)
    (tmp_path / "research" / "leads" / "latest.json").write_text('{"m": 3, "cells": []}')
    assert dispatch.read_evidence(tmp_path)["leads"] == {"m": 3, "cells": []}
    (tmp_path / "research" / "leads" / "latest.json").write_text("[1, 2]")
    assert dispatch.read_evidence(tmp_path)["leads"] == {}


# ------------------------------------------------------------------ one verdict shift a desk (Fable run 2027-01-01 18:45Z)
TABLE = """# Hold-out look HO-FUND-005 (FUND, cell)

## Per series, by event (candle closes)

| series | events | rungs | mean mid | YES hit | net / event | t | losing events | worst event | first half | second half |
|---|---|---|---|---|---|---|---|---|---|---|
| KXAAAGASD | 69 | 78 | 15.7c | 0.06 | +6.42c | 2.04 | 5 | -91.6c | +3.78c | +8.99c |
| KXBRENTD | 48 | 54 | 16.4c | 0.09 | +3.90c | 0.89 | 5 | -87.8c | +6.86c | +0.94c |
| KXDIESELD | 2 | 2 | 13.0c | 0.50 | -38.27c | n/a | 1 | -85.9c | +9.37c | -85.90c |
| KXGOLDD | 36 | 37 | 16.0c | 0.00 | +13.97c | 22.28 | 0 | +8.4c | +13.45c | +14.48c |
| KXTTFD | 0 | 0 | n/a | n/a | n/a | n/a | 0 | n/a | n/a | n/a |

## The pool by close day, and the other side of the ladder

| pool | close days | events | net / day | t | losing days | worst day | first half | second half |
|---|---|---|---|---|---|---|---|---|
| this cell (NO 10-25c) | 124 | 267 | +8.25c | 5.61 | 18 | -85.9c | +9.76c | +6.74c |
"""
POOL_SBP = {"P1": ["KXBRENTD"], "P2": ["KXAAAGASD", "KXBRENTD"], "P3": ["KXTTFD", "KXNATGASD"], "P6": ["KXGOLDD"]}
POOL_LIVE = {"P1", "P2", "P3", "P6"}


def _pool_ev(**kw):
    reg = {"id": "HO-FUND-005", "pod": "FUND", "tool": "cell",
           "args": {"series": ["KXAAAGASD", "KXBRENTD", "KXDIESELD", "KXGOLDD", "KXTTFD"], "band": [10, 25], "side": "no", "h": [0.5, 1.5]}}
    leads = {"cells": [{"pool": "KXAAAGASD", "kind": "series", "window": "1h", "band": [10, 25], "side": "no", "n": 39, "mean": 9.096, "t": 2.564},
                       {"pool": "KXGOLDD", "kind": "series", "window": "6h", "band": [10, 25], "side": "no", "n": 66, "mean": 8.2, "t": 2.88}],
             "rest": [["KXGOLDD", "1h", 10, 25, "no", 29, 4.26, 0.76, "NOT TOLD APART FROM LUCK"],
                      ["KXGOLDD", "1h", 75, 90, "yes", 29, -1.0, -0.2, "x"], "junk", ["short"]]}
    base = {"complete": True, "regs": [reg, _reg("HO-P6-002", "P6", ["KXSILVERD"])],
            "looks": [_look("HO-FUND-005", "FUND", "CONFIRMED out of sample: +8.25 a close day, t 5.61 on 124 hold-out close days")],
            "board": [{"id": "FW-P6-001", "pod": "P6", "file": "strategies/p6_metals/p6_gold_shoulder.py", "state": "open",
                       "settings": {"series": ["KXGOLDD"]}, "verdict": "TOO FEW DAYS: 1 of 20"},
                      {"id": "FW-P3-001", "pod": "P3", "file": "strategies/p3_natgas/x.py", "state": "open",
                       "settings": {"series": ["KXNATGASD"]}, "verdict": "TOO FEW DAYS"}],
            "series_by_pod": POOL_SBP, "leads": leads, "results": {"HO-FUND-005": dispatch.parse_series_table(TABLE)}}
    base.update(kw)
    return base


def _pool_plan(ev, sessions=()):
    return [i for i in _plan(state=_state(P1="green", P2="green", P3="green", P6="green"), sessions=list(sessions),
                             evidence=dispatch.evidence_jobs(NOW, ev, POOL_LIVE)) if i["kind"] == "verdict"]


def test_the_per_series_table_of_a_look_is_read_by_header_and_never_raises():
    t = dispatch.parse_series_table(TABLE)
    assert t["KXGOLDD"] == {"events": 36, "net": 13.97, "t": 22.28, "lost": 0}
    assert t["KXDIESELD"] == {"events": 2, "net": -38.27, "t": None, "lost": 1}          # "n/a" is None, not 0
    assert t["KXTTFD"]["events"] == 0 and "this cell (NO 10-25c)" not in t             # the pool table is another section
    for bad in ("", None, "## Per series\n| a | b |\n|---|---|\n| x | y |", "## Per series\n| series | events |\n| KXA | many |", 7):
        assert dispatch.parse_series_table(bad) in ({}, {"KXA": {"events": 0, "net": None, "t": None, "lost": None}})
    # the repo's own results files: every cell look has a table, and its rows are the rows of the file
    root = dispatch.ROOT / "research" / "holdout" / "results"
    for f in sorted(root.glob("HO-*.md")):
        text = f.read_text(encoding="utf-8")
        rows = dispatch.parse_series_table(text)
        if "## Per series" in text:
            assert rows and all(r["events"] >= 0 for r in rows.values()), f.name
            assert len(rows) == sum(1 for ln in text.split("## Per series", 1)[1].split("\n## ", 1)[0].splitlines() if ln.startswith("| KX")), f.name


def test_a_pooled_look_goes_only_to_desks_whose_series_are_in_it_with_their_rows_from_both_samples():
    units = [j for j in dispatch.evidence_jobs(NOW, _pool_ev(), POOL_LIVE) if j["kind"] == "verdict"]
    assert [(j["role"], j["pod"]) for j in units] == [("PM", "P1"), ("PM", "P2"), ("PM", "P6"), ("CIO", None)]   # P3: KXTTFD has no event
    by = {j["pod"]: j for j in units}
    assert by["P6"]["rank"] == 22.28 and by["P1"]["rank"] == 0.89 and by["P2"]["rank"] == 2.04
    assert "KXGOLDD out of sample +13.97c an event, t 22.28, 0 losing of 36 / in sample +4.26c a close day, t 0.76 on 29 days" in by["P6"]["why"]
    assert "KXAAAGASD out of sample +6.42c an event, t 2.04, 5 losing of 69 / in sample +9.10c a close day, t 2.56 on 39 days" in by["P2"]["why"]
    assert "KXBRENTD out of sample +3.90c an event, t 0.89, 5 losing of 48. A per-series row" in by["P1"]["why"]      # no sample row on file: none invented
    assert all("was not registered" in by[p]["why"] and "weaker" in by[p]["why"] for p in ("P1", "P2", "P6"))
    assert "KXGOLDD" not in by["P1"]["why"]                                            # a desk reads its own series only
    cio = by[None]
    assert "KXGOLDD: P6" in cio["why"] and "KXBRENTD: P1, P2" in cio["why"] and "FW-P6-001 p6_gold_shoulder.py (P6)" in cio["why"]
    assert "FW-P3-001" not in cio["why"] and "You allocate, you do not seat" in cio["why"]
    # no table (a backtest look, an unreadable file): the old rule, every holder, rank 0, no CIO row text to invent
    old = [j for j in dispatch.evidence_jobs(NOW, _pool_ev(results={}), POOL_LIVE) if j["kind"] == "verdict"]
    assert [j["pod"] for j in old] == ["P1", "P2", "P3", "P6", None] and all(j["rank"] == 0.0 for j in old[:4])
    # a cell that is not one of the lead grid's says so instead of printing a sample row
    ev = _pool_ev()
    ev["regs"][0]["args"]["h"] = [0.0, 2.0]
    assert "no in-sample row" in [j for j in dispatch.evidence_jobs(NOW, ev, POOL_LIVE) if j["pod"] == "P6" and j["kind"] == "verdict"][0]["why"]
    # one desk only: nothing for the CIO to allocate
    solo = [j for j in dispatch.evidence_jobs(NOW, _pool_ev(series_by_pod={"P6": ["KXGOLDD"]}), POOL_LIVE) if j["kind"] == "verdict"]
    assert [(j["role"], j["pod"]) for j in solo] == [("PM", "P6")]
    # REJECTED: no allocation to make
    rej = _pool_ev(looks=[_look("HO-FUND-005", "FUND", "REJECTED: -0.02 a close day over 41 hold-out close days")])
    assert [j["pod"] for j in dispatch.evidence_jobs(NOW, rej, POOL_LIVE) if j["kind"] == "verdict"] == ["P1", "P2", "P6"]


def test_a_desks_verdicts_are_one_job_the_cio_first_then_the_desk_with_the_evidence():
    ev = _pool_ev()
    ev["looks"].append(_look("HO-P6-002", "P6", "REJECTED: -0.30 a close day over 54 hold-out close days"))
    items = _pool_plan(ev)
    assert [i["id"] for i in items] == ["verdict:-:HO-FUND-005:CONFIRMED", "verdict:P6:HO-FUND-005:CONFIRMED+HO-P6-002:REJECTED",
                                        "verdict:P2:HO-FUND-005:CONFIRMED", "verdict:P1:HO-FUND-005:CONFIRMED"]
    assert all(i["prio"] == 1 for i in items)
    p6 = items[1]["why"]
    assert p6.startswith("2 verdicts came in for P6: ONE shift") and "(1) hold-out look HO-FUND-005 is CONFIRMED" in p6 and "(2) hold-out look HO-P6-002 is REJECTED" in p6
    assert not items[2]["why"].startswith("1 verdicts")                               # one unit keeps its old text and its old id


def test_a_finished_or_claimed_verdict_job_covers_each_of_its_units_for_good():
    ev = _pool_ev()
    ev["looks"].append(_look("HO-P6-002", "P6", "REJECTED: -0.30 a close day over 54 hold-out close days"))
    grouped = "verdict:P6:HO-FUND-005:CONFIRMED+HO-P6-002:REJECTED"
    done = [{"ts": NOW, "status": "done", "id": grouped, "kind": "verdict", "role": "PM", "pod": "P6"}]
    assert [i["pod"] for i in _pool_plan(ev, done)] == [None, "P2", "P1"]
    # an id written before the grouping (one unit) still covers its unit: the desk is asked only what is new
    old = [{"ts": NOW, "status": "done", "id": "verdict:P6:HO-P6-002:REJECTED", "kind": "verdict", "role": "PM", "pod": "P6"}]
    assert "verdict:P6:HO-FUND-005:CONFIRMED" in [i["id"] for i in _pool_plan(ev, old)]
    # a verdict that arrives after the desk's job was finished is a new job holding only that verdict
    ev["regs"].append(_reg("HO-P6-003", "P6", ["KXGOLDD"]))
    ev["looks"].append(_look("HO-P6-003", "P6", "CONFIRMED out of sample: +3.00 a close day, t 3.50"))
    assert [i["id"] for i in _pool_plan(ev, done) if i["pod"] == "P6"] == ["verdict:P6:HO-P6-003:CONFIRMED"]
    # a live claim holds its units (no second job for the same verdicts); an expired one gives them back
    live = [{"ts": NOW, "status": "claimed", "expires": NOW + 600, "id": grouped, "kind": "verdict", "role": "PM", "pod": "P6"}]
    assert [i["id"] for i in _pool_plan(ev, live) if i["pod"] == "P6"] == ["verdict:P6:HO-P6-003:CONFIRMED"]
    dead = [dict(live[0], expires=NOW - 1)]
    assert [i["id"] for i in _pool_plan(ev, dead) if i["pod"] == "P6"] == ["verdict:P6:HO-FUND-005:CONFIRMED+HO-P6-002:REJECTED+HO-P6-003:CONFIRMED"]
    # another desk's finished job covers nothing of this desk's
    other = [{"ts": NOW, "status": "done", "id": "verdict:P2:HO-FUND-005:CONFIRMED", "kind": "verdict", "role": "PM", "pod": "P2"}]
    assert [i["pod"] for i in _pool_plan(ev, other)] == [None, "P6", "P1"]
    assert dispatch.verdict_units(["verdict:P6:A:X+B:Y", "verdict:-:C:Z", "look:P6:A+B", "quant:P6:2027010118", None]) == {
        ("P6", "A:X"), ("P6", "B:Y"), ("-", "C:Z")}


def test_no_verdict_is_lost_by_the_grouping_and_looks_stay_ahead():
    ev = _pool_ev(complete=True)
    ev["regs"].append(_reg("HO-P1-009", "P1", ["KXBRENTD"]))                              # an unmade look
    units = dispatch.evidence_jobs(NOW, ev, POOL_LIVE)
    grouped = dispatch.group_verdicts(units)
    assert [j["kind"] for j in grouped][:2] == ["look", "look"] and {j["kind"] for j in grouped[2:]} == {"verdict"}
    want = {(j["pod"] or "-", j["key"]) for j in units if j["kind"] == "verdict"}
    assert dispatch.verdict_units(f"verdict:{j['pod'] or '-'}:{j['key']}" for j in grouped if j["kind"] == "verdict") == want
    assert dispatch.group_verdicts(units, want) == [j for j in units if j["kind"] == "look"]
    assert dispatch.group_verdicts([]) == [] and dispatch.group_verdicts(None) == []


def test_the_repos_own_verdicts_are_one_job_a_desk():
    """The live repo: every (desk, ID, class) the vault makes is in exactly one job, and no desk has two."""
    ev = dispatch.read_evidence(dispatch.ROOT, None)
    live = {f"P{n}" for n in range(1, 9)}
    units = [j for j in dispatch.evidence_jobs(NOW, ev, live) if j["kind"] == "verdict"]
    jobs = [j for j in dispatch.group_verdicts(units) if j["kind"] == "verdict"]
    pods = [j["pod"] for j in jobs]
    assert len(pods) == len(set(pods))
    assert sorted(u for j in jobs for u in j["key"].split("+")) == sorted(j["key"] for j in units)
    if any(j["key"] == "HO-FUND-005:CONFIRMED" for j in units):
        assert pods[0] is None                                                          # the CIO's allocation first
        assert "P3" not in [j["pod"] for j in units if j["key"] == "HO-FUND-005:CONFIRMED"]       # KXTTFD: no rung in the look
        p6 = next(j for j in units if j["pod"] == "P6" and j["key"] == "HO-FUND-005:CONFIRMED")["why"]
        assert "KXGOLDD out of sample" in p6 and "/ in sample" in p6


# ---- the size card is read by the dispatcher (2027-01-02 06:45Z) -------------------------------------------------
import json as _json  # noqa: E402

CARD = """# Size card: {look} on KXAAAGASD, KXDIESELD for {pod}

Cell: buy NO on rungs. Look: CONFIRMED.

{line}

Contracts an event at the card's stake: 36.

{seat}

## What an allocation buys
"""
CARD_OK = "**The card: $37.00 an event on a bot holding $1,250; the bot ladder binds.** Expected $5.39 a week."
CARD_PROBE = "**PROBE ONLY: $20.00 an event, because at the plan rate the cell makes -0.22c a contract.**"


def _seat_line(bot, cap, capital, pct, halve=54, rookie=True):
    return (f"**{bot} is seated at ${cap} an event on ${capital}{' (Rookie: half of $2,500)' if rookie else ''}: {pct}% of the card; "
            f"at that stake {halve}% of paths halve it in 20 bet days.** The trader can go to $200 inside the file's BANDS.")


def _size_repo(tmp_path, cards, bots, accounts=None, overrides=None):
    (tmp_path / "research" / "size").mkdir(parents=True)
    (tmp_path / "fund").mkdir()
    (tmp_path / "data" / "accounts").mkdir(parents=True)
    for name, text in cards.items():
        (tmp_path / "research" / "size" / name).write_text(text, encoding="utf-8")
    (tmp_path / "fund" / "roster.json").write_text(_json.dumps({"bots": bots}))
    for bot, a in (accounts or {}).items():
        (tmp_path / "data" / "accounts" / f"{bot}.json").write_text(_json.dumps(a))
    for pod, o in (overrides or {}).items():
        (tmp_path / "pods" / pod).mkdir(parents=True)
        (tmp_path / "pods" / pod / "overrides.json").write_text(_json.dumps(o))
    return dispatch.read_size_cards(tmp_path)


def test_a_size_card_is_parsed_from_its_text_and_anything_else_is_no_card():
    c = dispatch.parse_size_card(CARD.format(look="HO-FUND-005", pod="P4", line=CARD_OK, seat=_seat_line("P4-07", "100", "1,250", 270)))
    assert (c["look"], c["pod"], c["series"], c["probe"], c["stake"], c["capital"]) == ("HO-FUND-005", "P4", ["KXAAAGASD", "KXDIESELD"], False, 37.0, 1250.0)
    assert (c["seat"]["bot"], c["seat"]["cap"], c["seat"]["capital"], c["seat"]["pct"], c["seat"]["halve"]) == ("P4-07", 100.0, 1250.0, 270, 54)
    assert c["seat"]["note"].startswith("The trader can go to $200")
    p = dispatch.parse_size_card(CARD.format(look="HO-FUND-003", pod="P4", line=CARD_PROBE, seat=""))
    assert p["probe"] and p["stake"] == 20.0 and p["capital"] is None and p["seat"] is None
    for bad in (None, "", "# Size card: X on Y for P4\n\nno card line", "**The card: $37.00 an event**", 7):
        assert dispatch.parse_size_card(bad) is None


def test_a_seat_over_its_card_or_under_half_a_confirmed_one_is_a_unit_and_a_small_probe_is_not(tmp_path):
    cards = _size_repo(tmp_path, {
        "a.md": CARD.format(look="HO-FUND-005", pod="P4", line=CARD_OK, seat=_seat_line("P4-07", "100", "1,250", 270)),
        "b.md": CARD.format(look="HO-FUND-003", pod="P4", line=CARD_PROBE, seat=_seat_line("P4-08", "75.00", "1,250", 375, 10)),
        "c.md": CARD.format(look="HO-FUND-005", pod="P6", line=CARD_OK, seat=_seat_line("P6-06", "10.00", "1,250", 27, 0)),
        "d.md": CARD.format(look="HO-FUND-003", pod="P3", line=CARD_PROBE, seat=_seat_line("P3-05", "5.00", "1,250", 25, 0)),
        "e.md": CARD.format(look="HO-FUND-005", pod="P1", line=CARD_OK, seat=_seat_line("P1-09", "40.00", "1,250", 108, 12)),
        "f.md": CARD.format(look="HO-FUND-005", pod="P2", line=CARD_OK, seat=_seat_line("P2-01", "100", "1,250", 270)),
        "g.md": "not a card"},
        bots=[{"id": b, "pod": b[:2]} for b in ("P4-07", "P4-08", "P6-06", "P3-05", "P1-09")] + [{"id": "P2-01", "pod": "P2", "retired": 1}])
    units = {u["key"]: u for u in dispatch.size_units(cards)}
    assert sorted(units) == ["P4-07~HO-FUND-005~100on1250", "P4-08~HO-FUND-003~75on1250", "P6-06~HO-FUND-005~10on1250"]
    assert "270% of its size card" in units["P4-07~HO-FUND-005~100on1250"]["why"] and "54% of paths" in units["P4-07~HO-FUND-005~100on1250"]["why"]
    assert "pods/P4/allocations.json" in units["P4-07~HO-FUND-005~100on1250"]["why"]
    assert "Over a PROBE card" in units["P4-08~HO-FUND-003~75on1250"]["why"] and "allocations.json" not in units["P4-08~HO-FUND-003~75on1250"]["why"]
    assert "Under half the card" in units["P6-06~HO-FUND-005~10on1250"]["why"]
    jobs = dispatch.size_jobs(cards)
    assert [(j["pod"], j["kind"], j["role"]) for j in jobs] == [("P4", "size", "PM"), ("P6", "size", "PM")]
    assert jobs[0]["key"] == "P4-07~HO-FUND-005~100on1250+P4-08~HO-FUND-003~75on1250" and jobs[0]["why"].startswith("2 seats")


def test_the_seat_is_read_as_it_stands_and_an_old_card_is_named_old(tmp_path):
    text = CARD.format(look="HO-FUND-005", pod="P4", line=CARD_OK, seat=_seat_line("P4-07", "100", "1,250", 270))
    # the Rookie week ended: the bot holds $2,500, the card's stake scales with the ladder: 100 / 74 = 135%, no job
    cards = _size_repo(tmp_path / "a", {"a.md": text}, [{"id": "P4-07", "pod": "P4"}], {"P4-07": {"alloc": 2500.0, "status": "active"}})
    s = cards[0]["seat"]
    assert s["old"] and s["capital_now"] == 2500.0 and dispatch.size_units(cards) == []
    share, approx = dispatch.seat_share(cards[0])
    assert approx and abs(share - 100 / 74) < 1e-9
    line = dispatch.desk_size_lines("P4", cards)[0]
    assert "about 135% of its card" in line and "the card is old" in line and "OVER" not in line
    # the trader's override is the cap in force, over the roster's params; the unit's key is the seat's state
    cards = _size_repo(tmp_path / "b", {"a.md": text}, [{"id": "P4-07", "pod": "P4", "params": {"event_cap_usd": 150}}],
                       {"P4-07": {"alloc": 1250.0}}, {"P4": {"P4-07": {"params": {"event_cap_usd": 200}}}})
    u = dispatch.size_units(cards)
    assert [x["key"] for x in u] == ["P4-07~HO-FUND-005~200on1250"] and "The card is OLD (printed for $100 on $1,250)" in u[0]["why"]
    # a cap cut to the card: nothing to decide; a paused or halted account is not a seat
    cards = _size_repo(tmp_path / "c", {"a.md": text}, [{"id": "P4-07", "pod": "P4", "params": {"event_cap_usd": 37}}], {"P4-07": {"alloc": 1250.0}})
    assert dispatch.size_units(cards) == [] and "100% of its card" in dispatch.desk_size_lines("P4", cards)[0]
    cards = _size_repo(tmp_path / "d", {"a.md": text}, [{"id": "P4-07", "pod": "P4"}], {"P4-07": {"alloc": 1250.0, "status": "retired"}})
    assert dispatch.size_units(cards) == [] and dispatch.desk_size_lines("P4", cards) == []
    assert dispatch.read_size_cards(tmp_path / "nowhere") == []


def test_a_size_job_is_offered_once_per_state_of_the_seat_after_the_verdicts_and_before_the_desk_streams(tmp_path):
    cards = _size_repo(tmp_path, {
        "a.md": CARD.format(look="HO-FUND-005", pod="P1", line=CARD_OK, seat=_seat_line("P1-07", "100", "1,250", 270)),
        "b.md": CARD.format(look="HO-FUND-003", pod="P1", line=CARD_PROBE, seat=_seat_line("P1-08", "75.00", "1,250", 375, 10)),
        "c.md": CARD.format(look="HO-FUND-005", pod="P9", line=CARD_OK, seat=_seat_line("P9-01", "100", "1,250", 270))},
        bots=[{"id": "P1-07", "pod": "P1"}, {"id": "P1-08", "pod": "P1"}, {"id": "P9-01", "pod": "P9"}])
    items = _plan(size_cards=cards)
    sz = [i for i in items if i["kind"] == "size"]
    assert len(sz) == 1 and sz[0]["pod"] == "P1" and sz[0]["role"] == "PM" and sz[0]["prio"] == 1      # P9 is not a live desk
    first_stream = next(n for n, i in enumerate(items) if i["prio"] >= 2)
    assert items.index(sz[0]) < first_stream
    assert dispatch.role_file(sz[0]).endswith("roles/PM.md --pod P1")
    done = {"ts": NOW, "status": "done", "id": sz[0]["id"], "kind": "size", "role": "PM", "pod": "P1"}
    assert not [i for i in _plan(size_cards=cards, sessions=[done]) if i["kind"] == "size"]
    # one seat's cap moves (still over): only that unit comes back, the decided one stays decided
    cards[0]["seat"]["cap_now"] = 80.0
    again = [i for i in _plan(size_cards=cards, sessions=[done]) if i["kind"] == "size"]
    assert [i["id"] for i in again] == ["size:P1:P1-07~HO-FUND-005~80on1250"]
    claim = {"ts": NOW, "status": "claimed", "expires": NOW + 600, "id": again[0]["id"], "kind": "size", "role": "PM", "pod": "P1"}
    assert not [i for i in _plan(size_cards=cards, sessions=[done, claim]) if i["kind"] == "size"]
    assert dispatch.size_done_units(["size:P1:a+b", "verdict:P1:x", "size:P2:c", None]) == {"a", "b", "c"}


def test_the_repos_own_size_cards_are_read_and_every_desk_line_names_its_file():
    cards = dispatch.read_size_cards()
    assert all(c["stake"] > 0 and c["file"].startswith("research/size/") for c in cards)
    for pod in {c["pod"] for c in cards}:
        for ln in dispatch.desk_size_lines(pod, cards):
            assert ln.startswith("  size ") and "[research/size/" in ln
    for j in dispatch.size_jobs(cards):
        assert j["kind"] == "size" and j["role"] == "PM" and j["pod"] and len(j["why"]) < 4000
