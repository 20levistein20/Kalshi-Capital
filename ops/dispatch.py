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
  2 streams       ONE stride queue: urgency = hours since the last shift / period x standing weight (King 4x,
                  ranks 2-3 2x, others 1x, probation 0.5x); overdue (hours >= period) first, then by urgency.
                  Per desk: TRADER (runs the seated bots; period 3 h while the desk has bots), QUANT (builds
                  and tests models; 6 h, 3 h while the desk has fewer than 3 bots), PM (seats, allocations,
                  retirements; 8 h). Fund-wide: Engineering requests (ops/requests/*.md without a future `Parked-until:` line; 6 h, 2 h while 10+
                  are open; weight 2) and the research backlog (12 h while fewer than 10 ideas are open).
                  The same desk job is never offered again within MIN_GAP_H of its last shift, an id that
                  is done is never offered again, and `done --defer-hours H` parks that desk's job (capped).
  3               the same streams when not yet due
Fresh inputs: `next` fetches origin/main, rebases a clean checkout onto it (a bell starts on a detached HEAD
where a bare `git pull` fails) and plans from origin's ops/sessions.jsonl merged with the local one, so a
task that is already done upstream is never claimed again from a stale checkout.
Model: every bell and every subagent runs on Sonnet (owner, 2026-12-19); six bells an hour (A-F).
Outages cost nothing: missed bells are visible in ops/sessions.jsonl and the next session simply
takes the highest-priority item.
"""
from __future__ import annotations

import argparse
import json
import os
import pathlib
import re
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


def parse_sessions(text):
    out = []
    for ln in (text or "").splitlines():
        try:
            rec = json.loads(ln)
        except json.JSONDecodeError:
            continue
        if isinstance(rec, dict) and "ts" in rec:
            out.append(rec)
    return out


def read_sessions(path=SESSIONS):
    try:
        return parse_sessions(pathlib.Path(path).read_text(encoding="utf-8"))
    except FileNotFoundError:
        return []


def merge_sessions(local, remote):
    """Union of two session lists (origin/main's and this checkout's), in time order, without duplicates."""
    seen, out = set(), []
    for rec in list(remote or []) + list(local or []):
        k = json.dumps(rec, sort_keys=True)
        if k not in seen:
            seen.add(k)
            out.append(rec)
    out.sort(key=lambda r: r.get("ts", 0))
    return out


def sync_checkout(root=ROOT, rebase=True):
    """Make the plan's inputs fresh. A scheduled bell starts on a detached HEAD where a bare `git pull` fails, and a
    plan made from a stale ops/sessions.jsonl claims work that is already done upstream. Fetch origin/main, rebase a
    clean checkout onto it (also on a detached HEAD), and return origin's sessions so the caller plans from them even
    when the checkout could not be moved. Returns {"remote": [...] | None, "note": str | None, "moved": bool,
    "self_changed": bool}; never raises."""
    def g(*args):
        try:
            return subprocess.run(["git", *args], cwd=root, capture_output=True, text=True, timeout=120)
        except (OSError, subprocess.SubprocessError) as e:
            return subprocess.CompletedProcess(args, 1, "", str(e))

    out = {"remote": None, "note": None, "moved": False, "self_changed": False}
    if g("fetch", "--quiet", "origin", "main").returncode != 0:
        out["note"] = "could not fetch origin/main: planned from this checkout's own ops/sessions.jsonl, which may be stale"
        return out
    head0 = g("rev-parse", "HEAD").stdout.strip()
    behind = g("rev-list", "--count", "HEAD..origin/main").stdout.strip()
    if behind not in ("", "0"):
        ok = False
        if rebase and not g("status", "--porcelain", "--untracked-files=no").stdout.strip():
            ok = g("rebase", "--quiet", "origin/main").returncode == 0
            if not ok:
                g("rebase", "--abort")
        if ok:
            head1 = g("rev-parse", "HEAD").stdout.strip()
            out["moved"] = head1 != head0
            out["self_changed"] = g("diff", "--quiet", head0, head1, "--", "ops/dispatch.py", "fund/risk.py").returncode == 1
        elif rebase:
            out["note"] = (f"STALE CHECKOUT: {behind} commit(s) behind origin/main and it could not be rebased (local edits or a "
                           "conflict). The queue was planned from origin/main's sessions; run `git pull --rebase origin main` "
                           "(on a detached HEAD: `git rebase origin/main`) before you work.")
    show = g("show", "origin/main:ops/sessions.jsonl")
    if show.returncode == 0:
        out["remote"] = parse_sessions(show.stdout)
    return out


def _claim_file(root=ROOT):
    return pathlib.Path(root) / ".git" / "kc_dispatch_claim"


def remember_claim(iid, root=ROOT):
    try:
        _claim_file(root).write_text(iid or "", encoding="utf-8")
    except OSError:
        pass                                              # .git is a file (worktree) or read-only: `done` falls back


def remembered_claim(root=ROOT):
    try:
        return _claim_file(root).read_text(encoding="utf-8").strip() or None
    except OSError:
        return None


def resolve_claim(sessions, iid=None, remembered=None):
    """The claim a `done` closes: --id if given, else the id this checkout claimed, else the newest claim that has no
    `done` after it (after a rebase the newest claim in the file can be another bell's)."""
    claims = [s for s in sessions if s.get("status") == "claimed"]
    for want in (iid, remembered):
        if want:
            hit = next((s for s in reversed(claims) if s.get("id") == want), None)
            if hit or want == iid:
                return hit
    def closed(c):
        return any(d.get("status") == "done" and d.get("id") == c.get("id") and d.get("ts", 0) >= c.get("ts", 0) for d in sessions)
    return next((c for c in reversed(claims) if not closed(c)), None) or (claims[-1] if claims else None)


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


TRADER_MIN_EVERY_H = 8.0           # owner 2026-12-28: use less usage (was 3)
QUANT_MIN_EVERY_H = 12.0           # owner 2026-12-28 (was 6)
DESK_JOBS = (("trade", "TRADER", TRADER_MIN_EVERY_H), ("quant", "QUANT", QUANT_MIN_EVERY_H),
             ("shift", "PM", float(R.PM_MIN_SHIFT_EVERY_HOURS)))
SHORT_DESK_BOTS = 3                 # fewer seated bots than this: the desk's quant period is halved
MIN_GAP_H = 1.0                     # the same desk job is never offered again within an hour of its last shift
ENG_MIN_EVERY_H = 12.0              # engineering requests: a scheduled stream, not a backlog that never runs
ENG_BACKLOG_N, ENG_BACKLOG_EVERY_H, ENG_WEIGHT = 10, 6.0, 2.0
RESEARCH_MIN_EVERY_H = 24.0        # owner 2026-12-28 (was 12)
DEFER_CAP_H = {"QUANT": 8.0, "TRADER": 6.0, "PM": 8.0}     # `done --defer-hours` can park a desk job this long at most


PARKED_RE = re.compile(r"^\s*Parked-until:\s*(\d{4}-\d{2}-\d{2})(?:[T ](\d{2}:\d{2}))?", re.M)


def parked_until(text):
    """UTC timestamp of a `Parked-until: YYYY-MM-DD[THH:MM]` line in the first 12 lines of a request, else None."""
    m = PARKED_RE.search("\n".join(text.splitlines()[:12]))
    if not m:
        return None
    try:
        return datetime.fromisoformat(f"{m.group(1)}T{m.group(2) or '00:00'}:00+00:00").timestamp()
    except ValueError:
        return None


def open_requests(folder, now):
    """How many ops/requests/*.md are open for Engineering. A request that is a decision or a gate with nothing
    buildable (it waits on the CRO or the owner, a filing, a week boundary) carries `Parked-until: <UTC date>` near
    its top: it is not counted until then, so it stops claiming an engineering shift every 12 h to write "no change"."""
    n = 0
    try:
        files = sorted(pathlib.Path(folder).glob("*.md"))
    except OSError:
        return 0
    for f in files:
        try:
            until = parked_until(f.read_text(encoding="utf-8", errors="replace"))
        except OSError:
            until = None
        if until is None or now >= until:
            n += 1
    return n


def _deferred_until(sessions, role, pod):
    """Latest capped `defer_until` among this desk-role's done records (0 if none)."""
    cap = DEFER_CAP_H.get(role, 0.0) * 3600.0
    out = 0.0
    for s in sessions:
        if s.get("status") == "done" and s.get("role") == role and s.get("pod") == pod and s.get("defer_until"):
            try:
                out = max(out, min(float(s["defer_until"]), s["ts"] + cap))
            except (TypeError, ValueError):
                continue
    return out


def plan(now, *, state, health, events, sessions, kings, registry, ideas_open=0, requests=0, rework=None, stale_forecasts=None,
         seated=None, rework_keys=None):
    """Ordered list of items [{id, kind, role, pod, prio, why, subagents}]. Pure function."""
    items = []
    pods = (state or {}).get("pods", {})
    live = {pid: p for pid, p in pods.items() if p.get("status") == "active"}
    active_claims = {s["id"] for s in sessions if s.get("status") == "claimed" and s.get("expires", 0) > now
                     and not any(d.get("status") == "done" and d.get("id") == s["id"] for d in sessions)}

    done_ids = {s.get("id") for s in sessions if s.get("status") == "done"}

    def add(kind, role, prio, why, pod=None, key=None):
        iid = f"{kind}:{pod or '-'}:{key or ''}"
        if iid in active_claims or iid in done_ids:       # a finished id is never offered again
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
            add("rework", "PM", 0, f"{n} strategy file(s) failed admission in {pid}: fix or drop", pid,
                (rework_keys or {}).get(pid) or _utc(now).strftime("%Y%m%d"))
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
    # ---- 2/3 streams: ONE stride queue for every desk's trader, quant and PM jobs plus the fund-wide backlogs.
    # urgency = hours since the last shift / period x weight; overdue first. (The old additive "short desk" boost made
    # a <3-bot desk overdue for ever, and desk jobs inserted ahead of PM shifts starved the PMs and the backlogs.)
    seated = seated or {}
    streams = []
    for pid, p in sorted(live.items()):
        st = standing(pid, p, kings)
        w = R.SHIFT_WEIGHTS[st][0]
        nb = seated.get(pid, 0)
        for order, (kind, role, min_h) in enumerate(DESK_JOBS):
            if kind == "trade" and nb == 0:
                continue                                   # nothing to trade yet: the quants build first
            seen = _last(sessions, lambda s, pid=pid, role=role: s.get("role") == role and s.get("pod") == pid)
            hrs = (now - (seen or p.get("born", now - 86400))) / 3600.0
            if seen is not None and hrs < MIN_GAP_H:
                continue                                   # it has just had this shift
            if now < _deferred_until(sessions, role, pid):
                continue                                   # the desk said nothing can be done before then
            short = kind == "quant" and nb < SHORT_DESK_BOTS
            period = min_h / 2.0 if short else min_h         # a desk short of bots gets its quants twice as often
            who = "pod" if kind == "shift" else "desk"
            why = (f"{st} {who}, {hrs:.1f} h since its last {role if role == 'PM' else role.lower()} shift"
                   + (" (overdue)" if hrs >= period else "") + (f", {nb} bots seated" if kind == "quant" else ""))
            streams.append((0 if hrs >= period else 1, -(hrs / period * w), order, pid, kind, role, why))
    born_h = (now - ((state or {}).get("born") or now - 86400)) / 3600.0
    hkey = _utc(now).strftime("%Y%m%d%H")
    if requests:
        seen = _last(sessions, lambda s: s.get("kind") == "eng_requests")
        hrs = (now - seen) / 3600.0 if seen is not None else max(born_h, ENG_MIN_EVERY_H)
        period = ENG_BACKLOG_EVERY_H if requests >= ENG_BACKLOG_N else ENG_MIN_EVERY_H
        if seen is None or hrs >= MIN_GAP_H:
            streams.append((0 if hrs >= period else 1, -(hrs / period * ENG_WEIGHT), 9, None, "eng_requests", "ENGINEERING",
                            f"{requests} engineering request(s) open in ops/requests/" + (" (overdue)" if hrs >= period else "")))
    if ideas_open < 10:
        seen = _last(sessions, lambda s: s.get("kind") == "research")
        hrs = (now - seen) / 3600.0 if seen is not None else max(born_h, RESEARCH_MIN_EVERY_H)
        if seen is None or hrs >= MIN_GAP_H:
            streams.append((0 if hrs >= RESEARCH_MIN_EVERY_H else 1, -(hrs / RESEARCH_MIN_EVERY_H), 10, None, "research", "RESEARCH",
                            f"only {ideas_open} open ideas in the Bazaar: run the research loop"))
    streams.sort(key=lambda x: (x[0], x[1], x[2], x[3] or ""))
    for late, _, _, pid, kind, role, why in streams:
        add(kind, role, 2 if late == 0 else 3, why, pid, hkey)
    items.sort(key=lambda x: x["prio"])           # stable: insertion order breaks ties
    return items


# Owner 2026-12-28 ("use less usage"): two bells, each every two hours, so one session an hour in all.
# A fires at :07 on even UTC hours, C at :47 on odd UTC hours. B, D, E and F are switched off.
BELL_HOUR_PARITY = {"A": 0, "C": 1}


def missed_bells(sessions, now, bells=("A", "C")):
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
            if b in BELL_HOUR_PARITY and int(slot // 3600) % 2 != BELL_HOUR_PARITY[b]:
                continue
            if slot > now - 600 or slot < now - 86400 or slot < first:
                continue
            if not any(c.get("bell") == b and abs(c["ts"] - slot) < 1800 for c in claims):
                out.append(slot)
    return sorted(out)


def pending_rework(root, now):
    """({pod: n}, {pod: key}) for gate records that failed admission in the last 24 h AND whose strategy file still
    exists (a dropped file needs no rework). The key is the newest record's check time, so one failed admission is
    one rework item, not one per bell."""
    rework, keys = {}, {}
    gate = pathlib.Path(root) / "research" / "gate"
    for p in sorted(gate.glob("*.json")) if gate.exists() else []:
        g = rj(p, {}) or {}
        if g.get("verdict") != "REWORK" or now - (g.get("checked") or 0) >= 86400 or not g.get("pod"):
            continue
        if not g.get("file") or not (pathlib.Path(root) / g["file"]).exists():
            continue
        rework[g["pod"]] = rework.get(g["pod"], 0) + 1
        keys[g["pod"]] = max(keys.get(g["pod"], 0), int(g.get("checked") or 0))
    return rework, {k: str(v) for k, v in keys.items()}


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
    now = time.time()
    reqs = open_requests(ROOT / "ops" / "requests", now)
    rework, rework_keys = pending_rework(ROOT, now)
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
            "ideas_open": ideas, "requests": reqs, "rework": rework, "rework_keys": rework_keys}


def _git(*args):
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True)


def _append_and_push(rec, msg):
    """Append one record to ops/sessions.jsonl, commit ONLY that file and push. On a refused push (another bell pushed
    first) undo only that one-file commit and rebase with --autostash: never `reset --hard`, because at `done` the
    agent's uncommitted shift work (NOTES.md, the desk book, a new strategy) is in this working tree."""
    SESSIONS.parent.mkdir(parents=True, exist_ok=True)
    line = json.dumps(rec, separators=(",", ":")) + "\n"
    rel = str(SESSIONS.relative_to(ROOT))
    for attempt in range(5):
        with open(SESSIONS, "a", encoding="utf-8") as f:
            f.write(line)
        _git("add", rel)
        if _git("commit", "--quiet", "-m", msg, "--", rel).returncode != 0:
            break                                         # no identity / hook refused: leave the line in the tree
        if _git("push", "--quiet", "origin", "HEAD:main").returncode == 0:
            return True
        _git("reset", "--quiet", "--soft", "HEAD~1")       # our commit only; the index and the tree are untouched
        _git("reset", "--quiet", "HEAD", "--", rel)
        _git("checkout", "--quiet", "HEAD", "--", rel)     # drop our line: the rebase brings the other bells' lines
        _git("pull", "--quiet", "--rebase", "--autostash", "origin", "main")
        time.sleep(1 + attempt * 2)
    else:
        with open(SESSIONS, "a", encoding="utf-8") as f:   # could not push: the agent's own commit will carry the record
            f.write(line)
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
    ap.add_argument("--no-push", action="store_true", help="offline: no fetch, no rebase, no push (tests)")
    ap.add_argument("--defer-hours", type=float, default=0.0,
                    help="with done: this desk's same job has nothing to do for H hours (every open test is date-gated, "
                         "the market is shut): do not offer it again before then (capped per role)")
    a = ap.parse_args()
    now = time.time()
    sessions = read_sessions()
    if a.cmd == "done":
        claimed = resolve_claim(sessions, a.id, remembered_claim())
        if not claimed:
            sys.exit("nothing claimed to mark done")
        rec = dict(claimed, ts=now, status="done", notes=a.notes[:300])
        rec.pop("expires", None)
        if a.defer_hours and a.defer_hours > 0 and DEFER_CAP_H.get(claimed.get("role")):
            rec["defer_until"] = now + min(a.defer_hours, DEFER_CAP_H[claimed["role"]]) * 3600.0
        if a.no_push:
            with open(SESSIONS, "a") as f:
                f.write(json.dumps(rec, separators=(",", ":")) + "\n")
        else:
            _append_and_push(rec, f"dispatch: done {claimed['id']}")
        if remembered_claim() == claimed["id"]:
            remember_claim("")
        print(f"done: {claimed['id']}" + (f" (not offered again before {_utc(rec['defer_until']):%d %b %H:%M UTC})" if rec.get("defer_until") else ""))
        return
    sync = {"note": None}
    if not a.no_push:
        sync = sync_checkout(rebase=a.cmd == "next")
        if sync.get("self_changed") and not os.environ.get("KC_DISPATCH_REEXEC"):
            os.environ["KC_DISPATCH_REEXEC"] = "1"            # the dispatcher itself was stale: let the new one plan
            os.execv(sys.executable, [sys.executable, *sys.argv])
        sessions = merge_sessions(read_sessions(), sync.get("remote"))
    ctx = _context()
    items = plan(now, sessions=sessions, **ctx)
    miss = missed_bells(sessions, now)
    if a.cmd == "status":
        print(json.dumps({"missed_bells_24h": len(miss), "sync": sync.get("note"), "queue": items[:15]}, indent=1))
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
    remember_claim(it["id"])
    if not ok:
        print("WARNING: claim could not be pushed (another session raced); proceeding on the claimed item")
    print(f"ROLE: {role_file(it)}")
    print(f"TASK: {it['kind']} — {it['why']}")
    print(f"CLAIM: {it['id']} (expires {_utc(now + CLAIM_S):%H:%M UTC})")
    print(f"MAX SUBAGENTS THIS SHIFT: {it['subagents']}  (model: sonnet)")
    if sync.get("note"):
        print(f"NOTE: {sync['note']}")
    if it["role"] in DEFER_CAP_H:
        print(f"IF NOTHING CAN BE DONE before a known time (market shut, every open test date-gated): do the next most useful "
              f"thing for the desk, and clock out with `done --defer-hours H` (max {DEFER_CAP_H[it['role']]:.0f}) so the bells go elsewhere.")
    if miss:
        print(f"NOTE: {len(miss)} bell slot(s) in the last 24 h ran nothing (usage or outage); the queue above already reflects the backlog.")
    if (ctx.get("health") or {}).get("halt"):
        print("NOTE: ops/HALT is set: no new orders fund-wide.")


if __name__ == "__main__":
    main()
