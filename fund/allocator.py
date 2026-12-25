"""Weekly ranking, capital allocation, kings and death by ranking (§5.1, §6.1, §6.2). Code only.

Runs once per ISO week, on the first tick after the Sunday 23:59 UTC close.
  score = (net P&L / capital) / max(max drawdown, 1%) x min(1, age_days / 21)
  rank 1 +40% (reserve first, then from the bottom pods), 2 +15%, both only with a positive week, 3rd and below nothing
  (R.RANK_CHANGES), bottom -35% (R.BOTTOM_CHANGE) only if strictly last and its P&L is negative this week AND since inception.
  Probation pods get no increases. Pod capital clamped to $25k-$250k, reserve never below $50k.
  Death by ranking: bottom two weeks running, negative since inception, at least 14 days old.
The CIO may adjust any pod by up to +-10% with a written reason (ops/cio/<week>.json); code clamps it.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from . import risk as R
from .perf import period_stats, score

DAY = 86400.0


def week_id(ts):
    y, w, _ = datetime.fromtimestamp(ts, timezone.utc).isocalendar()
    return f"{y}-W{w:02d}"


def week_bounds(ts):
    """[start, end) of the ISO week (Monday 00:00 UTC) containing ts."""
    d = datetime.fromtimestamp(ts, timezone.utc)
    start = datetime(d.year, d.month, d.day, tzinfo=timezone.utc) - timedelta(days=d.weekday())
    return start.timestamp(), (start + timedelta(days=7)).timestamp()


def rank_pods(st, rows_by_pod, equity_by_pod, t0, t1, now):
    """[(pid, info)] best first. info: score, pnl, ret, dd, life_pnl, age, capital."""
    out = []
    for pid, p in st["pods"].items():
        if p.get("status") != "active":
            continue
        rows = rows_by_pod.get(pid, [])
        cap0 = p.get("week_capital") or max(1.0, equity_by_pod[pid])
        ps = period_stats(rows, t0, t1, cap0)
        age = (now - p["born"]) / DAY
        life = equity_by_pod[pid] - p["flows"]
        out.append((pid, {"score": score(ps["ret"], ps["dd"], age), "pnl": ps["pnl"], "ret": ps["ret"], "dd": ps["dd"],
                          "life_pnl": life, "age": age, "capital": equity_by_pod[pid]}))
    out.sort(key=lambda x: (-x[1]["score"], -x[1]["pnl"], x[0]))
    return out


def _clamp_target(cap, delta):
    tgt = min(R.POD_CAPITAL_MAX, max(R.POD_CAPITAL_MIN, cap + delta))
    return tgt - cap


def plan_moves(st, ranking):
    """{pid: delta dollars} for this week's capital changes (before CIO adjustments)."""
    n = len(ranking)
    moves = {}
    if n == 0:
        return moves
    reserve_free = max(0.0, st["reserve"] - R.RESERVE_FLOOR)
    on_prob = {pid for pid, p in st["pods"].items() if p.get("state") == "red"}
    bottom_pid, bi = ranking[-1]
    strictly_last = n >= 2 and bi["score"] < ranking[-2][1]["score"] - 1e-12      # a tie never costs capital
    if strictly_last and bi["pnl"] < 0 and bi["life_pnl"] < 0:
        d = _clamp_target(bi["capital"], R.BOTTOM_CHANGE * bi["capital"])
        if d < 0:
            moves[bottom_pid] = d
            reserve_free += -d
    for rank, (pid, info) in enumerate(ranking, start=1):
        pct = R.RANK_CHANGES.get(rank)
        if not pct or pid in on_prob or pid in moves or info["pnl"] <= 0:
            continue                       # capital moves to winners: no increase without a positive week
        want = _clamp_target(info["capital"], pct * info["capital"])
        if want <= 0:
            continue
        got = min(want, reserve_free)
        reserve_free -= got
        if rank == 1 and got < want:
            # the king's shortfall comes from the bottom pods, worst first, down to the capital floor
            short = want - got
            for bpid, binfo in reversed(ranking[1:]):
                if short <= 0 or bpid == pid:
                    break
                have = binfo["capital"] + moves.get(bpid, 0.0)
                give = min(short, max(0.0, have - R.POD_CAPITAL_MIN))
                if give > 0:
                    moves[bpid] = moves.get(bpid, 0.0) - give
                    short -= give
                    got += give
        if got > 0:
            moves[pid] = got
    return moves


def cio_adjust(st, adjust, equity_by_pod):
    """{pid: delta} from the CIO file, each clamped to +-10% of capital and the capital bounds."""
    out = {}
    for pid, pct in (adjust or {}).items():
        p = st["pods"].get(pid)
        if p is None or p.get("status") != "active":
            continue
        try:
            pct = float(pct)
        except (TypeError, ValueError):
            continue
        pct = max(-R.CIO_ADJUST_MAX, min(R.CIO_ADJUST_MAX, pct))
        if pct > 0 and p.get("state") == "red":
            continue
        d = _clamp_target(equity_by_pod[pid], pct * equity_by_pod[pid])
        if d:
            out[pid] = d
    return out


def death_by_ranking(st, ranking):
    """Update bottom streaks; return [(pid, cause)] to terminate."""
    if not ranking:
        return []
    bottom = ranking[-1][0] if len(ranking) >= 2 and ranking[-1][1]["score"] < ranking[-2][1]["score"] - 1e-12 else None
    dead = []
    for pid, info in ranking:
        p = st["pods"][pid]
        p["bottom_streak"] = p.get("bottom_streak", 0) + 1 if pid == bottom else 0
        if (p["bottom_streak"] >= R.BOTTOM_WEEKS_TO_DIE and info["life_pnl"] < 0 and info["age"] >= R.MIN_AGE_DAYS_TO_DIE):
            dead.append((pid, f"bottom of the ranking {p['bottom_streak']} weeks running with P&L {info['life_pnl']:+,.0f} since inception"))
    return dead


def crown(ranking, bot_rank, week):
    """King of the Week (top pod if its weekly P&L is positive) and the King's Traders."""
    king = None
    if ranking and ranking[0][1]["pnl"] > 0:
        pid, info = ranking[0]
        champ = next((b for b in bot_rank if b["pod"] == pid), None)
        king = {"week": week, "pod": pid, "pnl": round(info["pnl"], 2), "score": round(info["score"], 3),
                "champion": champ["bot"] if champ else None, "template": champ.get("module") if champ else None}
    traders = [b for b in bot_rank if b["fills"] >= R.KINGS_TRADERS_MIN_FILLS and b["pnl"] > 0][:3]
    return king, traders
