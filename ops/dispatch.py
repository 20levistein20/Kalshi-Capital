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
                  evidence becomes work: `look` (the history backfill is complete and a registered hold-out look
                  has not been made: the desk's QUANT, or the Head of Research for FUND's; one job an owner,
                  once per set of unmade IDs) and `verdict` (a look came back CONFIRMED or REJECTED, or an open forward-board row reads
                  CONFIRMED FORWARD, LOSING FORWARD or REJECTED FORWARD: the PM of every desk that holds the
                  file or one of its series, once per ID and class; since 2027-01-01 18:45Z ONE job a desk
                  holding all its open verdicts, a pooled fund look only for desks whose series have an event in
                  it, the CIO first when two or more desks share a CONFIRMED pool, then the desk with the evidence)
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
         seated=None, rework_keys=None, evidence=None, size_cards=None):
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
    # evidence becomes work (evidence_jobs below); a desk's verdicts are ONE job, and a unit a finished or live-claimed
    # job already names is never offered again (group_verdicts)
    for j in group_verdicts([j for j in evidence or [] if j.get("pod") is None or j["pod"] in live],
                            verdict_units(done_ids | active_claims)):
        add(j["kind"], j["role"], 1, j["why"], j.get("pod"), j["key"])
    # a seat far from its size card is one PM job a desk, after the verdicts (size_jobs above)
    for j in size_jobs([c for c in size_cards or [] if c.get("pod") in live], size_done_units(done_ids | active_claims)):
        add(j["kind"], j["role"], 1, j["why"], j["pod"], j["key"])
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


# ---------------------------------------------------------------------------------------- evidence becomes work
# Fable improvement 2026-12-31 19Z (ops/IMPROVE/prompts/20261231T1905Z-evidence-becomes-work.md). The hold-out vault
# (scripts/holdout.py) and the forward board (scripts/forward.py) print verdicts; until this nobody was told. A look
# that can be made and a verdict that came in are now prio-1 jobs for the role that can act on them.
LOOK_JOB_CLASSES = ("CONFIRMED", "REJECTED")                                  # NOT CONFIRMED / TOO FEW DAYS: no job
BOARD_JOB_CLASSES = ("CONFIRMED FORWARD", "LOSING FORWARD", "REJECTED FORWARD")
LOOK_BAR_T = 3.02                                                              # holdout.py: one bar for all 40 looks
BOARD_SLOTS = 6                                                                # forward.py: open registrations a desk
VERDICT_DO = {
    "CONFIRMED": "out of sample on quotes and outcomes. Do what the registration's own CONFIRMED line says this shift: "
                 "seat the file, or raise the seated bot to what the displayed size on recorded books supports "
                 "(scripts/cell.py and backtest.py --mode fine print it), or write in the desk book why not",
    "REJECTED": "a positive in-sample result that is negative out of sample. Do what the registration's kill line says: "
                "do not size it up; if a seated bot runs this file or cell, retire it or write the reason it stays",
    "CONFIRMED FORWARD": "20+ forward units on recorded books at displayed size, the strongest evidence this fund has. "
                         "Seat it with size or raise the seated bot's allocation this shift, or write why not",
    "LOSING FORWARD": "close it (`python3 scripts/forward.py close <ID> --why \"LOSING FORWARD\"`), write the null in "
                      "the idea file, and retire a seated bot that runs the same file",
    "REJECTED FORWARD": "20+ forward units and no gain: close it, write the null, retire a seated bot on the same file",
}


def _jsonl(path):
    out = []
    try:
        for ln in open(path, encoding="utf-8"):
            try:
                x = json.loads(ln)
            except ValueError:
                continue
            if isinstance(x, dict):
                out.append(x)
    except OSError:
        pass
    return out


def backfill_complete(health):
    """The rule of scripts/holdout.py::backfill: the history filing has nothing left to candle, every series is
    listed and nothing is halted. Unknown (no stats.history) is NOT complete."""
    st = ((health or {}).get("stats") or {}).get("history")
    if not isinstance(st, dict) or "todo" not in st or st.get("halt"):
        return False
    return not (st.get("todo") or 0) and st.get("series_done") == st.get("series")


# ------------------------------------------------------------------------------------ one verdict shift a desk
# Fable improvement 2027-01-01 18:45Z (ops/IMPROVE/prompts/20270101T1850Z-one-verdict-shift-a-desk.md). The first looks
# came back and made 15 priority-1 PM jobs, one per desk per look in ID order: 15 bell hours, the two desks that
# could seat the confirmed cell 13th and 15th, a desk asked about a series with no rung in the look, and nobody asked
# the question the registration leaves to the CIO. Now: a FUND look goes to the desks whose own series are in its
# per-series table, each unit carries that desk's own rows from BOTH samples, the CIO gets one unit for a pooled
# CONFIRMED look, and plan() groups the units into one job a desk, the desk with the evidence first.
RANK_OWN, RANK_BOARD = 1000.0, 500.0


