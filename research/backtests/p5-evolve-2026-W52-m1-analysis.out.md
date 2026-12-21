## A. Funnel per variant (54 frames, 12-19 23:36 to 12-21 02:51 UTC)

| variant | frames: an OPEN perp has a vol | frames: >=1 priced market (quote ok, not held) | frames: >=1 market edge>=0.05 after gates | frames with an order | orders | fills | priced market-frames | market-frames edge>=0.05 |
|---|---|---|---|---|---|---|---|---|
| parent | 7 | 1 | 1 | 1 | 4 | 4 | 14 | 6 |
| m1 | 54 | 54 | 0 | 0 | 0 | 0 | 247 | 0 |
| parent_unc | 7 | 7 | 1 | 1 | 6 | 6 | 66 | 6 |

### Frames where a vol exists, by perp

| perp | frames perp open | parent: frames w/ vol | parent: first | M1: frames w/ vol | M1: first |
|---|---|---|---|---|---|
| KXWTIFUTURE | 8 (first 12-20 22:59) | 7 | 12-20 23:30 | 8 | 12-20 22:59 |
| KXBRENTFUTURE | 8 (first 12-20 22:59) | 7 | 12-20 23:30 | 8 | 12-20 22:59 |
| KXGOLDPERP | 54 (first 12-19 23:36) | 7 | 12-20 23:30 | 54 | 12-19 23:36 |
| KXSILVERPERP | 54 (first 12-19 23:36) | 7 | 12-20 23:30 | 54 | 12-19 23:36 |
| KXCOPPERPERP | 8 (first 12-20 22:59) | 7 | 12-20 23:30 | 8 | 12-20 22:59 |
| KXHHGASFUTURE | 8 (first 12-20 22:59) | 7 | 12-20 23:30 | 8 | 12-20 22:59 |

## B. Orders placed

### parent: 4 orders, 4 fills, cash 4862.07, realised -3.03, fees 3.03

| frame | market | side | qty ordered | limit | fill px | fill qty | fee $ | fair P(YES) | fair P(side) | edge gross (fair-px) | edge net of fee (tag) | raw vol | vol used | implied vol (mid) | M1 P(YES) lo-hi, same frame |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 12-20 23:30 | KXSILVERLOWM-31DEC26-T41:N | buy N | 65 | 0.59 | 0.59 | 50 | 0.85 | 0.0905 | 0.9095 | 0.3195 | 0.242 | 0.154 | 0.177 | 0.407 | 0.488-0.651 |
| 12-20 23:30 | KXBRENTHIGHM-31DEC26-T92:N | buy N | 69 | 0.56 | 0.56 | 50 | 0.87 | 0.1173 | 0.8827 | 0.3227 | 0.236 | 0.060 | 0.120 | 0.280 | 0.513-0.658 |
| 12-20 23:30 | KXGOLDLOWM-31DEC26-T3500:N | buy N | 53 | 0.73 | 0.73 | 53 | 0.74 | 0.0355 | 0.9645 | 0.2345 | 0.191 | 0.062 | 0.120 | 0.265 | 0.266-0.463 |
| 12-20 23:30 | KXBRENTHIGHM-31DEC26-T94:N | buy N | 49 | 0.79 | 0.79 | 49 | 0.57 | 0.0154 | 0.9846 | 0.1946 | 0.169 | 0.060 | 0.120 | 0.281 | 0.284-0.469 |

### m1: 0 orders, 0 fills, cash 5000.0, realised 0.0, fees 0.0

(none)

### parent_unc: 6 orders, 6 fills, cash 4782.76, realised -4.1899999999999995, fees 4.1899999999999995

