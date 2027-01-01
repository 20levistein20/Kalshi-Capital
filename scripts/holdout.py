#!/usr/bin/env python3
"""The hold-out vault: the only door to the months of Kalshi history nobody has studied.

History markets that CLOSE before config `history.holdout_before` (2026-08-22, the edge of the old 120-day window)
are the hold-out. Every reader in engine.panel leaves them out by default, so `cell.py`, `calibration.py --history`,
`backtest.py --mode history` and every research script see the same fixed in-sample window they always did. The
hold-out is read ONCE per question, by a registration that was committed before the look:

  python3 scripts/holdout.py status            # what is filed, who has looked, the bar the next look faces
  python3 scripts/holdout.py check HO-P3-001   # validate a registration and print its IN-SAMPLE line (no hold-out read)
  python3 scripts/holdout.py power [ID ..]     # can each registered, unmade look pass? (in sample only; spends nothing)
  python3 scripts/holdout.py run   HO-P3-001   # the one look: hold-out only, result and look filed

A registration is `research/holdout/prereg/<ID>.json`:

  {"id": "HO-P3-001", "pod": "P3", "author": "Quant P3", "created": "2026-12-31", "tool": "cell",
   "args": {"series": ["KXNATGASD"], "band": [10, 25], "side": "no", "h": [0.5, 1.5], "max_spread": 5.0},
   "hypothesis": "...", "in_sample": "<the verdict line `check` printed>", "kill": "what you do if it fails"}

  tool "cell":     args series, band, side, h (hours before the close, low-high), max_spread (cents, default 5):
                   exactly the cell of scripts/cell.py.
  tool "backtest": args file (a strategy file), series (prefixes, optional), hist_depth (default 20), params
                   (optional), sha256 (of the file, frozen: `check` prints it): scripts/backtest.py's history replay.

Rules, all in code:
- `run` refuses unless the registration is tracked by git and identical to HEAD (commit it first), has no look on
  file, its desk has looks left (config history.holdout_looks_per_pod, holdout_looks_fund for pod FUND), and the
  backfill is complete (data/health.json stats.history: todo 0, every series done, no halt). `--partial` overrides the
  last one, is written into the look, and still spends it.
- One look per ID, for good. A second `run` prints the filed result and counts nothing.
- Before a look is spent, `check`, `power` and `run` read its POWER from the in-sample run and a COUNT of the
  hold-out's close days (no hold-out quote or outcome): the close days with a bet to expect, the t to expect if the
  in-sample mean and sd held, and at half that mean. `run` refuses a look that reads CANNOT PASS or UNLIKELY TO PASS
  (under an even chance at the FULL in-sample mean) unless `--anyway`: the look stays registered and costs nothing.
  This protects a budget; it is not a bar. The verdict rule is unchanged and a look that is made is read the same.
- The verdict's unit is the close day. CONFIRMED needs 20+ close days, a positive mean, at least one losing day and
  t at or above ONE bar, the same for every look whoever looks first: the one-sided Bonferroni value for alpha 0.05
  over every look the fund can ever make (8 desks x 4 + 8 for FUND = 40 looks: t 3.02). Under the bar with a
  positive mean is NOT CONFIRMED: still a lead, to be carried forward on recorded books, never re-asked here.
- A CONFIRMED look is evidence on quotes and outcomes out of sample. Size is shown only by a seat on recorded books.
- The scanner (`calibration.py --history`) is not a tool here and never sees the hold-out: it proposes, this confirms.

Read-only on data/. Writes research/holdout/results/<ID>.md and appends research/holdout/LOOKS.jsonl; commit both.
"""
import argparse
import contextlib
import hashlib
import json
import pathlib
import re
import statistics
import subprocess
import sys
import time

import gitfacts
from _common import DATA, ROOT
from engine import panel

MIN_DAYS = 20
ALPHA = 0.05
TOOLS = ("cell", "backtest")
FUND = "FUND"
REQUIRED = ("id", "pod", "author", "tool", "args", "hypothesis", "kill")


class Refused(Exception):
    """A look that may not be made; the message says why and what to do."""


# ------------------------------------------------------------------------------------------------- files
def hdir(root=ROOT):
    return pathlib.Path(root) / "research" / "holdout"


def prereg_path(pid, root=ROOT):
    return hdir(root) / "prereg" / f"{pid}.json"


def looks(root=ROOT):
    out = []
    p = hdir(root) / "LOOKS.jsonl"
    if p.exists():
        for ln in p.read_text(encoding="utf-8").splitlines():
            try:
                r = json.loads(ln)
            except ValueError:
                continue
            if isinstance(r, dict) and r.get("id"):
                out.append(r)
    return out


