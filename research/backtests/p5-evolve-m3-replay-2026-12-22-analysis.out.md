# Generated tables (replay log p5-evolve-m3-replay-2026-12-22.out.json.gz)

frames: 98  first 12-19 23:36Z  last 12-22 01:23Z; acceptance frame index 93 = 12-21 23:20Z

## T1 totals per variant and mode

| variant | mode | orders | frames with an order | frames with best net edge >= 0.05 | frames with best net edge >= 0.08 | max best net edge (frame, rung) | max best net edge, model-mode rungs only | errors |
|---|---|---|---|---|---|---|---|---|
| m1 | seq | 1 | 1 | 1 | 1 | 0.091 (12-21 04:54, BRENT HIGHM T90 Y) | 0.091 (12-21 04:54, BRENT HIGHM T90 Y) | 0 |
| m1 | iso | 23 | 23 | 23 | 18 | 0.119 (12-21 21:47, BRENT HIGHM T90 Y) | 0.119 (12-21 21:47, BRENT HIGHM T90 Y) | 0 |
| m3 | seq | 1 | 1 | 1 | 1 | 0.822 (12-20 22:59, NATGAS HIGHM T3.7 Y) | -0.023 (12-21 02:20, BRENT HIGHM T92 Y) | 0 |
| m3 | iso | 10 | 10 | 10 | 10 | 0.843 (12-21 00:32, NATGAS HIGHM T3.7 Y) | -0.023 (12-21 02:20, BRENT HIGHM T92 Y) | 0 |
| m3_buf3 | seq | 0 | 0 | 0 | 0 | -0.032 (12-21 00:32, WTI MIN T57 Y) | -0.032 (12-21 00:32, WTI MIN T57 Y) | 0 |
| m3_buf3 | iso | 0 | 0 | 0 | 0 | -0.032 (12-21 00:32, WTI MIN T57 Y) | -0.032 (12-21 00:32, WTI MIN T57 Y) | 0 |

## T2 acceptance frame 12-21 23:20Z, isolated (no position, empty memory), per rung

| rung | variant | class | wide extreme (window day >= start) | strict extreme (day >= start+1) | barrier | P(YES) lo-hi | yes bid/ask | YES edge | NO edge | orders on it |
|---|---|---|---|---|---|---|---|---|---|---|
| Brent HIGHM T90 | m1 | clear | - | - | 90 | 0.865-0.909 | 0.65/0.74 | 0.112 | -1.000 | 1 |
| Brent HIGHM T90 | m3 | ambiguous | 90.510 | 90.010 | 90 | - | 0.65/0.74 | - | - | 0 |
| gold HIGHM T3850 | m1 | clear | - | - | 3850 | 0.116-0.290 | 0.17/0.27 | -0.168 | -0.130 | 0 |
| gold HIGHM T3850 | m3 | ambiguous | 3851.500 | 3824.700 | 3850 | - | 0.17/0.27 | - | - | 0 |
| gold LOWM T3600 | m1 | clear | - | - | 3600 | 0.840-0.894 | 0.80/0.89 | -0.057 | -1.000 | 0 |
| gold LOWM T3600 | m3 | ambiguous | 3614.200 | 3614.200 | 3600 | - | 0.80/0.89 | - | - | 0 |

* m1 iso: orders in the acceptance frame = 1
* m1 seq: orders in the acceptance frame = 0
* m3 iso: orders in the acceptance frame = 0
* m3 seq: orders in the acceptance frame = 0
* m3_live iso: orders in the acceptance frame = 0
* m3_live seq: orders in the acceptance frame = 0
* m3_buf3 iso: orders in the acceptance frame = 0
* m3_buf3 seq: orders in the acceptance frame = 0

## T3 per frame (isolated M3): monthly rungs by class, orders, best net edge

