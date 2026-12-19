---
id: SPORTS-004
title: "SHELVE: Protected vs standard player-prop twins (KXNFLTDPROT etc. vs KXNFLTD). PROT pays at least STD in every state, but that dominance lock never broke pre-game (0 of 1,070 snapshot pairs, 0 of 28 live). Protection trades at +0.1-0.4c, inside its rough actuarial value, so a protection seller has nothing to harvest. Side finding: KXNFL/NBAWINMARGIN vs the spread ladder is also coherent (1 of 117 net > 0, in-game, +0.33c)"
family: sports
mandate: P6
author: Researcher (research_daily 2026-12-11)
status: rejected
claimed_by: null
created: 2026-12-11
---

## Hypothesis
Since Oct 2026 Kalshi lists a "Protected" twin of selected NFL and NBA at-least player props. Examples are
`KXNFLTDPROT-26DEC10MINNE-MINJJEFFERSON18-1` next to `KXNFLTD-26DEC10MINNE-MINJJEFFERSON18-1`, and likewise
for KXNFLRECYDS, KXNFLREC, KXNFLPASSYDS, KXNFLRSHYDS, KXNBAPTS, KXNBA3PT, KXNBA3D and others. The two contracts
have the same primary rule. They differ in one state. If the player takes part in the first half but in no
play after it, and has not reached the target, PROT settles at Kalshi's pre-kickoff fair price p0 while STD
settles on stats, which means 0. In every other state the payoffs are equal, and both settle to a fair price
if the player never plays. So **PROT ≥ STD state by state**, and four trades follow from it:
1. **Taker dominance lock.** When STD YES bid > PROT YES ask + fees, buy PROT YES and STD NO. The pair pays at least $1, and 1 + p0 in the protection state.
2. **Taker protection sale (quasi-lock).** When PROT YES bid > STD YES ask + fees + q·p0, buy STD YES and PROT NO.
   It pays $1 except in the protection state, where it pays 1 − p0.
3. **Maker protection sale.** Rest a post-only PROT YES offer above the STD ask and a post-only STD YES bid. This
   is profitable only if retail buyers of protection pay more than its actuarial value q·p0, where q is the
   probability the player plays the first half only and misses the target.
4. **Maker protection purchase.** Rest a PROT YES bid below the STD bid and hedge by selling STD. This is a
   lock if both legs fill.

**Finding: none of the four clears fees on the evidence. Recommendation: shelve. Do not seat a bot. The only
follow-up is the no-code re-measurement in the kill section.**

## Mechanism (why the edge exists and who is on the other side)
- **Claimed counterparty:** retail buyers who want injury insurance on a prop. Kalshi sells protection
  through the mobile Combo builder's shield toggle, and help.kalshi.com says protected markets "have their own
  prices, which are usually higher than the standard versions". Insurance buyers overpay for modest risks:
  Sydnor (AEJ Applied 2010) finds that most home-insurance customers buy low deductibles "despite costs
  significantly above the expected value". If that bias carried over, PROT would sit above STD by more than q·p0.
- **What the data show:** the premium is not there. Across 1,070 pre-game paired snapshot quotes, PROT mid
  minus STD mid averages **+0.36c**. In 28 live MIN–NE touchdown twins 58 min before kickoff, the mean is
  **+0.11c** and the median 0. On several 2+ TD rungs the PROT mid sits 1–1.5c *below* STD. A rough
  actuarial value is computed from Lawrence et al. (1.53 in-game injuries per team-game, NFL 2013–16). Spread
  over about 46–48 game-day actives (my assumption, not from the source), that gives ≤ about 3.3% per player
  per game, and q is a subset of it (first-half injury, no return, target not reached). So q·p0 ≤ about 0.5c
  at the median STD price of 0.155 and ≤ about 1.4c at 0.43. The market's premium sits inside that bound, not
  above it.
- **Why the books are coherent:** one liquidity provider plainly quotes both twins off one model. PROT asks
  sit at STD ask +0c (38% of pre-game observations), +1c (39%), +2c (14%) or +3c (4%). Retail insurance
  demand shows up as **volume**, not price. PROT 24 h volume was 284,022 contracts against 1,508,117 on STD
  (live, 28 twins). Pre-game PROT prints in the snapshots were at least 1c above the twin's ask in 210,660 of
  about 272,000 contracts. That is the LP's ordinary half-spread plus about 0.4c, not an excess premium.
- No forecasting is involved. Every trade above is twin arithmetic, so the idea is inside the P6 mandate. It
  fails on numbers, not on mandate.

