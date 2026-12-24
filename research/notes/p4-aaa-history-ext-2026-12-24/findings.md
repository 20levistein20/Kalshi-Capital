# P4: AAA daily history before 2026-11-01 (read 2026-12-24, paper only)

## Coverage
- **Daily, from Kalshi: only 2 more days, 10-30 and 10-31** (gas and diesel, 0.5c brackets). Gas 4.2025, 4.1825; diesel 6.3225, 6.3125. Both series kept falling into 11-01.
- **Older finalized markets can no longer be read through the connector.** `KXAAAGASD-26OCT25-4.3000` and `26OCT29-4.2400` returned results to the 12-22 builder and returned HTTP 404 today. Diesel 10-29 (two strikes) and a second gas 10-29 strike also 404. Weekly (10-26) and monthly (Aug 31, Sep 30) guesses 404 too, but for those a wrong strike is an equally good explanation.
  Inference (not documented by Kalshi): a rolling archive of about 55 days. At 15:39Z the oldest event read closed 10-30T03:59Z. If so, **the 11-01 onward rungs will drop out one day at a time from about now**; the repo CSVs are then the only copy the desk has.
- So the daily series cannot be extended to a rising stretch by this method.

## Combined daily series, 10-30..12-24 (56 days, 55 changes, contiguous)
Sources: `*_prints_ext.csv` (10-30, 10-31), the 12-22 CSVs (11-01..12-21), `data/meta/settled.json` (12-22..12-24). Full numbers in `stats.json`.

| | gas | diesel |
|---|---|---|
| up / flat / down days | 7 / 2 / 46 (5 ups above 0.25c) | 0 / 1 / 54 |
| runs of rises | 12-02..03 +1.5c; 12-09..10 +0.75c; 12-21..23 +1.5c | none |
| up-day change, mean / median / max (c) | +0.54 / +0.50 / +1.0 (n=7) | n=0 |
| down-day change, mean / median / largest (c) | -1.93 / -2.0 / -3.5 (n=46) | -2.47 / -2.5 / -7.0 (n=54) |
| rising 7-day / 14-day windows | 0 of 49 / 0 of 42 | 0 of 49 / 0 of 42 |
| largest 7-day fall (c) | -20.0 (11-08..15) | -22.5 (12-08..15) |
| largest 14-day fall (c) | -38.0 (11-05..19) | -44.0 (12-07..21) |
| smallest 7-day / 14-day fall (there is no rise) | -1.75 / -9.25 | -9.0 / -26.0 |
| lag-1 autocorr, all pairs (n=54) | 0.60 | -0.03 |
| lag-1, down-down pairs | 0.49 (n=41) | 0.26 (n=52) |
| lag-1, up-up pairs | -0.62 (**n=4, meaningless**) | n=0 |

Brackets are 0.5c to 2c wide (12-10..12-18 fixture rows are the wide ones), so sub-0.5c gas "ups" are within measurement error.

## Rising stretches: weekly AAA articles (gas only, not daily, not settlement data)
`aaa_web_weekly_gas.csv`: whole-cent national averages from AAA's monthly news archives ([Mar](https://gasprices.aaa.com/2026/03/), [Aug](https://gasprices.aaa.com/2026/08/), [Sep](https://gasprices.aaa.com/2026/09/), [Oct](https://gasprices.aaa.com/2026/10/)), read with WebFetch (a small model's summary of each page, not saved verbatim; verify before relying on them).
- **Feb 26 to Mar 26: 2.98 to 3.98 (+100c in 4 weeks)**; weekly +27, +35, +28, +10. Mar 12 and 19 levels are derived from stated changes.
- **Aug 27 to Sep 24: 4.09 to 4.48 (+39c in 4 weeks)**; weekly +5, +13, +16, +5.
- Sep 24 to Oct 29: 4.48 to 4.22, weekly -7, -5, -3, -6, -5.
- Over the 16 one-week changes collected: 10 rises, mean +14.3c (max +35); 6 falls, mean -4.5c (largest -7).
- **Not a fair asymmetry estimate**: months were picked to find rises, April to July and January to February were not collected, the March move is one large shock, and weekly points hide daily shape. It does not include the Nov-Dec falls (up to -20c in a week), which are larger than the Sep-Oct ones.
- No diesel figures on those four pages. (A [StockAnalysis article](https://stockanalysis.com/news/october-gas-diesel-prices-record/) quotes EIA weekly diesel: 6.20, 6.18, 6.28, 6.35 for the four Mondays of October. EIA is a different survey from AAA.)

## What the desk can and cannot test
- **Daily k_up: still not estimable.** 7 small gas up-days, 0 diesel. Any daily rockets-and-feathers ratio, rising-side slew cap, or up-run momentum parameter is untested.
- Falling side: the sample grew by 2 days only; nothing material changes.
- A **weekly** k_up/k_down becomes possible only with a full weekly retail and wholesale series. A candidate is EIA weekly retail plus daily spot RBOB/ULSD (public, e.g. via FRED); I did not open or fetch it, and no wholesale history before about 12-10 is in the repo.
- No edge claim.

## Reproduce
`python3 research/notes/p4-aaa-history-ext-2026-12-24/build.py` (from repo root). Raw connector responses, including every 404: `probe_raw.json` (33 get_market calls: 18 results, 15 errors; no 429s). One `search_markets` call, not used for any number.
