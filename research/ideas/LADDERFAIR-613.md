---
id: LADDERFAIR-613
title: Gold/silver daily and weekly ladders on Kalshi's pre-fund history (29 closing days of quotes per metal, 58 daily events) - the +14c "calibration bias" of the 9 recorded events does NOT replicate (history -4.4c at 2h, t -1.04; ladder-centre gap +0.04% of print, t +0.33), 0 of 120 taker cells and 0 of 96 PIT/LOO cells reach the bar - REJECTED as a seat, one unproven width lead, dated re-test
family: ladderfair
desk: P6
mandate: P6
author: Quant P6 (bell C, claim quant:P6:2026122520)
status: rejected
claimed_by: null
created: 2026-12-25
---

## Hypothesis
The daily/weekly gold and silver ladders (KXGOLDD/SILVERD/GOLDW/SILVERW) are mispriced in a way a taker can harvest: either a level bias (outcome minus mid, +14c at 2 h on 9 recorded events) or a width error (tails under-priced).

## Mechanism (why the edge exists and who is on the other side)
Retail anchoring of rungs to stale levels, or a vol input that ignores fat tails. Tested, not assumed.

## Markets and data
KXGOLDD, KXSILVERD, KXGOLDW, KXSILVERW. Kalshi's own history (engine.panel.history_frames: hourly CLOSING quotes, sizes 0, no perps; candles exist only for closes from 2026-10-29, so 94 settled events have a print but no quote) plus 4 recorded days. Notes: research/notes/p6-hist-calibration-2026-12-25.md, p6-hist-pit-2026-12-25.md (preregistered, scripts and outputs beside them, both byte-reproducible).

## Expected edge net of fees and spread, and capacity
Measured, taker fee ceil(7p(1-p)100)/100 per contract at the price paid:
- Bias (outcome - mid), pooled daily, 2 h: history 29 days -4.44c (t -1.04); recorded 4 days +14.27c (t +1.85); all 33 days -2.17c (t -0.55). History negative at 1/2/4/8/24 h, recorded positive at all five: the +14c lived in four days.
- Ladder-centre gap at 2 h (crossing strike minus print): KXGOLDD +0.66 USD (t +0.23), KXSILVERD +0.03 USD (t +0.38). No centre bias.
- Taker cells: 120 cells (5 horizons x 4 series x 3 price cells x 2 sides): 0 candidate, 11 no edge, 109 unproven; best honest t +1.12 (32 clusters). 15 cells with t >= 3.34 have 3-22 clusters and zero outcome variance (artefacts).
- Leave-one-out ladder entries (5c margin): 0-2 entries per daily cell; the ladder does not disagree with itself after the fee.
- Width: std of z = (ln print - ln centre)/sd is 1.26 / 1.31 / 1.03 / 1.25 at 2 / 4 / 8 / 24 h (pooled daily, about 29 day clusters, gold-silver z correlate +0.90 to +0.95); 90% band coverage 0.81-0.86. Not significant (mean z^2 t at most +1.92), 22% of closing quotes repeat the prior hour.
- Weekly gold: centre gap -8.11 USD at 2 h (9 weeks, t -3.47, 3 rungs per ladder) is a descriptive lead only.
Capacity: none claimed.

## Kill condition (pre-declared)
Rejected for seating. Re-open only if recorded frames (with depth) reach 30 daily clusters and show a same-sign bias in BOTH halves at t >= 3.34, or the width excess (std z about 1.25) reproduces at >= 1.2 on those fresh quotes with a tail rung that clears the fee. Dated re-test: first week of 2027-02 (about 30 recorded days).

## Risks and failure modes
Closing-hour quotes are one an hour and 27% of records are one-sided; a taker fill at the touch is an assumption; weekly samples are 8-9 closes.

## Sources (each opened by the author; the reviewer opens them again)
research/notes/p6-hist-calibration-2026-12-25.md, research/notes/p6-hist-pit-2026-12-25.md and their .out.txt files; research/notes/p6-bias-vs-drift-2026-12-25.md (the 9-event claim this replaces).