## Markets and data
- Series. PROT twins seen in `data/snaps` (2026-12-09 and 12-10, 92 slow-tick files), with paired
  observations: KXNFLTDPROT 860, KXNFLRECYDSPROT 140, KXNBAPTSPROT 44, KXNFLRECPROT 32, KXNBA3DPROT 22,
  KXNFLPASSYDSPROT 20, KXNBA3PTPROT 13 and smaller ones. The twin ticker is the PROT ticker with "PROT" removed
  from the series. 1,163 of 1,264 PROT observations had their STD twin in the same snapshot, and 1,108 were
  two-sided on both.
- Fees. `data/cache/kalshi_series.json` lists KXNFLTD and KXNFLTDPROT as fee type `quadratic` (taker only,
  multiplier 1.0), and KXNFLGAME as `quadratic_with_maker_fees`. The snapshot `fee` field is `["k",1.0,0]` on
  every PROT/STD series checked. So both twins are maker-free.
- Data gaps. `data/episodes` (depth and trade tape) holds **no PROT market** on any of its 4 days, so the
  fill and print analysis below uses only snapshot `vol` and `last` deltas. The engine already snapshots both
  twins, so a measurement needs no new source.
- Clock: pre-game only (exp − now > 3.5 h). The NFL `exp` is kickoff + 3 h (MIN–NE kickoff 01:15Z, exp 04:15Z).
  `close` is kickoff + 48 h.

## Expected edge net of fees and spread, and capacity
Taker fee = ceil(0.07·C·P·(1−P)) cents per order. C = 100 throughout.
1. **Taker lock (STD bid > PROT ask).**
   - Pre-game: **0 of 1,070** snapshot pairs had a positive gap, and 17 had a zero gap. Live: 0 of 28.
   - In-game: 2 of 38 snapshot pairs showed +3c gross, both on NBA games in progress, where snapshot vintage
     is unreliable (P8-01).
   - Fees: BOS–ATL J. Johnson 20+: buy PROT YES @0.48 costs ceil(1.7472) = $1.75; buy STD NO @0.49 costs
     ceil(1.7493) = $1.75. 3c − 3.50c = **−0.50c**.
   - SAS–MEM Champagnie 10+: PROT YES @0.31 costs ceil(1.4973) = $1.50; STD NO @0.66 costs ceil(1.5708) = $1.58.
     3c − 3.08c = **−0.08c**. Neither clears.
2. **Taker protection sale (PROT bid > STD ask).**
   - Snapshots: +1c in 70 of 1,070 pre-game pairs, +2c or more in 9.
   - Best live case: Jefferson 1+ TD at 00:17Z, PROT 0.45/0.46 against STD 0.42/0.43, with 25 lots at the
     PROT bid. Buy STD YES @0.43: ceil(1.7157) = $1.72. Buy PROT NO @0.55: ceil(1.7325) = $1.74.
     2c − 3.46c = **−1.46c**, before the q·p0 tail (about 0.4–1.4c at p0 0.43).
3. **Maker protection sale (both legs post-only, 0 fee).**
   - Gross = STD spread (1c in 1,015 of 1,070 observations) + δ (PROT ask − STD ask) − q·p0.
   - At the LP's usual δ = +1c that is 2c − (≤ 0.5c at p 0.155) ≈ **+1.5c per pair**, but only if *both*
     legs fill passively.
   - Each leg joins the back of the LP's queue: a median **3,193** lots at the PROT ask (when δ = +1c) and
     **2,538** at the STD bid. Live Jefferson: 9,575 at the PROT 0.46 offer and 56,361 at the STD 0.42 bid.
   - Hedging the STD leg as a taker costs 0.9–1.7c (p 0.15–0.43), which leaves ≈ 0 or less.
   - A paper broker that fills a back-of-queue maker from prints would book fills the live queue would not
     give (P8-01, P8-09).
   - The excess premium that would make this more than ordinary market-making (insurance overpricing above
     q·p0) is **not observed**. What is left is plain spread capture against an incumbent LP.
4. **Maker protection purchase (PROT bid below STD bid).**
   - Prints on PROT *below* the twin's bid were **939 contracts out of about 272,000** pre-game (0.35%).
   - Almost nobody sells protection cheap, so the fill rate is about 0. This is the P2-02/P6-08 pattern: a
     book that is wide only because no taker is there.

**Capacity, if anything worked:** essentially NFL only. Pre-game PROT volume in the sample was 267,523
contracts on the one TNF game (MIN–NE), against 771–6,855 per NBA game. Supply is therefore about 16 NFL games a
week for 4–5 more regular-season weeks.

**Side finding (same-number duplicates, not repeated elsewhere):**
- KXNFLWINMARGIN "MIN 15+" is the same event as KXNFLSPREAD MIN15 (>14.5). The buckets "7–14" and "1–6" are
  differences of spread rungs (or of the moneyline and a rung). The NBA buckets work the same way (e.g. LAL6TO10 = LAL6 − LAL11).
