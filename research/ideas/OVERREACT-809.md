---
id: OVERREACT-809
title: Cross-metal lead-lag (gold to silver, platinum, palladium, copper, aluminium) — null at 2 min, 30 min and 1 h and too small to pay a fee; a 12-day probe of the one residual signal on the silver and copper daily ladders, claims no edge
family: overreact
desk: P8, P6
mandate: P8, P6
author: "researcher subagent for the Head of Research (overreact direction, P8 with P6 secondary), 2026-12-22"
status: open
claimed_by: null
created: 2026-12-22
---

## Hypothesis
Gold, silver, platinum, palladium, copper and aluminium perps share macro drivers. Two stale-reference stories were tested:
1. **Perp lag.** After a large gold move the other metal perps catch up one bar later (the gold perp leads).
2. **Ladder lag.** After a large gold move the silver (or copper) daily ladder's fitted centre lags the silver (copper) perp for a frame or more, because makers key off a lagging reference. A taker would buy the catch-up side of the nearest-50c rung.

**Verdict: both are null in the data, and a lead big enough to pay the fee is excluded at the one-hour scale.** Nothing here claims an edge. The file is (a) the arithmetic that closes the perp version, and (b) a pre-registered 12-day probe of the one place the point estimates are not zero (a contemporaneous gold term in the silver ladder centre), with a kill condition that can be reached before 2026-12-31. It also recommends that the bandit stop paying this direction unless the probe's first 12 entries surprise.

## Mechanism (why the edge would exist and who is on the other side)
Candidate, not demonstrated: the daily ladders are quoted by a few automated makers. If one of them keys its silver or copper centre off a blend that includes gold, or off a slow price, then in the frame after a gold jump the silver ladder carries a centre error of (own-perp move the maker has not yet absorbed). The party paying would be that maker, lifted on the side that moves toward the silver (copper) perp. They would "keep paying" only if the lag were structural (a polling interval, a 30-minute re-centre schedule) rather than a one-off.

What the data say about that candidate: the silver ladder centre moves 1:1 with its own perp inside the same 30-minute frame (slope +1.026 to +1.065 with 90% interval upper end 1.162, n 40 to 46, section C1), and its one-frame lag on that perp is negative or zero (−0.023 to −0.060). The copper ladder centre does lag its own perp by +0.072 to +0.095 of the previous frame's move (the only series whose 90% interval excludes zero, in all three overlapping samples), worth about 0.6c at a 1-sd copper frame, a tenth of the fee wall. No counterparty is identified from fills: `data/` has no ladder trade tape, so a reaction time cannot be measured. The same-metal part of this question (perp leads ladder) is already answered in `research/notes/p8-leadlag-2026-12-22.md` (slope +0.115, SE 0.094) and is not repeated here.

## Markets and data
- Perps (hourly candles, 30 days): `KXGOLDPERP`, `KXSILVERPERP`, `KXPLATINUMPERP`, `KXPALLADIUMPERP`, `KXCOPPERPERP`, `KXALUMINUMPERP`. **Only gold, silver and copper have daily ladders** (`KXGOLDD`, `KXSILVERD`, `KXCOPPERD`; the script prints that no PLAT/PALL/ALUM series exists in `data/snaps`). So platinum, palladium and aluminium can be tested only as perp trades, where the paper broker charges 12 bps per fill.
- Data: `data/cache/perp_candles.json` (hourly, 488 hours common to all six metals, 468 consecutive-hour pairs over 21 UTC days), `data/meta/perp_tape.json` (747 two-minute rows, 12-21 04:22Z to 12-22 04:20Z, same index rows for all six metals), `data/snaps` (103 frames 12-19 23:36Z to 12-22 03:56Z; silver 80 and 12 fitted frames on its two events, copper 38 and 9, gold 86 and 12).
- Clock: slow (30 min). The ladder is only recorded every 30 minutes and one slow tick runs about 96 s (LESSONS "Fills are stamped at tick start"). A faster clock could not see the ladder.
- Script and output (read-only on `data/`, deterministic, about 25 s): `research/notes/overreact-metal-leadlag-2026-12-22.py` and `.out.txt`. Every number below is printed there; section letters refer to it.

## Results (what I ran; all variants are in the .out.txt)

