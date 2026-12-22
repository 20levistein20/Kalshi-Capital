# AAA national average DIESEL, daily prints 2026-11-01 .. 2026-12-21 (rebuilt from KXDIESELD `result`)

Paper-only research. Source: Kalshi connector `get_market` read by exact ticker (finalized rungs), nothing else. No account tools,
no `data/` edits. Files: `diesel_results.json` (every ticker -> result/error, brackets, full probe log), `diesel_prints.csv`.

## Headline
- **All 51 dates 2026-11-01 .. 2026-12-21 resolved, each to a 0.5c bracket (lo, hi]**: lo < print <= hi, hi-lo = $0.005 (the rung spacing).
  First date listed = 2026-11-01 (the start of my range). I did not probe before 11-01, so I cannot say how far back the series goes;
  the 11-01 market exists and is finalized, so the history extends at least to 11-01 (earlier existence untested; the parent should probe 10-xx if it needs more).
- Diesel fell from ~6.30 (11-01) to ~5.02 (12-21): -128c in 50 days, strictly falling: not one up-day or flat-mid day except 12-17/12-18 (identical bracket), see table.
- 377 get_market calls in the log (357 KXDIESELD = 7.0 per date, 20 KXDIESELW): 295 yes/no results, 77 HTTP 404, 5 HTTP 429 (4 retried successfully, 1 weekly rung not retried). Plus 5 non-market calls (get_event_odds x4, search_markets x1).

## Ticker / ladder format learned
- `KXDIESELD-26<MON><DD>-T<strike>` with strike to 3 decimals in steps of 0.005 (e.g. KXDIESELD-26DEC21-T5.025). Weekly `KXDIESELW-26<MON><DD>-T<strike>` uses 2 decimals in steps of 0.02 (T5.02, T5.04 ...) and is dated on Mondays.
- Each daily event lists about 21 rungs x $0.005 (a ~10c window) centred on the level when it was listed (see data/meta/rules.json for 12-20..12-22). A finalized rung outside that window returns **HTTP 404**, so a 404 means "strike not listed", not "no data". Bisection therefore starts with 0.025-0.05 probes until one lands in the window, then finishes on the 0.005 grid. When the print fell outside a day's window (never the case in the end) we would only get a one-sided bound.
- `get_event_odds` is useless for finalized events (returns 0 open outcomes); `search_markets` returned nothing for the series name.

## Convention check on 12-21 (known print 5.0225, pods/P4/NOTES.md)
- KXDIESELD-26DEC21-T5.020 -> `result: yes`; KXDIESELD-26DEC21-T5.025 -> `result: no`. 5.020 < 5.0225 <= 5.025: **a rung resolves YES iff print > strike** (strictly above), consistent with the rules text "is above $5.025". Also KXDIESELW-26DEC21-T5.04 -> no (data/meta/settled.json has T5.02 -> yes).
- Reading result off bracket edges: `hi` is the smallest strike with result=no, `lo` the largest with result=yes; `lo < print <= hi`.

## Cross-check vs weekly KXDIESELW (all 8 Mondays 11-02..12-21)
Weekly rungs (0.02 grid) bracket the Monday print consistently with the daily bracket in every case (details in diesel_results.json -> weekly_crosscheck):
11-02 yes 6.28/no 6.30; 11-09 yes 6.16/no 6.18; 11-16 yes 5.98/no 6.00; 11-23 yes 5.80/no 5.82; 11-30 yes 5.62/no 5.64; 12-07 yes 5.46/no 5.48; 12-14 yes 5.24/no 5.26; 12-21 no 5.04 (ledger: yes 5.02). No contradictions.

## Anomalies / notes
- Largest daily move: **12-18 -> 12-19 = -7.0c** (mid 5.1475 -> 5.0775). Guaranteed to be between -6.5c and -7.5c by the rungs themselves (12-18 > 5.145 yes; 12-19 <= 5.080 no), so it is below the 8c second-look threshold and both ends were confirmed by independent rungs. Next: 12-17 -4.0c, 11-26 -4.0c, 12-10 -4.0c; 11-12/11-13 -3.5c each.
- **12-17 and 12-18 have the identical bracket (5.145, 5.150]** (flat day): both ends confirmed on both days by rungs 5.145 yes / 5.150 no (12-17) and 5.145 yes / 5.150 no (12-18). Looks like a stale/unchanged AAA print rather than a probe error.
- Late-finalized rungs (metadata_updated_at well after the date) observed on 12-05 (updated 12-07), 12-06 & 12-07 (12-08), and the 12-11 rungs 5.325-5.350 (updated 12-13 17:42Z). Not verified what this means (weekend AAA lag or a late/changed settlement); results are used as-is.
- Zero-volume rungs (open interest 0) still carry a `result`; I treat them as valid since they are monotone with their traded neighbours on every date (monotonicity assert passed for all 51 dates).
- HTTP 429s hit get_event_odds three times (12-21, 12-10, 11-15, not retried) and get_market five times (four retried successfully; KXDIESELW-26NOV30-T5.63 not retried, not needed). 404s: 77, all consistent with the ladder window (a 404 rung never sat between a yes and a no rung that I probed).
- Daily prints are AAA's number for that Eastern date; the daily market closes 04:59Z (23:59 ET the previous evening), 03:59Z on 11-01.