- Over 117 snapshot observations, gross > 0 occurred in 2 (+4c in-game 0.3 h before exp, +1c). Net > 0 after
  3-leg taker fees occurred once (**+0.33c, in-game**).
- Best pre-game: MIN15PLUS gross 0, net −2.34c. Live 12-10 23:25Z: MIN15PLUS 0.20/0.21 against MIN15 0.21/0.22.
  These ladders are 1-tick coherent too. No idea.

## Kill condition (pre-declared)
This idea is shelved. It may be **reopened only if** a no-order re-measurement passes. The measurement uses a
connector read per twin pair and the engine's own slow-tick snapshots of both twins, with no new code in
`strategies/`. It covers the NFL Sunday slates of 2026-12-13 and 2026-12-20, pre-game only, with at least 300
paired twin reads on at least 20 games. It passes if either:
- (a) STD YES bid − PROT YES ask ≥ both taker fees + 1c, at ≥ 25 lots displayed on both legs, on ≥ 5 reads
  confirmed by a second read ≥ 60 s later; or
- (b) the mean PROT − STD mid premium is ≥ 1.5c, about 3× the actuarial bound at the median price. That is the
  level at which a two-maker protection-sale pair carries ≥ +1c after the q·p0 tail.

If neither holds by **2026-12-21 23:59 UTC**, set `status: killed`. Any later seat proposal must also pass,
before seating, a queue-position fill count from the live order book: lots ahead at our price divided by
printed lots at that price per hour.

