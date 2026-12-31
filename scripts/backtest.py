#!/usr/bin/env python3
"""Backtester for quant researchers: run one strategy through the REAL engine (runner, broker, maker queue,
perps desk, stress gate, fees) over history, and report what it would have made.

  python3 scripts/backtest.py strategies/p2_spreads/p2_x.py                 # all modes that have data
  python3 scripts/backtest.py <file> --mode sim --days 14 --seeds 3         # synthetic world (plumbing only)
  python3 scripts/backtest.py <file> --mode snaps --days 7                  # the ledger's own 30-min snapshots
  python3 scripts/backtest.py <file> --mode candles --days 30               # perps only: Kalshi hourly candles
  python3 scripts/backtest.py <file> --mode history --series KXNATGASD      # ladders: Kalshi's own months of hourly quotes
  python3 scripts/backtest.py <file> --mode fine --series KXNATGASD         # the ledger's two-minute books, live clocks
  python3 scripts/backtest.py <file> --params '{"z_in": 2.0}' --json        # a parameter variant
  (a file that is a seated bot replays with its live params: roster + pods/<POD>/overrides.json clamped to BANDS; the
   header prints `params source:`; `--no-overrides` runs the file's own defaults; `--params` is applied on top)

Modes
  sim      engine/sim.py: planted mean reversion; proves the code trades and survives. Its P&L means NOTHING.
  snaps    data/snaps/<day>/<HHMM>.json.gz (event ladders and, since the relaunch, perps) with results from
           data/meta/settled.json revealed only after their settlement time. Real quotes, real fees. The sandbox is
           seeded as the live engine would hold it at the first replayed snapshot: the candle cache and the
           30-min perp bars cut at that time (no look-ahead; the runner then cuts every frame at its own now) and
           data/meta/rules.json.
  candles  data/cache/perp_candles.json hourly closes for every perp (30 days), quoted at close +- half the
           median OPEN-book spread from data/meta/perp_bars.json (or 5 bps; the report says which, and how many bars
           qualified). The first --warmup-days of the cache are not replayed: they seed perp_bars.json (one hourly
           bar per candle close) and the candle cache, so a bot that needs min_bars of history fits from step one.
           ref is the ledger bars' real index where there is one (as of the step, never later); elsewhere ref = close,
           the basis is 0 and funding is 0: the report says "basis not testable in candles mode".
           Perps strategies only.
  history  (by name only: `--mode history`) Kalshi's OWN hourly candles of every traded rung of the settled daily and
           weekly ladders for the months before the engine existed (data/meta/panel/history, engine/history.py), with
           the real results revealed at the venue's settle time. Quotes are the CLOSING best bid and ask of each hour;
           the size behind them is unknown, so every quoted side is ASSUMED to show --hist-depth contracts (default
           20; a taker gets the usual 50% of it). Taker fills only, no prints. PERPS (since 2026-12-26): every hour
           in which a traded perp has an hourly candle (engine.panel.perp_candles: the permanent archive and the
           cache) the frame carries that perp, quoted as candles mode quotes it (close -+ half the ledger's median
           open-book spread, ref = the ledger's index where there is one, else the close), so a ladder bot that
           prices from a perp `ref` trades here; an hour with no candle has no quote for that perp (it was closed).
           The report says on how many frames perps were present and from when. `--no-perps` gives the old mode.
           The report gives P&L per independent event and per close day, and how many fills hit a quote of an hour
           with no trade. It is quotes-only evidence for ladder bots: many events, assumed size. `--series
           KXNATGASD` makes it fast.
  fine     (by name only: `--mode fine`) the ledger's OWN books at the live engine's two clocks: the 30-minute full
           frames merged with the near-close frames of engine/fine.py (every live tick, about 120 s apart: the top of
           book with its real DISPLAYED size of every quoted market within 3 h of its close, since 2026-12-27). The
           engine runs with the live loop's fast="auto", so a CADENCE "slow" bot acts on the full frames only and a
           "fast" bot on every frame, exactly as seated; `--clock fast|slow` runs the same file on the other clock.
           Results appear at their settle time. Nothing is assumed about size: a taker gets the usual share of what
           was displayed. Not there: prints, the QUOTES of markets more than 3 h from their close between the
           30-minute frames (from 2026-12-29 19Z the frames do hold a row for such a market on every tick it traded,
           with the book of the tick before: `--prints` fills resting orders from it, a bot is never shown it), ext
           feeds, latency. A resting order never fills unless you pass `--prints volume` or `--prints strict`: the
           frames keep each market's `vol` and `last`, so the step in `vol` between two frames becomes one print for
           the tick (volume: at the last trade's price, behind the displayed queue, the upper bound on contracts;
           strict: only when the last trade went THROUGH the order's price, the lower bound). Run a post-only file
           with both and count a maker result only when they agree. The only mode that can run a bot on the
           hourly and 15-minute markets (KXPLATINUM15M, KXPALLADIUM15M: about 190 closes a day) and on the last hour
           of a daily ladder at the minute it acts. Reports P&L per event, per close time and per close day, contracts
           got against contracts displayed, and a verdict line. `--series KXNATGASD` makes it fast.
           The perp clock: until 2026-12-29 the live tick fetched the perps AFTER the event quotes, so in the frames
           recorded before that the perp index is 18 to 68 s newer than the quote a bot is filled at. The report
           counts those ticks; `--perp-lag 1` serves each tick the perps of the recorded tick before it. For a file
           that reads the perps the plain run is an upper bound, the lagged run the lower bound, and only a result
           both agree on counts.
Idle rule: both replay modes switch the Referee's idle retirement (fund/risk.py QUANT_IDLE_DAYS) off inside the
sandbox process only (fund/risk.py is untouched; --keep-idle-rule leaves it on), because a replay starts with no
fills and would retire any bot on day 5 whatever its logic. The report gives the longest fill-less stretch so a
bot that live would have been retired as idle is visible.
Ranking rules: the weekly cull (worst bot of a desk) and death by ranking (bottom desk two weeks running) are off in
every replay too (--keep-cull leaves them on). A one-bot sandbox is always the worst bot of the worst desk, so they
would stop the replay for good at the first weekly passes the bot is under water, and the verdict would be "its P&L
up to its first losing Sundays". The report says when the live rules would have fired. The
bot ladder (-10% halve, -15% retire) and the fault rule stay ON, and a replay they end says so in capitals
("RETIRED IN THIS REPLAY", and "[TRUNCATED ...]" on the history verdict) with the share of the window left untested.
Out-of-sample discipline: pass --split 0.5 to fit on the first half and report the second half separately;
a model that only works in-sample is not a model. Report: P&L, return on allocation, fills, fees, max
drawdown, hourly-return Sharpe (annualised), edge at fill, and per-mode verdicts. Sim P&L is never evidence.
"""
import argparse
import bisect
import collections
import contextlib
import datetime
import gzip
import json
import math
import pathlib
import re
import shutil
import sys
import tempfile
import time

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))


def _sandbox(modname, pod, params=None, alloc=10000.0, cadence="slow"):
    tmp = pathlib.Path(tempfile.mkdtemp(prefix="bt_"))
    (tmp / "root" / "config").mkdir(parents=True)
    (tmp / "root" / "fund").mkdir(parents=True)
    shutil.copy(ROOT / "config" / "fund.json", tmp / "root" / "config" / "fund.json")
    shutil.copy(ROOT / "fund" / "pods.json", tmp / "root" / "fund" / "pods.json")
    bot = {"id": "BT-1", "pod": pod, "name": "backtest", "module": modname, "alloc": alloc, "cadence": cadence}
    if params:
        bot["params"] = params
    json.dump({"bots": [bot]}, open(tmp / "root" / "fund" / "roster.json", "w"))
    return tmp


def seated_params(modname, cls, root=None):
    """The params the LIVE bot runs with, when `modname` is a seated module: roster params + the desk trader's
    `pods/<POD>/overrides.json` clamped to BANDS (the same `engine.runner.apply_overrides` the engine calls).
    Returns (params or None, note). A file that is not seated, or seated by several bots, gets None: defaults."""
    from engine.runner import apply_overrides
    root = pathlib.Path(root) if root else ROOT
    try:
        roster = json.load(open(root / "fund" / "roster.json")).get("bots", [])
    except (OSError, ValueError):
        return None, "defaults (fund/roster.json not readable)"
    seats = [b for b in roster if b.get("module") == modname and b.get("species") != "forecaster"]
    if not seats:
        return None, "defaults (file is not a seated bot)"
    if len(seats) > 1:
        return None, "defaults (%s seat this module: pass --params by hand)" % ", ".join(b["id"] for b in seats)
    bot = seats[0]
    try:
        ov = (json.load(open(root / "pods" / bot["pod"] / "overrides.json")) or {}).get(bot["id"]) or {}
    except (OSError, ValueError):
        ov = {}
    params = apply_overrides(cls, bot.get("params"), ov) if ov else dict(bot.get("params") or {})
    if not params:
        return None, "defaults (seated as %s; no roster params, no overrides)" % bot["id"]
    src = ["roster" if bot.get("params") else None, "overrides.json" if (ov.get("params")) else None]
    return params, "seated %s: %s (the live bot's params; --no-overrides for the file's defaults)" % (
        bot["id"], " + ".join(x for x in src if x) or "defaults")


def _load(path):
    from admit import load
    modname, found = load(pathlib.Path(path))
    if len(found) != 1:
        raise SystemExit(f"{path}: must define exactly one Strategy subclass")
    return modname, found[0]


def _summary(tmp, curve, t_split=None):
    from engine.store import read_json, read_lines
    acct = read_json(tmp / "data" / "accounts" / "BT-1.json", {}) or {}
    fills = [f for p in sorted((tmp / "data" / "fills").glob("*.jsonl")) for f in read_lines(p)] if (tmp / "data" / "fills").exists() else []
    fills = [f for f in fills if f.get("bot") == "BT-1"]
    trades = [f for f in fills if f["side"] in ("buy", "sell")]
    start = 10000.0                                  # the curve is P&L net of flows on a $10,000 base
    out = {}
    for name, rows in (("all", curve), ("in", [r for r in curve if t_split and r[0] < t_split]),
                       ("out", [r for r in curve if t_split and r[0] >= t_split])):
        if len(rows) < 2:
            continue
        eq = [r[1] for r in rows]
        pnl = eq[-1] - eq[0]
        hwm, mdd = eq[0], 0.0
        for e in eq:
            hwm = max(hwm, e)
            mdd = max(mdd, (hwm - e) / max(hwm, 1.0))
        rets = [(b - a) / max(a, 1.0) for a, b in zip(eq, eq[1:])]
        dt = (rows[-1][0] - rows[0][0]) / max(1, len(rows) - 1)
        sharpe = None
        if len(rets) > 5:
            m = sum(rets) / len(rets)
            sd = math.sqrt(sum((x - m) ** 2 for x in rets) / (len(rets) - 1))
            if sd > 0:
                sharpe = round(m / sd * math.sqrt(365 * 86400 / max(dt, 1.0)), 2)
        tr = [f for f in trades if rows[0][0] <= f["ts"] <= rows[-1][0]]
        out[name] = {"pnl": round(pnl, 2), "ret": round(pnl / start, 5), "max_dd": round(mdd, 5), "sharpe": sharpe,
                     "fills": len(tr), "perp_fills": sum(1 for f in tr if f.get("perp")),
                     "fees": round(sum(f.get("fee", 0.0) for f in tr), 2),
                     "edge_at_fill": round(sum(f.get("edge", 0.0) * f["qty"] for f in tr if f.get("fair") is not None) /
                                           max(1.0, sum(f["qty"] for f in tr if f.get("fair") is not None)), 5),
                     "days": round((rows[-1][0] - rows[0][0]) / 86400.0, 1)}
    out["rejects"] = acct.get("rej", 0)
    out["last_reject"] = acct.get("last_reject")
    out["misses"] = acct.get("miss", 0)          # taker orders that found nothing to take at their limit
    out["last_miss"] = acct.get("last_miss")
    out["last_error"] = acct.get("last_error")
    out["status"] = acct.get("status")
    return out


WEEKEND_CLOSE = "Fri 22:00 to Sun 23:00 UTC"


def in_weekend_closure(ts):
    """True inside the weekly perps closure, Friday 22:00 to Sunday 23:00 UTC."""
    d = datetime.datetime.fromtimestamp(ts, datetime.timezone.utc)
    wd, h = d.weekday(), d.hour                       # Monday = 0
    return (wd == 4 and h >= 22) or wd == 5 or (wd == 6 and h < 23)


@contextlib.contextmanager
def replay_idle_rule(off=True):
    """Switch the Referee's idle retirement off for the duration of a replay, in this process only.
    fund/referee.py reads R.QUANT_IDLE_DAYS (locked, 5, in fund/risk.py) on every daily pass; a replay seats the bot on
    its first step with no fills, so without this every bot that has not filled by day 5 is retired whatever its
    logic. The attribute is restored on exit; nothing on disk is touched. A live bot is still subject to the rule,
    which is why _run reports the longest fill-less stretch."""
    from fund import risk as R
    old = R.QUANT_IDLE_DAYS
    if off:
        R.QUANT_IDLE_DAYS = 10 ** 9
    try:
        yield
    finally:
        R.QUANT_IDLE_DAYS = old


def seed_sandbox(tmp, seed):
    """Write the history the live engine would already hold at the first replayed step into the sandbox data dir:
    cache/perp_candles.json (hourly candles), meta/perp_bars.json (30-min bars) and meta/rules.json (rules text for
    ctx.rules(); the live engine reads it from here, engine/runner.py). Cutting at the first step is the caller's job
    (seed_for_snaps / candle_replay); the runner additionally cuts every frame at its own now."""
    if not seed:
        return
    d = tmp / "data"
    for rel, key in (("cache/perp_candles.json", "candles"), ("meta/perp_bars.json", "bars"), ("meta/rules.json", "rules")):
        if seed.get(key) is not None:
            (d / pathlib.Path(rel).parent).mkdir(parents=True, exist_ok=True)
            (d / rel).write_text(json.dumps(seed[key]))
    try:                                              # runner caches rules.json by mtime across sandboxes
        from engine import runner
        runner._FRAME_CACHE.pop("_rules_mt", None)
    except ImportError:
        pass