## Series (lo, hi], mid, change vs prior day in cents, number of KXDIESELD probes used for that date
| date | lo | hi | mid | chg (c) | probes |
|---|---|---|---|---|---|
| 2026-11-01 | 6.300 | 6.305 | 6.3025 |  | 11 |
| 2026-11-02 | 6.290 | 6.295 | 6.2925 | -1.0 | 5 |
| 2026-11-03 | 6.285 | 6.290 | 6.2875 | -0.5 | 6 |
| 2026-11-04 | 6.270 | 6.275 | 6.2725 | -1.5 | 7 |
| 2026-11-05 | 6.255 | 6.260 | 6.2575 | -1.5 | 9 |
| 2026-11-06 | 6.230 | 6.235 | 6.2325 | -2.5 | 6 |
| 2026-11-07 | 6.205 | 6.210 | 6.2075 | -2.5 | 6 |
| 2026-11-08 | 6.190 | 6.195 | 6.1925 | -1.5 | 6 |
| 2026-11-09 | 6.170 | 6.175 | 6.1725 | -2.0 | 5 |
| 2026-11-10 | 6.155 | 6.160 | 6.1575 | -1.5 | 10 |
| 2026-11-11 | 6.130 | 6.135 | 6.1325 | -2.5 | 8 |
| 2026-11-12 | 6.095 | 6.100 | 6.0975 | -3.5 | 5 |
| 2026-11-13 | 6.060 | 6.065 | 6.0625 | -3.5 | 6 |
| 2026-11-14 | 6.035 | 6.040 | 6.0375 | -2.5 | 6 |
| 2026-11-15 | 6.015 | 6.020 | 6.0175 | -2.0 | 11 |
| 2026-11-16 | 5.995 | 6.000 | 5.9975 | -2.0 | 5 |
| 2026-11-17 | 5.980 | 5.985 | 5.9825 | -1.5 | 5 |
| 2026-11-18 | 5.955 | 5.960 | 5.9575 | -2.5 | 6 |
| 2026-11-19 | 5.925 | 5.930 | 5.9275 | -3.0 | 6 |
| 2026-11-20 | 5.895 | 5.900 | 5.8975 | -3.0 | 9 |
| 2026-11-21 | 5.860 | 5.865 | 5.8625 | -3.5 | 6 |
| 2026-11-22 | 5.840 | 5.845 | 5.8425 | -2.0 | 6 |
| 2026-11-23 | 5.815 | 5.820 | 5.8175 | -2.5 | 7 |
| 2026-11-24 | 5.795 | 5.800 | 5.7975 | -2.0 | 5 |
| 2026-11-25 | 5.760 | 5.765 | 5.7625 | -3.5 | 9 |
| 2026-11-26 | 5.720 | 5.725 | 5.7225 | -4.0 | 8 |
| 2026-11-27 | 5.700 | 5.705 | 5.7025 | -2.0 | 7 |
| 2026-11-28 | 5.665 | 5.670 | 5.6675 | -3.5 | 7 |
| 2026-11-29 | 5.655 | 5.660 | 5.6575 | -1.0 | 5 |
| 2026-11-30 | 5.630 | 5.635 | 5.6325 | -2.5 | 8 |
| 2026-12-01 | 5.615 | 5.620 | 5.6175 | -1.5 | 11 |
| 2026-12-02 | 5.595 | 5.600 | 5.5975 | -2.0 | 6 |
| 2026-12-03 | 5.565 | 5.570 | 5.5675 | -3.0 | 6 |
| 2026-12-04 | 5.540 | 5.545 | 5.5425 | -2.5 | 5 |
| 2026-12-05 | 5.510 | 5.515 | 5.5125 | -3.0 | 10 |
| 2026-12-06 | 5.490 | 5.495 | 5.4925 | -2.0 | 5 |
| 2026-12-07 | 5.460 | 5.465 | 5.4625 | -3.0 | 6 |
| 2026-12-08 | 5.440 | 5.445 | 5.4425 | -2.0 | 10 |
| 2026-12-09 | 5.410 | 5.415 | 5.4125 | -3.0 | 6 |
| 2026-12-10 | 5.370 | 5.375 | 5.3725 | -4.0 | 8 |
| 2026-12-11 | 5.335 | 5.340 | 5.3375 | -3.5 | 8 |
| 2026-12-12 | 5.300 | 5.305 | 5.3025 | -3.5 | 8 |
| 2026-12-13 | 5.275 | 5.280 | 5.2775 | -2.5 | 6 |
| 2026-12-14 | 5.240 | 5.245 | 5.2425 | -3.5 | 5 |
| 2026-12-15 | 5.215 | 5.220 | 5.2175 | -2.5 | 10 |
| 2026-12-16 | 5.185 | 5.190 | 5.1875 | -3.0 | 9 |
| 2026-12-17 | 5.145 | 5.150 | 5.1475 | -4.0 | 6 |
| 2026-12-18 | 5.145 | 5.150 | 5.1475 | +0.0 | 11 |
| 2026-12-19 | 5.075 | 5.080 | 5.0775 | -7.0 | 7 |
| 2026-12-20 | 5.055 | 5.060 | 5.0575 | -2.0 | 6 |
| 2026-12-21 | 5.020 | 5.025 | 5.0225 | -3.5 | 2 |
