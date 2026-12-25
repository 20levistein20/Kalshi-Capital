# P3 natgas / TTF: every settled quote against its result (2026-12-25 15:00Z, quant P3, bell F)

Measurement, no bot, no edge claimed. Reproduce: `python3 scripts/calibration.py --series KXNATGAS --no-write --min-events 1`
(same for KXTTF, KXNGAS, KXHHGAS); output saved in `p3-calibration-allseries-2026-12-25.out.txt` (ledger tick 265).
The arithmetic below is `python3 -I p3-calibration-allseries-2026-12-25.py` (output `.script.out.txt`).

## What the ledger now holds (settled.json now covers every market the engine saw)
| series | settled events with a two-sided pre-close quote | candidate cells | unproven cells |
|---|---|---|---|
| KXNATGAS* (D 12-21..12-24 + W 12-24) | 5 (4 daily underlying-days + 1 weekly, same underlying) | 0 | 24 |
| KXTTF* (daily) | 5 events (cells show 2-3 each) | 0 | 3 |
| KXNGAS* (MAX/MIN), KXNATGASHIGHM/LOWM, KXHHGAS | 0 (all close 12-31/01-01) | n/a | n/a |

Dropped for no two-sided quote: 203 of 714 natgas observations (28%), the most lopsided rungs, so the cells are a selected sample.

## Why the 24 "unproven" cells say nothing
Every one is a cell where the held side has never lost in 4-5 events. Under a *calibrated* price that is the
usual outcome: P(no loss in 4 events) is 0.46-0.50 for the 75-90c YES cells, 0.45 for the 10-25c NO cell, 0.86 at
0-10c; the most surprising, NO on 25-50c rungs inside 2 h of the close (0 of 4 events won, mid 39c), is 0.14 before
the multiple-comparison correction and 1.00 after it (m = 146 tests). The +16 to +36c nets are a handful of
nested-rung clusters on four underlying days (12-21..12-24), not 4 independent shots at 4 different prices.
This agrees with the PM's rule (>= 10 independent underlying-days) and with LADDERFAIR-318 (width too wide, n = 4).

## Dated schedule (nothing can be scored before it)
- KXNATGASD-26DEC2817 is already listed (5 rungs, all two-sided), closes 12-28 22:00Z; the HH perp reopens 12-27 23:00Z.
  Weekday dailies 12-28, 12-29, 12-30, 12-31 and 01-04/01-05 (01-01 holiday listing unverified) take the daily count to 10 about 01-05 (estimate, not a Kalshi schedule).
- KXNATGASMON-26DEC3117 and KXTTFMON-31DEC261659 close 12-31 21:59-22:00Z; KXNGASMAX/MIN-26DEC31 and KXNATGASHIGHM/LOWM-31DEC26 close 01-01 04:59Z, each one event.
- No natgas or TTF market settles between now and 12-28 22:00Z, so there is nothing to score in the next 55 hours.

## Verdict
No seat, no build. A taker bot on any of these cells would be trading a 4-cluster artefact. Re-run the same
command after the 12-28 22:00Z settle and after 12-31/01-01; promote a cell only at >= 10 independent days with a
post-fee net above 1c and at least one losing event in the cell.