def _fill_gap_days(trades, t0, t1):
    ts = [t0] + sorted(f["ts"] for f in trades) + [t1]
    return round(max(b - a for a, b in zip(ts, ts[1:])) / 86400.0, 2) if t1 > t0 else 0.0


@contextlib.contextmanager
def replay_cull_rule(off=True, seen=None, clock=None):
    """Switch the two RANKING rules (the Referee's weekly cull of a desk's worst bot, and the allocator's death of the
    bottom desk) off for the duration of a replay, in this process only, and record what they would have done.
    `clock` is a one-item list holding the replay's current time (death_by_ranking is not passed one).

    The cull (fund/referee.weekly_cull) retires the worst bot of a desk each week if it is 7+ days old, has 10+ fills
    and negative P&L and Sharpe. It is a RANKING rule. In a one-bot sandbox the bot is always the worst, so the rule
    becomes "stop for good at the first weekly pass the bot is under water", which (a) ends every replay at a loss,
    biasing the verdict toward LOSES, and (b) used to be invisible: the replay went on for months with no orders and
    the report counted only the close days before. Found 2026-12-27: `--mode history --days 120` gave a gold file 3
    close days and a WTI file 15, with nothing in the report saying why.

    Every weekly pass at which the live rule would have fired is appended to `seen` ({"ts","cause","detail"}), so the
    report can say when a live desk would have lost the bot. Nothing on disk and no locked value is touched; the
    function is restored on exit. The bot ladder (-10% halve, -15% retire) and the fault rule are absolute risk code
    and stay ON: a replay that trips them is retired exactly as live, and _run reports it."""
    clock = clock if clock is not None else [None]
    from fund import allocator as ALLOC
    from fund import referee as REF
    old, old_death = REF.weekly_cull, ALLOC.death_by_ranking

    def weekly_cull(accounts, stats, now):
        out = old(accounts, stats, now)
        if seen is not None:
            seen.extend({"ts": now, "cause": c, "detail": d} for b, c, d in out if b == "BT-1")
        return [] if off else out

    def death_by_ranking(st, ranking):
        # the other ranking rule: the sandbox desk is ranked against seven empty desks, so one bot a few dollars
        # under water two Sundays running is "bottom of the ranking" and its desk is shut (pod-black)
        out = old_death(st, ranking)
        if seen is not None:
            seen.extend({"ts": clock[0], "cause": "pod-black", "detail": c} for _pid, c in out)
        return [] if off else out

    REF.weekly_cull, ALLOC.death_by_ranking = weekly_cull, death_by_ranking
    try:
        yield
    finally:
        REF.weekly_cull, ALLOC.death_by_ranking = old, old_death


def _retirement(tmp, acct, t0, t1):
    """None, or how the replayed bot was retired: {"ts","cause","detail","days_after","share_after"}. After `ts` the
    engine holds no account for it, so the rest of the replay places no order."""
    if (acct or {}).get("status") != "retired":
        return None
    gp = tmp / "data" / "fund" / "graveyard.json"
    g = (json.load(open(gp)) if gp.exists() else {}).get("bots", [])
    row = next((x for x in reversed(g) if x.get("id") == "BT-1"), {})
    died = acct.get("died") or row.get("died")
    out = {"ts": died, "cause": row.get("cause"), "detail": (row.get("detail") or "")[:200], "days_after": None, "share_after": None}
    if died is not None and t0 is not None and t1 is not None:
        out["days_after"] = round(max(0.0, t1 - died) / 86400.0, 2)
        out["share_after"] = round(max(0.0, t1 - died) / (t1 - t0), 3) if t1 > t0 else 0.0
    return out


def _run(modname, pod, snaps, params, split, seed=None, idle_rule_off=True, keep_fills=False, cull_off=True,
         fast=None, cadence="slow", pre_tick=None):
    """Replay `snaps` (a list or any iterable of snapshots in time order: history mode streams them) through the real
    engine in a sandbox. keep_fills=True adds the bot's own fill rows (buys, sells, settlements) under "_fills".
    `fast`, `cadence` and `pre_tick(tmp, snap)` are fine mode's (the live loop's fast="auto" clock, the bot's clock in
    the sandbox roster, and a call before every tick); their defaults are every other mode's behaviour: each step a
    slow tick on which every bot acts."""
    from engine.runner import run_tick
    tmp = _sandbox(modname, pod, params, cadence=cadence)
    try:
        seed_sandbox(tmp, seed)
        curve, errors = [], []
        n, t0, t1 = 0, None, None
        culls, clock = [], [None]
        with replay_idle_rule(idle_rule_off), replay_cull_rule(cull_off, culls, clock):
            for snap in snaps:
                n += 1
                clock[0] = snap["ts"]
                t0 = snap["ts"] if t0 is None else t0
                t1 = snap["ts"]
                if pre_tick is not None:
                    pre_tick(tmp, snap)
                s = run_tick(tmp / "root", tmp / "data", now=snap["ts"], snapshot=snap, build_site=False, record=False,
                             fast=fast)
                errors.extend(e["err"] for e in s["errors"] if e.get("bot") == "BT-1")
                a = json.load(open(tmp / "data" / "accounts" / "BT-1.json")) if (tmp / "data" / "accounts" / "BT-1.json").exists() else None
                if a is not None:
                    eq = a["cash"] + sum(p["q"] * p.get("mk", p["avg"]) for p in a.get("pos", {}).values())
                    eq += sum(p["q"] * ((p.get("mk") or p["avg"]) - p["avg"]) for p in (a.get("perp") or {}).values())
                    # net of capital flows (rookie top-up, capital pulled back, retirement): a constant $10,000 base
                    curve.append((snap["ts"], 10000.0 + eq - a.get("flows", a.get("start", 0.0))))
        t_split = None
        if split and n:
            t_split = t0 + split * (t1 - t0)
        out = _summary(tmp, curve, t_split)
        out["errors"] = errors[:5]
        out["steps"] = n
        acct = json.load(open(tmp / "data" / "accounts" / "BT-1.json")) if (tmp / "data" / "accounts" / "BT-1.json").exists() else {}
        from engine.store import read_lines
        fl = [f for p in sorted((tmp / "data" / "fills").glob("*.jsonl")) for f in read_lines(p)] if (tmp / "data" / "fills").exists() else []
        trades = [f for f in fl if f.get("bot") == "BT-1" and f.get("side") in ("buy", "sell")]
        out["funding"] = round(acct.get("funding", 0.0), 4)
        if n:
            out["idle_rule"] = {"off_in_replay": bool(idle_rule_off),
                                "longest_fill_less_days": _fill_gap_days(trades, t0, t1)}
            out["cull_rule"] = {"off_in_replay": bool(cull_off), "would_fire": len(culls), "first": culls[0] if culls else None}
            out["retired"] = _retirement(tmp, acct, t0, t1)
        if keep_fills:
            out["_fills"] = [f for f in fl if f.get("bot") == "BT-1"]
            out["_open"] = {tok: p.get("q") for tok, p in (acct.get("pos") or {}).items() if p.get("q")}
        return out
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def sim_snaps(days, seed, step_s=1800):
    from engine.sim import SimWorld
    w = SimWorld(seed=seed, step_s=step_s)
    return [w.step() for _ in range(int(days * 86400 / step_s))]


def derive_no_sizes(markets):
    """Recorded snapshot rows (engine/runner._compact) keep ybs/yas but drop nbs/nas, which the live adapter sets
    (engine/adapters/kalshi.py: nbs = yas, nas = ybs). Without them a NO taker buy sees a zero-size ask and never
    fills in snaps mode. A NO ask is the YES bid and a NO bid is the YES ask, so when missing: nas = ybs where na
    is quoted, nbs = yas where nb is quoted. Rows that already carry a size are left alone. Replay-side only: the
    live fill logic is unchanged."""
    for m in markets or []:
        if m.get("nas") is None and m.get("na") is not None and m.get("ybs") is not None:
            m["nas"] = m["ybs"]
        if m.get("nbs") is None and m.get("nb") is not None and m.get("yas") is not None:
            m["nbs"] = m["yas"]
    return markets


def ledger_snaps(data, days):
    data = pathlib.Path(data)
    from engine import panel
    out = []
    settled = panel.outcomes(data)        # the permanent panel's results with settled.json on top
    for s in panel.frames(data):          # raw snaps/ while they exist, the panel (meta/panel/quotes) for older days
        derive_no_sizes(s.get("markets"))
        out.append(s)
    if out:
        t_end = out[-1]["ts"]
        out = [s for s in out if s["ts"] >= t_end - days * 86400]
    for s in out:                                         # results only once they are public
        s["resolved"] = {mid: v[0] for mid, v in settled.items() if v[1] <= s["ts"]}
        s.setdefault("trades", {})
        s.setdefault("ext", {})
        s["ok"] = True
    return out


FALLBACK_FULL_SPREAD_BPS = 5.0           # candles mode when the ledger has no open-book spread for a perp
DEFAULT_WARMUP_DAYS = 5.0                # candles mode: history held back from the replay to seed perp_bars.json
ASSUMED_DEPTH = 500.0                    # contracts at the touch on every candle quote (bs / as, as before)


HIST_DEPTH = 20.0                        # history mode: contracts ASSUMED displayed on each quoted side of a candle


def _hist_size(rec, depth):
    """Give a candle record (sizes 0 by panel's contract) the assumed displayed size on each quoted side. A crossed or
    locked record gets none (a quote nobody could have left standing). Returns 1 when the record was crossed."""
    yb, ya = rec.get("yb"), rec.get("ya")
    if yb is not None and ya is not None and yb >= ya:
        return 1
    if yb is not None:
        rec["ybs"] = rec["nas"] = depth
    if ya is not None:
        rec["yas"] = rec["nbs"] = depth
    return 0


def _candle_quote(t, cl, ref, half, specs):
    """The perp quote both candle-driven modes build from one hourly close: close -+ half the assumed spread, a
    one-level book of ASSUMED_DEPTH, mark = last = close, open."""
    bid, ask = round(cl - half, 6), round(cl + half, 6)
    return {"id": "P:" + t, "ticker": t, "kind": "perp", "title": t, "bid": bid, "ask": ask,
            "bs": ASSUMED_DEPTH, "as": ASSUMED_DEPTH, "lv": {"bids": [[bid, ASSUMED_DEPTH]], "asks": [[ask, ASSUMED_DEPTH]]},
            "last": cl, "ref": ref, "mark": cl, "cs": _cs(t), "minq": 0.01, "open": 1,
            "grp": (specs.get(t) or {}).get("grp", "OTHER"), "und": (specs.get(t) or {}).get("und")}


def hist_perps(data, cfg):
    """(quotes by ts, info, candles) for history mode: {ts: {"P:<ticker>": quote}} for every hourly candle of every
    TRADED perp (perps.tickers; a candles_only ticker is history a bot may read, never a quote), built as candles mode
    builds it. `candles` is the whole candle history ({ticker: rows}, record-only tickers included) for the sandbox
    seed: the runner cuts it at every frame's own time (engine/perptape.PerpHistory), so no frame sees ahead."""
    from engine import panel
    data = pathlib.Path(data)
    allc = panel.perp_candles(data)
    specs = (cfg.get("perps") or {}).get("tickers") or {}
    bars = _read(data / "meta" / "perp_bars.json", {})
    bar_s = _bar_s(cfg)
    by_ts, per = {}, {}
    for t, rows in allc.items():
        if t not in specs:
            continue
        sa = spread_assumption(bars.get(t, []))
        half_frac = sa["frac"] / 2.0 if sa["frac"] else FALLBACK_FULL_SPREAD_BPS / 2.0 * 1e-4
        rs = RefSeries(bars.get(t, []), bar_s)
        n_real = n = 0
        for r in rows:
            ts, cl = r[0], r[4]
            if cl is None:
                continue
            real = rs.at(ts)
            n += 1
            n_real += 1 if real else 0
            by_ts.setdefault(ts, {})["P:" + t] = _candle_quote(t, cl, real if real else cl, cl * half_frac, specs)
        if n:
            per[t] = {"candles": n, "first": rows[0][0], "last": rows[-1][0], "real_ref": n_real,
                      "spread_bps": round(half_frac * 2e4, 2), "spread_from_ledger_bars": sa["n_open_bars"] if sa["frac"] else 0}
    info = {"tickers": per, "first": min(by_ts) if by_ts else None, "last": max(by_ts) if by_ts else None,
            "frames": 0, "perp_only_frames": 0, "quotes": 0}
    return by_ts, info, allc


