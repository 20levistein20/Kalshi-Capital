"""A PROBE, not a candidate: the last-minutes favourite of the 15-minute platinum and palladium markets.

Written by the Fable improvement run of 2026-12-29 to show `backtest.py --mode fine` on the one family with about 190
closes a day, and to cross-check a hand scan (176 events: the favourite at 90-97c inside the last 5.5 minutes won 66
of 70 at a mean ask of 94.1c, net -0.19c a contract: calibrated). It prices nothing: the fair it sends is the ask
plus a constant, so the gate would and should refuse it. Do not seat it; fork the skeleton for a real model.

  python3 scripts/backtest.py research/notes/code/fine15m_favourite_probe.py --mode fine --series KXPLATINUM15M,KXPALLADIUM15M
"""
import math

from engine.sdk import Strategy


class Favourite15mProbe(Strategy):
    NAME = "15M favourite probe"
    POD = "P6"
    CADENCE = "fast"
    THESIS = ("Probe only: buys the favourite side of a 15-minute platinum or palladium market at 90-97c inside its "
              "last 5.5 minutes and holds to the Pyth print, one bet per event, to measure whether late favourites are "
              "underpriced. The other side is a taker buying the longshot. Wrong if the win rate is not above the "
              "mean ask paid after 100 events, which the first 70 already say (66 won at 94.1c).")
    PARAMS = {"lo": 0.90, "hi": 0.97, "min_left": 0.4, "max_left": 5.5, "usd": 50.0, "fill_frac": 0.5, "bump": 0.02}

    # EVOLVE-BLOCK-START
    def on_tick(self, ctx):
        p = self.p
        for m in ctx.markets:
            if m.series not in ("KXPLATINUM15M", "KXPALLADIUM15M") or not m.close:
                continue
            left = (m.close - ctx.now) / 60.0
            if not (p.min_left <= left <= p.max_left):
                continue
            if ctx.pos(m.token("Y")) > 0 or ctx.pos(m.token("N")) > 0:
                continue
            if m.ya is not None and p.lo <= m.ya <= p.hi:
                side, px, depth, p_yes = "Y", m.ya, m.yas or 0.0, min(0.999, m.ya + p.bump)
            elif m.yb is not None and p.lo <= round(1.0 - m.yb, 4) <= p.hi:
                side, px, depth = "N", round(1.0 - m.yb, 4), m.nas or m.ybs or 0.0
                p_yes = max(0.001, m.yb - p.bump)
            else:
                continue
            qty = min(int(math.floor(p.usd / px)), int(math.floor(depth * p.fill_frac)))
            if qty >= 1:
                ctx.buy(m.token(side), qty, p_yes, limit=px, tag=f"probe {left:.1f}m")
    # EVOLVE-BLOCK-END
