# LADDERFAIR-108 interim, second evaluation date (12-23, the first EIA Wednesday = first K4 observation) - written 2026-12-24 ~08:30Z, P8 quant (bell D)

**Monitoring only. No rule, threshold or kill condition of `research/ideas/LADDERFAIR-108.md` is changed, no edge is claimed, nothing is seated.** Two evaluation dates cannot pass or fail K1-K4 (the idea needs >= 12 dates; evaluation on 2027-01-15).

Files: `ladderfair-108-interim-2026-12-24.py` (= the 12-23 interim script of desk P1, unchanged, with the 12-23 settle results and ASOF moved to 12-24 00:00Z, and a new section 8g appended; `python3 -I research/notes/ladderfair-108-interim-2026-12-24.py`, 25 s, output reproduces byte for byte), `.out.txt`. Sections 8b-8e of that output are still hard-wired to 12-21/12-22 (legacy text, e.g. "K4 has NO observation yet"); **8g supersedes them for 12-23**.

## Inputs (12-23 settle intervals, public `get_market`, status finalized)
WTI (80.99, 81.49], Brent (88, 88.5], gold (3619, 3629], silver (42, 42.25]. First read 12-23 23:09Z-12-24 04:19Z by the P8 quant; **all 17 rungs re-read independently 12-24 08:21Z by a subagent** (identical results, monotone, `close_time` WTI 23:30Z, others 22:00Z). WTI's rule text reads "daily settlement price of the February 2027 contract"; the script's WTI 19:30Z path point is the inherited 108 convention (not changed here).

## Results (8g)
| | 12-22 | **12-23 (EIA)** | two dates |
|---|---|---|---|
| K1 signal cells (SIG >= 1.20) | 5 cells / 4 ladder-days | 4 cells / 3 ladder-days: WTI 8h +23.5c, WTI 4h +24.4c, gold 8h +20.6c, **silver 8h -77.5c** | 9 cells |
| K1 ladder-day mean / cell mean | +8.5c / +0.3c | **-11.0c / -2.2c** | date-mean **-1.24c**, cell-pooled -0.86c (line +1.0c): undecidable, both below the line |
| K2 sigma_imp / forward realised (3-6h+6-12h) | 1.26, 4 of 4 > 1 | **0.93, 1 of 4 > 1** (3-6h 0.88, 6-12h 0.95) | 1.10, 5 of 8 > 1 (62.5%): both kill lines (1.05, 60%) are about one ladder-day away |
| K3 quotable / break-even overstatement | 7 of 8 / 6.8% | 6 of 8 / 5.1% (signal cells 5.6%) | inside K3 limits |
| K4 (EIA day, kill if mean net < -10c) | no event | ladder-day mean -10.97c (BELOW), cell mean -2.24c (above): **the two aggregations straddle the line**; per ladder-day only silver fires | one event date, no verdict |

Reading: on the first event day the ladders were *not* richer than what was realised (K2 0.93), the short-vol bracket lost one cell outright (silver: bracket top 41.75, settle above 42.0) and won the rest. The design-date premium (K2 1.9-2.3 on 12-21) has now fallen to 1.26 and 0.93; with two dates the pooled mean sits 0.05 above the kill line, i.e. the premium is not established and the first date looks like the quiet-Monday artefact the idea itself warned about.

## Independent checks
A subagent recomputed, from the raw frames only, the leg prices, touch sizes, fees (engine/fees.py) and net of six 12-23 cells (4 signal + Brent 8h, gold 4h): all 6 matched the script to the cent (+23.46, +24.41, +20.63, -77.48, +18.73, +14.02c). It did **not** re-derive the normal fit or strike choice (K1/K2 of each cell) - those are the inherited P1 code. Touch sizes are thin against a 100-lot (gold 8h: 18 on the YES leg, silver 40, Brent ~8, WTI 20-83): a test size, as the idea says.

## Limits
Two dates, 7 ladder-days; WTI/gold/silver co-move; the silver loss is one cell; the ladder-day unit is not defined in K4. Next: 12-24 settle (after 22:00Z/23:30Z), then the next EIA date 12-30 (STORAGE-312 calendar, secondary source).