**A. Hourly candles, gold leads the other five metals? NO.** Gold hour-t return on follower hour-(t+1) return, bps per bps, 90% interval from a bootstrap that resamples whole UTC days (21 days):

| follower | contemporaneous beta | corr(gold t, F t+1) | lead slope b1 | b1 controlling F t | follower t leads gold t+1 |
|---|---|---|---|---|---|
| silver | +1.685 [1.585, 1.782] | +0.005 | **+0.010 [−0.103, +0.107]** | +0.031 [−0.273, +0.341] | +0.015 [−0.064, +0.100] |
| platinum | +1.087 | +0.013 | +0.019 [−0.093, +0.115] | +0.002 | +0.137 [+0.053, +0.222] |
| palladium | +1.202 | −0.016 | −0.028 [−0.153, +0.097] | −0.002 | −0.004 |
| copper | +0.744 | +0.021 | +0.025 [−0.075, +0.110] | +0.109 [+0.019, +0.197] | +0.019 |
| aluminium | +0.386 | −0.034 | −0.034 [−0.132, +0.048] | −0.015 | +0.073 [−0.015, +0.156] |

Of 30 lead cells (the table above plus silver as leader, section A3) 4 have a 90% interval that excludes zero (gold: platinum-leads-gold +0.137, copper-with-control +0.109; silver: platinum-leads-silver +0.327, copper-with-control +0.091); at 90% about 3 are expected by chance. The two "platinum leads" cells are the same illiquid-last-print pattern; none is a gold-leads cell.

**A2. Event study (the trade a bot would make).** Gold hour return ≥ k × expanding sd of earlier gold hours (≥ 48), follower return in the next hour signed by the gold direction:

| k | n (days) | silver | platinum | palladium | copper | aluminium |
|---|---|---|---|---|---|---|
| 1.0 | 81 (19) | +2.37 [−4.76, +9.23] | +4.03 [−2.83, +10.48] | −0.96 | −0.05 | +3.40 |
| 1.5 | 37 (15) | −6.26 [−25.43, +14.52] | −5.91 | −16.59 [−32.74, −0.07] | +2.10 | +0.85 |
| 2.0 | 17 (11) | −17.87 [−44.91, +12.86] | −8.57 | −27.30 [−62.54, +8.61] | −7.42 | −6.16 |

(bps; the same-hour follower move at k = 2.0 is +191 bps for silver, so the catch-up measured is 0 to −9% of a move already made.) The perp round trip is 24 bps of fees plus the tape spread (silver 7 bps, platinum 3, copper 7, aluminium 22): 31 / 27 / 31 / 46 bps. Best cell +4.03 bps gross against 27 bps: net about −23 bps. These are three thresholds I looked at; none is positive net.

**B. 2-minute tape (24 hours, one trading day), corr(gold t, follower t+lag), non-overlapping windows, 90% 2-hour-block interval.** Silver on the index: lag +1 at 2 min −0.040 [−0.095, +0.040] (n 712); at 10 min +0.114 [−0.046, +0.242] (n 140); at 30 min −0.231 [−0.595, +0.093] (n 44), with the contemporaneous correlation +0.834 / +0.791 / +0.826. The sign changes with the window and every silver interval contains zero. Counting the index version, 6 of 45 cells (5 followers × 3 windows × 3 lags) have an interval that excludes zero, against about 4.5 expected at 90%: palladium at 10 min +0.141 [+0.001, +0.270] (the only gold-leads-follower cell, and its mid version is [−0.028, +0.295]), platinum at 2 min −0.082, aluminium at 10 min lag −1 −0.191, and three at 30 minutes that are all negative (silver lag −1 −0.283, copper lag −1 −0.216, palladium lag +1 −0.366; n = 44 windows from one day). The 30-minute pattern is a bounce (negative cross-autocorrelation), not a lead, and the palladium cell is the one place the outside paper (below) also finds a gold-to-palladium lead. Gold-silver transmission, if any, is inside 2 minutes and untradable on a 30-minute clock.

**C. Ladder frames, silver and copper centre vs own perp after a gold move.** `c` = free-centre normal digital fitted to the two-sided "greater" rungs (mid 3 to 97c, spread ≤ 5c, ≥ 5 anchors, fit rms median 1.32c silver, 1.30c copper). 90% intervals by 4-hour block. LIVE = venue live at both frames; CLEAN = LIVE minus ±90 min of an energy perp flip and < 2 h to close.

