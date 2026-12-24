# P8 session basis log: ladder centre minus perp ref/cs, same frame, 12-21..12-24 (2026-12-24, research, read-only)

Author: Quant P8 (bell E, claim quant:P8:2026122412). Answers the desk book's 12-24 trader requests 1 (WTI) and 2 (gold)
by backfilling them from the ledger instead of waiting 10 sessions. A measurement, not a trading claim.
Reproduce: `python3 -I research/notes/p8-session-basis-log-2026-12-24.py` (20 s, deterministic) -> `.out.txt`.
Fit rules copied unchanged from `p8-basis-audit-2026-12-22.py` (two-sided `greater` rungs, mid 0.03-0.97, spread <= 5c,
>= 5 rungs, least squares of mid on Phi((c-K)/w)); perp must be `open`; centre and ref from the **same frame**.
Independent check: a subagent wrote its own fitter from the spec (no code shared) and produced all 42 fixed-time cells
(`.verify.out.txt`); every cell matches this script to 4 dp (gold to 0.01).

## Headline
1. **The trader's 12:28Z "WTI +0.58, widest since 12-21" and "gold +2.2" are timing artifacts**, not basis. They compared
   the 12:09Z ladder frame with the 12:28Z connector ref; the WTI perp fell from 81.00 (12:09Z frame ref) to 80.48 in
   those 19 minutes. Same frame at 12:09Z: **WTI +0.071, gold +0.48**, Brent -0.50, natgas -0.058, silver -0.002,
   copper -0.003. Lesson: never difference a ladder centre and a perp ref read at different times (perp moves of
   $0.5 in 20 min are normal for WTI; ladder frames are 30 min apart).
2. **WTI: no basis and no roll term visible.** Per event median -0.031 (12-21), -0.009 (12-22), +0.068 (12-23),
   +0.090 (12-24, so far); 125 open frames, **0** with |basis| >= 0.40 (the trader's proposed tolerance); max +0.21
   (12-22 16:45Z, a day the perp rose $1.7). Reference month is Feb 2027 for 12-22..12-24 (rules.json; 12-21 has no
   rules row), so the "ladder month differs from perp 1M" split has only one arm: nothing to split yet.
3. **Gold: no stable carry.** Per event median +0.42, +0.65, +0.76, -0.55; frame sd 1.3-1.8 against a ladder width
   (normal w) of $30-35 and $10 strikes; 2 of 134 frames reach |basis| >= 5. The overnight -8.9 / -3.4 reads in the desk
   book were not same-frame either.
4. **Brent and natgas bases are converging, monotonically, four days running** (new; the 12-22 audit saw one day):
   Brent per-event median **-0.709, -0.615, -0.594, -0.455**; natgas **-0.110, -0.091, -0.073, -0.067**. Day-to-day sd
   inside an event is 0.05-0.09 (Brent) and 0.006-0.015 (natgas), so the drift is larger than the noise. Consequence for
   any `p8_flow` fair of the form ref + trailing-median basis: an 8-frame trailing median lags a drift of about
   0.06-0.08 $/day (Brent) by about 0.02 -> about 1-2c of P(YES) at the centre rung (w about 1.2-1.5). Small, but it has a
   sign: a trailing-basis fair is too low on Brent and natgas while the convergence lasts. INFERENCE (not measured):
   Brent's Feb ICE contract expiry at month end and an HH prompt roll could both pull a ladder-vs-perp gap toward zero.
5. Silver and copper: about zero (silver medians -0.005..+0.001; copper a steady -0.005..-0.007, about 1 bp).

## Pre-registration (fixed 12:41Z 12-24, before any 12-24 settlement)
- WTI: the trader's line "|gap| >= 0.40 on two consecutive sessions" is registered **for same-frame gaps only**; on the
  history above it has never fired once in 125 frames, so a firing would be news. The 12-24 23:30Z settlement is scored
  by the unmodified `p8-prereg-settle-2026-12-24.py` harness (no change here).
- Brent/natgas convergence: **if the 12-28 (next) Brent event's first-day median basis is above -0.45 and natgas above
  -0.067, the convergence continued** (one more observation); if Brent is back below -0.60 the drift was noise.
  Re-run this script on the next session; nothing is traded on it.

## Limits
Ladder quotes are fetched 85-160 s after the frame stamp (basis audit); one settlement day per event; 12-24 has frames to
12:09Z only. No 17:00Z frame on 12-24 yet. The centre is a fitted median of mids, not a settlement forecast.

## What it means for P8-04 (input for the PM's decision before about 12-26 20:30Z; no control changed here)
- P8-04 (`p8_perp_ladder_maker_m1.py`) quotes **gold and WTI only**, the two ladders with no measurable same-frame basis.
  At its centre rung the 12:09Z same-frame basis is worth about 2.5c of P(YES) on WTI (0.071 x phi(0) / w 1.11) and 0.6c on
  gold (0.48 / w 30): inside its `max_gap` 0.12 and `model_margin`. So the trader's reason (1) for the pause ("its ref fair
  would disagree with each ladder in a different direction: gold +2.2, WTI +0.58") rests on the cross-time artifact above.
- The trader's carried request "cancel resting quotes when the perp closes" is already in the code [read]: `fair_inputs`
  returns None when the perp is not `open`, so `quotable` is False and the not-quotable branch cancels the bot's resting
  quotes, at the next slow tick (so a quote can outlive the 18:45Z perp close by up to one tick). The ladder's own
  `stop_min` 45 covers the metals' 18:45Z close.
- What still argues against un-pausing is not the basis but adverse selection: MAKER-810's measured maker markout
  (-2.43c pooled) and 0 fills in replay. This note does not change that prior.