| # | frame (UTC) | monthly rungs | hit | ambiguous | clear | unparseable | not evaluated | other none | M3 iso orders | M3 seq orders | M1 iso orders | M3 best net edge (rung, side) | M3 best, model-mode only | M1 best net edge (rung, side) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 0 | 12-19 23:36 | 9 | 0 | 1 | 1 | 0 | 7 | 0 | 0 | 0 | 0 | -0.076 (GOLD LOWM T3600 Y) | -0.076 (GOLD LOWM T3600 Y) | -0.076 (GOLD LOWM T3600 Y) |
| 1 | 12-20 00:06 | 9 | 0 | 1 | 1 | 0 | 7 | 0 | 0 | 0 | 0 | -0.078 (GOLD LOWM T3600 Y) | -0.078 (GOLD LOWM T3600 Y) | -0.078 (GOLD LOWM T3600 Y) |
| 2 | 12-20 00:37 | 9 | 0 | 1 | 1 | 0 | 7 | 0 | 0 | 0 | 0 | -0.078 (GOLD LOWM T3600 Y) | -0.078 (GOLD LOWM T3600 Y) | -0.078 (GOLD LOWM T3600 Y) |
| 3 | 12-20 01:07 | 9 | 0 | 1 | 1 | 0 | 7 | 0 | 0 | 0 | 0 | -0.079 (GOLD LOWM T3600 Y) | -0.079 (GOLD LOWM T3600 Y) | -0.079 (GOLD LOWM T3600 Y) |
| 4 | 12-20 01:38 | 9 | 0 | 1 | 1 | 0 | 7 | 0 | 0 | 0 | 0 | -0.081 (GOLD LOWM T3600 Y) | -0.081 (GOLD LOWM T3600 Y) | -0.081 (GOLD LOWM T3600 Y) |
| 5 | 12-20 02:08 | 9 | 0 | 1 | 1 | 0 | 7 | 0 | 0 | 0 | 0 | -0.079 (GOLD LOWM T3600 Y) | -0.079 (GOLD LOWM T3600 Y) | -0.079 (GOLD LOWM T3600 Y) |
| 6 | 12-20 02:39 | 10 | 0 | 1 | 2 | 0 | 7 | 0 | 0 | 0 | 0 | -0.081 (GOLD LOWM T3600 Y) | -0.081 (GOLD LOWM T3600 Y) | -0.081 (GOLD LOWM T3600 Y) |
| 7 | 12-20 03:09 | 10 | 0 | 1 | 2 | 0 | 7 | 0 | 0 | 0 | 0 | -0.077 (GOLD LOWM T3600 Y) | -0.077 (GOLD LOWM T3600 Y) | -0.077 (GOLD LOWM T3600 Y) |
| 8 | 12-20 03:39 | 11 | 0 | 1 | 2 | 0 | 8 | 0 | 0 | 0 | 0 | -0.072 (GOLD LOWM T3600 Y) | -0.072 (GOLD LOWM T3600 Y) | -0.072 (GOLD LOWM T3600 Y) |
| 9 | 12-20 04:09 | 10 | 0 | 1 | 2 | 0 | 7 | 0 | 0 | 0 | 0 | -0.073 (GOLD LOWM T3600 Y) | -0.073 (GOLD LOWM T3600 Y) | -0.073 (GOLD LOWM T3600 Y) |
| 10 | 12-20 04:40 | 11 | 0 | 1 | 2 | 0 | 8 | 0 | 0 | 0 | 0 | -0.069 (GOLD LOWM T3600 Y) | -0.069 (GOLD LOWM T3600 Y) | -0.069 (GOLD LOWM T3600 Y) |
| 11 | 12-20 05:10 | 11 | 0 | 1 | 2 | 0 | 8 | 0 | 0 | 0 | 0 | -0.070 (GOLD LOWM T3600 Y) | -0.070 (GOLD LOWM T3600 Y) | -0.070 (GOLD LOWM T3600 Y) |
| 12 | 12-20 05:41 | 12 | 0 | 1 | 2 | 0 | 9 | 0 | 0 | 0 | 0 | -0.073 (GOLD LOWM T3600 Y) | -0.073 (GOLD LOWM T3600 Y) | -0.073 (GOLD LOWM T3600 Y) |
| 13 | 12-20 06:11 | 12 | 0 | 1 | 2 | 0 | 9 | 0 | 0 | 0 | 0 | -0.073 (GOLD LOWM T3600 Y) | -0.073 (GOLD LOWM T3600 Y) | -0.073 (GOLD LOWM T3600 Y) |
| 14 | 12-20 06:43 | 12 | 0 | 1 | 2 | 0 | 9 | 0 | 0 | 0 | 0 | -0.072 (GOLD LOWM T3600 Y) | -0.072 (GOLD LOWM T3600 Y) | -0.072 (GOLD LOWM T3600 Y) |
| 15 | 12-20 07:13 | 12 | 0 | 1 | 2 | 0 | 9 | 0 | 0 | 0 | 0 | -0.073 (GOLD LOWM T3600 Y) | -0.073 (GOLD LOWM T3600 Y) | -0.073 (GOLD LOWM T3600 Y) |
| 16 | 12-20 07:45 | 12 | 0 | 1 | 2 | 0 | 9 | 0 | 0 | 0 | 0 | -0.077 (GOLD LOWM T3600 Y) | -0.077 (GOLD LOWM T3600 Y) | -0.077 (GOLD LOWM T3600 Y) |
| 17 | 12-20 08:15 | 12 | 0 | 1 | 2 | 0 | 9 | 0 | 0 | 0 | 0 | -0.078 (GOLD LOWM T3600 Y) | -0.078 (GOLD LOWM T3600 Y) | -0.078 (GOLD LOWM T3600 Y) |
| 18 | 12-20 08:46 | 12 | 0 | 1 | 2 | 0 | 9 | 0 | 0 | 0 | 0 | -0.078 (GOLD LOWM T3600 Y) | -0.078 (GOLD LOWM T3600 Y) | -0.078 (GOLD LOWM T3600 Y) |
| 19 | 12-20 09:16 | 12 | 0 | 1 | 2 | 0 | 9 | 0 | 0 | 0 | 0 | -0.078 (GOLD LOWM T3600 Y) | -0.078 (GOLD LOWM T3600 Y) | -0.078 (GOLD LOWM T3600 Y) |
| 20 | 12-20 09:47 | 12 | 0 | 1 | 2 | 0 | 9 | 0 | 0 | 0 | 0 | -0.077 (GOLD LOWM T3600 Y) | -0.077 (GOLD LOWM T3600 Y) | -0.077 (GOLD LOWM T3600 Y) |
| 21 | 12-20 10:17 | 12 | 0 | 1 | 2 | 0 | 9 | 0 | 0 | 0 | 0 | -0.078 (GOLD LOWM T3600 Y) | -0.078 (GOLD LOWM T3600 Y) | -0.078 (GOLD LOWM T3600 Y) |
| 22 | 12-20 10:48 | 12 | 0 | 1 | 2 | 0 | 9 | 0 | 0 | 0 | 0 | -0.078 (GOLD LOWM T3600 Y) | -0.078 (GOLD LOWM T3600 Y) | -0.078 (GOLD LOWM T3600 Y) |
| 23 | 12-20 11:18 | 12 | 0 | 1 | 2 | 0 | 9 | 0 | 0 | 0 | 0 | -0.077 (GOLD LOWM T3600 Y) | -0.077 (GOLD LOWM T3600 Y) | -0.077 (GOLD LOWM T3600 Y) |
| 24 | 12-20 11:48 | 12 | 0 | 1 | 2 | 0 | 9 | 0 | 0 | 0 | 0 | -0.077 (GOLD LOWM T3600 Y) | -0.077 (GOLD LOWM T3600 Y) | -0.077 (GOLD LOWM T3600 Y) |
| 25 | 12-20 12:19 | 11 | 0 | 1 | 2 | 0 | 8 | 0 | 0 | 0 | 0 | -0.078 (GOLD LOWM T3600 Y) | -0.078 (GOLD LOWM T3600 Y) | -0.078 (GOLD LOWM T3600 Y) |
| 26 | 12-20 12:49 | 11 | 0 | 1 | 2 | 0 | 8 | 0 | 0 | 0 | 0 | -0.076 (GOLD LOWM T3600 Y) | -0.076 (GOLD LOWM T3600 Y) | -0.076 (GOLD LOWM T3600 Y) |
| 27 | 12-20 13:19 | 12 | 0 | 1 | 2 | 0 | 9 | 0 | 0 | 0 | 0 | -0.078 (GOLD LOWM T3600 Y) | -0.078 (GOLD LOWM T3600 Y) | -0.078 (GOLD LOWM T3600 Y) |
| 28 | 12-20 13:49 | 12 | 0 | 1 | 2 | 0 | 9 | 0 | 0 | 0 | 0 | -0.081 (GOLD LOWM T3600 Y) | -0.081 (GOLD LOWM T3600 Y) | -0.081 (GOLD LOWM T3600 Y) |
| 29 | 12-20 14:20 | 12 | 0 | 1 | 2 | 0 | 9 | 0 | 0 | 0 | 0 | -0.081 (GOLD LOWM T3600 Y) | -0.081 (GOLD LOWM T3600 Y) | -0.081 (GOLD LOWM T3600 Y) |
| 30 | 12-20 14:50 | 12 | 0 | 1 | 2 | 0 | 9 | 0 | 0 | 0 | 0 | -0.081 (GOLD LOWM T3600 Y) | -0.081 (GOLD LOWM T3600 Y) | -0.081 (GOLD LOWM T3600 Y) |
| 31 | 12-20 15:21 | 12 | 0 | 1 | 2 | 0 | 9 | 0 | 0 | 0 | 0 | -0.083 (GOLD LOWM T3600 Y) | -0.083 (GOLD LOWM T3600 Y) | -0.083 (GOLD LOWM T3600 Y) |
| 32 | 12-20 15:52 | 12 | 0 | 1 | 2 | 0 | 9 | 0 | 0 | 0 | 0 | -0.081 (GOLD LOWM T3600 Y) | -0.081 (GOLD LOWM T3600 Y) | -0.081 (GOLD LOWM T3600 Y) |
| 33 | 12-20 16:23 | 10 | 0 | 1 | 2 | 0 | 7 | 0 | 0 | 0 | 0 | -0.084 (GOLD LOWM T3600 Y) | -0.084 (GOLD LOWM T3600 Y) | -0.084 (GOLD LOWM T3600 Y) |
| 34 | 12-20 16:53 | 10 | 0 | 1 | 2 | 0 | 7 | 0 | 0 | 0 | 0 | -0.084 (GOLD LOWM T3600 Y) | -0.084 (GOLD LOWM T3600 Y) | -0.084 (GOLD LOWM T3600 Y) |
| 35 | 12-20 17:23 | 10 | 0 | 1 | 2 | 0 | 7 | 0 | 0 | 0 | 0 | -0.084 (GOLD LOWM T3600 Y) | -0.084 (GOLD LOWM T3600 Y) | -0.084 (GOLD LOWM T3600 Y) |
| 36 | 12-20 17:55 | 10 | 0 | 1 | 2 | 0 | 7 | 0 | 0 | 0 | 0 | -0.086 (GOLD LOWM T3600 Y) | -0.086 (GOLD LOWM T3600 Y) | -0.086 (GOLD LOWM T3600 Y) |
| 37 | 12-20 18:25 | 10 | 0 | 1 | 2 | 0 | 7 | 0 | 0 | 0 | 0 | -0.086 (GOLD LOWM T3600 Y) | -0.086 (GOLD LOWM T3600 Y) | -0.086 (GOLD LOWM T3600 Y) |
| 38 | 12-20 18:56 | 10 | 0 | 1 | 2 | 0 | 7 | 0 | 0 | 0 | 0 | -0.089 (GOLD LOWM T3600 Y) | -0.089 (GOLD LOWM T3600 Y) | -0.089 (GOLD LOWM T3600 Y) |
| 39 | 12-20 19:26 | 10 | 0 | 1 | 2 | 0 | 7 | 0 | 0 | 0 | 0 | -0.093 (GOLD LOWM T3600 Y) | -0.093 (GOLD LOWM T3600 Y) | -0.093 (GOLD LOWM T3600 Y) |
| 40 | 12-20 19:56 | 10 | 0 | 1 | 2 | 0 | 7 | 0 | 0 | 0 | 0 | -0.094 (GOLD LOWM T3600 Y) | -0.094 (GOLD LOWM T3600 Y) | -0.094 (GOLD LOWM T3600 Y) |
| 41 | 12-20 20:26 | 10 | 0 | 1 | 2 | 0 | 7 | 0 | 0 | 0 | 0 | -0.089 (GOLD LOWM T3600 Y) | -0.089 (GOLD LOWM T3600 Y) | -0.089 (GOLD LOWM T3600 Y) |
| 42 | 12-20 20:57 | 10 | 0 | 1 | 2 | 0 | 7 | 0 | 0 | 0 | 0 | -0.092 (GOLD LOWM T3600 Y) | -0.092 (GOLD LOWM T3600 Y) | -0.092 (GOLD LOWM T3600 Y) |
| 43 | 12-20 21:28 | 10 | 0 | 1 | 2 | 0 | 7 | 0 | 0 | 0 | 0 | -0.086 (GOLD LOWM T3600 Y) | -0.086 (GOLD LOWM T3600 Y) | -0.086 (GOLD LOWM T3600 Y) |
| 44 | 12-20 21:58 | 10 | 0 | 1 | 2 | 0 | 7 | 0 | 0 | 0 | 0 | -0.091 (GOLD LOWM T3600 Y) | -0.091 (GOLD LOWM T3600 Y) | -0.091 (GOLD LOWM T3600 Y) |
| 45 | 12-20 22:29 | 10 | 0 | 1 | 2 | 0 | 7 | 0 | 0 | 0 | 0 | -0.093 (GOLD LOWM T3600 Y) | -0.093 (GOLD LOWM T3600 Y) | -0.093 (GOLD LOWM T3600 Y) |
| 46 | 12-20 22:59 | 10 | 1 | 2 | 7 | 0 | 0 | 0 | 1 | 1 | 0 | 0.822 (NATGAS HIGHM T3.7 Y) | -0.049 (BRENT HIGHM T92 Y) | -0.049 (BRENT HIGHM T92 Y) |
| 47 | 12-20 23:30 | 12 | 1 | 2 | 9 | 0 | 0 | 0 | 1 | 0 | 0 | 0.832 (NATGAS HIGHM T3.7 Y) | -0.040 (SILVER LOWM T41 Y) | -0.040 (SILVER LOWM T41 Y) |
| 48 | 12-21 00:01 | 12 | 1 | 2 | 9 | 0 | 0 | 0 | 1 | 0 | 0 | 0.832 (NATGAS HIGHM T3.7 Y) | -0.037 (BRENT HIGHM T94 Y) | -0.037 (BRENT HIGHM T94 Y) |
| 49 | 12-21 00:32 | 12 | 1 | 2 | 9 | 0 | 0 | 0 | 1 | 0 | 0 | 0.843 (NATGAS HIGHM T3.7 Y) | -0.032 (WTI MIN T57 Y) | -0.032 (WTI MIN T57 Y) |
| 50 | 12-21 01:03 | 12 | 1 | 2 | 9 | 0 | 0 | 0 | 1 | 0 | 0 | 0.832 (NATGAS HIGHM T3.7 Y) | -0.032 (WTI MIN T57 Y) | -0.032 (WTI MIN T57 Y) |
| 51 | 12-21 01:50 | 12 | 1 | 2 | 9 | 0 | 0 | 0 | 1 | 0 | 0 | 0.832 (NATGAS HIGHM T3.7 Y) | -0.023 (BRENT HIGHM T92 Y) | -0.023 (BRENT HIGHM T92 Y) |
| 52 | 12-21 02:20 | 12 | 1 | 2 | 9 | 0 | 0 | 0 | 1 | 0 | 0 | 0.832 (NATGAS HIGHM T3.7 Y) | -0.023 (BRENT HIGHM T92 Y) | -0.023 (BRENT HIGHM T92 Y) |
| 53 | 12-21 02:51 | 12 | 1 | 2 | 9 | 0 | 0 | 0 | 1 | 0 | 0 | 0.832 (NATGAS HIGHM T3.7 Y) | -0.040 (BRENT HIGHM T92 Y) | -0.040 (BRENT HIGHM T92 Y) |
| 54 | 12-21 03:22 | 8 | 1 | 2 | 5 | 0 | 0 | 0 | 1 | 0 | 0 | 0.832 (NATGAS HIGHM T3.7 Y) | -0.074 (WTI HIGHM T98 Y) | -0.056 (NATGAS HIGHM T3.7 Y) |
| 55 | 12-21 03:53 | 7 | 1 | 1 | 5 | 0 | 0 | 0 | 1 | 0 | 0 | 0.832 (NATGAS HIGHM T3.7 Y) | -0.064 (WTI HIGHM T88 Y) | -0.059 (NATGAS HIGHM T3.7 Y) |
| 56 | 12-21 04:24 | 4 | 0 | 0 | 4 | 0 | 0 | 0 | 0 | 0 | 0 | -0.055 (BRENT HIGHM T92 Y) | -0.055 (BRENT HIGHM T92 Y) | -0.055 (BRENT HIGHM T92 Y) |
| 57 | 12-21 04:54 | 5 | 0 | 1 | 4 | 0 | 0 | 0 | 0 | 0 | 1 | -0.043 (BRENT HIGHM T92 Y) | -0.043 (BRENT HIGHM T92 Y) | 0.091 (BRENT HIGHM T90 Y) |
| 58 | 12-21 05:24 | 7 | 0 | 1 | 6 | 0 | 0 | 0 | 0 | 0 | 1 | -0.045 (BRENT HIGHM T92 Y) | -0.045 (BRENT HIGHM T92 Y) | 0.098 (BRENT HIGHM T90 Y) |
| 59 | 12-21 05:55 | 6 | 0 | 1 | 5 | 0 | 0 | 0 | 0 | 0 | 1 | -0.064 (WTI HIGHM T98 Y) | -0.064 (WTI HIGHM T98 Y) | 0.053 (BRENT HIGHM T90 Y) |
| 60 | 12-21 06:25 | 6 | 0 | 1 | 5 | 0 | 0 | 0 | 0 | 0 | 0 | -0.064 (WTI HIGHM T98 Y) | -0.064 (WTI HIGHM T98 Y) | 0.017 (BRENT HIGHM T90 Y) |
| 61 | 12-21 06:57 | 6 | 0 | 1 | 5 | 0 | 0 | 0 | 0 | 0 | 0 | -0.064 (WTI HIGHM T98 Y) | -0.064 (WTI HIGHM T98 Y) | -0.006 (BRENT HIGHM T90 Y) |
| 62 | 12-21 07:26 | 6 | 0 | 1 | 5 | 0 | 0 | 0 | 0 | 0 | 0 | -0.141 (GOLD HIGHM T3900 N) | -0.141 (GOLD HIGHM T3900 N) | -0.011 (BRENT HIGHM T90 Y) |
| 63 | 12-21 07:57 | 6 | 0 | 1 | 5 | 0 | 0 | 0 | 0 | 0 | 0 | -0.138 (GOLD HIGHM T3900 N) | -0.138 (GOLD HIGHM T3900 N) | -0.020 (BRENT HIGHM T90 Y) |
| 64 | 12-21 08:28 | 6 | 0 | 1 | 5 | 0 | 0 | 0 | 0 | 0 | 0 | -0.136 (GOLD HIGHM T3900 N) | -0.136 (GOLD HIGHM T3900 N) | -0.046 (BRENT HIGHM T90 Y) |
| 65 | 12-21 08:59 | 6 | 0 | 1 | 5 | 0 | 0 | 0 | 0 | 0 | 0 | -0.143 (GOLD HIGHM T3900 N) | -0.143 (GOLD HIGHM T3900 N) | -0.066 (BRENT HIGHM T90 Y) |
| 66 | 12-21 09:30 | 6 | 0 | 1 | 5 | 0 | 0 | 0 | 0 | 0 | 0 | -0.139 (GOLD HIGHM T3900 N) | -0.139 (GOLD HIGHM T3900 N) | -0.019 (BRENT HIGHM T90 Y) |
| 67 | 12-21 10:00 | 6 | 0 | 1 | 5 | 0 | 0 | 0 | 0 | 0 | 0 | -0.131 (GOLD HIGHM T3900 N) | -0.131 (GOLD HIGHM T3900 N) | -0.028 (BRENT HIGHM T90 Y) |
| 68 | 12-21 10:31 | 7 | 0 | 1 | 6 | 0 | 0 | 0 | 0 | 0 | 0 | -0.121 (GOLD HIGHM T3900 N) | -0.121 (GOLD HIGHM T3900 N) | -0.007 (BRENT HIGHM T90 Y) |
| 69 | 12-21 11:02 | 7 | 0 | 1 | 6 | 0 | 0 | 0 | 0 | 0 | 0 | -0.053 (WTI HIGHM T98 Y) | -0.053 (WTI HIGHM T98 Y) | 0.045 (BRENT HIGHM T90 Y) |
| 70 | 12-21 11:32 | 8 | 0 | 1 | 7 | 0 | 0 | 0 | 0 | 0 | 1 | -0.064 (WTI HIGHM T98 Y) | -0.064 (WTI HIGHM T98 Y) | 0.052 (BRENT HIGHM T90 Y) |
| 71 | 12-21 12:03 | 8 | 0 | 1 | 7 | 0 | 0 | 0 | 0 | 0 | 0 | -0.064 (WTI HIGHM T98 Y) | -0.064 (WTI HIGHM T98 Y) | 0.039 (BRENT HIGHM T90 Y) |
| 72 | 12-21 12:34 | 8 | 0 | 1 | 7 | 0 | 0 | 0 | 0 | 0 | 0 | -0.064 (WTI HIGHM T98 Y) | -0.064 (WTI HIGHM T98 Y) | 0.049 (BRENT HIGHM T90 Y) |
| 73 | 12-21 13:05 | 8 | 0 | 1 | 7 | 0 | 0 | 0 | 0 | 0 | 1 | -0.064 (WTI HIGHM T98 Y) | -0.064 (WTI HIGHM T98 Y) | 0.084 (BRENT HIGHM T90 Y) |
| 74 | 12-21 13:35 | 9 | 0 | 1 | 8 | 0 | 0 | 0 | 0 | 0 | 1 | -0.056 (WTI HIGHM T88 Y) | -0.056 (WTI HIGHM T88 Y) | 0.092 (BRENT HIGHM T90 Y) |
| 75 | 12-21 14:05 | 9 | 0 | 1 | 8 | 0 | 0 | 0 | 0 | 0 | 1 | -0.032 (GOLD LOWM T3600 Y) | -0.032 (GOLD LOWM T3600 Y) | 0.099 (BRENT HIGHM T90 Y) |
| 76 | 12-21 14:36 | 9 | 0 | 1 | 8 | 0 | 0 | 0 | 0 | 0 | 1 | -0.045 (GOLD LOWM T3600 Y) | -0.045 (GOLD LOWM T3600 Y) | 0.107 (BRENT HIGHM T90 Y) |
| 77 | 12-21 15:07 | 10 | 0 | 2 | 8 | 0 | 0 | 0 | 0 | 0 | 1 | -0.036 (GOLD LOWM T3600 Y) | -0.036 (GOLD LOWM T3600 Y) | 0.114 (BRENT HIGHM T90 Y) |
| 78 | 12-21 15:37 | 11 | 0 | 2 | 9 | 0 | 0 | 0 | 0 | 0 | 1 | -0.033 (GOLD LOWM T3600 Y) | -0.033 (GOLD LOWM T3600 Y) | 0.094 (BRENT HIGHM T90 Y) |
| 79 | 12-21 16:08 | 12 | 1 | 2 | 9 | 0 | 0 | 0 | 0 | 0 | 1 | -0.055 (BRENT LOWM T80 N) | -0.055 (BRENT LOWM T80 N) | 0.052 (BRENT HIGHM T90 Y) |
| 80 | 12-21 16:39 | 12 | 1 | 2 | 9 | 0 | 0 | 0 | 0 | 0 | 0 | -0.050 (BRENT LOWM T80 N) | -0.050 (BRENT LOWM T80 N) | 0.020 (BRENT HIGHM T90 Y) |
| 81 | 12-21 17:10 | 12 | 1 | 2 | 9 | 0 | 0 | 0 | 0 | 0 | 0 | -0.036 (GOLD LOWM T3600 Y) | -0.036 (GOLD LOWM T3600 Y) | 0.005 (BRENT HIGHM T90 Y) |
| 82 | 12-21 17:40 | 12 | 1 | 2 | 9 | 0 | 0 | 0 | 0 | 0 | 0 | -0.054 (GOLD LOWM T3600 Y) | -0.054 (GOLD LOWM T3600 Y) | 0.031 (BRENT HIGHM T90 Y) |
| 83 | 12-21 18:11 | 12 | 1 | 2 | 9 | 0 | 0 | 0 | 0 | 0 | 0 | -0.026 (GOLD LOWM T3600 Y) | -0.026 (GOLD LOWM T3600 Y) | 0.047 (BRENT HIGHM T90 Y) |
| 84 | 12-21 18:42 | 12 | 1 | 2 | 9 | 0 | 0 | 0 | 0 | 0 | 1 | -0.047 (BRENT LOWM T80 N) | -0.047 (BRENT LOWM T80 N) | 0.076 (BRENT HIGHM T90 Y) |
| 85 | 12-21 19:12 | 14 | 1 | 2 | 11 | 0 | 0 | 0 | 0 | 0 | 1 | -0.045 (GOLD LOWM T3600 Y) | -0.045 (GOLD LOWM T3600 Y) | 0.073 (BRENT HIGHM T90 Y) |
| 86 | 12-21 19:43 | 14 | 1 | 2 | 11 | 0 | 0 | 0 | 0 | 0 | 1 | -0.033 (GOLD LOWM T3600 Y) | -0.033 (GOLD LOWM T3600 Y) | 0.082 (BRENT HIGHM T90 Y) |
| 87 | 12-21 20:14 | 14 | 1 | 3 | 10 | 0 | 0 | 0 | 0 | 0 | 1 | -0.039 (BRENT LOWM T80 N) | -0.039 (BRENT LOWM T80 N) | 0.098 (BRENT HIGHM T90 Y) |
| 88 | 12-21 20:44 | 14 | 1 | 3 | 10 | 0 | 0 | 0 | 0 | 0 | 1 | -0.037 (BRENT LOWM T80 N) | -0.037 (BRENT LOWM T80 N) | 0.086 (BRENT HIGHM T90 Y) |
| 89 | 12-21 21:16 | 14 | 1 | 3 | 10 | 0 | 0 | 0 | 0 | 0 | 1 | -0.034 (BRENT LOWM T80 N) | -0.034 (BRENT LOWM T80 N) | 0.108 (BRENT HIGHM T90 Y) |
| 90 | 12-21 21:47 | 14 | 1 | 3 | 10 | 0 | 0 | 0 | 0 | 0 | 1 | -0.029 (BRENT LOWM T80 N) | -0.029 (BRENT LOWM T80 N) | 0.119 (BRENT HIGHM T90 Y) |
| 91 | 12-21 22:17 | 14 | 1 | 2 | 2 | 0 | 9 | 0 | 0 | 0 | 0 | -0.124 (GOLD HIGHM T3900 N) | -0.124 (GOLD HIGHM T3900 N) | -0.041 (GOLD LOWM T3600 Y) |
| 92 | 12-21 22:49 | 14 | 1 | 2 | 2 | 0 | 9 | 0 | 0 | 0 | 0 | -0.116 (GOLD HIGHM T3900 N) | -0.116 (GOLD HIGHM T3900 N) | -0.049 (GOLD LOWM T3600 Y) |
| 93 | 12-21 23:20 | 14 | 1 | 3 | 10 | 0 | 0 | 0 | 0 | 0 | 1 | -0.035 (BRENT LOWM T80 N) | -0.035 (BRENT LOWM T80 N) | 0.112 (BRENT HIGHM T90 Y) |
| 94 | 12-21 23:50 | 14 | 1 | 3 | 10 | 0 | 0 | 0 | 0 | 0 | 1 | -0.034 (BRENT LOWM T80 N) | -0.034 (BRENT LOWM T80 N) | 0.092 (BRENT HIGHM T90 Y) |
| 95 | 12-22 00:21 | 14 | 1 | 3 | 10 | 0 | 0 | 0 | 0 | 0 | 1 | -0.043 (BRENT LOWM T80 N) | -0.043 (BRENT LOWM T80 N) | 0.101 (BRENT HIGHM T90 Y) |
| 96 | 12-22 00:52 | 13 | 1 | 3 | 9 | 0 | 0 | 0 | 0 | 0 | 1 | -0.042 (BRENT LOWM T80 N) | -0.042 (BRENT LOWM T80 N) | 0.101 (BRENT HIGHM T90 Y) |
| 97 | 12-22 01:23 | 14 | 1 | 3 | 10 | 0 | 0 | 0 | 0 | 0 | 1 | -0.044 (BRENT LOWM T80 N) | -0.044 (BRENT LOWM T80 N) | 0.090 (BRENT HIGHM T90 Y) |
| sum | | 1023 | 29 | 136 | 475 | 0 | 383 | 0 | 10 | 1 | 23 | | | |

