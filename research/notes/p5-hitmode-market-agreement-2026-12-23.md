# P5 hit mode: how far through the barrier must the perp go before the market prices the monthly touch as near-certain?

Author: quant, desk P5, 2026-12-23. Paper only. Read-only on `data/`; nothing written outside `research/`; no Kalshi tool of any kind was used (no connector call, no credentials).
Script: `research/backtests/p5-hitmode-market-agreement-2026-12-23.py` (stdlib + `scripts/backtest.py` `ledger_snaps` + the MAP and window helpers of `strategies/p5_path/p5_reflect_extremum_m3.py`; deterministic: two runs are byte-identical). Raw output: `research/backtests/p5-hitmode-market-agreement-2026-12-23.out.txt`.
Re-run: `PYTHONDONTWRITEBYTECODE=1 python3 research/backtests/p5-hitmode-market-agreement-2026-12-23.py > research/backtests/p5-hitmode-market-agreement-2026-12-23.out.txt`.

**What this is.** A measurement of the MARKET'S BELIEF: the YES bid and ask on each monthly running-high/low rung against how far through the barrier the matching PERP has already traded. **It is not settlement truth.** The Pyth one-minute series that settles these markets is not in the repo, and **nothing settles before 2026-12-31: no outcome, hit rate or edge is measured or claimed here.** A bid of 0.95 is a price, not evidence that Pyth touched.

## A. Headline (every number below is a line of the tables in section D, copied by a script)

