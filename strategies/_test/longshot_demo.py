"""Test-only demo bot: buys NO on cheap longshots (not seated in the live fund)."""
from engine.sdk import Strategy


class LongshotDemo(Strategy):
    NAME = "Longshot demo"
    POD = "P1"
    THESIS = ("Longshots on Kalshi are overpriced (favourite-longshot bias), so NO on 3-12c YES markets earns the bias "
              "net of fees. Wrong if realised NO win rate is below the price-implied rate after 60 settled trades.")
    PARAMS = {"lo": 0.03, "hi": 0.12, "qty": 40}
    # EVOLVE-BLOCK-START
    def on_tick(self, ctx):
        for m in ctx.markets:
            if m.ya is None or not (self.p.lo <= m.ya <= self.p.hi) or m.na is None:
                continue
            if ctx.pos(m.token("N")) > 0:
                continue
            ctx.buy(m.token("N"), self.p.qty, fair=max(0.0, m.ya - 0.02), limit=m.na)
    # EVOLVE-BLOCK-END
