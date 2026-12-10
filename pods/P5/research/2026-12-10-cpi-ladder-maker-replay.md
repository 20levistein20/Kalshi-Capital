# P5 shortlist idea (1): CPI-ladder maker, fill-feasibility replay over the Nov 2026 print

*2026-12-10 ~19:50-20:10Z, P5 researcher (Opus), for PM Celeste Navarro. Read-only on `data/`. Script:
`pods/P5/research/cpi_ladder_replay.py` (run from the repo root; `--fills`, `--table`, `--edge X`, `--control`). Every number
below is printed by that script, except the Kalshi `get_market` reads it embeds (FINAL dict, fetched 2026-12-10
19:51:57-19:52:11Z).*

**Verdict: fills are feasible, edge is not. Do not build this maker on this fair.** Flow reaches a fair-anchored quote
on these ladders many times a day (49 simulated fills, 1,026 lots in 35.7 h under the strict snapshot rule). But the
simple ladder fair lost money: **-$164.31 net, -16.0c per lot, against +4.5c booked edge at fill**. Even a fair-free
two-sided control lost -2.0c per lot. The fair is less accurate than the book it is quoting
(Brier 0.0701 vs 0.0652 for the strike's own mid). This is one release, so the dollar figures are four correlated bets,
not ~49 independent ones. The direction is still clear: the fair's disagreements with the book were wrong.

## 1. Data and tickers
- **Ladders (confirmed in the snaps):** `KXCPI-26NOV` (9 strikes T-0.3..T0.5, maker fee charged, close 13:29Z),
  `KXCPICORE-26NOV` (11, T0.0..T1.0, maker-free, close 13:25Z), `KXCPIYOY-26NOV` (7 in the snaps: T3.4..T3.9, T4.1, maker
  fee, 13:29Z), `KXCPICOREYOY-26NOV` (6: T2.6..T3.0, T3.2, maker-free, 13:25Z). The engine snapshot list is filtered, so
  extreme rungs (e.g. YoY T3.0-T3.3, core YoY T3.1) are missing. Fees from `m.fee` = `['k', 1.0, 1|0]` and
  `engine/fees.py` (maker = ceil(1.75% x C x P(1-P))), the same call the paper broker uses.
- **Snapshots:** 71 frames, 12-09 01:36Z -> 12-10 13:16Z (35.7 h before close; there are no Nov-ladder snaps before
  12-09 in `data/snaps/`, so this is T-36h, not T-3d). Nothing after 13:16Z lists these markets.
- **Last window, 13:16Z -> close:** taken from `get_market` after settlement (lifetime `volume_fp`, `last_price`), for the 21
  strikes I read. It is release-adjacent and moved: KXCPI T-0.1 traded 2,327 lots after 13:16Z and its last print was 39c
  (book 28/29 at 13:16Z); T-0.2 last printed 66c (book 76/77).
- **Outcomes:** Kalshi `result` via `get_market` for all 21 inner strikes: every one matches the print (headline MoM -0.1,
  core MoM 0.2, YoY 3.7, core YoY 2.9); all are `finalized`. Tail strikes not read take their outcome from the print.
- **Restore:** `nbs/nas` restored as in `pods/P4/research/zerofill_replay.py` (NO bid size = YES ask size).
- **Flow seen (`--table`):** 1,947 strike-window rows; 622 had volume. In those, `last` ended at/through the YES bid in 242
  and at/through the YES ask in 360.

## 2. Pre-declared rules (fixed before any fill was scored)
- **Fair.** For strike k, the anchors are the other strikes of the same ladder in the same snapshot, two-sided, with
  spread <= 2c (MACRO-007's anchor rule). Use the nearest anchor below and the nearest above.
  `fair = Phi(z_lo + (k-lo)/(hi-lo) x (z_hi - z_lo))`, with z = Phi^-1(anchor mid). This is probit interpolation between
  the neighbours: monotone (it lies between their mids), it never reads the strike's own book, and it is exact if the
  outcome is normal. If there is no anchor on one side, there is no quote.
  Hand check: 12-10 12:15Z, T-0.3 95/97 and T-0.1 26/27 give fair(T-0.2) = Phi((1.751 - 0.628)/2) = 0.713, matching the
  script. T-0.2's own book was 77/78.
- **Quote** (each snapshot, each strike with a two-sided book, each side; Q = 25 lots): take the most aggressive
  post-only price whose edge is >= 2c **after the maker fee** (fee(L, 25)/25).
  - YES: 1c inside (`yb+1c` if it is < `ya`, queue 0), else join `yb` (queue = `ybs`).
  - NO: 1c inside (`1-ya+1c`), else join `1-ya` (queue = `yas`).
  - The order lives one window and is re-posted with a fresh queue at the next snapshot (as the P5 bots' re-posts do).
- **Fill** (window = consecutive snaps <= 45 min apart, plus 13:16Z -> close). The window must have `dvol > 0`, and
  `last(t+1)` must be at or through the quote (YES bid L: last <= L; NO bid L: last >= 1-L).
  - **Strict (primary):** fill = floor(min(25, 0.5 x dvol - queue_ahead)), for at-prints AND through-prints. The queue is
    always paid first, and 0.5 is the engine's `maker_print_fraction`.
  - **Engine-like (upper bound):** a through-print fills directly, as in `engine/broker.py` `process_resting`:
    floor(min(25, 0.5 x dvol)).
  - **Known generosity of both rules:** the whole window's volume is credited to our side and our price. Section 5 shows
    what that costs.
- **Score.** Settlement P&L = qty x (outcome - L) - maker fee, with outcome on the side's token. Markout = mid of the
  snapshot nearest fill+60 min (+-20 min, before close) minus L.
  - **LATE** = the window starts within 3 h of the ladder's close. The ladders close at 13:25/13:29Z, before the 13:30Z
    print, so **no fill can happen 13:25-15:30Z**. The release-adverse exposure is the run-up, mostly 13:16Z -> close.

## 3. Results (strict rule, edge >= 2c, Q 25)
| slice | fills | lots | net P&L | per lot | edge@fill | 60-min markout |
|---|---|---|---|---|---|---|
| all | 49 | 1,026 | **-$164.31** (fees $2.11) | **-16.01c** | +4.50c | -0.17c (832 lots) |
| early (>3h to close) | 39 | 782 | -$147.53 | -18.87c | +4.50c | -0.06c |
| late (<3h to close) | 10 | 244 | -$16.78 | -6.88c | +4.50c | -2.00c (50 lots) |
| of which 13:16Z -> close | 2 | 50 | +$9.25 | +18.50c | +5.11c | n/a (closed) |
| *engine-like rule, all* | 54 | 1,128 | -$182.25 | -16.16c | +4.57c | -0.14c |

**Per ladder (strict):** KXCPI 14 fills / 302 lots / -$75.32; KXCPICORE 7 / 145 / +$32.37; KXCPIYOY 18 / 406 / -$77.13;
KXCPICOREYOY 10 / 173 / -$44.23.

**Where the loss came from:** shoulder rungs where the probit fair sat 2-9c on the wrong side of the book for the whole
36 h. KXCPI T-0.2 NO: 13 fills, 277 lots, -$75.06 (edge@fill 5.5c; it settled YES). KXCPIYOY T3.6 NO: 7 fills, 151 lots,
-$48.40. KXCPICOREYOY T2.8 NO: 5 fills, 125 lots, -$40.50. The one big winner was KXCPICORE T0.2 NO: 4 fills, 70 lots,
+$31.12.

The 60-min markout is about 0, so the takers were not informed on a 1-hour horizon. The loss is at settlement: **the
fair, not the counterparty, was wrong**.

**Release-adverse share:** the last 3 h contributed -$16.78 of -$164.31 (10%). The final 13:16Z -> close window
contributed +$9.25 (2 fills). The loss is not a release effect. It is the fair's shape error, which persists all day.

**Capacity:** 1,026 lots at Q 25 over 35.7 h, about 690 lots/day across four ladders (snapshot upper bound). The largest
fill per window is capped at 25 by Q; 38 of 49 fills hit the cap. The tape check (section 5) suggests real capacity is far
lower.

### Sensitivity (same rules, other edge thresholds; script `--edge`)
| min edge | quotes | fills | lots | net P&L | per lot |
|---|---|---|---|---|---|
| 1c | 667 | 60 | 1,279 | -$194.16 | -15.18c |
| **2c** | 542 | 49 | 1,026 | -$164.31 | -16.01c |
| 3c | 449 | 37 | 801 | -$137.14 | -17.12c |
| 4c | 342 | 23 | 545 | -$94.28 | -17.30c |
| 6c | 190 | 10 | 226 | -$44.78 | -19.81c |
| control: no fair, both sides at best post-only price, mid 3-97c | 1,368 | 153 | 3,323 | -$65.20 | -1.96c |

A larger "edge" makes the loss per lot worse: the fair's biggest disagreements with the book were its worst calls. In
the control, the last 3 h made +$11.52 and the 13:16Z -> close window made +$32.61 (7 fills). In this one release, flow in
the last minutes went the right way for a maker. One release cannot say whether that recurs.

### Is there information in the fair? (independent of fills; 730 strike-snapshots with a fair)
- Brier score: fair **0.0701** vs the strike's own mid **0.0652**. With the own mid in 3-97c: 0.0744 vs 0.0696.
- Where |fair - mid| >= 2c (487 strike-snapshots, 15 strikes), the outcome moved **-6.98c per contract against** the fair's
  direction, measured from mid with no fee.
- Only 2 of 15 strikes favoured the fair: KXCPICORE T0.2 (+44.2c) and KXCPICOREYOY T2.9 (+11.8c), both core, both
  "sell the rung above the mode". The headline ladders were wrong on every strike.
- Diagnosis: probit-linear interpolation assumes a normal outcome. Three ladders put 45.5-50% on one 0.1pp bucket
  (pre-print record §2: headline MoM -0.1 at 50, YoY 3.7 at 46, core YoY 2.9 at 45.5), more peaked than a normal
  through its neighbours. Core MoM was split 39/35 over 0.2/0.3, and core MoM is the one ladder where the fair made
  money. So the fair systematically calls the first
  rung beyond the mode overpriced on the side away from the mode. That is a model-shape error, not a mispricing.

## 4. Fill table (strict rule; `--fills` prints both rules)
Side Y = YES bid, N = NO bid (sell YES). L and fair: L is in the side's token (N 0.33 = a YES offer at 67c), fair is
always P(YES). `last` = `last(t+1)` and whether it was at or through the quote. res = outcome
on the side's token. mk60 is blank where +60 min falls after close. L = late (<3h to close). Rows 48-49: the window ends
at the ladder's close (13:25Z for core), shown as 13:29.

| # | window (UTC) | strike | side / how | L | q ahead | dvol | last | qty | fair | edge | res | P&L $ | mk60 | late |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 12-09 02:37->12-09 03:08 | KXCPI T-0.2 | N inside | 0.30 | 0 | 210 | 0.70 at | 25 | 0.661 | 3.5c | 0 | -7.60 | +0.5c |  |
| 2 | 12-09 03:08->12-09 03:38 | KXCPI T-0.2 | N inside | 0.30 | 0 | 3 | 0.71 thru | 1 | 0.661 | 3.5c | 0 | -0.31 | +0.5c |  |
| 3 | 12-09 04:09->12-09 04:39 | KXCPI T-0.2 | N join | 0.30 | 7 | 414 | 0.71 thru | 25 | 0.661 | 3.5c | 0 | -7.60 | +0.5c |  |
| 4 | 12-09 09:16->12-09 09:46 | KXCPICOREYOY T2.9 | Y inside | 0.16 | 0 | 2 | 0.15 thru | 1 | 0.181 | 2.1c | 0 | -0.16 | -0.5c |  |
| 5 | 12-09 09:46->12-09 10:17 | KXCPICOREYOY T2.9 | Y join | 0.16 | 1 | 10 | 0.15 thru | 4 | 0.181 | 2.1c | 0 | -0.64 | -1.0c |  |
| 6 | 12-09 10:48->12-09 11:18 | KXCPICOREYOY T2.9 | Y inside | 0.15 | 0 | 30 | 0.15 at | 15 | 0.181 | 3.1c | 0 | -2.25 | -0.5c |  |
| 7 | 12-09 13:51->12-09 14:22 | KXCPICOREYOY T2.9 | Y inside | 0.14 | 0 | 39 | 0.14 at | 19 | 0.181 | 4.1c | 0 | -2.66 | +2.0c |  |
| 8 | 12-09 14:22->12-09 14:52 | KXCPIYOY T3.6 | N inside | 0.33 | 0 | 115 | 0.68 thru | 25 | 0.609 | 5.7c | 0 | -8.35 | -0.5c |  |
| 9 | 12-09 16:55->12-09 17:25 | KXCPIYOY T3.6 | N join | 0.32 | 404 | 1338 | 0.68 at | 25 | 0.609 | 6.7c | 0 | -8.10 | +0.5c |  |
| 10 | 12-09 16:55->12-09 17:25 | KXCPICOREYOY T2.8 | N join | 0.35 | 766 | 2570 | 0.68 thru | 25 | 0.598 | 5.2c | 0 | -8.75 | +0.5c |  |
| 11 | 12-09 16:55->12-09 17:25 | KXCPICORE T0.2 | N join | 0.55 | 24 | 52 | 0.45 at | 1 | 0.375 | 7.5c | 1 | +0.45 | -0.5c |  |
| 12 | 12-09 18:26->12-09 18:56 | KXCPIYOY T3.7 | Y inside | 0.22 | 0 | 228 | 0.21 thru | 25 | 0.249 | 2.5c | 0 | -5.58 | +0.5c |  |
| 13 | 12-09 19:57->12-09 20:28 | KXCPIYOY T3.6 | N join | 0.33 | 1140 | 2665 | 0.68 thru | 25 | 0.622 | 4.4c | 0 | -8.35 | -1.5c |  |
| 14 | 12-09 19:57->12-09 20:28 | KXCPI T-0.2 | N join | 0.28 | 78 | 870 | 0.75 thru | 25 | 0.634 | 8.3c | 0 | -7.09 | -0.5c |  |
| 15 | 12-09 20:58->12-09 21:29 | KXCPI T-0.2 | N inside | 0.27 | 0 | 68 | 0.73 at | 25 | 0.634 | 9.3c | 0 | -6.84 | +1.5c |  |
| 16 | 12-09 20:58->12-09 21:29 | KXCPICOREYOY T2.9 | N inside | 0.78 | 0 | 18 | 0.22 at | 9 | 0.184 | 3.6c | 1 | +1.98 | +1.0c |  |
| 17 | 12-09 21:59->12-09 22:30 | KXCPIYOY T3.6 | N join | 0.31 | 55 | 697 | 0.69 at | 25 | 0.637 | 4.9c | 0 | -7.85 | -0.5c |  |
| 18 | 12-09 23:31->12-10 00:01 | KXCPIYOY T3.8 | Y inside | 0.05 | 0 | 221 | 0.04 thru | 25 | 0.083 | 3.2c | 0 | -1.28 | +0.5c |  |
| 19 | 12-09 23:31->12-10 00:01 | KXCPI T-0.2 | N join | 0.28 | 246 | 675 | 0.72 at | 25 | 0.640 | 7.6c | 0 | -7.09 | +0.5c |  |
| 20 | 12-09 23:31->12-10 00:01 | KXCPICOREYOY T2.8 | N join | 0.33 | 401 | 1548 | 0.69 thru | 25 | 0.635 | 3.5c | 0 | -8.25 | -0.5c |  |
| 21 | 12-10 00:01->12-10 00:32 | KXCPIYOY T3.8 | Y inside | 0.05 | 0 | 1090 | 0.04 thru | 25 | 0.085 | 3.4c | 0 | -1.28 | +0.5c |  |
| 22 | 12-10 01:02->12-10 01:32 | KXCPIYOY T3.8 | Y join | 0.05 | 51 | 192 | 0.05 at | 25 | 0.083 | 3.2c | 0 | -1.28 | +0.5c |  |
| 23 | 12-10 02:03->12-10 02:34 | KXCPICORE T0.2 | N join | 0.55 | 63 | 598 | 0.45 at | 25 | 0.356 | 9.4c | 1 | +11.25 | +0.5c |  |
| 24 | 12-10 03:04->12-10 03:36 | KXCPI T-0.2 | N join | 0.28 | 100 | 465 | 0.72 at | 25 | 0.654 | 6.3c | 0 | -7.09 | +0.0c |  |
| 25 | 12-10 03:04->12-10 03:36 | KXCPICOREYOY T2.8 | N join | 0.32 | 896 | 2720 | 0.70 thru | 25 | 0.651 | 2.9c | 0 | -8.00 | -1.0c |  |
| 26 | 12-10 03:36->12-10 04:07 | KXCPIYOY T3.5 | N join | 0.06 | 799 | 2044 | 0.94 at | 25 | 0.910 | 2.9c | 0 | -1.53 | -0.5c |  |
| 27 | 12-10 03:36->12-10 04:07 | KXCPICORE T0.1 | Y join | 0.79 | 5 | 1040 | 0.79 at | 25 | 0.819 | 2.9c | 1 | +5.25 | +0.5c |  |
| 28 | 12-10 04:07->12-10 04:37 | KXCPIYOY T3.8 | Y join | 0.05 | 51 | 2754 | 0.04 thru | 25 | 0.080 | 2.9c | 0 | -1.28 | -0.5c |  |
| 29 | 12-10 04:37->12-10 05:07 | KXCPICOREYOY T2.8 | N inside | 0.31 | 0 | 200 | 0.69 at | 25 | 0.663 | 2.7c | 0 | -7.75 | +0.0c |  |
| 30 | 12-10 05:07->12-10 05:38 | KXCPIYOY T3.7 | Y inside | 0.27 | 0 | 945 | 0.24 thru | 25 | 0.351 | 7.7c | 0 | -6.84 | -1.5c |  |
| 31 | 12-10 06:08->12-10 06:39 | KXCPICOREYOY T2.8 | N inside | 0.31 | 0 | 748 | 0.70 thru | 25 | 0.663 | 2.7c | 0 | -7.75 | -0.5c |  |
| 32 | 12-10 06:39->12-10 07:10 | KXCPI T-0.2 | N inside | 0.27 | 0 | 1185 | 0.75 thru | 25 | 0.692 | 3.4c | 0 | -6.84 | -2.5c |  |
| 33 | 12-10 07:10->12-10 07:40 | KXCPIYOY T3.7 | Y inside | 0.25 | 0 | 10 | 0.24 thru | 5 | 0.288 | 3.4c | 0 | -1.27 | -0.5c |  |
| 34 | 12-10 07:10->12-10 07:40 | KXCPIYOY T3.5 | N inside | 0.05 | 0 | 542 | 0.95 at | 25 | 0.911 | 3.8c | 0 | -1.28 | +0.0c |  |
| 35 | 12-10 07:40->12-10 08:11 | KXCPIYOY T3.6 | N inside | 0.29 | 0 | 3 | 0.72 thru | 1 | 0.678 | 2.8c | 0 | -0.30 | -1.0c |  |
| 36 | 12-10 07:40->12-10 08:11 | KXCPIYOY T3.5 | N inside | 0.05 | 0 | 91 | 0.96 thru | 25 | 0.913 | 3.5c | 0 | -1.28 | +0.0c |  |
| 37 | 12-10 07:40->12-10 08:11 | KXCPI T-0.2 | N inside | 0.25 | 0 | 2 | 0.76 thru | 1 | 0.707 | 3.9c | 0 | -0.26 | -0.5c |  |
| 38 | 12-10 10:12->12-10 10:43 | KXCPIYOY T3.6 | N join | 0.30 | 36 | 190 | 0.70 at | 25 | 0.675 | 2.1c | 0 | -7.60 | -1.0c |  |
| 39 | 12-10 10:12->12-10 10:43 | KXCPI T-0.2 | N inside | 0.24 | 0 | 154 | 0.76 at | 25 | 0.707 | 4.9c | 0 | -6.08 | +1.0c |  |
| 40 | 12-10 10:43->12-10 11:14 | KXCPI T-0.2 | N inside | 0.25 | 0 | 52 | 0.76 thru | 25 | 0.707 | 3.9c | 0 | -6.34 | -2.5c | L |
| 41 | 12-10 11:44->12-10 12:15 | KXCPI T0.1 | Y join | 0.01 | 1010 | 2432 | 0.01 at | 25 | 0.043 | 3.3c | 0 | -0.26 |  | L |
| 42 | 12-10 11:44->12-10 12:15 | KXCPI T-0.2 | N inside | 0.25 | 0 | 3847 | 0.78 thru | 25 | 0.707 | 3.9c | 0 | -6.34 | -1.5c | L |
| 43 | 12-10 12:15->12-10 12:45 | KXCPIYOY T3.7 | Y inside | 0.23 | 0 | 565 | 0.22 thru | 25 | 0.272 | 3.9c | 0 | -5.83 |  | L |
| 44 | 12-10 12:15->12-10 12:45 | KXCPICORE T0.2 | N join | 0.57 | 500 | 1039 | 0.43 at | 19 | 0.403 | 2.7c | 1 | +8.17 |  | L |
| 45 | 12-10 12:15->12-10 12:45 | KXCPI T-0.2 | N join | 0.22 | 200 | 2034 | 0.78 at | 25 | 0.713 | 6.4c | 0 | -5.58 |  | L |
| 46 | 12-10 12:45->12-10 13:16 | KXCPIYOY T3.6 | N join | 0.31 | 533 | 4709 | 0.70 thru | 25 | 0.624 | 6.2c | 0 | -7.85 |  | L |
| 47 | 12-10 12:45->12-10 13:16 | KXCPICORE T0.3 | Y join | 0.08 | 50 | 1078 | 0.08 at | 25 | 0.122 | 4.2c | 0 | -2.00 |  | L |
| 48 | 12-10 13:16->12-10 13:29 | KXCPICORE T0.2 | N inside | 0.55 | 0 | 233 | 0.48 thru | 25 | 0.400 | 5.0c | 1 | +11.25 |  | L |
| 49 | 12-10 13:16->12-10 13:29 | KXCPICORE T0.3 | Y inside | 0.08 | 0 | 1015 | 0.08 at | 25 | 0.133 | 5.3c | 0 | -2.00 |  | L |

## 5. Limits, and what the snapshot rule overstates
- **Tape check (the one ladder strike with a real taker-side tape, `KXCPIYOY-26NOV-T3.8` in `data/episodes`).** For its 4
  strict fills (YES bid 5c), the snapshot rule gives 25 lots each, 100 in total. The engine rule run on the real prints
  (taker side, price, 0.5 x n, queue first) gives **5, 1, 0, 0**.
  - In 23:31Z -> 00:01Z the tape is complete (221 lots = window dvol 221). Only 10 of those 221 lots were YES sellers at
    or through 5c: 5 lots vs 25.
  - The other windows' tapes are partial (16 of 1,090 lots; 0 of 192; 299 of 2,754), so they are lower bounds.
  - Conclusion: crediting the whole window's volume to our side overstates fills, possibly by about 5x on this strike.
    "Last at or through" is weak evidence of side. The P&L sign is unaffected: per-lot P&L is set by the fair, not the
    count.
- **One release.** All fills on a ladder share one outcome, so this is about 4 correlated bets (one per ladder), not 49.
  Losing on 3 of 4 ladders with a fair that also loses on Brier is consistent evidence, but it is not a large sample.
- **30-min snapshots are blind to sub-window flow.** Queue depletion by cancels, the price path inside the window, and
  our own quote's effect on the book are invisible. `q_ahead` is the displayed touch size (the snaps carry no depth),
  and re-posting every window resets it (conservative).
- **The window is T-36h, not T-3d.** There are no Nov-ladder snaps before 12-09 01:36Z. The 13:16Z -> close window uses
  post-settlement `get_market` volume and last, so it shows where the last print landed, not the book at close.
- **The fair is one simple, pre-declared choice.** A better shape (e.g. a fitted skewed or peaked distribution, the
  MoM-YoY identity of MACRO-005, or the exact-bucket books of MACRO-007) could do differently. Any such fair must first
  beat the own-mid Brier on recorded releases before a maker is built on it.

## 6. Verdict for the PM
- **Fill-feasibility (LESSONS P2-02 rule): passes, with a caveat.**
  - In-universe flow reached a fair-anchored quote in 49 of 542 quote-windows. Even at a 5x haircut from the tape check,
    that is about 200 lots per release over 36 h.
  - The universe has no absence-of-flow filter. 622 strike-windows had volume in the 36 h replayed.
  - A bot would be fillable. Capacity is a few hundred lots per release, 12 CPI releases a year.
- **Edge: none in this replay, and negative evidence for the simple fair.** -16.0c per lot realised against +4.5c booked;
  the fair loses to the book on Brier; a bigger edge threshold loses more per lot.
  - Do not build a maker on neighbour-interpolated fair. Shortlist idea (1) needs a fair that beats the own mid on
    recorded releases first, which is an offline test on the snaps of each future print.
  - The fair-free control (-2.0c per lot; +$32.61 in the final pre-close window) is the only hint of a maker-friendly
    pocket. It is one release and should be logged, not acted on.
- **Release-adverse windows:** they did not drive the result (10% of the loss). On the Nov ladders a maker cannot be
  filled 13:25-15:30Z, because the ladders close before the print.
