# P6 flow markout on the gold and silver ladders (pre-registered) — 2026-12-30

Desk P6, Quant. Paper only, read-only. Pre-registration: `research/notes/p6-flow-markout-prereg-2026-12-30.txt` (fixed before any number was computed).
Script: `research/notes/code/p6_flow_markout.py`. Full stdout: `research/notes/code/p6_flow_markout.out.txt` (every number below is from it; it reproduces byte for byte).

## Verdict (verbatim from the output)

`VERDICT: LEAD ONLY, NOT EVIDENCE (clusters 9 < 20; no bot, no seat; sign: no fade above the wall)`

Informational line (rules 2 and 3 do not fire while clusters < 20): mean(-markout) 0.29 c against a mean wall of 4.26 c, so on the sign alone the primary set reads KILLED (no fade after the fee); median(-markout) 0.00 against a median wall of 4.23 c. No placebo shows a fade above the wall. This is not an edge and not a lead for a fade.

## Window actually read (differs from the "about 1.2 days" in the task)

`panel.frames(DATA, fine=True, steps=True)` from 2026-12-29 19:00:00Z to the newest frame, 2026-12-30 04:45:43Z: **9.76 h = 0.41 days**, 356 frames read (including one hour before the window, only to have a previous frame for the perp ref). Rows with `pv` in the window, every market: 3962; in the 8 + 2 series studied: 1385. UTC row days touched: 2 (12-29 and 12-30).

## Counts at every drop step (primary: 8 series, mid2 at 300 s, impact >= 1.0 c)

| step | kept | dropped |
|---|---:|---:|
| rows with `pv` (every market) | 3962 | |
| in the universe (8 series) | 1129 | 2833 |
| contracts >= 1 | 989 | 140 |
| last price in 0.05..0.95 | 811 | 178 |
| pre-trade spread <= 0.05 (pre-book two-sided) | 802 | 9 (all: pre-spread > 5c) |
| aggressor excluded (inside the spread) | 731 | 71 |
| no mid2 / mid1 | 723 | 8 (all: no later row within 3 h) |
| stale or missing ref | 697 | 26 (all: previous-frame silver perp row `stale_ref == 1`) |
| impact < 1.0 c | **250** | 447 |

Impact distribution of the 697 before the impact rule (cents): 0.0: 265, 0.5: 117, 1.0: 99, 1.5: 30, 2.0: 41, 3.0: 31, larger tail to 13; negative: 65. The silver perp had `stale_ref == 1` in 31 frames, 22:06 to 22:59Z on 12-29, so the stale drop removes silver rows of that hour only (a time-selected loss, not a random one).

## Primary-set table (RAW markout)

| units | clusters | row days | mean impact | median impact | mean markout | median markout | mean wall | median wall | mean(-markout) − wall | t on cluster means (net) | t (markout vs 0) |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 250 | 9 | 2 | +2.25 c | +1.50 c | −0.29 c | 0.00 c | 4.26 c | 4.23 c | −3.97 c (median −4.23) | −8.60 | −0.46 |

Contracts: median 26 per unit, p90 233, max 2051, total 22,009. Clusters (event, UTC close day), units: KXGOLDD-26DEC2917 29; KXGOLDD-26DEC3017 38; KXGOLDDIRY-26DEC31H1700 26; KXGOLDMON-26DEC3117 70; KXGOLDW-26DEC3117 44; KXSILVERD-26DEC2917 33; KXSILVERD-26DEC3017 6; KXSILVERMON-26DEC3117 2; KXSILVERW-26DEC3117 2. Close days 12-29 (62 units), 12-30 (44), 12-31 (144). The t values on 2 to 9 clusters are not usable as tests (the output prints them as asked; with C = 2 they are meaningless).

**Perp adjustment: not possible, so raw only for every unit** (the pre-registered fallback). A step row's frame carries only the rungs of the event that traded; the ladder needed for "the ladder's own normal fit at that frame" is there for only 83 of the 250 units (>= 3 two-sided rungs; rung counts 1:78, 2:89, 3:32, 4:34, 5:11, 6+:6). Mixing fitted and raw units would be picking, so none is adjusted. The perp is used only for the `stale_ref` drop. Diagnostic, not an adjustment: the aggressor-signed move of the previous-frame perp index over the interval is mean +1.96 bp, median +1.69 bp (n 250), i.e. the index drifted a little in the aggressor's direction; the raw markout contains that drift.

Pairing used: the PREVIOUS frame's perp row, at the row's frame and at the mid2 row's frame; never the same frame's.

## Splits (primary set, raw)

