# MACRO-008 shared-date shadow log (no orders, read-only)

> **MECHANICS TEST ONLY -- NOT an identity.** `--pair-dates` pairs DIFFERENT settlement dates (26DEC10:26DEC14,26DEC11:26DEC14). Gaps below are a forecast spread between two dates, not a mispricing; the kill-test verdicts below are meaningless and are printed only to exercise the code.

Snapshot days: 2026-12-09, 2026-12-10, 2026-12-11 | snapshots loaded: 117 (12-09 01:36Z .. 12-11 12:35Z)
Cadence: median 30.5 min between snapshots (min 29.7, max 31.7).

## Listings found (exact series match)

| event | snapshots present | first seen | last seen | earliest market open | strikes seen (min-max, n) | close |
|---|---|---|---|---|---|---|
| KXAAAGASD-26DEC10 | 31 | 12-09 13:21Z | 12-10 04:37Z | 12-09 13:00Z | 3.450-3.500, 10 | 12-10 04:59Z |
| KXAAAGASD-26DEC11 | 31 | 12-10 13:16Z | 12-11 04:30Z | 12-10 13:00Z | 3.440-3.465, 6 | 12-11 04:59Z |
| KXAAAGASD-26DEC14 | 0 | - | - | - | - | - |
| KXAAAGASW-26DEC10 | 0 | - | - | - | - | - |
| KXAAAGASW-26DEC11 | 0 | - | - | - | - | - |
| KXAAAGASW-26DEC14 | 117 | 12-09 01:36Z | 12-11 12:35Z | 12-07 13:00Z | 3.220-3.600, 20 | 12-14 04:59Z |
| KXAAAGASM-26DEC10 | 0 | - | - | - | - | - |
| KXAAAGASM-26DEC11 | 0 | - | - | - | - | - |
| KXAAAGASM-26DEC14 | 0 | - | - | - | - | - |

## Pair log: KXAAAGASD-26DEC10 vs KXAAAGASW-26DEC14  (NOT an identity, mechanics test only)

Daily listing (earliest market open in snaps): 12-09 13:00Z | close 12-10 04:59Z | episode window ends 12-10 01:59Z (close - 3 h)
Identical strikes present together in >= 1 snapshot: 3 (3.460, 3.480, 3.500); two-sided rows: 21
Rules date check (data/meta/rules.json): 3.460: rules missing (daily absent, twin ok); 3.480: rules missing (daily absent, twin ok); 3.500: rules missing (daily absent, twin ok)

| snapshot | min to close | strike | daily mid | twin mid | gap (t-d) | d spread | t spread | d yb/ya | t yb/ya | d dvol prev | t dvol prev | d dvol next | t dvol next | in window | qualifies |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 12-09 13:21Z | 938 | 3.460 | 92.0 | 26.5 | -65.5 | 6.0 | 1.0 | 89.0/95.0 | 26.0/27.0 | - | 100 | 16,215 | 0 | Y |  |
| 12-09 13:21Z | 938 | 3.480 | 5.0 | 6.5 | 1.5 | 2.0 | 1.0 | 4.0/6.0 | 6.0/7.0 | - | 100 | 7,124 | 3,033 | Y |  |
| 12-09 13:51Z | 908 | 3.460 | 87.5 | 26.5 | -61.0 | 7.0 | 1.0 | 84.0/91.0 | 26.0/27.0 | 16,215 | 0 | 16,869 | 125 | Y |  |
| 12-09 13:51Z | 908 | 3.480 | 7.5 | 8.5 | 1.0 | 1.0 | 1.0 | 7.0/8.0 | 8.0/9.0 | 7,124 | 3,033 | 1,035 | 0 | Y |  |
| 12-09 14:22Z | 877 | 3.460 | 92.5 | 28.5 | -64.0 | 1.0 | 1.0 | 92.0/93.0 | 28.0/29.0 | 16,869 | 125 | 10,958 | 851 | Y | Y |
| 12-09 14:22Z | 877 | 3.480 | 7.0 | 8.5 | 1.5 | 2.0 | 1.0 | 6.0/8.0 | 8.0/9.0 | 1,035 | 0 | 8,233 | 455 | Y |  |
| 12-09 14:52Z | 846 | 3.460 | 91.0 | 26.5 | -64.5 | 6.0 | 1.0 | 88.0/94.0 | 26.0/27.0 | 10,958 | 851 | 10,999 | 0 | Y |  |
| 12-09 14:52Z | 846 | 3.480 | 5.5 | 8.5 | 3.0 | 1.0 | 1.0 | 5.0/6.0 | 8.0/9.0 | 8,233 | 455 | 400 | 9 | Y | Y |
| 12-09 15:23Z | 816 | 3.460 | 93.5 | 26.5 | -67.0 | 1.0 | 1.0 | 93.0/94.0 | 26.0/27.0 | 10,999 | 0 | 14,215 | 0 | Y | Y |
| 12-09 15:23Z | 816 | 3.480 | 5.0 | 8.5 | 3.5 | 2.0 | 1.0 | 4.0/6.0 | 8.0/9.0 | 400 | 9 | 4,319 | 56 | Y | Y |
| 12-09 15:53Z | 785 | 3.460 | 91.5 | 26.5 | -65.0 | 1.0 | 1.0 | 91.0/92.0 | 26.0/27.0 | 14,215 | 0 | 2,157 | 1,000 | Y | Y |
| 12-09 15:53Z | 785 | 3.480 | 3.5 | 8.5 | 5.0 | 1.0 | 1.0 | 3.0/4.0 | 8.0/9.0 | 4,319 | 56 | 17,759 | 100 | Y | Y |
| 12-09 16:24Z | 754 | 3.460 | 95.5 | 26.5 | -69.0 | 1.0 | 1.0 | 95.0/96.0 | 26.0/27.0 | 2,157 | 1,000 | 27,644 | 180 | Y | Y |
| 12-09 16:55Z | 724 | 3.460 | 80.0 | 28.5 | -51.5 | 4.0 | 1.0 | 78.0/82.0 | 28.0/29.0 | 27,644 | 180 | 13,215 | 5,171 | Y |  |
| 12-09 17:25Z | 693 | 3.460 | 81.5 | 22.0 | -59.5 | 1.0 | 2.0 | 81.0/82.0 | 21.0/23.0 | 13,215 | 5,171 | 23,673 | 38 | Y | Y |
| 12-09 17:55Z | 663 | 3.460 | 84.5 | 22.0 | -62.5 | 7.0 | 2.0 | 81.0/88.0 | 21.0/23.0 | 23,673 | 38 | 13,949 | 500 | Y |  |
| 12-09 18:26Z | 633 | 3.460 | 90.0 | 22.0 | -68.0 | 4.0 | 2.0 | 88.0/92.0 | 21.0/23.0 | 13,949 | 500 | 10,621 | 0 | Y |  |
| 12-09 18:56Z | 603 | 3.460 | 97.5 | 26.5 | -71.0 | 1.0 | 3.0 | 97.0/98.0 | 25.0/28.0 | 10,621 | 0 | 6,125 | 0 | Y | Y |
| 12-09 19:27Z | 572 | 3.460 | 98.5 | 28.0 | -70.5 | 1.0 | 2.0 | 98.0/99.0 | 27.0/29.0 | 6,125 | 0 | 2,394 | 222 | Y | Y |
| 12-09 23:00Z | 358 | 3.460 | 98.5 | 21.5 | -77.0 | 1.0 | 3.0 | 98.0/99.0 | 20.0/23.0 | 589 | 0 | 389 | 58 | Y | Y |
| 12-09 23:31Z | 327 | 3.460 | 98.5 | 21.0 | -77.5 | 1.0 | 2.0 | 98.0/99.0 | 20.0/22.0 | 389 | 58 | 3,018 | 6,358 | Y | Y |

## Pair log: KXAAAGASD-26DEC11 vs KXAAAGASW-26DEC14  (NOT an identity, mechanics test only)

Daily listing (earliest market open in snaps): 12-10 13:00Z | close 12-11 04:59Z | episode window ends 12-11 01:59Z (close - 3 h)
Identical strikes present together in >= 1 snapshot: 2 (3.440, 3.460); two-sided rows: 12
Rules date check (data/meta/rules.json): 3.440: rules missing (daily absent, twin ok); 3.460: rules missing (daily absent, twin ok)

| snapshot | min to close | strike | daily mid | twin mid | gap (t-d) | d spread | t spread | d yb/ya | t yb/ya | d dvol prev | t dvol prev | d dvol next | t dvol next | in window | qualifies |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 12-10 13:16Z | 942 | 3.460 | 14.5 | 3.5 | -11.0 | 3.0 | 1.0 | 13.0/16.0 | 3.0/4.0 | - | 0 | 4,706 | 9,300 | Y |  |
| 12-10 14:17Z | 881 | 3.460 | 3.5 | 1.5 | -2.0 | 1.0 | 1.0 | 3.0/4.0 | 1.0/2.0 | 4,292 | 60 | 6,828 | 20 | Y | loose |
| 12-10 14:48Z | 851 | 3.460 | 11.0 | 1.5 | -9.5 | 6.0 | 1.0 | 8.0/14.0 | 1.0/2.0 | 6,828 | 20 | 1,205 | 2,984 | Y |  |
| 12-10 16:20Z | 759 | 3.460 | 11.0 | 1.5 | -9.5 | 4.0 | 1.0 | 9.0/13.0 | 1.0/2.0 | 8,464 | 1,000 | 2,265 | 6,279 | Y |  |
| 12-10 16:50Z | 729 | 3.460 | 11.5 | 1.5 | -10.0 | 3.0 | 1.0 | 10.0/13.0 | 1.0/2.0 | 2,265 | 6,279 | 4,132 | 4,336 | Y |  |
| 12-10 17:20Z | 698 | 3.460 | 9.5 | 1.5 | -8.0 | 3.0 | 1.0 | 8.0/11.0 | 1.0/2.0 | 4,132 | 4,336 | 4,116 | 200 | Y |  |
| 12-10 17:51Z | 668 | 3.460 | 8.5 | 1.5 | -7.0 | 1.0 | 1.0 | 8.0/9.0 | 1.0/2.0 | 4,116 | 200 | 697 | 101 | Y | Y |
| 12-10 18:21Z | 637 | 3.460 | 8.5 | 1.5 | -7.0 | 1.0 | 1.0 | 8.0/9.0 | 1.0/2.0 | 697 | 101 | 10,565 | 0 | Y | Y |
| 12-10 18:52Z | 606 | 3.460 | 2.5 | 1.5 | -1.0 | 1.0 | 1.0 | 2.0/3.0 | 1.0/2.0 | 10,565 | 0 | 65 | 772 | Y |  |
| 12-10 19:23Z | 576 | 3.460 | 2.5 | 1.5 | -1.0 | 1.0 | 1.0 | 2.0/3.0 | 1.0/2.0 | 65 | 772 | 11,066 | 0 | Y |  |
| 12-10 20:24Z | 515 | 3.460 | 1.5 | 1.5 | 0.0 | 1.0 | 1.0 | 1.0/2.0 | 1.0/2.0 | 5,058 | 981 | 0 | 0 | Y |  |
| 12-10 20:54Z | 485 | 3.460 | 1.5 | 1.5 | 0.0 | 1.0 | 1.0 | 1.0/2.0 | 1.0/2.0 | 0 | 0 | 3,205 | 2,327 | Y |  |

## Kill tests (MACRO-008, pre-declared)  -- MECHANICS TEST, verdicts meaningless

- Qualifying snapshots (strict touch): 14; loose (mid gap + daily spread only): 15.
  - episode KXAAAGASD-26DEC10 vs KXAAAGASW-26DEC14 K=3.460: 12-09 15:23Z..12-09 16:24Z, 3 snaps, gaps -67.0, -65.0, -69.0c
  - episode KXAAAGASD-26DEC10 vs KXAAAGASW-26DEC14 K=3.460: 12-09 18:56Z..12-09 19:27Z, 2 snaps, gaps -71.0, -70.5c
  - episode KXAAAGASD-26DEC10 vs KXAAAGASW-26DEC14 K=3.460: 12-09 23:00Z..12-09 23:31Z, 2 snaps, gaps -77.0, -77.5c
  - episode KXAAAGASD-26DEC10 vs KXAAAGASW-26DEC14 K=3.480: 12-09 14:52Z..12-09 15:53Z, 3 snaps, gaps 3.0, 3.5, 5.0c
  - episode KXAAAGASD-26DEC11 vs KXAAAGASW-26DEC14 K=3.460: 12-10 17:51Z..12-10 18:21Z, 2 snaps, gaps -7.0, -7.0c
- **T1 episodes >= 4: PASS** (5 episodes; MACRO-008 counts over 4 shared dates Dec 14/21/28/31 -- a single date with < 4 is not yet a final FAIL).
- **T2 flow: PASS** (twin dvol next 30 min zero in 2/12 episode snapshots; 0 unknown; episodes with any twin flow: 5/5).
- **T3 anchor: PASS** (median 30-min |d daily mid| near-money = 5.5c, n=70; median episode |gap| = 66.0c, n=12).
- Hard kill (pair settles differently): not in snapshots; check each pair's result with public get_market after settlement.

## P5-03 cross-check (weekly own level vs daily-implied)  (NOT an identity, mechanics test only)

Window: final 18 h and >= 10 min before the DAILY close (mechanics mode). Fee and edges per contract at C=60; "P5-03 takes" uses its own filter (cost_per on a 100-lot, min_edge 2c, 3c<=px<=97c, size>0). Snapshot ladders hold only vol24>0 strikes, so the live bot may see more strikes (level can differ).

