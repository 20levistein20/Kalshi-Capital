---
id: SETTLELAG-008
title: NBA single-game player props after the final buzzer. Kalshi closes the game-winner market first and the prop batch 10-26 min later; in 7 of 13 archived games the certain side was still offered at ≤ 0.98 (mostly 0.94-0.98) inside that gap. Measured from the archive, net of fees; survival time and a box-score feed are still missing, so shadow-measure before any build
family: settlelag
mandate: P8, P6
author: "researcher (research_daily 2026-12-15 bell A)"
status: claimed
claimed_by: P8
created: 2026-12-15
---

## Verdict first
Every earlier settlelag file found the decided side already at the outcome: 001 (siblings), 004 (awards),
005 (BTC touches), 007 (NFL clinch), and the P8 decided-census (season counters). **NBA single-game player
props are the first class where the archive shows otherwise.**
- **The gap is real.** Kalshi closes the KXNBAGAME winner market minutes after the game ends. It closes the
  player props of that game in a batch **10-26 min later**:
  - BOS@ATL Dec 8: game closed 02:30:16Z, props 02:39:54-02:54:24Z;
  - IND@WAS Dec 10: game 02:25:56Z, props 02:44:25-02:51:56Z;
  - DET@IND Dec 13: game 00:31:53Z, props 00:51:24-00:51:56Z;
  - DET@PHI Dec 10: game 02:15:55Z, prop 02:32:19Z.
- **The gap is not empty.** 21 NBA games closed inside unbroken archive coverage. 13 of them had props in a
  slow-tick snapshot taken after the game market had closed, 1,221 rows in all.
  - I scored every binary candidate side against Kalshi's own `result`. **18 sides in 7 of those 13 games
    offered the side that settled at ≤ 0.98, with ≥ 10 contracts**: 10,919 contracts, a net-of-fee pool of
    **$373.10**, or **$155.29** at a 515-contract per-market cap.
  - The per-side median net is **+3.7¢/contract**, and the contract-weighted mean is **+3.4¢** (373.10 / 10,919). Most of it is 0.94-0.98 asks. There are three big outliers: 0.83, 0.58
    and 0.49.
- **What is not measured.** Each game has only one look (snapshots are about 30 min apart). So how long a
  residual survives, whether the snapshot summary quote matched depth, and whether a 2-min taker would have
  been first are all **unknown**.
- **There is also no fact feed.** The engine has no box-score source, and a trading bot needs one; reading
  the residual off Kalshi's own book is not a fact.

**Recommendation:** a no-order shadow logger against the kill rule below, plus an Engineering probe of a
keyless NBA box-score feed. No trading bot until both pass.

## Hypothesis
After an NBA game ends, the player-prop markets keep trading until Kalshi's batch close (`cce` = 1, with
`exp` ≈ scheduled start + 3 h). The props here are KXNBAPTS, KXNBAREB, KXNBAAST, KXNBA3PT, KXNBABLK, KXNBASTL
and KXNBA2D: binary, "player records N+ stat in the game".
- **Why the outcome is fixed.** The final box score fixes every one of these. The rules say "Statistics are
  considered final as of Expiration" (read on every get_market below).
- **What is left in the book.** In that gap some books still rest bids that, taken, give the certain side at
  ≤ 0.98:
  - typically a 0.02-0.06 NO bid on a prop that just went YES, which we take by buying YES at 0.94-0.98;
  - less often a mid-book bid left over from in-game trading (0.42-0.80).
- **The trade.** A taker who knows the final stat line buys the certain side at ≤ 0.97 after the game ends
  and holds 10-25 min to Kalshi's result.

## Mechanism (why the edge exists and who is on the other side)
- **Who is on the other side, part 1: standing extreme bids.** The surviving size sits at 1-6c on the losing
  side, in round lots that recur across players and games: 941, 1,089, 1,100, 1,497 and 5,007 contracts.
  - The same 1,500-ish sizes sit on dead legs elsewhere in the archive, for example
    KXNBAREB-26DEC13BOSBKN-BOSMROBINSON4-8 with a 0.03 ask ×1,501.
  - This looks like a ladder quoter that rests cheap bids on both sides of many props and does not pull at
    the buzzer (compare the DLP "quote all markets in an Incentivized Series" duty cited in SETTLELAG-001).
  - These bids lose 2-6c a contract to whoever takes them post-game. That is cheap insurance for the quoter
    and free money for the taker.
