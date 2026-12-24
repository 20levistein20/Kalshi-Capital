# WTI m2 (and m1) replayed on every settled KXWTI daily in the ledger - 2026-12-24

Desk P1 quant research. Paper money; read-only on `data/`; no Kalshi connector used; no strategy, engine or data file touched.
Question: does the gated mutant `strategies/p1_crude/p1_wti_ladder_perp_m2.py` (LADDERFAIR-104) show edge **at settlement** on all settled
KXWTI daily ladders now in the ledger, not just 12-21?

## Verdict (read this first)
**Inconclusive. There is no evidence of a +1c realised edge, and no evidence against one; the sample is far too small to say either.**
- Settled KXWTI dailies in the ledger: **3** (12-21, 12-22, 12-23). m2 traded all three, so **3 independent subjects**. (12-24 settles today 19:30Z, 12-28 on 12-28.)
- On those 3 subjects m2's settled buys (34 fills, 887 lots, all YES, all taker, none inside 103 min of the settle) show a realised edge of **+15.0c/contract
  (+14.2c after fees)** and no losing lot. That is **luck-compatible**: the bot's own fair and the market price both give about a 46-58% chance that all three days
  are lossless (it bought deep in-the-money YES at 0.70-0.94 and won every time; one loss day would have cost ~$200-350 against +$126 gained). z = 0.73 on the binary-payoff standard error.
- The whole book is **negative**: backtest snaps -$147.41 (out-of-sample half -$149.61), because of 12-24/12-28 positions that are NOT settled yet (round trips -$77 on 12-24, wings marked at the bid -$51 on 12-28, fees). Those are not settlement outcomes, so they are not evidence either way, but they are not edge.
- m1 on the same data: realised edge **-1.5c/ct**, hold-to-settlement net -$62, engine -$314: the clock repair did remove m1's last-hour wing buys (8 of m1's 60 buys were within 90 min of the settle, 2 after it; m2: 0 and 0), and m2 lost less. A repair of a bug is not a demonstration of edge.
- To detect a true +1c realised edge (one-sided 5%, power 80%) you need **about 7,900 independent subjects** (~32 years of daily events); +2c needs ~1,970, +5c ~316, +10c ~79, +15c ~36 (all at the observed per-contract s.d. 0.357). The pre-declared kill line "realised edge < +1c after 60 settled rung trades or 30 days" cannot be decided by realised edge alone: 30 days is ~21 subjects, smallest detectable edge ~19c.

## 1. Backtests (commands run from the repo root; outputs beside this note)
Data: 215 ledger frames, 2026-12-19 23:36Z to 12-24 13:11Z (the committed `research/backtests/p1_wti_ladder_perp_m2.json` used 97 frames to 12-22 00:52Z). `settled.json` holds only 5 KXWTI rungs (4 of 12-21, 79.99 of 12-22): the backtester settles only rungs in that file and marks every other open lot at the last ledger bid.

| run | command | snaps pnl (ret) | max dd | sharpe | fills (perp) | fees | edge@fill | out-of-sample half (from 12-22 ~06:24Z): pnl / sharpe / fills | in-sample half pnl / fills |
|---|---|---|---|---|---|---|---|---|---|
| **m2 default** | `python3 scripts/backtest.py strategies/p1_crude/p1_wti_ladder_perp_m2.py --mode all --split 0.5` | **-147.41** (-0.01474) | 0.02305 | -7.54 | 162 (12) | 38.33 | 0.03021 | **-149.61 / -10.91 / 114** | +2.15 / 48 |
| m2 candles (same run) | (same) | 0.0 | 0 | - | 0 | 0 | - | 0 fills (the candle world has no ladder markets) | |
| m2 sim (same run, plumbing only) | (same) | -356.73 and -5.36 | | | | | | not evidence | |
| committed m2 (97 frames) | file in git | +14.38 | 0.00145 | 12.67 | 43 (5) | 5.45 | 0.00415 | +15.12 / 18.97 / 42 | -0.37 / 1 |
| m1 (P1-03 parent) | `python3 scripts/backtest.py strategies/p1_crude/p1_wti_ladder_perp_m1.py --mode all --seeds 0 --split 0.5` | **-314.40** (-0.03144) | 0.04093 | -13.44 | 123 (13) | 56.10 | 0.03265 | -337.81 / -21.87 / 100 | +24.57 / 23 |