## T4 M1 vs M3 class counts summed over all frames (monthly rungs, isolated)

| variant | hit | ambiguous | clear | unparseable | not evaluated | other none |
|---|---|---|---|---|---|---|
| m1 | 0 | 0 | 640 | 0 | 383 | 0 |
| m3 | 29 | 136 | 475 | 0 | 383 | 0 |
| m3_buf3 | 19 | 419 | 202 | 0 | 383 | 0 |

## T5 every monthly rung in the acceptance frame 12-21 23:20Z: M1 vs M3 (isolated)

| rung | perp now | quote yb/ya | M1 class | M1 P(YES) | M3 class | M3 wide | M3 strict | M3 P(YES) | M3 best edge |
|---|---|---|---|---|---|---|---|---|---|
| BRENT HIGHM T90 | 89.320 | 0.65/0.74 | clear | 0.865-0.909 | ambiguous | 90.510 | 90.010 | - | - |
| BRENT LOWM T80 | 89.320 | 0.10/0.19 | clear | 0.021-0.128 | clear | 82.240 | 82.240 | 0.021-0.128 | -0.035 |
| GOLD HIGHM T3850 | 3627.700 | 0.17/0.27 | clear | 0.116-0.290 | ambiguous | 3851.500 | 3824.700 | - | - |
| GOLD HIGHM T3900 | 3627.700 | 0.08/0.18 | clear | 0.056-0.199 | clear | 3851.500 | 3824.700 | 0.056-0.199 | -0.125 |
| GOLD LOWM T3600 | 3627.700 | 0.80/0.89 | clear | 0.840-0.894 | ambiguous | 3614.200 | 3614.200 | - | - |
| GOLD LOWM T3750 | 3627.700 | 0.79/- | clear | 1.000-1.000 | hit | 3614.200 | 3614.200 | 0.970-1.000 | - |
| NATGAS LOWM T2.8 | 3.230 | 0.15/0.25 | clear | 0.090-0.267 | clear | 3.131 | 3.131 | 0.090-0.267 | -0.126 |
| WTI HIGHM T84 | 81.740 | 0.04/0.45 | clear | 0.560-0.694 | clear | 82.620 | 82.230 | 0.560-0.694 | - |
| WTI HIGHM T86 | 81.740 | 0.03/0.37 | clear | 0.283-0.468 | clear | 82.620 | 82.230 | 0.283-0.468 | - |
| WTI HIGHM T88 | 81.740 | 0.01/0.16 | clear | 0.120-0.295 | clear | 82.620 | 82.230 | 0.120-0.295 | -0.049 |
| WTI HIGHM T98 | 81.740 | 0.01/0.05 | clear | 0.000-0.011 | clear | 82.620 | 82.230 | 0.000-0.011 | -0.053 |
| WTI HIGHM T102 | 81.740 | -/0.03 | clear | 0.000-0.002 | clear | 82.620 | 82.230 | 0.000-0.002 | - |
| WTI LOWM T72 | 81.740 | -/0.07 | clear | 0.009-0.084 | clear | 75.390 | 75.390 | 0.009-0.084 | - |
| WTI LOWM T74 | 81.740 | -/0.10 | clear | 0.041-0.177 | clear | 75.390 | 75.390 | 0.041-0.177 | - |

