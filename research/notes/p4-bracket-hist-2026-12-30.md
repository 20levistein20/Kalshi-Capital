# P4: is the centre bracket of the AAA daily ladders mispriced? Measured on four months of hourly history

Desk P4 (retail fuel), Quant, 2026-12-30. A measurement, no bot, no seat. Paper money. `data/` was only read.
Pre-registration (frozen before any outcome was read): `research/notes/p4-bracket-hist-2026-12-30.prereg.txt`, md5 `1a581ff279d0b24bf4a8a7a7875b5b33`.
Script: `research/notes/p4-bracket-hist-2026-12-30.py`; its exact stdout: `research/notes/p4-bracket-hist-2026-12-30.out.txt` (md5 `9f5aa565d52528b189593c42bd7d0847`; two runs are byte-identical).
Every number below is copied from that output file.

## The question
OVERREACT-837's 5-event look (12-21..12-23, `overreact-837-d-bracket.out.txt`, idea rejected for n = 5) found that 14-16 h before the close the two rungs around the ladder's centre implied P(print outside (K1,K2]) = 0.457 on average, and the print was outside 5 of 5 times. A daily AAA print moves about 1c a day and the bracket is 0.5c wide, so is the market's implied P(outside) too LOW at some lead (the 'outside' pair is cheap), or the reverse? Kalshi has filed four months of hourly history, so the answer rests on 120 gas and 120 diesel closes (2026-08-22 .. 2026-12-19) instead of 5.

## Definitions (the pre-registration, short form; the file has the exact text)
- Unit = the event; cluster = the UTC date of the close (gas and diesel of one date are one cluster in any pooled t). Per-series cells have one event per date, so there the cluster is the event.
- H in {3, 6, 12, 18, 24} h. Frame = the last frame with ts <= close - H (no fallback; 'stale' if more than 90 min older than that, 'noframe' if none).
- A rung is two-sided if yb and ya exist, 0 < yb <= ya < 1 and ya - yb <= 0.10 (my spread cap, added before any outcome because many far-from-the-money rungs quote 0.5-0.98 wide). mid = (yb+ya)/2 = P(print > K). A frame needs 4 two-sided rungs with mid in [0.02, 0.98].
- Centre: the first consecutive pair of two-sided rungs with mid(K1) > 0.5 >= mid(K2); centre = linear interpolation of the 0.5 crossing, K1 < centre <= K2.
- Algebra. YES on K pays iff print > K. P(K1 < print <= K2) = mid(K1) - mid(K2). **Implied P(outside) = 1 - mid(K1) + mid(K2).** Realised OUT = 1 if res(K1) = 0 or res(K2) = 1 (print <= K1 or print > K2). Test statistic d = OUT - implied (d > 0: outside too cheap).
- Executable: buy NO on K1 at its ask (1 - yb(K1)) and YES on K2 at its ask ya(K2); the two legs are disjoint so the pair pays exactly OUT. Fee per leg = `engine.fees.kalshi_fee(p, 100)/100` (0.07 p (1-p), rounded up on a 100-lot fill). Net per pair, cents.
- 10 cells tried (2 series x 5 horizons). Mirror pair (YES@K1 + NO@K2, pays 1 + inside), BOTH-series rows, the gap split, the recorded sample and Q3 are descriptive, not tests.

## Kill rule (pre-registered, quoted whole)
> A cell is DEAD if it has at least 20 clusters and (its mean executable net per pair is <= 0 OR its cluster t < 2.0).
> A cell is a LEAD only if it has at least 20 clusters AND mean executable net > 0 AND cluster t >= 2.8 (Bonferroni over the 10 cells).
> A cell with fewer than 20 clusters is UNPROVEN (it can neither die nor lead); a cell with >= 20 clusters, net > 0 and 2.0 <= t < 2.8 is WEAK (not a lead under Bonferroni, not dead on the first condition alone).
> The structure is dead (MEASURED NULL) if at EVERY horizon, for BOTH series, every cell with >= 20 clusters is DEAD (the empty 18 h and 24 h cells cannot kill or prove). If any cell is a LEAD the answer is 'LEAD, replay on recorded two-minute frames before any seat' (python3 scripts/backtest.py <file> --mode fine) and never a seat; otherwise (some WEAK or UNPROVEN cell and no LEAD) the answer is 'unproven, not a lead'.

