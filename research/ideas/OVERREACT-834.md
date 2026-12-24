---
id: OVERREACT-834
title: Sibling-ladder common quote noise - the ladder-centre gap to the perp reverts about 40% per frame in all six ladders and is shared across siblings (Brent/WTI +0.67, gold/silver +0.57), but its size in cents is 1.9-2.9c per sd against a 2.8-3.1c one-way wall; REJECTED as a trade, with three new null cells (perp book-size imbalance, round-number strikes, ladder-leads-perp) and a counting rule for the open 806-type tests
family: overreact
desk: P8
mandate: P8
author: "Head of Research subagent"
status: rejected
claimed_by: null
created: 2026-12-24
---

## Hypothesis
Direction: find a new cell in ladder overreaction / lead-lag / staleness / basis. Candidate, written before the measurements: the quoters of sibling ladders (crude: KXBRENTD + KXWTI; metals: KXGOLDD + KXSILVERD + KXCOPPERD) share a noisy price source, so the gap `g = ln(ladder centre / perp ref)` has a COMMON component that (a) is not the perp's news and (b) gives back. If the idiosyncratic part reverts more than the common part, a fade filtered by "the sibling did not move too" would clear the wall. **Pre-declared claim C:** in at least one ladder and time bucket, the mean next-frame give-back after a >= 2 sd gap shock exceeds the one-way hold-to-settle taker wall (2.8-3.1c on the body). **Kill K:** C false in every ladder.

**Result: the statistical half is true, the economic half is false. K fires; rejected.** Measured on 189 frames (2026-12-19 23:36Z to 12-23 23:54Z), 1,192 ladder-frame centres, 3-4 events per ladder.

## Mechanism (why the edge exists and who is on the other side)
None demonstrated. The data say the gap noise is quote noise, not news (the perp does not move with it, the sibling does), which is consistent with market makers on a shared feed. The party "paying" would be a maker whose quote jitters; but the jitter (about 1.5c rms at the ATM rung) is smaller than the spread-plus-fee a taker pays to harvest it, and a fee-free maker would meet the adverse selection already measured (MAKER-804, OVERREACT-829: the tape reconciles with `vol` in 19.5% of rung-frames, so maker fills cannot be tested). LESSONS: "a mean-reversion bot needs a named counterparty and a markout" - no counterparty that keeps paying more than the wall was found.

## Markets and data
- Series: `KXGOLDD, KXSILVERD, KXCOPPERD, KXBRENTD, KXWTI, KXNATGASD` (all `fee = ['k', 1.0, 0]`: taker fee, maker 0) against `KXGOLDPERP, KXSILVERPERP, KXCOPPERPERP, KXBRENTFUTURE, KXWTIFUTURE, KXHHGASFUTURE`. Data: `data/snaps/*/*.json.gz` only (ladder quotes, perp `bid/ask/bs/as/ref/open`). Centre = strike at which the rung mids interpolate through 50c (two-sided, spread <= 5c, mid 2-98c), >= 1.5 h to close, perp open. Slope = cents of ATM mid per bp of price, read off the two quoted rungs that bracket 50c (no model).
- Scripts (`python3 -I`, repo files only, outputs beside them): `research/notes/overreact834_gap_structure.py`, `overreact834_ceiling.py`, `overreact834_perp_book_imbalance.py`, `overreact834_round_strikes.py` (each with `.out.txt`).
- Clock: slow (30 min). Nothing faster is recorded.