def history_replay(data, days=None, depth=HIST_DEPTH, series=None, cfg=None, perps=True):
    """(snapshots, info) for history mode: Kalshi's own hourly candle frames from before the engine existed
    (engine.panel.history_frames: the CLOSING best bid and ask of each hour for every traded rung of the settled
    daily and weekly ladders), streamed in time order, with

      * an ASSUMED displayed size `depth` on every quoted side (candles carry no size; the broker then lets a taker
        have fill_fraction of it per rung and tick). This is the one invented number of the mode and every report
        states it;
      * `resolved`: each result once, in the first frame at or after the venue's settle time, and only for markets
        that were quoted in a replayed frame. A closing frame with no markets reveals what is left;
      * perps (when `cfg` is given and `perps` is true): the frame's `perps` holds every traded perp with an hourly
        candle ENDING at the frame's ts (hist_perps); an hour with perp candles and no ladder quote is replayed as a
        perps-only frame so the engine's own bar history has no holes; info["perps"] counts them and
        info["seed"] is the candle history for the sandbox (the runner cuts it at each frame's time);
      * no trade prints (resting orders never fill), no depth ladder, no ext feeds.

    `days` keeps the last N days of the history (None: all); `series` keeps series whose name starts with one of the
    given prefixes. `snapshots` is a generator; `info` is filled while it runs (read it after the replay)."""
    data = pathlib.Path(data)
    from engine import panel
    info = {"depth": depth, "frames": 0, "quotes": 0, "crossed": 0, "markets": 0, "events": 0, "first": None, "last": None,
            "series": sorted(series) if series else "all", "resolved": 0, "unresolved_seen": 0, "source": "kalshi hourly candles"}
    hdays = panel.history_days(data)
    if not hdays:
        return None, info
    want = tuple(series) if series else None
    start = None
    if days:
        start = panel._day_ts(hdays[-1]) + 86400.0 - days * 86400.0

    pq, pinfo = {}, None
    if cfg is not None and perps:
        pq, pinfo, allc = hist_perps(data, cfg)
        info["perps"] = pinfo
        if allc:
            info["seed"] = {"candles": {"ts": 0, "candles": allc}, "bars": None, "rules": None}
    p_stamps = sorted(pq)

    def with_perp_frames(frames):
        """The history frames in time order, with an empty frame at every hour that has perp candles and no ladder
        quote (from the first frame on), so the replayed perps have no holes."""
        i, first = 0, None
        for fr in frames:
            if first is None:
                first = fr["ts"]
                i = bisect.bisect_left(p_stamps, first)
            while i < len(p_stamps) and p_stamps[i] < fr["ts"]:
                yield {"ts": p_stamps[i], "markets": []}
                i += 1
            if i < len(p_stamps) and p_stamps[i] == fr["ts"]:
                i += 1
            yield fr

    def gen():
        settled = panel.outcomes(data)
        seen, events, due = set(), set(), []          # due: (settle ts, id, payout) of seen markets, not yet revealed
        last_ts = None
        src = panel.history_frames(data, start=start)
        for fr in (with_perp_frames(src) if p_stamps else src):
            fp = pq.get(fr["ts"]) or {}
            ms = []
            for m in fr["markets"]:
                if want and not str(m.get("series") or "").startswith(want):
                    continue
                info["crossed"] += _hist_size(m, depth)
                ms.append(m)
                if m["id"] not in seen:
                    seen.add(m["id"])
                    events.add(m.get("event"))
                    r = settled.get(m["id"])
                    if r is not None:
                        due.append((r[1], m["id"], r[0]))
                    else:
                        info["unresolved_seen"] += 1
            if not ms and not (fp and info["frames"]):
                continue                                  # no ladder quote: a frame only for perps, after the first one
            ts = fr["ts"]
            res = {mid: pay for t, mid, pay in due if t <= ts}
            if res:
                due = [d for d in due if d[0] > ts]
            info["frames"] += 1
            info["quotes"] += len(ms)
            info["resolved"] += len(res)
            info["first"] = ts if info["first"] is None else info["first"]
            info["last"] = last_ts = ts
            info["markets"], info["events"] = len(seen), len(events)
            snap = {"ts": ts, "ok": True, "src": "history", "markets": ms, "resolved": res, "trades": {}, "ext": {}}
            if fp:
                snap["perps"] = {k: dict(v) for k, v in fp.items()}
                pinfo["frames"] += 1
                pinfo["quotes"] += len(fp)
                pinfo["perp_only_frames"] += 0 if ms else 1
            yield snap
        if last_ts is not None and due:
            info["resolved"] += len(due)
            yield {"ts": max(last_ts + 3600.0, max(d[0] for d in due) + 1.0), "ok": True, "src": "history", "markets": [],
                   "resolved": {mid: pay for _, mid, pay in due}, "trades": {}, "ext": {}}

    return gen(), info


def _tstat(xs):
    n = len(xs)
    if n < 2:
        return None
    m = sum(xs) / n
    sd = math.sqrt(sum((x - m) ** 2 for x in xs) / (n - 1))
    return round(m / (sd / math.sqrt(n)), 2) if sd > 0 else None


def _cluster(nets):
    """Summary of a list of independent-bet P&Ls."""
    if not nets:
        return {"n": 0}
    tot, best = sum(nets), max(nets)
    return {"n": len(nets), "won": sum(1 for x in nets if x > 0), "lost": sum(1 for x in nets if x < 0),
            "net": round(tot, 2), "mean": round(tot / len(nets), 2), "worst": round(min(nets), 2), "best": round(best, 2),
            "t": _tstat(nets), "best_share": round(best / tot, 3) if tot > 0 else None}


def history_events(data, fills, open_pos=None):
    """Per-event P&L of a history replay from the sandbox's own fill rows. Nested rungs of one close are ONE bet, and
    the daily and weekly ladders of one underlying that close on one UTC day are not independent either, so the
    summary is given per event and per close day. Also counts the taker fills that landed on a quote of an hour in
    which that rung did not trade (`untraded_fills`: the quote may have been stale or one lot deep)."""
    from engine import panel
    hm = panel.history_markets(data)
    ev_net, ev_meta, tok_cash = {}, {}, {}
    want = {}                                           # market id -> [fill ts]: looked up in the candle files below
    n_trades = 0
    for f in fills:
        inst = f.get("inst") or ""
        if f.get("perp") or inst.count(":") < 2:
            continue
        mid = inst.rsplit(":", 1)[0]
        cash = f["qty"] * f["px"] * (-1.0 if f["side"] == "buy" else 1.0) - (f.get("fee") or 0.0)
        tok_cash[inst] = tok_cash.get(inst, 0.0) + cash
        if f["side"] in ("buy", "sell"):
            n_trades += 1
            want.setdefault(mid, []).append(f["ts"])
    still_open = set(open_pos or {})
    for tok, cash in tok_cash.items():
        mid = tok.rsplit(":", 1)[0]
        m = (hm.get(mid) or {}).get("m") or {}
        ev = m.get("event") or mid
        ev_net[ev] = ev_net.get(ev, 0.0) + cash
        e = ev_meta.setdefault(ev, {"series": m.get("series"), "close": m.get("close"), "rungs": 0, "open": 0})
        e["rungs"] += 1
        e["open"] += 1 if tok in still_open else 0
    untraded = 0
    if want:
        for day in panel.history_days(data):
            for ln in panel._jsonl(panel._root(data) / "history" / "candles" / f"{day}.jsonl"):
                tss = want.pop(ln.get("id"), None)
                if tss is None:
                    continue
                volh = {row[0]: (row[4] if len(row) > 4 else None) for row in ln.get("c") or [] if isinstance(row, list) and row}
                untraded += sum(1 for t in tss if not volh.get(t))
            if not want:
                break
    closed = {ev: v for ev, v in ev_net.items() if not ev_meta[ev]["open"]}
    by_day, by_series = {}, {}
    for ev, v in closed.items():
        c = ev_meta[ev]["close"]
        day = time.strftime("%Y-%m-%d", time.gmtime(c)) if c else ev
        by_day[day] = by_day.get(day, 0.0) + v
        by_series.setdefault(ev_meta[ev]["series"] or "?", []).append(v)
    rows = sorted(({"event": ev, "series": ev_meta[ev]["series"], "close": ev_meta[ev]["close"], "rungs": ev_meta[ev]["rungs"],
                    "net": round(v, 2)} for ev, v in closed.items()), key=lambda r: (r["close"] or 0, r["event"]))
    return {"events": _cluster([r["net"] for r in rows]), "days": _cluster(list(by_day.values())),
            "series": {s: _cluster(v) for s, v in sorted(by_series.items())},
            "open_events": sum(1 for ev in ev_net if ev_meta[ev]["open"]),
            "untraded_fills": [untraded, n_trades], "rows": rows}


# ------------------------------------------------------------------------------------ fine mode: the two-minute books
FINE_DAYS = 30.0                         # fine mode: days of near-close coverage replayed by default
FINE_MERGE_S = 1.0                       # a full frame and a fine frame this close in time are the same live tick
PERP_AHEAD_S = 5.0                       # a tick whose open perps' median `ref_ts` is this much later than the frame `ts`
                                         # had its perps fetched AFTER its quotes (every tick before the perps-first fix)