def registrations(root=ROOT):
    d = hdir(root) / "prereg"
    out = {}
    for p in sorted(d.glob("*.json")) if d.exists() else []:
        try:
            out[p.stem] = json.loads(p.read_text(encoding="utf-8"))
        except ValueError:
            out[p.stem] = None
    return out


def limits(cfg):
    h = (cfg or {}).get("history") or {}
    return int(h.get("holdout_looks_per_pod", 4)), int(h.get("holdout_looks_fund", 8))


def pods(root=ROOT):
    try:
        return set((json.loads((pathlib.Path(root) / "fund" / "pods.json").read_text(encoding="utf-8")) or {}).get("pods", {}))
    except (OSError, ValueError):
        return set()


# ------------------------------------------------------------------------------------------ the registration
def spec_hash(reg):
    """What is frozen: the tool and its arguments (key order and whitespace do not matter)."""
    body = json.dumps({"tool": reg.get("tool"), "args": reg.get("args")}, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(body.encode("utf-8")).hexdigest()[:16]


def file_sha(path):
    return hashlib.sha256(pathlib.Path(path).read_bytes()).hexdigest()


def problems(reg, pid, root=ROOT):
    """Everything wrong with a registration, as a list of sentences (empty: valid)."""
    if not isinstance(reg, dict):
        return ["not a JSON object"]
    errs = [f"missing `{k}`" for k in REQUIRED if not reg.get(k)]
    if reg.get("id") != pid:
        errs.append(f"`id` must equal the file name ({pid})")
    known = pods(root)
    if reg.get("pod") != FUND and known and reg.get("pod") not in known:
        errs.append(f"`pod` must be a desk ({', '.join(sorted(known))}) or {FUND}")
    if reg.get("tool") not in TOOLS:
        return errs + [f"`tool` must be one of {', '.join(TOOLS)} (the calibration scanner never reads the hold-out)"]
    a = reg.get("args")
    if not isinstance(a, dict):
        return errs + ["`args` must be an object"]
    if reg["tool"] == "cell":
        extra = set(a) - {"series", "band", "side", "h", "max_spread"}
        if extra:
            errs.append(f"unknown cell args: {', '.join(sorted(extra))}")
        if not (isinstance(a.get("series"), list) and a["series"] and all(isinstance(s, str) and s for s in a["series"])):
            errs.append("args.series must be a non-empty list of exact series names")
        b = a.get("band")
        if not (isinstance(b, list) and len(b) == 2 and all(isinstance(x, (int, float)) for x in b) and 0 <= b[0] < b[1] <= 100):
            errs.append("args.band must be [low, high] in cents inside 0-100")
        elif b[0] < 50 < b[1]:
            errs.append("args.band straddles 50c: its mirror is itself; register two cells")
        if a.get("side") not in ("yes", "no"):
            errs.append("args.side must be yes or no")
        h = a.get("h")
        if not (isinstance(h, list) and len(h) == 2 and all(isinstance(x, (int, float)) for x in h) and 0 <= h[0] < h[1]):
            errs.append("args.h must be [low, high] hours before the close")
        if "max_spread" in a and not (isinstance(a["max_spread"], (int, float)) and a["max_spread"] > 0):
            errs.append("args.max_spread must be a positive number of cents")
    else:
        extra = set(a) - {"file", "series", "hist_depth", "params", "sha256"}
        if extra:
            errs.append(f"unknown backtest args: {', '.join(sorted(extra))}")
        f = a.get("file")
        fp = pathlib.Path(root) / f if isinstance(f, str) else None
        if not fp or not fp.is_file() or not str(f).startswith("strategies/"):
            errs.append("args.file must be an existing file under strategies/")
        elif a.get("sha256") != file_sha(fp):
            errs.append(f"args.sha256 must be the file's sha256 as registered (now {file_sha(fp)}): "
                        "a file changed after registration is a new question and needs a new ID")
        if "series" in a and not (isinstance(a["series"], list) and all(isinstance(s, str) and s for s in a["series"])):
            errs.append("args.series must be a list of series prefixes")
        if "hist_depth" in a and not (isinstance(a["hist_depth"], (int, float)) and a["hist_depth"] > 0):
            errs.append("args.hist_depth must be a positive number")
        if "params" in a and not isinstance(a["params"], dict):
            errs.append("args.params must be an object")
    return errs


def _git(root, *args):
    return subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True)


