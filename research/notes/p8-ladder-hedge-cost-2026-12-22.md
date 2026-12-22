# P8: can a ladder maker delta-hedge in the perps? Hedge fee against the rung's spread (2026-12-22, quant, read-only)

**Verdict.** No. At the paper broker's 12 bps per perp fill, one hedge fill on an at-the-money daily rung costs 2.2x to 8.7x the rung's half-spread (median per series), and a hedge round trip costs more than a full tick in 99.7% of rows. The mandate line "hedging ladder delta in the perps" cannot pay for itself on these ladders; an unhedged quote carries the full delta, so any maker edge has to be measured unhedged (and MAKER-803..806 plus the companion markout note measure it near zero or negative).

Reproduce: `python3 -I research/notes/p8-ladder-hedge-cost-2026-12-22.py` (output `...out.txt`, every number below is printed there). Reads `data/snaps` only. 362 series-frames: front daily event 3-30 h from close, perp open, ATM rung = two-sided `greater` rung whose YES mid is nearest 0.50 and within [0.2, 0.8], with both neighbours. Delta = central difference of the ladder's own mids (no model); notional = |delta| x the strike (underlying price; the perp `ref` is a per-contract price, my first run used it and understated the notional by 100-1000x, which I caught because gold's notional came out at $0.04 per contract and corrected before reporting).

| series | n | half-spread (c) | hedge fee per fill (c) | hedge / half-spread | delta notional ($/contract) |
|---|---|---|---|---|---|
| KXGOLDD | 64 | 0.50 | 4.38 | 8.68 | 36.5 |
| KXWTI | 57 | 1.00 | 3.15 | 5.05 | 26.2 |
| KXBRENTD | 59 | 1.50 | 3.08 | 2.24 | 25.7 |
| KXSILVERD | 74 | 1.00 | 2.37 | 2.33 | 19.8 |
| KXCOPPERD | 61 | 1.50 | 4.13 | 2.86 | 34.4 |
| KXNATGASD | 47 | 0.50 | 1.85 | 2.63 | 15.4 |

One hedge fill costs more than the whole half-spread in 96.1% of rows.

**Caveats.** (1) The 12 bps is the tier-0 taker rate [read: roles/_COMMON.md and config/fund.json doc]; that config text also quotes a 2 bps maker rate, but a daily-research reading says the paper broker is taker-only (engine/broker.py:219), which I did not verify. At 2 bps the ratios fall about 6x (gold 1.4, the rest 0.4-0.9), so a post-only hedge would not be ruled out; that needs the broker to support perp maker orders (see ops/requests/ENG-perp-maker.md). (2) Delta from 1c-quantised mids is noisy; medians damp that, not remove it. (3) Ladder snapshots, about 2.5 days, one regime. (4) Ignores the hedge's own spread (perp spreads are 1-10 bps, so it only makes hedging dearer) and rebalancing (more fills).
