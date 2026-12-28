---
id: CRACK-231
title: The 3-2-1 refinery-margin basket (2 RBOB + 1 diesel - 3 WTI, per crude barrel) as the crack leg for P2 - REJECTED on 12 trading days, the basket cuts hourly noise by 38% against the diesel crack but not the wall, no object's oracle ceiling beats a random walk (p 0.64-0.75), the causal fade has 3-4 clusters; dated forward scorer 2027-01-22
family: crack
desk: P2
mandate: P2
author: "researcher subagent for the Head of Research (bandit arm crack, 2026-12-28)"
status: rejected
claimed_by: null
created: 2026-12-28
---

## Hypothesis
CRACK-202/203 (P2-04, seated; lost -$29.69 on its first trade, $10.7 of it fees) fade ONE product's crack, diesel-WTI or RBOB-WTI, picked by the larger |z|. The diesel crack carries the largest noise (hourly step sd $0.49/bbl) and the largest cost ($0.60); CRACK-207 tested diesel-RBOB, Brent hedges and a hedge-leg blend, but nobody tested the **3-2-1 basket** (a refinery's actual yield: 2 bbl gasoline + 1 bbl distillate per 3 bbl crude), where the product-specific shocks of the two legs partly cancel while the basket costs the same 28 bps of gross leg notional. Claim tested: **the 3-2-1 crack, S321 = (2 x 42 RBOB + 42 diesel)/3 - WTI in $/bbl of crude, has a causal z-score fade whose gross reversion per round trip exceeds its $0.55 taker round-trip cost (12 bps x 2 fills x legs + each leg's spread), with a day-cluster 95% lower bound above 0 on at least 10 entry days, out of sample in time.** It does not (yet): the archive is 12 trading days, the basket's noise reduction is real but the cost wall does not shrink with it, the oracle ceiling of every object is at or below a random walk's, and the causal rule produces 1-4 entry-days per cell. Documented as a measured rejection with a free dated forward scorer.

## Mechanism (why the edge would exist, and who is on the other side)
Would-be mechanism: refiners choose the gasoline/distillate yield and run rates by the blended margin, so the 3-2-1 margin is the quantity that mean-reverts through run-rate and slate changes, while single-product cracks also carry product-specific noise (a cold snap in distillate, a gasoline grade change) that does not belong to the margin. Who pays: outright product and crude flow that ignores the margin, plus index-driven rolls. **I cannot name a counterparty who keeps paying at an hours-to-days horizon in a paper-taker setting**: CRACK-204 measured the perp mid within $0.06/bbl of its index, so a taker trades the NYMEX futures market's own noise, and the refining industry that closes margins does so over weeks. By the LESSONS rule ("a mean-reversion bot needs a named counterparty and a markout") that is enough to reject; the numbers below agree.

## Markets and data
- Perps (hourly closes, label = END of the hour, `engine.panel.perp_candles`): KXDIESELFUTURE (D), KXRBOBFUTURE (R), KXWTIFUTURE (W; price / 0.01 = $/bbl; products x 42). Joint bars of D, R, W: **232, 2026-12-10 16:00Z to 2026-12-28 01:00Z; 218 consecutive one-hour steps, 13 segments (broken by the 22:00-23:00Z daily break, the 12-11/12-18 and 12-24 to 12-28 closures), 12 calendar days with a step.** The product perps have nothing older (`scripts/status.py`: "complete: venue has nothing older"), so no season, month or earlier holiday is observable, and 12-22 to 12-28 is a holiday week with thin books.
- Event contracts: none. There is no wholesale product or crack ladder (CRACK-204/212); the retail AAA ladders are P4's and are covered by PASSTHROUGH-406/407/430 and CRACK-208/230.
- Costs: `config/fund.json` perps.fees.taker_bps = 12 per fill; half-spreads from the live 24 h tape `data/meta/perp_tape.json` (median full spread of the open book <= 30 bps: WTI 2.49, RBOB 6.16, diesel 3.77 bps); median leg values WTI $80.52, RBOB $102.85, diesel $138.52 per bbl. The paper broker is taker-only (CRACK-204/205).
- Script and output: `research/notes/crack-231-basket.py` -> `research/notes/crack-231-basket.out.txt` (`python3 -I` from the repo root, numpy seed 231, byte-identical on re-run; header holds the pre-declared design). Optional flags: `--asof YYYY-MM-DD` truncates the archive, `--test-from YYYY-MM-DD` moves the TEST start.
- Clock: slow (hourly), nothing here needs the fast clock.

## What was measured (all from `crack-231-basket.out.txt`)
**0. Round trip, $/bbl of crude equivalent (fee 12 bps x 2 fills x legs, plus each leg's spread once):**

| object | cost | = fee + spread | gross leg notional | bps of it |
|---|---|---|---|---|
| DW diesel-WTI | 0.598 | 0.526 + 0.072 | 219.0 | 27.3 |
| RW RBOB-WTI | 0.523 | 0.440 + 0.083 | 183.4 | 28.5 |
| SW diesel-RBOB | 0.695 | 0.579 + 0.116 | 241.4 | 28.8 |
| **S321** (legs per crude bbl: 2/3 R, 1/3 D, 1 W) | **0.548** | 0.469 + 0.080 | 195.3 | 28.1 |

The basket does not lower the wall: it costs the same 28 bps of gross notional, $0.55 against $0.52-0.70 for the pairs.

**1. Noise and reversion (hourly levels, consecutive pairs, sign-flip random-walk null for the OU t):** hourly step sd DW 0.489, RW 0.282, SW 0.427, **S321 0.304** (38% below DW; about the RW level). OU b / t / p vs the random-walk null / half-life: DW -0.023 / -1.29 / 0.175 / 30 h; RW -0.071 / -2.76 / **0.022** / 9.4 h; SW -0.021 / -1.28 / 0.125 / 32 h; S321 -0.045 / -2.00 / 0.062 / 15 h. Stationary sd against cost: DW 2.30 vs 0.60, RW 0.76 vs 0.52, SW 2.08 vs 0.69, S321 1.03 vs 0.55 (the DW and SW stationary sds rest on b whose t does not reject a unit root, so they are not evidence of a wide reverting range). One of four objects shows reversion at 5% (RW), uncorrected for four looks (Bonferroni 0.09).

**2. Oracle ceiling (perfect foresight, net of cost, flat at each segment end; 300 sign-flip draws), $/bbl over 12 days:** DW 38.02 vs null mean 39.07 (p95 42.77), p(null >= real) 0.673; RW 15.04 vs 15.63 (p95 17.86), 0.670; SW 26.38 vs 27.96 (p95 32.06), 0.753; **S321 17.28 vs 17.84 (p95 20.60), 0.640.** Every object's best-possible P&L sits at or below what a random walk of the same step sizes gives. This reproduces CRACK-207's result on a longer archive (CRACK-207 saw the first 8 days; the 4 added days are new but overlap is the bulk of the sample, so it is a confirmation, not an independent test).

**3. Causal walk-forward** (trailing 72 bars with >= 48, enter |z| >= K on the close of the signal bar, exit |z| < 0.3 or 24 bars or a gap > 3 h; the same rule for all four objects; K in {1.5, 2, 2.5}; time split fixed in advance, DESIGN = signals before 2026-12-22 00:00Z, TEST = from then; clusters = entry days; decision cell K = 2.0 on TEST, needs >= 10 clusters and a day-cluster bootstrap 95% lower bound > 0). Results at the decision cell:

| object | DESIGN K 2.0 | TEST K 2.0 |
|---|---|---|
| DW | n 2, clusters 2, net -0.206 | n 4, clusters 4, gross -0.99, net -1.586, CI [-3.51, -0.10] |
| RW | n 2, clusters 2, net +0.004 | n 1, clusters 1, net -1.158 |
| SW | n 3, clusters 3, net +0.225 | n 4, clusters 4, net -1.392, CI [-3.74, +0.46] |
| **S321** | n 2, clusters 2, net -0.371 | n 3, clusters 3, gross +0.051, net -0.498, CI [-0.97, -0.13] |

All four are "NOT ENOUGH CLUSTERS (<10)" under the pre-declared rule, so the walk-forward carries **no evidence of an edge and none of absence either**. Of 24 (object x K x split) cells the largest has 4 clusters; the positive DESIGN nets (SW K 2.0 +0.225, RW K 2.5 +0.156, DW K 2.5 +0.280) have 2-3 clusters and CIs that straddle 0, and the same cells turn to -1.2 to -1.7 on TEST.

**4. Power (K = 2.0, whole archive, no split):** S321 5 trades on 5 entry-days, gross mean +$0.101 per round trip, sd 0.314, against a $0.548 cost. With a trade sd of 0.31 a lower bound clears the cost only if the true gross mean is >= $0.74 at n = 10 clusters or >= $0.66 at n = 30, i.e. 6-7 times the measured +$0.10. DW and SW would need $1.69 and $1.95 at n = 10 (trade sd 1.76 and 2.02). Rate: 0.42 entry-days per trading day for S321, so 10 clusters take about 24 trading days.

## Expected edge net of fees and spread, and capacity
Arithmetic for S321 at the decision cell: gross +$0.10 per round trip (n = 5, 5 days, not distinguishable from 0), cost 12 bps x 2 fills x $195.3 gross leg notional = $0.469 plus spreads (2/3 x 102.85 x 6.16 bps + 1/3 x 138.52 x 3.77 bps + 80.52 x 2.49 bps = $0.080) = **$0.548**, net -$0.45 per round trip, **-0.23% of the $195 of leg notional**. For DW the measured gross is -$0.53 against $0.598 (n = 6). Funding: ignored; CRACK-204 measured the product perps' premium at +1.2 bp (diesel) and -0.2 bp (RBOB) against a 1 bp deadband, a fraction of a bp per 8 h. Kalshi event-contract fees do not enter (no ladder leg). Capacity: perp books are thin (CRACK-207: diesel top ask 0.86 contracts on one read); a three-leg basket needs fractional-contract ratios (2/3 : 1/3 : 1 per crude barrel at cs 1 for products against 0.01 for WTI) and every partial fill leaves an unhedged leg, which the sizing rules (stress sizing, 40% of top-3 depth in the P2 bots) would cap at a few hundred dollars of notional per leg. No bot is proposed.

## Kill condition (pre-declared)
- Status is already **rejected** for the trade claim (no cell has 10 clusters; the oracle ceiling is not above a random walk's).
- **Free dated forward scorer (zero risk, no bot, no engine change):** the Head of Research or any bell runs `python3 -I research/notes/crack-231-basket.py --test-from 2026-12-29 > research/notes/crack-231-forward-<date>.out.txt` on **2027-01-22** (about 24 trading days of new bars; 10 clusters needed) and again on **2027-02-26**. Using only entries after 12-28 (the bars written here are not reused): if S321 at K = 2.0 has >= 10 clusters and a day-cluster lower bound > 0 AND section 2's S321 oracle ceiling p(null >= real) <= 0.05 on the full archive, reopen as a P2 bot idea with the K and window unchanged (a mutant of P2-04 using S321); if S321's lower bound is <= 0 or its mean net is <= 0 at >= 10 clusters on 2027-01-22, close the 3-2-1 variant for good; if clusters are still < 10 on 2027-02-26 write "untestable at this entry rate" and stop. Any pair that shows the same on the same dates is reported but not reopened (four objects looked at: Bonferroni).
- Re-run `--asof 2026-12-28` must reproduce the output file byte for byte (md5 2cf6363dfa379f6af63a3c892b506cd2 for the unflagged run).

## Risks and failure modes
- **n_eff is the finding**: 12 trading days, 13 segments, 3-4 entry-days per TEST cell; the rejection of the TRADE claim rests on cost-vs-ceiling and on the 2-3 positive DESIGN cells having turned negative, not on a tested lower bound. Say "unproven, untested at the needed power", not "disproved".
- The TEST window (12-22 to 12-28) is a holiday week, four trading days (12-22, 12-23, 12-24 early close, 12-28); results there say little about a normal week.
- Candle closes are used as fills; whether a candle close is a last trade or a book mid is not documented in what I read, so hourly negative autocorrelation (RW t -2.76) may be partly bid-ask bounce on RBOB, whose median spread is 6.2 bps, the widest leg. I did not separate it.
- The product indices' construction and any Dec 31 roll step are unverified (CRACK-204/211/213); a roll inside the forward window would be a fake z in S321 because RBOB carries 2/3 of the product weight. Check the roll (CRACK-211's Feb 2027 dates) before scoring any window that contains one.
- Costs use the 24 h tape's median spreads, not the spread at each fill; the live P2-04 trade walked about 5 bps into a deeper level (CRACK-209), so real cost is above the table.
- Repeats the LESSONS pattern of the P2-04 loss only in mirror: a fit-gated bot with few independent entries; the idle clock (5 days without a fill) would retire an S321 bot before it could show an edge (K = 2.0 entries came about every 2.4 trading days in this sample). Do not seat a variant until `trigger rate = k entry events in N days, n_eff` clears LESSONS batch 10's rule.
- I tried to test the multi-day horizon on a long public history (daily NY Harbor ULSD, NYH conventional gasoline, WTI, Brent spot, 2007 to 2026, which would give hundreds of independent episodes and a real 2019-2026 out-of-sample split). **Not done:** the shell proxy refused fred.stlouisfed.org and www.eia.gov (HTTP 403, host not allowed), and the one WebFetch of a FRED CSV was not approved (PROVENANCE_REQUIRED). So the multi-day half-life question is open and is the highest-value follow-up if the owner allows those two hosts; spot NYH series are also not the perps' index (futures-based, possibly constant maturity), which the follow-up would have to state.

## Sources (each opened by the author; the reviewer opens them again)
No web page was opened for this idea (the one fetch attempted, a FRED daily-price CSV, was not approved; nothing is cited from it). Every figure comes from files and commands in this repository:
- `research/notes/crack-231-basket.out.txt` (run 2026-12-28 on `data/meta/panel/perp_candles` via `engine.panel.perp_candles`, `data/meta/perp_tape.json`, `config/fund.json`) - all numbers above.
- `research/ideas/CRACK-204.md`, `CRACK-205.md`, `CRACK-207.md`, `CRACK-209.md`, `research/notes/crack-207-ceiling.py` - the cost wall (12 bps x 4 fills + spreads, taker-only broker), the oracle-ceiling design reused here, the tape premium of the product perps (+1.2 / -0.2 bp), the live fill walking about 5 bps into depth.
- `LESSONS.md` (P2-04 entry and batch 10 on trigger rates) - the failed bot and the n_eff rule.

## Review (source check, 2026-12-28)
VERIFIED. No web source is cited (the one fetch attempted was not approved and nothing is taken from it). The reviewer re-ran `python3 -I research/notes/crack-231-basket.py` and the output md5 equals the stored `.out.txt` (2cf6363dfa379f6af63a3c892b506cd2): the table, the oracle-ceiling p values (0.64 to 0.75) and the walk-forward counts reproduce. Reservations carried from the author: 12 trading days, a holiday test week, the first 8 days overlap CRACK-207's sample (confirmation, not an independent test), candle close may be a last trade (RBOB bounce), and the Dec 31 index roll is unverified (CRACK-204). `rejected` is a power statement (10 clusters need about 24 trading days), not proof of no edge; forward scorer 2027-01-22 and 2027-02-26.