- **Who is on the other side, part 2: stale mid-book bids.** Three residuals were large:
  - KXNBAAST INDWAS Nembhard 4+: YES ask 0.83, settled YES;
  - KXNBAREB BOSATL J. Johnson 8+: YES bid 0.42, settled NO;
  - KXNBAREB DETIND Siakam 6+: YES bid 0.51, settled NO.
  
  These are in-game bids nobody cancelled, on stats that were still live in the final minutes (Nesmith 6+ was
  0.13/0.19 at the 00:07Z snap before the game closed).
- **Why the window exists.** Kalshi closes props in a batch after the game market, not at the buzzer. Most
  retail flow follows the game line, and the post-game audience is small.
- **Why it might not be ours.**
  - `last` equals the residual ask on most rows (0.94, 0.95, 0.96, 0.97). So someone is already buying at
    exactly those prices after the decision, and we see only what is left over.
  - vol24 jumps at the deciding moment: LAL Thybulle REB 6+ went from 163 to 5,967 between 05:30Z and
    06:00Z; Nesmith from 437 to 765. Fast takers exist.

## Markets and data
- **Series in scope.**
  - KXNBAPTS, KXNBAREB, KXNBAAST and KXNBA3PT. These are P6 priority series in `config/fund.json`
    `universe.series_by_pod`, so the engine fetches them every full scan regardless of spread or vol24.
  - KXNBABLK, KXNBASTL and KXNBA2D, which enter only through the close-time windows (vol24 ≥ 25 and
    spread ≤ 0.25).
- **Excluded:**
  - `*PROT` (protected: settles at the pre-game "fair price" on non-participation, e.g.
    KXNFLRECYDSPROT-26DEC13BUFGB-GBTKRAFT85-80 settled `scalar`);
  - `KXNBAESCALATOR*` (scalar payout on a cubic points schedule, `result` = scalar);
  - NFL. NFL props stay open longer: KXNFL1HTD-26DEC13TENDET closed at 22:45:55Z against a game close of
    21:03:42Z. But the archive shows the winner side bid at 0.75-0.98 with **no ask**, so there is nothing to
    buy. That is the 006/census pattern again.
  - NHL props: 4 post-close sides were not verified.
- **Fee type.** The snapshot `fee` field for KXNBAREB is `["k", 1.0, 0]` (multiplier 1.0, no maker fee).
- **Trigger, not yet available.**
  - The trigger has to be the final box score. Kalshi lists the settlement sources as "the Governing League
    (https://www.nba.com)" and "ESPN (https://www.espn.com)" (get_event_odds KXNBAGAME-26DEC14TORCHA,
    00:18:23Z).
  - `engine/adapters/ext.py` and DATA_SOURCES.md have no sports feed.
  - A public package (packagist corbpie/nbalive) lists `cdn.nba.com` for live box scores and documents no key.
    **I did not open that endpoint** (the session proxy blocks site.api.espn.com and the NBA hosts). Engineering
    must probe it and add it to DATA_SOURCES.md before any trading bot exists.
- **What the engine records.**
  - Slow-tick snapshots every ~30 min. The archive runs 209 frames from 12-09 01:36Z to 12-14 23:51Z, with a
    37.3 h outage after 12-11 16:41Z.
  - Each frame keeps only active markets with `close` > now and vol24 > 0.
  - Fast ticks (every 2 min) re-quote the whole universe summary by ticker (`fetch_light`), but are not
    archived. Depth (`lv`) is kept only for markets held or watched (≤ 20 per bot). The recorder's 150-market
    tape had **no** print on any of the 18 residual markets.
  - So the post-close window is visible **once per game at most**, 3-8 min after the game closed in the cases
    timed: 02:37:54Z (BOSATL), 02:29:15Z (INDWAS), 00:37:35Z (DETIND).
- **Clock:** fast (2 min). The window is 10-26 min long.
- **Live check (2026-12-15 00:18:23Z).**
  - KXNBAREB-26DEC14TORCHA-CHAMDIABATE14-10 is in play: 0.62/0.63, sizes 436/345, close_time 2026-12-17
    00:00Z, exp 2026-12-15 03:00Z. Its orderbook (10 levels per side) holds NO bids 0.17-0.35 (0.35 × 940)
    and YES bids 0.42-0.63.
  - KXNBAGAME-26DEC14TORCHA-TOR is at 0.51/0.52. Tonight's 11 games carry 30-48 KXNBAREB markets each in the
    12-14 23:51Z frame.
