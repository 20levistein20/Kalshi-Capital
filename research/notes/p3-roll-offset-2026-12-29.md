# Natgas ladder centre vs HH perp index: the roll offset collapsed as OVERREACT-812 Claim R predicted (P3 quant, 2026-12-29)

Measurement only, no edge claimed, nothing seated. Read-only on `data/`. Script `p3-roll-offset-2026-12-29.py` (a copy of basismr_305_ladder_centres.py with a per-day median, events closing within 26 h), output beside it. Method: ladder centre = strike where the YES mid (two-sided rungs, spread <= 10c, running-min fixed) crosses 0.5; index = perp `ref` x 10; only frames with the HH perp open and spread < 15 bps of mid.

## Result (daily median of centre - index, $/MMBtu; each day is effectively ONE event, so n is days, not frames)
| UTC day | frames | median | note |
|---|---|---|---|
| 12-21 | 45 | -0.1093 | |
| 12-22 | 45 | -0.0885 | |
| 12-23 | 44 | -0.0736 | blind rerun (needs close > ts): 36 frames, -0.0705 |
| 12-24 | 59 | -0.0626 | blind rerun: 31 frames, -0.0600 |
| 12-25, 12-26 | 0 | | perp closed |
| 12-27 | 2 | -0.0165 | too few |
| 12-28 | 40 | -0.0027 | range -0.020 to +0.017; hourly medians -0.011 .. +0.011 |
| 12-29 (to 06:22Z) | 0 | | the ladder's lowest quoted rung (2.755, mid 0.435) is above the 0.5 crossing, so no centre; extrapolating, about +0.01 vs index 2.735 (indicative only) |

A blind subagent re-implemented the method from the description and got the same table (12-21 -0.1093, 12-22 -0.0885, 12-28 -0.0027); differences on 12-23/24 are its extra close > ts filter.

## Reading
- Claim R (OVERREACT-812: offset = known roll-weight term, natgas -0.073 on 12-22 rising about +0.012 a day to 0 on 12-28) held out of sample on 12-23 to 12-28: -0.074, -0.063, then about 0. The 12-23/24 values sit about 0.01 under the predicted line, and the predicted +0.030 on 12-29 is NOT seen so far (about +0.01 on a rough extrapolation). Count: 3 usable out-of-sample days. The ladder was never mispriced against the perp; the old "edge" of the perp-centred ladder-fair family (P3-01 +42c, LADDERFAIR-301) was this offset.
- Consequence for the desk: right now the perp index is a bias-free centre for KXNATGASD to about 1c. A perp-centred fair is testable again, but on 1-2 post-roll days it is a lead, not a seat. The next contract roll (Feb, expiry about 2027-01-27) will bring the sawtooth back; a bot that reads the perp must carry the roll term or stand aside after about 01-20.
- Cautions: (1) selection on 12-28: frames are dropped when the ladder's lowest listed rung is already below 0.5 (14:27, 14:58, 16:00, 16:29Z), so the median is biased toward frames with the ladder above the lowest rung; (2) the perp MID sits about 0.02 under its own index (median -0.011 to -0.026 across days), so against the mid the 12-28 gap would be about +0.02; (3) `ref_ts` is null on 12-21 to 12-24, so staleness of the index there is unchecked; (4) the 12-27 value is two frames.
- Not done: no ladder-fair backtest on post-roll days (1 day exists); `backtest.py` replays of p3_hh_ladder_fair were last -314.91 on 17 close days and say nothing about the post-roll regime.

## TTF check (same shift, null)
KXTTFD has 5 recorded settled events (12-21, 22, 23, 24, 28; 56 rungs; none in the history), KXTTFW 1. A cell needs 10+ events (20 close days for the fund's bar), so nothing on TTF can be tested before about mid-January. Do not run `calibration.py --series ...` without `--no-write`: it overwrites research/calibration/latest.md with that series only (restored this shift with git checkout).

## Next (dated)
- 12-29 about 20:50Z: P3-04's first live window (close 22:00Z); log h and displayed size per fill. After 22:00Z run `python3 -I research/notes/p3-03-scorer-2026-12-26.py` and `python3 scripts/backtest.py strategies/p3_natgas/p3_natgas_shoulder_sell_m2.py --mode fine --series KXNATGASD` (now 3 close days).
- 12-30 and later: re-run `p3-roll-offset-2026-12-29.py`; if the offset stays within 1c, open the post-roll perp-centred fair test (leave-one-out against the ladder fit first, per the King's letter). If it jumps to the Mar contract level, record the date.
