#!/usr/bin/env python3
"""Backtester for quant researchers: run one strategy through the REAL engine (runner, broker, maker queue,
perps desk, stress gate, fees) over history, and report what it would have made.

  python3 scripts/backtest.py strategies/p2_spreads/p2_x.py                 # all modes that have data
  python3 scripts/backtest.py <file> --mode sim --days 14 --seeds 3         # synthetic world (plumbing only)
  python3 scripts/backtest.py <file> --mode snaps --days 7                  # the ledger's own 30-min snapshots
  python3 scripts/backtest.py <file> --mode candles --days 30               # perps only: Kalshi hourly candles
  python3 scripts/backtest.py <file> --params '{"z_in": 2.0}' --json        # a parameter variant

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
Idle rule: both replay modes switch the Referee's idle retirement (fund/risk.py QUANT_IDLE_DAYS) off inside the
sandbox process only (fund/risk.py is untouched; --keep-idle-rule leaves it on), because a replay starts with no
fills and would retire any bot on day 5 whatever its logic. The report gives the longest fill-less stretch so a
bot that live would have been retired as idle is visible.
Out-of-sample discipline: pass --split 0.5 to fit on the first half and report the second half separately;
a model that only works in-sample is not a model. Report: P&L, return on allocation, fills, fees, max
drawdown, hourly-return Sharpe (annualised), edge at fill, and per-mode verdicts. Sim P&L is never evidence.
"""
import argparse
import bisect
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


def _sandbox(modname, pod, params=None, alloc=10000.0):
    tmp = pathlib.Path(tempfile.mkdtemp(prefix="bt_"))
    (tmp / "root" / "config").mkdir(parents=True)
    (tmp / "root" / "fund").mkdir(parents=True)
    shutil.copy(ROOT / "config" / "fund.json", tmp / "root" / "config" / "fund.json")
    shutil.copy(ROOT / "fund" / "pods.json", tmp / "root" / "fund" / "pods.json")
    bot = {"id": "BT-1", "pod": pod, "name": "backtest", "module": modname, "alloc": alloc, "cadence": "slow"}
    if params:
        bot["params"] = params
    json.dump({"bots": [bot]}, open(tmp / "root" / "fund" / "roster.json", "w"))
    return tmp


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


def _run(modname, pod, snaps, params, split, seed=None, idle_rule_off=True):
    from engine.runner import run_tick
    tmp = _sandbox(modname, pod, params)
    try:
        seed_sandbox(tmp, seed)
        curve, errors = [], []
        with replay_idle_rule(idle_rule_off):
            for snap in snaps:
                s = run_tick(tmp / "root", tmp / "data", now=snap["ts"], snapshot=snap, build_site=False, record=False)
                errors.extend(e["err"] for e in s["errors"] if e.get("bot") == "BT-1")
                a = json.load(open(tmp / "data" / "accounts" / "BT-1.json")) if (tmp / "data" / "accounts" / "BT-1.json").exists() else None
                if a is not None:
                    eq = a["cash"] + sum(p["q"] * p.get("mk", p["avg"]) for p in a.get("pos", {}).values())
                    eq += sum(p["q"] * ((p.get("mk") or p["avg"]) - p["avg"]) for p in (a.get("perp") or {}).values())
                    # net of capital flows (rookie top-up, capital pulled back, retirement): a constant $10,000 base
                    curve.append((snap["ts"], 10000.0 + eq - a.get("flows", a.get("start", 0.0))))
        t_split = None
        if split and snaps:
            t_split = snaps[0]["ts"] + split * (snaps[-1]["ts"] - snaps[0]["ts"])
        out = _summary(tmp, curve, t_split)
        out["errors"] = errors[:5]
        out["steps"] = len(snaps)
        acct = json.load(open(tmp / "data" / "accounts" / "BT-1.json")) if (tmp / "data" / "accounts" / "BT-1.json").exists() else {}
        from engine.store import read_lines
        fl = [f for p in sorted((tmp / "data" / "fills").glob("*.jsonl")) for f in read_lines(p)] if (tmp / "data" / "fills").exists() else []
        trades = [f for f in fl if f.get("bot") == "BT-1" and f.get("side") in ("buy", "sell")]
        out["funding"] = round(acct.get("funding", 0.0), 4)
        if snaps:
            out["idle_rule"] = {"off_in_replay": bool(idle_rule_off),
                                "longest_fill_less_days": _fill_gap_days(trades, snaps[0]["ts"], snaps[-1]["ts"])}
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
    paths = sorted((data / "snaps").glob("*/*.json.gz"))
    out = []
    settled = json.load(open(data / "meta" / "settled.json")) if (data / "meta" / "settled.json").exists() else {}
    for p in paths:
        try:
            s = json.load(gzip.open(p, "rt"))
        except (OSError, json.JSONDecodeError):
            continue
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
    c = src.get("candles", {}) if isinstance(src, dict) else {}
    bars = _read(data / "meta" / "perp_bars.json", {})
    specs = (cfg.get("perps") or {}).get("tickers") or {}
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
            bid, ask = round(cl - half, 6), round(cl + half, 6)
            by_ts.setdefault(ts, {})["P:" + t] = {
                "id": "P:" + t, "ticker": t, "kind": "perp", "title": t, "bid": bid, "ask": ask,
                "bs": ASSUMED_DEPTH, "as": ASSUMED_DEPTH, "lv": {"bids": [[bid, ASSUMED_DEPTH]], "asks": [[ask, ASSUMED_DEPTH]]},
                "last": cl, "ref": ref, "mark": cl, "cs": _cs(t), "minq": 0.01, "open": 1,
                "grp": (specs.get(t) or {}).get("grp", "OTHER"), "und": (specs.get(t) or {}).get("und")}
        if sb:
            seed_bars[t] = sb
        if first_ts is not None:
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