def frozen(path, root=ROOT):
    """None if `path` is tracked and byte-identical to HEAD, else the reason it is not frozen."""
    rel = str(pathlib.Path(path).resolve().relative_to(pathlib.Path(root).resolve()))
    if _git(root, "ls-files", "--error-unmatch", rel).returncode != 0:
        return f"{rel} is not tracked by git: commit the registration BEFORE the look"
    if _git(root, "diff", "--quiet", "HEAD", "--", rel).returncode != 0:
        return f"{rel} differs from HEAD: commit the registration as it is, then look"
    return None


def head_sha(root=ROOT):
    r = _git(root, "rev-parse", "--short=10", "HEAD")
    return r.stdout.strip() if r.returncode == 0 else None


# ------------------------------------------------------------------------------------------ the backfill
def backfill(data=DATA):
    """(complete, sentence) from data/health.json stats.history."""
    try:
        h = json.loads((pathlib.Path(data) / "health.json").read_text(encoding="utf-8"))
        st = (h.get("stats") or {}).get("history")
    except (OSError, ValueError):
        st = None
    if not isinstance(st, dict) or "todo" not in st:
        return False, "data/health.json has no stats.history (bash scripts/sync_data.sh): the backfill state is unknown"
    if st.get("halt"):
        return False, f"the history filing is halted ({st.get('halt')}): tell Engineering"
    done = st.get("series_done") == st.get("series")
    todo = st.get("todo") or 0
    if todo or not done:
        return False, (f"the backfill is not complete: {todo} markets still to candle, {st.get('series_done')} of "
                       f"{st.get('series')} series listed (window from {st.get('from')}). Register now, look later")
    return True, f"the backfill is complete ({st.get('markets')} settled markets, window from {st.get('from')}" + (
        "; the listing stopped at the file-size cap" if st.get("full") else "") + ")"


def filed(data=DATA):
    """{series: [settled rungs, events, first close day, candle days]} of the hold-out, counts only (no outcome read)."""
    out = {}
    for ln in panel.history_markets(data, holdout="only").values():
        m = ln["m"]
        s = out.setdefault(m.get("series") or "?", [0, set(), None, set()])
        s[0] += 1
        s[1].add(m.get("event"))
        c = panel._close_of(ln)
        if c is not None:
            s[2] = c if s[2] is None else min(s[2], c)
    return {k: [v[0], len(v[1]), time.strftime("%Y-%m-%d", time.gmtime(v[2])) if v[2] else None] for k, v in out.items()}


# ------------------------------------------------------------------------------------------ the verdict
def total_looks(cfg, root=ROOT):
    """Every look the fund can ever make: the desks' budgets plus FUND's."""
    per_pod, fund = limits(cfg)
    return max(1, per_pod * max(1, len(pods(root))) + fund)


def bar(total, alpha=ALPHA):
    """One-sided normal critical value for alpha spread over `total` looks (Bonferroni). It depends on the budget,
    not on how many looks were made so far, so nobody gains by looking first."""
    return statistics.NormalDist().inv_cdf(1.0 - alpha / max(1, int(total)))


def verdict(st, b):
    """The fixed reading of one look. st: n (close days), mean, t, lost, worst; b: the fund's t bar."""
    n = st.get("n") or 0
    if n < MIN_DAYS:
        return f"TOO FEW DAYS: {n} close days in the hold-out, {MIN_DAYS} needed (the look is spent)"
    mean, t = st.get("mean"), st.get("t")
    if mean is None or mean <= 0:
        return f"REJECTED: {0.0 if mean is None else mean:+.2f} a close day over {n} hold-out close days"
    if not st.get("lost"):
        return f"NOT CONFIRMED: no losing day in {n} (a short-tail book has shown nothing until it has lost)"
    if t is None or t < b:
        return (f"NOT CONFIRMED: {mean:+.2f} a close day, t {'n/a' if t is None else format(t, '.2f')} on {n} hold-out "
                f"close days, under the fund's bar {b:.2f}: a lead to carry forward, not evidence")
    return (f"CONFIRMED out of sample: {mean:+.2f} a close day, t {t:.2f} on {n} hold-out close days against the fund's "
            f"bar {b:.2f}, {st['lost']} losing days, worst {st['worst']:+.2f}. Evidence on quotes and "
            f"outcomes; size is shown only by a seat on recorded books")


# ------------------------------------------------------------------------------------------ the power of a look
POWER_MIN = 0.5   # under this chance of clearing the bar, at the FULL in-sample mean, a look reads UNLIKELY TO PASS


