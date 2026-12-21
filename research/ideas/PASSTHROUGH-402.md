---
id: PASSTHROUGH-402
title: AAA diesel daily/weekly ladders from smoothed diesel wholesale plus measured retail margin
family: passthrough
desk: P4
mandate: P4
author: "quant P4 (launch)"
status: seated
claimed_by: null
created: 2026-12-19
---

## Hypothesis
Pump diesel (AAA national) chases wholesale ULSD (KXDIESELFUTURE, $/gal) with a smoothing lag; the KXDIESELD/W ladders do not fully price a wholesale move the pump has not yet passed through.

## Mechanism (why the edge exists and who is on the other side)
Counterparty: retail ladder participants anchored on the posted diesel price. Retail diesel follows an exponentially smoothed wholesale (tau 6 days) plus a margin (about $1.7/gal: taxes, distribution), closing the gap at 8%/day up and 4%/day down. Same limit as gasoline: the market sees live AAA, the bot only the last settled print, so the shift filter requires a clear difference between our centre and the ladder's own centre.

## Markets and data
- KXDIESELD, KXDIESELW (exact series match), KXDIESELFUTURE perp bars; AAA level inferred from settled rungs and kept in ctx.memory like PASSTHROUGH-401 but with a different model form (EMA target, closed-form partial adjustment, margin as a median of print minus smoothed wholesale, hindcast error scaling).
- Clock: slow.

## Expected edge net of fees and spread, and capacity
Taker fee ceil(0.07*C*P*(1-P)); edge_min 0.08 after fee, ask in [0.20, 0.80], $400 per trade, 15% book cap. Books are the second most liquid (vol24 ~34-40k).

## Kill condition (pre-declared)
After 40 settled trades realised edge at fill below +1c/contract, or net P&L < 0 after 21 days; the bot self-disables if hindcast rmse > 0.06 $/gal.

## Backtests and variants
- Gate: SHIP (full run). The gate warns that it never traded in the three synthetic worlds: the sim has NO diesel ladders (only KXAAAGASD/W), so the bot returns early; this is expected and accepted for this strategy only. The diesel code path was exercised by a temporary copy re-pointed at the sim's gas ladders and RBOB perp (series and perp names substituted, margin prior 1.0): 14 days, 2 seeds, 51 and 43 fills, no errors (+5876 and +4876 on a $5000 rookie account; plumbing only, sim is not evidence). No other variants run.
- snaps: not run for diesel (ledger holds no diesel history). candles: skipped (no cached candles).

## Risks and failure modes
Same as PASSTHROUGH-401; plus the "RDIESEL" index contract is unverified (ULSD-type), so margin may jump on a roll; priors for margin/speeds are untested on live data.

## Sources
- research/notes/commodity-universe-2026-12-19.md: KXDIESELD/W/MON, AAA settlement, diesel retail about 5.0-5.1 vs perp 3.35.

## Mutant m1 (2026-12-20, Quant P4)
The parent bot never called ctx.watch, so ctx.settled (filled only for held, resting or watched markets) stayed empty and the model could not warm up. m1 watches the bracketing rungs of the nearest D/W events until they settle. One change; gate SHIP (--parent). Backtests are identical to the parent in all modes (snaps 0 fills: no AAA results in the ledger). Seated as a replacement (P4-03 gas, P4-04 diesel). Variants tried: none.

## Mutant m2 (2026-12-21, PM P4, weekly evolve W52) - SEATED as P4-05, replaces P4-04
Same one change as the gas m2 (PASSTHROUGH-401): the walk in `centre()` starts from the nearest-closing open KXDIESELD
ladder's 0.5 crossing (`ladder_anchor`, via `ladder_centre`), width 0.005, instead of the stale last settled print.
Gate SHIP with --parent the m1 file (similarity 0.967 to m1, 0.889 to the original); warning "never traded in three
synthetic worlds". risk_check: 0 rejects. Backtests: snaps 52 steps 0 fills; sim 2x480 steps 0 fills. No edge claimed.
IC: seat, as a replacement for P4-04 (two bots on one diesel book split it; m1's stale anchor is the worse one).
Pre-declared: idle-retire if 0 fills by day 5; before trusting it, check the margin learned from the first diesel prints
against the 1.70 prior. Variants tried: none.
