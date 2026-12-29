"""Strategy SDK. Everything a bot may use lives here. See STRATEGY_GUIDE.md.

A strategy is a class with on_tick(ctx). It keeps state only in ctx.memory (a small JSON dict the
engine persists). It sees only ctx: the current snapshot, its own past frames, series metadata,
keyless external feeds and results of markets that have ALREADY settled. It trades Kalshi binary
tokens ('K:<ticker>:Y' / ':N') and Kalshi perps (ctx.perp_order, 1x cash collateral, no leverage),
through the paper broker.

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
        self.perps = {pid[2:]: q for pid, q in (view.get("perps") or {}).items()}   # ticker -> perp quote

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
        yes = [[m.yb, m.ybs or 0.0]] if m.yb else []
        no = [[m.nb, m.nbs or 0.0]] if m.nb else []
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
        self._acct["perp_orders"] = [o for o in self._acct.get("perp_orders") or [] if o["id"] != order_id]

    def cancel_all(self, mid=None):
        if mid is None:
            self._acct["orders"] = []
            self._acct["perp_orders"] = []
        else:
            m = split_token(mid)[0]
            self._acct["orders"] = [o for o in self._acct["orders"] if split_token(o["inst"])[0] != m]

    # ---- perps (linear long/short perpetual futures; engine/perps.py) ------------------------------
    def perp(self, ticker):
        """Perp quote by ticker (e.g. 'KXWTIFUTURE') or None. Fields: bid, ask, bs, as, last, ref (the
        underlying index), mark, cs (contract size), open (1 while trading), lv {'bids','asks'}, grp, und.
        Prices are dollars PER CONTRACT; the underlying price is price / cs (WTI 0.8116 / 0.01 = $81.16)."""
        return self.perps.get(ticker)

    def perp_mid(self, ticker, und=False):
        q = self.perps.get(ticker)
        if not q:
            return None
        b, a = q.get("bid"), q.get("ask")
        m = (b + a) / 2.0 if (b and a) else (q.get("mark") or q.get("last"))
        if m is None:
            return None
        return m / (q.get("cs") or 1.0) if und else m

    def perp_hist(self, ticker, field="mid", res="tape", n=None, und=False, open_only=False):
        """[(ts, value)] oldest first. res='tape' every 2-min tick for 24 h; 'bars' 30-min bars for 30 days;
        'hourly' Kalshi hourly candles (30 days) stitched to the engine's bars. Fields (tape): mid, bid, ask,
        last, ref, basis ((mid - ref) / ref), open, stale; (bars): mid, ref, basis, spread, open (1/0), stale (1/0);
        (hourly): mid (the candle close, default), high, low, open. und=True divides by contract size (not the
        basis, open or stale flags). open_only=True drops closed bars and stale bars (open but quote identical to
        the previous bar) BEFORE the last n are taken; the default returns everything, as before. Between two kept
        bars the time may jump over a closed block: price that gap as a gap, not as a 30-min move
        (perp_realized_vol, STRATEGY_GUIDE.md). Fully specified in STRATEGY_GUIDE.md and docs/PERPS_SPEC.md."""
        h = self._view.get("perp_hist")
        if h is None:
            return []
        out = h.series(ticker, field, res, n, open_only=open_only)
        flag = res != "hourly" and field in ("open", "stale")        # 0/1 flags: never divided (hourly 'open' is a price)
        if und and field not in ("basis",) and not flag:
            cs = (self.perps.get(ticker) or {}).get("cs") or (getattr(h, "cs", None) or {}).get(ticker) or 1.0
            out = [(t, v / cs) for t, v in out]
        return out

    def perp_realized_vol(self, ticker, n=96, und=False, field="mid", gap="time", gap_bars=2.0):
        """Annualised realised vol of a perp from its last n USABLE 30-min bars (open and not stale), or None
        (fewer than 3 returns). Closed and stale bars never enter, and the reopen gap is NOT a 30-min move:
        gap='time' (default) charges it once as a single return over its true elapsed time (so the result equals
        realized_vol of the open-only series); gap='exclude' leaves gap returns out and gives the vol of continuous
        trading (price the gaps with gap_returns). A gap is a step longer than gap_bars bar widths. field 'mid'
        (the perp) or 'ref' (the index). `und` is accepted for symmetry with perp_hist and changes nothing: log
        returns do not depend on the contract size."""
        s = self.perp_hist(ticker, field, "bars", n, und, open_only=True)
        bar_s = float((self.cfg.get("perps") or {}).get("bar_minutes", 30)) * 60.0
        return realized_vol_bars(s, bar_s, gap, gap_bars)

    def perp_ref_age(self, ticker):
        """Seconds since the perp's reference (index) price was last stamped by Kalshi, or None when the quote has
        no `ref_ts` (an older snapshot, a candle replay). While a perp is closed this is the age of the last REAL
        index quote (a Friday-close stamp reads ~2 days on Sunday morning); it is not a book age."""
        q = self.perps.get(ticker)
        t = q.get("ref_ts") if q else None
        return None if t is None else max(0.0, self.now - t)

    def perp_ref_stale(self, ticker):
        """True when the perp is open but its reference (index) price has not been re-stamped for more than
        cfg perps.stale_ref_s seconds (default 300): the venue says open while the index is frozen (CME's daily
        22:00-23:00Z break, holidays, weekends). The adapter's `stale_ref` flag on the quote counts, and so does the
        same test on `ref_ts` (frames recorded before the flag existed, or compacted without it). False for an
        unknown perp, a closed one, or a quote without `ref_ts`; a `ref_ts` later than now is fresh."""
        q = self.perps.get(ticker)
        if not q or not q.get("open"):
            return False
        if q.get("stale_ref"):
            return True
        age = self.perp_ref_age(ticker)
        if age is None:
            return False
        from .adapters.perps import stale_ref_s
        return age > stale_ref_s(self.cfg)

    @property
    def perp_positions(self):
        """{ticker: Obj(q signed contracts, avg, mk, real, fee, fund, open, grp)}"""
        return {t: Obj(p) for t, p in (self._acct.get("perp") or {}).items()}

    def perp_pos(self, ticker):
        return ((self._acct.get("perp") or {}).get(ticker) or {}).get("q", 0.0)

    def perp_order(self, ticker, qty, fair, limit=None, tag="", reduce_only=False):
        """Trade a perp at the displayed book (taker). qty > 0 buys (longer), qty < 0 sells (shorter).
        fair = your fair price PER CONTRACT (required: edge at fill is logged against it). limit caps the
        price you pay (buy) or floors the price you get (sell). Risk is sized by the stress gate."""
        self.orders.append({"inst": "P:" + ticker, "side": "buy" if qty > 0 else "sell", "qty": abs(qty),
                            "limit": limit, "fair": fair, "tag": tag, "reduce_only": bool(reduce_only)})

    def perp_quote(self, ticker, qty, fair, limit, tag="", ttl=None, reduce_only=False):
        """Rest a post-only (maker) perp order at `limit`: qty > 0 bids, qty < 0 offers. Rejected if it would cross
        the book. It fills ONLY when a public print reaches it (a print through the price, or at it after the queue
        displayed ahead of you is consumed), at `limit`, with the maker fee (config perps.fees.maker_bps); each print
        is worth execution.maker_print_fraction of its size and is shared fund-wide once. Expires after `ttl` ticks
        (at most execution.max_order_ttl_ticks). Increases are re-checked against the stress gate and cash when they
        fill. Cancel with ctx.cancel(id) / ctx.cancel_all(); see ctx.perp_resting."""
        self.orders.append({"inst": "P:" + ticker, "side": "buy" if qty > 0 else "sell", "qty": abs(qty),
                            "limit": limit, "fair": fair, "tag": tag, "post_only": True, "ttl": ttl,
                            "reduce_only": bool(reduce_only)})

    @property
    def perp_resting(self):
        """Resting perp maker orders: Obj(id, inst, side, qty, limit, exp, ts, q_ahead, fair, tag)."""
        return [Obj(o) for o in self._acct.get("perp_orders") or []]

    def perp_target(self, ticker, target_q, fair, limit=None, tag="", band=0.0):
        """Move the position to target_q contracts (signed). Does nothing inside +-band of the target."""
        d = target_q - self.perp_pos(ticker)
        q = self.perps.get(ticker) or {}
        if abs(d) < max(band, q.get("minq") or 0.01):
            return
        self.perp_order(ticker, d, fair, limit, tag, reduce_only=abs(target_q) < abs(self.perp_pos(ticker)) and target_q * self.perp_pos(ticker) >= 0)

    def perp_close(self, ticker, tag="close"):
        q = self.perp_pos(ticker)
        if q:
            m = self.perp_mid(ticker) or 1.0
            self.perp_order(ticker, -q, m, tag=tag, reduce_only=True)

    def perp_room(self, ticker, side=1):
        """Contracts this bot could still add on `side` (+1 long / -1 short) by cash alone (the stress gate
        may trim further). A quick sizing hint, not a promise."""
        q = self.perps.get(ticker) or {}
        px = (q.get("ask") if side > 0 else q.get("bid")) or q.get("last")
        if not px:
            return 0.0
        return max(0.0, self.free_cash) / (px * 1.002)

    def perp_fee(self, ticker, px, qty, maker=False):
        """Paper-broker fee in dollars for qty contracts of a perp at px (bps of notional, config perps.fees)."""
        from . import perps as _P
        return _P.fee(self.cfg, abs(qty) * px, maker)

    def perp_cost_bps(self, ticker):
        """Round-trip cost in bps of notional at the current book: 2 x fee + the full spread."""
        q = self.perps.get(ticker) or {}
        b, a = q.get("bid"), q.get("ask")
        f = ((self.cfg.get("perps") or {}).get("fees") or {}).get("taker_bps", 10.0)
        if not (b and a):
            return None
        return 2.0 * f + (a - b) / ((a + b) / 2.0) * 1e4

    @property
    def free_cash(self):
        """Cash free for new risk: cash less resting buys, perp collateral (1x) and unrealised perp losses."""
        from . import perps as _P
        return self.cash - _P.locked(self._acct, self._view.get("perps") or {})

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


def _steps(series, bar_s, gap_bars):
    """[(t0, t1, log return, is_gap)] for consecutive points of [(ts, px)]; a step longer than gap_bars bar
    widths (a closed block, a halt, missing ticks) is a gap."""
    out = []
    for (t0, a), (t1, b) in zip(series, series[1:]):
        if a and b and a > 0 and b > 0 and t1 > t0:
            out.append((t0, t1, math.log(b / a), (t1 - t0) > gap_bars * bar_s))
    return out


def realized_vol_bars(series, bar_s=1800.0, gap="time", gap_bars=2.0):
    """Annualised vol of an already-filtered bar series (perp_hist(..., res='bars', open_only=True)) that may
    hold gaps where closed bars were removed. Same estimator as realized_vol (squared log returns over elapsed
    time) with an explicit gap rule: a step longer than gap_bars * bar_s is a gap.
      gap='time'     (default) a gap is ONE return over its true elapsed span, never a 30-min move; the result
                     equals realized_vol(series).
      gap='exclude'  gap returns are dropped (vol of continuous trading); price them with gap_returns().
    None with fewer than 3 usable returns."""
    if gap not in ("time", "exclude"):
        raise ValueError("gap must be 'time' or 'exclude'")
    acc, span, n = 0.0, 0.0, 0
    for t0, t1, r, is_gap in _steps(series, bar_s, gap_bars):
        if is_gap and gap == "exclude":
            continue
        acc += r * r
        span += t1 - t0
        n += 1
    if n < 3 or span <= 0:
        return None
    return math.sqrt(acc / span * YEAR_S)


def gap_returns(series, bar_s=1800.0, gap_bars=2.0):
    """[(t_before, t_after, log return)] for every gap of a filtered bar series: the weekend / holiday /
    daily-break moves, kept apart from the diffusive vol (realized_vol_bars(gap='exclude'))."""
    return [(t0, t1, r) for t0, t1, r, g in _steps(series, bar_s, gap_bars) if g]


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
