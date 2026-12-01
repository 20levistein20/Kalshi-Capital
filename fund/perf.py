"""Performance from the ledger. Equity rows are (ts, id, equity, flows, npos); P&L = equity - flows, so
capital moves never show up as gains or losses. Bots are keyed by bot id, pods by 'POD:<id>', the
fund by 'FUND'."""
from __future__ import annotations

from engine.scoring import bot_stats, expected_max_sharpe, max_drawdown, psr

from . import risk as R


def pnl_series(rows, start):
    """[(ts, start + pnl)]: an equity curve with capital flows removed."""
    return [(ts, start + (eq - fl)) for ts, eq, fl in rows]


def window(rows, t0, t1):
    return [r for r in rows if t0 <= r[0] <= t1]


def period_stats(rows, t0, t1, capital):
    """P&L, return and max drawdown inside [t0, t1] for one book. rows: [(ts, equity, flows)]."""
    w = window(rows, t0, t1)
    prior = [r for r in rows if r[0] < t0]
    if prior:
        w = [prior[-1]] + w
    if not w:
        return {"pnl": 0.0, "ret": 0.0, "dd": 0.0}
    p0 = w[0][1] - w[0][2]
    curve = [(ts, capital + (eq - fl) - p0) for ts, eq, fl in w]
    pnl = curve[-1][1] - capital
    return {"pnl": pnl, "ret": pnl / capital if capital > 0 else 0.0, "dd": max_drawdown(curve)}


def score(ret, dd, age_days):
    """(net P&L / capital) / max(max drawdown, 1%) x min(1, age / 21)."""
    return ret / max(dd, R.MIN_DD_FLOOR) * min(1.0, max(0.0, age_days) / R.MATURITY_DAYS)


def lifetime(rows, start, cfg):
    return bot_stats(pnl_series(rows, start), cfg, start)      # keeps "_mo" for deflated(); callers drop it


def deflated(stats_by_id, n_trials):
    """DSR for each id: PSR against the expected best Sharpe among n_trials skill-less strategies
    (N = every bot ever seated, graveyard included)."""
    srs = [s.get("sr_bar") for s in stats_by_id.values()]
    bench = expected_max_sharpe(srs, max(2, n_trials))
    for s in stats_by_id.values():
        s["dsr"] = psr(s.get("sr_bar"), s.get("_mo"), bench) if s.get("_mo") else None
        s.pop("_mo", None)
    return stats_by_id


def brier(pairs):
    pairs = [p for p in pairs if p[0] is not None and p[1] is not None]
    if not pairs:
        return None
    return sum((p - o) ** 2 for p, o in pairs) / len(pairs)
