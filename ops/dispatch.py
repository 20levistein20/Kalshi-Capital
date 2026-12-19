#!/usr/bin/env python3
"""The dispatcher: every bell asks it what to do. Bells are not roles.

  python3 ops/dispatch.py next --bell A      claim one item (claim committed and pushed at once,
                                             expires after 40 min) and print the role file to follow
  python3 ops/dispatch.py done --id <ID> [--notes "..."]   mark it done (then commit and push)
  python3 ops/dispatch.py status             show the queue without claiming

Priorities (tested in tests/test_dispatch.py):
  0 emergencies   a pod newly Amber/Red (its PM responds) or Black (CIO hires a replacement within
                  24 h; CRO writes the post-mortem); the engine silent > 20 min (Head of Engineering);
                  a failed-admission backlog (the pod's PM)
  1 rituals       CRO daily report (only if its own 13:03 UTC task failed); CIO weekly allocation
                  (Monday 00:30 UTC); Head of Research bandit + Bazaar review (daily); weekly
                  evolution (Monday, each pod); CRO post-mortems for bots retired by code
  2 desk shifts   three jobs per desk, stride-scheduled by standing weight (King 4x, ranks 2-3 2x, others
                  1x, probation 0.5x): TRADER (runs the seated bots; at least every 3 h while the desk has
                  bots), QUANT (builds and tests models; at least every 6 h, first priority while the desk has
                  fewer than 3 bots), PM (seats, allocations, retirements; at least every 8 h)
  3 backlogs      open research ideas, engineering requests (ops/requests/*.md)
Model: every bell and every subagent runs on Sonnet (owner, 2026-12-19); six bells an hour (A-F).
Outages cost nothing: missed bells are visible in ops/sessions.jsonl and the next session simply
takes the highest-priority item.
"""
from __future__ import annotations

import argparse
import json
import pathlib
import subprocess
import sys
import time
from datetime import datetime, timezone

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from fund import risk as R  # noqa: E402

CLAIM_S = 40 * 60
SESSIONS = ROOT / "ops" / "sessions.jsonl"
BELL_MINUTES = {"A": 7, "B": 27, "C": 47, "D": 17, "E": 37, "F": 57}