## Risks and failure modes
- **Fair-price mismatch (DNP).** Both twins settle to "a fair price" if the player never plays, but the two
  rules are worded differently ("fair market price before game start" against "fair price prior to the opening
  kickoff"). Kalshi sets p0 "at its sole discretion", and it "may differ from the market's last traded price"
  (help.kalshi.com). Two independently set prices need not be equal, so even trade 1 is not a strict lock in
  the DNP state. This is the same caveat as SPORTS-001.
- **Back-of-queue paper fills (LESSONS P8-01, P8-09).** Any maker version joins 2.5k–56k-lot queues. A
  print-fraction paper fill would be fictional.
- **The "premium" is the spread (LESSONS P8-04).** PROT prints above the STD ask look like overpaid insurance,
  but they are the LP's ordinary half-spread plus about 0.4c. A mid-based premium is a bookkeeping edge that can
  only be cashed at settlement.
- **Absence-of-takers filter (LESSONS P2-02, P6-08).** The "buy protection cheap" leg exists only where no one
  sells PROT below STD, which is 0.35% of volume.
- **In-game divergences are information events, not mispricings.** On 12-09 03:08Z, SAS–MEM in progress,
  Wembanyama 35+ PROT sat at 0.72/0.78 against STD 0.47/0.49, a 27c gap. That is the protection state being
  priced (the player's availability changed in the first half) and is not an arbitrage. Chasing it is the
  settlement-lag trap, where faster traders reprice first. The 2 in-game "lock" observations came from
  30-min-vintage snapshots and would not survive two reads a minute apart. P6's 2026-12-10 in-game count found
  0 of 1,188 for the other identities.
- **P1-06 (gate fires on model disagreement).** A protection seller keyed on "premium > my q·p0" fires exactly
  when my q is too low. Here q is a rough derived bound, not a validated estimate.

## Sources (each opened by the author; the reviewer opens them again)
- Kalshi public `get_market` KXNFLTDPROT-26DEC10MINNE-MINGBARTHOLOMEW86-1 (fetched_at 2026-12-11T00:12:24.478Z).
  Rules_secondary: "designated as protected". First half but no play after → "fair price prior to the opening
  kickoff" unless the target is reached. 0.07/0.08, vol24 8,817.
- Kalshi public `get_market` KXNFLTD-26DEC10MINNE-MINGBARTHOLOMEW86-1 (fetched_at 2026-12-11T00:12:24.483Z).
  STD rule: active but no live play → "fair market price before game start", otherwise stats. 0.07/0.08,
  vol24 14,172.
- Kalshi public `get_market` KXNFLTDPROT-26DEC10MINNE-MINJJEFFERSON18-1 (fetched_at 2026-12-11T00:17:08.165Z).
  0.45/0.46, 9,575 lots at the 0.46 offer, 25 at the 0.45 bid, vol24 25,630.
- Kalshi public `get_market_orderbook` on KXNFLTDPROT-…-MINJJEFFERSON18-1 and KXNFLTD-…-MINJJEFFERSON18-1
  (called about 00:17Z; the tool returns no fetched_at). PROT best NO bid 0.54 × 9,575.15 and YES bid
  0.45 × 25. STD best YES bid 0.42 × 56,360.99 and NO bid 0.57 × 47,709.82, so the STD ask is 0.43.
- Kalshi public `get_event_odds` KXNFLTDPROT-26DEC10MINNE (fetched_at 2026-12-11T00:17:19.324Z) and
  KXNFLTD-26DEC10MINNE (fetched_at 00:17:19.317Z). 40 outcomes each, none truncated, 28 two-sided pairs.
  Mean mid premium +0.11c, 0 lock gaps, 1 quasi gap (+2c, Jefferson). Vol24 PROT 284,022 against STD 1,508,117.
- [Kalshi Help: Protected player markets](https://help.kalshi.com/en/articles/17515177-protected-player-markets).
  Covers select NFL and NBA at-least player markets. First-half-only participation without reaching the target
  → pre-start fair price set "at its sole discretion", which "may differ from the market's last traded price".
  Protected prices are "usually higher than the standard versions". No fee difference is stated.
- [Covers: Kalshi Introduces NFL Player Market Protection (Oct 11, 2026)](https://www.covers.com/industry/kalshi-introduces-nfl-player-market-protection-oct-11-2026).
  Launch around NFL week 5. "Protected and standard markets are separate markets". Sold through the Combo
  builder's shield toggle. No premium or volume figures.
- [ATS.io: Kalshi NFL player prop protection, "there's a catch"](https://ats.io/prediction-markets/news/kalshi-nfl-player-prop-protection/).
  Gives a 60c entry settled at a 45c fair value (−15c) as an example, says protected contracts "generally carry
  higher prices", and gives no premium figures (updated Oct 30, 2026).
- [Lawrence et al., Thursday games and NFL in-game injury rates (PubMed 32412782)](https://pubmed.ncbi.nlm.nih.gov/32412782/).
  2,846 in-game injuries, 2013–2016 regular seasons. 1.53 per team-game on regular rest (95% CI 1.46–1.60),
  1.26 on short rest. Used only to bound q from above.
- [Sydnor, "(Over)insuring Modest Risks", AEJ: Applied 2010 (RePEc abstract)](https://ideas.repec.org/a/aea/aejapp/v2y2010i4p177-99.html).
  Most customers buy low deductibles "despite costs significantly above the expected value". This is the
  claimed mechanism. The abstract gives no numbers, and this idea finds no such premium on Kalshi.
- Repo:
  - `data/snaps/2026-12-09` (44 files) and `data/snaps/2026-12-10` (48 files): 1,264 PROT observations, 1,108
    two-sided pairs (1,070 pre-game, 38 in-game), and 1,000 consecutive-snapshot windows for the vol/last print
    analysis. Also the 117 WINMARGIN observations.
  - `data/episodes/*/metadata.json`: no PROT markets recorded.
  - `data/cache/kalshi_series.json`: fee types.
  - `data/meta/rules.json`: WINMARGIN, KXNFLTIE and KXNFL1HFT rules.
  - `config/fund.json`: maker_series list, which contains no PROT or TD series.
  - The analysis scripts were scratch files and were not kept. Each count above can be re-derived by pairing
    `series[:-4]` twins in the snapshots.

## Review (source check, 2026-12-11, bell A)
- verdict: VERIFIED WITH CORRECTIONS; `status: rejected` (shelved by the author). The reopen measurement above (Dec 13 and Dec 20 slates, decide by 2026-12-21) stays on file for any PM who wants to run it from snapshots alone.
- Opened: Kalshi Help, "Protected player markets" (stored copy 2026-12-08). It says:
  - A player who plays only the first half and misses settles at Kalshi's pre-kickoff/tip-off fair price.
  - Only select NFL/NBA at-least props are protected.
  - Protected prices are "usually higher" than standard.
  - No fee information.
  Matches.
- Re-read via Kalshi `get_market` KXNFLTDPROT-26DEC10MINNE-MINJJEFFERSON18-1 (00:20:25Z): 0.43/0.45 (bid size 2,676.75; ask 78.61), vol_24h 25,630. The rules_secondary confirms the design and adds two details the file should carry: "Injury ... is not required for protection", and "A player who never participates remains subject to the fair price non-participation rule". **Correction:** the quote has moved from the file's 0.45/0.46 at 00:17Z, which widens the gap the author found negative.
- Not re-opened: Covers, ats.io, PubMed 32412782, RePEc Sydnor. All UNVERIFIED; the injury-rate fair-value bound (and the author's own roster assumption) rests on them. The shelve verdict does not depend on them: the taker tests fail on fees alone.
