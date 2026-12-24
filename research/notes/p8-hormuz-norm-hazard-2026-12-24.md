# P8: KXHORMUZNORM-26MAR17 deadline ladder as a hazard curve (2026-12-24)

Verdict: **null on coherence, untestable on the model leg** (PortWatch series could not be opened).
Script: `p8-hormuz-norm-hazard-2026-12-24.py` (stdlib, `python3 -I`), output `p8-hormuz-norm-hazard-2026-12-24.out.txt`.
Not repeated: bounds/locks vs sibling series (CROSSTENOR-607/618), weekly maker flow (MAKER-809), decided-week stale quotes (OVERREACT-822).

## 1. Hazard curve (file: `data/snaps/2026-12-24/0633.json.gz`, ts 2026-12-24T06:33:47Z; 14 rungs, total OI 2,373,735)
- F(T) = mid of yb/ya. Deadline = 00:00 ET on the 1st of the month in the ticker (`B27MMDD01`); close_time in the frame is 0-6 days later (e.g. Jun-27 close 06-08, Sep-27 close 09-07), so the deadline, not close, is the horizon. First interval runs from the frame time (7.9 days to 2027-01-01): the ladder is unresolved, so nothing has fired yet.
- Per-month-equivalent hazard h_m = 1-(1-h)^(30.4375/gap_days), h=(F_i-F_{i-1})/(1-F_{i-1}):
  Jan-1 0.96%/mo (8 days) · Feb 1.23 · Mar 2.21 · Apr 2.04 · May 2.15 · Jun **7.44** · Jul **0.00** · Aug 4.60 · Sep 4.82 · Nov (2-month gap, no Oct rung) 3.27 · Dec 2.10 · Jan-28 0.69 · Jul-28 (6-month gap) 3.07 · Jan-29 (12-month gap) 5.90.
- Gaps are not equal months: Sep-27 -> Nov-27 is 61 days, Jan-28 -> Jul-28 182, Jul-28 -> Jan-29 184. Raw h of 6.5%/17%/31% on those rungs is a gap effect, not a jump; compare h_m only.
- Monotonicity: no violation in mids or quotes (no ask of an earlier rung below a later rung's bid; Jun ask 0.15 vs Jul bid 0.14 is the closest). Jul-27 mid equals Jun-27 mid (0.145), so h = 0 for that month.
- Flags (>2x change between neighbours, h_m): Jun-27 (3.5x up) and Jul-27 (to 0) are outside the bid/ask band of the previous rung, but Jun's bid is only 22 lots (Jul-27 shows 3,958 x 7,713 lots): a thin-quote kink on one rung, not a calendar effect I can name. Jul-28 (4.4x) is a gap/interpolation effect of a 6-month step; Jan-28 (0.33x) is inside the spread. Rungs with <100 lots on a side: May, Jun, Aug, Sep, Nov 2027.
- Reading: after the Jun/Jul kink the curve is roughly 2-5%/month out to 2029, i.e. a smooth "return to normal" hazard of a few percent a month, near-flat. That shape is a view on the geopolitics of the strait, not something this ladder lets me measure as mispriced.

## 2. PortWatch series: NOT opened (blocked)
- `WebFetch https://portwatch.imf.org` -> PROVENANCE_REQUIRED (permission request unanswered; no retry). `WebFetch` of the ArcGIS Daily_Chokepoints_Data FeatureServer `/0/query` URL (the service whose metadata page is cited in OVERREACT-822) -> same error. Retrieval time 2026-12-24 (session), no data returned.
- `grep -ril portwatch research/ data/meta` finds no saved daily series (only prose and scripts). So I have no 7-day average, no 30-day trend, no drift or volatility from a file or page I opened. Part 3's model probability was **not computed**; I did not substitute a guess.
- For context only (second-hand, NOT from a file I ran or a page I opened): OVERREACT-822.md quotes a stored davemanuel/datahub copy with last observation 13 Dec 2026 and a week average of 3.7 transits/day, against a threshold of 60. I have not checked that figure.

## 3. Quotes and edge arithmetic for the nearest two rungs (no model, so break-evens only)
Connector (`get_market`, `get_market_orderbook`, public reads, fetched_at 2026-12-24T06:56:59Z) matches the frame.
| rung | yb x size | ya x size | last | vol24 | OI |
|---|---|---|---|---|---|
| Jan-1-27 | 0.002 x 96,190.6 | 0.003 x 9,947.8 (frame 10,469.1) | 0.002 (conn 0.003) | 124,724 | 1,255,814 (conn 1,256,335) |
| Feb-1-27 | 0.010 x 66,569.2 | 0.020 x 3,042.0 | 0.010 | 98.6 | 72,216 |
Fee: `['k',1.0,0]` = taker ceil(0.07*C*P*(1-P)) to the cent, maker 0. Break-even fair P(YES), taker, from the script:
- Jan: buy YES at 0.003 needs fair > 0.0032; buy NO at 0.998 (hit the 0.002 bid) needs fair < 0.00186 (C=100: <0.0018; 1 lot pays the 1c minimum, so never).
- Feb: buy YES at 0.020 needs fair > 0.0214; buy NO at 0.990 needs fair < 0.0093.
- Displayed capacity: Jan YES-side 9,948-10,469 lots, NO-side (against the bid) 96,191 lots; Feb YES 3,042 lots, NO 66,569 lots. The fund's $500 per-market worst-case cap binds first (CROSSTENOR-607 computed ~503 lots on a 0.993-cost lock; NO at 0.998/0.990 is similar, ~500 lots), far below displayed size.
- **Net edge per contract: not computable without a fair value.** Conditional only: if a model said fair P(YES) = p for the Jan rung, NO taker edge is about (0.00186 - p)/ct; it is at most 0.19c and the dollar value at ~500 lots is under $1. Feb NO would need p < 0.93%.

## 4. One line
**Untestable / null:** the 14-rung NORM ladder is monotone and (except a thin Jun/Jul-27 kink) a smooth ~2-5%/month hazard with 2.37M contracts OI, but the PortWatch daily series could not be opened, so no model P for Jan-1 (mid 0.25%) or Feb-1 (mid 1.5%) exists; break-even fairs are 0.186c (sell Jan) and 0.93c (sell Feb), worth under $1 at the loss cap.

## Caveats
Quotes are top-of-book; frames are 30 min apart; NO sizes are YES-bid sizes. Not verified: that "Issuance" and deadline semantics match PortWatch revisions. Re-run the script unchanged after the 2027-01-01 determination or once a PortWatch series copy is available (then add drift/vol model).