def rj(p, default=None):
    try:
        return json.loads(pathlib.Path(p).read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return default


def read_sessions(path=SESSIONS):
    out = []
    try:
        for ln in open(path, encoding="utf-8"):
            try:
                out.append(json.loads(ln))
            except json.JSONDecodeError:
                continue
    except FileNotFoundError:
        pass
    return out


def _utc(ts):
    return datetime.fromtimestamp(ts, timezone.utc)


def standing(pid, pod, kings):
    if pod.get("state") == "red":
        return "probation"
    cur = (kings or {}).get("current") or {}
    if cur.get("pod") == pid:
        return "king"
    ranking = [r[0] for r in (kings or {}).get("ranking") or []]
    if pid in ranking[:3]:
        return "top3"
    return "other"


def _last(sessions, pred):
    ts = [s["ts"] for s in sessions if s.get("status") in ("claimed", "done") and pred(s)]
    return max(ts) if ts else None


def _done_since(sessions, kind, since, pod=None):
    return any(s.get("status") == "done" and s.get("kind") == kind and s["ts"] >= since and (pod is None or s.get("pod") == pod)
               for s in sessions)


TRADER_MIN_EVERY_H = 3.0
QUANT_MIN_EVERY_H = 6.0
DESK_JOBS = (("trade", "TRADER", TRADER_MIN_EVERY_H), ("quant", "QUANT", QUANT_MIN_EVERY_H))


def plan(now, *, state, health, events, sessions, kings, registry, ideas_open=0, requests=0, rework=None, stale_forecasts=None,
         seated=None):
    """Ordered list of items [{id, kind, role, pod, prio, why, subagents}]. Pure function."""
    items = []
    pods = (state or {}).get("pods", {})
    live = {pid: p for pid, p in pods.items() if p.get("status") == "active"}
    active_claims = {s["id"] for s in sessions if s.get("status") == "claimed" and s.get("expires", 0) > now
                     and not any(d.get("status") == "done" and d.get("id") == s["id"] for d in sessions)}

    def add(kind, role, prio, why, pod=None, key=None):
        iid = f"{kind}:{pod or '-'}:{key or ''}"
        if iid in active_claims:
            return
        w = R.SHIFT_WEIGHTS[standing(pod, live.get(pod, {}), kings)][1] if pod in live else 3
        items.append({"id": iid, "kind": kind, "role": role, "pod": pod, "prio": prio, "why": why, "subagents": w})

    # ---- 0 emergencies
    for e in events or []:
        k, pid = e.get("kind"), e.get("pod")
        if k in ("pod_amber", "pod_red") and pid in live:
            if not _done_since(sessions, "emergency", e["ts"], pid) and not _done_since(sessions, "shift", e["ts"], pid):
                add("emergency", "PM", 0, f"{pid} went {k[4:].upper()} at {_utc(e['ts']):%H:%M UTC}: respond and file the recovery note", pid, int(e["ts"]))
        if k == "pod_black":
            gen_reg = ((registry or {}).get("pods", {}).get(pid) or {}).get("gen", 1)
            if gen_reg <= e.get("gen", 1) and not _done_since(sessions, "hire", e["ts"], pid):
                add("hire", "CIO", 0, f"{pid} is dead ({e.get('cause')}): hire a new PM within 24 h", pid, int(e["ts"]))
            if not _done_since(sessions, "postmortem", e["ts"], pid):
                add("postmortem", "CRO", 0, f"post-mortem for {pid} gen {e.get('gen')} into LESSONS.md", pid, int(e["ts"]))
    if health and now - health.get("ts", 0) > 20 * 60:
        if not _done_since(sessions, "engine", health.get("ts", 0)):
            add("engine", "ENGINEERING", 0, f"engine silent for {(now - health['ts']) / 60:.0f} min: restore the loop", None, int(health.get("ts", 0)))
    for pid, n in sorted((rework or {}).items()):
        if pid in live and n:
            add("rework", "PM", 0, f"{n} strategy file(s) failed admission in {pid}: fix or drop", pid, _utc(now).strftime("%Y%m%d"))
    # ---- 1 rituals
    d0 = datetime(_utc(now).year, _utc(now).month, _utc(now).day, tzinfo=timezone.utc).timestamp()
    born = (state or {}).get("born") or now
    if now >= d0 + 14 * 3600 and born < d0 + 13 * 3600 and not _done_since(sessions, "cro_daily", d0):
        add("cro_daily", "CRO", 1, "the daily risk report task did not run today: write it (no owner notification from a bell)", None, _utc(now).strftime("%Y%m%d"))
    monday = d0 - _utc(now).weekday() * 86400
    if now >= monday + 1800 and (kings or {}).get("ranking") and not _done_since(sessions, "cio_weekly", monday):
        add("cio_weekly", "CIO", 1, "weekly allocation review: ±10% adjustments with reasons, mandate drift, hires", None, _utc(monday).strftime("%G-W%V"))
    if not _done_since(sessions, "research_daily", d0):
        add("research_daily", "RESEARCH", 1, "bandit update, Bazaar review, new directions", None, _utc(now).strftime("%Y%m%d"))
    for pid in sorted(live):
        if now >= monday + 3600 and not _done_since(sessions, "evolve", monday, pid) and (kings or {}).get("ranking"):
            add("evolve", "PM", 1, f"weekly evolution in {pid}: mutate the best bot (one change inside its EVOLVE-BLOCK)", pid, _utc(monday).strftime("%G-W%V"))
    for pid, n in sorted((stale_forecasts or {}).items()):        # forecasts expire after 6 h: refresh at 5 h
        if pid in live and n:
            add("forecasts", "PM", 1, f"{n} forecaster bot(s) in {pid} have no live forecast: refresh them (roles/FORECASTER.md)",
                pid, _utc(now).strftime("%Y%m%d%H"))
    retired = [e for e in events or [] if e.get("kind") == "bot_retired" and now - e["ts"] < 7 * 86400]
    last_pm = _last(sessions, lambda s: s.get("kind") == "postmortem" and s.get("pod") is None)
    pend = [e for e in retired if last_pm is None or e["ts"] > last_pm]
    if pend:
        add("postmortem", "CRO", 1, f"{len(pend)} bot death(s) need post-mortems in LESSONS.md", None, int(max(e['ts'] for e in pend)))
    # ---- 2 desk shifts: trader and quant jobs (stride scheduling by standing weight), then PM shifts
    seated = seated or {}
    jobs = []
    for pid, p in sorted(live.items()):
        st = standing(pid, p, kings)
        w = R.SHIFT_WEIGHTS[st][0]
        nb = seated.get(pid, 0)
        for kind, role, min_h in DESK_JOBS:
            if kind == "trade" and nb == 0:
                continue                                   # nothing to trade yet: the quants build first
            last = _last(sessions, lambda s, pid=pid, role=role: s.get("role") == role and s.get("pod") == pid) or p.get("born", now - 86400)
            hrs = (now - last) / 3600.0
            if kind == "quant" and nb < 3:
                hrs += min_h                                 # a desk short of bots gets its quants first
            overdue = hrs >= min_h
            jobs.append((0 if overdue else 1, -(hrs * w), pid, st, hrs, kind, role))
    jobs.sort()
    for overdue, _, pid, st, hrs, kind, role in jobs:
        add(kind, role, 2 if overdue == 0 else 3, f"{st} desk, {hrs:.1f} h since its last {role.lower()} shift"
            + (" (overdue)" if overdue == 0 else "") + (f", {seated.get(pid, 0)} bots seated" if kind == "quant" else ""), pid,
            _utc(now).strftime("%Y%m%d%H"))
    shifts = []
    for pid, p in sorted(live.items()):
        st = standing(pid, p, kings)
        w = R.SHIFT_WEIGHTS[st][0]
        last = _last(sessions, lambda s, pid=pid: s.get("role") == "PM" and s.get("pod") == pid) or p.get("born", now - 86400)
        hrs = (now - last) / 3600.0
        overdue = hrs >= R.PM_MIN_SHIFT_EVERY_HOURS
        shifts.append((0 if overdue else 1, -(hrs * w), pid, st, hrs))
    shifts.sort()
    for overdue, _, pid, st, hrs in shifts:
        add("shift", "PM", 2 if overdue == 0 else 3, f"{st} pod, {hrs:.1f} h since its last PM shift" + (" (overdue)" if overdue == 0 else ""), pid,
            _utc(now).strftime("%Y%m%d%H"))
    # ---- 3 backlogs
    if requests:
        add("eng_requests", "ENGINEERING", 4, f"{requests} engineering request(s) open in ops/requests/", None, _utc(now).strftime("%Y%m%d%H"))
    if ideas_open < 10:
        add("research", "RESEARCH", 4, f"only {ideas_open} open ideas in the Bazaar: run the research loop", None, _utc(now).strftime("%Y%m%d%H"))
    items.sort(key=lambda x: x["prio"])           # stable: insertion order breaks ties
    return items


def missed_bells(sessions, now, bells=("A", "B", "C", "D", "E", "F")):
    """Scheduled bell slots in the last 24 h with no claim from that bell near the slot."""
    out = []
    claims = [s for s in sessions if s.get("status") == "claimed"]
    if not claims:
        return out                                    # no bell has ever run: nothing was missed yet
    first = min(c["ts"] for c in claims)
    for h in range(24):
        base = int(now // 3600) * 3600 - h * 3600
        for b in bells:
            slot = base + BELL_MINUTES[b] * 60
            if slot > now - 600 or slot < now - 86400 or slot < first:
                continue
            if not any(c.get("bell") == b and abs(c["ts"] - slot) < 1800 for c in claims):
                out.append(slot)
    return sorted(out)


def _context():
    data = ROOT / "data"
    if (ROOT / "scripts" / "sync_data.sh").exists():
        subprocess.run(["bash", str(ROOT / "scripts" / "sync_data.sh")], cwd=ROOT, capture_output=True, text=True)
    events = []
    try:
        for ln in open(data / "fund" / "events.jsonl", encoding="utf-8"):
            try:
                events.append(json.loads(ln))
            except json.JSONDecodeError:
                pass
    except FileNotFoundError:
        pass
    ideas = sum(1 for p in (ROOT / "research" / "ideas").glob("*.md") if "\nstatus: open" in p.read_text(encoding="utf-8"))
    reqs = len([p for p in (ROOT / "ops" / "requests").glob("*.md")]) if (ROOT / "ops" / "requests").exists() else 0
    rework = {}
    now = time.time()
    for p in (ROOT / "research" / "gate").glob("*.json") if (ROOT / "research" / "gate").exists() else []:
        g = rj(p, {}) or {}
        if g.get("verdict") == "REWORK" and now - g.get("checked", 0) < 86400 and g.get("pod"):
            rework[g["pod"]] = rework.get(g["pod"], 0) + 1
    stale = {}
    for b in [x for x in (rj(ROOT / "fund" / "roster.json", {}) or {}).get("bots", []) if not x.get("v1")]:
        if b.get("species") == "forecaster" and not b.get("retired"):
            a = rj(data / "accounts" / f"{b['id']}.json")
            if a is not None and a.get("status", "active") != "active":
                continue
            fc = rj(ROOT / "forecasts" / f"{b['id']}.json", {}) or {}
            if now - float(fc.get("asof") or 0) > 5 * 3600:
                stale[b["pod"]] = stale.get(b["pod"], 0) + 1
    seated = {}
    for b in [x for x in (rj(ROOT / "fund" / "roster.json", {}) or {}).get("bots", []) if not x.get("v1")]:
        if b.get("retired"):
            continue
        a = rj(data / "accounts" / f"{b['id']}.json")
        if a is not None and a.get("status", "active") != "active":
            continue
        seated[b["pod"]] = seated.get(b["pod"], 0) + 1
    return {"stale_forecasts": stale, "seated": seated, "state": rj(data / "fund" / "state.json"), "health": rj(data / "health.json"), "events": events[-3000:],
            "kings": rj(data / "fund" / "kings.json"), "registry": rj(ROOT / "fund" / "pods.json"),
            "ideas_open": ideas, "requests": reqs, "rework": rework}


def _git(*args):
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True)


def _append_and_push(rec, msg):
    SESSIONS.parent.mkdir(parents=True, exist_ok=True)
    for attempt in range(4):
        with open(SESSIONS, "a", encoding="utf-8") as f:
            f.write(json.dumps(rec, separators=(",", ":")) + "\n")
        _git("add", str(SESSIONS))
        _git("commit", "--quiet", "-m", msg)
        p = _git("push", "--quiet", "origin", "HEAD:main")
        if p.returncode == 0:
            return True
        _git("reset", "--quiet", "--hard", "HEAD~1")
        _git("pull", "--quiet", "--rebase", "origin", "main")
        time.sleep(2 + attempt * 3)
    return False


def role_file(item):
    if item["role"] in ("PM", "QUANT", "TRADER"):
        job = {"PM": "roles/PM.md", "QUANT": "roles/QUANT.md", "TRADER": "roles/TRADER.md"}[item["role"]]
        return f"roles/pm/{item['pod']}.md (persona) then {job} --pod {item['pod']}"
    return {"CIO": "roles/CIO.md", "CRO": "roles/CRO.md", "RESEARCH": "roles/RESEARCH.md",
            "ENGINEERING": "roles/ENGINEERING.md"}[item["role"]] + (f" --pod {item['pod']}" if item.get("pod") else "")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["next", "done", "status"])
    ap.add_argument("--bell", default="A")
    ap.add_argument("--id", default=None)
    ap.add_argument("--notes", default="")
    ap.add_argument("--no-push", action="store_true")
    a = ap.parse_args()
    now = time.time()
    sessions = read_sessions()
    if a.cmd == "done":
        claimed = next((s for s in reversed(sessions) if s.get("status") == "claimed" and (a.id is None or s["id"] == a.id)), None)
        if not claimed:
            sys.exit("nothing claimed to mark done")
        rec = dict(claimed, ts=now, status="done", notes=a.notes[:300])
        rec.pop("expires", None)
        if a.no_push:
            with open(SESSIONS, "a") as f:
                f.write(json.dumps(rec, separators=(",", ":")) + "\n")
        else:
            _append_and_push(rec, f"dispatch: done {claimed['id']}")
        print(f"done: {claimed['id']}")
        return
    ctx = _context()
    items = plan(now, sessions=sessions, **ctx)
    miss = missed_bells(sessions, now)
    if a.cmd == "status":
        print(json.dumps({"missed_bells_24h": len(miss), "queue": items[:15]}, indent=1))
        return
    if not items:
        print("NOTHING TO DO: clock out")
        return
    it = items[0]
    rec = {"ts": now, "bell": a.bell, "status": "claimed", "expires": now + CLAIM_S, **{k: it[k] for k in ("id", "kind", "role", "pod")}}
    ok = True
    if a.no_push:
        with open(SESSIONS, "a") as f:
            f.write(json.dumps(rec, separators=(",", ":")) + "\n")
    else:
        ok = _append_and_push(rec, f"dispatch: bell {a.bell} claims {it['id']}")
    if not ok:
        print("WARNING: claim could not be pushed (another session raced); proceeding on the claimed item")
    print(f"ROLE: {role_file(it)}")
    print(f"TASK: {it['kind']} — {it['why']}")
    print(f"CLAIM: {it['id']} (expires {_utc(now + CLAIM_S):%H:%M UTC})")
    print(f"MAX SUBAGENTS THIS SHIFT: {it['subagents']}  (model: sonnet)")
    if miss:
        print(f"NOTE: {len(miss)} bell slot(s) in the last 24 h ran nothing (usage or outage); the queue above already reflects the backlog.")
    if (ctx.get("health") or {}).get("halt"):
        print("NOTE: ops/HALT is set: no new orders fund-wide.")


if __name__ == "__main__":
    main()
