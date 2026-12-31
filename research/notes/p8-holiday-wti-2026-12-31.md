# P8-07 (m4) on a holiday: is the WTI spread real depth? — 2026-12-31 (quant, P8; request 4 of the 00:5xZ trader shift)

Paper only, read-only on `data/`; no edge claim. Ledger as of 2026-12-31 04:46:33Z (pinned in every script).
Files (all prefix `p8-holiday-wti-2026-12-31`): `-rule-census.py/.out.txt` (part 1), `-run-markouts.sh/-markouts.out.txt` (part 2),
`-replay.py`, `-run-replays.sh`, `-replays.out.txt`, `-cli-equivalence.txt` (part 3). Rerun: `python3 -I <file>.py > <file>.out.txt`, `bash <sh> > <out>`.

## What m4's rule is (read from the file, not guessed)
Per series in MANDATE (gold, WTI, Brent, silver, natgas; copper skipped): the perp must be `shut`, or `flat` for 5 consecutive 2-min ticks
(latest 5-row |log move| of the perp's own bid/ask mid under the 0.667 quantile of its nonzero 24 h moves), and the clock must be outside
20:00-23:30Z (`near_reopen`). Then rungs with `close - now > 12 h`, YES spread >= 4 ticks, mid in [0.05, 0.95]; per event the 2 rungs nearest 0.5;
10 lots a side, one tick inside the best bid; budget 24 orders. **m4 never reads the perp `ref`; a SHUT perp passes the gate unconditionally.**

## (1) The census (`-rule-census.out.txt`; 30-minute full frames for rungs because far markets are recorded only there; perp gate at every 2-min tape tick)
KXWTI, per UTC day (gate = perp part passes; wide = some rung passes the spread rule whatever the perp; select = both):
| day | kind | perp gate | perp shut | wide | select | picked rungs: spread / displayed ybs, yas | candidate rungs >= 4 ticks | WTI contracts traded (vol steps) | quotes unchanged vs 30 min before |
|---|---|---|---|---|---|---|---|---|---|
| 12-25 Fri | HOLIDAY | 85.3% | 100% | 100% | 85.1% | 4 / 500, 500 | 77.7% | 3,326 | 44.3% |
| 12-26 Sat | holiday wkend | 85.6% | 100% | 100% | 85.1% | 4 / 503, 503 | 71.9% | 4,095 | 44.8% |
| 12-27 Sun | holiday wkend | 84.9% | 95.8% | 100% | 87.0% | 4 / 500, 500 | 52.4% | 15,333 | 43.4% |
| 12-28 Mon | normal | 33.4% | 4.2% | 74.5% | 25.5% | 4 / 500, 505 | 18.6% | 112,940 | 11.1% |
| 12-29 Tue | normal | 30.0% | 4.3% | 78.7% | 23.4% | 4 / 515, 515 | 27.3% | 102,084 | 9.8% |
| 12-30 Wed | normal | 26.5% | 4.0% | 76.6% | 23.4% | 4 / 500, 506 | 21.3% | 198,435 | 11.4% |
| 12-31 Thu (to 04:46Z) | normal | 39.9% | 0% | 88.9% | 33.3% | 4 / 510, 508 | 15.9% | 12,710 | 8.0% |
* Hourly (all 24 h, CSV in section E): holiday days select 100% of frames in every hour except 20:00-23:30Z (the reopen pull window); normal days 0-62% per 4 h bucket.
* Picked rungs per day: ~155 rung-frames a holiday day against ~22 on a normal day (7x); the ladder shown on a holiday is the 12-28 and 12-29 events; the spread of the PICKED rungs is the same 4 ticks (the threshold) and the displayed size the same ~500 each side on both kinds of day. What changes is that on a holiday the whole ladder is wide (median spread of all candidate rungs 4 ticks vs 1-2), so the 2 rungs nearest 0.5 are picked; on a normal day the ATM rungs are 1-2 ticks and the picks are wings (section G; mean |mid-0.5| 0.08-0.18 on holiday days vs 0.09-0.13, not told apart).
* Ref/flatness (section D): WTI/Brent perps SHUT on 12-25..12-27 (closed 12-24 18:30Z to 12-27 22:30Z, 76.5 h); `ref_ts` is 1,089 / 2,486 / 3,854 minutes older than the frame on 12-25/26/27 (100% > 5 min) vs 0.0 min on normal days. Gold's perp stayed open on the holiday (ref age ~0). The bot's flat test never looks at ref; on shut perps the book is a frozen template, so "flat" would be trivially true: the `shut` branch is what lets it quote.
* Is the depth real? Displayed size ~500 per side is the same on a normal day, so it is not an artefact of the holiday; but a 4-tick x 500-lot standing quote that does not move (44% unchanged vs 10%) on a series that trades 3-15k contracts a day (vs 100-200k) is a resting quote with little flow in front of it, not evidence of an active market. Trade rate on picked rungs (any volume in the next 30 min, section G): holiday 12.7% / 17.8% / 6.8% of rung-frames, normal 0% / 4.8% / 20% (n = 20-23 per normal day): not told apart.
* Reopen gap (section H): WTI perp mid -0.61% across the holiday (12-24 18:00Z to 12-27 23:00Z), against ordinary 2.5 h |moves| of median 0.38%, p90 1.11% (Brent -0.96%; median 0.41, p90 0.99). Inside the ordinary range, and the bot's 20:00-23:30Z pull covers it.
* Caveats: rungs seen every 30 minutes only (the live bot sees them every 2); inventory taken as 0; perp "open" from the frame when one exists else the 30-min bar flag; tape 24 h window from the archive (12-25 00:00 has >= 4 h of history, `min_tape` 120 rows is met).

## (2) markout.py (`-markouts.out.txt`, unedited tool, `--h 120,300,1800 --mark 300`)
* Holiday window (12-27 00:00 to 12-28 00:00): KXWTI, KXBRENTD, KXGOLDD each `0 classified volume steps` (`120 / 52 / 187 with a book over 200 s old`): far-market steps exist only from 12-29 19Z, so **the tool cannot measure a holiday at all**; no table, no verdict line printed.
* Normal window 12-28 00:00 to 12-31 00:00, KXWTI (1342 steps, 859 far): `verdict: TOO FEW DAYS (2 of 6): count nothing`. From 12-29 19:00Z to 12-31 04:47Z (1226 steps, 1024 far): `verdict: TOO FEW DAYS (3 of 6): count nothing`. Brent and gold the same (`TOO FEW DAYS (3 of 6)`). The tables' means are all negative or tiny and are not evidence (0 to 1 positive days of 2-3).

## (3) backtest fine replay of m4 (seated P8-07, `-replays.out.txt`; wrapper = backtest.py unedited functions, clamps the frames to a window, does not write research/backtests; identical to the CLI on the full window, `-cli-equivalence.txt`)
Windows: **H** Sun 12-27 00:00-12-28 00:00Z (the only holiday-weekend day with fine frames; 12-25/12-26 have no fine frames, so no replay); **N1** 12-28 00:00 to 12-31 00:00 (far-market fills UNDERCOUNTED before 12-29 19:00Z); **N2** 12-29 19:00Z to 12-31 04:47Z (after the book-before-every-trade fix; 3 of 3 days of it partial).
| window | prints | maker fills | bets by close day | verdict line |
|---|---|---|---|---|
| H | volume | 4 (15 contracts) | 1 (0 won, 1 lost), net -4.53 | `LOSES on the recorded books: -4.53 over 1 close day (mean -4.53 each)  [4 maker fills made from volume steps (--prints volume), not from recorded prints]` |
| H | strict | 4 (15 contracts) | same, -4.53 | same verdict, `(--prints strict)` |
| H, --perp-lag 1 | volume / strict | 3 (14 contracts) | -5.22 | `LOSES ... -5.22 over 1 close day` |
| N1 | volume / strict | 0 (0 contracts) | none | `no closed bet: nothing shown` |
| N2 | volume / strict | 0 | none | `no closed bet: nothing shown` |
The `prints` line for H volume (whole, `-replays.out.txt` line 8): "--prints volume: resting orders were filled from the VOLUME STEPS between frames, not from recorded prints (the whole step as one print at the last trade's price, behind the displayed queue at that price). 218 steps became prints (44845.3 contracts; 218 between frames more than 300 s apart, trade-through only; 0 of markets outside their last hours on the two-minute book before the step, which the engine records since 2026-12-29 19Z), 28 dropped with no side; maker fills 4 (15 contracts, ...". The other prints lines are in the file (N1 volume: 2468 steps / 511,737 contracts, 851 on a two-minute book before the step; N2 volume: 1720 steps / 316,399 contracts, 1021 on a two-minute book).
* All 218 holiday-day prints were "more than 300 s apart, trade-through only", so both modes agree by construction; the 4 fills are YES 10 @0.68 and NO 3 @0.30 on the same rung T80.49, YES 1 @0.52, NO 1 @0.31, all on the 12-28 event, one close day. No `one tick later` line exists: m4 makes no taker fills (the replay prints it only for taker orders).
* Brent H: 3 fills (17 contracts), -7.12, 1 close day, both prints modes; gold H, and every N window: 0 fills (`-replays.out.txt`).
* Reading: the holiday day produced the only WTI fills of the whole 12-27..12-31 window (4 vs 0 on 3.9 normal days) as the census predicts (7x the quoted rung-frames), and they lost on one event. One bet; the count of close days is 1.

## (4) Recommendation to the PM: **the code would need a holiday guard (a perp-shut guard), the evidence for it is the structure, not a measured loss**
What I can say: the spread/depth shown on a holiday is a displayed standing quote (~500 each side, same size as on a normal day), not a thin one, but (a) the ladder is wide on every rung, (b) the book is frozen (44% unchanged vs 10%), (c) trading volume is 1/10 to 1/30 of a normal day, (d) the perp reference is 18 to 64 hours old, and (e) m4's gate treats a shut perp as the SAFEST state, so the bot quotes ~85% of the holiday vs ~25-33% of a normal day (7x the rung-frames), and its only information source (the perp) is absent. Fills there are a different animal in exposure (frozen reference, one reopen jump that no 2-minute signal can see before the quote is hit), and nothing measured says they are paid for it.
What exactly: in `on_tick`, treat a shut perp as `skip` when it has been shut longer than a normal break (e.g. `ctx.perp_ref_age(perp) > 4 h`, or `next_open` more than 8 h away), or cap `lots` to <= 3 on such series; the 22:00-23:00Z daily break and the Fri-Sun weekend are the same state (a shut perp passes today, so the weekend exposure is also unmeasured). Not tested as a mutant here (an edit to the file would have to go through the gate and the PM). This is a risk-structure recommendation, not an edge claim.
What I could not determine: whether holiday fills lose more than normal-day fills (one holiday close day, 4 fills, 0 on normal days; markout cannot see far markets before 12-29 19Z); whether 2027-01-01 behaves like 12-25 (`get_perps_market KXWTIFUTURE` at 05:04Z: open, `next_close_ts` 12-31 22:00Z, `next_open_ts` null: the schedule past the close is not published; so the 01-01 shut length is unknown, and the bot's `near_reopen` assumes a 23:00Z reopen every day); the 12-25/26 days in a replay (no fine frames).

## Caveats (all of them)
1 holiday only (Christmas, plus its weekend), 7 recorded days in total, 1 holiday day in the replay and 0 in the markout; holiday far-market fills undercounted (before 12-29 19Z: 30-minute books, trade-through only); the ledger frames hold the far ladders every 30 min, the live bot sees them every 2; inventory 0 assumed; 12-31 is partial (to 04:46Z); no code run for a mutant; windows are pinned, the ledger keeps growing, so reruns with other pins differ; per-day tables use UTC days; the unit of the verdicts is the close day.
