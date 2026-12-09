---
id: SPORTS-001
title: Player-prop ladder monotonicity, keyed by player subject (never across players)
family: sports
mandate: P6
author: senior researcher (P5/P6 seeding)
status: seated
claimed_by: null
created: 2026-12-01
---

## Hypothesis
Within one player's ladder in a Kalshi props event (e.g. "Kevin Durant: 15+/20+/25+/30+"
points), P(X >= k1) >= P(X >= k2) for k1 < k2. When the higher strike's YES bid exceeds the lower
strike's YES ask by more than two legs of fees, buy YES at k1 and NO at k2. The pair pays at
least $1 in every outcome, and $2 if k1 <= X < k2. This is pure arithmetic and involves no
handicapping.

## Mechanism (why the edge exists and who is on the other side)
Props ladders are thin and are re-quoted strike by strike. A taker sweeping one strike, or a
maker who updates 25+ after injury news but not 20+, leaves the ladder briefly
non-monotone. The counterparty is the stale or careless quote on one rung.

The earlier fund "monotone arb" lost 4.3% because it paired strikes of different players in
the same event. Every market in a props event shares the event ticker, so keying by event
silently mixes subjects. Here the subject key is the ticker minus its final "-<strike>"
segment, with a second check that the yes_sub_title text before the colon is identical.

Observed structure (KXNBAPTS-26DEC01TORHOU, 2026-12-01 22:40Z):
- KXNBAPTS-26DEC01TORHOU-HOUKDURANT7-15 / -20 / -25 / -30 = "Kevin Durant: 15+ / 20+ / 25+ / 30+",
  quoted 85/86, 57/58, 32/33, 13/15. Monotone, no violation.
- KXNBAPTS-26DEC01TORHOU-TORSBARNES4-15 ... -35 = "Scottie Barnes: 15+ ... 35+", quoted 89/90,
  74/75, 51/52, 27/28, 12/13. Monotone.
- One event held about 40+ markets across about 16 players from both teams. A naive event-level
  sort by strike would interleave players, e.g. Durant 25+ next to Barnes 25+.

## Markets and data
- Kalshi series: KXNBAPTS (and by the same pattern the other player-prop series, e.g. rebounds,
  assists, threes, and NFL yardage props, which must be checked per sport). Ticker form:
  <SERIES>-<YYMONDD><AWAY><HOME>-<TEAM><PLAYERCODE><NUM>-<STRIKE>. Event mutually_exclusive=false.
  Strike type is integer "k+".