| frame | market | side | qty ordered | limit | fill px | fill qty | fee $ | fair P(YES) | fair P(side) | edge gross (fair-px) | edge net of fee (tag) | raw vol | vol used | implied vol (mid) | M1 P(YES) lo-hi, same frame |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 12-20 23:30 | KXSILVERLOWM-31DEC26-T41:N | buy N | 65 | 0.59 | 0.59 | 50 | 0.85 | 0.0905 | 0.9095 | 0.3195 | 0.242 | 0.154 | 0.177 | 0.407 | 0.488-0.651 |
| 12-20 23:30 | KXBRENTHIGHM-31DEC26-T92:N | buy N | 69 | 0.56 | 0.56 | 50 | 0.87 | 0.1173 | 0.8827 | 0.3227 | 0.236 | 0.060 | 0.120 | 0.280 | 0.513-0.658 |
| 12-20 23:30 | KXGOLDLOWM-31DEC26-T3500:N | buy N | 53 | 0.73 | 0.73 | 53 | 0.74 | 0.0355 | 0.9645 | 0.2345 | 0.191 | 0.062 | 0.120 | 0.265 | 0.266-0.463 |
| 12-20 23:30 | KXBRENTHIGHM-31DEC26-T94:N | buy N | 49 | 0.79 | 0.79 | 49 | 0.57 | 0.0154 | 0.9846 | 0.1946 | 0.169 | 0.060 | 0.120 | 0.281 | 0.284-0.469 |
| 12-20 23:30 | KXGOLDHIGHM-31DEC26-T3850:N | buy N | 51 | 0.77 | 0.77 | 51 | 0.64 | 0.0281 | 0.9719 | 0.2019 | 0.165 | 0.062 | 0.120 | 0.261 | 0.235-0.423 |
| 12-20 23:30 | KXGOLDHIGHM-31DEC26-T3900:N | buy N | 48 | 0.81 | 0.81 | 48 | 0.52 | 0.0073 | 0.9927 | 0.1827 | 0.165 | 0.062 | 0.120 | 0.305 | 0.134-0.313 |

### Parity of the parent replay with the live ledger (data/fills, bot P5-01)

| ledger fill | qty | px | fee | fair | edge | replay (qty,px,fee,fair,edge) | ts+fields match |
|---|---|---|---|---|---|---|---|
| KXSILVERLOWM-31DEC26-T41:N | 50 | 0.59 | 0.85 | 0.0905 | 0.3195 | (50, 0.59, 0.85, 0.0905, 0.3195) | SAME |
| KXBRENTHIGHM-31DEC26-T92:N | 50 | 0.56 | 0.87 | 0.1173 | 0.3227 | (50, 0.56, 0.87, 0.1173, 0.3227) | SAME |
| KXGOLDLOWM-31DEC26-T3500:N | 53 | 0.73 | 0.74 | 0.0355 | 0.2345 | (53, 0.73, 0.74, 0.0355, 0.2345) | SAME |
| KXBRENTHIGHM-31DEC26-T94:N | 49 | 0.79 | 0.57 | 0.0154 | 0.1946 | (49, 0.79, 0.57, 0.0154, 0.1946) | SAME |

ledger fills of P5-01: 4; replay fills of parent: 4

## C. Vol per perp: parent vs M1 vs market-implied

### Parent's first eligible frame (frame 12-20 23:30)

| perp | open | parent raw vol (30-min bars) | parent applied | M1 raw vol (14d hourly) | M1 applied | median implied vol of rungs, mid .1-.9 | parent/implied | M1/implied |
|---|---|---|---|---|---|---|---|---|
| KXWTIFUTURE | 1 | 0.032 (n=49) | 0.120 | 0.319 (n=336) | 0.367 | n/a |  |  |
| KXBRENTFUTURE | 1 | 0.060 (n=49) | 0.120 | 0.322 (n=336) | 0.371 | 0.281 (n=2) | 0.43 | 1.32 |
| KXGOLDPERP | 1 | 0.062 (n=49) | 0.120 | 0.258 (n=336) | 0.297 | 0.265 (n=3) | 0.45 | 1.12 |
| KXSILVERPERP | 1 | 0.154 (n=49) | 0.177 | 0.470 (n=336) | 0.541 | 0.407 (n=1) | 0.43 | 1.33 |
| KXCOPPERPERP | 1 | 0.056 (n=49) | 0.120 | 0.293 (n=336) | 0.337 | n/a |  |  |
| KXHHGASFUTURE | 1 | 0.340 (n=49) | 0.391 | 0.536 (n=336) | 0.617 | n/a |  |  |

### Latest frame (frame 12-21 02:51)

