# Gold settlement basis: KXGOLDD settlement series vs the gold perp ref and mid (measurement note, 2026-12-22)

Desk P6, quant research, request 1 of `pods/P6/desk/2026-12-22.md`. Read-only: nothing under `data/`, `engine/`, `fund/`, `config/`, `scripts/`, `tests/` was touched, no Kalshi account tool was called, nothing committed.

**Rerun** (repo root, numpy and scipy, about 5 s, deterministic):

```
python3 research/notes/code/p6_gold_settlement_basis.py --extra-result K:KXGOLDD-26DEC2117-T3628=0     # the figures below
python3 research/notes/code/p6_gold_settlement_basis.py                                                  # ledger only
```

Every number in this note is copied from the script output reproduced in the Appendix, except where a sentence says otherwise. It reads `data/meta/settled.json`, `data/episodes/*/settlement.json`, `data/meta/perp_tape.json`, `data/cache/perp_candles.json` and `data/snaps/*/*.json.gz`.

**One input is not in the ledger.** `settled.json` and the episode files hold only two settled KXGOLDD rungs, both YES (T3608, T3618), which bound the settlement only from below. The upper bound (T3628 settled NO) was read from the public Kalshi `get_market` tool (status finalized, `result: no`, fetched 2026-12-22 01:52Z) and enters the script through `--extra-result`, flagged EXTERNAL in its tables. Without it the interval is open above and nothing here can show where the settlement sat. Anyone can re-check it with `get_market KXGOLDD-26DEC2117-T3628`.

## 0. What the sample is (read this before the numbers)

- **There is one settled KXGOLDD close, 12-21 22:00Z (a Monday).** Section 0 of the Appendix lists every KXGOLDD close in the frames: 12-21 and 12-22 22:00Z. 12-19 and 12-20 are Saturday and Sunday (no close), and the first frame (12-19 23:36Z) is after the relaunch. The 12-22 close is in the future (last frame 12-22 01:23Z), so it has no settlement and no frame in its last 90 minutes yet. **n = 1 close, 3 frames in its last 90 minutes.** Nothing below is statistically significant; the requested "per day" tables have one row each.
- **The settlement is known only to an interval, (3618, 3628]**: $10 wide, because the rung step is $10. YES at K means S* > K strictly; NO at K means S* <= K.
- The perp tape stamps rows with the engine's fetch time (2-min cadence), and frame quotes are fetched over the 1-2 minutes after the frame `ts`; so "the level at 22:00Z" carries tens of seconds of timing noise, which at this hour is of the order of a dollar of gold (compare the tape path in Appendix section 2).

## 1. Findings

**Task 1: the interval.** 12-21 close: highest settled-YES strike 3618, lowest settled-NO strike 3628, so **3618 < S* <= 3628, width $10** (ledger alone: S* > 3618, unbounded above).

**Task 2: perp level vs the interval** (tape row at or before T; Appendix section 2 has the frame and candle versions too).

| T | ref $ | mid $ | ref - interval midpoint | mid - interval midpoint | ref / mid inside (3618, 3628]? |
|---|---|---|---|---|---|
| 22:00:00 (row 22:00:00) | 3618.80 | 3620.65 | -4.20 | -2.35 | both inside |
| 21:30 (row 21:29:12) | 3618.20 | 3620.05 | -4.80 | -2.95 | both inside |
| 21:00 (row 20:58:54) | 3617.90 | 3619.40 | -5.10 | -3.60 | ref 0.10 below the interval; mid inside |

- Neither ref nor mid is excluded at 22:00 or 21:30. The only exclusion is ref at 21:00 by 0.10 (S* is at least 0.10 above that ref, which is nothing: ref moved up through the interval within the hour). So **the data give a lower bound on |S* - ref| of 0.10 at most**, and cannot say whether ref or mid was the better centre; the $10 interval is wider than any basis we are trying to measure. The +-$2 and +-$5 band tests all come out "partly" (the interval cannot be placed inside or outside the band): uninformative by construction.
- Both candidate centres sit at the bottom of the interval: ref -4.20 and mid -2.35 below the midpoint at 22:00. That is a statement about where the interval is, not about the settlement (S* could be 3618.01).
- The perp's own hourly candle close at the 22:00 label was 3619.60 (perp trade price, not the settlement feed), inside the interval too.
- **mid sits above ref on the perp, persistently**: whole 24 h tape (n=745) median 1.30, mean 1.29, 5th to 95th percentile 0.70 to 1.90; in the 21:00-21:55Z window 1.25 to 1.85 (mean 1.57, n=28), which reproduces the LESSONS P8-03 "$1.1-1.6" gap. This is a perp premium to its index, not a settlement basis: the data cannot say whether Pyth sits with ref or with mid. A bot centred on `ref` therefore sits about $1.3 below where the perp trades, whatever the settlement source does.

