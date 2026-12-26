# P8 copper reopen cost: a resting KXCOPPERD / KXCOPPERW quote held through the Sunday 23:00Z reopen (2026-12-26)

Desk P8 quant. Paper money, read only on `data/`. Script `research/notes/p8-copper-reopen-cost-2026-12-26.py` (stdlib + `engine.panel`, `python3 -I`, deterministic, two runs byte-identical); full output `research/notes/p8-copper-reopen-cost-2026-12-26.out.txt` (every number below is in it). Data snapshot: newest recorded frame Sat 12-26 06:02Z.

## Answer in numbers (copper D+W pooled, 14 weekends Sep 18 .. Dec 18, 27 events; weekend = one cluster; CI = weekend-cluster bootstrap, 4000 draws, seed 826)

Headline window SUN22 -> P2330: last frame at or before Sun 22:00Z (R-1h) -> first frame at or after Sun 23:30Z (history: the Mon 00:00 frame). Class from the PRE mid.

| class | rungs | events | mean signed YES-mid change, c | mean abs change, c | median abs | P(post mid beyond a 2-tick quote by >= 1 tick, abs d >= 3c) | of which YES bid / NO bid beaten | E[pick-off loss] per rung = mean max(0, abs d - 2c) | in half-spreads (2c) |
|---|---|---|---|---|---|---|---|---|---|
| near (abs mid-0.5 <= 0.15) | 99 | 27 | +4.98 [-0.09, 10.36] | 8.18 [4.47, 12.56] | 4.0 | 65.7% [45.7, 85.0] | 14.1% / 51.5% | 6.44c [2.85, 10.68] | 3.2 |
| shoulder (0.15-0.35) | 136 | 26 | +2.33 [-1.28, 6.01] | 5.78 [3.66, 8.32] | 4.0 | 63.2% [43.9, 80.6] | 19.9% / 43.4% | 4.10c [2.14, 6.52] | 2.1 |
| wing (> 0.35) | 129 (115 with both quotes placeable) | 23 | +0.74 [0.07, 1.51] | 1.87 [1.44, 2.42] | 1.0 | 28.7% [18.0, 40.5] | 7.8% / 20.9% | 0.83c [0.47, 1.29] | 0.4 |
| all | 364 | 27 | +2.48 [-0.42, 5.67] | 5.05 [3.12, 7.54] | 3.0 | 52.6% [38.1, 66.2] | 14.3% / 38.3% | 3.69c [1.82, 6.12] | 1.8 |

* By series, near money, same window: KXCOPPERD 44 rungs, 13 weekends/13 events, mean abs 11.26c [6.29, 16.47], P(abs d >= 3c) 79.5%, E loss 9.43c; KXCOPPERW 55 rungs, 14/14, mean abs 5.72c [3.09, 9.26], P 54.5%, E loss 4.05c. Wings: D 74 rungs 2.10c (12 weekends), W 55 rungs 1.55c (11 weekends). Weekly and daily are nested on one underlying: the pooled row is the one to use.
* Quote reached (abs d >= 2c): near 76.8%, shoulder 75.0%, wing 45.2%. Loss given reached (c per lot): near 8.39, shoulder 5.47, wing 1.83. Loss given beyond by >= 1 tick: 9.78 / 6.46 / 2.77.
* Windows (copper D+W, mean abs c near / shoulder / wing; P(abs d >= 3c) near): SUN20 -> P2330 (the P8-05 pull time, 20:00Z) 8.57 / 5.29 / 2.02, 58.0% [32.4, 81.1], E loss 6.91c; FRI close -> P2330 (literal spec; the weekly has no Friday-frame rung, so 11-12 weekends, daily only) 10.32 / 8.20 / 2.88, 70.6%; SUN23 -> P2330 (after the reopen instant only) 12.67 / 9.91 / 3.03, 82.2%; the earlier study's frames SUN22 -> P0030 9.29 / 6.99 / 1.95; ASOF sensitivity SUN22 -> P2330 8.48 / 6.24 / 2.00. Leave-one-weekend-out range of near mean abs: 6.71 .. 8.84c; of near P(>= 3c): 62.2 .. 69.9%.
* **Control, no reopen** (2-hour windows while shut: Sat 12-14, Sat 16-18, Sun 10-12 UTC, 14 weekends, 72 event-windows, 242 near rungs): near mean abs 1.75c [1.16, 2.39], P(abs d >= 3c) 22.7% [11.0, 35.7], E loss 0.65c; wings 0.47c, 0.8%. The reopen window is 4.7x (near) and 4.0x (wing) the quiet shut window in mean abs change.
* **After the 23:30Z repost** (first frame >= R+30min -> first frame >= R+90min): near mean abs 3.23c [1.95, 4.57], P(>= 3c) 38.1%, E loss 1.77c; shoulder 2.72c, 35.6%, 1.37c; wing 0.91c, 9.6%, 0.24c.
* Signed: YES mid rises over the reopen in this sample (near +4.98c; the weekend-cluster CI touches 0). The copper perp gapped up in 4 of 4 weekends that have candles, so this is the sample's sign, not a premium; a symmetric maker lost on the NO bid (YES ask) 51.5% of near rungs against 14.1% on the YES bid.
* Holiday vs ordinary. Ordinary weekends (13), SUN22 -> P2330: near 88 rungs 8.70c [4.57, 13.49], shoulder 118 rungs 6.22c, wing 115 rungs 1.91c; near P(>= 3c) 63.6%, E loss 6.99c. The one holiday weekend with a POST frame, Thanksgiving Fri 11-27 (early close, copper perp last print Fri 20:00Z, shut 51 h): near 11 rungs 4.00c, shoulder 18 rungs 2.92c, wing 14 rungs 1.50c (1 cluster, 2 events; the 11-27 perp gap was +47.6 bp). **The 12-24/25 holiday weekend is not scored: no POST frame until 12-27 23:30Z.** It is the longest shut in the sample: copper perp last candle ends Thu 12-24 19:00Z, close 5.5137 $/lb, to the Sun 12-27 23:00Z reopen = 76 h (ordinary 49 h, Thanksgiving 51 h). The sample has no holiday close of that length.

