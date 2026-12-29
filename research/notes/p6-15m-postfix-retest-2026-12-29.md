# 15-minute platinum/palladium perp-ref model, re-tested on post-fix frames only (Quant P6, 2026-12-29)

Pre-registered one-shot test. Rule written BEFORE any P&L, Brier or outcome of a post-fix event was computed:
`research/notes/p6-15m-postfix-prereg-2026-12-29.txt`. Code and full output: `research/notes/code/p6_15m_postfix_retest.py`,
`p6_15m_postfix_retest.out.txt` (run from the repo root, reads `data/` only through `engine.panel`). Paper money, nothing seated, no strategy file touched.
Background: `p6-15m-ref-model-2026-12-29.md` (+14.5c same-frame, -11.4c previous frame: an artefact of a perp ref newer than the quote).

## Verdict (the rule's own label): INCONCLUSIVE, and n is very small
**A (primary) is +38.94c a contract after fee per close time, t +2.16, on 9 close times (10 events, 6 won) from 7.3 hours of frames (0.305 days).**
That is not evidence: the prereg needs at least 20 close times for a lead, the 95% interval on the mean is about -3c to +81c (t with 8 degrees of freedom),
the previous-frame robustness line is +3.30c, t +0.27, and the secondary sets disagree (B -17.27c on 3 events, C +9.31c, t +0.86). Do not seat on this.
A fresh, separately pre-registered run on frames recorded after 2026-12-29 14:46:04Z is the next step; this sample is spent.

## 1. The cut (exactly)
**CUT_TS = 1798529197.79 = 2026-12-29 07:26:37.79Z**, the first frame after which every frame has the honest order. Why:
- `ref_ts - ts` of the open perps (all 11 carry the same value in a frame): **+62.2 s in the 07:25:09 frame** (the last perps-last frame, a slow tick, no `at`
  in `ticks.jsonl`), **-0.79 s in the 07:26:37 frame**, the first frame whose tick row carries `at` (perps +1.15 s, scan +9.7 s, depth +14.7 s: perps first).
  Frames 07:16 to 07:25 read +18 to +129 s.
