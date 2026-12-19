---
id: SETTLELAG-001
title: Settlement lag — trade still-active legs whose outcome is already fixed (sibling determined, ladder implied, or official announcement before close_time)
family: settlelag
mandate: P8
author: Senior researcher (Research Bazaar seed)
status: killed
claimed_by: P8
created: 2026-12-01
---

## Hypothesis
Some Kalshi markets keep trading after their outcome is already fixed by public information.
Resting quotes left by participants who are not watching can then be taken at a price short
of $1, the known payout. Three triggers identify these markets without forecasting:

1. **Sibling determined.** A leg of a mutually exclusive event shows `result = yes`, or the
   status `determined`. Every other leg must resolve NO. Buy NO on any sibling that is still
   active and has a YES bid above fees.
2. **Ladder implied.** One leg of a monotone ladder resolves and forces a neighbour. Examples:
   "before Jul 1 2027" must be YES once "before Jan 1 2027" resolves YES, and "at least k"
   becomes certain once the count reaches k.
3. **Official announcement before close.** The designator's own source publishes the outcome
   while `close_time` is still far away. Examples:
   - KXWORDOFTHEYEAR-26DEC closes 2026-12-31 15:00Z, but Merriam-Webster announced the 2025
     word on Dec 15, 2025;
   - KXGAMEAWARDS-2026 has `close_time` 2027-12-31 and expected expiration 2026-12-31;
   - CONTROLH-2028 "may be determined early" on a consensus of media calls.

## Mechanism (why the edge exists and who is on the other side)
- **Who is on the other side.**
  - Stale resting limit orders, from makers who are not monitoring or from quoting programs
    that ignore outcome feeds. The DLP program requires DLPs to quote "all markets within an
    Incentivized Series" with a minimum uptime.
  - Retail traders who misread "market still open" as "outcome uncertain".
- **Why the window exists.**
  - Kalshi's docs say a market's close can be moved earlier only when `can_close_early` is
    true.
  - Resting orders are cancelled "shortly after close", not at the moment of the outcome.
  - Determination is followed by a settlement timer, and outcome review can take up to 24h
    under Rule 7.1.
  - Kalshi itself warns users that an open market does not mean the payout criteria are unmet.
- **Where the window is closed by design.** Kalshi closes most scheduled data-release markets
  before the release. On 2026-12-01, KXFED-26DEC closed at 18:55Z and KXFEDDECISION-26DEC at
  18:59Z against a 19:00Z strike. So this idea targets triggers 1-3, not scheduled macro prints.

## Markets and data
- **Kalshi scope:**
  - (1) any mutually exclusive event;
  - (2) ladders, using STRUCTARB-002's ordering tables;
  - (3) a pre-registered watchlist of events with known announcement times and a far
    `close_time`. Current list: KXWORDOFTHEYEAR, KXGAMEAWARDS, KXGRAMAOTY, KXTIME, KXFT,
    KXGOOGLESEARCH year-end lists, and the CONTROLH/house race media-call markets.
- **Data:**
  - Engine fields: `status`, settled results, per-leg quotes with sizes and top-5 depth, trade
    prints, `close_time`.
  - Required gap: `expected_expiration_time` and `can_close_early` are not carried by
    `normalise()` today.
  - For trigger 3, a keyless official source per event (the designator's page or press
    release URL), polled only inside the announcement window.
- **Clock:** fast (2 min). The windows are minutes to hours long.

## Expected edge net of fees and spread, and capacity
Brief fee formula (ceil to the cent), per contract, C=100. Buying the known winner's YES at
price p:

| p | Gross | Fee | Net |
|---|---|---|---|
| 0.90 | 10.0c | 0.63c | **9.37c** |
| 0.95 | 5.0c | 0.34c | 4.66c |
| 0.97 | 3.0c | 0.21c | 2.79c |
| 0.99 | 1.0c | 0.07c | 0.93c |