def close_days(data, names):
    """(in-sample, hold-out) numbers of distinct UTC close days on which a named series has a settled event. Static
    fields only (series, close time): no hold-out quote and no hold-out outcome is read, so this is not a look."""
    names = set(names or [])

    def days(lines):
        out = set()
        for ln in lines:
            c = panel._close_of(ln)
            if (ln.get("m") or {}).get("series") in names and c is not None:
                out.add(time.strftime("%Y-%m-%d", time.gmtime(c)))
        return out

    inside = panel.history_markets(data, holdout="exclude")
    d_in, d_out = days(inside.values()), days(panel.history_markets(data, holdout="only").values())
    for mid, v in panel.outcomes(data, holdout="exclude").items():      # the engine's own recorded closes: in sample
        if mid in inside or not isinstance(v, (list, tuple)) or len(v) < 2 or not v[1]:
            continue
        if mid.split(":", 1)[-1].split("-", 1)[0] in names:
            d_in.add(time.strftime("%Y-%m-%d", time.gmtime(v[1])))
    return len(d_in), len(d_out)


def power(st, d_in, d_out, b):
    """What the in-sample run says about the look BEFORE it is spent. st: the in-sample stats (n close days with a
    bet, t, mean, lost); d_in / d_out: close days of the spec's series in sample and in the hold-out (counts only).
    Returns {"reading", "n_out", "t_full", "p_full", "t_half", "p_half", "need", "p_loss"}; the reading is fixed:
      CANNOT PASS    the in-sample mean is not positive, or fewer than MIN_DAYS hold-out close days are expected
      NOT READABLE   no losing day in sample: the t of a book that has never lost says nothing about the bar
      UNLIKELY TO PASS   under POWER_MIN chance of clearing the bar even if the in-sample mean and sd held in full
      CAN PASS ONLY AT THE FULL IN-SAMPLE MEAN   passes at the full mean, not at half of it (an in-sample number was
                     selected, so the true one is smaller more often than not)
      CAN PASS       at half the in-sample mean too
    None when it cannot be read (no in-sample close day, no t, or no close-day count)."""
    n, t, mean = st.get("n") or 0, st.get("t"), st.get("mean")
    if n < 1 or mean is None or not d_in or d_out is None:
        return None
    n_out = min(1.0, n / float(d_in)) * d_out
    out = {"n_out": n_out, "d_in": d_in, "d_out": d_out, "t_full": None, "p_full": None, "t_half": None, "p_half": None,
           "need": None, "p_loss": None}
    if mean <= 0:
        return dict(out, reading="CANNOT PASS: the in-sample mean is not positive")
    if n < 2 or t is None or t <= 0:
        return None
    phi = statistics.NormalDist().cdf
    t_full = t * (n_out / n) ** 0.5
    q = (st.get("lost") or 0) / float(n)
    out.update(t_full=t_full, p_full=phi(t_full - b), t_half=t_full / 2.0, p_half=phi(t_full / 2.0 - b),
               need=n * (b / t) ** 2, p_loss=1.0 - (1.0 - q) ** n_out)
    if n_out < MIN_DAYS:
        return dict(out, reading=f"CANNOT PASS: about {n_out:.0f} hold-out close days with a bet are expected and "
                                 f"{MIN_DAYS} are needed (TOO FEW DAYS still spends the look)")
    if not st.get("lost"):
        return dict(out, reading="NOT READABLE: no losing day in sample, so the in-sample t is the t of wins only and "
                                 "falls when the first loss arrives")
    if out["p_full"] < POWER_MIN:
        return dict(out, reading="UNLIKELY TO PASS")
    if out["p_half"] < POWER_MIN:
        return dict(out, reading="CAN PASS ONLY AT THE FULL IN-SAMPLE MEAN")
    return dict(out, reading="CAN PASS")


def power_lines(pw, st, b):
    """The fixed sentences for `check`, `power` and a refused `run`."""
    if pw is None:
        return ["power: cannot be read (no in-sample close day with a bet, no t, or the spec names no series): "
                "the look is yours to judge."]
    L = [f"power: {pw['reading']}. In sample the spec bet on {st['n']} of {pw['d_in']} close days of its series; the "
         f"hold-out holds {pw['d_out']} such days, so about {pw['n_out']:.0f} with a bet (a count of close days: no "
         f"hold-out quote or outcome was read)."]
    if pw["t_full"] is not None:
        L.append(f"  if the in-sample mean and sd held there: t about {pw['t_full']:.1f}, clears {b:.2f} about "
                 f"{100 * pw['p_full']:.0f} times in 100; at HALF the in-sample mean (the number was selected, so expect "
                 f"less): t about {pw['t_half']:.1f}, about {100 * pw['p_half']:.0f} in 100. At the in-sample rate the bar "
                 f"needs about {pw['need']:.0f} close days with a bet.")
        if not st.get("lost"):
            L.append("  the look reads NOT CONFIRMED unless the hold-out shows a losing day, and the t above is not "
                     "to be believed: judge it by the size of one loss against the win (price paid against 100c).")
        elif pw["p_loss"] < 0.9:
            L.append(f"  a losing day is needed too: at the in-sample rate the hold-out shows one about "
                     f"{100 * pw['p_loss']:.0f} times in 100.")
    if MIN_DAYS <= pw["n_out"] < 1.5 * MIN_DAYS:
        L.append(f"  about {pw['n_out']:.0f} close days is near the floor of {MIN_DAYS}: fewer spends the look on TOO FEW DAYS.")
    if pw["reading"].startswith(("CANNOT", "UNLIKELY")):
        L.append("  a look is one of the desk's few, for good. Left unspent it costs nothing: carry the file on the "
                 "forward board, or register the sharper cell you would seat with size. `run --anyway` spends it.")
    return L


