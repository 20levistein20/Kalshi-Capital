# MAKER-808 restated at the delivered maker fee (5.0 bps), 2026-12-25 (P8, quant)

**Verdict: STILL REJECTED** as a standalone perp maker. No perp, session or spread bucket clears the 5 bps one-way fee with
at least 3 independent perp-days *and* a believable round trip; the pooled gross markout is **-3.6 bps** where **+5** (one way)
or **+10** (round trip, maker exit at mid) is needed. One cell shows a sign (diesel, thin hours, quoted spread > 10 bps) and has a
pre-registered forward test below; it is not a re-open.

Everything here is from `maker808_restate.py` (output `maker808_restate.out.txt`); nothing is typed in by hand.

## Data actually used (the tape has NOT grown the way the brief assumed)
- `data/meta/perp_tape.json` is still a rolling **24 h** window (2026-12-24 09:26Z .. 12-25 09:25Z, 749 rows/perp). The `data` branch
  is one squashed commit, so older windows are not recoverable from git.
- Longer history = `research/notes/basismr_305_tape_merged.json.gz` (12-19 23:36Z .. 12-23 14:46Z, rebuilt from 43 `data`
  commits by another researcher). I checked it agrees **row for row** with the spreadmr-206 and overreact-817 tapes
  (8,217 and 18,502 overlapping ts, 0 differences) and with the live tape on any overlap. Merged copy saved here:
  `tape_merged_2026-12-25.json.gz` (3,443 rows/perp, 12-19 23:36Z .. 12-25 09:25Z).
- **Gap: 12-23 14:46Z .. 12-24 09:26Z (18.7 h) has no tape.** Intervals never span it. Net: about 4.6 days of 2-minute
  rows (7 UTC dates, the first and last partial) against MAKER-808's 1 day. Open flag from `perp_bars.json` (complete, 260 bars).
- **Tape cadence is 2 minutes; fills are the proxy.** A quote at the touch is "filled" if the next row's ask <= our bid (or last
  < our bid), mirrored for offers: price traded strictly through, so queue is irrelevant. This is the engine's own through-print
  rule, but it is still a proxy: no `/margin/trades` prints, no real post-only fills exist yet.

## Fees and the exit leg
Maker 5.0 bps, taker 12.0 bps (`config/fund.json`, asserted by the script). Net one-way = gross - 5. For round trips I show both
exits: **maker exit at mid** = gross - 10 (an upper bound: assumes the exit fills at mid with zero adverse selection of its own) and
**taker exit** = gross - 5 - 12 - the half spread at the exit row. The primary reading is the one-way (as asked) and the maker-exit one.
Gross = mid-to-mid markout from our fill price, long-signed. Two clocks: A = horizon after the quote row (MAKER-808's; 2 min is the
detection row), B = horizon after the detection row (drift after a certain fill; the results do not differ).

## 1. Pooled, all 11 perps (18,509 through-fills out of 52,498 quote-intervals, 60 perp-days, 7 UTC dates; clock A)
| horizon | gross | day-weighted (se) | net one-way (-5) | net RT maker exit (-10) | net RT taker exit |
|---|---|---|---|---|---|
| 2 min | -3.56 | -3.12 (0.29) | -8.56 | -13.56 | -22.41 |
| 6 min | -3.59 | -3.09 (0.32) | -8.59 | -13.59 | -22.44 |
| 16 min | -3.84 | -3.33 (0.40) | -8.84 | -13.84 | -22.69 |
| 30 min | -3.73 | -3.24 (0.48) | -8.73 | -13.73 | -22.58 |
| 60 min | -4.13 | -3.98 (0.61) | -9.13 | -14.13 | -22.99 |
Same at 4 and 10 min; clock B is within 0.2 bps. The average through-filled quote has a captured half spread of about 1.9 bps and then
loses about 5.5 bps of mid to the fill, and the mid does not come back at any horizon. By UTC date the 30-min gross is -1.73 (12-20),
-3.06 (12-21), -4.39 (12-22), -4.17 (12-23), -4.15 (12-24); the two partial days (12-19: 7 fills; 12-25: 390 fills, 4 perps) read -0.12 and +0.22
and carry almost no weight. The sign is stable on every full day.