**Did the numbers change vs the committed file? Yes, completely: +14.38 -> -147.41 (fills 43 -> 162, fees 5.45 -> 38.33).** The change is the data, not the code: re-running m2 on the same first 97 frames (`wti-m2-replay-2026-12-24.py fills ... --until 2026-12-22T00:52`) reproduces the committed +14.38, 43 fills, fees 5.45, edge 0.00415 exactly (`...fills_m2_97frames.out.txt`). The committed backtest JSON was copied to the scratchpad first; `research/backtests/p1_wti_ladder_perp_m2.json` now holds the default run above (the variant runs overwrote it; the default-run file was restored afterwards). The m1 JSON was left as committed.

Where the -147.41 comes from (ladder only, bot-actual incl. its "edge gone" exits; unsettled lots at the last ledger bid; `fills_m2_default.out.txt`):

| event | status | closed round trips | held to settle | open at bid | fees | net |
|---|---|---|---|---|---|---|
| 26DEC2118 | settled | +22.81 | 0 | 0 | 3.13 | **+19.68** |
| 26DEC2218 | settled | +35.73 | +10.90 | 0 | 3.60 | **+43.03** |
| 26DEC2318 | settled | +5.31 | 0 | 0 | 4.01 | **+1.30** |
| 26DEC2418 | NOT settled (settles 12-24 19:30Z) | -77.10 | 0 | 0 | 12.30 | -89.40 (373 lots still held) |
| 26DEC2818 | NOT settled | 0 | 0 | -50.76 | 8.66 | -59.42 (2,623 lots at ~0.04-0.05, marked at the bid) |
| ladder total | | | | | | -84.81; engine all-in -147.41 (the rest is perp hedge P&L/marks, 12 perp fills, fees 6.63) |

The three settled events together net **+$64.01** as the bot actually traded them (it exits early when "edge gone", so that is less than the +$125.56 of holding every buy to settlement).

## 2. Settled KXWTI daily events in the ledger (`...events.out.txt`)
| event | close | assumed settle (close - 4 h) | settled bracket (settle in) | source |
|---|---|---|---|---|
| 26DEC2118 (12-21) | 12-21 23:30Z | 19:30Z | [81.49, 81.99): 80.49/80.99/81.49 YES, 81.99 NO | settled.json (4 rungs) = inferred, agree |
| 26DEC2218 (12-22) | 12-22 23:30Z | 19:30Z | [83.99, 84.49) | settled.json has only 79.99 YES (agrees); rest INFERRED from the last frame 23:25Z |
| 26DEC2318 (12-23) | 12-23 23:30Z | 19:30Z | [80.99, 81.49) | NO rung in settled.json; INFERRED from the last frame 23:23Z |
| 26DEC2418 (12-24) | 12-24 23:30Z | 19:30Z | not settled (last frame 13:11Z) | |
| 26DEC2818 (12-28) | 12-28 23:30Z | 19:30Z | not settled; first listed 12-24 00:55Z, 4 rungs | |

**Caveat that matters:** for 12-22 and 12-23 the outcomes are not in `settled.json`; I read them from the frozen ladder in the last frame before the close (YES rungs bid 0.96-0.99, NO rungs no bid and ask 0.01-0.04, monotone, 0 unclassified rungs). The same method reproduces all 5 rungs that `settled.json` does hold. The settle value itself is not in the ledger. These inferred outcomes score fills after the run; the replay itself never saw them (the backtester reveals only `settled.json` entries, and only after their timestamp, and neither strategy reads `ctx.settled`).

