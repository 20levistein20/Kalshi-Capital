# P7: measured API -> EIA beta, and a forecast frozen before the 12-23 15:30Z print (PM P7, 2026-12-23, bell D)

Paper only. Nothing under data/, engine/, fund/, config/, scripts/ or tests/ touched; no orders, no account tools.
Closes "start collecting (API, EIA) pairs" from `p7-eia-crude-preregistered-2026-12-23.md` (that note is left as written).

## Data (42 weeks, week ending 2026-01-02 .. 2026-10-16)
- EIA commercial crude (WCESTUS1) weekly levels, read from a cached eia.gov page that ends 2026-10-16 (WebFetch summarises with a
  small model, so extraction errors are possible). Two spot checks agree with independent reporting: week 07-24 change -7.17M vs
  RTTNews "plunged 7.2M"; week 08-07 +17.4M vs "largest build in 3.5 years".
- API weekly commercial-crude change, two subagents, each week from at least two pages (FXStreet + Trading Economics for Jan-May,
  Trading Economics + OilPrice/Reuters for Jun-Oct); sources and quotes were in their reports, not stored here. Weak points: both
  pairs are aggregators of one release; three weeks (08-21, 08-28, 09-04) are rounded to 0.1M; **week 07-24 has a sign dispute**
  between sources (draw 3.296 used; a few headlines say build). Results below are shown with and without it.
- `research/notes/code/p7_api_eia_pairs.py` (+ `.json`, `.out.txt`) holds every pair and reruns the numbers.

## Result
| sample | n | beta | se | resid sd (M bbl) | corr |
|---|---|---|---|---|---|
| all | 42 | 0.787 | 0.101 | 3.86 | 0.78 |
| excl. disputed-sign week | 41 | 0.777 | 0.100 | 3.85 | 0.78 |
| excl. 08-07 (+17.4M) | 41 | 0.716 | 0.094 | 3.50 | 0.77 |
| Jan-May | 22 | 0.716 | 0.134 | 4.10 | 0.77 |
| Jun-Oct | 20 | 0.912 | 0.165 | 3.71 | 0.79 |
- **The judgement beta 0.4 was too low by about half**: 0.4 x API has RMSE 4.42 vs 3.86 at beta 0.79; the zero-change baseline is 6.00.
- Walk-forward (beta refit on prior weeks only, 30 predicted weeks): RMSE 3.63 vs 5.58 for zero change. Sign of EIA agrees with API
  in 28 of 31 weeks with |API| >= 2M. Residual sd 3.5-4.1 held in both halves, so the pre-registered sd 4.0 stands.
- Caveats: one year of weeks, intercept near 0 (no seasonality fitted; December weeks not isolated), n_eff is the weeks but the
  beta se is 0.10, so beta in [0.6, 1.0] is the honest range.

## Forecast, frozen now (before the print; inputs: 12-11 level 422.5, API +2.484M for week ending 12-18)
Mean level 422.5 + 0.79 x 2.484 = **424.46**, sd 3.9 (3.87 with beta uncertainty).
P(level > 420) 0.87, P(> 422) 0.74, P(> 424) 0.55. The earlier 0.4 forecast was 0.81 / 0.65 / 0.45.
Quotes read 01:27Z (public get_market, thin, last trades may predate the API print): T420 last 0.87 (bid 0.64 / ask 0.91),
T422 last 0.65 (0.50 / 0.81), T424 last 0.32 (0.17 / 0.37, 3 lots at the ask). Measured model is within 1c of the T420 last
trade, 9c above T422 last, and 23c above T424 last (ask-side edge 18c at 0.37, gross, before the 7% x p x (1-p) fee of 1.7c).
That gap is the claim under test: it needs the market to be anchored on the old small beta or to have not repriced for the API.
**No bot, no trade today**: no seated bot reads an API number, the book at T424 is 3 lots, and one print is n_eff = 1.

## Scoring (12-23 15:30Z)
Record the first EIA level L. Model beta 0.79 is supported if |L - 424.46| <= 3.9 (about 68%), the old 0.4 model if closer to 423.49.
Neither is proved by one print. Pending: a bot needs (a) a way to read the API number (not in the engine's feed; a gate question for
Engineering/quants), (b) T-rungs with real size, (c) seasonality/refinery-run controls, (d) >= 8 more weeks of live pairs.

## Next
Update INVENTORY-704/706 notes after the print; extend the pair table with Oct-Dec weeks (EIA page was cached to 10-16) so the
last 10 weeks are a true holdout for beta 0.79.
