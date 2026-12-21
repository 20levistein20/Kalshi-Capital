# P4 m2 ladder-anchor eligibility (recorded frames), 2026-12-21

Question: with the m2 walk starting from the nearest-closing open KXAAAGASD ladder's 0.5 crossing, how often can the
bot trade (walked forecast vs a later ladder's own median: 2c <= |shift| <= 4c)? Read-only analysis of `data/`; no repo
files except this note were touched. Calls the strategy's own `walk`, `rbob_at`, `implied_median` (margin 0.95, lag 5, k_up 0.10, k_down 0.05).

## Data and method
- 52 frames (`data/snaps`), 2026-12-19 23:36 to 2026-12-21 01:50 UTC, about 30-min spacing (gaps at 12-20 05-13h are real). The snaps drop vol24=0 markets and many rungs are one-sided (yb or ya is None), so the 0.5 crossing is often undefined (see below).
- RBOB: `perp_bars.json` has only 54 bars (12-19 23:30 on). I stitched hourly closes from `perp_candles.json` (12-10 to 12-19 23:00) in front of them. Two variants: (a) bar `mid` (what the bot's `perp_hist(res="bars")` returns), (b) bar `ref`. Candles are ref-like. Bars used per frame: only those with ts <= frame time (no look-ahead); "last" = latest such bar.
- Anchor: min close over open D events with close - now > 900 s; median = `implied_median` with both-sided rungs only (strict, the bot's behaviour).
- Event pairs: every open D/W/M event closing after the anchor. W-26DEC21 closes at the same instant as D-26DEC21 (12-21 04:59), so it is never "later"; I report it separately (drift 0).

## Headline counts
| item | count |
|---|---|
| frames | 52 |
| frames with no open D event (D-21 not listed yet, 12-20 05:10-12:49) | 16 |
| frames with open D event but no usable 0.5 crossing (rungs one-sided / missing) | 18 |
| frames with a usable anchor (strict) | 18 (12-20 00:37 and 12-20 13:19-12-21 00:01, with gaps) |
| anchor frames with a later W event | 1 (12-20 00:37; its W-21 median undefined: one-sided) |
| **frame/event pairs with 2c <= abs(shift) <= 4c** | **0 (any RBOB variant)** |
| pairs with any later D (D-22 etc.) | 0 (never listed) |
| pairs with M-31 (not in the bot's SERIES, never traded) | 17 strict-anchor frames; abs shift 0.7-1.1c using bar-mid, 4.2-5.3c (> max_gap) using ref / after the 12-20 22:xx reopen |

Lenient variant (missing bid -> 0, missing ask -> 1; crude, 36 anchor frames): still 0 pairs in [2,4]c. The one W case (12-19 23:36-12-20 04:40, anchor D-20, W-21 one day later): drift -0.29c, ladder median 3.3364-3.3373 vs anchor 3.3425, shift +0.2 to +0.3c.

### W with the same close as the anchor (drift = 0, shift = anchor - W median)
Only 6 frames have a two-sided W crossing: 12-20 13:49 to 15:21 and 21:58. Anchor 3.3376-3.3380 vs W median 3.3360-3.3363 (3.3350 at 21:58): shift +0.1 to +0.3c, i.e. well under 2c. This is the "anchor event itself" case, never tradable by design.

### Anchor / drift / shift examples (cents, strict anchor, M-31 only)
| frame (UTC) | anchor | anchor event | M-31 median | drift to 12-31 (bar mid) | shift mid | drift (ref) | shift (ref) |
|---|---|---|---|---|---|---|---|
| 12-20 00:37 | 3.3425 | D-20 | 3.3394 | +0.71 | +1.03 | +4.39 | +4.70 |
| 12-20 13:19 | 3.3380 | D-21 | 3.3415 | +1.08 | +0.73 | +4.78 | +4.43 |
| 12-20 16:23 | 3.3379 | D-21 | 3.3398 | +1.09 | +0.90 | +4.78 | +4.60 |
| 12-20 21:58 | 3.3375 | D-21 | 3.3382 | +1.11 | +1.03 | +4.81 | +4.74 |
| 12-20 23:30 | 3.3375 | D-21 | 3.3323 | +4.52 | +5.04 | +4.90 | +5.42 |
| 12-21 00:01 | 3.3375 | D-21 | 3.3323 | +4.60 | +5.12 | +4.98 | +5.50 |
Side if it were tradable: shift positive = buy YES (walk above ladder). The two 12-20 23:30/12-21 00:01 frames exceed max_gap (0.04) and M is outside the bot's series anyway.

## Mini time series
AAA level implied by the nearest daily ladder: 3.3425 (D-20, flat 12-19 23:36 to 12-20 04:40); then D-21 3.3380 (12-20 13:19), 3.3376-3.3380 through the day, 3.3375 from 12-20 21:58 to 12-21 00:01. Drift of -0.5c across the settlement; the intraday wiggle is <0.05c (ladder strikes are 5c apart, crossing is interpolated).

RBOB perp ref ($/gal, daily mean): 12-10 2.475; 12-11 2.398; 12-14 2.364; 12-15 2.327 (low 2.290); 12-16 2.364; 12-17 2.446; 12-18 2.456; 12-19/20 2.4641 (flat: weekend, no futures trading); 12-21 2.467. Up ~14c from 12-15 to 12-18, flat since. Bar `mid` was 2.3847 for the whole weekend because the book is wide (bid 2.27 / ask 2.4994), 8c below ref; it snapped to ~2.465 only from 12-20 22:59. A bot that reads bar mid sees RBOB 8c low until then.

## Observed margin vs margin_prior 0.95
Margin the bot learns = anchor level - RBOB(close - 5d) (candle/ref series):
- D-20 anchor 3.3425 vs RBOB 12-15 04:59 (about 2.337): **1.005**
- D-21 anchor 3.3375 vs RBOB 12-16 04:59 (about 2.335): **1.002**
So observed 1.00 vs prior 0.95: the prior is **about 5c low** (equivalently observed is +5c).
But this is one AAA level observed twice and it is fragile. The same AAA level minus RBOB at other lags (D-21 anchor): lag 0d 0.872, 1d 0.873, 2d 0.876, 3d 0.884, 4d 0.905, **5d 1.002**, 6d 1.000, 7d 0.966, 10d 0.906. The 5-day figure sits on the 12-15 to 12-17 RBOB dip-and-jump and AAA did not follow it yet (still 3.34). Contemporaneous margin is about 0.87, which would be 8c *below* the prior. We cannot tell from two correlated points whether the true margin is 0.87 or 1.00.
Why it matters: M-31 drift (anchor 3.3375, ref RBOB 2.464, walk to 12-31) by margin: 0.80 -> -2.9c; 0.873 -> +0.2c; 0.95 -> +5.1c; 1.003 -> +8.6c; 1.05 -> +11.6c. Each 1c of margin error moves long-dated drift by about 0.6-0.7c, and at the prior the drift would already breach the 4c max_gap for far events. Drift from the D-21 anchor (3.3375, ref RBOB) at +1/+2/+3/+5/+7 days, cents:
| margin | +1d | +2d | +3d | +5d | +7d |
|---|---|---|---|---|---|
| 0.80 | -0.52 | -0.92 | -1.25 | -1.81 | -2.29 |
| 0.873 | -0.16 | -0.21 | -0.21 | -0.11 | +0.02 |
| 0.95 (prior) | +0.45 | +1.07 | +1.70 | +2.90 | +3.92 |
| 1.003 | +0.98 | +2.08 | +3.14 | +5.07 | +6.69 |
| 1.05 | +1.45 | +2.97 | +4.41 | +6.99 | +9.14 |
So with the prior, drift reaches 2c only 4+ days out, and a margin error of +-5c flips the sign/size of the drift; the |shift| >= 2c condition is then mostly decided by margin, not by market mispricing (anchor vs ladder median here differ by 0.1-0.3c).

## Caveats
- Only 18 anchor frames, 2 distinct anchor events, one weekend. They are autocorrelated; this is not a sample of 18 independent observations.
- No settled AAA history exists (data/meta/settled.json is empty), so margin, hindcast error and the rmse gate (`min_err`>=2) have no input yet; the real bot returns None from `forecast` until two prints are inferred, so it would not trade at all in these frames. My numbers ignore that gate and show only the shift arithmetic.
- Weekend RBOB is flat/stale (12-19 to 12-20 22:xx) which suppresses real drift; bar mid vs ref differ by 8c.
- Strict implied_median returned None in 18 of 34 frames with an open D event (0-2 two-sided rungs of 10-14); the lenient variant is a rough proxy only.
- Event availability: only D-20, D-21, W-21, M-31 were listed; no W-28 or D-22 yet, so weekday structure (W closing days after D) is untested.
- Margin conclusion rests on two correlated observations.
