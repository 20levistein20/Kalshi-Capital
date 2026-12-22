# P7-01's seven open YES copper rungs: pre-registered forecast and scoring rule (frozen 2026-12-22, before the D22 and weekly closes)

Author: quant, desk P7. Measurement and forecast only: no edge claim, nothing seated, nothing under `data/`, `engine/`, `fund/`, `config/`, `scripts/`, `tests/` or another desk touched.

**Frozen on snapshot tick 2026-12-22T17:46:40.957Z** (`data/snaps/2026-12-22/1746.json.gz`, sha256 `52c35ff5c8253649…`; the newest tick when this was written, 17:56Z). Copper perp at that tick: ref **5.4500**, bid 5.4475 / ask 5.4485 / mark 5.4481. The note is only a pre-registration if it is **committed before the D22 close (22:00Z today)**; the git commit time is the second timestamp.

Reproduce: `python3 -I research/notes/code/p7_p701_prereg.py` (writes `research/notes/p7-p701-preregistered-2026-12-22.frozen.json`; `--check` recomputes and compares, last run: reproduced exactly). Output: `research/notes/code/p7_p701_prereg.out.txt`. Every number below is printed there. A separate Monte Carlo written in the shell (not saved in the repo; 3 seeds × 4M paths, vol 0.26, offset 0) gave position mean −143.8 / −143.9 / −143.8, sd 356.5, P(<0) 0.631, against the script's −143.91 / 356.53 / 0.631.

## 1. The open lots (fills minus settles, equal to `data/accounts/P7-01.json` position by position)

| rung (all YES, taker) | lots | avg cost | buy fee | bid / ask at the tick |
|---|---|---|---|---|
| KXCOPPERD-26DEC2217-T5.42 (D22, closes 22:00Z) | 151 | 0.78 | 1.82 | 0.85 / 0.88 |
| KXCOPPERD-26DEC2217-T5.44 | 170 | 0.69 | 2.55 | 0.59 / 0.63 |
| KXCOPPERD-26DEC2217-T5.46 | 197 | 0.59 | 3.34 | 0.24 / 0.27 |
| KXCOPPERW-26DEC2413-T5.35 (weekly, 12-24 18:45Z) | 138 | 0.86 | 1.17 | 0.81 / 0.84 |
| KXCOPPERW-26DEC2413-T5.38 | 147 | 0.80 | 1.65 | 0.72 / 0.75 |
| KXCOPPERW-26DEC2413-T5.41 | 163 | 0.72 | 2.31 | 0.62 / 0.65 |
| KXCOPPERW-26DEC2413-T5.44 | 185 | 0.63 | 3.02 | 0.50 / 0.52 |
| **total** | **1,151** | cost $821.50 | **$15.86** | |

