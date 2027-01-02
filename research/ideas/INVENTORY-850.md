---
id: INVENTORY-850
title: The four weekly release ladders (Hormuz WEEKLY and PEAK, EIA crude, SPR) are not "too wide" in a way a taker can sell - the pooled 24 h shoulder cell (YES 65-85c, NO on YES 15-35c) nets +1.26c, t 0.27 on 22 close days; the WEEKLY/PEAK relation has no lock on 41,000 executable pair-frames; the centre bias is nil; the month-end twins have ONE usable close (Oct 30) - REJECTED, with one outcome-free dated re-test (Jan 29 twin on recorded books)
family: inventory
desk: P7
mandate: P7
author: researcher subagent (Head of Research, inventory arm, 2027-01-01)
status: rejected
claimed_by: null
created: 2027-01-01
---

## Hypothesis
The brief offered three relations that the freshly filed history makes measurable; this file measures all three and adds the one pooled claim that could beat INVENTORY-718's "26 settlements" wall by pooling four weekly release ladders (about two independent close days a week instead of one).
- **(i) WEEKLY/PEAK lock.** A PEAK rung "more than K" must be worth at least the WEEKLY rung "more than 7K" and at most the WEEKLY rung at any j <= K. Any crossed pair after fees is a no-model trade.
- **(ii) Centre bias.** Mean of (ladder-implied median - settlement print) over the weeks, with its t.
- **(iii) Month-end vs weekly/daily of one commodity on the same print** (KXGOLDMON vs KXGOLDD/W, and the same for silver, copper, Brent, natural gas).
- **(iv) NEW, pooled: "the release ladders are too wide".** P7's 12-30 notes found the WEEKLY Hormuz ladder's own sd about twice its realised error (z std 0.48-0.63) and EIA rungs at YES 65-85c winning more often than priced. If true, the rungs just inside the centre are underpriced and the rungs just outside overpriced: buy YES at YES-mid 65-85c, buy NO at YES-mid 15-35c, 24 h before the close, one pooled cell over the four ladders.
**Result: all four are null or unresolvable on what the engine holds.** No seat, no strategy file, no forward registration.

## Mechanism (why the edge would exist, who is on the other side)
For (iv): the counterparty would be a resting seed/maker quoting a distribution as wide as the unconditional weekly dispersion (EIA crude seed sd 3.6-3.8 against a weekly change sd of 5.2-5.4 per INVENTORY-113 is the other direction; Hormuz ladder sd 6-7.5 calls against a realised centre error RMSE 3.4-3.9) because it cannot see the print, and retail that keeps buying the tails. It keeps paying only while the quoted width exceeds the realised one; measured below, it does not do so on the rungs that a taker can reach (the Hormuz weekly shoulders LOSE 11.7c a bet). For (i) and (iii) the mechanism is a stale or slow twin book (CROSSTENOR-629: the month-end book is the slow one); it needs a same-sentence pair with both sides quoted and a gap above two fees, which is what the measurements below count. No mechanism survives a measurement, so none is claimed.

