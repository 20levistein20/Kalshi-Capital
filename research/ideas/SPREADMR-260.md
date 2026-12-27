---
id: SPREADMR-260
title: The last-hour shoulder is a WIDTH error of the whole daily ladder, not a natgas centre bias and not visible as a ladder-vs-perp centre gap - at the last hourly quote the print lands nearer the ladder's middle than quoted on all six daily series (sd z 0.71, PIT variance 0.0515 against 0.0833, 95% [0.044, 0.059], 229 events / 75 close days; calibrated at 3 h), and selling BOTH wings pays +6.32c net over 66 close days (t 3.51, 16 losing days; +5.19c, t 2.02 without natgas); a history-candle LEAD with a pre-registered forward kill dated 2027-02-26, NOT a seat
family: spreadmr
desk: P8, P3, P6, P7
mandate: P8
author: "Researcher (spreadmr)"
status: open
claimed_by: null
created: 2026-12-27
---

**Status note.** Every number below comes from scripts I ran on 2026-12-27 (`research/notes/spreadmr-r-20261227-*`). All of it is Kalshi's hourly CANDLE history (2026-08-22 to 2026-12-19: one CLOSING bid and ask per hour, only hours in which the rung traded, SIZE UNKNOWN) scored against the settlement prints. It is a lead to confirm on recorded frames, not a seat. The recorded books (four close days, 12-21 to 12-24) say only that the upper-wing quote exists in size (500 contracts displayed); they cannot say whether it pays.

## Hypothesis
The brief's candidate explanation of the last-hour shoulder (LADDERFAIR-321, `last-hour-shoulder-2026-12-26.md`: buy NO on the 10-25c rungs one hour before the 5 PM ET close) was a ladder-CENTRE bias, visible as a gap between the ladder-implied centre and the perp's. I measured that and it is not what the data show. Claim, in three parts, each of which can fail:

1. **Width, not centre.** At the last hourly quote (0.5-1.5 h before the close) the print falls nearer the middle of the ladder's own implied distribution than the ladder says, on every daily ladder (natgas, Brent, gold, silver, copper, and WTI mildly). One hour earlier the compression is half as large; at 3 h the ladders are calibrated. Centre is unbiased (pooled mean PIT u 0.493; natgas mean z +0.02).
2. **So both wings are overpriced, not one.** Selling the upper wing (NO on rungs with YES mid 10-25c) and the lower wing (YES on 75-90c) at that quote pays on both sides, the upper more than the lower, net of the taker fee.
3. **A quiet last hour on the perps' own candles is part of the cause** (last-hour variance 0.58 of a typical earlier hour, 95% [0.32, 0.90], 176 close events), not all of it.

## Mechanism (why the edge exists and who is on the other side)
The ladders step their width down with the square root of the time left (matched events, six daily series: implied sigma at 1 h is 0.70 of the 2 h value, sqrt(1/2) = 0.71). The print then moves less than that in the final hour: realised z has sd 0.91 at 2 h and 0.70 at 1 h on the SAME 226 events. The perp candles, which have nothing to do with any ladder, show the last hour carrying 0.36 of the last two hours' variance where a square-root clock gives 0.50 (pooled, winsorised; natgas 0.28, gold 0.52, copper 0.58, silver 0.64, Brent 0.81 as k=1 / mean(k=2..6)). That accounts for realised-over-quoted variance of about 0.72 against the 0.50 measured on the ladders, so it is about half of the effect, and I do not have the rest.

The payer, as far as I can name one: whoever holds the other side of a wing quote in the last hour, that is a resting YES bid at 10-25c on a rung 1-1.5 sd above the centre (we buy NO against it) and a resting YES offer at 75-90c on the lower side (we buy YES against it): buyers of lottery-priced tails who pay a full-hour variance for an hour that is quiet. The ledger holds no maker or taker identities, so this is a stated reason and not an observation. Why it persists: the wing premium is 2-3c on a 15c quote, below what a market maker earns by narrowing the ladder in the last hour against the risk of one macro print; and the cell is a short-tail book (one wing loss costs 85-90c), so it is under-sold until it has lost.

