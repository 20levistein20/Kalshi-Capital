#!/usr/bin/env python3
"""The forward board: a frozen strategy file earns out-of-sample close days from the hour it is registered, no seat.

A file that passed the gate and was not seated used to collect nothing while it waited. Register it here and it is
replayed, from the registration instant on, over the ledger's recorded books (the 30-minute frames and the
two-minute near-close frames of engine/fine.py, at the displayed size, through the real engine:
`backtest.py --mode fine`). Nothing recorded before the registration is replayed, and the file's sha256 is frozen,
so every close day on the board is out of sample by construction. It costs no seat, no idle clock and no rank, and
ten files can accrue at once.

  python3 scripts/forward.py register strategies/p7_industrial/x.py --id FW-P7-001 --pod P7 --author "Quant P7" \\
        --why "one line: the claim" --kill "what you do if it loses" [--series KXHORMUZWEEKLY] [--clock fast]
        [--prints volume] [--perp-lag 1]
  python3 scripts/forward.py run [ID ...]     # replay every open registration, write BOARD.md and board.json
  python3 scripts/forward.py status           # the board as last run (no replay)
  python3 scripts/forward.py close FW-P7-001 --why "seated as P7-04" | "LOSING FORWARD"

Rules, all in code:
- The record starts at `registered` (set by `register`, never by hand) and ends when the file's sha256 changes: the
  row turns VOID and the new file needs a new ID. The bot starts flat and cold at the registration instant, exactly
  as a seat would; default params, no seated overrides.
- A desk holds at most config `forward.max_open_per_pod` open registrations (6; FUND `max_open_fund` 8). `close` frees
  one. The same file with the same settings cannot be open twice.
- The verdict's unit is the one fine mode chose (the close day; the close time for markets that close many times a
  day). CONFIRMED FORWARD needs 20+ units, a positive mean, a losing unit, and t at or above ONE bar: the one-sided
  Bonferroni value for alpha 0.05 over every slot the board has (8 desks x 6 + 8 = 56: t 3.12). The slots refill, so
  over years the board's error rate is not bounded by this; it is bounded for the files open together.
- LOSING FORWARD (10+ units, t at or under -2) is the early stop: close it and write the null.
- A CONFIRMED line is evidence on real quotes, displayed size and outcomes after the freeze. It is a taker fill at the
  quote's own instant (the one-tick-later net is beside it) and a resting order filled from volume steps: what the
  venue fills is shown only by a seat.

Read-only on data/. Writes research/forward/{reg/<ID>.json, REGISTER.jsonl, board.json, BOARD.md}; commit them.
"""
import argparse
import hashlib
import json
import pathlib
import re
import statistics
import sys
import time

import gitfacts
from _common import DATA, ROOT

MIN_UNITS = 20                 # units (close days or close times) before any positive verdict
STOP_UNITS, STOP_T = 10, -2.0  # the early stop
ALPHA = 0.05
ID_RE = re.compile(r"^FW-(P\d+|FUND)-\d{3}$")
FUND = "FUND"
CLOCKS = (None, "fast", "slow")
BACKDATE_SLACK_S = 6 * 3600.0  # a registration may be committed this long after it was made


class Refused(Exception):
    """A registration or close that may not be made; the message says why."""


# ------------------------------------------------------------------------------------------------- files
def fdir(root=ROOT):
    return pathlib.Path(root) / "research" / "forward"


def reg_path(pid, root=ROOT):
    return fdir(root) / "reg" / f"{pid}.json"


def _jsonl(p):
    out = []
    if p.exists():
        for ln in p.read_text(encoding="utf-8").splitlines():
            ln = ln.strip()
            if ln:
                try:
                    out.append(json.loads(ln))
                except json.JSONDecodeError:
                    out.append({"bad": ln[:80]})
    return out


def register_lines(root=ROOT):
    return _jsonl(fdir(root) / "REGISTER.jsonl")