## Evidence (every number is in an `.out.txt`)
**1. The gap reverts, uniformly (gap_structure c).** dg(t+1) = a + b dg(t): b = -0.42 (se 0.06, n 231) gold, -0.41 (0.06, 225) silver, -0.40 (0.08, 138) copper, -0.38 (0.07, 168) Brent, -0.38 (0.06, 213) WTI, -0.43 (0.09, 103) natgas. Same as OVERREACT-806 test B (corr -0.28; per ladder -0.10 to -0.45); a coefficient near -0.4 everywhere is what an iid quote error over a random walk produces.
**2. The noise is shared by siblings (new; gap_structure b).** Correlation of the 30-min gap change, same frame: Brent-WTI +0.69 (n 131), gold-silver +0.56 (187), silver-copper +0.49 (133), gold-copper +0.23 (133). After regressing out both perps' same-frame ref returns: +0.67, +0.57, +0.49, +0.25 - so it is not the perps co-moving. Anchoring on the perp mid instead of `ref` changes nothing (+0.64, +0.58, +0.35, +0.16; sd of dg 6.8/10.1/6.9/9.8/10.9/20.7 bps against 6.6/10.5/6.5/9.4/10.6/18.8 with ref). The common component sits in the ladders, not in the perp index.
**3. The ladders do not lead the perp (new; gap_structure d).** Next-frame perp ref return on the detrended gap: slope -0.26 (se 0.24) gold, -0.25 (0.27) silver, -0.11 (0.36) copper, +0.10 (0.25) Brent, -0.12 (0.24) WTI, +0.24 (0.19) natgas; 3-32 frames per ladder with |x| >= 15 bp, signed next return -4.3 to +6.5 bp. No lead.
**4. Ceiling in cents (ceiling.out).** sd of the one-frame gap change 6.6 / 10.5 / 6.5 / 9.3 / 10.6 / 18.3 bps (gold, silver, copper, Brent, WTI, natgas); ATM slope (>14 h to close) 0.32 / 0.19 / 0.29 / 0.24 / 0.22 / 0.13 c per bp. One-sd shock = 2.13 / 1.97 / 1.88 / 2.27 / 2.33 / 2.29c at >14 h and 2.88 / 2.57 / 2.98 / 2.91 / 2.83 / 2.88c at 6-14 h; give-back at b = 0.4 is 0.75-1.19c per sd. Realised after >= 2 sd shocks (full-sample sd, so descriptive): gold +2.04c (n 15, 3 UTC days), silver +0.29c (10, 4), copper +0.06c (6, 2), Brent +1.82c (7, 3), WTI +2.42c (7, 3), natgas +3.41c (6, 2); pooled about +1.65c on 51 shocks, against a wall of 2.8-3.1c to hold and 4.5-5.2c with a taker exit. Only natgas's point estimate clears the hold wall, on 6 shocks and 2 days (not a result). The frames in the last 6 h with a two-sided ATM bracket are 0 for gold, silver, Brent, WTI (copper 16, natgas 27), so the high-slope bucket cannot be measured.
**5. Counting.** Of the >= 2 sd shocks, 56% (metals, 18 of 32) and 67% (crude, 10 of 15) have a same-sign sibling shock >= 1 sd in the same frame; the 32 metal, 15 crude, 7 gas triggers fall on 4, 3, 2 UTC days. Independent episodes are closer to group-days than to ladders.
**6. Two further new cells, both null.** Perp book-size imbalance `(bs-as)/(bs+as)` vs the next 30-min mid return (perp_book_imbalance.out): Spearman -0.07 to +0.16 on 132-187 pairs per perp, microprice shift sd 0.3-2.2 bp, against 12 bps per fill (24 round trip) - dead before costs. Round-number strikes (round_strikes.out; leave-neighbours-out probit residual, ladder-only): pooled event means +0.17c (18 events, sd 0.51c) for round strikes against -0.05c (24 events, sd 0.16c) for others; best series WTI +0.30c on 152 rung-frames, 4 events. No salience premium above the 0.5c level.

