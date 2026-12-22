# AAA national average regular gasoline: daily prints 2026-11-01 .. 2026-12-21

Built 2026-12-22 for desk P4 (retail fuel). Method: Kalshi connector `get_market` (public read), one call per exact ticker, field `result` of finalized `KXAAAGASD-26MMMDD-K.KKKK` rungs. A rung with strike K resolves YES iff the AAA print for that date is > K, so the print lies in (largest strike with result yes, smallest strike with result no]. Raw results, probe log and the derived brackets are in `gas_results.json`; the table in CSV form is `gas_prints.csv`.

## Summary
- **Range requested 2026-11-01 .. 2026-12-09 (39 dates): all 39 resolved to a 0.5c bracket** (first pass bisected to 1c, then one half-cent probe per date; half-cent strikes such as 3.4650 exist for every date I tried). No date failed, none is `unavailable`.
- **Where data begins:** not found inside the requested window; every date from 11-01 is listed. Going further back for context only: 10-31 resolved to (4.18, 4.19]; 10-30 only to (4.20, 4.22]; 10-29 has just a "no" at 4.24 and 10-25 just a "no" at 4.30 (a record was returned, so the ladder exists). 404s at other strikes for 10-01, 10-10, 10-15, 10-20 (strikes 4.00/4.20/4.30) are not evidence that those dates are unlisted, only that those strikes are not in that day's ladder. The 10-29/10-30/10-31 rows are in the JSON `brackets`, not in the CSV.
- **Calls:** 222 `get_market` calls: 184 returned a result (83 yes, 101 no), 33 returned HTTP 404 (strike not in that day's ladder; a ladder only spans a few cents around the print, so a 404 is itself a loose hint about where the print is), 5 returned HTTP 429 (all five tickers retried later and succeeded or came back 404). About 5 informative calls per date.
- **Consistency:** for every date the rungs are monotone (no yes above a no). No date's bracket is empty or inverted. The merged fixture rungs (12-10..12-18, NOV20-3.69) agree with the new ones (11-20 (3.685, 3.69] contains the fixture's "no at 3.69").
- **Daily moves:** largest fall 3.5c per day (11-06, 11-11, 11-12, 11-13, 11-20, mid to mid), largest rise 1.0c (12-02). Nothing near the 6c second-look threshold, so no date was re-probed for size reasons.
- **Anomalies, none blocking:** (1) 12-02 to 12-04 rebounds 1.0c then 0.5c after falling 2.0c on 12-01, and 12-08 dips 2.0c below 12-07 then 12-09 recovers 0.5c: both are small and every rung involved is consistent, so I report them as real prints. (2) Five rungs show `volume 0 / open interest 0` and a last price of 0 (11-23 at 3.62, 11-11 at 3.92 and 3.98, 11-08 at 4.06, 11-02 at 4.20): deep in or out of the money, results are consistent with their neighbours. (3) Last traded price on a few finalized rungs is far from the result (e.g. 11-05 > 4.10 last 0.17, resolved yes), which is just the last trade before the print, not a conflict. (4) 10-29 to 10-31 close times are 03:59Z (US daylight time), from 11-01 04:59Z onwards. (5) No AAA gap or holiday gap: every calendar date in the window, including Thanksgiving 11-26 and both weekends, has a resolved rung.
- Mid-point is the bracket centre; use the width (0.5c) as the uncertainty. 12-19 and 12-20 are AAA page figures quoted in CROSSTENOR-403, not ladder results; 12-10..12-18 and 12-21 brackets come from the PASSTHROUGH-405 fixture (1c to 2c wide), I did not re-read them.