| regression (log changes in bps) | silver LIVE (n 46) | silver CLEAN (n 40) | copper LIVE (n 44) | copper CLEAN (n 40) |
|---|---|---|---|---|
| ladder centre on own perp, same frame | +1.065 [0.984, 1.162] | +1.026 [0.949, 1.072] | +0.872 | +0.879 |
| coefficient on **gold** beyond own perp, same frame | +0.255 [−0.088, +0.472] | +0.347 [−0.030, +0.660] | +0.014 | +0.029 |
| **centre t+1 on dS t** (own-perp lag) | −0.060 [−0.118, +0.039] | −0.023 [−0.089, +0.086] | +0.095 [+0.035, +0.175] | +0.072 [+0.025, +0.135] |
| **centre t+1 on gold t**, beyond own perps (the stale-maker test) | −0.101 [−0.389, +0.176] | +0.035 [−0.269, +0.275] | −0.008 | −0.016 |
| own perp t+1 on gold t (perp lag) | +0.590 [−0.704, +1.759] | −0.010 [−1.002, +1.219] | +0.058 | −0.154 |

The same-frame gold term in silver (+0.25 to +0.35) is the only non-zero point estimate, and it is contemporaneous, so it is not a lag a taker can use. In BASE (includes weekend and frozen frames) its interval excludes zero (+0.301 [0.015, 0.550], n 88): BASE includes weekend frames in which the silver ref is frozen for up to 45 frames (not shown to be the cause). It shrinks when the frames are restricted to the 24 hours the tape covers (+0.127 [−0.182, +0.430], n 38) and when the silver and gold indices are re-read from the tape at tick start + 48 s (+0.109 [−0.216, +0.435], n 37). The reverse test (gold ladder centre on the silver perp) is −0.007 [−0.043, +0.082] (n 44). The big-move cuts have n = 10 or 11 at 1 sd and n = 1 at 2 sd: next frame, signed by the gold direction, silver centre −7.4 [−28.2, +10.0] bps, its own perp −4.9, copper centre −4.7 [−13.6, +2.8]. That is a one-sided hint of **reversal**, not catch-up, from 11 frames on one day.

**D. Rung-level taker test (selected-cell warning: n = 5 trades, 3 ladder-events).** Trigger: gold 30-min move ≥ 1.0 × expanding sd (earlier venue-live pairs, ≥ 12) and the follower perp moved less than half of beta × |gold move| in the gold direction (beta from hourly candles ending before the first frame: silver 1.687, copper 0.756). Buy the nearest-50c rung (mid 0.3 to 0.7, spread ≤ 3c, ≥ 2 h to close, CLEAN) on the catch-up side at the frame-t ask, sell at the frame-(t+1) bid, fee 0.07 p(1−p) each way, one position per ladder:

| series | n trades (events) | mid-to-mid | net after spread + 2 fees | independent value at t+1 less entry and fee: candle vol \| ladder width \| width + basis-corrected centre |
|---|---|---|---|---|
| silver, k = 1.0 | 2 (1) | −7.75c | −12.90c, interval degenerate (one cluster) | −12.47c \| −13.69c \| −13.09c |
| copper, k = 1.0 | 3 (2) | +2.83c | −2.96c [−16.19, +3.65] | −0.19c \| +2.56c \| +0.49c |
| copper, k = 1.5 | 2 (2) | −2.00c | −7.81c [−16.19, +0.56] | −4.27c \| −3.81c \| −0.48c |
| silver k = 1.5 and 2.0 | 0 | | | |

The value columns follow LESSONS Batch 1 rule 1: the perp-implied digital at two independent vols (the trailing 7-day hourly-candle vol times the square root of hours to close, and the earlier-frame ladder width scaled by the square root of the time ratio), plus the width version re-centred with the earlier basis. Five trades is nothing; the table exists so the reviewer can see that the sign is not favourable, not as inference.