## Markets and data
- Series: daily KXNATGASD, KXBRENTD, KXGOLDD, KXSILVERD, KXCOPPERD (pool), KXWTI (placebo, a different settlement clock, never pooled); weekly KXNATGASW, KXBRENTW, KXGOLDW, KXSILVERW, KXCOPPERW (coverage test). Rungs: `greater` type, two-sided, spread <= 5c for the cells, <= 10c for the PIT fit.
- Data: `panel.history_frames` (hourly closing quotes, sizes 0, perps absent), `panel.outcomes`, `panel.prints`, `panel.perp_candles` (clock check), `panel.frames(fine=True)` (forward scorer). Clock: slow; the quote is the 1 h-before-close frame, the trade is held to settlement.
- Scripts and outputs (all in `research/notes/`, deterministic: re-run md5 identical): `spreadmr-r-20261227-lib.py` (fit, capture), `-width.py` / `-width.out.txt` (PIT, matched events, grid check, wings vs calibrated null, perp centre, weekly coverage, recorded books), `-clock.py` / `-clock.out.txt` (perp hourly variance by hour before the close), `-forward.py` / `-forward.out.txt` (the pre-registered scorer, prints NOT YET today), and five `scripts/cell.py` runs `-cell-{daily-upper,daily-lower,weekly-upper,weekly-lower,natgas-upper}.{md,out.txt}`.

## What was measured

**1. The ladder as a whole at 1 h (PAVA fit of P(print > K) on the rung mids, >= 5 two-sided rungs; u = F(print); calibrated means v = mean((u-0.5)^2) = 0.0833, so v below that = ladder too wide; `-width.out.txt` section 1).**

| series, 1 h | events | mean z | sd z | mean u | v | p(v <= obs), exact null |
|---|---|---|---|---|---|---|
| KXNATGASD | 52 | +0.02 | 0.73 | 0.507 | 0.0534 | 0.0013 |
| KXBRENTD | 43 | -0.03 | 0.55 | 0.490 | 0.0356 | < 0.0001 |
| KXGOLDD | 26 | -0.30 | 0.64 | 0.400 | 0.0540 | 0.019 |
| KXSILVERD | 21 | -0.21 | 0.65 | 0.433 | 0.0468 | 0.0088 |
| KXCOPPERD | 26 | +0.21 | 0.60 | 0.561 | 0.0385 | 0.0006 |
| KXWTI (placebo) | 61 | +0.03 | 0.81 | 0.514 | 0.0670 | 0.041 |

Pooled by close day (day-block bootstrap, 4,000 draws): six daily series 229 events / 75 days, sd z 0.71, mean u 0.493, **v 0.0515 [0.0439, 0.0590]**; without natgas 177 events / 71 days, sd z 0.70, v 0.0509 [0.0415, 0.0601]. Same pool at 2 h: v 0.0697 [0.0618, 0.0780]; at 3 h v 0.0787 [0.0696, 0.0878] (p 0.11, calibrated); at 6 h v 0.0746 [0.0669, 0.0827] (p 0.010, mildly compressed). The centre of the pool is not biased (mean u 0.493 at 1 h). Gold and silver at 1 h have mean z -0.30 and -0.21 and copper +0.21, opposite signs on 21-26 events, so I read no centre effect. Not an interpolation artefact: events whose implied sigma is at least one strike gap give v 0.0554 (91 events, p 0.0001) and those below one gap 0.0489 (138 events). Of the 24 daily series-horizon cells 10 are under p 0.05 (all six at 1 h, plus Brent at 2 and 3 h, gold and silver at 6 h), and I looked at 44 series-horizon cells in all (the weekly ones mostly have under 4 usable events); the pooled 1 h row is the claim and was chosen after I had seen the per-series sds, so it is not a clean pre-registered test.

**2. Is it the same shoulder? The wings against the calibrated null "the quote is right" (one uniform draw per event decides every rung, 20,000 draws, seed 7; `-width.out.txt` section 4; the pool is natgas, Brent, gold, silver, copper by close day).**

