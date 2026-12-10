"""P8 Structural arb: maker NO quotes priced off the bucket-sum identity (Research Bazaar STRUCTARB-001,
maker side of the overround).

In a mutually exclusive event (mx flag) the YES probabilities sum to at most 1, yet the legs' mids
usually sum to more: the overround that buyers of individual legs (longshot buyers above all) pay. The
taker basket (p8_mx_basket) needs the YES BIDS to clear 1 plus fees, which is rare. A maker can collect
the same overround more often: strip it (fair_i = mid_i / sum of mids, an upper bound on P(YES) when a
leg is missing from the scan, so conservative for NO) and rest post-only NO bids at least min_edge
below 1 - fair_i, inside the displayed spread. A YES taker who lifts a leg fills us. NO legs of one
event hedge each other (at most one can win), and the whole event's worst case is capped with the
engine's own worst_loss. Quotes are cancelled, and the event paused, after a large YES print on any leg
or a jump in any leg's mid (news: the case where the taker knows more than the identity). Holds to
settlement inside max_days. No leg is quoted within 30 h of its expected expiration (exp, else close):
that keeps the quotes out of live games and temperature observation days, where YES takers are
informed and the overround is information, not margin.

m1 (one change, inside the block): the eligibility test in events() also skips every leg whose event has
started or starts within min_hours_left hours. The parent keyed only to exp/close, which can sit days after
the event starts: a women's Test match scheduled for 03:00 ET on day one had exp five days later, so the
parent rested and filled NO bids on all three legs on day two of the live match. The scheduled start comes
from data the bot has at the tick: the "scheduled for <Mon> <D>, <YYYY> at <H:MM> AM/PM ET|EST|EDT" phrase
in ctx.rules when present (authoritative), else the event ticker's date code (YYMONDD with optional HHMM,
US Eastern; a date without a time counts from 00:00 ET of that day, which is conservative). US Eastern
offsets follow the fixed rule (EDT from the second Sunday of March to the first Sunday of November). No
start found: the parent's rule alone. The parent's exp/close rule is kept in every case.
"""
import datetime
import math
import re

from engine.sdk import Strategy, worst_loss


def horizon_ok(m, now, days):
    t = m.get("exp") or m.get("close")
    return t is not None and t > now and t - now <= days * 86400.0


