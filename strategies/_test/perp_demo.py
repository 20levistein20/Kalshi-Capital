"""Test-only demo bot: Brent-WTI spread z-score on the perps (not seated in the live fund)."""
from engine.sdk import Strategy, mean, stdev


class PerpSpreadDemo(Strategy):
    NAME = "Perp spread demo"
    POD = "P2"
    THESIS = ("Brent-WTI reverts to its recent mean; short the rich leg, long the cheap leg at |z| > 1.5 and exit at "
              "|z| < 0.3. Wrong if the spread trades are net negative after 40 round trips.")
    PARAMS = {"n": 24, "z_in": 1.5, "z_out": 0.3, "notional": 1500.0}
    CADENCE = "slow"
    # EVOLVE-BLOCK-START
    def on_tick(self, ctx):
        w, b = ctx.perp("KXWTIFUTURE"), ctx.perp("KXBRENTFUTURE")
        if not w or not b or not w.open or not b.open:
            return
        hw = dict(ctx.perp_hist("KXWTIFUTURE", res="bars", und=True))
        hb = dict(ctx.perp_hist("KXBRENTFUTURE", res="bars", und=True))
        ts = sorted(set(hw) & set(hb))[-self.p.n:]
        if len(ts) < 8:
            return
        sp = [hb[t] - hw[t] for t in ts]
        sd = stdev(sp)
        if sd <= 0:
            return
        z = (sp[-1] - mean(sp)) / sd
        qw = self.p.notional / ctx.perp_mid("KXWTIFUTURE")
        qb = self.p.notional / ctx.perp_mid("KXBRENTFUTURE")
        pos = ctx.perp_pos("KXBRENTFUTURE")
        if pos == 0 and z > self.p.z_in:
            ctx.perp_order("KXBRENTFUTURE", -qb, fair=ctx.perp_mid("KXBRENTFUTURE") * 0.999, tag="short rich")
            ctx.perp_order("KXWTIFUTURE", qw, fair=ctx.perp_mid("KXWTIFUTURE") * 1.001, tag="long cheap")
        elif pos == 0 and z < -self.p.z_in:
            ctx.perp_order("KXBRENTFUTURE", qb, fair=ctx.perp_mid("KXBRENTFUTURE") * 1.001, tag="long cheap")
            ctx.perp_order("KXWTIFUTURE", -qw, fair=ctx.perp_mid("KXWTIFUTURE") * 0.999, tag="short rich")
        elif pos != 0 and abs(z) < self.p.z_out:
            ctx.perp_close("KXBRENTFUTURE")
            ctx.perp_close("KXWTIFUTURE")
    # EVOLVE-BLOCK-END