def _num(cell):
    """'+6.42c' -> 6.42, '22.28' -> 22.28, 'n/a' -> None."""
    m = re.search(r"[-+]?\d+(?:\.\d+)?", str(cell).replace("\u2212", "-"))
    return float(m.group(0)) if m else None


def parse_series_table(text):
    """{series: {"events", "net", "t", "lost"}} from the "## Per series" table scripts/cell.py writes (columns:
    series, events, rungs, mean mid, YES hit, net / event, t, losing events, ...). Read by header name, so a column
    added later does not shift it; anything it cannot read is left out. Never raises; no table is {}."""
    out, cols, inside = {}, None, False
    for ln in str(text or "").splitlines():
        if ln.startswith("## "):
            inside, cols = ln.lower().startswith("## per series"), None
            continue
        if not inside or not ln.startswith("|"):
            continue
        cells = [c.strip() for c in ln.strip().strip("|").split("|")]
        if cols is None:
            low = [c.lower() for c in cells]
            if "series" in low and "events" in low:
                cols = {name: low.index(name) for name in ("series", "events", "net / event", "t", "losing events") if name in low}
            continue
        if set(cells[0]) <= set("-: "):
            continue
        try:
            n = _num(cells[cols["events"]])
            row = {"events": int(n) if n is not None else 0,
                   "net": _num(cells[cols["net / event"]]) if "net / event" in cols else None,
                   "t": _num(cells[cols["t"]]) if "t" in cols else None,
                   "lost": int(_num(cells[cols["losing events"]]) or 0) if "losing events" in cols else None}
        except (IndexError, KeyError, TypeError, ValueError):
            continue
        if cells[cols["series"]]:
            out[cells[cols["series"]]] = row
    return out


def _sample_rows(reg, leads):
    """{series: (close days, mean, t)} of the lead table (in sample) for exactly the cell a `cell` registration asks:
    same side, band and a window of centre +/- 0.5 h. {} when the cell is not one of the grid's."""
    a = reg.get("args") if isinstance(reg.get("args"), dict) else {}
    try:
        lo, hi = (float(x) for x in a["band"])
        h0, h1 = (float(x) for x in a["h"])
        side = str(a["side"]).lower()
    except (KeyError, TypeError, ValueError):
        return {}
    if abs((h1 - h0) - 1.0) > 1e-9:
        return {}
    win, out = f"{(h0 + h1) / 2.0:g}h", {}
    tab = leads if isinstance(leads, dict) else {}
    for c in tab.get("cells") if isinstance(tab.get("cells"), list) else []:
        try:
            if c.get("kind") == "series" and c["window"] == win and str(c["side"]).lower() == side and \
                    float(c["band"][0]) == lo and float(c["band"][1]) == hi:
                out[str(c["pool"])] = (int(c["n"]), float(c["mean"]), float(c["t"]))
        except (AttributeError, KeyError, TypeError, ValueError, IndexError):
            continue
    for r in tab.get("rest") if isinstance(tab.get("rest"), list) else []:
        try:
            if isinstance(r, list) and r[1] == win and float(r[2]) == lo and float(r[3]) == hi and str(r[4]).lower() == side:
                out.setdefault(str(r[0]), (int(r[5]), float(r[6]), float(r[7])))
        except (TypeError, ValueError, IndexError):
            continue
    return out


def _row_text(series, row, sample):
    t = "n/a" if row.get("t") is None else f"{row['t']:.2f}"
    net = "n/a" if row.get("net") is None else f"{row['net']:+.2f}c"
    txt = f"{series} out of sample {net} an event, t {t}, {row.get('lost') if row.get('lost') is not None else '?'} losing of {row['events']}"
    if series in sample:
        n, mean, ts = sample[series]
        txt += f" / in sample {mean:+.2f}c a close day, t {ts:.2f} on {n} days"
    return txt


ROWS_RULE = ("A per-series row of a pooled look was not registered: it is one of several rows, not a verdict, and the two "
             "samples need not rank the series alike. The POOL is what held. Size on the pool's line and on the weaker "
             "of the two samples for your series, on the displayed size of recorded books, never on a row that has not lost")


