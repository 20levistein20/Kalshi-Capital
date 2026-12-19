# Committee memo: p6_altline_band_maker (SPORTS-003), 2026-12-01

Gate: SHIP, hash cf4bdccd1a6d46da matches. No warnings. Smoke: 5/26/24 maker fills, P&L -3.0/+12.7/-11.8, edge at fill 2.1-2.6c. Replay: 0 fills. Churn: fast -1.4 vs slow +0.6.

## Bull

KXNBASPREAD and KXNBATOTAL charge no maker fee (they are absent from config `maker_series`), and the thin rungs are wide. On TOR@HOU, most totals rungs are 3-4c wide with zero lifetime volume, and TOR9 traded 5.69 contracts. Quotes improve the market maker by one tick, so in the paper model they sit first in the queue. They stay inside the no-arbitrage band set by the same ladder and the moneyline (lines 128-138), and every quote is at least 1c from the interpolated fair. `fair` is P(YES) even on NO bids (line 230).

The guards follow SPORTS-003:
- quotes pulled on a 3c move in any rung's mid or a print through the level
- quotes pulled 15 minutes before tip
- a filled side is unwound before it is re-posted
- 10 contracts per rung
- $120 per game

Worked example, rung 237: the neighbours' mids are 0.125 and 0.075, so fair is 0.100 and the quotes are 0.09/0.11. That is 1c of edge per side, or 2c per round trip.

What has to be true: alt-line takers must be mostly uninformed retail buying a specific number, so the 30-minute markout plus the spread captured is at least +0.5c.

How fast the ledger shows it: the markout is measured per fill. Expect about 150 fills in 4-6 weeks at a few fills per game night, and a negative markout should show after about 50.

## Bear

**Adverse selection is only partly guarded.** Resting orders fill against prints before the strategy runs (engine/runner.py, process_resting before on_tick). So "pull on a print through our level" (lines 186-198) fires after the fill: it is a cool-down, not protection. A 3c anchor move is only seen on the next 2-minute tick.

**The edge is thin relative to the risk.** It is 1c against coin-flip inventory that is held to settlement once quotes are pulled before tip. The smoke world has no edge either, even though its prints are on random sides (engine/sim.py:262). Linear interpolation of a convex ladder biases fair by tenths of a cent.

**Bug.** The comment says `game_usd` is "cost of held + resting buys" (line 86), but `spent` sums only positions (lines 181-183). Up to 8 rungs × 10 contracts can rest beyond the $120 budget. **Fix:** after line 185, add `for o in ctx.resting: if o.side == "buy": spent[o.subj] = spent.get(o.subj, 0.0) + o.qty * o.limit`.

**Universe.** NHL and NCAA spread and total series are outside P6's priority universe, so their thin rungs are filtered out (engine/adapters/kalshi.py:273). In practice the bot quotes only NBA and NFL.

**Overlap and mandate.** p2_altline_band implements the same SPORTS-003 idea in P2, whose mandate is liquidity provision. Paper fills credit the same print to both pods, and P6's mandate is coherence, not quoting.

Committee view: SEAT AT REDUCED ALLOCATION ($5,000) — after the resting-exposure fix it is a bounded, band-confined maker whose markout kill reads quickly, but its 1c edge is unproven and it duplicates P2's bot, so coordinate with that pod's PM.