## 2. Breakouts (perp-days = distinct (perp, UTC date) with >= 5 filled quotes; the max possible per perp is 5-7)
**By perp** (clock A, gross bps at 6 / 30 / 60 min; net one-way = gross - 5):
| perp | fills | perp-days | g6 | g30 | g60 | net one-way @30 |
|---|---|---|---|---|---|---|
| ALUMINUM | 1,014 | 5 | -0.38 | -0.14 | +0.16 | -5.14 |
| COPPER | 1,615 | 5 | -2.27 | -2.24 | -1.21 | -7.24 |
| GOLD | 2,442 | 6 | -2.45 | -2.46 | -2.61 | -7.46 |
| DIESEL | 1,482 | 5 | -3.91 | -2.62 | -5.78 | -7.62 |
| RBOB | 1,369 | 5 | -2.55 | -2.69 | -4.25 | -7.69 |
| PLATINUM | 1,966 | 6 | -3.83 | -4.63 | -4.49 | -9.63 |
| PALLADIUM | 1,758 | 6 | -4.45 | -4.44 | -4.58 | -9.44 |
| BRENT | 1,383 | 5 | -3.18 | -4.52 | -5.75 | -9.52 |
| WTI | 1,858 | 5 | -4.00 | -4.63 | -4.93 | -9.63 |
| HH GAS | 1,521 | 5 | -6.06 | -5.06 | -6.27 | -10.06 |
| SILVER | 2,216 | 7 | -4.98 | -5.69 | -4.93 | -10.69 |
Eleven of eleven are negative at 6 and 30 min. Aluminum, the best (the only perp near zero, and the same one that was best on 12-22:
+0.27 at 6 min then), is +0.16 at 60 min only, 4.8 bps short of the fee. Per-perp through-fill share of quote-intervals: 23.9% (aluminum) to 45.4% (WTI).

**By hours** (liquid = quote row 13:00-20:59Z, the US session; thin = every other open hour; fixed before looking, the repo has no definition of "thin"):
liquid 6,315 fills, 46 perp-days, 5 dates: gross -4.30 (6 min), -4.35 (30), -4.09 (60). Thin 12,309 fills, 60 perp-days, 7 dates:
-3.22, -3.41, -4.15. Thin is about 1 bps less bad, not positive. Perp x session (22 cells, in the .out file): all 22 are negative at
6 and 30 min; the best are aluminum thin (-0.50 at 6, -0.08 at 30, +0.61 at 60; 5 perp-days) and aluminum liquid (-0.13 at 6, 4 perp-days).

**By quoted-spread bucket** (bps of mid at the quote row):
| bucket | fills | perp-days | half spread captured | g6 | g30 | g60 | net one-way @30 |
|---|---|---|---|---|---|---|---|
| < 3 | 8,973 | 48 | 0.8 | -3.74 | -4.07 | -4.07 | -9.07 |
| 3-6 | 6,269 | 46 | 2.1 | -3.65 | -3.95 | -4.65 | -8.95 |
| 6-10 | 3,149 | 35 | 3.6 | -3.20 | -2.65 | -3.74 | -7.65 |
| > 10 | 233 | 10 | 14.3 | -1.19 | **+1.26** | +1.81 | **-3.74** |
The wide bucket is the least bad, as on 12-22 (it was +2.7 gross, +0.69 net of 2 bps, at 32 min on 122 overlapping fills), but gross is now +1.3 at 30 min, below the 5 bps fee, and negative at 2-16 min. Its fills
are diesel 161, HH gas 44, RBOB 14, aluminum 9, other 5.

