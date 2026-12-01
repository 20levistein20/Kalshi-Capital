"""P1 Tail - LONGSHOT-002: maker-side NO on 4-20c single-name earnings-call "mention" longshots.

Bartlett & O'Hara (41.6M Kalshi trades): in single-name markets takers buy YES 60.2% of the time, but only
30.9% of those markets settle YES; YES prices run ~4.5pp above realised rates and makers earn ~1.91c per
contract, all of it from NO-settling markets. We rest NO bids on low-priced words of calls inside the next
6 days, assume only 2pp of overpricing (under half the measured gap), and pull every quote before 00:00 ET
on the call date: the informed flow arrives with the press release and during the call. Hold to
settlement, but only when the market's expected expiration is inside 14 days. Strikes with an "N+ times"
qualifier are skipped (their odds depend on call length). One call = one subject.

Sim proxy: the synthetic world has no mention series, so the generic KXSIMCULT/KXSIMTECH single-name events
(date code in the event ticker) exercise the same code path.
"""
import math
import re
from datetime import datetime, timezone

from engine.sdk import Strategy

_CODE = re.compile(r"-(\d{2})(JAN|FEB|MAR|APR|MAY|JUN|JUL|AUG|SEP|OCT|NOV|DEC)(\d{2})")
_MONTHS = ("JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC")
_TIMES = re.compile(r"\b\d+\s*\+?\s*(times|x)\b", re.I)


def _nth_sunday(year, month, n):
    first = datetime(year, month, 1, tzinfo=timezone.utc)
    return 1 + (6 - first.weekday()) % 7 + 7 * (n - 1)


def call_cutoff(event):
    """Unix time of 00:00 US Eastern on the call date in the event ticker, or None."""
    g = _CODE.search(str(event or ""))
    if not g:
        return None
    y, mo, d = 2000 + int(g.group(1)), _MONTHS.index(g.group(2)) + 1, int(g.group(3))
    try:
        base = datetime(y, mo, d, tzinfo=timezone.utc).timestamp()
    except ValueError:
        return None
    dst = (mo, d) >= (3, _nth_sunday(y, 3, 2)) and (mo, d) < (11, _nth_sunday(y, 11, 1))
    return base + (4 if dst else 5) * 3600.0


