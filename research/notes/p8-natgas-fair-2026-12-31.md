# P8: pricing the KXNATGASD ladder without its book (answer to the desk trader's request 5), 2026-12-31 ~05:30Z

Quant P8. Measurement only, **no edge claimed**, nothing seated or changed. Script `research/notes/p8-natgas-fair-2026-12-31.py`
(stdlib + `engine.panel` + `scripts/markout.collect`; `python3 -I research/notes/p8-natgas-fair-2026-12-31.py > ...out.txt`, 24 s, rerun
byte-identical, sha256 of the .py `e815860f...`, of the .out.txt `277fabd5...`). Every number below is a line of `p8-natgas-fair-2026-12-31.out.txt`
(section named in brackets). Data pinned at `ASOF` 12-31 05:30Z (last frame 04:46Z, tick 526). Hold-out not touched: only default
`panel.frames/outcomes/prints/history_frames/perp_candles` calls (they return closes on or after 2026-08-22; the HHGAS candles start 11-16).
No Kalshi account tool; connector reads: `get_market` on T2.835 and T2.840 and `get_perps_market` on KXHHGASFUTURE (04:51Z, 04:54Z).

## 1. What KXNATGASD settles on, and how the HHGAS perp relates [out §1]
- Rule text (connector, both rungs): "If the close price of the 1-minute candlestick for natural gas on December 31, 2026 at 5:00 PM EST is above
  2.835 [2.840] USD/MMBtu, then the market resolves to Yes." Settlement value rounded to 3 decimals; the 4:59 PM candle closes at 5:00:00; "if no
  data is published by the specified source agency ... the most recently available published data will be used". Close 12-31 22:00Z (= 17:00 ET).
  The daily's rule text **names no source**. The sibling KXNATGASHIGHM/MON text (`data/meta/rules.json`) says "Pyth - NATGAS", and the P5 note
  `p5-natgas-highm-source-2026-12-26.md` and the universe note give Commodities.Index.NATGAS/USD feed 3265. I take the print to be that Pyth feed;
  **not verified**, and no Pyth series is stored in the repo.
- The perp (connector): KXHHGASFUTURE "Henry Hub Natural Gas 1M Future", underlying `Commodities.Index.HHGAS1M/USD`, contract size 0.1
  ($/MMBtu = price/0.1), reference price 0.2710 (2.710) at 04:51Z, book 0.2672/0.2674 (mid 2.673), `next_close_ts` 22:00Z (so it trades to the settle
  instant). It is a different index: "1M" is a one-month-ahead series; **which contract month it is on 12-31 is not stated anywhere I could read**
  (my own guess, not data: the Jan-27 NYMEX contract expires 12-29, so a roll could sit inside the last days of the basis table below).
- Known basis, print minus perp, `ln(print/perp)`: against the recorded `ref` at the last open row before the close: 12-21 -2.64%, 12-22 -2.44%,
  12-23 -1.93%, 12-28 +0.11%, 12-29 +0.83%, 12-30 +1.68% (recorded days only). Against the hourly candle close at 22:00Z, 25 closes since 11-16:
  mean -0.19%, sd 3.33%, range -6.97% (12-14) to +4.23% (11-16), lag-1 correlation 0.89, **one-step change sd 1.57%** (mean absolute 1.23%; last five
  steps +0.67 +0.35 +2.05 +0.68 +0.75%). The sign flipped between 12-23 and 12-28 and has drifted up since. The desk book's "basis -0.0029" is the
  perp's book mid minus its own index (2.673 vs 2.711 now, 1.4%): a different quantity, and not the one that matters for the settle.
- The ladder is centred on the print, not on the perp: fitted to the 27 two-sided rungs (spread <= 6c, rmse 1.4c) at the 04:30Z frame, its centre is
  **2.7605 against ref 2.712 (+1.77%)**, implied sigma 3.30%. The last settled basis is +1.68%. So the ladder already carries the basis.