## (2) The copper perp's own gap (data/cache/perp_candles.json)

Field: candle row `[ts_end, open, high, low, close, volume]`, price in dollars per contract; `$/lb = price / cs`, cs = 1.0 for KXCOPPERPERP (read from the recorded perp records), so the price is $/lb. Gap = last candle close at or before the Friday close -> close of the Mon 00:00Z candle (the first traded hour after the 23:00Z reopen; no candle ends Sun 23:00Z; 0 candles between). Candles exist from 2026-11-26 02:00Z only: **4 weekends** (Nov 27, Dec 4, Dec 11, Dec 18).

| weekend | Fri last print, $/lb | gap to the hour's close, bp ($/lb) | gap to the first print (candle open), bp |
|---|---|---|---|
| 11-27 (holiday) | 5.6108 | +47.6 (+0.0267) | -2.5 |
| 12-04 | 5.6766 | +41.8 (+0.0237) | -36.8 |
| 12-11 | 5.4886 | +4.2 (+0.0023) | 0.0 |
| 12-18 | 5.4698 | +35.8 (+0.0196) | -117.0 |

Mean +32.3 bp (SD 19.4, all four positive); the first print (candle open) is below the hour's close on 4 of 4 weekends, by 4.2 to 152.8 bp. Bars (data/meta/perp_bars.json, 30-min `[ts, mid, ref, spread, open]`) for the 12-20 reopen: bar flag open=1 from Sun 22:30Z with spread 0.0033 $/lb (shut book spread 0.2276), ref 5.4665 -> 5.4915 by 23:30Z (+45.7 bp); the shut-book mid (5.5196) is a wide template, not a price.

Ladder slope per dollar (probability per $/lb, central difference over matched rungs): near-money rungs in the sample pairs: daily 3.3 to 5.5, weekly 1.6 to 2.1; now T5.50 6.00, T5.52 5.75 (12-28 daily, 12-26 06:02Z frame). So **a perp gap of 6.1 bp (0.0033 $/lb) moves T5.50 by 2c and 9.1 bp (0.0050 $/lb) by 3c.** The four observed gaps at today's slope: 47.6 bp -> 16.0c / 15.4c, 41.8 bp -> 14.2 / 13.6, 4.2 bp -> 1.4 / 1.3, 35.8 bp -> 11.8 / 11.3 (T5.50 / T5.52); 3 of 4 clear 3c.

How much of the ladder's mid change the perp gap explains (near money, copper D+W; implied = ladder slope at PRE x perp gap in $ x 100; 4 weekends, 7 events (event level) or 4 weekend means: uninformative, under 10 clusters):

| PRE | level | weekends / pairs | mean abs actual c | mean abs implied c | corr | b through origin | unit-slope R2 |
|---|---|---|---|---|---|---|---|
| SUN22 | event | 4 / 7 | 3.66 | 6.13 | 0.81 | 0.45 | -0.30 |
| SUN22 | weekend | 4 / 4 | 4.14 | 6.69 | 0.90 | 0.53 | 0.18 |
| SUN23 | event | 4 / 8 | 5.74 | 4.76 | 0.35 | 0.82 | 0.50 |
| SUN20 | event | 4 / 5 | 2.73 | 6.44 | 0.89 | 0.15 | -4.65 |
| FRI | event | 2 / 2 | 7.42 | 9.58 | n/a | 0.77 | 0.91 |

Reading: the ladder moved about half (b 0.45-0.53) of what the perp gap times the ladder's own slope implies; corr 0.81-0.90 from 4 weekends. On the weekend with a 4.2 bp gap the near rungs still moved -4.00c and -1.25c (implied +0.9 / +0.4). The perp gap does not account for the whole abs change (reopen moves of 8.18c near on 14 weekends, 10 of which have no perp data).

## Second table: gold, silver, natgas (SUN22 -> P2330 STRICT, 14 weekends; same classes; PERP: 4 weekends)