**Task 3: the ladder's own view of the level** (implied level - ref/0.001, zero-drift lognormal, 7-day trading-hour vol 0.243 as of each frame; variants V7x0.75, V7x1.25, VI and VJ in the Appendix):

| frame (min to close) | bucket | rungs | n | implied - ref $ (V7) | range over vol variants | implied - mid $ (V7) | S* - implied, lower bound $ |
|---|---|---|---|---|---|---|---|
| 20:44:53 (75.1) | 90-60 | 3 | 1 | -0.96 | -1.03 to -0.96 | -2.11 | 1.16 |
| 21:16:06 (43.9) | 60-30 | 2 | 1 | +1.15 | +0.75 to +1.39 | -0.45 | 0.00 (inside) |
| 21:47:11 (12.8) | 30-0 | 1 | 1 | -2.27 | -2.84 to -1.25 | -3.77 | 2.27 |

Pooled over the 3 frames (V7, F1): mean -0.69, median -0.96. With one frame per bucket, mean = median = min = max in every bucket row of Appendix section 3.

- **No stable sign.** The ladder-implied level was 0.96 below ref, 1.15 above, then 2.27 below. Across all vol variants the sign is the same within a frame, and flips between frames. Relative to mid it was below in all three (-2.11, -0.45, -3.77), which is the same $1.3-ish premium of mid over ref showing up as the ladder not following the perp's mid.
- **The ladder was priced at a much lower vol than the 7-day realised in the 20:44 frame:** ladder-implied vol 0.134 (centre ref, 3 rungs), against 0.243 realised; the 7-day-vol fit has rmse 10.73c on those 3 rungs against 0.72c at 0.134. The 12-21 ladder at 75 minutes was a narrow distribution. VI for the later frames is carried forward from that frame (0.134, the latest frame with at least 3 rungs), so it is not an independent estimate at 21:16 and 21:47. The joint fit VJ exists only at 20:44 (vol 0.130, level -0.97 against ref) and is weakly identified.
- **Against the outcome**, the ladder's 21:47 level was below the realised interval by at least 2.27 (V7), 1.25 (VI); ref at that frame was 3618.00, mid 3619.50. These are single draws of a 13-minute-ahead level (sd of the order of the $4-5 shown in Appendix section 4 for 0.25 h), so an error of $2.3 is about half a standard deviation of gold itself, not evidence of a basis.
- **The 20:44 near miss** (T3618 YES at 0.43, the +3.9c point edge in the desk note): in the 20:44:53 frame T3618 quoted 0.40/0.43, the ladder-implied level was 0.96 below ref, and the rung settled YES (S* > 3618). One coin-flip outcome at p about 0.42; it neither confirms nor refutes the edge.