## Markets and data
- Series: KXHORMUZWEEKLY (17 settled weeks on file + 2 recorded = 19 events loaded), KXHORMUZPEAK (18), KXEIACRUDEW (16), KXSPRLVL (19); KXGOLDMON/SILVERMON/COPPERMON/BRENTMON/NATGASMON with KXGOLDD/W etc. Four month-ends in sample: 2026-08-31, 09-30, 10-30, 11-30 (17:00 ET print; Dec 31 is CROSSTENOR-629's recorded twin).
- Data: `engine.panel` defaults only (history_markets, prints, outcomes, history_frames, frames): markets closing on or after 2026-08-22, **no hold-out read**. **History frames are hourly CLOSING best bid/ask (size 0, one quote an hour): every "candle" number is a lead, never a fill.** Recorded 30-minute frames are reported apart.
- Scripts (all `python3 -I`, read-only, deterministic) and outputs, `research/notes/code/`: `inventory850_lib.py` (loader; frame rule of `scripts/cell.py`: newest frame with time to close in [h-0.5, h+0.5]), `inventory850_census.py`, `inventory850_shoulder.py` (+ `.out.txt`), `inventory850_centre.py` (+ `.out.txt`), `inventory850_wpeak.py` (+ `.out.txt`), `inventory850_twin.py` (+ `.out.txt`). Fee: `engine.fees.kalshi_fee(px, 100)/100`, ceil to the cent on a 100-lot.
- Clock: slow; all cells are 24 h before the close (Hormuz weekly closes Tuesday 13:00Z/14:00Z, the PortWatch release; EIA 14:29Z/15:29Z, 1 minute before the print).

## Measurements (n is stated on every line; units are close days unless said)
**(iv) The pooled shoulder cell (pre-declared in the script header before any P&L; 14 cells evaluated in that script, listed below).** Candle pool, h 24, spread <= 10c, one bet = one (series, event) mean over its qualifying rungs, t over UTC close days (W and PEAK of a week share a close day):
| cell | bets | close days | mean net | t | halves | losing days | drop best day |
|---|---|---|---|---|---|---|---|
| **POOL (all four)** | 32 | 22 | **+1.26c** | **0.27** | +3.64 / -1.12 | 10 | +0.10c |
| KXHORMUZWEEKLY | 13 | 13 | -11.67c | -1.09 | -9.70 / -13.36 | 7 | -15.10c |
| KXHORMUZPEAK | 10 | 10 | +1.04c | 0.09 | +9.94 / -7.86 | 3 | -1.69c |
| KXEIACRUDEW | 9 | 9 | +9.97c | 1.75 | +16.31 / +4.90 | 2 | +8.01c |
| KXSPRLVL | 0 | 0 | - | - | - | - | - |
Side A alone (YES 65-85c): -1.27c, t -0.14 (20 days); side B alone (NO on 15-35c): -7.97c, t -0.82 (19 days); the mirror (wrong-way shoulders) -6.18c, t -1.32 (22 days); h 6 +0.22c t 0.03 (25 days), h 48 -3.54c t -0.62, h 72 -5.02c t -0.81; spread <= 5c +2.04c t 0.44, <= 20c +2.83c t 0.66. Recorded frames (30-minute, 5 bets on 3 close days, Hormuz W/PEAK and EIA 12-22..12-30): +19.10c, 0 losing days, n too small to read (the fund's bar is 20 close days). **SPR has 0 bets: its rungs are one-sided (bid only or ask only) at 24 h in every week I looked at (the first six printed in the session), so it has no two-sided mid and nothing to sell or buy.**
Reading: the pooled effect is not there (t 0.27 against the pre-declared 2.0); the three series disagree in sign (Hormuz WEEKLY -11.7c on 13 weeks, EIA +10.0c on 9 weeks), which is what noise looks like and what a width effect would not. The EIA cell alone would need 28.6 weeks at its in-sample mean (+9.97c, week sd 17.1c) for t 3.12, and 114 weeks at half of it: the 718 wall, unchanged; so it is not registered.
**(ii) Centre bias** (implied median from the monotone mid curve, +0.5 for integer counts, rungs with spread <= 25c, >= 4 rungs, weeks with a ledger print inside their own rung bracket, candle frames; 16 cells):
| series | h | n | mean (median - print) | t | RMSE |
|---|---|---|---|---|---|
| WEEKLY | 168 / 72 / 24 / 6 | 14 each | +0.43 / -0.99 / -0.07 / -0.19 calls | +0.30 / -0.80 / -0.07 / -0.19 | 5.10 / 4.56 / 3.88 / 3.58 |
| PEAK | 168 / 72 / 24 / 6 | 10 / 10 / 9 / 10 | +0.04 / -0.46 / -0.63 / -0.32 | +0.08 / -0.97 / -1.22 / -0.63 | 1.60 / 1.50 / 1.58 / 1.55 |
| EIACRUDEW | 72 / 24 / 6 | 8 / 8 / 7 | +0.82 / +0.90 / -0.32 M bbl | +0.53 / +0.60 / -0.20 | 4.18 / 4.06 / 3.81 |
| SPRLVL | all | 0 | one-sided books, no median | | |
No horizon has |t| >= 1.3; the halves change sign (EIA 24 h +3.95 / -2.14). Bias is nil; the ladders are loose week by week (RMSE 3.6-3.9 calls on a weekly mean near 22) but centred. This reproduces P7's 12-30 numbers on a different estimator (their 24 h: +0.44, t 0.48).
**(i) WEEKLY/PEAK executable locks** (L1: buy YES PEAK(K) + NO WEEKLY(j), j >= 7K; L2: buy YES WEEKLY(j) + NO PEAK(K), j <= K; both legs' fees; same week, same timestamp; 4 lines):
| source | lock | rung-pair frames | net > 0 | within 2c of a lock | best net |
|---|---|---|---|---|---|
| candle | L1 | 33,290 | 0 | 326 | -1.21c (week 26NOV29, K 7, j 50) |
| candle | L2 | 10,027 | 0 | 0 | -3.34c |
| recorded | L1 | 8,238 | 0 | 3 | -1.21c (26DEC20) |
| recorded | L2 | 1,869 | 0 | 0 | -13.92c |
The relation is arbitraged to within one fee plus a cent; P7's earlier count (0 violations in 7,583 pairs) agrees. Nothing to trade.
**(iii) Month-end vs same-print twin.** 20 twin events (5 underlyings x 4 month-ends). **Exact shared strikes exist only on 2026-10-30, where the twin is the WEEKLY ladder** (silver 35 shared strikes, Brent 20, natural gas 40; gold and copper 0); on the other three month-ends the daily ladder's strike grid never coincides with the month-end grid (0 shared), so no same-sentence pair exists and no lock can be written. Results agree on 95 of 95 shared rungs (same print). On that one close day, in the last 24 h: 347 rung-frames, median |mid difference| 0.5-1.0c, lock net > 0 on 12 of them (best +5.08c silver); over the whole listed life (up to 167 h) the lock frames are mostly 0.02-1.5c, with silver +6.58c, +6.52c and natgas +4.22c on single hourly closing quotes (the natgas one against a MON spread of 18/38). **The unit is one close day, so n = 1**: this is a count, not a test; these are candle closing quotes (size 0), and CROSSTENOR-629's recorded books for 12-31 found 2 net-positive frames of 951 at +0.1c. Nothing in it is evidence.

## Expected edge net of fees and spread, and capacity
Arithmetic: a 100-lot taker at p = 0.80 pays `ceil(0.07*100*0.8*0.2)/100` = 1.12c, at 0.50 1.75c, and a shoulder rung's spread is 2-10c, so a shoulder trade needs a true edge above about 3-6c before model error. The pooled cell's measured edge is +1.26c (95% interval roughly -8c to +10c on 22 days), i.e. not distinguishable from zero and smaller than its own fee plus half-spread. Capacity nil: recorded displayed sizes on these rungs in the last hours are 0-150 contracts (P7 12-30), the paper engine fills half. Net P&L claimed: none.

## Kill condition (pre-declared)
The idea is rejected now. Its declared kill rule (pooled mean <= 0 or t < 2.0 on the close days, or halves of opposite sign, or best day removed leaves <= 0) fired on two of the four prongs (t 0.27 < 2.0; halves +3.64 / -1.12 of opposite sign); the pooled mean (+1.26c) and the drop-best-day mean (+0.10c) are positive but indistinguishable from zero.
**One dated re-test that needs no outcome and no model:** 2027-01-29 is a Friday and the month-end (KXBRENTMON-27JAN2917, KXGOLDMON-27JAN2917, KXNATGASMON-27JAN2917 are listed today, close 22:00Z); its weekly twins (`KX<U>W-27JAN2917`) should be listed about 01-22. Read the recorded books (`panel.frames`, displayed size) on exact shared strikes: reopen a twin-lock idea only if at least 3 consecutive 30-minute frames show an executable lock (both legs' displayed size >= 10, net after both fees > +0.5c) on one strike; a lock pays whatever the print is, so one close day is enough to see it exists. If none appears on 01-29 and 02-26 (Friday month-end again), close the whole month-end-vs-weekly family for the fund. Reopen the width claim (iv) only when a fifth release ladder with two-sided books and at least 20 weeks of history exists, or the pooled cell reads t >= 2.0 on 20+ close days of RECORDED books (about 2027-03 at two closes a week).

## Risks and failure modes
- Hourly closing quotes (size 0) are not executable prices; every candle number here is an upper bound on what a taker gets, so a positive would have been a lead and the negatives are not weakened by it.
- **Looks counted (the honest tried count):** shoulder script 14 cells (main pool, 4 series, recorded, 2 sides, mirror, 3 horizons, 2 spread bands) plus the bet list; centre script 16 cells (4 series x 4 horizons); W/PEAK 4 lock lines (2 locks x 2 sources); twin 20 events plus the whole-life lock list. About 54 evaluations, none selected after the fact; the shoulder direction was suggested by P7's descriptive tables (EIA 65-85c, Hormuz z std), so it is not a blind cell: that makes the null stronger, not weaker.
- The sample is one regime (Hormuz weekly prints 12-35 since late August), 16-19 weeks per series; the older months (hold-out) do not exist for these series (first events 2026-08-23 to 09-02), so there is no unseen block. Weeks with no ledger print (EIA 4, Hormuz W 3, PEAK 6, SPR 6) are excluded from (ii) and included in (iv) only through their rung results.
- Unverified: the PEAK ladder of week 26SEP27 lists a rung at K = 30 (the L2 line's best pair), which I did not investigate; SPR's one-sided quotes were read on six printed weeks, not all 19.
- Lessons it could repeat: a ladder is one subject (P3-02); nested rungs are one bet; "t 6.56" from zero losing weeks (P7 12-30) is the absence of variance, not a t.

## Sources (each opened by the author; the reviewer opens them again)
No external page was opened or cited. Every number comes from the ledger through `engine.panel` and the repo files named above (`research/notes/p7-hormuz-history-2026-12-30.md`, `research/notes/p7-eia-history-2026-12-30.md`, `research/notes/p7-spr-history-2026-12-30.md`, `research/ideas/INVENTORY-718.md`, `CROSSTENOR-629.md`), each reproduced by the scripts in `research/notes/code/inventory850_*.py`.
