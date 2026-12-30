# P4: what a passive quote JOINING the best bid would have got on the AAA gasoline / diesel ladders (2026-12-30)

Quant P4, a measurement with no bot. Paper fund; read-only on `data/` (`engine.panel`, `engine.fees`); no order, no account call, no connector call.
**A first look on 7.67 hours of evening and overnight (12-29 19:05Z to 12-30 02:46Z), 0 completed close days, so every cell below is a LEAD.**

Everything is in one script and its saved output (the window is pinned, so it re-runs byte for byte; I ran it twice and diffed):

```
python3 research/notes/p4-aaa-passive-flow-2026-12-30.py > research/notes/p4-aaa-passive-flow-2026-12-30.out.txt
python3 research/notes/p4-aaa-passive-flow-2026-12-30-crosscheck.py     # separate loop, shares no helper; prints 98 91 12 8378 and the 12 fills' +30 min markouts
```

Section commands below: `sed -n '/^\[(a)\]/,/^\[(b)\]/p' research/notes/p4-aaa-passive-flow-2026-12-30.out.txt` (and `(b)`, `(c)`, `(d)`, `(e)` the same way; `[0]` is the sample).
`--end all` extends the window to every frame there is. Section (c) is the only one that changes by itself (it reads `panel.outcomes` with no date cut).