## 3. Parameter variants (three, chosen before running, all recorded; none is "the result")
All inside the file's BANDS (margin [0.015, 0.08], no_entry_min [90, 360]). `--mode snaps` only (candles = 0 fills).
| # | command | snaps pnl (ret) | dd | sharpe | fills (perp) | fees | edge@fill | out-of-sample: pnl / sharpe / fills | settled-buy realised edge/ct, subjects with fills |
|---|---|---|---|---|---|---|---|---|---|
| default | (section 1) | -147.41 | 0.02305 | -7.54 | 162 (12) | 38.33 | 0.03021 | -149.61 / -10.91 / 114 | +0.1502, 3 |
| V1 | `python3 scripts/backtest.py strategies/p1_crude/p1_wti_ladder_perp_m2.py --mode snaps --split 0.5 --params '{"margin": 0.06}'` | -151.72 (-0.01517) | 0.02079 | -8.83 | 94 (12) | 30.69 | 0.03168 | -152.30 / -12.56 / 76 | +0.1811, 2 (12-23: no fill) |
| V2 | `... --params '{"no_entry_min": 240}'` | -141.05 (-0.0141) | 0.02186 | -7.57 | 155 (12) | 35.17 | 0.02976 | -143.15 / -10.96 / 108 | +0.1336, 3 |
| V3 | `... --params '{"margin": 0.015}'` | **-234.11** (-0.02341) | 0.02995 | -11.47 | 214 (16) | 52.05 | 0.0213 | -238.77 / -16.73 / 163 | +0.0830, 3 (12-23 lost -$16.62) |

Every variant is negative in the backtester and in the out-of-sample half; V3 (the loosest margin) is the worst and is the only one with a losing settled subject (12-23). No variant is better than the default in a way that means anything (-141 vs -147 is noise). I am not adopting any of them.

