# P7: weekly-ladder favourites in the last 2-6 hours: 0 lost of 142 bets, daily ladders calibrated (2026-12-30, quant, claim quant:P7:2026123004)

Measurement only. Nothing built, seated or run as a bot; `data/`, `engine/`, `fund/`, `config/`, `scripts/`, `tests/` untouched; no Kalshi tool called.
Code: `research/notes/code/p7_copperw_history_events.py` (one series, every event printed; arg = series) and `p7_weekly_favourite_pooled.py`
(weekly pool against daily pool); outputs `*.out.txt` beside them, rerun byte-identical with `python3 -I`.

## Why this note
`calibration.py --history --series KXCOPPERW` lists 12 cells as `unproven` (no losing event). The 12-26 and 12-29 P7 notes read the copper weekly cells only on
recorded frames (2 to 6 close days) and at 0.5-1.5 h; nobody had looked at **2-6 h on Kalshi's own months**, nor at the same cell on the other weekly ladders.

## Fixed rule (written before the run, one pass, `--tried` = 3 bands x 8 series = 24 cells looked at, all printed)
Last frame of each market 2 <= h < 6 before its close, two-sided, spread <= 5c; buy YES at the ask; band by YES mid; Kalshi taker fee
(0.07 p (1-p), rounded up to the cent over a lot of 100); one bet = one (series, event), its rungs averaged.
Frames = Kalshi's hourly history (CLOSING bid/ask of the hour, sizes unknown) plus recorded frames; **KXCOPPERW has no recorded-frame rows in this window, so
every copper weekly number below is hourly-candle quotes only.**

## Result
| pool | YES mid | bets | distinct closes | bets with a lost rung | expected losses at the mid | P(0 losses), independent | mean net c/bet |
|---|---|---|---|---|---|---|---|
| 8 weekly ladders | 75-90c | 32 | 22 | **0** | 5.4 | 0.27% | +14.44 |
| 8 weekly ladders | 90-100c | 110 | 42 | **0** | 3.6 | 2.6% | +1.18 |
| 8 daily ladders | 75-90c | 395 | 217 | 58 | 64.8 | -- | +0.59 (sd 32.9) |
| 8 daily ladders | 90-100c | 666 | 336 | 30 | 21.9 | -- | -0.16 |
KXCOPPERW alone: 75-90c **6 events, 0 lost**, +16.83c (win +13 to +20c; break-even loss rate 15.8%, one-sided 95% bound on the loss rate after 0 of 6 is 39%: the data cannot
exclude a loss rate above break-even); 90-100c 18 events, 0 lost, +0.87c (break-even loss rate 1.2%, bound 15.3%: cannot exclude); 50-75c 5 events, 0 lost, +31.0c.
Other weeklies at 75-90c: Brent 5, gas 4, gold 8, silver 3, AAA gasoline 4, diesel 1, WTI 0 events, all won. At 50-75c weekly WTI and Brent each lost 2 of 5 and 8 (so the pattern
is not "every weekly favourite wins").

## Reading (what is and is not shown)
- The daily ladders at the same hours price the favourite honestly (58 losses seen, 64.8 expected, mean net about 0). The weeklies at 75-90c lost nothing where 5.4 losses were
  expected. That is a difference between ladders, not a copper fact, and it is **not** the daily favourite refuted by LADDERFAIR-718 (a daily cell, a different window).
- It is **UNPROVEN, not a lead**: (1) zero losses means the t is meaningless and the loss rate is bounded only at 39% (copper) / 11% (pool of 32); (2) hourly candle closes are
  one quote an hour, a thin weekly book can show an ask that is not there; sizes are 0 (unknown) in history, and no weekly 2-6 h row exists on recorded frames for copper; (3) the 22
  distinct closes are 22 weeks of one commodity regime across eight series that move together, so the P(0 losses) of 0.27% assumes an independence it does not have; (4) 24 cells were
  looked at to find this one.
- Where it could come from (a hypothesis, not tested): weekly rungs are listed for a Friday print, retail anchors on the week's range, and the last six hours of a weekly has the
  price already outside or well inside each rung. What would show it: the ask a weekly favourite is offered at in those hours on recorded books and whether the size is there.
- Cross-desk: gold, silver, AAA, diesel, Brent, gas weeklies belong to other desks; P7 can act only on KXCOPPERW (n 6, break-even loss rate 15.8%, a copper-only seat would have a loss
  near 90c against a win near 17c). The pooled table is recorded here for those PMs to read; P7 files no claim on their series.

## Pre-registered next step (no seat before it)
The next KXCOPPERW close is 2026-12-31 22:00Z, so its 2-6 h window is 16:00Z-20:00Z. For every weekly series in the recorded universe take the frame nearest to 3 h before the close and
record: rungs with YES mid 75-90c, ask and displayed size, spread. Score each bet at the settle. Count by (series, close). The cell flips to a LEAD only if, after >= 20 weekly
closes with the displayed size (not the candle) at the quote taken and at least one losing bet in the pool, the mean stays > +3c with a one-sided 95% bound on the loss rate below the
break-even rate; it dies at the first week in which two or more series lose a favourite or the displayed size at the ask is under 10 contracts in half of the bets. Until then:
no bot, no seat. Idea file `research/ideas/WEEKFAV-701.md`.
