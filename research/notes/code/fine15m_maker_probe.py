"""A PROBE, not a candidate: a passive two-sided maker on the 15-minute platinum and palladium markets.

Written by the Fable improvement run of 2026-12-29 13:00Z as the first use of `backtest.py --mode fine --prints
volume|strict` (resting orders filled from the volume steps between the recorded two-minute frames). The question it
answers with a number: these markets trade thousands of contracts an event at a 1 to 2c spread and the maker fee on
them is zero, so does a bid that simply sits at the best bid on each side earn the spread, or is it picked off?
It prices nothing (the fair it sends is the mid), so the gate would and should refuse it. Do not seat it.

  python3 scripts/backtest.py research/notes/code/fine15m_maker_probe.py --mode fine --series KXPLATINUM15M,KXPALLADIUM15M --prints volume
  python3 scripts/backtest.py research/notes/code/fine15m_maker_probe.py --mode fine --series KXPLATINUM15M,KXPALLADIUM15M --prints strict
"""
from engine.sdk import Strategy


class Maker15mProbe(Strategy):
    NAME = "15M passive maker probe"
    POD = "P6"
    CADENCE = "fast"
    THESIS = ("Probe only: rests a post-only bid at the best YES bid and at the best NO bid of a 15-minute platinum or "
              "palladium market while it has 3 to 13 minutes left and its mid is between 25c and 75c, re-posted every "
              "tick, held to the Pyth print. The other side is a taker who knows where the index went in the last "
              "seconds. Wrong if the fills lose money at settlement over 100 close times, which is what adverse "
              "selection predicts.")
    PARAMS = {"lots": 10, "min_left": 3.0, "max_left": 13.0, "lo": 0.25, "hi": 0.75, "max_pos": 20, "improve": 0}

    # EVOLVE-BLOCK-START
    def on_tick(self, ctx):
        p = self.p
        for o in list(ctx.resting):
            ctx.cancel(o.id)                        # one tick of life: the quote is re-made from this tick's book
        for m in ctx.markets:
            if m.series not in ("KXPLATINUM15M", "KXPALLADIUM15M") or not m.close or m.yb is None or m.ya is None:
                continue
            left = (m.close - ctx.now) / 60.0
            mid = (m.yb + m.ya) / 2.0
            if not (p.min_left <= left <= p.max_left) or not (p.lo <= mid <= p.hi):
                continue
            tick = 0.01
            room = m.ya - m.yb >= 2 * tick - 1e-9   # improving needs a spread of two ticks, or the bid would cross
            step = tick if (p.improve and room) else 0.0
            for side, bid in (("Y", m.yb), ("N", round(1.0 - m.ya, 4))):
                tok = m.token(side)
                if ctx.pos(tok) >= p.max_pos:
                    continue
                px = round(bid + step, 4)
                fair = mid if side == "Y" else 1.0 - mid
                ctx.buy(tok, p.lots, fair, limit=px, post_only=True, ttl=2, tag=f"mk {left:.0f}m")
    # EVOLVE-BLOCK-END