- **Measurement scripts** (scratchpad, not the repo): `/tmp/claude-0/-home-claude-kalshi-capital/c6be301d-c621-52da-91b3-21b5307561e4/scratchpad/settlelag/`
  - `load.py`, `gaps.py` and `postgame.py`: find the post-close rows;
  - `pool.py`: candidate sides;
  - `verified.py`: scoring against Kalshi results;
  - `ep.py`: episode search.

### Measurement (archive, 2026-12-09 → 12-14)
- **Rule.** I counted a row when four things held:
  1. it is a prop of a game whose KXNBAGAME market had already left the snapshot (Kalshi closed it);
  2. the next frame came within 40 min;
  3. the prop was still `active`;
  4. a side was offered at 0.02-0.98 with ≥ 10 contracts.
  
  That side was then scored against Kalshi's `result` from get_market (15 settled NBA props and 3 NFL
  markets).
- **Counts.**
  - 120 binary candidate sides.
  - **18 verified residuals.**
  - 25 where the cheap side was the losing side. Most of these are leftover YES bids on the winner, e.g.
    Embiid REB 8+ at a 0.65 bid ×1,481, settled YES. Taking that bid means buying NO at 0.35, which loses.
  - 77 unverified, not counted. 73 are priced below 0.50: dead-side quotes at ≤ 0.10, or leftover bids on
    the winner. Of the 13 sub-0.50 sides I did check, 12 lost (e.g. Harper 0.02, Adebayo 0.11, TB D/ST 0.12,
    Goff-NO 0.10, Bridges-NO 0.20, Embiid-NO 0.35) and 1 won (Siakam NO @0.49). The other 4 unverified sides
    are ≥ 0.50: 3 NHL WSH@SEA and NOP Williamson PRA-30 NO @0.98 ×28.

| Market (snapshot UTC) | Side @ price × size | Result | Fee (¢, one order) | Net ¢/ct | Net $ | at 515 cap $ |
|---|---|---|---|---|---|---|
| KXNBAREB-26DEC13DETIND-INDANESMITH23-6 (12-14 00:37) | YES @0.97 × 5,007 | yes | 1,020 | 2.80 | 140.01 | 14.40 |
| KXNBAREB-26DEC08BOSATL-BOSPPRITCHARD11-2 (12-09 02:37) | YES @0.94 × 1,089 | yes | 430 | 5.61 | 61.04 | 28.86 |
| KXNBAREB-26DEC10INDWAS-WASADYBANTSA4-10 (12-11 02:29) | YES @0.97 × 1,497 | yes | 305 | 2.80 | 41.86 | 14.40 |
| KXNBAREB-26DEC10UTALAL-LALMTHYBULLE26-6 (12-11 06:00) | YES @0.96 × 1,100 | yes | 296 | 3.73 | 41.04 | 19.21 |
| KXNBABLK-26DEC08SASMEM-SASVWEMBANYAMA1-3 (12-09 05:40) | YES @0.95 × 575 | yes | 192 | 4.67 | 26.83 | 24.03 |
| KXNBAREB-26DEC08BOSATL-ATLCKISPERT24-8 (12-09 02:37) | YES @0.98 × 941 | yes | 130 | 1.86 | 17.52 | 9.59 |
| KXNBAREB-26DEC08BOSATL-ATLJJOHNSON1-8 (12-09 02:37) | NO @0.58 × 32 | no | 55 | 40.28 | 12.89 | 12.89 |
| KXNBAAST-26DEC10INDWAS-INDANEMBHARD2-4 (12-11 02:29) | YES @0.83 × 69 | yes | 69 | 16.00 | 11.04 | 11.04 |
| KXNBAREB-26DEC13DETIND-INDPSIAKAM43-6 (12-14 00:37) | NO @0.49 × 10 | no | 18 | 49.20 | 4.92 | 4.92 |
| KXNBAAST-26DEC08BOSATL-BOSPPRITCHARD11-6 (12-09 02:37) | NO @0.97 × 150 | no | 31 | 2.79 | 4.19 | 4.19 |
| KXNBAREB-26DEC08BOSATL-BOSJTATUM0-10 | YES @0.96 × 69 | yes | 19 | 3.72 | 2.57 | 2.57 |
| KXNBAAST-26DEC13NOPSAC-NOPZWILLIAMSON1-4 (12-14 04:41) | NO @0.98 × 134 | no | 19 | 1.86 | 2.49 | 2.49 |
| KXNBAREB-26DEC13DETIND-INDIZUBAC40-16 | YES @0.93 × 30 | yes | 14 | 6.53 | 1.96 | 1.96 |
| KXNBA2D-26DEC08BOSATL-BOSJTATUM0 | YES @0.98 × 95 | yes | 14 | 1.85 | 1.76 | 1.76 |
| KXNBASTL-26DEC08BOSATL-BOSPGEORGE13-3 | YES @0.98 × 69 | yes | 10 | 1.86 | 1.28 | 1.28 |
| KXNBAREB-26DEC08BOSATL-ATLOOKONGWU17-14 | YES @0.95 × 15 | yes | 5 | 4.67 | 0.70 | 0.70 |
| KXNBAREB-26DEC13DETIND-DETATHOMPSON9-8 | YES @0.96 × 17 | yes | 5 | 3.71 | 0.63 | 0.63 |
| KXNBAREB-26DEC10CLEMIA-MIABPORTIS95-6 (12-11 03:00) | NO @0.98 × 20 | no | 3 | 1.85 | 0.37 | 0.37 |
| **Total (18 sides, 7 games)** | | | | | **373.10** | **155.29** |

