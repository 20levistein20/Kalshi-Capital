"""A PROBE, not a candidate: the 15-minute platinum and palladium markets priced from the perp index.

Written by the Fable improvement run of 2026-12-29 06:50Z to show the perp-clock artefact through the real engine
(`ops/IMPROVE/prompts/20261229T0650Z-no-signal-newer-than-the-quote.md`). It is Quant P6's killed model PERP15M-601
(`research/notes/p6-15m-ref-model-2026-12-29.md`): P(YES) = Phi(ln(ref * 1000 / floor) / (sigma * sqrt(left))), sigma
0.40 a year, buy the side whose P beats the ask by `thr` after the fee, between `min_left` and `max_left` minutes to
the close, one bet per event, held to the print. The market beats it on Brier at every vol P6 tried, so the gate
should refuse it. Do not seat it. What it is for: on frames recorded before the engine fetched the perps first, the
same file wins with the tick's own perps and loses with the perps of the tick before:

  python3 scripts/backtest.py research/notes/code/fine15m_perp_ref_probe.py --mode fine --series KXPLATINUM15M,KXPALLADIUM15M
  python3 scripts/backtest.py research/notes/code/fine15m_perp_ref_probe.py --mode fine --series KXPLATINUM15M,KXPALLADIUM15M --perp-lag 1
"""
import math

from engine.sdk import Strategy

PERP = {"KXPLATINUM15M": "KXPLATINUMPERP", "KXPALLADIUM15M": "KXPALLADIUMPERP"}
YEAR_MIN = 365.0 * 24.0 * 60.0


def _fee(px):
    return math.ceil(0.07 * px * (1.0 - px) * 100.0 - 1e-9) / 100.0


class PerpRef15mProbe(Strategy):
    NAME = "15M perp-ref probe"
    POD = "P6"
    CADENCE = "fast"
    THESIS = ("Probe only: prices a 15-minute platinum or palladium market from the perp index against its floor with a "
              "fixed 40% vol and takes the side that looks 5c cheap after the fee, 3 to 6 minutes before the close, "
              "one bet per event. The other side is the market's own quote, which follows the index inside about 90 "
              "seconds. Wrong if the result changes sign when the index is one tick older, which it does.")
    PARAMS = {"sigma": 0.40, "thr": 0.05, "min_left": 3.0, "max_left": 6.0, "usd": 50.0, "fill_frac": 0.5}

    # EVOLVE-BLOCK-START
    def on_tick(self, ctx):
        p = self.p
        for m in ctx.markets:
            perp = PERP.get(m.series)
            if not perp or not m.close:
                continue
            left = (m.close - ctx.now) / 60.0
            if not (p.min_left <= left < p.max_left):
                continue
            if ctx.pos(m.token("Y")) > 0 or ctx.pos(m.token("N")) > 0:
                continue
            q = ctx.perps.get(perp)
            floor = (m.strike or {}).get("floor") if isinstance(m.strike, dict) else getattr(m.strike, "floor", None)
            if q is None or not getattr(q, "ref", None) or not floor or m.ya is None or m.yb is None:
                continue
            p_yes = 0.5 * (1.0 + math.erf(math.log(q.ref * 1000.0 / floor) / (p.sigma * math.sqrt(left / YEAR_MIN)) / math.sqrt(2.0)))
            p_yes = min(0.999, max(0.001, p_yes))
            no_ask = round(1.0 - m.yb, 4)
            if p_yes - m.ya - _fee(m.ya) > p.thr:
                side, px, depth = "Y", m.ya, m.yas or 0.0
            elif (1.0 - p_yes) - no_ask - _fee(no_ask) > p.thr:
                side, px, depth = "N", no_ask, m.nas or m.ybs or 0.0
            else:
                continue
            qty = min(int(math.floor(p.usd / px)), int(math.floor(depth * p.fill_frac)))
            if qty >= 1:
                ctx.buy(m.token(side), qty, p_yes, limit=px, tag=f"ref probe {left:.1f}m")
    # EVOLVE-BLOCK-END