## Counting (history sample; 120 events per series)
| series | H | usable | dropped: fewrungs / nocross / noframe / stale | actual lead of the frame |
|---|---|---|---|---|
| gas | 3 | 38 | 82 / 0 / 0 / 0 | 3.98 h |
| gas | 6 | 47 | 73 / 0 / 0 / 0 | 6.98 h |
| gas | 12 | 76 | 43 / 0 / 1 / 0 | 12.98 h |
| diesel | 3 | 45 | 74 / 1 / 0 / 0 | 3.98 h |
| diesel | 6 | 56 | 60 / 1 / 1 / 2 | 6.98 h |
| diesel | 12 | 70 | 44 / 3 / 2 / 1 | 12.98 h |
| both | 18, 24 | 0 | all 240 events 'noframe' | none exists |

- **18 h and 24 h are structurally empty.** The daily markets open about 16 h before the close, so no frame exists that early. Both cells stay in the family of 10 (conservative) and are reported as n = 0.
- **The frame is at the previous hour mark and the close is at :59, so the effective lead is H + 0.98 h** (3.98 / 6.98 / 12.98). The 'H = 3' cell is a 4-hour lead.
- The 4-rung rule drops 62-68% of events at 3 h (the ladder has collapsed onto fewer than 4 interior rungs); it uses quotes only, never the print. The sample is therefore the events whose ladder was still wide at that hour.
- 0 disagreements between rung results and (print > strike) over 3,812 history rungs (5 rungs have print == strike, result NO, consistent). 14 diesel legs at 6 h and 21 at 12 h are in an hour with no trade (`volh` = 0): the closing ask there may be stale.

## Main table: HISTORY sample (hourly closing quotes; THIS decides the kill rule)
Implied/realised = P(print outside the centre bracket). d = realised - implied. Net = executable outside pair at the asks, net of fee, cents per pair. t = cluster-robust.

| series | H | n | clusters | implied | realised | d | t(d) | **net c/pair** | **t(net)** | mirror net c | t(mirror) | class |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| gas | 3 | 38 | 38 | 0.539 | 0.447 | -0.091 | -1.11 | -14.18 | -1.73 | +4.22 | 0.51 | DEAD |
| gas | 6 | 47 | 47 | 0.570 | 0.447 | -0.123 | -1.75 | -17.51 | -2.51 | +7.21 | 1.02 | DEAD |
| gas | 12 | 76 | 76 | 0.631 | 0.671 | +0.040 | 0.71 | -2.12 | -0.37 | -10.00 | -1.76 | DEAD |
| gas | 18 | 0 | 0 | - | - | - | - | - | - | - | - | EMPTY |
| gas | 24 | 0 | 0 | - | - | - | - | - | - | - | - | EMPTY |
| diesel | 3 | 45 | 45 | 0.578 | 0.422 | -0.156 | -2.40 | -22.12 | -3.40 | +9.30 | 1.43 | DEAD |
| diesel | 6 | 56 | 56 | 0.578 | 0.554 | -0.024 | -0.40 | -8.63 | -1.41 | -3.60 | -0.59 | DEAD |
| diesel | 12 | 70 | 70 | 0.578 | 0.614 | +0.036 | 0.66 | -2.61 | -0.48 | -9.65 | -1.77 | DEAD |
| diesel | 18 | 0 | 0 | - | - | - | - | - | - | - | - | EMPTY |
| diesel | 24 | 0 | 0 | - | - | - | - | - | - | - | - | EMPTY |
| both (descr.) | 3 | 83 | 55 | 0.560 | 0.434 | -0.126 | -2.28 | -18.48 | -3.33 | +6.97 | 1.26 | (DEAD) |
| both (descr.) | 6 | 103 | 70 | 0.574 | 0.505 | -0.069 | -1.45 | -12.68 | -2.68 | +1.33 | 0.28 | (DEAD) |
| both (descr.) | 12 | 146 | 96 | 0.606 | 0.644 | +0.038 | 0.93 | -2.36 | -0.57 | -9.83 | -2.39 | (DEAD) |

Implied versus realised P(print INSIDE the centre bracket), history, by gap class (descriptive; 'wider' = a two-sided rung is missing between K1 and K2, so it has few events):