def registrations(root=ROOT):
    out = {}
    d = fdir(root) / "reg"
    for p in sorted(d.glob("*.json")) if d.exists() else []:
        try:
            out[p.stem] = json.loads(p.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            out[p.stem] = None
    return out


def closed(root=ROOT):
    """{id: the close line} for registrations that were closed."""
    return {x["id"]: x for x in register_lines(root) if x.get("closed") and x.get("id")}


def file_sha(path):
    return hashlib.sha256(pathlib.Path(path).read_bytes()).hexdigest()


def limits(cfg):
    f = (cfg or {}).get("forward") or {}
    return int(f.get("max_open_per_pod", 6)), int(f.get("max_open_fund", 8))


def pods(root=ROOT):
    try:
        ps = (json.loads((pathlib.Path(root) / "fund" / "pods.json").read_text(encoding="utf-8")) or {}).get("pods", {})
        if ps:
            return sorted(ps)
    except (OSError, ValueError):
        pass
    return [f"P{i}" for i in range(1, 9)]


def bar(cfg, root=ROOT, alpha=ALPHA):
    """One-sided normal critical value for alpha spread over every slot the board has (Bonferroni). Set by the
    budget, not by how many files are registered today, so nobody gains by registering first."""
    per_pod, fund = limits(cfg)
    total = max(1, per_pod * max(1, len(pods(root))) + fund)
    return statistics.NormalDist().inv_cdf(1.0 - alpha / total)


def settings(reg):
    """The replay settings that, with the file's sha, make a registration what it is."""
    return {"series": sorted(reg.get("series") or []), "clock": reg.get("clock"), "prints": reg.get("prints") or "off",
            "perp_lag": int(reg.get("perp_lag") or 0)}


# ------------------------------------------------------------------------------------------------- register
def do_register(file, pid, pod, author, why, kill, series=None, clock=None, prints="off", perp_lag=0, root=ROOT,
                cfg=None, now=None):
    root = pathlib.Path(root)
    now = time.time() if now is None else float(now)
    if not ID_RE.match(pid or ""):
        raise Refused(f"{pid!r}: an ID is FW-<POD>-<nnn>, e.g. FW-P3-001 or FW-FUND-002")
    if pid.split("-")[1] != pod:
        raise Refused(f"{pid}: the ID names desk {pid.split('-')[1]}, --pod says {pod}")
    if pod != FUND and pod not in pods(root):
        raise Refused(f"{pod}: not a desk of this fund")
    regs, lines = registrations(root), register_lines(root)
    if pid in regs or any(x.get("id") == pid for x in lines):
        raise Refused(f"{pid} is already used (an ID is never reused, also after a close)")
    path = pathlib.Path(file)
    path = path if path.is_absolute() else root / path
    if not path.is_file() or path.suffix != ".py":
        raise Refused(f"{file}: not a strategy file")
    try:
        rel = str(path.resolve().relative_to(root.resolve()))
    except ValueError:
        raise Refused(f"{file}: outside the repository")
    if not rel.startswith("strategies/"):
        raise Refused(f"{rel}: only files under strategies/ go on the board")
    if clock not in CLOCKS:
        raise Refused(f"--clock is fast or slow, not {clock!r}")
    if prints not in ("off", "volume", "strict"):
        raise Refused(f"--prints is off, volume or strict, not {prints!r}")
    for name, val in (("--author", author), ("--why", why), ("--kill", kill)):
        if not (val or "").strip():
            raise Refused(f"{name} is required: who registers, the claim in one line, and what you do if it loses")
    sha = file_sha(path)
    reg = {"id": pid, "pod": pod, "author": author.strip(), "file": rel, "sha256": sha, "registered": round(now, 1),
           "registered_iso": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(now)),
           "series": sorted(s.strip() for s in (series or []) if s.strip()), "clock": clock, "prints": prints,
           "perp_lag": max(0, int(perp_lag or 0)), "why": why.strip(), "kill": kill.strip()}
    shut = closed(root)
    open_regs = {k: r for k, r in regs.items() if isinstance(r, dict) and k not in shut}
    for k, r in open_regs.items():
        if r.get("sha256") == sha and settings(r) == settings(reg):
            raise Refused(f"{rel} is already on the board as {k} with the same settings: its record is the one to read")
    per_pod, fund = limits(cfg)
    cap = fund if pod == FUND else per_pod
    held = sorted(k for k, r in open_regs.items() if r.get("pod") == pod)
    if len(held) >= cap:
        raise Refused(f"{pod} already has {len(held)} open registrations (cap {cap}): close one first "
                      f"(`forward.py close <ID> --why ..`): {', '.join(held)}")
    p = reg_path(pid, root)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(reg, indent=1) + "\n", encoding="utf-8")
    with open(fdir(root) / "REGISTER.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps({"id": pid, "sha256": sha, "registered": reg["registered"], "pod": pod, "file": rel}) + "\n")
    return reg


def do_close(pid, why, root=ROOT, now=None):
    regs = registrations(root)
    if not isinstance(regs.get(pid), dict):
        raise Refused(f"{pid}: no such registration")
    if pid in closed(root):
        raise Refused(f"{pid} is already closed")
    if not (why or "").strip():
        raise Refused("--why is required: seated as <bot>, the verdict, or the null it produced")
    now = time.time() if now is None else float(now)
    line = {"id": pid, "closed": round(now, 1), "why": why.strip()}
    with open(fdir(root) / "REGISTER.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps(line) + "\n")
    return line


# ------------------------------------------------------------------------------------------------- the replay
def window_days(data, since):
    """`days` for backtest.fine_replay such that its window starts at `since` (None: no frame after it yet). The
    replay cuts at (end of the last covered day) - days, so days = that end - since; it must never be <= 0, which
    fine_replay reads as 'the whole coverage'."""
    from engine import fine as fine_mod, panel
    cov = fine_mod.coverage(data)
    if not cov.get("days"):
        return None, "no near-close frames in the ledger (bash scripts/sync_data.sh)"
    end = panel._day_ts(cov["last"]) + 86400.0
    days = (end - float(since)) / 86400.0
    if days <= 0:
        return None, "no frame since registration yet"
    return days, None


def replay(reg, data=DATA, cfg=None, root=ROOT, since=None):
    """One registration's forward record: {"units": cluster, "unit": "day"|"time", "rows": [...], "late": cluster or
    None, "sizes": {...}, "frames": n, ...} or {"skipped": why} / {"error": text}. `since` (default: the
    registration instant) exists for tests and for checking the tool against a live bot's own record."""
    import backtest as BT
    since = float(reg["registered"] if since is None else since)
    days, why = window_days(data, since)
    if days is None:
        return {"skipped": why}
    path = pathlib.Path(root) / reg["file"]
    try:
        modname, cls = BT._load(path)
        r = BT.run_fine(modname, cls.POD, cls.CADENCE, data, cfg or {}, days=days, series=reg.get("series") or None,
                        clock=reg.get("clock"), params=None, perp_lag=int(reg.get("perp_lag") or 0),
                        prints=reg.get("prints") or "off")
    except SystemExit as e:
        return {"error": f"load: {e}"}
    except Exception as e:                                   # one bad file must not stop the board
        return {"error": f"{type(e).__name__}: {e}"[:300]}
    if "skipped" in r:
        why = r["skipped"]
        return {"skipped": "no full 30-minute frame recorded since registration yet" if "no full 30-minute frame" in why else why}
    ev = r.get("by_event") or {}
    rows = [x for x in ev.get("rows") or [] if not x.get("close") or x["close"] >= since]
    unit = ev.get("unit") or "day"
    key = "times" if unit == "time" else "days"
    late = (r.get("late") or {})
    fine = r.get("fine") or {}
    return {"unit": unit, "units": ev.get(key) or {"n": 0}, "events": ev.get("events") or {"n": 0},
            "open_events": ev.get("open_events", 0), "trades": ev.get("trades", 0), "rows": rows[-40:],
            "late": (late.get(key) if late.get("seen") else None), "late_slip_c": late.get("slip_c"),
            "sizes": r.get("sizes") or {}, "frames": fine.get("frames"), "first": fine.get("first"),
            "last": fine.get("last"), "errors": len(r.get("errors") or []), "cadence": fine.get("cadence"),
            "maker_fills": (fine.get("prints") or {}).get("maker_fills")}


def verdict(st, b, unit="day"):
    """The fixed reading of one forward record. st: a backtest._cluster dict (n, mean, t, lost, worst, net)."""
    n = st.get("n") or 0
    u = "close time" if unit == "time" else "close day"
    if not n:
        return "NO CLOSED BET since registration"
    mean, t = st.get("mean"), st.get("t")
    ts = "n/a" if t is None else format(t, ".2f")
    if n >= STOP_UNITS and t is not None and t <= STOP_T:
        return f"LOSING FORWARD: {mean:+.2f} a {u}, t {ts} on {n} {u}s: close it and write the null"
    if n < MIN_UNITS:
        return f"TOO FEW DAYS: {n} of {MIN_UNITS} forward {u}s ({mean:+.2f} each so far, {st.get('lost', 0)} losing): count nothing"
    if mean is None or mean <= 0:
        return f"REJECTED FORWARD: {0.0 if mean is None else mean:+.2f} a {u} over {n} forward {u}s"
    if not st.get("lost"):
        return f"NOT CONFIRMED: no losing {u} in {n} (a short-tail book has shown nothing until it has lost)"
    if t is None or t < b:
        return f"NOT CONFIRMED: {mean:+.2f} a {u}, t {ts} on {n} forward {u}s, under the board's bar {b:.2f}: keeps accruing"
    return (f"CONFIRMED FORWARD: {mean:+.2f} a {u}, t {ts} on {n} forward {u}s against the bar {b:.2f}, "
            f"{st['lost']} losing, worst {st['worst']:+.2f}; real quotes and displayed size after the freeze, filled at "
            f"the quote's instant: a seat is the test of what the venue fills")


def board_row(pid, reg, shut, data, cfg, root, b):
    row = {"id": pid, "pod": reg.get("pod"), "file": reg.get("file"), "registered": reg.get("registered"),
           "registered_iso": reg.get("registered_iso"), "settings": settings(reg), "why": reg.get("why")}
    if pid in shut:
        return dict(row, state="closed", verdict=f"CLOSED: {shut[pid].get('why')}")
    path = pathlib.Path(root) / (reg.get("file") or "")
    if not path.is_file():
        return dict(row, state="void", verdict="VOID (file gone): the record ended; close it")
    if file_sha(path) != reg.get("sha256"):
        return dict(row, state="void", verdict="VOID (file changed since registration): the record ended at the edit; "
                                               "close it and register the new file under a new ID")
    res = replay(reg, data, cfg, root)
    if "skipped" in res:
        return dict(row, state="open", verdict=f"nothing yet: {res['skipped']}")
    if "error" in res:
        return dict(row, state="error", verdict=f"REPLAY ERROR: {res['error']}")
    return dict(row, state="open", verdict=verdict(res["units"], b, res["unit"]), **res)


def do_run(ids=None, root=ROOT, data=DATA, cfg=None, now=None, write=True):
    root = pathlib.Path(root)
    now = time.time() if now is None else float(now)
    regs, shut, b = registrations(root), closed(root), bar(cfg, root)
    prev = {r["id"]: r for r in ((_read_board(root) or {}).get("rows") or [])}
    rows = []
    for pid, reg in sorted(regs.items()):
        if not isinstance(reg, dict):
            rows.append({"id": pid, "state": "error", "verdict": "registration is not valid JSON"})
            continue
        if ids and pid not in ids:
            if pid in prev:
                rows.append(prev[pid])
            continue
        if pid in shut and pid in prev and prev[pid].get("state") != "closed":
            rows.append(dict(prev[pid], state="closed", last_verdict=prev[pid].get("verdict"),
                             verdict=f"CLOSED: {shut[pid].get('why')}"))
            continue
        if pid in shut and pid in prev:
            rows.append(prev[pid])
            continue
        rows.append(board_row(pid, reg, shut, data, cfg, root, b))
    board = {"ran": round(now, 1), "ran_iso": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(now)), "bar": round(b, 2),
             "rows": rows}
    if write:
        d = fdir(root)
        d.mkdir(parents=True, exist_ok=True)
        (d / "board.json").write_text(json.dumps(board, indent=1) + "\n", encoding="utf-8")
        (d / "BOARD.md").write_text("\n".join(board_lines(board)) + "\n", encoding="utf-8")
    return board


def _read_board(root=ROOT):
    try:
        return json.loads((fdir(root) / "board.json").read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return None


def _num(x, fmt="+.2f"):
    return "-" if x is None else format(x, fmt)


def board_lines(board):
    rows = board.get("rows") or []
    live = [r for r in rows if r.get("state") == "open"]
    out = ["# The forward board",
           "",
           f"Run {board.get('ran_iso')}. {len(live)} open registrations of {len(rows)} ever made. Every file below was "
           f"frozen (sha256) and is replayed only on books recorded after its registration: `python3 scripts/forward.py "
           f"run`. One bar for all: t {board.get('bar')}. Dollars are per unit (close day, or close time for markets "
           f"that close many times a day) at the file's default params; 'late' is the same orders one recorded row later.",
           "",
           "| ID | file | since | units | net $ | mean | t | lost | worst | late net | got / shown | verdict |",
           "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in sorted(rows, key=lambda r: (r.get("state") != "open", r.get("id") or "")):
        u, la, sz = r.get("units") or {}, r.get("late") or {}, r.get("sizes") or {}
        got = f"{sz.get('got', 0):g} / {sz.get('shown', 0):g}" if sz.get("fills") else "-"
        out.append(f"| {r.get('id')} | `{(r.get('file') or '').split('/')[-1]}` | {(r.get('registered_iso') or '')[:16]} | "
                   f"{u.get('n', 0)} | {_num(u.get('net'))} | {_num(u.get('mean'))} | {_num(u.get('t'), '.2f')} | "
                   f"{u.get('lost', '-') if u.get('n') else '-'} | {_num(u.get('worst'))} | {_num(la.get('net'))} | {got} | "
                   f"{r.get('verdict')} |")
    out += ["", "What each file claims:"]
    out += [f"- **{r.get('id')}** ({r.get('pod')}; {json.dumps(r.get('settings') or {})}): {r.get('why')}" for r in rows]
    return out


def status_lines(root=ROOT):
    board, regs, shut = _read_board(root), registrations(root), closed(root)
    n_open = sum(1 for k in regs if k not in shut)
    if not regs:
        return ["forward board: empty. A gated file that is not seated should be on it: python3 scripts/forward.py register .."]
    head = f"forward board: {n_open} open registrations ({len(regs)} ever)"
    if not board:
        return [head + "; never run: python3 scripts/forward.py run"]
    by = {r["id"]: r for r in board.get("rows") or []}
    lines = [head + f"; last run {board.get('ran_iso')}, bar t {board.get('bar')} (research/forward/BOARD.md)"]
    for k in sorted(regs):
        if k in shut:
            continue
        r = by.get(k)
        lines.append(f"  {k} {(regs[k] or {}).get('file', '?').split('/')[-1]}: " + (r.get("verdict") if r else "not run yet"))
    return lines


# ------------------------------------------------------------------------------------------------- validate
def _git_added(root, rel):
    """Commit time of the commit that added `rel`, or None if git cannot say: untracked, no git, or the history
    this clone holds was cut after that commit (scripts/gitfacts.py: the edge of a shallow clone adds nothing)."""
    return gitfacts.added(root, rel)


def repo_checks(root=ROOT, cfg=None, now=None):
    """(errors, warnings) for scripts/validate.py: every registration against the register, never the future, never
    earlier than the commit that added it, never edited after it was filed, and the register itself append-only.
    The three git checks reach as far back as the clone's history does (50 commits in a bell session and in CI):
    they catch an edit at the push that makes it and say nothing about what lies behind the clone's edge."""
    root = pathlib.Path(root)
    now = time.time() if now is None else float(now)
    errs, warns = [], []
    regs, lines = registrations(root), register_lines(root)
    why = gitfacts.append_only(root, "research/forward/REGISTER.jsonl")
    if why:
        errs.append(f"research/forward/REGISTER.jsonl: {why} (a registration and a close are for good)")
    first = {}
    for x in lines:
        if x.get("bad"):
            errs.append(f"research/forward/REGISTER.jsonl: unreadable line {x['bad']!r}")
        elif x.get("id") and "sha256" in x:
            if x["id"] in first:
                errs.append(f"research/forward/REGISTER.jsonl: {x['id']} registered twice")
            first.setdefault(x["id"], x)
    for pid, reg in sorted(regs.items()):
        where = f"research/forward/reg/{pid}.json"
        if not isinstance(reg, dict):
            errs.append(f"{where}: not valid JSON")
            continue
        if reg.get("id") != pid or not ID_RE.match(pid):
            errs.append(f"{where}: id {reg.get('id')!r} does not match its file name (FW-<POD>-<nnn>)")
        line = first.get(pid)
        if line is None:
            errs.append(f"{where}: no line in REGISTER.jsonl (register with scripts/forward.py, never by hand)")
            continue
        if line.get("sha256") != reg.get("sha256") or line.get("registered") != reg.get("registered"):
            errs.append(f"{where}: sha256 or `registered` differs from its REGISTER.jsonl line (a registration is never edited)")
        ts = reg.get("registered")
        if not isinstance(ts, (int, float)) or ts > now + 300.0:
            errs.append(f"{where}: `registered` is in the future or not a time")
            continue
        added = _git_added(root, where)
        if added is not None and ts < added - BACKDATE_SLACK_S:
            errs.append(f"{where}: `registered` is {(added - ts) / 3600.0:.1f} h before the commit that added it "
                        f"(a forward record cannot start before it was filed)")
        why = gitfacts.unchanged(root, where)
        if why:
            errs.append(f"{where}: {why} (a registration is never edited, its settings included: close it and "
                        f"register again)")
    for pid in first:
        if pid not in regs:
            errs.append(f"research/forward/REGISTER.jsonl: {pid} has no registration file (never delete one; close it)")
    return errs, warns


# ------------------------------------------------------------------------------------------------- CLI
def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("register")
    r.add_argument("file")
    r.add_argument("--id", required=True)
    r.add_argument("--pod", required=True)
    r.add_argument("--author", required=True)
    r.add_argument("--why", required=True)
    r.add_argument("--kill", required=True)
    r.add_argument("--series", default="")
    r.add_argument("--clock", choices=["fast", "slow"], default=None)
    r.add_argument("--prints", choices=["off", "volume", "strict"], default="off")
    r.add_argument("--perp-lag", type=int, default=0)
    u = sub.add_parser("run")
    u.add_argument("ids", nargs="*")
    u.add_argument("--data", default=str(DATA))
    sub.add_parser("status")
    c = sub.add_parser("close")
    c.add_argument("id")
    c.add_argument("--why", required=True)
    a = ap.parse_args(argv)
    cfg = json.loads((ROOT / "config" / "fund.json").read_text(encoding="utf-8"))
    try:
        if a.cmd == "register":
            reg = do_register(a.file, a.id, a.pod, a.author, a.why, a.kill, series=a.series.split(","), clock=a.clock,
                              prints=a.prints, perp_lag=a.perp_lag, cfg=cfg)
            print(f"registered {reg['id']}: {reg['file']} sha256 {reg['sha256'][:16]} from {reg['registered_iso']}; "
                  f"commit research/forward/ now. The record ends if the file is edited.")
        elif a.cmd == "close":
            do_close(a.id, a.why)
            print(f"closed {a.id}; commit research/forward/REGISTER.jsonl")
        elif a.cmd == "run":
            board = do_run(a.ids or None, data=a.data, cfg=cfg)
            print("\n".join(board_lines(board)))
        else:
            print("\n".join(status_lines()))
    except Refused as e:
        print(f"REFUSED: {e}")
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