def verdict_units(ids):
    """{(pod or '-', 'ID:CLASS')} named by verdict job ids. A grouped id joins its units with '+':
    'verdict:P6:HO-FUND-003:CONFIRMED+HO-FUND-005:CONFIRMED' names two; the old single ids name one."""
    out = set()
    for iid in ids or ():
        parts = str(iid).split(":", 2)
        if len(parts) == 3 and parts[0] == "verdict":
            out.update((parts[1], u) for u in parts[2].split("+") if u)
    return out


def group_verdicts(jobs, handled=()):
    """One `verdict` job a desk (and one for the CIO) from the units of evidence_jobs, leaving out every unit in
    `handled` (verdict_units of the finished and the live-claimed ids). Key = the unit keys joined with '+', so a job
    of one unit keeps its old id. Order: every other job first, as given; then the CIO's verdicts, then desks by the
    largest `rank` of their units, then by pod id. Pure."""
    handled, rest, groups = set(handled or ()), [], {}
    for j in jobs or []:
        if j.get("kind") != "verdict":
            rest.append(j)
        elif (j.get("pod") or "-", j.get("key")) not in handled:
            g = groups.setdefault(j.get("pod"), [])
            if j.get("key") not in [u["key"] for u in g]:
                g.append(j)
    out = []
    for pod, units in sorted(groups.items(), key=lambda kv: (kv[0] is not None, -max(u.get("rank") or 0.0 for u in kv[1]), kv[0] or "")):
        if len(units) == 1:
            why = units[0]["why"]
        else:
            why = (f"{len(units)} verdicts came in for {pod or 'the CIO'}: ONE shift for all of them, each decided in writing "
                   f"(this job is not offered again for any of them). "
                   + " ".join(f"({i}) {u['why']}" for i, u in enumerate(units, 1)))
        out.append({"kind": "verdict", "role": units[0]["role"], "pod": pod, "key": "+".join(u["key"] for u in units),
                    "why": why, "rank": max(u.get("rank") or 0.0 for u in units)})
    return rest + out


def read_evidence(root=ROOT, health=None):
    """What the vault and the board hold, for evidence_jobs. Never raises: a missing or broken file is empty."""
    root = pathlib.Path(root)
    regs = []
    try:
        files = sorted((root / "research" / "holdout" / "prereg").glob("HO-*.json"))
    except OSError:
        files = []
    for f in files:
        r = rj(f)
        if isinstance(r, dict) and r.get("id") and r.get("pod"):
            regs.append(r)
    board = rj(root / "research" / "forward" / "board.json", {})
    rows = [r for r in (board.get("rows") if isinstance(board, dict) else None) or [] if isinstance(r, dict)]
    cfg = rj(root / "config" / "fund.json", {})
    sbp = ((cfg.get("universe") if isinstance(cfg, dict) else None) or {}).get("series_by_pod")
    leads = rj(root / "research" / "leads" / "latest.json", {})
    looks = _jsonl(root / "research" / "holdout" / "LOOKS.jsonl")
    results = {}
    for lk in looks:
        rid = str(lk.get("id") or "")
        if rid and rid not in results and re.fullmatch(r"HO-[A-Z0-9]+-\d+", rid):
            try:
                text = (root / "research" / "holdout" / "results" / f"{rid}.md").read_text(encoding="utf-8")
            except (OSError, ValueError):
                text = ""
            results[rid] = parse_series_table(text)
    return {"complete": backfill_complete(health), "regs": regs,
            "looks": looks, "board": rows,
            "series_by_pod": sbp if isinstance(sbp, dict) else {},
            "leads": leads if isinstance(leads, dict) else {}, "results": results}


def _class_of(text, classes):
    """The verdict class a verdict sentence starts with (longest first: CONFIRMED FORWARD before CONFIRMED)."""
    t = str(text or "").strip()
    for c in sorted(classes, key=len, reverse=True):
        if t == c or t.startswith(c + ":") or t.startswith(c + " "):
            return c
    return None


def _series_of(rec):
    s = (rec.get("args") or {}).get("series") if isinstance(rec.get("args"), dict) else None
    if s is None and isinstance(rec.get("settings"), dict):
        s = rec["settings"].get("series")
    if isinstance(s, str):
        s = [x for x in s.split(",") if x]
    return [str(x) for x in s or []]


FILE_POD_RE = re.compile(r"(?:^|/)strategies/p(\d+)_")


def _file_of(rec):
    f = (rec.get("args") or {}).get("file") if isinstance(rec.get("args"), dict) else None
    return str(f or rec.get("file") or "")


