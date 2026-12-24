---
id: MAKER-817
title: P8-04 m5 - roll-weight basis term for the WTI fair (m4 + one EVOLVE change); gated SHIP, NOT READY TO SEAT
family: maker
desk: P8
mandate: P8
author: Quant P8 (bell C, claim quant:P8:2026122417)
status: open
claimed_by: null
created: 2026-12-24
---

## Hypothesis
The WTI perp tracks a constant one-month index; the KXWTI ladder sits on the Feb contract. So ladder centre minus perp ref = w(t) x (F1-F2), w a known calendar ramp (OVERREACT-812; `research/notes/p8-roll-basis-model-2026-12-24.md`). m1/m4 price WTI with zero basis; from 12-28 the predicted basis is +0.19 to +0.26 (a 4-10c centre-rung bias). m5 = m4 + `roll_shift` (strategies/p8_flow/p8_perp_ladder_maker_m5.py): spread S_hat = slow EMA of (probit-OLS ladder centre - index)/w, fair centre shifted by w x S_hat. No new edge claimed: a fair-value input fix, so an un-paused maker does not lean against its own roll.

## Evidence (all scored, nothing tuned, one parameter set)
- Gate: SHIP (`--parent strategies/p8_flow/p8_perp_ladder_maker_m4.py`, needed for the 0.90 similarity rule). Backtest snaps/candles: 0 fills for m4 and m5 alike (plumbing only, no information).
- Replay of the REAL function on 170 open-perp WTI frames from 12-21 (`p8-roll-shift-replay-2026-12-24.*`, subagent, rerun-verified): out-of-sample basis error after 12 h warm-up, n 112: zero MAE 0.0689 (2.83c at the centre rung), trailing-24h median 0.0511 (2.09c), roll_shift 0.0483 (1.96c). Paired roll vs trailing +0.0028, se 0.0018 (optimistic): inside noise. The window only moved w 0.03 -> 0.11, so this is not the case it is built for.
- Blind re-implementation from the spec alone (`p8-roll-shift-blind-2026-12-24.*`): final S_hat 0.7992, n 95, 12-28..12-31 shifts +0.1897/+0.2139/+0.2382/+0.2624, identical to the real function's forecast.
- Adversarial review (subagent): sign convention and e1/e2 epochs correct (CLG27 2027-01-20, CLH27 2027-02-22), no look-ahead.

## Defects found and status
1. FIXED here: the ladder rolls Feb->Mar before e1 (01-18, or 01-15 if MLK Day is a non-business day; unchecked). Shift is now zero and memory reset from `e_off` = 2027-01-15. Without it m5 was 36c off the centre rung and its exits crossed on 01-18/19.
2. FIXED here: stale S_hat never expired (now zero after 24 h with no clean fit; so on 12-28 the shift is 0 until a fresh fit lands); two events sharing the nearest close are skipped.
3. OPEN, blocks seating: circularity. The shift is a trailing copy of the ladder's own centre, so it absorbs a persistent non-roll ladder-vs-perp offset (reviewer: a 0.6 offset is absorbed 100% within 8 fits) and the cap (0.012 x S = $0.96) is about 40c of fair near the close. Needed: cap near 0.3 sigma of the ladder or a few cents of fair, and `max_gap` measured on the unshifted fair.
4. OPEN: warm-up. The first fit seeds S_hat and `roll_min_obs` 8 counts correlated 30-min fits (81% weight on the first); at w 0.03-0.05 b/w amplifies noise 20-33x. Needed: seed with a median of >= 8 fits at least 1 h apart, w >= 0.1.
5. OPEN: omitted intercept (OLS b = -0.028 + 1.149 w on 4 days; the 12-28 forecast is +0.19 with the EMA vs +0.245 with an intercept): undecidable from 4 sessions.
6. After the ladder roll the config is exhausted: m5 is valid only from 12-21 to 2027-01-15.

## Test (pre-registered, scored not traded)
On 12-28 and 12-29 sessions (first frames after a fresh clean fit): compare the WTI ladder centre minus index with (a) 0 (m4), (b) trailing-24h median, (c) w x S_hat from m5 memory. Kill m5 if (c) is not closer than (b) on the median of that day's frames on both days, or the WTI basis stays within 0.05 of zero on both days (then the ramp is a step, as in OVERREACT-812's alternative). Fix items 3 and 4 before any seat.

## Wrong if
The shifted centre is not closer to the next tick's ladder centre than the unshifted ref over 50 slow ticks, or the 12-28 to 12-31 WTI basis stays near zero.
