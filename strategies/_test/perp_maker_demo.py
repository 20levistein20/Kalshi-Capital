"""Test-only demo bot: rests one post-only bid on the WTI perp at the best bid (not seated in the live fund)."""
from engine.sdk import Strategy


class PerpMakerDemo(Strategy):
    NAME = "Perp maker demo"
    POD = "P2"
    THESIS = ("Quote the WTI perp at the best bid and collect the spread when a seller hits it. Wrong if the maker "
              "fills are net negative after fees over 50 fills.")
    PARAMS = {"qty": 50.0}
    CADENCE = "slow"
    # EVOLVE-BLOCK-START
    def on_tick(self, ctx):
        q = ctx.perp("KXWTIFUTURE")
        if not q or not q.open or not q.bid or ctx.perp_resting or ctx.perp_pos("KXWTIFUTURE"):
            return
        ctx.perp_quote("KXWTIFUTURE", self.p.qty, fair=q.bid * 1.002, limit=q.bid, tag="join bid")
    # EVOLVE-BLOCK-END