def _owners(pod, series, series_by_pod, live, file=""):
    """The desks a verdict is work for: the registering desk; for pod FUND the desk whose folder holds the strategy
    file (strategies/p3_natgas/... is P3's), else every live desk that holds one of the series; [None] (the CIO)
    when no desk does."""
    if pod != "FUND":
        return [pod] if pod in live else []
    m = FILE_POD_RE.search(file or "")
    if m and f"P{int(m.group(1))}" in live:
        return [f"P{int(m.group(1))}"]
    out = [p for p in sorted(live) if set(series) & set((series_by_pod or {}).get(p) or [])]
    return out or [None]


def evidence_jobs(now, ev, live):
    """[{kind, role, pod, key, why}] from the vault and the board. Pure. `live` is the set of active pod ids."""
    ev, live, jobs = ev or {}, set(live or ()), []
    looked = {}
    for lk in ev.get("looks") or []:
        looked.setdefault(lk.get("id"), lk)                       # one look per ID; the first line counts
    regs = {r["id"]: r for r in ev.get("regs") or []}
    # ---- a look that can be made: one job per owner (a desk's quant, or the Head of Research for FUND's), offered
    # once for each SET of unmade IDs: a job closed with some looks deliberately unspent does not come back every
    # day (a look is for good; the desk decides), a new registration or a partly worked set is a new job
    if ev.get("complete"):
        todo = {}
        for rid, r in sorted(regs.items()):
            if rid not in looked and (r["pod"] == "FUND" or r["pod"] in live):
                todo.setdefault(r["pod"], []).append(rid)
        for pod, ids in sorted(todo.items()):
            fund = pod == "FUND"
            jobs.append({"kind": "look", "role": "RESEARCH" if fund else "QUANT", "pod": None if fund else pod, "key": "+".join(ids),
                         "why": f"the history backfill is complete and {len(ids)} registered hold-out look(s) of "
                                f"{'the fund' if fund else pod} can be made: {', '.join(ids)}. `python3 scripts/holdout.py status`, "
                                f"then `python3 scripts/holdout.py power {' '.join(ids)}` (in sample only, spends nothing; a "
                                f"strategy-file look takes a few minutes): for each ID the close days to expect, the t to "
                                f"expect against the bar {LOOK_BAR_T}, and a reading. `run` refuses a look that reads CANNOT "
                                f"PASS or UNLIKELY TO PASS unless you add --anyway: leave such a look unspent unless you can "
                                f"say why the hold-out should be stronger than the sample. "
                                f"`python3 scripts/holdout.py run <ID>` once for each one you make (never --partial; not an ID "
                                f"whose series has no hold-out rungs), commit research/holdout/results/<ID>.md with LOOKS.jsonl, "
                                f"quote each verdict line whole in the notes. A look you decide not to spend stays registered: "
                                f"write why; this job is not offered again for the same IDs"})
    # ---- a verdict that came in: once per (ID, class), for the PM of every desk it is work for
    for rid, lk in sorted((k, v) for k, v in looked.items() if k):
        cls = None if lk.get("partial") else _class_of(lk.get("verdict"), LOOK_JOB_CLASSES)
        reg = regs.get(rid) or {}
        if not cls:
            continue
        owner, sbp = lk.get("pod") or reg.get("pod"), ev.get("series_by_pod") or {}
        pods = _owners(owner, _series_of(reg), sbp, live, _file_of(reg))
        table = (ev.get("results") or {}).get(rid) if isinstance(ev.get("results"), dict) else None
        table = {s: r for s, r in (table or {}).items() if isinstance(r, dict) and (r.get("events") or 0) > 0}
        by_series = owner == "FUND" and not FILE_POD_RE.search(_file_of(reg)) and pods != [None]
        if by_series and table:                                  # a desk whose series have no event in the look has no work
            pods = [p for p in pods if set(sbp.get(p) or []) & set(table)] or [None]
        sample = _sample_rows(reg, ev.get("leads")) if by_series else {}
        head = (f"hold-out look {rid} is {cls} ({str(lk.get('verdict'))[:160]}): {VERDICT_DO[cls]}. "
                f"Read research/holdout/results/{rid}.md and research/holdout/prereg/{rid}.json")
        for pod in pods:
            why, rank = head + ("" if pod else "; no desk holds its series: name the desk"), RANK_OWN
            if by_series and pod:
                mine = sorted(set(sbp.get(pod) or []) & set(table))
                rank = max([table[s].get("t") or 0.0 for s in mine] or [0.0])
                if mine:
                    why += (f". {pod}'s own series in this look: " + "; ".join(_row_text(s, table[s], sample) for s in mine)
                            + ("" if sample else " (the cell is not one of the lead grid's: no in-sample row to set beside it)")
                            + f". {ROWS_RULE}")
            jobs.append({"kind": "verdict", "role": "PM" if pod else "CIO", "pod": pod, "key": f"{rid}:{cls}", "why": why, "rank": rank})
        desks = [p for p in pods if p]
        if by_series and cls == "CONFIRMED" and len(desks) >= 2:
            pool = sorted(table) if table else _series_of(reg)
            who = "; ".join(f"{s}: {', '.join(p for p in desks if s in (sbp.get(p) or [])) or 'no live desk'}" for s in pool)
            files = [f"{b.get('id')} {pathlib.PurePath(str(b.get('file') or '?')).name} ({b.get('pod')})" for b in ev.get("board") or []
                     if b.get("state") == "open" and set(_series_of(b)) & set(pool)]
            jobs.append({"kind": "verdict", "role": "CIO", "pod": None, "key": f"{rid}:{cls}", "rank": RANK_OWN,
                         "why": f"hold-out look {rid} is CONFIRMED for a POOL whose series {len(desks)} desks hold ({', '.join(desks)}); each "
                                f"has its own verdict job after this one. Decide before they do, in ops/cio/NOTES.md and in each named "
                                f"desk's NOTES.md: for every series of the pool the ONE desk whose seat takes that quote (two seats on "
                                f"one book split one displayed size and measure the broker's tie-break: LESSONS Batch 12 rule 3), and "
                                f"whether a pooled file is seated by one desk or stays on the board. You allocate, you do not seat. "
                                f"Holders: {who}. Open board rows on these series: {'; '.join(files) or 'none'}. "
                                f"Rows: " + "; ".join(_row_text(s, table[s], sample) for s in sorted(table)) + (". " if table else "no per-series table. ")
                                + f"{ROWS_RULE}. Read research/holdout/results/{rid}.md and the registration's CONFIRMED line"})
    for row in ev.get("board") or []:
        cls = _class_of(row.get("verdict"), BOARD_JOB_CLASSES) if row.get("state") == "open" else None
        if not cls or not row.get("id"):
            continue
        for pod in _owners(row.get("pod"), _series_of(row), ev.get("series_by_pod"), live, _file_of(row)):
            jobs.append({"kind": "verdict", "role": "PM" if pod else "CIO", "pod": pod, "key": f"{row['id']}:{cls}", "rank": RANK_BOARD,
                         "why": f"forward board row {row['id']} ({row.get('file')}) is {cls} "
                                f"({str(row.get('verdict'))[:160]}): {VERDICT_DO[cls]}. Read research/forward/BOARD.md"})
    return jobs


