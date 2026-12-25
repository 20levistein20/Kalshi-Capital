# P8 — do a weekly and a daily ladder on the same close agree? (pre-registered, 2026-12-25)

Code: `research/notes/p8-hist-dwcross-2026-12-25.py`; every number below is in its output,
`research/notes/p8-hist-dwcross-2026-12-25.out.txt`. Read-only on `data/` via `engine.panel`; no network; nothing edited
in `data/ engine/ fund/ config/ scripts/ tests/`. Status: a **lead / null**, not a seat.

## Verdict
**No lock exists in any sample we can test, and the two ladders' settlement prints always agree (57 of 57 pairs).**
In 824 hourly rung observations on identical strikes, 380 evaluable for a cross, the best executable cross never
beat the 1-lot taker fee: **0 locks (0.00%)**, with the fee at 1 lot per leg or at the 100-lot average. The largest
gross cross seen was 2c, against a minimum round-trip fee of 2c (1c a leg after rounding up). In the recorded
30-minute frames there were **0 locks at all, so 0 with both sizes > 0, and lock P&L is $0.00**. The sample is small
(18 pairs with usable identical-strike quotes, 13 with usable fitted centres), and **for gold, silver, Brent, natgas
and WTI no rung has an identical strike**, so the exact test cannot be run on the crude and metals ladders. Do not
read this as proof for those ladders; read it as "no executable edge on the ladders where the test is possible, and
a close agreement of fitted centres where it is not".

## Step 1 — pairs (close within 300 s) and settlement prints
Series pairs found in the data: AAAGAS, BRENT, COPPER, DIESEL, GOLD, NATGAS, SILVER, TTF (D/W) and KXWTI/KXWTIW.

| underlying (weekly series) | weekly events | pairs, close ≤ 5 min | print equal |
|---|---|---|---|
| AAA gasoline (KXAAAGASW) | 19 | 18 | 18/18 |
| Diesel retail (KXDIESELW) | 19 | 17 | 17/17 |
| WTI (KXWTI vs KXWTIW) | 18 | 16 | 16/16 |
| Gold (KXGOLDW) | 18 | 1 | 1/1 |
| Silver (KXSILVERW) | 18 | 1 | 1/1 |
| Copper (KXCOPPERW) | 18 | 1 | 1/1 |
| Brent (KXBRENTW) | 18 | 1 | 1/1 |
| Natgas (KXNATGASW) | 18 | 1 | 1/1 |
| TTF (KXTTFW) | 1 | 1 | 1/1 |
| **total** | | **57** | **57/57, 0 differ** |

Close-time evidence for the series that almost never pair: the weekly metals/energy ladders close on **Friday**, and
the daily ladders list **Monday to Thursday only** (gold daily weekdays {Mon, Tue, Wed, Thu}; weekly {Fri 17, Thu 1}).
The weekly-to-nearest-daily close gap has median 24.0 h for Brent, copper, gold, natgas and silver. The one pair each
(12-24) exists only because the Friday 12-25 holiday moved the weekly close to Thursday, and the daily had the same
close (gold/silver/copper 18:45Z, Brent/natgas 22:00Z). AAA and diesel dailies run every day, so they pair every
Monday (weekly close). For WTI, the daily is listed every weekday and shared the weekly's 19:30Z close until 12-17; from 12-18 the daily closes 23:30Z
while the weekly stays 19:30Z (+4.00 h), so 12-18 and 12-24 are **not** pairs. Their prints are equal anyway (80.69 vs 80.69; 80.93 vs
80.93), and so is the one diesel near-pair (10-19, daily 2 h earlier, 6.3187 vs 6.3187); a side note, not in any count.
Weeklies with no daily to pair yet: AAA and diesel 12-28 (daily not listed). Not settled, so excluded.

**Identical strikes** (floor equal to 1e-6, type "greater"): AAA 4–9 per pair (all 18 pairs), diesel 2–8 (all 17),
copper 4 (1 pair), TTF 2 (1 pair). **Gold, silver, Brent, natgas: 0** (the two grids are offset: the 12-24 gold daily rungs sit at
…4.00 and the weekly at …2.99, i.e. $1.01 apart). **WTI: 2 of 16 pairs have one identical strike (the weekly tail), and
neither pair has quotes**, because the weekly is a $1-bracket ladder (floor 71.00 … 95.00). Those pairs only enter the
fitted-centre test.