The 4 D21 rungs (582 lots) already settled and are not in the position. Marked at the bid the position is −$134.39 gross, −$150.25 net of the buy fees (computed here from the tick's quotes; a mark, not a result).

## 2. Model, rule and grid (declared now)

- **Rule text** (Kalshi `get_market`, `rules_primary` / `rules_secondary`, read through the public connector 17:51Z for KXCOPPERD-26DEC2217-T5.46 and KXCOPPERW-26DEC2413-T5.44): "close price of the 1-minute candlestick for copper … is **above** K USD/Lbs" and "The settlement value is **rounded to the nearest 2 decimal places**". So YES ⇔ round(S, 2) > K ⇔ **S ≥ K + 0.005**. `data/meta/rules.json` carries only the primary sentence; the rounding sentence rests on the connector read. This term is in all 10 cells (rule text, not a grid axis).
- **P(YES)** = `engine.sdk.prob_above(centre, K + 0.005, t, vol)`, the driftless lognormal N(d2) the strategy uses. Centre = perp `ref` + offset.
- **Time to close**: calendar hours minus `closed_hours()` imported from `strategies/p7_industrial/p7_copper_ladder_fair.py` (weekend closure Fri 22:00 to Sun 23:00 UTC), floor 0.05 h, over `YEAR_S`. D22: 4.2220 h, closed 0.00 h, t = 0.00048196 y. Weekly: 48.9720 h, closed 0.00 h, t = 0.00559041 y (no closure before 12-24).
- **GRID (10 cells)**: vol ∈ {0.18, 0.22, 0.26, 0.295, 0.33} × centre offset ∈ {0.0c, −0.5c}. The vol is the same for both events.
- **How the −0.5c cell reads (my interpretation, flagged for the PM)**: LADDERFAIR-714 fitted the −0.5c without a rounding term, and OVERREACT-831 argues that fitted offset *is* the half tick. With the rounding term already in every cell, the −0.5c column is therefore an **additional** Pyth-minus-perp basis, i.e. about −1.0c from K in total. The two unranked reference rows (vol 0.295, no rounding term) show the equivalence: continuous at −0.5c is EV −156.40, rounded at 0.0c is −156.49. If the PM reads the offset differently it has to be declared before 22:00Z; after the outcome it cannot be changed. A parallel measurement from settled brackets (`research/notes/p7-copper-settlement-basis-2026-12-22.md`, another quant's, untracked when I wrote this) finds the basis intervals uninformative (2c-wide, n = 3); I did not use it.
- **One close per event**: the rungs of an event are nested and perfectly correlated. D22 (S1) and the weekly (S2) are two closes of one path: S2 | S1 is lognormal over the remaining 44.75 trading hours at the same vol. The joint pmf over (D22 rungs YES, weekly rungs YES) is a quadrature on a 0.001 grid of S1 (residual mass under 1e-14; marginals match the analytic class probabilities to 2e-6; the position mean equals the sum of the rung EVs to under a cent).

## 3. Per-rung P(YES), rounded rule

| rung | offset | 0.18 | 0.22 | 0.26 | 0.295 | 0.33 | quote mid |
|---|---|---|---|---|---|---|---|
| D22 T5.42 | 0.0c | 0.8773 | 0.8288 | 0.7889 | 0.7601 | 0.7360 | 0.865 |
| D22 T5.44 | 0.0c | 0.5911 | 0.5744 | 0.5628 | 0.5551 | 0.5490 | 0.610 |
| D22 T5.46 | 0.0c | 0.2427 | 0.2838 | 0.3141 | 0.3345 | 0.3509 | 0.255 |
| W T5.35 | 0.0c | 0.9032 | 0.8556 | 0.8146 | 0.7841 | 0.7581 | 0.825 |
| W T5.38 | 0.0c | 0.8119 | 0.7646 | 0.7282 | 0.7030 | 0.6822 | 0.735 |
| W T5.41 | 0.0c | 0.6815 | 0.6493 | 0.6262 | 0.6107 | 0.5982 | 0.635 |
| W T5.44 | 0.0c | 0.5245 | 0.5190 | 0.5150 | 0.5122 | 0.5099 | 0.510 |
| D22 T5.42 | −0.5c | 0.8236 | 0.7762 | 0.7395 | 0.7140 | 0.6930 | 0.865 |
| D22 T5.44 | −0.5c | 0.4992 | 0.4990 | 0.4989 | 0.4987 | 0.4986 | 0.610 |
| D22 T5.46 | −0.5c | 0.1762 | 0.2232 | 0.2594 | 0.2846 | 0.3051 | 0.255 |
| W T5.35 | −0.5c | 0.8910 | 0.8426 | 0.8017 | 0.7717 | 0.7464 | 0.825 |
| W T5.38 | −0.5c | 0.7929 | 0.7471 | 0.7124 | 0.6884 | 0.6689 | 0.735 |
| W T5.41 | −0.5c | 0.6568 | 0.6284 | 0.6081 | 0.5946 | 0.5838 | 0.635 |
| W T5.44 | −0.5c | 0.4973 | 0.4967 | 0.4961 | 0.4956 | 0.4951 | 0.510 |

At −0.5c the centre 5.445 sits exactly on the D22 T5.44 threshold (5.445), so that rung is a coin flip whatever the vol. The mids are the 17:46 frame's (ladder fetched about 100 s after the perp quote). Rung-mid implied vols (offset 0 / −0.5c, diagnostic only, section 6 of the output): D22 0.19 / 0.15 / 0.19 on T5.42 / T5.44 / T5.46 (T5.44 not solvable at −0.5c), weekly 0.25 / 0.25 / 0.24 / 0.33. They are not fed into any cell.

## 4. Headline: hold-to-settle EV of the whole position, net of the $15.86 buy fees already paid (EV net, $)

| vol | offset 0.0c | offset −0.5c |
|---|---|---|
| 0.18 | **−104.48** | −154.83 |
| 0.22 | −126.32 | −170.93 |
| 0.26 | −143.91 | −183.53 |
| 0.295 | −156.49 | −192.41 |
| 0.33 | −167.02 | −199.79 |

Reference (unranked, no rounding term, vol 0.295): offset 0.0c −120.86, offset −0.5c −156.40. EV break-even vol (rounded rule): 0.0512 at offset 0.0c; none at −0.5c (negative for every vol). All 10 cells are negative. The earlier desk figure (+$28 to +$69 at vol 0.22 to 0.26, desk book 00:30Z) was struck with the perp at 5.4917; the ref is now 5.4500 and I did not recompute their number, so the sign change is a spot move and not a vol finding. Across the vol grid the EV moves by $62.54 at offset 0.0c and $44.96 at −0.5c; the −0.5c offset costs $32.76 to $50.35 at a given vol, so on today's spot the two axes matter similarly in dollars.

## 5. Position distribution (joint over both closes; $ net of fees paid)

| cell | mean | sd | P(<0) | p05 | p25 | p50 | p75 | p95 |
|---|---|---|---|---|---|---|---|---|
| 0.18 / 0.0c | −104.48 | 310.83 | 0.611 | −686.36 | −319.36 | −53.36 | 116.64 | 313.64 |
| 0.18 / −0.5c | −154.83 | 314.64 | 0.680 | −699.36 | −389.36 | −68.36 | 116.64 | 313.64 |
| 0.22 / 0.0c | −126.32 | 337.65 | 0.622 | −699.36 | −389.36 | −53.36 | 116.64 | 313.64 |
| 0.22 / −0.5c | −170.93 | 340.73 | 0.678 | −837.36 | −401.36 | −68.36 | 116.64 | 313.64 |
| 0.26 / 0.0c | −143.91 | 356.53 | 0.631 | −837.36 | −389.36 | −68.36 | 116.64 | 313.64 |
| 0.26 / −0.5c | −183.53 | 358.99 | 0.678 | −837.36 | −516.36 | −204.36 | 116.64 | 313.64 |
| 0.295 / 0.0c | −156.49 | 368.77 | 0.638 | −837.36 | −401.36 | −68.36 | 116.64 | 313.64 |
| 0.295 / −0.5c | −192.41 | 370.80 | 0.679 | −837.36 | −516.36 | −204.36 | 116.64 | 313.64 |
| 0.33 / 0.0c | −167.02 | 378.28 | 0.644 | −837.36 | −516.36 | −181.36 | 128.64 | 313.64 |
| 0.33 / −0.5c | −199.79 | 379.96 | 0.680 | −837.36 | −516.36 | −204.36 | 116.64 | 313.64 |

Support: min −837.36 (everything NO) to max +313.64 (everything YES). Quantiles are of a discrete pmf on 20 outcomes, so they jump. **P&L by settlement outcome** (rows: D22 rungs YES, lowest strikes first; columns: weekly rungs YES; the same in every cell):

| | k2=0 (S2 < 5.355) | k2=1 (5.355–5.385) | k2=2 (5.385–5.415) | k2=3 (5.415–5.445) | k2=4 (≥ 5.445) |
|---|---|---|---|---|---|
| k1=0 (S1 < 5.425) | −837.36 | −699.36 | −552.36 | −389.36 | −204.36 |
| k1=1 (5.425–5.445) | −686.36 | −548.36 | −401.36 | −238.36 | −53.36 |
| k1=2 (5.445–5.465) | −516.36 | −378.36 | −231.36 | −68.36 | 116.64 |
| k1=3 (≥ 5.465) | −319.36 | −181.36 | −34.36 | 128.64 | 313.64 |

The position is net positive only in three of the 20 outcomes: both closes at or above 5.445 (+116.64); D22 at or above 5.465 with the weekly at or above 5.415 (+128.64) or 5.445 (+313.64). Probabilities of each outcome class, and the settlement-price quantiles per cell, are sections 5c and 5d of the output.

## 6. The scoring rule (declared now; no winner is chosen now)

**Inputs after the events.** `bash scripts/sync_data.sh` (a separate step; the scorer never fetches), then `python3 research/notes/code/p7_p701_score_after_settle.py`. It reads the frozen JSON, `data/meta/settled.json` and `data/fills/*.jsonl`. Optional `--extra FILE.json` takes neighbouring-rung results the PM reads by hand from the public connector (`get_market` `result`), because the ledger holds only rungs the fund traded; the printout labels them EXTERNAL. If an event is not fully settled in `data/` the scorer prints PENDING and leaves it out of every total.

1. **Realised P&L** of the frozen lots = Σ lots × (1{YES} − avg) − buy fee, per rung, per event, total; cross-checked against the ledger's settle rows when they exist; a warning prints if a sell fill appears on a frozen rung. The same realised number is compared with every cell's EV.
2. **Outcome class per event** = k, the number of the held rungs that settled YES (the k lowest strikes; rung results are nested because there is one close). Check printed: results must be nested.
3. **Log score**: s(cell, event) = ln P_cell(k) using the class probabilities in section 5c of the output (stored in the frozen JSON). L(cell) = s(D22) + s(weekly). Not a sum over rungs, which would count one close up to four times.
4. **n_eff**: one close is n_eff 1 per event, so D22 plus the weekly is **n_eff 2**. L is descriptive. A higher L is not evidence that a vol input or a centre offset is right and by itself justifies no change to any bot parameter, rung, size or seat. The other copper closes in the ledger (D21 and earlier) were not forecast in advance and are not part of this score.
5. **Falsification F1 (the only statement allowed)**: a cell is falsified on an event if it assigned under 5% to what happened, taken on the finest outcome the data show: the realised bracket of the whole settled ladder (highest YES strike and lowest NO strike, S ∈ [Ka + 0.005, Kb + 0.005)), or the held-rung class if no neighbours are available.
   - **Limit stated now**: on the held-rung classes no cell can fall under 5% (smallest class probability any cell gives: 0.1227 for D22, 0.0759 for the weekly), so F1 can fire only with ladder neighbours. In the ledger alone the neighbours are missing unless the fund held them (D21 had no NO rung in `data/`), so the PM should read the adjacent rung from the connector and pass it with `--extra` or F1 is vacuous.
   - **False-alarm rate**: even if a cell were exactly true, a 5% test on a bracket 2c (D22) or 3c (weekly) wide fires with probability 0.023 to 0.128 (D22) and 0.043 to 0.131 (weekly) across the 10 cells, because the bracket's mass is small in the tails. So one F1 hit is weak. The scorer prints **F2** beside it, the calibrated companion: the realised bracket lies wholly beyond the cell's 2.5% or 97.5% quantile (false-alarm 5% by construction). F1 and F2 on both events for the same cell would be the strongest statement this sample can make; F1 or F2 on a single event is a flag only.
6. **Ranking**: among cells not falsified by F1, the highest L is "ahead on this sample"; every cell within ln 2 = 0.693 nats of it is called indistinguishable from it (a likelihood ratio under 2). The largest gap that any two cells can open on one class is 0.917 nats (D22) and 0.963 nats (weekly), at most 1.880 nats on both events, so a gap above the tie band needs both events to land in classes where the cells disagree most. The scorer also prints axis means (vol averaged over offsets; offset averaged over vols).
7. **Not allowed afterwards**: adding vols or offsets, changing the rounding term, switching the centre from `ref`, choosing a different class partition, dropping an event, or re-reading F1/F2. The two reference rows are unranked. The score cannot say "0.18 was right" or "0.295 was right"; at most "this cell's probabilities were not contradicted by two closes".

## 7. What I could not verify

- Pyth's 1-minute copper close against the perp ref: no Pyth series in `data/`, so the settlement basis is the open question this forecast leaves open (the −0.5c column is a hypothesis, not a measurement). Rounding mode at an exact half cent is unverified (measure-zero here).
- The tick is stamped at tick start while the rung quotes were fetched about 91 to 121 s later (LESSONS); the ref is the perp's at that tick. A newer tick (18:16Z) may exist when the PM reads this; the frozen forecast deliberately does not move.
- Whether `data/meta/settled.json` will contain all 7 rungs and the ladder neighbours after settlement, and how soon: it held only the 4 traded D21 rungs after D21. The scorer reads the ledger's settle rows as a fallback. Untested against a real D22 settlement; tested against synthetic result files in the scratchpad (full, partial, absent and tail-event cases ran without error).
- The scorer's `--extra` results are external reads and not the ledger; I could not exercise that path with real data.
- The vol is annualised on the strategy's calendar-year convention with trading hours only for t; if the market's own clock counts overnight hours differently, every cell's P would shift slightly. The rule text says the candle is at 17:00 EST (22:00Z) and 13:45 EST (18:45Z), which I used.
- The EV figures take the lognormal as given; they say nothing about the fat tails the 7-day hourly vol already contains (one hour carries 23% of its variance, LADDERFAIR-714).
