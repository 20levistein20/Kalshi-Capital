"""Strategy SDK. Everything a bot may use lives here. See STRATEGY_GUIDE.md.

A strategy is a class with on_tick(ctx). It keeps state only in ctx.memory (a small JSON dict the
engine persists). It sees only ctx: the current snapshot, its own past frames, series metadata,
keyless external feeds and results of markets that have ALREADY settled. It trades only Kalshi
binary tokens ('K:<ticker>:Y' / ':N'), cash-funded, through the paper broker.

Every buy carries `fair`, the strategy's P(YES) for that market. The engine logs edge at fill
against the outcome, and uses it for the no-averaging-down rule.

Mutable logic and parameters belong between `# EVOLVE-BLOCK-START` and `# EVOLVE-BLOCK-END`
markers; weekly evolution changes exactly one thing inside them.
"""
from __future__ import annotations

import math
import re

from fund.subjects import subject_key, worst_loss  # noqa: F401  (re-exported for strategies)

from .fees import fee as _fee
from .model import Obj, split_token
from .util import clamp, norm_cdf, norm_ppf  # noqa: F401  (re-exported for strategies)

YEAR_S = 365.0 * 86400.0


class Strategy:
    """Base class for every quant bot.

    Class attributes (all required on subclasses):
      NAME     short codename shown on the tracker (1-40 chars)
      POD      the pod whose mandate this serves: 'P1'..'P8'
      THESIS   why this makes money, who is on the other side, and a 'Wrong if ...' sentence
      PARAMS   dict of default parameters; the roster entry may override per bot
      CADENCE  'slow' (every 30 min) or 'fast' (every 2 min; must pass the churn test)
    """

    NAME = ""
    POD = ""
    THESIS = ""
    PARAMS: dict = {}
    CADENCE = "slow"

    def __init__(self, params=None):
        merged = dict(self.PARAMS)
        merged.update(params or {})
        self.p = Obj(merged)

    def on_tick(self, ctx):  # pragma: no cover - interface
        raise NotImplementedError


class History:
    """Rolling per-market history from the last N recorded snapshots plus this tick."""

    def __init__(self, frames):
        self.frames = frames          # [(ts, {market id: market dict})] oldest -> newest
        self._cache = {}

    def series(self, mid, field="mid", n=None):
        key = (mid, field)
        out = self._cache.get(key)
        if out is None:
            out = []
            for ts, book in self.frames:
                d = book.get(mid)
                if d is None:
                    continue
                if field == "mid":
                    b, a = d.get("yb"), d.get("ya")
                    v = (b + a) / 2.0 if (b is not None and a is not None) else d.get("last")
                else:
                    v = d.get(field)
                if v is not None:
                    out.append((ts, v))
            self._cache[key] = out
        return out[-n:] if n else out


class Context:
    """What a strategy sees and can do on one tick."""

    def __init__(self, *, now, tick, bot, pod, cfg, acct, equity, view, history, limits=None, forecast=None):
        self.now = now
        self.tick = tick
        self.bot = bot
        self.pod = pod
        self.cfg = cfg
        self._acct = acct
        self._view = view
        self._history = history
        self.equity = equity
        self.forecast = forecast
        self.limits = Obj(limits or {})
        self.memory = acct["mem"]
        self.orders = []
        self._logs = []
        self._watch = list(acct.get("watch") or [])
        self.markets = view["markets"]
        self.ext = view.get("ext") or {}
        self.settled = view.get("settled") or {}

    # ---- lookups
    def get(self, mid):
        """Market by id (a token id like 'K:X:Y' resolves to its market)."""
        return self._view["by_id"].get(split_token(mid)[0])

    def series(self, *prefixes):
        """Markets whose series starts with any of the given prefixes."""
        return [m for m in self.markets if (m.series or "").startswith(prefixes)]

    def subject(self, m):
        return subject_key(m if isinstance(m, dict) else self.get(m))

    def book(self, mid):
        """{'yes': [[px, sz]...], 'no': [[px, sz]...]} resting bids, best first. Depth when fetched
        (markets held, resting or watched), else top of book only."""
        m = self.get(mid)
        if m is None:
            return {"yes": [], "no": []}
        if m.get("lv"):
            return m["lv"]
        yes = [[m.yb, m.ybs]] if m.yb else []
        no = [[m.nb, m.nbs]] if m.nb else []
        return {"yes": yes, "no": no}

    def rules(self, mid):
        """Kalshi's rules text for a market (rules_primary, first 500 chars) when the engine has it, else ''."""
        return (self._view.get("rules") or {}).get(split_token(mid)[0], "")

    def trades(self, mid):
        """Prints in this market since the previous tick: [{'ts','yp','n','side'}], when fetched."""
        return list(self._view.get("trades", {}).get(split_token(mid)[0], []))

    def watch(self, *mids):
        """Ask the engine for depth and prints on these markets from the next tick (max 20)."""
        for mid in mids:
            mid = split_token(mid)[0]
            if mid not in self._watch:
                self._watch.append(mid)
        cap = (self.cfg.get("execution") or {}).get("max_watch_per_bot", 20)
        self._watch = self._watch[-cap:]

    @property
    def cash(self):
        """Cash free to spend (resting buy orders already reserved)."""
        return self._acct["cash"] - sum(o["qty"] * o["limit"] for o in self._acct["orders"] if o["side"] == "buy")

    @property
    def positions(self):
        """{token: Obj(q, avg, m, ev, subj, open, mk, close, ...)}"""
        return {k: Obj(v) for k, v in self._acct["pos"].items()}

    def pos(self, tok):
        p = self._acct["pos"].get(tok)
        return p["q"] if p else 0.0

    @property
    def resting(self):
        return [Obj(o) for o in self._acct["orders"]]

    # ---- history
    def hist(self, mid, field="mid", n=None):
        """[(ts, value)] over recent slow ticks, oldest first, including this tick.
        Fields: mid, yb, ya, last, vol, vol24, oi."""
        return self._history.series(split_token(mid)[0], field, n)

    # ---- trading
    def buy(self, tok, qty, fair, limit=None, post_only=False, ttl=None, tag=""):
        """Buy qty contracts of a token. fair = your P(YES) for the market (required).
        limit=None takes the displayed asks. post_only=True rests a maker order at `limit`
        (rejected if it would cross); it fills only when printed trades reach it."""
        self.orders.append({"inst": tok, "side": "buy", "qty": qty, "limit": limit, "post_only": bool(post_only),
                            "ttl": ttl, "tag": tag, "fair": fair})

    def sell(self, tok, qty, limit=None, post_only=False, ttl=None, tag="", fair=None):
        """Sell held contracts (no naked shorts: to be short YES, buy NO)."""
        self.orders.append({"inst": tok, "side": "sell", "qty": qty, "limit": limit, "post_only": bool(post_only),
                            "ttl": ttl, "tag": tag, "fair": fair})

    def close(self, tok, tag="close"):
        q = self.pos(tok)
        if q > 0:
            self.sell(tok, q, tag=tag)

    def cancel(self, order_id):
        self._acct["orders"] = [o for o in self._acct["orders"] if o["id"] != order_id]

    def cancel_all(self, mid=None):
        if mid is None:
            self._acct["orders"] = []
        else:
            m = split_token(mid)[0]
            self._acct["orders"] = [o for o in self._acct["orders"] if split_token(o["inst"])[0] != m]

    # ---- utilities
    def fee(self, mid, px, qty, maker=False):
        m = self.get(mid)
        return _fee(self.cfg, m, px, qty, maker) if m is not None else 0.0

    def cost_per(self, mid, px, maker=False):
        """Price plus fee per contract (fee averaged over a 100-lot)."""
        return px + self.fee(mid, px, 100, maker) / 100.0

    def log(self, msg):
        if len(self._logs) < 6:
            self._logs.append(str(msg)[:160])