## 4. Per-fill table: m2 default, every settled ladder buy (hold-to-settlement view: net = qty x (outcome - price) - fee; no exit assumed)
Columns: fill time, event, side held, strike, price paid, lots, bot's fair for the side held, minutes to the assumed 19:30Z settle, outcome of the side held, taker/maker, net $ after fee, realised edge per contract (outcome - price). All 66 buys (incl. the 32 on unsettled 12-24/12-28 events, n/a) are in `...fills_m2_default.out.txt` and `.json`.
```
  time        event     side strike  price  qty   fair   min2settle outcome mkr  net$      edge/ct
  12-21 00:01Z 26DEC2118 Y    78.99   0.92   24    0.958  1169      WIN     T    +1.79     +0.080 
  12-21 00:32Z 26DEC2118 Y    78.99   0.92   24    0.967  1138      WIN     T    +1.79     +0.080 
  12-21 02:20Z 26DEC2118 Y    79.49   0.91   9     0.953  1029      WIN     T    +0.75     +0.090 
  12-21 04:54Z 26DEC2118 Y    79.99   0.85   8     0.891  875       WIN     T    +1.12     +0.150 
  12-21 05:24Z 26DEC2118 Y    79.99   0.85   23    0.895  845       WIN     T    +3.24     +0.150 
  12-21 05:24Z 26DEC2118 Y    79.49   0.92   20    0.957  845       WIN     T    +1.49     +0.080 
  12-21 05:55Z 26DEC2118 Y    80.49   0.64   7     0.686  815       WIN     T    +2.40     +0.360 
  12-21 05:55Z 26DEC2118 Y    79.99   0.79   7     0.837  815       WIN     T    +1.38     +0.210 
  12-21 05:55Z 26DEC2118 Y    79.49   0.88   33    0.928  815       WIN     T    +3.71     +0.120 
  12-21 07:57Z 26DEC2118 Y    78.99   0.90   2     0.954  692       WIN     T    +0.18     +0.100 
  12-21 07:57Z 26DEC2118 Y    78.49   0.94   7     0.986  692       WIN     T    +0.39     +0.060 
  12-21 08:59Z 26DEC2118 Y    78.49   0.94   7     0.981  631       WIN     T    +0.39     +0.060 
  12-21 10:00Z 26DEC2118 Y    79.99   0.71   8     0.771  569       WIN     T    +2.20     +0.290 
  12-21 10:00Z 26DEC2118 Y    78.49   0.95   7     0.990  569       WIN     T    +0.32     +0.050 
  12-21 11:02Z 26DEC2118 Y    80.49   0.65   34    0.698  508       WIN     T    +11.35    +0.350 
  12-21 14:05Z 26DEC2118 Y    80.99   0.83   24    0.876  325       WIN     T    +3.84     +0.170 
  12-21 17:40Z 26DEC2118 Y    80.49   0.92   2     0.977  109       WIN     T    +0.14     +0.080 
  12-22 01:23Z 26DEC2218 Y    80.49   0.83   72    0.878  1087      WIN     T    +11.52    +0.170 
  12-22 01:23Z 26DEC2218 Y    79.99   0.90   66    0.948  1087      WIN     T    +6.18     +0.100 
  12-22 02:24Z 26DEC2218 Y    79.49   0.93   64    0.971  1025      WIN     T    +4.18     +0.070 
  12-22 05:58Z 26DEC2218 Y    80.99   0.63   2     0.692  811       WIN     T    +0.70     +0.370 
  12-22 12:07Z 26DEC2218 Y    81.99   0.77   53    0.845  443       WIN     T    +11.53    +0.230 
  12-22 12:07Z 26DEC2218 Y    81.49   0.88   37    0.951  443       WIN     T    +4.16     +0.120 
  12-22 12:07Z 26DEC2218 Y    80.99   0.93   62    0.988  443       WIN     T    +4.05     +0.070 
  12-22 17:16Z 26DEC2218 Y    82.99   0.91   21    0.978  133       WIN     T    +1.76     +0.090 
  12-22 17:16Z 26DEC2218 Y    83.49   0.80   24    0.866  133       WIN     T    +4.53     +0.200 
  12-23 11:08Z 26DEC2318 Y    79.99   0.88   21    0.938  501       WIN     T    +2.36     +0.120 
  12-23 11:08Z 26DEC2318 Y    80.49   0.80   20    0.853  501       WIN     T    +3.77     +0.200 
  12-23 11:08Z 26DEC2318 Y    79.49   0.94   31    0.978  501       WIN     T    +1.73     +0.060 
  12-23 11:39Z 26DEC2318 Y    79.99   0.88   26    0.935  471       WIN     T    +2.92     +0.120 
  12-23 11:39Z 26DEC2318 Y    80.49   0.78   2     0.842  471       WIN     T    +0.41     +0.220 
  12-23 11:39Z 26DEC2318 Y    79.49   0.94   32    0.977  471       WIN     T    +1.79     +0.060 
  12-23 15:12Z 26DEC2318 Y    79.99   0.85   23    0.902  257       WIN     T    +3.24     +0.150 
  12-23 17:46Z 26DEC2318 Y    80.99   0.70   85    0.769  103       WIN     T    +24.25    +0.300 
```
Totals (34 fills, 887 lots): gross +133.23, fees 7.67, **net +125.56**; realised edge **+0.1502/ct** (net of fees +0.1416); mean price 0.850, mean bot fair 0.903 (logged edge net of fee +0.0529). All YES (zero NO buys), all taker, earliest 1,169 min and latest 103 min before the settle.
Per subject: 12-21 +36.48 (17 fills/246 lots), 12-22 +48.61 (9/401), 12-23 +40.47 (8/240). **3 independent subjects**: all rungs of one day are one bet on one settle (a day is lossless iff settle >= its highest YES strike bought: 80.99 at 0.83, 83.49 at 0.80, 80.99 at 0.70).
The 12-23 17:46Z 80.99 YES (85 lots at 0.70, +$24.25) settled in [80.99, 81.49), i.e. within 0.50 of the strike: the biggest single winner was a close call.
`...stats.out.txt`: P(all 3 days lossless) is ~0.46 if market prices are calibrated, ~0.58 if the bot's fair is calibrated. The sample cannot tell the two apart.