| cell at 0.5-1.5 h | close days | events | net / day | t | losing days | worst day | halves | null mean | p(mean >= obs) |
|---|---|---|---|---|---|---|---|---|---|
| upper wing A, NO on YES mid 10-25c | 64 | 163 | +7.40c | 3.25 | 8 | -78.2c | +6.51 / +8.28 | -2.11c | 0.0003 |
| lower wing B, YES on YES mid 75-90c | 64 | 143 | +4.01c | 1.29 | 13 | -84.5c | +0.02 / +7.99 | -2.13c | 0.029 |
| **A + B, both wings** | **66** | **197** | **+6.32c** | **3.51** | **16** | **-50.1c** | **+6.22 / +6.41** | -2.06c | < 0.00005 |
| A + B without natgas | 66 | 147 | +5.19c | 2.02 | 15 | -89.7c | +6.08 / +4.29 | -1.98c | 0.0037 |
| placebo KXWTI A + B | 54 | 54 | +1.02c | 0.24 | 9 | -84.0c | +6.65 / -4.62 | -1.77c | 0.32 |
| same pool A + B at 2 h | 67 | 291 | +0.70c | 0.33 | 26 | | | | 0.062 |
| at 3 h | 67 | 302 | -0.55c | -0.29 | 27 | | | | 0.18 |
| at 6 h | 67 | 318 | +1.12c | 0.71 | 26 | | | | 0.0076 |

`cell.py` verdict lines, quoted whole (`--tried 112`: the 12 variants of `last-hour-shoulder-2026-12-26.md` plus about 100 numbers I looked at in this study; the natgas shoulder alone has about 158 earlier looks per `pods/P3/NOTES.md`):
- upper wing, five daily series: "holds on candle quotes: +7.40c a contract, t 3.25, 8 losing of 64 close days, worst -78.2c, halves +6.51c / +8.28c. A lead to confirm on recorded books, not a seat on its own."
- lower wing, five daily series: "positive but not told apart from luck: +4.01c over 64 close days, t 1.29 (bar 2.0)."
- natgas alone, upper wing: "holds on candle quotes: +10.85c a contract, t 4.98, 2 losing of 49 close days, worst -86.8c, halves +9.42c / +12.21c. A lead to confirm on recorded books, not a seat on its own." (49 days today, the 35 of the earlier note have grown with the backfill.)

Reading: both wings are positive, the upper one carries it (natgas upper +10.85c, lower +3.86c), and the placebo and the 2 h and 3 h pools are flat, so the effect sits in the last hourly quote, as the earlier note found for natgas. The multiplicity is the soft spot: with 112 looks the pooled both-wings p (< 0.00005) clears (< 0.006); natgas both wings (0.0004 x 112 = 0.045) just clears; **without natgas the both-wings p 0.0037 x 112 = 0.41 does not**, and t 2.02 is the lowest bar that note set. So the fund-wide claim rests on natgas plus four series that each lean the same way and are individually not told apart from luck (cell A: Brent +7.98c t 2.01, silver +7.34c t 1.48, copper +4.59c t 0.74, gold +4.26c t 0.76; cell B: silver -5.57c).