## Series (11-01 to 12-21)
| date | bracket (lo, hi] | mid | width | change vs prior mid (c) | source |
|---|---|---|---|---|---|
| 2026-11-01 | (4.17, 4.175] | 4.1725 | 0.5c |  | connector |
| 2026-11-02 | (4.165, 4.17] | 4.1675 | 0.5c | -0.50 | connector |
| 2026-11-03 | (4.145, 4.15] | 4.1475 | 0.5c | -2.00 | connector |
| 2026-11-04 | (4.12, 4.125] | 4.1225 | 0.5c | -2.50 | connector |
| 2026-11-05 | (4.1, 4.105] | 4.1025 | 0.5c | -2.00 | connector |
| 2026-11-06 | (4.065, 4.07] | 4.0675 | 0.5c | -3.50 | connector |
| 2026-11-07 | (4.035, 4.04] | 4.0375 | 0.5c | -3.00 | connector |
| 2026-11-08 | (4.02, 4.025] | 4.0225 | 0.5c | -1.50 | connector |
| 2026-11-09 | (4.005, 4.01] | 4.0075 | 0.5c | -1.50 | connector |
| 2026-11-10 | (3.975, 3.98] | 3.9775 | 0.5c | -3.00 | connector |
| 2026-11-11 | (3.94, 3.945] | 3.9425 | 0.5c | -3.50 | connector |
| 2026-11-12 | (3.905, 3.91] | 3.9075 | 0.5c | -3.50 | connector |
| 2026-11-13 | (3.87, 3.875] | 3.8725 | 0.5c | -3.50 | connector |
| 2026-11-14 | (3.84, 3.845] | 3.8425 | 0.5c | -3.00 | connector |
| 2026-11-15 | (3.82, 3.825] | 3.8225 | 0.5c | -2.00 | connector |
| 2026-11-16 | (3.81, 3.815] | 3.8125 | 0.5c | -1.00 | connector |
| 2026-11-17 | (3.78, 3.785] | 3.7825 | 0.5c | -3.00 | connector |
| 2026-11-18 | (3.75, 3.755] | 3.7525 | 0.5c | -3.00 | connector |
| 2026-11-19 | (3.72, 3.725] | 3.7225 | 0.5c | -3.00 | connector |
| 2026-11-20 | (3.685, 3.69] | 3.6875 | 0.5c | -3.50 | connector |
| 2026-11-21 | (3.655, 3.66] | 3.6575 | 0.5c | -3.00 | connector |
| 2026-11-22 | (3.64, 3.645] | 3.6425 | 0.5c | -1.50 | connector |
| 2026-11-23 | (3.635, 3.64] | 3.6375 | 0.5c | -0.50 | connector |
| 2026-11-24 | (3.61, 3.615] | 3.6125 | 0.5c | -2.50 | connector |
| 2026-11-25 | (3.585, 3.59] | 3.5875 | 0.5c | -2.50 | connector |
| 2026-11-26 | (3.555, 3.56] | 3.5575 | 0.5c | -3.00 | connector |
| 2026-11-27 | (3.545, 3.55] | 3.5475 | 0.5c | -1.00 | connector |
| 2026-11-28 | (3.53, 3.535] | 3.5325 | 0.5c | -1.50 | connector |
| 2026-11-29 | (3.515, 3.52] | 3.5175 | 0.5c | -1.50 | connector |
| 2026-11-30 | (3.505, 3.51] | 3.5075 | 0.5c | -1.00 | connector |
| 2026-12-01 | (3.485, 3.49] | 3.4875 | 0.5c | -2.00 | connector |
| 2026-12-02 | (3.495, 3.5] | 3.4975 | 0.5c | +1.00 | connector |
| 2026-12-03 | (3.5, 3.505] | 3.5025 | 0.5c | +0.50 | connector |
| 2026-12-04 | (3.495, 3.5] | 3.4975 | 0.5c | -0.50 | connector |
| 2026-12-05 | (3.475, 3.48] | 3.4775 | 0.5c | -2.00 | connector |
| 2026-12-06 | (3.475, 3.48] | 3.4775 | 0.5c | +0.00 | connector |
| 2026-12-07 | (3.475, 3.48] | 3.4775 | 0.5c | +0.00 | connector |
| 2026-12-08 | (3.455, 3.46] | 3.4575 | 0.5c | -2.00 | connector |
| 2026-12-09 | (3.46, 3.465] | 3.4625 | 0.5c | +0.50 | connector |
| 2026-12-10 | (3.46, 3.47] | 3.4650 | 1.0c | +0.25 | fixture |
| 2026-12-11 | (3.45, 3.46] | 3.4550 | 1.0c | -1.00 | fixture |
| 2026-12-12 | (3.43, 3.44] | 3.4350 | 1.0c | -2.00 | fixture |
| 2026-12-13 | (3.42, 3.425] | 3.4225 | 0.5c | -1.25 | fixture |
| 2026-12-14 | (3.41, 3.42] | 3.4150 | 1.0c | -0.75 | fixture |
| 2026-12-15 | (3.39, 3.4] | 3.3950 | 1.0c | -2.00 | fixture |
| 2026-12-16 | (3.37, 3.38] | 3.3750 | 1.0c | -2.00 | fixture |
| 2026-12-17 | (3.36, 3.38] | 3.3700 | 2.0c | -0.50 | fixture |
| 2026-12-18 | (3.35, 3.37] | 3.3600 | 2.0c | -1.00 | fixture |
| 2026-12-19 | 3.349 | 3.3491 | 0.0c | -1.09 | fixture |
| 2026-12-20 | 3.342 | 3.3424 | 0.0c | -0.67 | fixture |
| 2026-12-21 | (3.34, 3.345] | 3.3425 | 0.5c | +0.01 | fixture |

`n_probes` in the CSV counts connector calls that returned a result for that date (fixture rungs not counted).
