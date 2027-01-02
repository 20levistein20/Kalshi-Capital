---
id: CRACK-850
title: Is the AAA / diesel last-hour shoulder (NO at YES 10-25c, HO-FUND-005) a width premium that is larger when the RBOB / DIESEL perp says the print is far from the rung? - REJECTED as unmeasurable (3 cell events have a perp; 2.1 to 4.9 years to read a far-minus-near split) and the premise fails (the last-hour ladder already sits 0.19c from the print; its excess width is a constant 0.58 of its own width, independent of retail vol and of the ladder's width, n = 75)
family: crack
desk: P4, P2
mandate: P4, P2
author: "researcher subagent (Head of Research bandit pick: crack)"
status: rejected
claimed_by: null
created: 2027-01-02
---

**Status note.** Every number below comes from a script in `research/notes/code/crack850_*.py` (outputs beside them, `.out.txt`), run 2027-01-02 on data synced to 2027-01-02 00:48Z, through the default readers (hold-out excluded: no `holdout=` argument, `data/meta/panel/history/` never opened). No web page was opened and none is cited. Nothing is registered.

## Hypothesis
HO-FUND-005 registers fund-wide that NO on a daily rung priced 10-25c one hour before the close pays (in sample on the two AAA ladders alone: +8.45c net, t 2.79, 55 close days). The question handed to this idea: is that cell a **width premium** that is larger when the perp-implied print is FAR from the rung (RBOB perp for KXAAAGASD, DIESEL perp for KXDIESELD, each perp number taken from a candle that ended at least 1 h before the quote, so older than it) than when it is near? A yes would say the payer buys distance and would give a filter; a no leaves the cell a plain last-hour compression. The split cannot be read for years (section 1) and the premise behind it does not hold for these two ladders (section 2).

## Mechanism (why the edge exists and who is on the other side)
None added. SPREADMR-260 measured the daily ladders' last-hour width on six series (PIT variance 0.0515 against 0.0833 calibrated) and PASSTHROUGH-420 the AAA cell; the payer is still unnamed (a buyer of a 10-25c 'above' ticket in the hour when the print is already known to one rung). What this idea adds is a negative: **the perp cannot be what tells the ladder's payer the print is far, because the print is a retail average, not the wholesale price.** KXAAAGASD and KXDIESELD list at 13:00Z the day before, close 04:59Z (23:59 ET), and the print of date D is posted 4-5 h after the close (`p4-aaa-shoulder-mechanism-2026-12-26.md` section 1). At the last quote (23:00 ET) the wholesale move that matters for D's retail average is already in the ladder: its 50% crossing sits a mean of 0.19c from the print (section 2) against an implied sd of 0.47c.

## Markets and data
- Series: KXAAAGASD, KXDIESELD (daily, `greater` rungs). Cell = NO at the ask, YES mid 10-25c, spread at most 5c, newest frame 0.5-1.5 h before the close: the `cell.py` / HO-FUND-005 spec restricted to these two series.
- Data: `panel.history_frames` (hourly closing quotes, size 0, no perps) and `panel.frames` (recorded 30-minute frames, displayed size), as `cell.py` reads them; `panel.prints`; `panel.perp_candles` (KXRBOBFUTURE, KXDIESELFUTURE: hourly candles 2026-12-10 16Z to 2026-12-31 22Z, 331 candles = 21.2 days; weekends and holidays shut). Recorded fine frames exist from 2026-12-27 (`cell.py` "Entry time on recorded books", saved in `crack850_cell.out.txt`).
- Clock: slow; one entry 0.5-1.5 h before the close, held to the print.

## What was measured

**1. The far-versus-near split cannot be read (`crack850_perp_distance.py`).**
- Both ladders, newest frame 0.5-1.5 h before the close, with a perp candle 24 h before the quote: **30 events on 16 close days** (13 hourly-candle, 17 recorded). Of them, events with a rung in the cell: **3, on 3 close days** (2026-12-23, 12-29, 2027-01-01, all KXAAAGASD; strikes 3.360 / 3.330 / 3.335; YES mids 14.5 / 10.5 / 15.5c; nets +13.2 / +9.4 / +12.2c; wholesale +1.2 / +1.8 / +3.6 c/gal over 24 h, which at 0.085 cents of retail per c/gal, the midpoint of CRACK-212's 0.06-0.11, is an implied retail shift of +0.10 / +0.16 / +0.31c). None of the 17 history-candle events that fall in the perp window has a rung in the cell; the 64 history cell events are from before 12-10. Three events cannot be split into far and near: I computed no t.
- Recorded fine frames (`cell.py`): the same 3 events, +11.57c a day, 0 losing; at the 60-minute mark 2 days (+16.49c), at 30 minutes 2 days (+12.21c); displayed size at the quote taken median 1,134 contracts, 10th percentile 50. The cell appears on 3 of 13 recorded days (0.23 events per close day) against 64 of 120 history days (0.53).
- **When it becomes measurable.** The cell's day sd is 22.2c (56 days, mean +8.39c). Telling a far-minus-near difference d at the vault's t 3.02 with 80% power needs 2 x (3.86 x 22.2 / d)^2 events: **d = 8.45c (all of the cell in one group, none in the other): 412 close days = 4.9 years at the recorded rate, 2.1 years at the history rate; d = 5c: 14.0 / 6.0 years; d = 3c: 38.8 / 16.8 years.** Not measurable in 2027. Registering it would spend a fund look that cannot pass: nothing is registered.

**2. The premise check (same script, and `crack850_scaling.py`).**
- The perp-implied shift (0.085 x the 24 h wholesale change) has sd 0.50c over the 30 events, as large as the ladder's own implied sd (0.47c), yet the ladder already sits on the print. The last-hour ladder has a bracketing 50% crossing in **0 of these 30 events**, so a centred test has n = 0; the centre-free version (e = mean over the event's two-sided rungs of outcome minus YES mid, in points, on the implied shift in cents): slope +7.7 points per cent, se 8.6, n 30. A print that still had to move 1c would move e by roughly 50 points; the estimate is a seventh of that with a standard error larger than itself. It says the perp adds little the ladder lacks; n 30 cannot exclude a moderate effect. PASSTHROUGH-432/433 and CRACK-212 read the same on other samples.
- **The ladders at 1 h, in sample** (75 events with a 50% crossing C, a (K20-K80)/1.683 implied sd, the print and 10 earlier prints; 38 KXAAAGASD, 37 KXDIESELD, 56 close days, 2 recorded): z = (print - C) / sd has **sd 0.58, mean -0.14, mean z^2 0.352** (1.00 = calibrated); mean implied sd 0.47c, mean |print - C| 0.19c. It agrees with SPREADMR-260's six-series pool (sd z 0.71).
- **Does the compression scale with what is left to move?** Pre-declared primary (one statistic, direction "more retail vol, more compression"): Spearman rho between R (rms of the series' last 10 day-to-day print changes posted before the quote; median 1.41c gas, 1.66c diesel) and |z|, ranks within series, permutation within series-months (20,000 draws, seed 5): **rho +0.096, one-sided p(rho <= obs) 0.73**. The sign is the opposite of the hypothesis: the high-R half is LESS compressed (mean z^2 0.449 against 0.359 for gas, 0.481 against 0.127 for diesel). Secondary: rho(implied sd, |z|) = **+0.007**: the realised miss is a constant 0.58 of the ladder's own width whatever that width is. So the last-hour excess is proportional to the ladder's width and not to any retail-vol or perp measure; the perp adds nothing to it that the ladder's own width does not.
- The cell by R half (30 close days with R, 15 each, each below the 20 the fund wants for a reading): low R +15.02c (0 losing), high R +6.39c (1 losing): again the sign opposite to the hypothesis, too small to mean more.

## Expected edge net of fees and spread, and capacity
Nothing new is proposed, so the arithmetic is the existing cell's. A NO bought at 85c (YES bid 15c) pays the fee `ceil(0.07*100*0.85*0.15)` = $0.90 per 100 lots = 0.9c a contract (`engine.fees.kalshi_fee`; 1.1c at 80c, 0.6c at 90c). The cell's +8.45c (candle quotes) is net of it, with a win of about +15c, a loss of about -85c and a hit rate of about 5% against a 16c mid. A far-minus-near filter could add at most d = 5c on 0.23 events a day: about $1.15 a day on 100 lots. Capacity of the cell is not the issue (median 1,134 displayed); frequency is.

## Kill condition (pre-declared)
Rejected now on two measured counts: (a) unmeasurable (3 events; years to power), (b) no premise (a perp-implied shift adds nothing visible to a ladder 0.19c from the print). **Reopen only if** `python3 -I research/notes/code/crack850_perp_distance.py`, re-run on or after 2027-07-01 (about 2027-06-25 at 0.23 events a day is when 40 cell events with a perp candle exist), shows at least 40 cell events with a perp candle AND the step-3 slope has a lower 95% bound above +15 points per cent (a perp-implied shift carries at least 30% of what a fully outstanding shift would). Not before, and never as a fund look.

## Risks and failure modes
- n is the whole story: 3 cell events; the premise check is 30 events with a wide standard error.
- The centre-free `e` is noisy (a far rung contributes a fixed outcome) and is no substitute for a centred miss, which a last-hour ladder of 2-4 rungs rarely allows.
- The scaling result (n 75) is in sample (Aug-Dec 2026, AAA mostly falling: PASSTHROUGH-420), covers only the 75 of 257 events whose ladder had a usable crossing and width (the wider ones), and shares its sample with SPREADMR-260 and HO-FUND-005's in-sample line: not independent evidence for the cell.
- Lessons it could repeat: a t on 3 events; same-frame perp against a quote (perp-clock note): avoided, every perp number is from a candle that ended at least an hour before the quote.

## What I looked at (count)
- Ideas checked for duplicates: titles and status of 14 CRACK, 34 SPREADMR and 26 PASSTHROUGH files (grep); read in the relevant sections: SPREADMR-260, PASSTHROUGH-420, CRACK-212, the HO-FUND-005 registration, `p4-aaa-shoulder-mechanism-2026-12-26.md` sections 1-3, `bazaar-2027-01-01.md`. I did NOT read bazaar-2026-12-28..12-31 or LESSONS.md in full; greps of all of them and of the idea files for "perp distance", "width premium", "retail vol" found no duplicate of this test.
- Numbers: the perp-distance script (4 steps: 30, 3, 0 and 30 events; one slope; 6 power cells); the scaling script (1 primary statistic, 1 secondary rho, 2 per-series z^2 splits, 2 band-by-R-half cells); `cell.py` once for the two ladders (1 main cell, 4 horizons, the mirror, 8 entry-time marks). About 30 printed figures in all; the only one with a pre-declared direction is the primary rho. Nothing was tuned: beta 0.085 was fixed in advance from CRACK-212.

## Sources (each opened by the author; the reviewer opens them again)
No external web page was opened (AAA, FRED, EIA and Kalshi pages are refused by WebFetch). Repo files and script outputs:
- `research/ideas/SPREADMR-260.md` - last-hour width: six daily ladders, PIT variance 0.0515 against 0.0833 at 1 h, calibrated at 3 h.
- `research/ideas/PASSTHROUGH-420.md` and `research/notes/p4-aaa-shoulder-mechanism-2026-12-26.md` - AAA ladders close 04:59Z, print posted 4-5 h later, ladder error at 1 h 0.16c (gas) / 0.29c (diesel).
- `research/ideas/CRACK-212.md` - the retail ladders re-centre on the product perps by 0.06-0.11c per c/gal.
- `research/holdout/prereg/HO-FUND-005.json` - the fund-wide registration of the cell (KXAAAGASD and KXDIESELD among its eight series).
- Reproduce: `python3 -I research/notes/code/crack850_perp_distance.py`, `python3 -I research/notes/code/crack850_scaling.py`, `python3 scripts/cell.py --series KXAAAGASD,KXDIESELD --band 10-25 --side no --h 0.5-1.5 --tried 1 --no-write` (outputs `crack850_perp_distance.out.txt`, `crack850_scaling.out.txt`, `crack850_cell.out.txt`).

## Review
Unreviewed.
