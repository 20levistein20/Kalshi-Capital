# P7 copper: the 24 h width excess on 30 NEW closes, and whether it can be bought (measurement, 2026-12-27)

Desk P7, quant. Measurement only: nothing built or seated; no `data/`, `engine/`, `fund/`, `strategies/` edit; no Kalshi tool called.

**Why now.** The 12-25 note (`p7-hist-pit-copper-2026-12-25.md`) named one monitor lead, the 24 h daily ladder (mean z -0.41, std z 1.34, 90% coverage 0.75 on 36 closes) and said confirmation needed the 30 earlier daily closes (2026-08-24 to 10-14) to gain frames. They have: history frames now start 2026-08-17, so KXCOPPERD has 67 events with frames (was 37) and KXCOPPERW 17 (was 10). The 12-25 pre-registration carries over unchanged; the 29 new closes are a true hold-out for a lead picked after seeing the table.

**Code.** `research/notes/code/p7_hist_pit_copper_v2.py` = the 12-25 script with ONE change (the header line that took min() of an empty list now that no event lacks a frame). Output `research/notes/p7_hist_pit_copper_v2.out.txt` (24 s). Hold-out split and weekday cut: a fresh re-implementation by a subagent, `research/notes/code/p7_hist_pit_copper_holdout.py`, output `p7_hist_pit_copper_holdout.out.txt`; it reproduced the v2 rows exactly (24 h ALL: 65 events, mean z -0.26, std z 1.52; ORIGINAL 36, -0.41, 1.34). Wing-buy cells: `scripts/cell.py`, output `p7_copper_wing_buy_24h.out.txt`.

## 1. Result

| 24 h, KXCOPPERD | fits | mean z | std z [95% chi-sq] | share abs z > 1.645 (nominal 0.10) |
|---|---|---|---|---|
| ORIGINAL (closes from 10-15) | 36 | -0.41 | 1.34 [1.08, 1.74] | 0.24 |
| **HOLD-OUT (closes before 10-15)** | 29 | **-0.07** | **1.72 [1.36, 2.32]** | **0.24 (7 of 29)** |
| ALL | 65 | -0.26 (t -1.38) | 1.52 [1.29, 1.83] | 0.24 |

- **The width excess replicates out of sample**: hold-out std z 1.72, tails 24% against 10% nominal; DAILY 24 h S2 (mean z^2 vs 1) t +2.15 on 65 clusters, still `unproven` under the 3.39 bar. It is partly tail-driven: ALL 1.51 -> 1.35 -> 1.25 -> 1.19 after dropping the 1, 2, 3 largest |z|. Eight of the ten largest |z| have z < 0 (print under the centre); the largest are Thu 09-10 (-5.82) and Wed 11-18 (-4.42).
- **The centre lead does NOT replicate**: hold-out mean z -0.07 (original -0.41). Retire "centre above print at 24 h" as a lead.
- **Not one weekday** (exploratory, 12 weekday cells + 3 contrasts looked at, no correction): Mon 1.30, Tue 1.32, Wed 1.36, Thu 1.94 (hold-out Thu 2.74 on 7, two events); Levene across weekdays p 0.71. A Monday close (Sunday-evening frame, market shut) is no wider, so it is not a weekend artefact.
- **Placebo horizons are not perfectly clean**: 2 h and 8 h std z about 1.0 in both groups, but 4 h hold-out is 1.29 (`ref` filter 1.60), 30% of events beyond 1.645, one event at -3.16 (09-26). The 4 h original is 1.00. So "wide only at 24 h" is not established; "wide at the longest and some mid horizons in the older months" is the careful reading (variance ratio hold-out/original 1.65, F p 0.15).
- Weekly KXCOPPERW (17 events, history now longer): 2 h and 4 h scorer bias +6.8c (t +2.91) and +7.2c (t +2.54), both halves positive, but 8 and 17 clusters with 3-6 rungs each; unproven, not pooled with the daily.

## 2. Can the width be bought? No (20 `cell.py` cells, `--tried 20`, 20-28 h and a 2-6 h placebo, plus KXWTI placebo; the tool's mirrors and horizon rows are further looks not counted)
- **YES wing buys lose**: YES mid 2-10c: **-4.97c a contract over 59 close days, t -3.08**, 0 YES hits in 363 rungs (halves -2.96 / -6.90); YES 5-15c: -6.61c, t -3.14, 57 days. The 2-6 h placebo loses almost as much (-3.77c, t -2.46; -7.97c, t -3.72), WTI does not (-0.40c, +1.04c): this is a thin copper wing rung that rarely hits and pays spread plus fee, not a tail mispricing. Excess z on the low side (print under the centre) does not show up on the high wing.
- NO on the 90-98c YES-mid side (the low-strike tail): -0.40c, t -0.10, 43 days; recorded size median 500 on 4 events.
- Selling the wings (NO on 2-10c and 5-15c): +1.15c (t 0.70) and +2.28c (t 1.07), one and five losing days of 59 and 57, worst -93.5c. One more loss on the 2-10c cell takes its mean to about -0.5c (arithmetic). `unproven`, size of the lottery stated, not a seat; consistent with the 12-26 wing-NO re-run (-0.32c at 0.5-1.5 h, LOSES).
- Verdict lines are copied whole in the output file; every cell is one observation per close day.

## 3. What this changes
- No copper bot is justified: the ladder is centred (hold-out mean z about 0), its width is too narrow at 24 h by about 1.5-1.7x in sd on 65 closes, but the wings that should pay for it lose after fee on the buy side and are a short-tail lottery on the sell side. The excess width is a fact about when the print lands far from the ladder (about 1 close in 4), which a taker cannot buy at a price that clears 3-6c of spread plus fee.
- What would still matter: a width-aware fair would only help a **maker/seller of both wings** who can survive the 1-in-4 tail days; that is a short-vol book with a -93c day on every lost lot, and the recorded books show a median size of 5-9 contracts on those rungs (4 recorded days only), so the P&L it could earn is dust. Not pursued.
- Next dated tests are unchanged: 12-27 23:00Z copper reopen (wing-NO script A, horizon scorer), 12-29 Hormuz and API, 12-30 EIA/SPR/rigs, 12-31 copper month-end.