## 5. The same computation for m1 (P1-03's code), like for like
Settled buys: 23 fills, 2,650 lots, **net -62.34 after fees** (gross -40.36, fees 21.98), realised edge **-0.0152/ct** (-2.35c/ct net), mean price 0.221 vs mean bot fair 0.302 (logged +8.1c). 3 subjects: 12-21 **+86.70**, 12-22 **-34.06**, 12-23 **-114.98**; every day had at least one losing lot. It bought longshots (YES at 0.04-0.33) near the settle: 8 of its 60 buys were within 90 min of the settle and 2 after it (-13 and -106 min); m2 has 0 and 0. The 12-21 +86.70 is one 222-lot YES at 0.27 that won (+$159) against 428 lots at 0.14 that lost (-$64). Bot-actual ladder P&L on the 3 settled events: +32.89, -42.13, -84.12 = **-93.36**; engine all-in -314.40.
```
  time        event     side strike  price  qty   fair   min2settle outcome mkr  net$      edge/ct
  12-21 07:26Z 26DEC2118 Y    79.49   0.81   42    0.854  723       WIN     T    +7.52     +0.190 
  12-21 10:00Z 26DEC2118 Y    79.49   0.82   7     0.874  569       WIN     T    +1.18     +0.180 
  12-21 10:00Z 26DEC2118 Y    78.49   0.95   7     0.984  569       WIN     T    +0.32     +0.050 
  12-21 13:35Z 26DEC2118 Y    80.99   0.64   1     0.712  354       WIN     T    +0.34     +0.360 
  12-21 18:11Z 26DEC2118 Y    81.49   0.27   222   0.331  79        WIN     T    +158.99   +0.730 
  12-21 18:42Z 26DEC2118 Y    81.99   0.14   428   0.184  48        LOSE    T    -63.53    -0.140 
  12-21 19:43Z 26DEC2118 Y    81.99   0.07   64    0.148  -13       LOSE    T    -4.78     -0.070 
  12-21 21:16Z 26DEC2118 Y    81.99   0.05   250   0.267  -106      LOSE    T    -13.34    -0.050 
  12-22 05:58Z 26DEC2218 Y    80.49   0.77   77    0.821  811       WIN     T    +16.75    +0.230 
  12-22 05:58Z 26DEC2218 Y    79.99   0.86   69    0.917  811       WIN     T    +9.07     +0.140 
  12-22 08:32Z 26DEC2218 Y    81.99   0.62   7     0.679  657       WIN     T    +2.54     +0.380 
  12-22 08:32Z 26DEC2218 Y    81.49   0.75   21    0.825  657       WIN     T    +4.97     +0.250 
  12-22 08:32Z 26DEC2218 Y    80.99   0.86   7     0.918  657       WIN     T    +0.92     +0.140 
  12-22 10:35Z 26DEC2218 Y    80.99   0.91   11    0.948  535       WIN     T    +0.92     +0.090 
  12-22 12:07Z 26DEC2218 Y    80.99   0.93   54    0.967  443       WIN     T    +3.53     +0.070 
  12-22 18:17Z 26DEC2218 Y    84.99   0.14   428   0.199  73        LOSE    T    -63.53    -0.140 
  12-22 19:19Z 26DEC2218 Y    84.99   0.04   216   0.105  11        LOSE    T    -9.23     -0.040 
  12-22 19:19Z 26DEC2318 Y    85.49   0.18   34    0.222  1451      LOSE    T    -6.48     -0.180 
  12-23 17:46Z 26DEC2318 Y    82.49   0.04   3     0.080  103       LOSE    T    -0.13     -0.040 
  12-23 17:46Z 26DEC2318 Y    81.99   0.11   270   0.206  103       LOSE    T    -31.56    -0.110 
  12-23 17:46Z 26DEC2318 Y    81.49   0.33   181   0.415  103       LOSE    T    -62.54    -0.330 
  12-23 18:17Z 26DEC2318 Y    81.99   0.12   230   0.221  73        LOSE    T    -29.31    -0.120 
  12-23 19:18Z 26DEC2318 Y    80.99   0.27   21    0.374  12        WIN     T    +15.04    +0.730 
```
Reading: m2 and m1 differ on exactly the thing LADDERFAIR-104 said they would (m2 does not buy wings in the last hour; m1 does and loses most of them), and the repaired bot lost less. That is a confirmation of the mechanism, on 3 subjects, not of an edge.