Coverage (section 0): 177 frames, 12-19 23:36Z to 12-23 17:46Z (98 up to the earlier replay's last frame 12-22 01:23Z, 79 after it); 33 distinct monthly rungs; 2237 rung-frames, 1669 with a YES bid (the 568 without a bid are none of them through the barrier by hourly closes; only NatGas T3.8 is through by wick, +5.26%, output section 3). No-look-ahead is asserted per frame and rung, and tested by poisoning every non-visible candle and bar row (2237 poison checks passed).

Per underlying: the overshoot of the perp's hourly-close extreme (C) past the barrier, against the YES bid (output sections 2a and 2e; 2e keeps only bids of at least 5 contracts):

| underlying | rung-frames with C overshoot > 0 | of which bid >= 0.90 (any size / size >= 5) | smallest C overshoot with bid >= 0.90 (any / size >= 5) | largest C overshoot with bid < 0.90 (any / size >= 5) | what the market implies |
|---|---|---|---|---|---|
| WTI | 106 | 106 / 105 | +0.80% / +0.80% | -0.45% / -1.47% | agrees by about +0.8%; the data has no rung-frame between -0.45% and +0.80%, so the true threshold is bracketed, not located |
| Brent | 153 | 2 / 0 | +2.48% / none | +2.48% / +2.48% | not near-certain even at +2.48% (wick +2.93%); the two bids of 0.92 are below 5 contracts |
| Gold | 116 | 38 / 37 | -0.39% / +3.48% | +3.49% / +3.49% | at 0.4-1% (T3600) median bid 0.370 and 1 of 55 rung-frames >= 0.90; only T3750 (+3.48% to +4.73%) sits at 0.95, never above it |
| Silver | 0 | 0 | none | -1.24% | no rung-frame through by closes: nothing to read |
| Copper | 0 | 0 | none | -1.24% | no rung-frame through by closes: nothing to read |
| NatGas | 46 | 0 / 0 | none | +2.65% | market bid 0.020-0.070 at C +2.65% (wick +8.11%): it prices the perp's extreme as NOT a Pyth touch |

**What Pyth-vs-perp gap does the market imply?** (the market's belief only)
- **NatGas T3.7 (KXNATGASHIGHM-31DEC26-T3P7), 46 rung-frames 12-20 04:40Z to 12-21 03:53Z** (section 4a, every frame): the perp's hourly closes reached 3.798 (candle 12-11 14:00Z), +2.65% over 3.70; the window's hourly high is 4.000 (candle 12-14 00:00Z), +8.11%. The YES bid stayed 0.020 to 0.070 (median 0.060), ask median 0.140, last trade median 0.13, and never reached 0.90. To hold a bid that low the market must believe Pyth NATGAS never closed above 3.70, i.e. that the perp sat at least 2.65% above Pyth at its extreme hours. That is inside the 2.3% to 6.8% offsets measured on six settled 22:00Z days (`research/notes/p8-natgas-settle-offset-2026-12-22.md`) but it is a different hour (12-11 14:00Z) from any measured day, so I cannot say the two agree. Same perp, T3.8 rung (section 4b): C -0.05%, wick +5.26%, bid 0.030 on the 9 frames with a bid (47 of 56 frames have no bid).
- **Gold LOWM T3750 (KXGOLDLOWM-31DEC26-T3750), 46 rung-frames 12-21 16:08Z to 12-22 15:13Z** (section 4c, every frame): the perp's hourly closes were already 3.48% to 4.73% below 3750 (wick 3.86% to 4.84%), a touch 264 to 287 hours old by the first hourly close through it. The YES bid sits at 0.950 (200 contracts) or 0.790 (5 to 10 contracts), alternating frame to frame; no ask is posted; last trade 0.99. So the market prices the touch as near-certain at +3.5% or more, but **its bid never goes above 0.95 and flickers to 0.79** (9 of the 46 frames, bid size 5 to 10), so "near-certain" here is 0.95 on size.
- **Gold LOWM T3600** (section 4d): the perp's hourly closes first show as through 3600 at the 12-22 06:29Z frame (C +0.05%) and reached +0.76% by 14:11Z (low 3572.7, candle 12-22 13:00Z). Over the 55 rung-frames in the 0.4-1% bucket the median YES bid is 0.370 (range 0.350 to 0.920), with an ask of 0.99 on only 9 of them (output 1a), and the bid follows the live perp level, not the window extreme: 12-23 16:14Z bid 0.920 (size 2) with the perp at 3576.1, 17:46Z bid 0.350 (size 0.01) with the perp at 3609.2, while the extreme did not move (C 3572.7, +0.76%). The `p5-pyth-basis` daily-ladder fit gives a gold Pyth-minus-perp gap of +0.02% median (sd 0.04%), which cannot explain a 0.35 bid with the perp 0.76% through; I read it as thin quotes rather than a belief, but I cannot show that. This is the unexplained part. (One frame before the closes were through, 12-22 03:56Z, C -0.39% and wick -0.11%, had bid 0.910 / ask 0.960 on 3 contracts: the market was ahead of the perp's hourly closes there.)
- **WTI** (section 4f): WTI HIGHM T84's first hourly close through 84 (84.74, candle 12-22 14:00Z, +0.88%) became visible in the 15:13Z frame; the bid went 0.650 (14:42Z, C -0.45%) to 0.960 (15:13Z, size 2000) in that one frame. WTI LOWM T76 (hourly low 75.39, candle 12-15 17:00Z, +0.80%) was first listed on 12-22 13:40Z at bid 0.950 with the touch 262.7 hours old. For WTI the market agrees at an overshoot under 1%, one frame after the hourly close is visible (age C 1.2 hours at the 15:13Z frame).
- **Brent HIGHM T90** (sections 4e, 3): at C +0.01% on the first frame (12-19 23:36Z, touch age 224.6 hours) the bid was 0.610, ask 0.710, last 0.700; the 0-0.4% bucket holds 128 rung-frames over 2 rungs (T90, T92) with median bid 0.600, range 0.110 to 0.670 (output 1g). After the perp ran to 92.23 (candle 12-22 14:00Z, +2.48%, wick 92.64) the bid on T90 was 0.560 (12-23 05:32Z), 0.920 (16:14Z, size 2), 0.670 (17:46Z, size 1) with ask 0.990 (size 1), last trade 0.910 and vol24 1.0. For the market to hold 0.5 to 0.7 against a perp 2.48% through, it must put real weight on Pyth Brent having stayed under 90 while the perp closed at 92.23, i.e. a gap near or above 2.5%; the `p5-pyth-basis` note measured the Brent daily ladder 0.54% to 1.00% below the perp (median -0.73% within 26 h of close). I cannot tell a real disagreement from a thin quote with the data in the repo.

## B. What surprised me, and what I could not verify

1. **Quotes on already-through rungs follow the live perp level, not the window extreme** (Gold T3600: 0.920 at 16:14Z then 0.350 at 17:46Z on 12-23 with the extreme unchanged; Brent T90: 0.920 at 16:14Z then 0.670 at 17:16Z). The market does not treat "touched" as a one-way state until the overshoot is large and old.
2. **Bids on hit rungs are mostly tiny**: Gold's 0.4-1% bucket has median bid size 5.00 and only 28 of its 55 rung-frames have a bid of at least 5 contracts (1a, 1f); Brent's 2-4% bucket has median bid size 1.00 and 5 of 25 (1a, 1f); the through-the-barrier rungs of Gold T3750 and WTI show no ask on all or almost all frames (ask on 0 of 46 and 4 of 106 frames). I added the size column and the size >= 5 sensitivity after the first run showed this (not pre-declared); with it, Gold's >= 0.90 threshold moves from -0.39% to +3.48% and Brent has none.
3. **A pre-window candle matters**: the candle labelled 12-09 22:00Z ends 20 minutes before the window opens under the end label that section 0b supports (sd 3.5 to 23.3 bps against 19.7 to 55.7 bps for the start label across the six perps). Adding it to the wicks moves 127 Gold rung-frames to another overshoot bucket and no other underlying's (section 0). I use the end label, and wicks from candles with ts > window start.
4. **The candle cache ends at the 12-23 00:00Z candle** (fetched 12-23 00:26Z): for the 31 frames after 12-23 01:57Z, C and W are frozen. The CB series (closes plus the engine's 30-minute bar refs, sections 1e and 2c) fills the tail: it gives the same picture for Brent, Gold and NatGas, and for WTI it raises the largest overshoot with bid < 0.90 to +1.10% (T84, 12-22 14:42Z, bid 0.650): a 30-minute bar ref was already 1.10% through before the market bid it.
5. **Rungs drop out of the snapshots**: Brent T90 has 109 frames with a bid over a span of 177; NatGas T3.7 and Gold T3750 stop being listed after 12-21 03:53Z and 12-22 15:13Z. I cannot see why, so every statistic is conditional on a rung being listed.
6. **Not verifiable here**: any Pyth value (no Pyth series in the repo), the hour of the Pyth extreme, and whether the perp's wicks (NatGas 4.000, candle 12-14 00:00Z, Sunday 19:00 New York time) correspond to any Pyth print.

## C. Limits

- Market belief vs perp path only. Nothing settles before 2026-12-31. No edge, hit rate, P&L or outcome is claimed.
- Few independent observations: 33 rungs; the rungs through the barrier by closes are WTI 2, Brent 2 (T90, T92), Gold 2 (T3600, T3750), NatGas 1 (T3.7; T3.8 only by wick), Silver 0, Copper 0. Rung-frames are 30 minutes apart and highly autocorrelated; read the 'rungs' column, not the frame counts.
- Overshoot size, touch age and quote size are confounded (a deep overshoot is an old touch with a big resting bid). Section 2f shows the age split; it cannot untangle them.
- C (hourly closes) understates the Pyth one-minute path; W (hourly high/low) overstates it and includes 40 minutes before the window opens in its first candle; CB adds 30-minute bar refs. Bucket edges: overshoot exactly 0 falls in 0-0.4%.
- HIGHM and LOWM are pooled per underlying (section 1g gives the split by series).
- Candle visibility uses the earlier replay's rule (candle ts + 3600 <= frame ts), one hour more conservative than the end label needs; the candle cache is a single end-of-state file, so the live engine itself may not have held these candles at an early frame (they are closed public candles, but "visible to the market" is not "visible to the bot").
- Not pre-declared (added after the first run): the bid-size filter (1f, 2e), the age table (2f), the label check (0b), the window-edge sensitivities and the CB column.
- Frames are snapshots, not trades: a bid is a resting order of whatever size, a missing YES bid is not a zero bid, and the 568 no-bid rung-frames are excluded from every bid statistic.

## D. Tables (pasted unaltered from the output file by a script; section numbers are the output's)

script: research/backtests/p5-hitmode-market-agreement-2026-12-23.py (deterministic, stdlib + repo modules)

## 0. Coverage and checks

| item | value |
|---|---|
| frames | 177 |
| first frame | 12-19 23:36Z (ts 1797723380) |
| last frame | 12-23 17:46Z (ts 1798048008) |
| frames up to 12-22 01:23Z (the earlier replay's last) / after it | 98 / 79 |
| frames with >=1 monthly path rung with a YES bid | 177 |
| distinct monthly path rungs seen | 33 |
| rung-frames (any quote) | 2237 |
| rung-frames with a YES bid (used in every bid statistic) | 1669 |
| rung-frames with NO YES bid (excluded from bid statistics) | 568 |
| of those, with no ask either | 0 |
| window start instants seen (all rules texts) | 12-09 22:20Z |
| candle cache ts (fetch time) | 12-23 00:26Z ; last candle ts per perp: Brent 12-23 00:00Z, Copper 12-23 00:00Z, Gold 12-23 00:00Z, NatGas 12-23 00:00Z, Silver 12-23 00:00Z, WTI 12-23 00:00Z |
| 30-min bars per perp (first, last slot) | Brent 12-19 23:30Z..12-23 18:00Z, Copper 12-19 23:30Z..12-23 18:00Z, Gold 12-19 23:30Z..12-23 18:00Z, NatGas 12-19 23:30Z..12-23 18:00Z, Silver 12-19 23:30Z..12-23 18:00Z, WTI 12-19 23:30Z..12-23 18:00Z |
| frames where the candle cache is fresh (frame ts <= last candle ts in the cache + 2 h) | 146 (12-19 23:36Z .. 12-23 01:57Z); the remaining 31 frames have C and W frozen at the cache's end (12-23 00:00Z candle) |
| look-ahead asserts | per frame and rung: last candle ts + 3600 <= frame ts; extremes identical when every non-visible candle and bar row is replaced by +-1e12 (2237 poison checks passed); running extreme never moves backwards; frame times strictly increasing |
| units check | median |last visible candle close / frame perp ref - 1| over 1318 fresh rung-frames with a candle in the last 30 h = 0.1959% (max 2.9349%) |
| window-edge sensitivity | adding the straddling first candle's close (ts 12-09 22:00Z) changes the C extreme in 332 of 2237 rung-frames; it moves a rung-frame with a bid to another overshoot bucket in: none |
| window-edge sensitivity, wicks | adding the candle labelled 12-09 22:00Z changes the W extreme in 332 of 2237 rung-frames; it moves a rung-frame with a bid to another overshoot bucket in: Gold 127 |
| contract sizes used (cs) | Brent 0.01, Copper 1, Gold 0.001, NatGas 0.1, Silver 0.1, WTI 0.01 |

### 0b. Candle label check (which instant does a hourly candle's close belong to?)

sd of (candle close - 30-min bar ref) / price in bps over all candles with both bars; bar row slot s holds the value at s + 1800. End label (candle ts = close instant) pairs candle ts h with bar slot h - 1800; start label (close at h + 3600) pairs it with bar slot h + 1800. The smaller sd is the labelling the data supports; this script uses the end label for the window and the task's ts + 3600 <= frame ts for visibility (conservative under end label).

| perp | n | sd bps, end label (slot h-1800) | sd bps, start label (slot h+1800) |
|---|---|---|---|
| WTI | 47 | 8.4 | 41.5 |
| Brent | 47 | 7.0 | 40.1 |
| Gold | 73 | 3.5 | 19.7 |
| Silver | 73 | 8.4 | 40.2 |
| Copper | 49 | 4.3 | 22.9 |
| NatGas | 49 | 23.3 | 55.7 |

## 1. Overshoot buckets per underlying (HIGHM and LOWM pooled; overshoot > 0 = perp already through the barrier)

Rung-frames are 30 min apart and heavily autocorrelated within a rung: read the 'rungs' column as the independent-ish count.

### 1a. Extreme = hourly CLOSES (C), ALL frames

| underlying | overshoot bucket | rung-frames | rungs | median YES bid | YES bid min..max | median YES ask | frames with an ask | bid >= 0.90 | share >= 0.90 | median bid size | median last trade |
|---|---|---|---|---|---|---|---|---|---|---|---|
| WTI | <0 | 433 | 8 | 0.040 | 0.010..0.700 | 0.330 | 433 | 0 | 0% | 100.00 | 0.23 |
| WTI | 0-0.4% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |
| WTI | 0.4-1% | 106 | 2 | 0.970 | 0.950..0.990 | 0.980 | 4 | 106 | 100% | 200.00 | 0.98 |
| WTI | 1-2% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |
| WTI | 2-4% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |
| WTI | >=4% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |
| Brent | <0 | 151 | 3 | 0.430 | 0.030..0.560 | 0.530 | 151 | 0 | 0% | 100.00 | 0.52 |
| Brent | 0-0.4% | 128 | 2 | 0.600 | 0.110..0.670 | 0.720 | 127 | 0 | 0% | 16.00 | 0.70 |
| Brent | 0.4-1% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |
| Brent | 1-2% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |
| Brent | 2-4% | 25 | 1 | 0.510 | 0.110..0.920 | 0.990 | 25 | 2 | 8% | 1.00 | 0.91 |
| Brent | >=4% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |
| Gold | <0 | 434 | 7 | 0.160 | 0.010..0.910 | 0.260 | 430 | 1 | 0% | 200.00 | 0.20 |
| Gold | 0-0.4% | 15 | 1 | 0.620 | 0.350..0.850 | 0.990 | 14 | 0 | 0% | 10.00 | 0.87 |
| Gold | 0.4-1% | 55 | 1 | 0.370 | 0.350..0.920 | 0.990 | 9 | 1 | 2% | 5.00 | 0.99 |
| Gold | 1-2% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |
| Gold | 2-4% | 28 | 1 | 0.950 | 0.790..0.950 | - | 0 | 19 | 68% | 200.00 | 0.99 |
| Gold | >=4% | 18 | 1 | 0.950 | 0.950..0.950 | - | 0 | 18 | 100% | 200.00 | 0.99 |
| Silver | <0 | 13 | 2 | 0.390 | 0.020..0.530 | 0.490 | 13 | 0 | 0% | 200.00 | 0.49 |
| Silver | 0-0.4% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |
| Silver | 0.4-1% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |
| Silver | 1-2% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |
| Silver | 2-4% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |
| Silver | >=4% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |
| Copper | <0 | 127 | 2 | 0.040 | 0.010..0.280 | 0.140 | 127 | 0 | 0% | 200.00 | 0.11 |
| Copper | 0-0.4% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |
| Copper | 0.4-1% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |
| Copper | 1-2% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |
| Copper | 2-4% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |
| Copper | >=4% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |
| NatGas | <0 | 90 | 2 | 0.140 | 0.030..0.150 | 0.240 | 90 | 0 | 0% | 100.00 | 0.20 |
| NatGas | 0-0.4% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |
| NatGas | 0.4-1% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |
| NatGas | 1-2% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |
| NatGas | 2-4% | 46 | 1 | 0.060 | 0.020..0.070 | 0.140 | 46 | 0 | 0% | 14.00 | 0.13 |
| NatGas | >=4% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |

### 1b. Extreme = hourly HIGH/LOW (W, upper bound), ALL frames

| underlying | overshoot bucket | rung-frames | rungs | median YES bid | YES bid min..max | median YES ask | frames with an ask | bid >= 0.90 | share >= 0.90 | median bid size | median last trade |
|---|---|---|---|---|---|---|---|---|---|---|---|
| WTI | <0 | 433 | 8 | 0.040 | 0.010..0.700 | 0.330 | 433 | 0 | 0% | 100.00 | 0.23 |
| WTI | 0-0.4% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |
| WTI | 0.4-1% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |
| WTI | 1-2% | 106 | 2 | 0.970 | 0.950..0.990 | 0.980 | 4 | 106 | 100% | 200.00 | 0.98 |
| WTI | 2-4% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |
| WTI | >=4% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |
| Brent | <0 | 151 | 3 | 0.430 | 0.030..0.560 | 0.530 | 151 | 0 | 0% | 100.00 | 0.52 |
| Brent | 0-0.4% | 84 | 1 | 0.610 | 0.590..0.670 | 0.700 | 84 | 0 | 0% | 100.00 | 0.70 |
| Brent | 0.4-1% | 44 | 1 | 0.280 | 0.110..0.420 | 0.960 | 43 | 0 | 0% | 15.50 | 0.59 |
| Brent | 1-2% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |
| Brent | 2-4% | 25 | 1 | 0.510 | 0.110..0.920 | 0.990 | 25 | 2 | 8% | 1.00 | 0.91 |
| Brent | >=4% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |
| Gold | <0 | 434 | 7 | 0.160 | 0.010..0.910 | 0.260 | 430 | 1 | 0% | 200.00 | 0.20 |
| Gold | 0-0.4% | 11 | 1 | 0.500 | 0.350..0.850 | 0.990 | 10 | 0 | 0% | 10.00 | 0.87 |
| Gold | 0.4-1% | 59 | 1 | 0.400 | 0.350..0.920 | 0.990 | 13 | 1 | 2% | 5.81 | 0.99 |
| Gold | 1-2% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |
| Gold | 2-4% | 28 | 1 | 0.950 | 0.790..0.950 | - | 0 | 19 | 68% | 200.00 | 0.99 |
| Gold | >=4% | 18 | 1 | 0.950 | 0.950..0.950 | - | 0 | 18 | 100% | 200.00 | 0.99 |
| Silver | <0 | 6 | 1 | 0.065 | 0.020..0.090 | 0.160 | 6 | 0 | 0% | 162.50 | 0.15 |
| Silver | 0-0.4% | 7 | 1 | 0.410 | 0.390..0.530 | 0.510 | 7 | 0 | 0% | 200.00 | 0.49 |
| Silver | 0.4-1% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |
| Silver | 1-2% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |
| Silver | 2-4% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |
| Silver | >=4% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |
| Copper | <0 | 127 | 2 | 0.040 | 0.010..0.280 | 0.140 | 127 | 0 | 0% | 200.00 | 0.11 |
| Copper | 0-0.4% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |
| Copper | 0.4-1% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |
| Copper | 1-2% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |
| Copper | 2-4% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |
| Copper | >=4% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |
| NatGas | <0 | 81 | 1 | 0.140 | 0.030..0.150 | 0.240 | 81 | 0 | 0% | 100.00 | 0.20 |
| NatGas | 0-0.4% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |
| NatGas | 0.4-1% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |
| NatGas | 1-2% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |
| NatGas | 2-4% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |
| NatGas | >=4% | 55 | 2 | 0.050 | 0.020..0.070 | 0.140 | 55 | 0 | 0% | 10.00 | 0.13 |

### 1c. Extreme = hourly CLOSES (C), frames with a fresh candle cache only (1286 rung-frames)

| underlying | overshoot bucket | rung-frames | rungs | median YES bid | YES bid min..max | median YES ask | frames with an ask | bid >= 0.90 | share >= 0.90 | median bid size | median last trade |
|---|---|---|---|---|---|---|---|---|---|---|---|
| WTI | <0 | 328 | 7 | 0.040 | 0.010..0.700 | 0.370 | 328 | 0 | 0% | 50.00 | 0.31 |
| WTI | 0-0.4% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |
| WTI | 0.4-1% | 47 | 2 | 0.960 | 0.950..0.980 | 0.980 | 4 | 47 | 100% | 555.00 | 0.98 |
| WTI | 1-2% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |
| WTI | 2-4% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |
| WTI | >=4% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |
| Brent | <0 | 129 | 3 | 0.440 | 0.030..0.560 | 0.530 | 129 | 0 | 0% | 19.00 | 0.52 |
| Brent | 0-0.4% | 106 | 2 | 0.610 | 0.250..0.670 | 0.710 | 106 | 0 | 0% | 17.50 | 0.70 |
| Brent | 0.4-1% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |
| Brent | 1-2% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |
| Brent | 2-4% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |
| Brent | >=4% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |
| Gold | <0 | 352 | 6 | 0.190 | 0.010..0.910 | 0.290 | 348 | 1 | 0% | 200.00 | 0.26 |
| Gold | 0-0.4% | 15 | 1 | 0.620 | 0.350..0.850 | 0.990 | 14 | 0 | 0% | 10.00 | 0.87 |
| Gold | 0.4-1% | 24 | 1 | 0.370 | 0.350..0.570 | 0.990 | 1 | 0 | 0% | 6.01 | 0.99 |
| Gold | 1-2% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |
| Gold | 2-4% | 28 | 1 | 0.950 | 0.790..0.950 | - | 0 | 19 | 68% | 200.00 | 0.99 |
| Gold | >=4% | 18 | 1 | 0.950 | 0.950..0.950 | - | 0 | 18 | 100% | 200.00 | 0.99 |
| Silver | <0 | 7 | 1 | 0.410 | 0.390..0.530 | 0.510 | 7 | 0 | 0% | 200.00 | 0.49 |
| Silver | 0-0.4% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |
| Silver | 0.4-1% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |
| Silver | 1-2% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |
| Silver | 2-4% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |
| Silver | >=4% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |
| Copper | <0 | 127 | 2 | 0.040 | 0.010..0.280 | 0.140 | 127 | 0 | 0% | 200.00 | 0.11 |
| Copper | 0-0.4% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |
| Copper | 0.4-1% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |
| Copper | 1-2% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |
| Copper | 2-4% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |
| Copper | >=4% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |
| NatGas | <0 | 59 | 2 | 0.150 | 0.030..0.150 | 0.250 | 59 | 0 | 0% | 100.00 | 0.20 |
| NatGas | 0-0.4% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |
| NatGas | 0.4-1% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |
| NatGas | 1-2% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |
| NatGas | 2-4% | 46 | 1 | 0.060 | 0.020..0.070 | 0.140 | 46 | 0 | 0% | 14.00 | 0.13 |
| NatGas | >=4% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |

### 1d. Extreme = hourly HIGH/LOW (W), frames with a fresh candle cache only

| underlying | overshoot bucket | rung-frames | rungs | median YES bid | YES bid min..max | median YES ask | frames with an ask | bid >= 0.90 | share >= 0.90 | median bid size | median last trade |
|---|---|---|---|---|---|---|---|---|---|---|---|
| WTI | <0 | 328 | 7 | 0.040 | 0.010..0.700 | 0.370 | 328 | 0 | 0% | 50.00 | 0.31 |
| WTI | 0-0.4% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |
| WTI | 0.4-1% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |
| WTI | 1-2% | 47 | 2 | 0.960 | 0.950..0.980 | 0.980 | 4 | 47 | 100% | 555.00 | 0.98 |
| WTI | 2-4% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |
| WTI | >=4% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |
| Brent | <0 | 129 | 3 | 0.440 | 0.030..0.560 | 0.530 | 129 | 0 | 0% | 19.00 | 0.52 |
| Brent | 0-0.4% | 84 | 1 | 0.610 | 0.590..0.670 | 0.700 | 84 | 0 | 0% | 100.00 | 0.70 |
| Brent | 0.4-1% | 22 | 1 | 0.300 | 0.250..0.420 | 0.960 | 22 | 0 | 0% | 16.00 | 0.59 |
| Brent | 1-2% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |
| Brent | 2-4% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |
| Brent | >=4% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |
| Gold | <0 | 352 | 6 | 0.190 | 0.010..0.910 | 0.290 | 348 | 1 | 0% | 200.00 | 0.26 |
| Gold | 0-0.4% | 11 | 1 | 0.500 | 0.350..0.850 | 0.990 | 10 | 0 | 0% | 10.00 | 0.87 |
| Gold | 0.4-1% | 28 | 1 | 0.420 | 0.350..0.840 | 0.990 | 5 | 0 | 0% | 6.01 | 0.99 |
| Gold | 1-2% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |
| Gold | 2-4% | 28 | 1 | 0.950 | 0.790..0.950 | - | 0 | 19 | 68% | 200.00 | 0.99 |
| Gold | >=4% | 18 | 1 | 0.950 | 0.950..0.950 | - | 0 | 18 | 100% | 200.00 | 0.99 |
| Silver | <0 | 0 | 0 | - | - | - | 0 | 0 | - | - | - |
| Silver | 0-0.4% | 7 | 1 | 0.410 | 0.390..0.530 | 0.510 | 7 | 0 | 0% | 200.00 | 0.49 |
| Silver | 0.4-1% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |
| Silver | 1-2% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |
| Silver | 2-4% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |
| Silver | >=4% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |
| Copper | <0 | 127 | 2 | 0.040 | 0.010..0.280 | 0.140 | 127 | 0 | 0% | 200.00 | 0.11 |
| Copper | 0-0.4% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |
| Copper | 0.4-1% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |
| Copper | 1-2% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |
| Copper | 2-4% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |
| Copper | >=4% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |
| NatGas | <0 | 50 | 1 | 0.150 | 0.110..0.150 | 0.250 | 50 | 0 | 0% | 100.00 | 0.20 |
| NatGas | 0-0.4% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |
| NatGas | 0.4-1% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |
| NatGas | 1-2% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |
| NatGas | 2-4% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |
| NatGas | >=4% | 55 | 2 | 0.050 | 0.020..0.070 | 0.140 | 55 | 0 | 0% | 10.00 | 0.13 |

### 1e. Extreme = hourly closes + 30-min bar refs (CB, supplementary, covers the tail after the candle cache), ALL frames

| underlying | overshoot bucket | rung-frames | rungs | median YES bid | YES bid min..max | median YES ask | frames with an ask | bid >= 0.90 | share >= 0.90 | median bid size | median last trade |
|---|---|---|---|---|---|---|---|---|---|---|---|
| WTI | <0 | 430 | 8 | 0.040 | 0.010..0.700 | 0.325 | 430 | 0 | 0% | 100.00 | 0.23 |
| WTI | 0-0.4% | 1 | 1 | 0.550 | 0.550..0.550 | 0.980 | 1 | 0 | 0% | 779.38 | 0.95 |
| WTI | 0.4-1% | 53 | 1 | 0.960 | 0.950..0.970 | 0.990 | 2 | 53 | 100% | 555.00 | 0.99 |
| WTI | 1-2% | 55 | 1 | 0.980 | 0.650..0.990 | 0.970 | 4 | 53 | 96% | 130.00 | 0.98 |
| WTI | 2-4% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |
| WTI | >=4% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |
| Brent | <0 | 149 | 3 | 0.430 | 0.030..0.560 | 0.530 | 149 | 0 | 0% | 100.00 | 0.52 |
| Brent | 0-0.4% | 84 | 1 | 0.610 | 0.590..0.670 | 0.700 | 84 | 0 | 0% | 100.00 | 0.70 |
| Brent | 0.4-1% | 46 | 1 | 0.280 | 0.110..0.420 | 0.960 | 45 | 0 | 0% | 15.50 | 0.59 |
| Brent | 1-2% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |
| Brent | 2-4% | 25 | 1 | 0.510 | 0.110..0.920 | 0.990 | 25 | 2 | 8% | 1.00 | 0.91 |
| Brent | >=4% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |
| Gold | <0 | 431 | 7 | 0.160 | 0.010..0.910 | 0.260 | 430 | 1 | 0% | 200.00 | 0.19 |
| Gold | 0-0.4% | 16 | 1 | 0.485 | 0.350..0.850 | 0.990 | 12 | 0 | 0% | 8.00 | 0.87 |
| Gold | 0.4-1% | 57 | 1 | 0.390 | 0.350..0.920 | 0.990 | 11 | 1 | 2% | 6.00 | 0.99 |
| Gold | 1-2% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |
| Gold | 2-4% | 25 | 1 | 0.950 | 0.790..0.950 | - | 0 | 16 | 64% | 200.00 | 0.99 |
| Gold | >=4% | 21 | 1 | 0.950 | 0.950..0.950 | - | 0 | 21 | 100% | 200.00 | 0.99 |
| Silver | <0 | 13 | 2 | 0.390 | 0.020..0.530 | 0.490 | 13 | 0 | 0% | 200.00 | 0.49 |
| Silver | 0-0.4% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |
| Silver | 0.4-1% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |
| Silver | 1-2% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |
| Silver | 2-4% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |
| Silver | >=4% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |
| Copper | <0 | 127 | 2 | 0.040 | 0.010..0.280 | 0.140 | 127 | 0 | 0% | 200.00 | 0.11 |
| Copper | 0-0.4% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |
| Copper | 0.4-1% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |
| Copper | 1-2% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |
| Copper | 2-4% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |
| Copper | >=4% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |
| NatGas | <0 | 90 | 2 | 0.140 | 0.030..0.150 | 0.240 | 90 | 0 | 0% | 100.00 | 0.20 |
| NatGas | 0-0.4% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |
| NatGas | 0.4-1% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |
| NatGas | 1-2% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |
| NatGas | 2-4% | 46 | 1 | 0.060 | 0.020..0.070 | 0.140 | 46 | 0 | 0% | 14.00 | 0.13 |
| NatGas | >=4% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |

### 1f. Extreme = hourly CLOSES (C), ALL frames, only rung-frames whose YES bid size is >= 5 contracts (sensitivity: one-lot bids removed; 1356 of 1669 rung-frames kept)

| underlying | overshoot bucket | rung-frames | rungs | median YES bid | YES bid min..max | median YES ask | frames with an ask | bid >= 0.90 | share >= 0.90 | median bid size | median last trade |
|---|---|---|---|---|---|---|---|---|---|---|---|
| WTI | <0 | 345 | 6 | 0.040 | 0.010..0.700 | 0.350 | 345 | 0 | 0% | 200.00 | 0.23 |
| WTI | 0-0.4% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |
| WTI | 0.4-1% | 105 | 2 | 0.970 | 0.950..0.990 | 0.980 | 4 | 105 | 100% | 200.00 | 0.98 |
| WTI | 1-2% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |
| WTI | 2-4% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |
| WTI | >=4% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |
| Brent | <0 | 97 | 3 | 0.440 | 0.030..0.560 | 0.530 | 97 | 0 | 0% | 102.00 | 0.63 |
| Brent | 0-0.4% | 114 | 2 | 0.600 | 0.120..0.670 | 0.720 | 114 | 0 | 0% | 18.00 | 0.70 |
| Brent | 0.4-1% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |
| Brent | 1-2% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |
| Brent | 2-4% | 5 | 1 | 0.560 | 0.110..0.570 | 0.990 | 5 | 0 | 0% | 100.00 | 0.91 |
| Brent | >=4% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |
| Gold | <0 | 352 | 5 | 0.170 | 0.060..0.870 | 0.270 | 351 | 0 | 0% | 200.00 | 0.21 |
| Gold | 0-0.4% | 11 | 1 | 0.620 | 0.400..0.850 | 0.990 | 10 | 0 | 0% | 11.00 | 0.87 |
| Gold | 0.4-1% | 28 | 1 | 0.430 | 0.350..0.850 | 0.990 | 3 | 0 | 0% | 14.00 | 0.99 |
| Gold | 1-2% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |
| Gold | 2-4% | 28 | 1 | 0.950 | 0.790..0.950 | - | 0 | 19 | 68% | 200.00 | 0.99 |
| Gold | >=4% | 18 | 1 | 0.950 | 0.950..0.950 | - | 0 | 18 | 100% | 200.00 | 0.99 |
| Silver | <0 | 13 | 2 | 0.390 | 0.020..0.530 | 0.490 | 13 | 0 | 0% | 200.00 | 0.49 |
| Silver | 0-0.4% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |
| Silver | 0.4-1% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |
| Silver | 1-2% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |
| Silver | 2-4% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |
| Silver | >=4% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |
| Copper | <0 | 127 | 2 | 0.040 | 0.010..0.280 | 0.140 | 127 | 0 | 0% | 200.00 | 0.11 |
| Copper | 0-0.4% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |
| Copper | 0.4-1% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |
| Copper | 1-2% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |
| Copper | 2-4% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |
| Copper | >=4% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |
| NatGas | <0 | 81 | 1 | 0.140 | 0.030..0.150 | 0.240 | 81 | 0 | 0% | 100.00 | 0.20 |
| NatGas | 0-0.4% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |
| NatGas | 0.4-1% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |
| NatGas | 1-2% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |
| NatGas | 2-4% | 32 | 1 | 0.050 | 0.020..0.070 | 0.140 | 32 | 0 | 0% | 100.00 | 0.13 |
| NatGas | >=4% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |

### 1g. Same as 1a (closes, all frames), split by series (HIGHM vs LOWM)

| series | overshoot bucket | rung-frames | rungs | median YES bid | YES bid min..max | median YES ask | frames with an ask | bid >= 0.90 | share >= 0.90 | median bid size | median last trade |
|---|---|---|---|---|---|---|---|---|---|---|---|
| KXBRENTHIGHM | <0 | 104 | 2 | 0.450 | 0.180..0.560 | 0.530 | 104 | 0 | 0% | 100.00 | 0.63 |
| KXBRENTHIGHM | 0-0.4% | 128 | 2 | 0.600 | 0.110..0.670 | 0.720 | 127 | 0 | 0% | 16.00 | 0.70 |
| KXBRENTHIGHM | 0.4-1% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |
| KXBRENTHIGHM | 1-2% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |
| KXBRENTHIGHM | 2-4% | 25 | 1 | 0.510 | 0.110..0.920 | 0.990 | 25 | 2 | 8% | 1.00 | 0.91 |
| KXBRENTHIGHM | >=4% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |
| KXBRENTLOWM | <0 | 47 | 1 | 0.100 | 0.030..0.130 | 0.180 | 47 | 0 | 0% | 2.00 | 0.18 |
| KXBRENTLOWM | 0-0.4% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |
| KXBRENTLOWM | 0.4-1% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |
| KXBRENTLOWM | 1-2% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |
| KXBRENTLOWM | 2-4% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |
| KXBRENTLOWM | >=4% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |
| KXCOPPERLOWM | <0 | 127 | 2 | 0.040 | 0.010..0.280 | 0.140 | 127 | 0 | 0% | 200.00 | 0.11 |
| KXCOPPERLOWM | 0-0.4% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |
| KXCOPPERLOWM | 0.4-1% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |
| KXCOPPERLOWM | 1-2% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |
| KXCOPPERLOWM | 2-4% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |
| KXCOPPERLOWM | >=4% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |
| KXGOLDHIGHM | <0 | 235 | 3 | 0.170 | 0.010..0.260 | 0.270 | 235 | 0 | 0% | 200.00 | 0.21 |
| KXGOLDHIGHM | 0-0.4% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |
| KXGOLDHIGHM | 0.4-1% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |
| KXGOLDHIGHM | 1-2% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |
| KXGOLDHIGHM | 2-4% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |
| KXGOLDHIGHM | >=4% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |
| KXGOLDLOWM | <0 | 199 | 4 | 0.130 | 0.010..0.910 | 0.230 | 195 | 1 | 1% | 100.00 | 0.19 |
| KXGOLDLOWM | 0-0.4% | 15 | 1 | 0.620 | 0.350..0.850 | 0.990 | 14 | 0 | 0% | 10.00 | 0.87 |
| KXGOLDLOWM | 0.4-1% | 55 | 1 | 0.370 | 0.350..0.920 | 0.990 | 9 | 1 | 2% | 5.00 | 0.99 |
| KXGOLDLOWM | 1-2% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |
| KXGOLDLOWM | 2-4% | 28 | 1 | 0.950 | 0.790..0.950 | - | 0 | 19 | 68% | 200.00 | 0.99 |
| KXGOLDLOWM | >=4% | 18 | 1 | 0.950 | 0.950..0.950 | - | 0 | 18 | 100% | 200.00 | 0.99 |
| KXNATGASHIGHM | <0 | 9 | 1 | 0.030 | 0.030..0.030 | 0.120 | 9 | 0 | 0% | 3.00 | 0.09 |
| KXNATGASHIGHM | 0-0.4% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |
| KXNATGASHIGHM | 0.4-1% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |
| KXNATGASHIGHM | 1-2% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |
| KXNATGASHIGHM | 2-4% | 46 | 1 | 0.060 | 0.020..0.070 | 0.140 | 46 | 0 | 0% | 14.00 | 0.13 |
| KXNATGASHIGHM | >=4% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |
| KXNATGASLOWM | <0 | 81 | 1 | 0.140 | 0.030..0.150 | 0.240 | 81 | 0 | 0% | 100.00 | 0.20 |
| KXNATGASLOWM | 0-0.4% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |
| KXNATGASLOWM | 0.4-1% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |
| KXNATGASLOWM | 1-2% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |
| KXNATGASLOWM | 2-4% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |
| KXNATGASLOWM | >=4% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |
| KXSILVERLOWM | <0 | 13 | 2 | 0.390 | 0.020..0.530 | 0.490 | 13 | 0 | 0% | 200.00 | 0.49 |
| KXSILVERLOWM | 0-0.4% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |
| KXSILVERLOWM | 0.4-1% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |
| KXSILVERLOWM | 1-2% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |
| KXSILVERLOWM | 2-4% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |
| KXSILVERLOWM | >=4% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |
| KXWTIHIGHM | <0 | 409 | 6 | 0.040 | 0.010..0.700 | 0.370 | 409 | 0 | 0% | 100.00 | 0.23 |
| KXWTIHIGHM | 0-0.4% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |
| KXWTIHIGHM | 0.4-1% | 53 | 1 | 0.980 | 0.960..0.990 | 0.970 | 2 | 53 | 100% | 130.00 | 0.98 |
| KXWTIHIGHM | 1-2% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |
| KXWTIHIGHM | 2-4% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |
| KXWTIHIGHM | >=4% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |
| KXWTILOWM | <0 | 24 | 2 | 0.010 | 0.010..0.010 | 0.060 | 24 | 0 | 0% | 6.00 | 0.04 |
| KXWTILOWM | 0-0.4% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |
| KXWTILOWM | 0.4-1% | 53 | 1 | 0.960 | 0.950..0.970 | 0.990 | 2 | 53 | 100% | 555.00 | 0.99 |
| KXWTILOWM | 1-2% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |
| KXWTILOWM | 2-4% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |
| KXWTILOWM | >=4% | 0 | 0 | - | - | - | 0 | 0 | - | - | - |

## 2. How much overshoot before the market bids >= 0.90? (per underlying; rung-frames with a YES bid)

'max overshoot with bid < 0.90' = the farthest through the barrier the perp had gone while the market still bid < 0.90 (market not convinced); 'min overshoot with bid >= 0.90' = the smallest overshoot at which the market already bid >= 0.90. If the first exceeds the second the market is not a function of this overshoot alone (different rungs, Pyth-vs-perp basis that moves, thin books, the perp wick vs a Pyth close).

### 2a. C closes, all frames

| underlying | rung-frames with overshoot > 0 | of which bid >= 0.90 | min overshoot with bid >= 0.90 | median overshoot with bid >= 0.90 | max overshoot with bid < 0.90 (rung, frame) | bid at that frame | rung-frames with overshoot >= max-below (all bid >= 0.90?) |
|---|---|---|---|---|---|---|---|
| WTI | 106 | 106 | +0.80% | +0.84% | -0.45% (T84 WTIHIGHM, 12-22 14:42Z) | 0.650 | 106 of 108 |
| Brent | 153 | 2 | +2.48% | +2.48% | +2.48% (T90 BRENTHIGHM, 12-23 17:46Z) | 0.670 | 2 of 25 |
| Gold | 116 | 38 | -0.39% | +3.68% | +3.49% (T3750 GOLDLOWM, 12-21 23:20Z) | 0.790 | 36 of 38 |
| Silver | 0 | 0 | - | - | -1.24% (T41 SILVERLOWM, 12-21 02:51Z) | 0.530 | 0 of 7 |
| Copper | 0 | 0 | - | - | -1.24% (T5P2 COPPERLOWM, 12-21 03:22Z) | 0.020 | 0 of 47 |
| NatGas | 46 | 0 | - | - | +2.65% (T3P7 NATGASHIGHM, 12-21 03:53Z) | 0.030 | 0 of 46 |

### 2b. W high/low, all frames

| underlying | rung-frames with overshoot > 0 | of which bid >= 0.90 | min overshoot with bid >= 0.90 | median overshoot with bid >= 0.90 | max overshoot with bid < 0.90 (rung, frame) | bid at that frame | rung-frames with overshoot >= max-below (all bid >= 0.90?) |
|---|---|---|---|---|---|---|---|
| WTI | 106 | 106 | +1.11% | +1.17% | -0.45% (T84 WTIHIGHM, 12-22 14:42Z) | 0.650 | 106 of 108 |
| Brent | 153 | 2 | +2.93% | +2.93% | +2.93% (T90 BRENTHIGHM, 12-23 17:46Z) | 0.670 | 2 of 25 |
| Gold | 116 | 38 | -0.11% | +3.90% | +3.86% (T3750 GOLDLOWM, 12-21 23:20Z) | 0.790 | 37 of 46 |
| Silver | 7 | 0 | - | - | +0.32% (T41 SILVERLOWM, 12-21 02:51Z) | 0.530 | 0 of 7 |
| Copper | 0 | 0 | - | - | -0.96% (T5P2 COPPERLOWM, 12-21 03:22Z) | 0.020 | 0 of 47 |
| NatGas | 55 | 0 | - | - | +8.11% (T3P7 NATGASHIGHM, 12-21 03:53Z) | 0.030 | 0 of 46 |

### 2c. CB closes+bars, all frames

| underlying | rung-frames with overshoot > 0 | of which bid >= 0.90 | min overshoot with bid >= 0.90 | median overshoot with bid >= 0.90 | max overshoot with bid < 0.90 (rung, frame) | bid at that frame | rung-frames with overshoot >= max-below (all bid >= 0.90?) |
|---|---|---|---|---|---|---|---|
| WTI | 109 | 106 | +0.80% | +0.95% | +1.10% (T84 WTIHIGHM, 12-22 14:42Z) | 0.650 | 53 of 55 |
| Brent | 155 | 2 | +2.66% | +2.66% | +2.66% (T90 BRENTHIGHM, 12-23 17:46Z) | 0.670 | 2 of 25 |
| Gold | 119 | 38 | -0.21% | +4.10% | +3.62% (T3750 GOLDLOWM, 12-21 23:20Z) | 0.790 | 35 of 37 |
| Silver | 0 | 0 | - | - | -1.24% (T41 SILVERLOWM, 12-21 02:51Z) | 0.530 | 0 of 7 |
| Copper | 0 | 0 | - | - | -1.24% (T5P2 COPPERLOWM, 12-21 03:22Z) | 0.020 | 0 of 47 |
| NatGas | 46 | 0 | - | - | +2.65% (T3P7 NATGASHIGHM, 12-21 03:53Z) | 0.030 | 0 of 46 |

### 2d. C closes, fresh candle-cache frames only

| underlying | rung-frames with overshoot > 0 | of which bid >= 0.90 | min overshoot with bid >= 0.90 | median overshoot with bid >= 0.90 | max overshoot with bid < 0.90 (rung, frame) | bid at that frame | rung-frames with overshoot >= max-below (all bid >= 0.90?) |
|---|---|---|---|---|---|---|---|
| WTI | 47 | 47 | +0.80% | +0.80% | -0.45% (T84 WTIHIGHM, 12-22 14:42Z) | 0.650 | 47 of 49 |
| Brent | 106 | 0 | - | - | +0.25% (T92 BRENTHIGHM, 12-23 01:57Z) | 0.300 | 0 of 22 |
| Gold | 85 | 37 | -0.39% | +3.68% | +3.49% (T3750 GOLDLOWM, 12-21 23:20Z) | 0.790 | 36 of 38 |
| Silver | 0 | 0 | - | - | -1.24% (T41 SILVERLOWM, 12-21 02:51Z) | 0.530 | 0 of 7 |
| Copper | 0 | 0 | - | - | -1.24% (T5P2 COPPERLOWM, 12-21 03:22Z) | 0.020 | 0 of 47 |
| NatGas | 46 | 0 | - | - | +2.65% (T3P7 NATGASHIGHM, 12-21 03:53Z) | 0.030 | 0 of 46 |

### 2e. C closes, all frames, bid size >= 5 only

| underlying | rung-frames with overshoot > 0 | of which bid >= 0.90 | min overshoot with bid >= 0.90 | median overshoot with bid >= 0.90 | max overshoot with bid < 0.90 (rung, frame) | bid at that frame | rung-frames with overshoot >= max-below (all bid >= 0.90?) |
|---|---|---|---|---|---|---|---|
| WTI | 105 | 105 | +0.80% | +0.88% | -1.47% (T86 WTIHIGHM, 12-23 17:46Z) | 0.190 | 105 of 156 |
| Brent | 119 | 0 | - | - | +2.48% (T90 BRENTHIGHM, 12-23 15:12Z) | 0.110 | 0 of 5 |
| Gold | 85 | 37 | +3.48% | +3.68% | +3.49% (T3750 GOLDLOWM, 12-21 23:20Z) | 0.790 | 36 of 38 |
| Silver | 0 | 0 | - | - | -1.24% (T41 SILVERLOWM, 12-21 02:51Z) | 0.530 | 0 of 7 |
| Copper | 0 | 0 | - | - | -1.24% (T5P2 COPPERLOWM, 12-21 03:22Z) | 0.020 | 0 of 47 |
| NatGas | 32 | 0 | - | - | +2.65% (T3P7 NATGASHIGHM, 12-21 03:53Z) | 0.030 | 0 of 32 |

### 2f. Age of the touch: rung-frames with C overshoot > 0, by hours since the first visible hourly close through the barrier (age C)

Overshoot size and age are confounded (a deep overshoot is usually an old touch). A bid >= 0.90 with a small age is the market agreeing fast; low bids at large age is the market disagreeing with the perp for good.

| underlying | age bucket | rung-frames | rungs | median overshoot C | median YES bid | YES bid min..max | bid >= 0.90 | share >= 0.90 | median bid size |
|---|---|---|---|---|---|---|---|---|---|
| WTI | <6h | 10 | 1 | +0.88% | 0.960 | 0.960..0.980 | 10 | 100% | 1977.93 |
| WTI | 6-24h | 35 | 1 | +0.88% | 0.980 | 0.970..0.990 | 35 | 100% | 130.00 |
| WTI | 1-3d | 8 | 1 | +0.88% | 0.990 | 0.990..0.990 | 8 | 100% | 130.00 |
| WTI | >=3d | 53 | 1 | +0.80% | 0.960 | 0.950..0.970 | 53 | 100% | 555.00 |
| Brent | <6h | 10 | 1 | +0.25% | 0.280 | 0.250..0.320 | 0 | 0% | 18.50 |
| Brent | 6-24h | 34 | 1 | +0.25% | 0.270 | 0.110..0.420 | 0 | 0% | 15.00 |
| Brent | >=3d | 109 | 1 | +0.01% | 0.610 | 0.110..0.920 | 2 | 2% | 14.08 |
| Gold | <6h | 9 | 1 | +0.18% | 0.470 | 0.350..0.850 | 0 | 0% | 10.00 |
| Gold | 6-24h | 35 | 1 | +0.76% | 0.430 | 0.350..0.840 | 0 | 0% | 6.02 |
| Gold | 1-3d | 26 | 1 | +0.76% | 0.365 | 0.350..0.920 | 1 | 4% | 2.00 |
| Gold | >=3d | 46 | 1 | +3.62% | 0.950 | 0.790..0.950 | 37 | 80% | 200.00 |
| NatGas | >=3d | 46 | 1 | +2.65% | 0.060 | 0.020..0.070 | 0 | 0% | 14.00 |

## 3. Per rung: the market's first >= 0.90 bid against the perp's overshoot at that frame

Overshoots C / W / CB at the first frame with YES bid >= 0.90, and at the rung's last frame. 'first'/'last' = frames the rung was listed with a YES bid.

| rung | und | kind | B | frames with a bid / frames spanned | first frame | last frame | first frame bid>=0.90 | C | W | CB | age C h there | bid/ask/bid size there | last: C | W | CB | last bid | last ask |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| KXWTIHIGHM-T84 | WTI | hi | 84 | 157 / 177 | 12-19 23:36Z | 12-23 17:46Z | 12-22 15:13Z | +0.88% | +1.24% | +1.10% | 1.2 | 0.960/0.970 size 2000.00 | +0.88% | +1.24% | +1.10% | 0.990 | - |
| KXWTIHIGHM-T86 | WTI | hi | 86 | 146 / 177 | 12-19 23:36Z | 12-23 17:46Z | never | - | - | - | - | - | -1.47% | -1.12% | -1.26% | 0.190 | 0.290 |
| KXWTIHIGHM-T88 | WTI | hi | 88 | 81 / 113 | 12-21 03:53Z | 12-23 13:11Z | never | - | - | - | - | - | -3.70% | -3.36% | -3.50% | 0.100 | 0.200 |
| KXWTIHIGHM-T90 | WTI | hi | 90 | 46 / 53 | 12-22 15:13Z | 12-23 17:46Z | never | - | - | - | - | - | -5.84% | -5.51% | -5.64% | 0.020 | 0.120 |
| KXWTIHIGHM-T94 | WTI | hi | 94 | 4 / 4 | 12-22 21:22Z | 12-22 22:54Z | never | - | - | - | - | - | -9.85% | -9.53% | -9.66% | 0.020 | 0.060 |
| KXWTIHIGHM-T98 | WTI | hi | 98 | 28 / 48 | 12-20 23:30Z | 12-21 23:50Z | never | - | - | - | - | - | -16.09% | -15.82% | -16.09% | 0.010 | 0.050 |
| KXWTILOWM-T68 | WTI | lo | 68 | 20 / 21 | 12-23 07:35Z | 12-23 17:46Z | never | - | - | - | - | - | -10.87% | -10.53% | -10.87% | 0.010 | 0.060 |
| KXWTILOWM-T72 | WTI | lo | 72 | 4 / 4 | 12-23 00:56Z | 12-23 02:28Z | never | - | - | - | - | - | -4.71% | -4.39% | -4.71% | 0.010 | 0.050 |
| KXWTILOWM-T76 | WTI | lo | 76 | 53 / 53 | 12-22 13:40Z | 12-23 16:14Z | 12-22 13:40Z | +0.80% | +1.11% | +0.80% | 262.7 | 0.950/- size 200.00 | +0.80% | +1.11% | +0.80% | 0.970 | - |
| KXBRENTHIGHM-T90 | Brent | hi | 90 | 109 / 177 | 12-19 23:36Z | 12-23 17:46Z | 12-23 16:14Z | +2.48% | +2.93% | +2.66% | 313.2 | 0.920/0.990 size 2.00 | +2.48% | +2.93% | +2.66% | 0.670 | 0.990 |
| KXBRENTHIGHM-T92 | Brent | hi | 92 | 94 / 156 | 12-20 05:41Z | 12-23 13:11Z | never | - | - | - | - | - | +0.25% | +0.70% | +0.42% | 0.150 | - |
| KXBRENTHIGHM-T94 | Brent | hi | 94 | 54 / 121 | 12-20 23:30Z | 12-23 13:11Z | never | - | - | - | - | - | -1.88% | -1.45% | -1.71% | 0.230 | 0.330 |
| KXBRENTLOWM-T80 | Brent | lo | 80 | 47 / 47 | 12-21 15:37Z | 12-22 15:13Z | never | - | - | - | - | - | -2.80% | -2.47% | -2.80% | 0.040 | 0.130 |
| KXGOLDHIGHM-T3850 | Gold | hi | 3850 | 127 / 149 | 12-19 23:36Z | 12-23 03:29Z | never | - | - | - | - | - | -0.53% | -0.17% | -0.53% | 0.120 | 0.220 |
| KXGOLDHIGHM-T3900 | Gold | hi | 3900 | 90 / 90 | 12-20 02:39Z | 12-22 00:21Z | never | - | - | - | - | - | -1.80% | -1.45% | -1.80% | 0.070 | 0.170 |
| KXGOLDHIGHM-T3950 | Gold | hi | 3950 | 18 / 24 | 12-23 06:03Z | 12-23 17:46Z | never | - | - | - | - | - | -3.05% | -2.70% | -3.05% | 0.010 | 0.080 |
| KXGOLDLOWM-T3300 | Gold | lo | 3300 | 35 / 36 | 12-22 23:55Z | 12-23 17:46Z | never | - | - | - | - | - | -8.26% | -8.13% | -8.26% | 0.010 | 0.070 |
| KXGOLDLOWM-T3400 | Gold | lo | 3400 | 77 / 77 | 12-22 02:55Z | 12-23 17:46Z | never | - | - | - | - | - | -5.08% | -4.95% | -5.08% | 0.060 | 0.160 |
| KXGOLDLOWM-T3500 | Gold | lo | 3500 | 7 / 7 | 12-20 23:30Z | 12-21 02:51Z | never | - | - | - | - | - | -3.41% | -3.00% | -3.41% | 0.320 | 0.420 |
| KXGOLDLOWM-T3600 | Gold | lo | 3600 | 150 / 177 | 12-19 23:36Z | 12-23 17:46Z | 12-22 03:56Z | -0.39% | -0.11% | -0.21% | - | 0.910/0.960 size 3.00 | +0.76% | +0.88% | +0.76% | 0.350 | 0.990 |
| KXGOLDLOWM-T3750 | Gold | lo | 3750 | 46 / 46 | 12-21 16:08Z | 12-22 15:13Z | 12-21 16:08Z | +3.48% | +3.86% | +3.51% | 264.1 | 0.950/- size 200.00 | +4.73% | +4.84% | +4.73% | 0.950 | - |
| KXSILVERLOWM-T37 | Silver | lo | 37 | 6 / 6 | 12-23 14:42Z | 12-23 17:16Z | never | - | - | - | - | - | -10.30% | -10.08% | -10.17% | 0.020 | 0.120 |
| KXSILVERLOWM-T41 | Silver | lo | 41 | 7 / 7 | 12-20 23:30Z | 12-21 02:51Z | never | - | - | - | - | - | -1.24% | +0.32% | -1.24% | 0.530 | 0.630 |
| KXCOPPERLOWM-T5 | Copper | lo | 5 | 80 / 144 | 12-19 23:36Z | 12-23 00:56Z | never | - | - | - | - | - | -5.29% | -5.00% | -5.29% | 0.020 | 0.120 |
| KXCOPPERLOWM-T5P2 | Copper | lo | 5.2 | 47 / 47 | 12-20 03:39Z | 12-21 03:22Z | never | - | - | - | - | - | -1.24% | -0.96% | -1.24% | 0.020 | 0.930 |
| KXNATGASHIGHM-T3P7 | NatGas | hi | 3.7 | 46 / 46 | 12-20 04:40Z | 12-21 03:53Z | never | - | - | - | - | - | +2.65% | +8.11% | +2.65% | 0.030 | 0.130 |
| KXNATGASHIGHM-T3P8 | NatGas | hi | 3.8 | 9 / 9 | 12-19 23:36Z | 12-20 03:39Z | never | - | - | - | - | - | -0.05% | +5.26% | -0.05% | 0.030 | 0.120 |
| KXNATGASLOWM-T2P8 | NatGas | lo | 2.8 | 81 / 92 | 12-21 19:12Z | 12-23 17:46Z | never | - | - | - | - | - | -11.82% | -11.82% | -11.82% | 0.060 | 0.160 |

Rung-frames with NO YES bid, by underlying and rung (excluded above; a missing YES bid is read by the exchange as 0 but is not a posted quote):

| und | rung | no-bid frames | of the rung's frames | max overshoot C among them | max overshoot W | max overshoot CB |
|---|---|---|---|---|---|---|
| WTI | KXWTIHIGHM-T102 | 56 | 56 | -19.38% | -18.88% | -19.38% |
| WTI | KXWTIHIGHM-T88 | 13 | 94 | -6.56% | -6.25% | -6.56% |
| WTI | KXWTIHIGHM-T90 | 7 | 53 | -5.84% | -5.51% | -5.64% |
| WTI | KXWTIHIGHM-T94 | 37 | 41 | -9.85% | -9.53% | -9.66% |
| WTI | KXWTIHIGHM-T98 | 75 | 103 | -16.09% | -15.57% | -16.09% |
| WTI | KXWTILOWM-T64 | 34 | 34 | -17.80% | -17.44% | -17.80% |
| WTI | KXWTILOWM-T68 | 37 | 57 | -10.87% | -10.53% | -10.87% |
| WTI | KXWTILOWM-T72 | 77 | 81 | -4.71% | -4.39% | -4.71% |
| WTI | KXWTILOWM-T74 | 86 | 86 | -1.88% | -1.57% | -1.88% |
| Gold | KXGOLDHIGHM-T3950 | 6 | 24 | -3.05% | -2.70% | -3.05% |
| Gold | KXGOLDLOWM-T3300 | 1 | 36 | -8.26% | -8.13% | -8.26% |
| Silver | KXSILVERHIGHM-T48 | 44 | 44 | -2.11% | -1.81% | -2.11% |
| Silver | KXSILVERHIGHM-T49 | 47 | 47 | -4.11% | -3.82% | -4.11% |
| Silver | KXSILVERLOWM-T37 | 1 | 7 | -10.30% | -10.08% | -10.17% |
| NatGas | KXNATGASHIGHM-T3P8 | 47 | 56 | -0.05% | +5.26% | -0.05% |

## 4. The named rungs, frame by frame (4a and 4c: every frame; 4b and 4d: state changes only)

### 4a. NATGAS HIGHM T3.7 (KXNATGASHIGHM-31DEC26-T3P7), perp KXHHGASFUTURE

rung K:KXNATGASHIGHM-31DEC26-T3P7: 46 frames listed (46 with a YES bid), first 12-20 04:40Z, last 12-21 03:53Z. Perp = NatGas, kind hi, barrier 3.7, window opens 12-09 22:20Z.

Every frame.

| frame | perp ref | extreme C | extreme W | extreme CB | overshoot C | overshoot W | overshoot CB | YES bid | bid size | YES ask | ask size | last trade | vol24 | candle lag h | age C h |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 12-20 04:40Z | 3.2750 | 3.7980 | 4.0000 | 3.7980 | +2.65% | +8.11% | +2.65% | 0.070 | 24.00 | 0.160 | 200.00 | 0.130 | 101.9 | 30.68 | 226.7 |
| 12-20 05:10Z | 3.2750 | 3.7980 | 4.0000 | 3.7980 | +2.65% | +8.11% | +2.65% | 0.070 | 18.00 | 0.160 | 200.00 | 0.130 | 101.9 | 31.18 | 227.2 |
| 12-20 05:41Z | 3.2750 | 3.7980 | 4.0000 | 3.7980 | +2.65% | +8.11% | +2.65% | 0.070 | 18.00 | 0.160 | 200.00 | 0.130 | 101.9 | 31.69 | 227.7 |
| 12-20 06:11Z | 3.2750 | 3.7980 | 4.0000 | 3.7980 | +2.65% | +8.11% | +2.65% | 0.070 | 18.00 | 0.160 | 200.00 | 0.130 | 101.9 | 32.19 | 228.2 |
| 12-20 06:43Z | 3.2750 | 3.7980 | 4.0000 | 3.7980 | +2.65% | +8.11% | +2.65% | 0.060 | 200.00 | 0.160 | 200.00 | 0.130 | 101.9 | 32.72 | 228.7 |
| 12-20 07:13Z | 3.2750 | 3.7980 | 4.0000 | 3.7980 | +2.65% | +8.11% | +2.65% | 0.050 | 117.00 | 0.150 | 200.00 | 0.130 | 101.9 | 33.23 | 229.2 |
| 12-20 07:45Z | 3.2750 | 3.7980 | 4.0000 | 3.7980 | +2.65% | +8.11% | +2.65% | 0.050 | 117.00 | 0.150 | 200.00 | 0.130 | 101.9 | 33.75 | 229.8 |
| 12-20 08:15Z | 3.2750 | 3.7980 | 4.0000 | 3.7980 | +2.65% | +8.11% | +2.65% | 0.050 | 117.00 | 0.150 | 200.00 | 0.130 | 101.9 | 34.26 | 230.3 |
| 12-20 08:46Z | 3.2750 | 3.7980 | 4.0000 | 3.7980 | +2.65% | +8.11% | +2.65% | 0.050 | 117.00 | 0.150 | 200.00 | 0.130 | 101.9 | 34.77 | 230.8 |
| 12-20 09:16Z | 3.2750 | 3.7980 | 4.0000 | 3.7980 | +2.65% | +8.11% | +2.65% | 0.050 | 117.00 | 0.150 | 200.00 | 0.130 | 101.9 | 35.27 | 231.3 |
| 12-20 09:47Z | 3.2750 | 3.7980 | 4.0000 | 3.7980 | +2.65% | +8.11% | +2.65% | 0.050 | 117.00 | 0.150 | 200.00 | 0.130 | 101.9 | 35.79 | 231.8 |
| 12-20 10:17Z | 3.2750 | 3.7980 | 4.0000 | 3.7980 | +2.65% | +8.11% | +2.65% | 0.050 | 117.00 | 0.150 | 200.00 | 0.130 | 101.9 | 36.29 | 232.3 |
| 12-20 10:48Z | 3.2750 | 3.7980 | 4.0000 | 3.7980 | +2.65% | +8.11% | +2.65% | 0.050 | 117.00 | 0.150 | 200.00 | 0.130 | 101.9 | 36.80 | 232.8 |
| 12-20 11:18Z | 3.2750 | 3.7980 | 4.0000 | 3.7980 | +2.65% | +8.11% | +2.65% | 0.060 | 1.00 | 0.140 | 1.00 | 0.130 | 101.9 | 37.31 | 233.3 |
| 12-20 11:48Z | 3.2750 | 3.7980 | 4.0000 | 3.7980 | +2.65% | +8.11% | +2.65% | 0.060 | 1.00 | 0.140 | 1.00 | 0.130 | 101.9 | 37.81 | 233.8 |
| 12-20 12:19Z | 3.2750 | 3.7980 | 4.0000 | 3.7980 | +2.65% | +8.11% | +2.65% | 0.060 | 1.00 | 0.140 | 1.00 | 0.130 | 101.9 | 38.32 | 234.3 |
| 12-20 12:49Z | 3.2750 | 3.7980 | 4.0000 | 3.7980 | +2.65% | +8.11% | +2.65% | 0.060 | 1.00 | 0.140 | 1.00 | 0.130 | 101.9 | 38.82 | 234.8 |
| 12-20 13:19Z | 3.2750 | 3.7980 | 4.0000 | 3.7980 | +2.65% | +8.11% | +2.65% | 0.060 | 1.00 | 0.140 | 1.00 | 0.130 | 101.9 | 39.33 | 235.3 |
| 12-20 13:49Z | 3.2750 | 3.7980 | 4.0000 | 3.7980 | +2.65% | +8.11% | +2.65% | 0.060 | 1.00 | 0.140 | 1.00 | 0.130 | 101.9 | 39.83 | 235.8 |
| 12-20 14:20Z | 3.2750 | 3.7980 | 4.0000 | 3.7980 | +2.65% | +8.11% | +2.65% | 0.060 | 1.00 | 0.140 | 1.00 | 0.130 | 101.9 | 40.34 | 236.3 |
| 12-20 14:50Z | 3.2750 | 3.7980 | 4.0000 | 3.7980 | +2.65% | +8.11% | +2.65% | 0.060 | 1.00 | 0.140 | 1.00 | 0.130 | 101.9 | 40.85 | 236.8 |
| 12-20 15:21Z | 3.2750 | 3.7980 | 4.0000 | 3.7980 | +2.65% | +8.11% | +2.65% | 0.060 | 1.00 | 0.140 | 1.00 | 0.130 | 101.9 | 41.36 | 237.4 |
| 12-20 15:52Z | 3.2750 | 3.7980 | 4.0000 | 3.7980 | +2.65% | +8.11% | +2.65% | 0.060 | 1.00 | 0.140 | 1.00 | 0.130 | 101.9 | 41.87 | 237.9 |
| 12-20 16:23Z | 3.2750 | 3.7980 | 4.0000 | 3.7980 | +2.65% | +8.11% | +2.65% | 0.060 | 1.00 | 0.140 | 1.00 | 0.130 | 101.9 | 42.39 | 238.4 |
| 12-20 16:53Z | 3.2750 | 3.7980 | 4.0000 | 3.7980 | +2.65% | +8.11% | +2.65% | 0.060 | 1.00 | 0.140 | 1.00 | 0.130 | 101.9 | 42.89 | 238.9 |
| 12-20 17:23Z | 3.2750 | 3.7980 | 4.0000 | 3.7980 | +2.65% | +8.11% | +2.65% | 0.060 | 1.00 | 0.140 | 1.00 | 0.130 | 101.9 | 43.40 | 239.4 |
| 12-20 17:55Z | 3.2750 | 3.7980 | 4.0000 | 3.7980 | +2.65% | +8.11% | +2.65% | 0.050 | 100.00 | 0.150 | 200.00 | 0.130 | 101.9 | 43.92 | 239.9 |
| 12-20 18:25Z | 3.2750 | 3.7980 | 4.0000 | 3.7980 | +2.65% | +8.11% | +2.65% | 0.060 | 10.00 | 0.140 | 1.00 | 0.130 | 101.9 | 44.42 | 240.4 |
| 12-20 18:56Z | 3.2750 | 3.7980 | 4.0000 | 3.7980 | +2.65% | +8.11% | +2.65% | 0.060 | 10.00 | 0.140 | 1.00 | 0.130 | 101.9 | 44.94 | 240.9 |
| 12-20 19:26Z | 3.2750 | 3.7980 | 4.0000 | 3.7980 | +2.65% | +8.11% | +2.65% | 0.060 | 10.00 | 0.140 | 1.00 | 0.130 | 101.9 | 45.44 | 241.4 |
| 12-20 19:56Z | 3.2750 | 3.7980 | 4.0000 | 3.7980 | +2.65% | +8.11% | +2.65% | 0.060 | 10.00 | 0.140 | 1.00 | 0.130 | 101.9 | 45.93 | 241.9 |
| 12-20 20:26Z | 3.2750 | 3.7980 | 4.0000 | 3.7980 | +2.65% | +8.11% | +2.65% | 0.060 | 10.00 | 0.140 | 1.00 | 0.130 | 101.9 | 46.44 | 242.4 |
| 12-20 20:57Z | 3.2750 | 3.7980 | 4.0000 | 3.7980 | +2.65% | +8.11% | +2.65% | 0.060 | 10.00 | 0.140 | 1.00 | 0.130 | 101.9 | 46.95 | 243.0 |
| 12-20 21:28Z | 3.2750 | 3.7980 | 4.0000 | 3.7980 | +2.65% | +8.11% | +2.65% | 0.060 | 10.00 | 0.140 | 1.00 | 0.130 | 101.9 | 47.47 | 243.5 |
| 12-20 21:58Z | 3.2750 | 3.7980 | 4.0000 | 3.7980 | +2.65% | +8.11% | +2.65% | 0.060 | 10.00 | 0.140 | 1.00 | 0.130 | 101.9 | 47.98 | 244.0 |
| 12-20 22:29Z | 3.2750 | 3.7980 | 4.0000 | 3.7980 | +2.65% | +8.11% | +2.65% | 0.060 | 10.00 | 0.140 | 1.00 | 0.130 | 101.9 | 48.49 | 244.5 |
| 12-20 22:59Z | 3.2190 | 3.7980 | 4.0000 | 3.7980 | +2.65% | +8.11% | +2.65% | 0.050 | 4.00 | 0.140 | 101.00 | 0.130 | 101.9 | 48.99 | 245.0 |
| 12-20 23:30Z | 3.2060 | 3.7980 | 4.0000 | 3.7980 | +2.65% | +8.11% | +2.65% | 0.030 | 100.00 | 0.130 | 200.00 | 0.130 | 101.9 | 49.51 | 245.5 |
| 12-21 00:01Z | 3.1940 | 3.7980 | 4.0000 | 3.7980 | +2.65% | +8.11% | +2.65% | 0.030 | 100.00 | 0.130 | 200.00 | 0.130 | 101.9 | 50.02 | 246.0 |
| 12-21 00:32Z | 3.2060 | 3.7980 | 4.0000 | 3.7980 | +2.65% | +8.11% | +2.65% | 0.020 | 200.00 | 0.120 | 100.00 | 0.130 | 101.9 | 50.53 | 246.5 |
| 12-21 01:03Z | 3.2000 | 3.7980 | 4.0000 | 3.7980 | +2.65% | +8.11% | +2.65% | 0.030 | 100.00 | 0.130 | 200.00 | 0.130 | 101.9 | 1.06 | 247.1 |
| 12-21 01:50Z | 3.1900 | 3.7980 | 4.0000 | 3.7980 | +2.65% | +8.11% | +2.65% | 0.030 | 100.00 | 0.130 | 200.00 | 0.130 | 101.9 | 1.84 | 247.8 |
| 12-21 02:20Z | 3.1950 | 3.7980 | 4.0000 | 3.7980 | +2.65% | +8.11% | +2.65% | 0.030 | 100.00 | 0.130 | 200.00 | 0.130 | 101.9 | 1.34 | 248.3 |
| 12-21 02:51Z | 3.1960 | 3.7980 | 4.0000 | 3.7980 | +2.65% | +8.11% | +2.65% | 0.030 | 100.00 | 0.130 | 200.00 | 0.130 | 101.9 | 1.86 | 248.9 |
| 12-21 03:22Z | 3.1970 | 3.7980 | 4.0000 | 3.7980 | +2.65% | +8.11% | +2.65% | 0.030 | 100.00 | 0.130 | 200.00 | 0.130 | 101.9 | 1.38 | 249.4 |
| 12-21 03:53Z | 3.1920 | 3.7980 | 4.0000 | 3.7980 | +2.65% | +8.11% | +2.65% | 0.030 | 100.00 | 0.130 | 200.00 | 0.130 | 101.9 | 1.89 | 249.9 |

### 4b. NATGAS HIGHM T3.8 (KXNATGASHIGHM-31DEC26-T3P8), same perp, for comparison

rung K:KXNATGASHIGHM-31DEC26-T3P8: 56 frames listed (9 with a YES bid), first 12-19 23:36Z, last 12-21 03:53Z. Perp = NatGas, kind hi, barrier 3.8, window opens 12-09 22:20Z.

Every frame where the row differs from the previous in (C bucket, W bucket, bid >= 0.90, bid listed, ask listed), plus first and last.

| frame | perp ref | extreme C | extreme W | extreme CB | overshoot C | overshoot W | overshoot CB | YES bid | bid size | YES ask | ask size | last trade | vol24 | candle lag h | age C h |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 12-19 23:36Z | 3.2750 | 3.7980 | 4.0000 | 3.7980 | -0.05% | +5.26% | -0.05% | 0.030 | 3.00 | 0.120 | 200.00 | 0.090 | 52.2 | 25.61 | - |
| 12-20 04:09Z | 3.2750 | 3.7980 | 4.0000 | 3.7980 | -0.05% | +5.26% | -0.05% | - | 0.00 | 0.080 | 100.00 | 0.020 | 52.2 | 30.16 | - |
| 12-21 03:53Z | 3.1920 | 3.7980 | 4.0000 | 3.7980 | -0.05% | +5.26% | -0.05% | - | 0.00 | 0.080 | 100.00 | 0.020 | 52.2 | 1.89 | - |

### 4c. GOLD LOWM T3750 (KXGOLDLOWM-31DEC26-T3750), perp KXGOLDPERP

rung K:KXGOLDLOWM-31DEC26-T3750: 46 frames listed (46 with a YES bid), first 12-21 16:08Z, last 12-22 15:13Z. Perp = Gold, kind lo, barrier 3750, window opens 12-09 22:20Z.

Every frame.

| frame | perp ref | extreme C | extreme W | extreme CB | overshoot C | overshoot W | overshoot CB | YES bid | bid size | YES ask | ask size | last trade | vol24 | candle lag h | age C h |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 12-21 16:08Z | 3628.9000 | 3619.4000 | 3605.1000 | 3618.3000 | +3.48% | +3.86% | +3.51% | 0.950 | 200.00 | - | 0.00 | 0.990 | 200.0 | 1.14 | 264.1 |
| 12-21 16:39Z | 3626.6000 | 3619.4000 | 3605.1000 | 3618.3000 | +3.48% | +3.86% | +3.51% | 0.790 | 8.00 | - | 0.00 | 0.990 | 200.0 | 1.66 | 264.7 |
| 12-21 17:10Z | 3620.9000 | 3619.4000 | 3605.1000 | 3618.3000 | +3.48% | +3.86% | +3.51% | 0.790 | 9.00 | - | 0.00 | 0.990 | 200.0 | 1.18 | 265.2 |
| 12-21 17:40Z | 3624.2000 | 3619.4000 | 3605.1000 | 3618.3000 | +3.48% | +3.86% | +3.51% | 0.790 | 9.00 | - | 0.00 | 0.990 | 200.0 | 1.68 | 265.7 |
| 12-21 18:11Z | 3615.6000 | 3619.4000 | 3605.1000 | 3618.3000 | +3.48% | +3.86% | +3.51% | 0.790 | 5.00 | - | 0.00 | 0.990 | 200.0 | 1.19 | 266.2 |
| 12-21 18:42Z | 3623.0000 | 3619.4000 | 3605.1000 | 3618.3000 | +3.48% | +3.86% | +3.51% | 0.790 | 5.00 | - | 0.00 | 0.990 | 200.0 | 1.70 | 266.7 |
| 12-21 19:12Z | 3620.8000 | 3619.4000 | 3605.1000 | 3618.3000 | +3.48% | +3.86% | +3.51% | 0.790 | 10.00 | - | 0.00 | 0.990 | 200.0 | 1.21 | 267.2 |
| 12-21 19:43Z | 3616.9000 | 3619.4000 | 3605.1000 | 3616.2000 | +3.48% | +3.86% | +3.57% | 0.790 | 10.00 | - | 0.00 | 0.990 | 200.0 | 1.72 | 267.7 |
| 12-21 20:14Z | 3613.7000 | 3619.1000 | 3605.1000 | 3616.2000 | +3.49% | +3.86% | +3.57% | 0.950 | 200.00 | - | 0.00 | 0.990 | 200.0 | 1.24 | 268.2 |
| 12-21 20:44Z | 3617.8000 | 3619.1000 | 3605.1000 | 3614.2000 | +3.49% | +3.86% | +3.62% | 0.790 | 7.00 | - | 0.00 | 0.990 | 200.0 | 1.75 | 268.7 |
| 12-21 21:16Z | 3619.4000 | 3619.1000 | 3605.1000 | 3614.2000 | +3.49% | +3.86% | +3.62% | 0.950 | 200.00 | - | 0.00 | 0.990 | 200.0 | 1.27 | 269.3 |
| 12-21 21:47Z | 3618.0000 | 3619.1000 | 3605.1000 | 3614.2000 | +3.49% | +3.86% | +3.62% | 0.950 | 200.00 | - | 0.00 | 0.990 | 200.0 | 1.79 | 269.8 |
| 12-21 22:17Z | 3621.4000 | 3619.1000 | 3605.1000 | 3614.2000 | +3.49% | +3.86% | +3.62% | 0.950 | 200.00 | - | 0.00 | 0.990 | 200.0 | 1.30 | 270.3 |
| 12-21 22:49Z | 3622.8000 | 3619.1000 | 3605.1000 | 3614.2000 | +3.49% | +3.86% | +3.62% | 0.950 | 200.00 | - | 0.00 | 0.990 | 200.0 | 1.82 | 270.8 |
| 12-21 23:20Z | 3627.7000 | 3619.1000 | 3605.1000 | 3614.2000 | +3.49% | +3.86% | +3.62% | 0.790 | 6.00 | - | 0.00 | 0.990 | 200.0 | 1.33 | 271.3 |
| 12-21 23:50Z | 3627.3000 | 3619.1000 | 3605.1000 | 3614.2000 | +3.49% | +3.86% | +3.62% | 0.950 | 200.00 | - | 0.00 | 0.990 | 200.0 | 1.84 | 271.8 |
| 12-22 00:21Z | 3622.2000 | 3619.1000 | 3605.1000 | 3614.2000 | +3.49% | +3.86% | +3.62% | 0.950 | 200.00 | - | 0.00 | 0.990 | 200.0 | 1.35 | 272.4 |
| 12-22 00:52Z | 3614.9000 | 3619.1000 | 3605.1000 | 3614.2000 | +3.49% | +3.86% | +3.62% | 0.950 | 200.00 | - | 0.00 | 0.990 | 200.0 | 1.88 | 272.9 |
| 12-22 01:23Z | 3608.3000 | 3619.1000 | 3605.1000 | 3614.2000 | +3.49% | +3.86% | +3.62% | 0.950 | 200.00 | - | 0.00 | 0.990 | 200.0 | 1.39 | 273.4 |
| 12-22 01:54Z | 3614.2000 | 3619.1000 | 3605.1000 | 3607.4000 | +3.49% | +3.86% | +3.80% | 0.950 | 200.00 | - | 0.00 | 0.990 | 200.0 | 1.90 | 273.9 |
| 12-22 02:24Z | 3617.2000 | 3617.2000 | 3605.1000 | 3607.4000 | +3.54% | +3.86% | +3.80% | 0.950 | 200.00 | - | 0.00 | 0.990 | 200.0 | 1.41 | 274.4 |
| 12-22 02:55Z | 3609.9000 | 3617.2000 | 3605.1000 | 3607.4000 | +3.54% | +3.86% | +3.80% | 0.950 | 200.00 | - | 0.00 | 0.990 | 200.0 | 1.93 | 274.9 |
| 12-22 03:26Z | 3623.3000 | 3614.2000 | 3603.9000 | 3607.4000 | +3.62% | +3.90% | +3.80% | 0.950 | 200.00 | - | 0.00 | 0.990 | 200.0 | 1.44 | 275.4 |
| 12-22 03:56Z | 3611.2000 | 3614.2000 | 3603.9000 | 3607.4000 | +3.62% | +3.90% | +3.80% | 0.950 | 200.00 | - | 0.00 | 0.990 | 200.0 | 1.95 | 275.9 |
| 12-22 04:26Z | 3601.7000 | 3612.0000 | 3603.9000 | 3607.4000 | +3.68% | +3.90% | +3.80% | 0.950 | 200.00 | - | 0.00 | 0.990 | 200.0 | 1.44 | 276.4 |
| 12-22 04:57Z | 3597.2000 | 3612.0000 | 3603.9000 | 3599.7000 | +3.68% | +3.90% | +4.01% | 0.950 | 200.00 | - | 0.00 | 0.990 | 200.0 | 1.96 | 277.0 |
| 12-22 05:27Z | 3605.0000 | 3612.0000 | 3603.9000 | 3596.4000 | +3.68% | +3.90% | +4.10% | 0.950 | 200.00 | - | 0.00 | 0.990 | 200.0 | 1.47 | 277.5 |
| 12-22 05:58Z | 3608.0000 | 3612.0000 | 3603.9000 | 3596.4000 | +3.68% | +3.90% | +4.10% | 0.950 | 200.00 | - | 0.00 | 0.990 | 200.0 | 1.98 | 278.0 |
| 12-22 06:29Z | 3599.4000 | 3598.1000 | 3595.0000 | 3596.4000 | +4.05% | +4.13% | +4.10% | 0.950 | 200.00 | - | 0.00 | 0.990 | 200.0 | 1.49 | 278.5 |
| 12-22 06:59Z | 3592.6000 | 3598.1000 | 3595.0000 | 3596.4000 | +4.05% | +4.13% | +4.10% | 0.950 | 200.00 | - | 0.00 | 0.990 | 200.0 | 2.00 | 279.0 |
| 12-22 07:30Z | 3598.1000 | 3598.1000 | 3595.0000 | 3592.6000 | +4.05% | +4.13% | +4.20% | 0.950 | 200.00 | - | 0.00 | 0.990 | 200.0 | 1.51 | 279.5 |
| 12-22 08:02Z | 3590.9000 | 3593.6000 | 3592.2000 | 3592.6000 | +4.17% | +4.21% | +4.20% | 0.950 | 200.00 | - | 0.00 | 0.990 | 200.0 | 1.03 | 280.0 |
| 12-22 08:32Z | 3594.7000 | 3593.6000 | 3592.2000 | 3592.6000 | +4.17% | +4.21% | +4.20% | 0.950 | 200.00 | - | 0.00 | 0.990 | 200.0 | 1.54 | 280.5 |
| 12-22 09:02Z | 3597.9000 | 3593.6000 | 3589.7000 | 3592.6000 | +4.17% | +4.27% | +4.20% | 0.950 | 200.00 | - | 0.00 | 0.990 | 200.0 | 1.04 | 281.0 |
| 12-22 09:32Z | 3590.6000 | 3593.6000 | 3589.7000 | 3589.8000 | +4.17% | +4.27% | +4.27% | 0.950 | 200.00 | - | 0.00 | 0.990 | 200.0 | 1.55 | 281.5 |
| 12-22 10:04Z | 3588.3000 | 3593.6000 | 3589.7000 | 3587.6000 | +4.17% | +4.27% | +4.33% | 0.950 | 200.00 | - | 0.00 | 0.990 | 200.0 | 1.07 | 282.1 |
| 12-22 10:35Z | 3590.1000 | 3593.6000 | 3589.7000 | 3585.7000 | +4.17% | +4.27% | +4.38% | 0.950 | 200.00 | - | 0.00 | 0.990 | 200.0 | 1.58 | 282.6 |
| 12-22 11:05Z | 3589.9000 | 3589.1000 | 3588.4000 | 3585.7000 | +4.29% | +4.31% | +4.38% | 0.950 | 200.00 | - | 0.00 | 0.990 | 200.0 | 1.10 | 283.1 |
| 12-22 11:36Z | 3589.9000 | 3589.1000 | 3588.4000 | 3585.7000 | +4.29% | +4.31% | +4.38% | 0.950 | 200.00 | - | 0.00 | 0.990 | 200.0 | 1.61 | 283.6 |
| 12-22 12:07Z | 3591.1000 | 3589.1000 | 3583.3000 | 3585.7000 | +4.29% | +4.45% | +4.38% | 0.950 | 200.00 | - | 0.00 | 0.990 | 200.0 | 1.12 | 284.1 |
| 12-22 12:38Z | 3583.1000 | 3589.1000 | 3583.3000 | 3585.7000 | +4.29% | +4.45% | +4.38% | 0.950 | 200.00 | - | 0.00 | 0.990 | 200.0 | 1.64 | 284.6 |
| 12-22 13:08Z | 3574.7000 | 3589.1000 | 3583.3000 | 3575.0000 | +4.29% | +4.45% | +4.67% | 0.950 | 200.00 | - | 0.00 | 0.990 | 200.0 | 1.15 | 285.1 |
| 12-22 13:40Z | 3579.5000 | 3589.1000 | 3583.3000 | 3575.0000 | +4.29% | +4.45% | +4.67% | 0.950 | 200.00 | - | 0.00 | 0.990 | 200.0 | 1.67 | 285.7 |
| 12-22 14:11Z | 3591.7000 | 3572.7000 | 3572.7000 | 3572.7000 | +4.73% | +4.73% | +4.73% | 0.950 | 200.00 | - | 0.00 | 0.990 | 200.0 | 1.19 | 286.2 |
| 12-22 14:42Z | 3603.1000 | 3572.7000 | 3572.7000 | 3572.7000 | +4.73% | +4.73% | +4.73% | 0.950 | 200.00 | - | 0.00 | 0.990 | 200.0 | 1.70 | 286.7 |
| 12-22 15:13Z | 3606.6000 | 3572.7000 | 3568.4000 | 3572.7000 | +4.73% | +4.84% | +4.73% | 0.950 | 200.00 | - | 0.00 | 0.990 | 200.0 | 1.23 | 287.2 |

### 4d. GOLD LOWM T3600 (KXGOLDLOWM-31DEC26-T3600), for comparison

rung K:KXGOLDLOWM-31DEC26-T3600: 150 frames listed (150 with a YES bid), first 12-19 23:36Z, last 12-23 17:46Z. Perp = Gold, kind lo, barrier 3600, window opens 12-09 22:20Z.

Every frame where the row differs from the previous in (C bucket, W bucket, bid >= 0.90, bid listed, ask listed), plus first and last.

| frame | perp ref | extreme C | extreme W | extreme CB | overshoot C | overshoot W | overshoot CB | YES bid | bid size | YES ask | ask size | last trade | vol24 | candle lag h | age C h |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 12-19 23:36Z | 3657.9000 | 3619.4000 | 3605.1000 | 3619.4000 | -0.54% | -0.14% | -0.54% | 0.680 | 100.00 | 0.780 | 200.00 | 0.770 | 6.4 | 1.61 | - |
| 12-22 03:56Z | 3611.2000 | 3614.2000 | 3603.9000 | 3607.4000 | -0.39% | -0.11% | -0.21% | 0.910 | 3.00 | 0.960 | 1.00 | 0.870 | 6.9 | 1.95 | - |
| 12-22 04:26Z | 3601.7000 | 3612.0000 | 3603.9000 | 3607.4000 | -0.33% | -0.11% | -0.21% | 0.350 | 0.01 | - | 0.00 | 0.870 | 6.9 | 1.44 | - |
| 12-22 06:29Z | 3599.4000 | 3598.1000 | 3595.0000 | 3596.4000 | +0.05% | +0.14% | +0.10% | 0.350 | 1.01 | 0.990 | 200.00 | 0.870 | 6.9 | 1.49 | 1.5 |
| 12-22 08:32Z | 3594.7000 | 3593.6000 | 3592.2000 | 3592.6000 | +0.18% | +0.22% | +0.21% | 0.470 | 18.00 | - | 0.00 | 0.870 | 6.9 | 1.54 | 3.5 |
| 12-22 09:02Z | 3597.9000 | 3593.6000 | 3589.7000 | 3592.6000 | +0.18% | +0.29% | +0.21% | 0.350 | 0.01 | 0.990 | 200.00 | 0.870 | 6.9 | 1.04 | 4.0 |
| 12-22 12:07Z | 3591.1000 | 3589.1000 | 3583.3000 | 3585.7000 | +0.30% | +0.46% | +0.40% | 0.630 | 3.00 | 0.980 | 3.00 | 0.870 | 6.9 | 1.12 | 7.1 |
| 12-22 14:11Z | 3591.7000 | 3572.7000 | 3572.7000 | 3572.7000 | +0.76% | +0.76% | +0.76% | 0.570 | 3.00 | 0.990 | 200.00 | 0.980 | 2.5 | 1.19 | 9.2 |
| 12-22 14:42Z | 3603.1000 | 3572.7000 | 3572.7000 | 3572.7000 | +0.76% | +0.76% | +0.76% | 0.420 | 11.00 | - | 0.00 | 0.990 | 4.5 | 1.70 | 9.7 |
| 12-23 14:12Z | 3589.2000 | 3572.7000 | 3568.4000 | 3572.7000 | +0.76% | +0.88% | +0.76% | 0.510 | 3.00 | 0.990 | 1.00 | 0.940 | 3.5 | 14.21 | 33.2 |
| 12-23 16:14Z | 3576.1000 | 3572.7000 | 3568.4000 | 3572.7000 | +0.76% | +0.88% | +0.76% | 0.920 | 2.00 | 0.990 | 1.00 | 0.940 | 1.5 | 16.25 | 35.2 |
| 12-23 16:45Z | 3586.7000 | 3572.7000 | 3568.4000 | 3572.7000 | +0.76% | +0.88% | +0.76% | 0.850 | 12.25 | 0.990 | 1.00 | 0.940 | 1.5 | 16.76 | 35.8 |
| 12-23 17:46Z | 3609.2000 | 3572.7000 | 3568.4000 | 3572.7000 | +0.76% | +0.88% | +0.76% | 0.350 | 0.01 | 0.990 | 1.00 | 0.940 | 1.5 | 17.78 | 36.8 |

### 4e. BRENT HIGHM T90 (KXBRENTHIGHM-31DEC26-T90), for comparison (state changes only)

rung K:KXBRENTHIGHM-31DEC26-T90: 109 frames listed (109 with a YES bid), first 12-19 23:36Z, last 12-23 17:46Z. Perp = Brent, kind hi, barrier 90, window opens 12-09 22:20Z.

Every frame where the row differs from the previous in (C bucket, W bucket, bid >= 0.90, bid listed, ask listed), plus first and last.

| frame | perp ref | extreme C | extreme W | extreme CB | overshoot C | overshoot W | overshoot CB | YES bid | bid size | YES ask | ask size | last trade | vol24 | candle lag h | age C h |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 12-19 23:36Z | 89.1900 | 90.0100 | 90.1700 | 90.0100 | +0.01% | +0.19% | +0.01% | 0.610 | 114.08 | 0.710 | 197.00 | 0.700 | 200.0 | 25.61 | 224.6 |
| 12-23 05:32Z | 91.1300 | 92.2300 | 92.6400 | 92.3900 | +2.48% | +2.93% | +2.66% | 0.560 | 7.50 | 0.990 | 201.00 | 0.910 | 1.0 | 5.55 | 302.5 |
| 12-23 16:14Z | 89.1000 | 92.2300 | 92.6400 | 92.3900 | +2.48% | +2.93% | +2.66% | 0.920 | 2.00 | 0.990 | 1.00 | 0.910 | 1.0 | 16.25 | 313.2 |
| 12-23 17:16Z | 89.2600 | 92.2300 | 92.6400 | 92.3900 | +2.48% | +2.93% | +2.66% | 0.670 | 1.00 | 0.990 | 1.00 | 0.910 | 1.0 | 17.27 | 314.3 |
| 12-23 17:46Z | 89.1600 | 92.2300 | 92.6400 | 92.3900 | +2.48% | +2.93% | +2.66% | 0.670 | 1.00 | 0.990 | 1.00 | 0.910 | 1.0 | 17.78 | 314.8 |

### 4f. WTI HIGHM T84 (KXWTIHIGHM-31DEC26-T84), the fastest agreement (state changes only)

rung K:KXWTIHIGHM-31DEC26-T84: 157 frames listed (157 with a YES bid), first 12-19 23:36Z, last 12-23 17:46Z. Perp = WTI, kind hi, barrier 84, window opens 12-09 22:20Z.

Every frame where the row differs from the previous in (C bucket, W bucket, bid >= 0.90, bid listed, ask listed), plus first and last, plus every frame from 12-22 14:20Z to 12-22 17:20Z.

| frame | perp ref | extreme C | extreme W | extreme CB | overshoot C | overshoot W | overshoot CB | YES bid | bid size | YES ask | ask size | last trade | vol24 | candle lag h | age C h |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 12-19 23:36Z | 81.1100 | 82.2300 | 82.5000 | 82.2300 | -2.11% | -1.79% | -2.11% | 0.320 | 4.75 | 0.380 | 200.00 | 0.330 | 14.1 | 25.61 | - |
| 12-22 14:42Z | 83.8100 | 83.6200 | 83.6200 | 84.9200 | -0.45% | -0.45% | +1.10% | 0.650 | 3.00 | 0.970 | 5.00 | 0.950 | 273.0 | 1.70 | - |
| 12-22 15:13Z | 84.1600 | 84.7400 | 85.0400 | 84.9200 | +0.88% | +1.24% | +1.10% | 0.960 | 2000.00 | 0.970 | 5.00 | 0.950 | 273.0 | 1.23 | 1.2 |
| 12-22 15:44Z | 84.6400 | 84.7400 | 85.0400 | 84.9200 | +0.88% | +1.24% | +1.10% | 0.960 | 2000.00 | 0.970 | 5.00 | 0.950 | 273.0 | 1.74 | 1.7 |
| 12-22 16:14Z | 84.5900 | 84.7400 | 85.0400 | 84.9200 | +0.88% | +1.24% | +1.10% | 0.960 | 2000.00 | - | 0.00 | 0.990 | 593.0 | 1.25 | 2.2 |
| 12-22 16:45Z | 84.2200 | 84.7400 | 85.0400 | 84.9200 | +0.88% | +1.24% | +1.10% | 0.960 | 2000.00 | - | 0.00 | 0.990 | 593.0 | 1.77 | 2.8 |
| 12-22 17:16Z | 84.0700 | 84.7400 | 85.0400 | 84.9200 | +0.88% | +1.24% | +1.10% | 0.960 | 2000.00 | - | 0.00 | 0.990 | 593.0 | 1.28 | 3.3 |
| 12-23 17:46Z | 81.3200 | 84.7400 | 85.0400 | 84.9200 | +0.88% | +1.24% | +1.10% | 0.990 | 130.00 | - | 0.00 | 0.980 | 55.6 | 17.78 | 27.8 |

## 5. Extremes at the last frame, per underlying and kind (what the tables above used)

| und | kind | perp ref at last frame | window extreme C (candle ts) | extreme W (candle ts) | extreme CB | candle lag h | n closes in window |
|---|---|---|---|---|---|---|---|
| WTI | hi | 81.3200 | 84.7400 (candle 12-22 14:00Z) | 85.0400 (candle 12-22 14:00Z) | 84.9200 | 17.78 | 206 |
| WTI | lo | 81.3200 | 75.3900 (candle 12-15 17:00Z) | 75.1600 (candle 12-15 17:00Z) | 75.3900 | 17.78 | 206 |
| Brent | hi | 89.1600 | 92.2300 (candle 12-22 14:00Z) | 92.6400 (candle 12-22 14:00Z) | 92.3900 | 17.78 | 204 |
| Brent | lo | 89.1600 | 82.2400 (candle 12-15 17:00Z) | 81.9800 (candle 12-15 17:00Z) | 82.2400 | 17.78 | 204 |
| Gold | hi | 3609.2000 | 3829.7000 (candle 12-09 23:00Z) | 3843.5000 (candle 12-10 00:00Z) | 3829.7000 | 17.78 | 312 |
| Gold | lo | 3609.2000 | 3572.7000 (candle 12-22 13:00Z) | 3568.4000 (candle 12-22 14:00Z) | 3572.7000 | 17.78 | 312 |
| Silver | hi | 41.7360 | 46.9870 (candle 12-09 23:00Z) | 47.1300 (candle 12-09 23:00Z) | 46.9870 | 17.78 | 312 |
| Silver | lo | 41.7360 | 40.8120 (candle 12-22 13:00Z) | 40.7280 (candle 12-22 14:00Z) | 40.7620 | 17.78 | 312 |
| Copper | hi | 5.4720 | 5.6873 (candle 12-09 23:00Z) | 5.6931 (candle 12-10 00:00Z) | 5.6873 | 17.78 | 212 |
| Copper | lo | 5.4720 | 5.2643 (candle 12-15 14:00Z) | 5.2499 (candle 12-15 15:00Z) | 5.2643 | 17.78 | 212 |
| NatGas | hi | 3.2220 | 3.7980 (candle 12-11 14:00Z) | 4.0000 (candle 12-14 00:00Z) | 3.7980 | 17.78 | 212 |
| NatGas | lo | 3.2220 | 3.1310 (candle 12-21 07:00Z) | 3.1310 (candle 12-21 07:00Z) | 3.1310 | 17.78 | 212 |

## 6. Reading rules (what this does and does not say)

- The snapshots list a subset of each ladder: a rung can be missing for hours between its first and last frame (see 'frames spanned' in section 3), so frames are conditional on the rung being listed; I cannot see why a rung is omitted.
- Every number is the MARKET's quote against the PERP's path. It is the market's belief about a Pyth one-minute-close touch, not what Pyth printed; the Pyth series is not in the repo.
- Nothing settles before 2026-12-31: no outcome, hit rate or edge is measured or claimed here. A bid >= 0.90 is not evidence that the touch happened.
- The perp path is only a proxy for Pyth: the natgas perp sat 2-7% ABOVE the Pyth settle on six settled days (p8-natgas-settle-offset-2026-12-22.md) and that offset moved by 4 points in a week; gold, silver, copper basis was inside +-0.4%, brent -0.6..-1.0% (p5-pyth-basis-2026-12-22.out.txt, daily-ladder fits, not the monthly markets).
- C is the perp's hourly close, W its hourly wick (upper bound), CB adds the engine's 30-min bar refs. The Pyth extreme can lie above all of them (a one-minute close inside an hour) or below them (basis).