## Expected edge net of fees and spread, and capacity
Fee arithmetic (`engine/fees.py`): taker `ceil(0.07*C*P*(1-P))`: 100 lots at P=0.50 = 0.07*100*0.25 = 1.75 -> $1.75 = 1.75c per contract; at P=0.05, 0.07*100*0.0475 = 0.3325 -> $0.34 = 0.34c. Maker `ceil(0.0175*C*P*(1-P))` = $0.44 per 100 at 0.50 but charged only where `fee[2]=1` (KXAAAGASM); on all six ladders maker = 0. Perps 12 bps of notional per fill = 24 bps round trip (paper broker, `engine/perps.py`), against sd of a 30-min perp return of 14-38 bps. One-way hold-to-settle body wall = 1.75c + 1.0-1.4c half-spread = 2.8-3.1c (OVERREACT-833); round trip about 4.5-5.2c. Gross ceiling 0.75-1.2c per sd of shock (item 4) and +1.65c realised after 2 sd: edge net of the wall about -1.2c to -1.5c per contract. No capacity computed because nothing passes.

## Kill condition (pre-declared)
Fired on the recorded frames (claim C false in 5 of 6 ladders; natgas +3.41c on n = 6 is not a result). Re-open only if, re-running `overreact834_ceiling.py` unchanged after 2027-01-12, natgas has >= 20 shocks of >= 2 sd on >= 8 UTC days with mean give-back >= 3.1c and the lower end of a day-cluster 90% interval above 0 (power: sd about 3c per shock, 8 days gives a half-width near 2c, so a pass needs a true effect of about 4c). **Counting rule for the open tests (806, 805, 813 and any fade kill test):** count independent episodes as group-days (crude pair, metals trio, gas), not ladders; "12 distinct ladders" in 806's kill condition is about 6 group-clusters at the observed 56-67% co-movement.

## Risks and failure modes
- **n:** 3-4 events per ladder on 4 calendar days; the thresholds use full-sample sd (descriptive, not a leak-free rule); the 1.5-6 h bucket has frames only for copper and natgas. Evidence is for rejection, not for a pass.
- **Estimator noise:** the centre is interpolated from quoted mids, so part of the -0.4 reversal is my own estimation noise; the sibling correlation (+0.5-0.7 after removing perp returns) argues the common part is real, but the idiosyncratic part cannot be separated (own and sibling coefficients are collinear: next gap change -0.25 to -0.39 on own, -0.09 to +0.10 on sibling, ses 0.05-0.17).
- LESSONS repeated if seated anyway: "fair is a function of the price you pay" (the centre is a statistic of the quotes it predicts); "a booked edge several times the usual is a stale input" (P8-03); "a kill test the fund cannot reach" (806's 678 clusters for +1c, OVERREACT-832); "price-pattern takers have no structural reason to win" (v1 removal).
- Not verified: the cause of the common component (shared feed vs shared template) - the data cannot say.

## Sources (each opened by the author; the reviewer opens them again)
- No web page was opened. The one WebFetch attempt, `https://kalshi.com/docs/kalshi-fee-schedule.pdf`, was refused by the permission layer (not retried), so nothing here depends on it; the fee formula is taken from the repo's `engine/fees.py` docstring and code (taker `round_up_to_cent(M*0.07*C*P*(1-P))`, maker 0.0175 only where the market `fee[2]` is set; 100 contracts at 0.50 = $1.75) and has not been re-checked against a Kalshi page.
- Repo files read: `FUND.md` section 1, `roles/_COMMON.md`, `research/IDEA_TEMPLATE.md`, `LESSONS.md`, `research/ideas/OVERREACT-802..833`, `engine/fees.py`, `engine/perps.py` (12 bps taker), `data/snaps/*/*.json.gz` (189 frames).

## Review (source check, 2026-12-24, Head of Research)
VERIFIED WITH CORRECTIONS. Author filed it REJECTED on its own cost test; the measurement script and output are committed under research/notes/ and read as consistent with the stated conclusion. No external source was opened for the fee schedule (the page was refused by the permission layer): fees come from the repo's `engine/fees.py`. Status `rejected` stands; the pre-declared re-open rule in the file is the only route back.
