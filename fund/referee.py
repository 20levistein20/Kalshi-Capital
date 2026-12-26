"""The Referee (code). Selection is mechanical and identical for every bot; no agent can rescue a bot
from a code decision. Pod-level decisions (Amber/Red/Black, death by ranking) live in ladder.py and
allocator.py; this module decides bot exits.

  every tick   faulted: 6 consecutive strategy errors
               bot ladder: -15% from the bot's HWM (the -10% halving is in ladder.bot_step)
  daily        idle: quant at least 5 days old with zero fills in 5 days AND no open position AND no resting orders
               (a perp position counts as an open position and a resting perp quote as a resting order);
               forecaster briefed 6+ times since its last fill AND no open position (a bot that is holding or
               quoting is never idle)
               forecaster skill: 30+ resolved forecasts and Brier worse than the market's
  weekly       per pod, the worst bot if >= 7 days old, >= 10 fills, negative P&L and Sharpe
  any time     PM's voluntary retirement request (ops/retire/<ID>.json)
"""
from __future__ import annotations

from . import risk as R
from .perf import brier

DAY = 86400.0


def holds_position(a):
    """An open position of any kind: an event-contract position or an open perp (acct["perp"], closed ones are deleted)."""
    return bool(a.get("pos")) or any(abs(p.get("q") or 0.0) > 1e-9 for p in (a.get("perp") or {}).values())


def has_resting(a):
    """A resting order of any kind: event-contract orders or perp maker quotes (acct["perp_orders"])."""
    return bool(a.get("orders")) or bool(a.get("perp_orders"))


def tick_exits(acct, ladder_action):
    if ladder_action == "retire":
        return ("ladder", f"loss of {R.BOT_RETIRE:.0%} from the bot's high-water mark")
    if acct.get("errs", 0) >= R.MAX_CONSECUTIVE_ERRORS:
        return ("faulted", f"{acct['errs']} consecutive strategy errors: {acct.get('last_error')}")
    return None


def daily_exits(accounts, now):
    """[(bot, reason, detail)]."""
    out = []
    for bid, a in accounts.items():
        age = (now - a["born"]) / DAY
        if a.get("species") == "forecaster":
            briefs = a.get("fc_n", 0) - a.get("fc_at_fill", 0)
            if briefs >= R.FORECASTER_IDLE_BRIEFS and not holds_position(a):
                out.append((bid, "idle", f"briefed {briefs} times since its last fill without trading"))
                continue
            res = a.get("fc_res") or []
            if len(res) >= R.BRIER_MIN_RESOLVED:
                b_bot = brier([(r[0], r[2]) for r in res])
                b_mkt = brier([(r[1], r[2]) for r in res])
                if b_bot is not None and b_mkt is not None and b_bot > b_mkt:
                    out.append((bid, "outforecast", f"Brier {b_bot:.4f} worse than the market's {b_mkt:.4f} over {len(res)} resolved forecasts"))
                    continue
        else:
            last = a.get("last_fill") or a["born"]
            if age >= R.QUANT_IDLE_DAYS and now - last >= R.QUANT_IDLE_DAYS * DAY and not holds_position(a) and not has_resting(a):
                out.append((bid, "idle", f"no fills for {(now - last) / DAY:.1f} days"))
    return out


def weekly_cull(accounts, stats, now):
    """One bot per pod per week: the worst eligible loser."""
    by_pod = {}
    for bid, a in accounts.items():
        s = stats.get(bid) or {}
        age = (now - a["born"]) / DAY
        sh = s.get("sharpe") if s.get("sharpe") is not None else s.get("sharpe_prov")
        if age < R.WEEKLY_CULL_MIN_AGE_DAYS or a.get("n_fills", 0) < R.WEEKLY_CULL_MIN_FILLS:
            continue
        if s.get("pnl", 0.0) < 0 and sh is not None and sh < 0:
            by_pod.setdefault(a["pod"], []).append((s["pnl"], bid, sh))
    out = []
    for pod, xs in sorted(by_pod.items()):
        pnl, bid, sh = min(xs)
        out.append((bid, "weekly-cull", f"worst bot in {pod}: P&L {pnl:+.2f}, Sharpe {sh:.2f}"))
    return out


def graduation(s, acct, now):
    """(passes, [failed lines]) against the paper bar (§6.5)."""
    fails = []
    age = (now - acct["born"]) / DAY
    if age < R.GRAD_MIN_DAYS:
        fails.append(f"{age:.0f} days live (needs {R.GRAD_MIN_DAYS})")
    if acct.get("n_settled", 0) < R.GRAD_MIN_SETTLED:
        fails.append(f"{acct.get('n_settled', 0)} settled trades (needs {R.GRAD_MIN_SETTLED})")
    if s.get("sharpe") is None or s["sharpe"] < R.GRAD_MIN_SHARPE:
        fails.append(f"Sharpe {'n/a' if s.get('sharpe') is None else format(s['sharpe'], '.2f')} (needs {R.GRAD_MIN_SHARPE})")
    if s.get("dsr") is None or s["dsr"] < R.GRAD_MIN_DSR:
        fails.append(f"Deflated Sharpe probability {'n/a' if s.get('dsr') is None else format(s['dsr'], '.0%')} (needs {R.GRAD_MIN_DSR:.0%})")
    if s.get("maxdd", 0.0) > R.GRAD_MAX_DD:
        fails.append(f"max drawdown {s['maxdd']:.1%} (limit {R.GRAD_MAX_DD:.0%})")
    if acct.get("species") == "forecaster":
        res = acct.get("fc_res") or []
        b_bot, b_mkt = brier([(r[0], r[2]) for r in res]), brier([(r[1], r[2]) for r in res])
        if b_bot is None or b_mkt is None or b_bot >= b_mkt:
            fails.append("Brier not yet better than the market's")
    return (not fails), fails