def perp_lead(perps, ts):
    """Median of `ref_ts - ts` over a tick's OPEN perps that carry a `ref_ts` (seconds; positive = the index is newer
    than the instant the tick started, so newer than its event quotes when it is more than a few seconds), or None.
    A closed perp's `ref_ts` is its last real index time (days old on a Sunday) and never enters."""
    xs = sorted(float(q["ref_ts"]) - ts for q in (perps or {}).values()
                if isinstance(q, dict) and q.get("open") and q.get("ref_ts"))
    return xs[len(xs) // 2] if xs else None


PRINT_MODES = ("off", "volume", "strict")
PRINT_MAX_GAP_S = 300.0                  # a volume step between frames further apart than this is trade-through only
PRINT_EPS = 1e-9
PRINT_ROWS = 200                         # maker fills listed in the result (ts, token, side, qty, price), first N
# What the two rules were worth against the ledger's REAL print tape (research/notes/code/synthetic_prints_vs_tape.py,
# research/notes/maker-replay-first-output-2026-12-29.md). Re-run the script before changing a number here.
PRINT_CAL = ("checked 2026-12-29 against the ledger's real print tape on 281 complete two-minute intervals: of the "
             "intervals in which a resting bid really was hit the volume rule finds 74% (YES) and 83% (NO) with 3% false; "
             "for a bid JOINING the best bid it counts 115% and 162% of the contracts that could hit it and the strict "
             "rule 63% and 89% (20% and 28% of the intervals); for a bid one tick BETTER than the best the two rules "
             "are the same rule, 112% and 148% of the contracts")


def volume_print(prev, m, ts, mode, max_gap_s=PRINT_MAX_GAP_S):
    """One print for a market's volume step between two replayed frames, or None: (print, tag).

    The frames hold no prints, but every row keeps `vol` (contracts traded so far) and `last` (the price of the last
    trade). `prev` is the market's previous replayed observation (ts, vol, yes bid, yes ask); `m` its row now. The
    step in `vol` is what traded in between; the side is read from `last` against the PREVIOUS book: at or under the
    old bid a taker SOLD yes (side "no": it hits resting YES bids), at or over the old ask a taker BOUGHT yes (side
    "yes": it hits resting NO bids), inside the old spread the side of the mid it is on.
      volume: the whole step as one print at `last`. Too many contracts when the interval traded at several prices or on
              both sides (45% of intervals do), too few intervals (the other side's prints are not seen).
      strict: trade-through only. The print is moved half a tick against the maker, so an order is hit only when the
              last trade went THROUGH its price (price-time priority then says it was filled), and a print inside the
              old spread is dropped. For an order that IMPROVES the best price the two modes fill alike: any trade
              at the old best is a trade through the better order.
    A step between frames more than `max_gap_s` apart (a market outside its last hours, seen every 30 minutes) is
    trade-through only in both modes: the old book is too old to name a side, but a last trade through a resting
    price still means the order was hit. Tags: "none" (no step), "no_last", "ambiguous", "print", "long"."""
    ts0, vol0, yb0, ya0 = prev
    vol, last = m.get("vol"), m.get("last")
    if vol is None or float(vol) - float(vol0) <= PRINT_EPS:
        return None, "none"
    if last is None:
        return None, "no_last"
    last = float(last)
    long_gap = ts - ts0 > max_gap_s
    through = mode == "strict" or long_gap
    if yb0 is not None and last <= yb0 + PRINT_EPS:
        side = "no"
    elif ya0 is not None and last >= ya0 - PRINT_EPS:
        side = "yes"
    elif through or yb0 is None or ya0 is None or abs(last - (yb0 + ya0) / 2.0) < PRINT_EPS:
        return None, "ambiguous"
    else:
        side = "no" if last < (yb0 + ya0) / 2.0 else "yes"
    yp = last
    if through:
        half = 0.5 * float(m.get("tick") or 0.01)
        yp = last + half if side == "no" else last - half
    return ({"ts": ts, "yp": round(yp, 6), "n": round(float(vol) - float(vol0), 4), "side": side},
            "long" if long_gap else "print")


def step_book(pv):
    """(ts, vol, yes bid, yes ask, last) from a volume-step row's `pv` ([ts, vol, yb, ya, ybs, yas, last], written
    by engine/fine.py), or None when the row has none or it does not parse."""
    if not isinstance(pv, (list, tuple)) or len(pv) < 4:
        return None
    try:
        return (float(pv[0]), float(pv[1]), pv[2], pv[3], pv[6] if len(pv) > 6 else None)
    except (TypeError, ValueError):
        return None


def fine_replay(data, days=FINE_DAYS, series=None, cfg=None, perp_lag=0, prints="off"):
    """(snapshots, info) for fine mode: the ledger's own frames at the live engine's two clocks. The full 30-minute
    frames (`snaps/`, the panel) and the near-close frames of engine/fine.py (every live tick, about 120 s apart: the
    top of book with its DISPLAYED size of every quoted market within a few hours of its close, and the tick's perps)
    are streamed in time order, each snapshot flagged `clock`: "slow" for a full frame, "fast" for a fine-only one.

      * the window is the last `days` days of the near-close coverage and starts at its first FULL frame, so the first
        replayed tick is a real slow tick;
      * a full frame and the fine frame of the same tick are ONE snapshot: the full frame's markets plus the fine rows
        of markets it does not hold (the recorder keeps traded and watched markets, the fine frame every quoted market
        near its close). A fine-only snapshot is PARTIAL: only the markets near their close are in it;
      * `series` keeps markets whose series starts with one of the prefixes; a fine-only frame left empty is skipped,
        a full frame never (the engine's clock, day and week passes stay as live);
      * `resolved`: each result once, in the first frame at or after its settle time, and only for markets seen in a
        replayed frame; a closing frame reveals what is left;
      * sizes are the recorded ones (nas/nbs derived as in snaps mode); no prints (a resting order never fills), no
        ext feeds;
      * perps: the tick's own with `perp_lag` 0. Until the perps-first fix of 2026-12-29 the live tick fetched the
        perps AFTER the event quotes, so in those frames the perp index is 18 to 68 s newer than the quote a bot is
        filled at (info counts them: `perp_ahead`, `perp_lead_med`). `perp_lag` N serves each tick the perps of the
        Nth earlier recorded tick that carried perps (also one skipped by `series`; the first N get none): an index
        about N ticks older than the quote, the honest LOWER bound for a bot that prices from a perp. info["seed"] is the perp candle history (the runner cuts it at each
        frame's time), the ledger's 30-minute perp bars cut at the first frame, and rules.json.

    `snapshots` is a generator; `info` is filled while it runs (read it after the replay)."""
    data = pathlib.Path(data)
    from engine import fine as fine_mod, panel
    slow_s = float(((cfg or {}).get("tick") or {}).get("slow_minutes", 30)) * 60.0
    info = {"frames": 0, "full_frames": 0, "fine_frames": 0, "merged": 0, "dropped_before_first_full": 0,
            "skipped_no_market": 0, "quotes": 0, "markets": 0, "events": 0, "first": None, "last": None,
            "series": sorted(series) if series else "all", "resolved": 0, "unresolved_seen": 0, "perp_frames": 0,
            "perp_lag": int(perp_lag or 0), "step_rows": 0, "perp_ahead": 0, "perp_lead_med": None, "perp_no_lagged": 0, "_leads": [],
            "slow_s": slow_s, "source": "recorded frames: 30-minute full frames and near-close frames (engine/fine.py)"}
    if prints not in PRINT_MODES:
        raise ValueError(f"prints must be one of {PRINT_MODES}, not {prints!r}")
    if prints != "off":
        info["prints"] = {"mode": prints, "n": 0, "contracts": 0.0, "long": 0, "ambiguous": 0, "no_last": 0,
                          "pre_book": 0}
    cov = fine_mod.coverage(data)
    if not cov.get("days"):
        info["why"] = "no near-close frames in the ledger (data/fine, data/meta/panel/fine; bash scripts/sync_data.sh)"
        return None, info
    start = panel._day_ts(cov["first"])
    info["recorded_days"] = cov["days"]
    if days:
        cut = panel._day_ts(cov["last"]) + 86400.0 - float(days) * 86400.0
        info["window_cut"] = bool(cut > start)       # older near-close days exist and were left out (--days)
        start = max(start, cut)
    first_full = next((fr["ts"] for fr in panel.frames(data, start=start)), None)
    if first_full is None:
        info["why"] = "no full 30-minute frame inside the near-close coverage"
        return None, info
    want = tuple(series) if series else None
    bar_s = _bar_s(cfg or {})
    bars = _read(data / "meta" / "perp_bars.json", {}) or {}
    cut_b = {t: [r for r in rows if r[0] + bar_s <= first_full] for t, rows in bars.items()}
    info["seed"] = {"candles": {"ts": 0, "candles": panel.perp_candles(data)}, "bars": {t: v for t, v in cut_b.items() if v},
                    "rules": _read(data / "meta" / "rules.json", None)}
    meta = info["_meta"] = {}                       # market id -> (event, series, close): the event table reads it
    from engine import fine as fine_mod
    settle_offs = fine_mod.offsets(cfg or {})

    def gen():
        settled = panel.outcomes(data)
        state = {"due": [], "last": None}           # due: (settle ts, id, payout) of seen markets, not yet revealed
        events = set()
        lag = info["perp_lag"]
        held_perps = collections.deque(maxlen=lag + 1)    # the perps of the last lag + 1 recorded ticks that had any
        seen_vol = {}                               # market id -> (ts, vol, yb, ya) of its previous replayed row

        def step_prints(ms, ts):
            """{market id: [print, ...]} for the volume steps of this tick (volume_print); {} with --prints off.

            A row with `pv` (engine/fine.py: a market outside its last hours that traded since the tick before, with
            the book of that tick) is priced against `pv` when that is newer than the market's last replayed row: a
            two-minute-old book, so the ordinary rule and not the long-gap one. Volume that traded before `pv` and
            after the last replayed row (a step the recorder did not catch: a restart, the cap) is first made a print
            on the old rule, stamped at `pv`'s time with `pv`'s last price."""
            if prints == "off":
                return {}
            made, pi = {}, info["prints"]

            def add(mid, prev, row, at, pre=False):
                pr, tag = volume_print(prev, row, at, prints)
                if tag in ("ambiguous", "no_last"):
                    pi[tag] += 1
                if pr is None:
                    return
                made.setdefault(mid, []).append(pr)
                pi["n"] += 1
                pi["contracts"] = round(pi["contracts"] + pr["n"], 4)
                pi["long"] += 1 if tag == "long" else 0
                pi["pre_book"] += 1 if pre and tag == "print" else 0

            for m in ms:
                if m.get("vol") is None:
                    continue
                prev = seen_vol.get(m["id"])
                seen_vol[m["id"]] = (ts, float(m["vol"]), m.get("yb"), m.get("ya"))
                pv, pre = step_book(m.get("pv")), False
                if pv is not None and pv[0] < ts and (prev is None or pv[0] > prev[0]):
                    if prev is not None:
                        add(m["id"], prev, {"vol": pv[1], "last": pv[4], "tick": m.get("tick")}, pv[0])
                    prev, pre = pv[:4], True
                if prev is None:
                    continue
                add(m["id"], prev, m, ts, pre)
            return made

        def out(fr, kind):
            own = fr.get("perps") if isinstance(fr.get("perps"), dict) and fr.get("perps") else None
            served = own
            if own is not None and lag:              # every recorded tick counts for the lag, also one skipped below
                held_perps.append(own)
                served = held_perps[0] if len(held_perps) == lag + 1 else None
            ms = [m for m in fr.get("markets") or []
                  if isinstance(m, dict) and m.get("id") and not (want and not str(m.get("series") or "").startswith(want))]
            if kind == "fine" and not ms:
                info["skipped_no_market"] += 1
                return None
            if kind == "fine":
                # a volume-step row (a market outside its last hours that traded since the tick before) is in the
                # broker's book, for resting fills and marks, but never shown to a bot and never tradable on this
                # tick: a fast bot must not be handed two rungs of a twenty-rung ladder
                for m in ms:
                    if "pv" in m:
                        m["stale"] = True
            info["step_rows"] += sum(1 for m in ms if "pv" in m)
            derive_no_sizes(ms)
            fine_mod.stamp(settle_offs, ms)          # `st` on the series that settle before their close (frames before 2026-12-29 have none)
            for m in ms:
                if m["id"] not in meta:
                    meta[m["id"]] = (m.get("event") or m["id"], m.get("series"), m.get("close"))
                    events.add(m.get("event"))
                    r = settled.get(m["id"])
                    if r is not None:
                        state["due"].append((r[1], m["id"], r[0]))
                    else:
                        info["unresolved_seen"] += 1
            ts = fr["ts"]
            res = {mid: pay for t, mid, pay in state["due"] if t <= ts}
            if res:
                state["due"] = [d for d in state["due"] if d[0] > ts]
            info["frames"] += 1
            info["full_frames" if kind == "full" else "fine_frames"] += 1
            info["quotes"] += len(ms)
            info["resolved"] += len(res)
            info["first"] = ts if info["first"] is None else info["first"]
            info["last"] = state["last"] = ts
            info["markets"], info["events"] = len(meta), len(events)
            snap = {"ts": ts, "ok": fr.get("ok") is not False, "src": "fine", "clock": "slow" if kind == "full" else "fast",
                    "markets": ms, "resolved": res, "trades": step_prints(ms, ts), "ext": {}}
            if served:
                snap["perps"] = {k: dict(v) for k, v in served.items() if isinstance(v, dict)}
                info["perp_frames"] += 1
                lead = perp_lead(served, ts)
                if lead is not None:
                    info["_leads"].append(lead)
                    info["perp_ahead"] += 1 if lead > PERP_AHEAD_S else 0
            elif own is not None:
                info["perp_no_lagged"] += 1          # --perp-lag: no tick that far back yet
            return snap

        pending = None                              # a full frame waiting for the fine frame of the same tick
        for fr, src in panel.frames(data, start=first_full, fine=True, with_source=True, steps=True):
            if src == "fine":
                if pending is not None and abs(fr["ts"] - pending["ts"]) < FINE_MERGE_S:
                    have = {m.get("id"): m for m in pending.get("markets") or []}
                    for m in fr.get("markets") or []:      # the full frame's row wins and takes the step row's `pv`
                        if "pv" in m and m.get("id") in have:
                            have[m["id"]].setdefault("pv", m["pv"])
                    for m in fr.get("markets") or []:      # a step row the full frame does not hold stays hidden
                        if "pv" in m and m.get("id") not in have:
                            m["stale"] = True
                    pending["markets"] = list(pending.get("markets") or []) + [m for m in fr.get("markets") or []
                                                                               if m.get("id") not in have]
                    if fr.get("perps") and not pending.get("perps"):
                        pending["perps"] = fr["perps"]
                    info["merged"] += 1
                    continue
                if pending is None and info["frames"] == 0:
                    info["dropped_before_first_full"] += 1
                    continue
                snaps = [out(pending, "full") if pending is not None else None, out(fr, "fine")]
                pending = None
            else:
                snaps = [out(pending, "full") if pending is not None else None]
                pending = fr
            for snap in snaps:
                if snap is not None:
                    yield snap
        if pending is not None:
            yield out(pending, "full")
        if state["last"] is not None and state["due"]:
            info["resolved"] += len(state["due"])
            yield {"ts": max(state["last"] + slow_s, max(d[0] for d in state["due"]) + 1.0), "ok": True, "src": "fine",
                   "clock": "slow", "markets": [], "resolved": {mid: pay for _, mid, pay in state["due"]}, "trades": {},
                   "ext": {}}

    return gen(), info


def force_clock(tmp, snap, slow_s, count=None):
    """Fine mode runs the engine with the live loop's fast="auto", so engine/runner.run_tick itself decides whether a
    tick is slow (30 minutes since the last slow tick, less 20 s) and which bots act. The recorded frames say what the
    live tick was: a full frame was a slow tick, a fine-only frame a fast one. Where the engine's rule would decide
    differently (a full frame missing from the ledger, a restart), this moves `slow_ts` in the SANDBOX's own
    tick_state.json so the recorded kind wins: a slow bot never acts on a partial frame. Returns 1 when it had to."""
    p = tmp / "data" / "tick_state.json"
    ts = _read(p, None)
    if not isinstance(ts, dict) or ts.get("slow_ts") is None:
        return 0                                    # the first tick is slow by the engine's own rule
    want_slow = snap.get("clock") != "fast"
    if (snap["ts"] - ts["slow_ts"] >= slow_s - 20) == want_slow:
        return 0
    ts["slow_ts"] = snap["ts"] - slow_s if want_slow else snap["ts"] - 1.0
    p.write_text(json.dumps(ts))
    if count is not None:
        count[0] += 1
    return 1


def fine_events(fills, open_pos, meta):
    """Per-event P&L of a fine replay from the sandbox's own fill rows. Three clusterings, loosest first: by event
    (nested rungs of one close are ONE bet), by close TIME (events that close at the same instant are one bet: the
    daily and weekly ladder of one underlying, platinum and palladium in the same 15 minutes) and by close DAY.
    `unit` is the one the verdict is judged on: the close day, or the close time when every series the bot traded
    closes more than once a day on average (hourly and 15-minute markets)."""
    tok_cash, n_trades = {}, 0
    for f in fills:
        inst = f.get("inst") or ""
        if f.get("perp") or inst.count(":") < 2:
            continue
        cash = f["qty"] * f["px"] * (-1.0 if f["side"] == "buy" else 1.0) - (f.get("fee") or 0.0)
        tok_cash[inst] = tok_cash.get(inst, 0.0) + cash
        n_trades += 1 if f["side"] in ("buy", "sell") else 0
    still_open = set(open_pos or {})
    ev_net, ev_meta = {}, {}
    for tok, cash in tok_cash.items():
        mid = tok.rsplit(":", 1)[0]
        ev, series, close = meta.get(mid) or (mid, None, None)
        ev_net[ev] = ev_net.get(ev, 0.0) + cash
        e = ev_meta.setdefault(ev, {"series": series, "close": close, "rungs": 0, "open": 0})
        e["rungs"] += 1
        e["open"] += 1 if tok in still_open else 0
    closed = {ev: v for ev, v in ev_net.items() if not ev_meta[ev]["open"]}
    by_time, by_day, by_series, s_times, s_days = {}, {}, {}, {}, {}
    for ev, v in closed.items():
        c, sname = ev_meta[ev]["close"], ev_meta[ev]["series"] or "?"
        day = time.strftime("%Y-%m-%d", time.gmtime(c)) if c else ev
        tkey = int(c) if c else ev
        by_time[tkey] = by_time.get(tkey, 0.0) + v
        by_day[day] = by_day.get(day, 0.0) + v
        by_series.setdefault(sname, []).append(v)
        s_times.setdefault(sname, set()).add(tkey)
        s_days.setdefault(sname, set()).add(day)
    intraday = bool(by_series) and all(len(s_times[s]) / len(s_days[s]) > 1.5 for s in by_series)
    rows = sorted(({"event": ev, "series": ev_meta[ev]["series"], "close": ev_meta[ev]["close"], "rungs": ev_meta[ev]["rungs"],
                    "net": round(v, 2)} for ev, v in closed.items()), key=lambda r: (r["close"] or 0, r["event"]))
    return {"events": _cluster([r["net"] for r in rows]), "times": _cluster(list(by_time.values())),
            "days": _cluster(list(by_day.values())), "series": {s: _cluster(v) for s, v in sorted(by_series.items())},
            "open_events": sum(1 for ev in ev_net if ev_meta[ev]["open"]), "trades": n_trades,
            "unit": "time" if intraday else "day", "rows": rows}


def fill_sizes(data, fills):
    """What the book showed at each taker fill: {"fills", "got", "shown", "share", "median_shown", "under_5"} from the
    recorded frame of the fill's own tick (the side taken: a YES buy lifts `yas`, a NO buy lifts `ybs`, a sell hits the
    other one). Fills whose frame row is not found are counted in "no_row"."""
    from engine import panel
    want = {}
    for f in fills:
        inst = f.get("inst") or ""
        if f.get("perp") or f.get("maker") or f.get("side") not in ("buy", "sell") or inst.count(":") < 2:
            continue
        mid, side = inst.rsplit(":", 1)
        lifts_yes_ask = (f["side"] == "buy") == (side == "Y")
        want.setdefault(round(f["ts"], 3), []).append((mid, "yas" if lifts_yes_ask else "ybs", f["qty"]))
    out = {"fills": sum(len(v) for v in want.values()), "got": 0.0, "shown": 0.0, "no_row": 0, "under_5": 0}
    if not want:
        return out
    shown, left = [], dict(want)
    for fr in panel.frames(data, start=min(want) - 1.0, end=max(want) + 1.0, fine=True):
        key = round(fr["ts"], 3)
        if key not in want:
            continue
        by_id = {m.get("id"): m for m in fr.get("markets") or []}
        rest = []
        for mid, k, qty in left.get(key) or []:
            m = by_id.get(mid)
            if m is None or not m.get(k):
                rest.append((mid, k, qty))
                continue
            out["got"] += qty
            out["shown"] += float(m[k])
            out["under_5"] += 1 if qty < 5 else 0
            shown.append(float(m[k]))
        left[key] = rest
    out["no_row"] = sum(len(v) for v in left.values())
    out["share"] = round(out["got"] / out["shown"], 3) if out["shown"] else None
    out["median_shown"] = sorted(shown)[len(shown) // 2] if shown else None
    out["got"], out["shown"] = round(out["got"], 2), round(out["shown"], 2)
    return out


LATE_MAX_S = 200.0                       # "one tick later": the market's first recorded row within this long of the fill


def late_fills(data, fills, meta=None, max_wait_s=LATE_MAX_S):
    """The same taker orders sent as market orders ONE TICK LATER: the other end of a result made at the quote's own
    instant. Live, a quote is 10 to 100 s old when a bot decides (a tick scans the ladders for about 90 s and the
    bots run at its end), so the truth lies between the fill as booked and this.

    For every event-contract taker fill (not maker, not perp) the market's NEXT recorded row is the first one more
    than 1 s and at most `max_wait_s` after the fill, in the full frames, the near-close frames and the volume-step
    rows (a row flagged `stale` never). The price of the side taken in it: a YES buy `ya`, a NO buy 1 - `yb`, a YES
    sell `yb`, a NO sell 1 - `ya`. slip = (that price - the fill's) for a buy and the reverse for a sell: positive
    means the order costs more a tick later. Counted: `same`, `better`, `worse`, `gone` (no quote on that side: a
    buy whose token holds only buys and settle rows is taken OUT of the result, any other stays as filled and is
    counted `gone_kept`), `unseen` (no row in time: stays as filled). `slip_usd` is the sum of slip x qty, `slip_c`
    its lot-weighted cents a contract, `by_event` the dollars to subtract from each event's net (`meta`: market id ->
    (event, series, close), as fine_events reads it). The fee is left as booked; the size shown a tick later is not
    checked."""
    from engine import panel
    meta = meta or {}
    by_tok, pend = {}, {}
    for f in fills:
        inst = f.get("inst") or ""
        if f.get("perp") or inst.count(":") < 2:
            continue
        by_tok.setdefault(inst, []).append(f)
        if not f.get("maker") and f.get("side") in ("buy", "sell"):
            pend.setdefault(inst.rsplit(":", 1)[0], []).append(f)
    out = {"fills": sum(len(v) for v in pend.values()), "seen": 0, "unseen": 0, "same": 0, "better": 0, "worse": 0,
           "gone": 0, "gone_kept": 0, "contracts": 0.0, "slip_usd": 0.0, "slip_c": None, "wait_med": None, "rows": [],
           "by_event": {}}
    if not pend:
        return out
    takers = [f for v in pend.values() for f in v]
    nxt = {}
    for fr in panel.frames(data, start=min(f["ts"] for f in takers), end=max(f["ts"] for f in takers) + max_wait_s + 1.0,
                           fine=True, steps=True):
        ts = fr.get("ts")
        if ts is None or not pend:
            continue
        for m in fr.get("markets") or []:
            q = pend.get(m.get("id")) if isinstance(m, dict) else None
            if not q or m.get("stale"):
                continue
            keep = []
            for f in q:
                if ts <= f["ts"] + 1.0:
                    keep.append(f)
                elif ts - f["ts"] <= max_wait_s:
                    nxt[id(f)] = (ts, m.get("yb"), m.get("ya"))
            if keep:
                pend[m["id"]] = keep
            else:
                del pend[m["id"]]
    waits = []
    for f in takers:
        got = nxt.get(id(f))
        if got is None:
            out["unseen"] += 1
            continue
        ts, yb, ya = got
        mid, side = f["inst"].rsplit(":", 1)
        buy, yes = f["side"] == "buy", side == "Y"
        q = (ya if yes else yb) if buy else (yb if yes else ya)        # the YES quote the order would have met
        px2 = None if q is None else (q if yes else round(1.0 - q, 6))
        ev = (meta.get(mid) or (mid,))[0]
        out["seen"] += 1
        waits.append(ts - f["ts"])
        if px2 is None or not 0.0 < px2 < 1.0:
            rows = by_tok[f["inst"]]
            pays = [r["px"] for r in rows if r.get("side") == "settle"]
            if buy and pays and all(r.get("side") in ("buy", "settle") for r in rows):
                out["gone"] += 1                    # not filled a tick later: its whole P&L leaves the result
                out["by_event"][ev] = out["by_event"].get(ev, 0.0) + f["qty"] * (pays[0] - f["px"]) - (f.get("fee") or 0.0)
            else:
                out["gone_kept"] += 1
            out["rows"].append([round(f["ts"], 1), f["inst"], f["side"], f["qty"], f["px"], None, round(ts - f["ts"])])
            continue
        slip = (px2 - f["px"]) * (1.0 if buy else -1.0)
        out["same" if abs(slip) < 1e-9 else "worse" if slip > 0 else "better"] += 1
        out["contracts"] += f["qty"]
        out["slip_usd"] += slip * f["qty"]
        out["by_event"][ev] = out["by_event"].get(ev, 0.0) + slip * f["qty"]
        out["rows"].append([round(f["ts"], 1), f["inst"], f["side"], f["qty"], f["px"], round(px2, 4), round(ts - f["ts"])])
    if out["contracts"]:
        out["slip_c"] = round(100.0 * out["slip_usd"] / out["contracts"], 2)
    out["wait_med"] = round(sorted(waits)[len(waits) // 2]) if waits else None
    out["contracts"], out["slip_usd"] = round(out["contracts"], 2), round(out["slip_usd"], 2)
    out["by_event"] = {k: round(v, 4) for k, v in out["by_event"].items()}
    out["rows"] = out["rows"][:PRINT_ROWS]
    return out


def late_events(ev, delta):
    """The clusters of a fine_events table with each closed event's net reduced by `delta[event]` (late_fills):
    {"events", "times", "days"}, keyed and nested exactly as fine_events does."""
    by_time, by_day, nets = {}, {}, []
    for r in ev.get("rows") or []:
        v = r["net"] - (delta.get(r["event"]) or 0.0)
        c = r.get("close")
        nets.append(v)
        by_time[int(c) if c else r["event"]] = by_time.get(int(c) if c else r["event"], 0.0) + v
        day = time.strftime("%Y-%m-%d", time.gmtime(c)) if c else r["event"]
        by_day[day] = by_day.get(day, 0.0) + v
    return {"events": _cluster(nets), "times": _cluster(list(by_time.values())), "days": _cluster(list(by_day.values()))}


def run_fine(modname, pod, file_cadence, data, cfg, days=FINE_DAYS, series=None, clock=None, params=None, split=0.5,
             idle_rule_off=True, cull_off=True, perp_lag=0, prints="off"):
    """One fine-mode replay: the result dict of `_run` with `by_event` (fine_events), `sizes` (fill_sizes) and `fine`
    (what was replayed and on which clock), or {"skipped": why}. `clock` overrides the file's CADENCE. `prints`
    "volume" or "strict" fills resting orders from the frames' volume steps (volume_print); "off" never fills one."""
    fs, finfo = fine_replay(data, days, series, cfg=cfg, perp_lag=perp_lag, prints=prints)
    if fs is None:
        return {"skipped": finfo.get("why") or "no near-close frames"}
    cadence = clock or file_cadence or "slow"
    forced, acted = [0], [0]

    def pre_tick(tmp, snap):
        force_clock(tmp, snap, finfo["slow_s"], forced)
        acted[0] += 1 if cadence == "fast" or snap.get("clock") != "fast" else 0

    r = _run(modname, pod, fs, params, split, seed=finfo.pop("seed", None), idle_rule_off=idle_rule_off, keep_fills=True,
             cull_off=cull_off, fast="auto", cadence=cadence, pre_tick=pre_tick)
    fills = r.pop("_fills")
    meta = finfo.pop("_meta", {})
    r["by_event"] = fine_events(fills, r.pop("_open"), meta)
    r["sizes"] = fill_sizes(data, fills)
    late = late_fills(data, fills, meta)
    late.update(late_events(r["by_event"], late.pop("by_event")))
    r["late"] = late
    if finfo.get("prints"):
        mk = [f for f in fills if f.get("maker") and not f.get("perp") and f.get("side") in ("buy", "sell")]
        finfo["prints"].update(maker_fills=len(mk), maker_contracts=round(sum(f["qty"] for f in mk), 2),
                               rows=[[round(f["ts"], 1), f["inst"], f["side"], f["qty"], f["px"]] for f in mk[:PRINT_ROWS]])
    leads = sorted(finfo.pop("_leads", []))
    finfo["perp_lead_med"] = round(leads[len(leads) // 2], 1) if leads else None
    finfo.update(cadence=cadence, cadence_from="--clock" if clock else "the file's CADENCE", clock_forced=forced[0],
                 bot_ticks=acted[0], frames=r["steps"])
    r["fine"] = finfo
    return r


def _bar_s(cfg):
    return float((cfg.get("perps") or {}).get("bar_minutes", 30)) * 60.0


def _read(path, default):
    path = pathlib.Path(path)
    try:
        return json.load(open(path)) if path.exists() else default
    except (OSError, ValueError):
        return default


def spread_assumption(rows):
    """Median open-book spread (fraction of the bar mid) from a ticker's stored bars [ts, mid, ref, spread, open].
    Qualifying bars: open flag set (a row with no flag counts as open, as it always has), not stale (engine/perptape
    bar_flags: a frozen quote is no information), a positive spread and mid. Closed-book bars (the weekend template
    book: 150-980 bps on the energy perps) are never used for a live-spread assumption, and are counted and their median
    kept so the report can say what was set aside. Returns a dict; frac is None when nothing qualifies."""
    from engine.perptape import bar_flags
    rows = [r for r in rows if len(r) > 3]
    fl = bar_flags(rows)
    ok, closed, stale = [], [], 0
    for r, (op, st) in zip(rows, fl):
        if not (r[3] and r[1]):
            continue
        frac = r[3] / r[1]
        if not op:
            closed.append(frac)
        elif st:
            stale += 1
        else:
            ok.append(frac)
    med = lambda xs: sorted(xs)[len(xs) // 2] if xs else None
    return {"frac": med(ok), "n_open_bars": len(ok), "n_closed_bars_set_aside": len(closed), "n_stale_open_bars": stale,
            "closed_book_median_bps": None if not closed else round(med(closed) * 1e4, 1)}


class RefSeries:
    """The ledger bars' index (ref) for one ticker, readable only as of a time: the bar stamped s (its slot start) holds
    the last tick of [s, s + bar_s), so it is known at s + bar_s and never earlier. A reading older than max_age
    seconds is not used (the book was closed or the ledger has a hole): the caller falls back to ref = close."""

    def __init__(self, rows, bar_s, max_age=None):
        self.bar_s = bar_s
        self.max_age = max_age if max_age is not None else 2.0 * bar_s
        pts = sorted((r[0] + bar_s, r[2]) for r in rows if len(r) > 2 and r[2])
        self.avail = [p[0] for p in pts]
        self.ref = [p[1] for p in pts]

    def at(self, ts):
        i = bisect.bisect_right(self.avail, ts) - 1
        if i < 0 or ts - self.avail[i] > self.max_age:
            return None
        return self.ref[i]


def candle_replay(data, days, cfg, warmup_days=0.0):
    """(snaps, info) for candles mode. Every hourly step quotes each perp that has a candle ending then, at its close
    +- half the assumed spread (spread_assumption; 5 bps full when the ledger has no open-book bars for it).
    mark = last = close; ref = the ledger bars' real index as of the step (RefSeries, never from the future) where there
    is one, else the close, and info['ref'] counts which. The quote carries a one-level depth (lv) of ASSUMED_DEPTH so a
    bot that sizes off lv has something to read (the engine itself falls back to bs / as when lv is absent: no change).

    The replayed window is the last `days` days of the cache, but never the first `warmup_days` of it: those candles are
    history, not steps, and info['seed'] carries what the live engine would hold at the first step: the candle cache
    (ts <= first step) and one 30-min-slot bar per candle close strictly before the first step, [ts, close, ref,
    full spread, open=1], so ctx.perp_hist(res='bars'/'hourly') has history from step one and no candle after the
    first step is visible."""
    data = pathlib.Path(data)
    src = _read(data / "cache" / "perp_candles.json", {})
    from engine import panel as _panel
    c = _panel.perp_candles(data)       # the permanent archive with the cache on top (the cache alone rolls at 30 days)
    bars = _read(data / "meta" / "perp_bars.json", {})
    specs = (cfg.get("perps") or {}).get("tickers") or {}
    c_rec = {}
    if specs:                       # a candles_only (record-only) ticker is data, never a perp (or a step) the replay offers
        c_rec = {t: rows for t, rows in c.items() if t not in specs}
        c = {t: rows for t, rows in c.items() if t in specs}
    bar_s = _bar_s(cfg)
    stamps_all = sorted({r[0] for rows in c.values() for r in rows if r[4] is not None})
    stamps = list(stamps_all)
    if stamps:
        stamps = [t for t in stamps if t >= stamps[-1] - days * 86400]
        if warmup_days:
            stamps = [t for t in stamps if t >= stamps_all[0] + warmup_days * 86400]
    first_ts = stamps[0] if stamps else None
    wanted = set(stamps)
    sp_info, ref_series, quote, seed_bars, seed_candles = {}, {}, {}, {}, {}
    ref_info = {}
    by_ts = {}
    for t, rows in c.items():
        sa = spread_assumption(bars.get(t, []))
        half_frac = sa["frac"] / 2.0 if sa["frac"] else FALLBACK_FULL_SPREAD_BPS / 2.0 * 1e-4
        sp_info[t] = dict(sa, assumed_full_bps=round(half_frac * 2e4, 2),
                          source="median open-book spread of %d ledger bars" % sa["n_open_bars"] if sa["frac"] else
                          "fallback %.0f bps full spread (no open-book ledger bars for this perp)" % FALLBACK_FULL_SPREAD_BPS)
        rs = RefSeries(bars.get(t, []), bar_s)
        ref_info[t] = {"real_ref_steps": 0, "close_ref_steps": 0, "ledger_ref_points": len(rs.avail), "first_real_ref_ts": None, "last_real_ref_ts": None}
        sb = []
        for ts, o, h, l, cl, v in rows:
            if cl is None:
                continue
            real = rs.at(ts)
            ref = real if real else cl
            half = cl * half_frac
            if first_ts is not None and ts < first_ts:              # history: a bar per candle close, no step
                sb.append([ts, round(cl, 6), ref, round(2 * half, 6), 1])
            if ts not in wanted:
                continue
            ri = ref_info[t]
            if real:
                ri["real_ref_steps"] += 1
                ri["first_real_ref_ts"] = ri["first_real_ref_ts"] or ts
                ri["last_real_ref_ts"] = ts
            else:
                ri["close_ref_steps"] += 1
            by_ts.setdefault(ts, {})["P:" + t] = _candle_quote(t, cl, ref, half, specs)
        if sb:
            seed_bars[t] = sb
        if first_ts is not None:
            seed_candles[t] = [r for r in rows if r[0] <= first_ts]
    if first_ts is not None:        # record-only candles stay readable as history (ctx.perp_hist hourly), cut at the first step: no look-ahead
        for t, rows in c_rec.items():
            seed_candles[t] = [r for r in rows if r[0] <= first_ts]
    snaps = [{"ts": ts, "ok": True, "markets": [], "trades": {}, "ext": {}, "resolved": {}, "perps": by_ts[ts]} for ts in stamps]
    n_close = sum(r["close_ref_steps"] for r in ref_info.values())
    n_real = sum(r["real_ref_steps"] for r in ref_info.values())
    seed = {"candles": {"ts": min(src.get("ts") or first_ts or 0, first_ts or 0), "candles": seed_candles, "seeded_for": first_ts},
            "bars": seed_bars, "rules": None} if first_ts is not None else None
    info = {"first_step_ts": first_ts, "steps": len(snaps), "warmup_days": warmup_days, "bar_resolution_s": 3600,
            "seeded_bars": {t: len(v) for t, v in seed_bars.items()},
            "seeded_candles": {t: len(v) for t, v in seed_candles.items()},
            "spread": sp_info, "ref": ref_info,
            "basis_testable": bool(n_real) and not n_close,
            "basis_note": ("basis not testable in candles mode: ref = close on %d of %d perp-steps (basis 0, funding 0)" % (n_close, n_close + n_real)
                           if n_close else "real ledger ref on every perp-step"),
            "weekend_closure_steps": [sum(1 for s_ in snaps if in_weekend_closure(s_["ts"])), len(snaps)]}
    return snaps, info, seed


def candle_snaps(data, days, cfg, warmup_days=0.0):
    """Candle steps only (see candle_replay for the seed and the report)."""
    return candle_replay(data, days, cfg, warmup_days)[0]


def snaps_seed(data, snaps, cfg):
    """(seed, info) for snaps mode: the ledger's candle cache and 30-min perp bars cut at the FIRST replayed snapshot's
    ts (candle ts is its period END, so a candle with ts <= first ts is already closed; a bar stamped s holds the last tick
    of [s, s + bar_s) so it needs s + bar_s <= first ts), plus data/meta/rules.json. Nothing later is copied, and the
    runner cuts every frame at its own now on top of this."""
    data = pathlib.Path(data)
    if not snaps:
        return None, {}
    t0 = snaps[0]["ts"]
    bar_s = _bar_s(cfg)
    src = _read(data / "cache" / "perp_candles.json", {})
    cc = src.get("candles", {}) if isinstance(src, dict) else {}
    cut_c = {t: [r for r in rows if r[0] <= t0] for t, rows in cc.items()}
    bars = _read(data / "meta" / "perp_bars.json", {})
    cut_b = {t: [r for r in rows if r[0] + bar_s <= t0] for t, rows in bars.items()}
    cut_b = {t: v for t, v in cut_b.items() if v}
    rules = _read(data / "meta" / "rules.json", None)
    inside = sum(1 for s in snaps if in_weekend_closure(s["ts"]))
    perp_quotes = [q for s in snaps for q in (s.get("perps") or {}).values()]
    seed = {"candles": {"ts": min(src.get("ts") or t0, t0), "candles": cut_c, "seeded_for": t0}, "bars": cut_b, "rules": rules}
    info = {"first_step_ts": t0, "steps": len(snaps),
            "seeded_candles": {t: len(v) for t, v in cut_c.items()},
            "candles_dropped_after_first_step": sum(len(rows) - len(cut_c[t]) for t, rows in cc.items()),
            "seeded_bars": {t: len(v) for t, v in cut_b.items()},
            "bars_dropped_after_first_step": sum(len(rows) - len(cut_b.get(t, [])) for t, rows in bars.items()),
            "rules_seeded": None if rules is None else len(rules),
            "weekend_closure_steps": [inside, len(snaps)], "weekend_closure": WEEKEND_CLOSE,
            "perp_quotes_with_lv": [sum(1 for q in perp_quotes if q.get("lv")), len(perp_quotes)],
            "perp_quotes_open": [sum(1 for q in perp_quotes if q.get("open")), len(perp_quotes)]}
    return seed, info


_CS = {}


def _cs(t):
    """Contract size as the live engine last saw it (newest ledger snapshot), else the 2026-12 values."""
    if not _CS:
        try:
            p = sorted((ROOT / "data" / "snaps").glob("*/*.json.gz"))[-1]
            for pid, q in (json.load(gzip.open(p, "rt")).get("perps") or {}).items():
                if q.get("cs"):
                    _CS[pid[2:]] = float(q["cs"])
        except (IndexError, OSError, ValueError):
            pass
        for k, v in {"KXWTIFUTURE": 0.01, "KXBRENTFUTURE": 0.01, "KXHHGASFUTURE": 0.1, "KXGOLDPERP": 0.001,
                     "KXSILVERPERP": 0.1, "KXPLATINUMPERP": 0.001, "KXPALLADIUMPERP": 0.001, "KXALUMINUMPERP": 0.001,
                     "KXCOPPERPERP": 1.0, "KXRBOBFUTURE": 1.0, "KXDIESELFUTURE": 1.0}.items():
            _CS.setdefault(k, v)
    return _CS.get(t, 1.0)


_BASIS_RE = re.compile(r"""basis|\.ref\b|['"]ref['"]|ref_ts|perp_ref_age|\bfunding\b""")


def reads_perps(path):
    """Does the strategy's source read the perps (ctx.perps, ctx.perp(...), perp_hist, a `.ref`)? Such a bot prices
    an event quote from the index, so the order in which a tick fetched the two matters to its replay."""
    try:
        return bool(re.search(r"\bperps?\b|perp_|\.ref\b", pathlib.Path(path).read_text()))
    except OSError:
        return False


def _reads_basis(path):
    """True when the strategy's source mentions the basis, the ref (index) or funding: its result in candles mode
    is then not testable unless the report says real ref covered every step."""
    try:
        return bool(_BASIS_RE.search(pathlib.Path(path).read_text()))
    except OSError:
        return False


def _utc(ts):
    return time.strftime("%Y-%m-%d %H:%MZ", time.gmtime(ts)) if ts else "?"


def _cl(label, c):
    if not c.get("n"):
        return f"{label}: none"
    return (f"{label}: {c['n']} ({c['won']} won, {c['lost']} lost), net {c['net']}, mean {c['mean']}, worst {c['worst']}, best "
            f"{c['best']}, t {c['t']}" + (f", best is {c['best_share']:.0%} of the profit" if c.get("best_share") is not None else ""))


HIST_MIN_BETS, HIST_MIN_T = 20, 2.0      # history verdict: independent close days wanted, and the t of their mean


def history_verdict(ev):
    """One line on what a history replay shows, judged on close DAYS (the stricter clustering)."""
    d = ev["days"]
    n = d.get("n", 0)
    if not n:
        return "no closed bet: nothing shown"
    if d["net"] <= 0:
        return f"LOSES on Kalshi's history: {d['net']} over {n} close days (mean {d['mean']} a day)"
    if n < HIST_MIN_BETS:
        return f"positive on only {n} independent close days: not evidence yet ({HIST_MIN_BETS}+ wanted)"
    if d["t"] is None or d["t"] < HIST_MIN_T:
        return (f"positive but not told apart from luck: t {d['t']} on {n} close days ({HIST_MIN_T:g}+ wanted); "
                f"{d['lost']} losing days, worst {d['worst']} against a mean of {d['mean']}")
    if (d.get("best_share") or 0) > 0.5:
        return f"positive, t {d['t']} on {n} close days, but one day is {d['best_share']:.0%} of the profit: not evidence"
    return (f"quotes-only evidence: t {d['t']} on {n} close days. The size behind the quotes is ASSUMED, so this supports a "
            f"capped Rookie seat on recorded books, which is the test of fills; it is not proof of an edge")


def hist_perp_lines(h):
    """What a history replay had for perps: on how many frames, from when, quoted how."""
    p = h.get("perps")
    if p is None:
        return ["perps: none in this replay (--no-perps): a bot that prices from a perp or a ref cannot trade"]
    if not p.get("frames"):
        return [f"perps: no hourly perp candle inside the replayed hours (candles held {_utc(p.get('first'))} to "
                f"{_utc(p.get('last'))}): a bot that prices from a perp or a ref cannot trade here"]
    tk = p.get("tickers") or {}
    real = sum(x["real_ref"] for x in tk.values())
    tot = sum(x["candles"] for x in tk.values())
    led = sum(1 for x in tk.values() if x["spread_from_ledger_bars"])
    return [f"perps: on {p['frames']} of {h['frames']} frames ({p['perp_only_frames']} with no ladder quote), candles "
            f"{_utc(p['first'])} to {_utc(p['last'])}, {len(tk)} perps. ASSUMED: quoted at the hourly close -+ half the "
            f"ledger's median open-book spread ({led} of {len(tk)} perps; else {FALLBACK_FULL_SPREAD_BPS:g} bps), {ASSUMED_DEPTH:g} "
            f"contracts a side; ref = the ledger's index on {real} of {tot} candles, else the close (basis 0: a basis "
            f"signal is not testable); an hour with no candle has no perp quote",
            "close days before the first perp candle cannot show a perp-priced bot anything: count only the days it could trade"]


def history_lines(rr):
    """The report of a history-mode run: what was replayed, the one assumption, and P&L per independent bet."""
    h, ev = rr.get("history") or {}, rr.get("by_event") or {}
    out = []
    if h:
        out.append(f"Kalshi history {_utc(h['first'])} to {_utc(h['last'])}: {h['frames']} hourly frames, {h['markets']} rungs on "
                   f"{h['events']} events (series {h['series'] if h['series'] == 'all' else ','.join(h['series'])})")
        out.append(f"ASSUMED: {h['depth']:g} contracts displayed on each quoted side of every hourly CLOSING quote (candles carry no "
                   f"size); taker fills only (no prints: a resting order never fills); no ext feeds; "
                   f"{h['crossed']} crossed quotes given no size; {h['unresolved_seen']} rungs without a result")
        out.extend(hist_perp_lines(h))
    if ev:
        out.append(_cl("bets by event (nested rungs of one close are one bet)", ev["events"]))
        out.append(_cl("bets by close day (ladders closing the same day move together)", ev["days"]))
        for sname, c in ev["series"].items():
            out.append(_cl(f"  {sname}", c))
        u, n = ev["untraded_fills"]
        out.append(f"fills on a quote of an hour in which the rung did not trade: {u} of {n}"
                   + ("  (stale-quote risk: read these as unproven)" if n and u / n > 0.25 else ""))
        if ev.get("open_events"):
            out.append(f"{ev['open_events']} events still open at the end (not counted above)")
        rt = truncated(rr)
        out.append("verdict: " + history_verdict(ev) + (
            f"  [TRUNCATED: retired by '{rt['cause']}' on {_utc(rt['ts'])} with {rt['share_after']:.0%} of the replay left; "
            "this is a verdict on the days before it, not on the window]" if rt else ""))
        if rr.get("reads_perps") and not n:
            pf = ((h.get("perps") or {}).get("frames") or 0) if h else 0
            out.append("this strategy's source reads perps, a ref or ext feeds: " + (
                f"perps were present on {pf} of {h['frames']} frames and it still made 0 fills (its entry test never passed "
                "there, or it needs an ext feed or a perp with no candle in those hours)" if pf else
                "these history frames carry none, so 0 fills here says nothing about it (judge it on snaps and candles)"))
    ir = rr.get("idle_rule") or {}
    if ir:
        out.append(f"longest stretch without a fill {ir['longest_fill_less_days']} days (idle rule off in this replay)")
    out.extend(stop_lines(rr))
    return out


STOP_MIN_SHARE = 0.05        # a retirement with less than this share of the replay left does not qualify the verdict


def stop_lines(rr):
    """Lines about the rules that can end a replay early: a retirement (always loud) and the weekly cull."""
    out = []
    rt, cr = rr.get("retired"), rr.get("cull_rule") or {}
    if rt:
        left = "" if rt.get("days_after") is None else (
            f": it placed no order in the last {rt['days_after']} days ({rt['share_after']:.0%} of the replay). "
            "Every figure here covers only the time before that")
        out.append(f"RETIRED IN THIS REPLAY on {_utc(rt.get('ts'))} by the '{rt.get('cause')}' rule ({rt.get('detail')}){left}")
    if cr:
        f = cr.get("first")
        if cr.get("off_in_replay"):
            out.append("ranking rules off in this replay (the weekly cull of a desk's worst bot and the death of the bottom "
                       "desk: a one-bot sandbox is always last, so they would just stop it at its first losing weeks)"
                       + (f". Live, '{f['cause']}' would have fired first on {_utc(f['ts'])} if this bot was the worst on its "
                          f"desk or its desk the worst in the fund ({f['detail']}); {cr['would_fire']} such weekly passes in "
                          "all" if f else "; neither would ever have fired"))
        else:
            out.append("ranking rules ON in this replay (--keep-cull): a bot under water at a weekly pass can be retired for good")
    return out


def truncated(rr):
    """The retirement record when it cut a material part of the replay off, else None."""
    rt = rr.get("retired")
    return rt if rt and (rt.get("share_after") or 0.0) >= STOP_MIN_SHARE else None


def fine_verdict(ev):
    """One line on what a fine replay shows, judged on the unit `fine_events` chose (close days, or close times for
    markets that close many times a day)."""
    by_time = ev.get("unit") == "time"
    d = ev["times"] if by_time else ev["days"]
    n = d.get("n", 0)
    u = ("close time" if by_time else "close day") + ("" if n == 1 else "s")
    if not n:
        return "no closed bet: nothing shown"
    if d["net"] <= 0:
        return f"LOSES on the recorded books: {d['net']} over {n} {u} (mean {d['mean']} each)"
    if n < HIST_MIN_BETS:
        return f"positive on only {n} independent {u}: not evidence yet ({HIST_MIN_BETS}+ wanted)"
    if d["t"] is None or d["t"] < HIST_MIN_T:
        return (f"positive but not told apart from luck: t {d['t']} on {n} {u} ({HIST_MIN_T:g}+ wanted); "
                f"{d['lost']} losing, worst {d['worst']} against a mean of {d['mean']}")
    if (d.get("best_share") or 0) > 0.5:
        return f"positive, t {d['t']} on {n} {u}, but one of them is {d['best_share']:.0%} of the profit: not evidence"
    return (f"recorded-books evidence: t {d['t']} on {n} {u}, at real quotes and a share of the size displayed, filled at "
            f"the instant of the quote. It supports a capped Rookie seat, which is the test of what the venue fills; "
            f"it is not proof of an edge")


def perp_clock_lines(h):
    """Fine mode: on which side of the quotes the perp index of the replayed ticks sits (engine/fetch.py fetched the
    perps last until 2026-12-29: the index was newer than the quote a bot was filled at)."""
    n, lag, med = h.get("perp_frames") or 0, h.get("perp_lag") or 0, h.get("perp_lead_med")
    if not n and not lag:
        return []
    if lag:
        age = "unknown" if med is None else f"{-med:.0f} s"
        return [f"perp clock: --perp-lag {lag}: each tick was served the perps of the recorded tick {lag} before it (median age "
                f"of the index against the tick's start {age}; {h.get('perp_no_lagged', 0)} ticks had none that far back). "
                "LOWER BOUND for a bot that prices an event quote from a perp: a live bot sees an index a few seconds old, "
                "this one a tick old"]
    a = h.get("perp_ahead") or 0
    if a:
        return [f"perp clock: in {a} of {n} replayed ticks with perps the perp index is NEWER than the tick's quotes (median "
                f"{med:+.0f} s against the tick's start; the quotes were fetched before it). Those ticks were recorded before "
                "the engine fetched the perps first (2026-12-29). A bot that prices an event quote from a perp saw the index "
                "AFTER the quote it was filled at: for such a bot this run is an UPPER BOUND, `--perp-lag 1` is the lower "
                "bound, and only a result both runs agree on counts. A bot that never reads the perps is not affected"]
    return [f"perp clock: the perps of all {n} replayed ticks with perps were fetched before the tick's quotes"
            + (f" (median {med:+.0f} s against the tick's start)" if med is not None else "") + ": no index newer than a quote"]


def upper_bound_note(rr):
    """The suffix of a fine verdict that rests on an index newer than the quote: a file that reads the perps, no lag,
    most replayed ticks recorded perps-last, and a positive result."""
    h, ev = rr.get("fine") or {}, rr.get("by_event") or {}
    d = (ev.get("times") if ev.get("unit") == "time" else ev.get("days")) or {}
    n, a = h.get("perp_frames") or 0, h.get("perp_ahead") or 0
    if not rr.get("reads_perps") or h.get("perp_lag") or not n or a <= 0.5 * n or (d.get("net") or 0) <= 0:
        return ""
    return (f"  [UPPER BOUND: this file reads the perps and the perp index is newer than the quotes in {a / n:.0%} of the "
            "replayed ticks; re-run with --perp-lag 1 and count the result only if that run is positive too]")


def prints_lines(h):
    """Fine mode with --prints: what the resting orders were filled from, and how far that is from real prints."""
    p = h.get("prints")
    if not p:
        return []
    rule = ("the whole step as one print at the last trade's price, behind the displayed queue at that price"
            if p["mode"] == "volume" else
            "trade-through only: an order is hit only when the last trade went through its price")
    return [f"prints: --prints {p['mode']}: resting orders were filled from the VOLUME STEPS between frames, not from "
            f"recorded prints ({rule}). {p['n']} steps became prints ({p['contracts']:g} contracts; {p['long']} between "
            f"frames more than {PRINT_MAX_GAP_S:.0f} s apart, trade-through only; {p.get('pre_book', 0)} of markets "
            f"outside their last hours on the two-minute book before the step, which the engine records since "
            f"2026-12-29 19Z), {p['ambiguous']} dropped with no side"
            + (f", {p['no_last']} with no last price" if p.get("no_last") else "")
            + f"; maker fills {p.get('maker_fills', 0)} ({p.get('maker_contracts', 0):g} contracts, the fund's share is "
            f"execution.maker_print_fraction of a step). For an order that JOINS the best price `volume` is the upper "
            f"bound on contracts and `strict` the lower; an order that improves it is filled alike by both ({PRINT_CAL}). "
            "A step also holds the trades of the seconds before the order could have rested, and in frames older than "
            "2026-12-29 19Z a market more than 3 h from its close is seen every 30 minutes, where only a trade-through "
            "is counted. Count a maker result only when both runs agree"]


def prints_note(rr):
    """The suffix of a fine verdict that rests on fills made from volume steps."""
    h, ev = rr.get("fine") or {}, rr.get("by_event") or {}
    p = h.get("prints") or {}
    if not p.get("maker_fills"):
        return ""
    d = (ev.get("times") if ev.get("unit") == "time" else ev.get("days")) or {}
    if p["mode"] == "volume" and (d.get("net") or 0) > 0:
        return (f"  [UPPER BOUND ON FILLS: {p['maker_fills']} maker fills were made from volume steps (--prints volume); "
                "re-run with --prints strict and count the result only if that run is positive too]")
    return f"  [{p['maker_fills']} maker fills made from volume steps (--prints {p['mode']}), not from recorded prints]"


def _late_unit(rr):
    ev, la = rr.get("by_event") or {}, rr.get("late") or {}
    k = "times" if ev.get("unit") == "time" else "days"
    return (ev.get(k) or {}), (la.get(k) or {}), ("close time" if k == "times" else "close day")


def late_line(rr):
    """Fine mode: what the same taker orders cost as market orders at each market's next recorded row."""
    la = rr.get("late") or {}
    if not la.get("fills"):
        return []
    if not la.get("seen"):
        return [f"one tick later: none of the {la['fills']} taker fills has a recorded row of its market within "
                f"{LATE_MAX_S:.0f} s after it (markets far from their close that did not trade again): the result has "
                "no lower bound for the age of the quote"]
    _, d2, u = _late_unit(rr)
    slip = (f"{la['slip_c']:+.2f}c a contract over {la['contracts']:g} contracts ({-la['slip_usd']:+.2f} dollars)"
            if la.get("slip_c") is not None else "no fill could be re-priced")
    return [f"one tick later (the same {la['fills']} taker orders as market orders at each market's next recorded row, "
            f"median {la['wait_med']} s after the quote they took): {la['same']} at the same price, {la['better']} "
            f"cheaper, {la['worse']} dearer, {la['gone']} with no quote left on that side and taken out of the result"
            + (f", {la['gone_kept']} with no quote left but kept as filled (a sell, or a token also sold)" if la.get("gone_kept") else "")
            + (f", {la['unseen']} with no row in time and kept as filled" if la.get("unseen") else "")
            + f"; {slip}. " + _cl(f"Bets by {u} one tick later", d2)
            + ". Live, a quote is 10 to 100 s old when the bot decides (a tick scans the ladders for about 90 s and "
            "the bots run at its end), so a real fill lies between the table above and this line. Fees as booked, "
            "the size shown a tick later not checked"]


def late_note(rr):
    """The suffix of a fine verdict: what is left of a positive result one tick later."""
    la = rr.get("late") or {}
    d, d2, u = _late_unit(rr)
    if not la.get("seen") or (d.get("net") or 0) <= 0 or not d2.get("n"):
        return ""
    if d2["net"] <= 0:
        return (f"  [QUOTE-AGE BOUND: the same orders sent one tick later make {d2['net']} over {d2['n']} {u}"
                f"{'' if d2['n'] == 1 else 's'}: the result rests on quotes that did not last two minutes; count nothing]")
    return f"  [one tick later: net {d2['net']}, t {d2['t']} on {d2['n']} {u}{'' if d2['n'] == 1 else 's'}]"


def fine_lines(rr):
    """The report of a fine-mode run: what was replayed, on which clock, what is real and what is missing, and P&L
    per independent bet."""
    h, ev, sz = rr.get("fine") or {}, rr.get("by_event") or {}, rr.get("sizes") or {}
    out = []
    if h:
        out.append(f"recorded books {_utc(h['first'])} to {_utc(h['last'])}: {h['full_frames']} full 30-minute frames and "
                   f"{h['fine_frames']} near-close frames (about two minutes apart), {h['markets']} markets on {h['events']} "
                   f"events (series {h['series'] if h['series'] == 'all' else ','.join(h['series'])})"
                   + (f"; {h['skipped_no_market']} near-close frames held no such market and were skipped"
                      if h.get("skipped_no_market") else "")
                   + (f"; older near-close days exist ({h.get('recorded_days')} recorded in all): pass --days for more"
                      if h.get("window_cut") else ""))
        out.append(f"clock: {h['cadence']} ({h['cadence_from']}): the bot acted on {h['bot_ticks']} of {h['frames']} replayed "
                   f"ticks, as the live engine runs it (slow ticks on the full frames, fast ticks between)"
                   + (f"; the engine's clock was set to the recorded tick kind on {h['clock_forced']} ticks"
                      if h.get("clock_forced") else ""))
        out.append("REAL: the top of book and its displayed size at each live tick, the results at their settle time, fees, "
                   "the taker's share of the displayed size (execution.fill_fraction) per tick. NOT THERE: prints ("
                   + ("resting orders are filled from volume steps: see the prints line"
                      if h.get("prints") else
                      "a resting order never fills: taker bots only, unless you pass --prints volume and --prints strict")
                   + "), markets more than a few hours from their close between the "
                   "30-minute frames, ext feeds, latency (the fill is at the quote's own instant; the `one tick later` "
                   "line re-prices the taker fills at the next recorded row)")
        out.extend(prints_lines(h))
        out.extend(perp_clock_lines(h))
    if ev:
        out.append(_cl("bets by event (nested rungs of one close are one bet)", ev["events"]))
        out.append(_cl("bets by close time (events closing at the same instant are one bet)", ev["times"]))
        out.append(_cl("bets by close day", ev["days"]))
        for sname, c in ev["series"].items():
            out.append(_cl(f"  {sname}", c))
        if sz.get("fills"):
            out.append(f"taker fills {sz['fills']}: {sz['got']:g} contracts got of {sz['shown']:g} displayed at the fill "
                       f"({sz['share']:.0%})" + (f", median displayed {sz['median_shown']:g}" if sz.get("median_shown") is not None else "")
                       + f", {sz['under_5']} fills under 5 contracts" + (f", {sz['no_row']} without a frame row" if sz.get("no_row") else "")
                       if sz.get("share") is not None else f"taker fills {sz['fills']}: no frame row found for them")
        out.extend(late_line(rr))
        if ev.get("open_events"):
            out.append(f"{ev['open_events']} events still open at the end (not counted above)")
        rt = truncated(rr)
        out.append(f"verdict (unit: close {ev.get('unit', 'day')}): " + fine_verdict(ev) + upper_bound_note(rr) + prints_note(rr)
                   + late_note(rr) + (
            f"  [TRUNCATED: retired by '{rt['cause']}' on {_utc(rt['ts'])} with {rt['share_after']:.0%} of the replay left; "
            "this is a verdict on the time before it, not on the window]" if rt else ""))
    if rr.get("reads_ext") and not (ev.get("trades") if ev else 0):
        out.append("this strategy's source reads ctx.ext: ext feeds are not in the recorded frames, so 0 fills here may "
                   "mean only that (judge such a bot on its live seat)")
    ir = rr.get("idle_rule") or {}
    if ir:
        out.append(f"longest stretch without a fill {ir['longest_fill_less_days']} days (idle rule off in this replay)")
    out.extend(stop_lines(rr))
    return out


def report_lines(mode, rr):
    """The human-readable lines about a mode's seeding and assumptions (also useful to tests)."""
    sd = rr.get("seeding") or {}
    out = []
    if mode == "history":
        return history_lines(rr)
    if mode == "fine":
        return fine_lines(rr)
    if not sd:
        return out
    ir = rr.get("idle_rule") or {}
    if mode == "snaps":
        n_in, n_all = sd["weekend_closure_steps"]
        out.append(f"seed: candles {sum(sd['seeded_candles'].values())} (dropped {sd['candles_dropped_after_first_step']} after the first "
                   f"snapshot), 30-min bars {sum(sd['seeded_bars'].values())}, rules.json {sd['rules_seeded']} entries")
        out.append(f"snapshots inside the weekend closure ({sd['weekend_closure']}): {n_in} of {n_all}")
        q_lv, q_all = sd["perp_quotes_with_lv"]
        out.append(f"perp quotes with a depth ladder (lv): {q_lv} of {q_all}" + ("  (a bot that reads q.lv sees none)" if q_all and not q_lv else ""))
    else:
        out.append(f"seed: {sum(sd['seeded_bars'].values())} hourly bars + {sum(sd['seeded_candles'].values())} candles before the first step "
                   f"(warm-up {sd['warmup_days']:g} d); bars are 3600 s apart, not the live 1800 s, so min_bars counts hours here")
        for t, x in sorted(sd["spread"].items()):
            out.append(f"spread {t}: {x['assumed_full_bps']} bps full, {x['source']}; {x['n_closed_bars_set_aside']} closed-book bars set aside"
                       + (f" (their median {x['closed_book_median_bps']} bps)" if x['closed_book_median_bps'] is not None else "")
                       + (f", {x['n_stale_open_bars']} stale open bars skipped" if x['n_stale_open_bars'] else ""))
        out.append(sd["basis_note"])
        if sd.get("strategy_reads_basis_or_ref"):
            out.append("this strategy mentions basis / ref / funding in its source: " + ("its basis signal is NOT testable in candles mode"
                       if not sd["basis_testable"] else "ref was real on every step"))
        for t, x in sorted(sd["ref"].items()):
            out.append(f"ref {t}: real ledger index on {x['real_ref_steps']} steps, ref = close on {x['close_ref_steps']}")
    if ir:
        out.append(f"idle rule: {'off in this replay' if ir['off_in_replay'] else 'ON'}; longest stretch without a fill "
                   f"{ir['longest_fill_less_days']} days" + ("  (>= 5: the live Referee would retire this bot as idle)"
                   if ir["longest_fill_less_days"] >= 5 and ir["off_in_replay"] else ""))
    out.extend(stop_lines(rr))
    return out


def merge_result(prev, res):
    """A single-mode run must not erase the other modes' last results in research/backtests/<stem>.json: when the file
    on disk is for the same strategy file and the same params, its other modes are kept (each stamped with the time
    it ran) when the strategy source (`src`, a hash) is unchanged; otherwise the new result replaces it."""
    for r in res["modes"].values():
        for rr in (r if isinstance(r, list) else [r]):
            if isinstance(rr, dict):
                rr.setdefault("ran", res["ran"])
    if (not isinstance(prev, dict) or prev.get("file") != res["file"] or prev.get("src", res.get("src")) != res.get("src")
            or (prev.get("params") or {}) != (res.get("params") or {})):
        return res                                        # (a file from before `src` existed is taken as unchanged)
    for mode, r in (prev.get("modes") or {}).items():
        if mode not in res["modes"]:
            for rr in (r if isinstance(r, list) else [r]):
                if isinstance(rr, dict):
                    rr.setdefault("ran", prev.get("ran"))
            res["modes"][mode] = r
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("path")
    ap.add_argument("--mode", choices=["all", "sim", "snaps", "candles", "history", "fine"], default="all",
                    help="all = sim, snaps and candles; history (Kalshi's own months of hourly ladder quotes) and fine (the "
                         "ledger's two-minute near-close books on the live clocks) are run by name")
    ap.add_argument("--clock", choices=["fast", "slow"], default=None,
                    help="fine mode: the clock to run the bot on (default: the file's CADENCE), to compare the two clocks "
                         "on one file without writing a mutant")
    ap.add_argument("--hist-depth", type=float, default=HIST_DEPTH,
                    help="history mode: contracts ASSUMED displayed on each quoted side of a candle quote (default %(default)s)")
    ap.add_argument("--series", default=None,
                    help="history and fine modes: comma-separated series prefixes to replay (e.g. KXNATGASD,KXGOLD); default all")
    ap.add_argument("--perp-lag", type=int, default=0,
                    help="fine mode: serve each tick the perps of the recorded tick N before it (default 0). Ticks recorded "
                         "before 2026-12-29 hold a perp index NEWER than their quotes; 1 gives the honest lower bound for a "
                         "bot that prices from a perp")
    ap.add_argument("--prints", choices=list(PRINT_MODES), default="off",
                    help="fine mode: fill RESTING orders from the volume steps between frames (the frames hold no prints). "
                         "volume = the step as one print at the last trade's price (upper bound on contracts); strict = "
                         "only when the last trade went through the order's price (lower bound). Run a post-only file "
                         "with both; off (default) never fills a resting order")
    ap.add_argument("--no-perps", action="store_true",
                    help="history mode: leave the perps out of the frames (the mode as it was before 2026-12-26)")
    ap.add_argument("--days", type=float, default=None)
    ap.add_argument("--seeds", type=int, default=2)
    ap.add_argument("--data", default=str(ROOT / "data"))
    ap.add_argument("--params", default=None,
                    help="JSON params; they win over the seated bot's live params (see --no-overrides)")
    ap.add_argument("--no-overrides", action="store_true",
                    help="run the file's own PARAMS defaults even if the file is a seated bot (default: a seated "
                         "bot replays with its roster params + pods/<POD>/overrides.json, as live)")
    ap.add_argument("--split", type=float, default=0.5)
    ap.add_argument("--warmup-days", type=float, default=DEFAULT_WARMUP_DAYS,
                    help="candles mode: days at the start of the candle cache held back as history (seeds perp_bars.json); 0 = none")
    ap.add_argument("--keep-cull", action="store_true",
                    help="leave the two ranking rules (weekly cull, death of the bottom desk) on in the replay (default: off; "
                         "a one-bot sandbox would stop at its first losing weeks. The report says when they would have fired)")
    ap.add_argument("--keep-idle-rule", action="store_true",
                    help="leave the Referee's idle retirement (QUANT_IDLE_DAYS) on in the replay (default: off, see the docstring)")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    if a.prints != "off" and a.mode != "fine":
        ap.error("--prints needs --mode fine (the other modes hold no volume steps)")
    cfg = json.load(open(ROOT / "config" / "fund.json"))
    modname, cls = _load(a.path)
    params = json.loads(a.params) if a.params else None
    if a.no_overrides:
        seat_note = "defaults (--no-overrides)"
    else:
        live, seat_note = seated_params(modname, cls)
        if live:
            params = {**live, **(params or {})}
            if a.params:
                seat_note += "; --params applied on top"
    import hashlib
    res = {"file": a.path, "name": cls.NAME, "pod": cls.POD, "params": params or {}, "params_source": seat_note,
           "ran": time.time(), "modes": {},
           "src": hashlib.sha256(pathlib.Path(a.path).read_bytes()).hexdigest()[:16]}
    cull_off = not a.keep_cull
    if a.mode in ("all", "sim"):
        res["modes"]["sim"] = [_run(modname, cls.POD, sim_snaps(a.days or 10, 31 + i), params, a.split, cull_off=cull_off) for i in range(a.seeds)]
    reads_basis = _reads_basis(a.path)
    idle_off = not a.keep_idle_rule
    cull_off = not a.keep_cull
    if a.mode in ("all", "snaps"):
        sn = ledger_snaps(a.data, a.days or 14) if pathlib.Path(a.data, "snaps").exists() else []
        if sn:
            seed, info = snaps_seed(a.data, sn, cfg)
            res["modes"]["snaps"] = _run(modname, cls.POD, sn, params, a.split, seed=seed, idle_rule_off=idle_off, cull_off=cull_off)
            res["modes"]["snaps"]["seeding"] = info
        else:
            res["modes"]["snaps"] = {"skipped": "no ledger snapshots (bash scripts/sync_data.sh)"}
    if a.mode in ("all", "candles"):
        cn, info, seed = candle_replay(a.data, a.days or 30, cfg, a.warmup_days)
        if cn:
            res["modes"]["candles"] = _run(modname, cls.POD, cn, params, a.split, seed=seed, idle_rule_off=idle_off, cull_off=cull_off)
            res["modes"]["candles"]["seeding"] = dict(info, strategy_reads_basis_or_ref=reads_basis)
        else:
            res["modes"]["candles"] = {"skipped": "no perp candles cached yet"}
    if a.mode == "history":
        series = [x.strip() for x in (a.series or "").split(",") if x.strip()] or None
        hs, hinfo = history_replay(a.data, a.days, a.hist_depth, series, cfg=cfg, perps=not a.no_perps)
        if hs is None:
            res["modes"]["history"] = {"skipped": "no Kalshi history yet (data/meta/panel/history; bash scripts/sync_data.sh)"}
        else:
            r = _run(modname, cls.POD, hs, params, a.split, seed=hinfo.pop("seed", None), idle_rule_off=idle_off, keep_fills=True, cull_off=cull_off)
            r["by_event"] = history_events(a.data, r.pop("_fills"), r.pop("_open"))
            r["history"] = hinfo
            r["reads_perps"] = bool(re.search(r"perp|\.ref\b|ctx\.ext", pathlib.Path(a.path).read_text()))
            res["modes"]["history"] = r
    elif a.mode == "fine":
        series = [x.strip() for x in (a.series or "").split(",") if x.strip()] or None
        res["modes"]["fine"] = run_fine(modname, cls.POD, cls.CADENCE, a.data, cfg, days=a.days or FINE_DAYS, series=series,
                                        clock=a.clock, params=params, split=a.split, idle_rule_off=idle_off, cull_off=cull_off,
                                        perp_lag=max(0, a.perp_lag), prints=a.prints)
        if "skipped" not in res["modes"]["fine"]:
            res["modes"]["fine"]["reads_ext"] = bool(re.search(r"ctx\.ext|\.ext\(", pathlib.Path(a.path).read_text()))
            res["modes"]["fine"]["reads_perps"] = reads_perps(a.path)
    elif a.mode == "all":
        from engine import panel as _panel
        if _panel.history_days(a.data):
            res["history_hint"] = (f"python3 scripts/backtest.py {a.path} --mode history   # Kalshi's own months of hourly "
                                   "ladder quotes (ladder bots; a minute or two)")
        from engine import fine as _fine
        if _fine.coverage(a.data).get("days"):
            res["fine_hint"] = (f"python3 scripts/backtest.py {a.path} --mode fine --series <PREFIX>   # the ledger's "
                                "two-minute books of every market in its last hours, on the bot's own clock")
    out_dir = ROOT / "research" / "backtests"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"{pathlib.Path(a.path).stem}.json"
    ran_now = list(res["modes"])
    res = merge_result(_read(out_path, None), res)
    out_path.write_text(json.dumps(res, indent=1, default=str) + "\n")
    if a.json:
        print(json.dumps(res, indent=1, default=str))
        return
    print(f"{cls.NAME} ({cls.POD})  params={params or {}}")
    print(f"  params source: {seat_note}")
    for mode in ran_now:
        r = res["modes"][mode]
        for i, rr in enumerate(r if isinstance(r, list) else [r]):
            if "skipped" in rr:
                print(f"  {mode}: skipped ({rr['skipped']})")
                continue
            label = f"{mode}{'#' + str(i) if isinstance(r, list) else ''}"
            al = rr.get("all") or {}
            print(f"  {label}: {rr['steps']} steps, pnl {al.get('pnl')} ({al.get('ret')}), dd {al.get('max_dd')}, sharpe "
                  f"{al.get('sharpe')}, fills {al.get('fills')} (perp {al.get('perp_fills')}), fees {al.get('fees')}, "
                  f"edge@fill {al.get('edge_at_fill')}, errors {len(rr['errors'])}")
            if rr.get("out"):
                o = rr["out"]
                print(f"      out-of-sample half: pnl {o['pnl']}, sharpe {o['sharpe']}, fills {o['fills']}")
            for ln in report_lines(mode, rr):
                print("      " + ln)
            if rr["errors"]:
                print("      errors:", " | ".join(rr["errors"][:2]))
    if res.get("history_hint"):
        print("  also: " + res["history_hint"])
    if res.get("fine_hint"):
        print("  also: " + res["fine_hint"])
    print("  (sim P&L is plumbing only; judge on snaps/candles/history out-of-sample)")


if __name__ == "__main__":
    main()
