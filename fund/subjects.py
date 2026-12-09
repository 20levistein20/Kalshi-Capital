"""Subjects and worst-case loss.

A SUBJECT is the one real-world quantity a group of markets bets on: one player, one city-day, one
number, one game. All strikes of one subject are ONE bet (lesson: the strikes of a ladder are one
bet; a props event holds a ladder per player, so grouping by event alone pairs unrelated players).

subject_key(m) derives it from series, event and the parsed entity, falling back to the event:
  * a market with an underlying and a numeric strike (crypto, indices) -> U:<und>@<close>
    (KXBTC brackets and KXBTCD thresholds that settle at the same instant are one number)
  * a sports market whose event carries a game code -> G:<code> for game lines (moneyline, spread,
    total), G:<code>|<player> for a player prop
  * one data release listed under several series (FOMC, CPI, jobs) -> R:<release>-<period>
  * a market with a numeric strike otherwise (weather city-day...) -> E:<event>
  * anything else -> E:<event>

worst_loss(legs) is the exact loss if everything settles against you, over every outcome the legs
can jointly produce:
  * all legs numeric strikes on one subject -> enumerate the real line at every breakpoint
  * all legs in one mutually exclusive event -> each market wins alone, or none does
  * otherwise -> each market independently YES or NO (always a valid lower bound on payout)
A leg is (market dict, side 'Y'|'N', qty, cost) where cost = dollars paid including fees.
"""
from __future__ import annotations

import re

_NUM = re.compile(r"^-?\d+(?:\.\d+)?$")
# One data release is one subject even when Kalshi lists it under several series (P1 developer's
# finding): the FOMC decision, the CPI report, the jobs report.
RELEASES = {"KXFED": "FOMC", "KXFEDDECISION": "FOMC", "KXFEDCOMBO": "FOMC", "KXRATECUT": "FOMC",
            "KXCPI": "CPI", "KXCPICORE": "CPI", "KXCPIYOY": "CPI", "KXCPICOREYOY": "CPI", "KXCPICOMBO": "CPI",
            "KXPAYROLLS": "JOBS", "KXU3": "JOBS", "KXJOBSREPORT": "JOBS"}
_GAME = re.compile(r"^(\d{2}[A-Z]{3}\d{2})(?:\d{4})?([A-Z]{4,8})$")
_TRAIL = re.compile(r"^([A-Z]+?)(-?\d+(?:\.\d+)?)$")


def _ticker_parts(mid):
    body = str(mid or "").split(":", 1)[-1]
    return body.split("-")


def game_code(event_id):
    """'K:KXNFLSPREAD-26NOV30CARTB' -> ('26NOV30', 'CARTB') or None."""
    parts = str(event_id or "").split(":", 1)[-1].split("-")
    if len(parts) >= 2:
        g = _GAME.match(parts[1])
        if g:
            return g.group(1), g.group(2)
    return None


def entity(m):
    """The entity a market is about inside its event: 'TB' in ...-TB8, 'JALLEN17' in ...-JALLEN17-25."""
    parts = _ticker_parts(m.get("id"))
    if len(parts) < 3:
        return None
    last = parts[-1]
    if _NUM.match(last):
        mid = "-".join(parts[2:-1])
        return mid or None
    if len(parts) > 3:
        return "-".join(parts[2:])
    t = _TRAIL.match(last)
    return t.group(1) if t else last


def subject_key(m):
    ev = m.get("event") or m.get("id")
    ev_body = str(ev).split(":", 1)[-1]
    rel = RELEASES.get(ev_body.split("-")[0])
    if rel and "-" in ev_body:
        return f"R:{rel}-{ev_body.split('-')[1]}"
    strike = m.get("strike") or {}
    has_num = strike.get("type") in ("greater", "greater_or_equal", "less", "less_or_equal", "between") and (
        strike.get("floor") is not None or strike.get("cap") is not None)
    if m.get("und") and has_num and m.get("close"):
        return f"U:{m['und']}@{int(m['close'])}"
    g = game_code(ev)
    if g:
        code = g[0] + g[1]
        ent = entity(m)
        if ent and not (len(ent) <= 4 and ent.isalpha() and ent in g[1]):
            return f"G:{code}|{ent}"
        return f"G:{code}"
    return f"E:{str(ev).split(':', 1)[-1]}"


# ------------------------------------------------------------------------------- outcomes
def _yes_at(strike, x):
    t, lo, hi = strike.get("type"), strike.get("floor"), strike.get("cap")
    if t == "greater":
        return x > lo
    if t == "greater_or_equal":
        return x >= lo
    if t == "less":
        return x < hi
    if t == "less_or_equal":
        return x <= hi
    if t == "between":
        return lo <= x <= hi
    raise ValueError(t)


def _numeric(m):
    s = m.get("strike") or {}
    t = s.get("type")
    if t in ("greater", "greater_or_equal"):
        return s.get("floor") is not None
    if t in ("less", "less_or_equal"):
        return s.get("cap") is not None
    if t == "between":
        return s.get("floor") is not None and s.get("cap") is not None
    return False


def _payout(legs, yes_of):
    tot = 0.0
    for m, side, q, _c in legs:
        y = yes_of(m)
        tot += q * (1.0 if (y if side == "Y" else not y) else 0.0)
    return tot


def min_payout(legs):
    if not legs:
        return 0.0
    ms = [l[0] for l in legs]
    same_quantity = len({m.get("series") for m in ms}) == 1 or (len({m.get("und") for m in ms}) == 1 and ms[0].get("und"))
    if same_quantity and game_code(ms[0].get("event")):     # sports: one team's line / one player's stat only
        same_quantity = len({(m.get("series"), entity(m)) for m in ms}) == 1
    if same_quantity and all(_numeric(m) for m in ms):
        # two different markets with the identical strike measure different things (KXRAIN-<date>-WPB vs -AUS:
        # one event, one series, a city per market), so they are not points on one number line
        sig = {}
        for m in ms:
            st = m["strike"]
            k = (st.get("type"), st.get("floor"), st.get("cap"))
            if sig.setdefault(k, m["id"]) != m["id"]:
                same_quantity = False
                break
    if same_quantity and all(_numeric(m) for m in ms):      # one number line only if every leg measures the same thing
        pts = set()
        for m in ms:
            s = m["strike"]
            for v in (s.get("floor"), s.get("cap")):
                if v is not None:
                    pts.add(float(v))
        xs = sorted(pts)
        eps = max(1e-6, 1e-7 * max(abs(x) for x in xs)) if xs else 1e-6
        tests = [xs[0] - 1.0 - abs(xs[0])] + [x + d for x in xs for d in (-eps, 0.0, eps)] + [xs[-1] + 1.0 + abs(xs[-1])]
        return min(_payout(legs, lambda m, x=x: _yes_at(m["strike"], x)) for x in tests)
    evs = {m.get("event") for m in ms}
    if len(evs) == 1 and all(m.get("mx") for m in ms):
        ids = sorted({m["id"] for m in ms})
        scen = [None] + ids
        return min(_payout(legs, lambda m, w=w: m["id"] == w) for w in scen)
    # independent markets: per market, the worse of YES and NO
    by_m = {}
    for m, side, q, _c in legs:
        y, n = by_m.get(m["id"], (0.0, 0.0))
        by_m[m["id"]] = (y + (q if side == "Y" else 0.0), n + (q if side == "N" else 0.0))
    return sum(min(y, n) for y, n in by_m.values())


def worst_loss(legs):
    """Dollars lost if everything settles against you (>= 0 unless the book is a guaranteed win)."""
    cost = sum(l[3] for l in legs)
    return cost - min_payout(legs)
