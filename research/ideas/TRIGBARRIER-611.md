---
id: TRIGBARRIER-611
title: Metals path markets whose barrier has already been crossed (certain YES quoted below 1.00): buy YES, hold to settlement
family: barrier
desk: P6
mandate: P6
author: "quant P6 (bell B, 2026-12-25)"
status: seated
claimed_by: null
created: 2026-12-25
---

## Hypothesis
A Kalshi "will gold go below $K before Jan 1" market resolves YES if ANY one-minute Pyth close after the window
opens is below K. Once a close has been below K the contract is a certain YES whatever gold does next. Some of
these sit at 0.95 or lower with no ask because buyers on the NO side do not track the running minimum. Buy YES
only when the barrier is already crossed with a safe margin, hold to settlement (nothing to model: the outcome
is fixed by a rule, not by a forecast), no perp leg.

## Evidence (measured 2026-12-25 04:28Z, script research/notes/code/p6_triggered_barriers.py, note research/notes/p6-triggered-barriers-2026-12-25.md)
- KXGOLDLOWM-31DEC26 T3650 and T3800: rules (public get_market): any 1-minute close of Pyth gold strictly below K
  after 5:20 PM ET Dec 9 and before 12 AM ET Jan 1. Window start equals the snapshot `open` 1796854800.
- Gold has traded below both strikes inside the window: the perp's hourly closes are under 3650 on 12-16, 12-21,
  12-22 and 12-23, and KXGOLDD-26DEC2217 T3600 and T3650 are both FINALIZED `no` (Pyth close at 5 PM EST on 12-22
  at or below 3600), a primary-source check that needs no perp.
- Quotes (snapshot 12-25 04:00Z): T3650 YES bid 0.95 x 200, no ask; T3800 YES bid 0.95 x 200, no ask; T3600 YES
  bid 0.11 x 26, no ask (barrier crossed on the perp by 0.76%, 12-22 13:00Z close 3572.70; the finalized 12-22 5 PM
  daily brackets the Pyth close at or below 3600, strictly below not shown). Volume 24 h on T3650: 89.95 contracts.

## Mechanism (who is on the other side)
Retail NO buyers who read "will gold go below 3650?" at a 5c price and do not check that gold already closed at
3,573 to 3,600 in the window. Their NO buys hit the standing YES bid. A higher YES bid is a cheaper NO for them,
so a YES bid above 0.95 would be hit first. Nothing a model can add: this edge is a rules read.

## Why it may be nothing
No ask exists, so a taker cannot buy today. A post-only bid fills only if a NO buyer arrives. Capacity is the
daily NO flow (90 contracts a day on T3650) at 2 to 4c a contract: a few dollars a day. It will not move desk
rank. It is the one measured, rule-certain edge on this desk, not a growth engine.

## Kill condition (Wrong if)
Any market the bot bought as triggered settles NO, or the bot has no fill after 5 days with orders resting.

## Gate and backtest
Bot: `strategies/p6_metals/p6_triggered_barrier.py` (class TriggeredBarrier, CADENCE slow). Developer subagent run, 2026-12-24/25 data (newest ledger snapshot 12-25 04:00Z).

**Gate** `python3 scripts/admit.py strategies/p6_metals/p6_triggered_barrier.py`: **SHIP** on the first run (no REWORK). Only warning: "never traded in three synthetic worlds; confirm the entry conditions occur live" (the synthetic worlds have no metals path markets). Replay episodes: 0 fills everywhere, 0 errors. Wrote `research/gate/p6_triggered_barrier.json`.

**Backtest** `python3 scripts/backtest.py ...` (3 runs in total: the default and the 2 allowed `--params` variants; all recorded; none dropped):

| run | sim#0/#1 | snaps (244 steps, 5.2 d) | candles (715 steps) |
|---|---|---|---|
| default margin_pct 1.0 | fills 0, pnl 0.0, errors 0 | fills 0, pnl 0.0, dd 0.0, OOS half fills 0, errors 0 | fills 0, pnl 0.0, errors 0 |
| variant margin_pct 0.5 | fills 0, pnl 0.0 | fills 0, pnl 0.0, OOS fills 0 | fills 0, pnl 0.0 |
| variant margin_pct 2.0 | fills 0, pnl 0.0 | fills 0, pnl 0.0, OOS fills 0 | fills 0, pnl 0.0 |

All three runs: zero fills, zero P&L, no errors, no rejects. This is NOT evidence of edge or of no edge; it is the following mechanics:
- candles mode replays perps only (`markets: []`), so an event-contract bot cannot trade there: 0 fills by construction.
- snaps mode: the trigger fired (diagnostic copy, not committed): margin 1.0% and 2.0% flagged 3 gold LOWM markets (strikes 3650, 3750, 3800) on 92 of 244 ticks (135 market-ticks); margin 0.5% flagged a 4th (the 3600 strike) on 165 ticks (256 market-ticks). The bot rested post-only YES bids (e.g. 0.96 x 200 above a 0.95 x 200 bid), but the ledger holds **no trade prints** on any HIGHM/LOWM market (0 prints in 244 snapshots), and a maker order only fills on prints, so nothing could fill. There were no YES asks on the triggered strikes, so the taker leg never fired.
- Consequence: the backtester cannot test this strategy's fills; the first real evidence is the live paper ledger and the Dec 31 settlement.

**Observations from the ledger (data, read-only; not a backtest result)**
- The 3650 / 3750 / 3800 LOWM bids sat at 0.95 (200 lots), the 3750 bid flickered 0.95 <-> 0.79 (8 lots) while gold was ~3610-3630 (index ref), so the mispricing premise holds in the recorded data.
- The 3600 LOWM strike is the open question: rules (data/meta/rules.json) say "any one-minute closing price ... strictly below $3,600 after 5:20 PM ET Dec 9", the index ref snapshots were 3574.7 (12-22 13:08Z), 3590.9 and 3583.7 (below 3600), yet that market's bid was 0.35-0.5 on 12-22/23 and 0.09-0.16 on 12-24/25 (no ask). With margin_pct 1.0 the bot correctly skips it (lowest hourly perp close 3572.7 is only 0.76% under 3600); with 0.5 it would bid ~0.12 at fair 0.99. Either the quote is a stale low bid on a certain-YES market (more edge) or something about the resolution differs from the rules text (the bot would lose). Unverified until settlement; this is why margin_pct 1.0 is the default and 0.5 is the band floor.
- Design note: bid = min(fair - 0.02, best_bid + 0.01) steps 1c over the best bid, so a strike whose best bid is 0.11 gets a 0.12 order and will rarely fill; a trader may prefer a larger step (not tested here: variants limited to margin_pct).