- All 242 frames from 07:26:37 to 14:46:04 have `ref_ts <= ts` for every open perp (the script asserts it; closest value -0.03 s; the platinum/palladium refs are
  0.7 to 1.3 s old at the tick's start, so 10 to 20 s older than the quotes fetched in the same tick). Not one pre-cut frame is used, not even for volatility.
- Ambiguity: the engine commit (616e486c, 07:04Z) is earlier than the running engine's switch; the frames settle it, the two candidates are the 07:25:09 and
  07:26:37 frames, and the later is used. A cut at the commit time would have kept perps-last frames.

## 2. The rule (frozen in the prereg; summary)
P(YES) = Phi(ln(ref*1000/floor) / (sigma sqrt(left/525600))); sigma = realised annualised vol of that perp's own `ref` over the trailing 60 min of post-cut
frames (floor 0.20, at least 15 increments, so no decision before about 07:57Z); edge = P - ask - 0.07 p(1-p); at the FIRST frame in the window with
edge > thr buy ONE contract (YES at `ya`, NO at 1-`yb`) and hold to settlement. Unit of independence: the close time (platinum and palladium that close together
are one bet). Parameter sets, three in total, all reported: **A** window 5-14 min left, thr 0.05 (primary); **B** same, thr 0.10; **C** window 3-6 min, thr 0.05.
Lag-1 line: the same sets with the previous frame's ref and vol (about 120 s older than the quote).

## 3. Numbers (every line is in the .out.txt)
Sample: 54 events (27 close times, 27 platinum + 27 palladium), all closed and settled, 242 frames, 228 market-frames; 25 events had a valid model frame in A's window
(the rest have no two-sided quote, or fall before the vol warm-up, or have no frame at 5-14 minutes: 15M frames are thin, median 4 per event).

| set | ref | events traded | close times | net c/contract per close time (t) | per event (t) | won |
|---|---|---|---|---|---|---|
| **A** 5-14 min, 0.05 | same frame | 10 | **9** | **+38.94 (+2.16)** | +42.88 (+2.59) | 6 |
| A | previous frame | 22 | 14 | +3.30 (+0.27) | -0.72 (-0.07) | 6 |
| B 5-14, 0.10 | same frame | 3 | 3 | -17.27 (-4.39: three losing bets, t meaningless) | -17.27 | 0 |
| B | previous frame | 20 | 12 | -4.33 (-0.42) | -9.43 (-1.01) | 4 |
| C 3-6, 0.05 | same frame | 9 | 8 | +9.31 (+0.86) | +12.77 (+1.00) | 3 |
| C | previous frame | 17 | 10 | -4.79 (-0.56) | -5.41 (-0.74) | 3 |

Fee: the raw 0.07 p(1-p); with the one-contract order rounded up to the cent A is +38.44c (t +2.14), 0.5c less. Sides in A: 9 NO and 1 YES, mean price paid 16.2c, mean model
edge 8.9c; the 10 bets are listed in the output: six wins of 75 to 97c carry it, the four losses cost 11 to 24c, and 13:45 holds one bet on each metal.

**Brier on the same events (5-14 min, one frame per event, all 25 events with a valid frame, traded or not): model 0.2485, market 0.2622**, paired difference -0.0137, t -1.14.
On A's 10 traded events 0.3980 against 0.4322 (the traded events are the ones the model disagreed on, and both are worse than a coin). All valid frames in the window (71):
model 0.2092, market 0.2250. Lag-1 line, same measure: model 0.2474 vs 0.2622 one frame per event, but 0.2456 against 0.2159 over all frames. Set C (3-6 min, 34 events): 0.1265
against 0.1343 (t -0.79); C with the previous frame's ref: 0.1568 against 0.1185, the model worse (t +1.68). The model is not distinguished from the market on Brier either way.

**Fills against displayed size** (A, one contract each): displayed at the ask taken min 2, median 82, max 597 contracts; no bet had less than 1 contract shown. A $50 order would have got 36%
of its size on average (the displayed quote only, no queue). The 1c-spread depth is there for one contract; size is not tested.

**Days for t 2.** At A's point estimate (d = mean/sd = 0.72 per close time) t 2 needs about 8 close times, which the sample has already passed, so the number says nothing: the
effect size from 9 bets is itself uncertain by an order of magnitude. Planning figures instead: at the lag-1 effect (d 0.07, 46 traded close times a day) 788 close times, **about 17 days of
frames**; at C's effect (d 0.30, 26 a day) 44 close times, **about 2 days**; at A's effect with 29.5 traded close times a day, 20 close times (the prereg minimum) is 0.7 days. Take the
next test as at least 5 days (about 150 close times for A at today's rate) and expect to need 2 to 3 weeks if the true effect is as small as the lag-1 line.

## 4. Reading
- The honest-order ref is still 10 to 20 s older than the quote. The same model earned +14.5c with a ref newer than the quote and -11.4c with a ref 94 s older; now, 10 to 20 s older, A is
  +38.9c on nine bets and +3.3c with a ref 120 s older. That is the shape of a signal fading with the ref's age, which is what a real edge in the first minute would look like, and also what luck
  on nine bets looks like. The sample cannot tell them apart: one more bad quarter-hour moves A's mean by 10c.
- A's result is nine close times; five of the six wins are a NO bought at 9 to 24c (against a quote that priced the favourite YES) that came in, the sixth a 3c YES. Both metals at one close are one bet here, and at 13:45 they are two wins.
- The previous note's other finding stands: the market is no worse on Brier. Here the model is nominally better by 0.014 and not significantly so (t -1.14, n 25).
- Execution caveat (unchanged): `ctx.now` is the tick start, the fill is the recorded quote 10 to 20 s later with no latency, and a bot decides after the fetch, so `left` is overstated by up to 20 s; a live bot
  trading this would also be paying for the age of its own ref. Nothing here prices that.

## 5. Deviations and things to know
- Prereg wording: "an event is in the sample if its first frame is >= CUT_TS" contradicts "its earlier frames, if any, are never used"; I implemented the second (frames before the cut are dropped,
  the event stays). It changes nothing here: the only straddling events close at 07:30Z, before the vol warm-up, and trade nothing.
- Three outputs were added AFTER the first run, none changes a number: the list of A's trades, the paired Brier difference and integer/decimal formatting (the first run printed the same figures).
- 29 of 54 events had no model frame in A's window; the figures are on the covered frames only. Frames of an event are thin (median 4).
- Looked at before the freeze, from frames only: the vol (0.41 to 0.94 annualised, so the earlier note's fixed 0.40 is low), event counts, ref ages. Not looked at before the freeze: any outcome.
- Not tested: a maker, size beyond one contract, latency, the venue's Pyth tie at the close, any basis between the perp index and the print.
- Nothing is seated and no strategy file exists. Re-run the script with `--end TS` to reproduce this sample exactly after more frames arrive (use `--end 1798555564.0934167`, the last frame used, 14:46:04Z).