| perp | open | parent raw vol (30-min bars) | parent applied | M1 raw vol (14d hourly) | M1 applied | median implied vol of rungs, mid .1-.9 | parent/implied | M1/implied |
|---|---|---|---|---|---|---|---|---|
| KXWTIFUTURE | 1 | 0.105 (n=55) | 0.121 | 0.320 (n=336) | 0.368 | n/a |  |  |
| KXBRENTFUTURE | 1 | 0.108 (n=55) | 0.125 | 0.315 (n=336) | 0.362 | 0.279 (n=2) | 0.45 | 1.30 |
| KXGOLDPERP | 1 | 0.138 (n=55) | 0.159 | 0.258 (n=336) | 0.297 | 0.286 (n=3) | 0.56 | 1.04 |
| KXSILVERPERP | 1 | 0.213 (n=55) | 0.245 | 0.468 (n=336) | 0.538 | 0.464 (n=1) | 0.53 | 1.16 |
| KXCOPPERPERP | 1 | 0.091 (n=55) | 0.120 | 0.284 (n=336) | 0.326 | n/a |  |  |
| KXHHGASFUTURE | 1 | 0.334 (n=55) | 0.384 | 0.536 (n=336) | 0.617 | n/a |  |  |

### Across all frames: applied vol / implied vol (market-frames priced in 'model' mode with mid .1-.9, not held)

| perp | M1 rows | M1 raw vol range over frames | M1 applied (median) | implied (median) | M1 applied/implied | parent rows | parent applied (median) | parent applied/implied |
|---|---|---|---|---|---|---|---|---|
| KXWTIFUTURE | 0 | 0.318-0.321 | n/a | n/a | n/a | 0 | n/a | n/a |
| KXBRENTFUTURE | 15 | 0.315-0.322 | 0.362 | 0.279 | 1.32 | 14 | 0.120 | 0.44 |
| KXGOLDPERP | 156 | 0.258-0.261 | 0.297 | 0.274 | 1.08 | 21 | 0.120 | 0.47 |
| KXSILVERPERP | 7 | 0.466-0.473 | 0.538 | 0.442 | 1.22 | 7 | 0.202 | 0.47 |
| KXCOPPERPERP | 1 | 0.284-0.293 | 0.336 | 0.299 | 1.12 | 0 | n/a | n/a |
| KXHHGASFUTURE | 0 | 0.530-0.536 | n/a | n/a | n/a | 0 | n/a | n/a |

## D. M1: best candidates (net edge after fee, after the strategy's own gates; entry needs >= 0.05)

M1 priced market-frames: 247; distinct markets 18; frames 54

| frame | market | mode | model P(YES) lo-hi | yes bid/ask | YES edge gated | NO edge gated | YES raw | NO raw | vol used | implied |
|---|---|---|---|---|---|---|---|---|---|---|
| 12-21 01:50 | KXBRENTHIGHM-31DEC26-T92 | model | 0.525-0.667 | 0.45/0.53 | -0.023 | -0.235 | -0.023 | -0.235 | 0.362 | 0.266 |
| 12-21 02:20 | KXBRENTHIGHM-31DEC26-T92 | model | 0.524-0.667 | 0.45/0.53 | -0.023 | -0.234 | -0.023 | -0.234 | 0.362 | 0.266 |
| 12-21 01:03 | KXWTIMIN-26DEC31-T57 | model | 0.000-0.000 | 0.01/0.03 | -0.032 | -1.000 | -0.032 | 0.009 | 0.369 | 0.921 |
| 12-21 00:32 | KXWTIMIN-26DEC31-T57 | model | 0.000-0.000 | 0.01/0.03 | -0.032 | -1.000 | -0.032 | 0.009 | 0.366 | 0.928 |
| 12-21 01:50 | KXWTIMIN-26DEC31-T57 | model | 0.000-0.000 | 0.01/0.03 | -0.032 | -1.000 | -0.032 | 0.009 | 0.369 | 0.936 |
| 12-21 02:20 | KXWTIMIN-26DEC31-T57 | model | 0.000-0.000 | 0.01/0.03 | -0.032 | -1.000 | -0.032 | 0.009 | 0.368 | 0.938 |
| 12-21 00:32 | KXBRENTHIGHM-31DEC26-T92 | model | 0.524-0.667 | 0.44/0.54 | -0.033 | -0.244 | -0.033 | -0.244 | 0.370 | 0.272 |
| 12-21 00:32 | KXBRENTHIGHM-31DEC26-T94 | model | 0.291-0.476 | 0.21/0.31 | -0.034 | -0.277 | -0.034 | -0.277 | 0.370 | 0.277 |
| 12-21 00:01 | KXBRENTHIGHM-31DEC26-T94 | model | 0.288-0.472 | 0.21/0.31 | -0.037 | -0.274 | -0.037 | -0.274 | 0.370 | 0.279 |
| 12-21 01:50 | KXBRENTHIGHM-31DEC26-T94 | model | 0.287-0.472 | 0.21/0.31 | -0.038 | -0.274 | -0.038 | -0.274 | 0.362 | 0.273 |
| 12-21 00:01 | KXBRENTHIGHM-31DEC26-T92 | model | 0.519-0.663 | 0.44/0.54 | -0.038 | -0.240 | -0.038 | -0.240 | 0.370 | 0.275 |
| 12-21 00:32 | KXNATGASHIGHM-31DEC26-T3P7 | model | 0.089-0.247 | 0.02/0.12 | -0.039 | -1.000 | -0.039 | -0.229 | 0.616 | 0.461 |