## What was measured (definitions fixed before the first number)
- Rows: `panel.frames(DATA, fine=True, steps=True)` rows with `pv` (book before = `pv`, row = book after, contracts = `vol - pv[1]`, `last`). Series: KXAAAGASD, KXDIESELD, KXAAAGASW, KXDIESELW, KXAAAGASM (the P4 list in `config/fund.json` `universe.series_by_pod['P4']` that the frames hold with `pv` rows; the rest of that list and 55 other AAA/diesel series, 1,004 rows, are counted and not studied).
- Maker fee verified in the records (`m.fee[2]`): none on KXAAAGASD/W, KXDIESELD/W; **charged on KXAAAGASM** (104 rows), applied through `engine.fees` to its fills (`[0]`).
- Eligible interval: pv book two-sided, YES mid 15 to 85c, spread at most 2c.
- Quote: a YES bid joining `pv yb` (queue ahead `pv[4]`) and a NO bid joining 100 - `pv ya` (queue ahead `pv[5]`). Fills on the one print per tick: YES bid iff `last <= B`, NO bid iff `last >= pv ya` (at = equal, through = past it). **Queue rule (primary)** = max(0, step - displayed queue ahead), counted only if at least 1 contract; **optimistic bound** = the whole step, queue ignored. Unlimited quote size.
- Markout = later mid minus fill price (YES), (100 - later mid) - fill price (NO); post-trade book (the row itself), +2 min (next tick window [105, 240] s from the row ts), about +30 min ([29.75, 60] min). Settlement P&L, pairs (FIFO in contracts within 1800 s, P&L 100 - B - N - fees) and the pull rule (previous frame's perp `ref`, move over the 10 minutes before it, > 10 bps; RBOB for gasoline, KXDIESELFUTURE for diesel) as in the script docstring.
- Statistics: unit = close day (UTC date of the close); weights = fill contracts; cluster-robust SE over close days. **No SE and no t are printed with fewer than 5 close days** (with 2 to 4 clusters the formula gives nonsense such as t = -1,926 on 3 clusters, seen in a first draft); the code is selftested at G = 2. Today the largest cell has 3 close days, so I quote no t.

## Coverage
| | |
|---|---|
| pv rows of the 5 series / eligible / intervals with a fill (step ≥ 1 contract) | 620 / 98 / 91 (`[0]`) |
| first pv row, last frame | 12-29 19:05:35Z, 12-30 02:46:05Z = 7.67 h; evening and night in the US, no US daytime |
| close days of the eligible rows | 12-30 (KXAAAGASD), 12-31 (KXAAAGASM), 2027-01-04 (KXAAAGASW, KXDIESELW). **0 completed** |
| KXDIESELD | **0 eligible rows** of 114 pv rows (92 mid outside 15-85c, 18 spread over 2c, 4 one-sided). The diesel daily had no mid-priced tight rung in the window |
| KXAAAGASD | 16 eligible of 295 (207 outside 15-85c): the daily ladder sits at its tails |
| perps over the window | RBOB -43 bps, diesel -85 bps (one-way); `ref_ts` was never more than 0.09 s newer than the frame ts (1 frame of 242), 29 frames carry `stale_ref` |

## (a) Fills (`[(a)]`)
Every trade in a 1-2c wide book is at the bid or the ask, so the optimistic bound is simply "a trade": 91 of 98 eligible intervals. **The queue is what matters.**

| rule | intervals with a fill | contracts | YES bid | NO bid |
|---|---|---|---|---|
| optimistic bound (queue ignored) | 91 | 23,689 | 42 fills, 10,525 | 49 fills, 13,164 |
| **queue ahead = displayed size** | **12** | **8,378** | 5 fills, 3,656 | 7 fills, 4,722 |

- Of the 8,378 queue-rule contracts, 8,078 are prints THROUGH the joined price and 300 are prints AT it: the displayed queue (median queue ahead per rung and side: 50 to 2,400 contracts, `[(a)]` by-rung table) is cleared only by sweeps.
- By series (queue rule, fills / contracts): KXAAAGASD 5 / 255, KXAAAGASW 2 / 1,174, KXDIESELW 1 / 50, KXAAAGASM 4 / 6,900, KXDIESELD 0. Each is one close day: **1 close day per series, 3 pooled, LEAD**. By close day: 12-30 255, 12-31 6,900, 2027-01-04 1,224.
- **Concentration**: the biggest fill is 50% of the queue-rule contracts, the top 3 are 92%, effective number of fills 2.8; KXAAAGASM alone is 82% (6,900 of 8,378). Read the contract totals as four or five trades. The per-rung table (every rung, by side) and a table of all 12 fills with their markouts are in `[(a)]`.
- 12 queue-rule fills out of 91 trade intervals: **13%** of the intervals a joiner would have been touched by actually reached it.

## (b) Adverse selection (`[(b)]`), cents a contract against the fill price, + = the passive side keeps money
Queue rule, contract-weighted (3 close days, 12 fills; half-spread kept at the join +0.66c):

| | post-trade | +2 min | +~30 min |
|---|---|---|---|
| both sides | -4.70 | -5.99 (6 of 12 have a later book) | -6.91 (12 of 12) |
| YES bid (5 fills) | -1.95 | -3.47 (3/5) | -2.08 |
| NO bid (7 fills) | -6.83 | -7.43 (3/7) | -10.65 |
| both sides, one vote per fill | -2.00 | -4.08 (6/12) | -2.25 |

- Optimistic bound (91 fills, 23,689 contracts, 3 days): contract-weighted -2.86 / -4.92 (29 of 91) / -4.34; one vote per fill about zero (-0.05 to -0.34 post-trade by pull state, `[(e)]`).
- **The quote that is reached is run over; the quote that is not reached would have kept the half-spread.** Optimistic fills split by what the queue rule says: the 79 prints that do not reach a joiner (8,332 contracts) mark -1.42 / -1.26 / +0.53 (post-trade, +2 min, +30 min); the 12 that do mark -3.65 / -6.17 / -6.89 (whole-step weights). By step size (optimistic bound, contracts of the step): 1-10: +0.26 / +0.44 / +0.69; 10-100: +0.14 / +0.31 / +0.39; 100-1,000: -0.34 / -1.61 / +0.86; 1,000 and over (7 fills, 16,939 contracts): -3.90 / -6.28 / -6.30. Small prints do not move the book and the passive side keeps about the half-spread; sweeps do and are what a queue lets through. This is mechanical in part (a print through the level moves the book by construction), so it is a statement about which fills a joiner gets, not a leak that a smarter quote avoids.
- The +2 min cell is a selection (a market far from its close is seen again within 2 minutes only if it traded again): 6 of 12 queue-rule fills and 29 of 91 optimistic ones have it. The post-trade and +30 min books do not have this problem (12 of 12; 86 of 91).
- Not a result: 3 close days, 12 fills that are 2.8 effective, one-way perp (-43 bps RBOB). The YES/NO asymmetry (NO -6.8 against YES -2.0) is two series' sweeps and cannot be told from the one-way move yet.

## (c) P&L to settlement (`[(c)]`)
**Not computable: 0 of the 12 queue-rule fills (0 of 91 optimistic) are in a settled market**; `panel.outcomes` holds results only up to the 12-29 events, and the nearest close here is the 12-30 daily (close 04:59Z; the 12-29 event's result is stamped 12-29 13:59Z). The code path (YES: 100*res - B - fee, NO: 100*(1-res) - N - fee, by close day) is in place and prints when results exist; rerun with `--end all` after the 12-30 event settles. Labelled NOT settlement: the same fills marked at the last recorded best bid (the fund's marking rule, hours before the close): queue rule -5.75c a contract over 12 fills (KXAAAGASD +7.37c on 255 contracts, KXAAAGASM -7.04c on 6,900, KXAAAGASW -0.97c on 1,174, KXDIESELW -8.00c on 50); optimistic bound -6.28c over 91 fills. Only KXAAAGASM carries a maker fee in these.

## (d) Completed pairs (`[(d)]`): both sides of the same rung within 30 minutes
| rule | rungs with a fill | rungs with both sides at any time | rungs with a completed 30-min pair | pair events | paired contracts (1 YES + 1 NO) | leg contracts in pairs, share of filled | pair P&L |
|---|---|---|---|---|---|---|---|
| queue rule | 5 | 2 | **1 (20%)** | 2 | 30 | 60 of 8,378 = 0.7% | **-0.07c a contract = -$0.02** (KXAAAGASD, 1 close day) |
| optimistic | 9 | 8 | 6 (67%) | 31 | 841 | 1,682 of 23,689 = 7.1% | +0.22c = +$1.84 (3 days): KXAAAGASD -0.93c (327), KXAAAGASW +0.52c (314), KXDIESELW +2.00c (116), KXAAAGASM +1.12c (84, fee in); 8% of paired contracts negative |
- At the displayed queue the quote is almost never a pair: 99.3% of the filled contracts are the naked remainder, which is a directional bet on the next move (Batch 12 rule 1). Censoring: pv rows stop 3 h before the close and the window ends at 02:46Z; restricting to first legs with 30 full minutes left changes nothing (30 paired contracts, 0.4%).
- Ignoring the queue, pairs earn a 0.2c average on 841 contracts, well under the 1-2c spread (my reading, not tested: the book moves between the two legs; 8% of paired contracts are negative).

## (e) The pull rule (`[(e)]`): perp moved more than 10 bps in the previous 10 minutes (previous frame's `ref`)
34 of 91 fills (37%) were in a pull state; of the 12 queue-rule fills 6 were (287 contracts) and 6 were not (8,092 contracts); the book-mid version of the signal agrees on 89 of 91 fills. All cells 3 close days: LEAD.

| cell (markout vs fill price, cents) | fills / contracts | post-trade | +2 min | +~30 min |
|---|---|---|---|---|
| queue rule, pull, contract-weighted | 6 / 287 | -2.88 | -2.68 (2 of 6) | +0.70 |
| queue rule, no pull, contract-weighted | 6 / 8,092 | -4.76 | -6.08 (4 of 6) | -7.18 |
| queue rule, pull, one vote per fill | 6 | -1.58 | -2.50 | +0.17 |
| queue rule, no pull, one vote per fill | 6 | -2.42 | -4.88 | -4.67 |
| optimistic, pull, per fill | 34 | -0.34 | -1.36 | -0.45 |
| optimistic, no pull, per fill | 57 | -0.05 | -0.57 | -0.01 |
| optimistic, pull / no pull, contract-weighted | 34 / 57 | -2.09 / -3.10 | -3.32 / -5.11 | -0.99 / -5.34 |

- The big sweeps that a queue lets through happened while the perp was NOT moving (no-pull queue-rule contracts are 8,092 of 8,378); in these 7.7 hours the pull rule would not have kept the quote away from them, and the pulled fills are small. By side and fuel (YES/NO, gasoline/diesel) the cells are 0 to 4 fills (`[(e)]`): nothing to read. Pairs by the pull state of the first leg: 30 paired contracts, all with a pulled first leg (-0.07c), none otherwise.

## What this does and does not say
- The most liquid books are liquid in the tails; the mid-priced tight rungs are a small part of them (98 of 620 pv rows; KXDIESELD none) and a join at the best bid there waits behind a queue of hundreds to thousands of contracts. Under the displayed queue the fill is 12 intervals and 8,378 contracts in 7.7 hours, and what gets through is a sweep that marks 4.7 to 6.9c against the quote after the fact. The optimistic bound (a fill on every trade) would keep about +0.1 to +0.7c on the small prints (before the 0.5 to 1c half-spread is counted as fully kept) and is not obtainable behind that queue.
- It does not show that a maker loses: three close days, a one-way perp, the fills are 2.8 effective. It shows that the question is answered by the queue rule and by sweeps, not by the spread, and that the sample to answer it (20 close days) arrives at about one per day from the daily ladders.

## Limitations and what I could not verify
1. Window: 7.67 h, one evening, 3 close dates, 0 completed close days; every cell is a LEAD; no SE or t is quotable (printing rule: 5 close days; the 20-day mark for a result is far off). KXAAAGASW and KXDIESELW are one event each (1-04), KXAAAGASM one (12-31).
2. Only rows with `pv` (a market outside its last 3 h): all trades in the last 3 h of the daily ladders (04:59Z close, so 01:59Z on) are absent. The busiest hours of the daily are not in this study; I did not measure their share.
3. A fill is placed on one print per market per tick (`--prints volume` rule). _COMMON reports that 45% of intervals trade at several prices or on both sides and that the volume rule counts 115% (YES) and 162% (NO) of a join's contracts against the print tape (not re-derived here: I cite `research/notes/code/synthetic_prints_vs_tape.py`'s result), so the optimistic bound is an upper bound, and the queue rule inherits the same over- and under-count (it is neither a floor nor a ceiling).
4. The queue ahead is the displayed size at the tick before (about 120 s old); cancels and adds inside the interval, queue priority at the instant of the trade and my own order's effect are not modelled. Quote size is unlimited. The quote is assumed in place at the pv instant: only the book before is used to choose it, but rows exist only for intervals in which something traded, so **no fill probability per quote-hour can be given**, only fills per trade interval.
5. Markout clock starts at the row ts (the end of the interval, about 60 s after the trade on average). The +2 min cell is selected (6 of 12 queue-rule fills).
6. (c) is empty: no settled event yet. The mark-to-bid P&L is not settlement.
7. Perp pull: `ref` of 29 of 242 frames is stale (up to 3,571 s old), which understates a move; the book-mid signal agrees on 89 of 91 fills. The perp fell -43 bps (RBOB) and -85 bps (diesel) in the window, so no-pull versus pull is also early versus late in one move.
8. Sizes are fractional contracts (steps under 1 contract, 6 intervals, are dropped as not fills). FIFO pair matching and the 15-85c, 2c and 1-contract thresholds are my choices, fixed before the first number; nothing was tuned or varied.
9. Cross-check: a separate short loop (`p4-aaa-passive-flow-2026-12-30-crosscheck.py`) reproduces 98 eligible, 91 fills, 12 queue-rule fills, 8,378 contracts and the 12 +30 min markouts. I did not re-derive `fees.kalshi_fee` (only KXAAAGASM's fills use it), and the other desk files (`strategies/p4_fuel/p4_aaa_pair_maker.py`, `research/gate`, `research/backtests`) are not mine and were not read or used.
10. Next: rerun with `--end all` daily; (c) fills in after the 12-30 daily settles; extend to the last 3 h of the daily ladders only with a different row source (not pv rows); decide nothing on a bot from this.
