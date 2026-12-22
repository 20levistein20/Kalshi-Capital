---
id: CRACK-205
title: Maker-entry perp costs for every spread/ratio mean-reversion bot - REJECTED, no pair x threshold x cost regime has a positive day-cluster lower bound; the roll check is pre-registered for 2026-12-30..2027-01-02
family: crack
desk: P2, P6, P7
mandate: P2
author: "researcher subagent for the Head of Research"
status: rejected
claimed_by: null
created: 2026-12-22
---

## Hypothesis
CRACK-204 found the perp-implied crack deviation about one tenth of the round-trip cost and noted the paper broker is taker-only (`engine/broker.py` line 219: "perps are taker-only in the paper broker (maker needs the perp tape)"). Widened: the same cost wall sits in front of EVERY dollar-neutral spread/ratio bot (P2 Brent-WTI, diesel and RBOB cracks; P6 gold/silver; P7 copper/gold and aluminium/copper). The hypothesis tested: a maker-entry (or maker both ways) model would cut the round trip from about 51-59 bps of leg notional to about 28-34 bps (entry maker) or 9-17 bps (maker both ways at 5 bps), and that flips at least one pair to a positive lower bound. **Result: it does not. Even with a free fill (fill probability 1), the half spread credited on every maker fill and no adverse selection, no pair x threshold x cost cell clears the pre-declared rule (day-cluster 95% lower bound above 0 with at least 10 entry-day clusters); the largest cell has 8 clusters. Before any cost at all, no pair shows a gross reversion lower bound above 0 with 10 clusters.** The binding constraint is the size and reliability of the gross reversion in 30 days of data, not the fee.

## Mechanism (why the edge would exist, and who is on the other side)
Unchanged from SPREADMR-201, CRACK-202, RATIOMR-602/603/702: one-sided outright flow in one leg (macro headlines, ETF/index rebalancing, thin perp books) pushes the spread off its local mean; arbitrage and cross-asset allocators pull it back. The new element would have been the maker: the counterparty to a post-only entry is an impatient taker crossing a 1-5 bps book, and it would keep "paying" the half spread as long as the book is thin. The test says that payment (0.5-4 bps per leg) is small next to what a maker entry costs in time: the median time to reversion in the replay is 7.5-30 hours, so a resting order is almost always filled before the spread reverts (section "Fill"), and the fill is not what fails; the gross reversion is.

## Markets and data
- Perps (hourly candles `data/cache/perp_candles.json`, 2026-11-22..12-22; diesel and RBOB only from 2026-12-10 16:00Z, 167 bars): Brent-WTI, 42 x KXDIESELFUTURE - WTI, 42 x KXRBOBFUTURE - WTI, KXGOLDPERP/KXSILVERPERP, KXCOPPERPERP/KXGOLDPERP, KXALUMINUMPERP/KXCOPPERPERP. Half spreads per leg: 2-min tape (`data/meta/perp_tape.json`, 24 h, open book <= 30 bps): gold 0.55, silver 0.84, WTI 1.23, copper 1.46, Brent 2.79, diesel 2.85, RBOB 2.85, aluminium 4.06 bps (medians; p90 up to 7.3 for diesel).
- The 30-minute engine bars (`data/meta/perp_bars.json`) hold only 108 bars (about 2.25 days, 59-62 open for the weekday perps) and the tape 24 h: too short for any OU fit (half-lives are 7-51 h), so the OU fit and replay run on the hourly candles; bars and tape were used for costs and as a coverage check only. The repo's own candle backtests for these bots (`research/backtests/p2_brent_wti_ou_m2.json`, `p2_crack_ou_m1.json`, `p7_copper_gold_ratio.json`, mode candles, 30 days) show 0 fills (the known seeding artefact of CRACK-203), so they carry no evidence either way.
- Scripts and raw output (read `data/` and `config/` only, `python3 -I` from the repo root, byte-identical on re-run, bootstrap seed 205): `research/notes/crack-205-ou-cost.py` -> `crack-205-ou-cost.out.txt`; `crack-205-roll-prereg.py` -> `crack-205-roll-prereg.notyet.out.txt` and `crack-205-roll-prereg.placebo.out.txt`.
- Clock: slow (hourly candles / 30-min bars); nothing here needs the fast clock.