def desk_evidence_lines(pod, ev, limit=8):
    """What the vault and the board hold for one desk, printed under a desk job's TASK line."""
    ev, out = ev or {}, []
    looked = {lk.get("id"): lk for lk in reversed(ev.get("looks") or [])}
    for r in sorted(ev.get("regs") or [], key=lambda r: r["id"]):
        m = FILE_POD_RE.search(_file_of(r))
        mine = r["pod"] == pod or (r["pod"] == "FUND" and (f"P{int(m.group(1))}" == pod if m else bool(
            set(_series_of(r)) & set((ev.get("series_by_pod") or {}).get(pod) or []))))
        if not mine:
            continue
        lk = looked.get(r["id"])
        state = str(lk.get("verdict")).split(":")[0] if lk else ("can be made now" if ev.get("complete") else "registered, waits for the backfill")
        out.append(f"  hold-out {r['id']} ({r['pod']}): {state}")
    rows = [r for r in ev.get("board") or [] if r.get("pod") == pod and r.get("state") == "open"]
    for r in sorted(rows, key=lambda r: str(r.get("id"))):
        n = (r.get("units") or {}).get("n", 0) if isinstance(r.get("units"), dict) else 0
        out.append(f"  board {r.get('id')} {pathlib.PurePath(str(r.get('file') or '?')).name}: "
                   f"{str(r.get('verdict')).split(':')[0]} ({n} {r.get('unit') or 'day'}s)")
    out = out[:limit]
    out.append(f"  board: {len(rows)} of {BOARD_SLOTS} open for {pod}"
               + ("" if len(rows) >= BOARD_SLOTS else ": a gated file you do not seat goes on it this shift (scripts/forward.py register)"))
    return out


LEAD_READINGS = ("SURVIVES THE SCAN", "LEAD UNDER THE SCAN'S BAR")       # scripts/leads.py