def _reads_basis(path):
    """True when the strategy's source mentions the basis, the ref (index) or funding: its result in candles mode
    is then not testable unless the report says real ref covered every step."""
    try:
        return bool(_BASIS_RE.search(pathlib.Path(path).read_text()))
    except OSError:
        return False


def report_lines(mode, rr):
    """The human-readable lines about a mode's seeding and assumptions (also useful to tests)."""
    sd = rr.get("seeding") or {}
    out = []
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
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("path")
    ap.add_argument("--mode", choices=["all", "sim", "snaps", "candles"], default="all")
    ap.add_argument("--days", type=float, default=None)
    ap.add_argument("--seeds", type=int, default=2)
    ap.add_argument("--data", default=str(ROOT / "data"))
    ap.add_argument("--params", default=None)
    ap.add_argument("--split", type=float, default=0.5)
    ap.add_argument("--warmup-days", type=float, default=DEFAULT_WARMUP_DAYS,
                    help="candles mode: days at the start of the candle cache held back as history (seeds perp_bars.json); 0 = none")
    ap.add_argument("--keep-idle-rule", action="store_true",
                    help="leave the Referee's idle retirement (QUANT_IDLE_DAYS) on in the replay (default: off, see the docstring)")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    cfg = json.load(open(ROOT / "config" / "fund.json"))
    modname, cls = _load(a.path)
    params = json.loads(a.params) if a.params else None
    res = {"file": a.path, "name": cls.NAME, "pod": cls.POD, "params": params or {}, "ran": time.time(), "modes": {}}
    if a.mode in ("all", "sim"):
        res["modes"]["sim"] = [_run(modname, cls.POD, sim_snaps(a.days or 10, 31 + i), params, a.split) for i in range(a.seeds)]
    reads_basis = _reads_basis(a.path)
    idle_off = not a.keep_idle_rule
    if a.mode in ("all", "snaps"):
        sn = ledger_snaps(a.data, a.days or 14) if pathlib.Path(a.data, "snaps").exists() else []
        if sn:
            seed, info = snaps_seed(a.data, sn, cfg)
            res["modes"]["snaps"] = _run(modname, cls.POD, sn, params, a.split, seed=seed, idle_rule_off=idle_off)
            res["modes"]["snaps"]["seeding"] = info
        else:
            res["modes"]["snaps"] = {"skipped": "no ledger snapshots (bash scripts/sync_data.sh)"}
    if a.mode in ("all", "candles"):
        cn, info, seed = candle_replay(a.data, a.days or 30, cfg, a.warmup_days)
        if cn:
            res["modes"]["candles"] = _run(modname, cls.POD, cn, params, a.split, seed=seed, idle_rule_off=idle_off)
            res["modes"]["candles"]["seeding"] = dict(info, strategy_reads_basis_or_ref=reads_basis)
        else:
            res["modes"]["candles"] = {"skipped": "no perp candles cached yet"}
    out_dir = ROOT / "research" / "backtests"
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / f"{pathlib.Path(a.path).stem}.json").write_text(json.dumps(res, indent=1, default=str) + "\n")
    if a.json:
        print(json.dumps(res, indent=1, default=str))
        return
    print(f"{cls.NAME} ({cls.POD})  params={params or {}}")
    for mode, r in res["modes"].items():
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
    print("  (sim P&L is plumbing only; judge on snaps/candles out-of-sample)")


if __name__ == "__main__":
    main()
