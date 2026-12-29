# P1 crude on the two-minute books: the first two closes (Quant P1, bell C, 2026-12-29 ~05:50Z)

Ledger at tick 434. Two daily crude closes exist on recorded two-minute frames: KXBRENTD-26DEC2817 (close 12-28 22:00Z,
print 88.06) and KXWTI-26DEC2818 (close 12-28 23:30Z, print 79.89). n = 1 per series: **no claim, no seat.**
Script: `research/notes/code/p1_crude_close_anatomy.py` (read-only). All numbers re-derived blind by a subagent
(Brent table identical row for row: 28 distinct timestamps, same prices, fees, nets).

## 1. Brent shoulder bot on recorded books: 0 fills, and why
`python3 scripts/backtest.py strategies/p1_crude/p1_brent_last_hour_shoulder.py --mode fine --series KXBRENTD --clock slow|fast`
(both clocks, default params): fills 0, pnl 0.00, "no closed bet: nothing shown".
- Only ONE rung (T88.50, YES if print > 88.50, settled NO) was ever in the 8-30c band in the last 2 h. Its mid:
  0.135 at h 1.94, peak 0.295 at h 1.62, 0.16 at h 1.26, 0.105 at h 1.19, 0.085 at h 1.16, 0.095 flat to h 1.02, 0.055 at h 0.99.
- The spec's window is h 0.6-1.25 and mid 0.10-0.25. It was in window only at h 1.22 and 1.19 (mid .115, .105), where
  edge = (1 - 0.6 x mid) - NO ask - fee = +0.034 and +0.021, under `edge_min` 0.04. By the time the 29c shoulder had
  decayed into the spec's window it had decayed past the edge test. Spreads in h 0.6-1.25: none above 0.03 (0 of 21 frames).
- What buying NO at the touch would have paid at every in-band frame: +6.5c to +27.6c (28 frames, all positive, mean
  +17.5c), displayed bid size 229-793 except one frame of 7.7. That is ONE rung on ONE close: the rung was far
  too rich at h 1.5-1.9 (28-30c for a move that finished 0.44 away) and the spec never sees that part (h_hi 1.25).
- Reading: the shoulder cell's premium on this close lived at h 1.3-1.9, 4-5x the spec's window width in price, and had
  mostly decayed by h 1.25. `cell.py` entry-time table agrees (120 min: +12.2c, 75 min: +8.4c, 1 day each). Whether a
  wider window (`h_hi` 1.5 is inside BANDS [1.0, 1.5]) pays is NOT tested here: it is a second variant on one close.
  Registered, not run: `--params '{"h_hi": 1.5}'` once 10 recorded Brent closes exist (about 01-12).

## 2. KXWTI: the recorded two-minute window is dead time (a data finding, for Engineering)
The ICE settle prints at 19:30Z (2:30 PM ET) but KXWTI's venue `close` is 23:30Z. Recorded frames on 12-28:
two-sided rungs 9 (17:01Z), 8, 7, 6, 5 (19:05Z), **0 from the 19:36Z frame**; after that every rung is one-sided
(T79.49 YES bid 0.99 with no ask; T79.99 and above ask 0.01 with no bid) for the 4 h to the stated close. The engine's
near-close window (3 h before `close`) therefore starts at 20:30Z, an hour after the outcome was fixed: 0 two-sided WTI
rungs in all 49 near-close frames of the last 2 h. So (a) the fine frames cannot show a WTI last hour, the pre-fixing
hour 18:30-19:30Z exists only at 30-minute frames; (b) `cell.py`/`--mode fine` entry-time tables keyed on `close`
for KXWTI/KXWTIW/KXWTIDIRY measure a decided market (consistent with "WTI shows nothing" in the 12-26 note: the hours
before `close` were never the hours before the fix); (c) any WTI bot with an `h_to_close` window must key on the settle
instant (close - 4 h), not `close`. Request filed: `ops/requests/P1-fine-window-wti-settle-time.md`.

## 3. G2 (from `gates.py`, n = 2)
u = F(print) at 24/8/4 h: Brent 0.397 / 0.230 / 0.767, WTI 0.263 / 0.612 / 0.495 (the h4 WTI frame is 4.4 h before 23:30Z = 19:06Z,
just before the fix, so it is a true pre-fix read). |print - median|/sigma 0.01-0.74. Nothing inconsistent with a calibrated ladder; n = 2.

## Next
Brent closes keep arriving (daily): re-run `--mode fine` on the shoulder at 5 and 10 recorded closes (LADDERFAIR-112 bar: 5
firing days); the one pre-registered variant is `h_hi` 1.5. No bot seated this shift: no model with a measured edge exists on the desk.
