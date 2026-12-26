**Today's line: "Verdict: not evidence yet: 12 close days, 20 needed".** This is a scorer, not a finding. Nothing here is a seat, an idea or a bot.

# KXNATGASW pooled scorer: NO on the 10-25c rungs, 23.5-24.5 h before the close (2026-12-26, quant P3)

Files (all `research/notes/p3-natgasw-pooled-scorer-2026-12-26.*`): `prereg.txt` (written before the script existed, plus addendum A1), `py` (the scorer), `selftest.py` / `selftest.out.txt` (84 PASS, 0 FAIL, synthetic fixtures only), `out.txt` (today's run, with its sha256 line), this `md`.
Run: `python3 -I research/notes/p3-natgasw-pooled-scorer-2026-12-26.py --tried 50`. Without `--tried N` (N >= 50) it prints every number but REFUSES a verdict. 8 s.

## What it does
- Takes the colleague's cell unchanged (NO, YES mid 10-25c lower-inclusive, spread <= 5c, newest frame in 23.5-24.5 h, one observation per rung, NO ask = 1 - YES bid, 100-lot taker fee) from **both** `panel.history_frames` (hourly candle closes) and `panel.frames` (recorded). Each event from exactly ONE source, recorded preferred, decided on frame presence alone. Nested rungs of an event are one bet (mean per contract; the sum for one lot per rung is printed beside it); an event is one close day.
- Prints events found per source, which are scored, a per-event table, the pooled day statistics with a fixed-seed bootstrap (10,000, seed 20261226), the Clopper-Pearson one-sided 95% bound, the break-even loss rate q* = Wbar/(Wbar+Lbar), the mirror (YES 75-90c), the placebo (KXWTI, KXWTIW), a power note and the pre-registered verdict. The 50 looks already spent (48 grid + 2 reruns) are printed; the note's own tally for the whole question is 67, which is a different count.
- Rule (fixed before any outcome): supports a capped probe only if n >= 20 days AND mean > +3c AND CP95 upper bound on the losing-day rate < q* AND the mirror has >= 10 days with a mean below half the cell's. With no losing day Lbar is not observed: it is set to the mean entry cost (about 87c, what a rung loses if its YES hits) and the output says so.
- It reproduces `scripts/cell.py` exactly on synthetic fixtures (event nets, mirror, pooled mean, fee on 18 prices and two multipliers) and on today's real candle pool (11 days, +13.33c, worst +7.5c).

## True n today
**12 pooled close days**: 11 candle + 1 recorded (12-24, +14.10c, 500 displayed). Net **+13.40c** a contract after fees, bootstrap SE 1.04c, 5th-95th percentile [+11.73c, +15.14c], **0 losing days**, worst day +7.48c. CP95 upper bound on the losing-day rate 0.221 against q* 0.134 (Lbar assumed). Mirror: 6 days, -3.34c, 1 losing day (-90.6c): one-sided, not a width error, but 6 days is below the 10 needed to read it. Placebo KXWTI: 82 days, -8.17c, 22 losing; KXWTIW: no scoreable event.

## What did not reproduce (plain numbers)
- **The note says 9 candle days and +14.32c; today's data give 11 and +13.33c**, and `scripts/cell.py` re-run today gives the same 11 and +13.33c. The extra two are the two earliest events (08-28, +7.48c; 09-04, +10.31c). The note's grid saw 14 window events, today's history has 16: the candle history filled in after the scan. Both extra days pay. I did not reproduce 9 because 9 is no longer what the data say.
- **"20 close days on 2027-01-28" is not reachable.** Cell days are 12 of 17 events with a window frame (71%), not one per Friday. Even if every close from 12-31 to 01-29 fired, that is 17 days; 20 needs 02-19 at the very best and about 2027-03-18 at today's 71%. Also the weekly closes after 12-31 are Fridays 01-08, 01-15, 01-22, 01-29: the note's 01-07 to 01-28 are Thursdays. Holiday weeks close on Thursday (12-24 and 12-31 both, 22:00Z).
- Even at 20 days with no loser the rule can fail: today's q* is 0.134 and the k=0 bound at n=20 is 0.139; n=21 clears at today's q*, one loss needs n=34.

## Re-run dates
Weekly close 22:00Z (17:00 EST; it was 21:00Z until 10-30), confirmed in the market data. The two latest settle rows were 23:00Z and 23:10Z (once 00:01Z), so run **after 00:30Z the day after each close**: 12-31 close -> 2027-01-01 00:30Z, then 01-09, 01-16, 01-23, 01-30 (closes 01-08, 01-15, 01-22, 01-29), then every Friday close until the line changes from "not evidence yet". The script lists events found, pending events and ones with no rung in the cell, so it does not depend on this date list. Raise `--tried` by one for every variant of the cell anyone looks at.

## Limits
- Candle quotes are one HOURLY CLOSING quote with no depth; recorded books show displayed size (500 on the one recorded day). Candle days carry no evidence about fill size.
- **The recorded frames carry only a subset of the ladder** (13 rungs for 12-24, 4 for 12-31, against 40-59 in the candle history). The 12-31 recorded rungs sit at mids of about 3.5, 56, 72.5 and 82c, so no 10-25c rung is quoted today. Recorded days will fire less often than candle days; the two sources are not the same universe. An Engineering request to record the whole W ladder would speed this; I did not write one.
- One regime (Aug-Dec 2026). The cell came from a scan: 11 of the 12 days are candle days the lead was found on or older (two arrived after the scan). Only recorded days are forward: 1 today, +14.10c.
- The 12 h window of the same cell is -4.51c (11 days): the pattern is not stable across horizons. Every one of the 12 scored days is a single rung (the 0.1-wide ladder puts about one rung in a 15c band), so the nested-rung logic is built and tested but has not yet mattered, and each day is one quote.
- Same mechanism as P3-03 (upper rungs of a 17:00 ET ladder overpriced): a positive W cell corroborates P3-03 through the same quoters and the same gas regime; it does not diversify it.