Best-side gated net edge over M1's priced market-frames: {"a <-0.10": 156, "b -0.10..-0.05": 71, "c -0.05..0": 20}

Parent (max_open 99) priced market-frames: 66; edge >=0.05: 6; distinct markets with an entry signal: 6

### M1 versus parent on the markets the parent entered (parent_unc orders)

| frame | parent entry | yes bid/ask | parent P(YES) | M1 P(YES) | parent vol | M1 vol | implied | M1 YES edge | M1 NO edge |
|---|---|---|---|---|---|---|---|---|---|
| 12-20 23:30 | KXSILVERLOWM-31DEC26-T41:N | 0.41/0.51 | 0.030-0.151 | 0.488-0.651 | 0.177 | 0.541 | 0.407 | -0.040 | -0.258 |
| 12-20 23:30 | KXBRENTHIGHM-31DEC26-T92:N | 0.44/0.54 | 0.048-0.186 | 0.513-0.658 | 0.120 | 0.371 | 0.280 | -0.045 | -0.235 |
| 12-20 23:30 | KXGOLDLOWM-31DEC26-T3500:N | 0.27/0.37 | 0.006-0.065 | 0.266-0.463 | 0.120 | 0.297 | 0.265 | -0.121 | -0.207 |
| 12-20 23:30 | KXBRENTHIGHM-31DEC26-T94:N | 0.21/0.31 | 0.001-0.030 | 0.284-0.469 | 0.120 | 0.371 | 0.281 | -0.041 | -0.271 |
| 12-20 23:30 | KXGOLDHIGHM-31DEC26-T3850:N | 0.23/0.33 | 0.004-0.052 | 0.235-0.423 | 0.120 | 0.297 | 0.261 | -0.111 | -0.206 |
| 12-20 23:30 | KXGOLDHIGHM-31DEC26-T3900:N | 0.19/0.29 | 0.000-0.014 | 0.134-0.313 | 0.120 | 0.297 | 0.305 | -0.171 | -0.134 |

## E. Month-window hazard (B1): monthly HIGHM/LOWM markets already crossed by the perp

Window opens (market `open`, = rules '5:20 PM ET Dec 9'): 12-09 22:20 UTC. Candles used: whole hourly candles from 23:00 UTC Dec 9 up to the frame (ts+1h <= frame ts).

### E0. Every monthly market seen in any frame: perp extreme since the window opened vs barrier, at the latest frame it appears in