## T6 every M3 order (isolated and sequential)

| mode | frame | rung | side | qty | limit | fair P(YES) | tag |
|---|---|---|---|---|---|---|---|
| seq | 12-20 22:59 | NATGAS HIGHM T3.7 | Y | 269 | 0.14 | 0.985 | reflect Y edge 0.821 |
| iso | 12-20 22:59 | NATGAS HIGHM T3.7 | Y | 269 | 0.14 | 0.985 | reflect Y edge 0.821 |
| iso | 12-20 23:30 | NATGAS HIGHM T3.7 | Y | 289 | 0.13 | 0.985 | reflect Y edge 0.832 |
| iso | 12-21 00:01 | NATGAS HIGHM T3.7 | Y | 289 | 0.13 | 0.985 | reflect Y edge 0.832 |
| iso | 12-21 00:32 | NATGAS HIGHM T3.7 | Y | 313 | 0.12 | 0.985 | reflect Y edge 0.843 |
| iso | 12-21 01:03 | NATGAS HIGHM T3.7 | Y | 289 | 0.13 | 0.985 | reflect Y edge 0.832 |
| iso | 12-21 01:50 | NATGAS HIGHM T3.7 | Y | 289 | 0.13 | 0.985 | reflect Y edge 0.832 |
| iso | 12-21 02:20 | NATGAS HIGHM T3.7 | Y | 289 | 0.13 | 0.985 | reflect Y edge 0.832 |
| iso | 12-21 02:51 | NATGAS HIGHM T3.7 | Y | 289 | 0.13 | 0.985 | reflect Y edge 0.832 |
| iso | 12-21 03:22 | NATGAS HIGHM T3.7 | Y | 289 | 0.13 | 0.985 | reflect Y edge 0.832 |
| iso | 12-21 03:53 | NATGAS HIGHM T3.7 | Y | 289 | 0.13 | 0.985 | reflect Y edge 0.832 |

