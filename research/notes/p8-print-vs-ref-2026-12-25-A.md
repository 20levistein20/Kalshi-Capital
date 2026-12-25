# P8 — exact settlement print vs the perp at the close (run A, 2026-12-25)

Files: `p8-print-vs-ref-2026-12-25-A.py` (run `python3 -I research/notes/p8-print-vs-ref-2026-12-25-A.py` from the repo root; deterministic, byte-identical on re-run), `p8-print-vs-ref-2026-12-25-A.out.txt` (saved output). Paper-only, read-only (data/, research/perp_tape/).

## Setup
- Observations: one per distinct (underlying, close) from `data/meta/settle_values.json`: **25 observations, 0 skipped** (largest tape age 119 s, limit 150 s). The weeklies KXGOLDW, KXSILVERW, KXCOPPERW, KXBRENTW, KXNATGASW have the same close and the same print as the daily (counted once). **KXWTIW-26DEC2414 closes 19:30Z, different from every WTI daily close, so it is its own observation** (WTI n = 5). Its print (80.93) is identical to the 23:30Z daily print — see flags.
- Tape: recovered file + data/meta/perp_tape_archive + live tape = 4,074 rows per perp, 12-19 23:36Z → 12-25 11:05Z, 0 conflicting duplicates; my reader matches `engine.perptape.stitch` row for row. Row = `[ts, bid, ask, last, ref]`; the tape has **no `mid` field**, so mid = (bid+ask)/2.
- Scale (best of 1/10/100/1000 against the print, all as expected): gold x1000, silver x10, Brent x100, WTI x100, Henry Hub x10, copper x1.
- Grid step (modal spacing of rung floors in data/snaps, cross-checked against the numbers in the market ids): gold 10, silver 0.25, Brent 0.5, WTI 0.5 (KXWTIW bracket ladder 1.0), natgas 0.005, copper 0.02.
- Row used = last tape row with ts <= close (never later). Each row's quote is taken as of its own ts.

## Per-underlying: print − ref (mean / median / sd, n = number of distinct closes)
| underlying | n | own units mean / med / sd | steps mean | bp mean / sd | t (ref, df=n−1), p |
|---|---|---|---|---|---|
| gold ($/oz) | 4 | −0.04 / +0.07 / 0.35 | −0.004 | −0.10 / 0.98 | −0.21, 0.84 |
| silver ($/oz) | 4 | +0.008 / 0.000 / 0.017 | +0.031 | +1.84 / 4.00 | 0.92, 0.43 |
| copper ($/lb) | 4 | +0.0009 / +0.0005 / 0.0020 | +0.046 | +1.68 / 3.56 | 0.94, 0.42 |
| Brent ($/bbl) | 4 | −0.583 / −0.605 / 0.079 | −1.17 | −65.3 / 8.3 | −15.7, 0.001 |
| WTI ($/bbl) | 5 | +0.188 / +0.140 / 0.202 | +0.30 | +23.1 / 25.0 | 2.07, 0.11 |
| natgas ($/MMBtu) | 4 | −0.0723 / −0.0715 / 0.0090 | −14.45 | −229.8 / 29.1 | −15.8, 0.001 |
| **pooled (25)** | 25 | — | −2.43 | −42.0 / 89.5 (median −0.5) | (a) −2.35, 0.027 |

RMS gap and closest series (bp of print; smallest RMS wins):
| | ref | mid | last | closest |
|---|---|---|---|---|
| gold | 0.85 | 6.03 | 6.39 | **ref** |
| silver | 3.93 | 3.85 | 2.85 | last |
| copper | 3.51 | 2.97 | 2.03 | last |
| Brent | 65.7 | 94.9 | 60.0 | last (a constant ~−60 bp basis; none is close) |
| WTI | 32.2 | 54.8 | 30.5 | last (mixed; see flags) |
| natgas | 231 | 197 | 162 | last (none is close) |
| metals pooled (12) | 3.08 | 4.47 | 4.21 | **ref** |
| energy pooled (13) | 135 | 126 | 97.9 | last (none is close) |
| all pooled (25) | 97.2 | 90.7 | 70.7 | last (driven by energy basis) |

Gold: the print sits within ±0.5 USD (±0.05 step, about 1 bp) of **ref**, but 2.2 USD (about 6 bp) below mid and last, because the perp trades about 2 USD over its ref.

## Pooled t test, null "mean(print − ref) = 0" (bp of print; n tiny, p-values descriptive only)
- (a) every observation its own cluster, n=25: mean −42.0 bp, t = −2.35, df 24, p = 0.027. This overstates evidence: underlyings sharing a close time are correlated.
- (b) cluster = close timestamp, 10 clusters: t = −1.08, df 9, p = 0.31. **This is the one to quote.**
- (c) cluster = calendar day, 4 clusters: t = −6.4, p = 0.008 (4 clusters; not reliable).
- Metals only (gold, silver, copper, n=12): mean +1.1 bp, sd 3.0, t = 1.32, p = 0.21 (by close timestamp, 4 clusters: t = 0.88, p = 0.44). **Cannot reject zero.**
- Energy only: mean −82 bp, t = −2.65 (a) / −1.71 (b, 9 clusters, p = 0.13).
- Sign counts of print − ref positive: gold 2/4, silver 1/4, copper 2/4, Brent 0/4, natgas 0/4, WTI 4/5.