**3. The ladder-vs-perp centre gap (the brief's relative-value test, `-width.out.txt` section 5).** Centre c_P = trailing median of print/perp times the perp's close of the same hour, g = (ladder centre - c_P) / sigma, regressed against z = (print - ladder centre) / sigma. If the perp knew the print better, the slope is -1. Slope +0.03 (WTI, 25 events), +0.48 (gold, 16), +0.40 (silver, 11): the wrong sign for the perp, and RMSE in sigma units is 0.72 / 0.75 / 0.75 for the ladder against 1.07 / 0.88 / 0.93 for the perp centre. Natgas is unusable (the perp is a different contract month: sd of g 8.99 sigma). Brent and copper have 1 usable event each. A perp candle at the frame's timestamp exists for only 4-28 events per series because the history frame exists only in hours the rung traded. So: no gap signal, the ladder is the better centre at the last quote, and the shoulder is not visible as a centre gap. This is a measured null on 8-25 events a series; it cannot rule out a small effect.

**4. Weekly ladders at their last hour (`-width.out.txt` section 6, `cell.py` weekly runs).** The weekly IS the Friday close: in the history none of the five daily series has a Friday close or shares a close time with its weekly (`-width.out.txt` section 6), so there is no same-print twin to difference (the one twin, the Dec-24 holiday week, is CROSSTENOR-613's). The weeklies are almost never quoted two-sided in the last hours: usable PIT fits at 1 h on 0, 0, 1, 0, 1 of 17 Fridays (natgas, Brent, gold, silver, copper), at 3 h 0, 0, 9, 2, 13. Wing cells exist on 9-16 days. `cell.py`: upper wing "not evidence yet: 10 close days, 20 needed" (+3.25c, t 0.33, 5 events copper -7.41c with one -84.9c loss; natgas, Brent, silver +14.1 to +17.0c); lower wing "not evidence yet: 9 close days, 20 needed" (+14.91c, 0 losing days, every rung hit YES: unproven). Both wings together on the five weeklies: 16 days, 22 events, +10.71c, t 3.34, one losing day. Direction matches the dailies, evidence does not exist yet, and 17 Fridays are all there are before May 2027.

**5. Recorded books (12-21 to 12-24, `-width.out.txt` section 7; four close days).** Upper wing: 4 events on 2 days, all won, mean +14.71c, 500 contracts shown on the YES bid at each. Lower wing: 6 events on 4 days, mean -17.15c, two natgas losses (-84.92c on 12-22 over 2 rungs, -82.08c on 12-23). This is the first adverse draw for the lower wing and the sample is four days.

## Expected edge net of fees and spread, and capacity
Fee: taker `ceil(0.07*C*P*(1-P))` per 100 lots, `engine.fees.kalshi_fee`; a NO bought at 86c (YES bid 14c) costs 0.85c a contract, at 84c 0.95c, at 82c 1.04c. Every net above is payout minus the ask side of the quote (NO at 1 - YES bid, YES at the YES ask) minus that fee, spread at most 5c. Pooled both wings +6.32c a contract-day on history candles; the null mean for a correct quote is -2.06c, so the effect against a calibrated ladder is about 8.4c.

Capacity: unknown from history (size 0). Recorded displays 500 at four upper-wing quotes. At the 0.5% pod loss cap a rung is about $500 worst case = about 590 contracts at 85c; at 300 contracts a day and +6c that is about $18 a day for one pool day, and the tail is -85c a contract on a lost event (-$255 at 300 lots). That is dust against a $100k pod unless it repeats across five series daily; it is a calibration finding first and a trade second.

Power: the day-level sd of the pooled both-wings book is 14.6c (6.32 / 3.51 x sqrt(66)); 30 forward days give a standard error of 2.67c. If the true edge is +6.3c, P(mean < +2.0c at 30 days) = 5%; P(mean >= +4.0c) = 81%. If it is really +3c, P(mean >= +4.0c) = 35%.

## Kill condition (pre-declared)
Scorer: `python3 -I research/notes/spreadmr-r-20261227-forward.py` (recorded frames only, newest frame 55-65 minutes before each of the five daily closes, near-close frames from 12-26 give the exact minute; both wings, spread <= 5c, >= 20 contracts displayed at the quote taken, one wing-rung set per event, net of fee, close days from 2026-12-27; today it prints "NOT YET: 0 of 30 close days"). Evaluate when the pool reaches **30 close days (about 2027-02-16 counting Monday to Thursday closes from 12-28 and skipping holidays) and no later than 2027-02-26**.
- **K1 (edge):** kill if the pooled both-wings mean is <= +2.0c a contract-day or t < 1.5 at 30 close days.
- **K2 (width):** kill the width claim if, on recorded frames, v = mean((u-0.5)^2) of the pooled daily ladders is >= 0.070 over at least 60 events (history 0.0515; the 3 h value 0.0787 is the calibrated reference).
- **K3 (natgas leg):** unchanged from P3's own rule (3 of 10 consecutive natgas events lose); this idea adds nothing to that clock and must not be read as a second seat on the same trade.
- **Confirm** only if K1 and K2 are not fired AND mean >= +4.0c AND t >= 2.0: then ask for a bot (one both-wings rung set per event, 0.5-1.5 h, five series), not before. If the pool without natgas is below +2.0c at 30 days, say so: the fund-wide claim then reduces to the natgas lead that P3-03 already owns.

## Risks and failure modes
- Selection by trade: a history frame exists only in an hour in which the rung traded, so every event here is one with last-hour activity (only 26 of 67 gold events and 21 of 67 silver events have a usable 1 h ladder). The recorded-frame forward test removes this.
- Short-tail book (LESSONS: a cell is unproven until it has lost; `calibrated-null-last-hour-2026-12-26.md`: a t is no p-value on this payoff). Single wing losses are -85 to -90c; I therefore quote the exact calibrated-null p next to every t, and the pooled both-wings is the only row whose 112-fold-corrected p still clears.
- The upper wing is the P3-03 trade for natgas (LADDERFAIR-321 m1); the natgas share of the pooled number is large (50 of 66 days) and 2 of the first 6 recorded lower-wing events (both natgas) lost 82-85c each. Do not seat a variant of it.
- WTI, the placebo, is also compressed (v 0.0670, p 0.041) yet its wings earn +1.02c (t 0.24): the width finding alone does not guarantee a wing profit, which is why K1 is a P&L test and not only K2.
- The compression may be partly a quote-staleness effect of the candle (24.6% of two-sided candle records repeat the prior hour per `p6-hist-pit-extended-2026-12-26.md`): a stale wide quote looks too wide against a print the market has already moved to. Recorded frames at two-minute resolution are the check.
- The perp clock check is thin (176 events pooled, Brent has one 1,080 bp hour that dominates the raw mean, so I winsorised at the 99th percentile per series and also report medians) and the perp may be closed or on a 22:00Z break in the last hour.
- Earlier PITs found the width calibrated at 2-8 h (`p1-pit-2026-12-26.md`, `p6-hist-pit-extended-2026-12-26.md`: gold std z 1.16 at 2 h); this study agrees at 2 h and 3 h (sd z 0.97, 1.11) and differs only in looking at the 1 h frame. P3's quant had the natgas 1 h width (rms z 0.64) in `pods/P3/NOTES.md`; the new facts are that it is fund-wide, centre-free, and that the pooled wings clear a calibrated null.

## Sources (each opened by the author; the reviewer opens them again)
No web page was opened; every source is a repo file I read in full or in the sections cited.
- `FUND.md` section 1 and `roles/_COMMON.md` - paper only, ledger is truth, what history candles can and cannot show (hourly closing quotes, size 0, "a lead to confirm on recorded frames, not a seat"), how `cell.py` scores a cell.
- `research/notes/last-hour-shoulder-2026-12-26.md` - the shoulder cell (natgas +12.39c, t 12.2 on 35 events; Brent +9.96c; gold, silver, copper not told apart; WTI null) and its 12 variants.
- `research/notes/calibrated-null-last-hour-2026-12-26.md` - the comonotone calibrated null (null mean about -2c; natgas p 0.0019, Brent 0.081) that section 2 reuses.
- `research/notes/p1-pit-2026-12-26.md` and `research/notes/p6-hist-pit-extended-2026-12-26.md` - PIT method and calibrated width at 2-24 h for crude and metals; 24.6% repeated-hour quotes.
- `research/calibration/history.md` - weekly cells at 0-2 h with 3-5 events and the scan's multiplicity bar.
- `pods/P3/NOTES.md` (lines 73-111) - natgas 1 h rms z 0.64, the 158 looks, P3-03 seated 12-26 with its 3-of-10 rule.
- `research/ideas/SPREADMR-213.md`, `-221.md`, `-222.md`, `-250.md`, `CROSSTENOR-613/614/625` titles and results - the measured nulls this does not repeat (perp-vs-ladder settlement basis, Brent/WTI lead-lag, twin-close ladders on the Dec-24 holiday week).

## Review
Unreviewed. Reproduce: from the repo root run `python3 -I research/notes/spreadmr-r-20261227-width.py > /tmp/w.txt && diff /tmp/w.txt research/notes/spreadmr-r-20261227-width.out.txt`; same for `-clock.py`; and the five `scripts/cell.py` commands in the cell output headers (`--tried 112`).

## Review (source check, 2026-12-27, Head of Research)
VERIFIED WITH CORRECTIONS. No web source was cited; every source is a repo file I have in the tree. I re-ran `spreadmr-r-20261227-width.py` and its output is byte-identical (md5 1c84d1ba...). I read both `cell.py` verdict lines in the outputs: upper wing "holds on candle quotes: +7.40c, t 3.25, 8 losing of 64 close days, worst -78.2c, halves +6.51c / +8.28c"; lower wing "positive but not told apart from luck: +4.01c, t 1.29". Corrections: (1) the both-wings +6.32c and the "width" reading come from a pooled row picked after seeing the per-series sds, and the author's `--tried 112` puts the no-natgas claim near p 0.41, so this is a width LEAD on natgas and Brent, not a fund-wide edge. (2) The lower wing lost 2 natgas events at -84.9c and -82.1c on recorded books; do not size it as if symmetric. (3) 24.6% of two-sided candle quotes repeat the prior hour, so a stale-quote artefact is not ruled out. It stays `open` only because it carries a pre-registered recorded-frame test (K1/K2 at 30 close days, about 2027-02-16; scorer `research/notes/spreadmr-r-20261227-forward.py`). It overlaps LADDERFAIR-321 and P3-03 on natgas and is no new seat request.