## T7 rungs in 'hit' mode, per frame (isolated M3): extreme vs barrier, quote

| frame | rung | kind | barrier | strict extreme | beyond barrier % | yes bid/ask | P(YES) | edge (YES) |
|---|---|---|---|---|---|---|---|---|
| 12-20 22:59 | NATGAS HIGHM T3.7 (10 frames) | hi | 3.7 | 3.798 | 2.65 | 0.05/0.14 | 0.97-1.00 | 0.822 |
| 12-21 03:53 | NATGAS HIGHM T3.7 (10 frames) | hi | 3.7 | 3.798 | 2.65 | 0.03/0.13 | 0.97-1.00 | 0.832 |
| 12-21 16:08 | GOLD LOWM T3750 (19 frames) | lo | 3750 | 3618.300 | 3.51 | 0.95/- | 0.97-1.00 | - |
| 12-22 01:23 | GOLD LOWM T3750 (19 frames) | lo | 3750 | 3608.300 | 3.78 | 0.95/- | 0.97-1.00 | - |

## T8 memory coverage: first day in the per-day extremes memory at the first frame and at the acceptance frame

| variant | frame | first day in memory | days in memory |
|---|---|---|---|
| m1 (iso) | 12-19 23:36 | 12-19 | 1 |
| m1 (iso) | 12-21 23:20 | 12-19 | 3 |
| m1 (seq) | 12-21 23:20 | 12-19 | 3 |
| m3 (iso) | 12-19 23:36 | 11-22 | 28 |
| m3 (iso) | 12-21 23:20 | 11-22 | 30 |
| m3 (seq) | 12-21 23:20 | 11-22 | 30 |