## Gold closes
Candle `ts` is the candle END (Kalshi end_period_ts): the median |candle close − tape last| is 0.40 USD at ts and 3.60 USD at ts+3600, over 120 hours, so the candle labelled 22:00 covers 21:00–22:00 and ends exactly at the close. All numbers in USD per oz (perp x1000).
| close | print | ref | last | mid | tape age | candle ending at or before close (close) | candle spanning the close (post-close, not usable) |
|---|---|---|---|---|---|---|---|
| 12-21 22:00Z | 3618.27 | 3618.80 | 3620.70 | 3620.65 | 0 s | 22:00 candle: 3619.6 | none |
| 12-22 22:00Z | 3599.44 | 3599.50 | 3602.20 | 3601.95 | 62 s | 22:00 candle: 3601.6 | none |
| 12-23 22:00Z | 3625.75 | 3625.50 | 3627.70 | 3627.60 | 100 s | 22:00 candle: 3627.8 | none |
| 12-24 18:45Z (half session) | 3636.69 | 3636.50 | 3638.70 | 3638.60 | 31 s | 18:00 candle (covers 17–18): 3631.6, 45 min before the close | 19:00 candle: 3638.7 |
Print − ref: −0.53, −0.06, +0.25, +0.19. Print − last: −2.43, −2.76, −1.95, −2.01. The 12-24 18:00 candle is 45 min stale, so it is not a close price (print − candle = +5.1).

## Flags and things I could not check
1. **Part 2 (median of tape rows in the last 60 s, at least 3) cannot be computed for any close.** The tape has one row about every 120 s, so the window holds 0–2 rows (0 rows for 13 closes, 1 for 11, 2 for 1).
2. **Frozen perps on 12-24.** The WTI quote is unchanged from 18:46:29Z until past 23:30Z. The Brent quote is unchanged from 19:00:22Z and the Henry Hub quote from about 18:46Z, both through the 22:00Z close. So the 12-24 energy observations (Brent, natgas, KXWTIW 19:30, KXWTI 23:30) compare a settlement print with a stale quote. The two WTI observations are one print (80.93) against one frozen quote, so they are really one observation counted twice (the 19:30Z weekly close and the 23:30Z daily give the same exp. value, which looks odd, and I could not verify it). Dropping them: n=21, pooled mean −41.0 bp, t = −2.21 (a); WTI fresh n=3 mean +6 bp, t = 0.78, p = 0.52. Dropping only KXWTIW leaves WTI at n=4, +16.9 bp (t = 1.41, p = 0.25).
3. **Brent and Henry Hub carry a stable negative gap**: the print is below ref by 53–71 bp (Brent, 3 fresh closes) and 198–265 bp (natgas, 3 fresh closes), same sign every time (0/4 positive), sd 8 and 29 bp. This is a contract-month or source mismatch between the "1M future" perp and what Kalshi settles on (my inference; I could not check the contract months). It is not noise, and ref is not a usable estimator of the print for these two without a separate basis term. Do not treat the "closest = last" label for energy as meaningful: none of the three is close.
4. Bid–ask spreads at some closes are wide (Brent 117 bp at 12-21 22:00; 222 bp on 12-24; natgas 309 bp on 12-24), so mid is unreliable there.
5. Ref is quantised (gold in 0.1 USD steps) and the tape row can be up to 119 s old; the age adds noise to every print-ref figure. I did not model it.
6. Assumptions: mid = (bid+ask)/2; a row's quote is as of its ts; the grid step is the modal spacing of the ladder floors; the weekly-bracket step for KXWTIW (1.0) is from the bracket floors; clusters in t tests are by close epoch (and by calendar day as a stress check). Not checked: the contract month behind each perp, Kalshi's source for each expiration_value, and any data on 12-19/12-20 (no events in this set).
7. Several other files in research/ are modified or untracked by other sessions (research/calibration/*, p8-ladder-centre-vs-print-2026-12-25.*); I did not touch them.

## Verification (printed in the .out.txt, section 9)
My tape reader equals `engine.perptape.stitch` row for row on all 6 perps. All 25 x 9 = 225 print-minus-x values (units, steps, bp) were recomputed from the raw stitched rows with a linear scan and Decimal arithmetic: 0 mismatches. Per-underlying mean, sd and median and the pooled mean, sd and t were recomputed with `statistics`: all agree to 1e-9. The gold ref, last, mid and candle values were re-read from raw rows: all four agree. The t p-values from a continued fraction and a Simpson integration of the pdf agree to 1e-14.

## One sentence
For the metals the print sits on the perp's ref (gold within about 0.5 USD or 1 bp, metals pooled +1.1 bp, sd 3 bp, t = 1.3, 12 observations, 4 close times), so ref is the right anchor and mid/last are about 6 bp too high for gold; for Brent and natural gas the print sits a stable 60–70 bp and 200–265 bp below ref (3 fresh closes each), so ref is not usable without a basis term; WTI is unresolved (n=3 fresh closes, mean +6 bp, t = 0.78); every p-value rests on 3–5 closes per underlying and 4–10 independent close times pooled.