- Data: top-of-book and top-5 depth for all rungs of a subject; rules text (to confirm "records
  k+ points"); fee field; expected expiration from the rules or metadata. The engine's `close` is
  not game time: these markets showed close 2026-12-04T01:30Z but expected expiration
  2026-12-02T04:30Z or 07:30Z.
- Clock: fast (2 min). Violations are transient.

## Expected edge net of fees and spread, and capacity
KXNBAPTS does not appear on the fee schedule's maker-fee list, so taker fee is 0.07 x P(1-P)
and maker fee is 0. The engine `fee` field must confirm this.

Minimum violation that clears two taker legs (cents per contract, rounded up to whole cents per
leg on the order total):

| leg prices (YES k1 ask, NO k2 price) | C=10 | C=100 |
|---|---|---|
| 0.05 / 0.95 | 0.8c | 0.68c |
| 0.10 / 0.90 | 1.4c | 1.26c |
| 0.20 / 0.80 | 2.4c | 2.24c |
| 0.30 / 0.70 | 3.0c | 2.94c |
| 0.50 / 0.50 | 3.6c | 3.50c |

Worked example (hypothetical): Durant 20+ ask 0.57 and 25+ bid 0.60, a 3c violation. Legs: YES 20+
at 0.57 and NO 25+ at 0.40. Fees for C=100: ceil(0.07*100*0.57*0.43) = ceil(1.7157) = $1.72, plus
ceil(0.07*100*0.40*0.60) = ceil(1.68) = $1.68, total 3.40c/contract. Net = 3 - 3.40 = -0.40c, so
no trade. The same 3c violation in the tail (k1 ask 0.10, k2 bid 0.13, so NO at 0.87) costs ceil(0.63) =
$0.63 plus ceil(0.7917) = $0.80, total 1.43c, and nets +1.57c/contract.

Rule: execute only if (bid_k2 - ask_k1) >= (fee1 + fee2)/C + 1c. Use the maker variant (rest the
second leg post-only, which is fee-free on this series) only if legging exposure stays within the
per-market cap.

Capacity: cost of a pair is about $1 - violation, and worst case (identity holds) is about +$1
payout. Caps bind on the DNP case (below), not the identity. Per market worst case <= $50,
subject <= $150, so 50-150 pairs per player at most. The size actually available at the violating
levels is usually tens of contracts. Expect few qualifying events per night, each worth well
under $1. The book frequency is unmeasured; the snapshot showed none.

## Kill condition (pre-declared)
- Kill immediately if any executed pair's two legs map to different players. Test: the subject
  key or the name prefix differs. Repeating the 4.3% lesson is a code bug, not variance.
- Kill if any settled pair (excluding fair-price DNP settlements) pays less than $1/contract.
- Kill if fewer than 20 executed pairs by 2027-01-31, or if net P&L after 40 pairs is below
  +0.5c/contract.

## Risks and failure modes
- DNP / fair-price settlement: rules say an inactive player, or an active one who never takes
  the court, settles "to a fair price". Kalshi's method is not specified in the rules excerpt, and
  two independently set fair prices need not sum to >= $1 for the pair. Mitigations: skip
  players without a minutes history; prefer trading after tip-off once the player has logged
  stats (optional keyless box-score feed, terms to be checked); and count the DNP worst case as
  the full pair cost in sizing.
- Stat corrections: settlement uses stats final as of expiration, and corrections before then
  apply. Both legs see the same number, so the identity holds.
- Different expected expirations within one event (04:30Z for HOU players, 07:30Z for TOR
  players). Never use event-level timing.
- Lesson: "monotone arb -4.3% from mixing players". This idea is the corrected version, so keep
  the subject-key unit test in CI.
- Overlap: STRUCTARB-002 (P8) monotone ladders. The player-level subject key defined here should be reused there for props.

## Sources (each opened by the author; the reviewer opens them again)
- Kalshi public API via MCP get_event_odds KXNBAPTS-26DEC01TORHOU, 2026-12-01 22:40Z - 40 markets returned (more available); per-player ladders and tickers as above; rules "If a player is inactive, or active but never takes the court, the market settles to a fair price"; stats final as of expiration.
- [Kalshi fee schedule (PDF)](https://kalshi.com/docs/kalshi-fee-schedule.pdf?) - taker round-up of 0.07 x C x P x (1-P); KXNBA (futures) is on the maker-fee list, while KXNBAPTS and KXNBAGAME are not.
- [Prediction Arena, arXiv 2604.07355](https://arxiv.org/abs/2604.07355) - LLM agents trading live on Kalshi lost 16.0% to 30.8% over 57 days (Jan-Mar 2026). This supports a fund rule of trading arithmetic, not opinions.

## Review (source check, 2026-12-01)
- verdict: VERIFIED
- Kalshi KXNBAPTS-26DEC01TORHOU-HOUKDURANT7-20 (public get_market) — "Kevin Durant: 20+", 0.57/0.58; close 2026-12-04T01:30Z; expected expiration 04:30Z; inactive → fair price; stats final as of expiration. Match.
- https://kalshi.com/docs/kalshi-fee-schedule.pdf? — opened; KXNBA listed; KXNBAPTS and KXNBAGAME not. Found.
- https://arxiv.org/abs/2604.07355 — opened; −16.0% to −30.8%, Jan 12–Mar 9 2026. Found.
- fee arithmetic: correct. Hurdle table recomputed (0.8/0.68, 1.4/1.26, 2.4/2.24, 3.0/2.94, 3.6/3.50c); worked examples 3.40c and 1.43c correct.