| market | frames present (of 54) | latest frame | kind | barrier | candle hi/lo since open | bars-ref ext | perp ref now | extreme beyond(+)/short of(-) barrier | class | yes bid/ask |
|---|---|---|---|---|---|---|---|---|---|---|
| KXBRENTHIGHM-31DEC26-T90 | 33 | 12-20 15:52 | hi | 90.0 | 90.1700 | 89.1900 | 89.1900 | +0.19% | CROSSED within .4% buffer | 0.6/0.7 |
| KXBRENTHIGHM-31DEC26-T92 | 42 | 12-21 02:51 | hi | 92.0 | 90.1700 | 89.1900 | 89.0500 | -1.99% | not crossed | 0.45/0.53 |
| KXBRENTHIGHM-31DEC26-T94 | 7 | 12-21 02:51 | hi | 94.0 | 90.1700 | 89.1900 | 89.0500 | -4.07% | not crossed | 0.21/0.31 |
| KXCOPPERLOWM-31DEC26-T5 | 33 | 12-20 15:52 | lo | 5.0 | 5.2499 | 5.4665 | 5.4665 | -5.00% | not crossed | 0.04/0.14 |
| KXCOPPERLOWM-31DEC26-T5P2 | 46 | 12-21 02:51 | lo | 5.2 | 5.2499 | 5.4665 | 5.5212 | -0.96% | not crossed | 0.02/0.93 |
| KXGOLDHIGHM-31DEC26-T3850 | 54 | 12-21 02:51 | hi | 3850.0 | 3843.5000 | 3686.2000 | 3648.2000 | -0.17% | within .4% below | 0.22/0.32 |
| KXGOLDHIGHM-31DEC26-T3900 | 48 | 12-21 02:51 | hi | 3900.0 | 3843.5000 | 3686.2000 | 3648.2000 | -1.45% | not crossed | 0.14/0.24 |
| KXGOLDLOWM-31DEC26-T3500 | 7 | 12-21 02:51 | lo | 3500.0 | 3605.1000 | 3648.2000 | 3648.2000 | -3.00% | not crossed | 0.32/0.42 |
| KXGOLDLOWM-31DEC26-T3600 | 47 | 12-20 22:59 | lo | 3600.0 | 3605.1000 | 3653.9000 | 3656.9000 | -0.14% | within .4% below | 0.69/0.79 |
| KXNATGASHIGHM-31DEC26-T3P7 | 44 | 12-21 02:51 | hi | 3.7 | 4.0000 | 3.2750 | 3.1960 | +8.11% | CROSSED strict (>.4%) | 0.03/0.13 |
| KXNATGASHIGHM-31DEC26-T3P8 | 54 | 12-21 02:51 | hi | 3.8 | 4.0000 | 3.2750 | 3.1960 | +5.26% | CROSSED strict (>.4%) | None/0.08 |
| KXSILVERLOWM-31DEC26-T41 | 7 | 12-21 02:51 | lo | 41.0 | 40.8680 | 42.8950 | 42.9280 | +0.32% | CROSSED within .4% buffer | 0.53/0.63 |
| KXWTIHIGHM-31DEC26-T102 | 9 | 12-20 03:39 | hi | 102.0 | 82.5000 | 81.1100 | 81.1100 | -19.12% | not crossed | None/0.05 |
| KXWTIHIGHM-31DEC26-T84 | 52 | 12-21 02:51 | hi | 84.0 | 82.5000 | 81.4100 | 81.3000 | -1.79% | not crossed | 0.04/0.51 |
| KXWTIHIGHM-31DEC26-T86 | 54 | 12-21 02:51 | hi | 86.0 | 82.5000 | 81.4100 | 81.3000 | -4.07% | not crossed | 0.03/0.32 |
| KXWTIHIGHM-31DEC26-T98 | 54 | 12-21 02:51 | hi | 98.0 | 82.5000 | 81.4100 | 81.3000 | -15.82% | not crossed | 0.01/0.07 |

