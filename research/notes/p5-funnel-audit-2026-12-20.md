# P5 funnel audit, 2026-12-20 (P5-01 reflection max/min, P5-02 touch and race)

Author: analyst subagent for desk P5. Everything below is a number I ran this session; scripts are in the
session scratchpad (`common.py`, `funnel.py`, `run_funnel.py`, `parity.py`, `mc.py`, `aaa.py`, ...), not in the repo.
Data: `data/snaps` 47 frames (12-19 23:36 to 12-20 22:59 UTC), `data/meta/perp_bars.json`, `perp_tape.json`,
`rules.json`, `data/cache/perp_candles.json`. Bars are cut to what the engine held at each frame's own timestamp
(completed 30-min bars plus the current slot rebuilt from that frame's quote); candles only if `ts+1h <= frame ts`.

## 0. Verdict in six lines

1. **Blocking link, both bots, all 47 frames: L3 `len(bars) >= min_bars (48)`.** `perp_bars.json` starts at the relaunch
   (12-19 23:30), so the bot sees `frame_index + 1` bars: 1 bar at frame 0, **47 at the latest frame 22:59** (the 48th bar
   exists only from the 23:30 tick). Energy perps closed (`open == 0`) is a second, earlier link that killed energy/copper
   markets in frames 0-45, but gold and silver were open all along and were still killed at L3. Had energy been open all
   weekend, the bots would still have made 0 trades. The real `on_tick` of both strategies, run on all 47 frames,
   returns 0 orders (my mirror funnel matches it exactly, see section 2).
2. **The block lifted at the 23:30:25 tick (n=48, 48 bars) and P5-01 immediately traded 4 model-error NO buys**
   (ledger, `accounts/P5-01.json`, fills file): silver LOWM T41 NO 50 @ 0.59 (fair 0.0905), Brent HIGHM T92 NO 50 @ 0.56
   (fair 0.1173), gold LOWM T3500 NO 53 @ 0.73 (fair 0.0355), Brent HIGHM T94 NO 49 @ 0.79 (fair 0.0154). Logged edge 0.19-0.32.
   Cause: the 48 bars are a 24 h weekend sample; realised vol of `ref` is 3-6 % (gold 0.063, Brent 0.060, WTI 0.030,
   copper 0.057), `max(1.15*vol, vol_floor 0.12)` = **0.12**, while market-implied vol is 0.26-0.41 and the 14-day hourly
   realised vol is 0.26-0.47. **This is model error, not edge.** P5-01 should be paused/flattened by its trader now.
3. **BUG P5-02 `parse_when`** returns None for every `KXWHEN*` market (21 markets live in the ctx). Evidence in section 4.
4. **BUG P5-01 month window**: `ws = month_start_day(m.close - 1)` gives **2027-01-01** (close is 05:00 UTC Jan 1), so
   `wide/strict` are always None and the already-hit / ambiguous logic is dead for every monthly rung. The true window
   starts 2026-12-09 22:20 UTC, ten days before the data history begins.
5. With a sane vol (14-30 d hourly candles) **neither bot has an edge >= its min_edge in any of the 47 frames** (P5-01: 1
   market-frame, a Brent glitch artefact; P5-02: 0). The AAA path-vs-terminal check (section 6) finds **0 actionable
   inconsistencies**.
6. Recorded snapshots drop markets with `vol24 == 0` (`engine/runner.py:541`), but the live ctx has them: the replay sees at
   most 19 P5-01 / 5 P5-02 markets per frame, the live universe is about 117 / 24 (`rules.json`). The three of the four
   fills above (T41, T3500, T94) are in markets no snapshot contains. Counts below are therefore a lower bound on
   *presence*, but the blocking link is independent of that (it acts before any market-level check).


## 1. Method (what was run)

* `scripts/backtest.py` snaps mode builds a ctx per frame from `data/snaps` via `engine.runner.build_view`; I rebuilt the same
  object with the engine's own `Context`, `Market`, `PerpHistory` (`common.py`), drove the **real strategy classes**
  (`on_tick`) on each frame, and wrote a mirror of both `on_tick` bodies that records the first failing link per market
  (`funnel.py`). Parity: real `on_tick` vs mirror on all 47 frames, P5-01 as-run 0 vs 0 orders, P5-01 with `min_bars=12`
  74 vs 74 orders (0 frames differ), P5-02 0 vs 0 and 0 vs 0 (`parity.py`).
* Nothing after a frame's timestamp is read (bars/candles cut as described above). Memory (`days_*`) is carried across
  frames exactly as live.
* Scenarios: **S0 as-run**; **S1** `min_bars=12`; **S2** vol from 30-day hourly candles (`perp_hist(..., "hourly")`),
  open required; **S3** = S2 and closed perps allowed. They show which link would be next once the previous one is lifted.
* Funnel links are cumulative (survivors after each link), counted in market-frames (a market present in a frame).
  Groups: **A** frames 0-41 (before the 20:47 seat, hypothetical), **B** frames 42-45 (after the seat, energy shut,
  20:57-22:29), **C** frame 46 (22:59, everything open). The bots themselves ran only B and C (5 slow ticks) plus the 23:30 tick.

## 2. Funnel tables


**P5-01, S0 as-run (min_bars 48, open req)** (market-frames surviving each link, cumulative)

| link | A pre-seat f0-41 | B post-seat energy shut f42-45 | C latest f46 all open | all 47 |
|---|---:|---:|---:|---:|
| L0 in ctx | 958 | 76 | 19 | 1053 |
| L1 perp present | 958 | 76 | 19 | 1053 |
| L2 perp open | 120 | 12 | 19 | 151 |
| L3 bars>=48 & vol | 0 | 0 | 0 | 0 |
| L4 two-sided quote | 0 | 0 | 0 | 0 |
| L5 spread<=15c | 0 | 0 | 0 | 0 |
| L6 strike/T parsed | 0 | 0 | 0 | 0 |
| L7 not stand-aside | 0 | 0 | 0 | 0 |
| L8 price 3-97c | 0 | 0 | 0 | 0 |
| L9 yes_cap | 0 | 0 | 0 | 0 |
| L10 edge>=min | 0 | 0 | 0 | 0 |
| L11 top-4 | 0 | 0 | 0 | 0 |
| L12 qty>=1 & cash | 0 | 0 | 0 | 0 |

**P5-01, S1 min_bars=12** (market-frames surviving each link, cumulative)

| link | A pre-seat f0-41 | B post-seat energy shut f42-45 | C latest f46 all open | all 47 |
|---|---:|---:|---:|---:|
| L0 in ctx | 958 | 76 | 19 | 1053 |
| L1 perp present | 958 | 76 | 19 | 1053 |
| L2 perp open | 120 | 12 | 19 | 151 |
| L3 bars>=48 & vol | 93 | 12 | 19 | 124 |
| L4 two-sided quote | 93 | 12 | 15 | 120 |
| L5 spread<=15c | 93 | 12 | 13 | 118 |
| L6 strike/T parsed | 93 | 12 | 13 | 118 |
| L7 not stand-aside | 93 | 12 | 13 | 118 |
| L8 price 3-97c | 93 | 12 | 6 | 111 |
| L9 yes_cap | 62 | 8 | 5 | 75 |
| L10 edge>=min | 62 | 8 | 4 | 74 |
| L11 top-4 | 62 | 8 | 4 | 74 |
| L12 qty>=1 & cash | 62 | 8 | 4 | 74 |

**P5-01, S2 vol from 30d hourly candles, open req** (market-frames surviving each link, cumulative)

| link | A pre-seat f0-41 | B post-seat energy shut f42-45 | C latest f46 all open | all 47 |
|---|---:|---:|---:|---:|
| L0 in ctx | 958 | 76 | 19 | 1053 |
| L1 perp present | 958 | 76 | 19 | 1053 |
| L2 perp open | 120 | 12 | 19 | 151 |
| L3 bars>=48 & vol | 120 | 12 | 19 | 151 |
| L4 two-sided quote | 120 | 12 | 15 | 147 |
| L5 spread<=15c | 120 | 12 | 13 | 145 |
| L6 strike/T parsed | 120 | 12 | 13 | 145 |
| L7 not stand-aside | 120 | 12 | 13 | 145 |
| L8 price 3-97c | 120 | 12 | 6 | 138 |
| L9 yes_cap | 120 | 12 | 6 | 138 |
| L10 edge>=min | 0 | 0 | 1 | 1 |
| L11 top-4 | 0 | 0 | 1 | 1 |
| L12 qty>=1 & cash | 0 | 0 | 1 | 1 |

**P5-01, S3 = S2 + closed perps allowed** (market-frames surviving each link, cumulative)

| link | A pre-seat f0-41 | B post-seat energy shut f42-45 | C latest f46 all open | all 47 |
|---|---:|---:|---:|---:|
| L0 in ctx | 958 | 76 | 19 | 1053 |
| L1 perp present | 958 | 76 | 19 | 1053 |
| L2 perp open | 958 | 76 | 19 | 1053 |
| L3 bars>=48 & vol | 958 | 76 | 19 | 1053 |
| L4 two-sided quote | 794 | 60 | 15 | 869 |
| L5 spread<=15c | 772 | 54 | 13 | 839 |
| L6 strike/T parsed | 772 | 54 | 13 | 839 |
| L7 not stand-aside | 772 | 54 | 13 | 839 |
| L8 price 3-97c | 403 | 26 | 6 | 435 |
| L9 yes_cap | 403 | 26 | 6 | 435 |
| L10 edge>=min | 103 | 5 | 1 | 109 |
| L11 top-4 | 103 | 5 | 1 | 109 |
| L12 qty>=1 & cash | 103 | 5 | 1 | 109 |

**P5-02, S0 as-run (min_bars 48, open req)** (market-frames surviving each link, cumulative)

| link | A pre-seat f0-41 | B post-seat energy shut f42-45 | C latest f46 all open | all 47 |
|---|---:|---:|---:|---:|
| L0 in ctx | 206 | 20 | 5 | 231 |
| L1 perp present | 206 | 20 | 5 | 231 |
| L2 perp open | 73 | 8 | 5 | 86 |
| L3 bars>=48 & vol | 0 | 0 | 0 | 0 |
| L4 two-sided quote | 0 | 0 | 0 | 0 |
| L5 spread<=15c | 0 | 0 | 0 | 0 |
| L6 strike/T parsed | 0 | 0 | 0 | 0 |
| L7 not stand-aside | 0 | 0 | 0 | 0 |
| L8 price 3-97c | 0 | 0 | 0 | 0 |
| L9 yes_cap | 0 | 0 | 0 | 0 |
| L10 edge>=min | 0 | 0 | 0 | 0 |
| L11 top-4 | 0 | 0 | 0 | 0 |
| L12 qty>=1 & cash | 0 | 0 | 0 | 0 |

**P5-02, S1 min_bars=12** (market-frames surviving each link, cumulative)

| link | A pre-seat f0-41 | B post-seat energy shut f42-45 | C latest f46 all open | all 47 |
|---|---:|---:|---:|---:|
| L0 in ctx | 206 | 20 | 5 | 231 |
| L1 perp present | 206 | 20 | 5 | 231 |
| L2 perp open | 73 | 8 | 5 | 86 |
| L3 bars>=48 & vol | 31 | 4 | 5 | 40 |
| L4 two-sided quote | 31 | 4 | 4 | 39 |
| L5 spread<=15c | 31 | 4 | 4 | 39 |
| L6 strike/T parsed | 31 | 4 | 2 | 37 |
| L7 not stand-aside | 31 | 4 | 2 | 37 |
| L8 price 3-97c | 31 | 4 | 2 | 37 |
| L9 yes_cap | 31 | 4 | 2 | 37 |
| L10 edge>=min | 0 | 0 | 0 | 0 |
| L11 top-4 | 0 | 0 | 0 | 0 |
| L12 qty>=1 & cash | 0 | 0 | 0 | 0 |

**P5-02, S2 vol from 30d hourly candles, open req** (market-frames surviving each link, cumulative)

| link | A pre-seat f0-41 | B post-seat energy shut f42-45 | C latest f46 all open | all 47 |
|---|---:|---:|---:|---:|
| L0 in ctx | 206 | 20 | 5 | 231 |
| L1 perp present | 206 | 20 | 5 | 231 |
| L2 perp open | 73 | 8 | 5 | 86 |
| L3 bars>=48 & vol | 73 | 8 | 5 | 86 |
| L4 two-sided quote | 73 | 8 | 4 | 85 |
| L5 spread<=15c | 73 | 8 | 4 | 85 |
| L6 strike/T parsed | 73 | 8 | 2 | 83 |
| L7 not stand-aside | 73 | 8 | 2 | 83 |
| L8 price 3-97c | 73 | 8 | 2 | 83 |
| L9 yes_cap | 73 | 8 | 2 | 83 |
| L10 edge>=min | 0 | 0 | 0 | 0 |
| L11 top-4 | 0 | 0 | 0 | 0 |
| L12 qty>=1 & cash | 0 | 0 | 0 | 0 |

**P5-02, S3 = S2 + closed perps allowed** (market-frames surviving each link, cumulative)

| link | A pre-seat f0-41 | B post-seat energy shut f42-45 | C latest f46 all open | all 47 |
|---|---:|---:|---:|---:|
| L0 in ctx | 206 | 20 | 5 | 231 |
| L1 perp present | 206 | 20 | 5 | 231 |
| L2 perp open | 206 | 20 | 5 | 231 |
| L3 bars>=48 & vol | 206 | 20 | 5 | 231 |
| L4 two-sided quote | 173 | 16 | 4 | 193 |
| L5 spread<=15c | 173 | 16 | 4 | 193 |
| L6 strike/T parsed | 82 | 8 | 2 | 92 |
| L7 not stand-aside | 73 | 8 | 2 | 83 |
| L8 price 3-97c | 73 | 8 | 2 | 83 |
| L9 yes_cap | 73 | 8 | 2 | 83 |
| L10 edge>=min | 0 | 0 | 0 | 0 |
| L11 top-4 | 0 | 0 | 0 | 0 |
| L12 qty>=1 & cash | 0 | 0 | 0 | 0 |

Reading the S0 tables: the first two links never bind (every market's perp exists). **L2 (perp open)** removes 902 of 1053
P5-01 market-frames and 145 of 231 P5-02 market-frames; **L3 removes every one of the remaining 151 and 86**. In frame 46,
where L2 removes nothing (all 19 / 5 markets have an open perp), L3 still removes all of them (47 bars < 48).

Why each frame is blind, S0 (P5-01 / P5-02: path markets present / perp open / bars sufficient):


| f | UTC | gold/silver bars | P5-01: path mkts / perp open / vol ok | P5-02: path mkts / perp open / vol ok |
|--:|---|--:|---|---|
| 0 | 19 23:36 | 1 | 25 / 2 / 0 | 5 / 1 / 0 |
| 1 | 20 00:06 | 2 | 25 / 2 / 0 | 5 / 1 / 0 |
| 2 | 20 00:37 | 3 | 25 / 2 / 0 | 5 / 1 / 0 |
| 3 | 20 01:07 | 4 | 25 / 2 / 0 | 5 / 1 / 0 |
| 4 | 20 01:38 | 5 | 25 / 2 / 0 | 5 / 1 / 0 |
| 5 | 20 02:08 | 6 | 25 / 2 / 0 | 5 / 1 / 0 |
| 6 | 20 02:39 | 7 | 26 / 3 / 0 | 5 / 1 / 0 |
| 7 | 20 03:09 | 8 | 27 / 3 / 0 | 5 / 1 / 0 |
| 8 | 20 03:39 | 9 | 28 / 3 / 0 | 5 / 1 / 0 |
| 9 | 20 04:09 | 10 | 27 / 3 / 0 | 4 / 1 / 0 |
| 10 | 20 04:40 | 11 | 28 / 3 / 0 | 3 / 1 / 0 |
| 11 | 20 05:10 | 12 | 27 / 3 / 0 | 4 / 2 / 0 |
| 12 | 20 05:41 | 13 | 28 / 3 / 0 | 5 / 2 / 0 |
| 13 | 20 06:11 | 14 | 26 / 3 / 0 | 5 / 2 / 0 |
| 14 | 20 06:43 | 15 | 26 / 3 / 0 | 5 / 2 / 0 |
| 15 | 20 07:13 | 16 | 23 / 3 / 0 | 5 / 2 / 0 |
| 16 | 20 07:45 | 17 | 23 / 3 / 0 | 5 / 2 / 0 |
| 17 | 20 08:15 | 18 | 21 / 3 / 0 | 5 / 2 / 0 |
| 18 | 20 08:46 | 19 | 22 / 3 / 0 | 5 / 2 / 0 |
| 19 | 20 09:16 | 20 | 22 / 3 / 0 | 5 / 2 / 0 |
| 20 | 20 09:47 | 21 | 22 / 3 / 0 | 5 / 2 / 0 |
| 21 | 20 10:17 | 22 | 22 / 3 / 0 | 5 / 2 / 0 |
| 22 | 20 10:48 | 23 | 22 / 3 / 0 | 5 / 2 / 0 |
| 23 | 20 11:18 | 24 | 22 / 3 / 0 | 5 / 2 / 0 |
| 24 | 20 11:48 | 25 | 22 / 3 / 0 | 5 / 2 / 0 |
| 25 | 20 12:19 | 26 | 21 / 3 / 0 | 5 / 2 / 0 |
| 26 | 20 12:49 | 27 | 21 / 3 / 0 | 5 / 2 / 0 |
| 27 | 20 13:19 | 28 | 22 / 3 / 0 | 5 / 2 / 0 |
| 28 | 20 13:49 | 29 | 22 / 3 / 0 | 5 / 2 / 0 |
| 29 | 20 14:20 | 30 | 22 / 3 / 0 | 5 / 2 / 0 |
| 30 | 20 14:50 | 31 | 22 / 3 / 0 | 5 / 2 / 0 |
| 31 | 20 15:21 | 32 | 22 / 3 / 0 | 5 / 2 / 0 |
| 32 | 20 15:52 | 33 | 22 / 3 / 0 | 5 / 2 / 0 |
| 33 | 20 16:23 | 34 | 19 / 3 / 0 | 5 / 2 / 0 |
| 34 | 20 16:53 | 35 | 19 / 3 / 0 | 5 / 2 / 0 |
| 35 | 20 17:23 | 36 | 19 / 3 / 0 | 5 / 2 / 0 |
| 36 | 20 17:55 | 37 | 19 / 3 / 0 | 5 / 2 / 0 |
| 37 | 20 18:25 | 38 | 18 / 3 / 0 | 5 / 2 / 0 |
| 38 | 20 18:56 | 39 | 19 / 3 / 0 | 5 / 2 / 0 |
| 39 | 20 19:26 | 40 | 19 / 3 / 0 | 5 / 2 / 0 |
| 40 | 20 19:56 | 41 | 19 / 3 / 0 | 5 / 2 / 0 |
| 41 | 20 20:26 | 42 | 19 / 3 / 0 | 5 / 2 / 0 |
| 42 | 20 20:57 | 43 | 19 / 3 / 0 | 5 / 2 / 0 |
| 43 | 20 21:28 | 44 | 19 / 3 / 0 | 5 / 2 / 0 |
| 44 | 20 21:58 | 45 | 19 / 3 / 0 | 5 / 2 / 0 |
| 45 | 20 22:29 | 46 | 19 / 3 / 0 | 5 / 2 / 0 |
| 46 | 20 22:59 | 47 | 19 / 19 / 0 | 5 / 5 / 0 |

Frames 0-45: energy, copper and aluminium perps `open == 0` (bar rows with open flag 0: 46 of 48 for every closed perp),
gold/silver open; bars 1..46. Frame 46: all open, 47 bars. Every cell in the last column is 0.

What lifting L3 alone does (S1, `min_bars=12`), and what lifting L3 with a sane vol does (S2):

* S1: gold HIGHM T3850 / T3900 NO are "traded" in 36 frames each (mean edge 0.175 / 0.162), starting at frame 11; the
  `yes_cap` (0.6) is the only thing that stops gold LOWM T3600 NO (36 market-frames, market YES bid 0.69).
* S2: A 120 -> 0, B 12 -> 0 at L10; frame 46: 6 reach L10, 1 survives (Brent HIGHM T92 YES, edge +0.166, an artefact of
  Brent's 30-day vol 0.609 = one bad candle at 11-24 22:00 (0.8922 -> 0.8009 -> 0.8868), 14-day vol is 0.319, with which the
  edge is -0.026). P5-02 S2: 0 survivors at L10 in all frames, because its probability bracket is wide (below).
* S3 (what P5-01 would do on closed energy perps with sane vol): 103/5/1 market-frames pass, all WTI HIGHM T84 YES (41
  frames, edge 0.145) and Brent HIGHM T90/T92 YES (33/35 frames, edge 0.21/0.19). Market-implied vol of those rungs is
  0.22-0.28 against 30-day vol 0.345 / 0.609 (Brent glitch), 7-day 0.257 / 0.273: model disagrees with the market only
  because of the vol input, and Brent T90 is also a settlement-source case (section 5). Not an edge.

Funnel links that are not the blocker but kill many market-frames in S3: L4 one-sided quote (184 of 1053 for P5-01, e.g.
WTIMIN rungs with no YES bid), L5 spread (30; WTIHIGHM T84/T86 had a 62c / 35c spread at 22:59), L8 price band (404: WTIMAX
far rungs quoted at 0.3-1c), L10 edge (326). P5-02 S3: L6 parse 101 (all `KXWHENWTIHIT`), L4 38 (WTI race has no YES bid),
L7 stand-aside 9 (WTI race: ref 81.03-81.16 is above 81*0.99), L10 83 (gold/silver races priced at the model).

## 3. P5-01 findings


### 3.1 What P5-01 would trade now (live tape 23:25 and the latest frame)

Latest frame (22:59:37, S from `ref/cs`: WTI 81.03, Brent 88.93, gold 3656.9, silver 42.94, copper 5.476, HH 3.219) and the
live tape (23:25:49: WTI 81.16, Brent 89.07, gold 3667.6, silver 43.285, copper 5.489, HH 3.204) with the frame's event
quotes (26 minutes stale). "As run" = the bot's own vol rule on the 48 bars it now holds; "14d" = realised vol of the last 336
hourly points (what a one-line fix would feed it). Fee: engine taker fee over a 100-lot (`ctx.cost_per`).

| ticker | yb / ya | model p_lo-p_hi **as run** (vol) | NO edge net of fee, as run | model p_lo-p_hi **14d vol** | edge net, 14d | market-implied vol | read |
|---|---|---|---|---|---|---|---|
| KXGOLDHIGHM-T3850 | .23/.33 | .004-.053 (0.12) | +0.165 (BUY NO) | .236-.424 (0.258) | -0.207 | 0.277 | model error; also perp high 3855.8 > 3850 since 12-9 (window bug hides the ambiguity stand-aside) |
| KXGOLDHIGHM-T3900 | .17/.27 | .000-.014 | +0.146 (BUY NO) | .134-.313 | -0.153 | 0.305 | model error |
| KXBRENTHIGHM-T92 | .43/.53 | .053-.196 (0.12) | +0.217 (BUY NO) | .521-.664 (0.322) | -0.251 (YES -0.026) | 0.281 | model error (filled 23:30 at 0.56) |
| KXCOPPERLOWM-T5P2 | .28/.38 | .001-.033 (0.12) | +0.233 (BUY NO) | .257-.456 (0.293) | -0.190 | 0.299 | model error |
| KXGOLDLOWM-T3600 | .69/.79 | .269-.463 | +0.212, blocked by yes_cap | .657-.770 | -0.095 | 0.267 | yes_cap saved it |
| KXNATGASHIGHM-T3P7 | .05/.14 | .009-.078 (0.395) | -0.032 | .089-.247 | -0.201 | 0.486 | no trade |
| KXSILVERHIT-40V45 (P5-02) | .39/.49 | .330 (race saturates) | NO +0.043 < 0.06 | .330 | +0.043 | n/a | no trade; martingale value is .343 |
| KXGOLDHIT-3500V3850 (P5-02) | .50/.60 | .502-.509 | -0.027 | .509 | -0.027 | n/a | no trade |

The edge column is not an edge: the vol the bot uses (0.12 = the floor) is 2-3x below both realised vol (7d 0.21-0.37, 14d
0.26-0.47, 30d 0.29-0.61) and the market's, and at the 14d vol every rung is within 2-15c on the *wrong* side of its
ask. Fills of 23:30:25 (ledger): fair 0.0905 / 0.1173 / 0.0355 / 0.0154 for rungs the market prices 0.41-0.49 / 0.44-0.49 /
~0.32 / ~0.26 at implied vol about 0.41 / 0.28 / 0.26 / 0.28 (YES mid approximated as 1 - NO fill + 5c). `LESSONS` "a booked edge several times the bot's usual one is a
stale input or a model error": all four fills booked 0.19-0.32. Marked at the bid they are already -0.10 each.

### 3.2 Vol (`realized_vol` on 336 half-hour bars x `vol_mult` 1.15): is it sensible? No, in three ways

Annualised realised vol of the same perps by window (`vols.py`; calendar-time scaling as `realized_vol` does):

| perp | bars ref (the 48 bars the bot uses) | bars mid | 30d hourly | 14d hourly | 7d hourly | tape 24h (2-min) | market-implied (rungs) |
|---|---|---|---|---|---|---|---|
| WTI | 0.036 | 0.123 | 0.356 | 0.312 | 0.251 | 0.121 | 0.22-0.34 |
| Brent | 0.064 | 0.315 | 0.628 (glitch) | 0.319 | 0.254 | 0.312 | 0.28 |
| gold | 0.064 | 0.065 | 0.301 | 0.258 | 0.210 | 0.059 | 0.27-0.31 |
| silver | 0.155 | 0.179 | 0.560 | 0.468 | 0.373 | 0.145 | 0.41 |
| copper | 0.057 | 0.163 | 0.365 | 0.287 | 0.251 | 0.164 | 0.30 |
| HH gas | 0.345 | 0.288 | 0.595 | 0.525 | 0.550 | 0.235 | 0.49 |

1. **Window.** The bars cover the 24 h since the relaunch, i.e. a Saturday/Sunday: closed energy bars are flat (WTI `ref`
   frozen at 0.8111 for 46 bars), gold is a weekend market. `n_bars=336` (7 days) is only reached on 12-26 23:30.
   `perp_hist(..., "hourly")` already holds 30 days (candles to 12-18 22:00 stitched to the bars) but is not used.
2. **Floor.** `vol_floor 0.12` is below every commodity's realised vol here (gold's lowest window is 0.21), so whenever the
   estimate is bad the floor becomes the vol. At the 0.12 floor the model gives gold T3850 P(touch) 0.4-5.3 % against a market mid of 28 %.
3. **Estimator.** One bad candle (Brent 11-24 22:00, -10.8 % then +10.2 %) doubles the 30-day vol (0.628 vs 0.319 for 14
   days) and creates the S2 Brent T92 "edge". Use a window that excludes it or winsorise.

Units: no wrong-unit bug found. `px = ref / cs` and the bars `und=True` both divide by `cs` (WTI 0.8103/0.01 = 81.03, gold
3.6569/0.001 = 3656.9, silver 4.2942/0.1 = 42.94, HH 0.3219/0.1 = 3.219, copper cs 1.0 = 5.476 $/lb, all in the markets' strike
units). Strike side is right: `hi` uses `floor` (greater), `lo` uses `cap` (less), also for MIN (`cap` 64 for "63.99 or below").

### 3.3 Reflection formula and Broadie-Glasserman shift: Monte-Carlo check (`mc.py`, seed 12345)

Martingale lognormal, gold S 3667.6, T 11.23 d (live rung KXGOLDHIGHM T3850, vol 0.30):

| monitoring | MC (paths) | closed form continuous | closed form + BG shift |
|---|---|---|---|
| 1-minute (16,174 steps, 10k paths) | 0.3420 +- 0.0047 | 0.3478 | 0.3454 |
| hourly (269 steps, 40k paths) | 0.3281 +- 0.0023 | 0.3478 | 0.3297 |

Lower barrier (gold LOWM T3600, hourly): MC 0.7067 +- 0.0023, formula+shift 0.7044, continuous 0.7304. Daily observation
(11 settles, WTI vol 0.32, T 10.9 d): barrier 90: MC 0.0408 +- 0.0004, continuous 0.0584, shifted 0.0385; barrier 85: MC
0.3087 +- 0.0010, continuous 0.3939, shifted 0.3027. **The reflection formula and the shift sign are right** for both sides;
the shift leaves a 0.2-0.6c under-estimate at daily steps, which is irrelevant next to the vol error (and at 60 s the shift is
0.0008*vol, i.e. nothing). `touch()` (P5-02) matches too: WTI >= 90 by Feb 1, formula 0.3251, hourly MC 0.3124 +- 0.0033 (the 1.3c is
hourly monitoring; Pyth 1-minute closes make it ~0).

### 3.4 BUGS, P5-01 (`strategies/p5_path/p5_reflect_extremum.py`)

* **B1, lines 112-116 (`ws = self.month_start_day(m.close - 1)`), wrong window start, severity high.** Monthly markets close at
  05:00 UTC (midnight ET) on 2027-01-01 (`close 1798779599`); `m.close - 1` is already 1 Jan, so `ws` = day 20819 (2027-01-01),
  and `extreme(days, ws-1, kind)` looks only at days >= 12-31. The bot's memory only has days 20806-20807, so
  `wide` and `strict` are **always None** for every `HIGHM/LOWM` rung: the "already hit" (p_hit 0.97) and "ambiguous, stand
  aside" branches (lines 119-125) can never fire. With `m.close - 86400` the start would be 2026-12-01, but the rules text says
  the window starts **2026-12-09 17:20 ET** ("after 5:20 PM ET on Dec 9"; same string for every strike), and the data
  begins 12-19 23:30. Failing example (hourly candles since the window start, underlying units): silver perp min low
  **40.868** / min close 41.51 vs barrier T41 (within 0.3 %: the 0.4 % buffer would mark it ambiguous), Brent max high **90.17** vs T90
  and T92/T94 nearby, gold max high **3855.8** vs T3850 (0.15 % above: ambiguous), WTI min low 75.16 vs LOWM T76/T78/T80 (YES quoted 0.95-0.99
  = the market knows). The bot bought silver LOWM T41 NO at 0.59 in exactly such a zone. Proof the market is not the perp:
  Brent T90 YES is quoted 0.61/0.71 although the perp printed 90.17, so the Pyth Brent feed has not closed above 90.
  Fix: window start from the rule text (Dec 9 22:20 UTC), seed `days` from the hourly candles back to it, and stand
  aside from a monthly rung when the first covered day is later than the window start.
* **B2, lines 148-149 and PARAMS `min_bars 48`, `vol_floor 0.12`, `n_bars 336`:** vol source and floor as in 3.2; this is the live
  loss mechanism.
* **B3, lines 119-121, settlement source:** for `KXWTIMAX/MIN` (ICE front-month **settles**, `dt_s` 86400) the "hit" branch uses the
  intraday maximum of the perp index; an intraday print above the barrier that does not settle there would price YES at 0.97. Not triggered (no
  barrier breached), but a wrong source for that family. Also for the yearly series `ws = d_close - 400` means "whatever history
  exists" (2 days of a year-long window) as BARRIER-501 admits.
* Not bugs, checked: `reflect` signs and `Be = B*exp(+/-shift)` side; `hi/lo` strike side; units; `monthly = endswith("M")`; the
  exit rule (`fair < bid - take_gap`) uses the held side's fair correctly.

## 4. P5-02 findings

### 4.1 Funnel after L3

With a sane vol and ignoring `open`, P5-02 has 4-5 market-frames per frame: 2-3 `KXWHENWTIHIT` (killed at L6 by the parse bug), the WTI race
(one-sided: YES bid None, and WTI ref 81.03-81.16 is above 81*0.99 = 80.19 so the 1 % stand-aside would fire anyway: perp
closes >= 81 six times since the race listing 12-14, yet the market is open, so Pyth WTI has stayed below 81 while the
perp ref is 0.1-0.2 above: a real source basis), the gold race and the silver race (both priced at the model).
The 21 `KXWHENGOLD/SILVER/WTI` markets in the live ctx (rules.json) only appear if they have volume; the zero-volume ones are
invisible in the replay but quoted live (gold WHEN 4000 Feb: .29/.38).

**With `parse_when` patched** (`when_fix.py`), S2 over all 47 frames: 231 market-frames, 86 pass open, 85 reach L10, **0 pass**.
The reason is structural: the bot buys YES only when `p_lo - ask - fee >= 0.06` and NO only when `(1-p_hi) - ask >= 0.06`,
with `[p_lo, p_hi]` over vol +-25 % plus the vol prior blend. For WHEN WTI Feb it is [0.233, 0.461], so the no-trade zone is
0.23-0.52 wide before fee; the market (0.25/0.35, implied vol 0.31) is inside it. Race markets have a bracket of zero
width (the infinite-horizon limit) and are priced within 1-5c of the model. P5-02 is quiet by construction, not by a bug.

### 4.2 Race parse and YES convention: right

`parse_race` on `K:KXGOLDHIT-30DEC272359-3500V3850-YES` returns (3500.0, 3850.0); other segments are skipped safely
(`KXSILVERHIT` contains a `V` but `float("KXSIL")` raises and `continue`s; `NOV` months likewise). The title says "[$3,500 first]"
and YES = first-named barrier = A = the **lower** one here; `race(...)` returns `dn` (hit L first) for `A == L`, which is the
right branch. Market check: gold P(3500 first) bot 0.540 vs mid 0.55 (reversed would be 0.46); silver A=40: 0.397 vs mid
0.44 (reversed 0.603); WTI A=73: tiny vs ask 0.04. The series term and formula agree with Monte-Carlo up to discretisation.

### 4.3 BUGS, P5-02 (`strategies/p5_path/p5_touch_race.py`)

* **B4, lines 84-92 `parse_when`, severity high:** `m.event` is `K:KXWHENWTIHIT-90-14DEC261700`; after `replace(":", "-")` the
  segments are `['K','KXWHENWTIHIT','90','14DEC261700']` and the code reads `segs[1]` (the series name) -> `float()` raises ->
  **None for all KXWHEN* markets**. `TouchRace.parse_when('K:KXWHENWTIHIT-90-14DEC261700')` is `None`, `... ('KXWHENWTIHIT-90-14DEC261700')`
  is 90.0; the fix is `segs[2]` (or strip a leading `K:`). Kills 101 market-frames in S3.
* **B5, lines 61-71 `race` (and the docstring):** driftless walk in **log** space; the underlying is a martingale, so the right
  value is (U-S)/(U-L) in the infinite limit. Bot vs exact: silver A=40 0.3299 vs 0.3430, gold A=3500 0.540 vs 0.5517 (-1.2/-1.4c on the
  lower-barrier side, +1.3c on the other), about 20 % of the 6c hurdle. MC with 6-hour steps (0.3633) equals the martingale
  formula with BG-shifted barriers (0.3634), so the martingale form is the right base. Small.
* **B6, lines 48-59 `exit_up`:** the stop `abs(term) < 1e-7 and n > 3` fires when `sin(n*pi*x/w) ~ 0`: at S = sqrt(L*U) (x/w = 0.5) and
  short horizon it stops at n = 4 and returns 0.0193 where the converged series gives 0.000028 (L 70, U 90, vol 0.3, T 0.01). Needs x/w within
  1e-7 of 0.5 or 0.25, practically never; nit.
* **B7, line 102 + PARAMS:** same vol input and floor as P5-01 (`min_bars 48`, `n_bars 336`, `vol_floor 0.12`); the shrinkage to the prior
  (0.35 / 0.17 / 0.33) is what saves silver and WTI from the weekend vol, but gold's prior 0.17 is below the market (0.27-0.31).

## 5. Settlement source versus the perp (rules.json)

All path families settle on **Pyth 1-minute candle closes** (WTI feed 3063 `PYTHOIL/USD`, Brent 3446, gold 3712
`1OZGOLD/USD`, silver 3154, copper, `NATGAS`), except `KXWTIMAX/MIN`, which settle on **ICE WTI front-month settle prices**; the perp
is a "1M" continuous future with its own index (`ref`). Evidence the two differ in level and extremes: (a) the WTI race 73V81 stays
open though the perp closed >= 81 six times (max close 81.18, high 81.54) since listing; (b) Brent HIGHM T90 YES 0.61/0.71 although the perp
high since 12-9 was 90.17 (close 90.01); (c) gold perp mid-ref is up to 0.06 % and WTI weekend mid 0.8055 vs ref 0.8111 (0.7 %). A model
that uses the perp's extreme or level against a barrier within about 1 % is inside the basis; both bots' 0.4 % / 1 % buffers are the right
order but P5-01's buffer never engages for monthly rungs (B1).


## 6. AAA path markets versus the terminal ladder (`aaa.py`, `aaa_lock.py`, 47 frames)

Series: path `KXAAAGASMAXM` / `KXAAAGASMINM` (window Dec 1 - Dec 31 2026, rules text "at any time from December 1 ... through
December 31, inclusive"), `KXAAAGASMAX` / `KXAAAGASMIN` ("from Issuance through Dec 31"); terminal `KXAAAGASM-26DEC31` ("strictly greater
than $K on Dec 31, 2026 according to AAA"). Both windows contain the terminal date, so the two relations are exact nestings. Path fee
field `['k', 1.0, 0]` (taker 0.07*P*(1-P), no maker fee); terminal `['k', 1.0, 1]`. Threshold used: `ceil(7*P*(1-P))` cents for a **1-lot** at
the path ask (always >= 1c, the stringent reading of the brief) + 2c margin; the 100-lot averaged fee gives the same count.
Terminal-implied probability: linear interpolation of terminal **two-sided mids** between adjacent rungs, only inside the two-sided
range (3.10-3.60 in most frames; the 2.50 and 3.90 rungs are one-sided and were not used as anchors). MIN side uses `1 - P(term > K)`.

* Path rungs ever present in the 47 frames: **20 distinct**; **9 are inside the terminal range** (MAXM 3.55/3.60/3.70/3.80, MINM
  3.10/3.20/3.25/3.30, MIN 3.20), giving **353 rung-frames**; the other 11 (MAX 4.60-5.60, MIN 3.00, MINM 2.80/3.00/3.05, MAXM 4.10) are
  outside the anchors and were skipped.
* **Path YES ask below the terminal-implied probability by more than fee + 2c: 0 rung-frames, 0 distinct rungs, 0 frames** (both fee readings).
  Without any fee, ask < terminal-implied occurs in 56 rung-frames on 3 rungs (MAXM 3.55: 46 frames, 3.60: 5, 3.70: 5) in 46 frames,
  by at most **1.5c** (median 0.5c): inside one tick and one fee.
* **Mirror, path NO too rich** (NO ask = 1 - YES bid above its ceiling `1 - t` by more than fee + 2c, i.e. path YES **bid** below
  terminal-implied): **2 rung-frames, 1 rung (MAXM 3.55), 2 frames (f0, f4)**, both yb 0.02 vs interpolated t 0.05 (a -3.0c gap against a 3.0c
  threshold, on a 1c tick: interpolation noise between 3.50 and 3.60). Not tradeable (it would need a YES sale / NO purchase of
  a 98c NO). Raw bid below t: 129 rung-frames on 6 rungs.
* **Same-strike locks** (path YES + opposite terminal leg, both taker, 1-lot fees): 212 pair-frames, 5 pairs; best net margin **-3.0c**
  (MINM 3.10 + terminal >3.10 at 0.99), **0 above zero**. Gross of fees the best margin is -1.0c, so none is positive either.
* MIN side gaps are all positive (path ask above terminal-implied): MINM 3.30 +17.5c to +30.5c, MIN 3.20 +7.5c to +19.5c, MINM 3.25/3.20 +4.5c to +8.5c:
  the month's path min can only be at or below the terminal value, so this is the right sign. No P5 bot trades these series (neither
  MAP covers `KXAAAGASMAXM/MINM`); the AAA path ladders are consistent with the terminal ladder to within fee, as the P5-01 lesson
  ("a running max market can never be cheaper than the terminal") predicts, and there is nothing to harvest.

Per-frame gaps (cents; `path ask - t` / `path bid - t`, interpolable rungs only; blank = rung not listed that frame):


| f | MAXM-3.55 | MAXM-3.60 | MAXM-3.70 | MAXM-3.80 | MIN-3.20 | MINM-3.10 | MINM-3.20 | MINM-3.25 | MINM-3.30 |
|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|
| 0 | -1.0/-3.0 | -0.5/-2.5 | -1.5/-2.5 |  | +8.5/+4.5 | +0.5/-0.5 | +4.5/+3.5 | +4.5/-0.5 | +19.5/+8.5 |
| 1 | -1.0/-2.0 | -0.5/-1.5 | -1.5/-2.5 |  | +9.5/+4.5 | +0.5/-0.5 | +5.5/+3.5 | +5.5/-0.5 | +18.5/+12.5 |
| 2 | -1.0/-2.0 | -0.5/-1.5 | -1.5/-2.5 |  | +9.5/+5.5 | +0.5/-0.5 | +6.5/+3.5 | +5.5/-0.5 | +18.5/+12.5 |
| 3 | -1.0/-2.0 | -0.5/-1.5 | -1.5/-2.5 |  | +8.5/+5.5 | +0.5/-0.5 | +6.5/+4.5 | +5.5/-0.5 | +18.5/+12.5 |
| 4 | -1.0/-3.0 | -0.5/-2.5 | -1.5/-2.5 |  | +7.5/+5.5 | +0.5/-0.5 | +6.5/+5.5 | +5.5/-0.5 | +18.5/+12.5 |
| 5 | -0.5/-1.5 | +2.5/+1.5 | +0.5/-0.5 |  | +7.5/+5.5 |  | +6.5/+3.5 | +5.5/-0.5 | +18.5/+10.5 |
| 6 | -0.5/-2.5 | +2.5/+0.5 | +0.5/-0.5 |  | +7.5/+6.5 |  | +6.5/+3.5 | +6.5/+1.5 | +18.5/+10.5 |
| 7 | -0.5/-2.5 | +2.5/+0.5 | +0.5/-0.5 |  | +7.5/+5.5 |  | +6.5/+3.5 | +5.5/+0.5 | +18.5/+13.5 |
| 8 | -0.5/-2.5 | +2.5/+0.5 | +0.5/-0.5 |  | +7.5/+5.5 | +0.5/-0.5 | +6.5/+3.5 | +6.5/+0.5 | +18.5/+13.5 |
| 9 | -0.5/-2.5 | +1.5/+0.5 | +0.5/-0.5 |  | +7.5/+5.5 | +0.5/-0.5 | +6.5/+3.5 | +6.5/+1.5 | +18.5/+12.5 |
| 10 | -0.5/-2.5 | +1.5/+0.5 | +0.5/-0.5 | +0.5/-0.5 | +7.5/+4.5 | +0.5/-0.5 | +6.5/+3.5 | +6.5/+0.5 | +18.5/+10.5 |
| 11 | -0.5/-2.5 | +1.5/+0.5 | +0.5/-0.5 | +0.5/-0.5 | +9.5/+4.5 | +0.5/-0.5 | +6.5/+3.5 | +6.5/+0.5 | +19.5/+8.5 |
| 12 | -0.5/-2.5 | +1.5/+0.5 | +0.5/-0.5 | +0.5/-0.5 | +9.5/+5.5 | +0.5/-0.5 | +8.5/+3.5 | +7.7/+1.7 | +21.0/+13.0 |
| 13 | -0.5/-2.5 | +1.5/+0.5 |  | +0.5/-0.5 | +9.5/+5.5 | +0.5/-0.5 | +8.5/+3.5 | +7.5/+1.5 | +17.5/+8.5 |
| 14 | -0.5/-2.5 | +1.5/+0.5 |  | +0.5/-0.5 | +9.5/+5.5 | +0.5/-0.5 | +8.5/+3.5 | +7.5/+3.5 | +21.5/+15.5 |
| 15 | -0.5/-2.5 | +1.5/+0.5 |  | +0.5/-0.5 | +9.5/+5.5 | +0.5/-0.5 | +8.5/+3.5 | +7.5/+3.5 | +21.5/+15.5 |
| 16 | -0.5/-2.5 | +1.5/+0.5 |  | +0.5/-0.5 | +9.5/+5.5 | +0.5/-0.5 | +8.5/+3.5 | +7.5/+3.5 | +21.5/+15.5 |
| 17 | -0.5/-2.5 | +1.5/+0.5 |  | +0.5/-0.5 | +10.5/+7.5 | +0.5/-0.5 | +8.5/+3.5 | +7.5/+4.5 | +21.5/+16.5 |
| 18 | -0.5/-2.5 | +1.5/+0.5 |  | +0.5/-0.5 | +19.5/+10.5 | +0.5/-0.5 | +8.5/+3.5 | +7.3/+6.3 | +21.0/+17.0 |
| 19 | -0.5/-2.5 | +1.5/+0.5 |  | +0.5/-0.5 | +15.5/+10.5 | +0.5/-0.5 | +8.5/+3.5 | +7.0/+6.0 | +20.5/+16.5 |
| 20 | -0.5/-2.5 | +1.5/+0.5 |  | +0.5/-0.5 | +15.5/+10.5 | +0.5/-0.5 | +8.5/+3.5 | +7.0/+6.0 | +20.5/+16.5 |
| 21 | -0.5/-2.5 | +1.5/+0.5 |  | +0.5/-0.5 | +15.5/+10.5 | +0.5/-0.5 | +7.5/+3.5 | +7.0/+6.0 | +20.5/+16.5 |
| 22 | -0.5/-2.5 | +1.5/+0.5 |  | +0.5/-0.5 | +15.5/+10.5 | +0.5/-0.5 | +7.5/+3.5 | +7.0/+6.0 | +20.5/+16.5 |
| 23 | -0.5/-2.5 | +1.5/+0.5 |  | +0.5/-0.5 | +15.5/+10.5 | +0.5/-0.5 | +6.5/+3.5 | +7.0/+6.0 | +20.5/+16.5 |
| 24 | -0.5/-2.5 | +1.5/+0.5 |  | +0.5/-0.5 | +15.5/+10.5 | +0.5/-0.5 | +7.5/+3.5 | +7.0/+6.0 | +20.5/+16.5 |
| 25 | -0.5/-2.5 | +1.5/+0.5 |  | +0.5/-0.5 | +15.5/+11.5 | +0.5/-0.5 | +7.5/+3.5 | +7.0/+6.0 | +20.5/+16.5 |
| 26 | -0.5/-2.5 | +1.5/+0.5 |  | +0.5/-0.5 | +15.5/+10.5 | +0.5/-0.5 | +7.5/+3.5 | +7.0/+6.0 | +20.5/+16.5 |
| 27 | -0.5/-2.5 | +1.5/+0.5 |  | +0.5/-0.5 | +10.5/+9.5 | +0.5/-0.5 | +7.5/+3.5 | +6.0/+1.0 | +20.5/+16.5 |
| 28 | -0.5/-2.5 | +1.5/+0.5 |  | +0.5/-0.5 | +9.5/+6.5 | +0.5/-0.5 | +7.5/+3.5 | +6.0/+1.0 | +19.5/+16.5 |
| 29 | -0.5/-2.5 | +1.5/+0.5 |  | +0.5/-0.5 | +10.5/+8.5 | +0.5/-0.5 | +7.5/+3.5 | +6.0/+1.0 | +19.5/+16.5 |
| 30 | -0.5/-2.5 | +1.5/+0.5 |  | +0.5/-0.5 | +10.5/+8.5 | +0.5/-0.5 | +6.5/+3.5 | +6.0/+1.0 | +19.5/+16.5 |
| 31 | -0.5/-2.5 | +1.5/+0.5 |  | +0.5/-0.5 | +10.5/+8.5 | +0.5/-0.5 | +7.5/+3.5 | +6.0/+1.0 | +19.5/+16.5 |
| 32 | -0.5/-2.5 | +1.5/+0.5 |  | +0.5/-0.5 | +10.5/+8.5 |  | +6.5/+3.5 | +6.0/+1.0 | +19.5/+16.5 |
| 33 | -0.5/-2.5 | +1.5/+0.5 |  | +0.5/-0.5 | +10.5/+8.5 |  | +7.5/+3.5 | +6.0/+1.0 | +29.5/+17.5 |
| 34 | -0.5/-2.5 | +1.5/+0.5 |  | +0.5/-0.5 | +10.5/+8.5 |  | +6.5/+3.5 | +6.0/+1.0 | +29.5/+17.5 |
| 35 | -0.5/-2.5 | +1.5/+0.5 |  | +0.5/-0.5 | +10.5/+8.5 |  | +6.5/+3.5 | +6.0/+1.0 | +29.5/+17.5 |
| 36 | -0.5/-2.5 | +1.5/+0.5 |  | +0.5/-0.5 | +9.5/+4.5 |  | +6.5/+3.5 | +6.0/+1.0 | +30.5/+17.5 |
| 37 | -0.5/-2.5 | +1.5/+0.5 |  | +0.5/-0.5 | +9.5/+4.5 |  | +7.5/+3.5 | +6.0/+1.0 | +29.5/+17.5 |
| 38 | -0.5/-2.5 | +1.5/+0.5 |  | +0.5/-0.5 | +8.5/+5.5 |  | +7.5/+3.5 | +6.0/+1.0 | +29.5/+17.5 |
| 39 | -0.5/-2.5 | +1.5/+0.5 |  |  | +8.5/+6.5 |  | +7.5/+3.5 | +6.0/+1.0 | +29.5/+17.5 |
| 40 | -0.5/-2.5 | +1.5/+0.5 |  |  | +8.5/+6.5 |  | +6.5/+3.5 | +6.0/+1.0 | +29.5/+17.5 |
| 41 | -0.5/-2.5 | +1.5/+0.5 |  |  | +8.5/+6.5 |  | +6.5/+3.5 | +6.0/+1.0 | +30.5/+18.5 |
| 42 | -0.5/-2.5 | +1.5/+0.5 |  |  | +8.5/+6.5 |  | +7.5/+3.5 | +6.0/+1.0 | +29.5/+19.5 |
| 43 | -0.5/-2.5 | +1.5/+0.5 |  |  | +8.5/+6.5 |  | +6.5/+3.5 | +6.0/+1.0 | +29.5/+12.5 |
| 44 | -0.5/-2.5 | +1.5/+0.5 |  |  | +8.5/+6.5 |  | +7.5/+3.5 | +6.0/+1.0 | +24.5/+12.5 |
| 45 | -0.5/-2.5 | +1.5/+0.5 |  |  | +8.5/+6.5 |  | +6.5/+3.5 | +6.0/+1.0 | +24.5/+12.5 |
| 46 | +0.5/-1.5 | +1.5/+0.5 |  |  | +9.5/+6.5 |  | +6.5/+3.5 | +5.0/+1.0 | +24.5/+15.5 |

## 7. What to change (each item = one mutant or one fix)

**Do first, today (not mutants):** P5-01 is trading on a 0.12 vol floor. Its trader should pause it and flatten the 4 fills now
(LESSONS: "When you judge a live component wrong, stop it that shift"). I did not touch any bot, file or setting.

### P5-01

1. **Recommended single change (M1): vol from the 14-day hourly series, `min_bars` 100.**
   `bars = ctx.perp_hist(pk, "mid", "hourly", n=336, und=True)` (and `min_bars 100`), keep `vol_mult`. Effect measured here: with the 30-day series (S2) P5-01
   moves from 0 trades at L3 to 0 trades at L10 on 46 of 47 frames (1 Brent artefact on frame 46); with the 14-day series the 23:25 tape gives 0
   trades (six rungs reach L10, all with a negative edge on both sides). It removes the mechanism of the four fills.
2. M2: `vol_floor 0.12 -> 0.20` (floor above the lowest realised window of any traded perp; band it). Safety net for any future bad window.
3. M3: month window: `ws = self.month_start_day(m.close - 86400)` and require the first covered day <= the rule's start, else `return None`
   (stand aside from monthly rungs until history exists); better, seed `days` from the hourly series back to 2026-12-09 22:20 UTC
   (closes only; keep `hit_buf` 0.4 %).
4. M4: winsorise log returns at 5 sigma (or drop returns > 8 % in 1 h) inside the vol estimate (Brent 11-24 glitch).
5. M5: ICE-settle families (`KXWTIMAX/MIN`, dt 86400): do not use `hit` mode from intraday ref; require a daily-settle proxy
   (the 22:00 UTC bar) beyond the barrier + buffer.
6. M6 (optional): allow `open == 0` perps for event-contract pricing (S3 above) only after M1 and M3; with M1 alone S3 produced 103/5/1
   market-frames, all vol-artefact YES buys (WTI T84, Brent T90/T92), so do not combine it with the unfixed vol.

### P5-02

1. **Recommended single change (M1): same vol source** (`perp_hist(pk, "mid", "hourly", n=336, und=True)`, `min_bars 100`). It unblocks L3; the
   bot then still trades nothing (S2: 0 at L10), which is the honest state of this desk's second bot.
2. **Bug fix, not a mutant (B4):** `parse_when`: `segs[2]` (or strip `K:`). Without it 21 live markets are dark.
3. M2: martingale race: `P(A first) = (U - S)/(U - L)` for the infinite limit, keep the Fourier series only for the deadline factor (+1.3c, 20 % of
   the 6c hurdle).
4. M3: `vol_unc` 0.25 -> 0.15 with `min_edge` 0.04, only after M1 and B4: the bracket is the reason WHEN markets (bracket 0.23 wide) can never
   trade; test on the WHEN rungs with the market-implied vol 0.31-0.34 before changing.
5. M4 (nit): `exit_up` stop condition `abs(term) < 1e-7 and n > 3` -> also require `exp(...) < 1e-9`.

### Plumbing (Engineering, request only; I did not edit engine/)

* `perp_bars.json` begins at the relaunch, so no bot has 336 half-hour bars until 12-26 23:30; the hourly series (`res='hourly'`) already
  holds 30 days. Any new perp-vol bot has the same trap.
* `runner.py:541` drops `vol24 == 0` markets from `data/snaps` while the live ctx keeps them, so the replay "eligibility calendar"
  (LESSONS: "write its eligibility calendar before seating") undercounts: three of P5-01's four fills were in markets no
  snapshot contains.

## 8. Limits of this audit

* Quotes are the snapshot's top of book (the live engine's); zero-volume markets are absent (above). I fetched eight live books with the public
  connector (silver LOWM T47/T41, silver HIGHM T48, WTI LOWM T80/T76, Brent HIGHM T90, gold HIGHM T3850, gold WHEN 4000 Feb) only to confirm that
  those books exist and are stale-ish (e.g. silver LOWM T47: YES bid 0.27, no ask, while silver is at 43, below the barrier); not used in any count.
* S2/S3 use 14-30 day hourly mids (perp, not Pyth); realised vol by calendar time. "Market-implied vol" is the bot's own formula inverted at the
  quote mid (or at the one-sided quote), including the BG shift; the ask-only/bid-only rungs are approximate.
* The seat time (20:47) means the bots ran only frames 42-46 and the 23:30 tick; groups A is hypothetical.
* Monte-Carlo: seed 12345, 10k-200k paths; standard errors printed above.
* `git commit` not done (lead's job). Files written: this note only (+ scratchpad scripts).