## Coverage (the binding limit)
Candle quotes exist only for events closing **from 2026-10-29**; 28 of the 57 pairs closed earlier and have a print
check but **no quotes** (10 AAA, 9 diesel, 9 WTI; the coverage table in the output lists each one). So 29 pairs have
hourly quotes: AAA 8, diesel 8, WTI 7, one each of Brent, copper, gold, natgas, silver, TTF. Only 18 of them have an identical strike
with a quote on both sides (AAA 8, diesel 8, copper 1, TTF 1). Candle quotes are the **closing** quote of each hour,
and there are no depth sizes. Split: train (close before 12-01) 43 pairs, of which 10 with usable rungs; test 14 pairs, 8 with usable rungs
(4 candle + 4 recorded).

## Step 2a — identical-strike rungs, hours 1–24 before close
Mid difference = weekly − daily YES mid, cents, over rung-hours with both bid and ask on both ladders (n = rung-hours,
heavily autocorrelated: the effective sample is the 18 pairs, not 297).

| sample | pairs with rows | mid diff n | mean | sd | p5 | median | p95 | evaluable | gross>0 | locks (1-lot fee) | locks (100-lot fee) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| train (close < 12-01) | 10 | 153 | +0.007 | 1.299 | −2.000 | 0.000 | +2.000 | 205 | 8 | **0** | **0** |
| test, candles (12-01 to 12-18) | 4 | 58 | +0.431 | 2.087 | −2.225 | 0.000 | +3.150 | 78 | 4 | **0** | **0** |
| test, recorded (close ≥ 12-19) | 4 | 86 | +0.174 | 2.931 | −1.500 | 0.000 | +2.875 | 97 | 4 | **0** | **0** |
| test total | 8 | 144 | +0.278 | 2.619 | −1.925 | 0.000 | +3.000 | 175 | 8 | **0** | **0** |
| ALL | 18 | 297 | +0.138 | 2.049 | −2.000 | 0.000 | +2.500 | 380 | 16 | **0** | **0** |

By series (ALL): AAA mean +0.19c sd 1.13 (n 127, 8 pairs); diesel +0.07c sd 1.90 (n 109, 8 pairs); copper +0.15c sd 3.45
(n 59, 1 pair); TTF n 2. By split the means are −0.18c (diesel train) to +0.46c (diesel test): no sign that holds.
The 5th/95th percentiles of ±2c are one tick of spread each side, which is what two independently quoted 1c-spread books give.
EXTRA (not pre-registered, shown because the all-rung figure is mostly saturated 0.01/0.99 rungs): with both mids in
[0.05, 0.95], ALL n = 192, mean +0.148c, sd 2.496, p5 −2.50, p95 +3.00, 14 pairs; no change in the conclusion.

Executable cross: the best-direction gross edge (b − a) per evaluable rung-hour has median −1.00c, p95 0.00c, max
+2.00c; 16 rung-hours are ≥ 1c, 4 are ≥ 2c and **none is ≥ 3c**. The lock needs gross above the fees: the
minimum is 1c a leg (2c) at one contract. **Locks per day/hour: 0 on all 18 pair-days and all 24 horizons.** Gross
crosses (before fees) by horizon were 0–2 per hour (k = 1…14 hours; none beyond 14 h, where there are almost no quotes).
Days with a gross cross of any size: AAA 11-09 (2), AAA 11-23 (4), diesel 11-23 (2), AAA 12-07 (1), diesel 12-14 (3),
copper 12-24 (4).

## Step 2b — fitted centres (normal-CDF fit of rung mids, weekly − daily, bps of the level)
A fit needs ≥ 3 rungs with a mid in [0.02, 0.98]. AAA and diesel ladders are too narrow for it (σ about 5–6 bps of the
level against a 1c rung step), so only 2 AAA rows fit and no diesel row. Of 536 pair-hours, 275 have both fits.
WTIW is fitted from its $1 brackets directly (a first draft summed brackets into a cumulative curve; that is biased by dead 1c
brackets, gave −2,900 bps nonsense, and was replaced before use).