| snapshot | h left | band | weekly level | strike | side | ask | size | fee60 | P5-03 fair | daily P(>K) | how | edge vs 0.99/0.01 | edge vs daily | P5-03 takes |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 12-09 11:18Z | 17.7 | 3.0 | 3.4337 | 3.220 | Y | - | 0 | - | 99.0 | - | no daily listing in snapshot | - | - |  |
| 12-09 11:18Z | 17.7 | 3.0 | 3.4337 | 3.260 | Y | - | 0 | - | 99.0 | - | no daily listing in snapshot | - | - |  |
| 12-09 11:18Z | 17.7 | 3.0 | 3.4337 | 3.320 | Y | - | 0 | - | 99.0 | - | no daily listing in snapshot | - | - |  |
| 12-09 11:18Z | 17.7 | 3.0 | 3.4337 | 3.340 | Y | - | 0 | - | 99.0 | - | no daily listing in snapshot | - | - |  |
| 12-09 11:18Z | 17.7 | 3.0 | 3.4337 | 3.360 | Y | - | 0 | - | 99.0 | - | no daily listing in snapshot | - | - |  |
| 12-09 11:18Z | 17.7 | 3.0 | 3.4337 | 3.380 | Y | 99.0 | 3,017 | 0.1 | 99.0 | - | no daily listing in snapshot | -0.1 | - |  |
| 12-09 11:18Z | 17.7 | 3.0 | 3.4337 | 3.400 | Y | 97.0 | 3,008 | 0.2 | 99.0 | - | no daily listing in snapshot | 1.8 | - |  |
| 12-09 11:18Z | 17.7 | 3.0 | 3.4337 | 3.480 | N | 95.0 | 2,000 | 0.3 | 1.0 | - | no daily listing in snapshot | 3.7 | - | YES |
| 12-09 11:18Z | 17.7 | 3.0 | 3.4337 | 3.500 | N | 99.0 | 4,908 | 0.1 | 1.0 | - | no daily listing in snapshot | -0.1 | - |  |
| 12-09 11:18Z | 17.7 | 3.0 | 3.4337 | 3.520 | N | - | 0 | - | 1.0 | - | no daily listing in snapshot | - | - |  |
| 12-09 11:18Z | 17.7 | 6.0 | 3.4337 | 3.220 | Y | - | 0 | - | 99.0 | - | no daily listing in snapshot | - | - |  |
| 12-09 11:18Z | 17.7 | 6.0 | 3.4337 | 3.260 | Y | - | 0 | - | 99.0 | - | no daily listing in snapshot | - | - |  |
| 12-09 11:18Z | 17.7 | 6.0 | 3.4337 | 3.320 | Y | - | 0 | - | 99.0 | - | no daily listing in snapshot | - | - |  |
| 12-09 11:18Z | 17.7 | 6.0 | 3.4337 | 3.340 | Y | - | 0 | - | 99.0 | - | no daily listing in snapshot | - | - |  |
| 12-09 11:18Z | 17.7 | 6.0 | 3.4337 | 3.360 | Y | - | 0 | - | 99.0 | - | no daily listing in snapshot | - | - |  |
| 12-09 11:18Z | 17.7 | 6.0 | 3.4337 | 3.500 | N | 99.0 | 4,908 | 0.1 | 1.0 | - | no daily listing in snapshot | -0.1 | - |  |
| 12-09 11:18Z | 17.7 | 6.0 | 3.4337 | 3.520 | N | - | 0 | - | 1.0 | - | no daily listing in snapshot | - | - |  |
| 12-09 11:48Z | 17.2 | 3.0 | 3.4341 | 3.220 | Y | - | 0 | - | 99.0 | - | no daily listing in snapshot | - | - |  |
| 12-09 11:48Z | 17.2 | 3.0 | 3.4341 | 3.260 | Y | - | 0 | - | 99.0 | - | no daily listing in snapshot | - | - |  |
| 12-09 11:48Z | 17.2 | 3.0 | 3.4341 | 3.320 | Y | - | 0 | - | 99.0 | - | no daily listing in snapshot | - | - |  |
| 12-09 11:48Z | 17.2 | 3.0 | 3.4341 | 3.340 | Y | - | 0 | - | 99.0 | - | no daily listing in snapshot | - | - |  |
| 12-09 11:48Z | 17.2 | 3.0 | 3.4341 | 3.360 | Y | - | 0 | - | 99.0 | - | no daily listing in snapshot | - | - |  |
| 12-09 11:48Z | 17.2 | 3.0 | 3.4341 | 3.380 | Y | 99.0 | 3,017 | 0.1 | 99.0 | - | no daily listing in snapshot | -0.1 | - |  |
| 12-09 11:48Z | 17.2 | 3.0 | 3.4341 | 3.400 | Y | 97.0 | 3,008 | 0.2 | 99.0 | - | no daily listing in snapshot | 1.8 | - |  |
| 12-09 11:48Z | 17.2 | 3.0 | 3.4341 | 3.480 | N | 95.0 | 2,000 | 0.3 | 1.0 | - | no daily listing in snapshot | 3.7 | - | YES |
| 12-09 11:48Z | 17.2 | 3.0 | 3.4341 | 3.500 | N | 99.0 | 4,908 | 0.1 | 1.0 | - | no daily listing in snapshot | -0.1 | - |  |
| 12-09 11:48Z | 17.2 | 3.0 | 3.4341 | 3.520 | N | - | 0 | - | 1.0 | - | no daily listing in snapshot | - | - |  |
| 12-09 11:48Z | 17.2 | 6.0 | 3.4341 | 3.220 | Y | - | 0 | - | 99.0 | - | no daily listing in snapshot | - | - |  |
| 12-09 11:48Z | 17.2 | 6.0 | 3.4341 | 3.260 | Y | - | 0 | - | 99.0 | - | no daily listing in snapshot | - | - |  |
| 12-09 11:48Z | 17.2 | 6.0 | 3.4341 | 3.320 | Y | - | 0 | - | 99.0 | - | no daily listing in snapshot | - | - |  |
| 12-09 11:48Z | 17.2 | 6.0 | 3.4341 | 3.340 | Y | - | 0 | - | 99.0 | - | no daily listing in snapshot | - | - |  |
| 12-09 11:48Z | 17.2 | 6.0 | 3.4341 | 3.360 | Y | - | 0 | - | 99.0 | - | no daily listing in snapshot | - | - |  |
| 12-09 11:48Z | 17.2 | 6.0 | 3.4341 | 3.500 | N | 99.0 | 4,908 | 0.1 | 1.0 | - | no daily listing in snapshot | -0.1 | - |  |
| 12-09 11:48Z | 17.2 | 6.0 | 3.4341 | 3.520 | N | - | 0 | - | 1.0 | - | no daily listing in snapshot | - | - |  |
| 12-09 12:19Z | 16.7 | 3.0 | 3.4353 | 3.220 | Y | - | 0 | - | 99.0 | - | no daily listing in snapshot | - | - |  |
| 12-09 12:19Z | 16.7 | 3.0 | 3.4353 | 3.260 | Y | - | 0 | - | 99.0 | - | no daily listing in snapshot | - | - |  |
| 12-09 12:19Z | 16.7 | 3.0 | 3.4353 | 3.320 | Y | - | 0 | - | 99.0 | - | no daily listing in snapshot | - | - |  |
| 12-09 12:19Z | 16.7 | 3.0 | 3.4353 | 3.340 | Y | - | 0 | - | 99.0 | - | no daily listing in snapshot | - | - |  |
| 12-09 12:19Z | 16.7 | 3.0 | 3.4353 | 3.360 | Y | - | 0 | - | 99.0 | - | no daily listing in snapshot | - | - |  |
| 12-09 12:19Z | 16.7 | 3.0 | 3.4353 | 3.380 | Y | 99.0 | 2,000 | 0.1 | 99.0 | - | no daily listing in snapshot | -0.1 | - |  |
| 12-09 12:19Z | 16.7 | 3.0 | 3.4353 | 3.400 | Y | 97.0 | 3,008 | 0.2 | 99.0 | - | no daily listing in snapshot | 1.8 | - |  |
| 12-09 12:19Z | 16.7 | 3.0 | 3.4353 | 3.480 | N | 94.0 | 1,009 | 0.4 | 1.0 | - | no daily listing in snapshot | 4.6 | - | YES |
| 12-09 12:19Z | 16.7 | 3.0 | 3.4353 | 3.500 | N | 99.0 | 4,908 | 0.1 | 1.0 | - | no daily listing in snapshot | -0.1 | - |  |
| 12-09 12:19Z | 16.7 | 3.0 | 3.4353 | 3.520 | N | - | 0 | - | 1.0 | - | no daily listing in snapshot | - | - |  |
| 12-09 12:19Z | 16.7 | 6.0 | 3.4353 | 3.220 | Y | - | 0 | - | 99.0 | - | no daily listing in snapshot | - | - |  |
| 12-09 12:19Z | 16.7 | 6.0 | 3.4353 | 3.260 | Y | - | 0 | - | 99.0 | - | no daily listing in snapshot | - | - |  |
| 12-09 12:19Z | 16.7 | 6.0 | 3.4353 | 3.320 | Y | - | 0 | - | 99.0 | - | no daily listing in snapshot | - | - |  |
| 12-09 12:19Z | 16.7 | 6.0 | 3.4353 | 3.340 | Y | - | 0 | - | 99.0 | - | no daily listing in snapshot | - | - |  |
| 12-09 12:19Z | 16.7 | 6.0 | 3.4353 | 3.360 | Y | - | 0 | - | 99.0 | - | no daily listing in snapshot | - | - |  |
| 12-09 12:19Z | 16.7 | 6.0 | 3.4353 | 3.500 | N | 99.0 | 4,908 | 0.1 | 1.0 | - | no daily listing in snapshot | -0.1 | - |  |
| 12-09 12:19Z | 16.7 | 6.0 | 3.4353 | 3.520 | N | - | 0 | - | 1.0 | - | no daily listing in snapshot | - | - |  |
| 12-09 12:50Z | 16.1 | 3.0 | 3.4368 | 3.220 | Y | - | 0 | - | 99.0 | - | no daily listing in snapshot | - | - |  |
| 12-09 12:50Z | 16.1 | 3.0 | 3.4368 | 3.260 | Y | - | 0 | - | 99.0 | - | no daily listing in snapshot | - | - |  |
| 12-09 12:50Z | 16.1 | 3.0 | 3.4368 | 3.320 | Y | - | 0 | - | 99.0 | - | no daily listing in snapshot | - | - |  |
| 12-09 12:50Z | 16.1 | 3.0 | 3.4368 | 3.340 | Y | - | 0 | - | 99.0 | - | no daily listing in snapshot | - | - |  |
| 12-09 12:50Z | 16.1 | 3.0 | 3.4368 | 3.360 | Y | - | 0 | - | 99.0 | - | no daily listing in snapshot | - | - |  |
| 12-09 12:50Z | 16.1 | 3.0 | 3.4368 | 3.380 | Y | 99.0 | 2 | 0.1 | 99.0 | - | no daily listing in snapshot | -0.1 | - |  |
| 12-09 12:50Z | 16.1 | 3.0 | 3.4368 | 3.400 | Y | 97.0 | 3,008 | 0.2 | 99.0 | - | no daily listing in snapshot | 1.8 | - |  |
| 12-09 12:50Z | 16.1 | 3.0 | 3.4368 | 3.480 | N | 94.0 | 1,009 | 0.4 | 1.0 | - | no daily listing in snapshot | 4.6 | - | YES |
| 12-09 12:50Z | 16.1 | 3.0 | 3.4368 | 3.500 | N | 99.0 | 4,908 | 0.1 | 1.0 | - | no daily listing in snapshot | -0.1 | - |  |
| 12-09 12:50Z | 16.1 | 3.0 | 3.4368 | 3.520 | N | - | 0 | - | 1.0 | - | no daily listing in snapshot | - | - |  |
| 12-09 12:50Z | 16.1 | 6.0 | 3.4368 | 3.220 | Y | - | 0 | - | 99.0 | - | no daily listing in snapshot | - | - |  |
| 12-09 12:50Z | 16.1 | 6.0 | 3.4368 | 3.260 | Y | - | 0 | - | 99.0 | - | no daily listing in snapshot | - | - |  |
| 12-09 12:50Z | 16.1 | 6.0 | 3.4368 | 3.320 | Y | - | 0 | - | 99.0 | - | no daily listing in snapshot | - | - |  |
| 12-09 12:50Z | 16.1 | 6.0 | 3.4368 | 3.340 | Y | - | 0 | - | 99.0 | - | no daily listing in snapshot | - | - |  |
| 12-09 12:50Z | 16.1 | 6.0 | 3.4368 | 3.360 | Y | - | 0 | - | 99.0 | - | no daily listing in snapshot | - | - |  |
| 12-09 12:50Z | 16.1 | 6.0 | 3.4368 | 3.500 | N | 99.0 | 4,908 | 0.1 | 1.0 | - | no daily listing in snapshot | -0.1 | - |  |
| 12-09 12:50Z | 16.1 | 6.0 | 3.4368 | 3.520 | N | - | 0 | - | 1.0 | - | no daily listing in snapshot | - | - |  |
| 12-09 13:21Z | 15.6 | 3.0 | 3.4352 | 3.220 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.460 mid 92.0; P >= 99.0 from daily 3.450 bid) | - | - |  |
| 12-09 13:21Z | 15.6 | 3.0 | 3.4352 | 3.260 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.460 mid 92.0; P >= 99.0 from daily 3.450 bid) | - | - |  |
| 12-09 13:21Z | 15.6 | 3.0 | 3.4352 | 3.320 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.460 mid 92.0; P >= 99.0 from daily 3.450 bid) | - | - |  |
| 12-09 13:21Z | 15.6 | 3.0 | 3.4352 | 3.340 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.460 mid 92.0; P >= 99.0 from daily 3.450 bid) | - | - |  |
| 12-09 13:21Z | 15.6 | 3.0 | 3.4352 | 3.360 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.460 mid 92.0; P >= 99.0 from daily 3.450 bid) | - | - |  |
| 12-09 13:21Z | 15.6 | 3.0 | 3.4352 | 3.380 | Y | 99.0 | 2 | 0.1 | 99.0 | - | beyond-range (nearest daily 3.460 mid 92.0; P >= 99.0 from daily 3.450 bid) | -0.1 | - |  |
| 12-09 13:21Z | 15.6 | 3.0 | 3.4352 | 3.400 | Y | 97.0 | 2,000 | 0.2 | 99.0 | - | beyond-range (nearest daily 3.460 mid 92.0; P >= 99.0 from daily 3.450 bid) | 1.8 | - |  |
| 12-09 13:21Z | 15.6 | 3.0 | 3.4352 | 3.480 | N | 94.0 | 1,037 | 0.4 | 1.0 | 5.0 | daily 3.480 | 4.6 | 0.6 | YES |
| 12-09 13:21Z | 15.6 | 3.0 | 3.4352 | 3.500 | N | 99.0 | 5,108 | 0.1 | 1.0 | - | beyond-range (nearest daily 3.480 mid 5.0; P <= 2.0 from daily 3.490 ask) | -0.1 | - |  |
| 12-09 13:21Z | 15.6 | 3.0 | 3.4352 | 3.520 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.480 mid 5.0; P <= 2.0 from daily 3.490 ask) | - | - |  |
| 12-09 13:21Z | 15.6 | 6.0 | 3.4352 | 3.220 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.460 mid 92.0; P >= 99.0 from daily 3.450 bid) | - | - |  |
| 12-09 13:21Z | 15.6 | 6.0 | 3.4352 | 3.260 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.460 mid 92.0; P >= 99.0 from daily 3.450 bid) | - | - |  |
| 12-09 13:21Z | 15.6 | 6.0 | 3.4352 | 3.320 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.460 mid 92.0; P >= 99.0 from daily 3.450 bid) | - | - |  |
| 12-09 13:21Z | 15.6 | 6.0 | 3.4352 | 3.340 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.460 mid 92.0; P >= 99.0 from daily 3.450 bid) | - | - |  |
| 12-09 13:21Z | 15.6 | 6.0 | 3.4352 | 3.360 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.460 mid 92.0; P >= 99.0 from daily 3.450 bid) | - | - |  |
| 12-09 13:21Z | 15.6 | 6.0 | 3.4352 | 3.500 | N | 99.0 | 5,108 | 0.1 | 1.0 | - | beyond-range (nearest daily 3.480 mid 5.0; P <= 2.0 from daily 3.490 ask) | -0.1 | - |  |
| 12-09 13:21Z | 15.6 | 6.0 | 3.4352 | 3.520 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.480 mid 5.0; P <= 2.0 from daily 3.490 ask) | - | - |  |
| 12-09 13:51Z | 15.1 | 3.0 | 3.4387 | 3.220 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 70.0; P >= 98.0 from daily 3.455 bid) | - | - |  |
| 12-09 13:51Z | 15.1 | 3.0 | 3.4387 | 3.260 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 70.0; P >= 98.0 from daily 3.455 bid) | - | - |  |
| 12-09 13:51Z | 15.1 | 3.0 | 3.4387 | 3.320 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 70.0; P >= 98.0 from daily 3.455 bid) | - | - |  |
| 12-09 13:51Z | 15.1 | 3.0 | 3.4387 | 3.340 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 70.0; P >= 98.0 from daily 3.455 bid) | - | - |  |
| 12-09 13:51Z | 15.1 | 3.0 | 3.4387 | 3.360 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 70.0; P >= 98.0 from daily 3.455 bid) | - | - |  |
| 12-09 13:51Z | 15.1 | 3.0 | 3.4387 | 3.380 | Y | 99.0 | 2 | 0.1 | 99.0 | - | beyond-range (nearest daily 3.465 mid 70.0; P >= 98.0 from daily 3.455 bid) | -0.1 | - |  |
| 12-09 13:51Z | 15.1 | 3.0 | 3.4387 | 3.400 | Y | 96.0 | 2 | 0.3 | 99.0 | - | beyond-range (nearest daily 3.465 mid 70.0; P >= 98.0 from daily 3.455 bid) | 2.7 | - | YES |
| 12-09 13:51Z | 15.1 | 3.0 | 3.4387 | 3.480 | N | 92.0 | 1,044 | 0.5 | 1.0 | 7.5 | daily 3.480 | 6.5 | -0.0 | YES |
| 12-09 13:51Z | 15.1 | 3.0 | 3.4387 | 3.500 | N | 99.0 | 5,108 | 0.1 | 1.0 | - | beyond-range (nearest daily 3.480 mid 7.5; P <= 2.0 from daily 3.490 ask) | -0.1 | - |  |
| 12-09 13:51Z | 15.1 | 3.0 | 3.4387 | 3.520 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.480 mid 7.5; P <= 2.0 from daily 3.490 ask) | - | - |  |
| 12-09 13:51Z | 15.1 | 6.0 | 3.4387 | 3.220 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 70.0; P >= 98.0 from daily 3.455 bid) | - | - |  |
| 12-09 13:51Z | 15.1 | 6.0 | 3.4387 | 3.260 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 70.0; P >= 98.0 from daily 3.455 bid) | - | - |  |
| 12-09 13:51Z | 15.1 | 6.0 | 3.4387 | 3.320 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 70.0; P >= 98.0 from daily 3.455 bid) | - | - |  |
| 12-09 13:51Z | 15.1 | 6.0 | 3.4387 | 3.340 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 70.0; P >= 98.0 from daily 3.455 bid) | - | - |  |
| 12-09 13:51Z | 15.1 | 6.0 | 3.4387 | 3.360 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 70.0; P >= 98.0 from daily 3.455 bid) | - | - |  |
| 12-09 13:51Z | 15.1 | 6.0 | 3.4387 | 3.500 | N | 99.0 | 5,108 | 0.1 | 1.0 | - | beyond-range (nearest daily 3.480 mid 7.5; P <= 2.0 from daily 3.490 ask) | -0.1 | - |  |
| 12-09 13:51Z | 15.1 | 6.0 | 3.4387 | 3.520 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.480 mid 7.5; P <= 2.0 from daily 3.490 ask) | - | - |  |
| 12-09 14:22Z | 14.6 | 3.0 | 3.4444 | 3.220 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.460 mid 92.5; P >= 98.0 from daily 3.455 bid) | - | - |  |
| 12-09 14:22Z | 14.6 | 3.0 | 3.4444 | 3.260 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.460 mid 92.5; P >= 98.0 from daily 3.455 bid) | - | - |  |
| 12-09 14:22Z | 14.6 | 3.0 | 3.4444 | 3.320 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.460 mid 92.5; P >= 98.0 from daily 3.455 bid) | - | - |  |
| 12-09 14:22Z | 14.6 | 3.0 | 3.4444 | 3.340 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.460 mid 92.5; P >= 98.0 from daily 3.455 bid) | - | - |  |
| 12-09 14:22Z | 14.6 | 3.0 | 3.4444 | 3.360 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.460 mid 92.5; P >= 98.0 from daily 3.455 bid) | - | - |  |
| 12-09 14:22Z | 14.6 | 3.0 | 3.4444 | 3.380 | Y | 99.0 | 2 | 0.1 | 99.0 | - | beyond-range (nearest daily 3.460 mid 92.5; P >= 98.0 from daily 3.455 bid) | -0.1 | - |  |
| 12-09 14:22Z | 14.6 | 3.0 | 3.4444 | 3.400 | Y | 98.0 | 2,038 | 0.1 | 99.0 | - | beyond-range (nearest daily 3.460 mid 92.5; P >= 98.0 from daily 3.455 bid) | 0.9 | - |  |
| 12-09 14:22Z | 14.6 | 3.0 | 3.4444 | 3.480 | N | 92.0 | 2,107 | 0.5 | 1.0 | 7.0 | daily 3.480 | 6.5 | 0.5 | YES |
| 12-09 14:22Z | 14.6 | 3.0 | 3.4444 | 3.500 | N | 99.0 | 5,242 | 0.1 | 1.0 | - | beyond-range (nearest daily 3.480 mid 7.0; P <= 1.0 from daily 3.490 ask) | -0.1 | - |  |
| 12-09 14:22Z | 14.6 | 3.0 | 3.4444 | 3.520 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.480 mid 7.0; P <= 1.0 from daily 3.490 ask) | - | - |  |
| 12-09 14:22Z | 14.6 | 6.0 | 3.4444 | 3.220 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.460 mid 92.5; P >= 98.0 from daily 3.455 bid) | - | - |  |
| 12-09 14:22Z | 14.6 | 6.0 | 3.4444 | 3.260 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.460 mid 92.5; P >= 98.0 from daily 3.455 bid) | - | - |  |
| 12-09 14:22Z | 14.6 | 6.0 | 3.4444 | 3.320 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.460 mid 92.5; P >= 98.0 from daily 3.455 bid) | - | - |  |
| 12-09 14:22Z | 14.6 | 6.0 | 3.4444 | 3.340 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.460 mid 92.5; P >= 98.0 from daily 3.455 bid) | - | - |  |
| 12-09 14:22Z | 14.6 | 6.0 | 3.4444 | 3.360 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.460 mid 92.5; P >= 98.0 from daily 3.455 bid) | - | - |  |
| 12-09 14:22Z | 14.6 | 6.0 | 3.4444 | 3.380 | Y | 99.0 | 2 | 0.1 | 99.0 | - | beyond-range (nearest daily 3.460 mid 92.5; P >= 98.0 from daily 3.455 bid) | -0.1 | - |  |
| 12-09 14:22Z | 14.6 | 6.0 | 3.4444 | 3.520 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.480 mid 7.0; P <= 1.0 from daily 3.490 ask) | - | - |  |
| 12-09 14:52Z | 14.1 | 3.0 | 3.4432 | 3.220 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.455 mid 98.5; P >= 98.0 from daily 3.455 bid) | - | - |  |
| 12-09 14:52Z | 14.1 | 3.0 | 3.4432 | 3.260 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.455 mid 98.5; P >= 98.0 from daily 3.455 bid) | - | - |  |
| 12-09 14:52Z | 14.1 | 3.0 | 3.4432 | 3.320 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.455 mid 98.5; P >= 98.0 from daily 3.455 bid) | - | - |  |
| 12-09 14:52Z | 14.1 | 3.0 | 3.4432 | 3.340 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.455 mid 98.5; P >= 98.0 from daily 3.455 bid) | - | - |  |
| 12-09 14:52Z | 14.1 | 3.0 | 3.4432 | 3.360 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.455 mid 98.5; P >= 98.0 from daily 3.455 bid) | - | - |  |
| 12-09 14:52Z | 14.1 | 3.0 | 3.4432 | 3.380 | Y | 99.0 | 2 | 0.1 | 99.0 | - | beyond-range (nearest daily 3.455 mid 98.5; P >= 98.0 from daily 3.455 bid) | -0.1 | - |  |
| 12-09 14:52Z | 14.1 | 3.0 | 3.4432 | 3.400 | Y | 98.0 | 3,033 | 0.1 | 99.0 | - | beyond-range (nearest daily 3.455 mid 98.5; P >= 98.0 from daily 3.455 bid) | 0.9 | - |  |
| 12-09 14:52Z | 14.1 | 3.0 | 3.4432 | 3.480 | N | 92.0 | 2,062 | 0.5 | 1.0 | 5.5 | daily 3.480 | 6.5 | 2.0 | YES |
| 12-09 14:52Z | 14.1 | 3.0 | 3.4432 | 3.500 | N | 99.0 | 5,289 | 0.1 | 1.0 | - | beyond-range (nearest daily 3.485 mid 1.5; P <= 1.0 from daily 3.490 ask) | -0.1 | - |  |
| 12-09 14:52Z | 14.1 | 3.0 | 3.4432 | 3.520 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.485 mid 1.5; P <= 1.0 from daily 3.490 ask) | - | - |  |
| 12-09 14:52Z | 14.1 | 6.0 | 3.4432 | 3.220 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.455 mid 98.5; P >= 98.0 from daily 3.455 bid) | - | - |  |
| 12-09 14:52Z | 14.1 | 6.0 | 3.4432 | 3.260 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.455 mid 98.5; P >= 98.0 from daily 3.455 bid) | - | - |  |
| 12-09 14:52Z | 14.1 | 6.0 | 3.4432 | 3.320 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.455 mid 98.5; P >= 98.0 from daily 3.455 bid) | - | - |  |
| 12-09 14:52Z | 14.1 | 6.0 | 3.4432 | 3.340 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.455 mid 98.5; P >= 98.0 from daily 3.455 bid) | - | - |  |
| 12-09 14:52Z | 14.1 | 6.0 | 3.4432 | 3.360 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.455 mid 98.5; P >= 98.0 from daily 3.455 bid) | - | - |  |
| 12-09 14:52Z | 14.1 | 6.0 | 3.4432 | 3.380 | Y | 99.0 | 2 | 0.1 | 99.0 | - | beyond-range (nearest daily 3.455 mid 98.5; P >= 98.0 from daily 3.455 bid) | -0.1 | - |  |
| 12-09 14:52Z | 14.1 | 6.0 | 3.4432 | 3.520 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.485 mid 1.5; P <= 1.0 from daily 3.490 ask) | - | - |  |
| 12-09 15:23Z | 13.6 | 3.0 | 3.4443 | 3.220 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.455 mid 97.5; P >= 98.0 from daily 3.450 bid) | - | - |  |
| 12-09 15:23Z | 13.6 | 3.0 | 3.4443 | 3.260 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.455 mid 97.5; P >= 98.0 from daily 3.450 bid) | - | - |  |
| 12-09 15:23Z | 13.6 | 3.0 | 3.4443 | 3.320 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.455 mid 97.5; P >= 98.0 from daily 3.450 bid) | - | - |  |
| 12-09 15:23Z | 13.6 | 3.0 | 3.4443 | 3.340 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.455 mid 97.5; P >= 98.0 from daily 3.450 bid) | - | - |  |
| 12-09 15:23Z | 13.6 | 3.0 | 3.4443 | 3.360 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.455 mid 97.5; P >= 98.0 from daily 3.450 bid) | - | - |  |
| 12-09 15:23Z | 13.6 | 3.0 | 3.4443 | 3.380 | Y | 99.0 | 2 | 0.1 | 99.0 | - | beyond-range (nearest daily 3.455 mid 97.5; P >= 98.0 from daily 3.450 bid) | -0.1 | - |  |
| 12-09 15:23Z | 13.6 | 3.0 | 3.4443 | 3.400 | Y | 98.0 | 1,043 | 0.1 | 99.0 | - | beyond-range (nearest daily 3.455 mid 97.5; P >= 98.0 from daily 3.450 bid) | 0.9 | - |  |
| 12-09 15:23Z | 13.6 | 3.0 | 3.4443 | 3.480 | N | 92.0 | 2,062 | 0.5 | 1.0 | 5.0 | daily 3.480 | 6.5 | 2.5 | YES |
| 12-09 15:23Z | 13.6 | 3.0 | 3.4443 | 3.500 | N | 99.0 | 5,289 | 0.1 | 1.0 | - | beyond-range (nearest daily 3.485 mid 1.5; P <= 1.0 from daily 3.490 ask) | -0.1 | - |  |
| 12-09 15:23Z | 13.6 | 3.0 | 3.4443 | 3.520 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.485 mid 1.5; P <= 1.0 from daily 3.490 ask) | - | - |  |
| 12-09 15:23Z | 13.6 | 6.0 | 3.4443 | 3.220 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.455 mid 97.5; P >= 98.0 from daily 3.450 bid) | - | - |  |
| 12-09 15:23Z | 13.6 | 6.0 | 3.4443 | 3.260 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.455 mid 97.5; P >= 98.0 from daily 3.450 bid) | - | - |  |
| 12-09 15:23Z | 13.6 | 6.0 | 3.4443 | 3.320 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.455 mid 97.5; P >= 98.0 from daily 3.450 bid) | - | - |  |
| 12-09 15:23Z | 13.6 | 6.0 | 3.4443 | 3.340 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.455 mid 97.5; P >= 98.0 from daily 3.450 bid) | - | - |  |
| 12-09 15:23Z | 13.6 | 6.0 | 3.4443 | 3.360 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.455 mid 97.5; P >= 98.0 from daily 3.450 bid) | - | - |  |
| 12-09 15:23Z | 13.6 | 6.0 | 3.4443 | 3.380 | Y | 99.0 | 2 | 0.1 | 99.0 | - | beyond-range (nearest daily 3.455 mid 97.5; P >= 98.0 from daily 3.450 bid) | -0.1 | - |  |
| 12-09 15:23Z | 13.6 | 6.0 | 3.4443 | 3.520 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.485 mid 1.5; P <= 1.0 from daily 3.490 ask) | - | - |  |
| 12-09 15:53Z | 13.1 | 3.0 | 3.4441 | 3.220 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.455 mid 98.5; P >= 98.0 from daily 3.455 bid) | - | - |  |
| 12-09 15:53Z | 13.1 | 3.0 | 3.4441 | 3.260 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.455 mid 98.5; P >= 98.0 from daily 3.455 bid) | - | - |  |
| 12-09 15:53Z | 13.1 | 3.0 | 3.4441 | 3.320 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.455 mid 98.5; P >= 98.0 from daily 3.455 bid) | - | - |  |
| 12-09 15:53Z | 13.1 | 3.0 | 3.4441 | 3.340 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.455 mid 98.5; P >= 98.0 from daily 3.455 bid) | - | - |  |
| 12-09 15:53Z | 13.1 | 3.0 | 3.4441 | 3.360 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.455 mid 98.5; P >= 98.0 from daily 3.455 bid) | - | - |  |
| 12-09 15:53Z | 13.1 | 3.0 | 3.4441 | 3.380 | Y | 99.0 | 2 | 0.1 | 99.0 | - | beyond-range (nearest daily 3.455 mid 98.5; P >= 98.0 from daily 3.455 bid) | -0.1 | - |  |
| 12-09 15:53Z | 13.1 | 3.0 | 3.4441 | 3.400 | Y | 98.0 | 42 | 0.1 | 99.0 | - | beyond-range (nearest daily 3.455 mid 98.5; P >= 98.0 from daily 3.455 bid) | 0.9 | - |  |
| 12-09 15:53Z | 13.1 | 3.0 | 3.4441 | 3.480 | N | 92.0 | 2,062 | 0.5 | 1.0 | 3.5 | daily 3.480 | 6.5 | 4.0 | YES |
| 12-09 15:53Z | 13.1 | 3.0 | 3.4441 | 3.500 | N | 99.0 | 5,289 | 0.1 | 1.0 | - | beyond-range (nearest daily 3.480 mid 3.5; P <= 1.0 from daily 3.485 ask) | -0.1 | - |  |
| 12-09 15:53Z | 13.1 | 3.0 | 3.4441 | 3.520 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.480 mid 3.5; P <= 1.0 from daily 3.485 ask) | - | - |  |
| 12-09 15:53Z | 13.1 | 6.0 | 3.4441 | 3.220 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.455 mid 98.5; P >= 98.0 from daily 3.455 bid) | - | - |  |
| 12-09 15:53Z | 13.1 | 6.0 | 3.4441 | 3.260 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.455 mid 98.5; P >= 98.0 from daily 3.455 bid) | - | - |  |
| 12-09 15:53Z | 13.1 | 6.0 | 3.4441 | 3.320 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.455 mid 98.5; P >= 98.0 from daily 3.455 bid) | - | - |  |
| 12-09 15:53Z | 13.1 | 6.0 | 3.4441 | 3.340 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.455 mid 98.5; P >= 98.0 from daily 3.455 bid) | - | - |  |
| 12-09 15:53Z | 13.1 | 6.0 | 3.4441 | 3.360 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.455 mid 98.5; P >= 98.0 from daily 3.455 bid) | - | - |  |
| 12-09 15:53Z | 13.1 | 6.0 | 3.4441 | 3.380 | Y | 99.0 | 2 | 0.1 | 99.0 | - | beyond-range (nearest daily 3.455 mid 98.5; P >= 98.0 from daily 3.455 bid) | -0.1 | - |  |
| 12-09 15:53Z | 13.1 | 6.0 | 3.4441 | 3.520 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.480 mid 3.5; P <= 1.0 from daily 3.485 ask) | - | - |  |
| 12-09 16:24Z | 12.6 | 3.0 | 3.4464 | 3.220 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.455 mid 98.5; P >= 98.0 from daily 3.455 bid) | - | - |  |
| 12-09 16:24Z | 12.6 | 3.0 | 3.4464 | 3.260 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.455 mid 98.5; P >= 98.0 from daily 3.455 bid) | - | - |  |
| 12-09 16:24Z | 12.6 | 3.0 | 3.4464 | 3.320 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.455 mid 98.5; P >= 98.0 from daily 3.455 bid) | - | - |  |
| 12-09 16:24Z | 12.6 | 3.0 | 3.4464 | 3.340 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.455 mid 98.5; P >= 98.0 from daily 3.455 bid) | - | - |  |
| 12-09 16:24Z | 12.6 | 3.0 | 3.4464 | 3.360 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.455 mid 98.5; P >= 98.0 from daily 3.455 bid) | - | - |  |
| 12-09 16:24Z | 12.6 | 3.0 | 3.4464 | 3.380 | Y | 99.0 | 2 | 0.1 | 99.0 | - | beyond-range (nearest daily 3.455 mid 98.5; P >= 98.0 from daily 3.455 bid) | -0.1 | - |  |
| 12-09 16:24Z | 12.6 | 3.0 | 3.4464 | 3.400 | Y | 98.0 | 3,065 | 0.1 | 99.0 | - | beyond-range (nearest daily 3.455 mid 98.5; P >= 98.0 from daily 3.455 bid) | 0.9 | - |  |
| 12-09 16:24Z | 12.6 | 3.0 | 3.4464 | 3.480 | N | 92.0 | 2,062 | 0.5 | 1.0 | - | beyond-range (nearest daily 3.475 mid 2.5; P <= 1.0 from daily 3.480 ask) | 6.5 | - | YES |
| 12-09 16:24Z | 12.6 | 3.0 | 3.4464 | 3.500 | N | 99.0 | 5,289 | 0.1 | 1.0 | - | beyond-range (nearest daily 3.475 mid 2.5; P <= 1.0 from daily 3.480 ask) | -0.1 | - |  |
| 12-09 16:24Z | 12.6 | 3.0 | 3.4464 | 3.520 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.475 mid 2.5; P <= 1.0 from daily 3.480 ask) | - | - |  |
| 12-09 16:24Z | 12.6 | 6.0 | 3.4464 | 3.220 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.455 mid 98.5; P >= 98.0 from daily 3.455 bid) | - | - |  |
| 12-09 16:24Z | 12.6 | 6.0 | 3.4464 | 3.260 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.455 mid 98.5; P >= 98.0 from daily 3.455 bid) | - | - |  |
| 12-09 16:24Z | 12.6 | 6.0 | 3.4464 | 3.320 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.455 mid 98.5; P >= 98.0 from daily 3.455 bid) | - | - |  |
| 12-09 16:24Z | 12.6 | 6.0 | 3.4464 | 3.340 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.455 mid 98.5; P >= 98.0 from daily 3.455 bid) | - | - |  |
| 12-09 16:24Z | 12.6 | 6.0 | 3.4464 | 3.360 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.455 mid 98.5; P >= 98.0 from daily 3.455 bid) | - | - |  |
| 12-09 16:24Z | 12.6 | 6.0 | 3.4464 | 3.380 | Y | 99.0 | 2 | 0.1 | 99.0 | - | beyond-range (nearest daily 3.455 mid 98.5; P >= 98.0 from daily 3.455 bid) | -0.1 | - |  |
| 12-09 16:24Z | 12.6 | 6.0 | 3.4464 | 3.520 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.475 mid 2.5; P <= 1.0 from daily 3.480 ask) | - | - |  |
| 12-09 16:55Z | 12.1 | 3.0 | 3.4493 | 3.220 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.455 mid 98.5; P >= 98.0 from daily 3.455 bid) | - | - |  |
| 12-09 16:55Z | 12.1 | 3.0 | 3.4493 | 3.260 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.455 mid 98.5; P >= 98.0 from daily 3.455 bid) | - | - |  |
| 12-09 16:55Z | 12.1 | 3.0 | 3.4493 | 3.320 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.455 mid 98.5; P >= 98.0 from daily 3.455 bid) | - | - |  |
| 12-09 16:55Z | 12.1 | 3.0 | 3.4493 | 3.340 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.455 mid 98.5; P >= 98.0 from daily 3.455 bid) | - | - |  |
| 12-09 16:55Z | 12.1 | 3.0 | 3.4493 | 3.360 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.455 mid 98.5; P >= 98.0 from daily 3.455 bid) | - | - |  |
| 12-09 16:55Z | 12.1 | 3.0 | 3.4493 | 3.380 | Y | 99.0 | 2 | 0.1 | 99.0 | - | beyond-range (nearest daily 3.455 mid 98.5; P >= 98.0 from daily 3.455 bid) | -0.1 | - |  |
| 12-09 16:55Z | 12.1 | 3.0 | 3.4493 | 3.400 | Y | 99.0 | 8,197 | 0.1 | 99.0 | - | beyond-range (nearest daily 3.455 mid 98.5; P >= 98.0 from daily 3.455 bid) | -0.1 | - |  |
| 12-09 16:55Z | 12.1 | 3.0 | 3.4493 | 3.480 | N | 92.0 | 2,037 | 0.5 | 1.0 | - | beyond-range (nearest daily 3.475 mid 2.5; P <= 1.0 from daily 3.480 ask) | 6.5 | - | YES |
| 12-09 16:55Z | 12.1 | 3.0 | 3.4493 | 3.500 | N | 99.0 | 235 | 0.1 | 1.0 | - | beyond-range (nearest daily 3.475 mid 2.5; P <= 1.0 from daily 3.480 ask) | -0.1 | - |  |
| 12-09 16:55Z | 12.1 | 3.0 | 3.4493 | 3.520 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.475 mid 2.5; P <= 1.0 from daily 3.480 ask) | - | - |  |
| 12-09 16:55Z | 12.1 | 6.0 | 3.4493 | 3.220 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.455 mid 98.5; P >= 98.0 from daily 3.455 bid) | - | - |  |
| 12-09 16:55Z | 12.1 | 6.0 | 3.4493 | 3.260 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.455 mid 98.5; P >= 98.0 from daily 3.455 bid) | - | - |  |
| 12-09 16:55Z | 12.1 | 6.0 | 3.4493 | 3.320 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.455 mid 98.5; P >= 98.0 from daily 3.455 bid) | - | - |  |
| 12-09 16:55Z | 12.1 | 6.0 | 3.4493 | 3.340 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.455 mid 98.5; P >= 98.0 from daily 3.455 bid) | - | - |  |
| 12-09 16:55Z | 12.1 | 6.0 | 3.4493 | 3.360 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.455 mid 98.5; P >= 98.0 from daily 3.455 bid) | - | - |  |
| 12-09 16:55Z | 12.1 | 6.0 | 3.4493 | 3.380 | Y | 99.0 | 2 | 0.1 | 99.0 | - | beyond-range (nearest daily 3.455 mid 98.5; P >= 98.0 from daily 3.455 bid) | -0.1 | - |  |
| 12-09 16:55Z | 12.1 | 6.0 | 3.4493 | 3.520 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.475 mid 2.5; P <= 1.0 from daily 3.480 ask) | - | - |  |
| 12-09 17:25Z | 11.6 | 3.0 | 3.4487 | 3.220 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.460 mid 81.5; P >= 98.0 from daily 3.455 bid) | - | - |  |
| 12-09 17:25Z | 11.6 | 3.0 | 3.4487 | 3.260 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.460 mid 81.5; P >= 98.0 from daily 3.455 bid) | - | - |  |
| 12-09 17:25Z | 11.6 | 3.0 | 3.4487 | 3.320 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.460 mid 81.5; P >= 98.0 from daily 3.455 bid) | - | - |  |
| 12-09 17:25Z | 11.6 | 3.0 | 3.4487 | 3.340 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.460 mid 81.5; P >= 98.0 from daily 3.455 bid) | - | - |  |
| 12-09 17:25Z | 11.6 | 3.0 | 3.4487 | 3.360 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.460 mid 81.5; P >= 98.0 from daily 3.455 bid) | - | - |  |
| 12-09 17:25Z | 11.6 | 3.0 | 3.4487 | 3.380 | Y | 99.0 | 2 | 0.1 | 99.0 | - | beyond-range (nearest daily 3.460 mid 81.5; P >= 98.0 from daily 3.455 bid) | -0.1 | - |  |
| 12-09 17:25Z | 11.6 | 3.0 | 3.4487 | 3.400 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.460 mid 81.5; P >= 98.0 from daily 3.455 bid) | - | - |  |
| 12-09 17:25Z | 11.6 | 3.0 | 3.4487 | 3.480 | N | 93.0 | 2,100 | 0.5 | 1.0 | - | beyond-range (nearest daily 3.475 mid 2.5; P <= 1.0 from daily 3.480 ask) | 5.5 | - | YES |
| 12-09 17:25Z | 11.6 | 3.0 | 3.4487 | 3.500 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.475 mid 2.5; P <= 1.0 from daily 3.480 ask) | - | - |  |
| 12-09 17:25Z | 11.6 | 3.0 | 3.4487 | 3.520 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.475 mid 2.5; P <= 1.0 from daily 3.480 ask) | - | - |  |
| 12-09 17:25Z | 11.6 | 6.0 | 3.4487 | 3.220 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.460 mid 81.5; P >= 98.0 from daily 3.455 bid) | - | - |  |
| 12-09 17:25Z | 11.6 | 6.0 | 3.4487 | 3.260 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.460 mid 81.5; P >= 98.0 from daily 3.455 bid) | - | - |  |
| 12-09 17:25Z | 11.6 | 6.0 | 3.4487 | 3.320 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.460 mid 81.5; P >= 98.0 from daily 3.455 bid) | - | - |  |
| 12-09 17:25Z | 11.6 | 6.0 | 3.4487 | 3.340 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.460 mid 81.5; P >= 98.0 from daily 3.455 bid) | - | - |  |
| 12-09 17:25Z | 11.6 | 6.0 | 3.4487 | 3.360 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.460 mid 81.5; P >= 98.0 from daily 3.455 bid) | - | - |  |
| 12-09 17:25Z | 11.6 | 6.0 | 3.4487 | 3.380 | Y | 99.0 | 2 | 0.1 | 99.0 | - | beyond-range (nearest daily 3.460 mid 81.5; P >= 98.0 from daily 3.455 bid) | -0.1 | - |  |
| 12-09 17:25Z | 11.6 | 6.0 | 3.4487 | 3.520 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.475 mid 2.5; P <= 1.0 from daily 3.480 ask) | - | - |  |
| 12-09 17:55Z | 11.1 | 3.0 | 3.4489 | 3.220 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 39.5; P >= 98.0 from daily 3.455 bid) | - | - |  |
| 12-09 17:55Z | 11.1 | 3.0 | 3.4489 | 3.260 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 39.5; P >= 98.0 from daily 3.455 bid) | - | - |  |
| 12-09 17:55Z | 11.1 | 3.0 | 3.4489 | 3.320 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 39.5; P >= 98.0 from daily 3.455 bid) | - | - |  |
| 12-09 17:55Z | 11.1 | 3.0 | 3.4489 | 3.340 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 39.5; P >= 98.0 from daily 3.455 bid) | - | - |  |
| 12-09 17:55Z | 11.1 | 3.0 | 3.4489 | 3.360 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 39.5; P >= 98.0 from daily 3.455 bid) | - | - |  |
| 12-09 17:55Z | 11.1 | 3.0 | 3.4489 | 3.380 | Y | 99.0 | 2 | 0.1 | 99.0 | - | beyond-range (nearest daily 3.465 mid 39.5; P >= 98.0 from daily 3.455 bid) | -0.1 | - |  |
| 12-09 17:55Z | 11.1 | 3.0 | 3.4489 | 3.400 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 39.5; P >= 98.0 from daily 3.455 bid) | - | - |  |
| 12-09 17:55Z | 11.1 | 3.0 | 3.4489 | 3.480 | N | 95.0 | 1,029 | 0.3 | 1.0 | - | beyond-range (nearest daily 3.470 mid 4.5; P <= 1.0 from daily 3.480 ask) | 3.7 | - | YES |
| 12-09 17:55Z | 11.1 | 3.0 | 3.4489 | 3.500 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.470 mid 4.5; P <= 1.0 from daily 3.480 ask) | - | - |  |
| 12-09 17:55Z | 11.1 | 3.0 | 3.4489 | 3.520 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.470 mid 4.5; P <= 1.0 from daily 3.480 ask) | - | - |  |
| 12-09 17:55Z | 11.1 | 6.0 | 3.4489 | 3.220 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 39.5; P >= 98.0 from daily 3.455 bid) | - | - |  |
| 12-09 17:55Z | 11.1 | 6.0 | 3.4489 | 3.260 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 39.5; P >= 98.0 from daily 3.455 bid) | - | - |  |
| 12-09 17:55Z | 11.1 | 6.0 | 3.4489 | 3.320 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 39.5; P >= 98.0 from daily 3.455 bid) | - | - |  |
| 12-09 17:55Z | 11.1 | 6.0 | 3.4489 | 3.340 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 39.5; P >= 98.0 from daily 3.455 bid) | - | - |  |
| 12-09 17:55Z | 11.1 | 6.0 | 3.4489 | 3.360 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 39.5; P >= 98.0 from daily 3.455 bid) | - | - |  |
| 12-09 17:55Z | 11.1 | 6.0 | 3.4489 | 3.380 | Y | 99.0 | 2 | 0.1 | 99.0 | - | beyond-range (nearest daily 3.465 mid 39.5; P >= 98.0 from daily 3.455 bid) | -0.1 | - |  |
| 12-09 17:55Z | 11.1 | 6.0 | 3.4489 | 3.520 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.470 mid 4.5; P <= 1.0 from daily 3.480 ask) | - | - |  |
| 12-09 18:26Z | 10.5 | 3.0 | 3.4487 | 3.220 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.460 mid 90.0; P >= 98.0 from daily 3.455 bid) | - | - |  |
| 12-09 18:26Z | 10.5 | 3.0 | 3.4487 | 3.260 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.460 mid 90.0; P >= 98.0 from daily 3.455 bid) | - | - |  |
| 12-09 18:26Z | 10.5 | 3.0 | 3.4487 | 3.320 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.460 mid 90.0; P >= 98.0 from daily 3.455 bid) | - | - |  |
| 12-09 18:26Z | 10.5 | 3.0 | 3.4487 | 3.340 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.460 mid 90.0; P >= 98.0 from daily 3.455 bid) | - | - |  |
| 12-09 18:26Z | 10.5 | 3.0 | 3.4487 | 3.360 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.460 mid 90.0; P >= 98.0 from daily 3.455 bid) | - | - |  |
| 12-09 18:26Z | 10.5 | 3.0 | 3.4487 | 3.380 | Y | 99.0 | 2 | 0.1 | 99.0 | - | beyond-range (nearest daily 3.460 mid 90.0; P >= 98.0 from daily 3.455 bid) | -0.1 | - |  |
| 12-09 18:26Z | 10.5 | 3.0 | 3.4487 | 3.400 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.460 mid 90.0; P >= 98.0 from daily 3.455 bid) | - | - |  |
| 12-09 18:26Z | 10.5 | 3.0 | 3.4487 | 3.480 | N | 95.0 | 1,029 | 0.3 | 1.0 | - | beyond-range (nearest daily 3.470 mid 3.5; P <= 1.0 from daily 3.475 ask) | 3.7 | - | YES |
| 12-09 18:26Z | 10.5 | 3.0 | 3.4487 | 3.500 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.470 mid 3.5; P <= 1.0 from daily 3.475 ask) | - | - |  |
| 12-09 18:26Z | 10.5 | 3.0 | 3.4487 | 3.520 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.470 mid 3.5; P <= 1.0 from daily 3.475 ask) | - | - |  |
| 12-09 18:26Z | 10.5 | 6.0 | 3.4487 | 3.220 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.460 mid 90.0; P >= 98.0 from daily 3.455 bid) | - | - |  |
| 12-09 18:26Z | 10.5 | 6.0 | 3.4487 | 3.260 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.460 mid 90.0; P >= 98.0 from daily 3.455 bid) | - | - |  |
| 12-09 18:26Z | 10.5 | 6.0 | 3.4487 | 3.320 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.460 mid 90.0; P >= 98.0 from daily 3.455 bid) | - | - |  |
| 12-09 18:26Z | 10.5 | 6.0 | 3.4487 | 3.340 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.460 mid 90.0; P >= 98.0 from daily 3.455 bid) | - | - |  |
| 12-09 18:26Z | 10.5 | 6.0 | 3.4487 | 3.360 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.460 mid 90.0; P >= 98.0 from daily 3.455 bid) | - | - |  |
| 12-09 18:26Z | 10.5 | 6.0 | 3.4487 | 3.380 | Y | 99.0 | 2 | 0.1 | 99.0 | - | beyond-range (nearest daily 3.460 mid 90.0; P >= 98.0 from daily 3.455 bid) | -0.1 | - |  |
| 12-09 18:26Z | 10.5 | 6.0 | 3.4487 | 3.520 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.470 mid 3.5; P <= 1.0 from daily 3.475 ask) | - | - |  |
| 12-09 18:56Z | 10.0 | 3.0 | 3.4504 | 3.220 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.460 mid 97.5; P >= 98.0 from daily 3.455 bid) | - | - |  |
| 12-09 18:56Z | 10.0 | 3.0 | 3.4504 | 3.260 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.460 mid 97.5; P >= 98.0 from daily 3.455 bid) | - | - |  |
| 12-09 18:56Z | 10.0 | 3.0 | 3.4504 | 3.320 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.460 mid 97.5; P >= 98.0 from daily 3.455 bid) | - | - |  |
| 12-09 18:56Z | 10.0 | 3.0 | 3.4504 | 3.340 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.460 mid 97.5; P >= 98.0 from daily 3.455 bid) | - | - |  |
| 12-09 18:56Z | 10.0 | 3.0 | 3.4504 | 3.360 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.460 mid 97.5; P >= 98.0 from daily 3.455 bid) | - | - |  |
| 12-09 18:56Z | 10.0 | 3.0 | 3.4504 | 3.380 | Y | 99.0 | 2 | 0.1 | 99.0 | - | beyond-range (nearest daily 3.460 mid 97.5; P >= 98.0 from daily 3.455 bid) | -0.1 | - |  |
| 12-09 18:56Z | 10.0 | 3.0 | 3.4504 | 3.400 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.460 mid 97.5; P >= 98.0 from daily 3.455 bid) | - | - |  |
| 12-09 18:56Z | 10.0 | 3.0 | 3.4504 | 3.420 | Y | 97.0 | 1,104 | 0.2 | 99.0 | - | beyond-range (nearest daily 3.460 mid 97.5; P >= 98.0 from daily 3.455 bid) | 1.8 | - |  |
| 12-09 18:56Z | 10.0 | 3.0 | 3.4504 | 3.500 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.470 mid 17.5; P <= 1.0 from daily 3.480 ask) | - | - |  |
| 12-09 18:56Z | 10.0 | 3.0 | 3.4504 | 3.520 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.470 mid 17.5; P <= 1.0 from daily 3.480 ask) | - | - |  |
| 12-09 18:56Z | 10.0 | 6.0 | 3.4504 | 3.220 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.460 mid 97.5; P >= 98.0 from daily 3.455 bid) | - | - |  |
| 12-09 18:56Z | 10.0 | 6.0 | 3.4504 | 3.260 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.460 mid 97.5; P >= 98.0 from daily 3.455 bid) | - | - |  |
| 12-09 18:56Z | 10.0 | 6.0 | 3.4504 | 3.320 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.460 mid 97.5; P >= 98.0 from daily 3.455 bid) | - | - |  |
| 12-09 18:56Z | 10.0 | 6.0 | 3.4504 | 3.340 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.460 mid 97.5; P >= 98.0 from daily 3.455 bid) | - | - |  |
| 12-09 18:56Z | 10.0 | 6.0 | 3.4504 | 3.360 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.460 mid 97.5; P >= 98.0 from daily 3.455 bid) | - | - |  |
| 12-09 18:56Z | 10.0 | 6.0 | 3.4504 | 3.380 | Y | 99.0 | 2 | 0.1 | 99.0 | - | beyond-range (nearest daily 3.460 mid 97.5; P >= 98.0 from daily 3.455 bid) | -0.1 | - |  |
| 12-09 18:56Z | 10.0 | 6.0 | 3.4504 | 3.520 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.470 mid 17.5; P <= 1.0 from daily 3.480 ask) | - | - |  |
| 12-09 19:27Z | 9.5 | 3.0 | 3.4505 | 3.220 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.460 mid 98.5; P >= 98.0 from daily 3.460 bid) | - | - |  |
| 12-09 19:27Z | 9.5 | 3.0 | 3.4505 | 3.260 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.460 mid 98.5; P >= 98.0 from daily 3.460 bid) | - | - |  |
| 12-09 19:27Z | 9.5 | 3.0 | 3.4505 | 3.320 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.460 mid 98.5; P >= 98.0 from daily 3.460 bid) | - | - |  |
| 12-09 19:27Z | 9.5 | 3.0 | 3.4505 | 3.340 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.460 mid 98.5; P >= 98.0 from daily 3.460 bid) | - | - |  |
| 12-09 19:27Z | 9.5 | 3.0 | 3.4505 | 3.360 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.460 mid 98.5; P >= 98.0 from daily 3.460 bid) | - | - |  |
| 12-09 19:27Z | 9.5 | 3.0 | 3.4505 | 3.380 | Y | 99.0 | 2 | 0.1 | 99.0 | - | beyond-range (nearest daily 3.460 mid 98.5; P >= 98.0 from daily 3.460 bid) | -0.1 | - |  |
| 12-09 19:27Z | 9.5 | 3.0 | 3.4505 | 3.400 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.460 mid 98.5; P >= 98.0 from daily 3.460 bid) | - | - |  |
| 12-09 19:27Z | 9.5 | 3.0 | 3.4505 | 3.420 | Y | 98.0 | 1,029 | 0.1 | 99.0 | - | beyond-range (nearest daily 3.460 mid 98.5; P >= 98.0 from daily 3.460 bid) | 0.9 | - |  |
| 12-09 19:27Z | 9.5 | 3.0 | 3.4505 | 3.500 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.470 mid 14.0; P <= 1.0 from daily 3.480 ask) | - | - |  |
| 12-09 19:27Z | 9.5 | 3.0 | 3.4505 | 3.520 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.470 mid 14.0; P <= 1.0 from daily 3.480 ask) | - | - |  |
| 12-09 19:27Z | 9.5 | 6.0 | 3.4505 | 3.220 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.460 mid 98.5; P >= 98.0 from daily 3.460 bid) | - | - |  |
| 12-09 19:27Z | 9.5 | 6.0 | 3.4505 | 3.260 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.460 mid 98.5; P >= 98.0 from daily 3.460 bid) | - | - |  |
| 12-09 19:27Z | 9.5 | 6.0 | 3.4505 | 3.320 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.460 mid 98.5; P >= 98.0 from daily 3.460 bid) | - | - |  |
| 12-09 19:27Z | 9.5 | 6.0 | 3.4505 | 3.340 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.460 mid 98.5; P >= 98.0 from daily 3.460 bid) | - | - |  |
| 12-09 19:27Z | 9.5 | 6.0 | 3.4505 | 3.360 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.460 mid 98.5; P >= 98.0 from daily 3.460 bid) | - | - |  |
| 12-09 19:27Z | 9.5 | 6.0 | 3.4505 | 3.380 | Y | 99.0 | 2 | 0.1 | 99.0 | - | beyond-range (nearest daily 3.460 mid 98.5; P >= 98.0 from daily 3.460 bid) | -0.1 | - |  |
| 12-09 19:27Z | 9.5 | 6.0 | 3.4505 | 3.520 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.470 mid 14.0; P <= 1.0 from daily 3.480 ask) | - | - |  |
| 12-09 19:57Z | 9.0 | 3.0 | 3.4502 | 3.220 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 71.0; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-09 19:57Z | 9.0 | 3.0 | 3.4502 | 3.260 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 71.0; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-09 19:57Z | 9.0 | 3.0 | 3.4502 | 3.320 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 71.0; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-09 19:57Z | 9.0 | 3.0 | 3.4502 | 3.340 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 71.0; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-09 19:57Z | 9.0 | 3.0 | 3.4502 | 3.360 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 71.0; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-09 19:57Z | 9.0 | 3.0 | 3.4502 | 3.380 | Y | 99.0 | 2 | 0.1 | 99.0 | - | beyond-range (nearest daily 3.465 mid 71.0; P >= 99.0 from daily 3.455 bid) | -0.1 | - |  |
| 12-09 19:57Z | 9.0 | 3.0 | 3.4502 | 3.400 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 71.0; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-09 19:57Z | 9.0 | 3.0 | 3.4502 | 3.420 | Y | 99.0 | 11,244 | 0.1 | 99.0 | - | beyond-range (nearest daily 3.465 mid 71.0; P >= 99.0 from daily 3.455 bid) | -0.1 | - |  |
| 12-09 19:57Z | 9.0 | 3.0 | 3.4502 | 3.500 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.470 mid 12.0; P <= 1.0 from daily 3.480 ask) | - | - |  |
| 12-09 19:57Z | 9.0 | 3.0 | 3.4502 | 3.520 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.470 mid 12.0; P <= 1.0 from daily 3.480 ask) | - | - |  |
| 12-09 19:57Z | 9.0 | 6.0 | 3.4502 | 3.220 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 71.0; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-09 19:57Z | 9.0 | 6.0 | 3.4502 | 3.260 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 71.0; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-09 19:57Z | 9.0 | 6.0 | 3.4502 | 3.320 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 71.0; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-09 19:57Z | 9.0 | 6.0 | 3.4502 | 3.340 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 71.0; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-09 19:57Z | 9.0 | 6.0 | 3.4502 | 3.360 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 71.0; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-09 19:57Z | 9.0 | 6.0 | 3.4502 | 3.380 | Y | 99.0 | 2 | 0.1 | 99.0 | - | beyond-range (nearest daily 3.465 mid 71.0; P >= 99.0 from daily 3.455 bid) | -0.1 | - |  |
| 12-09 19:57Z | 9.0 | 6.0 | 3.4502 | 3.520 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.470 mid 12.0; P <= 1.0 from daily 3.480 ask) | - | - |  |
| 12-09 20:28Z | 8.5 | 3.0 | 3.4498 | 3.220 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 68.5; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-09 20:28Z | 8.5 | 3.0 | 3.4498 | 3.260 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 68.5; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-09 20:28Z | 8.5 | 3.0 | 3.4498 | 3.320 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 68.5; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-09 20:28Z | 8.5 | 3.0 | 3.4498 | 3.340 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 68.5; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-09 20:28Z | 8.5 | 3.0 | 3.4498 | 3.360 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 68.5; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-09 20:28Z | 8.5 | 3.0 | 3.4498 | 3.380 | Y | 99.0 | 2 | 0.1 | 99.0 | - | beyond-range (nearest daily 3.465 mid 68.5; P >= 99.0 from daily 3.455 bid) | -0.1 | - |  |
| 12-09 20:28Z | 8.5 | 3.0 | 3.4498 | 3.400 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 68.5; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-09 20:28Z | 8.5 | 3.0 | 3.4498 | 3.480 | N | 92.0 | 2,052 | 0.5 | 1.0 | - | beyond-range (nearest daily 3.470 mid 6.5; P <= 1.0 from daily 3.480 ask) | 6.5 | - | YES |
| 12-09 20:28Z | 8.5 | 3.0 | 3.4498 | 3.500 | N | 99.0 | 177 | 0.1 | 1.0 | - | beyond-range (nearest daily 3.470 mid 6.5; P <= 1.0 from daily 3.480 ask) | -0.1 | - |  |
| 12-09 20:28Z | 8.5 | 3.0 | 3.4498 | 3.520 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.470 mid 6.5; P <= 1.0 from daily 3.480 ask) | - | - |  |
| 12-09 20:28Z | 8.5 | 6.0 | 3.4498 | 3.220 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 68.5; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-09 20:28Z | 8.5 | 6.0 | 3.4498 | 3.260 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 68.5; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-09 20:28Z | 8.5 | 6.0 | 3.4498 | 3.320 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 68.5; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-09 20:28Z | 8.5 | 6.0 | 3.4498 | 3.340 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 68.5; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-09 20:28Z | 8.5 | 6.0 | 3.4498 | 3.360 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 68.5; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-09 20:28Z | 8.5 | 6.0 | 3.4498 | 3.380 | Y | 99.0 | 2 | 0.1 | 99.0 | - | beyond-range (nearest daily 3.465 mid 68.5; P >= 99.0 from daily 3.455 bid) | -0.1 | - |  |
| 12-09 20:28Z | 8.5 | 6.0 | 3.4498 | 3.520 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.470 mid 6.5; P <= 1.0 from daily 3.480 ask) | - | - |  |
| 12-09 20:58Z | 8.0 | 3.0 | 3.4501 | 3.220 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 55.5; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-09 20:58Z | 8.0 | 3.0 | 3.4501 | 3.260 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 55.5; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-09 20:58Z | 8.0 | 3.0 | 3.4501 | 3.320 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 55.5; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-09 20:58Z | 8.0 | 3.0 | 3.4501 | 3.340 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 55.5; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-09 20:58Z | 8.0 | 3.0 | 3.4501 | 3.360 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 55.5; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-09 20:58Z | 8.0 | 3.0 | 3.4501 | 3.380 | Y | 99.0 | 2 | 0.1 | 99.0 | - | beyond-range (nearest daily 3.465 mid 55.5; P >= 99.0 from daily 3.455 bid) | -0.1 | - |  |
| 12-09 20:58Z | 8.0 | 3.0 | 3.4501 | 3.400 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 55.5; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-09 20:58Z | 8.0 | 3.0 | 3.4501 | 3.420 | Y | 96.0 | 2,073 | 0.3 | 99.0 | - | beyond-range (nearest daily 3.465 mid 55.5; P >= 99.0 from daily 3.455 bid) | 2.7 | - | YES |
| 12-09 20:58Z | 8.0 | 3.0 | 3.4501 | 3.500 | N | 99.0 | 177 | 0.1 | 1.0 | - | beyond-range (nearest daily 3.470 mid 4.5; P <= 1.0 from daily 3.480 ask) | -0.1 | - |  |
| 12-09 20:58Z | 8.0 | 3.0 | 3.4501 | 3.520 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.470 mid 4.5; P <= 1.0 from daily 3.480 ask) | - | - |  |
| 12-09 20:58Z | 8.0 | 6.0 | 3.4501 | 3.220 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 55.5; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-09 20:58Z | 8.0 | 6.0 | 3.4501 | 3.260 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 55.5; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-09 20:58Z | 8.0 | 6.0 | 3.4501 | 3.320 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 55.5; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-09 20:58Z | 8.0 | 6.0 | 3.4501 | 3.340 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 55.5; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-09 20:58Z | 8.0 | 6.0 | 3.4501 | 3.360 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 55.5; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-09 20:58Z | 8.0 | 6.0 | 3.4501 | 3.380 | Y | 99.0 | 2 | 0.1 | 99.0 | - | beyond-range (nearest daily 3.465 mid 55.5; P >= 99.0 from daily 3.455 bid) | -0.1 | - |  |
| 12-09 20:58Z | 8.0 | 6.0 | 3.4501 | 3.520 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.470 mid 4.5; P <= 1.0 from daily 3.480 ask) | - | - |  |
| 12-09 21:29Z | 7.5 | 3.0 | 3.4500 | 3.220 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 60.5; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-09 21:29Z | 7.5 | 3.0 | 3.4500 | 3.260 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 60.5; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-09 21:29Z | 7.5 | 3.0 | 3.4500 | 3.320 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 60.5; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-09 21:29Z | 7.5 | 3.0 | 3.4500 | 3.340 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 60.5; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-09 21:29Z | 7.5 | 3.0 | 3.4500 | 3.360 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 60.5; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-09 21:29Z | 7.5 | 3.0 | 3.4500 | 3.380 | Y | 99.0 | 2 | 0.1 | 99.0 | - | beyond-range (nearest daily 3.465 mid 60.5; P >= 99.0 from daily 3.455 bid) | -0.1 | - |  |
| 12-09 21:29Z | 7.5 | 3.0 | 3.4500 | 3.400 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 60.5; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-09 21:29Z | 7.5 | 3.0 | 3.4500 | 3.420 | Y | 96.0 | 2,073 | 0.3 | 99.0 | - | beyond-range (nearest daily 3.465 mid 60.5; P >= 99.0 from daily 3.455 bid) | 2.7 | - | YES |
| 12-09 21:29Z | 7.5 | 3.0 | 3.4500 | 3.500 | N | 99.0 | 177 | 0.1 | 1.0 | - | beyond-range (nearest daily 3.470 mid 4.5; P <= 1.0 from daily 3.480 ask) | -0.1 | - |  |
| 12-09 21:29Z | 7.5 | 3.0 | 3.4500 | 3.520 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.470 mid 4.5; P <= 1.0 from daily 3.480 ask) | - | - |  |
| 12-09 21:29Z | 7.5 | 6.0 | 3.4500 | 3.220 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 60.5; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-09 21:29Z | 7.5 | 6.0 | 3.4500 | 3.260 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 60.5; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-09 21:29Z | 7.5 | 6.0 | 3.4500 | 3.320 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 60.5; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-09 21:29Z | 7.5 | 6.0 | 3.4500 | 3.340 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 60.5; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-09 21:29Z | 7.5 | 6.0 | 3.4500 | 3.360 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 60.5; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-09 21:29Z | 7.5 | 6.0 | 3.4500 | 3.380 | Y | 99.0 | 2 | 0.1 | 99.0 | - | beyond-range (nearest daily 3.465 mid 60.5; P >= 99.0 from daily 3.455 bid) | -0.1 | - |  |
| 12-09 21:29Z | 7.5 | 6.0 | 3.4500 | 3.520 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.470 mid 4.5; P <= 1.0 from daily 3.480 ask) | - | - |  |
| 12-09 21:59Z | 7.0 | 3.0 | 3.4498 | 3.220 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 45.5; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-09 21:59Z | 7.0 | 3.0 | 3.4498 | 3.260 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 45.5; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-09 21:59Z | 7.0 | 3.0 | 3.4498 | 3.320 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 45.5; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-09 21:59Z | 7.0 | 3.0 | 3.4498 | 3.340 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 45.5; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-09 21:59Z | 7.0 | 3.0 | 3.4498 | 3.360 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 45.5; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-09 21:59Z | 7.0 | 3.0 | 3.4498 | 3.380 | Y | 99.0 | 2 | 0.1 | 99.0 | - | beyond-range (nearest daily 3.465 mid 45.5; P >= 99.0 from daily 3.455 bid) | -0.1 | - |  |
| 12-09 21:59Z | 7.0 | 3.0 | 3.4498 | 3.400 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 45.5; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-09 21:59Z | 7.0 | 3.0 | 3.4498 | 3.480 | N | 94.0 | 2,042 | 0.4 | 1.0 | - | beyond-range (nearest daily 3.470 mid 3.0; P <= 1.0 from daily 3.475 ask) | 4.6 | - | YES |
| 12-09 21:59Z | 7.0 | 3.0 | 3.4498 | 3.500 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.470 mid 3.0; P <= 1.0 from daily 3.475 ask) | - | - |  |
| 12-09 21:59Z | 7.0 | 3.0 | 3.4498 | 3.520 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.470 mid 3.0; P <= 1.0 from daily 3.475 ask) | - | - |  |
| 12-09 21:59Z | 7.0 | 6.0 | 3.4498 | 3.220 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 45.5; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-09 21:59Z | 7.0 | 6.0 | 3.4498 | 3.260 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 45.5; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-09 21:59Z | 7.0 | 6.0 | 3.4498 | 3.320 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 45.5; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-09 21:59Z | 7.0 | 6.0 | 3.4498 | 3.340 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 45.5; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-09 21:59Z | 7.0 | 6.0 | 3.4498 | 3.360 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 45.5; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-09 21:59Z | 7.0 | 6.0 | 3.4498 | 3.380 | Y | 99.0 | 2 | 0.1 | 99.0 | - | beyond-range (nearest daily 3.465 mid 45.5; P >= 99.0 from daily 3.455 bid) | -0.1 | - |  |
| 12-09 21:59Z | 7.0 | 6.0 | 3.4498 | 3.520 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.470 mid 3.0; P <= 1.0 from daily 3.475 ask) | - | - |  |
| 12-09 22:30Z | 6.5 | 3.0 | 3.4498 | 3.220 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 34.0; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-09 22:30Z | 6.5 | 3.0 | 3.4498 | 3.260 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 34.0; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-09 22:30Z | 6.5 | 3.0 | 3.4498 | 3.320 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 34.0; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-09 22:30Z | 6.5 | 3.0 | 3.4498 | 3.340 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 34.0; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-09 22:30Z | 6.5 | 3.0 | 3.4498 | 3.360 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 34.0; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-09 22:30Z | 6.5 | 3.0 | 3.4498 | 3.380 | Y | 99.0 | 2 | 0.1 | 99.0 | - | beyond-range (nearest daily 3.465 mid 34.0; P >= 99.0 from daily 3.455 bid) | -0.1 | - |  |
| 12-09 22:30Z | 6.5 | 3.0 | 3.4498 | 3.400 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 34.0; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-09 22:30Z | 6.5 | 3.0 | 3.4498 | 3.480 | N | 97.0 | 3,010 | 0.2 | 1.0 | - | beyond-range (nearest daily 3.470 mid 4.5; P <= 1.0 from daily 3.475 ask) | 1.8 | - |  |
| 12-09 22:30Z | 6.5 | 3.0 | 3.4498 | 3.500 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.470 mid 4.5; P <= 1.0 from daily 3.475 ask) | - | - |  |
| 12-09 22:30Z | 6.5 | 3.0 | 3.4498 | 3.520 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.470 mid 4.5; P <= 1.0 from daily 3.475 ask) | - | - |  |
| 12-09 22:30Z | 6.5 | 6.0 | 3.4498 | 3.220 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 34.0; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-09 22:30Z | 6.5 | 6.0 | 3.4498 | 3.260 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 34.0; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-09 22:30Z | 6.5 | 6.0 | 3.4498 | 3.320 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 34.0; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-09 22:30Z | 6.5 | 6.0 | 3.4498 | 3.340 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 34.0; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-09 22:30Z | 6.5 | 6.0 | 3.4498 | 3.360 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 34.0; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-09 22:30Z | 6.5 | 6.0 | 3.4498 | 3.380 | Y | 99.0 | 2 | 0.1 | 99.0 | - | beyond-range (nearest daily 3.465 mid 34.0; P >= 99.0 from daily 3.455 bid) | -0.1 | - |  |
| 12-09 22:30Z | 6.5 | 6.0 | 3.4498 | 3.520 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.470 mid 4.5; P <= 1.0 from daily 3.475 ask) | - | - |  |
| 12-09 23:00Z | 6.0 | 3.0 | 3.4495 | 3.220 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.460 mid 98.5; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-09 23:00Z | 6.0 | 3.0 | 3.4495 | 3.260 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.460 mid 98.5; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-09 23:00Z | 6.0 | 3.0 | 3.4495 | 3.320 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.460 mid 98.5; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-09 23:00Z | 6.0 | 3.0 | 3.4495 | 3.340 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.460 mid 98.5; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-09 23:00Z | 6.0 | 3.0 | 3.4495 | 3.360 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.460 mid 98.5; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-09 23:00Z | 6.0 | 3.0 | 3.4495 | 3.380 | Y | 99.0 | 2 | 0.1 | 99.0 | - | beyond-range (nearest daily 3.460 mid 98.5; P >= 99.0 from daily 3.455 bid) | -0.1 | - |  |
| 12-09 23:00Z | 6.0 | 3.0 | 3.4495 | 3.400 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.460 mid 98.5; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-09 23:00Z | 6.0 | 3.0 | 3.4495 | 3.480 | N | 97.0 | 3,010 | 0.2 | 1.0 | - | beyond-range (nearest daily 3.470 mid 3.5; P <= 1.0 from daily 3.475 ask) | 1.8 | - |  |
| 12-09 23:00Z | 6.0 | 3.0 | 3.4495 | 3.500 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.470 mid 3.5; P <= 1.0 from daily 3.475 ask) | - | - |  |
| 12-09 23:00Z | 6.0 | 3.0 | 3.4495 | 3.540 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.470 mid 3.5; P <= 1.0 from daily 3.475 ask) | - | - |  |
| 12-09 23:00Z | 6.0 | 6.0 | 3.4495 | 3.220 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.460 mid 98.5; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-09 23:00Z | 6.0 | 6.0 | 3.4495 | 3.260 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.460 mid 98.5; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-09 23:00Z | 6.0 | 6.0 | 3.4495 | 3.320 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.460 mid 98.5; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-09 23:00Z | 6.0 | 6.0 | 3.4495 | 3.340 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.460 mid 98.5; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-09 23:00Z | 6.0 | 6.0 | 3.4495 | 3.360 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.460 mid 98.5; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-09 23:00Z | 6.0 | 6.0 | 3.4495 | 3.380 | Y | 99.0 | 2 | 0.1 | 99.0 | - | beyond-range (nearest daily 3.460 mid 98.5; P >= 99.0 from daily 3.455 bid) | -0.1 | - |  |
| 12-09 23:00Z | 6.0 | 6.0 | 3.4495 | 3.540 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.470 mid 3.5; P <= 1.0 from daily 3.475 ask) | - | - |  |
| 12-09 23:31Z | 5.5 | 3.0 | 3.4477 | 3.220 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.460 mid 98.5; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-09 23:31Z | 5.5 | 3.0 | 3.4477 | 3.260 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.460 mid 98.5; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-09 23:31Z | 5.5 | 3.0 | 3.4477 | 3.320 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.460 mid 98.5; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-09 23:31Z | 5.5 | 3.0 | 3.4477 | 3.340 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.460 mid 98.5; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-09 23:31Z | 5.5 | 3.0 | 3.4477 | 3.360 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.460 mid 98.5; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-09 23:31Z | 5.5 | 3.0 | 3.4477 | 3.380 | Y | 99.0 | 2 | 0.1 | 99.0 | - | beyond-range (nearest daily 3.460 mid 98.5; P >= 99.0 from daily 3.455 bid) | -0.1 | - |  |
| 12-09 23:31Z | 5.5 | 3.0 | 3.4477 | 3.400 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.460 mid 98.5; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-09 23:31Z | 5.5 | 3.0 | 3.4477 | 3.480 | N | 97.0 | 3,010 | 0.2 | 1.0 | - | beyond-range (nearest daily 3.465 mid 11.5; P <= 1.0 from daily 3.475 ask) | 1.8 | - |  |
| 12-09 23:31Z | 5.5 | 3.0 | 3.4477 | 3.500 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.465 mid 11.5; P <= 1.0 from daily 3.475 ask) | - | - |  |
| 12-09 23:31Z | 5.5 | 3.0 | 3.4477 | 3.540 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.465 mid 11.5; P <= 1.0 from daily 3.475 ask) | - | - |  |
| 12-09 23:31Z | 5.5 | 6.0 | 3.4477 | 3.220 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.460 mid 98.5; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-09 23:31Z | 5.5 | 6.0 | 3.4477 | 3.260 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.460 mid 98.5; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-09 23:31Z | 5.5 | 6.0 | 3.4477 | 3.320 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.460 mid 98.5; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-09 23:31Z | 5.5 | 6.0 | 3.4477 | 3.340 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.460 mid 98.5; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-09 23:31Z | 5.5 | 6.0 | 3.4477 | 3.360 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.460 mid 98.5; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-09 23:31Z | 5.5 | 6.0 | 3.4477 | 3.380 | Y | 99.0 | 2 | 0.1 | 99.0 | - | beyond-range (nearest daily 3.460 mid 98.5; P >= 99.0 from daily 3.455 bid) | -0.1 | - |  |
| 12-09 23:31Z | 5.5 | 6.0 | 3.4477 | 3.540 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.465 mid 11.5; P <= 1.0 from daily 3.475 ask) | - | - |  |
| 12-10 00:01Z | 5.0 | 3.0 | 3.4458 | 3.220 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 6.5; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-10 00:01Z | 5.0 | 3.0 | 3.4458 | 3.260 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 6.5; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-10 00:01Z | 5.0 | 3.0 | 3.4458 | 3.320 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 6.5; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-10 00:01Z | 5.0 | 3.0 | 3.4458 | 3.340 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 6.5; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-10 00:01Z | 5.0 | 3.0 | 3.4458 | 3.360 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 6.5; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-10 00:01Z | 5.0 | 3.0 | 3.4458 | 3.380 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 6.5; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-10 00:01Z | 5.0 | 3.0 | 3.4458 | 3.400 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 6.5; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-10 00:01Z | 5.0 | 3.0 | 3.4458 | 3.480 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.465 mid 6.5; P <= 1.0 from daily 3.470 ask) | - | - |  |
| 12-10 00:01Z | 5.0 | 3.0 | 3.4458 | 3.500 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.465 mid 6.5; P <= 1.0 from daily 3.470 ask) | - | - |  |
| 12-10 00:01Z | 5.0 | 3.0 | 3.4458 | 3.540 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.465 mid 6.5; P <= 1.0 from daily 3.470 ask) | - | - |  |
| 12-10 00:01Z | 5.0 | 6.0 | 3.4458 | 3.220 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 6.5; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-10 00:01Z | 5.0 | 6.0 | 3.4458 | 3.260 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 6.5; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-10 00:01Z | 5.0 | 6.0 | 3.4458 | 3.320 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 6.5; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-10 00:01Z | 5.0 | 6.0 | 3.4458 | 3.340 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 6.5; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-10 00:01Z | 5.0 | 6.0 | 3.4458 | 3.360 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 6.5; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-10 00:01Z | 5.0 | 6.0 | 3.4458 | 3.380 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 6.5; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-10 00:01Z | 5.0 | 6.0 | 3.4458 | 3.540 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.465 mid 6.5; P <= 1.0 from daily 3.470 ask) | - | - |  |
| 12-10 00:32Z | 4.4 | 3.0 | 3.4458 | 3.220 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 8.5; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-10 00:32Z | 4.4 | 3.0 | 3.4458 | 3.260 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 8.5; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-10 00:32Z | 4.4 | 3.0 | 3.4458 | 3.320 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 8.5; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-10 00:32Z | 4.4 | 3.0 | 3.4458 | 3.340 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 8.5; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-10 00:32Z | 4.4 | 3.0 | 3.4458 | 3.360 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 8.5; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-10 00:32Z | 4.4 | 3.0 | 3.4458 | 3.380 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 8.5; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-10 00:32Z | 4.4 | 3.0 | 3.4458 | 3.400 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 8.5; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-10 00:32Z | 4.4 | 3.0 | 3.4458 | 3.480 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.465 mid 8.5; P <= 1.0 from daily 3.475 ask) | - | - |  |
| 12-10 00:32Z | 4.4 | 3.0 | 3.4458 | 3.500 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.465 mid 8.5; P <= 1.0 from daily 3.475 ask) | - | - |  |
| 12-10 00:32Z | 4.4 | 3.0 | 3.4458 | 3.540 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.465 mid 8.5; P <= 1.0 from daily 3.475 ask) | - | - |  |
| 12-10 00:32Z | 4.4 | 6.0 | 3.4458 | 3.220 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 8.5; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-10 00:32Z | 4.4 | 6.0 | 3.4458 | 3.260 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 8.5; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-10 00:32Z | 4.4 | 6.0 | 3.4458 | 3.320 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 8.5; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-10 00:32Z | 4.4 | 6.0 | 3.4458 | 3.340 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 8.5; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-10 00:32Z | 4.4 | 6.0 | 3.4458 | 3.360 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 8.5; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-10 00:32Z | 4.4 | 6.0 | 3.4458 | 3.380 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 8.5; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-10 00:32Z | 4.4 | 6.0 | 3.4458 | 3.540 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.465 mid 8.5; P <= 1.0 from daily 3.475 ask) | - | - |  |
| 12-10 01:02Z | 3.9 | 3.0 | 3.4454 | 3.260 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 11.5; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-10 01:02Z | 3.9 | 3.0 | 3.4454 | 3.320 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 11.5; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-10 01:02Z | 3.9 | 3.0 | 3.4454 | 3.340 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 11.5; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-10 01:02Z | 3.9 | 3.0 | 3.4454 | 3.360 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 11.5; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-10 01:02Z | 3.9 | 3.0 | 3.4454 | 3.380 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 11.5; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-10 01:02Z | 3.9 | 3.0 | 3.4454 | 3.400 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 11.5; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-10 01:02Z | 3.9 | 3.0 | 3.4454 | 3.480 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.465 mid 11.5; P <= 1.0 from daily 3.480 ask) | - | - |  |
| 12-10 01:02Z | 3.9 | 3.0 | 3.4454 | 3.500 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.465 mid 11.5; P <= 1.0 from daily 3.480 ask) | - | - |  |
| 12-10 01:02Z | 3.9 | 3.0 | 3.4454 | 3.540 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.465 mid 11.5; P <= 1.0 from daily 3.480 ask) | - | - |  |
| 12-10 01:02Z | 3.9 | 6.0 | 3.4454 | 3.260 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 11.5; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-10 01:02Z | 3.9 | 6.0 | 3.4454 | 3.320 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 11.5; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-10 01:02Z | 3.9 | 6.0 | 3.4454 | 3.340 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 11.5; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-10 01:02Z | 3.9 | 6.0 | 3.4454 | 3.360 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 11.5; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-10 01:02Z | 3.9 | 6.0 | 3.4454 | 3.380 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 11.5; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-10 01:02Z | 3.9 | 6.0 | 3.4454 | 3.540 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.465 mid 11.5; P <= 1.0 from daily 3.480 ask) | - | - |  |
| 12-10 01:32Z | 3.4 | 3.0 | 3.4450 | 3.260 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 12.5; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-10 01:32Z | 3.4 | 3.0 | 3.4450 | 3.320 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 12.5; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-10 01:32Z | 3.4 | 3.0 | 3.4450 | 3.340 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 12.5; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-10 01:32Z | 3.4 | 3.0 | 3.4450 | 3.360 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 12.5; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-10 01:32Z | 3.4 | 3.0 | 3.4450 | 3.380 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 12.5; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-10 01:32Z | 3.4 | 3.0 | 3.4450 | 3.400 | Y | 99.0 | 2,000 | 0.1 | 99.0 | - | beyond-range (nearest daily 3.465 mid 12.5; P >= 99.0 from daily 3.455 bid) | -0.1 | - |  |
| 12-10 01:32Z | 3.4 | 3.0 | 3.4450 | 3.480 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.465 mid 12.5; P <= 1.0 from daily 3.475 ask) | - | - |  |
| 12-10 01:32Z | 3.4 | 3.0 | 3.4450 | 3.500 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.465 mid 12.5; P <= 1.0 from daily 3.475 ask) | - | - |  |
| 12-10 01:32Z | 3.4 | 3.0 | 3.4450 | 3.540 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.465 mid 12.5; P <= 1.0 from daily 3.475 ask) | - | - |  |
| 12-10 01:32Z | 3.4 | 6.0 | 3.4450 | 3.260 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 12.5; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-10 01:32Z | 3.4 | 6.0 | 3.4450 | 3.320 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 12.5; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-10 01:32Z | 3.4 | 6.0 | 3.4450 | 3.340 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 12.5; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-10 01:32Z | 3.4 | 6.0 | 3.4450 | 3.360 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 12.5; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-10 01:32Z | 3.4 | 6.0 | 3.4450 | 3.380 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 12.5; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-10 01:32Z | 3.4 | 6.0 | 3.4450 | 3.540 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.465 mid 12.5; P <= 1.0 from daily 3.475 ask) | - | - |  |
| 12-10 02:03Z | 2.9 | 3.0 | 3.4440 | 3.260 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 8.5; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-10 02:03Z | 2.9 | 3.0 | 3.4440 | 3.320 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 8.5; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-10 02:03Z | 2.9 | 3.0 | 3.4440 | 3.340 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 8.5; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-10 02:03Z | 2.9 | 3.0 | 3.4440 | 3.360 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 8.5; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-10 02:03Z | 2.9 | 3.0 | 3.4440 | 3.380 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 8.5; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-10 02:03Z | 2.9 | 3.0 | 3.4440 | 3.400 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 8.5; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-10 02:03Z | 2.9 | 3.0 | 3.4440 | 3.480 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.465 mid 8.5; P <= 1.0 from daily 3.480 ask) | - | - |  |
| 12-10 02:03Z | 2.9 | 3.0 | 3.4440 | 3.500 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.465 mid 8.5; P <= 1.0 from daily 3.480 ask) | - | - |  |
| 12-10 02:03Z | 2.9 | 3.0 | 3.4440 | 3.540 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.465 mid 8.5; P <= 1.0 from daily 3.480 ask) | - | - |  |
| 12-10 02:03Z | 2.9 | 6.0 | 3.4440 | 3.260 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 8.5; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-10 02:03Z | 2.9 | 6.0 | 3.4440 | 3.320 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 8.5; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-10 02:03Z | 2.9 | 6.0 | 3.4440 | 3.340 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 8.5; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-10 02:03Z | 2.9 | 6.0 | 3.4440 | 3.360 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 8.5; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-10 02:03Z | 2.9 | 6.0 | 3.4440 | 3.380 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 8.5; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-10 02:03Z | 2.9 | 6.0 | 3.4440 | 3.540 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.465 mid 8.5; P <= 1.0 from daily 3.480 ask) | - | - |  |
| 12-10 02:34Z | 2.4 | 3.0 | 3.4442 | 3.260 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 6.5; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-10 02:34Z | 2.4 | 3.0 | 3.4442 | 3.320 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 6.5; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-10 02:34Z | 2.4 | 3.0 | 3.4442 | 3.340 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 6.5; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-10 02:34Z | 2.4 | 3.0 | 3.4442 | 3.360 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 6.5; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-10 02:34Z | 2.4 | 3.0 | 3.4442 | 3.380 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 6.5; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-10 02:34Z | 2.4 | 3.0 | 3.4442 | 3.400 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 6.5; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-10 02:34Z | 2.4 | 3.0 | 3.4442 | 3.480 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.465 mid 6.5; P <= 1.0 from daily 3.480 ask) | - | - |  |
| 12-10 02:34Z | 2.4 | 3.0 | 3.4442 | 3.500 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.465 mid 6.5; P <= 1.0 from daily 3.480 ask) | - | - |  |
| 12-10 02:34Z | 2.4 | 3.0 | 3.4442 | 3.540 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.465 mid 6.5; P <= 1.0 from daily 3.480 ask) | - | - |  |
| 12-10 02:34Z | 2.4 | 6.0 | 3.4442 | 3.260 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 6.5; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-10 02:34Z | 2.4 | 6.0 | 3.4442 | 3.320 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 6.5; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-10 02:34Z | 2.4 | 6.0 | 3.4442 | 3.340 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 6.5; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-10 02:34Z | 2.4 | 6.0 | 3.4442 | 3.360 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 6.5; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-10 02:34Z | 2.4 | 6.0 | 3.4442 | 3.380 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 6.5; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-10 02:34Z | 2.4 | 6.0 | 3.4442 | 3.540 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.465 mid 6.5; P <= 1.0 from daily 3.480 ask) | - | - |  |
| 12-10 03:04Z | 1.9 | 3.0 | 3.4447 | 3.260 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 5.5; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-10 03:04Z | 1.9 | 3.0 | 3.4447 | 3.320 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 5.5; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-10 03:04Z | 1.9 | 3.0 | 3.4447 | 3.340 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 5.5; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-10 03:04Z | 1.9 | 3.0 | 3.4447 | 3.360 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 5.5; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-10 03:04Z | 1.9 | 3.0 | 3.4447 | 3.380 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 5.5; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-10 03:04Z | 1.9 | 3.0 | 3.4447 | 3.400 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 5.5; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-10 03:04Z | 1.9 | 3.0 | 3.4447 | 3.480 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.465 mid 5.5; P <= 1.0 from daily 3.480 ask) | - | - |  |
| 12-10 03:04Z | 1.9 | 3.0 | 3.4447 | 3.500 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.465 mid 5.5; P <= 1.0 from daily 3.480 ask) | - | - |  |
| 12-10 03:04Z | 1.9 | 3.0 | 3.4447 | 3.540 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.465 mid 5.5; P <= 1.0 from daily 3.480 ask) | - | - |  |
| 12-10 03:04Z | 1.9 | 6.0 | 3.4447 | 3.260 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 5.5; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-10 03:04Z | 1.9 | 6.0 | 3.4447 | 3.320 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 5.5; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-10 03:04Z | 1.9 | 6.0 | 3.4447 | 3.340 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 5.5; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-10 03:04Z | 1.9 | 6.0 | 3.4447 | 3.360 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 5.5; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-10 03:04Z | 1.9 | 6.0 | 3.4447 | 3.380 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 5.5; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-10 03:04Z | 1.9 | 6.0 | 3.4447 | 3.540 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.465 mid 5.5; P <= 1.0 from daily 3.480 ask) | - | - |  |
| 12-10 03:36Z | 1.4 | 3.0 | 3.4418 | 3.260 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 6.0; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-10 03:36Z | 1.4 | 3.0 | 3.4418 | 3.320 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 6.0; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-10 03:36Z | 1.4 | 3.0 | 3.4418 | 3.340 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 6.0; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-10 03:36Z | 1.4 | 3.0 | 3.4418 | 3.360 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 6.0; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-10 03:36Z | 1.4 | 3.0 | 3.4418 | 3.380 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 6.0; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-10 03:36Z | 1.4 | 3.0 | 3.4418 | 3.400 | Y | 99.0 | 2,000 | 0.1 | 99.0 | - | beyond-range (nearest daily 3.465 mid 6.0; P >= 99.0 from daily 3.455 bid) | -0.1 | - |  |
| 12-10 03:36Z | 1.4 | 3.0 | 3.4418 | 3.480 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.465 mid 6.0; P <= 1.0 from daily 3.480 ask) | - | - |  |
| 12-10 03:36Z | 1.4 | 3.0 | 3.4418 | 3.500 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.465 mid 6.0; P <= 1.0 from daily 3.480 ask) | - | - |  |
| 12-10 03:36Z | 1.4 | 3.0 | 3.4418 | 3.540 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.465 mid 6.0; P <= 1.0 from daily 3.480 ask) | - | - |  |
| 12-10 03:36Z | 1.4 | 6.0 | 3.4418 | 3.260 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 6.0; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-10 03:36Z | 1.4 | 6.0 | 3.4418 | 3.320 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 6.0; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-10 03:36Z | 1.4 | 6.0 | 3.4418 | 3.340 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 6.0; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-10 03:36Z | 1.4 | 6.0 | 3.4418 | 3.360 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 6.0; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-10 03:36Z | 1.4 | 6.0 | 3.4418 | 3.380 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 6.0; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-10 03:36Z | 1.4 | 6.0 | 3.4418 | 3.540 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.465 mid 6.0; P <= 1.0 from daily 3.480 ask) | - | - |  |
| 12-10 04:07Z | 0.9 | 3.0 | 3.4421 | 3.260 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 2.5; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-10 04:07Z | 0.9 | 3.0 | 3.4421 | 3.320 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 2.5; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-10 04:07Z | 0.9 | 3.0 | 3.4421 | 3.340 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 2.5; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-10 04:07Z | 0.9 | 3.0 | 3.4421 | 3.360 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 2.5; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-10 04:07Z | 0.9 | 3.0 | 3.4421 | 3.380 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 2.5; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-10 04:07Z | 0.9 | 3.0 | 3.4421 | 3.400 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 2.5; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-10 04:07Z | 0.9 | 3.0 | 3.4421 | 3.480 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.465 mid 2.5; P <= 1.0 from daily 3.470 ask) | - | - |  |
| 12-10 04:07Z | 0.9 | 3.0 | 3.4421 | 3.500 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.465 mid 2.5; P <= 1.0 from daily 3.470 ask) | - | - |  |
| 12-10 04:07Z | 0.9 | 3.0 | 3.4421 | 3.540 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.465 mid 2.5; P <= 1.0 from daily 3.470 ask) | - | - |  |
| 12-10 04:07Z | 0.9 | 6.0 | 3.4421 | 3.260 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 2.5; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-10 04:07Z | 0.9 | 6.0 | 3.4421 | 3.320 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 2.5; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-10 04:07Z | 0.9 | 6.0 | 3.4421 | 3.340 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 2.5; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-10 04:07Z | 0.9 | 6.0 | 3.4421 | 3.360 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 2.5; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-10 04:07Z | 0.9 | 6.0 | 3.4421 | 3.380 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 2.5; P >= 99.0 from daily 3.455 bid) | - | - |  |
| 12-10 04:07Z | 0.9 | 6.0 | 3.4421 | 3.540 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.465 mid 2.5; P <= 1.0 from daily 3.470 ask) | - | - |  |
| 12-10 04:37Z | 0.4 | 3.0 | 3.4425 | 3.260 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 1.5; P >= 99.0 from daily 3.460 bid) | - | - |  |
| 12-10 04:37Z | 0.4 | 3.0 | 3.4425 | 3.320 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 1.5; P >= 99.0 from daily 3.460 bid) | - | - |  |
| 12-10 04:37Z | 0.4 | 3.0 | 3.4425 | 3.340 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 1.5; P >= 99.0 from daily 3.460 bid) | - | - |  |
| 12-10 04:37Z | 0.4 | 3.0 | 3.4425 | 3.360 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 1.5; P >= 99.0 from daily 3.460 bid) | - | - |  |
| 12-10 04:37Z | 0.4 | 3.0 | 3.4425 | 3.380 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 1.5; P >= 99.0 from daily 3.460 bid) | - | - |  |
| 12-10 04:37Z | 0.4 | 3.0 | 3.4425 | 3.400 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 1.5; P >= 99.0 from daily 3.460 bid) | - | - |  |
| 12-10 04:37Z | 0.4 | 3.0 | 3.4425 | 3.480 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.465 mid 1.5; P <= 1.0 from daily 3.475 ask) | - | - |  |
| 12-10 04:37Z | 0.4 | 3.0 | 3.4425 | 3.500 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.465 mid 1.5; P <= 1.0 from daily 3.475 ask) | - | - |  |
| 12-10 04:37Z | 0.4 | 3.0 | 3.4425 | 3.540 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.465 mid 1.5; P <= 1.0 from daily 3.475 ask) | - | - |  |
| 12-10 04:37Z | 0.4 | 6.0 | 3.4425 | 3.260 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 1.5; P >= 99.0 from daily 3.460 bid) | - | - |  |
| 12-10 04:37Z | 0.4 | 6.0 | 3.4425 | 3.320 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 1.5; P >= 99.0 from daily 3.460 bid) | - | - |  |
| 12-10 04:37Z | 0.4 | 6.0 | 3.4425 | 3.340 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 1.5; P >= 99.0 from daily 3.460 bid) | - | - |  |
| 12-10 04:37Z | 0.4 | 6.0 | 3.4425 | 3.360 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 1.5; P >= 99.0 from daily 3.460 bid) | - | - |  |
| 12-10 04:37Z | 0.4 | 6.0 | 3.4425 | 3.380 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.465 mid 1.5; P >= 99.0 from daily 3.460 bid) | - | - |  |
| 12-10 04:37Z | 0.4 | 6.0 | 3.4425 | 3.540 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.465 mid 1.5; P <= 1.0 from daily 3.475 ask) | - | - |  |
| 12-10 11:14Z | 17.7 | 3.0 | 3.4348 | 3.340 | Y | - | 0 | - | 99.0 | - | no daily listing in snapshot | - | - |  |
| 12-10 11:14Z | 17.7 | 3.0 | 3.4348 | 3.360 | Y | - | 0 | - | 99.0 | - | no daily listing in snapshot | - | - |  |
| 12-10 11:14Z | 17.7 | 3.0 | 3.4348 | 3.380 | Y | - | 0 | - | 99.0 | - | no daily listing in snapshot | - | - |  |
| 12-10 11:14Z | 17.7 | 3.0 | 3.4348 | 3.400 | Y | 99.0 | 2,000 | 0.1 | 99.0 | - | no daily listing in snapshot | -0.1 | - |  |
| 12-10 11:14Z | 17.7 | 3.0 | 3.4348 | 3.480 | N | 99.0 | 2,005 | 0.1 | 1.0 | - | no daily listing in snapshot | -0.1 | - |  |
| 12-10 11:14Z | 17.7 | 3.0 | 3.4348 | 3.500 | N | - | 0 | - | 1.0 | - | no daily listing in snapshot | - | - |  |
| 12-10 11:14Z | 17.7 | 3.0 | 3.4348 | 3.540 | N | - | 0 | - | 1.0 | - | no daily listing in snapshot | - | - |  |
| 12-10 11:14Z | 17.7 | 6.0 | 3.4348 | 3.340 | Y | - | 0 | - | 99.0 | - | no daily listing in snapshot | - | - |  |
| 12-10 11:14Z | 17.7 | 6.0 | 3.4348 | 3.360 | Y | - | 0 | - | 99.0 | - | no daily listing in snapshot | - | - |  |
| 12-10 11:14Z | 17.7 | 6.0 | 3.4348 | 3.500 | N | - | 0 | - | 1.0 | - | no daily listing in snapshot | - | - |  |
| 12-10 11:14Z | 17.7 | 6.0 | 3.4348 | 3.540 | N | - | 0 | - | 1.0 | - | no daily listing in snapshot | - | - |  |
| 12-10 11:44Z | 17.2 | 3.0 | 3.4348 | 3.340 | Y | - | 0 | - | 99.0 | - | no daily listing in snapshot | - | - |  |
| 12-10 11:44Z | 17.2 | 3.0 | 3.4348 | 3.360 | Y | - | 0 | - | 99.0 | - | no daily listing in snapshot | - | - |  |
| 12-10 11:44Z | 17.2 | 3.0 | 3.4348 | 3.380 | Y | - | 0 | - | 99.0 | - | no daily listing in snapshot | - | - |  |
| 12-10 11:44Z | 17.2 | 3.0 | 3.4348 | 3.400 | Y | 99.0 | 3,016 | 0.1 | 99.0 | - | no daily listing in snapshot | -0.1 | - |  |
| 12-10 11:44Z | 17.2 | 3.0 | 3.4348 | 3.480 | N | 99.0 | 2,005 | 0.1 | 1.0 | - | no daily listing in snapshot | -0.1 | - |  |
| 12-10 11:44Z | 17.2 | 3.0 | 3.4348 | 3.500 | N | - | 0 | - | 1.0 | - | no daily listing in snapshot | - | - |  |
| 12-10 11:44Z | 17.2 | 3.0 | 3.4348 | 3.540 | N | - | 0 | - | 1.0 | - | no daily listing in snapshot | - | - |  |
| 12-10 11:44Z | 17.2 | 6.0 | 3.4348 | 3.340 | Y | - | 0 | - | 99.0 | - | no daily listing in snapshot | - | - |  |
| 12-10 11:44Z | 17.2 | 6.0 | 3.4348 | 3.360 | Y | - | 0 | - | 99.0 | - | no daily listing in snapshot | - | - |  |
| 12-10 11:44Z | 17.2 | 6.0 | 3.4348 | 3.500 | N | - | 0 | - | 1.0 | - | no daily listing in snapshot | - | - |  |
| 12-10 11:44Z | 17.2 | 6.0 | 3.4348 | 3.540 | N | - | 0 | - | 1.0 | - | no daily listing in snapshot | - | - |  |
| 12-10 12:15Z | 16.7 | 3.0 | 3.4348 | 3.340 | Y | - | 0 | - | 99.0 | - | no daily listing in snapshot | - | - |  |
| 12-10 12:15Z | 16.7 | 3.0 | 3.4348 | 3.380 | Y | - | 0 | - | 99.0 | - | no daily listing in snapshot | - | - |  |
| 12-10 12:15Z | 16.7 | 3.0 | 3.4348 | 3.400 | Y | 99.0 | 3,025 | 0.1 | 99.0 | - | no daily listing in snapshot | -0.1 | - |  |
| 12-10 12:15Z | 16.7 | 3.0 | 3.4348 | 3.480 | N | 99.0 | 1,000 | 0.1 | 1.0 | - | no daily listing in snapshot | -0.1 | - |  |
| 12-10 12:15Z | 16.7 | 3.0 | 3.4348 | 3.500 | N | - | 0 | - | 1.0 | - | no daily listing in snapshot | - | - |  |
| 12-10 12:15Z | 16.7 | 3.0 | 3.4348 | 3.540 | N | - | 0 | - | 1.0 | - | no daily listing in snapshot | - | - |  |
| 12-10 12:15Z | 16.7 | 6.0 | 3.4348 | 3.340 | Y | - | 0 | - | 99.0 | - | no daily listing in snapshot | - | - |  |
| 12-10 12:15Z | 16.7 | 6.0 | 3.4348 | 3.500 | N | - | 0 | - | 1.0 | - | no daily listing in snapshot | - | - |  |
| 12-10 12:15Z | 16.7 | 6.0 | 3.4348 | 3.540 | N | - | 0 | - | 1.0 | - | no daily listing in snapshot | - | - |  |
| 12-10 12:45Z | 16.2 | 3.0 | 3.4348 | 3.380 | Y | - | 0 | - | 99.0 | - | no daily listing in snapshot | - | - |  |
| 12-10 12:45Z | 16.2 | 3.0 | 3.4348 | 3.400 | Y | 99.0 | 3,025 | 0.1 | 99.0 | - | no daily listing in snapshot | -0.1 | - |  |
| 12-10 12:45Z | 16.2 | 3.0 | 3.4348 | 3.480 | N | 99.0 | 1,000 | 0.1 | 1.0 | - | no daily listing in snapshot | -0.1 | - |  |
| 12-10 12:45Z | 16.2 | 3.0 | 3.4348 | 3.500 | N | - | 0 | - | 1.0 | - | no daily listing in snapshot | - | - |  |
| 12-10 12:45Z | 16.2 | 3.0 | 3.4348 | 3.540 | N | - | 0 | - | 1.0 | - | no daily listing in snapshot | - | - |  |
| 12-10 12:45Z | 16.2 | 6.0 | 3.4348 | 3.500 | N | - | 0 | - | 1.0 | - | no daily listing in snapshot | - | - |  |
| 12-10 12:45Z | 16.2 | 6.0 | 3.4348 | 3.540 | N | - | 0 | - | 1.0 | - | no daily listing in snapshot | - | - |  |
| 12-10 13:16Z | 15.7 | 3.0 | 3.4347 | 3.380 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.445 mid 97.0; P >= 98.0 from daily 3.440 bid) | - | - |  |
| 12-10 13:16Z | 15.7 | 3.0 | 3.4347 | 3.400 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.445 mid 97.0; P >= 98.0 from daily 3.440 bid) | - | - |  |
| 12-10 13:16Z | 15.7 | 3.0 | 3.4347 | 3.480 | N | 99.0 | 1,000 | 0.1 | 1.0 | - | beyond-range (nearest daily 3.465 mid 1.5; P <= 2.0 from daily 3.465 ask) | -0.1 | - |  |
| 12-10 13:16Z | 15.7 | 3.0 | 3.4347 | 3.500 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.465 mid 1.5; P <= 2.0 from daily 3.465 ask) | - | - |  |
| 12-10 13:16Z | 15.7 | 3.0 | 3.4347 | 3.540 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.465 mid 1.5; P <= 2.0 from daily 3.465 ask) | - | - |  |
| 12-10 13:16Z | 15.7 | 6.0 | 3.4347 | 3.500 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.465 mid 1.5; P <= 2.0 from daily 3.465 ask) | - | - |  |
| 12-10 13:16Z | 15.7 | 6.0 | 3.4347 | 3.540 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.465 mid 1.5; P <= 2.0 from daily 3.465 ask) | - | - |  |
| 12-10 13:47Z | 15.2 | 3.0 | none (level() returned None) | | | | | | | | | | | |
| 12-10 13:47Z | 15.2 | 6.0 | none (level() returned None) | | | | | | | | | | | |
| 12-10 14:17Z | 14.7 | 3.0 | 3.4319 | 3.220 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.445 mid 95.5; P >= 98.0 from daily 3.440 bid) | - | - |  |
| 12-10 14:17Z | 14.7 | 3.0 | 3.4319 | 3.380 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.445 mid 95.5; P >= 98.0 from daily 3.440 bid) | - | - |  |
| 12-10 14:17Z | 14.7 | 3.0 | 3.4319 | 3.400 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.445 mid 95.5; P >= 98.0 from daily 3.440 bid) | - | - |  |
| 12-10 14:17Z | 14.7 | 3.0 | 3.4319 | 3.480 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.460 mid 3.5; P <= 1.0 from daily 3.465 ask) | - | - |  |
| 12-10 14:17Z | 14.7 | 3.0 | 3.4319 | 3.500 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.460 mid 3.5; P <= 1.0 from daily 3.465 ask) | - | - |  |
| 12-10 14:17Z | 14.7 | 3.0 | 3.4319 | 3.540 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.460 mid 3.5; P <= 1.0 from daily 3.465 ask) | - | - |  |
| 12-10 14:17Z | 14.7 | 6.0 | 3.4319 | 3.220 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.445 mid 95.5; P >= 98.0 from daily 3.440 bid) | - | - |  |
| 12-10 14:17Z | 14.7 | 6.0 | 3.4319 | 3.500 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.460 mid 3.5; P <= 1.0 from daily 3.465 ask) | - | - |  |
| 12-10 14:17Z | 14.7 | 6.0 | 3.4319 | 3.540 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.460 mid 3.5; P <= 1.0 from daily 3.465 ask) | - | - |  |
| 12-10 14:48Z | 14.2 | 3.0 | 3.4318 | 3.220 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.445 mid 96.5; P >= 98.0 from daily 3.440 bid) | - | - |  |
| 12-10 14:48Z | 14.2 | 3.0 | 3.4318 | 3.380 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.445 mid 96.5; P >= 98.0 from daily 3.440 bid) | - | - |  |
| 12-10 14:48Z | 14.2 | 3.0 | 3.4318 | 3.400 | Y | 99.0 | 3,031 | 0.1 | 99.0 | - | beyond-range (nearest daily 3.445 mid 96.5; P >= 98.0 from daily 3.440 bid) | -0.1 | - |  |
| 12-10 14:48Z | 14.2 | 3.0 | 3.4318 | 3.480 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.460 mid 11.0; P <= 1.0 from daily 3.465 ask) | - | - |  |
| 12-10 14:48Z | 14.2 | 3.0 | 3.4318 | 3.500 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.460 mid 11.0; P <= 1.0 from daily 3.465 ask) | - | - |  |
| 12-10 14:48Z | 14.2 | 3.0 | 3.4318 | 3.540 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.460 mid 11.0; P <= 1.0 from daily 3.465 ask) | - | - |  |
| 12-10 14:48Z | 14.2 | 6.0 | 3.4318 | 3.220 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.445 mid 96.5; P >= 98.0 from daily 3.440 bid) | - | - |  |
| 12-10 14:48Z | 14.2 | 6.0 | 3.4318 | 3.500 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.460 mid 11.0; P <= 1.0 from daily 3.465 ask) | - | - |  |
| 12-10 14:48Z | 14.2 | 6.0 | 3.4318 | 3.540 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.460 mid 11.0; P <= 1.0 from daily 3.465 ask) | - | - |  |
| 12-10 15:19Z | 13.7 | 3.0 | none (level() returned None) | | | | | | | | | | | |
| 12-10 15:19Z | 13.7 | 6.0 | none (level() returned None) | | | | | | | | | | | |
| 12-10 15:49Z | 13.2 | 3.0 | none (level() returned None) | | | | | | | | | | | |
| 12-10 15:49Z | 13.2 | 6.0 | none (level() returned None) | | | | | | | | | | | |
| 12-10 16:20Z | 12.6 | 3.0 | 3.4330 | 3.220 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.450 mid 92.5; P >= 99.0 from daily 3.445 bid) | - | - |  |
| 12-10 16:20Z | 12.6 | 3.0 | 3.4330 | 3.380 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.450 mid 92.5; P >= 99.0 from daily 3.445 bid) | - | - |  |
| 12-10 16:20Z | 12.6 | 3.0 | 3.4330 | 3.400 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.450 mid 92.5; P >= 99.0 from daily 3.445 bid) | - | - |  |
| 12-10 16:20Z | 12.6 | 3.0 | 3.4330 | 3.480 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.465 mid 1.5; P <= 2.0 from daily 3.465 ask) | - | - |  |
| 12-10 16:20Z | 12.6 | 3.0 | 3.4330 | 3.500 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.465 mid 1.5; P <= 2.0 from daily 3.465 ask) | - | - |  |
| 12-10 16:20Z | 12.6 | 3.0 | 3.4330 | 3.540 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.465 mid 1.5; P <= 2.0 from daily 3.465 ask) | - | - |  |
| 12-10 16:20Z | 12.6 | 6.0 | 3.4330 | 3.220 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.450 mid 92.5; P >= 99.0 from daily 3.445 bid) | - | - |  |
| 12-10 16:20Z | 12.6 | 6.0 | 3.4330 | 3.500 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.465 mid 1.5; P <= 2.0 from daily 3.465 ask) | - | - |  |
| 12-10 16:20Z | 12.6 | 6.0 | 3.4330 | 3.540 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.465 mid 1.5; P <= 2.0 from daily 3.465 ask) | - | - |  |
| 12-10 16:50Z | 12.1 | 3.0 | 3.4370 | 3.220 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.450 mid 92.5; P >= 99.0 from daily 3.445 bid) | - | - |  |
| 12-10 16:50Z | 12.1 | 3.0 | 3.4370 | 3.380 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.450 mid 92.5; P >= 99.0 from daily 3.445 bid) | - | - |  |
| 12-10 16:50Z | 12.1 | 3.0 | 3.4370 | 3.400 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.450 mid 92.5; P >= 99.0 from daily 3.445 bid) | - | - |  |
| 12-10 16:50Z | 12.1 | 3.0 | 3.4370 | 3.480 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.460 mid 11.5; P <= 2.0 from daily 3.465 ask) | - | - |  |
| 12-10 16:50Z | 12.1 | 3.0 | 3.4370 | 3.500 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.460 mid 11.5; P <= 2.0 from daily 3.465 ask) | - | - |  |
| 12-10 16:50Z | 12.1 | 3.0 | 3.4370 | 3.540 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.460 mid 11.5; P <= 2.0 from daily 3.465 ask) | - | - |  |
| 12-10 16:50Z | 12.1 | 6.0 | 3.4370 | 3.220 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.450 mid 92.5; P >= 99.0 from daily 3.445 bid) | - | - |  |
| 12-10 16:50Z | 12.1 | 6.0 | 3.4370 | 3.500 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.460 mid 11.5; P <= 2.0 from daily 3.465 ask) | - | - |  |
| 12-10 16:50Z | 12.1 | 6.0 | 3.4370 | 3.540 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.460 mid 11.5; P <= 2.0 from daily 3.465 ask) | - | - |  |
| 12-10 17:20Z | 11.6 | 3.0 | none (level() returned None) | | | | | | | | | | | |
| 12-10 17:20Z | 11.6 | 6.0 | none (level() returned None) | | | | | | | | | | | |
| 12-10 17:51Z | 11.1 | 3.0 | 3.4337 | 3.220 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.450 mid 97.5; P >= 99.0 from daily 3.445 bid) | - | - |  |
| 12-10 17:51Z | 11.1 | 3.0 | 3.4337 | 3.380 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.450 mid 97.5; P >= 99.0 from daily 3.445 bid) | - | - |  |
| 12-10 17:51Z | 11.1 | 3.0 | 3.4337 | 3.400 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.450 mid 97.5; P >= 99.0 from daily 3.445 bid) | - | - |  |
| 12-10 17:51Z | 11.1 | 3.0 | 3.4337 | 3.480 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.460 mid 8.5; P <= 2.0 from daily 3.465 ask) | - | - |  |
| 12-10 17:51Z | 11.1 | 3.0 | 3.4337 | 3.500 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.460 mid 8.5; P <= 2.0 from daily 3.465 ask) | - | - |  |
| 12-10 17:51Z | 11.1 | 3.0 | 3.4337 | 3.540 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.460 mid 8.5; P <= 2.0 from daily 3.465 ask) | - | - |  |
| 12-10 17:51Z | 11.1 | 6.0 | 3.4337 | 3.220 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.450 mid 97.5; P >= 99.0 from daily 3.445 bid) | - | - |  |
| 12-10 17:51Z | 11.1 | 6.0 | 3.4337 | 3.500 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.460 mid 8.5; P <= 2.0 from daily 3.465 ask) | - | - |  |
| 12-10 17:51Z | 11.1 | 6.0 | 3.4337 | 3.540 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.460 mid 8.5; P <= 2.0 from daily 3.465 ask) | - | - |  |
| 12-10 18:21Z | 10.6 | 3.0 | 3.4337 | 3.220 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.450 mid 95.5; P >= 99.0 from daily 3.445 bid) | - | - |  |
| 12-10 18:21Z | 10.6 | 3.0 | 3.4337 | 3.380 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.450 mid 95.5; P >= 99.0 from daily 3.445 bid) | - | - |  |
| 12-10 18:21Z | 10.6 | 3.0 | 3.4337 | 3.400 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.450 mid 95.5; P >= 99.0 from daily 3.445 bid) | - | - |  |
| 12-10 18:21Z | 10.6 | 3.0 | 3.4337 | 3.480 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.460 mid 8.5; P <= 2.0 from daily 3.465 ask) | - | - |  |
| 12-10 18:21Z | 10.6 | 3.0 | 3.4337 | 3.500 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.460 mid 8.5; P <= 2.0 from daily 3.465 ask) | - | - |  |
| 12-10 18:21Z | 10.6 | 3.0 | 3.4337 | 3.540 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.460 mid 8.5; P <= 2.0 from daily 3.465 ask) | - | - |  |
| 12-10 18:21Z | 10.6 | 6.0 | 3.4337 | 3.220 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.450 mid 95.5; P >= 99.0 from daily 3.445 bid) | - | - |  |
| 12-10 18:21Z | 10.6 | 6.0 | 3.4337 | 3.500 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.460 mid 8.5; P <= 2.0 from daily 3.465 ask) | - | - |  |
| 12-10 18:21Z | 10.6 | 6.0 | 3.4337 | 3.540 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.460 mid 8.5; P <= 2.0 from daily 3.465 ask) | - | - |  |
| 12-10 18:52Z | 10.1 | 3.0 | 3.4337 | 3.220 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.450 mid 93.5; P >= 99.0 from daily 3.445 bid) | - | - |  |
| 12-10 18:52Z | 10.1 | 3.0 | 3.4337 | 3.380 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.450 mid 93.5; P >= 99.0 from daily 3.445 bid) | - | - |  |
| 12-10 18:52Z | 10.1 | 3.0 | 3.4337 | 3.400 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.450 mid 93.5; P >= 99.0 from daily 3.445 bid) | - | - |  |
| 12-10 18:52Z | 10.1 | 3.0 | 3.4337 | 3.480 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.460 mid 2.5; P <= 1.0 from daily 3.465 ask) | - | - |  |
| 12-10 18:52Z | 10.1 | 3.0 | 3.4337 | 3.500 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.460 mid 2.5; P <= 1.0 from daily 3.465 ask) | - | - |  |
| 12-10 18:52Z | 10.1 | 3.0 | 3.4337 | 3.540 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.460 mid 2.5; P <= 1.0 from daily 3.465 ask) | - | - |  |
| 12-10 18:52Z | 10.1 | 6.0 | 3.4337 | 3.220 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.450 mid 93.5; P >= 99.0 from daily 3.445 bid) | - | - |  |
| 12-10 18:52Z | 10.1 | 6.0 | 3.4337 | 3.500 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.460 mid 2.5; P <= 1.0 from daily 3.465 ask) | - | - |  |
| 12-10 18:52Z | 10.1 | 6.0 | 3.4337 | 3.540 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.460 mid 2.5; P <= 1.0 from daily 3.465 ask) | - | - |  |
| 12-10 19:23Z | 9.6 | 3.0 | 3.4337 | 3.220 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.450 mid 92.5; P >= 99.0 from daily 3.445 bid) | - | - |  |
| 12-10 19:23Z | 9.6 | 3.0 | 3.4337 | 3.380 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.450 mid 92.5; P >= 99.0 from daily 3.445 bid) | - | - |  |
| 12-10 19:23Z | 9.6 | 3.0 | 3.4337 | 3.400 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.450 mid 92.5; P >= 99.0 from daily 3.445 bid) | - | - |  |
| 12-10 19:23Z | 9.6 | 3.0 | 3.4337 | 3.480 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.460 mid 2.5; P <= 1.0 from daily 3.465 ask) | - | - |  |
| 12-10 19:23Z | 9.6 | 3.0 | 3.4337 | 3.500 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.460 mid 2.5; P <= 1.0 from daily 3.465 ask) | - | - |  |
| 12-10 19:23Z | 9.6 | 3.0 | 3.4337 | 3.540 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.460 mid 2.5; P <= 1.0 from daily 3.465 ask) | - | - |  |
| 12-10 19:23Z | 9.6 | 6.0 | 3.4337 | 3.220 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.450 mid 92.5; P >= 99.0 from daily 3.445 bid) | - | - |  |
| 12-10 19:23Z | 9.6 | 6.0 | 3.4337 | 3.500 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.460 mid 2.5; P <= 1.0 from daily 3.465 ask) | - | - |  |
| 12-10 19:23Z | 9.6 | 6.0 | 3.4337 | 3.540 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.460 mid 2.5; P <= 1.0 from daily 3.465 ask) | - | - |  |
| 12-10 19:53Z | 9.1 | 3.0 | 3.4337 | 3.220 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.450 mid 94.5; P >= 99.0 from daily 3.445 bid) | - | - |  |
| 12-10 19:53Z | 9.1 | 3.0 | 3.4337 | 3.380 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.450 mid 94.5; P >= 99.0 from daily 3.445 bid) | - | - |  |
| 12-10 19:53Z | 9.1 | 3.0 | 3.4337 | 3.400 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.450 mid 94.5; P >= 99.0 from daily 3.445 bid) | - | - |  |
| 12-10 19:53Z | 9.1 | 3.0 | 3.4337 | 3.480 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.455 mid 27.5; P <= 1.0 from daily 3.465 ask) | - | - |  |
| 12-10 19:53Z | 9.1 | 3.0 | 3.4337 | 3.500 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.455 mid 27.5; P <= 1.0 from daily 3.465 ask) | - | - |  |
| 12-10 19:53Z | 9.1 | 3.0 | 3.4337 | 3.540 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.455 mid 27.5; P <= 1.0 from daily 3.465 ask) | - | - |  |
| 12-10 19:53Z | 9.1 | 6.0 | 3.4337 | 3.220 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.450 mid 94.5; P >= 99.0 from daily 3.445 bid) | - | - |  |
| 12-10 19:53Z | 9.1 | 6.0 | 3.4337 | 3.500 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.455 mid 27.5; P <= 1.0 from daily 3.465 ask) | - | - |  |
| 12-10 19:53Z | 9.1 | 6.0 | 3.4337 | 3.540 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.455 mid 27.5; P <= 1.0 from daily 3.465 ask) | - | - |  |
| 12-10 20:24Z | 8.6 | 3.0 | 3.4335 | 3.220 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.455 mid 13.0; P >= 99.0 from daily 3.445 bid) | - | - |  |
| 12-10 20:24Z | 8.6 | 3.0 | 3.4335 | 3.380 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.455 mid 13.0; P >= 99.0 from daily 3.445 bid) | - | - |  |
| 12-10 20:24Z | 8.6 | 3.0 | 3.4335 | 3.400 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.455 mid 13.0; P >= 99.0 from daily 3.445 bid) | - | - |  |
| 12-10 20:24Z | 8.6 | 3.0 | 3.4335 | 3.480 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.460 mid 1.5; P <= 1.0 from daily 3.465 ask) | - | - |  |
| 12-10 20:24Z | 8.6 | 3.0 | 3.4335 | 3.500 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.460 mid 1.5; P <= 1.0 from daily 3.465 ask) | - | - |  |
| 12-10 20:24Z | 8.6 | 3.0 | 3.4335 | 3.540 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.460 mid 1.5; P <= 1.0 from daily 3.465 ask) | - | - |  |
| 12-10 20:24Z | 8.6 | 6.0 | 3.4335 | 3.220 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.455 mid 13.0; P >= 99.0 from daily 3.445 bid) | - | - |  |
| 12-10 20:24Z | 8.6 | 6.0 | 3.4335 | 3.500 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.460 mid 1.5; P <= 1.0 from daily 3.465 ask) | - | - |  |
| 12-10 20:24Z | 8.6 | 6.0 | 3.4335 | 3.540 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.460 mid 1.5; P <= 1.0 from daily 3.465 ask) | - | - |  |
| 12-10 20:54Z | 8.1 | 3.0 | 3.4329 | 3.220 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.450 mid 90.5; P >= 99.0 from daily 3.445 bid) | - | - |  |
| 12-10 20:54Z | 8.1 | 3.0 | 3.4329 | 3.380 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.450 mid 90.5; P >= 99.0 from daily 3.445 bid) | - | - |  |
| 12-10 20:54Z | 8.1 | 3.0 | 3.4329 | 3.400 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.450 mid 90.5; P >= 99.0 from daily 3.445 bid) | - | - |  |
| 12-10 20:54Z | 8.1 | 3.0 | 3.4329 | 3.480 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.460 mid 1.5; P <= 1.0 from daily 3.465 ask) | - | - |  |
| 12-10 20:54Z | 8.1 | 3.0 | 3.4329 | 3.500 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.460 mid 1.5; P <= 1.0 from daily 3.465 ask) | - | - |  |
| 12-10 20:54Z | 8.1 | 3.0 | 3.4329 | 3.540 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.460 mid 1.5; P <= 1.0 from daily 3.465 ask) | - | - |  |
| 12-10 20:54Z | 8.1 | 6.0 | 3.4329 | 3.220 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.450 mid 90.5; P >= 99.0 from daily 3.445 bid) | - | - |  |
| 12-10 20:54Z | 8.1 | 6.0 | 3.4329 | 3.500 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.460 mid 1.5; P <= 1.0 from daily 3.465 ask) | - | - |  |
| 12-10 20:54Z | 8.1 | 6.0 | 3.4329 | 3.540 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.460 mid 1.5; P <= 1.0 from daily 3.465 ask) | - | - |  |
| 12-10 21:24Z | 7.6 | 3.0 | none (level() returned None) | | | | | | | | | | | |
| 12-10 21:24Z | 7.6 | 6.0 | none (level() returned None) | | | | | | | | | | | |
| 12-10 21:54Z | 7.1 | 3.0 | none (level() returned None) | | | | | | | | | | | |
| 12-10 21:54Z | 7.1 | 6.0 | none (level() returned None) | | | | | | | | | | | |
| 12-10 22:25Z | 6.6 | 3.0 | none (level() returned None) | | | | | | | | | | | |
| 12-10 22:25Z | 6.6 | 6.0 | none (level() returned None) | | | | | | | | | | | |
| 12-10 22:55Z | 6.1 | 3.0 | none (level() returned None) | | | | | | | | | | | |
| 12-10 22:55Z | 6.1 | 6.0 | none (level() returned None) | | | | | | | | | | | |
| 12-10 23:25Z | 5.6 | 3.0 | none (level() returned None) | | | | | | | | | | | |
| 12-10 23:25Z | 5.6 | 6.0 | none (level() returned None) | | | | | | | | | | | |
| 12-10 23:56Z | 5.0 | 3.0 | none (level() returned None) | | | | | | | | | | | |
| 12-10 23:56Z | 5.0 | 6.0 | none (level() returned None) | | | | | | | | | | | |
| 12-11 00:26Z | 4.5 | 3.0 | none (level() returned None) | | | | | | | | | | | |
| 12-11 00:26Z | 4.5 | 6.0 | none (level() returned None) | | | | | | | | | | | |
| 12-11 00:57Z | 4.0 | 3.0 | 3.4230 | 3.220 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.450 mid 67.0; P >= 99.0 from daily 3.440 bid) | - | - |  |
| 12-11 00:57Z | 4.0 | 3.0 | 3.4230 | 3.380 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.450 mid 67.0; P >= 99.0 from daily 3.440 bid) | - | - |  |
| 12-11 00:57Z | 4.0 | 3.0 | 3.4230 | 3.460 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.450 mid 67.0; P <= 1.0 from daily 3.460 ask) | - | - |  |
| 12-11 00:57Z | 4.0 | 3.0 | 3.4230 | 3.480 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.450 mid 67.0; P <= 1.0 from daily 3.460 ask) | - | - |  |
| 12-11 00:57Z | 4.0 | 3.0 | 3.4230 | 3.500 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.450 mid 67.0; P <= 1.0 from daily 3.460 ask) | - | - |  |
| 12-11 00:57Z | 4.0 | 6.0 | 3.4230 | 3.220 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.450 mid 67.0; P >= 99.0 from daily 3.440 bid) | - | - |  |
| 12-11 00:57Z | 4.0 | 6.0 | 3.4230 | 3.500 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.450 mid 67.0; P <= 1.0 from daily 3.460 ask) | - | - |  |
| 12-11 01:28Z | 3.5 | 3.0 | 3.4230 | 3.220 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.450 mid 65.0; P >= 99.0 from daily 3.440 bid) | - | - |  |
| 12-11 01:28Z | 3.5 | 3.0 | 3.4230 | 3.380 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.450 mid 65.0; P >= 99.0 from daily 3.440 bid) | - | - |  |
| 12-11 01:28Z | 3.5 | 3.0 | 3.4230 | 3.460 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.450 mid 65.0; P <= 1.0 from daily 3.460 ask) | - | - |  |
| 12-11 01:28Z | 3.5 | 3.0 | 3.4230 | 3.480 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.450 mid 65.0; P <= 1.0 from daily 3.460 ask) | - | - |  |
| 12-11 01:28Z | 3.5 | 3.0 | 3.4230 | 3.500 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.450 mid 65.0; P <= 1.0 from daily 3.460 ask) | - | - |  |
| 12-11 01:28Z | 3.5 | 6.0 | 3.4230 | 3.220 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.450 mid 65.0; P >= 99.0 from daily 3.440 bid) | - | - |  |
| 12-11 01:28Z | 3.5 | 6.0 | 3.4230 | 3.500 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.450 mid 65.0; P <= 1.0 from daily 3.460 ask) | - | - |  |
| 12-11 01:58Z | 3.0 | 3.0 | 3.4230 | 3.220 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.450 mid 82.5; P >= 99.0 from daily 3.440 bid) | - | - |  |
| 12-11 01:58Z | 3.0 | 3.0 | 3.4230 | 3.380 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.450 mid 82.5; P >= 99.0 from daily 3.440 bid) | - | - |  |
| 12-11 01:58Z | 3.0 | 3.0 | 3.4230 | 3.460 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.455 mid 2.5; P <= 2.0 from daily 3.460 ask) | - | - |  |
| 12-11 01:58Z | 3.0 | 3.0 | 3.4230 | 3.480 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.455 mid 2.5; P <= 1.0 from daily 3.465 ask) | - | - |  |
| 12-11 01:58Z | 3.0 | 3.0 | 3.4230 | 3.500 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.455 mid 2.5; P <= 1.0 from daily 3.465 ask) | - | - |  |
| 12-11 01:58Z | 3.0 | 6.0 | 3.4230 | 3.220 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.450 mid 82.5; P >= 99.0 from daily 3.440 bid) | - | - |  |
| 12-11 01:58Z | 3.0 | 6.0 | 3.4230 | 3.500 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.455 mid 2.5; P <= 1.0 from daily 3.465 ask) | - | - |  |
| 12-11 02:29Z | 2.5 | 3.0 | 3.4231 | 3.220 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.450 mid 93.5; P >= 99.0 from daily 3.440 bid) | - | - |  |
| 12-11 02:29Z | 2.5 | 3.0 | 3.4231 | 3.380 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.450 mid 93.5; P >= 99.0 from daily 3.440 bid) | - | - |  |
| 12-11 02:29Z | 2.5 | 3.0 | 3.4231 | 3.460 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.455 mid 2.5; P <= 2.0 from daily 3.460 ask) | - | - |  |
| 12-11 02:29Z | 2.5 | 3.0 | 3.4231 | 3.480 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.455 mid 2.5; P <= 1.0 from daily 3.465 ask) | - | - |  |
| 12-11 02:29Z | 2.5 | 3.0 | 3.4231 | 3.500 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.455 mid 2.5; P <= 1.0 from daily 3.465 ask) | - | - |  |
| 12-11 02:29Z | 2.5 | 6.0 | 3.4231 | 3.220 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.450 mid 93.5; P >= 99.0 from daily 3.440 bid) | - | - |  |
| 12-11 02:29Z | 2.5 | 6.0 | 3.4231 | 3.500 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.455 mid 2.5; P <= 1.0 from daily 3.465 ask) | - | - |  |
| 12-11 03:00Z | 2.0 | 3.0 | 3.4234 | 3.220 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.450 mid 96.5; P >= 99.0 from daily 3.440 bid) | - | - |  |
| 12-11 03:00Z | 2.0 | 3.0 | 3.4234 | 3.380 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.450 mid 96.5; P >= 99.0 from daily 3.440 bid) | - | - |  |
| 12-11 03:00Z | 2.0 | 3.0 | 3.4234 | 3.460 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.455 mid 2.5; P <= 1.0 from daily 3.460 ask) | - | - |  |
| 12-11 03:00Z | 2.0 | 3.0 | 3.4234 | 3.480 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.455 mid 2.5; P <= 1.0 from daily 3.460 ask) | - | - |  |
| 12-11 03:00Z | 2.0 | 3.0 | 3.4234 | 3.500 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.455 mid 2.5; P <= 1.0 from daily 3.460 ask) | - | - |  |
| 12-11 03:00Z | 2.0 | 6.0 | 3.4234 | 3.220 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.450 mid 96.5; P >= 99.0 from daily 3.440 bid) | - | - |  |
| 12-11 03:00Z | 2.0 | 6.0 | 3.4234 | 3.500 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.455 mid 2.5; P <= 1.0 from daily 3.460 ask) | - | - |  |
| 12-11 03:30Z | 1.5 | 3.0 | 3.4236 | 3.220 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.450 mid 97.5; P >= 99.0 from daily 3.445 bid) | - | - |  |
| 12-11 03:30Z | 1.5 | 3.0 | 3.4236 | 3.380 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.450 mid 97.5; P >= 99.0 from daily 3.445 bid) | - | - |  |
| 12-11 03:30Z | 1.5 | 3.0 | 3.4236 | 3.460 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.455 mid 3.5; P <= 2.0 from daily 3.460 ask) | - | - |  |
| 12-11 03:30Z | 1.5 | 3.0 | 3.4236 | 3.480 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.455 mid 3.5; P <= 1.0 from daily 3.465 ask) | - | - |  |
| 12-11 03:30Z | 1.5 | 3.0 | 3.4236 | 3.500 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.455 mid 3.5; P <= 1.0 from daily 3.465 ask) | - | - |  |
| 12-11 03:30Z | 1.5 | 6.0 | 3.4236 | 3.220 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.450 mid 97.5; P >= 99.0 from daily 3.445 bid) | - | - |  |
| 12-11 03:30Z | 1.5 | 6.0 | 3.4236 | 3.500 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.455 mid 3.5; P <= 1.0 from daily 3.465 ask) | - | - |  |
| 12-11 04:00Z | 1.0 | 3.0 | 3.4235 | 3.220 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.450 mid 98.5; P >= 99.0 from daily 3.445 bid) | - | - |  |
| 12-11 04:00Z | 1.0 | 3.0 | 3.4235 | 3.380 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.450 mid 98.5; P >= 99.0 from daily 3.445 bid) | - | - |  |
| 12-11 04:00Z | 1.0 | 3.0 | 3.4235 | 3.460 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.455 mid 3.5; P <= 2.0 from daily 3.460 ask) | - | - |  |
| 12-11 04:00Z | 1.0 | 3.0 | 3.4235 | 3.480 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.455 mid 3.5; P <= 1.0 from daily 3.465 ask) | - | - |  |
| 12-11 04:00Z | 1.0 | 3.0 | 3.4235 | 3.500 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.455 mid 3.5; P <= 1.0 from daily 3.465 ask) | - | - |  |
| 12-11 04:00Z | 1.0 | 6.0 | 3.4235 | 3.220 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.450 mid 98.5; P >= 99.0 from daily 3.445 bid) | - | - |  |
| 12-11 04:00Z | 1.0 | 6.0 | 3.4235 | 3.500 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.455 mid 3.5; P <= 1.0 from daily 3.465 ask) | - | - |  |
| 12-11 04:30Z | 0.5 | 3.0 | 3.4239 | 3.220 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.450 mid 98.5; P >= 99.0 from daily 3.445 bid) | - | - |  |
| 12-11 04:30Z | 0.5 | 3.0 | 3.4239 | 3.380 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.450 mid 98.5; P >= 99.0 from daily 3.445 bid) | - | - |  |
| 12-11 04:30Z | 0.5 | 3.0 | 3.4239 | 3.460 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.455 mid 1.5; P <= 1.0 from daily 3.460 ask) | - | - |  |
| 12-11 04:30Z | 0.5 | 3.0 | 3.4239 | 3.480 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.455 mid 1.5; P <= 1.0 from daily 3.460 ask) | - | - |  |
| 12-11 04:30Z | 0.5 | 3.0 | 3.4239 | 3.500 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.455 mid 1.5; P <= 1.0 from daily 3.460 ask) | - | - |  |
| 12-11 04:30Z | 0.5 | 3.0 | 3.4239 | 3.560 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.455 mid 1.5; P <= 1.0 from daily 3.460 ask) | - | - |  |
| 12-11 04:30Z | 0.5 | 6.0 | 3.4239 | 3.220 | Y | - | 0 | - | 99.0 | - | beyond-range (nearest daily 3.450 mid 98.5; P >= 99.0 from daily 3.445 bid) | - | - |  |
| 12-11 04:30Z | 0.5 | 6.0 | 3.4239 | 3.500 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.455 mid 1.5; P <= 1.0 from daily 3.460 ask) | - | - |  |
| 12-11 04:30Z | 0.5 | 6.0 | 3.4239 | 3.560 | N | - | 0 | - | 1.0 | - | beyond-range (nearest daily 3.455 mid 1.5; P <= 1.0 from daily 3.460 ask) | - | - |  |