| market | when | frame | barrier | perp ref (underlying) | candle hi/lo since open | candle close ext | bars-ref ext | margin beyond barrier | strategy hit rule | quotes | M1 decision |
|---|---|---|---|---|---|---|---|---|---|---|---|
| KXBRENTHIGHM-31DEC26-T90 | first frame crossed | 12-19 23:36 | 90.0 | 89.1900 | 90.1700 | 90.0100 | 89.1900 | +0.19% | within .4% buffer | yes 0.61/0.71 no 0.29/0.39 | not priced by M1: perp closed |
| KXBRENTHIGHM-31DEC26-T90 | latest frame | 12-21 02:51 | market absent from frame |  |  |  |  |  |  |  |  |
| KXNATGASHIGHM-31DEC26-T3P7 | first frame crossed | 12-20 04:40 | 3.7 | 3.2750 | 4.0000 | 3.7980 | 3.2750 | +8.11% | strict(>.4%) | yes 0.07/0.16 no 0.84/0.93 | not priced by M1: perp closed |
| KXNATGASHIGHM-31DEC26-T3P7 | latest frame | 12-21 02:51 | 3.7 | 3.1960 | 4.0000 | 3.7980 | 3.2750 | +8.11% | strict(>.4%) | yes 0.03/0.13 no 0.87/0.97 | P(YES) 0.081-0.237 [model]; raw edge YES -0.057 NO -0.209; gated YES -0.057 NO -0.209 |
| KXNATGASHIGHM-31DEC26-T3P8 | first frame crossed | 12-19 23:36 | 3.8 | 3.2750 | 4.0000 | 3.7980 | 3.2750 | +5.26% | strict(>.4%) | yes 0.03/0.12 no 0.88/0.97 | not priced by M1: perp closed |
| KXNATGASHIGHM-31DEC26-T3P8 | latest frame | 12-21 02:51 | 3.8 | 3.1960 | 4.0000 | 3.7980 | 3.2750 | +5.26% | strict(>.4%) | yes None/0.08 no 0.92/None | not priced by M1: vol None / quote filter |
| KXSILVERLOWM-31DEC26-T41 | first frame crossed | 12-20 23:30 | 41.0 | 43.2670 | 40.8680 | 41.5100 | 42.8950 | +0.32% | within .4% buffer | yes 0.41/0.51 no 0.49/0.59 | P(YES) 0.488-0.651 [model]; raw edge YES -0.040 NO -0.258; gated YES -0.040 NO -0.258 |
| KXSILVERLOWM-31DEC26-T41 | latest frame | 12-21 02:51 | 41.0 | 42.9280 | 40.8680 | 41.5100 | 42.8950 | +0.32% | within .4% buffer | yes 0.53/0.63 no 0.37/0.47 | P(YES) 0.549-0.696 [model]; raw edge YES -0.098 NO -0.183; gated YES -0.098 NO -0.183 |

M1 orders (all markets, all frames): 0. M1 priced market-frames in a crossed market: see table. Parent as-run orders on crossed markets: ['KXSILVERLOWM-31DEC26-T41:N', 'KXBRENTHIGHM-31DEC26-T92:N', 'KXGOLDLOWM-31DEC26-T3500:N', 'KXBRENTHIGHM-31DEC26-T94:N']

### Crossed markets: frames where the cut data show the barrier already crossed, and M1's best edge in those frames

| market | frames crossed (of 54) | of which M1 priced it | max raw YES edge | max raw NO edge | max gated edge | M1 orders |
|---|---|---|---|---|---|---|
| KXBRENTHIGHM-31DEC26-T90 | 33 | 0 | n/a | n/a | n/a | 0 |
| KXNATGASHIGHM-31DEC26-T3P7 | 44 | 8 | -0.039 | -0.204 | -0.039 | 0 |
| KXNATGASHIGHM-31DEC26-T3P8 | 54 | 0 | n/a | n/a | n/a | 0 |
| KXSILVERLOWM-31DEC26-T41 | 7 | 7 | -0.040 | -0.183 | -0.040 | 0 |

month_start_day(m.close - 1) for close 1798779599 = day 20819 = 2027-01-01 UTC (the window start the code uses); candles/hits before it are never looked at.

### Hypothetical only (NOT M1): if the window start were fixed and a strict crossing took the 'hit' branch (fair YES 0.97), YES edge at the ask

| market | quotes at latest frame | YES edge if fair 0.97 (before fee) | read |
|---|---|---|---|
| KXNATGASHIGHM-31DEC26-T3P7 | yes 0.03/0.13 | 0.840 | this would be a YES buy of a market the exchange prices at 0.13: the perp-index crossing is not the Pyth settlement |
| KXNATGASHIGHM-31DEC26-T3P8 | yes None/0.08 | 0.890 | this would be a YES buy of a market the exchange prices at 0.08: the perp-index crossing is not the Pyth settlement |

## F. All monthly P5-01 markets known to the engine (data/meta/rules.json), crossed or within 0.4%% by the perp at the latest frame: M1 entry thresholds

