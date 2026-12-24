# Does the Christmas Eve half-session metals ladder price the short day? (P8 quant, 2026-12-24 10:3x-10:5xZ)

**Registered before the outcome exists.** The 12-24 gold, silver and copper dailies and weeklies (`...-26DEC2413`) settle on the 1-minute candle close at **1:45 PM EST = 18:45Z**, which is also their `close_time` (connector `get_market KXGOLDD-26DEC2413-T3644`, rules_primary read at 10:38Z). So unlike the KXWTI daily (19:30Z print, 23:30Z close, CROSSTENOR-605), **there is no stale post-print window on the metals today**. The open question was the other holiday hazard: a ladder still priced with full-day volatility on a half day (sell the wings), or one already priced quiet.

Reproduce: `python3 -I research/notes/p8-xmas-halfday-width-2026-12-24.py` (frame `data/snaps/2026-12-24/1007.json.gz`, candles to 12-24 00:00Z, perp tape); output in `.out.txt`. No order, no bot, no edge claimed.

## Method
Normal fit to the two-sided rung mids (OLS of K on Phi^-1(1 - mid)); `s` is the ladder's dollar sd to 18:45Z. Realised: hourly log-return sd of the perp from contiguous weekday candles (end-time label), scaled by sqrt(8.63 h) and the perp ref in ladder units. Two checks by subagents, both re-read by me: a code review (fit and scaling confirmed to 4 dp; found a real bug: no spread filter on the tape, copper quoted about 205 bp wide 08:01-09:59Z; **fixed**, the filtered numbers below match the reviewer's 28.7 / 16.2 / 49.6 bp) and an independent live re-fit from connector books at 10:40-10:42Z.

## Numbers (10:07Z frame; daily events)
| | ladder s, full fit (mid 0.03-0.97) | core fit (0.10-0.90) | s_core / s_real (11-19Z hours), lookback 7 / 14 / 28 d | live re-fit 10:40Z, full / core | mu - perp |
|---|---|---|---|---|---|
| gold | $32.66 (14 rungs) | $25.33 (7) | 0.86 / 0.71 / 0.67 | $30.84 / $25.63 | -0.33 (frame), -4.2 (live) |
| silver | 0.546 (9) | 0.481 (5) | 0.75 / 0.61 / 0.60 | 0.559 / 0.534 | -0.04 / -0.02 |
| copper | 0.0518 (10) | 0.0464 (6) | 1.34 / 0.81 / 0.87 | 0.0504 / 0.0459 | -0.006 / -0.008 |

This morning's realised (00:00-10:07Z, tape, spread-filtered, 2-min sd scaled to 1 h) vs prior weekday 01-10Z candles: gold 22.2 vs 24.7 bp, silver 49.6 vs 43.0, copper 28.7 vs 29.8. The reviewer's horizon check: 2-min scaling reads about 10% (gold) to 40% (silver, copper) above a 60-min measure (gold 20.2, silver 32.0, copper 20.2 bp), so on a like-for-like basis this morning is **at or below** a normal morning.

## Reading
- **The near-the-money ladder is not priced at full-day vol.** On the 14- and 28-day lookbacks the core width is 0.60-0.87 of realised hourly vol over the same clock hours; only copper on the 7-day lookback sits above 1 (1.34), and that lookback includes the hot 12-17/12-18 copper days. The ladders already price a quiet half day. The "sell the wings into the early close" thesis has the sign wrong on 5 of 6 (series, lookback) cells. **No build.**
- The gold full fit is inflated by a flat lower tail (3574-3604 all about 0.96-0.97; 3574 is a 0.5c non-monotone rung with overlapping quotes, not an arbitrage). A single normal does not describe the gold tails; tail rungs at 0.96/0.04 cost a 1c spread plus the fee and are not a trade.
- The ratio depends on the lookback by a factor of up to 1.7 (copper 1.34 to 0.81): "wide or narrow versus realised" is not robust on this desk's data, in line with LADDERFAIR-108's K2 drifting 2.3 -> 1.26 -> 0.93.

## Registered score (read after 18:45Z; one day, decides nothing alone)
For each daily: z = (settle bracket midpoint - mu) / s with the 10:07Z frame values above (full and core s), bracket from the highest YES and lowest NO rung via `get_market`. Pooled z^2 over the three metals: above 1.5 = the half-day ladder was too narrow, below 0.67 = too wide, in between = consistent. It is one observation per series; add it to LADDERFAIR-108's K2 series, do not trade on it.