## 6. Statistics and sample size (`...stats.py` / `.stats.out.txt`)
- Per-contract payoff s.d. at the mean price 0.85 is sqrt(0.85 x 0.15) = 0.357; a subject's rungs move together, so a subject is one draw.
- Observed realised edge +0.150 on 3 subjects: standard error 0.357/sqrt(3) = 0.206, z = 0.73. (A t-test on the three per-subject P&Ls looks "significant" because the three nets are near-identical; that is an artefact of three lossless binary outcomes, not precision.)
- Subjects needed, one-sided 5%, power 80%: +1c 7,895 | +2c 1,974 | +5c 316 | +10c 79 | +15c 36. With 3 subjects the smallest detectable edge is 0.51/ct; with 21 (30 days of weekday dailies) 0.19/ct.
- The kill rule's "+1c" is untestable by realised edge at this size. A calibration test on every rung (log score of the bot's fair vs the market mid against outcomes, ~20 rungs x subject) uses much more information per day but its rungs are still correlated within a day; treat that as a next step, not as a rescue.

## 7. What this does not show / risks in this replay
- Outcomes for 12-22/12-23 are inferred from the frozen ladder (section 2); the settle value and the exact settle time are not in the ledger. The 4 h close-minus-settle lag is the idea file's assumption (not verified for DST). If a settle is not at 19:30Z the guard window moves.
- Backtester fills: a taker buy at the ask on a 30-min snapshot with the engine's fees; no queue, no latency. Sizing is the engine's rookie sizing in a $10,000 sandbox.
- Selection: m2 buys only deep ITM YES rungs for the settled days, which pay +5-15c when they win and lose ~all when they do not. Rare-loss payoffs look like edge until the loss day. The unsettled 12-24 round trips (-$77 realised, 373 lots held) and the 12-28 wings (2,623 lots at 0.04-0.05, marked -$51) are the other side of the same book: out-of-the-money wing buys priced from a 0.30 vol input that the ladder's own implied vol (0.33-0.51 per LADDERFAIR-104) exceeds.
- 12-24 settles today at 19:30Z and will be subject #4 for m2 (373 lots, 15 fills); re-run this note's commands after ~23:35Z. `settled.json` only receives rungs the fund held or watched, so the inference step is still needed.
- `research/notes/wti-settle-holiday-2026-12-24.*` is another agent's file; I did not use it.

## 8. Files
- `research/notes/wti-m2-replay-2026-12-24.py` (events, fills; copy of the backtester's tick loop that keeps fills) and `.stats.py`.
- Raw: `.cmd1_m2_default.out.txt`, `.cmd2_var1_margin0.06.out.txt`, `.cmd3_var2_noentry240.out.txt`, `.cmd4_var3_margin0.015.out.txt`, `.cmd5_m1_default.out.txt` (the five `scripts/backtest.py` commands), `.events.out.txt`, `.fills_m2_default.out.txt`, `.fills_m1_default.out.txt`, `.fills_m2_var1.out.txt`, `.fills_m2_var2.out.txt`, `.fills_m2_var3.out.txt`, `.fills_m2_97frames.out.txt`, `.stats.out.txt`, and `.fills_*.json` (per-fill rows).
- Commands for the per-fill runs: `python3 research/notes/wti-m2-replay-2026-12-24.py events`; `python3 research/notes/wti-m2-replay-2026-12-24.py fills <file> [--params JSON] [--label NAME] [--until 2026-12-22T00:52]`; `python3 research/notes/wti-m2-replay-2026-12-24.stats.py`.