| market | in snaps? | kind | barrier | perp extreme since open (candles+bars) | beyond barrier | class | perp now | M1 P(YES) lo-hi (latest state) | M1 buys YES iff ask <= | M1 buys NO iff NO ask <= (and YES bid<=.6) | last recorded quote |
|---|---|---|---|---|---|---|---|---|---|---|---|
| KXBRENTHIGHM-31DEC26-T90 | in snaps | hi | 90.0 | 90.1700 | +0.19% | within buffer | 89.0500 | 0.825-0.881 | 0.76 | 0.06 | 12-20 15:52: yes 0.6/0.7 |
| KXBRENTLOWM-31DEC26-T82 | ABSENT | lo | 82.0 | 81.9800 | +0.02% | within buffer | 89.0500 | 0.105-0.286 | 0.05 | 0.64 | no quote recorded |
| KXBRENTLOWM-31DEC26-T84 | ABSENT | lo | 84.0 | 81.9800 | +2.40% | strict | 89.0500 | 0.253-0.452 | 0.19 | 0.48 | no quote recorded |
| KXBRENTLOWM-31DEC26-T86 | ABSENT | lo | 86.0 | 81.9800 | +4.67% | strict | 89.0500 | 0.495-0.654 | 0.42 | 0.28 | no quote recorded |
| KXBRENTLOWM-31DEC26-T88 | ABSENT | lo | 88.0 | 81.9800 | +6.84% | strict | 89.0500 | 0.815-0.878 | 0.75 | 0.06 | no quote recorded |
| KXCOPPERHIGHM-31DEC26-T5P7 | ABSENT | hi | 5.7 | 5.6931 | -0.12% | within .4% short | 5.5212 | 0.472-0.628 | 0.40 | 0.30 | no quote recorded |
| KXCOPPERLOWM-31DEC26-T5P3 | ABSENT | lo | 5.3 | 5.2499 | +0.95% | strict | 5.5212 | 0.373-0.558 | 0.30 | 0.37 | no quote recorded |
| KXCOPPERLOWM-31DEC26-T5P4 | ABSENT | lo | 5.4 | 5.2499 | +2.78% | strict | 5.5212 | 0.629-0.750 | 0.56 | 0.18 | no quote recorded |
| KXCOPPERLOWM-31DEC26-T5P5 | ABSENT | lo | 5.5 | 5.2499 | +4.55% | strict | 5.5212 | 0.930-0.954 | 0.87 | never | no quote recorded |
| KXCOPPERLOWM-31DEC26-T5P6 | ABSENT | lo | 5.6 | 5.2499 | +6.25% | strict | 5.5212 | 1.000-1.000 | 0.94 | never | no quote recorded |
| KXGOLDHIGHM-31DEC26-T3850 | in snaps | hi | 3850.0 | 3843.5000 | -0.17% | within .4% short | 3648.2000 | 0.187-0.374 | 0.12 | 0.55 | 12-21 02:51: yes 0.22/0.32 |
| KXGOLDLOWM-31DEC26-T3600 | in snaps | lo | 3600.0 | 3605.1000 | -0.14% | within .4% short | 3648.2000 | 0.749-0.833 | 0.68 | 0.10 | 12-20 22:59: yes 0.69/0.79 |
| KXGOLDLOWM-31DEC26-T3650 | ABSENT | lo | 3650.0 | 3605.1000 | +1.23% | strict | 3648.2000 | 1.000-1.000 | 0.94 | never | no quote recorded |
| KXGOLDLOWM-31DEC26-T3700 | ABSENT | lo | 3700.0 | 3605.1000 | +2.56% | strict | 3648.2000 | 1.000-1.000 | 0.94 | never | no quote recorded |
| KXGOLDLOWM-31DEC26-T3750 | ABSENT | lo | 3750.0 | 3605.1000 | +3.86% | strict | 3648.2000 | 1.000-1.000 | 0.94 | never | no quote recorded |
| KXGOLDLOWM-31DEC26-T3800 | ABSENT | lo | 3800.0 | 3605.1000 | +5.13% | strict | 3648.2000 | 1.000-1.000 | 0.94 | never | no quote recorded |
| KXNATGASHIGHM-31DEC26-T3P5 | ABSENT | hi | 3.5 | 4.0000 | +14.29% | strict | 3.1960 | 0.275-0.457 | 0.21 | 0.47 | no quote recorded |
| KXNATGASHIGHM-31DEC26-T3P6 | ABSENT | hi | 3.6 | 4.0000 | +11.11% | strict | 3.1960 | 0.155-0.333 | 0.09 | 0.59 | no quote recorded |
| KXNATGASHIGHM-31DEC26-T3P7 | in snaps | hi | 3.7 | 4.0000 | +8.11% | strict | 3.1960 | 0.081-0.237 | never | 0.69 | 12-21 02:51: yes 0.03/0.13 |
| KXNATGASHIGHM-31DEC26-T3P8 | in snaps | hi | 3.8 | 4.0000 | +5.26% | strict | 3.1960 | 0.040-0.163 | never | 0.77 | 12-21 02:51: yes None/0.08 |
| KXNATGASHIGHM-31DEC26-T3P9 | ABSENT | hi | 3.9 | 4.0000 | +2.56% | strict | 3.1960 | 0.018-0.110 | never | 0.82 | no quote recorded |
| KXNATGASLOWM-31DEC26-T3P2 | ABSENT | lo | 3.2 | 3.1740 | +0.81% | strict | 3.1960 | 1.000-1.000 | 0.94 | never | no quote recorded |
| KXNATGASLOWM-31DEC26-T3P3 | ABSENT | lo | 3.3 | 3.1740 | +3.82% | strict | 3.1960 | 1.000-1.000 | 0.94 | never | no quote recorded |
| KXNATGASLOWM-31DEC26-T3P4 | ABSENT | lo | 3.4 | 3.1740 | +6.65% | strict | 3.1960 | 1.000-1.000 | 0.94 | never | no quote recorded |
| KXSILVERLOWM-31DEC26-T41 | in snaps | lo | 41.0 | 40.8680 | +0.32% | within buffer | 42.9280 | 0.549-0.696 | 0.48 | 0.24 | 12-21 02:51: yes 0.53/0.63 |
| KXSILVERLOWM-31DEC26-T43 | ABSENT | lo | 43.0 | 40.8680 | +4.96% | strict | 42.9280 | 1.000-1.000 | 0.94 | never | no quote recorded |
| KXSILVERLOWM-31DEC26-T44 | ABSENT | lo | 44.0 | 40.8680 | +7.12% | strict | 42.9280 | 1.000-1.000 | 0.94 | never | no quote recorded |
| KXSILVERLOWM-31DEC26-T45 | ABSENT | lo | 45.0 | 40.8680 | +9.18% | strict | 42.9280 | 1.000-1.000 | 0.94 | never | no quote recorded |
| KXSILVERLOWM-31DEC26-T46 | ABSENT | lo | 46.0 | 40.8680 | +11.16% | strict | 42.9280 | 1.000-1.000 | 0.94 | never | no quote recorded |
| KXSILVERLOWM-31DEC26-T47 | ABSENT | lo | 47.0 | 40.8680 | +13.05% | strict | 42.9280 | 1.000-1.000 | 0.94 | never | no quote recorded |
| KXWTILOWM-31DEC26-T76 | ABSENT | lo | 76.0 | 75.1600 | +1.11% | strict | 81.3000 | 0.193-0.392 | 0.13 | 0.54 | no quote recorded |
| KXWTILOWM-31DEC26-T78 | ABSENT | lo | 78.0 | 75.1600 | +3.64% | strict | 81.3000 | 0.425-0.600 | 0.35 | 0.33 | no quote recorded |
| KXWTILOWM-31DEC26-T80 | ABSENT | lo | 80.0 | 75.1600 | +6.05% | strict | 81.3000 | 0.755-0.838 | 0.69 | 0.10 | no quote recorded |

Monthly P5-01 markets in rules.json: 95; absent from every one of the 54 frames: 79.

All P5-01 families incl. yearly MAX/MIN: 117 in rules.json; seen in any frame: 33; absent from all frames: 84

| series | in rules.json | in >=1 frame | absent |
|---|---|---|---|
| KXBRENTHIGHM | 8 | 3 | 5 |
| KXBRENTLOWM | 8 | 0 | 8 |
| KXCOPPERHIGHM | 8 | 0 | 8 |
| KXCOPPERLOWM | 8 | 2 | 6 |
| KXGOLDHIGHM | 8 | 2 | 6 |
| KXGOLDLOWM | 8 | 2 | 6 |
| KXNATGASHIGHM | 8 | 2 | 6 |
| KXNATGASLOWM | 8 | 0 | 8 |
| KXSILVERHIGHM | 8 | 0 | 8 |
| KXSILVERLOWM | 8 | 1 | 7 |
| KXWTIHIGHM | 7 | 4 | 3 |
| KXWTILOWM | 8 | 0 | 8 |
| KXWTIMAX | 10 | 10 | 0 |
| KXWTIMIN | 12 | 7 | 5 |

Present in the latest frame (12-21 02:51): 22 of 117.