## 2. One-day sigma of the HHGAS log return [out §2] (hourly candles 11-16 to 12-31 01:00Z, 728; windows end at the previous frame / now)
| horizon to the close (open hours) | trailing 7d hourly | trailing 30d hourly | settle-window aligned (30d hour-of-day profile) |
|---|---|---|---|
| now, 17.2 h | 3.95% | 2.99% | 3.03% |
| 12 h before (hypothetical clock, today's windows) | 3.26% | 2.49% | 2.73% |
| 3 h before | 1.63% | 1.24% | 0.82% |
| 1 h before | 0.94% | 0.72% | 0.34% |
- Close-to-close at 22:00Z (candle closes): sd 3.29% on 22 one-day pairs (last 10: 3.51%). The aligned sigma is below the 30d one in the last
  three hours because the 19-22Z hours were quieter than the 30-day average hour (8+ observations per hour bucket, none on fallback).
- **Fat tails** (not Gaussian): trailing-30d hourly returns have excess kurtosis 14.3, 1.23% of them beyond 3 sd (Gaussian 0.27%), max 6.44%.
  Empirical quantiles of the rolling horizon return against Gaussian at the same sd: 1 h q1/q99 -1.74%/+2.03% vs +-1.51%; 3 h -4.32%/+3.21% vs
  +-2.54% (heavy left tail); 12 h -5.89%/+5.38% vs +-4.60%. The 12 h sample is about 33 independent windows, so those tail estimates are coarse.
  The empirical fair is therefore lower than the Gaussian one far out on the upper wing (e.g. T2.835 now: 0.014 vs 0.070).
- Not in any of these: noise in the print-vs-perp basis (section 1: 1.6% a day, only observed daily). Against a 0.8% three-hour sigma that term
  dominates, so a perp-vol fair is a band, not a point, inside the last three hours.

## 3. The ladder against the perp-vol fair (previous frame's `ref`, never the same frame's) [out §3a, 3b, 3c]
**Now (frame 04:30Z, ref 2.7120, H 17.5 h, sigma_aligned 3.03%)** [§3a]: the two P8-07 rungs, mid vs fair, fair = P(YES) with b = 0 as asked:
| rung | book | mid | G aligned | G 7d | G 30d | empirical | G aligned + last print basis (+1.68%) | mid - G aligned |
|---|---|---|---|---|---|---|---|---|
| T2.835 | 0.19/0.22 | 0.205 | 0.070 | 0.129 | 0.068 | 0.014 | 0.178 | +13.5c (+2.7c basis-adj.) |
| T2.840 | 0.19/0.21 | 0.200 | 0.062 | 0.120 | 0.061 | 0.011 | 0.163 | +13.8c (+3.7c basis-adj.) |
Every upper rung with mid 0.04 to 0.96 is richer than G aligned: +5c at T2.925, +14c at T2.835, +25c near the money. A +1% move of the centre
moves these two fairs by +5.5c and +5.1c; **the whole gap is the +1.77% centre offset, not volatility** (ladder-implied sigma / perp sigma_aligned,
per close day, 12 h before: 0.85 0.97 1.08 1.12 1.16 1.07 1.00, mean 1.04 over 7 days; 1 h before mean 0.95 over 5 days; 3 h before 1.42 with two
badly fitted days at 2.07 and 2.62) [§3b].

**Recorded closes, mid minus G aligned, far rungs |z| >= 1, cents, mean of close-day means** [§3c "far rungs"; days listed in order]:
| window | horizon | upper wing (strike above ref) | lower wing |
|---|---|---|---|
| last 3 days (12-28, 12-29, 12-30) | 12 h | +3.9 (3 d: +2.5 +3.2 +6.0) | none (0 d) |
| | 3 h | +14.7 (3 d: +9.6 +14.8 +19.6) | -7.5 (2 d: -20.2 +5.2) |
| | 1 h | +19.5 (3 d: -2.6 +12.8 +48.2) | +0.2 (1 d) |
| all recorded days, adds 12-21..12-24 | 12 h | +3.9 (3 d) | **-13.4 (4 d: -17.6 -14.5 -11.5 -9.8)** |
| | 3 h | +14.7 (3 d) | -7.5 (2 d) |
| | 1 h | +19.5 (3 d) | -28.0 (3 d: -42.4 -41.9 +0.2) |
- **Answer to "which wing, by how much":** on the last three days (basis 0.1% to 1.7%) the ladder is richer than the perp-vol fair on the upper
  wing by about 4c at 12 h, 15c at 3 h and 20c at 1 h (the 1 h figure is one day at +48c and one at -3c); on 12-21..12-24 (basis -1.9% to -2.6% on the three days that can be measured; 12-24 cannot)
  it was **cheaper** on the lower wing by 10 to 18c at 12 h. The sign follows the sign of the print-vs-perp basis, not a stable richness. With the
  last settled day's basis carried forward the upper-wing figures shrink only to +2.5 / +12.3 / +14.1c (12 h / 3 h / 1 h): the basis moves 0.7% to 2%
  a day, i.e. 1 to 6 sigma of those horizons. Empirical-tail and 7d/30d fairs give the same signs (out §3c, all four fairs printed).
- Counts: the 3 h and 1 h cells rest on 3 close days and 1 to 14 rungs per day; 12-24 1 h is missing (perp closed early, no open previous-frame ref).

## 4. Scoring on settled closes, per CLOSE DAY (Brier x1000 / log loss, probabilities clipped to [0.005, 0.995]) [out §4, 4b]
Rungs: two-sided, spread <= 10c, mid in [0.02, 0.98]; every model scores the same rungs; rungs of a close are averaged inside the day.
| sample | horizon | days | ladder mid | G aligned | G 7d | G 30d | empirical | G aligned + basis |
|---|---|---|---|---|---|---|---|---|
| recorded 12-21..12-30 | 1 h | 5 | 72.8 / 0.237 | 397.7 / 1.905 | 358.5 / 1.373 | 361.1 / 1.322 | 375.1 / 1.400 | 177.4 / 0.690 |
| | 3 h | 7 | 84.2 / 0.278 | 267.0 / 0.980 | 247.0 / 0.825 | 246.4 / 0.784 | 269.8 / 0.923 | 140.9 / 0.428 |
| | 12 h | 7 | 122.1 / 0.384 | 131.4 / 0.394 | 131.4 / 0.404 | 132.8 / 0.399 | 146.7 / 0.488 | 134.6 / 0.404 |
| history hourly quotes, perp one hour older (11-30..12-17) | 1 h | 7 | 46.8 / 0.181 | 436.5 / 2.317 | 432.5 / 2.225 | 427.3 / 2.107 | 428.4 / 2.095 | 312.2 / 1.306 |
| | 3 h | 7 | 70.8 / 0.244 | 368.3 / 1.726 | 369.1 / 1.738 | 358.8 / 1.585 | 366.4 / 1.660 | 189.9 / 0.561 |
| | 12 h | 5 | 85.4 / 0.286 | 204.7 / 0.731 | 221.3 / 0.931 | 212.2 / 0.832 | 223.0 / 0.995 | 118.0 / 0.358 |
- **At 1 h and 3 h the perp-vol fair is far worse than the ladder, on every day but one or two**: G aligned minus mid, Brier x1000, +324.8 (se 83.0)
  at 1 h (0 of 5 days better), +182.8 (se 55.2) at 3 h (1 of 7 days better); the same with the history quotes (+389.7, se 57.7, 0 of 7; +297.5, 1 of 7).
  Cause: section 3, the basis is several times the horizon sigma. The ladder is centred on the print, the perp fair on a different index.
- **At 12 h they are not told apart**: G aligned minus mid +9.2 (se 26.8), better on 2 of 7 days; log loss +0.009 (se 0.075). On far rungs only
  (|z| >= 1, same 7 days) the perp fair is slightly better: -8.6 (se 19.1), 6 of 7 days; G 30d -9.3 (se 21.0); empirical -7.7 (se 24.6); with the
  basis carried +22.8 (se 17.5). t under 0.5 each: **not a lead, a handful (7) of close days**. The history 12 h row (5 days, hourly closing quotes on
  rungs that traded) goes the other way, +119.3 (se 110.1).
- Lagged vs same-hour perp on the history rows gives the same picture (out §4b, lag 0 h: +389.3 / +269.8 / +121.0).

## 5. What this means for a post-only maker with fair = book mid [out §5, 5b]
- **Gap against the tick.** The bot quotes one tick (1c) inside each best bid; with fair = mid its booked cushion per side is half the spread minus
  a tick, 1.0 to 1.3c on 7 of 8 close days in the maker-eligible frames (12-24: 8.8c). The measured mid-minus-fair gap is 3 to 14 times that: today
  +13.5/+13.8c against the perp-vol fair, +2.7/+3.7c if the last print basis is carried, 0 if the ladder's own centre is right. On the P8-07 rungs
  now: YES bid 0.20 is worth -13.0/-13.8c and the NO bid 0.79/0.80 is worth +14.0/+13.8c if the perp-vol fair (b = 0) is right; -2.2/-3.7c and +3.2/+3.7c
  with the carried basis. **But the centre uncertainty (5.5c per 1% of basis, daily basis change sd 1.6%) is 4 to 9c on those rungs, bigger than the
  tick, so the sign of the gap is not established: it is "the maker is on one side of an unmodelled basis".**
- Per close day, maker-eligible quotes, mid minus G aligned (c): 12-21 -28.5, 12-22 -14.5, 12-23 -17.4, 12-24 -16.0, 12-28 -2.0, 12-29 +3.0,
  12-30 +7.3, 12-31 (open) +16.4. Mean -6.5c (se 5.3) over 8 days is meaningless: the days have two signs, and follow the basis.
- **Which side is hit** (volume steps on KXNATGASD since 12-27, taker-aggressor read from `last`; 12-29 19Z on for rungs more than 3 h out) [§5b]:
  on upper-wing rungs with mid <= 0.35 or >= 0.65 and > 3 h to the close, takers **sold YES** (hit a YES bid, the side the maker holds long) in 194
  steps against 88 bought YES (12-29: 32 vs 9; 12-30: 150 vs 74; 12-31 so far 12 vs 5, so 3 of 3 days majority sell by steps; by contracts 12-29 1,297 vs 115,
  12-30 3,613 vs 3,573). On lower-wing far rungs takers **bought YES** (hit the maker's NO bid): 22 steps against 6 (2 days). So the flow
  leans to selling the outside-the-money YES and buying the inside one, i.e. a two-sided quote tends to be filled on the side that leaves the maker
  long the wing's longshot (YES bid on the upper wing, NO bid on the lower wing). Held to the result, a post-only quote one tick inside on those
  fills (markout `mk+1`, first in line, upper bound, weight min(n,10), maker fee 0 per the fee field): far upper YES-bid fills +13.5c on 2 settled
  days (12-29 +28.4, 12-30 -1.5) but only +1.5c at 10 minutes; far upper NO-bid fills -47.1c at the result (12-29 -72.5, 12-30 -21.7), -5.9c at 10
  minutes. Two settled days of far-step data: **descriptive only, no inference**; the two days were days on which the print finished above the
  ladder's 12 h centre (basis drifting up).
- **What the PM should read from P8-07's natgas fills.** (a) P8-07 has **no natgas fill yet** (3 fills, all 12-30, none KXNATGASD; ledger
  `data/accounts/P8-07.json`); (b) T2.835 and T2.840 are nested: one bet, **one close day (12-31)**, whatever the fill count; (c) a YES-bid fill
  settles on whether the Pyth print is above 2.835/2.840 at 22:00Z (perp-vol fair 0.07, carried-basis 0.18, ladder 0.20), a 0 or 1 outcome of -0.20
  or +0.80 per contract against a +1c booked tick: the single close tells nothing about the tick, it tells about the basis. Read the v5
  reconciler's tick-versus-outcome split, and put the Pyth-minus-perp basis of that day next to it (print minus perp ref at the close, section 1
  format); (d) the maker's `fair` is the mid, so its `edge at fill` cannot show the gap measured here; (e) natgas is the series whose perp is
  the poorest stand-in for the settle: the P5 note measured copper -3 bp (sd 9), WTI +27 (sd 37), Brent -37 (sd 55) and natgas sd 338 bp on 18 pairs (I
  did not remeasure those; this note's natgas basis sd is 333 bp over 25 closes), so a natgas fill is not comparable to a copper or gold fill as maker evidence.

## Caveats (all of them)
- Sigma is from 728 hourly candles (trades, not the index); 7d has 87 hourly observations, 30d 486; one regime of falling gas (perp candles 3.4 to 3.8 in
  November and early December, 2.7 now); the empirical 12 h fair has about 33 independent windows; windows overlap. The aligned sigma assumes the 30-day hour-of-day profile holds
  tomorrow; the horizon is measured from the previous frame, and holiday hours (12-24 early close, 01-01) are taken from candle existence or the weekday rule.
- The print is taken to be the Pyth NATGAS feed (rule text of a sibling market; not verified); the Pyth series is not in the repo. Which contract month
  the HHGAS1M index is on is not known. Perp `ref` is used as centre as asked, although the perp's own book sits 1.4% below it (2.673 vs 2.711): centring on the
  book would lower every upper-wing fair by a further 5.5c per 1%.
- Frame choice: the frame nearest 1 h, 3 h, 12 h before the close within 15, 15, 20 minutes; before 12-26 only the 30-minute frames exist; 12-25..12-27 had no
  daily event. 3 h and 1 h cells: 3 recorded days in the "last 3 days" window, 5 to 7 in the scoring. The 1 h ladder has 4 to 13 two-sided rungs. The nested-rung
  structure is handled by averaging inside the close day, not by a model of dependence; rung counts differ by day.
- History rows (§4b): Kalshi's hourly candles, closing best bid/ask of the hour, sizes unknown, only rungs that traded in the last 8 days of their
  market, so rungs are selected; the perp is the candle close, not the index; the previous-hour perp is a 1 h stale centre; basis there is candle-based.
  11-30..12-17 only (candles start 11-16, at least 14 days before each close).
- The scoring clips probabilities to [0.005, 0.995], which makes log loss for a confident wrong fair (e.g. 3.5) depend on the clip. Brier is the number to read.
- Section 5b: volume steps with a book at most 200 s old (634 dropped as `old_book`, 199 `inside`); far (> 3 h) steps exist only from 12-29 19Z; `mk+1`
  assumes first in the queue and ignores that the maker's own better quote would have changed the flow; lots of one step are far above the bot's 10.
- Not done: no Pyth series, so the basis could not be decomposed into contract month, index and timing; no per-order ledger log (still open as
  request (2)); no fill-level read of P8-07 natgas (none exists); no simulation of the maker on natgas with `backtest.py --mode fine --prints`
  (not asked; the markout `mk+1` rows above are the only fill model used).
- Nothing here is an edge claim; every "richer / cheaper" is relative to a perp-vol fair whose centre is exactly the thing the evidence says is
  unreliable, and the sample is 3 to 7 close days.