## Fee schedule: what the pages actually say (opened by me, 2026-12-22)
- [Kalshi fee schedule PDF](https://kalshi.com/docs/kalshi-fee-schedule.pdf) (WebFetch, "stored copy retrieved 2026-12-22 01:25 UTC"; header "Last updated and effective: July 7, 2026"): the **Perpetual Futures Fees** section has Table 1, exchange **taker** fee by tier of 30-day trailing perps + prediction volume: tier 0 ($0) **12.0 bps**, tier 1 (>= $100K) 10.0, tier 2 (>= $300K) 8.0, tier 3 (>= $1M) 6.0, tier 4 (>= $3M) 5.0, tier 5 (>= $10M) 4.0, tier 6 3.5, 7 3.2, 8 3.0, 9 2.8, 10 2.6; and Table 2, exchange **maker** fee: tier 0 **5.0 bps**, tier 1 4.0, tier 2 3.2, tier 3 2.4, tier 4 2.0, tier 5 1.6, tier 6 1.4 (or >= 0.1% perps maker volume), 7 1.2, 8 1.0, 9 0.8, 10 0.6 (the maker table has an alternative "minimum percent of perps maker volume" requirement for tiers 6-10, with OR). The page has no commodity, energy or metals specifics for perps.
- [Kalshi help, Fees](https://help.kalshi.com/en/articles/19008082-fees) (WebFetch, stored copy 2026-12-22 03:19 UTC): gives NO bps; says maker fees are lower than taker, tiers are by trailing 30-day volume across perps and prediction markets, "the maker fee drops to zero from $10 million" (this disagrees with the PDF, which shows 1.6 bps at the $10M tier: unreconciled, I do not know which is current), fees are on the position's full value, two fees per round trip, funding is separate, and it points to `kalshi.com/fee-schedule?product=perps` for the rates.
- [Kalshi docs, Get Fee Tiers (margin)](https://docs.kalshi.com/margin-rest/fees/get-fee-tiers) (WebFetch, stored copy 2026-10-17): its schema examples are `0.0005 = 5 bps` maker and `0.0012 = 12 bps` taker, and the page says they are examples, not the rates for any tier.
- **Blocked:** `https://kalshi.com/fee-schedule?product=perps` was NOT opened: the fetch was refused with PROVENANCE_REQUIRED (the user did not answer an earlier permission request in time). Nothing here is cited from it.
- **Reading:** tier-0 perps maker is **5.0 bps** and taker **12.0 bps** on the PDF, so `config/fund.json` `perps.fees.maker_bps` = 2.0 matches the **tier-4** maker rate (>= $3M of 30-day volume), where taker would be 5.0 bps, not 12.0. The config comment says the paper account sits in tier 0 and charges 12 bps taker, so 2.0 maker is inconsistent with it; 5.0 is the matching rate. Whether the paper fund's own 30-day volume should move it up the tiers is not something I measured. (UNVERIFIED beyond the PDF text as the fetch tool returned it; the config's claim that "energy and FX perps carry fees (Oct 2026 filing)" I did not open.) This study carries both 5.0 and 2.0.

## Method (design vs evaluation, no look-ahead)
- No parameter is tuned. Fixed a priori: z grid {1.5, 2.0, 2.5, 3.0}, z_out 0.3 and stop 4 (the bots' defaults), trailing 96-bar OU fit with the bots' screens (b < 0, t <= -1.0, half-life 3-240 bars, mean within 2 sd of the sample mean), time stop 3 half-lives (cap 168 bars), no entries Fri 16Z..Sun 23Z, flat at Fri 20Z or before any gap longer than 2 h, cooldown 8 bars after a stop; fees 12 / 5 / 2 bps; half spreads from the tape. **Section 1 (full-sample OU) is the in-sample DESIGN-style description; sections 3-4c are the EVALUATION** (walk-forward: the signal at bar t uses bars <= t, entry at that bar's close, exit at a later bar's close; first 96 bars are warm-up). There is no separate tuning sample, so nothing was selected on the evaluation data except the following disclosed reading: aluminium/copper was chosen as the best of 56 ratios by RATIOMR-603 on the same 30 days, so any cell of it is design-sample, not evaluation.
- Units: bps of "L", the mean leg notional (dollar spreads) or one leg (dollar-neutral log ratios). Taker round trip (a) = 2 x 12 x W + 2 x half-spread (W = 2 for equal legs); (b) maker entry/taker exit = 5.0 (or 2.0) x W + 12 x W with the entry credited the half spread and the exit paying it; (c) maker both ways = 2 x m x W - 2 x half-spread (take-profit exits only; stops, time stops and flats stay taker). Maker legs are credited the full half spread at the touch and charged no adverse selection: **a deliberately generous upper bound.**
- Intervals: 95% percentile bootstrap resampling ENTRY DAYS (4,000 resamples, seed 205). A cell passes only with lower bound > 0 AND at least 10 clusters (pre-declared; a one-cluster "interval" has zero width and is not evidence).

## Results
### 1. OU parameters, hourly candles, full sample (in-sample, descriptive)
```
== 1. full-sample OU on hourly closes (DESIGN-style, in-sample, descriptive). spread units: $/bbl or bps of ratio; sd in bps of leg notional ==
pair                         steps       b      t   hl_h step_sd_bps stat_sd_bps stat_sd_$
Brent-WTI                      462  -0.366 -10.19    1.5        65.4        84.5     0.722
Brent-WTI + jump rule          460  -0.049  -3.59   13.8        20.0        64.5     0.551
diesel crack (42*ULSD-WTI)     163  -0.037  -1.85   18.2        46.8       172.6     1.860
RBOB crack (42*RBOB-WTI)       163  -0.100  -2.96    6.6        30.3        69.5     0.624
gold/silver                    713  -0.015  -2.27   47.4        34.1       201.1       nan
copper/gold                    478  -0.013  -1.94   51.3        35.9       219.6       nan
aluminium/copper               478  -0.063  -3.74   10.6        38.7       110.6       nan
hl_h = ln2/-ln(1+b) in bars (a bar is one hour; weekend and holiday gaps are dropped from the regression, not bridged).
```
`step_sd_bps` is the residual sd of one hourly step; `stat_sd_bps` the stationary sd around the fitted mean (bps of leg notional); `hl_h` the half-life in bars (hours). Brent-WTI raw: the 11-24 22:00 / 11-25 00:00 candle prints (-$9.34 / +$8.65, about 15 hourly sd, the bad print SPREADMR-203 describes) force a 1.5 h half-life; with the SPREADMR-203 jump rule (steps > 6 x MAD dropped) it is 13.8 h and the stationary sd 64.5 bps. The two product cracks rest on 163 steps (about 7 trading days): diesel t -1.85 does not reject a unit root at conventional levels.

### 2. Round-trip cost by regime and the OU-implied break-even
```
== 2. round-trip cost per pair and regime, bps of L (median half spreads; maker legs credited the half spread at the touch = generous) ==
pair                           hsA   hsB     W a:taker/taker  b5:mk-in  b2:mk-in  c5:both  c2:both  OU-gross@z2 (z-0.3)*sd
Brent-WTI                     2.79  1.23  2.00          56.2      34.0      28.0     11.8     -0.2  143.6
Brent-WTI + jump rule         2.79  1.23  2.00          56.2      34.0      28.0     11.8     -0.2  109.7
diesel crack (42*ULSD-WTI)    2.85  1.23  2.00          57.0      34.0      28.0     11.0     -1.0  293.5
RBOB crack (42*RBOB-WTI)      2.85  1.23  2.00          56.6      34.0      28.0     11.4     -0.6  118.1
gold/silver                   0.55  0.84  2.00          50.8      34.0      28.0     17.2      5.2  341.9
copper/gold                   1.46  0.55  2.00          52.0      34.0      28.0     16.0      4.0  373.3
aluminium/copper              4.06  1.46  2.00          59.0      34.0      28.0      9.0     -3.0  188.1
a = 2 x 12 x W + 2 x half-spread (cross both ways); b = maker fee in + taker 12 out, entry credited +half spread, exit pays it (nets to 0);
c = maker both ways, credited +half spread twice (upper bound: assumes every take-profit exit fills at the touch). Stops/time/flat exits stay taker in the replay.

== 2b. break-even |z| if the reversion were complete: z* = z_out + cost / stationary_sd_bps (OU-implied; the bots' hurdle is the same arithmetic x1.1) ==
pair                          sd_bps         a        b5        b2        c5        c2   (z* above 4 = the stop: no trade possible)
Brent-WTI                       84.5      0.96      0.70      0.63      0.44      0.30
Brent-WTI + jump rule           64.5      1.17      0.83      0.73      0.48      0.30
diesel crack (42*ULSD-WTI)     172.6      0.63      0.50      0.46      0.36      0.29
RBOB crack (42*RBOB-WTI)        69.5      1.11      0.79      0.70      0.46      0.29
gold/silver                    201.1      0.55      0.47      0.44      0.39      0.33
copper/gold                    219.6      0.54      0.45      0.43      0.37      0.32
aluminium/copper               110.6      0.83      0.61      0.55      0.38      0.27
```
In the in-sample OU world the cost is small against the stationary sd (OU-implied gross at z = 2: 110-373 bps against 51-59 bps taker cost; break-even |z| 0.5-1.2), which is why the bots' hurdle passes. The evaluation below shows that this in-sample sd overstates what reverts out of sample.

### 3. The table: pair x threshold x cost regime -> net bps per round trip and trades per 30 days (EVALUATION)
Columns: `n` trades, `cl` entry-day clusters, `/30d` trades per 30 days, `med_R_h` median hours in the trade, `gross` mean gross bps; then net of each regime with the 95% day-cluster interval (`n/a` below 5 clusters), `*` = lower bound above 0 with at least 10 clusters (none); `touch%` = share of signals where both post-only legs at the signal-frame touch were reached by an hourly candle low/high before the exit signal (upper bound, UNVERIFIED that candle highs/lows are trade prints, no queue). b and c use fill probability 1.
```
units: bps of L per round trip, mean over trades with 95% day-cluster bootstrap [lo,hi] (4000 resamples of entry days, seed 205). b/c use fill = 1 (upper bound).
pair                         z_in   n  cl  /30d med_R_h   gross |             a net [lo,hi]            b5 net [lo,hi]            b2 net [lo,hi]            c5 net [lo,hi]            c2 net [lo,hi]  touch%
Brent-WTI                     1.5   5   4   6.1    11.0    16.0 |    -40.2 [   n/a (k<5) ]    -18.0 [   n/a (k<5) ]    -12.0 [   n/a (k<5) ]    -13.6 [   n/a (k<5) ]     -6.4 [   n/a (k<5) ]     60
Brent-WTI                     2.0   1   1   1.2    11.0    14.1 |    -42.1 [   n/a (k<5) ]    -19.9 [   n/a (k<5) ]    -13.9 [   n/a (k<5) ]    -19.9 [   n/a (k<5) ]    -13.9 [   n/a (k<5) ]    100
Brent-WTI                     2.5   1   1   1.2    11.0    14.1 |    -42.1 [   n/a (k<5) ]    -19.9 [   n/a (k<5) ]    -13.9 [   n/a (k<5) ]    -19.9 [   n/a (k<5) ]    -13.9 [   n/a (k<5) ]    100
Brent-WTI                     3.0   0   0   0.0   no trades
Brent-WTI + jump rule         1.5   8   5   9.7    11.0    19.0 |    -37.2 [ -62.8, -15.1]     -15.0 [ -40.6,   7.1]      -9.0 [ -34.6,  13.1]      -9.5 [ -40.6,  16.6]      -2.0 [ -34.6,  25.6]      62
Brent-WTI + jump rule         2.0   2   2   2.4    14.0    -6.2 |    -62.4 [   n/a (k<5) ]    -40.2 [   n/a (k<5) ]    -34.2 [   n/a (k<5) ]    -40.2 [   n/a (k<5) ]    -34.2 [   n/a (k<5) ]    100
Brent-WTI + jump rule         2.5   1   1   1.2    11.0    14.1 |    -42.1 [   n/a (k<5) ]    -19.9 [   n/a (k<5) ]    -13.9 [   n/a (k<5) ]    -19.9 [   n/a (k<5) ]    -13.9 [   n/a (k<5) ]    100
Brent-WTI + jump rule         3.0   0   0   0.0   no trades
diesel crack (42*ULSD-WTI)    1.5   1   1   5.8    30.0    -0.7 |    -57.7 [   n/a (k<5) ]    -34.7 [   n/a (k<5) ]    -28.7 [   n/a (k<5) ]    -34.7 [   n/a (k<5) ]    -28.7 [   n/a (k<5) ]    100
diesel crack (42*ULSD-WTI)    2.0   1   1   5.8    28.0   -31.8 |    -88.8 [   n/a (k<5) ]    -65.8 [   n/a (k<5) ]    -59.8 [   n/a (k<5) ]    -65.8 [   n/a (k<5) ]    -59.8 [   n/a (k<5) ]    100
diesel crack (42*ULSD-WTI)    2.5   0   0   0.0   no trades
diesel crack (42*ULSD-WTI)    3.0   0   0   0.0   no trades
RBOB crack (42*RBOB-WTI)      1.5   1   1   5.8    13.0    40.6 |    -15.9 [   n/a (k<5) ]      6.6 [   n/a (k<5) ]     12.6 [   n/a (k<5) ]      6.6 [   n/a (k<5) ]     12.6 [   n/a (k<5) ]    100
RBOB crack (42*RBOB-WTI)      2.0   0   0   0.0   no trades
RBOB crack (42*RBOB-WTI)      2.5   0   0   0.0   no trades
RBOB crack (42*RBOB-WTI)      3.0   0   0   0.0   no trades
gold/silver                   1.5   9   8  10.4    12.0     9.2 |    -41.6 [-134.3,  38.8]     -24.8 [-117.5,  55.6]     -18.8 [-111.5,  61.6]     -15.5 [-113.3,  70.0]      -6.2 [-105.7,  81.0]     100
gold/silver                   2.0   2   2   2.3     7.5   -37.1 |    -87.8 [   n/a (k<5) ]    -71.1 [   n/a (k<5) ]    -65.1 [   n/a (k<5) ]    -71.1 [   n/a (k<5) ]    -65.1 [   n/a (k<5) ]    100
gold/silver                   2.5   1   1   1.2    10.0   -73.9 |   -124.7 [   n/a (k<5) ]   -107.9 [   n/a (k<5) ]   -101.9 [   n/a (k<5) ]   -107.9 [   n/a (k<5) ]   -101.9 [   n/a (k<5) ]    100
gold/silver                   3.0   0   0   0.0   no trades
copper/gold                   1.5   9   7  10.9    13.0   -20.8 |    -72.8 [-111.2, -17.6]     -54.8 [ -93.2,   0.4]     -48.8 [ -87.2,   6.4]     -52.8 [ -93.2,   6.7]     -46.1 [ -87.2,  13.9]     100
copper/gold                   2.0   4   4   4.8     9.5     3.6 |    -48.4 [   n/a (k<5) ]    -30.4 [   n/a (k<5) ]    -24.4 [   n/a (k<5) ]    -25.9 [   n/a (k<5) ]    -18.4 [   n/a (k<5) ]    100
copper/gold                   2.5   1   1   1.2    20.0    55.3 |      3.3 [   n/a (k<5) ]     21.3 [   n/a (k<5) ]     27.3 [   n/a (k<5) ]     21.3 [   n/a (k<5) ]     27.3 [   n/a (k<5) ]    100
copper/gold                   3.0   0   0   0.0   no trades
aluminium/copper              1.5   8   7   9.7     9.0    68.4 |      9.4 [ -80.5,  81.3]      34.4 [ -55.5, 106.3]      40.4 [ -49.5, 112.3]      46.9 [ -51.9, 125.8]      55.9 [ -45.1, 136.9]      88
aluminium/copper              2.0   2   2   2.4    15.0   123.0 |     64.0 [   n/a (k<5) ]     89.0 [   n/a (k<5) ]     95.0 [   n/a (k<5) ]    101.5 [   n/a (k<5) ]    110.5 [   n/a (k<5) ]    100
aluminium/copper              2.5   1   1   1.2    14.0   236.6 |    177.6 [   n/a (k<5) ]    202.6 [   n/a (k<5) ]    208.6 [   n/a (k<5) ]    227.7 [   n/a (k<5) ]    239.7 [   n/a (k<5) ]    100
aluminium/copper              3.0   0   0   0.0   no trades
```
Cells with positive point means but no interval (n < 5 clusters): RBOB crack 1.5 (n = 1, b/c), copper/gold 2.5 (n = 1), aluminium/copper 2.0 and 2.5 (n = 2 and 1). The only cell with 8 clusters and a positive mean in every regime is aluminium/copper at z 1.5 (a: +9.4 [-80.5, 81.3]; c2: +55.9 [-45.1, 136.9]): the interval contains 0 in all five regimes. Taker-only (regime a) is negative or indistinguishable from 0 everywhere.

### 3c. The same question with more observations: fixed-horizon event study (overlapping entries, by-day clusters)
```
== 4c. fixed-horizon event study (more observations than the stateful replay; overlapping, so by-day clusters): gross = -sign(z) x (S_{t+h} - S_t) in bps of L ==
   every bar with fit accepted, z_in <= |z| < 4, outside the Fri-16Z..Sun-23Z no-entry window, horizon inside one session (no gap, before Fri 20Z). Net = gross - the regime's round-trip cost (section 2; maker exit at the horizon assumed to fill).
pair                         z_in   h    n  cl           gross [lo,hi]           a net [lo,hi]                b5 net                c2 net
Brent-WTI                     1.5   6   16   4    9.1 [   3.1,  35.8]   -47.1 [ -53.1, -20.4]   -24.9 [ -30.9,   1.8]     9.2 [   3.3,  35.9] 
Brent-WTI                     1.5  12   16   4   20.6 [   7.0,  27.3]   -35.6 [ -49.2, -28.9]   -13.4 [ -27.0,  -6.7]    20.8 [   7.1,  27.5] 
Brent-WTI                     1.5  24   11   2   26.7 [  10.3,  28.4]   -29.5 [ -45.9, -27.8]    -7.3 [ -23.7,  -5.6]    26.9 [  10.5,  28.5] 
Brent-WTI + jump rule         1.5   6   27   5    8.3 [   2.6,  24.5]   -47.9 [ -53.6, -31.7]   -25.7 [ -31.4,  -9.5]     8.5 [   2.8,  24.7] 
Brent-WTI + jump rule         1.5  12   27   5   12.1 [  -1.2,  24.9]   -44.1 [ -57.4, -31.3]   -21.9 [ -35.2,  -9.1]    12.3 [  -1.0,  25.1] 
Brent-WTI + jump rule         1.5  24   22   3    9.9 [  -9.9,  28.4]   -46.3 [ -66.1, -27.8]   -24.1 [ -43.9,  -5.6]    10.1 [  -9.7,  28.5] 
diesel crack (42*ULSD-WTI)    1.5   6   11   2  -18.0 [ -38.6, -15.9]   -75.0 [ -95.6, -73.0]   -52.0 [ -72.6, -49.9]   -17.0 [ -37.6, -14.9] 
diesel crack (42*ULSD-WTI)    1.5  12   11   2    1.3 [  -1.1,  24.9]   -55.8 [ -58.1, -32.1]   -32.7 [ -35.1,  -9.1]     2.3 [  -0.1,  25.9] 
gold/silver                   1.5   6   45   9    6.9 [ -32.7,  46.7]   -43.9 [ -83.5,  -4.0]   -27.1 [ -66.7,  12.7]     1.7 [ -37.9,  41.5] 
gold/silver                   1.5  12   41   9   40.7 [ -34.4, 119.4]   -10.1 [ -85.1,  68.6]     6.7 [ -68.4,  85.4]    35.4 [ -39.6, 114.2] 
gold/silver                   1.5  24   33   8   35.4 [ -31.6,  87.4]   -15.4 [ -82.4,  36.6]     1.4 [ -65.6,  53.4]    30.2 [ -36.9,  82.2] 
copper/gold                   1.5   6   55   7    9.6 [ -26.8,  60.0]   -42.4 [ -78.8,   8.0]   -24.4 [ -60.8,  26.0]     5.6 [ -30.8,  56.0] 
copper/gold                   1.5  12   53   7   -6.5 [ -60.4,  71.1]   -58.5 [-112.4,  19.1]   -40.5 [ -94.4,  37.1]   -10.5 [ -64.4,  67.1] 
copper/gold                   1.5  24   42   5  -71.2 [-141.9,  35.4]  -123.3 [-193.9, -16.6]  -105.2 [-175.9,   1.4]   -75.2 [-145.9,  31.5] 
copper/gold                   2.0   6   14   4   41.5 [ -35.6,  95.8]   -10.6 [ -87.6,  43.8]     7.5 [ -69.6,  61.8]    37.5 [ -39.6,  91.9] 
copper/gold                   2.0  12   14   4   43.8 [ -53.9, 120.2]    -8.2 [-105.9,  68.2]     9.8 [ -87.9,  86.2]    39.8 [ -57.9, 116.2] 
copper/gold                   2.0  24   12   3  -25.4 [-147.8,  45.6]   -77.4 [-199.9,  -6.4]   -59.4 [-181.8,  11.6]   -29.4 [-151.8,  41.6] 
aluminium/copper              1.5   6   48   8   26.6 [  -1.1,  57.8]   -32.4 [ -60.1,  -1.2]    -7.4 [ -35.1,  23.8]    29.6 [   1.9,  60.8] 
aluminium/copper              1.5  12   48   8   60.9 [  14.1, 112.4]     1.9 [ -44.9,  53.4]    26.9 [ -19.9,  78.4]    63.9 [  17.2, 115.4] 
aluminium/copper              1.5  24   48   8   61.2 [  38.4,  87.2]     2.2 [ -20.6,  28.2]    27.2 [   4.4,  53.2]    64.2 [  41.5,  90.2] 
  '*' = lower bound > 0 with >= 10 clusters.  Cells passing in net regimes: NONE
  Cells with positive gross lower bound (before any cost): NONE
```
No net cell passes, and **no pair has a positive GROSS lower bound with 10 clusters** (the largest is aluminium/copper h = 24: gross +61.2 [+38.4, +87.2] with 8 clusters; taker net +2.2 [-20.6, +28.2]; maker-in +27.2 [+4.4, +53.2]; maker both ways at 2 bps +64.2 [+41.5, +90.2]). That is the one pair a maker regime moves from "zero" to "positive", and it is (i) 8 clusters, below the pre-declared 10, (ii) the design-sample pair RATIOMR-603 picked from 56 (Holm-adjusted p 0.77 for its unit root in that note), (iii) maker both ways assumes every exit fills at the touch, and (iv) 63 pair x threshold x horizon cells were examined (20 had at least 10 events and are printed), so one positive lower bound is within what chance gives. Not an edge; its existing falsifier stays RATIOMR-603's (2027-01-12), unchanged by this note.

### 4. Fill: how often is the post-only entry never filled before the spread reverts?
Two bounds, neither a measurement (the perp tape has no trade prints, so a maker fill model can only be bounded):
- **Candle touch bound** (the `touch%` column): 60-100% of signals have both legs reached by an hourly low/high before the exit signal (Brent-WTI raw 60%, with the jump rule 62%, aluminium/copper 88% at z 1.5, 100% in every other cell with a trade); ignores the queue, so an upper bound.
- **Assumed fill hazard** (explicit assumption, not measured): each leg fills after an exponential wait of rate lam per hour, independent legs, unfilled orders cancelled free. P(both filled before reversion) = (1 - exp(-lam R))^2 over the replay's own times to reversion R (median 7.5-30 h):
```
== 4. fill sensitivity: P(post-only entry on both legs fills before the spread has reverted) ==
  Fill model A (bound, measured from candles): the 'touch%' column above (hourly low/high reached the quote; queue ignored).
  Fill model B (assumed, NOT measurable: the perp tape has no trade prints): each leg's order fills after an exponential wait with rate lam per hour,
  independent legs, so P(both filled before the exit signal after R hours) = (1-exp(-lam R))^2; unfilled orders are cancelled at no cost.
  Expected net per signal = P x net-if-filled (b5, entry credited, no adverse selection) = upper bound. 'trades/30d' = signals/30d x P.
pair                         z_in sig/30d  P(lam=0.05)  P(lam=0.1)  P(lam=0.25)  P(lam=0.5)  P(lam=1)  P(lam=4)   median R h; share R<=1h
Brent-WTI                     1.5     6.1        0.24        0.46        0.71        0.79        0.80        0.80    11.0; 0.20
Brent-WTI                     2.0     1.2        0.18        0.45        0.88        0.99        1.00        1.00    11.0; 0.00
Brent-WTI                     2.5     1.2        0.18        0.45        0.88        0.99        1.00        1.00    11.0; 0.00
Brent-WTI + jump rule         1.5     9.7        0.20        0.41        0.67        0.76        0.80        0.87    11.0; 0.25
Brent-WTI + jump rule         2.0     2.4        0.25        0.56        0.92        1.00        1.00        1.00    14.0; 0.00
Brent-WTI + jump rule         2.5     1.2        0.18        0.45        0.88        0.99        1.00        1.00    11.0; 0.00
diesel crack (42*ULSD-WTI)    1.5     5.8        0.60        0.90        1.00        1.00        1.00        1.00    30.0; 0.00
diesel crack (42*ULSD-WTI)    2.0     5.8        0.57        0.88        1.00        1.00        1.00        1.00    28.0; 0.00
RBOB crack (42*RBOB-WTI)      1.5     5.8        0.23        0.53        0.92        1.00        1.00        1.00    13.0; 0.00
gold/silver                   1.5    10.4        0.22        0.49        0.87        0.98        1.00        1.00    12.0; 0.00
gold/silver                   2.0     2.3        0.10        0.28        0.70        0.94        1.00        1.00     7.5; 0.00
gold/silver                   2.5     1.2        0.15        0.40        0.84        0.99        1.00        1.00    10.0; 0.00
copper/gold                   1.5    10.9        0.30        0.55        0.85        0.96        1.00        1.00    13.0; 0.00
copper/gold                   2.0     4.8        0.16        0.35        0.65        0.77        0.85        0.99     9.5; 0.25
copper/gold                   2.5     1.2        0.40        0.75        0.99        1.00        1.00        1.00    20.0; 0.00
aluminium/copper              1.5     9.7        0.16        0.35        0.63        0.79        0.91        1.00     9.0; 0.12
aluminium/copper              2.0     2.4        0.28        0.60        0.95        1.00        1.00        1.00    15.0; 0.00
aluminium/copper              2.5     1.2        0.25        0.57        0.94        1.00        1.00        1.00    14.0; 0.00
never-filled share = 1 - P. Adverse selection of a maker fill is not in P: P8's tape markout (research/notes/p8-perp-maker-economics-2026-12-22.out.txt) mid-minus-our-price at +6 min is between +0.3 (aluminium) and -5.5 (HH gas) bps per perp; pooled by quoted-spread bucket -1.4 to -3.7 bps (its section D); that is conditional on a through-fill.
```
Never-filled share = 1 - P: at lam = 0.25/h per leg it is 0-37% at z 1.5 (aluminium/copper 37%, Brent-WTI 33%); at lam = 0.05/h it is 40-84%. P8's tape proxy (`research/notes/p8-perp-maker-economics-2026-12-22.out.txt`) counts 20-47% of 2-minute intervals with a through-print at the touch, which if true is lam far above 1/h, but through-prints ignore the queue and are conditional on the price moving through. The sensitivity that matters is not the fill probability (a fill only removes trades; it does not change the net of the trades that remain) but adverse selection:
```
== 4b. adverse-selection sensitivity for the most favourable regime (c2: maker both ways at 2 bps, fill = 1): net bps if each maker fill loses A bps per leg of notional ==
  Brent-WTI                     1.5 n  5  A=0:   -6.4 [ -33.5,  11.6]  A=2:  -11.2 [ -37.5,   5.9]  A=4:  -16.0 [ -41.5,   0.2]  A=6:  -20.8 [ -45.5,  -5.5]
  Brent-WTI                     2.0 n  1  A=0:  -13.9 [ -13.9, -13.9]  A=2:  -17.9 [ -17.9, -17.9]  A=4:  -21.9 [ -21.9, -21.9]  A=6:  -25.9 [ -25.9, -25.9]
  Brent-WTI                     2.5 n  1  A=0:  -13.9 [ -13.9, -13.9]  A=2:  -17.9 [ -17.9, -17.9]  A=4:  -21.9 [ -21.9, -21.9]  A=6:  -25.9 [ -25.9, -25.9]
  Brent-WTI + jump rule         1.5 n  8  A=0:   -2.0 [ -34.6,  25.6]  A=2:   -7.0 [ -38.6,  19.6]  A=4:  -12.0 [ -42.6,  13.8]  A=6:  -17.0 [ -46.6,   8.2]
  Brent-WTI + jump rule         2.0 n  2  A=0:  -34.2 [ -54.5, -13.9]  A=2:  -38.2 [ -58.5, -17.9]  A=4:  -42.2 [ -62.5, -21.9]  A=6:  -46.2 [ -66.5, -25.9]
  Brent-WTI + jump rule         2.5 n  1  A=0:  -13.9 [ -13.9, -13.9]  A=2:  -17.9 [ -17.9, -17.9]  A=4:  -21.9 [ -21.9, -21.9]  A=6:  -25.9 [ -25.9, -25.9]
  diesel crack (42*ULSD-WTI)    1.5 n  1  A=0:  -28.7 [ -28.7, -28.7]  A=2:  -32.7 [ -32.7, -32.7]  A=4:  -36.7 [ -36.7, -36.7]  A=6:  -40.7 [ -40.7, -40.7]
  diesel crack (42*ULSD-WTI)    2.0 n  1  A=0:  -59.8 [ -59.8, -59.8]  A=2:  -63.8 [ -63.8, -63.8]  A=4:  -67.8 [ -67.8, -67.8]  A=6:  -71.8 [ -71.8, -71.8]
  RBOB crack (42*RBOB-WTI)      1.5 n  1  A=0:   12.6 [  12.6,  12.6]  A=2:    8.6 [   8.6,   8.6]  A=4:    4.6 [   4.6,   4.6]  A=6:    0.6 [   0.6,   0.6]
  gold/silver                   1.5 n  9  A=0:   -6.2 [-105.7,  81.0]  A=2:  -12.4 [-110.8,  73.8]  A=4:  -18.6 [-115.8,  66.3]  A=6:  -24.9 [-120.8,  58.8]
  gold/silver                   2.0 n  2  A=0:  -65.1 [-149.5,  19.3]  A=2:  -69.1 [-153.5,  15.3]  A=4:  -73.1 [-157.5,  11.3]  A=6:  -77.1 [-161.5,   7.3]
  gold/silver                   2.5 n  1  A=0: -101.9 [-101.9,-101.9]  A=2: -105.9 [-105.9,-105.9]  A=4: -109.9 [-109.9,-109.9]  A=6: -113.9 [-113.9,-113.9]
  copper/gold                   1.5 n  9  A=0:  -46.1 [ -87.2,  13.9]  A=2:  -50.6 [ -91.2,   9.0]  A=4:  -55.0 [ -95.2,   4.4]  A=6:  -59.5 [ -99.2,  -1.0]
  copper/gold                   2.0 n  4  A=0:  -18.4 [ -87.0,  69.3]  A=2:  -23.4 [ -91.0,  62.3]  A=4:  -28.4 [ -95.0,  55.3]  A=6:  -33.4 [ -99.0,  48.3]
  copper/gold                   2.5 n  1  A=0:   27.3 [  27.3,  27.3]  A=2:   23.3 [  23.3,  23.3]  A=4:   19.3 [  19.3,  19.3]  A=6:   15.3 [  15.3,  15.3]
  aluminium/copper              1.5 n  8  A=0:   55.9 [ -45.1, 136.9]  A=2:   49.9 [ -49.7, 129.4]  A=4:   43.9 [ -54.2, 122.3]  A=6:   37.9 [ -58.8, 115.1]
  aluminium/copper              2.0 n  2  A=0:  110.5 [ -18.7, 239.7]  A=2:  104.5 [ -22.7, 231.7]  A=4:   98.5 [ -26.7, 223.7]  A=6:   92.5 [ -30.7, 215.7]
  aluminium/copper              2.5 n  1  A=0:  239.7 [ 239.7, 239.7]  A=2:  231.7 [ 231.7, 231.7]  A=4:  223.7 [ 223.7, 223.7]  A=6:  215.7 [ 215.7, 215.7]
```
(A = bps lost per maker fill per leg of notional; P8 measured the mid at +6 minutes against a through-filled touch quote at +0.3 to -5.5 bps per perp, pooled -1.4 to -3.7 bps by spread bucket.) At A = 0, 2, 4 and 6 no cell with at least 5 clusters has a lower bound above 0; at A = 6 copper/gold z 1.5 and raw Brent-WTI z 1.5 have a negative upper bound as well.

## Expected edge net of fees and spread, and capacity
Taker round trip 50.8-59.0 bps of leg notional (about $12.7-14.8 on a $2,500 leg), the number CRACK-204 quoted ($0.5-0.65/bbl for a crack) restated per pair. Measured gross at z >= 1.5 in 30 days: Brent-WTI (jump rule) +19.0 (n 8), diesel -0.7 (n 1), RBOB +40.6 (n 1), gold/silver +9.2 (n 9), copper/gold -20.8 (n 9), aluminium/copper +68.4 (n 8). The break-even gross (cost) is 51-59 (a), 34 (b, 5 bps), 28 (b, 2 bps), 9-17 (c, 5 bps), about 0 (c, 2 bps with the credited half spread). Trades per 30 days at z 1.5: 9.7 / 5.8 / 5.8 / 10.4 / 10.9 / 9.7 (Brent-WTI jump rule, diesel, RBOB, gold/silver, copper/gold, aluminium/copper); at z 2.0: 2.4 / 5.8 / 0 / 2.3 / 4.8 / 2.4; at z 2.5: 1.2 (one trade) for Brent-WTI, gold/silver, copper/gold and aluminium/copper, none for the cracks; at z 3: 0 everywhere. The diesel and RBOB rates are single-trade extrapolations over about 5 calendar days of evaluable bars (products start 12-10) and are unmeasured. At z 2 or more the bots would fire a handful of times a month, and the 5-day idle rule is the practical risk (CRACK-202). Capacity is not the constraint.

## Kill condition (pre-declared)
Rejected on 2026-12-22: no cell with at least 10 clusters has a positive lower bound in any regime, including the generous maker both ways at 2 bps with fill = 1. Reopen only if (a) the perp trade tape exists and a maker fill model measures an adverse selection below 1 bp per leg-fill, AND (b) a pair shows a taker-regime gross lower bound above its cost on at least 10 clusters (about 8 weeks of fresh data, i.e. not before 2027-02-16). The roll measurement below has its own kill date.

## Roll check: could the Dec 31 index roll (RDIESEL/RRBOB) fake a crack z-score?
- **What the candles can and cannot say.** The candle cache reaches 2026-11-22 (crude, metals) and 2026-12-10 (diesel, RBOB). It contains the Nov 30 month-end but NOT the Oct 31 one, and NO product candle before Dec 10, so the product-index roll behaviour around a month end is **not observable** in the repo. I did not find or open any document on how RDIESEL/RRBOB roll (CRACK-204: unverified).
- **Crude control.** Brent-WTI around the Nov 30 roll (candles 11-30 12:00Z..12-01 12:00Z): 24 hourly steps, largest |dS| $0.77 at 12-01 09:00 (4.5 hourly sd ex-jump, sd $0.173), reversed by +$0.59 at 08:00 the hour before and matched by -$0.60 at 12-08 09:00; net change over the window +$1.18. No persistent step at the month end, consistent with Pyth's constant-maturity WTI/Brent (CRACK-204's cited source, which I did not re-open) and no evidence for or against the product indices.
- **What size of step would fake z.** A persistent step X in a crack index moves the trailing-fit z by about X / stationary sd on the next bar: diesel crack stationary sd $1.86/bbl (so a z of 2 needs $3.72/bbl = 8.9 c/gal on the product leg), RBOB $0.62/bbl (z 2 needs $1.25/bbl = 3.0 c/gal). The largest hourly crack step in the 12-10..12-22 sample is $2.01 (diesel, 4.0 hourly sd) and $1.37 (RBOB). Whether a Jan-to-Feb ULSD/RBOB calendar spread is of the 3-9 c/gal order I did not measure: no source opened. The RBOB threshold (3 c/gal) is the one most likely to be reachable by a calendar-spread step, and that is a statement about arithmetic, not about the index.
- **Pre-registered measurement** (registered 2026-12-22, before any in-window data): run `python3 -I research/notes/crack-205-roll-prereg.py` from the repo root on or after 2027-01-03 (the candle cache keeps 30 days, so the window survives to about 2027-01-29). Window 2026-12-30 00:00Z to 2027-01-02 23:00Z. Statistic: hourly crack = 42 x product - WTI; sigma_h = sd of hourly crack changes 12-10 to 12-29; STEP = a bar with |d crack| >= 5 sigma_h and a WTI move <= 2 sigma_WTI (product-leg only); persistent if the crack stays at least half-shifted 6 bars later; FAKE-Z = a persistent step followed within 3 bars by |z| >= 2 of the bots' trailing 96-bar OU fit. Verdict FAKES (at least one FAKE-Z in diesel or RBOB), CLEAN (no persistent product-only step in either), OTHER (a step with no z >= 2), INCONCLUSIVE (fewer than 60% of the weekday hourly bars, or no pre-window sigma). Brent-WTI is run as a constant-maturity control. The script was dry-run on the placebo window 12-17..12-21 (`crack-205-roll-prereg.placebo.out.txt`: 0 steps in both products, CLEAN) and prints NOT YET today (`crack-205-roll-prereg.notyet.out.txt`). **Kill date 2027-01-09**: if the product candles for the window are not in the cache or the verdict is INCONCLUSIVE by then, the check lapses and is not extended; if FAKES, the desk trader should hold the crack bots flat from 2026-12-30 20:00Z to 2027-01-04 and Engineering should add a month-end roll guard beside the CRACK-203 holiday guard (the idea does not change the bots; it only measures). Holiday gaps (12-25, 1-1, early closes on 12-24 and 12-31) will thin the window; the 60% rule covers it.

## Engineering note (UNVERIFIED, for the Head of Engineering; nothing in this repo was changed)
- **Value of a perp maker fill model for these six bots**: at z 1.5 and $2,500 per leg (RATIOMR-602 and CRACK-202 sizing), upper-bound cost savings across the six bots are about **$272 per 30 days** (maker entry at 5 bps), **$545** (maker both ways at 5 bps) and **$701** (maker both ways at 2 bps) with fill = 1, and **$217 / $434 / $560** at lam = 0.25/h; adverse selection of about 3 bps per leg-fill takes about $1.50 (maker entry) to $3 (maker both ways) off every round trip, about 20-36% of the saving. The diesel and RBOB signal counts behind these totals (5.8 per 30 days each) are single-trade extrapolations, so the totals are softer than they look. This is a saving on trades the bots take at a loss or about zero gross today, not a profit: a zero-gross strategy becomes a smaller loser. Sizes are my assumption, not the seated allocations; P8's own perp quoting would be the larger beneficiary and is valued in P8's notes, not here. On these numbers I would NOT put the Head of Engineering's time into `ops/requests/ENG-perp-maker.md` for the spread/ratio bots; build it only if P8 needs it, and then these bots can use it for free.
- **A one-line fee check is worth doing anyway**: `config/fund.json` `perps.fees.maker_bps` 2.0 versus the PDF's tier-0 5.0 (section above). Nothing trades maker today, so no result changes, but any maker estimate built on 2.0 is optimistic by 3 bps per fill (about 12 bps per round trip of leg notional with two legs entering and exiting).
- The one feature that would be needed to turn any of this from a bound into a measurement is the public perp trade tape (`GET /margin/trades`, `docs/PERPS_SPEC.md`) recorded with the 2-minute tape: then touch fills, queue position and the adverse-selection markout can be measured per perp.

## Risks and failure modes
- 30 days, one regime, 7 trading days for the product legs: the replay has 1-9 trades per cell and at most 8 day-clusters, so "rejected" means "no evidence of a positive lower bound at any cost", not "proven zero edge". It repeats the LESSONS pattern of reading a few trades as a result in reverse: I did not.
- Candle closes are a mid proxy (the true last-trade/mark/mid definition of the candle is not confirmed), and H/L touch fills assume candle highs/lows are trade prints (UNVERIFIED).
- The OU fit is the bots' recipe, not their code: results are about the strategy family, not about the seated bots' exact decisions. The jump rule is shown only for Brent-WTI.
- Funding is not modelled (CRACK-204: a fraction of a bp per interval on the product perps).
- The in-sample OU gross (110-373 bps at z = 2) versus the walk-forward gross (about 0 to +68 bps at z 1.5) is the main finding of the study: the full-sample stationary sd of a pair with b of -0.013 to -0.015 and t of -1.9 to -2.3 (gold/silver, copper/gold) is mostly the wandering of the mean.

## Sources (each opened by the author; the reviewer opens them again)
- [Kalshi fee schedule PDF, effective July 7, 2026](https://kalshi.com/docs/kalshi-fee-schedule.pdf) — perps taker tier 0 12.0 bps, maker tier 0 5.0 bps (tiers by 30-day trailing perps + prediction volume; tier 4 taker 5.0 / maker 2.0).
- [Kalshi help: Fees](https://help.kalshi.com/en/articles/19008082-fees) — no bps; fees on full position value, two per round trip, maker below taker, "the maker fee drops to zero from $10 million" (disagrees with the PDF).
- [Kalshi docs: Get Fee Tiers (margin)](https://docs.kalshi.com/margin-rest/fees/get-fee-tiers) — 0.0005 = 5 bps maker and 0.0012 = 12 bps taker are schema examples, not tier rates.
- Refused: `https://kalshi.com/fee-schedule?product=perps` (PROVENANCE_REQUIRED; not read, not cited).
- Kalshi connector, public `get_perps_market` KXWTIFUTURE, fetched 2026-12-22T05:35Z — no fee fields in the response; `next_close_ts` 1797976800, underlying `Commodities.Index.WTI1M/USD`.
- Repo (not web): `engine/broker.py` line 219, `engine/perps.py` fee(), `config/fund.json` perps.fees, `research/ideas/CRACK-202/203/204, SPREADMR-201/203/204, RATIOMR-602/603/702`, `research/notes/p8-perp-maker-economics-2026-12-22.out.txt`, `ops/requests/ENG-perp-maker.md`, `research/backtests/*` and `research/gate/*` for the six bots.

## Review (source check, 2026-12-22, Head of Research, bell B)
**VERIFIED.** I opened https://kalshi.com/docs/kalshi-fee-schedule.pdf (stored copy, 2026-12-22 01:25Z): perps taker 12.0 bps at tier 0 and 5.0 bps at tier 4; perps maker 5.0 bps at tier 0 and 2.0 bps at tier 4; tier 4 needs 30-day volume of $3M or more (perps plus prediction volume). So `config/fund.json` `maker_bps` 2.0 is the tier-4 rate; tier 0 (the account we charge) is 5.0. Nothing trades maker today, so no result changes. The rejection stands; the roll pre-registration (2026-12-30 to 2027-01-02, kill date 2027-01-09) and RATIOMR-603's own 2027-01-12 falsifier are unchanged.