## 3. Break-even and does any cell reach it
A one-way maker quote needs **gross >= 5.0 bps** (the fee), a round trip with maker exit at mid **>= 10.0**, with a taker exit about **17 + the exit half spread = 17.4-20 bps**.
I scanned every perp x session x spread-bucket cell (each also pooled over session and over bucket, plus all-perp), 7 horizons, 2 clocks: 1,774 cell-horizon-clock
combinations have >= 3 perp-days, covering 127 distinct cells (strongly overlapping: horizons and clocks are not independent).
- **Reaching 5 bps one-way (pooled or perp-day-weighted gross) with >= 3 perp-days: 5 distinct cells**, all with 4 perp-days: HH gas liquid / 3-6 bps (day-weighted 6.4-7.9 at 30 min but
  pooled only +1.2-1.5, se 4.8-5.6, t 1.1-1.6), diesel thin / > 10 (pooled +6.4, day-weighted 5.6-6.5, t 1.6-2.5), platinum thin / 6-10 (60 min, day-weighted 6.2-6.4, pooled 4.0-4.1, t 1.6-1.7),
  aluminum thin / 3-6 (10 min, day-weighted 4.8-5.1, pooled +0.8-0.9), and the all-perp liquid / > 10 combination (3 perp-days, 2 dates, pooled +5.9 at 30 min and negative at the other six horizons).
  The pooled and the day-weighted figures disagree in four of the five: a few good small days, i.e. noise. At 4 perp-days and standard errors of 2.6-6.7 bps none is distinguishable from 0, none from -4.
- **Reaching 10 bps (the maker round trip) with >= 3 perp-days: none.** The largest perp-day-weighted gross over all 1,774 combinations is **7.90 bps** (HH gas, liquid, 3-6 bps, 30 min, clock B, 4 perp-days, t 1.6). **Reaching the taker-exit threshold: none.**
- Expected false positives: with 1,774 overlapping looks and se of 3-6 bps, five cells hitting +5 against a pooled mean of about -3.6 is what chance does. This is a sign list, not a finding.
- Net one-way at the best cell that is at least 3 perp-days and has pooled gross over 5 (diesel thin / > 10, 114 fills at 30 min): +1.4 bps; by day (clock A, 30 min, 5 days): +22.3 (1 fill, 12-20), +6.3 (86 fills, 12-21), +5.1 (12), -3.2 (6), +14.0 (9). **76% of its fills (90 of 118) are one day, 12-21**, so it is one effective day, not four.

## 4. Round trip: maker vs taker, bps of notional, per perp (full-tape median open-row spread S; vs the mid at decision time)
Taker = 2 x 12 + S. Maker (both legs filled at mid) = 2 x 5 = 10, before any spread captured or adverse selection. Maker in / taker out = 17. Passive-entry saving vs a taker entry = 7 + S, **before** adverse selection and non-fills.
| perp | S median (p90) | taker RT | maker RT | mkr-in/tkr-out | entry saving 7+S | measured filled-entry cost, 5 - g30 | taker entry, 12 + S/2 |
|---|---|---|---|---|---|---|---|
| ALUMINUM | 7.90 (9.6) | 31.9 | 10 | 17 | 14.9 | 5.1 | 16.0 |
| HH GAS | 6.22 (9.4) | 30.2 | 10 | 17 | 13.2 | 10.1 | 15.1 |
| RBOB | 6.04 (8.9) | 30.0 | 10 | 17 | 13.0 | 7.7 | 15.0 |
| DIESEL | 5.33 (13.8) | 29.3 | 10 | 17 | 12.3 | 7.6 | 14.7 |
| BRENT | 4.53 (6.7) | 28.5 | 10 | 17 | 11.5 | 9.5 | 14.3 |
| PALLADIUM | 4.40 (6.6) | 28.4 | 10 | 17 | 11.4 | 9.4 | 14.2 |
| PLATINUM | 3.00 (5.0) | 27.0 | 10 | 17 | 10.0 | 9.6 | 13.5 |
| COPPER | 2.92 (4.7) | 26.9 | 10 | 17 | 9.9 | 7.2 | 13.5 |
| WTI | 2.45 (3.7) | 26.5 | 10 | 17 | 9.5 | 9.6 | 13.2 |
| SILVER | 1.90 (3.0) | 25.9 | 10 | 17 | 8.9 | 10.7 | 12.9 |
| GOLD | 0.83 (1.1) | 24.8 | 10 | 17 | 7.8 | 7.5 | 12.4 |
So a passive entry-and-exit costs 10 vs 24.8-31.9 bps taker (saving 15-22 bps) **on paper**. The measured version for filled quotes is 5 - g30 = 5.1-10.7 bps against 12.4-16.0 for a taker
entry: the saving shrinks to 2.3-10.8 bps (gold/silver/WTI/platinum smallest, 2.3-5.0 for gold, WTI, platinum, silver; aluminum largest, 10.8). And it only counts when the quote fills:
a static quote at the touch through-fills within 2 / 6 / 30 min in 24-45% / 42-64% / 71-82% of intervals (aluminum lowest, WTI highest). The unfilled 18-29% at 30 min are precisely the signals that ran away, which
this study cannot price. For a signal-driven bot that is the whole question, and the measurement is the 60-fill test MAKER-808 already named (below).