| series | H | all: n, implied, realised | 0.5c gap: n, implied, realised | wider gap: n, implied, realised |
|---|---|---|---|---|
| gas | 3 | 38, 0.461, 0.553 | 37, 0.461, 0.541 | 1, 0.460, 1.000 |
| gas | 6 | 47, 0.430, 0.553 | 45, 0.430, 0.578 | 2, 0.440, 0.000 |
| gas | 12 | 76, 0.369, 0.329 | 74, 0.369, 0.338 | 2, 0.390, 0.000 |
| diesel | 3 | 45, 0.422, 0.578 | 39, 0.390, 0.513 | 6, 0.630, 1.000 |
| diesel | 6 | 56, 0.422, 0.446 | 47, 0.383, 0.426 | 9, 0.626, 0.556 |
| diesel | 12 | 70, 0.422, 0.386 | 56, 0.374, 0.375 | 14, 0.615, 0.429 |

## Reading
- **Verdict against the pre-registered rule: MEASURED NULL.** All six cells with at least 20 clusters are DEAD (net <= 0 at every one, and t(net) is between -3.40 and -0.37). The pre-registered pair 'outside' loses 2.1 to 22.1 cents per pair after fees; no cell is WEAK or a LEAD. The two empty cells cannot prove anything.
- The statistic d does show a direction: at 4 h and 7 h the print landed inside the centre bracket more often than the ladder implied (gas 0.553 against 0.461 and 0.430; diesel 0.578 against 0.422 at 4 h), so 'outside' was priced too high, not too low, which is the opposite of OVERREACT-837's 5 of 5. Its t is -2.40 at its largest (diesel, 4 h), below the 2.8 bar, and at ~13 h the sign flips to +0.04 and +0.04 (t 0.71, 0.66). The 5-event result (14-16 h lead, probit-fitted centre, no spread cap) is not reproduced at 13 h on 146 events (realised 0.644 against implied 0.606, pooled t 0.93).
- The reverse side (the descriptive mirror, buying the bracket as YES@K1 + NO@K2) is positive at 4 h and 7 h on gas and at 4 h on diesel (+4.2, +7.2, +9.3 cents) but with t = 0.51 to 1.43; negative elsewhere. It is not one of the 10 cells; had it been tested the bar would be t >= 3.0 over 20 cells, and none comes close. It is a pointer to check later, not a result.

## Recorded-frames sample (engine frames since 12-19; a different quote type; descriptive, UNPROVEN by rule)
Events that are in no history file and have every rung resolved: 10 gas and 10 diesel (12-20 .. 12-29); 12-30 closed at 04:59Z but was not settled when the run's cut-off (13:55Z) fell, 12-31 is open. Frames are 30-minute full frames and two-minute near-close frames with displayed size.
| series | H | n | implied | realised | net c/pair | class |
|---|---|---|---|---|---|---|
| gas | 12 | 3 | 0.453 | 0.667 | +17.31 | UNPROVEN |
| diesel | 3 | 2 | 0.228 | 1.000 | +74.09 | UNPROVEN |
| diesel | 6 | 2 | 0.195 | 0.500 | +25.05 | UNPROVEN |
| diesel | 12 | 6 | 0.411 | 0.667 | +19.97 | UNPROVEN |
Gas at 3 h and 6 h: 0 usable events (the 4-rung rule dropped all 10 and 9). The t of 9.49 on 2 events is a degenerate cluster SE, not evidence. The direction (realised above implied) resembles OVERREACT-837 and not the history table; with 2 to 6 events it settles nothing. Displayed size on the two ask legs: 4 of 9 usable events at 12 h, 1 of 2 at 6 h and 2 of 2 at 3 h had under 100 contracts on one leg (smallest of the two legs: 10 contracts at 3 h, 1 at 6 h, 2 at 12 h), so even a positive result would be small in size.