class MxOverroundMaker(Strategy):
    NAME = "ME overround NO maker m1"
    POD = "P8"
    CADENCE = "fast"
    THESIS = ("Leg-by-leg books of mutually exclusive events carry an overround (mids summing above 1) paid by takers "
              "who buy single legs, longshots above all. We rest post-only NO bids on each leg below 1 minus its "
              "overround-stripped fair, so those YES takers fill us; the NO legs of one event hedge each other and "
              "the event's worst case is capped. Wrong if after 60 maker fills the mean markout at settlement is "
              "below +1c per contract net of fees, or the realised YES frequency of filled legs exceeds their "
              "stripped fair by more than two standard errors (the overround is information, not margin).")
    PARAMS = {
        "series": ["KXFEDDECISION", "KXHIGH", "KXLOW", "KXNBAGAME", "KXNHLGAME", "KXCPICOMBO", "KXGAMEAWARDS",
                   "KXGRAMAOTY", "KXWORDOFTHEYEAR", "CONTROLH", "KXPRESNOMD", "KXSIMAWARD"],
        "any_series": True,
        "max_days": 14,
        "min_hours_left": 30,      # no quotes within 30 h of exp (or close): live games, observation days
        "min_over": 0.02,
        "min_edge": 0.015,
        "px_band": [0.05, 0.95],
        "quote_qty": 25,
        "max_inv": 80,
        "risk_frac": 0.4,
        "max_events": 4,
        "ttl": 3,
        "big_print": 100,
        "jump": 0.05,
        "pause_s": 1800,
    }

    # EVOLVE-BLOCK-START
    def on_tick(self, ctx):
        p = self.p
        mem = ctx.memory
        pause = mem.setdefault("pause", {})
        last = mem.setdefault("mid", {})
        for ev in sorted(pause):
            if pause[ev] <= ctx.now:
                del pause[ev]
        events = self.events(ctx)
        resting = {}
        for o in ctx.resting:
            m = ctx.get(o.inst)
            if o.side == "buy" and m is not None:
                resting.setdefault(m.event or m.id, []).append(o)
        for ev in sorted(resting):
            if ev not in events or ev in pause or ctx.limits.blocked:
                for o in resting[ev]:
                    ctx.cancel(o.id)
        if ctx.limits.blocked:
            return
        mids = {}
        watch = []
        for ev in sorted(events):
            legs, tot = events[ev]
            watch += [m.id for m in legs]
            for m in legs:
                mids[m.id] = round(m.mid, 4)
            if ev in pause:
                continue
            if self.adverse(ctx, legs, last):
                for o in resting.get(ev, []):
                    ctx.cancel(o.id)
                pause[ev] = ctx.now + p.pause_s
                ctx.log(f"pause {ev[2:40]}: big YES print or mid jump")
                continue
            self.quote(ctx, legs, tot, resting.get(ev, []))
        if watch:
            ctx.watch(*watch[:20])
        mem["mid"] = mids

    def events(self, ctx):
        """{event: (legs, sum of mids)} for mx events with an overround, best first, at most max_events."""
        p = self.p
        pre = tuple(p.series)
        groups = {}
        for m in ctx.markets:
            if m.status not in (None, "active") or not m.mx or not horizon_ok(m, ctx.now, p.max_days):
                continue
            if (m.exp or m.close) - ctx.now < p.min_hours_left * 3600.0:
                continue
            st = self.start_ts(ctx, m)
            if st is not None and st - ctx.now < p.min_hours_left * 3600.0:
                continue                                   # m1: event started, or starts inside the window
            if not p.any_series and not (m.series or "").startswith(pre):
                continue
            groups.setdefault(m.event or m.id, []).append(m)
        out = []
        for ev in sorted(groups):
            legs = sorted(groups[ev], key=lambda m: m.id)
            if len(legs) < 2 or len(legs) > 20 or any(m.yb is None or m.ya is None for m in legs):
                continue
            tot = sum(m.mid for m in legs)
            if tot >= 1.0 + p.min_over:
                out.append((-tot, ev, legs))
        out.sort(key=lambda r: (r[0], r[1]))
        return {ev: (legs, -t) for t, ev, legs in out[: p.max_events]}

    MONTHS = ("JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC")
    RULES_AT = re.compile(r"scheduled for (?:[A-Z][a-z]+, )?([A-Z][a-z]{2})[a-z]*\.? (\d{1,2}),? (\d{4}),? at "
                          r"(\d{1,2})(?::(\d{2}))? ?([AaPp])\.?[Mm]\.? ?(EST|EDT|ET)\b")
    CODE = re.compile(r"(\d{2})([A-Z]{3})(\d{2})(\d{4})?")

    def start_ts(self, ctx, m):
        """m1: the event's scheduled start (epoch s) from the rules text's 'scheduled for ... at H:MM AM ET', else
        from the event ticker's YYMONDD[HHMM] date code (US Eastern; a bare date counts from 00:00 ET); None if
        neither names one."""
        r = self.RULES_AT.search(ctx.rules(m.id) or "")
        if r and r.group(1).upper() in self.MONTHS:
            hh = int(r.group(4)) % 12 + (12 if r.group(6) in "Pp" else 0)
            off = {"EST": 5, "EDT": 4}.get(r.group(7))
            ts = self.et_ts(int(r.group(3)), self.MONTHS.index(r.group(1).upper()) + 1, int(r.group(2)),
                            hh, int(r.group(5) or 0), off)
            if ts is not None:
                return ts
        parts = (m.event or m.id or "").split(":")[-1].split("-")
        c = self.CODE.match(parts[1]) if len(parts) > 1 else None
        if c is None or c.group(2) not in self.MONTHS:
            return None
        hm = c.group(4) or "0000"
        hh, mi = int(hm[:2]), int(hm[2:])
        if hh > 23 or mi > 59:
            hh, mi = 0, 0
        return self.et_ts(2000 + int(c.group(1)), self.MONTHS.index(c.group(2)) + 1, int(c.group(3)), hh, mi, None)

    @staticmethod
    def et_ts(y, mo, d, hh, mi, off):
        """m1: epoch seconds of a US Eastern wall time; off = hours behind UTC if the text fixes it (EST 5,
        EDT 4), else EDT from 02:00 on the second Sunday of March to 02:00 on the first Sunday of November."""
        try:
            t = datetime.datetime(y, mo, d, hh, mi)
        except ValueError:
            return None
        if off is None:
            mar = datetime.datetime(y, 3, 8 + (6 - datetime.date(y, 3, 8).weekday()) % 7, 2)
            nov = datetime.datetime(y, 11, 1 + (6 - datetime.date(y, 11, 1).weekday()) % 7, 2)
            off = 4 if mar <= t < nov else 5
        return (t - datetime.datetime(1970, 1, 1)).total_seconds() + off * 3600.0

    def adverse(self, ctx, legs, last):
        p = self.p
        for m in legs:
            prev = last.get(m.id)
            if prev is not None and abs(m.mid - prev) >= p.jump:
                return True
            for pr in ctx.trades(m.id):
                if pr.get("side") == "yes" and (pr.get("n") or 0) >= p.big_print:
                    return True
        return False

    def quote(self, ctx, legs, tot, mine):
        p = self.p
        lim = (ctx.limits.subject_loss or 0.0) * p.risk_frac
        mkt_lim = (ctx.limits.market_loss or 0.0) * p.risk_frac
        book = []
        for tok, pp in ctx.positions.items():
            if pp.mm and pp.mm.get("event") == legs[0].event:
                book.append((pp.mm, tok[-1], pp.q, pp.q * pp.avg + (pp.fee or 0.0)))
        keep = {}
        for o in mine:
            m = ctx.get(o.inst)
            if m is not None:
                keep[o.inst] = o
                book.append((m, o.inst[-1], o.qty, o.qty * o.limit))
        want = {}
        for m in legs:
            fair = min(0.99, max(0.01, m.mid / tot))
            tick = m.tick or 0.01
            fs = 1.0 - fair
            px = min(math.floor((fs - p.min_edge) / tick + 1e-9) * tick, m.na - tick)
            px = round(px - tick * math.ceil(ctx.fee(m.id, px, 100, maker=True) / 100.0 / tick - 1e-9), 4)
            if px < (m.nb or 0.0) - 1e-9 or not (p.px_band[0] <= px <= p.px_band[1]):
                continue
            held = ctx.pos(m.token("N"))
            q = int(min(p.quote_qty, p.max_inv - held, math.floor((mkt_lim - held * px) / max(px, 0.01))))
            if q < 1:
                continue
            want[m.token("N")] = (m, px, q, fair)
        for tok in sorted(keep):
            o = keep[tok]
            w = want.get(tok)
            if w is not None and abs(o.limit - w[1]) < 1e-9:
                del want[tok]
            else:
                ctx.cancel(o.id)
                book = [b for b in book if not (b[0].get("id") == tok[:-2] and b[3] == o.qty * o.limit)]
        for tok in sorted(want):
            m, px, q, fair = want[tok]
            while q >= 1 and worst_loss(book + [(m, "N", q, q * px)]) > lim:
                q = q // 2
            if q < 1:
                continue
            book.append((m, "N", q, q * px))
            ctx.buy(tok, q, fair, limit=px, post_only=True, ttl=p.ttl, tag="overround NO")
    # EVOLVE-BLOCK-END
