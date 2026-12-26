# P4 AAA last-hour shoulder: mechanism, timing, prior art (2026-12-26). Read-only; NO edge claimed.

Scripts (python3 -I, repo root; outputs beside them): `p4-aaa-shoulder-mechanism-2026-12-26.py` (+`.out.txt`), `-b.py` (centre error by horizon), `-c.py` (lead split by period and spread filter). Data: `engine.panel` history frames (hourly closing quotes, size unknown), `panel.prints`.

## 1. Timing
| | KXAAAGASD | KXDIESELD |
|---|---|---|
| ladder lists / closes | 13:00Z D-1 (8 AM ET) / 04:59Z D = **23:59 ET D-1** (03:59Z while on EDT, before 11-01) | same |
| "last hourly quote" in 0.5-1.5 h | candle ending 04:00Z = **23:00 ET**, h to close 0.98 (122 and 123 events, min 0.54) | same |
| national print posted | after the close: state prints land 08:37-09:05Z (`pods/P8/NOTES.md` l.683), weekly/monthly ladders re-centre 09:16-10:17Z (`overreact_828_publication_window.out.txt`) | same |
| rung settles (`settle_values.json`) | 14:05-15:45Z (9.1-10.8 h after close), expiry field 15:00Z | same |
| two-sided rungs at last hour, step | median 3-4, **0.5c apart**; 1.03 rungs per event in the 10-25c band (68 rungs, 66 events) | median 4-6, 0.5c |

The print for D is NOT on AAA's page at the last quote: it is posted about 4-5 h later, and the ladder closes before date D begins in ET. What the ladder knows is a forecast. Print minus the ladder's 50% crossing (cents), by hours before close (`-b.out.txt`): gas sd 0.97 (15 h), 0.66 (12), 0.51 (9), 0.33 (6), 0.27 (3), **0.21 (1 h)**; diesel 1.22, 0.96, 0.98, 0.72, 0.66, **0.48**. Against that: last print as forecast sd 1.8c gas / 2.9c diesel, print history with momentum 1.3 / 1.7c. So at 23:00 ET the print is known to inside ONE rung (gas mean |error| 0.16c, diesel 0.29c, rung step 0.5c), and the ladder is 6x better than anything built from prints. Where the information arrives between 13:00Z and 04:00Z I could not determine: no new AAA print appears in that window, so it is wholesale/other books or an AAA page effect I cannot see. **So yes: the edge, if real, is information the ladder already holds.** A bot with only ctx (ladder, perps) cannot know the print better than the ladder; the only thing it can do is trade the ladder's own residual miscalibration (sell the rung one step above its own centre), which needs no AAA feed but also cannot be improved by one. Its payoff is a short tail: win +15.7c, lose about -85c (3 losses in 68 rungs).

## 2. Prior art (not new, not a clean null)
This exact cell (1 h, NO at 75-90c paid = YES 10-25c) was already measured on a smaller sample:
- `research/notes/p4-gas-calib-history-2026-12-26.out.txt` l.96: "KXAAAGASD 1h NO 75-90 n_ev=17 lost=2 net=+4.24c p_day=0.2949 both_halves=False".
- `research/notes/p4-diesel-history-2026-12-26.out.txt` l.76: "KXDIESELD 1 NO 75-90 12 days, -5.23c, 3 lost, p 0.69, halves -15.84/+19.51" (diesel 10-25 YES side also loses).
- Those used candles from 10-12 only (69 of 120 D events, note l.8) and NO spread filter. The history now holds 120 days from 08-22, so the new t comes from added Aug-Sep events and the 5c filter, not from a new mechanism.
No desk owns it: P5 NOTES has 0 AAA D/W mentions; P8's AAA work is width at 12-20 h (OVERREACT-838, ladder too NARROW, open, `p8-aaa-diesel-d-width-prior-art-2026-12-24.md` table) and maker/flow (MAKER-806/811/816 rejected); OVERREACT-826 already says the closing ladder is "honest... right to 0.3c". The lead says too WIDE one step above centre in the last hour: opposite direction to 838, different horizon. I found no list of "17 nulls"; the nearest are the PASSTHROUGH-408/409/412/413/414/416/418/419 rejections in `pods/P4/decisions.jsonl`.
**Honest N on national AAA D/W taker cells:** 48 tested (of 160 declared) in 412, 80 (of 130) in 413, 28 in the 12-25 calibration, 16 favourite cells, plus 334 printed cells in 416 and the fund-wide scan m = 812 (`research/calibration/history.md`: AAA D rows "no edge"). So at least ~170 tested price/side/horizon cells and ~500 counting 416, against `--tried 13`.