## Q3 (desk trader): how often is the last frame a single-bracket book, and where does the print land
Rule (pre-registered): exactly one two-sided rung with mid strictly in (0.10, 0.90); bracket = the centre pair; miss = print - (K1+K2)/2.
- **Recorded D events from 12-27 on: n = 6 events (gas and diesel for 12-27, 12-28, 12-29; 12-30 had no print yet), 1 of 6 single-bracket (gas 12-28), 0 with a two-sided centre pair. Kill-only, n too small.** The last frame is 0.012 to 0.030 h (43 to 108 seconds) before the close. For the one event, the post-hoc bracket (3.330, 3.335] had the print at 3.3348: +0.23c from its centre, 0.46 of the width, inside.
- **History, last hourly frame (about 1 h before the close, a closing quote; not the same instant as a two-minute last frame): 78 of 240 events (32.5%) are single-bracket (gas 48 of 120 = 40.0%, diesel 30 of 120 = 25.0%).**
  - Pre-registered bracket (centre pair; 60 of the 78 have one, in the other 18 the neighbour rung is one-sided): signed miss mean -0.011c, median -0.025c; |miss| mean 0.191c, median 0.180c; as a fraction of the width |miss|/width mean 0.345, median 0.340; 47 of 60 within half a width, 13 between 0.5 and 1.5, none above 1.5; print inside (K1,K2]: 46 of 60.
  - Post-hoc variant (not pre-registered, one extra look, used because the pre-registered one drops 18 events): bracket = the listed 0.5c interval on the side of the single rung where the mass is (mid > 0.5: above the rung). n = 78: signed miss mean +0.001c, median -0.005c; |miss| mean 0.218c, median 0.190c; |miss|/width mean 0.435, median 0.380; 57 within half a width, 19 between 0.5 and 1.5, 2 above 1.5; print inside the interval: 56 of 78 = 71.8%, against 75.2% implied by the single rung at its upper bound (max(mid, 1-mid); neighbour mids taken as 1 and 0). Gas: 36 of 48 inside (0.750 realised, 0.750 bound); diesel: 20 of 30 (0.667 realised, 0.755 bound).
  - So the print lands on average at the centre of the collapsed bracket (signed miss about 0), 0.2c from it in absolute terms, and about 72% of the time inside the interval the single rung points to; there is no measurable lean toward either edge.

## What this cannot say
- Hourly closing quotes are ONE quote an hour: the real book between hours is invisible, and the frame is at the previous hour mark, so 'H = 3' is a 4-hour lead and no horizon is closer than 4 h to the close in this sample. A last hourly frame is not the minute a bot acts.
- Depth is unknown (sizes 0 in history). The ask of the hour may be stale (the 14 and 21 diesel legs in zero-volume hours); the paper broker's fill was not tested, and a taker paying the ask in size would pay more.
- The sample selects events whose ladder was still 4 rungs wide at that hour (32 to 63% of events), and the 4-month history is one regime; 120 close dates per series, 38 to 76 usable per cell.
- The mid-implied probability is a mean of a bid and an ask up to 0.10 apart; the centre pair is the first crossing of the mids; the choice of the spread cap and the rung floor was made before outcomes and not varied.
- Gas and diesel of one date are one cluster in the pooled rows (55-96 clusters); the 10 cells use per-series clusters, and the two series are correlated, so the 10 cells are not 10 independent tests (the Bonferroni bar is conservative).
- 18 h and 24 h: no data, structurally (markets open about 16 h before the close).
- The recorded-frames sample has 2 to 6 events per cell: it cannot confirm or refute anything. The post-hoc Q3 variant was one extra look chosen after seeing that 18 of 78 events had no centre pair.
- Output is for data as of 2026-12-30 13:55Z (`ASOF` in the script), so a later run reads the same events; it will not include the 12-30 and later closes.

## Reproduce
```
cd /home/claude/kalshi-capital && bash scripts/sync_data.sh
python3 -I research/notes/p4-bracket-hist-2026-12-30.py > research/notes/p4-bracket-hist-2026-12-30.out.txt
md5sum research/notes/p4-bracket-hist-2026-12-30.prereg.txt research/notes/p4-bracket-hist-2026-12-30.out.txt   # 1a581ff2..., 9f5aa565...
```
The script runs its own selftest first (13 checks: implied P(outside) against the normal formula, the pair payoff in each print region including print == K1 and print == K2, centre in (K1,K2], fee 1.75 on a 50c leg of 100 lots, cluster SE). It stops with no result if one fails. Runtime about 15 s.

## If something had cleared the bar
Nothing did. Had a cell been a LEAD the next step would have been a replay on the recorded two-minute frames (`python3 scripts/backtest.py <file> --mode fine --series KXAAAGASD`) for a pre-written ladder-bracket bot, never a seat from this note. Nothing was built.
