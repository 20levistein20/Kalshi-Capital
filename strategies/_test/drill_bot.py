"""Drill-only bot: buys a few YES contracts in liquid markets so liquidation has something to flatten."""
from engine.sdk import Strategy


class DrillBot(Strategy):
    NAME = "Drill bot"
    POD = "P1"
    THESIS = "Test fixture for the forced-loss drill; never seated in the live fund. Wrong if it is ever seated."
    PARAMS = {"n": 3, "qty": 10}

    # EVOLVE-BLOCK-START
    def on_tick(self, ctx):
        done = 0
        for m in sorted(ctx.markets, key=lambda m: m.id):
            if done >= self.p.n or m.ya is None or not (0.2 < m.ya < 0.8):
                continue
            if ctx.pos(m.token("Y")) == 0:
                ctx.buy(m.token("Y"), self.p.qty, fair=m.ya, limit=m.ya)
            done += 1
    # EVOLVE-BLOCK-END