def desk_lead_lines(pod, ev, limit=3):
    """The rows of the lead table (scripts/leads.py, research/leads/latest.json) on this desk's own series, in the
    table's order (what survives the scan first, then by the date the board could read it), printed under a desk
    job. Each names the vault and board records already on that series, so nobody registers a cell twice. Never
    raises; no file or no row is no line."""
    ev = ev or {}
    mine = set((ev.get("series_by_pod") or {}).get(pod) or [])
    tab = ev.get("leads") if isinstance(ev.get("leads"), dict) else {}
    out = []
    rows = tab.get("cells")
    for c in rows if isinstance(rows, list) else []:
        try:
            if not isinstance(c, dict) or c.get("kind") != "series" or c.get("pool") not in mine or c.get("reading") not in LEAD_READINGS:
                continue
            on = sorted({str(r.get("id")) for r in (ev.get("regs") or []) + [b for b in ev.get("board") or [] if b.get("state") == "open"]
                         if c["pool"] in _series_of(r)})
            out.append(f"  lead {c['pool']} {str(c['side']).upper()} at YES {c['band'][0]}-{c['band'][1]}c, {c['window']} before the settle: "
                       f"{c['mean']:+.2f}c a close day, t {c['t']:.2f}, {c['lost']} losing of {c['n']} days in sample ({c['reading']}); "
                       f"the board could read it by {c.get('by') or 'n/a'} (at half the mean {c.get('by_half') or 'n/a'})"
                       + (f" [records already on this series, check none is this cell: {', '.join(on)}]" if on else " [nothing on the board or in the vault for this series]"))
        except (KeyError, TypeError, ValueError, IndexError):
            continue
        if len(out) >= limit:
            break
    return out


# ---- the size card is read by the dispatcher (2027-01-02 06:45Z): a seat far from its card is one PM job ----------
# scripts/size.py writes research/size/<LOOK>-<POD or BOT>.md. The dispatcher reads the TEXT of a card (never a
# strategy file, never a hold-out rung) and the seat as it stands (roster params, the trader's overrides, the
# ledger's account), so a card written for another cap or another capital is named as old instead of believed.
SIZE_OVER, SIZE_UNDER = 1.5, 0.5          # a seat above 150% or under 50% of its card is a decision to write down
CARD_HEAD_RE = re.compile(r"^# Size card: (\S+) on (.+?) for (P\d+)\s*$", re.M)
CARD_LINE_RE = re.compile(r"^\*\*(The card|PROBE ONLY): \$([\d,]+(?:\.\d+)?) an event(?: on a bot holding \$([\d,]+(?:\.\d+)?))?", re.M)
CARD_SEAT_RE = re.compile(r"^\*\*(P\d+-\d+) is seated at \$([\d,]+(?:\.\d+)?) an event on \$([\d,]+(?:\.\d+)?)(?: \([^)\n]*\))?: "
                          r"(\d+)% of the card(?:; at that stake (\d+)% of paths halve it[^.*\n]*)?\.\*\*[ \t]*(.*)$", re.M)


def _usd_f(x):
    return float(str(x).replace(",", ""))


def _money(x):
    return f"${x:,.0f}" if abs(x - round(x)) < 0.005 else f"${x:,.2f}"


def parse_size_card(text):
    """One size card's text -> {look, series, pod, probe, stake, capital, seat or None}; None when it is not a card.
    `seat` is {bot, cap, capital, pct, halve, note}: what the card says of the bot it was printed beside."""
    text = text if isinstance(text, str) else ""
    h, c = CARD_HEAD_RE.search(text), CARD_LINE_RE.search(text)
    if not h or not c:
        return None
    try:
        out = {"look": h.group(1), "series": [x.strip() for x in h.group(2).split(",") if x.strip()], "pod": h.group(3),
               "probe": c.group(1) == "PROBE ONLY", "stake": _usd_f(c.group(2)),
               "capital": _usd_f(c.group(3)) if c.group(3) else None, "seat": None}
        m = CARD_SEAT_RE.search(text)
        if m:
            out["seat"] = {"bot": m.group(1), "cap": _usd_f(m.group(2)), "capital": _usd_f(m.group(3)), "pct": int(m.group(4)),
                           "halve": int(m.group(5)) if m.group(5) else None, "note": m.group(6).strip()}
    except ValueError:
        return None
    return out if out["stake"] > 0 else None