### Twin-taker opportunities (weekly ask through the identical daily mid by >= fee60 + 2c, daily spread <= 2c)

| snapshot | min to close | pair | strike | side | weekly ask | daily mid | fee60 | edge | next twin mid | next daily mid | markout vs paid |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 12-09 14:22Z | 877 | KXAAAGASW | 3.460 | Y | 29.0 | 92.5 | 1.5 | 62.1 | 26.5 | 91.0 | -2.5 |
| 12-09 15:23Z | 816 | KXAAAGASW | 3.460 | Y | 27.0 | 93.5 | 1.4 | 65.1 | 26.5 | 91.5 | -0.5 |
| 12-09 15:23Z | 816 | KXAAAGASW | 3.480 | N | 92.0 | 5.0 | 0.5 | 2.5 | 8.5 | 3.5 | -0.5 |
| 12-09 15:53Z | 785 | KXAAAGASW | 3.460 | Y | 27.0 | 91.5 | 1.4 | 63.1 | 26.5 | 95.5 | -0.5 |
| 12-09 15:53Z | 785 | KXAAAGASW | 3.480 | N | 92.0 | 3.5 | 0.5 | 4.0 | 8.5 | - | -0.5 |
| 12-09 16:24Z | 754 | KXAAAGASW | 3.460 | Y | 27.0 | 95.5 | 1.4 | 67.1 | 28.5 | 80.0 | 1.5 |
| 12-09 17:25Z | 693 | KXAAAGASW | 3.460 | Y | 23.0 | 81.5 | 1.2 | 57.2 | 22.0 | 84.5 | -1.0 |
| 12-09 18:56Z | 603 | KXAAAGASW | 3.460 | Y | 28.0 | 97.5 | 1.4 | 68.1 | 28.0 | 98.5 | 0.0 |
| 12-09 19:27Z | 572 | KXAAAGASW | 3.460 | Y | 29.0 | 98.5 | 1.5 | 68.1 | 26.5 | - | -2.5 |
| 12-09 23:00Z | 358 | KXAAAGASW | 3.460 | Y | 23.0 | 98.5 | 1.2 | 74.2 | 21.0 | 98.5 | -2.0 |
| 12-09 23:31Z | 327 | KXAAAGASW | 3.460 | Y | 22.0 | 98.5 | 1.2 | 75.3 | 12.5 | - | -9.5 |
| 12-10 17:51Z | 668 | KXAAAGASW | 3.460 | Y | 2.0 | 8.5 | 0.1 | 6.3 | 1.5 | 8.5 | -0.5 |
| 12-10 18:21Z | 637 | KXAAAGASW | 3.460 | Y | 2.0 | 8.5 | 0.1 | 6.3 | 1.5 | 2.5 | -0.5 |