**E. Break-even (why even the upper bound cannot pay).**
- Perps, hourly: the 95% one-sided upper bound of the unconditional lead slope is silver +0.107, platinum +0.115, palladium +0.097, copper +0.110, aluminium +0.048. At the mean gold hour among k ≥ 1.5 events (87.7 bps) that is a catch-up of at most 9.3, 10.1, 8.5, 9.7 and 4.2 bps against 31 / 27 / 27 / 31 / 46 bps of fees plus spread. The break-even slopes are 0.354 / 0.308 / 0.308 / 0.354 / 0.525: three to eleven times the upper bound. The perp version is closed.
- Ladders: the median fitted width is 2.14% of price for silver and 1.04% for copper, so a 1 bp move in the underlying moves the nearest-50c rung 0.187c (silver) and 0.385c (copper). All-in cost = two fees at 50c (2 × 1.75c) plus the measured mean spread of the nearest-50c rung in CLEAN frames (silver 1.71c, n 42; copper 2.46c, n 35) = 5.21c and 5.96c. Break-even catch-up of the underlying: 5.21 / 0.187 = **28.0 bps** (silver), 5.96 / 0.385 = **15.5 bps** (copper). The gold 30-minute sd on venue-live frames is 17.8 bps, so a 2-sd frame is 35.6 bps and the required lead slope is **0.79** (silver) and **0.43** (copper) against an hourly upper bound of 0.107 and 0.110. Copper's own-perp lag, +0.095, would pay 0.095 × (one copper sd frame, about 16 bps) × 0.385 = 0.6c per entry.

## Expected edge net of fees and spread, and capacity
**Claimed edge: zero.** Best-case arithmetic (the upper end of every interval, silver ladder, 2-sd gold frame): catch-up 0.107 × 35.6 bps = 3.8 bps × 0.187c per bp = 0.71c, minus 5.21c all-in cost = **−4.5c per contract**. Copper: 0.110 × 35.6 × 0.385 = 1.5c minus 5.96c = **−4.5c**. Taker fee at 50c: ceil(0.07 × 100 × 0.25) = 1.75c per contract each way (fee schedule: round up(M × 0.07 × C × P × (1−P)), M default 1). Perps: 12 bps per fill at tier 0 (24 bps round trip). A perp variant has no break-even slope below 0.25 on any metal, so it is not built.

