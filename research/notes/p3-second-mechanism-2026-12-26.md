**VERDICT: no second mechanism found.** Nothing here is a seat, an idea or a bot. One W-ladder cell is worth a dated forward test, not a probe.

# P3 natgas: is there a second mechanism, independent of P3-03? (2026-12-26, quant P3)

Pre-registered before any outcome of these cells was read: `p3-second-mechanism-2026-12-26.prereg.txt`. Two addenda (A1, A2) came later; each says what I had seen. Every number below is a line of an `.out.txt` or a `cell.py` run named in the section; all re-run on the same data.

## 1. What the data can carry (stated first, it decides most of the answer)

Checked on `panel.history_markets`, `panel.history_frames`, `panel.frames` (the prereg's "structure only" step):

| series | history (candle) events with quotes | recorded events (12-19 to 12-26) | settled | note |
|---|---|---|---|---|
| KXNATGASD | 55 | 5 | 68 incl. history | the shoulder and 6h cells live here |
| KXNATGASW | 15 (17 listed) | 2 (12-24, 12-31) | 18 | Friday 17:00 ET close, 40-59 rungs of 0.1 |
| KXTTFD | 0 | 4 | 4 | **2-4 rungs an event, one-sided at every last frame** (a bid, no ask, or the reverse) |
| KXTTFW | 0 | 1 | 1 | 3 rungs, no bid anywhere (ask 0.03) |
| KXTTFMON, KXNATGASMON | 0 | 1 each | 0 | close 12-31, unsettled; TTFMON spread 8-9c |
| KXNATGASHIGHM/LOWM, KXNGASMAX/MIN | 0 | 1 each | 0 | close 12-31 / 01-01 |

So candidate (1) is, for TTF and the monthly ladders, **not measurable today** (no history, no settled event, no two-sided last-hour quote), and for KXNATGASW it is at most 15 closes against the 20 close days `cell.py` demands. This was predicted in the prereg and is the finding, not a surprise.

## 2. Part 1: the other ladders (cell.py; every look counted)

### 1a. KXNATGASW grid, 48 looks (`.grid.py`, `.grid.out.txt`)
6 YES-mid bands x 2 sides x 4 windows (0.5-1.5, 2.5-3.5, 5.5-6.5, 23.5-24.5 h), spread at most 5c, candle closes, net of the taker fee, one bet per event. Command: `python3 -I research/notes/p3-second-mechanism-2026-12-26.grid.py KXNATGASW`.
- **No cell has 20 close days** (largest 14, and those are the 0-10 and 90-100c cells that pay pennies for a tick floor: +1 to +3c, never losing in the cell's own direction, the signature of a 1c-tick artefact). Bonferroni two-sided t bar at 0.05/48, df 13: **4.20**. The t values over 10 are runs with zero losses; they mean nothing (LESSONS: a short-tail book has shown nothing until it has lost).
- The same one-sided shape as P3-03 appears: NO on the 10-25c rungs won in every window, **+14.42c (3 days), +11.73c (2), +13.79c (6), +14.32c (9)**, no cell losing day. Beside it YES on 10-25c loses -16c to -19c, and YES on the 75-90c rungs pays +16.5c (2 days), +15.6c (2), +10.3c (4) and -2.55c (6, 24 h, one -90.6c day). The 25-50 and 50-75c cells flip sign by window (e.g. NO 25-50c: -27.3c, +40.6c, -44.3c, +1.1c) at n of 2 to 11.
- Under a calibrated price 0 hits in 9 rungs at a 16.7c mid has probability 0.193 and in 3 rungs 0.576. These are not unusual runs.

### 1b. cell.py runs (verdict lines whole; `--tried` is the running count of my looks at the call)
1. Primary pre-named cell, `python3 scripts/cell.py --series KXNATGASW --placebo KXWTI --band 10-25 --side no --h 0.5-1.5 --tried 48` (file `.natgasw-shoulder.cell.md`):
   "**Verdict (pool by close day): not evidence yet: 3 close days, 20 needed.**" Net **+14.42c**, 3 days, 0 losing; first/second half +15.05c / +14.10c. Mirror (YES 75-90c) +16.49c over 2 days; the horizon table at 1/2/3/6 h: +14.42c (3), +10.31c (2), +11.73c (2), +13.79c (6). Placebo KXWTI +1.10c, t 0.18, 30 events, 4 losing, worst -85.9c, halves +7.14c / -4.93c. Recorded books: 0 W events in this window.
2. ADDENDUM A2 (written after the grid showed 9 days at 24 h; I had seen the whole grid), `... --h 23.5-24.5 --horizons 1,3,6,12,24 --tried 49` (file `.natgasw-24h.cell.md`):
   "**Verdict (pool by close day): not evidence yet: 9 close days, 20 needed.**" Net **+14.32c**, 9 days, **0 losing**, worst +8.4c, halves +15.30c / +13.54c. Mirror (YES 75-90c) **-3.34c** over 6 days, one -90.6c day: one-sided, not a width error. The 12 h window of the same cell is **-4.51c (11 days, t -0.38)** so the pattern is not stable across horizons. Placebo KXWTI at 24 h: -7.45c, t -1.55, 69 events, 18 losing. Recorded books: 1 event (12-24), +14.1c, **500 contracts displayed** at the quote taken.
3. `--series KXTTFD`, `KXTTFW`, `KXNATGASMON`, `KXTTFMON`, band 10-25 NO, 0.5-1.5 h, `--tried` 50, 51, 52, 53 (`.others.cell.out.txt`): each prints "**Verdict (pool by close day): not evidence yet: 0 close days, 20 needed.**" and "0 events on 0 close days" in the recorded section. The reason is the books, not the code: see section 1 (TTFD: 3, 2, 3, 4 rungs on its four recorded closes, none two-sided at the last frame).

Net cents after the fee, close days and losing days for every cell above are in the lines quoted. **Nothing here has a loss count above 0, nothing has 20 days, and the best cell (W 24 h NO 10-25c) is one of 48 plus the two reruns.**

## 3. Part 2: genuinely different mechanisms

### 2a. Centre bias, print minus the ladder's own interpolated 50% strike (`.centre.py`, `.centre.out.txt`; 8 looks)
Cents of the underlying; the monotone envelope of mids, at least 5 two-sided rungs (spread at most 5c) spanning 50%.
| series | h | events | mean (print - median) | t | halves |
|---|---|---|---|---|---|
| KXNATGASD | 1 | 49 | -0.12c | -0.80 | -0.17 / -0.07 |
| KXNATGASD | 3 | 48 | +0.26c | 0.67 | +0.30 / +0.21 |
| KXNATGASD | 6 | 48 | **+1.11c** | 1.66 | +0.38 / +1.83 |
| KXNATGASD | 24 | 33 | +0.20c | 0.14 | +1.43 / -0.97 |
| KXNATGASW | 1, 3 | 0 | no event has 5 two-sided rungs spanning 50% | | |
| KXNATGASW | 6 | 4 | +5.30c | 1.48 | n too small |
| KXNATGASW | 24 | 13 | **-3.26c** | **-1.31** | -2.35 / -4.04 |
The 6h-pocket note's "centre biased low at 6h" reproduces on D only as +1.11c, t 1.66 (the filter differs from that note's n 38, +1.60c, t 2.05). **On the Friday weekly ladder the 24 h bias has the opposite sign (-3.26c, 13 events) and the 6 h point is 4 events.** The pre-declared kill was "W mean <= 0 or t < 1 at 6 h and 24 h": 24 h meets it, 6 h cannot be read. Reading: the centre bias is a D-only fact at best and no second mechanism.

### 2b. Weekend gap, Monday daily vs Tuesday-Thursday (same script; 2 looks, plus A1)
- Pre-registered form (rms z of (print - median)/sd at 24 h, sd from the ladder's IQR): only **5 Mondays and 5 Tue-Thu events** have a usable sd; Monday rms z 1.52, bootstrap 90% [0.75, 2.26]; Tue-Thu 1.36; variance ratio 1.25, one-sided permutation p 0.313. Unreadable, as the prereg said (it needs about 60 days).
- ADDENDUM A1 (written after I saw that table and the per-event rows; `.monday-addendum.py`): rms of (print - median) in cents with no sd: **Monday n 12, 9.76c; Tue-Thu n 21, 7.22c; variance ratio 1.82, permutation p 0.143**; Monday mean -2.06c, Tue-Thu +1.49c. If anything the Monday ladder is a little too narrow (more realised miss), which is the opposite of a wing-seller's edge. Not significant; no trade claim.

### 2c. Ladder monotonicity arbitrage, outcome-free (`.monotone.py`, `.monotone.out.txt`; 2 looks)
Buy YES at rung i's ask and NO at rung j's (K_i < K_j) price: pays at least $1 whatever happens. Net of both taker fees:
- **Recorded frames (synchronous, real size), 16 natgas/TTF events, 86,634 rung pairs: 11 crossed pairs, 0 positive after the two fees.**
- History candle closes (hourly closing quotes, not simultaneous), 68 events, 1,521,040 pairs: 79 crossed, **1 positive** (+0.97c, KXNATGASD 26NOV23 T3.740 vs T3.745, five mills apart, size unknown): a stale candle, not an opportunity. Pre-declared bar (10 cases of at least 0.5c with 10 displayed): **0**. No structural arbitrage.

### 2d. Thursday EIA release day: not re-run (0 looks)
STORAGE-318 (variance ratio 1.35, p 0.22, about 200 Thursdays needed) and p3-natgas-6h-yes section 2 a1 (Thursday +9.65c vs +11.86c, permutation p 0.54) settled it. I add nothing; the next scoreable releases are 12-31 and 01-07.

## 4. Tally of looks, and what they mean
Mine: 48 (W grid) + 5 (planned cell.py runs) + 8 (2a) + 2 (2b) + 2 (2c) + 2 addenda (A1, A2) = **67**. Inherited on KXNATGASD cells: 91 (p3-natgas-6h-yes), of which 12 are the shoulder's. So any NATGASD claim stands on about 158 looks; a W claim on 67. The W cell I would single out was named by a scan, so it is one look among 48.

## 5. Independence from P3-03 (what a W cell would and would not be)
Days: W closes Friday, P3-03's closes Monday-Thursday: **disjoint close days**. Mechanism: the same claim ("upper rungs 10-25c on a 17:00 ET ladder are overpriced, the lower side is not"), same underlying, same quoters. A positive W cell would corroborate P3-03's mechanism on new days; it would be correlated through the quoter and the gas regime, not a second *kind* of edge. And it is not yet positive in any readable sense (0 hits in 9 rungs has probability 0.19).

## 6. Bottom line
**No second mechanism found.** No cell clears the pre-declared rule: (i) none has 20 close days, so none can print "holds on candle quotes"; (iv) the best W cell does not clear a 48-look bar and has no losing day, so t is not defined as evidence; the TTF, monthly and extreme ladders cannot be measured; the centre bias fails on W; weekend-gap and arbitrage are nulls or unreadable. Confidence that this is the right reading of the data: high. Confidence that no edge exists on W: low (n 9).

**What the data would need:**
- **KXNATGASW NO on the 10-25c rungs, last day to last hour.** Forward only, because `cell.py` pools candle history, which ends 12-19, and recorded Fridays are not pooled with it. Score the recorded frames (`python3 scripts/cell.py --series KXNATGASW --band 10-25 --side no --h 23.5-24.5 --tried 67`, recorded section) at the 12-31, 01-07, 01-14, 01-21, 01-28 closes: with the 15 candle closes this reaches **20 close days on 2027-01-28** if a combined score is run by a script (not by `cell.py` as it stands: that needs an Engineering request to pool the two sources). **Wrong if** after 20 pooled Friday closes the net is not above +3c, or 3 of the first 10 recorded Fridays lose, or the mirror (YES 75-90c) is as positive as the cell (a width error, a different claim). This is a measurement plan, no idea file or bot.
- **TTF:** two-sided books. As listed (2-4 rungs, one-sided) there is nothing to measure; recheck the 12-31 TTFMON (5 rungs, spread 8-9c) and any newly listed ladder.
- **KXNATGASMON and the monthly extremes:** a first settle (12-31, 01-01), then at least 20 closes: months away.
- **Thursday EIA:** about 200 Thursdays (STORAGE-318); not reachable.
- **Anything on D** other than P3-03: 91+ looks already; a new cell there needs a prior mechanism, not another scan.

## 7. Files
`research/notes/p3-second-mechanism-2026-12-26.{prereg.txt,md}`, `.grid.py/.grid.out.txt`, `.centre.py/.centre.out.txt`, `.monday-addendum.py/.out.txt`, `.monotone.py/.out.txt`, `.natgasw-shoulder.cell.md`, `.natgasw-24h.cell.md`, `.others.cell.out.txt`. Nothing under `data/`, `engine/`, `fund/`, `config/`, `scripts/`, `tests/` was touched; no account tool was called; nothing committed.