**Dollars to cents** (Appendix section 4; ATM digital under the 7-day vol 0.241 and the latest frame's level; the slope is the only part that depends on the vol): **4.3c per $1 at 1.0 h to close, 6.1c at 0.5 h, 8.6c at 0.25 h, 13.6c at 0.1 h.** Desk P6's "about 7c per $1" sits between the 0.5 h and 0.25 h rows. The measured scales convert as: mid-minus-ref median $1.30 = 5.6c at 1 h and 11.1c at 0.25 h; mean |ladder-implied - ref| $1.46 = 6.3c at 1 h and 12.5c at 0.25 h. P6-03's `edge_min` is 5c, which is inside the cents of one dollar of gold for the whole last hour.

## 2. Verdict (3 sentences)

1. On one settled close (n = 1 close, 3 frames, nothing significant) the settlement lies in (3618, 3628] and the data cannot separate ref from mid or give a signed ref-to-settlement basis: both were inside the interval at 22:00 (ref -4.20 and mid -2.35 against its midpoint), the only exclusion is ref by 0.10 at 21:00, and the ladder-implied level minus ref came out -0.96, +1.15, -2.27, with no stable sign. 2. The one systematic number is on the perp, not at settlement: mid sits about $1.30 above ref (median over 745 tape rows, $1.25-1.85 in the pre-close window), worth 5.6c of ATM fair at 1 h to close and 11.1c at 0.25 h, and the ladder's own level departs from ref by about $1.5 in absolute terms (6-12c in the last hour), so an edge below about 6c at 1 h or 12c at 0.25 h is the same size as the level uncertainty. 3. I would not add a signed basis term (no sign or size is supported), but a bot pricing a rung off `ref` should (a) abstain whenever model edge < delta_c per $1 of gold x about $1.5 (that is, when the edge comes from the level, which is every near-ATM rung in the last hour, and vol-independent), (b) measure on each new close until a usable sample exists (my suggestion: at least 10 settled intervals) (the 12-22 close is the next; with a $10 rung step, the interval stays coarse, so pair it with the public settled results of every rung), and (c) cap probe size until then.

## 3. Variants tried

- Rung filters: F1 (two-sided, spread <= 5c, mid in [0.03, 0.97]; the filter of `gold_vol_calibration.py` section 4) and F2 (two-sided, mid in [0.02, 0.98]). F2 differed from F1 in 0 of 3 frames, so all rows are F1.
- Vol: V7 (trailing 7-day trading-hour realised, as of the frame, candle `ts` as end label; 0.243 in all 3 frames; with ts as start label 0.242/0.241/0.241), V7 x 0.75 and x 1.25, VI (ladder-implied at centre ref, latest frame with >= 3 rungs), VJ (joint level and vol, >= 3 rungs: only the 20:44 frame).
- Level sources for Task 2: tape, frame, hourly perp candle close.
- Not tried: a Pyth series (none in `data/`); mid-price weighting by depth; fits that include one-sided rungs.

## 4. Could not verify

- The settlement source itself: no Pyth 3712 data in `data/`, so S* is only bounded by rung results, never observed. The T3628 NO result is an external read (see top).
- Whether the tape timestamps (engine fetch time) line up with the 1-minute candle at 22:00:00Z to better than tens of seconds; the tape path shows ref moving by up to 0.9 within 2 minutes (3618.80 at 22:00:00, 3619.70 at 22:02:00).
- The 12-22 close: no data yet. Rerun the script after 22:12Z on 12-22 (settled.json is updated by the engine; add the public `result` of any rung the ledger lacks via `--extra-result`) and the per-bucket tables fill with a second row set.
- Per-bucket statistics (n, mean, median, min, max) are degenerate: one frame per bucket.

## Appendix: full script output

## p6_gold_settlement_basis output (all numbers below are printed by this script)

Inputs: 98 frames 12-19 23:36 to 12-22 01:23 UTC; perp tape 745 rows 12-21 01:50 to 12-22 01:44 UTC (fields [ts,bid,ask,last,ref], 2-min cadence, max gap 152 s); hourly candles 715 rows, last ts 12-22 00:00 UTC.

### 0. Which KXGOLDD closes exist in the ledger

| close (UTC) | weekday | event id(s) | closed before last frame? |
|---|---|---|---|
| 2026-12-21 22:00 | Mon | K:KXGOLDD-26DEC2117 | yes |
| 2026-12-22 22:00 | Tue | K:KXGOLDD-26DEC2217 | NO (future) |

Other gold-series markets with a close at or before the last frame: none. First frame: 12-19 23:36 UTC. There is no KXGOLDD event closing on 12-19 or 12-20 in any frame (those are Sat/Sun; the series has no weekend close, and the first frame is after the relaunch).

Settled KXGOLDD results found (`3`):

| market | result (1=YES) | source |
|---|---|---|
| K:KXGOLDD-26DEC2117-T3608 | 1 | ledger data/meta/settled.json (settled at 12-21 22:11:59Z) |
| K:KXGOLDD-26DEC2117-T3618 | 1 | ledger data/meta/settled.json (settled at 12-21 22:11:59Z) |
| K:KXGOLDD-26DEC2117-T3628 | 0 | EXTERNAL (not in ledger): --extra-result |

### 1. Settlement interval per close

**ledger only**

| close | event | highest settled-YES strike lo (S* > lo) | lowest settled-NO strike hi (S* <= hi) | bound | width $ | settled rungs used |
|---|---|---|---|---|---|---|
| 12-21 22:00Z | K:KXGOLDD-26DEC2117 | 3618 | none | (lo, hi] | unbounded above | 2 YES / 0 NO rungs |
| 12-22 22:00Z | K:KXGOLDD-26DEC2217 | - | - | no settled rung | - | - |

**ledger + external results**

| close | event | highest settled-YES strike lo (S* > lo) | lowest settled-NO strike hi (S* <= hi) | bound | width $ | settled rungs used |
|---|---|---|---|---|---|---|
| 12-21 22:00Z | K:KXGOLDD-26DEC2117 | 3618 | 3628 | (lo, hi] | 10 | 2 YES / 1 NO rungs |
| 12-22 22:00Z | K:KXGOLDD-26DEC2217 | - | - | no settled rung | - | - |

### 2. Perp underlying vs the settlement interval at close, close-30 min, close-60 min

Perp sources: TAPE = last tape row with ts <= T (2-min cadence; ts is the engine's fetch time, so +-30 s of timing noise is possible); FRAME = last 30-min snapshot with ts <= T (its age is shown); CANDLE = close of the hourly perp candle whose end-label is T (perp trade price, not the settlement feed). `ref-mid_S*` = ref minus the interval midpoint; `excl` = lower bound on |S* - level| when the level lies outside (lo, hi] (positive = S* above the level).

#### K:KXGOLDD-26DEC2117 (close 12-21 22:00 UTC), interval 3618 < S* <= 3628 (variant: ledger + external results)

| T | T (UTC) | source | row ts | level | $ | level - interval mid | excl: S* - level lower bound | band +-$2 | band +-$5 |
|---|---|---|---|---|---|---|---|---|---|
| close | 22:00:00 | TAPE | 22:00:00 (age 0s) | ref | 3618.80 | -4.20 | 0 (inside) | partly | partly |
| close | 22:00:00 | TAPE | 22:00:00 (age 0s) | mid | 3620.65 | -2.35 | 0 (inside) | partly | partly |
| close | 22:00:00 | TAPE | 22:00:00 (age 0s) | last/candle | 3620.70 | -2.30 | 0 (inside) | partly | partly |
| close | 22:00:00 | FRAME | 21:47:11 (age 768s) | ref | 3618.00 | -5.00 | 0 (inside) | partly | partly |
| close | 22:00:00 | FRAME | 21:47:11 (age 768s) | mid | 3619.50 | -3.50 | 0 (inside) | partly | partly |
| close | 22:00:00 | FRAME | 21:47:11 (age 768s) | last/candle | 3619.70 | -3.30 | 0 (inside) | partly | partly |
| close | 22:00:00 | CANDLE | 22:00:00 (age 0s) | last/candle | 3619.60 | -3.40 | 0 (inside) | partly | partly |
| close-30m | 21:30:00 | TAPE | 21:29:12 (age 48s) | ref | 3618.20 | -4.80 | 0 (inside) | partly | partly |
| close-30m | 21:30:00 | TAPE | 21:29:12 (age 48s) | mid | 3620.05 | -2.95 | 0 (inside) | partly | partly |
| close-30m | 21:30:00 | TAPE | 21:29:12 (age 48s) | last/candle | 3620.20 | -2.80 | 0 (inside) | partly | partly |
| close-30m | 21:30:00 | FRAME | 21:16:06 (age 833s) | ref | 3619.40 | -3.60 | 0 (inside) | partly | partly |
| close-30m | 21:30:00 | FRAME | 21:16:06 (age 833s) | mid | 3621.00 | -2.00 | 0 (inside) | partly | partly |
| close-30m | 21:30:00 | FRAME | 21:16:06 (age 833s) | last/candle | 3621.20 | -1.80 | 0 (inside) | partly | partly |
| close-60m | 21:00:00 | TAPE | 20:58:54 (age 66s) | ref | 3617.90 | -5.10 | 0.10 | partly | partly |
| close-60m | 21:00:00 | TAPE | 20:58:54 (age 66s) | mid | 3619.40 | -3.60 | 0 (inside) | partly | partly |
| close-60m | 21:00:00 | TAPE | 20:58:54 (age 66s) | last/candle | 3619.20 | -3.80 | 0 (inside) | partly | partly |
| close-60m | 21:00:00 | FRAME | 20:44:53 (age 906s) | ref | 3617.80 | -5.20 | 0.20 | partly | partly |
| close-60m | 21:00:00 | FRAME | 20:44:53 (age 906s) | mid | 3618.95 | -4.05 | 0 (inside) | partly | partly |
| close-60m | 21:00:00 | FRAME | 20:44:53 (age 906s) | last/candle | 3619.10 | -3.90 | 0 (inside) | partly | partly |
| close-60m | 21:00:00 | CANDLE | 21:00:00 (age 0s) | last/candle | 3619.10 | -3.90 | 0 (inside) | partly | partly |

Tape path around the close (fetch-time stamped). `in (lo,hi]` tests the level itself:

| tape ts | ref $ | mid $ | last $ | mid-ref $ | ref in (lo,hi] | mid in (lo,hi] |
|---|---|---|---|---|---|---|
| 21:51:14 | 3618.90 | 3620.70 | 3620.80 | 1.80 | yes | yes |
| 21:53:14 | 3618.90 | 3620.65 | 3620.80 | 1.75 | yes | yes |
| 21:55:14 | 3619.10 | 3620.85 | 3621.00 | 1.75 | yes | yes |
| 21:56:00 | 3619.30 | 3621.25 | 3621.40 | 1.95 | yes | yes |
| 21:58:00 | 3619.00 | 3620.95 | 3620.80 | 1.95 | yes | yes |
| 22:00:00 | 3618.80 | 3620.65 | 3620.70 | 1.85 | yes | yes |
| 22:02:00 | 3619.70 | 3620.60 | 3620.80 | 0.90 | yes | yes |
| 22:04:00 | 3619.80 | 3620.35 | 3620.50 | 0.55 | yes | yes |
| 22:06:00 | 3619.70 | 3620.40 | 3620.50 | 0.70 | yes | yes |

Last 30 min before close (16 tape rows): ref inside the interval in 6, mid inside in 13; ref min/max $3615.60/$3619.30, mid min/max $3616.85/$3621.25.

### mid - ref on the whole tape (gold perp, $)

n=745, mean 1.29, median 1.30, 5/25/75/95 pct 0.70/1.10/1.30/1.55/1.90; by hour-of-day for 21:00-22:00Z rows: n=31 mean 1.60.

mid - ref over 21:00-21:55Z tape rows (the window LESSONS P8-03 quotes as $1.1-1.6): n=28, min 1.25, mean 1.57, max 1.85.

Tape spans 12-21 01:50 to 12-22 01:44 UTC, so it holds the 21:00-22:00Z window of 1 close(s).

### 3. Ladder-implied perp level vs ref in the last 90 minutes before each close

Fit: one free parameter, the level L, minimising sum (mid_i - P_lognormal(L, K_i, h, vol))^2 over the rungs that pass the filter; zero drift; h = trading hours from the frame `ts` to close. Variants: **V7** vol = trailing 7-day trading-hour realised vol from hourly candles ended by the frame ts; **VI** vol = ladder-implied vol, fitted with the centre at ref on the most recent frame (same close, ts <= this frame) that has >= 3 filtered rungs (no look-ahead; n/a if none); **VJ** joint free level and vol when >= 3 rungs (weakly identified, shown for completeness). Filters: **F1** two-sided, spread <= 5c, mid in [0.03, 0.97]; **F2** two-sided, mid in [0.02, 0.98]. Quotes in a frame are fetched over the 1-2 minutes after its ts (LESSONS: 91-121 s), so a frame's time to close is up to about 2 minutes too long.

#### K:KXGOLDD-26DEC2117 (close 12-21 22:00 UTC): 3 frame(s) in the last 90 min

Frame 20:44:53: 7d trading-hour vol 0.243 (n=117 returns, last candle 0.7 h before the frame; if candle ts were START-labelled: 0.242); ladder-implied vol (centre ref) used for VI: 0.134 (from the 20:44 frame).
Frame 21:16:06: 7d trading-hour vol 0.243 (n=117 returns, last candle 0.3 h before the frame; if candle ts were START-labelled: 0.241); ladder-implied vol (centre ref) used for VI: 0.134 (from the 20:44 frame).
Frame 21:47:11: 7d trading-hour vol 0.243 (n=117 returns, last candle 0.8 h before the frame; if candle ts were START-labelled: 0.241); ladder-implied vol (centre ref) used for VI: 0.134 (from the 20:44 frame).

Frames where the F2 rung set differs from F1: 0 of 3 (F2 rows are printed only for those).

| frame ts | min to close | bucket | filter | rungs | vol | implied level $ | ref $ | mid $ | implied - ref $ | implied - mid $ | fit rmse (c) | implied - interval mid $ | S* - implied: lower bound $ |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 20:44:53 | 75.1 | 90-60 | F1 | 3 | V7 (0.243) | 3616.84 | 3617.80 | 3618.95 | -0.96 | -2.11 | 10.73 | -6.16 | 1.16 |
| 20:44:53 | 75.1 | 90-60 | F1 | 3 | V7x0.75 (0.182) | 3616.82 | 3617.80 | 3618.95 | -0.98 | -2.13 | 5.26 | -6.18 | 1.18 |
| 20:44:53 | 75.1 | 90-60 | F1 | 3 | V7x1.25 (0.304) | 3616.77 | 3617.80 | 3618.95 | -1.03 | -2.18 | 14.95 | -6.23 | 1.23 |
| 20:44:53 | 75.1 | 90-60 | F1 | 3 | VI (0.134) | 3616.82 | 3617.80 | 3618.95 | -0.98 | -2.13 | 0.72 | -6.18 | 1.18 |
| 20:44:53 | 75.1 | 90-60 | F1 | 3 | VJ (0.130) | 3616.83 | 3617.80 | 3618.95 | -0.97 | -2.12 | 0.69 | -6.17 | 1.17 |
| 21:16:06 | 43.9 | 60-30 | F1 | 2 | V7 (0.243) | 3620.55 | 3619.40 | 3621.00 | 1.15 | -0.45 | 12.60 | -2.45 | 0.00 |
| 21:16:06 | 43.9 | 60-30 | F1 | 2 | V7x0.75 (0.182) | 3620.79 | 3619.40 | 3621.00 | 1.39 | -0.21 | 6.92 | -2.21 | 0.00 |
| 21:16:06 | 43.9 | 60-30 | F1 | 2 | V7x1.25 (0.304) | 3620.15 | 3619.40 | 3621.00 | 0.75 | -0.85 | 16.55 | -2.85 | 0.00 |
| 21:16:06 | 43.9 | 60-30 | F1 | 2 | VI (0.134) | 3620.58 | 3619.40 | 3621.00 | 1.18 | -0.42 | 1.27 | -2.42 | 0.00 |
| 21:47:11 | 12.8 | 30-0 | F1 | 1 | V7 (0.243) | 3615.73 | 3618.00 | 3619.50 | -2.27 | -3.77 | 0.00 | -7.27 | 2.27 |
| 21:47:11 | 12.8 | 30-0 | F1 | 1 | V7x0.75 (0.182) | 3616.30 | 3618.00 | 3619.50 | -1.70 | -3.20 | 0.00 | -6.70 | 1.70 |
| 21:47:11 | 12.8 | 30-0 | F1 | 1 | V7x1.25 (0.304) | 3615.16 | 3618.00 | 3619.50 | -2.84 | -4.34 | 0.00 | -7.84 | 2.84 |
| 21:47:11 | 12.8 | 30-0 | F1 | 1 | VI (0.134) | 3616.75 | 3618.00 | 3619.50 | -1.25 | -2.75 | 0.00 | -6.25 | 1.25 |

Rungs used per frame (F1): 20:44: 3608@0.945(0.94/0.95), 3618@0.415(0.40/0.43), 3628@0.035(0.03/0.04); 21:16: 3618@0.725(0.72/0.73), 3628@0.030(0.02/0.04); 21:47: 3618@0.300(0.28/0.32)

- **K:KXGOLDD-26DEC2217 (close 12-22 22:00 UTC): no frame in the 90 minutes before the close** (last frame 12-22 01:23 UTC); the close is in the future.

### Summary by minutes-to-close bucket (implied level - ref/0.001, $)

| event | filter | vol | bucket | n frames | mean | median | min | max | mean implied - mid |
|---|---|---|---|---|---|---|---|---|---|
| K:KXGOLDD-26DEC2117 | F1 | V7 | 90-60 | 1 | -0.96 | -0.96 | -0.96 | -0.96 | -2.11 |
| K:KXGOLDD-26DEC2117 | F1 | V7 | 60-30 | 1 | 1.15 | 1.15 | 1.15 | 1.15 | -0.45 |
| K:KXGOLDD-26DEC2117 | F1 | V7 | 30-0 | 1 | -2.27 | -2.27 | -2.27 | -2.27 | -3.77 |
| K:KXGOLDD-26DEC2117 | F1 | V7x0.75 | 90-60 | 1 | -0.98 | -0.98 | -0.98 | -0.98 | -2.13 |
| K:KXGOLDD-26DEC2117 | F1 | V7x0.75 | 60-30 | 1 | 1.39 | 1.39 | 1.39 | 1.39 | -0.21 |
| K:KXGOLDD-26DEC2117 | F1 | V7x0.75 | 30-0 | 1 | -1.70 | -1.70 | -1.70 | -1.70 | -3.20 |
| K:KXGOLDD-26DEC2117 | F1 | V7x1.25 | 90-60 | 1 | -1.03 | -1.03 | -1.03 | -1.03 | -2.18 |
| K:KXGOLDD-26DEC2117 | F1 | V7x1.25 | 60-30 | 1 | 0.75 | 0.75 | 0.75 | 0.75 | -0.85 |
| K:KXGOLDD-26DEC2117 | F1 | V7x1.25 | 30-0 | 1 | -2.84 | -2.84 | -2.84 | -2.84 | -4.34 |
| K:KXGOLDD-26DEC2117 | F1 | VI | 90-60 | 1 | -0.98 | -0.98 | -0.98 | -0.98 | -2.13 |
| K:KXGOLDD-26DEC2117 | F1 | VI | 60-30 | 1 | 1.18 | 1.18 | 1.18 | 1.18 | -0.42 |
| K:KXGOLDD-26DEC2117 | F1 | VI | 30-0 | 1 | -1.25 | -1.25 | -1.25 | -1.25 | -2.75 |

All frames pooled over all closes (V7, F1): n=3 mean -0.69 median -0.96

### 4. Dollars of level in cents of at-the-money rung fair

Digital at the money (strike = level) under the zero-drift lognormal: dP/dL = phi(d)/sd, sd = vol * L * sqrt(h/8760). Level L = ref of the latest frame (12-22 01:23 UTC, $3608.30), vol = 7d trading-hour realised as of that frame (0.241). Hours to close h is the only free input.

| h to close | sd of S at close $ | c per $1 | 1 dollar ($1.00) = c | median mid-ref (tape) ($1.30) = c | mean |implied-ref| (V7,F1) ($1.46) = c | interval mid - ref at close ($4.20) = c |
|---|---|---|---|---|---|---|
| 1.5 | 11.40 | 3.5 | 3.5 | 4.5 | 5.1 | 14.7 |
| 1.0 | 9.31 | 4.3 | 4.3 | 5.6 | 6.3 | 18.0 |
| 0.5 | 6.58 | 6.1 | 6.1 | 7.9 | 8.9 | 25.5 |
| 0.25 | 4.65 | 8.6 | 8.6 | 11.1 | 12.5 | 36.0 |
| 0.1 | 2.94 | 13.6 | 13.6 | 17.6 | 19.8 | 56.9 |

Basis scales used (all measured above): 1 dollar = $1.00; median mid-ref (tape) = $1.30; mean |implied-ref| (V7,F1) = $1.46; interval mid - ref at close = $4.20.

Closes with settled rungs and frames in the window: 1. Frames per bucket per close are listed in the table above; the per-bucket 'mean/median/min/max' are therefore single frames.