def read_size_cards(root=ROOT, data=None):
    """Every card under research/size/ with the seat as it stands now. Adds to a card with a seat: `live` (the bot is
    on the roster, not retired, its account active), `cap_now` (roster params, then the trader's overrides, else the
    card's own figure), `capital_now` (the account's alloc) and `old` (the card was printed for another cap or
    another capital). Never raises; a missing folder is no card."""
    root = pathlib.Path(root)
    data = pathlib.Path(data) if data is not None else root / "data"
    bots = {b.get("id"): b for b in (rj(root / "fund" / "roster.json", {}) or {}).get("bots", []) if isinstance(b, dict)}
    cards = []
    for p in sorted((root / "research" / "size").glob("*.md")):
        try:
            c = parse_size_card(p.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError):
            c = None
        if not c:
            continue
        c["file"] = f"research/size/{p.name}"
        s = c["seat"]
        if s:
            b = bots.get(s["bot"])
            acct = rj(data / "accounts" / f"{s['bot']}.json", {}) or {}
            s["live"] = bool(b) and not b.get("retired") and acct.get("status", "active") == "active"
            cap = ((b or {}).get("params") or {}).get("event_cap_usd")
            ov = (rj(root / "pods" / c["pod"] / "overrides.json", {}) or {}).get(s["bot"]) or {}
            cap = ((ov.get("params") or {}).get("event_cap_usd") if isinstance(ov, dict) else None) or cap
            try:
                s["cap_now"] = float(cap) if cap is not None else s["cap"]
                s["capital_now"] = float(acct.get("alloc") or acct.get("start") or s["capital"])
            except (TypeError, ValueError):
                s["cap_now"], s["capital_now"] = s["cap"], s["capital"]
            s["old"] = abs(s["cap_now"] - s["cap"]) > 0.005 or abs(s["capital_now"] - s["capital"]) > 0.5
        cards.append(c)
    return cards


def seat_share(c):
    """(share of the card the seat stakes now, approximate?) for a card with a seat. While the card is current the
    share is cap / stake. When the bot's capital has changed since the card (a Rookie's first week ended, the PM
    moved the allocation) a CONFIRMED card's stake is scaled by the capital, which is exact only while the bot
    ladder binds, so the figure is marked approximate and the job says to run the card again. A probe's stake
    does not depend on the capital."""
    s = c["seat"]
    stake = c["stake"]
    approx = False
    if not c["probe"] and s.get("capital") and abs(s["capital_now"] - s["capital"]) > 0.5:
        stake, approx = stake * s["capital_now"] / s["capital"], True
    return (s["cap_now"] / stake if stake > 0 else 0.0), approx


def size_units(cards):
    """The seats that are far from their card, as units {pod, key, why}. Over SIZE_OVER of any card, or under
    SIZE_UNDER of a CONFIRMED one (a probe smaller than its card is nobody's problem). The key is the seat's state
    (bot, look, cap, capital): a PM who decides in writing is not asked again until the cap or the capital moves."""
    out = []
    for c in cards or []:
        s = c.get("seat")
        if not s or not s.get("live"):
            continue
        share, approx = seat_share(c)
        over, under = share > SIZE_OVER + 1e-9, (not c["probe"]) and share < SIZE_UNDER - 1e-9
        if not (over or under):
            continue
        run = (f"python3 scripts/size.py --look {c['look']} --series {','.join(c['series'])} --pod {c['pod']} --bot {s['bot']} "
               f"--out {c['file']}")
        card = (f"PROBE ONLY at {_money(c['stake'])} an event" if c["probe"] else
                f"{_money(c['stake'])} an event on {_money(c['capital'] or s['capital'])}")
        why = (f"{s['bot']} stakes {_money(s['cap_now'])} an event on {_money(s['capital_now'])}: {'about ' if approx else ''}"
               f"{share:.0%} of its size card ({c['file']}: {card}, {c['look']})"
               + (f"; the card put {s['halve']}% of paths at a halved bot in 20 bet days at the seat's stake" if s.get("halve") and over and not s["old"] else "")
               + (f". The card is OLD (printed for {_money(s['cap'])} on {_money(s['capital'])}): run it again first (`{run}`)" if s["old"] else f". Re-run: `{run}`")
               + (". Over a PROBE card: cut the cap to the probe's stake, or write the reason a larger probe stands (an allocation does "
                  "not change a probe: at the plan rate the cell does not pay)" if over and c["probe"] else
                  ". Over the card: cut the cap to the card (the trader's control, inside BANDS) or raise the allocation to the row of the card "
                  f"that carries this stake (`pods/{c['pod']}/allocations.json`), and say which in `decisions.jsonl`" if over else
                  ". Under half the card on a CONFIRMED look: raise the cap toward the card (inside BANDS it is the trader's control; past "
                  "them ONE mutant with wider caps, gated, seated with `--parent`), or write why the smaller stake stands")
               + (f". The card said: {s['note']}" if s.get("note") and not s["old"] else "")
               + " Quote the card's first line beside the size you write; holding the stake is a decision too, with its reason.")
        out.append({"pod": c["pod"], "key": f"{s['bot']}~{c['look']}~{s['cap_now']:g}on{s['capital_now']:g}", "why": why})
    return out