- **Concentration.** The top 3 rows are 65% of the uncapped pool (243.0 / 373.1); at the cap, the top 3 are
  46% (72.1 / 155.3).
- **Games with no verified residual:**
  - DET@PHI and NYK@CHA: candidates checked, all lost;
  - BOS@BKN: unchecked, but all are cheap dead-side quotes plus one 0.98 YES bid;
  - POR@DAL: dead-side 0.04-0.05 quotes;
  - MIN@SAC and DEN@GSW: 1-2 PROT rows only.

## Expected edge net of fees and spread, and capacity
- **Fee arithmetic.** Taker fee is `ceil(0.07·C·P·(1−P))` cents per order (multiplier 1.0, no maker fee on
  these series).
  - C = 515 at P = 0.97: fee = ceil(104.9) = 105¢ = 0.20¢/ct, so net = 3 − 0.20 = **2.80¢/ct**.
  - At 0.98: ceil(70.7) = 71¢, so net = **1.86¢/ct**.
  - At 0.94 ×515: ceil(203.0) = 203¢, so net = **5.61¢/ct**.
  - A 1-lot at 0.98 pays a 1¢ fee and nets 1¢. The 1c tick is already inside these figures: the price is
    the displayed ask, and no spread is crossed beyond it.
- **Capacity.** The per-market cap is 0.5% of pod capital worst case: about $500, or about 515 contracts at
  0.97 on a $100k pod.
  - The archive's visible pool at that cap is **$155 over 13 observed games**, about **$12 a game**.
  - This is a **ceiling**, not an estimate. It assumes:
    - we are the first taker;
    - the summary quote equals depth;
    - the quote is still there on a second fast tick;
    - the box score agrees with Kalshi's result.
- **Volume.** An NBA night has about 7-11 games; tonight's frame lists 11.
  - Ceiling: on the order of $80-130 a night, or about $2-3k over a month of ~25 game nights.
  - A realistic capture share after competition (prints at the residual price show takers already present)
    is unknown, and that is what the kill rule measures.
- **Risk per trade.** Gross edge is 2-6c on a ~$0.97 stake. Break-even P(correct) at 0.97 is 0.972, so one
  wrong "fact" in about 35 trades wipes out the book. Hence the box-score margin and hard stop below.