def do_power(reg, data=DATA, cfg=None, root=ROOT):
    """(power dict or None, in-sample stats, the tool's in-sample line, lines) for one valid registration. The hold-out is not read."""
    st, _, own = run_tool(reg, data, "exclude", root)
    b = bar(total_looks(cfg, root))
    names = reg["args"].get("series") or []
    d_in, d_out = close_days(data, names) if names else (0, None)
    pw = power(st, d_in, d_out, b)
    return pw, st, own, power_lines(pw, st, b)


# ------------------------------------------------------------------------------------------ the tools
def _cell(reg, data):
    import cell
    a = reg["args"]
    res = cell.study(str(data), list(a["series"]), tuple(a["band"]), a["side"], tuple(a["h"]), float(a.get("max_spread", 5.0)))
    p = res["pool"]
    st = {"n": p["n"], "mean": p["mean"], "t": p["t"], "lost": p["lost"], "worst": p["worst"], "events": p["events"],
          "h1": p.get("h1"), "h2": p.get("h2"), "unit": "cents per contract"}
    return st, cell.markdown(res), res["verdict"]


def _backtest(reg, data, root=ROOT):
    import backtest
    a = reg["args"]
    cfg = json.loads((pathlib.Path(root) / "config" / "fund.json").read_text(encoding="utf-8"))
    modname, cls = backtest._load(str(pathlib.Path(root) / a["file"]))
    hs, info = backtest.history_replay(str(data), None, float(a.get("hist_depth", backtest.HIST_DEPTH)),
                                       a.get("series") or None, cfg=cfg, perps=False)
    if hs is None:
        st = {"n": 0, "mean": None, "t": None, "lost": 0, "worst": None, "events": 0, "unit": "dollars"}
        return st, "no history frames in this partition", "no closed bet: nothing shown"
    r = backtest._run(modname, cls.POD, hs, a.get("params") or None, 0.5, seed=info.pop("seed", None),
                      idle_rule_off=True, keep_fills=True, cull_off=True)
    ev = backtest.history_events(str(data), r.pop("_fills"), r.pop("_open"))
    d = ev["days"]
    st = {"n": d.get("n", 0), "mean": d.get("mean"), "t": d.get("t"), "lost": d.get("lost", 0), "worst": d.get("worst"),
          "events": ev["events"].get("n", 0), "unit": "dollars"}
    r["by_event"], r["history"] = ev, info
    al = r.get("all") or {}
    lines = [f"{cls.NAME} ({cls.POD}) file {a['file']} sha256 {a.get('sha256')}",
             f"history replay, perps off, {a.get('hist_depth', backtest.HIST_DEPTH)} contracts ASSUMED displayed a side: "
             f"{r.get('steps')} steps, pnl {al.get('pnl')}, fills {al.get('fills')}, fees {al.get('fees')}, errors {len(r.get('errors') or [])}"]
    lines += backtest.report_lines("history", r)
    return st, "\n".join(lines), backtest.history_verdict(ev)


def run_tool(reg, data, mode, root=ROOT):
    """(stats, report text, the tool's own verdict line) for the registration's spec on one partition of the history."""
    old = panel.set_holdout(mode=mode)
    try:
        with contextlib.redirect_stdout(sys.stderr):
            return _cell(reg, data) if reg["tool"] == "cell" else _backtest(reg, data, root)
    finally:
        panel.set_holdout(mode=old[1])


# ------------------------------------------------------------------------------------------ commands
def used(all_looks, pod):
    return sum(1 for x in all_looks if x.get("pod") == pod)


