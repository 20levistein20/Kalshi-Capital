# P4: are the AAA path contracts mispriced against the terminal ladders? (2026-12-21)

Author: Quant P4 subagent. Paper only, read-only. Nothing under `data/ engine/ fund/ config/ scripts/ tests/ strategies/` or another desk's files was touched; nothing committed. Account tools were not called. Connector (public reads) used 5 times (one HTTP 429, three 404s, one market record), section 2.
Scripts and raw output: `research/notes/p4-path-contracts-mispricing-2026-12-21/` (`common.py`, `mispricing.py` Monte Carlo and cells, `analyze.py` tables; `results/cells.csv`, `frame_log.json`, `tables.txt`). Reproduce: `cd` there, `python3 mispricing.py && python3 analyze.py` (about 1.5 min, seed 20261221, 200,000 paths, common random numbers). Every number below is in `results/tables.txt`.

## 0. Verdict

**NO EDGE for any bot that could be built from this data.** One family of cells is **INCONCLUSIVE** (selling the 1c-floor tails) and I do not recommend it.

1. **Near-money cells** (the only ones where a 2c+ edge appears): the model-minus-market sign flips with the vol multiplier. Over 260 two-sided MINM quotes the mean error is **-4.8c / +5.8c / +14.3c at x0.7 / x1.0 / x1.3** of the EIA daily sd; it is zero at x0.84 (x0.76 on the one liquid strike, MINM 3.30). The ladder-implied sd is x1.04 for gas. So the market sits inside the plausible vol range, not outside it. An edge that exists at one vol is not an edge.
2. **Cells that survive all three requested vols** and are above 2c: 44 of 2,136 (31 above 5c). All are on two rungs: gas MINM 3.30 (13 cells, YES side, 12-21 10:00-14:05Z) and diesel MINY 4.9 (64 cells, NO side). **None has 100 contracts at the touch** (median touch size 37 and 1 contract), 23 of the 44 survive if stale-anchor frames are dropped, **0 survive with a 100-contract touch**. See 3.2.
3. **The floor-tick tails** (1-3c quotes on far rungs; 657 "robust" cells, +0.7 to +0.9c each, 100k+ contracts at the touch) are positive only because the model prices them at about 0. They are a longshot-premium sale: 99c at risk for at most 0.93c. A calm/shock regime mixture built from the saved EIA aggregates gives 1.9-2.9% for MAXM 3.55/3.60, above break-even. Cannot be settled with the data in the repo.
4. **Bounds**: P(path) >= P(terminal) holds in **all 92 frames net of fees and gross** (0 of 1,896 pair-frames with a positive lock gross; best -1.0c). Mid-level breaches only on diesel MINY vs MON, at most 1.5c.
5. **Persistence**: robust >2c runs have median length 1.5 frames, longest 23 frames (a diesel NO rung with a 1-contract touch). **Sign stability**: stable by day within a vol variant, but not across variants (section 4).

## 1. Method (exact)

### 1.1 Data
`data/snaps/*/*.json.gz`: 92 frames, 2026-12-19 23:36Z to 12-21 22:17Z, 30-minute spacing, one weekend plus Monday. Fields yb, ya, ybs, yas, nb, na, vol24, oi, strike. `data/snaps` omits vol24 = 0 markets, so **every cell has vol24 > 0 by construction** (the "vol24 = 0 book" question cannot occur in this sample; the real question is touch size). Series: gas KXAAAGASMAXM / MINM / MAX / MIN (2,136 cells in all, with diesel), diesel KXDIESELMAXY / MINY; terminal ladders KXAAAGASM and KXDIESELMON (KXDIESELYE only for strikes MON lacks); anchors from KXAAAGASD/W and KXDIESELD/W.
Cell = (frame, listed market) with at least one side quoted: gas MAXM 289, MINM 548, MAX 437, MIN 201; diesel MAXY 212, MINY 449.

