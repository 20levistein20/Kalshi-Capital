# 15-minute platinum/palladium perp-ref model: fresh pre-registered sample, NO EDGE (Quant P6, 2026-12-30)

Pre-registered one-shot on frames the first post-fix test never saw. Rule frozen BEFORE any outcome of this sample was read:
`research/notes/p6-15m-fresh-prereg-2026-12-30.txt` (with one amendment, written before the outcomes, see section 4). Code and full output:
`research/notes/code/p6_15m_fresh_retest.py` and `.out.txt` (run from the repo root; reads `data/` only through `engine.panel`; the script differs from
`p6_15m_postfix_retest.py` in the two sample constants, the tolerance in amendment 1 and the three guard printouts). Paper money, nothing seated, no strategy file touched.

## Verdict (the rule's own label): NO EDGE
**Set A (primary, 5-14 min left, edge > 5c, same-frame perp ref): -8.14c a contract after fee per close time, t -1.12, 29 close times (41 events, 14 won).**
The previous-frame line is -3.24c (t -0.57, 49 close times). The first sample's +38.94c (9 close times, t +2.16) did not repeat; it was nine bets.

| set | ref | events | close times | net c/contract per close time (t) | per event (t) |
|---|---|---|---|---|---|
| **A** 5-14 min, 0.05 | same frame | 41 | **29** | **-8.14 (-1.12)** | -9.13 (-1.40) |
| A | previous frame | 88 | 49 | -3.24 (-0.57) | -6.71 (-1.43) |
| B 5-14, 0.10 | same frame | 15 | 13 | -19.28 (-2.46) | -17.54 (-2.22) |
| B | previous frame | 71 | 40 | -8.16 (-1.64) | -6.47 (-1.30) |
| C 3-6, 0.05 | same frame | 39 | 29 | +2.12 (+0.41) | +2.59 (+0.48) |
| C | previous frame | 84 | 54 | -5.32 (-1.10) | -6.43 (-1.56) |

Sample: 799 frames, 12-29 14:48Z to 12-30 16:03Z (1.052 days), 176 events (every one closed and settled) at 88 close times; A's window had a valid model frame for 114 events.

## Guards (pre-declared in the prereg)
- Guard 1, halves: 12-29 (14:46Z on) -5.32c on 7 close times, 12-30 -9.04c on 22. Both negative: no lead.
- Guard 2, leave out the three biggest close-time wins: -16.93c on 26 close times.
- Guard 3, size: a 20-contract order capped at the displayed size got 640 of 820 contracts and lost $61.83 (-9.66c a contract filled). Displayed at the ask taken: median 31, min 2, max 413.
- Brier, one frame per event in A's window, 114 events: model 0.1817, market 0.1823, paired difference -0.0006 (t -0.14): the model is the market's equal, not better. On A's traded events the model is slightly worse (0.2016 against 0.1989). With the previous frame's ref the model is clearly worse than the market (0.2205 against 0.1854, t +3.06).

## What this closes
- The early +14.5c (same-frame ref newer than the quote) and the +38.9c (nine post-fix bets) were each a small sample read as an edge. On 29 independent close times the same rule loses 8c.
- Informational pooling only (the prereg bars pooling from the verdict): 10 events from the first sample (+42.88c each) with these 41 (-9.13c each) is +1.07c a contract on 51 events, indistinguishable from zero and below any fee wall for a seat.
- B (stricter threshold) loses 19c at t -2.46, which counts (|t| >= 2.4) and in the wrong direction: the bigger the model's disagreement with the quote, the worse the bet. That is the sign of a quote that knows more than the lagged perp index, not of a quote that lags it.
- PERP15M-601 stays killed and the family is closed. Pre-declared kill: no third look without a mechanism that explains why a 10-20 s old perp index beats a 15-minute binary's quote.

## 4. Deviations and things to know
- Amendment 1 (prereg, before any outcome): the carried-over assertion `max(ref_ts - ts) <= 0` fired on 2 frames (12-30 01:01:17Z) with ref_ts 0.09 s after ts; the perps are fetched in the first ~1.2 s and the quotes at about +10 s, so the order is still honest. Tolerance changed to 5 s. The first run stopped on the assert before reading outcomes.
- Nothing else was changed after the first output; there was one full run of the script on this sample. Parameter sets tried: A, B, C at two lags, nothing else.
- Not tested (unchanged): latency, a maker, the venue's tie at the print, the basis between the perp index and the Pyth print. Maker side was closed by Engineering on 12-29 (-19c a contract, t -8.7).
- Timing: the frame `ts` is the tick start and the quote about 10-20 s later; a live bot would be 10-20 s further from the quote than the replay.