def gate(pid, root=ROOT, data=DATA, cfg=None, partial=False):
    """The registration, after every refusal that does not need the hold-out. Raises Refused."""
    p = prereg_path(pid, root)
    if not p.exists():
        raise Refused(f"no registration at {p.relative_to(root)}: write it and commit it first (see the module docstring)")
    try:
        reg = json.loads(p.read_text(encoding="utf-8"))
    except ValueError as e:
        raise Refused(f"{p.name} is not valid JSON: {e}")
    errs = problems(reg, pid, root)
    if errs:
        raise Refused(f"{p.name} is not a valid registration: " + "; ".join(errs))
    if panel.holdout_before() is None:
        raise Refused("config history.holdout_before is not set: there is no hold-out to look at")
    why = frozen(p, root)
    if why:
        raise Refused(why)
    if reg["tool"] == "backtest":
        why = frozen(pathlib.Path(root) / reg["args"]["file"], root)
        if why:
            raise Refused(why)
    all_looks = looks(root)
    if any(x["id"] == pid for x in all_looks):
        raise Refused(f"{pid} has had its look (research/holdout/results/{pid}.md): one look per registration, for good")
    per_pod, fund = limits(cfg)
    cap = fund if reg["pod"] == FUND else per_pod
    if used(all_looks, reg["pod"]) >= cap:
        raise Refused(f"{reg['pod']} has used its {cap} looks at the hold-out: the next evidence is forward, on recorded books")
    ok, msg = backfill(data)
    if not ok and not partial:
        raise Refused(msg + " (--partial looks at what is there, is marked, and still spends the look)")
    return reg, all_looks, (ok, msg)