### 1.2 Per frame
- **Anchor** (the next AAA print, date from the ticker not `close`): the earliest-dated D ladder (else W) in the frame; rung mid = (bid+ask)/2, one-sided rung = midpoint of [bid,1] or [0,ask], monotone-fixed by pool-adjacent-violators, 0.5 crossing by linear interpolation. In the gap with no D/W listed (12-21 05:24-13:05Z, 15 of 92 frames) the last anchor is carried (stale; flagged `carry`).
- **Terminal law**: Dec 31 ladder, rungs mid + PAV, median by probit-linear interpolation between the two rungs bracketing 0.5 (no extrapolation), and a ladder sd from the probit slope over rungs with mid 3-97c. The drift implied by the ladder is mu = (median_T - anchor)/n, n = days from the anchor date to Dec 31 (9 to 11).
- **Walk**: S_0 = anchor + N(0, 0.25c); S_j = S_{j-1} + mu + s Z_j for j = 1..n; AAA posts one value a day, so max and min are taken over the n+1 values (exact discrete monitoring; no continuity correction needed). P(max >= K), P(min <= K) are Monte-Carlo fractions, common random numbers across frames and variants. A reflection-principle cross-check was not run separately (the walk is exact for the discrete monitoring the contract has).
- **Daily vol from EIA** (method): the weekly history files under `research/notes/p4-passthrough-calibration-2026-12-21/data/` **are not in the repo** (the repo's `.gitignore` rule `data/` swallows them; I searched the disk). I used the aggregates saved in that note's `results/out_*.json`: root-mean-square of Monday-to-Monday retail change, 2019-2026, n = 407 weeks (not de-meaned): **gas 7.30c, diesel 10.47c**. Daily sd = weekly / sqrt(7) (iid daily steps): **gas 2.76c/day, diesel 3.96c/day**. Variants: x0.7, x1.0, x1.3 (requested), x0.5 and x2.0 (extra), `L` = ladder-implied sd/sqrt(n) (uses no EIA input; gas about 2.9c/day, diesel about 2.4c/day), `t4` = x1.0 with Student-t(4) steps of equal sd.
  Calm comparison from the same files: 2024-25 weekly RMS 3.7-4.0c gas (1.4-1.5c/day, about x0.5), 2026 Mar-Jun shock 17.9c (6.8c/day).
- **Ratio variants `R`** (vol-light): p_R = [MC P(path)/MC P(terminal)] x [P(terminal) read from the Dec-31 ladder at the same strike], only where the strike is a rung or between two rungs whose mids are 3-97c. Only gas MINM 3.30 and diesel MINY 4.9 qualify (184 cells); every other rung is at the 1-3c floor where the ladder carries no information.
- **Running max/min so far** is not an input, on purpose: a listed, open rung has not been crossed (the past is a fact), so its P(YES) depends only on the future path from the current print. What I could and could not recover is in section 2.
- **Edge per contract, taker, held to settlement**: YES buy `p - ya - fee(ya)`; NO buy `(1-p) - na - fee(na)`, na = 1 - yes bid; fee = ceil_to_cent(0.07 x 100 x p(1-p))/100, i.e. `engine/fees.py` `fee_per_contract(lot=100)`; multiplier 1.0 and no maker fee on all these series. Ask-based edge already includes the half spread (edge versus mid = edge + half spread). A 1-contract order pays a 1c minimum fee: counts with that fee are in section 3.1. A bot that wants out before settlement pays the spread plus another fee.

## 2. What the ledger and the connector recover about "so far"

| Item | Result |
|---|---|
| `data/meta/settled.json` | 3 AAA/diesel D/W rungs only: KXDIESELD-26DEC21 T5.020 = 1, T5.025 = 0, KXDIESELW-26DEC21 T5.02 = 1, so **diesel 21 Dec in (5.020, 5.025]**. No gas D/W rung is settled in the ledger (no bot watched them: LESSONS P4-01). |
| Last D book before each event left the snapshots | gas D-20 median 3.3425 (3.340, 3.345]; D-21 3.3377 (3.335, 3.340]; D-22 (live) 3.3512 (3.350, 3.355]. Diesel D-20 5.0575, D-21 5.0222 (consistent with the settled rung), D-22 5.0120. These are the market's forecast hours before the print, not prints. |
| Dec max so far (gas) | **Not recovered**: bounded below by 3.4228 (Dec 13, AAA "week ago" figure quoted in CROSSTENOR-403, not re-opened by me) and above by 3.55, since MAXM 3.55 is open in all 63 frames in which it is listed. MAXM 3.40/3.45/3.50 return 404 from `get_market` (not listed). |
| Dec min so far (gas) | MINM 3.35 is **finalized YES, closed 2026-12-19T15:03:42Z** (`get_market`, fetched 23:05Z), so the min is below 3.35 and at or above 3.30 (MINM 3.30 still open). That also shows a crossed AAA path rung finalizes at the crossing, as BARRIER-504 noted (n = 2 now). |
| Yearly min/max | Yearly MIN 3.20/3.00/2.80 gas and MINY 4.9..3.7 diesel are open, so not crossed; the 2026 minimum since issuance is not recoverable here. |
| Dec 1 to Dec 12 prints | Not recoverable (the ledger starts Dec 19; the connector gives no history). |

None of this changes any price, because only open rungs are quoted. It matters for a rung that stays listed after being crossed (none seen: no listed path rung had a bid above 0.82, and MINM 3.35 closed).

## 3. Results

### 3.1 Cell counts (net taker edge, best side, all 2,136 cells; floor = quote mid under 3.5c or over 96.5c)

| Variant | cells >0 | >2c | >5c | body >0 | body >2c | body >5c | floor >0 |
|---|---|---|---|---|---|---|---|
| x0.5 (extra) | 1,280 | 453 | 253 | 464 | 453 | 253 | 816 |
| **x0.7** | 1,275 | 321 | 104 | 459 | 321 | 104 | 816 |
| **x1.0** | 1,146 | 233 | 75 | 381 | 232 | 75 | 765 |
| **x1.3** | 1,276 | 493 | 437 | 493 | 456 | 419 | 783 |
| x2.0 (extra) | 1,254 | 837 | 759 | 485 | 469 | 456 | 769 |
| L (ladder sd) | 1,184 | 311 | 68 | 428 | 308 | 68 | 756 |
| t4 | 1,063 | 145 | 47 | 305 | 145 | 47 | 758 |

With the 1-contract 1c minimum fee at x1.0: >0 797, >2c 189, >5c 68.

**Which cells make the >5c counts changes with the vol.** At x0.7: gas MIN(yr) NO 38, MINM NO 35, MINM YES 10, diesel MINY NO 21. At x1.0: MINM YES 49, MINY NO 26. At x1.3: MINM YES 262, MIN(yr) YES 58, MINY YES 92 and NO 25. The same strikes are sold at x0.7 and bought at x1.3. Cells above 5c at all three vols: 31 of 462 that exceed 5c at any of them.

**Robust cells** (same side positive at every one of x0.7, x1.0, x1.3): 738 >0 (81 body, 657 floor), **44 >2c, 31 >5c** (all body). Adding L and t4: 717 / 40 / 20.

| Robust (x0.7,x1.0,x1.3) | group, side | cells | median / max edge | touch size |
|---|---|---|---|---|
| body | gas MINM 3.30, YES | 13 | 10.1c / 10.9c | median 37, p10 1 |
| body | diesel MINY 4.9, NO | 64 | 2.2c / 8.2c | median 1, p90 14 |
| body | gas MAXM, NO | 4 | 0.9c | 11-13 |
| floor | MAXM / MIN(yr) / MAX(yr) / MINM / MAXY / MINY, NO | 657 | 0.7-0.9c, max 1.7c | median 20k |

**Informative cells only** (184 = gas MINM 3.30 and diesel MINY 4.9, where the Dec-31 ladder gives P at the strike):

| variant | >0 | >2c | >5c | mean model-mid (c) | share model > mid |
|---|---|---|---|---|---|
| x0.7 | 111 | 74 | 31 | -4.9 | 14% |
| x1.0 | 150 | 99 | 53 | +0.4 | 47% |
| x1.3 | 151 | 121 | 103 | +4.1 | 50% |
| L | 123 | 104 | 37 | +1.9 | 51% |
| R0.7 / R1.0 / R1.3 / RL | 35 / 49 / 93 / 54 | 21 / 29 / 51 / 25 | 14 / 19 / 31 / 16 | +0.7 / +3.3 / +5.4 / +0.6 | 53 / 82 / 90 / 53% |

Asking for liquidity: dropping floor-tick quotes, carry-anchor frames and touches under 100 contracts, the counts at x0.7 / x1.0 / x1.3 are 108 / 60 / 126 (>0), 88 / 27 / 123 (>2c), 6 / 7 / 109 (>5c); the 109 at x1.3 are YES buys on near-money MINM/MINY where the model sits above the book, and in the ratio variants it is **1 cell** (R1.0/R1.3; 1 at RL >0). The robust set has **0 cells** with a 100-contract touch outside the floor tick and the carry window.

### 3.2 The largest cells, liquidity and persistence

- **Gas MINM 3.30 YES, 13 robust cells: 9 in 12-21 10:00-14:05Z, 4 in 17:40-19:43Z with 1-10 contracts** (11 cells above 2c, best 10.9c): ask 0.34-0.36 against model 0.47 / 0.57 / 0.63 (x0.7/1.0/1.3), ladder-scaled R1.0 0.51. Touch 37 contracts (46.99 at 10:31Z), 1 contract from 13:35Z. Six of its 13 cells (10:00-12:34Z) fall in the **carry window** (anchor stale, D ladder not listed). The book then reprices to 0.19/0.22 by 20:14Z while the D-22 median rose from 3.334 to 3.351; a buyer at 0.35 marks about -14c at the bid by 18:42Z. This is the shape of an informed quote (the model's anchor was stale), not of a free edge.
- **Diesel MINY 4.9 NO** (64 robust body cells, best 8.2c): NO ask 0.20-0.26, **YES bid size 1.0 contract in most frames** (that is the NO ask size), vol24 650-900. Model p about 0.69 (EIA/L) against a YES mid 0.74-0.82. But the R variants say YES is **not** overpriced (R1.0 0.77-0.82), and the diesel EIA vol does not reproduce the diesel ladder (section 5). Not a robust sign.
- **Floor-tick NO sells** (MAXM 3.60-3.80, MAXY 6.6/6.8, MINY 4.1, MINM 3.05-3.10, MIN(yr)): YES bid 0.01 against 100k-240k contracts, NO at 0.99, model p about 0, edge 0.9c after a 0.07c fee. Break-even P(YES) 0.93%. The model's probability for MAXM 3.55 is 0.05% / 1.1% / 4.6% at x0.7/x1.0/x1.3 and 17% at x2.0; for MAXM 3.60 0.0% / 0.2% / 1.4% / 9.4%. At x2.0 the same rungs flip to a YES buy. Mixture illustration (88% calm 1.46c/day, 12% shock 6.8c/day, weights from the share of 2024-26 test weeks that were the 2026 Mar-Jun shock, not estimated): P(max >= 3.55) 2.9%, 3.60 1.9%, 3.80 0.2%, P(min <= 3.20) 4.3%, against quotes of 1-3c. The market's tail price is within that range and I cannot reject it.
- **Persistence** (runs of consecutive frames in which one market-side keeps the robust edge): threshold >0: 29 runs, median 9 frames, longest 85 (floor NO sells); >2c: 8 runs, median 1.5, longest 23, 3 runs of 4+ frames, 1 of 12+; >5c: 6 runs, median 2.5, longest 15. The long runs are the diesel 1-contract rung and the floor tails. A 1-contract touch persisting for 85 frames is a template quote with no flow, not a stale quote anyone can hit (LESSONS "eligibility").

### 4. Sign of the model-minus-market error (body quotes with both sides; c; per day 12-20 / 12-21)

| group | n | x0.7 | x1.0 | x1.3 | L | R1.0 |
|---|---|---|---|---|---|---|
| gas MINM | 260 | -4.8 (-7.2 / -1.9) | +5.8 (+3.3 / +8.8) | +14.3 | +7.2 | +3.7 (0.7 / 6.8) |
| gas MIN(yr) | 84 | -7.5 | -0.8 | +7.7 | +0.8 | n/a |
| gas MAXM | 7 | -3.5 | -2.7 | -0.1 | -2.5 | n/a |
| diesel MINY | 184 | -5.2 | -2.1 | +1.9 | -5.4 | +2.9 |

Within one variant the sign is stable by day (MINM x1.0 positive on both days, 97.7% of cells; x0.7 negative, 90% of cells), so a bot that trusted one vol would be systematically one-sided, exactly the "biased model passes every leg on the far side of its bias" failure (LESSONS, P4-06). Zero crossing of the mean error: gas MINM x0.84, gas MIN(yr) x1.03, gas MAXM x1.31 (7 cells), diesel MINY x1.16 (but the ladder says x0.60 for diesel). Floor-tick quotes: model minus mid is -0.7 to -2.1c at x0.7-x1.0 (model near 0, mid at the 1c floor) and turns positive at x2.0 (+4.9 to +5.2c on MAXM/MINM).

### 5. The model does not reproduce its own terminal ladder for diesel

Model N(median_T, s sqrt(n)) against the ladder rung mids (276 rungs per product, mid 3-97c), mean error / mean absolute error in c:
gas x0.7 -1.7 / 3.8, x1.0 -0.2 / 3.1, x1.3 +1.9 / 6.5, L +0.2 / 3.3; **diesel x1.0 +0.7 / 11.5**, x1.3 +2.1 / 15.9, x0.7 -0.8 / 5.1, L -1.2 / 3.5.
For gas the EIA vol at x1.0 is as good as the ladder's own sd (ladder is x1.04 of it). For diesel the EIA vol is about 1.7x the ladder's (ladder sd of Dec-31 6.4-8.1c against 11.9-13.1c from EIA), so the diesel x1.0 and x1.3 columns are not credible and every diesel number should be read from L/R. Also, rung error of 3c MAE at the terminal is the same size as the edges claimed; LESSONS asks that an edge above twice the held-out error be treated as a bug, and the only cells above 6c (MINM 3.30 at 10c, diesel MINY 4.9 at 8c) are the stale-anchor and 1-contract ones.

### 6. Logical bounds net of fees (lock = both legs bought at the ask)

| path | against | pair-frames | gross >0 | net >0 | best gross | mid below bound |
|---|---|---|---|---|---|---|
| gas MAXM | KXAAAGASM, K2 >= K1 | 362 | 0 | 0 | -1.0c | 0 |
| gas MINM | KXAAAGASM, K2 <= K1 | 463 | 0 | 0 | -1.0c | 0 |
| gas MIN(yr) | KXAAAGASM, K2 <= K1 | 114 | 0 | 0 | -6.0c | 0 |
| gas MIN(yr) | MINM, same K | 160 | 0 | 0 | -2.0c | 0 |
| diesel MINY | KXDIESELMON | 264 | 0 | 0 | -3.0c | 2 (max 1.5c) |
| diesel MINY | KXDIESELYE | 533 | 0 | 0 | -1.0c | 0 |

P(max >= K) >= P(Dec 31 >= K) and the min mirror hold in every frame, net of fees and gross, at every strike pair the two ladders share (the same-strike rungs 3.60/3.70/3.80 included; the MAXM rungs sit at or above the terminal at the one-tick floor). The 2 diesel mid breaches are inside the spread. Gas/diesel yearly MAX rungs (4.6+/6.6+) have no common strike with a terminal rung at or above them.

### 7. Daily vs weekly ladders (extra, one table)
Ladder medians in the last 16 frames (12-21 14:36-22:17Z, D-22 / W-28 / M-31) give gas 3.3424 / 3.3350 / 3.3457 at 16:39Z and 3.3501 / 3.3638 / 3.3670 at 21:16Z: implied drift from the D-to-W and D-to-M medians agrees to within 0.04-0.16c/day (+0.23 and +0.19 c/day at 21:16Z; -0.12 and +0.04 at 16:39Z). Diesel: D-22 5.0042, W-28 4.8968, M 4.8668 at 14:36Z, drifts -1.79 and -1.53 c/day, consistent. The three ladders imply the same path; there is no ladder-versus-ladder gap to trade. The drift itself is not pass-through-like: the D-22 median moved +1.9c in 9 hours on 12-21 while the EIA-calibrated forecast says -5c a week.

## 8. Doubts and what I could not verify

1. **The EIA weekly history files are not in the repo** (gitignored), so the vol comes from saved RMS aggregates, not from rerunning the history. The weekly RMS is not de-meaned, includes the 2022 and 2026 shocks and treats daily steps as iid; AAA daily changes are autocorrelated and the three latest daily steps on record were -0.67c (AAA page 12/19 to 12/20, quoted in CROSSTENOR-403), -0.43c and +1.3c (D-ladder medians). The multipliers x0.7-x1.3 do not span the calm regime (x0.5 is the calm figure) or the shock (x2-x2.5).
2. **Floor-tick tails** need a tail probability of 0.9% or less; the sample gives no data on AAA jumps. The mixture weights are my illustration.
3. One weekend and one Monday, 92 autocorrelated frames, one Dec 31 window, **no path market has settled**; the cell counts are counts of quotes, not independent trades. Frames are 30 minutes apart; the touch sizes are only the best level, deeper depth is not recorded (snaps hold no `nbs/nas`; NO sizes are the YES bid side).
4. 15 of 92 frames use a carried anchor (stale by up to 8 h); the biggest gas cells sit there.
5. The terminal median comes from rungs spaced 0.1 apart (about one sd), probit interpolation; the terminal-law shape is skewed (rung probit slopes imply 6.4c on the lower and 8.1c on the upper side), and the normal-step walk cannot reproduce that; the ladder-ratio variants exist for that reason but cover two strikes.
6. The path rule says "AAA reports ... at any time" and finalizes at the crossing (MINM 3.35 closed 12-19T15:03Z); I assumed one AAA value per day and that Dec 31's value counts for the path markets (expiry 2027-01-01). Reading-time differences with the terminal 15:00Z reading are not resolved.
7. Memory-based facts used: none. Level facts quoted from CROSSTENOR-403 (AAA page 3.4228 on 12/13) were not re-opened.

## 9. What would settle it

- An AAA **daily print history** (2015-2026): estimate daily sd, autocorrelation and the 9-day jump frequency, then replay "touch probability / terminal probability" empirically as a function of distance. That removes the vol multiplier and the tail question.
- The Dec 31 **settlements** of these six events (1 January 2027) and at least 30 settled path events (BARRIER-504 asks the same).
- Recorded **depth** (not just the touch) and 2-minute frames in the 06:00-14:00Z window, to see whether the 12-21 MINM 3.30 0.35 quote was informed or stale.
- The EIA weekly files committed (or a note-local allow-list in `.gitignore`).

## 10. Rule for a developer
None: no EDGE. If P5/P4 revisit: (a) never trade a path rung off a carried anchor; (b) report any path-vs-terminal claim at ladder-implied vol and at two other vols and drop it if the sign changes; (c) a touch under 100 contracts or a floor-tick quote is not eligible.