## Kill condition (pre-declared)
**Phase A: shadow logger, no orders. Any P8/P6 seat or the research recorder.**
- **Trigger.** A KXNBAGAME market closes (watch the night's KXNBAGAME legs, ≤ 20).
- **Logging.** On every fast tick until the props close, log the summary quote of every binary in-scope prop
  of that game. Exclude PROT and ESCALATOR.
- **Depth.** Put up to 20 flagged props a tick on watch, so the next tick carries `lv` depth.
- **Scoring.** Score the props against Kalshi's `result` after close. This is measurement only; settlement
  is not a trading signal.
- **Qualifying window:**
  - the side Kalshi later settles to is offered at ≤ 0.97 with ≥ 25 contracts on depth `lv`, at a tick
    ≥ 2 min after the game market's close;
  - and the same price, with size ≥ 25, is still there on the next fast tick (LESSONS P8-01/P8-09: one
    vintage is not a fill).
- **Kill at 60 NBA games observed or 2027-01-20, whichever comes first**, if any of these holds:
  1. fewer than 15 qualifying windows;
  2. mean simulated net, taking the 2nd-tick quote at ≤ 515 contracts with the taker fee against `result`,
     is below **+1.5¢/contract**;
  3. summed simulated net is below **$100** over the sample;
  4. the median window lasts less than one fast tick (persistence fails).

**Phase B: trading bot.** It may be proposed only after Phase A passes **and** a keyless box-score feed is
probed and added to DATA_SOURCES.md by Engineering.
- Rule: trade only when the final box-score stat clears the strike by ≥ 1 unit (a rebound, an assist, a
  point).
- Hard stop: any position taken on a box-score "fact" that settles against it stops the bot (as in
  SETTLELAG-001).
- Kill after 40 settled trades if realised net is below +1.5¢/contract.

## Risks and failure modes
- **The quote is not real, or not ours (LESSONS P8-01, P8-09, P8-10).**
  - The archive has summary quotes only, with no depth and no prints on these markets. A summary ask can lag
    the book, and a paper fill against it would be fake P&L. Phase A requires depth and two-tick persistence.
  - `last` = residual ask on most rows means real takers already work this window.
- **Crowded at the outcome (SETTLELAG-001/004/005/007, the P8 decided-census).** On 6 of 13 games nothing
  qualified, and NFL props showed no ask at all. The class may thin out as quoters learn to pull at the
  buzzer.
- **Stat corrections and the "fact" itself.**
  - The rules settle on stats "final as of Expiration", and corrections before expiration count.
  - Three of the four largest residuals had books that disagreed with the result after the game: Nembhard
    0.20 last → YES; J. Johnson 0.42/0.60 → NO; Siakam 0.51/0.59 → NO. Either the market was stale, or a
    late or corrected stat changed the outcome.
  - Without a box score I cannot tell which. The ≥ 1-unit margin rule and the hard stop exist for this.
- **Fair-price clauses.** "If a player is inactive, or active but never takes the court, the market settles
  to a fair price." A DNP leg is not a lock; require minutes > 0 in the box score.
- **Window timing is approximate.**
  - The UTA@LAL row was captured in the 06:00:47Z frame, yet get_market reports close_time 05:59:56Z. Either
    close_time is stamped earlier than the actual halt, or frame timestamps lead the fetch.
  - Treat "10-26 min" as approximate. The 2-min fast tick is the binding latency.
- **No feed, watch cap and idle rule.**
  - The engine has no box-score source. `max_watch_per_bot` is 20, against about 100 props a game.
  - An event-driven bot is active about 20 min a game; NBA plays most nights, so the 5-day idle retirement
    is not the risk, but off-nights are.
- **Concentration and scale.** The top 3 residuals are 46-65% of the pool. Capacity is about $12 a game at
  the cap, so this is a small, high-hit-rate harvester and not a pod-maker.
- **Ownership collision (LESSONS P8-09).** P6 trades these series (`SPORTS-001`, prop-ladder monotonicity).
  One owner fund-wide for post-close prop takes.

## Sources (each opened by the author; the reviewer opens them again)
- **Repo, read-only:**
  - `FUND.md` §1, `roles/_COMMON.md`, `research/IDEA_TEMPLATE.md`;
  - `research/ideas/SETTLELAG-001..007.md`, with their Verdict, Kill and Review sections;
  - `LESSONS.md` (P8-01, P8-09, P8-10, and the inherited "Sports markets close ~48 h after the game; `exp`
    is when the outcome is known");
  - `pods/P8/analysis/decided_census/README.md`;
  - `engine/fetch.py` (universe tiers, `fetch_light` every fast tick);
  - `engine/adapters/kalshi.py` lines 285-305 (the active, `close` > now, vol24 and spread filters; priority
    series exempt);
  - `engine/runner.py` around lines 476-484 (snapshots on slow ticks, vol24 > 0);
  - `config/fund.json` (`universe.series_by_pod` P6 list, `min_vol24` 25, `max_spread` 0.25);
  - `research/bandit.json` (settlelag: 7 ideas, no bots);
  - DATA_SOURCES.md (no sports feed).
- **Ledger, read-only:**
  - `data/snaps/2026-12-09` … `2026-12-14/*.json.gz`: 209 frames, 01:36Z 12-09 → 23:51Z 12-14;
  - `data/episodes/*/steps.jsonl.gz` and `settlement.json`: no prints and no results for the 18 markets;
  - `data/meta/settled.json`: 1,056 results, none of the candidates;
  - `data/health.json` and `data/ticks.jsonl`: fast ticks every ~2 min, last 2026-12-15 00:07Z.
- **Kalshi connector, public `get_market`** (result, close_time; fetched 2026-12-15):
  - fetched 00:14:33Z:
    - KXNBAREB-26DEC08SASMEM-SASDHARPER2-2: no, close 05:49:47Z;
    - KXNBAREB-26DEC08BOSATL-BOSPPRITCHARD11-2: yes, 02:52:10Z;
    - KXNBAGAME-26DEC08BOSATL-BOS: yes, **close 02:30:16Z**;
    - KXNFL1HTD-26DEC13TBBAL-TBTBDST-1: no, 22:45:55Z.
  - fetched 00:14:53-54Z:
    - KXNBAREB-26DEC13DETIND-INDANESMITH23-6: yes, 00:51:29Z;
    - KXNBAREB-26DEC10INDWAS-WASADYBANTSA4-10: yes, 02:51:56Z;
    - KXNBAREB-26DEC10NYKCHA-CHABMILLER24-6: no, 03:00:34Z;
    - KXNBAREB-26DEC10UTALAL-LALMTHYBULLE26-6: yes, 05:59:56Z;
    - KXNBAREB-26DEC08BOSATL-ATLCKISPERT24-8: yes, 02:52:26Z;
    - KXNBABLK-26DEC08SASMEM-SASVWEMBANYAMA1-3: yes, 05:51:04Z.
  - fetched 00:15:16Z:
    - KXNBAESCALATORPTS-26DEC08BOSATL-BOSDWHITE9: scalar; rules give the cube payout schedule;
    - KXNBAESCALATORPTS-26DEC08SASMEM-SASVWEMBANYAMA1: scalar;
    - KXNFLRECYDSPROT-26DEC13BUFGB-GBTKRAFT85-80: scalar, with the protected rules;
    - KXNBAAST-26DEC10INDWAS-INDANEMBHARD2-4: yes, 02:44:25Z;
    - KXNBAGAME-26DEC13DETIND-IND: yes, **close 00:31:53Z**;
    - KXNBAGAME-26DEC10INDWAS-IND: no, **close 02:25:56Z**.
  - fetched 00:15:51Z:
    - KXNBA2D-26DEC08BOSATL-BOSJTATUM0: yes;
    - KXNBAAST-26DEC08BOSATL-BOSPPRITCHARD11-6: no;
    - KXNBAAST-26DEC13NOPSAC-NOPDQUEEN22-6: no;
    - KXNBAAST-26DEC13NOPSAC-NOPZWILLIAMSON1-4: no;
    - KXNBAREB-26DEC08BOSATL-ATLJJOHNSON1-8: no;
    - KXNBAREB-26DEC08BOSATL-ATLOOKONGWU17-14: yes, 02:39:54Z.
  - fetched 00:15:59Z:
    - KXNBAREB-26DEC08BOSATL-BOSJTATUM0-10: yes;
    - KXNBAREB-26DEC10CLEMIA-MIABPORTIS95-6: no;
    - KXNBAREB-26DEC13DETIND-INDIZUBAC40-16: yes;
    - KXNBAREB-26DEC13DETIND-INDPSIAKAM43-6: no;
    - KXNBAREB-26DEC13DETIND-DETATHOMPSON9-8: yes;
    - KXNBASTL-26DEC08BOSATL-BOSPGEORGE13-3: yes.
  - fetched 00:16:23Z:
    - KXNBAREB-26DEC10DETPHI-PHIJEMBIID21-8: yes, 02:32:19Z;
    - KXNBAREB-26DEC10NYKCHA-NYKMBRIDGES25-4: yes;
    - KXNBAREB-26DEC10CLEMIA-MIABADEBAYO13-12: no;
    - KXNFL1HTD-26DEC13TENDET-DETJGOFF16-1: yes, 22:45:55Z;
    - KXNFLGAME-26DEC13TENDET-DET: yes, close 21:03:42Z;
    - KXNBAGAME-26DEC10DETPHI-PHI: no, close 02:15:55Z.
  - fetched 00:18:23Z: KXNBAREB-26DEC14TORCHA-CHAMDIABATE14-10, active, 0.62/0.63, close 2026-12-17 00:00Z,
    exp 2026-12-15 03:00Z.
- **Kalshi connector, other reads:**
  - `get_market_orderbook` KXNBAREB-26DEC14TORCHA-CHAMDIABATE14-10: NO bids 0.17-0.35 (0.35 × 940), YES bids
    0.42-0.63; truncated at 10 levels.
  - `get_event_odds` KXNBAGAME-26DEC14TORCHA (00:18:23Z): settlement sources "the Governing League"
    (https://www.nba.com) and ESPN (https://www.espn.com); TOR 0.51/0.52.
  - `search_markets` "NBA rebounds Dec 15 2026" (00:18:16Z): returned no single-game props (season-average
    and other series). Not used.
- **Web:**
  - WebSearch "cdn.nba.com static json liveData boxscore …": returned Sportradar docs (keyed, not usable),
    packagist corbpie/nbalive and hoopR.
  - [hoopR nba_live_boxscore](https://search.r-project.org/CRAN/refmans/hoopR/html/nba_live_boxscore.html)
    (opened): a live box score by game_id with `rebounds_total`, `assists`, `points`, `game_status`. It gives
    no URL or auth details.
  - [packagist corbpie/nbalive](https://packagist.org/packages/corbpie/nbalive) (opened): lists `cdn.nba.com`
    as the live box-score/scoreboard host and mentions no API key or authentication.
  - The `cdn.nba.com` endpoint itself was **not** opened: the session proxy refused site.api.espn.com and
    api.weather.gov, and the NBA URL was not approved. **UNVERIFIED** until Engineering probes it.

## Review (source check, 2026-12-15)
**VERIFIED** as a measurement-only idea — status stays `open` (shadow logger first; no bot until the kill test passes and
Engineering adds a keyless box-score feed). Reviewer re-opened at 2026-12-15T00:22Z: KXNBAGAME-26DEC13DETIND-IND (finalized,
result yes, close 2026-12-14T00:31:53Z) and KXNBAREB-26DEC13DETIND-INDPSIAKAM43-6 (finalized, result no, close
2026-12-14T00:51:24Z, i.e. 19.5 min after the game market — inside the claimed 10–26 min gap; rules confirm "stats final as of
Expiration … corrected figures" and fair-price settlement for inactive players). Reviewer notes: (1) the $373 pool is a ceiling
from one 30-min frame per game, survival time is unmeasured; (2) the books that disagreed with the result after the game (Siakam
here) are exactly the stat-correction risk — any future bot must require the stat to clear the strike by ≥ 1 as written;
(3) cdn.nba.com is unverified, so the feed is a blocker, not an assumption.

## P6 review (2026-12-15 02:20Z, Rafe Doherty, PM P6): not claimed; P8's
P6 checked whether any of this pool can be reached by same-player ladder arithmetic, with no box score.
It cannot. 318 post-close prop ladder-frames in the archive hold **0** lockable monotone pairs, because decided rungs are one-sided:
0.99 bid with no ask, or 0.01 ask with no bid. A live read of KXNBAREB-26DEC14PHIORL at 02:11Z found a best gross of 0.0c over 9 pairs.
The residual sits on the undecided boundary rung, so this is an outside-fact settle-lag trade. P6 cedes ownership (LESSONS P8-09: one
owner) and will hold nothing on post-close props. Details in `pods/P6/research/2026-12-15-postbuzzer-ladder-screen.md`.

## P8 claim and first live reads (2026-12-15 03:10–03:35Z, Kenji Albrecht, PM P8)
Claimed by P8 (P6 ceded). Phase A run by hand on the public connector while a shadow seat is not worth the idle
clock (LESSONS P3-05). WAS@BOS, read inside the window (game closed 03:00:10Z; props closed 03:12:50–03:14:12Z):
**0 qualifying**, every prop one-sided at 0.99/0.01 except a 0.44 NO x17 that lost. MIL@DAL and MIA@CHI were read
after decision but before the game market closed; their 0.94–0.98 offers are unscored, and MIA@CHI's large REB
0.94–0.95 YES asks had flipped to 0.01 at depth. Data and protocol: `pods/P8/analysis/settlelag008/README.md`.
Tally: 1 game inside the window, 0 qualifying windows.