**Sensitivity of the lead (`-c.out.txt`, same cell.py code):**
| variant | close days | net/day | t | losing days |
|---|---|---|---|---|
| spread <= 5c (headline) | 55 | +8.45c | 2.79 | 3 |
| spread <= 8c | 60 | +5.38c | 1.60 | 6 |
| no spread filter | 72 | +5.84c | 2.43 | 7 |
| 5c, before 10-12 / from 10-12 | 30 / 25 | +10.16c / +6.38c | 3.20 / 1.16 | 1 / 2 |
| 5c, from 10-12, gas / diesel | 15 / 10 events | +7.96c / +4.03c | 1.16 / 0.42 | 1 / 1 |
The 3 losses: gas 10-05, diesel 10-24, gas 11-05; **0 of the 12 band rungs after 11-05** (Dec: 3). Hits by month: Aug 0/3, Sep 0/29, Oct 2/22, Nov 1/12, Dec 0/3.

## 3. Longshot or width? (rungs at the last-hour frame; cents; C = YES-mid 50% crossing)
| | gas | diesel |
|---|---|---|
| events with a crossing | 90 | 99 |
| print minus C: mean (t), sd | -0.07 (-2.9), 0.21 | -0.04 (-0.8), 0.47 |
| C minus last print / actual drift | -0.05 / -0.11 | -0.68 / -0.72 |
| band rung: strike minus C / minus last print | +0.37 / -0.09 | +0.63 / -0.00 |
| band rung mid vs YES hit | 16.2% vs 4.9% (2/41) | 15.0% vs 3.6% (1/28) |
| sd implied by the rung's price vs realised sd(print-C) | 0.38 vs 0.21 (1.8x) | 0.61 vs 0.46 (1.3x) |
All rungs, pooled, strike minus C: -0.30..-0.05 mid 81.2 / hit 81.2 (n 112); -0.6..-0.3 85.6 / 85.1; +0.05..+0.3 mid 20.0 / hit 12.8 (125); +0.3..+0.6 15.9 / 4.8 (63); +0.6..+1.0 7.9 / 1.0 (105); beyond +1.0 4.8 / 1.5. Rungs overlap within events, so these are descriptive.

Reading: not a far-away lottery ticket (the strike is ONE step, 0.4-0.6c, above the centre, and sits at the last print, +/-0.1c) and not a big centre bias (-0.04 to -0.07c, a tenth of a step). The upper side is priced about 1.3-1.8x too wide for the realised centre error while the lower side is calibrated, so it is one-sided, which a pure width error would not be (the mirror cell is -2.37c). Centre bias of ~0.07c plus width excess both fit; n = 66 events cannot separate them. Regime caveat: prints fell 0.54c/day on average in this window and rose on only 29-32% of days, a rung sitting at the last print needs an up day; this is one decline, not tested in a rise.

## Not determined / blocked
Where the ladder's information comes from; AAA page timing to the minute (only inferred from ladder moves and state-print landings); size (candles carry none; one recorded event, 1,134 contracts); why 412/413 cell counts differ from cell.py (n 17/12 vs 39/27: sample start and spread filter, not reconciled line by line). No Kalshi connector call was made; no file outside this note and its three scripts was written.