def do_run(pid, root=ROOT, data=DATA, cfg=None, partial=False, now=None, anyway=False):
    reg, all_looks, (complete, msg) = gate(pid, root, data, cfg, partial)
    m, b = len(all_looks) + 1, bar(total_looks(cfg, root))
    pw = None
    try:
        pw, st_in, _, plines = do_power(reg, data, cfg, root)      # in sample only: nothing is spent yet
    except Exception as e:                                         # the power line never blocks a look by failing
        plines = [f"power: not computed ({type(e).__name__}: {e})"]
    if pw is not None and pw["reading"].startswith(("CANNOT", "UNLIKELY")) and not anyway:
        raise Refused(f"{pid} is not spent. " + "\n".join(plines))
    st, report, own = run_tool(reg, data, "only", root)
    v = verdict(st, b)
    now = time.time() if now is None else now
    iso = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(now))
    days = panel.history_days(data, holdout="only")
    look = {"id": pid, "pod": reg["pod"], "tool": reg["tool"], "spec": spec_hash(reg), "sha": head_sha(root), "ts": round(now, 1),
            "iso": iso, "partial": not complete, "look": m, "bar": round(b, 3), "n": st["n"],
            "mean": None if st["mean"] is None else round(st["mean"], 4), "t": None if st["t"] is None else round(st["t"], 3),
            "lost": st["lost"], "worst": None if st["worst"] is None else round(st["worst"], 2), "events": st.get("events"),
            "unit": st["unit"], "first_day": days[0] if days else None, "last_day": days[-1] if days else None, "verdict": v,
            "power": None if pw is None else pw["reading"].split(":")[0], "anyway": bool(anyway)}
    boundary = time.strftime("%Y-%m-%d", time.gmtime(panel.holdout_before()))
    head = [f"# Hold-out look {pid} ({reg['pod']}, {reg['tool']})", "",
            f"Run {iso} at commit {look['sha']}; registration spec {look['spec']}; look {m} fund-wide, bar t {b:.2f}. "
            f"History markets closing before {boundary} only, candle days {look['first_day']} to {look['last_day']}"
            + ("" if complete else f". PARTIAL: {msg}") + ".", "",
            f"**Hold-out verdict: {v}.**", "",
            f"The tool's own line on this partition: {own}.", "",
            f"Hypothesis as registered: {reg['hypothesis']}", "",
            f"In sample, as registered: {reg.get('in_sample') or 'not given'}", "",
            "Before the look (in sample and close-day counts only): " + " ".join(x.strip() for x in plines), "",
            f"If it fails, as registered: {reg['kill']}", "", "---", ""]
    out = hdir(root) / "results" / f"{pid}.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(head) + report + "\n", encoding="utf-8")
    with open(hdir(root) / "LOOKS.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps(look, sort_keys=True) + "\n")
    return look


def do_check(pid, root=ROOT, data=DATA, cfg=None):
    """Validate, then the same spec IN SAMPLE (the hold-out is not read). Returns (registration, lines)."""
    p = prereg_path(pid, root)
    if not p.exists():
        raise Refused(f"no registration at research/holdout/prereg/{pid}.json")
    try:
        reg = json.loads(p.read_text(encoding="utf-8"))
    except ValueError as e:
        raise Refused(f"{p.name} is not valid JSON: {e}")
    errs = problems(reg, pid, root)
    if errs:
        raise Refused(f"{p.name}: " + "; ".join(errs))
    pw, st, own, plines = do_power(reg, data, cfg, root)
    all_looks = looks(root)
    per_pod, fund = limits(cfg)
    cap = fund if reg["pod"] == FUND else per_pod
    f = filed(data)
    names = reg["args"].get("series") or []
    have = "; ".join(f"{s}: {sum(v[0] for k, v in f.items() if k.startswith(s))} hold-out rungs on "
                     f"{sum(v[1] for k, v in f.items() if k.startswith(s))} events" for s in names) or "all series"
    lines = [f"{pid}: valid, spec {spec_hash(reg)}, {'frozen in HEAD' if not frozen(p, root) else 'NOT committed yet'}.",
             f"in sample (hold-out excluded): {st['n']} close days, {st['lost']} losing ({st['unit']}): {own}",
             f"hold-out filed for it (counts only): {have}",
             f"{reg['pod']} has used {used(all_looks, reg['pod'])} of {cap} looks; this would be look {len(all_looks) + 1} "
             f"fund-wide; the bar for every look is t {bar(total_looks(cfg, root)):.2f}.",
             backfill(data)[1] + "."] + plines
    if reg.get("in_sample") in (None, ""):
        lines.append("paste the in-sample line above into `in_sample` before you commit the registration.")
    return reg, lines


def status_lines(root=ROOT, data=DATA, cfg=None):
    before = panel.holdout_before()
    if before is None:
        return ["hold-out vault: off (config history.holdout_before is not set)"]
    all_looks, regs = looks(root), registrations(root)
    per_pod, fund = limits(cfg)
    f = filed(data)
    days = panel.history_days(data, holdout="only")
    L = [f"hold-out vault: history markets closing before {time.strftime('%Y-%m-%d', time.gmtime(before))}. Filed: "
         f"{sum(v[0] for v in f.values())} settled rungs on {sum(v[1] for v in f.values())} events of {len(f)} series; "
         f"candle days {len(days)}" + (f" ({days[0]} to {days[-1]})" if days else "") + ".",
         backfill(data)[1] + ".",
         f"looks: {len(all_looks)} of {total_looks(cfg, root)} made fund-wide; every look faces t {bar(total_looks(cfg, root)):.2f}. "
         f"Budget {per_pod} a desk, {fund} for {FUND}. Used: " + (", ".join(f"{p} {used(all_looks, p)}" for p in sorted({x['pod'] for x in all_looks})) or "none") + "."]
    done = {x["id"]: x for x in all_looks}
    for pid, reg in regs.items():
        if pid in done:
            L.append(f"  {pid} LOOKED {done[pid]['iso']}: {done[pid]['verdict']}")
        elif reg is None or problems(reg, pid, root):
            L.append(f"  {pid} INVALID: " + ("not JSON" if reg is None else "; ".join(problems(reg, pid, root))))
        else:
            a = reg["args"]
            what = (f"{','.join(a['series'])} {a['side'].upper()} {a['band'][0]:g}-{a['band'][1]:g}c h {a['h'][0]:g}-{a['h'][1]:g}"
                    if reg["tool"] == "cell" else a["file"])
            L.append(f"  {pid} REGISTERED ({reg['pod']}, {reg['tool']}: {what})" + ("" if not frozen(prereg_path(pid, root), root) else " NOT COMMITTED"))
    top = sorted(f.items(), key=lambda kv: -kv[1][0])[:12]
    L.append("largest hold-outs (rungs / events / first close): " + "; ".join(f"{k} {v[0]} / {v[1]} / {v[2]}" for k, v in top))
    return L


# ------------------------------------------------------------------------------------------ scripts/validate.py
BYPASS = re.compile(r"""holdout\s*=\s*["'](?:only|all)["']|set_holdout\s*\(|_HOLD\s*\[""")
DIRECT = re.compile(r"""history["']?\s*[/,]\s*["']?(?:markets\.jsonl|candles)|history/(?:markets\.jsonl|candles)""")
SCAN_DIRS = ("research", "pods", "strategies")
LEGACY = "legacy_direct_readers.txt"


def repo_checks(root=ROOT, cfg=None):
    """(errors, warnings) for scripts/validate.py: the looks ledger against the registrations, the budgets, and
    study code that reaches the hold-out without this script."""
    root = pathlib.Path(root)
    errs, warns = [], []
    all_looks, regs = looks(root), registrations(root)
    why = gitfacts.append_only(root, "research/holdout/LOOKS.jsonl")
    if why:
        errs.append(f"research/holdout/LOOKS.jsonl: {why} (a look is spent for good; nobody gets one back)")
    seen = set()
    for x in all_looks:
        pid = x["id"]
        if pid in seen:
            errs.append(f"research/holdout/LOOKS.jsonl: {pid} has two looks (one per registration)")
        seen.add(pid)
        reg = regs.get(pid)
        if not isinstance(reg, dict):
            errs.append(f"hold-out look {pid} has no registration (research/holdout/prereg/{pid}.json)")
        elif spec_hash(reg) != x.get("spec"):
            errs.append(f"research/holdout/prereg/{pid}.json was changed after its look (spec {spec_hash(reg)}, looked at {x.get('spec')})")
        if not (hdir(root) / "results" / f"{pid}.md").exists():
            errs.append(f"hold-out look {pid} has no result file (research/holdout/results/{pid}.md)")
    per_pod, fund = limits(cfg)
    for pod in sorted({x.get("pod") for x in all_looks}):
        cap = fund if pod == FUND else per_pod
        if used(all_looks, pod) > cap:
            errs.append(f"{pod} has {used(all_looks, pod)} hold-out looks (budget {cap})")
    for pid, reg in regs.items():
        if pid not in seen and (reg is None or problems(reg, pid, root)):
            warns.append(f"research/holdout/prereg/{pid}.json: " + ("not JSON" if reg is None else "; ".join(problems(reg, pid, root))))
    lp = hdir(root) / LEGACY
    legacy = {ln.strip() for ln in lp.read_text(encoding="utf-8").splitlines() if ln.strip() and not ln.startswith("#")} if lp.exists() else set()
    for d in SCAN_DIRS:
        for f in sorted((root / d).rglob("*.py")) if (root / d).exists() else []:
            rel = str(f.relative_to(root))
            try:
                txt = f.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            if BYPASS.search(txt):
                errs.append(f"{rel} asks a panel reader for the hold-out: only scripts/holdout.py may (register the question)")
            elif DIRECT.search(txt) and rel not in legacy:
                errs.append(f"{rel} opens the history files itself, which bypasses the hold-out: read through engine.panel "
                            f"(history_markets / history_frames / outcomes / prints)")
    return errs, warns


def main(argv=None):
    ap = argparse.ArgumentParser(description="The hold-out vault: one registered look at the months nobody has studied.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("status")
    for name in ("check", "run"):
        sp = sub.add_parser(name)
        sp.add_argument("id")
        if name == "run":
            sp.add_argument("--partial", action="store_true", help="look although the backfill is not complete (marked; spends the look)")
            sp.add_argument("--anyway", action="store_true", help="spend a look whose power reads CANNOT PASS or UNLIKELY TO PASS")
    pp = sub.add_parser("power", help="the power of every registered look not yet made (in sample only; spends nothing)")
    pp.add_argument("ids", nargs="*")
    ap.add_argument("--data", default=str(DATA))
    a = ap.parse_args(argv)
    cfg = json.loads((ROOT / "config" / "fund.json").read_text(encoding="utf-8"))
    try:
        if a.cmd == "status":
            print("\n".join(status_lines(ROOT, a.data, cfg)))
        elif a.cmd == "check":
            print("\n".join(do_check(a.id, ROOT, a.data, cfg)[1]))
        elif a.cmd == "power":
            made = {x["id"] for x in looks(ROOT)}
            for pid, reg in sorted(registrations(ROOT).items()):
                if (a.ids and pid not in a.ids) or pid in made or reg is None or problems(reg, pid, ROOT):
                    continue
                pw, st, own, lines = do_power(reg, a.data, cfg, ROOT)
                print(f"{pid} ({reg['pod']}): in sample {st['n']} close days, {st['lost']} losing: {own}")
                print("\n".join("  " + ln for ln in lines))
        else:
            done = next((x for x in looks(ROOT) if x["id"] == a.id), None)
            if done:
                print(f"{a.id} had its look {done['iso']} (nothing is counted again): {done['verdict']}")
                return 0
            look = do_run(a.id, ROOT, a.data, cfg, a.partial, anyway=a.anyway)
            print(f"{a.id}: {look['verdict']}")
            print(f"filed research/holdout/results/{a.id}.md and a line in research/holdout/LOOKS.jsonl: commit both.")
    except Refused as e:
        print(f"REFUSED: {e}")
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