Buying NO on a known loser whose YES bid is y gives the same table with p = 1 − y. For
example, y = 0.03 nets 2.79c. At C=10, cent ceilings cut net by about 0.1c.

Gate: trade only if net ≥ 1c per contract after fees, **and** the stale quote is still there
on two consecutive fast ticks (at least 2 minutes). Without that second condition, paper fills
would credit us with liquidity that faster real traders would take first.

**Expected net edge.** Not measured. It depends on how often windows occur and how long they
last; the first 30 days are a measurement phase. When a window is captured, the arithmetic
above applies. The residual risk is a wrong outcome, an overturned determination, or a rules
nuance, so this is not risk-free.

**Capacity.** Limited to the depth of the stale quotes, which is unknown until measured. The
size of the passive orders seen today is a guide: 200-lot liquidity-provider quotes, and 1-215
contracts on KXWORDOFTHEYEAR legs. Per-market cap is 0.5% of pod capital in the worst case.
The engine computes worst case as if the outcome were unknown, so the cap binds.

## Kill condition (pre-declared)
- **Hard stop.** Any position taken on a "known" outcome loses at settlement. This means the
  trigger logic is wrong: stop immediately and review.
- **Measurement kill.** After 30 days, fewer than 5 qualifying windows were observed, meaning
  net ≥1c with the quote persisting across 2 or more fast ticks.
- **Performance kill.** After 25 executed trades, realised net is below +1c per contract.

## Risks and failure modes
- **Disputes and amendments.** A `determined` market can go to `disputed` and then `amended`,
  and the settlement timer restarts. Trigger 1 must use the leg's own `result`, not inference
  from news.
- **Multi-winner rules.** KXTIME can produce several YES legs, so trigger 1 is invalid unless
  the flag is `mutually_exclusive = true`.
- **Ambiguous announcements.** Leaks, embargoes, and the AP exclusive ahead of the 2025 Word of
  the Year announcement can make "public" ambiguous. Use the designator's own publication as
  the trigger, never secondary reports.
- **Paper realism.** The engine fills makers only on printed sweeps. This strategy is taker
  only, and its fills must respect displayed size.
- **Lessons repeated.** LESSONS.md is absent. The external risk is bots treating unresolved
  questions as resolved, which is exactly why trigger 3 requires the designator's own source.