## Verdict logic and the pre-registered test
- Standalone: pooled gross is -3.6 (se 0.5 over 60 perp-days), the sign is the same on all 5 full days and 11 of 11 perps, the fee at 5 bps is 2.5x the old assumption. **Still rejected.** Even at 0 bps maker fee the pooled cell is negative.
- MAKER-808's other pending test is unchanged and still the right one for the other desks: a signal-driven perp entry posts passively with a time stop; kill if after 60 maker fills the mean markout 30 min after fill **minus 5 bps (not 2)** is below 0, or fewer than 30% of signals fill within the stop.
- **Pre-registered test for the one sign (diesel, thin hours, quoted spread > 10 bps), to be read only on tape stamped after 2026-12-25 09:25Z** with this script unchanged except a start-date filter: PASS only if (a) >= 10 perp-days of diesel with >= 5 through-fills each in that cell, no one perp-day holding more than 30% of the fills; (b) the perp-day-weighted
  gross markout at +30 min after the detection row (clock B) is >= 10 bps; (c) its one-sided cluster t over those perp-days is >= 2. Fail on any: close MAKER-808 for good. The existing sample (118 fills, one day carrying 76%) cannot count towards it.
  Requirement: someone must archive `perp_tape.json` daily, because the live file holds only 24 h and the `data` branch is squashed; otherwise this test cannot be run. I did not build or seat anything.

## Could not verify / limits
- The through-fill proxy is not a real fill model: no print data, no queue; the engine's actual fills use 50% of print size and `q_ahead`. Real post-only paper fills (`ctx.perp_quote`) do not exist in the ledger yet, so nothing here has been checked against one.
- The tape is 2-minute and one regime (5 days, a Christmas week, with 12-24 and 12-25 holiday-thin). Perps on the same day are correlated (crude four, precious four, industrial two); "perp-days" for pooled rows overstate independence, so the pooled se of 0.5 bps is a floor; the honest count for pooled rows is the 5 full UTC dates.
- The 5 bps maker fee is Engineering's tier-0 value (`config/fund.json`, "confirmed 2026-12-25 by Engineering"); I did not open a Kalshi fee page. A volume tier above 0 would lower it, and it is zero from $10M of 30-day volume (MAKER-808 review), which a paper desk is far from.
- The maker-exit-at-mid figure is an upper bound for the exit leg; a passive exit has its own adverse selection (not measured). The 18.7 h gap on 12-23/24 is missing for all perps.
- Session definition (13-21Z liquid) and spread buckets are mine, fixed before looking; thin-hours cells with < 5 fills per perp-day are dropped from perp-day counts.

## Files
`maker808_restate.py` (all numbers), `maker808_restate.out.txt`, `merge_tape.py`, `tape_merged_2026-12-25.json.gz`, `summary.json`.