| cut | units | clusters | mean markout | median markout | mean wall | fade above wall? |
|---|---:|---:|---:|---:|---:|---|
| KXGOLDD | 67 | 2 | −1.03 | −1.00 | 3.52 | no |
| KXGOLDW | 44 | 1 | −0.03 | 0.00 | 4.51 | no |
| KXGOLDMON | 70 | 1 | −0.24 | 0.00 | 4.89 | no |
| KXGOLDDIRY | 26 | 1 | −0.56 | 0.00 | 5.13 | no |
| KXSILVERD | 39 | 2 | +0.68 | +2.00 | 3.52 | no |
| KXSILVERW / KXSILVERMON | 2 / 2 | 1 / 1 | +0.25 / +0.75 | | 3.10 / 5.98 | no |
| gold | 207 | 5 | −0.49 | 0.00 | 4.40 | no |
| silver | 43 | 4 | +0.66 | +1.00 | 3.61 | no |
| buyer lifted the ask (s=+1) | 128 | 9 | −0.59 | 0.00 | 4.39 | no |
| seller hit the bid (s=−1) | 122 | 8 | +0.02 | 0.00 | 4.13 | no |
| impact tercile 1 (1.0 c) | 83 | 8 | +0.27 | 0.00 | 4.34 | no |
| impact tercile 2 (1.0 to 2.0 c) | 83 | 9 | −0.22 | 0.00 | 4.03 | no |
| impact tercile 3 (2.0 to 13.0 c) | 84 | 7 | −0.92 | −0.50 | 4.42 | no |
| first half (to 23:52:51Z, 12-29) | 173 | 9 | +0.16 | 0.00 | 4.27 | no |
| second half | 77 | 7 | −1.30 | −0.50 | 4.25 | no |

Reversion (negative markout) exists in the large-impact tercile (−0.92 c), gold and the second half, but nowhere does mean(-markout) approach the 3 to 5 c wall. No series and no close day clears it ("series where mean(-markout) > mean wall: []; close days: []").

## Variants run (3, all reported)

The pre-registration lists four alternatives (impact 0.5 c, impact 2.0 c, horizon 600 s, hold-to-settlement) under "at most 3". I ran the first three listed, **deviation labelled**: the 2.0 c variant was not run.

| variant | units | clusters | mean impact | mean markout | median markout | mean wall | fade above wall? |
|---|---:|---:|---:|---:|---:|---:|---|
| V1 impact >= 0.5 c | 367 | 9 | +1.69 | −0.25 | 0.00 | 4.43 | no |
| V2 mid2 horizon 600 s | 250 | 9 | +2.25 | −0.35 | 0.00 | 4.26 | no |
| V3 hold to settlement | 62 | 2 | +3.24 | −0.05 | −0.50 | 1.65 | no |

V3: markout = s·(settlement payout − mid1), wall = entry half-spread + entry fee only (no exit leg), stale-ref test at the row's frame only. Only markets already settled in the ledger can enter: 635 of 731 aggressor-classified rows have no outcome yet (weekly and monthly ladders), so V3 is two daily close days, 62 units.

## Placebos

| placebo | units | clusters | mean impact | mean markout | median markout | mean wall | fade above wall? |
|---|---:|---:|---:|---:|---:|---:|---|
| shuffled sign, seed 1, same 250 units | 250 | 9 | −0.35 | +0.40 | 0.00 | 4.26 | no |
| KXWTI | 48 | 2 | +1.72 | +0.35 | 0.00 | 3.81 | no |
| KXBRENTD | 15 | 2 | +2.30 | −0.63 | −1.00 | 4.55 | no |

KXBRENTD lost 12 of 39 rows to the stale-ref rule. No placebo shows a fade above the wall; with the primary set also below the wall, the placebos do not discriminate anything.

## Data observations (not tuned on)

- The window is 0.41 days, not about 1.2.
- mid2 is "the next recorded row at least 300 s later", so its realised delay is 360 / 600 / 1368 s at p10 / p50 / p90 (max 2088 s). Far from the close a market is seen only every 30 minutes or when it trades again. So "markout at 5 minutes" is really "at the next observation".
- That next observation is selected: 134 of 250 mid2 rows are themselves trade rows (mean markout +0.21 c) and 116 are plain frame rows (−0.87 c). A fade measured to a later trade row is contaminated by that trade. Diagnostic only, not used in the verdict.
- pre-book age is exactly 120 s for every unit (one tick).
- Prices move in 0.5 c steps (mid of 1 c quotes), so medians sit on 0.00 and the median test is coarse.

## Limits

0.41 days and 9 clusters (3 of them hold 2 to 6 units, and 3 close days carry 144 of the 250 units in the 12-31 monthly, weekly and DIRY ladders): nothing here is an estimate of a stable mean, and the cluster t values are not tests. The pre-registered rule makes this a lead at most under 20 clusters, and its sign is "no fade". The raw markout includes the perp's own drift, and the adjustment was unavailable by construction, so a reversion hidden by index moves could not be separated; the adjustment fallback was applied to every unit. Several trades in one 2-minute interval are one row and only the last print is seen; the maker's re-quote between ticks is not observed; mid2 is the next recorded row, which is later than 300 s and selected by "something was recorded"; the wall uses the row's own two-sided quotes and fee at the mid, with no latency or one-tick-later haircut (which would only worsen a taker fade). The stale-ref drop removes only silver rows from 22:06 to 22:59Z. Only gold and silver; platinum and palladium (P5), HIGHM and LOWM are excluded by the pre-registration. Five days of data with 20+ clusters, on plain and 1-tick-lagged perp, are needed before any claim; given the 4 c wall against a markout near zero, that re-run is unlikely to change the sign of the conclusion, but that is a judgement and not a result.