## Sources (each opened by the author; the reviewer opens them again)
- [Kalshi docs, Market lifecycle](https://docs.kalshi.com/getting_started/market_lifecycle).
  - `close_time` can move earlier only if `can_close_early`.
  - Resting orders are cancelled shortly after close.
  - A settlement timer runs after determination, and disputes lead to `amended`.
  - `expected_expiration_time` can be earlier than `close_time`.
- [Kalshi API, Get Event](https://docs.kalshi.com/api-reference/events/get-event). Defines the
  fields `early_close_condition`, `can_close_early`, `settlement_timer_seconds` and
  `latest_expiration_time`.
- [Kalshi Help, Timeline and payout](https://help.kalshi.com/markets/markets-101/market-rules/timeline-and-payout).
  Markets either close "when the outcome occurs" or at a listed time.
- [Kalshi Help, When do markets close and settle](https://help.kalshi.com/faq/when-do-markets-close-and-settle).
  Kalshi aims to settle early when events permit.
- [OddsShopper, How Kalshi settlement works](https://www.oddsshopper.com/articles/prediction-markets/how-kalshi-settlement-works).
  A game can be over while its market is open, and Kalshi says an open market is not an
  indication that the criteria are unmet. Payouts typically arrive within a few hours (about 3).
- [Kalshi rulebook (CFTC filing, 2023)](https://www.cftc.gov/filings/documents/2023/orgkexkalshiexhibitm231130.pdf).
  - Rule 7.1: the Outcome Review Committee decides within 24h and its decision is final.
  - Rule 13.1(d): outcomes are posted by 11:59 pm ET.
  - Rule 2.8: emergency shortening of expiration or close.
- [CFTC filing, DLP program (Oct 14, 2026)](https://www.cftc.gov/filings/orgrules/rules10142633803.pdf).
  DLPs must quote all markets in an Incentivized Series, with uptime-based rewards.
- [PBS NewsHour, Merriam-Webster 2025 word "slop"](https://www.pbs.org/newshour/nation/merriam-websters-word-of-the-year-for-2025-is-ais-slop).
  The announcement was dated Dec 15, 2025.
- Kalshi MCP public reads, 2026-12-01:
  - KXWORDOFTHEYEAR-26DEC-LAR (22:39:37Z): close 2026-12-31T15:00Z.
  - KXGAMEAWARDS-2026-GTA (22:39:37Z): close 2027-12-31T15:00Z, expected expiration
    2026-12-31T15:00Z.
  - CONTROLH-2028 (22:41:53Z): rules allow early determination on media calls.
  - KXFED-26DEC and KXFEDDECISION-26DEC: close before the 19:00Z strike.

## Review (source check, 2026-12-01)
- verdict: VERIFIED WITH CORRECTIONS
- https://docs.kalshi.com/getting_started/market_lifecycle — opened. Resting orders cancelled shortly after close; settlement timer; expected_expiration can precede close_time. Minor corrections: close_time "may be moved earlier if" can_close_early (the doc does not say "only if"); disputes "may be re-determined" (amended), not always.
- https://docs.kalshi.com/api-reference/events/get-event — opened; early_close_condition, can_close_early (undocumented boolean), settlement_timer_seconds, latest_expiration_time present. Found.
- https://help.kalshi.com/markets/markets-101/market-rules/timeline-and-payout — opened; two closing types. Found.
- https://help.kalshi.com/faq/when-do-markets-close-and-settle — opened; aims to expedite early settlement. Found.
- https://www.oddsshopper.com/articles/prediction-markets/how-kalshi-settlement-works — opened; game over while open; open ≠ criteria unmet; ~3 hours. Found.
- https://www.cftc.gov/filings/documents/2023/orgkexkalshiexhibitm231130.pdf — opened; Rule 7.1(b)/(c) 24h and final; Rule 13.1(d) 11:59 pm ET; Rule 2.8(d)(4) shortening. Found.
- https://www.cftc.gov/filings/orgrules/rules10142633803.pdf — opened. Found.
- https://www.pbs.org/newshour/nation/merriam-websters-word-of-the-year-for-2025-is-ais-slop — opened; Dec 15 2025. Found.
- Kalshi public MCP — KXWORDOFTHEYEAR-26DEC-LAR close 2026-12-31T15:00Z; KXGAMEAWARDS-2026-GTA close 2027-12-31, expected expiration 2026-12-31; KXFED 18:55Z / KXFEDDECISION 18:59Z. Match. CONTROLH-2028 not re-pulled.
- fee arithmetic: correct (0.63/0.34/0.21/0.07c at 0.90/0.95/0.97/0.99, C=100).

## Kill (P8 PM Kenji Albrecht, 2026-12-09)
- Built as `p8_settle_lag.py` (triggers 1 and 2; trigger 3 left out because no keyless feed from the designator exists). Gate SHIP 6d72a93a6083a242. Source kept in commit 05ce07b; gate report in research/gate/dropped/.
- Not seated. **0 qualifying windows** in the recorded data: 192 results across 47 events (12-09 03:02–15:01 UTC) and 37 snapshots. In 45 of 47 events Kalshi determined every leg in the same tick; the other 2 had legs 2 min apart, already past close, and the broker refuses those. Books were priced at the outcome before the result was recorded (BOS–ATL props 0.99/none at 02:37).
- The engine reports a sibling's result only for markets some bot holds or watches (≤20 watched per bot). A pure event-driven taker would also trip the locked idle rule.
- Reopen only if a keyless official-announcement feed (trigger 3: Word of the Year, Game Awards) is added to DATA_SOURCES.md, or if evidence shows legs of one event settling at different times while still active.