| group | class | rungs | mean signed c | mean abs c [CI] | P(abs d >= 3c) | E loss per rung c | perp near-money explained (4 weekends, event level): corr / b / unit-slope R2 |
|---|---|---|---|---|---|---|---|
| gold | near | 102 (14 wk, 26 ev) | +5.93 | 8.50 [5.16, 12.47] | 78.4% [58.0, 94.0] | 6.66 | 0.82 / 0.74 / 0.81 |
| gold | shoulder | 158 | +5.04 | 7.18 | 72.2% | 5.38 | |
| gold | wing | 258 | +1.28 | 2.59 | 32.0% | 1.47 | |
| silver | near | 69 (14 wk, 24 ev) | +8.28 | 11.14 [7.44, 14.78] | 84.1% [68.2, 96.9] | 9.25 | 0.99 / 0.81 / 0.94 |
| silver | shoulder | 117 | +6.88 | 8.61 | 78.6% | 6.73 | |
| silver | wing | 168 | +1.67 | 2.72 | 40.3% | 1.51 | |
| natgas | near | 162 (13 wk, 20 ev) | -15.51 | 17.69 [11.52, 24.76] | 92.0% [75.5, 100.0] | 15.73 | 0.82 / 0.49 / -0.10 |
| natgas | shoulder | 193 | -12.39 | 13.89 | 86.5% | 12.00 | |
| natgas | wing | 126 | -2.39 | 3.92 | 46.2% | 2.67 | |

Gold and silver perps trade through the weekend but do not move until the reopen: Fri-close -> Mon 00:00 candle close, gold +113.2, +39.2, +22.5, +42.9 bp of which the reopen hour (Sun 23:00 candle close -> Mon 00:00 close) is +101.9, +35.8, +22.0, +52.0 bp; silver +146.3, +116.0, +28.8, +98.3 bp of which +119.0, +127.8, +20.5, +105.2 bp. Natgas (HH perp, shut like copper): -254.5, -182.1, -241.6, -209.4 bp. Each commodity has one sign in all 4 weekends (metals up, gas down), so the signed ladder means above carry the sample's trend.

## Limits

* History frames hold a closing quote per hour only for markets that traded that hour, sizes 0, no perps. A STRICT rung must be quoted at both frames, which selects rungs that traded; ASOF (last valid quote within 6 h before PRE, first valid quote within 3 h after POST) adds rungs: copper near 109 rungs, mean abs 8.48c, P(>= 3c) 66.1%: same answer. No fills exist in the history: the table is the cost **if** the beaten quote is hit at its price; whether a quote resting in a shut book is hit in proportion is unmeasured (P8-05's own fills in shut perps are the only evidence, n = 3 clusters per the desk's 12-26 05:1x shift note, no claim).
* Every pooled cell has 14 weekends (>= 10) but a heavy tail: the largest weekend, Oct 16 (near +31.0c on 6 rungs), is in the range above; weekend means of near abs have SD 8.5c. Wing, near and shoulder are not independent of each other inside a weekend. Per-series rows have 11-14 weekends; holiday and perp rows have 1 and 4: uninformative.
* The reopen R is Sun 22:00Z (not 23:00Z) on the six weekends Sep 18 .. Oct 23 (US daylight time to Sun 11-01); the Friday close is 21:00Z up to Oct 30. All times are offsets from R. The history frame labelled R already holds the hour before R: market counts jump there on every weekend (e.g. 273 -> 384 on 11-01), so part of the repricing sits before the CME reopen: SUN22 -> P2330 includes it, SUN23 -> P2330 (12.67c near) does not and is larger, probably in part because its STRICT rungs are those quoted in the hour before R (not tested).
* Perp candles: 4 weekends; the first print of the reopen hour is far from the hour's close; gold and silver candles are 24/7 so their "weekend gap" is mostly the reopen hour. perp_bars shut-book mids are wide-template quotes.
* Not verified: the 12-27 perp gap; the 10-16 weekend's cause; Columbus Day Mon 10-12 (weekend of 10-09) CME metals schedule (treated as ordinary); whether the 12-24/25 76 h shut behaves like the 49-51 h shuts.

## Sentence that would change the desk's decision about holding copper quotes through 12-27 23:00Z

Keep P8-05's 20:00-23:30Z pull on copper near-money and shoulder rungs (T5.50/T5.52 are mid 0.56/0.44, near, ladder slope about 6 per $/lb) unless the weekend-cluster upper bound of E[pick-off loss per rung] on those rungs falls below the 2c half-spread: it is now 6.44c [2.85, 10.68] near and 4.10c [2.14, 6.52] shoulder on 14 weekends (lower bounds already above 2c), while copper wing rungs (abs mid-0.5 > 0.35) cost 0.83c [0.47, 1.29] per reopen, 0.4 half-spreads, the one class where holding costs less than it can earn, and quotes re-posted at 23:30Z still face 3.23c mean abs near (E loss 1.77c, 38.1% beyond a tick) so the repost time is not clearly late enough either.