Probe size and cost: 25 lots (about $12 at risk, versus P8-03's 1,071 lots / $275). If the true edge is zero the probe loses the all-in cost, about 5.2c × 25 = **$1.30 per entry**, about $30 over 22 entries. Capacity is irrelevant at that size; displayed lots at the nearest-50c rung were not measured separately here (OVERREACT-806 reports median ask size 40).

## Kill condition (pre-declared)
Pre-registered rule, no tuning allowed. For `KXSILVERD` and `KXCOPPERD` at each slow tick k: perp open and venue live at k−1, k; ≥ 12 earlier gold 30-min pairs in `ctx.perp_hist`; gold |dG| ≥ 1.0 × the expanding sd of earlier pairs; the follower perp moved < 50% of beta × |dG| in the gold direction (beta from the 30 days of hourly candles, silver 1.687, copper 0.756, refit weekly); ≥ 2 h to the ladder close; nearest-50c rung with mid 0.3 to 0.7, spread ≤ 3c, ≥ 25 lots on the entry side; buy the catch-up side at the frame-k ask; sell at the frame-(k+1) bid; one open position per ladder; never hold into the last 2 h. (k = 1.0 is the loosest threshold, chosen for entry count and not for result; the 1.5 and 2.0 rows show 0 silver trades.)
1. **Kill the probe** on 2026-12-30 21:00Z, or as soon as it has 24 entries on ≥ 10 ladder-days, whichever is first: if the mean net per contract (ledger fills, fees included) is < +1.0c, or the lower end of its 90% cluster bootstrap over ladder-days is < −3c. If fewer than 12 entries exist at 12-30, the result is "unproven, no weight" and the direction is retired for lack of triggers. Reachable before 12-31 by construction (the date is the deadline).
2. **Retire the perp version now**; it is closed by section E. A re-open needs a measured unconditional lead slope ≥ 0.25 with the lower 90% bound above zero on ≥ 60 days of hourly candles (the cache holds 30; it rolls, so archive it).
3. **Kill at once** if any position is observed past its exit frame with no sell issued (OVERREACT-805's defect), or one position loses more than $3. The bot must log every trigger it skipped (ladder, side, ask, next-frame bid) so that the "behind" filter can be tested against the triggers it removed.
4. **What would count as a promotion** (not reachable before 12-31 at this n): mean net ≥ +2.0c per contract with the lower 90% cluster bound above 0 on ≥ 40 entries over ≥ 20 ladder-days and ≥ 2 distinct gold regimes. The per-trade net in section D ranges from −16c to +7c (sd about 9c from five trades), so with 24 entries and 10 or more clusters the 90% half-width is about 3c: the probe can only detect an effect of about 3c or larger.
- **Earliest tick a bot could fill:** the first slow tick after seating (on or after 2026-12-22) with the perp live and ≥ 2 h to the 22:00Z close of the 12-22 event, i.e. any slow tick from seating until about 20:00Z on 12-22; the history is already there (`ctx.hist` holds 48 frames; the gold tape holds 24 h). The recorded calendar fired silver at 13:05Z and 18:11Z and copper at 14:05Z and 18:42Z on 12-21, and copper at 03:26Z on 12-22.
- **Expected entries before the deadline:** counting recorded frames (section F, k = 1.0, trigger and "behind" and the rung quoted next frame): silver 2 and copper 2 on 12-21 (the only complete day), 0 and 1 on the first 5 CLEAN frames of 12-22. At about 4 entries per session and 6 sessions left (12-22, 23, 24 short, 28, 29, 30; 12-25 a holiday, 12-26/27 the weekend) the expectation is about 22, with a range of roughly 8 to 40 because the rate comes from one day. The 24-entry gate may not be reached; the 12-30 date then decides.

## Risks and failure modes
- **One regime, one ladder day (LESSONS Batch 1 rule 4, P8-01).** The ladder tests rest on two events per metal, one of them with 12 fitted frames; 22 hourly days and 24 hours of tape are a calm December Monday. A repeat of 806's pattern (29 of 31 triggers on one day) would be reported as "unproven".
- **Price-pattern taker without a counterparty (LESSONS "Measuring edge": momentum and reversal takers removed in v1).** This rule is a trend-following taker on a cross-asset signal; the file claims no edge for that reason and names no payer.
- **Edge the size of the input error (P8-03, P3-01).** The centre is a fit with rms 1.3c; the signal is tens of bps of silver, 0.2 to 0.4c per bp. Mitigated by re-pricing at two independent vols and by retiming the index to the ladder fetch time (section C3); not mitigated: the fit and the quotes it predicts are the same book.
- **Flat or frozen bars (P8-01, P1-01).** The silver and copper refs are exactly frozen for up to 45 consecutive frames (weekend and the daily break). BASE results include them (that is where the BASE gold coefficient comes from); the rule and the CLEAN rows exclude them with the energy-flag calendar. LESSONS P4-04: the calendar comes from the open flags, not from `close`.
- **Multiple comparisons.** 30 hourly cells, 45 tape cells and about 20 ladder cells looked at; 4, 6 and 2 nominal hits are about what chance gives (3, 4.5 and 2 expected). Copper's own-lag +0.072 to +0.095 is one of those hits and is worth about 0.6c per entry.
- **Illiquid last prints (platinum, aluminium).** Candle closes are last prints, and the aluminium spread is 22 bps; a "lead" there can be a stale print (platinum leads gold +0.137 is probably this) and cannot be traded at the quote.
- **Exit clock slower than the swings (P8-03).** The probe holds one frame and is 25 lots, so its HWM cannot ratchet; a gold swing inside the half hour is inside the markout.
- **Two bots on one identity (LESSONS).** OVERREACT-806/807 trade the same silver and copper rungs; seat this only as the sole bot on those ladders or with P8-02/806 flat.
- **Fee model.** The Kalshi fee page lists perp tier-0 maker 5.0 bps, `docs/PERPS_SPEC.md` and the paper broker 2 bps; only taker 12 bps is used here, so the conclusion does not depend on it.
- **Not verified:** that a taker exit fills at the displayed bid in size; who the counterparty is; Kalshi settlement source for the ladders beyond the rules text ("close price of the 1-minute candlestick ... at 5:00 PM EST" in `data/meta/rules.json`), which is why the perp-implied value uses the perp index and not the fitted centre.

## Sources (each opened by the author; the reviewer opens them again)
- [Kalshi fee schedule (PDF)](https://kalshi.com/docs/kalshi-fee-schedule.pdf) — opened 2026-12-22: event-contract taker fee = round up(M × 0.07 × C × P × (1−P)), M default 1; maker fee = round up(M × 0.0175 × C × P × (1−P)), M default 0; perps tier 0 taker 12.0 bps, maker 5.0 bps. Used for the 1.75c per contract at 50c and the 12 bps per fill.
- [Tse and Williams, "Does Index Speculation Impact Commodity Prices? An Intraday Futures Analysis" (UTSA working paper 007FIN-257-2011)](https://interim.business.utsa.edu/wps/fin/0007FIN-257-2011.pdf) — opened 2026-12-22: COMEX tick data aggregated to 5 to 60 minutes, January 2006 to December 2010; no detectable gold/silver lead-lag at 5 minutes or longer (summed coefficient gold to silver 0.062, silver to gold 0.021, not significant at 1%; correlation 0.732 at 5 minutes); the unidirectional lead found runs from gold and silver to palladium. Futures, not perps, and the page summary was read through a fetch tool: treat as context for "the lead, if any, is inside 5 minutes", not as proof.
- [Batten, Lucey, McGroarty, Peat and Urquhart, "Stylized facts of intraday precious metals" (PLoS ONE 2017), Southampton repository page](https://eprints.soton.ac.uk/406980) — opened 2026-12-22: 5-minute data on gold, silver, platinum, palladium, May 2000 to April 2015; it reports Granger causality between returns and volatility within each metal and **no** cross-metal lead-lag result. Used only to say that I found no outside paper giving a cross-metal lead large enough to pay a fee at 30 minutes.
- [Same paper, Reading repository PDF](https://reading-clone.eprints-hosting.org/79175/1/BattenLuceyMcGroartyPeatUrquhart2017.pdf) — opened 2026-12-22: confirms the lead-lag analysis there is within each metal (return versus volatility), not between metals.
- `research/notes/overreact-metal-leadlag-2026-12-22.py` and `.out.txt` — all numbers in this file.
- `data/cache/perp_candles.json`, `data/meta/perp_tape.json`, `data/snaps/*/*.json.gz` (103 frames), `data/meta/rules.json` — read-only inputs; `docs/PERPS_SPEC.md` (perp fee tier, funding and calendar assumptions); `FUND.md` §1; `roles/_COMMON.md`; `LESSONS.md` (Batch 1 rules 1 and 4, "Measuring edge", P8-01, P8-03, P3-01, P1-01, P4-04).
- `research/ideas/OVERREACT-806.md` (nearest-50c rung, 2 h from close, 25-lot probe design, the 1.7c average spread), `research/ideas/OVERREACT-802.md`, `OVERREACT-805.md`, `OVERREACT-807.md`, `LADDERFAIR-601.md`, `LADDERFAIR-603.md`, `RATIOMR-602.md` (read first so as not to repeat them); `research/notes/p8-leadlag-2026-12-22.md` and its script (same-metal perp-to-ladder lead-lag, slope +0.115 SE 0.094; the fit code here follows it).

## Review (source check, 2026-12-22)
VERIFIED. Re-opened: Kalshi fee schedule (taker 0.07, maker 0.0175 x M; perps tier 0 taker 12.0 bps, maker 5.0 bps) - matches. Tse and Williams (UTSA 007FIN-257-2011): gold-to-silver Sum 0.062 at 5 min (p(Sum) 0.288), silver-to-gold 0.021, correlation 0.732, "not detectable at frequencies greater than or equal to five minutes", gold/silver lead palladium (Sum 0.263 at 5 min, about zero by an hour) - matches the idea's use. Batten et al. 2017 not re-opened (the idea cites it only for what it does not contain). Flag: the schedule's perp tier-0 maker fee is 5.0 bps, the paper broker and docs/PERPS_SPEC.md use 2 bps; the idea does not depend on it, but Engineering should know. Verdict is the author's null at every horizon; recommend the bandit not reward this direction unless the first 12 probe entries surprise. status stays open (instrument only).