class MentionNo(Strategy):
    NAME = "Earnings-mention longshot NO"
    POD = "P1"
    CADENCE = "slow"
    THESIS = ("Retail takers overweight salient words in single-name earnings-call mention markets (Bartlett & "
              "O'Hara: YES ~4.5pp above realised, makers +1.91c/contract, profits from NO settlements). We sit on "
              "the other side with post-only NO bids on 4-20c words before the call and are off the book from call "
              "day, when the informed flow arrives. Wrong if, after >=25 calls and >=200 settled fills, realised "
              "YES frequency is at or above our mean fill YES price (z<0), or cumulative net P&L < -3% of capital.")
    # EVOLVE-BLOCK-START
    PARAMS = {
        "prefixes": ["KXEARNINGSMENTION", "KXSIMCULT", "KXSIMTECH"],
        "lo": 0.04, "hi": 0.20,
        "over_pp": 0.02,                    # assumed absolute overpricing of YES in band
        "haircut": 0.005, "min_edge": 0.004,
        "days_ahead": 6.0, "max_res_days": 14.0,
        "improve_spread": 3,                # ticks of spread at which we step one tick inside
        "vol_frac": 0.25,                   # per strike, at most this share of 24h volume
        "mkt_frac": 0.005, "subj_frac": 0.015,
        "min_qty": 5, "ttl": 3, "max_new": 12,
        "lead_s": 2100,                     # pull quotes this long before the cutoff (covers a slow tick)
        "fade_move": 0.03, "fade_n": 500, "freeze_h": 6.0,
    }

    def quote(self, m):
        """(NO limit, YES price sold at) or None."""
        if m.ya is None or m.yb is None:
            return None
        tick = m.tick or 0.01
        nb = m.nb if m.nb is not None else round(1.0 - m.ya, 4)
        L = nb
        if m.ya - m.yb >= self.p.improve_spread * tick - 1e-9:
            L = round(nb + tick, 4)
        y = round(1.0 - L, 4)
        return (L, y) if self.p.lo <= y <= self.p.hi else None

    def on_tick(self, ctx):
        p, now = self.p, ctx.now
        mem = ctx.memory
        frz = {k: v for k, v in (mem.get("frz") or {}).items() if v > now}
        ref = mem.get("ref") or {}
        # ---- adverse flow on events we quote: heavy YES buying or a 3c rise -> off the event
        mine = {}
        for o in ctx.resting:
            if o.side == "buy":
                mine.setdefault(o.subj, []).append(o)
        for subj, os in sorted(mine.items()):
            vol = 0.0
            for o in os:
                m = ctx.get(o.inst)
                if m is None:
                    continue
                vol += sum(t["n"] for t in ctx.trades(m.id) if t.get("side") == "yes")
                r = ref.get(m.id)
                if r is not None and m.mid is not None and m.mid - r >= p.fade_move:
                    vol += p.fade_n
            if vol >= p.fade_n:
                frz[subj] = now + p.freeze_h * 3600.0
                ctx.log(f"fade {subj}: YES flow {vol:.0f}")
        # ---- eligible words
        want = {}
        for m in sorted(ctx.series(*p.prefixes), key=lambda x: x.id):
            if m.strike or _TIMES.search(m.title or ""):
                continue                                     # numeric strikes / "N+ times" are out of scope
            cut = call_cutoff(m.event)
            res = m.exp or m.close
            if cut is None or res is None or res - now > p.max_res_days * 86400.0:
                continue
            if not (cut - p.days_ahead * 86400.0 <= now < cut - p.lead_s):
                continue
            subj = ctx.subject(m)
            if subj in frz:
                continue
            q = self.quote(m)
            if q is None:
                continue
            L, y = q
            fair = max(y * 0.5, y - p.over_pp)
            cost = ctx.cost_per(m.id, L, maker=True)
            edge = 1.0 - fair - cost - p.haircut
            if edge >= p.min_edge:
                want[m.token("N")] = (edge, m, L, fair, cost, subj)
        resting = {}
        for o in ctx.resting:
            if o.side != "buy":
                continue
            w = want.get(o.inst)
            if w is None or abs(w[2] - o.limit) > 1e-6 or o.subj in frz:
                ctx.cancel(o.id)
            else:
                resting[o.inst] = o
        # ---- budgets (several words can all be said: sum the NO costs)
        spent_s, spent_m = {}, {}
        for tok, x in ctx.positions.items():
            c = x.q * x.avg + (x.fee or 0.0)
            spent_s[x.subj] = spent_s.get(x.subj, 0.0) + c
            spent_m[tok[:-2]] = spent_m.get(tok[:-2], 0.0) + c
        for o in resting.values():
            c = o.qty * o.limit + (o.fee_est or 0.0)
            spent_s[o.subj] = spent_s.get(o.subj, 0.0) + c
            spent_m[o.inst[:-2]] = spent_m.get(o.inst[:-2], 0.0) + c
        eq = max(0.0, ctx.equity)
        cap_m = min(ctx.limits.market_loss or 0.0, p.mkt_frac * eq)
        cap_s = min(ctx.limits.subject_loss or 0.0, p.subj_frac * eq)
        order = sorted(want.items(), key=lambda kv: (-kv[1][0], kv[0]))
        ctx.watch(*[w[1].id for _, w in order[:20]])
        n = 0
        for tok, (edge, m, L, fair, cost, subj) in order:
            if tok in resting or n >= p.max_new:
                continue
            room = min(cap_m - spent_m.get(m.id, 0.0), cap_s - spent_s.get(subj, 0.0))
            qty = math.floor(min(room / cost, p.vol_frac * (m.vol24 or 0.0), ctx.cash / cost))
            if qty < p.min_qty:
                continue
            ctx.buy(tok, qty, fair, limit=L, post_only=True, ttl=p.ttl, tag="mention NO")
            ref[m.id] = m.mid
            spent_s[subj] = spent_s.get(subj, 0.0) + qty * cost
            spent_m[m.id] = spent_m.get(m.id, 0.0) + qty * cost
            n += 1
        mem["ref"] = {k: v for k, v in ref.items() if ctx.get(k) is not None}
        mem["frz"] = frz
    # EVOLVE-BLOCK-END