def size_jobs(cards, handled=()):
    """ONE `size` job a desk for its seats far from their cards; a unit a finished or live-claimed size job names is
    never offered again (handled = size_done_units(ids))."""
    by = {}
    for u in size_units(cards):
        if u["key"] not in handled:
            by.setdefault(u["pod"], []).append(u)
    jobs = []
    for pod, us in sorted(by.items()):
        us.sort(key=lambda u: u["key"])
        why = us[0]["why"] if len(us) == 1 else f"{len(us)} seats far from their size cards, ONE shift: " + " ".join(
            f"({i}) {u['why']}" for i, u in enumerate(us, 1))
        jobs.append({"kind": "size", "role": "PM", "pod": pod, "key": "+".join(u["key"] for u in us), "why": why})
    return jobs


def size_done_units(ids):
    """The unit keys named by ids of kind `size` (`size:<POD>:<unit>+<unit>`)."""
    out = set()
    for i in ids or ():
        parts = str(i).split(":", 2)
        if len(parts) == 3 and parts[0] == "size":
            out.update(k for k in parts[2].split("+") if k)
    return out


def desk_size_lines(pod, cards, limit=6):
    """The desk's size cards, one line each, printed under every desk job: the seat beside its card first."""
    rows = []
    for c in cards or []:
        if c.get("pod") != pod:
            continue
        s = c.get("seat")
        card = f"PROBE ONLY {_money(c['stake'])} an event" if c["probe"] else f"{_money(c['stake'])} an event" + (
            f" on {_money(c['capital'])}" if c.get("capital") else "")
        if s and s.get("live"):
            share, approx = seat_share(c)
            flag = " OVER THE CARD" if share > SIZE_OVER + 1e-9 else " UNDER HALF THE CARD" if (not c["probe"] and share < SIZE_UNDER - 1e-9) else ""
            rows.append((0, f"  size {s['bot']} on {c['look']}: stakes {_money(s['cap_now'])} an event on {_money(s['capital_now'])}, "
                            f"{'about ' if approx else ''}{share:.0%} of its card ({card}){flag}"
                            + ("; the card is old, run it again" if s["old"] else "") + f" [{c['file']}]"))
        elif not s:
            rows.append((1, f"  size card {c['look']} on {','.join(c['series'][:3])}{' and ' + str(len(c['series']) - 3) + ' more' if len(c['series']) > 3 else ''}: {card}, no seat named on it [{c['file']}]"))
    rows.sort(key=lambda r: r[0])
    return [r[1] for r in rows[:limit]]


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
    state, health = rj(data / "fund" / "state.json"), rj(data / "health.json")
    ev = read_evidence(ROOT, health)
    live = {pid for pid, p in ((state or {}).get("pods") or {}).items() if p.get("status") == "active"}
    return {"stale_forecasts": stale, "seated": seated, "state": state, "health": health, "events": events[-3000:],
            "kings": rj(data / "fund" / "kings.json"), "registry": rj(ROOT / "fund" / "pods.json"),
            "ideas_open": ideas, "requests": reqs, "rework": rework, "rework_keys": rework_keys,
            "evidence": evidence_jobs(now, ev, live), "_ev": ev, "size_cards": read_size_cards(ROOT, data)}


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
    ev = ctx.pop("_ev", None)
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
    if it["role"] in DEFER_CAP_H and it.get("pod"):
        print("EVIDENCE (the vault and the forward board, for this desk):")
        print("\n".join(desk_evidence_lines(it["pod"], ev)))
        sizes = desk_size_lines(it["pod"], ctx.get("size_cards"))
        if sizes:
            print("SIZE (research/size/, scripts/size.py: a look in dollars by rules in code; a bound, not a forecast):")
            print("\n".join(sizes))
        leads = desk_lead_lines(it["pod"], ev)
        if leads:
            print(f"LEADS (research/leads/latest.md: {(ev.get('leads') or {}).get('m', '?')} cells of one grid were looked at, in sample, hourly "
                  "closing quotes, no size; a proposal for scripts/cell.py and a gated file on the board, never a reason to seat):")
            print("\n".join(leads))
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