# --------------------------------------------------------------------------- maths
def mean(xs):
    xs = list(xs)
    return sum(xs) / len(xs) if xs else 0.0


def stdev(xs):
    xs = list(xs)
    n = len(xs)
    if n < 2:
        return 0.0
    m = sum(xs) / n
    return math.sqrt(sum((x - m) ** 2 for x in xs) / (n - 1))


def zscore(x, xs):
    s = stdev(xs)
    return 0.0 if s <= 0 else (x - mean(xs)) / s


def ema(xs, span):
    xs = list(xs)
    if not xs:
        return None
    a = 2.0 / (span + 1.0)
    e = xs[0]
    for x in xs[1:]:
        e = a * x + (1 - a) * e
    return e


def realized_vol(series):
    """Annualised volatility from an irregular [(ts, px)] series (log returns, time-scaled)."""
    acc, span, n = 0.0, 0.0, 0
    for (t0, a), (t1, b) in zip(series, series[1:]):
        if a and b and a > 0 and b > 0 and t1 > t0:
            acc += math.log(b / a) ** 2
            span += t1 - t0
            n += 1
    if n < 3 or span <= 0:
        return None
    return math.sqrt(acc / span * YEAR_S)


def kelly_binary(p, cost):
    """Kelly fraction for a contract costing `cost` (price + fee) that pays 1 with probability p."""
    if cost <= 0 or cost >= 1:
        return 0.0
    return (p - cost) / (1.0 - cost)


def prob_above(spot, strike, t_years, vol):
    """P(S_T > K) for a driftless lognormal: N(d2)."""
    if spot <= 0 or strike <= 0:
        return None
    if t_years <= 0 or vol <= 0:
        return 1.0 if spot > strike else 0.0
    sd = vol * math.sqrt(t_years)
    return norm_cdf((math.log(spot / strike) - 0.5 * sd * sd) / sd)


def prob_above_normal(mu, sd, strike):
    """P(X > K) for X ~ Normal(mu, sd): weather highs, data prints."""
    if sd <= 0:
        return 1.0 if mu > strike else 0.0
    return 1.0 - norm_cdf((strike - mu) / sd)


def strike_prob(m, p_above_fn):
    """Fair YES of a market with a numeric strike given p_above_fn(K) = P(X > K). Handles
    greater / less / between. None if the market has no usable strike."""
    s = m.get("strike") or {}
    typ, lo, hi = s.get("type"), s.get("floor"), s.get("cap")
    try:
        if typ in ("greater", "greater_or_equal") and lo is not None:
            return p_above_fn(lo)
        if typ in ("less", "less_or_equal") and hi is not None:
            pa = p_above_fn(hi)
            return None if pa is None else 1.0 - pa
        if typ == "between" and lo is not None and hi is not None:
            a, b = p_above_fn(lo), p_above_fn(hi)
            return None if a is None or b is None else max(0.0, a - b)
    except (ValueError, ZeroDivisionError):
        return None
    return None


_WORD = re.compile(r"[a-z0-9]+")


def tokens(text):
    return set(_WORD.findall((text or "").lower()))


def jaccard(a, b):
    a, b = tokens(a) if isinstance(a, str) else a, tokens(b) if isinstance(b, str) else b
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def group_by_subject(markets):
    out = {}
    for m in markets:
        out.setdefault(subject_key(m), []).append(m)
    return out


def group_by_event(markets):
    out = {}
    for m in markets:
        out.setdefault(m.get("event"), []).append(m)
    return out