| sample | pairs | n | mean | sd | p5 | median | p95 |
|---|---|---|---|---|---|---|---|
| train | 6 | 121 | −10.8 | 20.3 | −28.6 | −8.3 | +6.5 |
| test, candles | 2 | 48 | +8.4 | 9.5 | −4.1 | +8.0 | +24.1 |
| test, recorded | 5 | 106 | +12.3 | 65.2 | −5.4 | +1.3 | +42.7 |
| test total | 7 | 154 | +11.1 | 54.3 | −5.3 | +3.5 | +38.6 |
| ALL | 13 | 275 | +1.5 | 44.1 | −23.6 | −0.4 | +25.1 |

Post-hoc screen (both fits rms ≤ 0.05; 8 poor rows dropped): ALL n = 267, mean −1.7, sd 17.7, p5 −23.3, p95 +17.3,
mean |diff| 9.8 bps. By series (all rows): WTI (7 pairs) train −11.0 (median −8.5) → test +8.4 (median +8.0), i.e. the offset **changes sign**
between periods, of order 0.05 σ (σ ≈ 185 bps); gold mean +0.6 (sd 5.3); silver −0.1 (sd 9.5); copper +7.8 (median +0.8); Brent +8.9
(median −0.4); natgas +43.7 (median +12.2, 1 pair, 3-rung weekly fits). The centre gap does not shrink steadily toward close (hourly mean |diff| 4–20 bps for k = 24 down to 1, no trend;
k = 12 is 59 bps because of one natgas fit). Metals and energy have one pair each (recorded), so these are anecdotes; only WTI has
more (5 train, 2 test candle pairs).

## Step 3 — recorded 30-minute frames with sizes (8 closed pairs since 12-19)
414 frames with both ladders; 373 evaluable identical-strike rung-direction-frames (AAA 12-21, diesel 12-21, copper 12-24,
TTF 12-24; Brent, gold, natgas, silver have no identical strike). **5 frames had a gross cross > 0** (all copper 12-24,
1–2c, at 14.2, 12.7, 12.2, 6.1 and 4.0 hours before close); **all 5 had both displayed sizes > 0, but 0 of them cleared the fee, so 0 locks**.
Four had a thin leg of 1 contract (50% rule → 0 contracts); the fifth (K = 5.56, a 0.09/0.10 cross) had sizes 500.1 and
389.0, a max of **194 contracts**, and its P&L at that size is **−$0.41** after fees. Lock P&L in dollars: **$0.00**, no
lock existed. A lock is an arbitrage only if both legs fill: even a displayed cross is two takers on two books, and the
quotes were one frame apart in time; none of that was needed here.

## Limits
- 29 of 57 pairs have quotes; only 18 have identical strikes with quotes on both sides. Equal-strike tests do not exist for gold, silver, Brent, natgas and WTI (grids offset, WTIW a bracket ladder); a bracket-basket cross on WTI (buy every bracket above a daily strike) was not tested and would carry one fee per bracket.
- Candle quotes are hourly closing bid/ask, no sizes; they can show a cross that never existed at one instant, and miss one between the hours.
- Rung-hours are not independent (one pair-hour has several rungs, one rung has 14–24 hours); the pair is the unit.
- Pair prints agree, so a true cross locks to $1 per contract; the study could not find one. No claim beyond the 2026-08-24 to 12-24 window.
- Data finding: the KXWTI daily moved its close from 14:30 ET (19:30Z, same as KXWTIW) to 18:30 ET (23:30Z) from the 2026-12-18 event on (event suffix 14 → 18), so the last WTI pair is the 12-11 weekly and the two later same-date prints (12-18, 12-24) are equal despite the 4 h gap. The weekly metals/energy ladders replace the Friday daily by design, which is why they almost never pair.
- The EXTRA interior-rung cut and the rms ≤ 0.05 fit screen are post hoc; the pre-registered rows are the unscreened ones.
